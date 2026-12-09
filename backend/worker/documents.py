"""arq task of the documents: the new render of the marked documents (spec 003362).

``rerender_documents`` takes at most 20 elements whose documents have the mark
``rerender`` (spec 003361). Each element renders in its own transaction, as its action
does, without the comparison of the content (spec 003333). A render that fails keeps the
mark for the next run; an element that does not exist loses the mark. The job sends no
mail and changes no state of a protocol. Without the document service it does nothing.
"""

from __future__ import annotations

import logging
import uuid
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import get_sessionmaker
from app.modules.document_pages.elements import ElementRenderer, marked, unmark
from app.shared.errors import AppError

logger = logging.getLogger("worker.documents")

#: The most elements of one run (spec 003362).
BATCH = 20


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
