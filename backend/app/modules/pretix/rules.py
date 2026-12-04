"""Pure rules of the pretix integration: the sales of an event and its bookings.

The sales (spec 003084) hold only sums and numbers
(spec 003088). The bookings (spec 003086) come from the orders: one income
per payment that took money, one expense per finished refund. For a linked date of a series
only its positions count, and each sum is the share of the date (spec 003296).
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from app.modules.pretix.client import Order, Product, Quota
from app.modules.pretix.shares import Position, share_of, weights_of

BookingKind = Literal["income", "expense"]


#: The place of each date in the order of the dates of the series, the earliest first.
type Rank = Mapping[int, int]


def _mine(order: Order, subevent: int | None) -> tuple[Position, ...]:
    """The positions of the order that belong to the link: all, or those of the date."""
    return tuple(item for item in order.positions if subevent is None or item.subevent == subevent)


def _state(order: Order, position: Position) -> str:
    """`paid`, `pending` or `cancelled` of one position (spec 003084).

    A cancelled position and each position of a cancelled or expired order count as
    cancelled, because they hold no place.
    """
    if position.canceled or order.status in ("c", "e"):
        return "cancelled"
    return "paid" if order.status == "p" else "pending"


def _count(orders: Iterable[Order], product_id: int, state: str, subevent: int | None) -> int:
    return sum(
        1
        for order in orders
        for item in _mine(order, subevent)
        if item.item == product_id and _state(order, item) == state
    )


def _part(amount: Decimal, order: Order, subevent: int | None, rank: Rank | None) -> Decimal:
    """The whole amount for a link of the whole event, else the share of the date."""
    if subevent is None:
        return amount
    return share_of(amount, weights_of(order.positions, rank), subevent)


def sales_of(
    products: Iterable[Product],
    quotas: Iterable[Quota],
    orders: Iterable[Order],
    subevent: int | None = None,
    rank: Rank | None = None,
) -> dict[str, object]:
    """Build the stored sales of an event, or of one date, from its products, quotas, orders.

    For a date the caller passes the quotas of the date, and the sums are its shares.
    """
    rows = tuple(orders)
    return {
        "products": [
            {
                "name": product.name,
                "paid": _count(rows, product.id, "paid", subevent),
                "pending": _count(rows, product.id, "pending", subevent),
                "cancelled": _count(rows, product.id, "cancelled", subevent),
            }
            for product in products
        ],
        "paidSum": str(
            sum(
                (
                    _part(order.total, order, subevent, rank)
                    for order in rows
                    if order.status == "p"
                ),
                Decimal(0),
            )
        ),
        "refundSum": str(
            sum(
                (
                    _part(refund.amount, order, subevent, rank)
                    for order in rows
                    for refund in order.refunds
                ),
                Decimal(0),
            )
        ),
        "quotas": [{"name": quota.name, "available": quota.available} for quota in quotas],
    }


@dataclass(frozen=True, slots=True)
class Candidate:
    """One booking that an order asks for.

    Attributes:
        source: `payment` for the income of a payment, `refund` for a refund.
        key: The code of the order with the id of the payment or of the refund, and for a
            date the suffix `-D<id of the date>`.
        kind: `income` or `expense`.
        amount: The sum, always above zero.
        on: The day of the payment or of the refund.
        code: The code of the order, for the text of the booking.
    """

    source: Literal["payment", "refund"]
    key: str
    kind: BookingKind
    amount: Decimal
    on: date | None
    code: str


DATE_MARK = "-D"


def base_key(key: str) -> str:
    """The key of a booking without the suffix of a date."""
    head, mark, tail = key.rpartition(DATE_MARK)
    return head if mark and tail.isdigit() else key


def candidates(
    orders: Iterable[Order], subevent: int | None = None, rank: Rank | None = None
) -> tuple[Candidate, ...]:
    """Return the bookings of the orders: each payment that took money and each refund.

    A payment that pretix refunded later keeps its income and gets its refund as a second
    booking, and a second payment of an order is a booking of its own (spec 003086). For a
    date each booking has the share of the date, and a share of 0 is no booking
    (spec 003296).
    """
    rows = tuple(orders)
    suffix = f"{DATE_MARK}{subevent}" if subevent is not None else ""
    paid = tuple(
        Candidate(
            source="payment",
            key=f"{order.code}-P{payment.local_id}{suffix}",
            kind="income",
            amount=amount,
            on=payment.on or order.payment_date,
            code=order.code,
        )
        for order in rows
        for payment in order.payments
        if (amount := _part(payment.amount, order, subevent, rank)) > 0
    )
    refunds = tuple(
        Candidate(
            source="refund",
            key=f"{order.code}-{refund.local_id}{suffix}",
            kind="expense",
            amount=amount,
            on=refund.on,
            code=order.code,
        )
        for order in rows
        for refund in order.refunds
        if (amount := _part(refund.amount, order, subevent, rank)) > 0
    )
    return paid + refunds
