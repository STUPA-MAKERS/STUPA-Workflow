"""The metadata, the correspondent and the content hash of a dataset.

(spec 003328) the metadata holds the Type UUID, the Revision UUID and the document UUID
in base64url. (spec 003329) the correspondent is cut with "…" until the symbol fits.
(spec 003333) the hash covers the content and not the metadata or the address.
"""

from __future__ import annotations

import uuid

from app.modules.document_store.dataset import (
    SYMBOL_BYTES,
    content_hash,
    decode_uuid,
    encode_uuid,
    fitted_correspondent,
    metadata,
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
    assert len(str(full).replace("'", '"').replace(" ", "")) <= 88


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
    assert SYMBOL_BYTES == 355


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
