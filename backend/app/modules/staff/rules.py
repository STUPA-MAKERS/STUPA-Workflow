"""The pure rules of the feature Personal: SOLL, IST, marks, days and balances.

No function here reads the database. The service loads the rows of one employment and
gives them to these functions, so each rule has a unit test without a database.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from decimal import ROUND_HALF_UP, Decimal
from enum import StrEnum


class Effect(StrEnum):
    """What an absence kind does to the sums (spec 003610)."""

    VACATION = "vacation"
    TIME_OFF = "time_off"
    IST_EQUALS_SOLL = "ist_equals_soll"
    NONE = "none"


class Mark(StrEnum):
    """A case that marks a day, a request or a proposal (spec 003609)."""

    MISSING_BREAK = "missing_break"
    LONG_DAY = "long_day"
    AUTO_END = "auto_end"
    OVER_BALANCE = "over_balance"
    NO_APPROVER = "no_approver"
    PROPOSAL = "proposal"


@dataclass(frozen=True, slots=True)
class Limits:
    """The limits of the marks, in minutes (spec 003609). The defaults are the preset."""

    first_work: int = 360
    first_break: int = 30
    second_work: int = 540
    second_break: int = 45
    day_work: int = 600


@dataclass(frozen=True, slots=True)
class ValueSet:
    """The values of an employment from a date (spec 003604)."""

    valid_from: date
    soll: tuple[int, int, int, int, int, int, int]
    vacation_days: Decimal


@dataclass(frozen=True, slots=True)
class Work:
    """One ended time entry of a day: the minutes from begin to end and its break."""

    minutes: int
    break_minutes: int
    auto_end: bool = False


@dataclass(frozen=True, slots=True)
class Span:
    """One booked absence (spec 003611)."""

    first_day: date
    last_day: date
    first_half: bool
    last_half: bool
    effect: Effect
    certificate: bool = False

    def part(self, day: date) -> Decimal:
        """Return the part of ``day`` that the absence covers: 0, 0.5 or 1."""
        if not self.first_day <= day <= self.last_day:
            return Decimal(0)
        if day == self.first_day and self.first_half:
            return Decimal("0.5")
        if day == self.last_day and self.last_half:
            return Decimal("0.5")
        return Decimal(1)


@dataclass(frozen=True, slots=True)
class Employment:
    """The data of one employment that the sums need."""

    starts_on: date
    ends_on: date | None
    value_sets: Sequence[ValueSet]

    def values(self, day: date) -> ValueSet | None:
        """Return the value set with the latest date on or before ``day``."""
        if day < self.starts_on or (self.ends_on is not None and day > self.ends_on):
            return None
        found = [v for v in self.value_sets if v.valid_from <= day]
        return max(found, key=lambda v: v.valid_from) if found else None


def soll_of(employment: Employment, day: date, free: Mapping[date, bool]) -> int:
    """Return the SOLL of a day in minutes (spec 003607, 003608).

    Args:
        employment: The employment.
        day: The day.
        free: The list of free days: the date and whether it is a half day.
    """
    values = employment.values(day)
    if values is None:
        return 0
    soll = values.soll[day.weekday()]
    if day not in free:
        return soll
    return soll // 2 if free[day] else 0


def vacation_returned(day: date, spans: Iterable[Span]) -> bool:
    """Say whether a certificate gives the vacation of ``day`` back (spec 003615)."""
    return any(
        s.effect is Effect.IST_EQUALS_SOLL and s.certificate and s.part(day) > 0 for s in spans
    )


def ist_of(soll: int, day: date, works: Iterable[Work], spans: Sequence[Span]) -> int:
    """Return the IST of a day in minutes (spec 003607, 003610, 003611)."""
    worked = sum(max(w.minutes - w.break_minutes, 0) for w in works)
    credit = Decimal(0)
    for span in spans:
        if span.effect in (Effect.VACATION, Effect.IST_EQUALS_SOLL):
            credit = max(credit, span.part(day))
    if credit == 0:
        return worked
    if credit == 1:
        return max(worked, soll)
    return worked + soll // 2


def marks_of(works: Sequence[Work], limits: Limits) -> frozenset[Mark]:
    """Return the marks of the time entries of one day (spec 003609)."""
    worked = sum(max(w.minutes - w.break_minutes, 0) for w in works)
    breaks = sum(w.break_minutes for w in works)
    found: set[Mark] = set()
    if (worked > limits.second_work and breaks < limits.second_break) or (
        worked > limits.first_work and breaks < limits.first_break
    ):
        found.add(Mark.MISSING_BREAK)
    if worked > limits.day_work:
        found.add(Mark.LONG_DAY)
    if any(w.auto_end for w in works):
        found.add(Mark.AUTO_END)
    return frozenset(found)


def days_of(first: date, last: date) -> list[date]:
    """Return each day from ``first`` to ``last``."""
    return [first + timedelta(days=n) for n in range((last - first).days + 1)]


def work_days(span: Span, employment: Employment, free: Mapping[date, bool]) -> Decimal:
    """Count the work days of a span: each day with a SOLL above 0 (spec 003611)."""
    return sum(
        (
            span.part(day)
            for day in days_of(span.first_day, span.last_day)
            if soll_of(employment, day, free) > 0
        ),
        Decimal(0),
    )


def vacation_days_used(
    spans: Sequence[Span], employment: Employment, free: Mapping[date, bool], year: int
) -> Decimal:
    """Count the vacation days of a calendar year, less the days a certificate gives back."""
    used = Decimal(0)
    for span in spans:
        if span.effect is not Effect.VACATION:
            continue
        for day in days_of(span.first_day, span.last_day):
            if day.year != year or soll_of(employment, day, free) <= 0:
                continue
            if vacation_returned(day, spans):
                continue
            used += span.part(day)
    return used


def time_off_minutes(span: Span, employment: Employment, free: Mapping[date, bool]) -> int:
    """Return the SOLL minutes that a span of time off covers, for the preview (spec 003612)."""
    total = Decimal(0)
    for day in days_of(span.first_day, span.last_day):
        total += span.part(day) * soll_of(employment, day, free)
    return int(total)


def full_months(employment: Employment, year: int) -> int:
    """Count the full calendar months of the employment in ``year`` (spec 003617)."""
    count = 0
    for month in range(1, 13):
        first = date(year, month, 1)
        last = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
        if employment.starts_on <= first and (
            employment.ends_on is None or employment.ends_on >= last
        ):
            count += 1
    return count


def entitlement_proposal(employment: Employment, year: int) -> Decimal | None:
    """Propose the entitlement of a partial year, or None for a full or empty year.

    One twelfth of the yearly entitlement for each full month. Half a day or more rounds
    up, less rounds down (spec 003617).
    """
    months = full_months(employment, year)
    starts_in = employment.starts_on.year == year and employment.starts_on > date(year, 1, 1)
    ends_in = (
        employment.ends_on is not None
        and employment.ends_on.year == year
        and employment.ends_on < date(year, 12, 31)
    )
    if not (starts_in or ends_in):
        return None
    last = employment.ends_on if ends_in and employment.ends_on else date(year, 12, 31)
    values = employment.values(min(last, date(year, 12, 31)))
    if values is None:
        return Decimal(0)
    return (values.vacation_days * months / 12).quantize(Decimal(1), rounding=ROUND_HALF_UP)
