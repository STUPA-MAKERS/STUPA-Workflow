"""Which filed versions carry the tag `Ersetzt` (spec 002521).

The Paperless document of a version carries the tag while the version is not the archive
version of its document (`sources.archive_number`): a newer version replaced it. When a
person makes the version current again, the tag goes away, and the version that was
current gets it. A version of the rerender job is never the archive version, so the
document before it keeps its state (spec 003376).
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import ColumnElement, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.document_store.models import Document, DocumentVersion
from app.modules.paperless.filings import BATCH, REPLACING_KINDS
from app.modules.paperless.models import PaperlessFiling
from app.modules.paperless_filing.sources import archive_number


async def _filed(
    session: AsyncSession, *where: ColumnElement[bool]
) -> tuple[tuple[UUID, int], ...]:
    rows = await session.execute(
        select(PaperlessFiling.id, PaperlessFiling.document_id)
        .join(DocumentVersion, DocumentVersion.id == PaperlessFiling.version_id)
        .join(Document, Document.id == DocumentVersion.document_id)
        .where(
            PaperlessFiling.kind.in_(REPLACING_KINDS),
            PaperlessFiling.state == "filed",
            PaperlessFiling.document_id.is_not(None),
            *where,
        )
        .order_by(PaperlessFiling.source_at, PaperlessFiling.id)
        .limit(BATCH)
    )
    return tuple(
        (filing_id, document_id)
        for filing_id, document_id in rows.tuples()
        if document_id is not None
    )


async def replaced_versions(session: AsyncSession) -> tuple[tuple[UUID, int], ...]:
    """The filed versions without the tag that are not the archive version."""
    return await _filed(
        session,
        PaperlessFiling.replaced_at.is_(None),
        DocumentVersion.number != archive_number(),
    )


async def restored_versions(session: AsyncSession) -> tuple[tuple[UUID, int], ...]:
    """The filed versions with the tag that are the archive version again."""
    return await _filed(
        session,
        PaperlessFiling.replaced_at.is_not(None),
        DocumentVersion.number == archive_number(),
    )
