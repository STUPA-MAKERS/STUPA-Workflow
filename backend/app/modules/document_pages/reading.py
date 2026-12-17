"""The read rule of a document (spec 003304, 003313, 003320).

A person reads each document with ``org.document.view`` or ``org.document.manage``, and the
document of an element through the read of its element. A document of the feature
Personal opens only by the read rule of the feature (spec 003625). The element read reuses the link
resolver, so the rule of each kind stays in one place.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.principal import Principal
from app.modules.document_store.models import Document
from app.modules.staff.documents import (
    STAFF_FROM,
    is_staff_document,
    manages_document,
    reads_document,
)
from app.modules.todos.links import DOCUMENT_MANAGE, DOCUMENT_VIEW, LinkResolver
from app.modules.todos.service import TodoService
from app.shared.search import escape_like

#: The most documents that a read without a wide right looks at for one page.
SCAN_LIMIT = 500


def reads_all(principal: Principal) -> bool:
    """Tell if the principal reads each document (spec 003304)."""
    return principal.has(DOCUMENT_VIEW) or principal.has(DOCUMENT_MANAGE)


@dataclass(frozen=True, slots=True)
class DocumentReader:
    """The read rule of the documents for one request."""

    session: AsyncSession
    todos: TodoService

    @property
    def links(self) -> LinkResolver:
        """The link resolver of the to-dos, which holds the read rule of each kind."""
        return self.todos.links

    async def actor(self, principal: Principal) -> uuid.UUID:
        """The row id of the caller, the author of a write."""
        return await self.todos.actor_of(principal)

    async def readable(self, document: Document, principal: Principal) -> bool:
        """Tell if the principal reads the document (spec 003304)."""
        if is_staff_document(document):
            return await reads_document(self.session, principal, document)
        return reads_all(principal) or await self.links.source_readable(document, principal)

    async def manages(self, document: Document, principal: Principal) -> bool:
        """Tell if the principal changes the document (spec 003309, 003625).

        A document of the feature Personal follows the rule of the feature; each other
        document needs ``org.document.manage``.
        """
        if is_staff_document(document):
            return await manages_document(self.session, principal, document)
        return principal.has(DOCUMENT_MANAGE)

    async def page(
        self,
        principal: Principal,
        *,
        segment: str,
        limit: int,
        offset: int,
        query: str = "",
    ) -> tuple[list[Document], int]:
        """A page of the documents that the principal reads, the newest first.

        A query keeps the documents whose number, title, type or correspondent holds it
        (spec 003320). The list never holds a document of the feature Personal
        (spec 003625).
        """
        like = f"%{escape_like(query.strip())}%"
        stmt = (
            select(Document)
            .where(
                or_(Document.from_kind.is_(None), Document.from_kind.not_in(STAFF_FROM)),
                *((Document.from_kind.is_(None),) if segment == "forms" else ()),
                *((Document.from_kind.is_not(None),) if segment == "elements" else ()),
                *(
                    (
                        or_(
                            Document.number.ilike(like, escape="\\"),
                            Document.title.ilike(like, escape="\\"),
                            Document.doc_type.ilike(like, escape="\\"),
                            Document.correspondent.ilike(like, escape="\\"),
                        ),
                    )
                    if query.strip()
                    else ()
                ),
            )
            .order_by(Document.created_at.desc(), Document.id)
        )
        if reads_all(principal):
            total = await self.session.scalar(select(func.count()).select_from(stmt.subquery()))
            rows = await self.session.scalars(stmt.limit(limit).offset(offset))
            return list(rows.all()), int(total or 0)
        candidates = (
            await self.session.scalars(
                stmt.where(Document.from_kind.is_not(None)).limit(SCAN_LIMIT)
            )
        ).all()
        readable = [doc for doc in candidates if await self.links.source_readable(doc, principal)]
        return readable[offset : offset + limit], len(readable)
