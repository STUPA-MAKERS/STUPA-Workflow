"""Unit tests of the shares of the dates of an order (spec 003296)."""

from __future__ import annotations

from decimal import Decimal

from app.modules.pretix.shares import (
    Position,
    share_of,
    split,
    weights_from,
    weights_json,
    weights_of,
)


def _pos(price: str, subevent: int | None, canceled: bool = False) -> Position:
    return Position(item=1, price=Decimal(price), subevent=subevent, canceled=canceled)


def test_a_payment_splits_by_the_prices_of_the_positions() -> None:
    weights = weights_of((_pos("6.00", 1), _pos("4.00", 2)))
    assert split(Decimal("10.00"), weights) == {1: Decimal("6.00"), 2: Decimal("4.00")}


def test_free_positions_split_by_their_number() -> None:
    weights = weights_of((_pos("0", 1), _pos("0", 1), _pos("0", 2)))
    assert split(Decimal("10.00"), weights) == {1: Decimal("6.67"), 2: Decimal("3.33")}


def test_a_cancelled_position_counts_too() -> None:
    weights = weights_of((_pos("5.00", 1), _pos("5.00", 2, canceled=True)))
    assert share_of(Decimal("10.00"), weights, 2) == Decimal("5.00")


def test_the_rest_goes_to_the_largest_share_and_on_a_tie_to_the_earlier_date() -> None:
    weights = weights_of((_pos("1", 7), _pos("1", 8), _pos("1", 9)), {9: 0, 8: 1, 7: 2})
    assert [key for key, _w in weights] == [9, 8, 7]
    shares = split(Decimal("10.00"), weights)
    assert shares == {9: Decimal("3.34"), 8: Decimal("3.33"), 7: Decimal("3.33")}
    assert sum(shares.values()) == Decimal("10.00")


def test_a_date_without_a_position_takes_nothing() -> None:
    weights = weights_of((_pos("6.00", 1),))
    assert share_of(Decimal("10.00"), weights, 2) == Decimal(0)
    assert split(Decimal("10.00"), ()) == {}
    assert weights_of((_pos("6.00", None),)) == ()


def test_the_weights_survive_json() -> None:
    weights = weights_of((_pos("6.00", 1), _pos("4.50", 2)))
    assert weights_from(weights_json(weights)) == weights
    assert weights_from("broken") == ()
    assert weights_from([[1, 2], ["x", "1"], [3, "1.5"]]) == ((3, Decimal("1.5")),)
