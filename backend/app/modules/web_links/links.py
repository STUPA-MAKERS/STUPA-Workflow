"""Linked web addresses: the stored rows and the hosts that the list allows.

A link names a web address by the id of its row in ``linked_url`` (spec 003390). The id
comes from the normal form of the address (``url_ref``), so the same address gives the
same row and the link search names an address before its row exists. The server never
sends a request to a linked address (spec 003393): the title comes from the person.

The list of the page ``Link-Hosts`` decides which stored addresses show (spec 003397):
an address whose host the list no longer allows stays stored, but no read shows it.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Sequence
from dataclasses import dataclass

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.site_config.models import SiteConfigVersion
from app.modules.web_links.address import checked_address, host_allowed, shown_address
from app.modules.web_links.models import LinkedUrl

#: The link kind of a web address.
LINK_KIND = "url"
#: The longest title of an address (spec 003390).
MAX_TITLE = 200
#: The namespace of the ids of the rows; the bytes of `web-link-addrss1`.
_NAMESPACE = uuid.UUID(bytes=b"web-link-addrss1")


def url_ref(url: str) -> uuid.UUID:
    """The id of the row of an address in its normal form."""
    return uuid.uuid5(_NAMESPACE, url)


async def link_hosts(session: AsyncSession) -> tuple[str, ...]:
    """The entries of the page ``Link-Hosts`` in the active site configuration.

    The read selects only the ``linkHosts`` value, because the branding also holds the
    inline logos.
    """
    raw = (
        await session.scalars(
            select(SiteConfigVersion.branding["linkHosts"]).where(
                SiteConfigVersion.active.is_(True)
            )
        )
    ).first()
    return tuple(str(entry) for entry in raw) if isinstance(raw, list) else ()


@dataclass(frozen=True, slots=True)
class StoredUrl:
    """A stored address as each reader of the other end sees it."""

    id: uuid.UUID
    url: str
    host: str
    title: str | None

    @property
    def label(self) -> str:
        """The title, or the address without ``https://`` (spec 003390)."""
        return self.title or shown_address(self.url)


@dataclass(frozen=True, slots=True)
class UrlLinks:
    """Store and read the linked addresses, bound to a session."""

    session: AsyncSession

    async def store(self, url: str, host: str, title: str | None) -> uuid.UUID:
        """Store an address once and return the id of its row.

        A title that is not empty replaces the stored title. An empty title keeps it.
        """
        ref = url_ref(url)
        clean = (title or "").strip()[:MAX_TITLE] or None
        stmt = pg_insert(LinkedUrl).values(id=ref, url=url, host=host, title=clean)
        stmt = (
            stmt.on_conflict_do_update(index_elements=[LinkedUrl.id], set_={"title": clean})
            if clean is not None
            else stmt.on_conflict_do_nothing(index_elements=[LinkedUrl.id])
        )
        await self.session.execute(stmt)
        return ref

    async def checked_store(self, raw: str, title: str | None) -> uuid.UUID:
        """Check a typed address against the list of hosts and store it (spec 003391).

        Raises:
            AddressError: The address or its host is not allowed.
        """
        url, host = checked_address(raw, await link_hosts(self.session))
        return await self.store(url, host, title)

    async def find(self, url: str) -> StoredUrl | None:
        """The stored row of an address in its normal form, or None."""
        row = await self.session.get(LinkedUrl, url_ref(url))
        return _stored(row) if row is not None else None

    async def stored(self, ids: Collection[uuid.UUID]) -> dict[uuid.UUID, StoredUrl]:
        """The stored rows of ``ids`` whose host the list allows now (spec 003397)."""
        if not ids:
            return {}
        entries = await link_hosts(self.session)
        rows: Sequence[LinkedUrl] = (
            await self.session.scalars(select(LinkedUrl).where(LinkedUrl.id.in_(list(ids))))
        ).all()
        return {row.id: _stored(row) for row in rows if host_allowed(row.host, entries)}


def _stored(row: LinkedUrl) -> StoredUrl:
    return StoredUrl(id=row.id, url=row.url, host=row.host, title=row.title)
