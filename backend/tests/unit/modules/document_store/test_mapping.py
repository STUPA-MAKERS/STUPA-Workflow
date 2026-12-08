"""The mapping of the fields of a document type (spec 003310, 003311, 003312).

(spec 003312) a path and a ``cat`` expression read the view of an Antrag; a field without
an expression, a failed expression and ``null`` stay out. ``cat`` is a mapping operator
only; the form expressions keep their whitelist (spec 000285).
"""

from __future__ import annotations

import pytest

from app.modules.document_store.mapping import check_fields, fill, nest
from app.shared.errors import ValidationProblem
from app.shared.jsonlogic import JsonLogicError, eval_jsonlogic, validate_jsonlogic

_VIEW = {
    "application": {"title": "Kasse", "applicant": "Luis Meyer", "currency": "EUR"},
    "answers": {"title": "Stifte", "betrag": 12.5, "vorname": "Luis", "nachname": "Meyer"},
}


def test_a_path_and_a_cat_read_the_view_of_an_antrag() -> None:
    data = fill(
        {
            "zweck": {"var": "answers.title"},
            "person.name": {"cat": [{"var": "answers.vorname"}, " ", {"var": "answers.nachname"}]},
            "person.waehrung": {"var": "application.currency"},
            "betrag": {"*": [{"var": "answers.betrag"}, 2]},
            "leer": {"var": "answers.fehlt"},
            "kaputt": {"/": [1, 0]},
        },
        _VIEW,
    )
    assert data == {
        "zweck": "Stifte",
        "person": {"name": "Luis Meyer", "waehrung": "EUR"},
        "betrag": 25.0,
    }


def test_nest_lets_a_short_path_win() -> None:
    assert nest({"a": 1, "a.b": 2, "c.d.e": 3}) == {"a": 1, "c": {"d": {"e": 3}}}


def test_cat_is_no_form_operator() -> None:
    with pytest.raises(JsonLogicError):
        validate_jsonlogic({"cat": ["a", "b"]})
    with pytest.raises(JsonLogicError):
        eval_jsonlogic({"cat": ["a", "b"]})


def test_a_wrong_path_or_operator_is_refused() -> None:
    check_fields({"a.b": {"var": "answers.x"}, "c": "fest"})
    with pytest.raises(ValidationProblem) as wrong:
        check_fields({"a..b": {"var": "x"}, "ok": {"map": [1]}, " x": 1})
    assert wrong.value.code == "document_mapping_invalid"
    assert {e.field for e in wrong.value.errors or ()} == {"fields.a..b", "fields.ok", "fields. x"}
