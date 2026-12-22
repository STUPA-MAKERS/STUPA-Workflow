"""The year of an employee as an XLSX file (spec 003630).

The file has one sheet per month with one row per day and the sums of the month, the
time credit and the remaining vacation at the end of the month. The headings come from
the UI texts in the language of the reader (spec 003633). In the file of a person who
is not a holder of ``org.staff.manage`` an absence names its kind only when the kind
needs a decision; each other absence shows only as absent (spec 003624).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date, datetime
from decimal import Decimal
from io import BytesIO
from uuid import UUID
from zoneinfo import ZoneInfo

from app.modules.staff.access import not_found
from app.modules.staff.ledger import APPROVED, Ledger, month_span
from app.modules.staff.models import StaffAbsence, StaffTimeEntry
from app.modules.staff.service import StaffService
from app.modules.translations.service import TranslationService

#: The columns of a sheet, by the key of their heading under ``staff.export.``.
COLUMNS: tuple[str, ...] = (
    "date",
    "begin",
    "end",
    "break",
    "ist",
    "soll",
    "difference",
    "absence",
)


@dataclass(frozen=True, slots=True)
class DayRow:
    """One day of a sheet; the durations are minutes."""

    day: date
    begin: str
    end: str
    break_minutes: int
    ist: int
    soll: int
    absence: str


@dataclass(frozen=True, slots=True)
class MonthSheet:
    """One month of the file.

    Attributes:
        month: The month, from 1.
        days: The rows of the days.
        credit: The time credit at the end of the month in minutes.
        vacation_left: The remaining vacation at the end of the month in days.
    """

    year: int
    month: int
    days: Sequence[DayRow]
    credit: int
    vacation_left: Decimal


def hours(minutes: int) -> float:
    """Return minutes as hours with two decimals, so a person can sum the cells."""
    return round(minutes / 60, 2)


def build_year_workbook(sheets: Sequence[MonthSheet], texts: Mapping[str, str]) -> bytes:
    """Build the file: one sheet per month, then the sums and the balances."""
    from openpyxl import Workbook

    from app.shared.xlsx import _append, _autosize, _first_sheet, _header_row

    def label(key: str) -> str:
        return texts.get(f"staff.export.{key}", key)

    headers = [label(key) for key in COLUMNS]
    book = Workbook()

    def fill(place: int, sheet: MonthSheet) -> None:
        title = f"{sheet.year}-{sheet.month:02d}"
        page = _first_sheet(book.active, title) if place == 0 else book.create_sheet(title=title)
        _header_row(page, headers)
        _ = [
            _append(
                page,
                [
                    row.day.isoformat(),
                    row.begin,
                    row.end,
                    hours(row.break_minutes),
                    hours(row.ist),
                    hours(row.soll),
                    hours(row.ist - row.soll),
                    row.absence,
                ],
            )
            for row in sheet.days
        ]
        ist = sum(row.ist for row in sheet.days)
        soll = sum(row.soll for row in sheet.days)
        _append(page, [label("sum"), "", "", "", hours(ist), hours(soll), hours(ist - soll), ""])
        _append(page, [label("credit"), "", "", "", hours(sheet.credit)])
        _append(page, [label("vacationLeft"), "", "", "", float(sheet.vacation_left)])
        _autosize(page, headers)

    _ = [fill(place, sheet) for place, sheet in enumerate(sheets)]
    buffer = BytesIO()
    book.save(buffer)
    return buffer.getvalue()


def _clock(moment: datetime | None, zone: ZoneInfo) -> str:
    return moment.astimezone(zone).strftime("%H:%M") if moment is not None else ""


def _absence_text(
    ledger: Ledger,
    day: date,
    absences: Sequence[StaffAbsence],
    *,
    whole: bool,
    texts: Mapping[str, str],
) -> str:
    """Return the cell of the absences of a day, by the rule of the month record."""

    def name(absence: StaffAbsence) -> str:
        kind = ledger.kinds[absence.kind_id]
        shown = kind.name if whole or kind.needs_decision else texts.get("staff.absent", "")
        half = ledger.span(absence).part(day) < 1
        return f"{shown} ({texts.get('staff.export.halfDay', '')})" if half else shown

    return ", ".join(name(a) for a in absences)


def month_sheet(
    ledger: Ledger,
    year: int,
    month: int,
    *,
    zone: ZoneInfo,
    whole: bool,
    texts: Mapping[str, str],
) -> MonthSheet:
    """Build one month from the ledger of an employment."""
    first, last = month_span(year, month)

    def entries_of(day: date) -> list[StaffTimeEntry]:
        return sorted((e for e in ledger.entries if e.day == day), key=lambda e: e.begins_at)

    def row(day: date, ist: int, soll: int) -> DayRow:
        entries = entries_of(day)
        absences = [
            a for a in ledger.absences if a.state == APPROVED and a.first_day <= day <= a.last_day
        ]
        return DayRow(
            day=day,
            begin=_clock(entries[0].begins_at, zone) if entries else "",
            end=_clock(entries[-1].ends_at, zone) if entries else "",
            break_minutes=sum(e.break_minutes for e in entries),
            ist=ist,
            soll=soll,
            absence=_absence_text(ledger, day, absences, whole=whole, texts=texts),
        )

    return MonthSheet(
        year=year,
        month=month,
        days=[row(item.day, item.ist, item.soll) for item in ledger.days(first, last)],
        credit=ledger.credit(last),
        vacation_left=ledger.vacation(year, until=last).remaining,
    )


async def year_export(
    staff: StaffService, employment_id: UUID, year: int, locale: str | None
) -> bytes:
    """Return the file of a year for the employee or a holder of ``org.staff.manage``.

    Raises:
        NotFoundError: The caller is neither the employee nor a holder of the staff data.
    """
    actor = await staff.actor()
    row = await staff._get(employment_id)
    if not (actor.owns(row) or actor.manages):
        raise not_found()
    ledger = await staff.ledger(row)
    texts = await TranslationService(staff.session).texts("staff.", locale)
    return build_year_workbook(
        [
            month_sheet(ledger, year, month, zone=staff.zone, whole=actor.manages, texts=texts)
            for month in range(1, 13)
        ],
        texts,
    )
