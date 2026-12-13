"""The data and the PDF of the document of a plan version (spec 003335, 003354, 003355)."""

from __future__ import annotations

import asyncio
import uuid
from types import SimpleNamespace
from typing import Any

from app.modules.budget.plan_document import plan_data, plan_pdf, plan_title
from app.modules.budget.plan_export import PlanFile
from app.modules.document_store.service import Revision

_TEXTS = {
    "documents.plan.head": "Angaben",
    "documents.plan.balance": "Saldo",
    "documents.plan.blocked": "gesperrt",
}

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
    data = plan_data(_file(), _TEXTS, None)
    head, income, expense, sums = data["sections"]
    assert "date" not in data
    assert data["title"] == "Haushaltsplan X 2027/28"
    assert data["watermark"] == "Entwurf"
    assert head["title"] == "Angaben"
    assert [f["label"] for f in head["fields"]] == ["Haushalt", "Haushaltsjahr", "Version"]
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
    data = plan_data(_file(mark=""), _TEXTS, None)
    assert "watermark" not in data


def test_an_empty_config_gives_no_section() -> None:
    data = plan_data(PlanFile(source="", config={}, name="x.pdf"), _TEXTS, None)
    assert data == {"title": "-", "sections": []}


def test_the_title_of_the_assignment_wins_and_a_long_title_is_cut() -> None:
    assert plan_data(_file(), _TEXTS, "Plan")["title"] == "Plan"
    long = PlanFile(source="", config={"plan": {"title": "x" * 50}}, name="x.pdf")
    assert plan_data(long, _TEXTS, None)["title"] == "x" * 39 + "…"
    assert plan_title(PlanFile(source="", config={"plan": {"title": 3}}, name="x.pdf")) is None
    assert plan_title(PlanFile(source="", config={"plan": []}, name="x.pdf")) is None


class _Store:
    """A DocumentStore stand-in that records the element and the path of `plan_pdf`."""

    def __init__(self) -> None:
        self.type_id = uuid.uuid4()
        self.session = SimpleNamespace(scalar=self._scalar)
        self.settings = SimpleNamespace(public_base_url="https://wf.example.org/")
        self.element: Any = None
        self.compare: bool | None = None
        self.data: Any = None

    async def _scalar(self, _query: Any) -> Any:
        return self.type_id

    async def _build(self, build: Any) -> None:
        revision = Revision(self.type_id, uuid.uuid4(), "plan", None, None, None, {})
        self.data = await build(revision)

    async def view(self, element: Any, build: Any) -> bytes:
        self.element = element
        return b"view"

    async def render_element(
        self, element: Any, build: Any, _actor: Any, *, compare: bool
    ) -> Any:
        self.element, self.compare = element, compare
        return SimpleNamespace(pdf=b"stored")


def _pdf(store: _Store, version: uuid.UUID | None, **kw: Any) -> bytes:
    return asyncio.run(plan_pdf(store, _file(), version, None, **kw))  # pyright: ignore[reportArgumentType]


def test_a_file_without_a_version_is_a_view() -> None:
    store = _Store()
    assert _pdf(store, None, path="/budget/plan?x=1") == b"view"
    assert store.element.kind == "plan_version"
    assert store.element.uri == "https://wf.example.org/budget/plan?x=1"


def test_a_version_renders_its_document_and_an_anlage_is_a_view() -> None:
    store = _Store()
    version = uuid.uuid4()
    assert _pdf(store, version, correspondent="StuPa", compare=False) == b"stored"
    assert (store.element.id, store.element.correspondent) == (version, "StuPa")
    assert store.element.title == "Haushaltsplan X 2027/28"
    assert store.compare is False
    assert _pdf(store, version, stored=False) == b"view"
