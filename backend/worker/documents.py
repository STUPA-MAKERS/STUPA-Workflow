"""arq tasks of the documents: the new render (spec 003362) and the scan examination.

``rerender_documents`` takes at most 20 elements whose documents have the mark
``rerender`` (spec 003361). Each element renders in its own transaction, as its action
does, without the comparison of the content (spec 003333). A render that fails keeps the
mark for the next run; an element that does not exist loses the mark. The job sends no
mail and changes no state of a protocol. Without the document service it does nothing.

``examine_scans`` takes at most 10 versions of scans with the state ``pending`` and sends
each to the document service in its own transaction (spec 003384). The upload does not
wait for it.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import get_sessionmaker
from app.modules.document_pages.elements import ElementRenderer, marked, unmark
from app.modules.document_store.examination import ScanExaminer
from app.modules.document_store.models import DocumentVersion
from app.modules.document_store.service import DocumentStore
from app.shared.errors import AppError

logger = logging.getLogger("worker.documents")

#: The most elements of one run (spec 003362).
BATCH = 20
#: The most scans of one run (spec 003384).
SCAN_BATCH = 10


def _sessionmaker(ctx: dict[str, Any]) -> async_sessionmaker[AsyncSession]:
    """Return the DB sessionmaker (tests inject one via ``ctx['documents_sessionmaker']``)."""
    maker = ctx.get("documents_sessionmaker")
    return maker if maker is not None else get_sessionmaker()


async def rerender_documents(ctx: dict[str, Any]) -> int:
    """Render the marked documents again; return the number of rendered elements."""
    printer = ctx.get("document_printer")
    if printer is None:
        return 0
    maker = _sessionmaker(ctx)
    async with maker() as session:
        elements = await marked(session, BATCH)

    async def one(kind: str, element_id: uuid.UUID) -> bool:
        async with maker() as session:
            renderer = ElementRenderer(session, ctx.get("object_storage"), printer, ctx["settings"])
            try:
                found = await renderer.render(kind, element_id, compare=False)
                if not found:
                    await unmark(session, kind, element_id)
                await session.commit()
            except AppError:
                await session.rollback()
                logger.warning(
                    "document render failed", extra={"kind": kind, "element": str(element_id)}
                )
                return False
            return found

    return sum([await one(kind, element_id) for kind, element_id in elements])


async def examine_scans(ctx: dict[str, Any]) -> int:
    """Examine the pending scans; return the number of examined versions (spec 003384)."""
    printer = ctx.get("document_printer")
    if printer is None:
        return 0
    maker = _sessionmaker(ctx)

    def examiner(session: AsyncSession) -> ScanExaminer:
        store = DocumentStore(
            session, storage=ctx.get("object_storage"), printer=printer, settings=ctx["settings"]
        )
        return ScanExaminer(store)

    async with maker() as session:
        ids = [version.id for version in await examiner(session).pending(SCAN_BATCH)]

    async def one(version_id: uuid.UUID) -> str:
        async with maker() as session:
            examine = examiner(session)
            found = await examine.store.session.get(DocumentVersion, version_id)
            if found is None or found.scan_state != "pending":
                return "skipped"
            state = await examine.examine(found)
            await session.commit()
            logger.info("scan examined", extra={"version": str(version_id), "state": state})
            return state

    return sum([await one(version_id) != "skipped" for version_id in ids])
