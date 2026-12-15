"""Pure helpers for the terms of memberships: overlap, holders per day, join."""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, timedelta


def overlaps(a_from: date, a_until: date | None, b_from: date, b_until: date | None) -> bool:
    """Tell if two terms share a day (an open end runs forever)."""
    return (b_until is None or a_from <= b_until) and (a_until is None or b_from <= a_until)


def most_on_one_day(terms: Sequence[tuple[date, date | None]], since: date) -> int:
    """Return the most terms that hold on one day from ``since`` on."""
    events: list[tuple[date, int]] = []
    for start, end in terms:
        if end is not None and end < since:
            continue
        events.append((max(start, since), 1))
        if end is not None:
            events.append((end + timedelta(days=1), -1))
    count = best = 0
    for _, step in sorted(events, key=lambda e: (e[0], e[1])):
        count += step
        best = max(best, count)
    return best


def join_terms[T](
    terms: Sequence[tuple[T, date, date | None]],
) -> list[tuple[list[T], date, date | None]]:
    """Join the terms that overlap or touch (spec 003511).

    Each result names the joined items, the earliest start and the latest end (None
    when one of them has no end). Two terms with a gap of one day stay apart.
    """
    groups: list[tuple[list[T], date, date | None]] = []
    for item, start, end in sorted(terms, key=lambda t: t[1]):
        if groups:
            items, g_start, g_end = groups[-1]
            if g_end is None or start <= g_end + timedelta(days=1):
                new_end = None if g_end is None or end is None else max(g_end, end)
                groups[-1] = ([*items, item], g_start, new_end)
                continue
        groups.append(([item], start, end))
    return groups
