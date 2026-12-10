"""Links API router (``/links``, spec 001409).

A link connects any two elements of the kinds of ``LINK_KINDS`` and has no direction
(spec 001400, 001401). Every route needs a principal session (401).

- ``GET /links?kind=&id=`` lists the links of an element that the caller reads (404
  otherwise), with ``canLink`` for the change right on the element.
- ``POST /links`` adds a link between ``a`` and ``b`` and answers the links of ``a``.
  The caller reads both and may change one of them (spec 001404): 422
  ``link_target_not_found`` / ``link_self``, 403 ``link_forbidden``, 409 ``link_exists``
  or ``event_link_taken``.
- ``DELETE /links/{id}`` removes a link from both ends under the same rule.
- ``GET /links/targets`` searches the elements that the caller reads (at most 5 per
  kind), without the excluded element and its links (spec 001408). The kind ``paperless``
  asks Paperless (spec 002766): 503 ``paperless_unavailable`` for
  an outage. The search over all kinds then answers the other kinds with the header
  ``X-Paperless-Unavailable: 1``.
- ``GET /links/{id}/view`` is the read sheet of the other end of a card that the caller
  reads (spec 000487).
"""

from __future__ import annotations

from typing import Annotated, Any, Literal, cast
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.exc import IntegrityError

from app.deps import require_principal
from app.modules.auth.principal import Principal
from app.modules.todos.access import token_reads
from app.modules.todos.link_service import LinkService
from app.modules.todos.models import LinkEnd
from app.modules.todos.router import ServiceDep
from app.modules.todos.schemas import (
    LinkCreate,
    LinkEndIn,
    LinksOut,
    TodoLinkKind,
    TodoLinkTarget,
    TodoLinkView,
)
from app.shared.errors import ConflictError, ProblemDetail

router = APIRouter(prefix="/links", tags=["links"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
#: Tells that the search over all kinds got no answer of Paperless (spec 002766).
PAPERLESS_DOWN_HEADER = "X-Paperless-Unavailable"
#: Tells that a Nextcloud did not answer the newest search (spec 003259).
NEXTCLOUD_DOWN_HEADER = "X-Nextcloud-Unavailable"


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


Member = Annotated[Principal, Depends(require_principal())]


def get_link_service(service: ServiceDep) -> LinkService:
    """The link service on top of the to-do service, so that the board pings go out."""
    return LinkService.on(service.session, todos=service)


LinkServiceDep = Annotated[LinkService, Depends(get_link_service)]


async def _end(end: LinkEndIn, service: LinkService) -> LinkEnd:
    """The end of the body: a web address is checked and stored first (spec 003390)."""
    if end.url is not None:
        return await service.url_end(end.url, end.title)
    return (end.kind, cast(UUID, end.id))


@router.get("", response_model=LinksOut, responses=_errors(401, 404, 422))
async def list_links(
    service: LinkServiceDep,
    principal: Member,
    kind: TodoLinkKind,
    target_id: Annotated[UUID, Query(alias="id")],
) -> LinksOut:
    """The links of an element that the caller reads (spec 001407)."""
    return await service.of(kind, target_id, principal)


@router.post(
    "",
    response_model=LinksOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 409, 422, 503),
)
async def add_link(payload: LinkCreate, service: LinkServiceDep, principal: Member) -> LinksOut:
    """Link two elements; the answer is the links of ``a``.

    A parallel equal link fails at the commit on ``uq_link_ends``: 409 ``link_exists``.
    """
    one = await _end(payload.a, service)
    await service.add(one, await _end(payload.b, service), principal)
    try:
        await service.session.commit()
    except IntegrityError as exc:
        await service.session.rollback()
        raise ConflictError("The elements are linked.", code="link_exists") from exc
    return await service.of(*one, principal)


@router.get("/targets", response_model=list[TodoLinkTarget], responses=_errors(401, 422, 503))
async def link_targets(
    service: LinkServiceDep,
    principal: Member,
    response: Response,
    q: Annotated[str, Query(max_length=200)] = "",
    kind: TodoLinkKind | Literal["all"] = "all",
    exclude_kind: Annotated[TodoLinkKind | None, Query(alias="excludeKind")] = None,
    exclude_id: Annotated[UUID | None, Query(alias="excludeId")] = None,
) -> list[TodoLinkTarget]:
    """Search the elements that the caller may read (at most 5 per kind).

    Below two characters the kind ``todo`` lists the newest cards, the kind ``paperless``
    the newest documents and any other kind nothing (spec 000548, 001408,
    (spec 002766)).
    """
    if not token_reads(principal):
        return []
    exclude = (exclude_kind, exclude_id) if exclude_kind and exclude_id else None
    found = await service.targets(q, kind, principal, exclude=exclude)
    down = {
        PAPERLESS_DOWN_HEADER: service.paperless_down,
        NEXTCLOUD_DOWN_HEADER: service.nextcloud_down,
    }
    response.headers.update({header: "1" for header, on in down.items() if on})
    return found


@router.delete(
    "/{link_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=_errors(401, 403, 404, 422),
)
async def remove_link(link_id: UUID, service: LinkServiceDep, principal: Member) -> Response:
    """Remove a link from both of its elements (spec 001401)."""
    await service.remove(link_id, principal)
    await service.session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/{link_id}/view", response_model=TodoLinkView, responses=_errors(401, 404))
async def get_link_view(link_id: UUID, service: LinkServiceDep, principal: Member) -> TodoLinkView:
    """The read sheet of a link: a card reader reads what the card links (spec 000487)."""
    return await service.view(link_id, principal)
