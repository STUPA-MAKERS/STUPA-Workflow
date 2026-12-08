"""The data of the document of a plan version, type VS-FIN-HHP-01 (spec 003315)."""

from __future__ import annotations

import asyncio
import uuid
from datetime import date
from types import SimpleNamespace
from typing import Any

import pytest

from app.modules.budget.plan_document import _stable, plan_data, plan_pdf
from app.modules.budget.plan_export import PlanFile
from app.shared.errors import ValidationProblem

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


class _Catalog:
    def __init__(self, known: bool) -> None:
        self.known = known

    def find(self, doc_type: str) -> Any:
        return SimpleNamespace(newest="2026-12.1") if self.known else None


class _Store:
    """A DocumentStore stand-in that records which path `plan_pdf` takes."""

    def __init__(self, *, known: bool = True, found: Any = None, dataset: Any = None) -> None:
        self.known = known
        self.found = found
        self.dataset = dataset
        self.calls: list[str] = []
        self.made: Any = None
        self.session = SimpleNamespace(scalar=self._scalar)

    async def _scalar(self, _query: Any) -> Any:
        self.calls.append("scalar")
        return self.found

    async def catalog(self) -> _Catalog:
        return _Catalog(self.known)

    async def make_pdf(self, new: Any, _by: Any) -> tuple[Any, bytes]:
        self.made = new
        return (None, b"made")

    async def version(self, _doc: Any) -> Any:
        return SimpleNamespace(dataset=self.dataset)

    async def pdf(self, _version: Any) -> bytes:
        return b"stored"

    async def render_again(self, _doc: Any, _data: Any, _by: Any) -> tuple[Any, bytes]:
        return (None, b"again")


_TODAY = date(2027, 1, 2)


def _pdf(store: _Store, file: PlanFile | None = None, version: uuid.UUID | None = None) -> bytes:
    return asyncio.run(plan_pdf(store, file or _file(), version, _TODAY))  # pyright: ignore[reportArgumentType]


def test_a_catalog_without_the_plan_type_refuses() -> None:
    with pytest.raises(ValidationProblem):
        _pdf(_Store(known=False))


def test_a_file_without_a_version_makes_a_document_without_a_source() -> None:
    store = _Store()
    assert _pdf(store) == b"made"
    assert store.calls == []
    assert store.made.source is None
    assert store.made.title == "Haushaltsplan X 2027/28"


def test_a_new_version_makes_its_document() -> None:
    store = _Store()
    version = uuid.uuid4()
    assert _pdf(store, version=version) == b"made"
    assert store.made.source == ("plan_version", version)


def test_the_same_data_gives_the_stored_pdf_and_new_data_a_new_render() -> None:
    data = plan_data(_file(), date(2026, 1, 1))
    same = _Store(found=object(), dataset={"data": data})
    assert _pdf(same, version=uuid.uuid4()) == b"stored"
    changed = _Store(found=object(), dataset={"data": plan_data(_file("Beschlossen"), _TODAY)})
    assert _pdf(changed, version=uuid.uuid4()) == b"again"
    assert _pdf(_Store(found=object(), dataset=None), version=uuid.uuid4()) == b"again"
    assert _pdf(_Store(found=object(), dataset={"data": []}), version=uuid.uuid4()) == b"again"


def test_a_plan_without_a_title_has_no_title() -> None:
    store = _Store()
    _pdf(store, PlanFile(source="", config={"plan": {"title": 3}}, name="plan.pdf"))
    assert store.made.title is None
    _pdf(store, PlanFile(source="", config={"plan": []}, name="plan.pdf"))
    assert store.made.title is None
