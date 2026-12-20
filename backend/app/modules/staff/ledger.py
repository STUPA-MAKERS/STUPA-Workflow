"""The sums of one employment from its stored rows (spec 003607, 003616, 003618).

:func:`load` reads every row of one employment once. The :class:`Ledger` it returns
answers the days, the time credit and the remaining vacation without a second read.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from itertools import groupby
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.staff import rules
from app.modules.staff.models import (
    StaffAbsence,
    StaffAbsenceKind,
    StaffCorrection,
    StaffEmployment,
    StaffEntitlement,
    StaffFreeDay,
    StaffStartValue,
    StaffTimeEntry,
    StaffValueSet,
)

APPROVED = "approved"
REQUESTED = "requested"


@dataclass(frozen=True, slots=True)
class DaySum:
    """The sums and the marks of one day."""

    day: date
    soll: int
    ist: int
    marks: frozenset[rules.Mark]

    @property
    def difference(self) -> int:
        """Return the IST less the SOLL."""
        return self.ist - self.soll


@dataclass(frozen=True, slots=True)
class Vacation:
    """The vacation of one calendar year in days (spec 003616)."""

    carry_over: Decimal
    entitlement: Decimal
    used: Decimal
    corrections: Decimal
    proposal: bool

    @property
    def remaining(self) -> Decimal:
        """Return the days that are left."""
        return self.carry_over + self.entitlement - self.used + self.corrections

    @property
    def carry_over_left(self) -> Decimal:
        """Return the part of the carry-over that is left: a day lowers it first."""
        return max(min(self.carry_over - self.used, self.remaining), Decimal(0))


@dataclass(frozen=True, slots=True)
class Ledger:
    """Every row of one employment that the sums need."""

    row: StaffEmployment
    employment: rules.Employment
    free: Mapping[date, bool]
    limits: rules.Limits
    entries: Sequence[StaffTimeEntry]
    absences: Sequence[StaffAbsence]
    kinds: Mapping[UUID, StaffAbsenceKind]
    starts: Sequence[StaffStartValue]
    corrections: Sequence[StaffCorrection]
    entitlements: Mapping[int, Decimal]
    free_names: Mapping[date, str] = field(default_factory=dict)
    _works: dict[date, list[rules.Work]] = field(default_factory=dict)
    _spans: list[rules.Span] = field(default_factory=list)

    def __post_init__(self) -> None:
        """Index the ended entries by day and turn the approved absences into spans."""
        ended = sorted((e for e in self.entries if e.ends_at is not None), key=lambda e: e.day)
        object.__setattr__(
            self,
            "_works",
            {
                day: [
                    rules.Work(
                        int(((e.ends_at or e.begins_at) - e.begins_at).total_seconds() // 60),
                        e.break_minutes,
                        e.auto_end,
                    )
                    for e in group
                ]
                for day, group in groupby(ended, key=lambda e: e.day)
            },
        )
        object.__setattr__(
            self, "_spans", [self.span(a) for a in self.absences if a.state == APPROVED]
        )

    def span(self, absence: StaffAbsence) -> rules.Span:
        """Return the span of an absence with the effect of its kind."""
        return rules.Span(
            absence.first_day,
            absence.last_day,
            absence.first_half,
            absence.last_half,
            rules.Effect(self.kinds[absence.kind_id].effect),
            absence.certificate,
        )

    def day(self, day: date) -> DaySum:
        """Return the sums of one day."""
        soll = rules.soll_of(self.employment, day, self.free)
        works = self._works.get(day, [])
        spans = [s for s in self._spans if s.part(day) > 0]
        return DaySum(
            day,
            soll,
            rules.ist_of(soll, day, works, spans),
            rules.marks_of(works, self.limits),
        )

    def days(self, first: date, last: date) -> list[DaySum]:
        """Return the sums of each day from ``first`` to ``last``."""
        return [self.day(d) for d in rules.days_of(first, last)] if last >= first else []

    def _start(self, day: date) -> StaffStartValue | None:
        found = [s for s in self.starts if s.on_date <= day]
        return max(found, key=lambda s: s.on_date) if found else None

    def credit(self, day: date) -> int:
        """Return the time credit at the end of ``day`` in minutes (spec 003607)."""
        start = self._start(day)
        first = start.on_date if start else self.row.starts_on
        return (
            (start.credit_minutes if start else 0)
            + sum(d.difference for d in self.days(first, day))
            + sum(c.credit_minutes for c in self.corrections if first <= c.on_date <= day)
        )

    def entitlement(self, year: int) -> tuple[Decimal, bool]:
        """Return the entitlement of a year and whether it is still a proposal."""
        if year in self.entitlements:
            return self.entitlements[year], False
        proposal = rules.entitlement_proposal(self.employment, year)
        if proposal is not None:
            return proposal, True
        values = self.employment.values(date(year, 12, 31))
        return (values.vacation_days if values else Decimal(0)), False

    def vacation(self, year: int, until: date | None = None) -> Vacation:
        """Return the vacation of ``year``, with the days used up to ``until``."""
        end = until or date(year, 12, 31)
        start = self._start(end)
        first_year = start.on_date.year if start else self.row.starts_on.year
        if year < first_year:
            return Vacation(Decimal(0), Decimal(0), Decimal(0), Decimal(0), proposal=False)
        carry, entitlement, proposal, first = (
            (start.vacation_days, Decimal(0), False, start.on_date)
            if year == first_year and start is not None
            else (
                self.vacation(year - 1).remaining if year > first_year else Decimal(0),
                *self.entitlement(year),
                date(year, 1, 1),
            )
        )
        used = sum(
            (self._used(span, first, end) for span in self._spans),
            Decimal(0),
        )
        fixes = sum(
            (c.vacation_days for c in self.corrections if first <= c.on_date <= end),
            Decimal(0),
        )
        return Vacation(carry, entitlement, used, fixes, proposal)

    def _used(self, span: rules.Span, first: date, last: date) -> Decimal:
        if span.effect is not rules.Effect.VACATION:
            return Decimal(0)
        return sum(
            (
                span.part(day)
                for day in rules.days_of(max(span.first_day, first), min(span.last_day, last))
                if rules.soll_of(self.employment, day, self.free) > 0
                and not rules.vacation_returned(day, self._spans)
            ),
            Decimal(0),
        )

    def open_days(self, effect: rules.Effect, skip: UUID | None = None) -> list[StaffAbsence]:
        """Return the open requests of an effect, without the request ``skip``."""
        return [
            a
            for a in self.absences
            if a.state == REQUESTED and a.id != skip and self.kinds[a.kind_id].effect == effect
        ]


def month_span(year: int, month: int) -> tuple[date, date]:
    """Return the first and the last day of a month."""
    first = date(year, month, 1)
    return first, date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)


async def load(session: AsyncSession, row: StaffEmployment, limits: rules.Limits) -> Ledger:
    """Read every row of one employment that the sums need."""

    async def rows[T](model: type[T]) -> list[T]:
        stmt = select(model).where(model.employment_id == row.id)  # type: ignore[attr-defined]
        return list((await session.scalars(stmt)).all())

    value_sets = await rows(StaffValueSet)
    free = (
        await session.scalars(select(StaffFreeDay).where(StaffFreeDay.removed.is_(False)))
    ).all()
    kinds = (await session.scalars(select(StaffAbsenceKind))).all()
    return Ledger(
        row=row,
        employment=rules.Employment(
            row.starts_on,
            row.ends_on,
            [
                rules.ValueSet(v.valid_from, tuple(v.soll_minutes), v.vacation_days)  # type: ignore[arg-type]
                for v in value_sets
            ],
        ),
        free={f.on_date: f.half for f in free},
        limits=limits,
        entries=await rows(StaffTimeEntry),
        absences=await rows(StaffAbsence),
        kinds={k.id: k for k in kinds},
        starts=await rows(StaffStartValue),
        corrections=await rows(StaffCorrection),
        entitlements={e.year: e.days for e in await rows(StaffEntitlement)},
        free_names={f.on_date: f.name for f in free},
    )
