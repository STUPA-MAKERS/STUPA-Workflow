"""The sums of one employment (spec 003607, 003616, 003618)."""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal

from app.modules.staff import rules
from app.modules.staff.ledger import Ledger, month_span
from app.modules.staff.models import (
    StaffAbsence,
    StaffAbsenceKind,
    StaffCorrection,
    StaffEmployment,
    StaffStartValue,
    StaffTimeEntry,
)

WEEK = (480, 480, 480, 480, 480, 0, 0)
EMPLOYMENT = uuid.uuid4()


def _kind(effect: str) -> StaffAbsenceKind:
    return StaffAbsenceKind(id=uuid.uuid4(), name=effect, effect=effect, needs_decision=True)


VACATION, TIME_OFF = _kind("vacation"), _kind("time_off")


def _absence(
    kind: StaffAbsenceKind, first: date, last: date, state: str = "approved"
) -> StaffAbsence:
    return StaffAbsence(
        id=uuid.uuid4(),
        employment_id=EMPLOYMENT,
        kind_id=kind.id,
        first_day=first,
        last_day=last,
        first_half=False,
        last_half=False,
        certificate=False,
        state=state,
    )


def _entry(day: date, minutes: int, pause: int = 0, *, open_: bool = False) -> StaffTimeEntry:
    begin = datetime(day.year, day.month, day.day, 8, tzinfo=UTC)
    return StaffTimeEntry(
        employment_id=EMPLOYMENT,
        day=day,
        begins_at=begin,
        ends_at=None if open_ else begin + timedelta(minutes=minutes),
        break_minutes=pause,
        auto_end=False,
    )


def _ledger(
    *,
    start: date = date(2026, 1, 1),
    entries: list[StaffTimeEntry] | None = None,
    absences: list[StaffAbsence] | None = None,
    starts: list[StaffStartValue] | None = None,
    corrections: list[StaffCorrection] | None = None,
    entitlements: dict[int, Decimal] | None = None,
) -> Ledger:
    return Ledger(
        row=StaffEmployment(id=EMPLOYMENT, principal_id=uuid.uuid4(), starts_on=start),
        employment=rules.Employment(
            start, None, [rules.ValueSet(date(2020, 1, 1), WEEK, Decimal(30))]
        ),
        free={},
        limits=rules.Limits(),
        entries=entries or [],
        absences=absences or [],
        kinds={VACATION.id: VACATION, TIME_OFF.id: TIME_OFF},
        starts=starts or [],
        corrections=corrections or [],
        entitlements=entitlements or {},
    )


def test_a_day_of_time_off_lowers_the_credit_once() -> None:
    monday = date(2026, 1, 5)
    ledger = _ledger(start=monday, absences=[_absence(TIME_OFF, monday, monday)])
    assert ledger.credit(monday) == -480


def test_the_credit_starts_from_the_start_value() -> None:
    start = StaffStartValue(
        employment_id=EMPLOYMENT, on_date=date(2026, 1, 5), credit_minutes=720, vacation_days=4
    )
    fix = StaffCorrection(
        employment_id=EMPLOYMENT,
        on_date=date(2026, 1, 6),
        credit_minutes=-60,
        vacation_days=Decimal(1),
        reason="x",
    )
    entries = [
        _entry(date(2026, 1, 5), 540, 30),
        _entry(date(2026, 1, 2), 60),
        _entry(date(2026, 1, 6), 60, open_=True),
    ]
    ledger = _ledger(entries=entries, starts=[start], corrections=[fix])
    assert ledger.credit(date(2026, 1, 5)) == 750
    assert ledger.credit(date(2026, 1, 6)) == 750 - 480 - 60
    assert ledger.day(date(2026, 1, 5)).difference == 30
    vacation = ledger.vacation(2026)
    assert (vacation.carry_over, vacation.entitlement, vacation.corrections) == (4, 0, 1)
    assert ledger.vacation(2025).remaining == 0


def test_a_vacation_day_lowers_the_carry_over_first() -> None:
    start = StaffStartValue(
        employment_id=EMPLOYMENT, on_date=date(2025, 12, 31), credit_minutes=0, vacation_days=4
    )
    taken = _absence(VACATION, date(2026, 1, 5), date(2026, 1, 6))
    asked = _absence(VACATION, date(2026, 2, 2), date(2026, 2, 2), "requested")
    ledger = _ledger(start=date(2025, 1, 1), absences=[taken, asked], starts=[start])
    vacation = ledger.vacation(2026)
    assert vacation.carry_over == 4
    assert vacation.entitlement == 30
    assert vacation.remaining == 32
    assert vacation.carry_over_left == 2
    assert ledger.vacation(2026, date(2026, 1, 5)).used == 1
    assert ledger.open_days(rules.Effect.VACATION) == [asked]
    assert ledger.open_days(rules.Effect.VACATION, skip=asked.id) == []


def test_the_entitlement_of_a_partial_year_is_a_proposal_until_confirmed() -> None:
    ledger = _ledger(start=date(2026, 4, 1))
    assert ledger.entitlement(2026) == (Decimal(23), True)
    assert ledger.vacation(2026).proposal is True
    confirmed = _ledger(start=date(2026, 4, 1), entitlements={2026: Decimal(22)})
    assert confirmed.entitlement(2026) == (Decimal(22), False)
    assert ledger.entitlement(2027) == (Decimal(30), False)


def test_the_span_of_a_month() -> None:
    assert month_span(2026, 12) == (date(2026, 12, 1), date(2026, 12, 31))
    assert month_span(2028, 2) == (date(2028, 2, 1), date(2028, 2, 29))
    assert _ledger().days(date(2026, 1, 2), date(2026, 1, 1)) == []
