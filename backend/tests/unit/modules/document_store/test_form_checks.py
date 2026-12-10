"""The checks, the formats and the elements of a document form.

(spec 003422) each typed value passes the limits of the form language; an IBAN and a BIC
are cleaned. (spec 003423) a format checks a filled value and gives e-mail, phone and URL
a link. (spec 003424) a required row needs a value, except in the print for filling by
hand. (spec 003425) a row of the kind ``element`` names its kinds. (spec 003427) a chosen
element is a link object with its number and title.
"""

from __future__ import annotations

from datetime import date
from typing import Any, get_args

import pytest
from pydantic import ValidationError

from app.modules.document_store.forms import (
    ElementKind,
    FormContent,
    build_data,
    check_typed,
    chosen_elements,
    clean_code,
    read_content,
)
from app.modules.todos.models import LINK_KINDS


def _form(*rows: dict[str, Any], **more: Any) -> FormContent:
    return read_content({"sections": [{"kind": "fields", "rows": list(rows)}], **more})


def _typed(*values: object) -> dict[str, Any]:
    return {"sections": [{"values": list(values)}]}


def test_the_element_kinds_are_the_link_kinds_without_outside_systems() -> None:
    outside = {"paperless", "nextcloud", "url"}
    assert set(get_args(ElementKind.__value__)) == set(LINK_KINDS) - outside


@pytest.mark.parametrize(
    ("kind", "value"),
    [
        ({"kind": "bic"}, "DEUTDEFF5"),
        ({"kind": "student-id"}, "12345"),
        ({"kind": "iban"}, "DE89 3704 0044 0532 0130 01"),
        ({"kind": "boxes", "groups": [2, 2]}, "12345"),
        ({"kind": "amount"}, 100_000_000),
        ({"kind": "markdown"}, "x" * 20_001),
        ({"kind": "text"}, "x" * 2001),
    ],
)
def test_a_value_outside_the_limits_is_refused(kind: dict[str, Any], value: object) -> None:
    errors = check_typed(_form({"label": "A", "value": kind}), _typed(value), required=True)
    assert [e["field"] for e in errors] == ["sections.0.fields.0.value"]


def test_an_iban_and_a_bic_are_cleaned() -> None:
    form = _form(
        {"label": "IBAN", "value": {"kind": "iban"}}, {"label": "BIC", "value": {"kind": "bic"}}
    )
    typed = _typed("de89 3704 0044 0532 0130 00", "deut de ff")
    assert check_typed(form, typed, required=True) == []
    fields = build_data(form, "T", typed, date(2026, 12, 10))["sections"][0]["fields"]
    assert fields[0]["value"] == {"kind": "iban", "value": "DE89370400440532013000"}
    assert fields[1]["value"] == {"kind": "bic", "value": "DEUTDEFF"}
    assert clean_code("  ") is None


@pytest.mark.parametrize(
    ("form", "bad", "good"),
    [
        ({"kind": "phone"}, "dsfsadf", "07121 271-0"),
        ({"kind": "email"}, "x@", "kim@example.org"),
        ({"kind": "url"}, "example", "https://example.org"),
        ({"kind": "number"}, "12a", "-12,5"),
        ({"kind": "pattern", "pattern": "[A-Z]{2}", "error": "Zwei Buchstaben"}, "abc", "AB"),
    ],
)
def test_a_format_checks_a_filled_value(form: dict[str, Any], bad: str, good: str) -> None:
    content = _form({"label": "A", "format": form})
    errors = check_typed(content, _typed(bad), required=True)
    assert [e["field"] for e in errors] == ["sections.0.fields.0.value"]
    if form["kind"] == "pattern":
        assert errors[0]["msg"] == "Zwei Buchstaben"
    assert check_typed(content, _typed(good), required=True) == []
    assert check_typed(content, _typed(""), required=True) == []


def test_a_phone_needs_five_digits() -> None:
    content = _form({"label": "Tel", "format": {"kind": "phone"}})
    assert check_typed(content, _typed("12 34"), required=True)


def test_email_phone_and_url_become_links() -> None:
    content = _form(
        {"label": "Mail", "format": {"kind": "email"}},
        {"label": "Tel", "format": {"kind": "phone"}},
        {"label": "Web", "format": {"kind": "url"}},
        {"label": "Zahl", "format": {"kind": "number"}},
    )
    typed = _typed("kim@example.org", "+49 7121 271-0", "https://example.org", "3")
    fields = build_data(content, "T", typed, None)["sections"][0]["fields"]
    assert [f["value"] for f in fields] == [
        {"kind": "link", "text": "kim@example.org", "link": "mailto:kim@example.org"},
        {"kind": "link", "text": "+49 7121 271-0", "link": "tel:+4971212710"},
        {"kind": "link", "text": "https://example.org", "link": "https://example.org"},
        "3",
    ]
    phone = build_data(content, "T", _typed(None, "07121 271-0"), None)["sections"][0]["fields"]
    assert phone[1]["value"]["link"] == "tel:071212710"


def test_a_table_cell_gets_a_link_and_a_sums_value_stays_text() -> None:
    content = read_content(
        {
            "sections": [
                {"kind": "table", "columns": [{"label": "Mail", "format": {"kind": "email"}}]},
                {"kind": "sums", "sums": [{"label": "Web", "format": {"kind": "url"}}]},
            ]
        }
    )
    typed = {"sections": [{"rows": [["kim@example.org"]]}, {"values": ["https://example.org"]}]}
    data = build_data(content, "T", typed, None)
    assert data["sections"][0]["rows"][0]["c1"] == {
        "text": "kim@example.org",
        "link": "mailto:kim@example.org",
    }
    assert data["sections"][1]["rows"][0]["value"] == "https://example.org"
    bad = {"sections": [{"rows": [["x"]]}, {"values": ["y"]}]}
    assert [e["field"] for e in check_typed(content, bad, required=True)] == [
        "sections.0.rows.0.c1",
        "sections.1.rows.0.value",
    ]


def test_a_required_row_needs_a_value_except_in_the_print() -> None:
    content = _form({"label": "Name", "required": True}, {"label": "Frei"})
    errors = check_typed(content, _typed("", ""), required=True)
    assert [e["field"] for e in errors] == ["sections.0.fields.0.value"]
    assert check_typed(content, _typed("", ""), required=False) == []


def test_a_signature_name_has_at_most_200_characters() -> None:
    content = _form({"label": "A"}, signatures=[{"role": "Kasse"}])
    errors = check_typed(content, {"signatures": ["x" * 201]}, required=True)
    assert [e["field"] for e in errors] == ["signatures.0.name"]


@pytest.mark.parametrize(
    "row",
    [
        {"label": "A", "value": {"kind": "element"}},
        {"label": "A", "value": {"kind": "element", "kinds": ["paperless"]}},
        {"label": "A", "value": {"kind": "element", "kinds": ["order", "order"]}},
        {"label": "A", "value": {"kind": "text", "kinds": ["order"]}},
        {"label": "A", "value": {"kind": "amount"}, "format": {"kind": "email"}},
        {"label": "A", "format": {"kind": "pattern", "pattern": "(a"}},
        {"label": "A", "format": {"kind": "pattern", "pattern": "a"}},
        {"label": "A", "format": {"kind": "email", "error": "x"}},
    ],
)
def test_a_wrong_row_is_refused(row: dict[str, Any]) -> None:
    with pytest.raises(ValidationError):
        _form(row)


def test_a_chosen_element_becomes_a_link_object() -> None:
    content = _form(
        {"label": "Antrag", "value": {"kind": "element", "kinds": ["application", "order"]}},
        {"label": "Leer", "value": {"kind": "element", "kinds": ["order"]}},
    )
    typed = _typed({"kind": "application", "id": "a1"}, None)
    assert chosen_elements(content, typed) == {(0, 0): ("application", "a1")}
    data = build_data(content, "T", typed, None, {(0, 0): ("A-1 Rad", "https://x/applications/a1")})
    assert data["sections"][0]["fields"][0]["value"] == {
        "kind": "link",
        "text": "A-1 Rad",
        "link": "https://x/applications/a1",
    }
    assert data["sections"][0]["fields"][1]["value"] is None
    wrong = _typed({"kind": "vote", "id": "v"}, None)
    assert chosen_elements(content, wrong) == {}
    assert [e["field"] for e in check_typed(content, wrong, required=True)] == [
        "sections.0.fields.0.value"
    ]
