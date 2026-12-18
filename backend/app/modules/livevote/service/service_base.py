"""Shared base of the `MeetingService` ops classes.

This module holds the constructor and the lookup and serialization helpers. The
permissions, votes, listing, and lifecycle concerns all use them.
"""

from __future__ import annotations

from collections.abc import Sequence
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import func, select

from app.modules.applications.models import Application
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.livevote.open_window import OpenWindow, load_meeting_settings, open_window
from app.modules.livevote.schemas import CurrentAgendaItemOut, MeetingOut, MeetingVoteOut
from app.modules.meetings import present as present_mod
from app.modules.meetings.agenda_service import agenda_order, title_of
from app.modules.meetings.keepers import KeeperSummary
from app.modules.meetings.models import Meeting, MeetingAgendaItem, MeetingGuest
from app.modules.meetings.periods import guests_may_vote, statute_rules
from app.modules.meetings.protocol_models import Protocol
from app.modules.meetings.rules import MeetingReads
from app.modules.teams.members import meeting_team
from app.modules.teams.models import TeamMeetingSettings
from app.settings import get_settings

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.modules.livevote.service.pubsub import BrokerPublisher

#: Per meeting: the number of agenda items and the current item.
AgendaSummary = tuple[int, CurrentAgendaItemOut | None]
#: Per meeting: the admitted and the pending guests.
GuestCounts = tuple[int, int]

#: The current agenda item of a meeting: its position, application and own title.
_Hit = tuple[int, UUID | None, str | None]


def _current_item(
    hit: _Hit | None, app_titles: dict[UUID, str | None]
) -> CurrentAgendaItemOut | None:
    """Describe the current agenda item; an item without an own title takes the application's."""
    match hit:
        case None:
            return None
        case (position, application_id, title):
            return CurrentAgendaItemOut(
                position=position,
                title=(
                    app_titles.get(application_id)
                    if application_id is not None and not title
                    else title
                ),
            )


def _fixed_present(meeting: Meeting) -> int | None:
    """Return the present count fixed at the close, or None while the count moves."""
    fixed: int | None = getattr(meeting, "present_count", None)
    return fixed if meeting.status == "closed" else None


class MeetingServiceBase(MeetingReads):
    """Meeting operations bound to one `AsyncSession` and an optional publisher."""

    def __init__(self, session: AsyncSession, publisher: BrokerPublisher | None = None) -> None:
        """Bind the service to a session and an optional publisher."""
        self.session = session
        self.publisher = publisher

    @staticmethod
    def _can_delete(*, can_manage: bool, final: bool, delete_final: bool) -> bool:
        """Mirror the delete gate of `LifecycleOps.check_deletable` for the read model.

        A final protocol is a signed and mailed document, so its meeting needs
        ``team.meeting.delete_final`` in the team of the meeting on top of
        ``canManage``. ``delete_final`` says if the caller holds it there, by a role
        of the team or of the root team (spec 003538).
        """
        return can_manage and (not final or delete_final)

    @staticmethod
    def _to_out(
        meeting: Meeting,
        protocol_id: UUID | None = None,
        *,
        can_manage: bool = False,
        can_edit: bool = False,
        can_write: bool = False,
        can_manage_votes: bool = False,
        can_vote: bool = False,
        can_finalize: bool = False,
        can_delete: bool = False,
        protocol_final: bool = False,
        is_protokollant: bool = False,
        protokollant_name: str | None = None,
        team_name: str | None = None,
        votes: list[MeetingVoteOut] | None = None,
        agenda: AgendaSummary = (0, None),
        keepers: KeeperSummary | None = None,
        guests: GuestCounts = (0, 0),
        guests_vote_allowed: bool = False,
        window: OpenWindow | None = None,
        seats: int = 0,
    ) -> MeetingOut:
        """Build the meeting view for one principal.

        `canControl` marks the right to run the meeting: the protocol, the agenda items and
        the status. The protokollant and the session manager hold it, and the frontend gates
        the editor on this flag. The guest columns are read with `getattr`, because a read
        model of an older caller may lack them. The join code and the open requests go to
        the meeting lead only.
        """
        periods, planned = keepers if keepers is not None else ([], None)
        return MeetingOut(
            id=meeting.id,
            teamId=meeting.team_id,
            teamName=team_name,
            title=meeting.title,
            date=meeting.date,
            startTime=meeting.start_time,
            endTime=meeting.end_time,
            startedAt=meeting.started_at,
            closedAt=meeting.closed_at,
            status=meeting.status,  # type: ignore[arg-type]
            kind=getattr(meeting, "kind", None) or "ordinary",
            location=getattr(meeting, "location", None),
            form=getattr(meeting, "form", None) or "presence",
            activeApplicationId=meeting.active_application_id,
            currentAgendaItemId=meeting.current_agenda_item_id,
            currentAgendaItem=agenda[1],
            agendaItemCount=agenda[0],
            protocolId=protocol_id,
            createdAt=meeting.created_at,
            protokollantId=meeting.protokollant_id,
            protokollantName=protokollant_name,
            isProtokollant=is_protokollant,
            canControl=can_write,
            canManage=can_manage,
            canEdit=can_manage or can_edit,
            canWrite=can_write,
            canManageVotes=can_manage_votes,
            canVote=can_vote,
            canFinalize=can_finalize,
            canDelete=can_delete,
            protocolFinal=protocol_final,
            votes=votes or [],
            keeperPeriods=periods,
            plannedHandover=planned,
            publicJoin=bool(getattr(meeting, "public_join", False)),
            guestsMode=getattr(meeting, "guests_mode", None) or "watch",
            joinCode=getattr(meeting, "join_code", None) if can_manage else None,
            admittedGuests=guests[0],
            pendingGuests=guests[1] if can_manage else 0,
            guestsVoteAllowed=guests_vote_allowed,
            repeatOfId=getattr(meeting, "repeat_of_id", None),
            presentCount=_fixed_present(meeting),
            eligibleCount=getattr(meeting, "eligible_count", None),
            presentSeats=seats,
            opensAt=window.opens_at if window is not None else None,
        )

    async def _open_windows(self, meetings: Sequence[Meeting]) -> dict[UUID, OpenWindow | None]:
        """Return the open window of each meeting.

        One read of the settings row, and none when no planned meeting has a date.
        """
        if not any(m.status == "planned" and m.date is not None for m in meetings):
            return {m.id: None for m in meetings}
        settings = await load_meeting_settings(self.session)
        tz_name = get_settings().local_timezone
        return {m.id: open_window(m, settings, tz_name) for m in meetings}

    async def _present_seats(self, meetings: Sequence[Meeting]) -> dict[UUID, int]:
        """Return per meeting the pool seats that add to the present members (spec 000946).

        A closed meeting with a fixed present count needs none, so it costs no read.
        """
        open_ids = [m.id for m in meetings if _fixed_present(m) is None]
        counts = await present_mod.present_counts(self.session, open_ids)
        return {meeting_id: here.seats for meeting_id, here in counts.items()}

    async def _guest_counts(self, meeting_ids: Sequence[UUID]) -> dict[UUID, GuestCounts]:
        """Count the admitted and the pending guests of each meeting, batched."""
        if not meeting_ids:
            return {}
        rows = (
            await self.session.execute(
                select(MeetingGuest.meeting_id, MeetingGuest.status, func.count())
                .where(
                    MeetingGuest.meeting_id.in_(list(meeting_ids)),
                    MeetingGuest.status.in_(("admitted", "pending")),
                )
                .group_by(MeetingGuest.meeting_id, MeetingGuest.status)
            )
        ).all()
        by_status = {(meeting_id, status): n for meeting_id, status, n in rows}
        return {
            meeting_id: (
                by_status.get((meeting_id, "admitted"), 0),
                by_status.get((meeting_id, "pending"), 0),
            )
            for meeting_id in dict.fromkeys(meeting_id for meeting_id, _, _ in rows)
        }

    async def _agenda_summaries(self, meetings: Sequence[Meeting]) -> dict[UUID, AgendaSummary]:
        """Count the agenda items of each meeting and describe its current item.

        Two batched queries for any number of meetings: the agenda items in agenda
        order, then the titles of the applications behind the current items. The
        position is the 1-based number of the item in the agenda order, as the agenda
        list shows it.
        """
        if not meetings:
            return {}
        rows = (
            await self.session.execute(
                select(
                    MeetingAgendaItem.meeting_id,
                    MeetingAgendaItem.id,
                    MeetingAgendaItem.application_id,
                    MeetingAgendaItem.title,
                )
                .where(MeetingAgendaItem.meeting_id.in_([m.id for m in meetings]))
                .order_by(MeetingAgendaItem.meeting_id, *agenda_order())
            )
        ).all()
        current = {m.id: m.current_agenda_item_id for m in meetings}
        by_meeting = {
            meeting_id: [row for row in rows if row[0] == meeting_id]
            for meeting_id in dict.fromkeys(row[0] for row in rows)
        }
        hits: dict[UUID, _Hit] = {
            meeting_id: (position, application_id, title)
            for meeting_id, items in by_meeting.items()
            for position, (_, item_id, application_id, title) in enumerate(items, start=1)
            if item_id == current.get(meeting_id)
        }
        app_titles = await self._application_titles(
            {app_id for _, app_id, _ in hits.values() if app_id is not None}
        )
        return {
            meeting.id: (
                len(by_meeting.get(meeting.id, ())),
                _current_item(hits.get(meeting.id), app_titles),
            )
            for meeting in meetings
        }

    async def _application_titles(self, app_ids: set[UUID]) -> dict[UUID, str | None]:
        """Return the title of each application, or nothing for no application."""
        if not app_ids:
            return {}
        rows = (
            await self.session.execute(
                select(Application.id, Application.data).where(Application.id.in_(app_ids))
            )
        ).all()
        return {app_id: title_of(data) for app_id, data in rows}

    @staticmethod
    async def _name_for(session: AsyncSession, principal_id: UUID | None) -> str | None:
        if principal_id is None:
            return None
        row = await session.get(PrincipalRow, principal_id)
        return (row.display_name or row.email) if row is not None else None

    async def guests_vote_allowed(self, team_id: UUID) -> bool:
        """Tell if admitted guests may vote (spec 000904, 000905).

        The switch of the Team is on, and the Team has no quorum or the setting
        ``guestsWatchWithQuorum`` is off.
        """
        row = await self.session.get(TeamMeetingSettings, team_id)
        switch = bool(getattr(row, "guests_may_vote", False))
        quorum = getattr(row, "quorum_percent", None)
        if not switch or quorum is None:
            return switch
        return guests_may_vote(
            switch, quorum, (await statute_rules(self.session)).guests_watch_with_quorum
        )

    async def _team_name_for(self, team_id: UUID | None) -> str | None:
        if team_id is None:
            return None
        row = await meeting_team(self.session, team_id)
        return row.name if row is not None else None

    async def _protocol_id(self, meeting_id: UUID) -> UUID | None:
        """Return the `protocol.id` for the unique `meeting_id`, or `None`."""
        return (
            await self.session.execute(select(Protocol.id).where(Protocol.meeting_id == meeting_id))
        ).scalar_one_or_none()
