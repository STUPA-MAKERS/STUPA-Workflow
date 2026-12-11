"""Pure rules, numbers and schemas of the Bestellungen.

(spec 002851) the fields, (spec 002853) the statuses, (spec 002855) the
number, (spec 002856) the link, (spec 002852) the buyer of an Auslage, (spec 002860) the position
ids and
(spec 002868) the sum. (spec 002874) the real price from the invoice. (spec 003441) the booking
state.
"""

from __future__ import annotations

from decimal import Decimal

import pytest
from pydantic import ValidationError

from app.modules.applications.position_ids import position_ids
from app.modules.orders.numbers import NUMBER_ALPHABET, draw_number, format_number
from app.modules.orders.rules import (
    billing_of,
    buyer_missing,
    orders_sum,
    over_by,
    price,
    price_from_invoice,
    url_valid,
)
from app.modules.orders.schemas import OrderCreate, OrderStatusIn


def test_number_form_and_difference() -> None:
    first, second = draw_number(), draw_number()
    assert len(first) == 8
    assert set(first) <= set(NUMBER_ALPHABET)
    assert first != second
    assert format_number("7K3QX9MD") == "B-7K3QX9MD"


@pytest.mark.parametrize(
    ("url", "ok"),
    [
        ("https://shop.example/artikel/1", True),
        ("HTTP://shop.example", True),
        ("javascript:alert(1)", False),
        ("ftp://x", False),
        ("https://" + "a" * 2000, False),
    ],
)
def test_link_is_http_or_https(url: str, ok: bool) -> None:
    assert url_valid(url) is ok


def test_an_auslage_needs_its_buyer() -> None:
    assert buyer_missing("outlay", None, None)
    assert buyer_missing("outlay", None, "  ")
    assert not buyer_missing("outlay", None, "Anna")
    assert not buyer_missing("outlay", "id", None)
    assert not buyer_missing("order", None, None)


def test_position_ids_come_from_every_list_with_offers() -> None:
    data = {
        "title": "Regal",
        "kosten": [
            {"id": "p1", "label": "Regal", "offers": [{"value": 10}]},
            {"label": "ohne id", "offers": []},
            "kein Objekt",
        ],
        "mehr": [{"id": "p2", "offers": []}],
        "tabelle": [{"id": "zeile"}],
        "zahl": 3,
    }
    assert position_ids(data) == frozenset({"p1", "p2"})
    assert position_ids({}) == frozenset()


def test_sum_leaves_out_a_bestellung_in_the_phase_void() -> None:
    """(spec 003036): the phase ``void`` does not count to the sum."""
    rows = [
        ("open", Decimal("112.50"), Decimal("100.00")),
        ("open", None, Decimal("20.00")),
        ("done", None, None),
        ("void", Decimal("999.00"), None),
    ]
    assert orders_sum(rows) == Decimal("132.50")
    assert orders_sum([]) == Decimal(0)
    assert price(None, Decimal(5)) == Decimal(5)
    assert price(Decimal(7), Decimal(5)) == Decimal(7)
    assert price(None, None) is None


def test_warning_only_above_the_approved_amount() -> None:
    assert over_by(Decimal("132.50"), Decimal("100.00")) == Decimal("32.50")
    assert over_by(Decimal("100.00"), Decimal("100.00")) is None
    assert over_by(Decimal("100.00"), None) is None


def test_schema_accepts_the_required_fields_only() -> None:
    order = OrderCreate.model_validate({"title": " Regal "})
    assert (order.title, order.kind, order.status, order.position_ids) == (
        "Regal",
        "order",
        None,
        (),
    )


@pytest.mark.parametrize(
    "body",
    [
        {"title": "x" * 201},
        {"title": ""},
        {"title": "Regal", "plannedAmount": "1.234"},
        {"title": "Regal", "actualAmount": "-1"},
        {"title": "Regal", "status": "x" * 41},
        {"title": "Regal", "kind": "gift"},
        {"title": "Regal", "unknown": 1},
    ],
)
def test_schema_refuses(body: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        OrderCreate.model_validate(body)


def test_status_body_takes_any_key_of_the_list() -> None:
    """(spec 003035): the service checks the key against the list."""
    assert OrderStatusIn.model_validate({"status": "returned", "version": 1}).status == "returned"
    with pytest.raises(ValidationError):
        OrderStatusIn.model_validate({"status": "x" * 41, "version": 1})


def test_the_invoice_fills_only_an_empty_price_of_its_only_bestellung() -> None:
    """(spec 002874): the gross amount for the first Bestellung, no price for a second one."""
    gross = Decimal("72.50")
    assert price_from_invoice(None, gross, 0) == gross
    assert price_from_invoice(None, gross, 1) is None
    assert price_from_invoice(Decimal("70.00"), gross, 0) == Decimal("70.00")


@pytest.mark.parametrize(
    ("cost", "booked", "billing"),
    [
        ("60.00", "0", "unbooked"),
        ("60.00", "20.00", "unbooked"),
        (None, "0", "unbooked"),
        ("60.00", "60.00", "booked"),
        ("60.00", "75.00", "booked"),
        (None, "20.00", "booked"),
    ],
)
def test_the_booking_state_of_a_bestellung(cost: str | None, booked: str, billing: str) -> None:
    """(spec 003441): booked when the bookings reach the price, else with one booking."""
    price_of = Decimal(cost) if cost is not None else None
    assert billing_of(price_of, Decimal(booked)) == billing
