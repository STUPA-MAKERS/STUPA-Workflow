"""Application-types API router.

`GET /api/application-types` returns a public, paged list of the types offered
for submission. A principal with `org.admin.form.manage` also gets the inactive types
and the admin-only fields.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query

from app.deps import DbSession, Principal, get_current_principal
from app.modules.application_types.audience import TeamsRead, sees_all, teams_of
from app.modules.application_types.schemas import (
    ApplicationTypeGroupItem,
    ApplicationTypeGroupQuery,
    ApplicationTypeListItem,
    ApplicationTypeListQuery,
)
from app.modules.application_types.service import ApplicationTypesService
from app.shared.errors import ProblemDetail
from app.shared.paging import Page

router = APIRouter(tags=["application-types"])

#: A principal with this permission sees the inactive types and the admin-only fields.
_ADMIN_PERMISSION = "org.admin.form.manage"

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    """Map the given error status codes to `ProblemDetail` responses."""
    return dict.fromkeys(codes, _PROBLEM)


def get_application_types_service(session: DbSession) -> ApplicationTypesService:
    """Build the application-types service of a request."""
    return ApplicationTypesService(session)


ServiceDep = Annotated[ApplicationTypesService, Depends(get_application_types_service)]


def get_teams_read() -> TeamsRead:
    """Return the read of the teams of a person (spec 003451).

    The app overrides this dependency with ``teams.members.member_team_ids``, because
    `application_types` imports no module of its own layer (spec 000651).

    Raises:
        RuntimeError: The app did not wire the read.
    """
    raise RuntimeError("the app did not wire the read of the teams")


TeamsReadDep = Annotated[TeamsRead, Depends(get_teams_read)]


@router.get(
    "/application-types",
    response_model=Page[ApplicationTypeListItem],
    responses=_errors(422),
)
async def list_application_types(
    service: ServiceDep,
    query: Annotated[ApplicationTypeListQuery, Query()],
    principal: Annotated[Principal | None, Depends(get_current_principal)],
    read_teams: TeamsReadDep,
    session: DbSession,
) -> Page[ApplicationTypeListItem]:
    """List the application types (public, admin view with `org.admin.form.manage`).

    The list holds the types of the audience of the caller; a holder of a permission
    of ``SEE_ALL_PERMISSIONS`` gets every type with ``usable`` (spec 003451).
    """
    is_admin = principal is not None and principal.has(_ADMIN_PERMISSION)
    return await service.list_types(
        lang=query.lang,
        limit=query.limit,
        offset=query.offset,
        include_inactive=is_admin,
        admin=is_admin,
        teams=await teams_of(session, principal, read_teams),
        see_all=sees_all(principal),
    )


@router.get(
    "/application-type-groups",
    response_model=list[ApplicationTypeGroupItem],
    responses=_errors(422),
)
async def list_application_type_groups(
    service: ServiceDep,
    query: Annotated[ApplicationTypeGroupQuery, Query()],
) -> list[ApplicationTypeGroupItem]:
    """List the groups of Antragsarten for step 1 of the apply wizard (public, spec 001181)."""
    return await service.list_groups(lang=query.lang)
