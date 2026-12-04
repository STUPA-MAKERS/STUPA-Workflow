"""The delete of a vote: one vote, the votes of an agenda item, a meeting or a Gremium."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any
from uuid import UUID

from sqlalchemy import and_, delete, func, or_, select, update

from app.modules.applications.models import StatusEvent
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.meetings.protocol_models import ProtocolVoteRef
from app.modules.voting import election as election_mod
from app.modules.voting import held_delete
from app.modules.voting import poll as poll_mod
from app.modules.voting.models import SecretBallot, Vote, VotedMarker
from app.modules.voting.service.base import (
    VotingServiceBase,
    _refuse_open,
)
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError


class VoteDeleteOps(VotingServiceBase):
    """The delete of a vote: one vote, the votes of an agenda item, a meeting or a Gremium."""

    async def delete(
        self, vote_id: UUID, *, meeting_id: UUID, actor: str, commit: bool = True
    ) -> None:
        """Delete a meeting-bound vote and write a ``vote_delete`` audit entry.

        The method deletes only a vote of this meeting, and a ``draft``, ``cancelled``
        or ``closed`` vote (spec 003140); `_delete_one` holds the rules of a closed
        vote. An open vote is still running, so the caller cancels it first. The caller
        (router) checks the authorization and the protocol: a final protocol keeps its
        votes (spec 003142), and the router removes the callout of the vote from a
        draft before this call, so ``commit=False`` lets the router commit both.

        Raises:
            NotFoundError: The vote does not belong to this meeting.
            ConflictError: The vote is open (``vote_not_deletable``), or a rule of
                `_delete_one` refuses a closed vote.
        """
        vote = await self._get_vote(vote_id, for_update=True)
        if vote.meeting_id != meeting_id:
            raise NotFoundError(f"vote {vote_id} not found in this meeting")
        await self._delete_one(vote, actor=actor)
        if commit:
            await self.session.commit()

    async def lock_deletable(self, vote_id: UUID, *, meeting_id: UUID) -> Vote:
        """Lock a vote of this meeting before its delete and refuse an open one.

        The router calls this before it changes the protocol, so the vote row is
        locked first, as in every other path that writes a vote.

        Raises:
            NotFoundError: The vote does not belong to this meeting.
            ConflictError: The vote is open (``vote_not_deletable``).
        """
        vote = await self._get_vote(vote_id, for_update=True)
        if vote.meeting_id != meeting_id:
            raise NotFoundError(f"vote {vote_id} not found in this meeting")
        _refuse_running(vote)
        return vote

    async def _delete_one(self, vote: Vote, *, actor: str) -> None:
        """Delete one locked vote with its audit entry, without a commit.

        A closed vote is a decision (spec 003141, 003142, 003143, 003144, 003145): a repeat or a
        next
        Wahlgang that is not cancelled keeps it (``vote_has_successor``), its plan step
        opens again, its application goes back into the vote state, and the audit
        entry keeps the question, the result and the counts.

        Raises:
            ConflictError: ``vote_not_deletable``, ``vote_has_successor`` or
                ``plan_step_moved_on``.
        """
        _refuse_running(vote)
        if vote.status == "closed":
            await held_delete.refuse_successor(self.session, vote)
            await self._reopen_plan_step(vote, actor=actor)
            await held_delete.reopen_application(self.session, vote, actor=actor)
        summary = await self._closed_summary(vote) if vote.status == "closed" else {}
        await self._delete_audited(vote, actor=actor, summary=summary)

    async def _reopen_plan_step(self, vote: Vote, *, actor: str) -> None:
        """Open the plan step again that a passed plan vote passed (spec 003145)."""
        if vote.plan_version_id is None or vote.result != "passed":
            return
        from app.modules.budget.tree.service import BudgetTreeService

        await BudgetTreeService(self.session, actor=actor).reset_step_by_vote(
            vote.plan_version_id, vote.id
        )

    async def _closed_summary(self, vote: Vote) -> dict[str, Any]:
        """Return the question, the result and the counts of a closed vote (spec 003143).

        The counts are the counts per option that the close wrote, never a voter.
        """
        counts = await self._closed_counts(vote)
        return {"question": vote.question, "result": vote.result, "counts": counts}

    async def _closed_counts(self, vote: Vote) -> dict[str, Any]:
        """Return the counts per option of a closed vote, as its close counted them."""
        match vote.kind:
            case "election":
                outcome = await self._election_outcome(vote, vote.eligible_count or 0)
                return dict(outcome.display_counts())
            case poll_mod.POLL:
                return dict((await self._poll_outcome(vote)).display_counts())
            case _:
                return dict(await self._aggregate(vote, self._config(vote)))

    async def delete_for_agenda_item(
        self, agenda_item_id: UUID, *, actor: str, may_delete: bool
    ) -> list[UUID]:
        """Delete the draft and cancelled votes of an agenda item, without a commit.

        The agenda-item remove calls this first. The foreign key
        ``vote.agenda_item_id`` no longer cascades, so the remove deletes these votes
        itself, each with a ``vote_delete`` audit entry. An open or closed vote is part
        of the record of the meeting and blocks the remove.

        ``may_delete`` tells if the caller may delete a vote of the meeting. The
        agenda right alone (``protocol.write``) does not delete a vote: that needs
        ``canManageVotes``, as on ``DELETE /meetings/{id}/votes/{voteId}``.

        Returns:
            The ids of the deleted votes.

        Raises:
            ConflictError: The agenda item has an open or closed vote
                (``agenda_item_has_vote``). The method then deletes nothing.
            ForbiddenError: The agenda item has a draft or cancelled vote and
                ``may_delete`` is false. The method then deletes nothing.
        """
        rows = (
            (
                await self.session.execute(
                    select(Vote)
                    .where(Vote.agenda_item_id == agenda_item_id)
                    .order_by(Vote.created_at)
                    .with_for_update()
                )
            )
            .scalars()
            .all()
        )
        if any(vote.status in ("open", "closed") for vote in rows):
            raise ConflictError(
                "This agenda item has an open or closed vote and cannot be removed.",
                code="agenda_item_has_vote",
            )
        if rows and not may_delete:
            raise ForbiddenError(
                "This agenda item has votes. Only a person who manages the votes of "
                "the meeting can remove it."
            )
        for vote in rows:
            await self._delete_audited(vote, actor=actor)
        return [vote.id for vote in rows]

    async def delete_for_meeting(self, meeting_id: UUID, *, actor: str) -> list[UUID]:
        """Delete every vote of a meeting, in any status, without a commit.

        The meeting delete calls this under the lock of the meeting row, in its own
        transaction. The method locks the vote rows (meeting row first, vote rows
        after it). It then deletes, in this order, the protocol references, the secret
        ballots and the voted markers of these votes, clears the vote
        reference of the status events, and deletes each vote with a ``vote_delete``
        audit entry (reason ``meeting_deleted``). The foreign keys would cascade or
        set NULL too, but the explicit deletes keep the order and the audit visible.

        An application that such a vote decided keeps its status. Its status event
        keeps the note ``vote:<result>``, and the timeline shows the vote as deleted.

        The audit entries hold id references and the status only, never a voter and
        never a choice, so the delete of a secret vote reveals nothing.

        Returns:
            The ids of the deleted votes, in creation order.

        Raises:
            ConflictError: A vote of the meeting is open (``open_vote``). The method
                then deletes nothing.
        """
        rows = (
            (
                await self.session.execute(
                    select(Vote)
                    .where(Vote.meeting_id == meeting_id)
                    .order_by(Vote.created_at)
                    .with_for_update()
                )
            )
            .scalars()
            .all()
        )
        _refuse_open(rows, owner="meeting")
        return await self.delete_locked_votes(rows, actor=actor, reason="meeting_deleted")

    async def lock_for_gremium_delete(
        self, gremium_id: UUID, meeting_ids: Sequence[UUID]
    ) -> list[Vote]:
        """Lock every vote that a Gremium delete checks, without a commit.

        These are the votes of the meetings of the Gremium (``meeting_ids``) and the
        votes that hold the Gremium id in ``eligible_group`` and have no meeting, for
        example the vote of an application outside a meeting. The delete takes only
        the meeting votes along; a vote without a meeting stays, but an open one
        refuses the delete. One statement locks
        them all in id order, BEFORE the delete writes its first audit entry. The
        audit write takes the advisory lock of the audit chain, and a vote cancel or
        close locks its vote first and audits after it. A vote lock after the first
        audit entry could therefore close a deadlock cycle.

        Returns:
            The locked votes, in id order.

        Raises:
            ConflictError: One of the votes is open (``open_vote``).
        """
        rows = (
            (
                await self.session.execute(
                    select(Vote)
                    .where(
                        or_(
                            Vote.meeting_id.in_(list(meeting_ids)),
                            and_(
                                Vote.eligible_group == str(gremium_id),
                                Vote.meeting_id.is_(None),
                            ),
                        )
                    )
                    .order_by(Vote.id)
                    .with_for_update()
                    .execution_options(populate_existing=True)
                )
            )
            .scalars()
            .all()
        )
        _refuse_open(rows, owner="Gremium")
        return list(rows)

    async def delete_locked_votes(
        self, rows: Sequence[Vote], *, actor: str, reason: str
    ) -> list[UUID]:
        """Delete votes that the caller locked, with their rows, without a commit.

        The method deletes, in this order, the protocol references, the secret
        ballots and the voted markers of these votes, clears the vote
        reference of the status events, and deletes each vote with a ``vote_delete``
        audit entry with ``reason`` (``meeting_deleted``).

        Returns:
            The ids of the deleted votes, in the order of ``rows``.
        """
        ids = [vote.id for vote in rows]
        if ids:
            for model in (ProtocolVoteRef, SecretBallot, VotedMarker):
                await self.session.execute(delete(model).where(model.vote_id.in_(ids)))
            await self.session.execute(
                update(StatusEvent).where(StatusEvent.vote_id.in_(ids)).values(vote_id=None)
            )
        for vote in rows:
            await self._delete_audited(vote, actor=actor, reason=reason)
        return ids

    async def _delete_audited(
        self,
        vote: Vote,
        *,
        actor: str,
        reason: str | None = None,
        summary: dict[str, Any] | None = None,
    ) -> None:
        """Write ``vote_delete`` for a loaded vote and delete it, without a commit.

        ``reason`` names a delete that another delete caused (``meeting_deleted``).
        ``summary`` holds the question, the result and the counts of a closed vote.

        A deleted runoff releases its link, so it no longer blocks a new runoff of its
        election.
        """
        data: dict[str, Any] = {
            **self._audit_refs(vote),
            "agendaItemId": str(vote.agenda_item_id) if vote.agenda_item_id else None,
            "status": vote.status,
            **({"reason": reason} if reason is not None else {}),
            **(summary or {}),
        }
        await election_mod.release_runoff_link(self.session, vote)
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.VOTE_DELETE,
            target_type="vote",
            target_id=str(vote.id),
            data=data,
        )
        await self.session.delete(vote)
        await self.session.flush()

    async def _ballot_count(self, vote_id: UUID) -> int:
        """Count every recorded participation of a vote.

        The ``voted_marker`` rows count too. A vote splits the identity from the
        choice, so the marker is the only trace that somebody voted.
        """
        counts = [
            await self.session.scalar(
                select(func.count()).select_from(model).where(model.vote_id == vote_id)
            )
            for model in (SecretBallot, VotedMarker)
        ]
        return sum(n or 0 for n in counts)

    async def delete_standalone(self, vote_id: UUID, *, actor: str) -> None:
        """Delete a vote without a meeting: a draft, a cancelled or a closed vote.

        The rule is the same as for a meeting vote (spec 003140), and `_delete_one`
        holds the rules of a closed vote. An open vote is still running and gives 409
        ``vote_not_deletable``. A vote that belongs to a meeting is not reachable here.
        That one has its own route, ``DELETE /meetings/{id}/votes/{id}``, with the
        meeting-scoped ``canManageVotes`` check and the protocol rule (spec 003142).
        Duplicating it here would give a second, weaker path to the same row.

        The caller (router) runs the gremium-scoped manage check
        (``assert_can_manage_vote``), like open, close and cancel.

        Raises:
            NotFoundError: No vote has this id (404).
            ConflictError: The vote belongs to a meeting (``vote_meeting_bound``), it is
                open (``vote_not_deletable``), or a rule of `_delete_one` refuses it (409).
        """
        vote = await self._get_vote(vote_id, for_update=True)
        if vote.meeting_id is not None:
            raise ConflictError(
                "This vote belongs to a meeting; delete it through the meeting.",
                code="vote_meeting_bound",
            )
        await self._delete_one(vote, actor=actor)
        await self.session.commit()


def _refuse_running(vote: Vote) -> None:
    """Refuse the delete of an open vote: it is still running.

    Raises:
        ConflictError: The vote is open (``vote_not_deletable``).
    """
    if vote.status == "open":
        raise ConflictError(
            "An open vote is still running and cannot be deleted. Cancel it first.",
            code="vote_not_deletable",
        )
