"""The texts of the pretix and Mollie bookings: admin templates with placeholders.

An admin writes each text on the page `Pretix` or `Mollie`, with the placeholders `{event}`,
`{code}`, `{id}` and `{reference}` (spec 003243). The code holds no text of a booking: an
empty template gives the reference of the booking alone. A save with a different
placeholder answers 422 `template_placeholder_unknown`.
"""

from __future__ import annotations

import re
from collections.abc import Mapping
from dataclasses import dataclass

from app.shared.errors import ValidationProblem

#: The placeholders that a template can hold (spec 003243).
PLACEHOLDERS = frozenset({"event", "code", "id", "reference"})

#: The longest template that a field takes.
MAX_LENGTH = 200

_PLACEHOLDER = re.compile(r"\{([^{}]*)\}")
_SPACES = re.compile(r"\s+")


@dataclass(frozen=True, slots=True)
class Values:
    """The values of the placeholders of one booking; an unknown value is empty."""

    reference: str
    event: str = ""
    code: str = ""
    id: str = ""

    def of(self) -> Mapping[str, str]:
        """Return the values by the name of their placeholder."""
        return {"event": self.event, "code": self.code, "id": self.id, "reference": self.reference}


def check(field: str, template: str | None) -> str | None:
    """Return the template without spaces at its ends, or None for an empty one.

    Raises:
        ValidationProblem: The template names a placeholder that does not exist (422
            `template_placeholder_unknown`).
    """
    text = (template or "").strip()
    if not text:
        return None
    unknown = sorted({name for name in _PLACEHOLDER.findall(text) if name not in PLACEHOLDERS})
    if unknown:
        raise ValidationProblem(
            "The text names a placeholder that does not exist.",
            code="template_placeholder_unknown",
            errors=[{"field": field, "msg": f"unknown placeholder: {', '.join(unknown)}"}],
        )
    return text


def render(template: str | None, values: Values) -> str:
    """Return the description of a booking: the template with its values, else the reference.

    Spaces and dashes at the ends go, so a text whose `{event}` is empty ends clean.
    """
    if not template:
        return values.reference
    found = values.of()
    text = _PLACEHOLDER.sub(lambda match: found.get(match.group(1), match.group(0)), template)
    return _SPACES.sub(" ", text).strip(" –-") or values.reference
