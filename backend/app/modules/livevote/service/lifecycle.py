"""Meeting lifecycle: create, patch (planned to live to closed), broadcast, delete.

The status runs only forward: ``planned`` to ``live`` to ``closed``. A
repeat of the current status is a no-op. Every other change gives 409
``invalid_status_transition``. A meeting that does not take place is deleted, not
closed.

The lifecycle also drives the periods of the protocol keeper (see
``handover``): the start opens the first period, a forward move of the current
agenda item starts a planned handover, a new protokollant of a live meeting is a
handover ``now``, and the close ends the running period.
"""

from __future__ import annotations

import logging
from dataclasses import replace
from datetime import UTC, datetime
from typing import Any
from uuid import UUID

from sqlalchemy import select, update

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.policy import has_team_permission
from app.modules.auth.principal import Principal
from app.modules.livevote.guests import GuestEvents, GuestService
from app.modules.livevote.open_window import check_open, load_meeting_settings
from app.modules.livevote.repeat import first_meeting_id
from app.modules.livevote.schemas import MeetingCreate, MeetingOut, MeetingPatch
from app.modules.livevote.service.handover import HandoverOps
from app.modules.livevote.webhook_fields import emit_meeting_event
from app.modules.meetings.agenda_service import AgendaService
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.meetings.periods import statute_rules
from app.modules.meetings.present import fix_counts, present_count
from app.modules.teams.features import MEETINGS, require_active, require_on
from app.modules.teams.models import TeamMeetingSettings
from app.modules.voting.models import Vote
from app.modules.voting.schemas import VoteOut
from app.shared.errors import (
    BadRequestError,
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ValidationProblem,
)

logger = logging.getLogger(__name__)

#: The only status changes of a meeting. A repeat of the current status is a
#: no-op and not in this set.
_TRANSITIONS: frozenset[tuple[str, str]] = frozenset({("planned", "live"), ("live", "closed")})

#: The planning values that close with the meeting. The settings dialog sends each value
#: with every save, so the same value again is no change.
_CLOSED_WITH_MEETING: tuple[str, ...] = (
    "protokollant_id",
    "kind",
    "repeat_of_id",
    "public_join",
    "guests_mode",
)

#: The planning fields that MEETING_UPDATE records, as (model attribute, JSON key).
_AUDITED_FIELDS: tuple[tuple[str, str], ...] = (
    ("status", "status"),
    ("title", "title"),
    ("date", "date"),
    ("start_time", "startTime"),
    ("end_time", "endTime"),
    ("protokollant_id", "protokollantId"),
    ("kind", "kind"),
    ("repeat_of_id", "repeatOfId"),
    ("location", "location"),
    ("form", "form"),
)


def _snapshot(meeting: Meeting) -> dict[str, str | None]:
    """Return the audited planning values of a meeting as JSON-safe strings."""
    values: tuple[tuple[str, Any], ...] = tuple(
        (key, getattr(meeting, attr)) for attr, key in _AUDITED_FIELDS
    )
    return {key: None if value is None else str(value) for key, value in values}


def _apply_kind_place_form(meeting: Meeting, payload: MeetingPatch) -> None:
    """Write the kind, the place and the form that the patch sent. A null place clears it."""
    changes: dict[str, str | None] = {
        **({} if payload.kind is None else {"kind": payload.kind}),
        **(
            {"location": payload.location or None} if "location" in payload.model_fields_set else {}
        ),
        **({} if payload.form is None else {"form": payload.form}),
    }
    for attr, value in changes.items():
        setattr(meeting, attr, value)


def _merged(first: GuestEvents | None, closed: GuestEvents | None) -> GuestEvents | None:
    """Join the guest broadcasts of a patch: the close sends its own after the earlier ones."""
    match (first, closed):
        case (_, None):
            return first
        case (None, GuestEvents()):
            return closed
        case (GuestEvents(), GuestEvents()):
            return replace(closed, updated=(*first.updated, *closed.updated))


class LifecycleOps(HandoverOps):
    """Create/patch/delete meetings and broadcast state changes."""

    async def create(self, payload: MeetingCreate, principal: Principal) -> MeetingOut:
        """Create a meeting in status ``planned``.

        Only a meeting manager (``team.meeting.run``) or the holder of the global
        ``team.meeting.edit`` may create a meeting (spec 003576).

        A public meeting gets its join link at once, so the link can go into the invitation.

        The team comes from the body, so the gate of the path does not see it: a team
        with `meetings` off answers 404 to each person (spec 003534), and an archived
        team answers 409 `team_archived` (spec 003568).
        """
        await require_on(self.session, payload.team_id, MEETINGS)
        await require_active(self.session, payload.team_id)
        if not await self.can_edit_settings(payload.team_id, principal):
            raise ForbiddenError("not allowed to create meetings for this team")
        protokollant_id = await self._resolve_protokollant(payload.team_id, payload.protokollant_id)
        if payload.guests_mode == "vote":
            await self._assert_guests_vote_allowed(payload.team_id)
        guests_mode = payload.guests_mode or (
            "vote" if await self.guests_vote_allowed(payload.team_id) else "watch"
        )
        meeting = Meeting(
            team_id=payload.team_id,
            title=payload.title,
            date=payload.date,
            start_time=payload.start_time,
            end_time=payload.end_time,
            status="planned",
            kind=payload.kind,
            repeat_of_id=await first_meeting_id(
                self.session,
                kind=payload.kind,
                team_id=payload.team_id,
                first_id=payload.repeat_of_id,
                day=payload.date,
            ),
            late_excuse_days=(await load_meeting_settings(self.session)).late_excuse_days,
            location=payload.location or None,
            form=payload.form,
            created_by=principal.sub,
            protokollant_id=protokollant_id,
            public_join=payload.public_join,
            guests_mode=guests_mode,
        )
        self.session.add(meeting)
        await self.session.flush()
        if payload.public_join:
            await GuestService(self.session).ensure_code(meeting)
        await audit_record(
            self.session,
            actor=principal.sub,
            action=AuditAction.MEETING_CREATE,
            target_type="meeting",
            target_id=str(meeting.id),
            data={
                "teamId": str(meeting.team_id),
                **_snapshot(meeting),
                "publicJoin": meeting.public_join,
                "guestsMode": meeting.guests_mode,
            },
        )
        await emit_meeting_event(self.session, "meeting.created", meeting)
        await self.session.commit()
        return await self._emit(meeting, principal)

    async def _resolve_protokollant(
        self, team_id: UUID, protokollant_id: UUID | None
    ) -> UUID | None:
        """Validate the protokollant: an active member with ``team.protocol.edit``.

        The rule applies to a new assignment only. A protokollant who lost
        ``team.protocol.edit`` after the assignment can still start the meeting.
        """
        if protokollant_id is None:
            return None
        await self.check_keeper(team_id, protokollant_id)
        return protokollant_id

    async def patch(
        self, meeting_id: UUID, payload: MeetingPatch, principal: Principal
    ) -> MeetingOut:
        """Apply control and planning changes, then broadcast ``meeting_state``.

        RBAC works per field. Status and active application need ``canWrite``
        (protokollant or manager). Title, date, time and the protokollant assignment
        need ``canManage`` (meeting manager). The title can change while the meeting
        is ``planned`` or ``live``. A closed meeting keeps its title, because the
        protocol that goes out names the meeting.

        The start (``planned`` to ``live``) sets ``started_at`` once. The close (``live``
        to ``closed``) sets ``closed_at`` and cancels the draft votes of the meeting in
        the same transaction, then sends ``vote_cancelled`` after the commit. A status
        change or a planning change writes ``meeting_update``.

        ``completeAgendaItemId`` sets the done mark of the item that the room leaves,
        in the same transaction as the move ("Nächster TOP"). It needs the gate of the
        done mark (``can_mark_done``, 403) and an item of this meeting (404).

        The start opens the first keeper period, and the close ends the running
        one. A forward move of the current agenda item starts a planned handover. A
        new protokollant of a live meeting is a handover ``now``. Each handover writes
        ``protokollant_handover`` instead of a protokollant change in
        ``meeting_update``. The same protokollant again is a no-op. A new
        protokollant needs ``team.protocol.edit`` in the team (422).

        Public participation and the guest mode are planning values of the lead. A status
        change locks the meeting row. The open of a vote takes the same lock, so the
        open-vote check and the close cannot race. A move of the agenda item and a
        protokollant change can change the keeper periods, so they take the lock too, as the
        handover route does.

        The current agenda item follows the protokollant and nobody else, so a look of the
        session lead at another item does not move the beamer and the followers. The lead
        takes the minutes over first (handover) to move it.

        The status runs only forward. A repeat of the current status is a no-op. ``closed``
        is terminal, and a meeting that does not take place is deleted, not closed. A closed
        meeting keeps its protokollant, its kind and its guest settings. Its title, date,
        times, place and form stay open until the protocol is final
        (spec 000982), because the keeper finds an error in them when the
        keeper writes the protocol. The open window
        reads the stored planning before this patch changes it, so a date change in the same
        patch cannot move the window.

        On the start the router creates the protocol after this commit, and nobody takes
        minutes or votes before that. ``meeting.status`` changes only after the protokollant
        check, which keeps the change atomic: no ``live`` without a protokollant, not even
        in memory on a rejected patch. A meeting needs a protokollant before it goes live,
        because the protokollant writes the protocol that the start creates.

        The schema checks the order of the start and end time only on create. The service
        checks it only on a patch that touches a time, so a pure status or protokollant
        patch never fails on it. The same protokollant again is a no-op, so the settings
        dialog can send the value with every save; it also skips the ``team.protocol.edit``
        check of a new assignment. After the finalization the protokollant is part of the
        signed document, so the assignment is locked. A live meeting always keeps a
        protokollant.

        The close drops the planned keeper period, cancels the drafts, which can never open,
        and removes the requests that never got admitted, the guest names and every guest
        token.

        Raises:
            ConflictError: The status change is not ``planned`` to ``live`` or ``live``
                to ``closed`` (``invalid_status_transition``), the meeting still has an
                open vote on close (``open_vote``), an election waits for the lot on close
                (``lot_pending``), the start has no protokollant, the
                start is before the open window (``meeting_too_early``), the meeting
                is closed and the patch changes a value that closed with it
                (``meeting_closed``), or the protocol of the closed meeting is no longer
                a draft (``protocol_final``).
        """
        wants_public = payload.public_join is not None or payload.guests_mode is not None
        wants_manage = (
            "title" in payload.model_fields_set
            or "date" in payload.model_fields_set
            or "start_time" in payload.model_fields_set
            or "end_time" in payload.model_fields_set
            or "protokollant_id" in payload.model_fields_set
            or "kind" in payload.model_fields_set
            or "repeat_of_id" in payload.model_fields_set
            or "location" in payload.model_fields_set
            or "form" in payload.model_fields_set
            or wants_public
        )
        wants_write = payload.status is not None or payload.active_application_id is not None
        wants_now = "current_agenda_item_id" in payload.model_fields_set
        meeting = await self._get(
            meeting_id,
            for_update=(
                payload.status is not None
                or wants_now
                or "protokollant_id" in payload.model_fields_set
                or wants_public
            ),
        )
        if wants_manage and not await self.can_edit_settings(meeting.team_id, principal):
            raise ForbiddenError("only a session manager may plan this meeting")
        if wants_write and not await self.can_write(meeting, principal):
            raise ForbiddenError("not allowed to control this meeting")
        if wants_now and not await self.can_set_current_item(meeting, principal):
            raise ForbiddenError("only the protokollant may set the current agenda item")
        if wants_now and meeting.status == "closed":
            raise ConflictError(
                "the session is closed — it has no current agenda item",
                code="meeting_closed",
            )
        if wants_now and payload.current_agenda_item_id is not None:
            owner = await self.session.scalar(
                select(MeetingAgendaItem.meeting_id).where(
                    MeetingAgendaItem.id == payload.current_agenda_item_id
                )
            )
            if owner != meeting.id:
                raise NotFoundError(
                    f"agenda item {payload.current_agenda_item_id} not found in this meeting"
                )
        if payload.complete_agenda_item_id is not None and not await self.can_mark_done(
            meeting, principal
        ):
            raise ForbiddenError("not allowed to mark this agenda item as done")

        status_change = payload.status is not None and payload.status != meeting.status
        if status_change and (meeting.status, payload.status) not in _TRANSITIONS:
            raise ConflictError(
                f"a meeting cannot change from {meeting.status} to {payload.status}; "
                "the status runs planned, live, closed",
                code="invalid_status_transition",
            )
        closing = status_change and payload.status == "closed"
        if closing and await self.open_vote(meeting.id) is not None:
            raise ConflictError(
                "a vote of this meeting is still open — close or cancel it first",
                code="open_vote",
            )
        if closing and await self.lot_pending(meeting.id):
            raise ConflictError(
                "an election of this meeting ended in a tie — draw the lot first",
                code="lot_pending",
            )

        if meeting.status == "closed" and wants_manage:
            await self._assert_correction(meeting, payload)

        if (
            payload.kind is not None
            and payload.kind != meeting.kind
            and meeting.status != "planned"
        ):
            raise ConflictError(
                "the kind of a meeting changes only before the meeting starts",
                code="meeting_not_planned",
            )

        before = _snapshot(meeting)
        now = datetime.now(UTC)
        if status_change and payload.status == "live":
            window = (await self._open_windows([meeting]))[meeting.id]
            check_open(window, now=now)
        guest_events = (
            await self._apply_public(meeting, payload, principal, now) if wants_public else None
        )
        going_live = status_change and payload.status == "live"
        if payload.active_application_id is not None:
            meeting.active_application_id = payload.active_application_id
        moved_keeper = (
            await self._move_current(meeting, payload.current_agenda_item_id, principal, now)
            if wants_now
            else False
        )
        if payload.complete_agenda_item_id is not None:
            await AgendaService(self.session).set_done_in_tx(
                meeting,
                payload.complete_agenda_item_id,
                done=True,
                actor=principal.sub,
                via="next",
            )
        if payload.title is not None:
            meeting.title = payload.title
        _apply_kind_place_form(meeting, payload)
        if {"kind", "repeat_of_id"} & payload.model_fields_set:
            await self._apply_first_meeting(meeting, payload)
        if "date" in payload.model_fields_set:
            meeting.date = payload.date
        if "start_time" in payload.model_fields_set:
            meeting.start_time = payload.start_time
        if "end_time" in payload.model_fields_set:
            meeting.end_time = payload.end_time
        if (
            ("start_time" in payload.model_fields_set or "end_time" in payload.model_fields_set)
            and meeting.start_time is not None
            and meeting.end_time is not None
            and meeting.end_time <= meeting.start_time
        ):
            raise BadRequestError("endTime must be after startTime")
        switched_keeper = await self._change_protokollant(meeting, payload, principal, now)
        if going_live and meeting.protokollant_id is None:
            raise ConflictError(
                "assign a protokollant before starting the meeting",
                code="protokollant_missing",
            )
        if going_live and meeting.started_at is None:
            meeting.started_at = now
        if going_live:
            await self.open_first_period(meeting, now)
        cancelled, closed_events = (
            await self._close(meeting, principal.sub, now) if closing else ([], None)
        )
        all_guest_events = _merged(guest_events, closed_events)
        if payload.status is not None:
            meeting.status = payload.status
        await self._stamp_current(meeting, now)
        kept_keeper = (
            {"protokollantId": before["protokollantId"]} if moved_keeper or switched_keeper else {}
        )
        after = {**_snapshot(meeting), **kept_keeper}
        changes = {
            key: {"from": before[key], "to": after[key]}
            for key in after
            if before[key] != after[key]
        }
        if changes:
            await audit_record(
                self.session,
                actor=principal.sub,
                action=AuditAction.MEETING_UPDATE,
                target_type="meeting",
                target_id=str(meeting.id),
                data={"teamId": str(meeting.team_id), "changes": changes},
            )
        if going_live:
            await emit_meeting_event(self.session, "meeting.started", meeting)
        if closing:
            await emit_meeting_event(self.session, "meeting.closed", meeting)
        await self.session.flush()
        cancelled_events = await self._cancelled_events(cancelled)
        await self.session.commit()
        await self._publish_cancelled(cancelled_events)
        if all_guest_events is not None:
            await GuestService(self.session, self.publisher).publish(meeting.id, all_guest_events)
        votes = (await self._votes_for([meeting.id], principal)).get(meeting.id, [])
        out = await self._emit(meeting, principal, votes=votes)
        if self.publisher is not None:
            await self.publisher.meeting_state(out)
        return out

    async def _move_current(
        self, meeting: Meeting, item_id: UUID | None, principal: Principal, now: datetime
    ) -> bool:
        """Set the current agenda item; a forward move in a live meeting starts the plan.

        Returns:
            True when the move handed the minutes over.
        """
        old_item = meeting.current_agenda_item_id
        meeting.current_agenda_item_id = item_id
        return meeting.status == "live" and await self.activate_planned(
            meeting, old_item, item_id, principal.sub, now
        )

    async def _stamp_current(self, meeting: Meeting, now: datetime) -> None:
        """Record the start time of the current agenda item of a live meeting.

        Only the first time counts: an item that has a time keeps it, so a move back
        does not change the time of a TOP. A planned meeting records nothing, so the
        time is the one at which the meeting really reached the item. The start of the
        meeting stamps the item that was current before the start.
        """
        if meeting.status != "live" or meeting.current_agenda_item_id is None:
            return
        await self.session.execute(
            update(MeetingAgendaItem)
            .where(
                MeetingAgendaItem.id == meeting.current_agenda_item_id,
                MeetingAgendaItem.started_at.is_(None),
            )
            .values(started_at=now)
        )

    async def _change_protokollant(
        self, meeting: Meeting, payload: MeetingPatch, principal: Principal, now: datetime
    ) -> bool:
        """Apply a new protokollant of a patch: a handover ``now`` in a live meeting.

        Returns:
            True when the change handed the minutes over.
        """
        if not (
            "protokollant_id" in payload.model_fields_set
            and payload.protokollant_id != meeting.protokollant_id
        ):
            return False
        if await self._protocol_final(meeting.id):
            raise ConflictError(
                "protocol is finalized — the protokollant can no longer change",
                code="protocol_finalized",
            )
        if meeting.status == "live":
            if payload.protokollant_id is None:
                raise ConflictError(
                    "a live meeting needs a protokollant — hand the minutes over instead",
                    code="protokollant_required",
                )
            previous = meeting.protokollant_id
            await self.check_keeper(meeting.team_id, payload.protokollant_id)
            await self.switch_now(meeting, payload.protokollant_id, now)
            await self._audit_handover(
                meeting,
                principal.sub,
                mode="now",
                previous=previous,
                target=payload.protokollant_id,
            )
            return True
        meeting.protokollant_id = await self._resolve_protokollant(
            meeting.team_id, payload.protokollant_id
        )
        return False

    async def _apply_first_meeting(self, meeting: Meeting, payload: MeetingPatch) -> None:
        """Store the first meeting of a repeat meeting, or clear it for another kind.

        The kind of the patch is already on the meeting. A patch without `repeatOfId`
        keeps the stored first meeting (spec 000940).
        """
        named = "repeat_of_id" in payload.model_fields_set
        meeting.repeat_of_id = await first_meeting_id(
            self.session,
            kind=meeting.kind,
            team_id=meeting.team_id,
            first_id=payload.repeat_of_id if named else meeting.repeat_of_id,
            day=payload.date if "date" in payload.model_fields_set else meeting.date,
            meeting_id=meeting.id,
        )

    async def _close(
        self, meeting: Meeting, actor: str, now: datetime
    ) -> tuple[list[Vote], GuestEvents]:
        """Close a meeting: end the keeper periods, cancel the drafts, purge the guests.

        The voting service is imported locally, because it imports the flow engine, which
        reaches back into this module.

        Returns:
            The cancelled drafts and the guest broadcasts of the purge.
        """
        await self.close_periods(meeting, now)
        meeting.closed_at = now
        fix_counts(
            meeting,
            await present_count(self.session, meeting.id),
            await self.vote_eligible_count(meeting.team_id),
        )
        from app.modules.voting.service import VotingService

        cancelled = await VotingService(self.session).cancel_drafts_for_meeting(
            meeting.id, now=now, actor=actor
        )
        return cancelled, await GuestService(self.session).purge_on_close(meeting)

    async def _apply_public(
        self, meeting: Meeting, payload: MeetingPatch, principal: Principal, now: datetime
    ) -> GuestEvents | None:
        """Apply ``publicJoin`` and ``guestsMode`` of a patch, without a commit.

        Switching ``guestsMode`` from ``vote`` to ``watch`` is blocked while a vote with
        guests is open: the guests would lose the ballot in the middle of the vote.
        Switching ``publicJoin`` off voids the open requests and removes the admitted
        guests; their cast ballots stay counted. A change writes
        ``meeting_public_join_changed``.

        Returns:
            The guest broadcasts to send after the commit, or None without a change.

        Raises:
            ConflictError: ``guest_vote_open``.
        """
        old_public, old_mode = meeting.public_join, meeting.guests_mode
        new_public = old_public if payload.public_join is None else payload.public_join
        new_mode = await self._new_guests_mode(meeting, payload, new_public)
        if (old_public, old_mode) == (new_public, new_mode):
            return None
        if old_mode == "vote" and new_mode == "watch" and await self._guest_vote_open(meeting.id):
            raise ConflictError(
                "A vote with guests is open. Close it before the guests only watch.",
                code="guest_vote_open",
            )
        if new_mode == "vote" and old_mode != "vote":
            await self._assert_guests_vote_allowed(meeting.team_id)
        meeting.public_join = new_public
        meeting.guests_mode = new_mode
        guests = GuestService(self.session)
        if new_public:
            await guests.ensure_code(meeting)
        events = (
            await guests.switch_off(meeting, actor_sub=principal.sub, now=now)
            if old_public and not new_public
            else GuestEvents(counts=True)
        )
        await audit_record(
            self.session,
            actor=principal.sub,
            action=AuditAction.MEETING_PUBLIC_JOIN_CHANGED,
            target_type="meeting",
            target_id=str(meeting.id),
            data={
                "teamId": str(meeting.team_id),
                "publicJoin": {"from": old_public, "to": new_public},
                "guestsMode": {"from": old_mode, "to": new_mode},
            },
        )
        return events

    async def _new_guests_mode(
        self, meeting: Meeting, payload: MeetingPatch, new_public: bool
    ) -> str:
        """Return the guest mode after the patch.

        A meeting can hold the mode ``vote`` from before its Team took the ballot
        from guests. Switching public participation on without a mode then gives
        ``watch``, because the guests of this Team only watch.
        """
        if payload.guests_mode is not None:
            return payload.guests_mode
        stale = meeting.guests_mode == "vote" and new_public and not meeting.public_join
        if stale and not await self.guests_vote_allowed(meeting.team_id):
            return "watch"
        return meeting.guests_mode

    async def _assert_guests_vote_allowed(self, team_id: UUID) -> None:
        """Refuse the guest mode ``vote`` where the Team gives guests no ballot.

        While the setting ``guestsWatchWithQuorum`` is on, the guests of a Team with
        a quorum only watch (spec 000905). Every other Team follows its switch
        ``guests_may_vote`` (spec 000904).

        Raises:
            ValidationProblem: ``guests_vote_needs_no_quorum`` or ``guests_vote_off``.
        """
        row = await self.session.get(TeamMeetingSettings, team_id)
        if (
            getattr(row, "quorum_percent", None) is not None
            and (await statute_rules(self.session)).guests_watch_with_quorum
        ):
            raise ValidationProblem(
                "Guests only watch in a team with a quorum.",
                code="guests_vote_needs_no_quorum",
                errors=[{"field": "guestsMode", "msg": "the team has a quorum"}],
            )
        if not bool(getattr(row, "guests_may_vote", False)):
            raise ValidationProblem(
                "This team gives guests no ballot.",
                code="guests_vote_off",
                errors=[{"field": "guestsMode", "msg": "guest ballots are off for the team"}],
            )

    async def _guest_vote_open(self, meeting_id: UUID) -> bool:
        """Tell if the meeting has an open vote with guests."""
        found = await self.session.scalar(
            select(Vote.id)
            .where(
                Vote.meeting_id == meeting_id,
                Vote.status == "open",
                Vote.config["guestsVote"].as_boolean().is_(True),
            )
            .limit(1)
        )
        return found is not None

    async def _cancelled_events(self, votes: list[Vote]) -> list[VoteOut]:
        """Read the ``vote_cancelled`` payloads before the commit.

        The meeting close calls it before the commit, so the payloads and the
        commit see the same state.
        """
        if self.publisher is None or not votes:
            return []
        from app.modules.voting.service import VotingService

        voting = VotingService(self.session)
        return [await voting.get(vote.id) for vote in votes]

    async def _publish_cancelled(self, events: list[VoteOut]) -> None:
        """Send ``vote_cancelled`` for the drafts that a close cancelled.

        The method runs after the commit. A broker fault must not fail the committed
        change, so the method only logs it.

        A failed broadcast does not fail the close, because the broadcast is best effort.
        """
        if self.publisher is None:
            return
        for event in events:
            try:
                await self.publisher.vote_cancelled(event)
            except Exception:
                logger.warning("vote_cancelled broadcast failed (vote=%s)", event.id)

    async def broadcast_state(self, meeting_id: UUID, principal: Principal) -> None:
        """Re-send ``meeting_state`` without a state change.

        A protocol edit or an agenda-item edit calls this, so live followers reload
        the new state.
        """
        meeting = await self._get(meeting_id)
        votes = (await self._votes_for([meeting.id])).get(meeting.id, [])
        out = await self._emit(meeting, principal, votes=votes)
        if self.publisher is not None:
            await self.publisher.meeting_state(out)

    async def broadcast_agenda(self, meeting_id: UUID, item_id: UUID) -> None:
        """Send ``agenda_changed`` for one item without a state change.

        A save of the item text or of the done mark calls this. The followers then read
        the agenda only, not the meeting and the protocol as on ``meeting_state``.
        """
        if self.publisher is not None:
            await self.publisher.agenda_changed(meeting_id, item_id)

    async def _assert_correction(self, meeting: Meeting, payload: MeetingPatch) -> None:
        """Refuse a patch of a closed meeting that is no correction of its head data.

        The title, the date, the times, the place and the form of a closed meeting stay
        open until the protocol is final (spec 000982). A protocol in
        its render counts as final.

        Raises:
            ConflictError: The patch changes another planning value (``meeting_closed``),
                or the protocol is no longer a draft (``protocol_final``).
        """
        if any(
            name in payload.model_fields_set
            and getattr(payload, name) is not None
            and getattr(payload, name) != getattr(meeting, name)
            for name in _CLOSED_WITH_MEETING
        ):
            raise ConflictError(
                "the session is closed — only its title, date, times, place and form can "
                "still change",
                code="meeting_closed",
            )
        from app.modules.meetings.protocol_models import Protocol

        state = await self.session.scalar(
            select(Protocol.status).where(Protocol.meeting_id == meeting.id)
        )
        if state in ("rendering", "final"):
            raise ConflictError(
                "the protocol is final — the session can no longer change",
                code="protocol_final",
            )

    async def _protocol_final(self, meeting_id: UUID) -> bool:
        """Report whether the protocol of the meeting is final.

        The protocol model is imported locally, because ``protocol`` depends on ``livevote``
        and a module-level import would cycle.
        """
        from app.modules.meetings.protocol_models import Protocol

        status = await self.session.scalar(
            select(Protocol.status).where(Protocol.meeting_id == meeting_id)
        )
        return status == "final"

    async def delete(self, meeting_id: UUID, principal: Principal) -> None:
        """Delete a meeting.

        Only a meeting manager (``team.meeting.run``) or an admin may delete a
        meeting. The delete locks the meeting row, as the close and the vote open
        do, and then applies the rules of ``delete_locked``. The service audits
        every delete.

        The row lock serializes the delete with the vote open and the close. Without it, a
        vote could open between the check and the delete.

        Raises:
            ForbiddenError: The caller does not manage the meeting, or the protocol
                is final and the caller does not hold ``team.meeting.delete_final``
                (``meeting_finalized``).
            ConflictError: The meeting still has an open vote (``open_vote``).
        """
        meeting = await self._get(meeting_id, for_update=True)
        if not await self.can_manage(meeting.team_id, principal):
            raise ForbiddenError("not allowed to delete this meeting")
        await self.delete_locked(meeting, principal)
        await self.session.commit()

    async def delete_locked(self, meeting: Meeting, principal: Principal) -> None:
        """Delete a meeting that the caller locked, without a commit.

        The caller locks the meeting row (``SELECT … FOR UPDATE``) and checks the
        right to manage the meeting. This method applies the rules of
        ``check_deletable``, deletes every vote of the meeting in the same
        transaction, in any status (draft, cancelled, closed, secret, with guests),
        together with their ballots, secret ballots, voted markers and protocol
        references (``VotingService.delete_for_meeting``, one ``vote_delete`` per
        vote with the reason ``meeting_deleted``), and then deletes the meeting
        (``write_delete``). An application that such a vote decided keeps its
        status; its timeline shows the vote as deleted.

        The voting service is imported locally, because it imports the flow engine, which
        reaches back into this module.

        Raises:
            ForbiddenError: The protocol is final and the caller does not hold
                ``team.meeting.delete_final`` (``meeting_finalized``).
            ConflictError: The meeting still has an open vote (``open_vote``).
        """
        finalized = await self.check_deletable(meeting, principal)
        from app.modules.voting.service import VotingService

        deleted_votes = await VotingService(self.session).delete_for_meeting(
            meeting.id, actor=principal.sub
        )
        await self.write_delete(
            meeting, principal, finalized=finalized, deleted_votes=deleted_votes
        )

    async def check_deletable(self, meeting: Meeting, principal: Principal) -> bool:
        """Apply the refusal rules that every meeting delete shares, without a write.

        A meeting with a final protocol needs the global ``team.meeting.delete_final``
        permission, because the protocol is a signed and mailed document. A meeting
        with an open vote does not delete: the lead closes or cancels the vote
        first. The Team delete runs this check for all its meetings before its
        first write.

        An open vote of a deleted meeting would stay open without its meeting scope, and the
        interim counts, the present count and the delegation checks all depend on that
        scope.

        Returns:
            True when the protocol of the meeting is final.

        Raises:
            ForbiddenError: The protocol is final and the caller does not hold
                ``team.meeting.delete_final`` (``meeting_finalized``).
            ConflictError: The meeting still has an open vote (``open_vote``).
        """
        finalized = await self._protocol_final(meeting.id)
        if finalized and not await has_team_permission(
            self.session, principal, "team.meeting.delete_final", meeting.team_id
        ):
            raise ForbiddenError(
                "this meeting has a finalized protocol — deleting it requires "
                "the team.meeting.delete_final permission",
                code="meeting_finalized",
            )
        if await self.open_vote(meeting.id) is not None:
            raise ConflictError(
                "a vote of this meeting is still open — close or cancel it first",
                code="open_vote",
            )
        return finalized

    async def write_delete(
        self,
        meeting: Meeting,
        principal: Principal,
        *,
        finalized: bool,
        deleted_votes: list[UUID],
        reason: str | None = None,
    ) -> None:
        """Audit and delete a meeting whose votes are gone, without a commit.

        ``meeting_delete`` carries the number and the ids of the deleted votes,
        never a choice or a name, and ``reason`` when another delete caused this
        one (``team_deleted``). The cascade then removes the protocol, the
        agenda, the attendance, the guests and the delegations.

        The session flushes at once, because a Team delete that follows must not cascade
        over a meeting row that the session still has to delete.

        A protocol that this meeting approved loses its mark (spec 000924):
        without the meeting the mark names nothing. The import is local, because
        ``protocol`` depends on ``livevote``.
        """
        from app.modules.protocol.approval import drop_approvals_by

        data: dict[str, Any] = {
            "title": meeting.title,
            "teamId": str(meeting.team_id),
            "finalizedProtocol": finalized,
            "deletedVotes": len(deleted_votes),
            "deletedVoteIds": [str(vote_id) for vote_id in deleted_votes],
            **({} if reason is None else {"reason": reason}),
        }
        await audit_record(
            self.session,
            actor=principal.sub,
            action=AuditAction.MEETING_DELETE,
            target_type="meeting",
            target_id=str(meeting.id),
            data=data,
        )
        await drop_approvals_by(self.session, meeting.id)
        await self.session.delete(meeting)
        await self.session.flush()
