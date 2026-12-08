"""The read rule of a document and the source of an address (spec 003304, 003308).

A person reads a document with ``document.view`` or when the person reads its source
element. The source read reuses the link resolver, so the rule of each kind stays in one
place. An address of the platform names its element by the path of the app; the read of
an upload maps it back to a source (spec 003308).
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass
from urllib.parse import parse_qs, urlsplit

from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.principal import Principal
from app.modules.document_store.models import Document
from app.modules.document_store.service import SourceRef
from app.modules.todos.links import DOCUMENT_VIEW, LinkResolver
from app.modules.todos.models import LINK_KINDS
from app.modules.todos.service import TodoService
from app.settings import Settings
from app.shared.search import escape_like

#: The right that changes documents (spec 003304).
DOCUMENT_MANAGE = "document.manage"
#: The most documents that a read without ``document.view`` looks at for one page.
SCAN_LIMIT = 500

_UUID = r"[0-9a-fA-F-]{36}"
#: The paths of the app that name one element, with the kind of the element.
_PATHS: tuple[tuple[str, re.Pattern[str]], ...] = tuple(
    (kind, re.compile(rf"^/{path}/(?P<id>{_UUID})/?$"))
    for kind, path in (
        ("application", "applications"),
        ("meeting", "meetings"),
        ("order", "orders"),
    )
)
#: The pages of the app that name one element in a query parameter.
_QUERIES: dict[str, tuple[str, str]] = {
    "/events": ("event", "id"),
    "/invoices": ("invoice", "id"),
    "/expenses": ("expense", "id"),
    "/todos": ("todo", "card"),
    "/budget": ("budget", "costCentre"),
}


def _as_uuid(text: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(text)
    except ValueError:
        return None


def source_of_uri(uri: str, settings: Settings) -> SourceRef | None:
    """The element of an address of the platform, else None (spec 003308)."""
    base = urlsplit(settings.public_base_url)
    parts = urlsplit(uri)
    if (parts.scheme, parts.netloc) != (base.scheme, base.netloc):
        return None
    path = parts.path.removeprefix(base.path.rstrip("/")) or "/"
    found = next(
        ((kind, m.group("id")) for kind, pattern in _PATHS if (m := pattern.match(path))), None
    ) or _of_query(path.rstrip("/"), parts.query)
    target = _as_uuid(found[1]) if found else None
    return (found[0], target) if found and target else None


def _of_query(path: str, query: str) -> tuple[str, str] | None:
    """The kind and the id of a page that names its element in the query."""
    if path not in _QUERIES:
        return None
    kind, key = _QUERIES[path]
    values = parse_qs(query).get(key, [])
    return (kind, values[0]) if values else None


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
        return principal.has(DOCUMENT_VIEW) or await self.links.source_readable(document, principal)

    async def source_readable(self, source: SourceRef, principal: Principal) -> bool:
        """Tell if the principal reads a source element that a write names."""
        kind, target = source
        return kind in LINK_KINDS and await self.links.readable(kind, target, principal)

    async def page(
        self,
        principal: Principal,
        *,
        unassigned: bool,
        source: SourceRef | None,
        limit: int,
        offset: int,
        query: str = "",
    ) -> tuple[list[Document], int]:
        """A page of the documents that the principal reads, the newest first.

        A query keeps the documents whose number, title, type or correspondent holds it
        (spec 003320).
        """
        like = f"%{escape_like(query.strip())}%"
        stmt = (
            select(Document)
            .where(
                *((Document.from_kind.is_(None),) if unassigned else ()),
                *(
                    (Document.from_kind == source[0], Document.from_id == source[1])
                    if source is not None
                    else ()
                ),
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
        if principal.has(DOCUMENT_VIEW):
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
