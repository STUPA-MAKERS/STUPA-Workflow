"""The pure rules of the feature Personal."""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.modules.staff.rules import (
    Effect,
    Employment,
    Limits,
    Mark,
    Span,
    ValueSet,
    Work,
    entitlement_proposal,
    ist_of,
    marks_of,
    soll_of,
    time_off_minutes,
    vacation_days_used,
    work_days,
)

WEEK = (480, 480, 480, 480, 480, 0, 0)


def _employment(start: date = date(2026, 1, 1), end: date | None = None) -> Employment:
    return Employment(start, end, [ValueSet(date(2026, 1, 1), WEEK, Decimal(30))])


def test_a_new_value_set_does_not_change_earlier_days() -> None:
    lower = ValueSet(date(2026, 3, 1), (240, 240, 240, 240, 240, 0, 0), Decimal(30))
    employment = Employment(date(2026, 1, 1), None, [*_employment().value_sets, lower])
    assert soll_of(employment, date(2026, 2, 27), {}) == 480
    assert soll_of(employment, date(2026, 3, 2), {}) == 240


def test_a_day_outside_the_employment_has_no_soll() -> None:
    employment = _employment(date(2026, 2, 1), date(2026, 2, 28))
    assert soll_of(employment, date(2026, 1, 30), {}) == 0
    assert soll_of(employment, date(2026, 3, 2), {}) == 0


def test_a_free_day_lowers_the_soll() -> None:
    free = {date(2026, 1, 6): False, date(2026, 12, 24): True}
    assert soll_of(_employment(), date(2026, 1, 6), free) == 0
    assert soll_of(_employment(), date(2026, 12, 24), free) == 240


def test_work_less_break_gives_the_difference() -> None:
    ist = ist_of(480, date(2026, 1, 5), [Work(540, 30)], [])
    assert ist - 480 == 30


def test_time_off_changes_no_ist() -> None:
    span = Span(date(2026, 1, 5), date(2026, 1, 5), False, False, Effect.TIME_OFF)
    assert ist_of(480, date(2026, 1, 5), [], [span]) == 0
    assert time_off_minutes(span, _employment(), {}) == 480


def test_vacation_and_ist_equals_soll_raise_the_ist() -> None:
    day = date(2026, 1, 5)
    full = Span(day, day, False, False, Effect.IST_EQUALS_SOLL)
    half = Span(day, day, True, False, Effect.VACATION)
    none = Span(day, day, False, False, Effect.NONE)
    assert ist_of(480, day, [], [full]) == 480
    assert ist_of(480, day, [Work(240, 0)], [half]) == 480
    assert ist_of(480, day, [], [none]) == 0
    assert ist_of(480, date(2026, 1, 6), [], [full]) == 0


def test_the_marks_follow_the_limits() -> None:
    assert marks_of([Work(440, 20)], Limits()) == {Mark.MISSING_BREAK}
    assert marks_of([Work(440, 20)], Limits(first_work=480)) == set()
    assert marks_of([Work(660, 45)], Limits()) == {Mark.LONG_DAY}
    assert marks_of([Work(600, 30)], Limits()) == {Mark.MISSING_BREAK}
    assert marks_of([Work(60, 0, auto_end=True)], Limits()) == {Mark.AUTO_END}


def test_the_span_counts_only_work_days() -> None:
    span = Span(date(2026, 1, 8), date(2026, 1, 13), True, False, Effect.VACATION)
    assert work_days(span, _employment(), {}) == Decimal("3.5")
    last_half = Span(date(2026, 1, 8), date(2026, 1, 9), False, True, Effect.VACATION)
    assert work_days(last_half, _employment(), {}) == Decimal("1.5")


def test_a_certificate_gives_vacation_days_back() -> None:
    vacation = Span(date(2026, 1, 5), date(2026, 1, 9), False, False, Effect.VACATION)
    sick = Span(date(2026, 1, 6), date(2026, 1, 7), False, False, Effect.IST_EQUALS_SOLL, True)
    no_paper = Span(date(2026, 1, 8), date(2026, 1, 8), False, False, Effect.IST_EQUALS_SOLL)
    used = vacation_days_used([vacation, sick, no_paper], _employment(), {}, 2026)
    assert used == Decimal(3)
    assert vacation_days_used([vacation], _employment(), {}, 2025) == Decimal(0)


def test_a_partial_year_has_a_proposal() -> None:
    assert entitlement_proposal(_employment(date(2026, 4, 1)), 2026) == Decimal(23)
    assert entitlement_proposal(_employment(date(2026, 4, 1)), 2027) is None
    assert entitlement_proposal(_employment(), 2026) is None
    ends = _employment(date(2025, 1, 1), date(2026, 6, 30))
    assert entitlement_proposal(ends, 2026) == Decimal(15)
    early = Employment(date(2025, 6, 15), date(2025, 6, 20), [])
    assert entitlement_proposal(early, 2025) == Decimal(0)
