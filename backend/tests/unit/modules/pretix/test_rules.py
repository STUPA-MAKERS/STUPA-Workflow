"""Unit tests of the pure rules of the pretix integration.

(spec 003084) the sales hold the counts per product, the sums and the free
places. (spec 003086) one income per payment, one expense per refund. (spec 003296) a
date of a series counts its positions and takes its share of each sum.
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal

from app.modules.pretix.client import Money, Order, Product, Quota
from app.modules.pretix.rules import base_key, candidates, sales_of
from app.modules.pretix.shares import Position


def _order(
    code: str,
    status: str,
    total: str,
    products: tuple[int, ...] = (1,),
    payments: tuple[Money, ...] = (),
    refunds: tuple[Money, ...] = (),
    payment_date: date | None = None,
    positions: tuple[Position, ...] | None = None,
) -> Order:
    return Order(
        code=code,
        status=status,  # type: ignore[arg-type]
        total=Decimal(total),
        payment_date=payment_date,
        positions=positions
        if positions is not None
        else tuple(Position(item=item, price=Decimal(0), subevent=None) for item in products),
        payments=payments,
        refunds=refunds,
    )


_PAID = Money(local_id=1, amount=Decimal("10.00"), on=date(2026, 11, 20))
_REFUND = Money(local_id=2, amount=Decimal("4.00"), on=date(2026, 11, 22))

ORDERS = (
    _order("A", "p", "10.00", (1, 1), payments=(_PAID,), payment_date=date(2026, 11, 19)),
    _order("B", "n", "5.00", (2,)),
    _order("C", "c", "10.00", (1,), payments=(_PAID,), refunds=(_REFUND,)),
    _order("D", "e", "5.00", (2,)),
    _order("E", "p", "0.00", (2,), payments=(Money(local_id=1, amount=Decimal(0), on=None),)),
)


def test_sales_count_each_product_and_sum_the_money() -> None:
    sales = sales_of(
        (Product(id=1, name="Vorverkauf"), Product(id=2, name="Abendkasse")),
        (Quota(name="Einlass", available=7),),
        ORDERS,
    )
    assert sales == {
        "products": [
            {"name": "Vorverkauf", "paid": 2, "pending": 0, "cancelled": 1},
            {"name": "Abendkasse", "paid": 1, "pending": 1, "cancelled": 1},
        ],
        "paidSum": "10.00",
        "refundSum": "4.00",
        "quotas": [{"name": "Einlass", "available": 7}],
    }


def test_each_payment_and_each_refund_is_one_booking() -> None:
    found = candidates(ORDERS)
    assert [(c.source, c.key, c.kind, c.amount, c.on) for c in found] == [
        ("payment", "A-P1", "income", Decimal("10.00"), date(2026, 11, 20)),
        ("payment", "C-P1", "income", Decimal("10.00"), date(2026, 11, 20)),
        ("refund", "C-2", "expense", Decimal("4.00"), date(2026, 11, 22)),
    ]
    assert {c.code for c in found} == {"A", "C"}


def test_a_second_payment_is_a_booking_of_its_own() -> None:
    second = Money(local_id=2, amount=Decimal("5.00"), on=date(2026, 11, 25))
    found = candidates((_order("G", "p", "15.00", payments=(_PAID, second)),))
    assert [(c.key, c.amount) for c in found] == [
        ("G-P1", Decimal("10.00")),
        ("G-P2", Decimal("5.00")),
    ]


def test_a_payment_without_a_day_takes_the_day_of_the_order() -> None:
    (found,) = candidates(
        (
            _order(
                "F",
                "p",
                "3.00",
                payments=(Money(local_id=1, amount=Decimal(3), on=None),),
                payment_date=date(2026, 11, 1),
            ),
        )
    )
    assert found.on == date(2026, 11, 1)


def test_a_cancelled_position_of_a_paid_order_counts_as_cancelled() -> None:
    order = _order(
        "H",
        "p",
        "10.00",
        positions=(
            Position(item=1, price=Decimal(10), subevent=None),
            Position(item=1, price=Decimal(10), subevent=None, canceled=True),
        ),
    )
    sales = sales_of((Product(id=1, name="Ticket"),), (), (order,))
    assert sales["products"] == [{"name": "Ticket", "paid": 1, "pending": 0, "cancelled": 1}]


_TWO_DATES = (
    Position(item=1, price=Decimal(6), subevent=11),
    Position(item=1, price=Decimal(4), subevent=12),
)
_RANK = {11: 0, 12: 1}


def test_a_date_counts_its_positions_and_takes_its_share() -> None:
    refund = Money(local_id=2, amount=Decimal("5.00"), on=date(2026, 12, 2))
    order = _order("J", "p", "10.00", payments=(_PAID,), refunds=(refund,), positions=_TWO_DATES)
    sales = sales_of((Product(id=1, name="Ticket"),), (), (order,), 12, _RANK)
    assert sales["products"] == [{"name": "Ticket", "paid": 1, "pending": 0, "cancelled": 0}]
    assert sales["paidSum"] == "4.00"
    assert sales["refundSum"] == "2.00"


def test_a_payment_of_two_dates_is_one_share_per_date() -> None:
    order = _order("K", "p", "10.00", payments=(_PAID,), positions=_TWO_DATES)
    first = candidates((order,), 11, _RANK)
    second = candidates((order,), 12, _RANK)
    assert [(c.key, c.amount) for c in first] == [("K-P1-D11", Decimal("6.00"))]
    assert [(c.key, c.amount) for c in second] == [("K-P1-D12", Decimal("4.00"))]
    assert candidates((order,), 13, _RANK) == ()
    assert base_key("K-P1-D11") == "K-P1"
    assert base_key("K-P1") == "K-P1"
