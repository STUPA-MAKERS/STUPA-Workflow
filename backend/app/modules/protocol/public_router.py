"""Public routes of the protocols page, without login.

The routes serve the public version of the final protocols of the gremien with
`protocols_public`, and the list of their decisions (spec 000926). Every route
is read-only, has a rate limit per IP, and answers 404 for anything that is not
public (fail closed). The security middleware adds `X-Robots-Tag: noindex` to
every answer under `/api/public/`.

There is no public meeting route here, by design: a meeting is public only as
the title and the date of a final protocol.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response

from app.deps import DbSession
from app.modules.files.storage import ObjectStorage
from app.modules.protocol.public import (
    SEMESTER_PATTERN,
    PublicFilter,
    PublicGremiumOut,
    PublicProtocolDetail,
    PublicProtocolPage,
    PublicProtocolService,
    PublicSemesterOut,
)
from app.modules.protocol.public_decisions import (
    PublicDecisionOut,
    PublicDecisionPage,
    get_public_decision,
    list_public_decisions,
)
from app.shared.antiabuse import rate_limit_public_protocol_pdf, rate_limit_public_protocols
from app.shared.errors import ProblemDetail
from app.shared.preview import file_response

router = APIRouter(prefix="/public", tags=["public-protocols"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_READ_LIMIT = Depends(rate_limit_public_protocols)
_PDF_LIMIT = Depends(rate_limit_public_protocol_pdf)

DEFAULT_LIMIT = 20
MAX_LIMIT = 50


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_public_protocol_service(session: DbSession, request: Request) -> PublicProtocolService:
    """Build the public protocol service with the optional object storage."""
    storage: ObjectStorage | None = getattr(request.app.state, "object_storage", None)
    return PublicProtocolService(session, storage=storage)


ServiceDep = Annotated[PublicProtocolService, Depends(get_public_protocol_service)]
GremiumQuery = Annotated[list[UUID] | None, Query(alias="gremium", max_length=50)]
#: No control characters: a NUL byte would make Postgres fail on the LIKE pattern.
SearchQuery = Annotated[
    str | None, Query(min_length=1, max_length=100, pattern=r"^[^\x00-\x1f\x7f]*$")
]


def _filter(
    gremium: list[UUID] | None,
    semester: str | None = None,
    year: int | None = None,
    q: str | None = None,
) -> PublicFilter:
    text = q.strip() if q else None
    return PublicFilter(
        gremium_ids=tuple(gremium or ()),
        semester=semester,
        year=year,
        q=text or None,
    )


@router.get(
    "/committees",
    response_model=list[PublicGremiumOut],
    dependencies=[_READ_LIMIT],
    responses=_errors(429),
)
async def list_public_gremien(service: ServiceDep) -> list[PublicGremiumOut]:
    """List the gremien that publish their protocols and have at least one.

    The answer holds the name, the slug and the number of public protocols. It
    never holds members, roles, the quorum or the mail lists.
    """
    return await service.list_gremien()


@router.get(
    "/protocols",
    response_model=PublicProtocolPage,
    dependencies=[_READ_LIMIT],
    responses=_errors(422, 429),
)
async def list_public_protocols(
    service: ServiceDep,
    gremium: GremiumQuery = None,
    semester: Annotated[str | None, Query(pattern=SEMESTER_PATTERN)] = None,
    year: Annotated[int | None, Query(ge=1900, le=2999)] = None,
    q: SearchQuery = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> PublicProtocolPage:
    """List the public protocols, newest meeting first.

    Filters: one or more gremien (`gremium`, repeatable), a semester (`ws-2026` is
    the winter semester 2026/27, `ss-2026` the summer semester 2026), a calendar
    year, and a search text over the meeting title and the public TOP text.
    """
    return await service.list_protocols(
        _filter(gremium, semester, year, q), limit=limit, offset=offset
    )


@router.get(
    "/protocols/semesters",
    response_model=list[PublicSemesterOut],
    dependencies=[_READ_LIMIT],
    responses=_errors(422, 429),
)
async def list_public_semesters(
    service: ServiceDep,
    gremium: GremiumQuery = None,
    q: SearchQuery = None,
) -> list[PublicSemesterOut]:
    """Count the public protocols per semester, newest semester first."""
    return await service.list_semesters(_filter(gremium, q=q))


@router.get(
    "/decisions",
    response_model=PublicDecisionPage,
    dependencies=[_READ_LIMIT],
    responses=_errors(422, 429),
)
async def list_public_decisions_route(
    service: ServiceDep,
    gremium: GremiumQuery = None,
    semester: Annotated[str | None, Query(pattern=SEMESTER_PATTERN)] = None,
    year: Annotated[int | None, Query(ge=1900, le=2999)] = None,
    q: SearchQuery = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    offset: Annotated[int, Query(ge=0, le=100_000)] = 0,
) -> PublicDecisionPage:
    """List the decisions of the public protocols, newest meeting first.

    A decision appears only when its protocol is public and its TOP is not internal.
    A motion gives its question, its date, the meeting title, its result and the sums
    of the votes. An election gives its question and its date only. No answer holds
    the name of a person. The filters are those of the protocol list; `q` searches
    the question.
    """
    return await list_public_decisions(
        service, _filter(gremium, semester, year, q), limit=limit, offset=offset
    )


@router.get(
    "/decisions/{decision_id}",
    response_model=PublicDecisionOut,
    dependencies=[_READ_LIMIT],
    responses=_errors(404, 422, 429),
)
async def get_public_decision_route(
    decision_id: Annotated[str, Path(min_length=36, max_length=41, pattern=r"^[0-9a-f-]+$")],
    service: ServiceDep,
) -> PublicDecisionOut:
    """Return one public decision by its ID (spec 003503).

    The ID of a decision of a protocol is `<protocol id>-<position>`, the ID of a
    circular decision is the ID of its vote. 404 for an ID that names no public decision.
    """
    return await get_public_decision(service, decision_id)


@router.get(
    "/protocols/{protocol_id}",
    response_model=PublicProtocolDetail,
    dependencies=[_READ_LIMIT],
    responses=_errors(404, 422, 429),
)
async def get_public_protocol(protocol_id: UUID, service: ServiceDep) -> PublicProtocolDetail:
    """Return the public version of one protocol.

    404 for a protocol that is missing, not final, held back, or of a gremium
    that does not publish its protocols.
    """
    return await service.get_protocol(protocol_id)


@router.get(
    "/protocols/{protocol_id}/pdf",
    response_class=Response,
    dependencies=[_PDF_LIMIT],
    responses=_errors(404, 422, 429, 503),
)
async def get_public_protocol_pdf(
    protocol_id: UUID,
    service: ServiceDep,
    inline: Annotated[bool, Query()] = False,
) -> Response:
    """Stream the public PDF of one protocol through the API.

    The bytes come from the object storage server-side, never from a presigned
    bucket URL. The internal PDF is never served here.
    """
    data, name = await service.get_pdf(protocol_id)
    return file_response(data, name=name, mime="application/pdf", inline=inline)
