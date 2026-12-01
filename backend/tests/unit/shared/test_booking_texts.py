"""Unit tests of the texts of the pretix and Mollie bookings (spec 003243)."""

from __future__ import annotations

import pytest

from app.shared.booking_texts import Values, check, render
from app.shared.errors import ValidationProblem


def test_a_template_gets_its_values() -> None:
    values = Values(reference="ABC12", event="Party", code="ABC12", id="ABC12-P1")
    assert render("Ticket {code} – {event}", values) == "Ticket ABC12 – Party"


def test_an_empty_template_gives_the_reference_alone() -> None:
    assert render(None, Values(reference="ABC12", code="ABC12")) == "ABC12"
    assert render("", Values(reference="stl_1")) == "stl_1"


def test_an_empty_value_leaves_no_dash_at_the_end() -> None:
    assert render("Ticket {code} – {event}", Values(reference="A", code="A")) == "Ticket A"


def test_a_template_of_only_empty_values_gives_the_reference() -> None:
    assert render("{event}", Values(reference="tr_1")) == "tr_1"


def test_check_strips_and_empties() -> None:
    assert check("textIncome", "  Ticket {code} ") == "Ticket {code}"
    assert check("textIncome", "   ") is None
    assert check("textIncome", None) is None


def test_check_refuses_an_unknown_placeholder() -> None:
    with pytest.raises(ValidationProblem) as err:
        check("textIncome", "Ticket {name}")
    assert err.value.code == "template_placeholder_unknown"
