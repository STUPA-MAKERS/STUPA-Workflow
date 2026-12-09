"""The audit entries of an added or a removed link (spec 002923).

Each entry names both ends by kind and id, a Paperless end also by the number of its
document, a web address end also by its address, and the grant of an OAuth token
(``Principal.grant``), so an admin finds the links of a token and revokes it. A link from
the browser has no grant.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from typing import Any

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record
from app.modules.auth.principal import Principal
from app.modules.paperless.links import LINK_KIND as PAPERLESS
from app.modules.paperless.links import document_number
from app.modules.todos.models import Link
from app.modules.web_links.links import LINK_KIND as WEB_LINK
from app.modules.web_links.models import LinkedUrl


def end_data(
    kind: str, target_id: uuid.UUID, addresses: Mapping[uuid.UUID, str] | None = None
) -> dict[str, Any]:
    """One end of a link for the audit ``data``.

    A Paperless end carries its number, a web address end its address (spec 002923).
    """
    number = {"number": document_number(target_id)} if kind == PAPERLESS else {}
    address = (addresses or {}).get(target_id) if kind == WEB_LINK else None
    return {"kind": kind, "id": str(target_id), **number, **({"url": address} if address else {})}


def link_data(
    link: Link, principal: Principal, addresses: Mapping[uuid.UUID, str] | None = None
) -> dict[str, Any]:
    """The ``data`` of a link entry: both ends and the grant of a token."""
    grant = {"grant": dict(principal.grant)} if principal.grant is not None else {}
    return {
        "a": end_data(link.a_kind, link.a_id, addresses),
        "b": end_data(link.b_kind, link.b_id, addresses),
        **grant,
    }


async def _addresses(session: AsyncSession, link: Link) -> dict[uuid.UUID, str]:
    """The addresses of the web address ends of ``link``."""
    ids = [
        i for kind, i in ((link.a_kind, link.a_id), (link.b_kind, link.b_id)) if kind == WEB_LINK
    ]
    rows = [await session.get(LinkedUrl, i) for i in ids]
    return {row.id: row.url for row in rows if row is not None}


async def audit_link(
    session: AsyncSession, action: AuditAction, link: Link, principal: Principal
) -> None:
    """Write the entry ``link_add`` or ``link_remove`` of ``link``; no commit.

    The session flushes first, because the id of a new link comes from the database.
    """
    await session.flush()
    await record(
        session,
        actor=principal.sub,
        action=action,
        target_type="link",
        target_id=str(link.id),
        data=link_data(link, principal, await _addresses(session, link)),
    )
