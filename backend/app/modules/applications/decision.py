"""Approval with deviations: the decision on an application.

A decision holds an approved amount (NULL = as requested) and a list of conditions
(Auflagen). Two paths write it, through the one function `record_decision`:

* the close of a passed application vote that carries a proposal (`vote.proposal`),
* a manual transition into an approved state (`State.is_approved`, spec 000572) with
  a `decision` in the request; a move into an approved state from a state that is not
  approved must name the approved amount (`amount_required`, spec 001610),
* a decision made outside the platform (`app.modules.flow.outside_decision`),
* a later change of the approval (`app.modules.applications.amend`, spec 001620):
  the approved amount and the conditions; the state stays.

A manual move into a state that is not approved clears the approval
(`clear_decision`, spec 003380): no decision is valid after it.

The valid decision is the newest `application_decision` row with
`superseded_at IS NULL`. `application.approved_amount` is its denormalized copy. A new
decision supersedes the old one; nobody edits a row. An audit revert of the status
change that wrote a decision restores the decision before it
(`revert_decision_for_event`); a revert of that revert swaps them back
(`redo_decision_swap`).

Each write records `application_decision` in the audit log (amounts and counts; a
later change of the approval also the old and the new conditions, spec 001621).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID

from pydantic import Field, ValidationError, field_validator
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.models import Application, ApplicationDecision
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.teams.models import TeamMeetingSettings
from app.shared.errors import ValidationProblem
from app.shared.schemas import FrozenStrictCamelModel

if TYPE_CHECKING:
    from app.modules.flow.models import State

#: At most this many conditions, each 1 to MAX_CONDITION_LENGTH characters (trimmed).
MAX_CONDITIONS = 20
MAX_CONDITION_LENGTH = 1000
#: The largest amount of a Numeric(12, 2) column.
MAX_AMOUNT = Decimal("9999999999.99")

#: The problem codes of the 422 answers.
CODE_AMOUNT_INVALID = "approved_amount_invalid"
CODE_AMOUNT_EXCEEDS = "approved_amount_exceeds_requested"
CODE_NOT_ALLOWED = "decision_not_allowed"
CODE_AMOUNT_REQUIRED = "approved_amount_required"

_CENT = Decimal("0.01")


def clean_conditions(value: list[str]) -> list[str]:
    """Trim each condition; refuse an empty or too long one and too many (pure).

    Raises:
        ValueError: more than MAX_CONDITIONS conditions, or an empty or too long one.
    """
    if len(value) > MAX_CONDITIONS:
        raise ValueError(f"at most {MAX_CONDITIONS} conditions")
    cleaned = [text.strip() for text in value]
    if any(not text or len(text) > MAX_CONDITION_LENGTH for text in cleaned):
        raise ValueError(f"a condition holds 1 to {MAX_CONDITION_LENGTH} characters")
    return cleaned


class DecisionIn(FrozenStrictCamelModel, frozen=True):
    """A decision proposal: the approved amount and the conditions.

    The body of a vote (`proposal`) and of a manual transition (`decision`) use it.
    `approvedAmount` null means "as requested". The amount rules need the requested
    amount of the application, so `check_approved_amount` runs them in the service.
    """

    approved_amount: Decimal | None = Field(
        default=None, alias="approvedAmount", allow_inf_nan=False
    )
    conditions: list[str] = Field(default_factory=list)

    @field_validator("conditions")
    @classmethod
    def _clean_conditions(cls, value: list[str]) -> list[str]:
        """Trim each condition; refuse an empty or too long one and too many."""
        return clean_conditions(value)

    def to_json(self) -> dict[str, Any]:
        """Return the stored JSON shape (`vote.proposal`): the amount as a string."""
        return {
            "approvedAmount": None if self.approved_amount is None else str(self.approved_amount),
            "conditions": list(self.conditions),
        }

    @classmethod
    def from_stored(cls, raw: object) -> DecisionIn | None:
        """Read a stored proposal. A missing or broken value gives None."""
        if not isinstance(raw, dict):
            return None
        try:
            return cls.model_validate(raw)
        except ValidationError:
            return None


def _amount_problem(code: str, msg: str) -> ValidationProblem:
    return ValidationProblem(msg, code=code, errors=[{"field": "approvedAmount", "msg": msg}])


def check_approved_amount(
    requested: Decimal | None, approved: Decimal | None, *, allow_above: bool = False
) -> None:
    """Check the approved amount against the requested amount (pure).

    None ("as requested") always passes. Otherwise the amount must be at least 0, have
    at most two decimals and an application amount must exist. A 0 € approval is valid
    and binds nothing in the budget (spec 000253). `allow_above` admits an
    amount above the requested one: only a later change of the approved amount takes
    it, because extra costs after the approval are its main case.

    Raises:
        ValidationProblem: `approved_amount_invalid` for a bad amount or an application
            without an amount, `approved_amount_exceeds_requested` for an amount above
            the requested one (422).
    """
    if approved is None:
        return
    if (
        approved < 0
        or approved > MAX_AMOUNT
        or approved != approved.quantize(_CENT)
        or requested is None
    ):
        raise _amount_problem(
            CODE_AMOUNT_INVALID,
            "The approved amount must be at least 0 and the application needs an amount.",
        )
    if approved > requested and not allow_above:
        raise _amount_problem(
            CODE_AMOUNT_EXCEEDS, "The approved amount must not exceed the requested amount."
        )


def amount_required(*, entering: bool, was_approved: bool, requested: Decimal | None) -> bool:
    """Tell whether a move must name the approved amount (pure, spec 001610).

    `entering` tells that the target is an approved state, `was_approved` that the
    left state is one. A move into an approved state from a state that is not
    approved must name the amount, so that every approval holds the amount that a
    person or a vote confirmed. A move between two approved states must not ask
    again. An application without an amount has nothing to approve.
    """
    return entering and not was_approved and requested is not None


def required_amount_problem() -> ValidationProblem:
    """Build the 422 `approved_amount_required`."""
    return _amount_problem(CODE_AMOUNT_REQUIRED, "An approval must name the approved amount.")


def check_amount_given(required: bool, decision: DecisionIn | None) -> None:
    """Refuse a required approval without an approved amount (pure).

    Raises:
        ValidationProblem: `approved_amount_required` (422).
    """
    if required and (decision is None or decision.approved_amount is None):
        raise required_amount_problem()


def amount_deviates(requested: Decimal | None, approved: Decimal | None) -> bool:
    """Tell whether the approved amount differs from the requested one (pure)."""
    return approved is not None and approved != requested


def committed_amount(requested: Decimal | None, approved: Decimal | None) -> Decimal | None:
    """Return the amount that the budget binds: the approved, else the requested one."""
    return approved if approved is not None else requested


def not_allowed_problem(msg: str) -> ValidationProblem:
    """Build the 422 `decision_not_allowed`."""
    return ValidationProblem(msg, code=CODE_NOT_ALLOWED, errors=[{"field": "decision", "msg": msg}])


def check_decision_target(target: State | None, *, was_approved: bool = False) -> None:
    """Admit a manual decision only for a transition into an approved state (spec 000572).

    `was_approved` tells that the left state is approved. A transition between two
    approved states takes no decision, so the approval stays as it is (spec 001610).

    Raises:
        ValidationProblem: `decision_not_allowed` (422).
    """
    if target is None or not target.is_approved or was_approved:
        raise not_allowed_problem(
            "A decision is allowed only on a transition from a state that is not approved"
            " into an approved state."
        )


def _money(value: Decimal | None) -> str | None:
    return None if value is None else str(value)


async def record_decision(
    session: AsyncSession,
    app: Application,
    decision: DecisionIn,
    *,
    actor: str | None,
    decided_by: str | None,
    old_approved: Decimal | None,
    vote_id: UUID | None = None,
    status_event_id: UUID | None = None,
    now: datetime | None = None,
    amendment: Amendment | None = None,
) -> ApplicationDecision:
    """Write a decision in the open transaction (no commit).

    The method supersedes the valid decision, inserts the new row, sets
    `application.approved_amount` and records `application_decision`. The caller checks
    the amount (`check_approved_amount`) first. `old_approved` is the approved amount
    before this decision, for the audit entry (the flow sets the new amount before the
    guard runs). `amendment` marks a later change of the approval: the row then holds
    its reason, the old amount, the old conditions and the decision that allows it.

    The audit entry holds amounts and counts. Only a later change of the approval also
    holds the old and the new conditions (spec 001621); the reason never.
    """
    stamp = now or datetime.now(UTC)
    await _lock_application(session, app)
    await session.execute(
        update(ApplicationDecision)
        .where(
            ApplicationDecision.application_id == app.id,
            ApplicationDecision.superseded_at.is_(None),
        )
        .values(superseded_at=stamp)
    )
    row = ApplicationDecision(
        application_id=app.id,
        approved_amount=decision.approved_amount,
        conditions=list(decision.conditions),
        vote_id=vote_id,
        status_event_id=status_event_id,
        decided_at=stamp,
        decided_by=decided_by,
        amend_reason=None if amendment is None else amendment.reason,
        previous_amount=None if amendment is None else old_approved,
        previous_conditions=None if amendment is None else list(amendment.previous_conditions),
        basis_date=None if amendment is None else amendment.basis_date,
        basis_gremium_id=None if amendment is None else amendment.basis_gremium_id,
    )
    session.add(row)
    app.approved_amount = decision.approved_amount
    await session.flush()
    await audit_record(
        session,
        actor=actor,
        action=AuditAction.APPLICATION_DECISION,
        target_type="application",
        target_id=str(app.id),
        data={
            "applicationId": str(app.id),
            "decisionId": str(row.id),
            "requestedAmount": _money(app.amount),
            "approvedAmountOld": _money(old_approved),
            "approvedAmountNew": _money(decision.approved_amount),
            "conditionCount": len(decision.conditions),
            "voteId": None if vote_id is None else str(vote_id),
            "statusEventId": None if status_event_id is None else str(status_event_id),
            "amended": amendment is not None,
            **(
                {}
                if amendment is None
                else {
                    "conditionsOld": list(amendment.previous_conditions),
                    "conditionsNew": list(decision.conditions),
                }
            ),
        },
    )
    return row


@dataclass(frozen=True, slots=True)
class Amendment:
    """A later change of the approval: why, which decision allows it, the old conditions."""

    reason: str
    basis_date: date
    basis_gremium_id: UUID
    previous_conditions: tuple[str, ...] = ()


@dataclass(frozen=True, slots=True)
class DecisionSwap:
    """The decision ids that a status revert changed.

    `undone_id` lost its validity, `restored_id` got it back (None: no decision before).
    The reversed `status_change` audit entry stores both as `decisionUndoneId` and
    `decisionRestoredId`, so that a revert of that entry (a redo) swaps them back.
    """

    undone_id: UUID | None
    restored_id: UUID | None


async def _lock_application(session: AsyncSession, app: Application) -> None:
    """Lock the application row until the end of the transaction.

    Two concurrent decision writes on one application then run one after the other,
    and the second one sees and supersedes the first one.
    """
    await session.execute(select(Application.id).where(Application.id == app.id).with_for_update())


async def _swap(
    session: AsyncSession,
    app: Application,
    undone: ApplicationDecision | None,
    restored: ApplicationDecision | None,
    *,
    actor: str | None,
    status_event_id: UUID | None,
    stamp: datetime,
) -> DecisionSwap:
    """Make `restored` the valid decision instead of `undone` and audit it (no commit).

    The function flushes the supersede first, because the partial unique index allows only
    one valid row.
    """
    old_approved = app.approved_amount
    if undone is not None:
        undone.superseded_at = stamp
        await session.flush()
    restored_amount = None if restored is None else restored.approved_amount
    if restored is not None:
        restored.superseded_at = None
    app.approved_amount = restored_amount
    await session.flush()
    swap = DecisionSwap(
        undone_id=None if undone is None else undone.id,
        restored_id=None if restored is None else restored.id,
    )
    await audit_record(
        session,
        actor=actor,
        action=AuditAction.APPLICATION_DECISION,
        target_type="application",
        target_id=str(app.id),
        data={
            "applicationId": str(app.id),
            "decisionId": None if swap.undone_id is None else str(swap.undone_id),
            "restoredDecisionId": None if swap.restored_id is None else str(swap.restored_id),
            "requestedAmount": _money(app.amount),
            "approvedAmountOld": _money(old_approved),
            "approvedAmountNew": _money(restored_amount),
            "conditionCount": 0 if restored is None else len(restored.conditions or []),
            "statusEventId": None if status_event_id is None else str(status_event_id),
            "reverted": True,
        },
    )
    return swap


async def revert_decision_for_event(
    session: AsyncSession,
    app: Application,
    status_event_id: UUID | None,
    *,
    actor: str | None,
    now: datetime | None = None,
) -> DecisionSwap | None:
    """Undo the decision that a reverted status change wrote (no commit).

    The method acts only while that decision is still the valid one. It supersedes the
    decision, makes the decision it superseded valid again (the row whose
    `superseded_at` is the `decided_at` of the undone one), restores
    `application.approved_amount` and records `application_decision` with
    `reverted: true`.

    Returns:
        The swapped decision ids, or None (nothing to undo).
    """
    if status_event_id is None:
        return None
    await _lock_application(session, app)
    undone = (
        await session.execute(
            select(ApplicationDecision).where(
                ApplicationDecision.application_id == app.id,
                ApplicationDecision.status_event_id == status_event_id,
                ApplicationDecision.superseded_at.is_(None),
            )
        )
    ).scalar_one_or_none()
    if undone is None:
        return None
    previous = (
        await session.execute(
            select(ApplicationDecision)
            .where(
                ApplicationDecision.application_id == app.id,
                ApplicationDecision.id != undone.id,
                ApplicationDecision.superseded_at == undone.decided_at,
            )
            .order_by(ApplicationDecision.decided_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    return await _swap(
        session,
        app,
        undone,
        previous,
        actor=actor,
        status_event_id=status_event_id,
        stamp=now or datetime.now(UTC),
    )


async def clear_decision(
    session: AsyncSession,
    app: Application,
    *,
    actor: str | None,
    status_event_id: UUID,
    now: datetime | None = None,
) -> DecisionSwap | None:
    """Clear the approval of an application that left the approved states (no commit).

    A manual move into a state that is not approved (spec 003380) supersedes the valid
    decision and empties `application.approved_amount`; no decision is valid after it.
    The caller names the cleared decision in the status event of the move
    (`StatusEvent.cleared_decision_id`), so that a revert of the move makes the decision
    valid again (`redo_decision_swap`).

    Returns:
        The swap (`undone_id` = the cleared decision, `restored_id` = None), or None when
        nothing was approved.
    """
    await _lock_application(session, app)
    current = await valid_decision(session, app.id)
    if current is None and app.approved_amount is None:
        return None
    return await _swap(
        session,
        app,
        current,
        None,
        actor=actor,
        status_event_id=status_event_id,
        stamp=now or datetime.now(UTC),
    )


async def redo_decision_swap(
    session: AsyncSession,
    app: Application,
    swap: DecisionSwap,
    *,
    actor: str | None,
    now: datetime | None = None,
) -> DecisionSwap | None:
    """Swap back the decisions of a reverted status revert (a redo, no commit).

    `swap` is the swap that the reverted entry recorded. The method makes
    `swap.undone_id` valid again and supersedes `swap.restored_id`. It acts only while
    `swap.restored_id` is still the valid decision (None: no valid decision); a newer
    decision in between stays.

    Returns:
        The new swap (the reverse of `swap`), or None (nothing changed).
    """
    await _lock_application(session, app)
    current = await valid_decision(session, app.id)
    if (None if current is None else current.id) != swap.restored_id:
        return None
    again = (
        await session.get(ApplicationDecision, swap.undone_id)
        if swap.undone_id is not None
        else None
    )
    if swap.undone_id is not None and (again is None or again.application_id != app.id):
        return None
    return await _swap(
        session,
        app,
        current,
        again,
        actor=actor,
        status_event_id=None,
        stamp=now or datetime.now(UTC),
    )


async def valid_decision(session: AsyncSession, application_id: UUID) -> ApplicationDecision | None:
    """Return the valid decision of an application, or None."""
    return (
        await session.execute(
            select(ApplicationDecision)
            .where(
                ApplicationDecision.application_id == application_id,
                ApplicationDecision.superseded_at.is_(None),
            )
            .order_by(ApplicationDecision.decided_at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()


async def decisions_by_event(
    session: AsyncSession, application_id: UUID
) -> dict[UUID, ApplicationDecision]:
    """Map each status event of an application to the decision it wrote."""
    rows = await session.scalars(
        select(ApplicationDecision).where(
            ApplicationDecision.application_id == application_id,
            ApplicationDecision.status_event_id.is_not(None),
        )
    )
    return {row.status_event_id: row for row in rows if row.status_event_id is not None}


@dataclass(frozen=True, slots=True)
class DecisionSource:
    """Where a decision came from: the Team, the meeting and the agenda number."""

    gremium_name: str | None = None
    meeting_title: str | None = None
    agenda_position: int | None = None


async def decision_source(
    session: AsyncSession, app: Application, row: ApplicationDecision
) -> DecisionSource:
    """Resolve the Team, the meeting title and the TOP number of a decision.

    A vote decision names the Gremium of its meeting (else of `eligible_group`), the
    meeting title and the 1-based number of its agenda item. A changed approved amount
    names the Gremium of the decision that allows the change. A manual decision names
    the Gremium of the application.
    """
    from app.modules.gremien.models import Team
    from app.modules.meetings.models import Meeting
    from app.modules.voting.models import Vote

    vote = await session.get(Vote, row.vote_id) if row.vote_id is not None else None
    meeting = (
        await session.get(Meeting, vote.meeting_id)
        if vote is not None and vote.meeting_id
        else None
    )
    gremium_id = (
        row.basis_gremium_id
        if row.basis_gremium_id is not None
        else app.gremium_id
        if vote is None
        else meeting.gremium_id
        if meeting is not None
        else _uuid_or_none(vote.eligible_group)
    )
    position = (
        await _agenda_position(session, vote.meeting_id, vote.agenda_item_id)
        if vote is not None and vote.agenda_item_id is not None and vote.meeting_id is not None
        else None
    )
    name = (
        await session.scalar(
            select(Team.name)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .where(Team.id == gremium_id)
        )
        if gremium_id is not None
        else None
    )
    return DecisionSource(
        gremium_name=name,
        meeting_title=meeting.title if meeting is not None else None,
        agenda_position=position,
    )


def _uuid_or_none(value: str) -> UUID | None:
    """Parse a stored group value as a Gremium id; another value or a NULL gives None."""
    try:
        return UUID(value)
    except (TypeError, ValueError):
        return None


async def _agenda_position(
    session: AsyncSession, meeting_id: UUID, agenda_item_id: UUID
) -> int | None:
    """Return the 1-based number of an agenda item in its meeting, or None."""
    from app.modules.meetings.agenda_service import agenda_order
    from app.modules.meetings.models import MeetingAgendaItem

    number = func.row_number().over(order_by=list(agenda_order())).label("n")
    ranked = (
        select(MeetingAgendaItem.id.label("item_id"), number)
        .where(MeetingAgendaItem.meeting_id == meeting_id)
        .subquery()
    )
    found = await session.scalar(select(ranked.c.n).where(ranked.c.item_id == agenda_item_id))
    return int(found) if found is not None else None
