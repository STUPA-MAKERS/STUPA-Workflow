"""The delete of a closed vote: its successors and its application (specs 003141, 003144).

A closed vote is a decision of the Gremium. Its delete takes the decision back: an
application that the vote moved on goes back into its vote state, so the Gremium can
vote on it again. A vote that a repeat or a next Wahlgang continues stays until that
vote is gone, so the delete runs from the newest vote of a line back.
"""

from __future__ import annotations

from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.models import Application, StatusEvent
from app.modules.audit.actions import AuditAction
from app.modules.audit.models import AuditEntry
from app.modules.flow.service import FlowService
from app.modules.voting.models import Vote
from app.shared.errors import ConflictError

#: The note of the status event that moves an application back after its vote was deleted.
DELETED_NOTE = "vote:deleted"


async def refuse_successor(session: AsyncSession, vote: Vote) -> None:
    """Refuse the delete of a vote that a repeat or a next Wahlgang continues.

    A cancelled successor does not count: it decided nothing.

    Raises:
        ConflictError: A successor is not cancelled (``vote_has_successor``).
    """
    successor = await session.scalar(
        select(Vote.id)
        .where(
            or_(Vote.repeat_of_id == vote.id, Vote.parent_vote_id == vote.id),
            Vote.status != "cancelled",
        )
        .limit(1)
    )
    if successor is not None:
        raise ConflictError(
            "A repeat or a next Wahlgang continues this vote. Delete that vote first.",
            code="vote_has_successor",
        )


async def reopen_application(session: AsyncSession, vote: Vote, *, actor: str) -> bool:
    """Move the application of a deleted closed vote back into its vote state, no commit.

    The move back works like the audit-log revert of the branch event: a status event
    with the note ``vote:deleted``, a ``status_change`` audit entry, and the decision of
    the vote gives way to the decision before it. It runs only while the branch event of
    the vote is the newest status event of the application and the application still
    sits in the state that the branch entered. The caller runs it before the delete,
    because the delete clears the vote reference of the status event.

    Returns:
        True after the move back. False for a vote without an application, a vote whose
        branch did not fire, or an application that moved on by another way.
    """
    if vote.application_id is None:
        return False
    event = (
        await session.execute(
            select(StatusEvent)
            .where(StatusEvent.application_id == vote.application_id)
            .order_by(StatusEvent.at.desc())
            .limit(1)
        )
    ).scalar_one_or_none()
    current = await session.scalar(
        select(Application.current_state_id).where(Application.id == vote.application_id)
    )
    if (
        event is None
        or event.vote_id != vote.id
        or event.to_state_id != current
        or event.from_state_id is None
    ):
        return False
    audit_id = await session.scalar(
        select(AuditEntry.id)
        .where(
            AuditEntry.action == AuditAction.STATUS_CHANGE.value,
            AuditEntry.target_type == "application",
            AuditEntry.target_id == str(vote.application_id),
            AuditEntry.data["statusEventId"].astext == str(event.id),
        )
        .order_by(AuditEntry.id.desc())
        .limit(1)
    )
    if audit_id is None:
        return False
    await FlowService(session).revert_status(
        vote.application_id,
        from_state_id=event.from_state_id,
        to_state_id=event.to_state_id,
        actor=actor,
        reverted_audit_id=audit_id,
        reverted_status_event_id=event.id,
        note=DELETED_NOTE,
        commit=False,
    )
    return True
