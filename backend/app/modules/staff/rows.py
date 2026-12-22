"""One helper for the writes on a stored row."""

from __future__ import annotations


def put[T](row: T, **values: object) -> T:
    """Set ``values`` on a row and return the row."""
    for name, value in values.items():
        setattr(row, name, value)
    return row
