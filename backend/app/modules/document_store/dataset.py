"""The parts of a dataset that the platform computes (spec 003306, 003328, 003329, 003333).

* ``metadata``: the Type UUID, the Revision UUID and the UUID of the document, each as
  16 bytes in base64url without padding, and the number of the version (spec 003328).
* The correspondent that fits the symbol of the ID field (spec 003329; rule 000040 of
  STUPA-MAKERS/templates).
* The hash of the content of a dataset (spec 003333).
"""

from __future__ import annotations

import base64
import hashlib
import json
import uuid
from typing import Any

from app.modules.document_store.signing import canonical

#: The largest JSON object of the symbol without the key ``page`` in bytes (rule 000040 of
#: STUPA-MAKERS/templates): 355 bytes less the 11 bytes that the service keeps for ``page``.
SYMBOL_BYTES = 344
_ELLIPSIS = "…"
_UUID_TEXT = 22
_UUID_BYTES = 16
_DATE_LENGTH = 10


def encode_uuid(value: uuid.UUID) -> str:
    """The 16 bytes of a UUID in base64url without padding: 22 characters (spec 003328)."""
    return base64.urlsafe_b64encode(value.bytes).decode("ascii").rstrip("=")


def decode_uuid(text: object) -> uuid.UUID | None:
    """The UUID of a text of (spec 003328), else None."""
    if not isinstance(text, str) or len(text) != _UUID_TEXT:
        return None
    try:
        raw = base64.urlsafe_b64decode(text + "==")
    except ValueError:
        return None
    if len(raw) != _UUID_BYTES or encode_uuid(uuid.UUID(bytes=raw)) != text:
        return None
    return uuid.UUID(bytes=raw)


def metadata(
    type_id: uuid.UUID,
    revision_id: uuid.UUID,
    document_id: uuid.UUID | None,
    version: int | None = None,
) -> dict[str, str | int]:
    """The object ``metadata``: ``t``, ``r`` and, for a version, ``d`` and ``v`` (spec 003328)."""
    return {
        "t": encode_uuid(type_id),
        "r": encode_uuid(revision_id),
        **({"d": encode_uuid(document_id), "v": version or 1} if document_id is not None else {}),
    }


def printed_version(found: dict[str, Any]) -> int | None:
    """The number ``v`` of the metadata of a read, else None (spec 003307, 003328)."""
    value = found.get("v")
    return value if isinstance(value, int) and not isinstance(value, bool) and value >= 1 else None


def _symbol_bytes(dataset: dict[str, Any], correspondent: str | None) -> int:
    """The bytes of the object of the symbol with the title ``…`` and without ``page``."""
    data = dataset.get("data")
    day = data.get("date") if isinstance(data, dict) else None
    facts = {
        "number": dataset.get("type"),
        "edition": dataset.get("version"),
        "uri": dataset.get("uri"),
        "title": _ELLIPSIS,
        "correspondent": correspondent,
        "date": day if isinstance(day, str) and len(day) == _DATE_LENGTH else None,
        "data": dataset.get("metadata") or None,
    }
    present = {key: value for key, value in facts.items() if value is not None}
    text = json.dumps(present, ensure_ascii=False, separators=(",", ":"))
    return len(text.encode("utf-8"))


def fitted_correspondent(dataset: dict[str, Any]) -> str | None:
    """The correspondent of a dataset, shortened with ``…`` to fit the symbol (spec 003329).

    The text loses one letter at a time from its end until the object of the symbol has at
    most 344 bytes. A text that fits stays as it is.
    """
    text = dataset.get("correspondent")
    if not isinstance(text, str) or _symbol_bytes(dataset, text) <= SYMBOL_BYTES:
        return text
    cut = next(
        (
            n
            for n in range(len(text), 0, -1)
            if _symbol_bytes(dataset, text[:n] + _ELLIPSIS) <= SYMBOL_BYTES
        ),
        0,
    )
    return text[:cut] + _ELLIPSIS if cut > 0 else None


def content_hash(dataset: dict[str, Any]) -> str:
    """The SHA-256 of the content of a dataset in RFC 8785 (spec 003333).

    It covers ``format``, ``type``, ``version``, ``correspondent`` and ``data``, and not
    ``metadata``, ``uri`` and ``signature``.
    """
    content = {
        key: dataset.get(key) for key in ("format", "type", "version", "correspondent", "data")
    }
    return hashlib.sha256(canonical(content)).hexdigest()
