"""The page "Veranstaltungen": the Events of the teams of the caller (spec 003027, 003442).

The list holds only the Events of the teams of the caller (spec 003026). The chip Status
holds the keys of the status list (spec 003440), so the code never names a status, and the
chip Zeitraum splits the Events by their day.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection
from dataclasses import dataclass
from datetime import date
from typing import Any

from sqlalchemy import ColumnElement, case, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.events.models import Event
from app.modules.events.rules import Period
from app.shared.search import dialect_of, trigram_rank


@dataclass(frozen=True, slots=True)
class EventFilter:
    """The filter of the page "Veranstaltungen" (spec 003440, 003442).

    Attributes:
        statuses: The keys of the picked statuses, else every status.
        period: The period, else every Event.
        team_id: The chip Team.
        series_id: The chip Reihe.
        q: The search in the number, the name and the place.
    """

    statuses: tuple[str, ...] = ()
    period: Period | None = None
    team_id: uuid.UUID | None = None
    series_id: uuid.UUID | None = None
    q: str | None = None


def _day() -> ColumnElement[date | None]:
    """The day that decides between upcoming and past: the end, else the start."""
    return func.coalesce(Event.ends_on, Event.starts_on)


def _past(today: date) -> ColumnElement[bool]:
    """Build the rule of `rules.period_of` for a past Event as SQL."""
    return func.coalesce(_day() < today, False)


def period_clause(period: Period, today: date) -> ColumnElement[bool]:
    """Build the rule of `rules.period_of` as SQL."""
    return _past(today) if period == "past" else or_(_day().is_(None), _day() >= today)


def _order(today: date) -> tuple[Any, ...]:
    """The order of the list: upcoming the earliest first, then past the newest first."""
    past = _past(today)
    return (
        past.asc(),
        case((~past, Event.starts_on)).asc().nulls_last(),
        case((~past, Event.start_time)).asc().nulls_first(),
        case((past, _day())).desc(),
    )


@dataclass(frozen=True, slots=True)
class EventListing:
    """The list of the page "Veranstaltungen", bound to an ``AsyncSession``."""

    session: AsyncSession
    today: date

    def _search(self, q: str | None) -> tuple[ColumnElement[bool], ColumnElement[Any]] | None:
        """Build the search clause and its rank, or None without a query.

        A person types the number as the page shows it, so the ``V-`` goes before the
        search reads the stored characters.
        """
        text = (q or "").strip()
        if not text:
            return None
        return trigram_rank(
            text.removeprefix("V-").removeprefix("v-") or text,
            [Event.number, Event.title, Event.place],
            dialect=dialect_of(self.session),
        )

    async def page(
        self,
        teams: Collection[uuid.UUID],
        wanted: EventFilter,
        *,
        limit: int,
        offset: int,
    ) -> tuple[list[Event], int]:
        """Return one page of the Events of ``teams`` and the total.

        An active search puts the best hit first.
        """
        if not teams:
            return [], 0
        search = self._search(wanted.q)
        optional = (
            Event.status.in_(wanted.statuses) if wanted.statuses else None,
            period_clause(wanted.period, self.today) if wanted.period is not None else None,
            Event.team_id == wanted.team_id if wanted.team_id is not None else None,
            Event.series_id == wanted.series_id if wanted.series_id is not None else None,
            search[0] if search is not None else None,
        )
        filters = [
            Event.team_id.in_(list(teams)),
            *(clause for clause in optional if clause is not None),
        ]
        total = await self.session.scalar(
            select(func.count()).select_from(select(Event.id).where(*filters).subquery())
        )
        order = (*_order(self.today), Event.created_at.desc(), Event.id)
        rows = await self.session.scalars(
            select(Event)
            .where(*filters)
            .order_by(*((search[1].desc(), *order) if search is not None else order))
            .limit(limit)
            .offset(offset)
        )
        return list(rows), total or 0
