"""The data of the document of a plan version, type VS-FIN-HHP-01 (spec 003315)."""

from __future__ import annotations

from datetime import date
from typing import Any

from app.modules.budget.plan_document import _stable, plan_data
from app.modules.budget.plan_export import PlanFile

_HEADERS = [
    "Schlüssel",
    "Bezeichnung",
    "Ansatz 2027/28",
    "Ansatz bisher",
    "Änderung",
    "Ansatz 2026/27",
    "Ist 2026/27",
    "Vermerke",
    "Gesperrt",
    "Erläuterung",
]


def _row(kind: str, cells: list[str], depth: int = 0) -> dict[str, Any]:
    return {"kind": kind, "depth": depth, "leaf": True, "cells": cells + [""] * 10}


def _file(mark: str = "Entwurf") -> PlanFile:
    plan = {
        "title": "Haushaltsplan X 2027/28",
        "mark": mark,
        "head": [["Haushalt", "X"], ["Haushaltsjahr", "2027/28"], ["Version", "Nachtrag 1"]],
        "headers": _HEADERS,
        "money": [2, 3, 4, 5, 6, 8],
        "rows": [
            _row("group", ["", "Einnahmen"]),
            _row("line", ["1", "Verwaltung", "15,00", "10,00", "5,00", "9,00", "8,00"]),
            _row(
                "line",
                ["111", "Beiträge", "15,00", "", "", "", "", "übertragbar", "1,00", "Text"],
                depth=1,
            ),
            _row("sum", ["", "Summe Einnahmen", "15,00"]),
            _row("group", ["", "Ausgaben"]),
            _row("sum", ["", "Summe Ausgaben", "15,00"]),
            _row("balance", ["", "Saldo (Einnahmen − Ausgaben)", "0,00"]),
        ],
    }
    return PlanFile(source="", config={"plan": plan}, name="plan.pdf")


def test_the_plan_is_a_form_with_the_recommended_keys() -> None:
    data = plan_data(_file(), date(2026, 12, 8))
    head, income, expense, sums = data["sections"]
    assert data["date"] == "2026-12-08"
    assert data["watermark"] == "Entwurf"
    assert [f["label"] for f in head["fields"]] == [
        "Haushalt",
        "Haushaltsjahr",
        "Version",
        "Datum",
    ]
    assert head["fields"][-1]["value"] == "08.12.2026"
    assert [c["key"] for c in income["columns"]] == [
        "key",
        "name",
        "amount",
        "base",
        "change",
        "previous",
        "actual",
    ]
    assert income["columns"][2] == {
        "key": "amount",
        "label": "Ansatz 2027/28",
        "align": "right",
        "width": 24,
    }
    assert income["columns"][1] == {"key": "name", "label": "Bezeichnung"}
    top, line, total = income["rows"]
    assert top["style"] == "group"
    assert line["indent"] == 1
    assert "style" not in line
    assert line["name"] == {"text": "Beiträge", "note": "übertragbar · gesperrt 1,00 · Text"}
    assert total["style"] == "total"
    assert expense["title"] == "Ausgaben"
    assert sums == {
        "kind": "sums",
        "rows": [
            {"label": "Saldo (Einnahmen − Ausgaben) 2027/28", "value": "0,00", "style": "total"}
        ],
    }


def test_a_plan_without_a_mark_has_no_watermark() -> None:
    data = plan_data(_file(mark=""), date(2026, 12, 8))
    assert "watermark" not in data


def test_an_empty_config_gives_only_the_date() -> None:
    data = plan_data(PlanFile(source="", config={}, name="x.pdf"), date(2026, 12, 8))
    assert data["sections"] == [
        {
            "kind": "fields",
            "title": "Angaben",
            "fields": [{"label": "Datum", "value": "08.12.2026"}],
        }
    ]


def test_the_day_of_the_export_does_not_change_the_document() -> None:
    one = plan_data(_file(), date(2026, 12, 8))
    two = plan_data(_file(), date(2026, 12, 9))
    assert one != two
    assert _stable(one) == _stable(two)
    assert _stable(one) != _stable(plan_data(_file(mark="Beschlossen"), date(2026, 12, 8)))
