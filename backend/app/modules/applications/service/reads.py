"""Single-application reads: detail view, pinned effective form, status timeline."""

from __future__ import annotations

from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import select

from app.modules.applications.access import EDIT_ANY_PERMISSION, Access, can_read_pii
from app.modules.applications.decision import amount_deviates, decisions_by_event
from app.modules.applications.models import (
    Applicant,
    Application,
    ApplicationBudgetSkip,
    ApplicationDecision,
    ApplicationOrderEvent,
    StatusEvent,
)
from app.modules.applications.schemas import (
    ActorOut,
    AmountChangeOut,
    ApplicationOut,
    BudgetSkipOut,
    OrderEventOut,
    OutsideDecisionOut,
    StateOut,
    TimelineDecisionOut,
    TimelineEventOut,
)
from app.modules.applications.service.service_base import ApplicationsServiceBase
from app.modules.budget.form_options import budget_field_options
from app.modules.flow.models import Transition
from app.modules.forms.schemas import EffectiveFormOut
from app.modules.forms.service import FormsService
from app.modules.teams.models import TeamMeetingSettings


class ReadOps(ApplicationsServiceBase):
    """Detail view, pinned effective form and status timeline of one application."""

    async def effective_form(
        self, application_id: UUID, *, allow_unconfirmed: bool = True
    ) -> EffectiveFormOut:
        """Build the effective form from the pinned version of the application.

        The result also holds the budget-pot fields. The detail view then renders and
        edits the same form that the server validates against. A later change of the
        active form version does not apply, because a running application keeps its
        `form_version_id`.
        """
        app = await self._get_app(application_id, allow_unconfirmed=allow_unconfirmed)
        return await FormsService(self.session, budget_field_options).get_effective_form(
            app.type_id,
            form_version_id=app.form_version_id,
        )

    async def get(
        self,
        application_id: UUID,
        *,
        include_pii: bool,
        requester_sub: str | None = None,
        requester_can_manage: bool = False,
        requester_edits_any: bool = False,
        allow_unconfirmed: bool = True,
        strip_pii_fields: bool = False,
        applicant_view: bool = False,
        magic_link_view: bool = False,
        observer: bool = False,
    ) -> ApplicationOut:
        """Read one application.

        ``include_pii`` adds the applicant block. ``strip_pii_fields`` removes the
        ``isPII`` form fields from ``data`` for a reader without the PII right.
        ``applicant_view`` and ``magic_link_view`` follow `timeline`: the capture
        block then names the Gremium instead of the capturing member.
        ``requester_edits_any`` is ``application.edit_any``: it sets ``canEdit`` and
        ``canEditLocked``, because the PATCH lifts the state lock for that holder.
        ``observer`` marks the observer view and adds the applicant name as
        ``submittedBy``.
        """
        app = await self._get_app(application_id, allow_unconfirmed=allow_unconfirmed)
        is_owner = requester_sub is not None and app.created_by == requester_sub
        can_edit = requester_can_manage or requester_edits_any or is_owner
        out = await self._to_out(
            app,
            include_pii=include_pii,
            can_edit=can_edit,
            can_edit_locked=requester_edits_any,
            is_owner=is_owner,
            strip_pii_fields=strip_pii_fields,
            applicant_view=applicant_view,
            magic_link_view=magic_link_view,
        )
        submitted_by = (
            await self.session.scalar(
                select(Applicant.name).where(Applicant.application_id == application_id)
            )
            if observer
            else None
        )
        return (
            out.model_copy(update={"observer": True, "submitted_by": submitted_by})
            if observer
            else out
        )

    async def get_for(self, access: Access) -> ApplicationOut:
        """Read one application as the reader of `access` sees it on the detail page.

        Only a principal gets the applicant block and the internal view. A reader without
        the PII right gets ``data`` without the ``isPII`` fields. An observer gets the
        observer view. The detail route and the PDF export read through this method, so
        the PDF never shows more than the page.
        """
        principal = access.principal if not access.is_observer else None
        pii = await can_read_pii(self.session, access)
        return await self.get(
            access.application_id,
            include_pii=principal is not None and pii,
            requester_sub=principal.sub if principal is not None else None,
            requester_can_manage=principal.has("application.manage")
            if principal is not None
            else False,
            requester_edits_any=principal is not None and principal.has(EDIT_ANY_PERMISSION),
            allow_unconfirmed=access.is_owning_applicant,
            strip_pii_fields=not pii,
            applicant_view=access.is_applicant_view,
            magic_link_view=access.is_owning_applicant,
            observer=access.is_observer,
        )

    async def timeline(
        self,
        application_id: UUID,
        *,
        allow_unconfirmed: bool = True,
        applicant_view: bool = False,
        magic_link_view: bool = False,
    ) -> list[TimelineEventOut]:
        """Return the status timeline, oldest event first.

        Each event carries the label of the fired transition. In the
        ``applicant_view`` the actor of every event that the applicant did not do is
        the name of the Gremium of the application. The applicant then
        never sees the name of a member. ``magic_link_view`` marks the magic-link
        reader; see `_applicant_actors` for the creator who submitted for another
        email.

        All actors resolve in one batch, because the UI must never show a raw sub or key. A vote
        close writes the note ``vote:<result>`` and the vote id. A meeting delete deletes the
        vote and clears the id: the event stays and the application keeps its status.
        """
        app = await self._get_app(application_id, allow_unconfirmed=allow_unconfirmed)
        rows = (
            await self.session.execute(
                select(StatusEvent, Transition.label_i18n)
                .outerjoin(Transition, Transition.id == StatusEvent.transition_id)
                .where(StatusEvent.application_id == application_id)
                .order_by(StatusEvent.at)
            )
        ).all()
        actors = await self._resolve_actors(
            app,
            (ev.actor for ev, _ in rows),
            applicant_view=applicant_view,
            magic_link_view=magic_link_view,
        )
        decisions = await decisions_by_event(self.session, application_id)
        names = await self._outside_names(
            [getattr(ev, "outside_decision", None) for ev, _ in rows],
            applicant_view=applicant_view,
        )
        events = [
            _event_out(
                app,
                ev,
                label,
                await self._state_out_resolved(await self._get_state(ev.to_state_id)),
                actors.get(ev.actor) if ev.actor else None,
                decisions.get(ev.id) if decisions else None,
                applicant_view=applicant_view,
                outside=_outside_out(
                    getattr(ev, "outside_decision", None), names, applicant_view=applicant_view
                ),
            )
            for ev, label in rows
        ]
        changes = await self._amount_changes(
            app, applicant_view=applicant_view, magic_link_view=magic_link_view
        )
        orders = await self._order_events(
            app, applicant_view=applicant_view, magic_link_view=magic_link_view
        )
        skips = [] if applicant_view else await self._budget_skips(app)
        return sorted([*events, *changes, *orders, *skips], key=lambda e: e.at)

    async def _budget_skips(self, app: Application) -> list[TimelineEventOut]:
        """Build the entries of the cost-centre actions that assigned nothing (spec 003287)."""
        rows = (
            await self.session.scalars(
                select(ApplicationBudgetSkip).where(ApplicationBudgetSkip.application_id == app.id)
            )
        ).all()
        if not rows or app.current_state_id is None:
            return []
        current = app.current_state_id
        state = await self._state_out_resolved(await self._get_state(current))
        actor = "system:flow"
        info = (
            await self._resolve_actors(app, [actor], applicant_view=False, magic_link_view=False)
        ).get(actor)
        return [
            TimelineEventOut(
                fromStateId=current,
                toStateId=current,
                toState=state,
                actor=info.legacy(actor) if info else actor,
                actorInfo=info,
                at=row.created_at,
                kind="budgetSkipped",
                budgetSkipped=BudgetSkipOut(action=row.action, reason=row.reason, year=row.year),
            )
            for row in rows
        ]

    async def _order_events(
        self, app: Application, *, applicant_view: bool, magic_link_view: bool
    ) -> list[TimelineEventOut]:
        """Build the entries of the Bestellungen of the Antrag (F/finance/orders/002866)."""
        rows = (
            await self.session.scalars(
                select(ApplicationOrderEvent).where(ApplicationOrderEvent.application_id == app.id)
            )
        ).all()
        if not rows or app.current_state_id is None:
            return []
        actors = await self._resolve_actors(
            app,
            (row.actor for row in rows),
            applicant_view=applicant_view,
            magic_link_view=magic_link_view,
        )
        current = app.current_state_id
        state = await self._state_out_resolved(await self._get_state(current))
        return [
            _order_event_out(current, row, state, actors.get(row.actor) if row.actor else None)
            for row in rows
        ]

    async def _outside_names(
        self, stored: list[dict[str, Any] | None], *, applicant_view: bool
    ) -> dict[str, str]:
        """Resolve the Gremium and meeting names of the outside decisions in one batch.

        The applicant view resolves no meeting, because it shows no meeting link.
        """
        from app.modules.gremien.models import Team
        from app.modules.meetings.models import Meeting

        gremium_ids = {_uuid(d.get("gremiumId")) for d in stored if d} - {None}
        meeting_ids = (
            set() if applicant_view else {_uuid(d.get("meetingId")) for d in stored if d} - {None}
        )
        gremien = (
            (
                await self.session.execute(
                    select(Team.id, Team.name)
                    .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                    .where(Team.id.in_(gremium_ids))
                )
            ).all()
            if gremium_ids
            else []
        )
        meetings = (
            (
                await self.session.execute(
                    select(Meeting.id, Meeting.title).where(Meeting.id.in_(meeting_ids))
                )
            ).all()
            if meeting_ids
            else []
        )
        return {str(i): n for i, n in [*gremien, *meetings] if n}

    async def _amount_changes(
        self, app: Application, *, applicant_view: bool, magic_link_view: bool
    ) -> list[TimelineEventOut]:
        """Build the entries of the later changes of the approval (spec 001621)."""
        from app.modules.gremien.models import Team

        rows = (
            await self.session.execute(
                select(ApplicationDecision, Team.name)
                .outerjoin(Team, Team.id == ApplicationDecision.basis_gremium_id)
                .outerjoin(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                .where(
                    ApplicationDecision.application_id == app.id,
                    ApplicationDecision.amend_reason.is_not(None),
                )
            )
        ).all()
        if not rows or app.current_state_id is None:
            return []
        actors = await self._resolve_actors(
            app,
            (row.decided_by for row, _ in rows),
            applicant_view=applicant_view,
            magic_link_view=magic_link_view,
        )
        current = app.current_state_id
        state = await self._state_out_resolved(await self._get_state(current))
        return [
            _amount_change_out(
                current,
                row,
                gremium_name,
                state,
                actors.get(row.decided_by) if row.decided_by else None,
                applicant_view=applicant_view,
            )
            for row, gremium_name in rows
        ]


def _uuid(value: object) -> UUID | None:
    """Parse a stored id; another value gives None."""
    try:
        return UUID(str(value)) if value else None
    except ValueError:
        return None


def _outside_out(
    stored: dict[str, Any] | None, names: dict[str, str], *, applicant_view: bool
) -> OutsideDecisionOut | None:
    """Build the outside decision of an event from its stored shape, or None."""
    if not stored:
        return None
    gremium_id = _uuid(stored.get("gremiumId"))
    meeting_id = None if applicant_view else _uuid(stored.get("meetingId"))
    return OutsideDecisionOut(
        result="passed" if stored.get("result") == "passed" else "failed",
        meetingDate=date.fromisoformat(str(stored.get("meetingDate"))),
        gremiumId=gremium_id,
        gremiumName=names.get(str(gremium_id)) if gremium_id else None,
        yes=stored.get("yes"),
        no=stored.get("no"),
        abstain=stored.get("abstain"),
        meetingId=meeting_id,
        meetingTitle=names.get(str(meeting_id)) if meeting_id else None,
    )


def _order_event_out(
    current: UUID, row: ApplicationOrderEvent, state: StateOut | None, info: ActorOut | None
) -> TimelineEventOut:
    """Build the timeline entry of an event of a Bestellung.

    The entry changes no state, so both state ids name the current state. The payload
    holds no price, so the applicant reads the same entry.
    """
    payload = row.payload or {}
    return TimelineEventOut(
        fromStateId=current,
        toStateId=current,
        toState=state,
        actor=info.legacy(row.actor) if info and row.actor else None,
        actorInfo=info,
        at=row.created_at,
        kind="order",
        order=OrderEventOut(
            orderId=row.order_id,
            number=str(payload.get("number") or ""),
            title=str(payload.get("title") or ""),
            change=row.kind,  # pyright: ignore[reportArgumentType]
            fromStatus=payload.get("from"),
            toStatus=payload.get("to"),
        ),
    )


def _amount_change_out(
    current: UUID,
    row: ApplicationDecision,
    gremium_name: str | None,
    state: StateOut | None,
    info: ActorOut | None,
    *,
    applicant_view: bool,
) -> TimelineEventOut:
    """Build the timeline entry of a later change of the approval.

    The entry changes no state, so both state ids name the current state.
    """
    return TimelineEventOut(
        fromStateId=current,
        toStateId=current,
        toState=state,
        actor=info.legacy(row.decided_by) if info and row.decided_by else None,
        actorInfo=info,
        at=row.decided_at,
        kind="amountChange",
        amountChange=AmountChangeOut(
            previousAmount=row.previous_amount,
            approvedAmount=row.approved_amount,
            previousConditions=row.previous_conditions,
            conditions=list(row.conditions or []),
            reason=None if applicant_view else row.amend_reason,
            decisionDate=row.basis_date,
            gremiumName=gremium_name,
        ),
    )


def _event_out(
    app: Application,
    ev: StatusEvent,
    label: dict[str, Any] | None,
    to_state: StateOut | None,
    info: ActorOut | None,
    decision: ApplicationDecision | None,
    *,
    applicant_view: bool,
    outside: OutsideDecisionOut | None = None,
) -> TimelineEventOut:
    """Build one event of the timeline from its row and its resolved parts."""
    from_vote = (ev.note or "").startswith("vote:")
    return TimelineEventOut(
        fromStateId=ev.from_state_id,
        toStateId=ev.to_state_id,
        toState=to_state,
        transitionLabel=label or None,
        actor=info.legacy(ev.actor) if info and ev.actor else None,
        actorInfo=info,
        at=ev.at,
        note=ev.note,
        voteId=None if applicant_view else ev.vote_id,
        voteDeleted=from_vote and ev.vote_id is None,
        decision=TimelineDecisionOut(
            requestedAmount=app.amount,
            approvedAmount=decision.approved_amount,
            amountDeviates=amount_deviates(app.amount, decision.approved_amount),
            conditionCount=len(decision.conditions or []),
        )
        if decision is not None
        else None,
        forced=bool(getattr(ev, "forced", False)),
        forceReason=None if applicant_view else getattr(ev, "force_reason", None),
        outsideDecision=outside,
    )
