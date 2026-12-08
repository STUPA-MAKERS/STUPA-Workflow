"""The random numbers of the elements: a letter, ``-`` and eight random characters.

The number uses the digits ``2`` to ``9`` and the capital letters without ``I``, ``L`` and
``O``, because those look like ``0`` and ``1`` (spec 002855). A number in sequence would
show how many elements exist. A table stores the eight characters; the wire shows them
with the letter of the kind, for example ``B-`` for a Bestellung or ``D-`` for a document
(spec 003302).
"""

from __future__ import annotations

import secrets

#: The characters of a number.
NUMBER_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"
#: The count of random characters of a number.
NUMBER_LENGTH = 8


def draw_number() -> str:
    """Draw the eight characters of a new number from a cryptographic random source."""
    return "".join(secrets.choice(NUMBER_ALPHABET) for _ in range(NUMBER_LENGTH))
