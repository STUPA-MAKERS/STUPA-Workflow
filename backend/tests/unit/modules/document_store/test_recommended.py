"""The recommended content of a document type and the ``data`` built from it.

(spec 003310) the mapping fills a field value, a table with two rows and a signature name
from an Antrag and keeps the labels of the recommended content; (spec 003312) a field, a
``cat`` expression and the rows of a table read the view, and a value of the kind ``date``
gets its text.
"""

from __future__ import annotations

from typing import Any

from app.modules.document_store.mapping import fill, values_of
from app.modules.document_store.recommended import (
    build,
    field_value,
    form_json,
    form_of,
)


def _fields(*labels: tuple[str, str | None]) -> dict[str, Any]:
    return {
        "properties": {
            "fields": {
                "prefixItems": [
                    {
                        "properties": {
                            "label": {"const": label},
                            "value": {"properties": {"kind": {"const": kind}}}
                            if kind
                            else {"type": ["string", "null"]},
                        }
                    }
                    for label, kind in labels
                ]
            }
        }
    }


def _section(kind: str, title: str | None, body: dict[str, Any] | None = None) -> dict[str, Any]:
    props: dict[str, Any] = {"kind": {"const": kind}}
    if title is not None:
        props["title"] = {"const": title}
    for key, value in (body or {}).get("properties", {}).items():
        props[key] = value
    return {"type": "object", "properties": props}


_RECOMMENDED: dict[str, Any] = {
    "type": "object",
    "properties": {
        "sections": {
            "prefixItems": [
                _section(
                    "fields",
                    "Angaben",
                    _fields(
                        ("Ort", None), ("Datum", "date"), ("Betrag", "amount"), ("Titel", "boxes")
                    ),
                ),
                _section(
                    "table",
                    "Positionen",
                    {
                        "properties": {
                            "columns": {
                                "const": [
                                    {"key": "name", "label": "Bezeichnung"},
                                    {
                                        "key": "amount",
                                        "label": "Betrag",
                                        "align": "right",
                                        "width": 25,
                                    },
                                ]
                            },
                            "total": {"properties": {"label": {"const": "Summe EUR"}}},
                        }
                    },
                ),
                _section(
                    "sums",
                    None,
                    {
                        "properties": {
                            "rows": {
                                "prefixItems": [
                                    {"properties": {"label": {"const": "Förderquote"}}},
                                    {
                                        "properties": {
                                            "label": {"const": "Summe"},
                                            "style": {"const": "total"},
                                        }
                                    },
                                ]
                            }
                        }
                    },
                ),
                _section("text", "Begründung"),
                _section("table", "Frei"),
                {"properties": {"kind": {"const": "unknown"}}},
            ]
        },
        "signatures": {
            "prefixItems": [
                {"properties": {"role": {"const": "Empfang"}}},
                {
                    "properties": {
                        "role": {"const": "Prüfung"},
                        "statement": {"const": "Sachlich richtig"},
                    }
                },
            ]
        },
    },
}

_VIEW = {
    "application": {"title": "Sommerfest", "applicant": "Luis Meyer", "receivedOn": "2026-12-01"},
    "answers": {
        "ort": "Reutlingen",
        "betrag": "12,50",
        "positionen": [
            {"name": "Stifte", "amount": 2.5},
            {"name": "Papier", "amount": "10.00"},
        ],
        "grund": "Material",
    },
}


def test_the_form_reads_the_sections_labels_and_slots() -> None:
    form = form_of(_RECOMMENDED)
    assert form is not None
    assert [s.kind for s in form.sections] == ["fields", "table", "sums", "text", "table"]
    assert [f.kind for f in form.sections[0].fields] == ["text", "date", "amount", "text"]
    assert form.slots() == (
        "date",
        "s0.f0",
        "s0.f1",
        "s0.f2",
        "s0.f3",
        "s1.rows",
        "s1.c.name",
        "s1.c.amount",
        "s1.total",
        "s2.r0",
        "s2.r1",
        "s3.body",
        "g0.name",
        "g1.name",
    )
    out = form_json(form)
    assert out is not None
    assert out["sections"][1]["columns"][1] == {
        "key": "amount",
        "label": "Betrag",
        "align": "right",
        "width": 25.0,
    }
    assert out["signatures"][1] == {"role": "Prüfung", "statement": "Sachlich richtig"}
    assert form_json(None) is None


def test_no_recommended_content_gives_no_form() -> None:
    assert form_of(None) is None
    assert form_of({}) is None
    assert form_of({"properties": {"sections": {"prefixItems": []}}}) is None
    assert form_of({"properties": "x"}) is None


def test_the_mapping_fills_the_values_and_keeps_the_labels() -> None:
    form = form_of(_RECOMMENDED)
    assert form is not None
    fields = {
        "date": {"var": "application.receivedOn"},
        "s0.f0": {"var": "answers.ort"},
        "s0.f1": {"var": "application.receivedOn"},
        "s0.f2": {"var": "answers.betrag"},
        "s1.rows": {"var": "answers.positionen"},
        "s1.c.name": {"var": "name"},
        "s1.c.amount": {"var": "amount"},
        "s2.r1": {"cat": [{"var": "answers.betrag"}, " EUR"]},
        "s3.body": {"var": "answers.grund"},
        "g0.name": {"var": "application.applicant"},
        "x.unknown": {"var": "answers.ort"},
    }
    values = values_of(fields, _VIEW, form)
    assert values["s1.rows"] == [
        {"name": "Stifte", "amount": 2.5},
        {"name": "Papier", "amount": "10.00"},
    ]
    assert "x.unknown" not in values
    data = fill(fields, _VIEW, form)
    assert data["date"] == "2026-12-01"
    angaben, table, sums, text = data["sections"]
    assert angaben == {
        "kind": "fields",
        "title": "Angaben",
        "fields": [
            {"label": "Ort", "value": "Reutlingen"},
            {"label": "Datum", "value": {"kind": "date", "value": "2026-12-01"}},
            {"label": "Betrag", "value": {"kind": "amount", "value": 1250}},
            {"label": "Titel", "value": None},
        ],
    }
    assert table["rows"] == [
        {"name": "Stifte", "amount": "2.5"},
        {"name": "Papier", "amount": "10.00"},
    ]
    assert table["total"] == {"label": "Summe EUR", "value": None}
    assert sums == {
        "kind": "sums",
        "rows": [
            {"label": "Förderquote", "value": None},
            {"label": "Summe", "value": "12,50 EUR", "style": "total"},
        ],
    }
    assert text == {"kind": "text", "title": "Begründung", "body": "Material"}
    assert data["signatures"] == [
        {"name": "Luis Meyer", "role": "Empfang"},
        {"name": None, "role": "Prüfung", "statement": "Sachlich richtig"},
    ]


def test_a_table_source_that_is_no_list_gives_no_rows() -> None:
    form = form_of(_RECOMMENDED)
    assert form is not None
    data = fill({"s1.rows": {"var": "answers.ort"}}, _VIEW, form)
    assert data["sections"][1]["rows"] == []
    assert "date" not in data


def test_build_takes_the_values_of_a_person() -> None:
    form = form_of(_RECOMMENDED)
    assert form is not None
    data = build(form, {"s1.rows": [{"name": "Zelt", "amount": None}, "kaputt"], "s1.total": 7})
    assert data["sections"][1]["rows"] == [
        {"name": "Zelt", "amount": None},
        {"name": None, "amount": None},
    ]
    assert data["sections"][1]["total"]["value"] == "7"


def test_each_kind_of_value_gets_its_form() -> None:
    assert field_value("text", True) == "true"
    assert field_value("text", "") is None
    assert field_value("text", ["x"]) is None
    assert field_value("date", "2026-12-07T10:00:00Z") == {"kind": "date", "value": "2026-12-07"}
    assert field_value("date", "morgen") == {"kind": "date", "value": None}
    assert field_value("amount", "1 234,5") == {"kind": "amount", "value": 123450}
    assert field_value("amount", "viel") == {"kind": "amount", "value": None}
    assert field_value("iban", "de12 3456") == {"kind": "iban", "value": "DE123456"}
    assert field_value("bic", None) == {"kind": "bic", "value": None}
    assert field_value("student-id", 123456) == {"kind": "student-id", "value": "123456"}
