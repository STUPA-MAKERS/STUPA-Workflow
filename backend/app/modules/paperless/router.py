"""The routes of the Paperless integration.

`admin_router` (`/admin/paperless`) serves the admin page behind `admin.paperless`: the
connection with the switch of the insert and the connection test (spec 002511).
`router` (`/paperless`) serves, behind `paperless.use` (spec 002524), the state of the
insert and of the links and the search of the insert from Paperless (spec 002527,
002529, 002534). The copy of a picked document is a route of the protocol
(`protocol.documents_router`), because it needs the write right of the Sitzung.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.deps import Principal, refuse_agent_token, require_principal
from app.modules.paperless.client import PaperlessError
from app.modules.paperless.connection import (
    Connection,
    get_connection_service,
    insert_on,
    links_on,
)
from app.modules.paperless.schemas import (
    ConnectionIn,
    ConnectionOut,
    ConnectionTestOut,
    DocumentHitOut,
    InsertStateOut,
)
from app.shared.errors import NotFoundError, ProblemDetail, ServiceUnavailableError

router = APIRouter(prefix="/paperless", tags=["paperless"])
admin_router = APIRouter(prefix="/admin/paperless", tags=["paperless"])

__all__ = ["admin_router", "get_connection_service", "router"]

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_ERRORS: dict[int | str, dict[str, Any]] = {401: _PROBLEM, 403: _PROBLEM}

PaperlessAdmin = Annotated[Principal, Depends(require_principal("admin.paperless"))]
PaperlessUser = Annotated[Principal, Depends(require_principal("paperless.use"))]


@admin_router.get("", responses=_ERRORS)
async def read_paperless_connection(
    _admin: PaperlessAdmin, connection: Connection
) -> ConnectionOut:
    """Read the Paperless connection and the switch of the insert, without the token."""
    out = await connection.read()
    await connection.session.commit()
    return out


@admin_router.put("", responses={**_ERRORS, 422: _PROBLEM})
async def save_paperless_connection(
    data: ConnectionIn, admin: PaperlessAdmin, connection: Connection
) -> ConnectionOut:
    """Save the Paperless connection and the switch of the insert.

    The host of the address must be in the deploy setting `PAPERLESS_HOST_ALLOWLIST`
    (422 `paperless_host_not_allowed`).
    """
    out = await connection.save(data, actor=admin.sub)
    await connection.session.commit()
    return out


@admin_router.post("/test", responses=_ERRORS)
async def test_paperless_connection(
    _admin: PaperlessAdmin, connection: Connection
) -> ConnectionTestOut:
    """Call Paperless with the stored connection and tell the result."""
    out = await connection.test()
    await connection.session.commit()
    return out


@router.get("/insert", responses=_ERRORS)
async def read_paperless_insert(user: PaperlessUser, connection: Connection) -> InsertStateOut:
    """Tell whether the insert from Paperless and the links to Paperless are on.

    An OAuth token gets 403 ``cookie_session_required``: a token does not insert
    (spec 002921).
    """
    refuse_agent_token(user, "Agent tokens cannot insert from Paperless.")
    row = await connection.row()
    await connection.session.commit()
    return InsertStateOut(enabled=insert_on(row), link_enabled=links_on(row))


@router.get("/search", responses={**_ERRORS, 404: _PROBLEM, 503: _PROBLEM})
async def search_paperless(
    user: PaperlessUser,
    connection: Connection,
    q: Annotated[str, Query(max_length=200)] = "",
) -> list[DocumentHitOut]:
    """Search the documents of Paperless by title and content, at most 20 hits.

    An empty query answers the documents that Paperless added last. The answer is 404
    while the insert is off, and 503 `paperless_unavailable` when Paperless does not
    answer within 5 seconds or answers with an error (spec 002529). An OAuth token gets
    403 ``cookie_session_required`` (spec 002921).
    """
    refuse_agent_token(user, "Agent tokens cannot insert from Paperless.")
    row = await connection.row()
    client = await connection.client() if insert_on(row) else None
    await connection.session.commit()
    if client is None:
        raise NotFoundError("The insert from Paperless is off.")
    try:
        hits = await client.search(q)
    except PaperlessError as exc:
        raise ServiceUnavailableError(
            "Paperless does not answer.", code="paperless_unavailable"
        ) from exc
    return [
        DocumentHitOut(
            document_id=hit.document_id,
            title=hit.title,
            document_type=hit.document_type,
            created=hit.created,
        )
        for hit in hits
    ]
