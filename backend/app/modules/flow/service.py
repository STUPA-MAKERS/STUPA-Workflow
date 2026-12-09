"""Flow and status engine.

Operations:

* `FlowService.available_transitions` — the manual transitions from the current state
  whose guard is `True` for the actor. Guards run server-side. Actor gates are
  fail-closed. This backs the trigger UI in the application detail view.
* `FlowService.fire` — execute a transition atomically. With `meeting_id` it also puts
  the application on the agenda of that meeting in the same transaction.
* `FlowService.auto_advance` — fire the first automatic transition whose guard holds.
  The worker or cron calls it in a cycle with `manual=False`.
* `FlowService.stage_branch` — stage the `pass` or `fail` exit of a `vote` state
  without a commit. The voting module calls it in a SAVEPOINT when it closes a vote,
  and commits the close and the transition once.
* `FlowService.start_confirmed` — start the flow of an application when its email is
  confirmed. It runs `auto_advance` and sends the task mail of the state.

A transition without a branch, a forced status and an audit revert leave the current
state. They cancel the votes of the application that cannot finish any more
(`VotingService.cancel_for_application`). After the commit the engine
sends `vote_cancelled` for each cancelled meeting vote through the optional
`MeetingPublisher`.

Unconfirmed guest applications (`email_confirmed_at IS NULL`) rest in the flow: they get
no automatic transition and no mail until the magic link confirms them. The
routes pass `allow_unconfirmed=False`, so such an application gives 404 there.

Vote Gremium (flow variant B): every state change stores the Gremium that decides the
target vote state in `application.vote_gremium_id` and clears it for a non-vote target,
in the same `UPDATE` as the state. A vote state with `gremiumSource: "budget"` takes the
effective deciding Gremium of the cost center. Without one it refuses the application
(fail closed): the manual fire, the force and the audit revert give 409
`no_vote_gremium`, the transition list hides the transition, and an automatic or
branch transition does not fire. See `app.modules.flow.vote_gremium`.

Edit lock: it comes from `state.edit_allowed` of the target state. The `patch` path
checks the lock and returns 409. The engine handles this inline and dispatches nothing.
"""

from __future__ import annotations

import logging
from dataclasses import dataclass
from datetime import UTC, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any, cast
from uuid import UUID

from sqlalchemy import ColumnElement, CursorResult, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.decision import (
    DecisionIn,
    DecisionSwap,
    amount_required,
    check_amount_given,
    check_approved_amount,
    check_decision_target,
    clear_decision,
    record_decision,
    redo_decision_swap,
    revert_decision_for_event,
)
from app.modules.applications.models import Application, StatusEvent
from app.modules.applications.schemas import StateOut
from app.modules.applications.webhook_fields import emit_transition_event
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import AuditService
from app.modules.auth.principal import Principal
from app.modules.files.service import ATTACHMENT_REQUIRED
from app.modules.flow import context as flow_context
from app.modules.flow.dispatch import (
    ActionDispatcher,
    DispatchedAction,
    NullActionDispatcher,
    build_dispatched_actions,
    build_implicit_notifications,
)
from app.modules.flow.models import State, Transition
from app.modules.flow.schemas import TransitionOut, TransitionResult
from app.modules.flow.vote_gremium import (
    gremium_from_budget,
    resolve_vote_gremium,
    snapshot_for_entry,
)
from app.shared.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationProblem,
)
from app.shared.guards import eval_guard, guard_requires_applicant

if TYPE_CHECKING:
    from app.modules.meetings.publisher import MeetingPublisher

logger = logging.getLogger("app.flow")


def _agenda_action(actions: object) -> dict[str, Any] | None:
    """Return the first `addToNextSession` action, or `None`."""
    if not isinstance(actions, list):
        return None
    return next(
        (
            cast("dict[str, Any]", action)
            for action in cast("list[object]", actions)
            if isinstance(action, dict) and action.get("type") == "addToNextSession"
        ),
        None,
    )


def agenda_gremium_id(actions: object) -> UUID | None:
    """Return the explicit `gremiumId` of the first `addToNextSession` action, or `None`.

    `None` also comes back when the action has no `gremiumId` (then the Gremium of the
    vote applies, see `FlowService._agenda_gremium`) or holds no valid Gremium UUID.
    """
    action = _agenda_action(actions)
    if action is None:
        return None
    try:
        return UUID(str(action.get("gremiumId")))
    except ValueError:
        return None


def _transition_out(
    t: Transition,
    gremium_id: UUID | None,
    *,
    allows_decision: bool = False,
    to_terminal: bool = False,
    requires_amount: bool = False,
) -> TransitionOut:
    """Map a transition to its API shape.

    `allows_decision` tells that the target is an approved state and the source is not
    one: a fire then takes a `decision`. `to_terminal` tells that the target is a
    terminal state. `requires_amount` tells that the decision must name the approved
    amount (`amount_required`).

    `gremium_id` is the agenda Gremium (`FlowService._agenda_gremium`). It is set only
    when the transition carries an `addToNextSession` action, its target is a vote
    state and a Gremium resolves. Only then does a fire accept a `meetingId` (see
    `_check_agenda_meeting`), so the UI asks for a meeting only when the server can
    take one. A transition with the action into a normal state fires without a
    meeting, and the action picks the next planned meeting after the commit.
    """
    return TransitionOut(
        id=t.id,
        fromStateId=t.from_state_id,
        toStateId=t.to_state_id,
        label=t.label_i18n,
        color=t.color,
        requiresAction=t.requires_action,
        addsToAgenda=gremium_id is not None,
        agendaGremiumId=gremium_id,
        allowsDecision=allows_decision,
        toTerminal=to_terminal,
        requiresAmount=requires_amount,
        offerOnOrderStatus=t.offer_on_order_status,
    )


def _swap_data(swap: DecisionSwap | None) -> dict[str, Any]:
    """Return the decision swap as `status_change` audit data, so a revert swaps it back."""
    if swap is None:
        return {}
    return {
        "decisionUndoneId": None if swap.undone_id is None else str(swap.undone_id),
        "decisionRestoredId": None if swap.restored_id is None else str(swap.restored_id),
    }


def _meeting_problem(msg: str) -> ValidationProblem:
    return ValidationProblem(
        msg, code="agenda_meeting_invalid", errors=[{"field": "meetingId", "msg": msg}]
    )


@dataclass(frozen=True, slots=True)
class StagedFire:
    """A transition that `stage_fire` wrote into the open transaction.

    The caller commits. `after_commit` then publishes the cancelled votes and
    dispatches the actions.

    Attributes:
        agenda_added: The agenda item came in the same transaction, so the engine does not
            run the `addToNextSession` action again.
        cancelled_vote_ids: The votes that the transition cancelled. Their
            `vote_cancelled` events go out after the commit.
    """

    application: Application
    transition: Transition
    to_state_id: UUID
    status_event_id: UUID
    agenda_added: bool
    cancelled_vote_ids: tuple[UUID, ...]


class FlowService:
    """Engine bound to an `AsyncSession` and an `ActionDispatcher`.

    `publisher` sends `vote_cancelled` for the meeting votes that a state change
    cancels. Without it no event goes out, and a live client sees the change on its
    next reload.

    `_SYSTEM` is the actor of the automatic transitions that a confirmation starts. No user
    stands behind it. It has the roles and permissions of the cron actor, so a guard gives
    the same result on both paths.
    """

    def __init__(
        self,
        session: AsyncSession,
        dispatcher: ActionDispatcher | None = None,
        publisher: MeetingPublisher | None = None,
    ) -> None:
        """Bind the engine to a session, an action dispatcher and an optional publisher."""
        self.session = session
        self.dispatcher: ActionDispatcher = dispatcher or NullActionDispatcher()
        self.publisher = publisher

    async def _load_app(
        self, application_id: UUID, *, allow_unconfirmed: bool = True
    ) -> Application:
        """Load the application, or raise 404.

        `allow_unconfirmed=False` also gives 404 for an unconfirmed guest application
        (`email_confirmed_at IS NULL`). The routes use it: such an application rests in
        the flow and stays invisible, and 404 instead of 403 gives no existence oracle.
        The internal callers (worker, vote close, revert) keep the default.
        """
        app = (
            await self.session.execute(select(Application).where(Application.id == application_id))
        ).scalar_one_or_none()
        if app is None or (not allow_unconfirmed and app.email_confirmed_at is None):
            raise NotFoundError(f"application {application_id} not found")
        return app

    async def _load_transition(self, transition_id: UUID) -> Transition:
        transition = (
            await self.session.execute(select(Transition).where(Transition.id == transition_id))
        ).scalar_one_or_none()
        if transition is None:
            raise NotFoundError(f"transition {transition_id} not found")
        return transition

    async def _load_state(self, state_id: UUID) -> State | None:
        return (
            await self.session.execute(select(State).where(State.id == state_id))
        ).scalar_one_or_none()

    async def _is_approved_state(self, state_id: UUID | None) -> bool:
        """Tell whether `state_id` names an approved state (spec 000571)."""
        if state_id is None:
            return False
        approved = await self.session.scalar(select(State.is_approved).where(State.id == state_id))
        return bool(approved)

    async def _clear_on_leave(
        self,
        app: Application,
        target: State | None,
        *,
        manual: bool,
        actor: str,
        status_event_id: UUID,
    ) -> DecisionSwap | None:
        """Clear the approval when a manual move enters a state that is not approved.

        A transition by a vote or by the system keeps the approval (spec 003380).
        """
        if not manual or (target is not None and target.is_approved):
            return None
        return await clear_decision(self.session, app, actor=actor, status_event_id=status_event_id)

    async def _cleared_swap(self, status_event_id: UUID) -> DecisionSwap | None:
        """Return the swap that brings back the decision a status event cleared (spec 003380).

        Returns:
            The swap (`undone_id` = the cleared decision), or None when the event
            cleared no decision.
        """
        cleared = await self.session.scalar(
            select(StatusEvent.cleared_decision_id).where(StatusEvent.id == status_event_id)
        )
        if cleared is None:
            return None
        return DecisionSwap(undone_id=cleared, restored_id=None)

    async def _allows_decision(self, from_state_id: UUID | None, target: State | None) -> bool:
        """Tell whether a move into `target` takes a decision (specs 000572, 001610).

        Only a move from a state that is not approved into an approved state takes one.
        A move between two approved states keeps the approval as it is.
        """
        if target is None or not target.is_approved:
            return False
        return not await self._is_approved_state(from_state_id)

    async def _amount_required(
        self, from_state_id: UUID | None, target: State | None, app: Application
    ) -> bool:
        """Tell whether a move into `target` must name the approved amount (spec 001610).

        The read of the left state and of the requested amount runs only for an approved
        target.
        """
        if target is None or not target.is_approved:
            return False
        return amount_required(
            entering=True,
            was_approved=await self._is_approved_state(from_state_id),
            requested=app.amount,
        )

    async def _agenda_gremium(
        self, transition: Transition, target: State | None, budget_id: UUID | None
    ) -> UUID | None:
        """Return the Gremium whose meeting a transition puts the application on.

        The transition needs an `addToNextSession` action and a vote state as its
        target. An explicit `gremiumId` of the action wins. Without it the Gremium of
        the vote applies: the fixed `gremiumId` of the target state, or the effective
        deciding Gremium of the cost center for `gremiumSource: "budget"`.
        """
        action = _agenda_action(transition.actions)
        if action is None or target is None or target.kind != "vote":
            return None
        if "gremiumId" in action:
            return agenda_gremium_id(transition.actions)
        return await resolve_vote_gremium(self.session, target, budget_id)

    async def _entry_snapshot(
        self, app: Application, from_state_id: UUID | None, target: State | None
    ) -> UUID | None:
        """Return the vote Gremium snapshot for a move from `from_state_id` into `target`.

        A move that stays in the same vote state keeps the snapshot that the
        application took on its entry. Every other move resolves it again (see
        `snapshot_for_entry`, 409 `no_vote_gremium`).
        """
        if target is not None and target.kind == "vote" and target.id == from_state_id:
            return app.vote_gremium_id
        return await snapshot_for_entry(self.session, target, app.budget_id)

    @staticmethod
    def _budget_unchanged(app: Application, target: State | None) -> list[ColumnElement[bool]]:
        """Build the WHERE clause that pins the cost center the snapshot came from.

        Only a vote state with `gremiumSource: "budget"` needs it. A cost-center change
        that commits between the read and the `UPDATE` then gives rowcount 0, and the
        caller gets the 409 of a concurrent change.
        """
        if not gremium_from_budget(target):
            return []
        return [
            Application.budget_id.is_(None)
            if app.budget_id is None
            else Application.budget_id == app.budget_id
        ]

    async def _enterable(self, target: State | None, budget_id: UUID | None) -> bool:
        """Tell whether an application with cost center `budget_id` may enter `target`.

        Fail closed: a vote state with `gremiumSource: "budget"` takes the application
        only when its Gremium resolves. Every other state takes it.
        """
        if not gremium_from_budget(target):
            return True
        return await resolve_vote_gremium(self.session, target, budget_id) is not None

    async def _transitions_out(
        self, app: Application, transitions: list[Transition]
    ) -> list[TransitionOut]:
        """Map the firable transitions to their API shape and drop the blocked ones.

        A transition into a vote state whose Gremium does not resolve stays hidden
        (fail closed, the fire would give 409 `no_vote_gremium`). A transition into an
        approved state from a state that is not approved carries `allowsDecision`
        (specs 000572, 001610).
        """
        outs = [await self._firable_out(app, t) for t in transitions]
        return [o for o in outs if o is not None]

    async def _firable_out(self, app: Application, transition: Transition) -> TransitionOut | None:
        """Map one transition to its API shape, or `None` when its target refuses the app."""
        target = await self.session.get(State, transition.to_state_id)
        if not await self._enterable(target, app.budget_id):
            return None
        return _transition_out(
            transition,
            await self._agenda_gremium(transition, target, app.budget_id),
            allows_decision=await self._allows_decision(transition.from_state_id, target),
            to_terminal=target is not None and target.is_terminal,
            requires_amount=await self._amount_required(transition.from_state_id, target, app),
        )

    async def _outgoing(self, app: Application) -> list[Transition]:
        return list(
            (
                await self.session.execute(
                    select(Transition)
                    .where(
                        Transition.flow_version_id == app.flow_version_id,
                        Transition.from_state_id == app.current_state_id,
                    )
                    .order_by(Transition.order)
                )
            )
            .scalars()
            .all()
        )

    async def available_transitions(
        self,
        application_id: UUID,
        principal: Principal,
        *,
        allow_unconfirmed: bool = True,
    ) -> list[TransitionOut]:
        """List the manual transitions the actor may fire, with the guards checked.

        The result hides automatic transitions, because the worker fires them and not the
        user. It also hides result branches, meaning transitions with `branch` set, such
        as the pass and fail exits of a vote or approval state. Only the vote decides
        those through `close_vote`, never a manual action. Actor gates in the guard refine
        which of the remaining transitions stay visible. `allow_unconfirmed` works as
        in `_load_app`.
        """
        app = await self._load_app(application_id, allow_unconfirmed=allow_unconfirmed)
        if app.current_state_id is None:
            return []
        ctx = await flow_context.build_context(self.session, app, principal, manual=True)
        visible = [
            t
            for t in await self._outgoing(app)
            if not t.automatic and not t.branch and eval_guard(t.guard, ctx)
        ]
        return await self._transitions_out(app, visible)

    _APPLICANT = Principal(sub="applicant", roles=[], permissions=set())

    async def available_applicant_transitions(
        self, application_id: UUID, *, allow_unconfirmed: bool = True
    ) -> list[TransitionOut]:
        """List the transitions the magic-link applicant may fire.

        A transition qualifies when it is manual, when its guard holds in the applicant
        context, and when `actorIsApplicant` opens it. Nothing else qualifies. There is
        no implicit applicant access. `allow_unconfirmed` works as in `_load_app`.
        """
        app = await self._load_app(application_id, allow_unconfirmed=allow_unconfirmed)
        if app.current_state_id is None:
            return []
        ctx = await flow_context.build_context(
            self.session, app, self._APPLICANT, manual=True, as_applicant=True
        )
        visible = [
            t
            for t in await self._outgoing(app)
            if not t.automatic
            and not t.branch
            and guard_requires_applicant(t.guard)
            and eval_guard(t.guard, ctx)
        ]
        return await self._transitions_out(app, visible)

    async def fire_as_applicant(
        self,
        application_id: UUID,
        transition_id: UUID,
        *,
        note: str | None = None,
        allow_unconfirmed: bool = True,
    ) -> TransitionResult:
        """Fire a transition as the applicant.

        Only a manual transition that `actorIsApplicant` opens may fire. Every other
        transition gives 403. This path bypasses the `application.manage` gate on
        purpose, but only for the transitions that the admin opened.
        `allow_unconfirmed` works as in `_load_app`.
        """
        transition = await self._load_transition(transition_id)
        if transition.automatic or not guard_requires_applicant(transition.guard):
            raise ForbiddenError("transition is not open to the applicant")
        return await self.fire(
            application_id,
            transition_id,
            self._APPLICANT,
            note=note,
            as_applicant=True,
            allow_unconfirmed=allow_unconfirmed,
        )

    async def auto_advance(
        self,
        application_id: UUID,
        principal: Principal,
    ) -> TransitionResult | None:
        """Fire the first automatic transition whose guard holds.

        The worker or cron calls this in a cycle with `manual=False`. The optimistic
        locking in `fire` keeps it idempotent.

        The method is fail-closed. Only the vote or a manual abort decides a vote state, so the
        method never fires an automatic exit from a vote state, even when a legacy flow still
        holds one. The graph validator rejects such an exit on save. Otherwise the application
        would be approved at once without any vote. An automatic transition into a vote state
        without a resolvable Gremium does not fire either. The next candidate may still fire.
        An Antrag that lacks the file of its Antragsart stays in the initial state (spec
        001732), so the create of such an Antrag never fails after its commit.

        Returns:
            The result of the fired transition, or `None` when none fired.
        """
        app = await self._load_app(application_id)
        if app.current_state_id is None:
            return None
        state = await self._load_state(app.current_state_id)
        if state is not None and state.kind == "vote":
            return None
        if await flow_context.missing_required_file(self.session, app):
            return None
        ctx = await flow_context.build_context(self.session, app, principal, manual=False)
        for t in await self._outgoing(app):
            if not (t.automatic and eval_guard(t.guard, ctx)):
                continue
            if not await self._enterable(
                await self.session.get(State, t.to_state_id), app.budget_id
            ):
                continue
            return await self.fire(
                application_id,
                t.id,
                principal,
                note="auto",
                manual=False,
            )
        return None

    _SYSTEM = Principal(
        sub="system:confirmation", roles=["system"], permissions={"application.manage"}
    )

    async def start_confirmed(self, application_id: UUID) -> TransitionResult | None:
        """Start the flow of an application whose email is confirmed.

        An unconfirmed guest application rests in the flow. The magic-link verify
        confirms it and then calls this method one time. A logged-in submission is
        confirmed at once, so the create calls this method directly. The method runs
        three steps:

        1. Commit the confirmation. The dispatchers read in their own sessions, so
           they must see the application as confirmed.
        2. Run `auto_advance`.
        3. When no transition fired, send the task mail of the current state to the
           people who can act there. A fired transition sends its own mails.

        After the commit of step 1, an error in step 2 or 3 must not fail the verify
        or the create request: the email is confirmed, a single-use link is spent,
        and a logged-in create already has its application. So, as in the cron, the
        method catches every error of steps 2 and 3, rolls the session back and
        writes a log line. A `ConflictError` or a
        `NotFoundError` is an expected race and gets an info line. Every other error
        gets a log line with the traceback. The cron tries the automatic transitions
        again.

        The idempotency key of the task mail holds the id of the latest status event.
        A second call therefore sends no second mail.

        The rollback after a failed step keeps the session usable for the caller: the verify
        commits, and the create refreshes the application.

        Returns:
            The result of the automatic transition, or `None` when none fired.
        """
        app = await self._load_app(application_id)
        if app.current_state_id is None:
            return None
        await self.session.commit()
        try:
            fired = await self.auto_advance(application_id, self._SYSTEM)
            if fired is None:
                await self._announce_current_state(application_id)
        except (ConflictError, NotFoundError) as exc:
            await self.session.rollback()
            logger.info("auto-transition on confirmation skipped (app=%s): %s", application_id, exc)
            return None
        except Exception:
            await self.session.rollback()
            logger.exception("flow start on confirmation failed (app=%s)", application_id)
            return None
        return fired

    async def _announce_current_state(self, application_id: UUID) -> None:
        """Send the task mail of the current state, keyed on the latest status event.

        The notify dispatcher resolves the recipients at send time. It sends nothing
        when the state is not actionable or nobody can act there.
        """
        status_event_id = await self.session.scalar(
            select(StatusEvent.id)
            .where(StatusEvent.application_id == application_id)
            .order_by(StatusEvent.at.desc())
            .limit(1)
        )
        if status_event_id is None:
            return
        await self.dispatcher.dispatch(
            [
                DispatchedAction(
                    type="taskNotify",
                    application_id=application_id,
                    transition_id=None,
                    status_event_id=status_event_id,
                    idempotency_key=f"{application_id}:{status_event_id}:auto:task",
                )
            ]
        )

    async def branch_transition(self, application_id: UUID, branch: str) -> Transition | None:
        """Find the outgoing transition of the current state with `branch`.

        `branch` is `pass` or `fail` of a `vote` state. The result is `None` when the
        current state has no such branch exit.
        """
        app = await self._load_app(application_id)
        outgoing = await self._outgoing(app)
        return next((t for t in outgoing if t.branch == branch), None)

    async def fire_branch(
        self,
        application_id: UUID,
        branch: str,
        principal: Principal,
        *,
        note: str | None = None,
    ) -> TransitionResult:
        """Fire the `pass` or `fail` transition of the current `vote` state and commit.

        The vote close does not use this method. It stages the branch with
        `stage_branch` in a SAVEPOINT and commits the close once.

        Raises:
            NotFoundError: No matching branch transition exists (404).
            ConflictError: The guard fails, or another transition won the race (409).
        """
        staged = await self.stage_branch(
            application_id, branch, principal, note=note, rollback_on_conflict=True
        )
        await self.session.commit()
        return await self.after_commit(staged)

    async def stage_branch(
        self,
        application_id: UUID,
        branch: str,
        principal: Principal,
        *,
        note: str | None = None,
        rollback_on_conflict: bool = False,
        vote_id: UUID | None = None,
    ) -> StagedFire:
        """Stage the `pass` or `fail` transition of the current `vote` state.

        `vote_id` names the vote whose close fires the branch. The status event keeps
        it, so the timeline can link the vote (and show a deleted one).

        The method does not commit. By default it does not roll back either: the voting
        module runs it in a SAVEPOINT (`session.begin_nested()`). On an error only the
        SAVEPOINT rolls back, and the vote close still commits. After the commit
        the caller runs `after_commit`.

        Raises:
            NotFoundError: No matching branch transition exists (404).
            ConflictError: The guard fails, or another transition won the race (409).
        """
        t = await self.branch_transition(application_id, branch)
        if t is None:
            raise NotFoundError(f"no '{branch}' transition from the application's current state")
        return await self.stage_fire(
            application_id,
            t.id,
            principal,
            note=note or branch,
            manual=False,
            rollback_on_conflict=rollback_on_conflict,
            vote_id=vote_id,
        )

    async def _cancel_votes(
        self,
        application_id: UUID,
        *,
        actor: str,
        left_state_id: UUID | None,
        entered_state_id: UUID | None,
    ) -> tuple[UUID, ...]:
        """Cancel the votes of the application that the state change orphans.

        The votes are the open votes and the drafts of the state that the application
        leaves (see `VotingService.cancel_for_application`). The other drafts stay. The
        method does not commit.

        The import of `VotingService` is local, because `voting.service` imports `FlowService`
        and a module-level import would create a cycle.

        Returns:
            The ids of the cancelled votes.
        """
        from app.modules.voting.service import VotingService

        votes = await VotingService(self.session).cancel_for_application(
            application_id,
            now=datetime.now(UTC),
            actor=actor,
            left_state_id=left_state_id,
            entered_state_id=entered_state_id,
        )
        return tuple(v.id for v in votes)

    async def _close_replaced(
        self, app: Application, left_state_id: UUID, *, actor: str
    ) -> tuple[UUID, ...]:
        """Close the Antrag that a submitted new version replaces (spec 001722).

        A new version names the old Antrag in ``replaces_id``. When the new version
        leaves the initial state, it is submitted, and the old Antrag moves into the
        state of its flow with ``is_replaced_target``, with the note "Ersetzt durch
        <number>". The old Antrag stays as it is when it is already terminal, when its
        flow has no such state, or when a concurrent change moved it first. The move
        cancels the votes of the old Antrag and writes a ``status_change`` audit entry,
        in the open transaction.

        Returns:
            The ids of the cancelled votes of the old Antrag.
        """
        left = await self._load_state(left_state_id) if app.replaces_id is not None else None
        old = (
            await self.session.get(Application, app.replaces_id)
            if app.replaces_id is not None and left is not None and left.is_initial
            else None
        )
        old_state = (
            await self._load_state(old.current_state_id)
            if old is not None and old.current_state_id is not None
            else None
        )
        target = (
            await self.session.scalar(
                select(State).where(
                    State.flow_version_id == old.flow_version_id,
                    State.is_replaced_target.is_(True),
                )
            )
            if old is not None and old_state is not None and not old_state.is_terminal
            else None
        )
        if old is None or old_state is None or target is None:
            return ()
        moved = cast(
            "CursorResult[Any]",
            await self.session.execute(
                update(Application)
                .where(Application.id == old.id, Application.current_state_id == old_state.id)
                .values(current_state_id=target.id, vote_gremium_id=None)
            ),
        )
        if moved.rowcount != 1:
            return ()
        event = StatusEvent(
            application_id=old.id,
            from_state_id=old_state.id,
            to_state_id=target.id,
            transition_id=None,
            actor=actor,
            note=f"Ersetzt durch {str(app.id)[:8].upper()}",
        )
        self.session.add(event)
        await self.session.flush()
        cancelled = await self._cancel_votes(
            old.id, actor=actor, left_state_id=old_state.id, entered_state_id=target.id
        )
        await AuditService(self.session).record(
            actor=actor,
            action=AuditAction.STATUS_CHANGE,
            target_type="application",
            target_id=str(old.id),
            data={
                "fromStateId": str(old_state.id),
                "toStateId": str(target.id),
                "transitionId": None,
                "statusEventId": str(event.id),
                "manual": False,
                "hasNote": True,
                "replacedBy": str(app.id),
            },
        )
        return cancelled

    async def _publish_cancelled(self, vote_ids: tuple[UUID, ...]) -> None:
        """Send `vote_cancelled` for each cancelled vote, after the commit.

        The publisher drops a vote without a meeting. A broker fault must not fail
        the committed state change, so the method only logs it.
        """
        if self.publisher is None or not vote_ids:
            return
        from app.modules.voting.service import VotingService

        voting = VotingService(self.session)
        for vote_id in vote_ids:
            try:
                await self.publisher.vote_cancelled(await voting.get(vote_id))
            except Exception:
                logger.warning("vote_cancelled broadcast failed (vote=%s)", vote_id)

    async def fire(
        self,
        application_id: UUID,
        transition_id: UUID,
        principal: Principal,
        *,
        note: str | None = None,
        manual: bool = True,
        as_applicant: bool = False,
        meeting_id: UUID | None = None,
        non_public: bool = False,
        allow_unconfirmed: bool = True,
        decision: DecisionIn | None = None,
    ) -> TransitionResult:
        """Fire a transition.

        `meeting_id` puts the application on the agenda of that meeting. The engine
        checks the meeting before the state change: the principal can read it, it is
        `planned`, its Gremium is the Gremium of the `addToNextSession` action of the
        transition, and the target state is a vote state. The agenda item then comes
        in the same transaction as the state change, with `non_public` as its
        visibility. The `addToNextSession` action does not run again after the commit.

        `allow_unconfirmed` works as in `_load_app`.

        `decision` writes the approved amount and the conditions as the decision
        of the application. Only a transition into an approved state takes it.

        Raises:
            NotFoundError: The application or the transition does not exist (404).
            ConflictError: The state does not match, the guard fails, the target vote
                state has no resolvable Gremium (`no_vote_gremium`), or another
                transition won the race (409).
            ValidationProblem: `meeting_id` does not fit the transition, or the
                decision is not allowed or has a bad amount (422).
        """
        staged = await self.stage_fire(
            application_id,
            transition_id,
            principal,
            note=note,
            manual=manual,
            as_applicant=as_applicant,
            meeting_id=meeting_id,
            non_public=non_public,
            allow_unconfirmed=allow_unconfirmed,
            decision=decision,
        )
        await self.session.commit()
        return await self.after_commit(staged)

    async def stage_fire(
        self,
        application_id: UUID,
        transition_id: UUID,
        principal: Principal,
        *,
        note: str | None = None,
        manual: bool = True,
        as_applicant: bool = False,
        meeting_id: UUID | None = None,
        non_public: bool = False,
        allow_unconfirmed: bool = True,
        rollback_on_conflict: bool = True,
        vote_id: UUID | None = None,
        decision: DecisionIn | None = None,
        outside_decision: dict[str, Any] | None = None,
    ) -> StagedFire:
        """Write a transition into the open transaction, without a commit.

        `fire` documents the arguments. `vote_id` goes into the status event (the vote
        whose close fires a branch). `rollback_on_conflict=False` leaves a lost race
        to the caller: the voting close runs this in a SAVEPOINT, and a full rollback
        there would also drop the staged vote close. `outside_decision` marks the fire
        of a branch by a decision that a Gremium made outside the platform: the status
        event stores it, and the audit entry holds `outsideDecision: true`.

        A manual move into an approved state from a state that is not approved must name
        the approved amount (422 `approved_amount_required`, spec 001610). The
        applicant never names one, so the rule leaves the applicant path out.

        A user never fires a branch transition directly, because that would set the vote outcome
        without a vote. Only the vote outcome fires it, through `stage_branch` with
        `manual=False`. A user does not fire an automatic transition either: the list of the
        available transitions hides it, so this gate, the list and the task list agree.

        A decision applies before the guard, so `budgetFitsApplication` checks the approved
        amount. A vote target with `gremiumSource: "budget"` and no resolvable Gremium refuses
        the application (409 `no_vote_gremium`, fail closed). A non-vote target clears the
        Gremium snapshot. The `from`-state condition of the `UPDATE` is the optimistic lock:
        when a concurrent transition has already moved `current_state_id`, the row count is 0
        and the caller gets 409.

        A non-branch exit from a vote state is a manual vote cancel. It cancels the open and
        draft votes in the same transaction. Otherwise a vote stays open and its `close()` finds
        no branch in the new state, and a draft can open later outside its vote state. A
        vote-outcome branch cancels nothing, because `close()` already closed the vote.

        The audit entry goes into the same transaction as the state change, so both stay atomic.
        It holds id references only, no PII. A note is free text, so the entry keeps only its
        presence.

        Raises:
            NotFoundError: The application or the transition does not exist (404).
            ConflictError: The state does not match, the guard fails, or another
                transition won the race (409).
            ValidationProblem: `meeting_id` does not fit the transition (422), or the
                Antrag leaves the initial state without the file that its Antragsart
                requires (422 `attachment_required`, spec 001732).
        """
        app = await self._load_app(application_id, allow_unconfirmed=allow_unconfirmed)
        transition = await self._load_transition(transition_id)

        if transition.flow_version_id != app.flow_version_id:
            raise NotFoundError("transition does not belong to this application's flow")
        if transition.from_state_id != app.current_state_id:
            raise ConflictError(
                "Transition is not available from the current state.",
                code="transition_not_available",
            )
        if manual and transition.branch is not None:
            raise ConflictError(
                "Branch transitions are fired by the vote outcome, not manually.",
                code="branch_transition_manual",
            )
        if manual and transition.automatic:
            raise ConflictError(
                "Automatic transitions are fired by the system, not manually.",
                code="automatic_transition_manual",
            )

        old_approved: Decimal | None = app.approved_amount if decision is not None else None
        if decision is not None:
            target_state = await self._load_state(transition.to_state_id)
            check_decision_target(
                target_state, was_approved=await self._is_approved_state(transition.from_state_id)
            )
            check_approved_amount(app.amount, decision.approved_amount)
            app.approved_amount = decision.approved_amount
        ctx = await flow_context.build_context(
            self.session, app, principal, manual=manual, as_applicant=as_applicant
        )
        if not eval_guard(transition.guard, ctx):
            raise ConflictError("Transition guard not satisfied.", code="guard_failed")
        if await flow_context.missing_required_file(self.session, app):
            raise ValidationProblem(
                "This Antragsart needs a file before the Antrag leaves its first state.",
                code=ATTACHMENT_REQUIRED,
                errors=[{"field": "attachments", "msg": "a file is required"}],
            )
        target = await self.session.get(State, transition.to_state_id)
        if manual and not as_applicant:
            check_amount_given(
                await self._amount_required(transition.from_state_id, target, app),
                decision,
            )
        vote_gremium = await self._entry_snapshot(app, transition.from_state_id, target)
        if meeting_id is not None:
            await self._check_agenda_meeting(
                transition, meeting_id, principal, vote_gremium=vote_gremium
            )

        from_state_id = transition.from_state_id
        to_state_id = transition.to_state_id
        result = cast(
            "CursorResult[Any]",
            await self.session.execute(
                update(Application)
                .where(
                    Application.id == app.id,
                    Application.current_state_id == from_state_id,
                    *self._budget_unchanged(app, target),
                )
                .values(current_state_id=to_state_id, vote_gremium_id=vote_gremium)
            ),
        )
        if result.rowcount != 1:
            if rollback_on_conflict:
                await self.session.rollback()
            raise ConflictError(
                "Concurrent transition detected; application state changed.",
                code="concurrent_state_change",
            )

        event = StatusEvent(
            application_id=app.id,
            from_state_id=from_state_id,
            to_state_id=to_state_id,
            transition_id=transition.id,
            actor=principal.sub,
            note=note,
            vote_id=vote_id,
            outside_decision=outside_decision,
        )
        self.session.add(event)
        await self.session.flush()
        status_event_id = event.id

        cancelled: tuple[UUID, ...] = (
            await self._cancel_votes(
                app.id,
                actor=principal.sub,
                left_state_id=from_state_id,
                entered_state_id=to_state_id,
            )
            if transition.branch is None
            else ()
        )
        replaced = await self._close_replaced(app, from_state_id, actor=principal.sub)
        cleared = await self._clear_on_leave(
            app, target, manual=manual, actor=principal.sub, status_event_id=status_event_id
        )
        if cleared is not None:
            event.cleared_decision_id = cleared.undone_id

        await AuditService(self.session).record(
            actor=principal.sub,
            action=AuditAction.STATUS_CHANGE,
            target_type="application",
            target_id=str(app.id),
            data={
                "fromStateId": str(from_state_id),
                "toStateId": str(to_state_id),
                "transitionId": str(transition.id),
                "statusEventId": str(status_event_id),
                "manual": manual,
                "hasNote": note is not None,
                **({"outsideDecision": True} if outside_decision is not None else {}),
            },
        )
        if decision is not None:
            await record_decision(
                self.session,
                app,
                decision,
                actor=principal.sub,
                decided_by=principal.sub,
                old_approved=old_approved,
                status_event_id=status_event_id,
            )
        if meeting_id is not None:
            await self._add_to_agenda_in_tx(
                app.id, meeting_id, non_public=non_public, actor=principal.sub
            )
        await emit_transition_event(
            self.session,
            app,
            transition_id=transition.id,
            status_event_id=status_event_id,
            from_state_id=from_state_id,
            to_state=target,
            note=note,
        )
        return StagedFire(
            application=app,
            transition=transition,
            to_state_id=to_state_id,
            status_event_id=status_event_id,
            agenda_added=meeting_id is not None,
            cancelled_vote_ids=(*cancelled, *replaced),
        )

    async def after_commit(self, staged: StagedFire) -> TransitionResult:
        """Run the work that follows the commit of a staged transition.

        The work is the `vote_cancelled` events and the worker actions. The actions
        are idempotent and retryable.

        When the agenda item is already in place, the method skips the `addToNextSession`
        action, so the item does not appear twice.
        """
        await self._publish_cancelled(staged.cancelled_vote_ids)
        transition = staged.transition
        app_id = staged.application.id
        configured = build_dispatched_actions(
            transition.actions,
            application_id=app_id,
            transition_id=transition.id,
            status_event_id=staged.status_event_id,
        )
        kept = (
            [a for a in configured if a.type != "addToNextSession"]
            if staged.agenda_added
            else configured
        )
        implicit = build_implicit_notifications(
            transition.actions,
            application_id=app_id,
            transition_id=transition.id,
            status_event_id=staged.status_event_id,
        )
        dispatched = [*kept, *implicit]
        await self.dispatcher.dispatch(dispatched)

        return TransitionResult(
            newStateId=staged.to_state_id,
            statusEventId=staged.status_event_id,
            dispatchedActions=[a.type for a in dispatched],
        )

    async def _check_agenda_meeting(
        self,
        transition: Transition,
        meeting_id: UUID,
        principal: Principal,
        *,
        vote_gremium: UUID | None = None,
    ) -> None:
        """Check the meeting that a manual fire picks for the agenda item.

        The Gremium of the meeting must be the explicit `gremiumId` of the
        `addToNextSession` action, or without one `vote_gremium`, the Gremium that the
        target vote state gives the application.

        The import of `Meeting` is local, because `livevote` imports the voting module, that
        imports `FlowService`, and a module-level import would create a cycle.

        Raises:
            ValidationProblem: The transition has no `addToNextSession` action, its
                target is not a vote state, or the meeting is unknown, not readable,
                not `planned` or of another Gremium (422).
        """
        from app.modules.meetings.models import Meeting
        from app.modules.meetings.rules import MeetingRules

        action = _agenda_action(transition.actions)
        gremium_id = (
            agenda_gremium_id(transition.actions)
            if action is not None and "gremiumId" in action
            else vote_gremium
        )
        if action is None or gremium_id is None:
            raise _meeting_problem("This transition does not add to an agenda.")
        to_state = await self._load_state(transition.to_state_id)
        if to_state is None or to_state.kind != "vote":
            raise _meeting_problem("The target state of this transition is no vote state.")
        try:
            await MeetingRules(self.session).assert_can_read(meeting_id, principal)
        except (NotFoundError, ForbiddenError) as exc:
            raise _meeting_problem("The meeting is unknown or not visible.") from exc
        meeting = await self.session.get(Meeting, meeting_id)
        if meeting is None or meeting.status != "planned":
            raise _meeting_problem("The meeting is not planned.")
        if meeting.gremium_id != gremium_id:
            raise _meeting_problem("The meeting belongs to another Gremium.")

    async def _add_to_agenda_in_tx(
        self, application_id: UUID, meeting_id: UUID, *, non_public: bool, actor: str
    ) -> None:
        """Add the agenda item in the open transaction. Roll back on a refusal."""
        from app.modules.meetings.agenda_service import AgendaService

        try:
            await AgendaService(self.session).add_in_tx(
                meeting_id, application_id=application_id, non_public=non_public, actor=actor
            )
        except (NotFoundError, ConflictError) as exc:
            await self.session.rollback()
            raise _meeting_problem(
                "The application cannot go on the agenda of this meeting."
            ) from exc

    async def revert_status(
        self,
        application_id: UUID,
        *,
        from_state_id: UUID,
        to_state_id: UUID,
        actor: str,
        reverted_audit_id: int,
        reverted_status_event_id: UUID | None = None,
        decision_swap: DecisionSwap | None = None,
        note: str = "revert",
        commit: bool = True,
    ) -> UUID:
        """Undo an audited status change (audit-log revert).

        The method moves the application from `to_state_id`, the target of the change
        that you undo, back to `from_state_id`. It does so only while the application
        still sits exactly in `to_state_id`. Otherwise it raises 409 `stale_revert`. That
        check also covers a flow-version switch in between, because a migrated
        application then sits in a different state row. The method writes a reversed
        `StatusEvent` without a transition and a `status_change` audit entry. That entry
        is itself revertable, which gives a redo.

        The application leaves `to_state_id`, so the method cancels its votes like a
        transition without a branch does: the open votes and the draft votes that
        do not belong to the restored state. Otherwise a vote of an undone vote state
        stays open, and every close gives 409. The method deliberately undoes no other
        side effect of the original change: a cancelled vote stays cancelled, and fired
        webhooks and mails stay sent.

        The restored state gets its vote Gremium snapshot like a transition. A restored
        vote state with `gremiumSource: "budget"` and no resolvable Gremium gives 409
        `no_vote_gremium`.

        A decision that the undone change wrote (`reverted_status_event_id`, the
        status event of that change) gives way to the decision before it. A decision
        that the undone change cleared (`StatusEvent.cleared_decision_id`, spec 003380)
        becomes valid again. When the
        undone change was itself a revert that swapped decisions (`decision_swap`, from
        its audit entry), the method swaps them back (redo). The new audit entry records
        the swap, so the chain of reverts stays consistent.

        The `UPDATE` uses optimistic locking as in `fire`: when a concurrent transition has
        already moved the state, the row count is 0 and the caller gets 409.

        `note` is the note of the new status event: `revert` for the audit-log revert,
        `vote:repeat` when a meeting repeats the vote that made the change.

        `commit=False` leaves the commit to the caller. The repeat of a meeting vote
        uses it: the move back and the open of the new vote then succeed or fail
        together, so no application stays in a vote state without a vote. The caller
        gets no `vote_cancelled` broadcast then, because the transaction is still open.

        Returns:
            The id of the new status event.
        """
        app = await self._load_app(application_id)
        if app.current_state_id != to_state_id:
            raise ConflictError(
                "A newer status change exists; revert that first.",
                code="stale_revert",
            )
        restored = await self.session.get(State, from_state_id)
        vote_gremium = await self._entry_snapshot(app, to_state_id, restored)
        result = cast(
            "CursorResult[Any]",
            await self.session.execute(
                update(Application)
                .where(
                    Application.id == app.id,
                    Application.current_state_id == to_state_id,
                    *self._budget_unchanged(app, restored),
                )
                .values(current_state_id=from_state_id, vote_gremium_id=vote_gremium)
            ),
        )
        if result.rowcount != 1:
            await self.session.rollback()
            raise ConflictError(
                "Concurrent status change detected; revert again.",
                code="stale_revert",
            )
        event = StatusEvent(
            application_id=app.id,
            from_state_id=to_state_id,
            to_state_id=from_state_id,
            transition_id=None,
            actor=actor,
            note=note,
        )
        self.session.add(event)
        await self.session.flush()
        status_event_id = event.id
        cancelled = await self._cancel_votes(
            app.id,
            actor=actor,
            left_state_id=to_state_id,
            entered_state_id=from_state_id,
        )
        if decision_swap is None and reverted_status_event_id is not None:
            decision_swap = await self._cleared_swap(reverted_status_event_id)
        swap = (
            await redo_decision_swap(self.session, app, decision_swap, actor=actor)
            if decision_swap is not None
            else await revert_decision_for_event(
                self.session, app, reverted_status_event_id, actor=actor
            )
        )
        swap_data = _swap_data(swap)
        await AuditService(self.session).record(
            actor=actor,
            action=AuditAction.STATUS_CHANGE,
            target_type="application",
            target_id=str(app.id),
            data={
                "fromStateId": str(to_state_id),
                "toStateId": str(from_state_id),
                "transitionId": None,
                "statusEventId": str(status_event_id),
                "manual": True,
                "hasNote": True,
                "reverted": True,
                "revertedAuditId": reverted_audit_id,
                **swap_data,
            },
        )
        if commit:
            await self.session.commit()
            await self._publish_cancelled(cancelled)
        return status_event_id

    async def list_states(
        self, application_id: UUID, *, allow_unconfirmed: bool = True
    ) -> list[StateOut]:
        """List all states of the own flow version of the application.

        The force-status picker uses this list. The query is scoped to
        `app.flow_version_id` and not to the active global flow. Every returned `id` is
        therefore a valid target for `force_status`. It is a state row in the same graph
        that the application lives in. A running application may sit on an older flow
        version. The order is initial-first, then by key, which keeps the list stable.
        `allow_unconfirmed` works as in `_load_app`.
        """
        app = await self._load_app(application_id, allow_unconfirmed=allow_unconfirmed)
        states = (
            (
                await self.session.execute(
                    select(State)
                    .where(State.flow_version_id == app.flow_version_id)
                    .order_by(State.is_initial.desc(), State.key)
                )
            )
            .scalars()
            .all()
        )
        return [
            StateOut(
                id=s.id,
                key=s.key,
                label=s.label_i18n,
                color=s.color,
                editAllowed=s.edit_allowed,
                kind=s.kind,
                isInitial=s.is_initial,
                isTerminal=s.is_terminal,
                isDenied=s.is_denied,
                isApproved=s.is_approved,
            )
            for s in states
        ]

    async def force_status(
        self,
        application_id: UUID,
        target_state_id: UUID,
        principal: Principal,
        *,
        reason: str,
        note: str | None = None,
        decision: DecisionIn | None = None,
        allow_unconfirmed: bool = True,
    ) -> TransitionResult:
        """Force an application directly into `target_state_id` and bypass the flow.

        A forced move into an approved state from a state that is not approved must name
        the approved amount (spec 001653), as a manual approval does (spec 001610). The
        decision counts only for an approved target; any other target drops it.

        `reason` is the key of the reason (spec 001650) and `note` the optional text.
        The status event stores both and the mark `forced`; the audit entry holds the
        key and whether a note exists, never the text.

        This is the `application.force_status` override. It uses no transition, no guard
        and no `from_state` adjacency check. It mirrors the direct state flip of
        `revert_status`: an optimistic-locked `UPDATE`, a `StatusEvent` without a
        transition, and a `status_change` audit entry marked `forced`. That audit entry
        is itself revertable. The method also cancels the open votes and the draft votes
        that do not belong to the target state, so a vote state that you leave by
        force does not hang open. It then sends `vote_cancelled` for the cancelled
        meeting votes.
        It deliberately sends no applicant notification and no task notification, and it
        fires no webhook. A manual override stays silent. `allow_unconfirmed` works as
        in `_load_app`.

        A forced vote state refuses the application without a resolvable Gremium (409
        `no_vote_gremium`), because nobody could vote on it there. The `UPDATE` uses optimistic
        locking as in `fire`. The cancel of the open votes is necessary because the `close()` of
        such a vote finds no branch in the new state, so the vote would stay open forever. The
        audit entry holds both state ids, so the audit log can revert it.

        Raises:
            NotFoundError: The target state does not belong to the flow of the
                application (404).
            ConflictError: The application has no current state, already sits in the
                target state, the target vote state has no resolvable Gremium
                (`no_vote_gremium`), or a concurrent change moved it first (409).
        """
        app = await self._load_app(application_id, allow_unconfirmed=allow_unconfirmed)
        from_state_id = app.current_state_id
        if from_state_id is None:
            raise ConflictError(
                "Application has no current state to change.", code="no_current_state"
            )
        target = await self._load_state(target_state_id)
        if target is None or target.flow_version_id != app.flow_version_id:
            raise NotFoundError("target state does not belong to this application's flow")
        if target_state_id == from_state_id:
            raise ConflictError(
                "Application is already in the target state.", code="already_in_state"
            )
        approval = decision if target.is_approved else None
        if target.is_approved:
            check_amount_given(await self._amount_required(from_state_id, target, app), approval)
        if approval is not None:
            check_approved_amount(app.amount, approval.approved_amount)
        old_approved = app.approved_amount if approval is not None else None
        vote_gremium = await self._entry_snapshot(app, from_state_id, target)
        result = cast(
            "CursorResult[Any]",
            await self.session.execute(
                update(Application)
                .where(
                    Application.id == app.id,
                    Application.current_state_id == from_state_id,
                    *self._budget_unchanged(app, target),
                )
                .values(current_state_id=target_state_id, vote_gremium_id=vote_gremium)
            ),
        )
        if result.rowcount != 1:
            await self.session.rollback()
            raise ConflictError(
                "Concurrent status change detected; try again.", code="concurrent_state_change"
            )
        event = StatusEvent(
            application_id=app.id,
            from_state_id=from_state_id,
            to_state_id=target_state_id,
            transition_id=None,
            actor=principal.sub,
            note=note,
            forced=True,
            force_reason=reason,
        )
        self.session.add(event)
        await self.session.flush()
        status_event_id = event.id
        cancelled = await self._cancel_votes(
            app.id,
            actor=principal.sub,
            left_state_id=from_state_id,
            entered_state_id=target_state_id,
        )
        cleared = await self._clear_on_leave(
            app, target, manual=True, actor=principal.sub, status_event_id=status_event_id
        )
        if cleared is not None:
            event.cleared_decision_id = cleared.undone_id
        await AuditService(self.session).record(
            actor=principal.sub,
            action=AuditAction.STATUS_CHANGE,
            target_type="application",
            target_id=str(app.id),
            data={
                "fromStateId": str(from_state_id),
                "toStateId": str(target_state_id),
                "transitionId": None,
                "statusEventId": str(status_event_id),
                "manual": True,
                "hasNote": note is not None,
                "forced": True,
                "forceReason": reason,
            },
        )
        if approval is not None:
            await record_decision(
                self.session,
                app,
                approval,
                actor=principal.sub,
                decided_by=principal.sub,
                old_approved=old_approved,
                status_event_id=status_event_id,
            )
        await self.session.commit()
        await self._publish_cancelled(cancelled)
        return TransitionResult(
            newStateId=target_state_id,
            statusEventId=status_event_id,
            dispatchedActions=[],
        )
