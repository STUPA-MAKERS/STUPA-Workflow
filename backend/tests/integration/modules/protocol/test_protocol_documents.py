"""Each protocol PDF is a version of a document of its variant (spec 003352).

The render sends a dataset of the format ``minutes`` to the document service. A protocol
has two documents, ``internal`` and ``public``, with ``from`` = the protocol. A render with
new content adds a version to the document of its variant (spec 003333).
"""

from __future__ import annotations

from typing import cast

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.document_store.models import Document, DocumentVersion
from app.modules.files.storage import ObjectStorage
from app.modules.gremien.models import Gremium
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.dataset import NAME_BAR
from app.modules.protocol.service import ProtocolService
from tests._support.document_service import FakeDocumentClient, echo_printer
from tests.integration.modules.livevote.conftest import seed

pytestmark = pytest.mark.integration


class _Storage:
    def __init__(self) -> None:
        self.blobs: dict[str, bytes] = {}

    async def put(self, key: str, data: bytes, content_type: str) -> None:
        self.blobs[key] = data

    async def get(self, key: str) -> bytes:
        return self.blobs[key]

    async def remove(self, key: str) -> None:
        self.blobs.pop(key, None)


def _service(session: AsyncSession, storage: _Storage, client: FakeDocumentClient) -> ProtocolService:
    return ProtocolService(
        session, storage=cast("ObjectStorage", storage), printer=echo_printer(client)
    )


async def _documents(session: AsyncSession, protocol_id: object) -> list[Document]:
    return list(
        (
            await session.scalars(
                select(Document)
                .where(Document.from_kind == "protocol", Document.from_id == protocol_id)
                .order_by(Document.variant)
            )
        ).all()
    )


async def test_the_render_makes_one_document_per_variant_and_a_change_a_version(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 003336, 003352, 003333): two documents; equal content adds no version."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    storage, client = _Storage(), FakeDocumentClient(echo=True)
    for round_ in range(3):
        async with maker() as session:
            protocol = await session.get(Protocol, s.protocol_id)
            assert protocol is not None
            if round_ == 2:
                gremium = await session.get(Gremium, protocol.gremium_id)
                assert gremium is not None
                gremium.name = "Neuer Name"
            await _service(session, storage, client)._render_both(protocol, mail_public=False)
            await session.commit()
    async with maker() as session:
        documents = await _documents(session, s.protocol_id)
        assert [d.variant for d in documents] == ["internal", "public"]
        assert [d.format for d in documents] == ["minutes", "minutes"]
        versions = (
            await session.scalars(
                select(DocumentVersion).where(DocumentVersion.document_id == documents[0].id)
            )
        ).all()
        assert sorted(v.number for v in versions) == [1, 2]
        assert {v.created_by for v in versions} == {None}
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert protocol.pdf_storage_key == f"documents/{documents[0].id}/2.pdf"
        assert protocol.public_pdf_storage_key is not None
        assert protocol.public_pdf_storage_key.startswith(f"documents/{documents[1].id}/")
    internal = client.datasets[0]
    public = client.datasets[1]
    assert internal["format"] == "minutes"
    assert set(internal["metadata"]) == {"t", "r", "d"}
    assert internal["uri"].endswith(f"/documents/{documents[0].id}")
    assert internal["data"]["date"]
    assert all(row.get("name") in (None, NAME_BAR) for row in public["data"].get("signatures", []))


async def test_the_rerender_always_adds_a_marked_version(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 003362, 003376): without the compare the render adds a version."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    storage, client = _Storage(), FakeDocumentClient()
    for compare in (True, False):
        async with maker() as session:
            protocol = await session.get(Protocol, s.protocol_id)
            assert protocol is not None
            await _service(session, storage, client)._render_both(
                protocol, mail_public=False, compare=compare
            )
            await session.commit()
    async with maker() as session:
        documents = await _documents(session, s.protocol_id)
        flags = (
            await session.execute(
                select(DocumentVersion.number, DocumentVersion.rerendered)
                .where(DocumentVersion.document_id == documents[0].id)
                .order_by(DocumentVersion.number)
            )
        ).all()
        assert [tuple(f) for f in flags] == [(1, False), (2, True)]


async def test_a_draft_render_is_no_document(maker: async_sessionmaker[AsyncSession]) -> None:
    """The draft with its watermark is a view that stores nothing (spec 000925, 003337)."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    client = FakeDocumentClient()
    async with maker() as session:
        svc = _service(session, _Storage(), client)
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert await svc._render_pdf(protocol, watermark="Entwurf") is not None
        found = await session.scalar(select(Document).where(Document.from_id == s.protocol_id))
        assert found is None
    assert client.datasets[0]["data"]["watermark"] == "Entwurf"
    assert client.datasets[0]["uri"].endswith(f"/meetings/{s.meeting_id}")
    assert "d" not in client.datasets[0]["metadata"]
