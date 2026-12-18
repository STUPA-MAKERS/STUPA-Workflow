"""The entries of the Kalender page (spec 000711).

The kinds are meetings, due cards, Events, Termine, external entries and absences.

Each kind is read under the rule of its own module, so the Kalender never shows an
entry that the list of that module does not show: the meetings through the read scope
of the meeting list (`MeetingRules.meeting_read_scope`), the cards through the board
scope of the to-dos, the Events through the teams of the caller (`events.calendar`), the
Termine through `appointments.readable`, and the external entries through the scope of
their calendar (`external`). An approved absence of an employee follows the rule of
(spec 003626) and shows only as absent (`staff.calendar`).

The filter "Nur meine" limits the cards to the assigned ones and the Termine to those
that the caller created or is invited to. The meetings, the Events and the external
entries stay: a meeting and an external entry have no person that they belong to, and an
Event belongs to each member of its team. The absences are then only the own ones.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from datetime import date, time
from typing import cast
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.principal import Principal
from app.modules.calendar import rules
from app.modules.calendar.appointments import AppointmentService, Loaded, my_answer
from app.modules.calendar.external import ExternalCalendarService, external_entry
from app.modules.calendar.models import ExternalCalendar
from app.modules.calendar.rules import Viewer
from app.modules.calendar.schemas import EntryOut, TeamRefOut
from app.modules.events.calendar import events_between
from app.modules.events.models import Event
from app.modules.meetings.models import Meeting
from app.modules.meetings.rules import MeetingRules
from app.modules.site_config.features import Feature, feature_on
from app.modules.staff.calendar import Absent, absences_between
from app.modules.teams.features import MEETINGS, on_clause
from app.modules.teams.models import Team, TeamMeetingSettings
from app.modules.todos.models import TodoBoard, TodoCard
from app.modules.todos.service import TodoService
from app.shared.search import escape_like

#: The hits of one kind that a search reads, and the hits that it returns.
PER_KIND = 20
SEARCH_LIMIT = 30


def meeting_entry(meeting: Meeting, team_name: str) -> EntryOut:
    """A dated meeting as an entry. A meeting takes one day."""
    day = cast(date, meeting.date)
    return EntryOut(
        kind="meeting",
        id=meeting.id,
        title=meeting.title,
        starts_on=day,
        ends_on=day,
        start_time=meeting.start_time,
        end_time=meeting.end_time if meeting.start_time is not None else None,
        source=team_name,
        team_ids=(meeting.team_id,),
    )


def card_entry(
    card: TodoCard, board: TodoBoard, mine: bool, team_of: Mapping[UUID, UUID]
) -> EntryOut:
    """An open card as an entry on its due date."""
    due = cast(date, card.due_date)
    return EntryOut(
        kind="card",
        id=card.id,
        title=card.title,
        starts_on=due,
        ends_on=due,
        source=board.name,
        team_ids=_board_teams(board, team_of),
        mine=mine,
    )


def event_entry(event: Event, team: str, team_of: Mapping[UUID, UUID]) -> EntryOut:
    """An Event as an entry from its start to its end, with its times (spec 003033).

    An Event without an end takes a day. An end time shows only with a start time. Each
    member of the team works on the Event, so it is ``mine``.
    """
    start = cast(date, event.starts_on)
    return EntryOut(
        kind="event",
        id=event.id,
        title=event.title,
        starts_on=start,
        ends_on=max(event.ends_on or start, start),
        start_time=event.start_time,
        end_time=event.end_time if event.start_time is not None else None,
        place=event.place,
        source=team,
        team_ids=(team_of[event.team_id],) if event.team_id in team_of else (),
        mine=True,
    )


def appointment_entry(viewer: Viewer, item: Loaded, teams: Mapping[UUID, TeamRefOut]) -> EntryOut:
    """A Termin as an entry. Its source is the first invited team by name.

    Its ``teamIds`` are the Teams of the invited inherent teams.
    """
    row = item.row
    invited = [teams[tid] for tid in item.targets.team_ids if tid in teams]
    names = sorted((t.name for t in invited), key=str.casefold)
    return EntryOut(
        kind="appointment",
        id=row.id,
        title=row.title,
        starts_on=row.starts_on,
        ends_on=row.ends_on,
        start_time=row.start_time,
        end_time=row.end_time,
        place=row.place,
        source=names[0] if names else None,
        team_ids=tuple(sorted((t.team_id for t in invited if t.team_id is not None), key=str)),
        mine=rules.is_creator(viewer, row.creator_id) or rules.is_invited(viewer, item.targets),
        my_answer=my_answer(viewer, item),
    )


def _board_teams(board: TodoBoard, team_of: Mapping[UUID, UUID]) -> tuple[UUID, ...]:
    """The Team of the own team of a board, when that team is inherent."""
    return (
        (team_of[board.team_id],) if board.team_id is not None and board.team_id in team_of else ()
    )


def by_day(entries: Sequence[EntryOut]) -> tuple[EntryOut, ...]:
    """Sort the entries by day and time. An entry without a time comes first on its day."""
    return tuple(
        sorted(
            entries,
            key=lambda e: (
                e.starts_on,
                e.start_time is not None,
                e.start_time or time.min,
                e.title,
            ),
        )
    )


def nearest(entries: Sequence[EntryOut], today: date, limit: int) -> tuple[EntryOut, ...]:
    """The hits of a search, the entry nearest to today first."""
    return tuple(
        sorted(entries, key=lambda e: (abs((e.starts_on - today).days), e.starts_on, e.title))
    )[:limit]


def absence_entry(absent: Absent) -> EntryOut:
    """An approved absence as an all-day entry with the name of the employee (spec 003626).

    The entry holds no kind and no remark, and a half day shows as a full day.
    """
    return EntryOut(
        kind="absence",
        id=absent.id,
        title=absent.name,
        starts_on=absent.first_day,
        ends_on=absent.last_day,
        mine=absent.mine,
    )


class CalendarEntries:
    """The reads of the Kalender page, bound to one session."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the reads to the session of the request."""
        self.session = session

    @property
    def appointments(self) -> AppointmentService:
        """The Termin reads on the same session."""
        return AppointmentService(self.session)

    async def _meetings(
        self,
        principal: Principal,
        *conditions: ColumnElement[bool],
        newest: bool,
        limit: int | None,
    ) -> list[EntryOut]:
        """The meetings the principal may read; none while `Sitzungen` is off."""
        if not await feature_on(self.session, Feature.MEETINGS):
            return []
        visible, delegated = await MeetingRules(self.session).meeting_read_scope(principal)
        scope = (
            ()
            if visible is None
            else (or_(Meeting.team_id.in_(visible), Meeting.id.in_(delegated)),)
        )
        rows = (
            await self.session.execute(
                select(Meeting, Team.name)
                .join(Team, Team.id == Meeting.team_id)
                .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                .where(
                    Meeting.date.is_not(None),
                    on_clause(Meeting.team_id, MEETINGS),
                    *scope,
                    *conditions,
                )
                .order_by(Meeting.date.desc() if newest else Meeting.date, Meeting.id)
                .limit(limit)
            )
        ).all()
        return [meeting_entry(meeting, name or "") for meeting, name in rows]

    async def _appointment_entries(
        self, viewer: Viewer, loaded: Sequence[Loaded]
    ) -> list[EntryOut]:
        teams = await self.appointments.invited_teams(loaded)
        return [appointment_entry(viewer, item, teams) for item in loaded]

    async def _team_of(
        self,
        boards: Sequence[TodoBoard],
        calendars: Sequence[ExternalCalendar],
        events: Sequence[Event] = (),
    ) -> Mapping[UUID, UUID]:
        """The Team of each inherent team of the boards, the calendars and the Events."""
        return await self.appointments.team_of(
            {
                *(b.team_id for b in boards if b.team_id is not None),
                *(c.team_id for c in calendars if c.team_id is not None),
                *(e.team_id for e in events),
            }
        )

    async def between(
        self, principal: Principal, start: date, end: date, *, only_mine: bool = False
    ) -> tuple[EntryOut, ...]:
        """The entries with a day in the span, both ends included, sorted by day.

        The meetings stay out while `Sitzungen` is off, the cards while `Boards` is off and
        the Events while `Veranstaltungen` is off and the absences while `Personal` is off.
        """
        viewer = await self.appointments.viewer(principal)
        todos = TodoService(self.session)
        boards_on = await feature_on(self.session, Feature.TODOS)
        meetings = await self._meetings(
            principal, Meeting.date >= start, Meeting.date <= end, newest=False, limit=None
        )
        cards = (
            await todos.calendar_due_between(principal, start=start, end=end, only_mine=only_mine)
            if boards_on
            else []
        )
        events = (
            await events_between(self.session, principal, start=start, end=end)
            if await feature_on(self.session, Feature.EVENTS)
            else []
        )
        termine = await self.appointments.between(viewer, start, end, only_mine=only_mine)
        external = await ExternalCalendarService(self.session).between(principal, start, end)
        absent = (
            await absences_between(
                self.session, principal, start=start, end=end, only_mine=only_mine
            )
            if await feature_on(self.session, Feature.STAFF)
            else []
        )
        team_of = await self._team_of(
            [b for _c, b, _m in cards], [c for _e, c in external], [e for e, _t in events]
        )
        return by_day(
            [
                *meetings,
                *(card_entry(card, board, mine, team_of) for card, board, mine in cards),
                *(event_entry(event, team, team_of) for event, team in events),
                *(await self._appointment_entries(viewer, termine)),
                *(external_entry(entry, calendar, team_of) for entry, calendar in external),
                *(absence_entry(item) for item in absent),
            ]
        )

    async def search(self, principal: Principal, q: str, today: date) -> tuple[EntryOut, ...]:
        """The entries of every month whose title holds ``q``, the nearest to today first.

        A Termin and an external entry also match by their place. A query of less than
        two characters finds nothing.
        """
        term = q.strip()
        if len(term) < 2:
            return ()
        pattern = f"%{escape_like(term)}%"
        viewer = await self.appointments.viewer(principal)
        todos = TodoService(self.session)
        meetings = await self._meetings(
            principal, Meeting.title.ilike(pattern, escape="\\"), newest=True, limit=PER_KIND
        )
        boards_on = await feature_on(self.session, Feature.TODOS)
        cards = (
            await todos.calendar_due_between(principal, pattern=pattern, limit=PER_KIND)
            if boards_on
            else []
        )
        events = (
            await events_between(self.session, principal, pattern=pattern, limit=PER_KIND)
            if await feature_on(self.session, Feature.EVENTS)
            else []
        )
        termine = await self.appointments.matching(viewer, pattern, PER_KIND)
        external = await ExternalCalendarService(self.session).matching(
            principal, pattern, PER_KIND
        )
        team_of = await self._team_of(
            [b for _c, b, _m in cards], [c for _e, c in external], [e for e, _t in events]
        )
        return nearest(
            [
                *meetings,
                *(card_entry(card, board, mine, team_of) for card, board, mine in cards),
                *(event_entry(event, team, team_of) for event, team in events),
                *(await self._appointment_entries(viewer, termine)),
                *(external_entry(entry, calendar, team_of) for entry, calendar in external),
            ],
            today,
            SEARCH_LIMIT,
        )
