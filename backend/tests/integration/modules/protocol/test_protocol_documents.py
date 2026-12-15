"""Each protocol PDF is a version of a document of its variant (spec 003352).

The render sends a dataset of the format ``minutes`` to the document service. A protocol
has two documents, ``internal`` and ``public``, with ``from`` = the protocol. A render with
new content adds a version to the document of its variant (spec 003333).
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import cast
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.document_pages.types import DocumentTypes, TypeTexts
from app.modules.document_store.models import Document, DocumentType, DocumentVersion
from app.modules.files.storage import ObjectStorage
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.dataset import NAME_BAR
from app.modules.protocol.service import ProtocolService
from app.modules.teams.members import meeting_team
from app.modules.teams.models import Team
from tests._support.document_service import FakeDocumentClient, echo_printer
from tests._support.teams_db import add_membership, drop_memberships, gremium_role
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


def _service(
    session: AsyncSession, storage: _Storage, client: FakeDocumentClient
) -> ProtocolService:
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
                gremium = await meeting_team(session, protocol.gremium_id)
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
    assert set(internal["metadata"]) == {"t", "r", "d", "v"}
    assert internal["uri"].endswith(f"/documents/{documents[0].id}")
    assert internal["data"]["date"]
    assert all(row.get("name") in (None, NAME_BAR) for row in public["data"].get("signatures", []))


async def test_the_rerender_always_adds_a_version(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 003362): without the compare the same content adds a version."""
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
        numbers = (
            await session.scalars(
                select(DocumentVersion.number)
                .where(DocumentVersion.document_id == documents[0].id)
                .order_by(DocumentVersion.number)
            )
        ).all()
        assert list(numbers) == [1, 2]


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


async def test_the_final_protocol_keeps_the_name_of_the_role_holder(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 003350, 003381): the finalization stores the chair; a later render keeps it."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    tag = uuid4().hex[:8]
    async with maker() as session:
        ada = PrincipalRow(sub=f"ada-{tag}", display_name="Ada", email=f"ada-{tag}@x.de")
        bo = PrincipalRow(sub=f"bo-{tag}", display_name="Bo", email=f"bo-{tag}@x.de")
        session.add_all([ada, bo])
        await session.flush()
        role = await gremium_role(session, s.gremium_id, f"chair-{tag}")
        await add_membership(session, ada.id, role)
        team = await session.get(Team, s.gremium_id)
        assert team is not None
        team.chair_role_id = role
        row = await session.scalar(select(DocumentType).where(DocumentType.kind == "protocol"))
        assert row is not None
        signature = {"role": "Vorsitz", "signer": "chair"}
        await DocumentTypes(session).save(
            row, TypeTexts(None, None, None, {"signatures": [signature]}), "admin"
        )
        await session.commit()
        ids = (ada.id, bo.id, role)
    storage, client = _Storage(), FakeDocumentClient(echo=True)
    async with maker() as session:
        await _service(session, storage, client).finalize(s.protocol_id, now=datetime.now(UTC))
    async with maker() as session:
        await drop_memberships(session, ids[0])
        await add_membership(session, ids[1], ids[2])
        await session.commit()
    async with maker() as session:
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None and protocol.status == "final"
        await _service(session, storage, client)._render_both(
            protocol, mail_public=False, compare=False
        )
        await session.commit()
    internal = [d for d in client.datasets if d["data"].get("signatures")]
    assert [d["data"]["signatures"][0]["name"] for d in internal] == ["Ada", None, "Ada", None]
