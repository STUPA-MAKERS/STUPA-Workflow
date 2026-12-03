"""The periods of the Geschäftsordnung (spec 000917).

The one row of ``meeting_settings`` holds them. An admin with ``admin.deadlines``
changes them (``GET/PUT /admin/meeting-periods``). The meeting form reads the two
invitation periods with ``GET /committees/{id}/meeting-defaults``.

- ``inviteDaysOrdinary`` and ``inviteDaysExtraordinary``: the invitation period of a
  meeting, in days. Only an ``ordinary`` meeting has the first one.
- ``lateExcuseDays``: the days after the close in which a member can still give an excuse.
- ``absenceLimit``: the number of unexcused absences in one term that ends a Mandat.
- ``circularMinDays``: the least number of days of an Umlaufverfahren.
- ``termStartMonth``: the month on whose first day a term (Amtszeit) starts.

The same row holds the rules of the statute (spec 003285): ``planVoteRule``,
``circularVoteRule``, ``guestsWatchWithQuorum`` and ``attendanceKinds``. The page and
the route of the periods edit them too. ``statute_rules`` reads them for the vote of a
plan, the Umlaufverfahren, the guest mode and the attendance.

A changed period does not reach a started case (spec 000942). A
meeting keeps ``lateExcuseDays`` of the time it was made (``meeting.late_excuse_days``),
because this period is the only one that a stored meeting reads again: the invitation
periods give only a warning in the meeting form, and an Umlaufverfahren checks
``circularMinDays`` only at its open and takes no change of its end after that.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from typing import Any, cast

from sqlalchemy import Boolean, ColumnElement, func, literal, select
from sqlalchemy import cast as sql_cast
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.meetings.models import (
    DEFAULT_ATTENDANCE_KINDS,
    DEFAULT_CIRCULAR_VOTE_RULE,
    DEFAULT_GUESTS_WATCH_WITH_QUORUM,
    DEFAULT_LATE_EXCUSE_DAYS,
    DEFAULT_PLAN_VOTE_RULE,
    Meeting,
    MeetingSettings,
)
from app.shared.config_schemas import MajorityRule

#: The periods of the settings row, as (model attribute, JSON key).
PERIOD_FIELDS: tuple[tuple[str, str], ...] = (
    ("invite_days_ordinary", "inviteDaysOrdinary"),
    ("invite_days_extraordinary", "inviteDaysExtraordinary"),
    ("late_excuse_days", "lateExcuseDays"),
    ("absence_limit", "absenceLimit"),
    ("circular_min_days", "circularMinDays"),
    ("term_start_month", "termStartMonth"),
    ("plan_vote_rule", "planVoteRule"),
    ("circular_vote_rule", "circularVoteRule"),
    ("guests_watch_with_quorum", "guestsWatchWithQuorum"),
    ("attendance_kinds", "attendanceKinds"),
)



def periods(row: MeetingSettings) -> dict[str, Any]:
    """Return the periods of the settings row by their JSON keys."""
    return {key: getattr(row, attr) for attr, key in PERIOD_FIELDS}


def term_start(today: date, start_month: int) -> date:
    """Return the first day of the term that holds ``today``.

    A term starts on the first day of ``start_month`` and runs one year.
    """
    year = today.year if today.month >= start_month else today.year - 1
    return date(year, start_month, 1)


def term_end(start: date) -> date:
    """Return the first day after the term that starts on ``start``."""
    return date(start.year + 1, start.month, 1)


def kept_late_excuse_days(kept: int | None, current: int | None) -> int:
    """Return the late-excuse period of one meeting, in days.

    ``kept`` is the value that the meeting stored when it was made. A meeting from
    before the column has none and takes ``current``, the value of the settings row; a
    database without this row takes the default.
    """
    if kept is not None:
        return kept
    return DEFAULT_LATE_EXCUSE_DAYS if current is None else int(current)


@dataclass(frozen=True)
class StatuteRules:
    """The rules of the statute in the meeting settings (spec 003285)."""

    plan_vote_rule: MajorityRule = DEFAULT_PLAN_VOTE_RULE
    circular_vote_rule: MajorityRule = DEFAULT_CIRCULAR_VOTE_RULE
    guests_watch_with_quorum: bool = DEFAULT_GUESTS_WATCH_WITH_QUORUM
    attendance_kinds: tuple[str, ...] = DEFAULT_ATTENDANCE_KINDS


async def statute_rules(session: AsyncSession) -> StatuteRules:
    """Return the rules of the statute; a database without the settings row has the start values."""
    row = await session.scalar(select(MeetingSettings).where(MeetingSettings.id == 1))
    if not isinstance(row, MeetingSettings):
        return StatuteRules()
    return StatuteRules(
        plan_vote_rule=cast("MajorityRule", row.plan_vote_rule or DEFAULT_PLAN_VOTE_RULE),
        circular_vote_rule=cast(
            "MajorityRule", row.circular_vote_rule or DEFAULT_CIRCULAR_VOTE_RULE
        ),
        guests_watch_with_quorum=bool(row.guests_watch_with_quorum),
        attendance_kinds=tuple(row.attendance_kinds or DEFAULT_ATTENDANCE_KINDS),
    )


def guests_may_vote(switch: bool, quorum_percent: int | None, watch_with_quorum: bool) -> bool:
    """Tell if the guests of a Gremium may vote (spec 000904, 000905).

    The switch ``guests_may_vote`` of the Gremium must be on. A Gremium with a quorum
    gives guests a ballot only while ``guestsWatchWithQuorum`` is off.
    """
    return switch and (quorum_percent is None or not watch_with_quorum)


def counted_kind() -> ColumnElement[bool]:
    """Return the condition that a meeting has a kind of ``attendanceKinds`` (spec 003285).

    The condition reads the setting in the same query: the attendance view, the
    absence count and the export filter by it without a read of their own. A database
    without the settings row counts the ordinary meetings.
    """
    stored = (
        select(MeetingSettings.attendance_kinds)
        .where(MeetingSettings.id == 1)
        .scalar_subquery()
    )
    kinds = func.coalesce(stored, sql_cast(literal('["ordinary"]'), JSONB))
    return kinds.op("?", return_type=Boolean)(Meeting.kind)
