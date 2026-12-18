"""(spec 003630): the year of an employee is an XLSX file with one sheet per month."""

from __future__ import annotations

from calendar import monthrange
from datetime import date
from decimal import Decimal
from io import BytesIO

from openpyxl import load_workbook

from app.modules.staff.export import DayRow, MonthSheet, build_year_workbook

TEXTS = {
    "staff.export.date": "Datum",
    "staff.export.sum": "Summe",
    "staff.export.credit": "Zeitguthaben",
    "staff.export.vacationLeft": "Resturlaub",
}


def _month(month: int) -> MonthSheet:
    days = [
        DayRow(
            day=date(2026, month, day),
            begin="08:00" if day <= 2 else "",
            end="16:30" if day <= 2 else "",
            break_minutes=30 if day <= 2 else 0,
            ist=480 if day <= 2 else 0,
            soll=480 if day <= 3 else 0,
            absence="abwesend" if day == 3 else "",
        )
        for day in range(1, monthrange(2026, month)[1] + 1)
    ]
    return MonthSheet(
        year=2026, month=month, days=days, credit=-480 * month, vacation_left=Decimal("27.5")
    )


def test_a_year_has_12_sheets_and_the_sums_of_january() -> None:
    book = load_workbook(BytesIO(build_year_workbook([_month(m) for m in range(1, 13)], TEXTS)))
    assert book.sheetnames == [f"2026-{m:02d}" for m in range(1, 13)]
    january = book["2026-01"]
    rows = list(january.iter_rows(values_only=True))
    assert rows[0][0] == "Datum"
    assert rows[1][:7] == ("2026-01-01", "08:00", "16:30", 0.5, 8, 8, 0)
    assert rows[3][7] == "abwesend"
    assert len(rows) == 1 + 31 + 3
    assert rows[32][0] == "Summe"
    assert rows[32][4:7] == (16, 24, -8)
    assert rows[33][0] == "Zeitguthaben"
    assert rows[33][4] == -8
    assert rows[34][0] == "Resturlaub"
    assert rows[34][4] == 27.5
