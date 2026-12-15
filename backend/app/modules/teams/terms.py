"""Pure helpers for the terms of memberships: overlap, holders per day, join."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta
from functools import reduce
from itertools import accumulate


def overlaps(a_from: date, a_until: date | None, b_from: date, b_until: date | None) -> bool:
    """Tell if two terms share a day (an open end runs forever)."""
    return (b_until is None or a_from <= b_until) and (a_until is None or b_from <= a_until)


def most_on_one_day(terms: Sequence[tuple[date, date | None]], since: date) -> int:
    """Return the most terms that hold on one day from ``since`` on."""
    current = tuple((start, end) for start, end in terms if end is None or end >= since)
    events = sorted(
        [(max(start, since), 1) for start, _ in current]
        + [(end + timedelta(days=1), -1) for _, end in current if end is not None]
    )
    return max(accumulate((step for _, step in events), initial=0))


def join_terms[T](
    terms: Sequence[tuple[T, date, date | None]],
) -> list[tuple[list[T], date, date | None]]:
    """Join the terms that overlap or touch (spec 003511).

    Each result names the joined items, the earliest start and the latest end (None
    when one of them has no end). Two terms with a gap of one day stay apart.
    """

    def step(
        groups: tuple[tuple[list[T], date, date | None], ...], term: tuple[T, date, date | None]
    ) -> tuple[tuple[list[T], date, date | None], ...]:
        item, start, end = term
        if groups:
            items, g_start, g_end = groups[-1]
            if g_end is None or start <= g_end + timedelta(days=1):
                joined_end = None if g_end is None or end is None else max(g_end, end)
                return (*groups[:-1], ([*items, item], g_start, joined_end))
        return (*groups, ([item], start, end))

    return list(reduce(step, sorted(terms, key=lambda t: t[1]), ()))
