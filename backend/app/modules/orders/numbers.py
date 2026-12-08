"""The number of a Bestellung: ``B-`` and eight random characters (spec 002855).

The characters come from :mod:`app.shared.numbers`. The table stores the eight characters;
the wire shows them with ``B-``.
"""

from __future__ import annotations

from app.shared.numbers import NUMBER_ALPHABET, NUMBER_LENGTH, draw_number

__all__ = ["NUMBER_ALPHABET", "NUMBER_LENGTH", "draw_number", "format_number"]


def format_number(number: str) -> str:
    """Render the number of a Bestellung with its ``B-``."""
    return f"B-{number}"
