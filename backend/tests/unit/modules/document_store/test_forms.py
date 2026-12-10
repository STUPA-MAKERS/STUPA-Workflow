"""The definition of a document form and the ``data`` of its documents.

(spec 003340) a definition holds only what the form language accepts. (spec 003341) a form
has at most six signature fields. (spec 003344) the typed values fill ``data``; the
platform computes nothing. (spec 003365) the empty print has no date and no values.
(spec 003332) a read field gets the label of its row, column or signature.
"""

from __future__ import annotations

from datetime import date
from typing import Any

import pytest
from pydantic import ValidationError

from app.modules.document_store.forms import (
    FormContent,
    build_data,
    column_key,
    data_labels,
    label_of,
    labels,
    read_content,
)

_CONTENT: dict[str, Any] = {
    "sections": [
        {
            "kind": "fields",
            "title": "Person",
            "rows": [
                {"label": "Name"},
                {"label": "Text", "value": {"kind": "markdown"}},
                {"label": "Betrag", "value": {"kind": "amount"}},
                {"label": "Wahl", "value": {"kind": "choice", "options": ["a", "b"]}},
                {"label": "Konto", "value": {"kind": "boxes", "groups": [4, 4], "between": "-"}},
                {"label": "Tag", "value": {"kind": "date"}},
            ],
        },
        {
            "kind": "table",
            "title": "Posten",
            "columns": [{"label": "Was"}, {"label": "Betrag", "align": "right", "width": 30}],
            "total": "Summe",
            "emptyRows": 1,
        },
        {"kind": "sums", "sums": [{"label": "A"}, {"label": "B", "style": "total"}]},
        {"kind": "text", "body": "Hallo"},
    ],
    "signatures": [{"role": "Kasse", "statement": "geprüft"}, {"role": "Vorsitz"}],
}


def _content() -> FormContent:
    return read_content(_CONTENT)


def test_the_empty_print_has_no_date_and_no_values() -> None:
    data = build_data(_content(), "Kasse", None, None)
    assert "date" not in data
    person = data["sections"][0]["fields"]
    assert person[0] == {"label": "Name", "value": None}
    assert person[1]["value"] is None
    assert person[2]["value"] == {"kind": "amount", "value": None}
    assert person[3]["value"] == {"kind": "choice", "options": ["a", "b"], "value": None}
    assert person[4]["value"] == {"kind": "boxes", "groups": [4, 4], "between": "-", "value": None}
    table = data["sections"][1]
    assert [c["key"] for c in table["columns"]] == ["c1", "c2"]
    assert table["columns"][1] == {"key": "c2", "label": "Betrag", "align": "right", "width": 30}
    assert table["rows"] == [{"c1": None, "c2": None}]
    assert table["total"] == {"label": "Summe", "value": None}
    assert data["sections"][2]["rows"][1] == {"label": "B", "value": None, "style": "total"}
    assert data["sections"][3] == {"kind": "text", "body": "Hallo"}
    assert data["signatures"] == [
        {"name": None, "role": "Kasse", "statement": "geprüft"},
        {"name": None, "role": "Vorsitz"},
    ]


def test_typed_values_fill_the_data() -> None:
    typed = {
        "sections": [
            {"values": ["Ada", "**fett**", 1250, ["b", "x"], "1234-5678", "2026-12-09"]},
            {"rows": [["Stift", "1,00"], ["Block"]], "total": "1,00"},
            {"values": ["1", " "]},
        ],
        "signatures": ["Bob"],
    }
    data = build_data(_content(), "Kasse", typed, date(2026, 12, 9))
    assert data["date"] == "2026-12-09"
    person = [row["value"] for row in data["sections"][0]["fields"]]
    assert person[0] == "Ada"
    assert person[1] == {"kind": "markdown", "value": "**fett**"}
    assert person[2] == {"kind": "amount", "value": 1250}
    assert person[3]["value"] == ["b"]
    assert person[5] == {"kind": "date", "value": "2026-12-09"}
    rows = data["sections"][1]["rows"]
    assert rows[:2] == [{"c1": "Stift", "c2": "1,00"}, {"c1": "Block", "c2": None}]
    assert data["sections"][1]["total"]["value"] == "1,00"
    assert [r["value"] for r in data["sections"][2]["rows"]] == ["1", None]
    assert data["signatures"][0]["name"] == "Bob"


def test_an_amount_is_whole_cents() -> None:
    typed = {"sections": [{"values": [None, None, True]}]}
    data = build_data(_content(), "Kasse", typed, None)
    assert data["sections"][0]["fields"][2]["value"] == {"kind": "amount", "value": None}


@pytest.mark.parametrize(
    "section",
    [
        {"kind": "fields", "rows": []},
        {"kind": "fields", "rows": [{"label": "x"}], "body": "no"},
        {"kind": "table", "columns": []},
        {"kind": "text"},
        {"kind": "sums", "sums": [], "emptyRows": 2},
        {"kind": "fields", "rows": [{"label": "x", "value": {"kind": "boxes"}}]},
        {"kind": "fields", "rows": [{"label": "x", "value": {"kind": "text", "after": "€"}}]},
        {"kind": "fields", "rows": [{"label": "x", "value": {"kind": "choice"}}]},
        {
            "kind": "fields",
            "rows": [{"label": "x", "value": {"kind": "choice", "options": ["a", "a"]}}],
        },
        {"kind": "fields", "rows": [{"label": "a\nb"}]},
    ],
)
def test_a_definition_outside_the_form_language_is_refused(section: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        FormContent.model_validate({"sections": [section]})


def test_a_form_has_at_most_six_signature_fields() -> None:
    with pytest.raises(ValidationError):
        FormContent.model_validate({"signatures": [{"role": str(n)} for n in range(7)]})


def test_a_read_field_gets_its_label() -> None:
    known = labels(_content())
    assert label_of("/sections/0/fields/0/value", known) == "Name"
    assert label_of("/sections/1/rows/3/c2", known) == "Betrag"
    assert label_of("/sections/1/total/value", known) == "Summe"
    assert label_of("/sections/2/rows/1/value", known) == "B"
    assert label_of("/signatures/1", known) == "Vorsitz"
    assert label_of("/sections/9/fields/0/value", known) is None
    assert column_key(0) == "c1"


def test_the_labels_of_stored_data_match_the_labels_of_the_form() -> None:
    data = build_data(_content(), "Kasse", None, None)
    stored = data_labels(data)
    known = labels(_content())
    assert stored["/sections/0/fields/2/value"] == known["/sections/0/fields/2/value"]
    assert stored["/sections/2/rows/0/value"] == "A"
    assert label_of("/sections/1/rows/0/c1", stored) == "Was"
    assert data_labels({"sections": "no"}) == {}
