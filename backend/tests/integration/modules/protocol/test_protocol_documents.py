"""Each protocol PDF is a version of a document of its variant (spec 003315).

The render sends a dataset of type VS-GRE-PRO-01 to the document service. A protocol
has two documents, ``internal`` and ``public``, with ``from`` = the protocol, and each
new render adds a version to the document of its variant.
"""

from __future__ import annotations

from typing import cast

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.document_store.models import Document, DocumentVersion
from app.modules.files.storage import ObjectStorage
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.dataset import NAME_BAR, PROTOCOL_EDITION, PROTOCOL_TYPE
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


async def test_two_renders_give_two_documents_with_two_versions(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 003315): ``internal`` and ``public``, each with two versions, from the protocol."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    storage, client = _Storage(), FakeDocumentClient()
    for _ in range(2):
        async with maker() as session:
            svc = ProtocolService(
                session,
                storage=cast("ObjectStorage", storage),
                printer=echo_printer(client),
            )
            protocol = await session.get(Protocol, s.protocol_id)
            assert protocol is not None
            await svc._render_pdf(protocol, public=False)
            await svc._render_pdf(protocol, public=True)
            await session.commit()
    async with maker() as session:
        documents = (
            await session.scalars(
                select(Document).where(
                    Document.from_kind == "protocol", Document.from_id == s.protocol_id
                )
            )
        ).all()
        assert sorted(d.variant or "" for d in documents) == ["internal", "public"]
        assert {(d.doc_type, d.edition, d.current) for d in documents} == {
            (PROTOCOL_TYPE, PROTOCOL_EDITION, 2)
        }
        for document in documents:
            versions = (
                await session.scalars(
                    select(DocumentVersion).where(DocumentVersion.document_id == document.id)
                )
            ).all()
            assert sorted(v.number for v in versions) == [1, 2]
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        internal = next(d for d in documents if d.variant == "internal")
        assert protocol.pdf_storage_key is not None
        assert protocol.pdf_storage_key.startswith(f"documents/{internal.id}/")
    internal_data = client.datasets[0]["data"]
    public_data = client.datasets[1]["data"]
    assert client.datasets[0]["type"] == PROTOCOL_TYPE
    assert internal_data["meeting"]["date"]
    assert public_data["secretary"] == NAME_BAR
    assert "keepers" not in public_data["meeting"]


async def test_a_draft_render_is_no_document(maker: async_sessionmaker[AsyncSession]) -> None:
    """The draft with its watermark goes to the members and stores nothing (spec 000925)."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    client = FakeDocumentClient()
    async with maker() as session:
        svc = ProtocolService(
            session, storage=cast("ObjectStorage", _Storage()), printer=echo_printer(client)
        )
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert await svc._render_pdf(protocol, watermark="Entwurf") is not None
        found = await session.scalar(select(Document).where(Document.from_id == s.protocol_id))
        assert found is None
    assert client.datasets[0]["data"]["watermark"] == "Entwurf"
    assert client.datasets[0]["uri"].endswith(f"/meetings/{s.meeting_id}")
