"""The shares of the dates of a series in one order (spec 003296).

An order of a series can hold positions of several dates. The share of a date is the sum of
the prices of its positions, divided by the sum of the prices of all positions; cancelled
positions count too. When all prices are 0, the number of positions counts. Each share is
rounded to the cent, and the rest of the rounding goes to the date with the largest share,
of two equal shares to the earlier date.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from decimal import ROUND_HALF_UP, Decimal

CENT = Decimal("0.01")

#: The weight of each date of an order, in the order of the dates: the earlier first.
type Weights = tuple[tuple[int, Decimal], ...]


@dataclass(frozen=True, slots=True)
class Position:
    """One position of an order: its product, price, date and cancel state."""

    item: int
    price: Decimal
    subevent: int | None
    canceled: bool = False


def weights_of(positions: Iterable[Position], rank: Mapping[int, int] | None = None) -> Weights:
    """Return the weight of each date of the positions, the earlier date first.

    `rank` gives the place of a date in the order of the dates of the series; a date
    without a place goes after the others, by its id.
    """
    rows = tuple(item for item in positions if item.subevent is not None)
    priced = any(item.price > 0 for item in rows)
    totals: dict[int, Decimal] = {}
    for item in rows:
        if (key := item.subevent) is None:
            continue
        add = item.price if priced else Decimal(1)
        totals[key] = totals.get(key, Decimal(0)) + max(add, Decimal(0))
    places = rank or {}
    order = sorted(totals, key=lambda key: (places.get(key, len(places)), key))
    return tuple((key, totals[key]) for key in order)


def split(amount: Decimal, weights: Sequence[tuple[int, Decimal]]) -> dict[int, Decimal]:
    """Split an amount by the weights of the dates; the shares add up to the amount.

    Without a weight above 0 the result is empty.
    """
    total = sum((weight for _key, weight in weights), Decimal(0))
    if total <= 0:
        return {}
    shares = {
        key: (amount * weight / total).quantize(CENT, rounding=ROUND_HALF_UP)
        for key, weight in weights
    }
    rest = amount - sum(shares.values(), Decimal(0))
    if rest:
        largest = max(weights, key=lambda pair: pair[1])[0]
        shares[largest] += rest
    return shares


def share_of(amount: Decimal, weights: Sequence[tuple[int, Decimal]], subevent: int) -> Decimal:
    """Return the share of one date of an amount, 0 for a date without a position."""
    return split(amount, weights).get(subevent, Decimal(0))


def weights_json(weights: Weights) -> list[list[str | int]]:
    """Store the weights as JSON: a list of `[date id, weight]`."""
    return [[key, str(weight)] for key, weight in weights]


def weights_from(raw: object) -> Weights:
    """Read stored weights; a broken row is no weight."""
    rows = raw if isinstance(raw, list) else []
    return tuple(
        (row[0], Decimal(row[1]))
        for row in rows
        if isinstance(row, list)
        and len(row) == 2
        and isinstance(row[0], int)
        and isinstance(row[1], str)
    )
