"""The metadata, the correspondent and the content hash of a dataset.

(spec 003328) the metadata holds the Type UUID, the Revision UUID and the document UUID
in base64url and the version number. (spec 003329) the correspondent is cut with "…"
until the symbol fits.
(spec 003333) the hash covers the content and not the metadata or the address.
"""

from __future__ import annotations

import json
import uuid
from typing import Any

from app.modules.document_store.dataset import (
    SYMBOL_BYTES,
    content_hash,
    decode_uuid,
    encode_uuid,
    fitted_correspondent,
    metadata,
    printed_version,
)

_TYPE = uuid.UUID("2b9d6c1e-8f40-4a37-b5c2-91e0d3a47f68")


def test_a_uuid_is_22_characters_of_base64url() -> None:
    text = encode_uuid(_TYPE)
    assert text == "K51sHo9ASje1wpHg06R_aA"
    assert decode_uuid(text) == _TYPE
    assert decode_uuid("short") is None
    assert decode_uuid(3) is None
    assert decode_uuid("!" * 22) is None
    assert decode_uuid("K51sHo9ASje1wpHg06R_aB") is None


def test_the_metadata_has_a_document_only_for_a_version() -> None:
    revision = uuid.uuid4()
    document = uuid.uuid4()
    empty = metadata(_TYPE, revision, None)
    assert set(empty) == {"t", "r"}
    full = metadata(_TYPE, revision, document)
    assert decode_uuid(full["d"]) == document
    assert full["v"] == 1


def test_the_metadata_of_version_1_has_94_bytes() -> None:
    found = metadata(
        uuid.UUID("2b9d6c1e-8f40-4a37-b5c2-91e0d3a47f68"),
        uuid.UUID("c4a1e7d2-3b56-4f89-a0cd-5e6f7a8b9c0d"),
        uuid.UUID("7f3c2a10-5b1e-4c7a-9d2f-0a1b2c3d4e5f"),
        1,
    )
    text = json.dumps(found, separators=(",", ":"))
    assert text == (
        '{"t":"K51sHo9ASje1wpHg06R_aA","r":"xKHn0jtWT4mgzV5veoucDQ",'
        '"d":"fzwqEFseTHqdLwobLD1OXw","v":1}'
    )
    assert len(text.encode()) == 94
    assert printed_version(found) == 1
    assert printed_version({"v": True}) is None
    assert printed_version({"v": 0}) is None


def _dataset(correspondent: str | None) -> dict[str, object]:
    return {
        "format": "form",
        "type": "VS-FIN-KAS-01",
        "version": "2026-12.1",
        "uri": "https://workflow.example.org/documents/" + str(uuid.uuid4()),
        "correspondent": correspondent,
        "metadata": metadata(_TYPE, uuid.uuid4(), uuid.uuid4()),
        "data": {"title": "Kasse", "date": "2026-12-09", "sections": []},
    }


def test_a_short_correspondent_stays_and_a_long_one_is_cut() -> None:
    assert fitted_correspondent(_dataset("Studierendenparlament")) == "Studierendenparlament"
    assert fitted_correspondent(_dataset(None)) is None
    cut = fitted_correspondent(_dataset("Ä" * 300))
    assert cut is not None
    assert cut.endswith("…")
    assert len(cut) < 300
    assert SYMBOL_BYTES == 344


def _symbol_length(dataset: dict[str, Any], correspondent: str) -> int:
    facts = {
        "number": dataset["type"],
        "edition": dataset["version"],
        "uri": dataset["uri"],
        "title": "…",
        "correspondent": correspondent,
        "date": dataset["data"]["date"],
        "data": dataset["metadata"],
    }
    return len(json.dumps(facts, ensure_ascii=False, separators=(",", ":")).encode())


def test_the_object_of_344_bytes_keeps_the_correspondent() -> None:
    base = _dataset("")
    size = next(n for n in range(400) if _symbol_length(base, "x" * n) == SYMBOL_BYTES)
    assert fitted_correspondent(_dataset("x" * size)) == "x" * size
    longer = fitted_correspondent(_dataset("x" * (size + 1)))
    assert longer is not None
    assert longer.endswith("…")
    assert _symbol_length(base, longer) <= SYMBOL_BYTES


def test_a_correspondent_without_room_goes() -> None:
    dataset = _dataset("x" * 50)
    dataset["uri"] = "https://w/" + "u" * 400
    assert fitted_correspondent(dataset) is None


def test_the_hash_covers_the_content_only() -> None:
    one = _dataset("A")
    two = {**one, "uri": "https://other", "metadata": {"t": "x"}, "signature": {"value": "s"}}
    assert content_hash(one) == content_hash(two)
    three = {**one, "data": {"title": "Neu", "sections": []}}
    assert content_hash(one) != content_hash(three)
    assert content_hash({**one, "correspondent": "B"}) != content_hash(one)
