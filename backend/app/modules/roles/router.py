"""The routes of the roles, the memberships and the OIDC mappings (specs 003510, 003528)."""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response

from app.deps import (
    DbSession,
    Principal,
    SettingsDep,
    require_principal,
)
from app.feature_gate import TeamId
from app.modules.roles.schemas import (
    HolderOut,
    MembershipCreate,
    MembershipOut,
    MembershipPatch,
    OidcMappingCreate,
    OidcMappingOut,
    PermissionOut,
    RepresentsIn,
    RoleCreate,
    RoleOut,
    RolePatch,
    RoleTeamOut,
)
from app.modules.roles.service import ADMIN_ROLES, RoleService
from app.modules.todos.router import MailSenderDep
from app.shared.errors import ProblemDetail

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_role_service(session: DbSession) -> RoleService:
    """Build the role service."""
    return RoleService(session)


ServiceDep = Annotated[RoleService, Depends(get_role_service)]
Member = Annotated[Principal, Depends(require_principal())]
RolesAdmin = Annotated[Principal, Depends(require_principal(ADMIN_ROLES))]

router = APIRouter(tags=["roles"])


@router.get("/permissions", response_model=list[PermissionOut], responses=_errors(401))
async def list_permissions(principal: Member) -> list[PermissionOut]:
    """List the permission catalogue with the scope of each key (spec 003537)."""
    del principal
    return RoleService.catalogue()


@router.get("/roles", response_model=list[RoleOut], responses=_errors(401))
async def list_roles(
    service: ServiceDep,
    principal: Member,
    team_id: Annotated[UUID | None, Query(alias="teamId")] = None,
) -> list[RoleOut]:
    """List the roles that the caller may read, of one team or of each team."""
    return await service.list_roles(principal, team_id)


@router.post(
    "/teams/{team_id}/roles",
    response_model=RoleOut,
    status_code=201,
    responses=_errors(401, 403, 404, 409, 422),
)
async def create_role(
    team_id: TeamId, body: RoleCreate, service: ServiceDep, principal: Member, session: DbSession
) -> RoleOut:
    """Make a role of a team."""
    out = await service.create_role(principal, team_id, body)
    await session.commit()
    return out


@router.get("/roles/{role_id}", response_model=RoleOut, responses=_errors(401, 404))
async def get_role(role_id: UUID, service: ServiceDep, principal: Member) -> RoleOut:
    """Read a role."""
    return await service.get_role(principal, role_id)


@router.patch(
    "/roles/{role_id}", response_model=RoleOut, responses=_errors(401, 403, 404, 409, 422)
)
async def update_role(
    role_id: UUID, body: RolePatch, service: ServiceDep, principal: Member, session: DbSession
) -> RoleOut:
    """Change a role."""
    out = await service.update_role(principal, role_id, body)
    await session.commit()
    return out


@router.delete("/roles/{role_id}", status_code=204, responses=_errors(401, 403, 404, 409))
async def delete_role(
    role_id: UUID, service: ServiceDep, principal: Member, session: DbSession
) -> Response:
    """Delete a role without memberships and references."""
    await service.delete_role(principal, role_id)
    await session.commit()
    return Response(status_code=204)


@router.get(
    "/roles/{role_id}/holders", response_model=list[HolderOut], responses=_errors(401, 403, 404)
)
async def role_holders(
    role_id: UUID,
    service: ServiceDep,
    principal: Member,
    on: Annotated[date | None, Query(alias="date")] = None,
) -> list[HolderOut]:
    """Answer the holders of a role on a date, today without a date (spec 003510)."""
    return await service.holders_of(principal, role_id, on)


@router.get(
    "/roles/{role_id}/candidates",
    response_model=list[HolderOut],
    responses=_errors(401, 403, 404, 422),
)
async def candidates(
    role_id: UUID,
    service: ServiceDep,
    principal: Member,
    q: Annotated[str, Query(max_length=100)] = "",
) -> list[HolderOut]:
    """Search the active accounts for a new membership of a role: names, never e-mails."""
    return await service.candidates(principal, role_id, q)


@router.get(
    "/roles/{role_id}/voting-members",
    response_model=list[HolderOut],
    responses=_errors(401, 403, 404),
)
async def voting_members(role_id: UUID, service: ServiceDep, principal: Member) -> list[HolderOut]:
    """Answer the voting members of the team of a role, for the picker "Vertritt" (spec 003549)."""
    return await service.voting_members_of(principal, role_id)


@router.get(
    "/roles/{role_id}/memberships",
    response_model=list[MembershipOut],
    responses=_errors(401, 403, 404),
)
async def role_memberships(
    role_id: UUID, service: ServiceDep, principal: Member
) -> list[MembershipOut]:
    """Answer the memberships of a role with the history (spec 003510)."""
    return await service.memberships_of(principal, role_id)


@router.post(
    "/roles/{role_id}/memberships",
    response_model=MembershipOut,
    status_code=201,
    responses=_errors(401, 403, 404, 409, 422),
)
async def add_membership(
    role_id: UUID,
    body: MembershipCreate,
    service: ServiceDep,
    principal: Member,
    session: DbSession,
    background: BackgroundTasks,
    request: Request,
    settings: SettingsDep,
    send: MailSenderDep,
) -> MembershipOut:
    """Add a membership of a role with the source manual.

    A new reader of the team board gets ``todo_board_added`` after the commit (spec 001071).
    """
    out = await service.add_membership(principal, role_id, body)
    await session.commit()
    if service.outbox:
        pool = getattr(request.app.state, "arq_pool", None)
        background.add_task(send, settings, list(service.outbox), pool)
    return out


@router.patch(
    "/memberships/{membership_id}",
    response_model=MembershipOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def update_membership(
    membership_id: UUID,
    body: MembershipPatch,
    service: ServiceDep,
    principal: Member,
    session: DbSession,
) -> MembershipOut:
    """Change the term of a membership."""
    out = await service.update_membership(principal, membership_id, body)
    await session.commit()
    return out


@router.delete(
    "/memberships/{membership_id}", status_code=204, responses=_errors(401, 403, 404, 409)
)
async def remove_membership(
    membership_id: UUID, service: ServiceDep, principal: Member, session: DbSession
) -> Response:
    """Remove a membership: a running one ends yesterday (spec 003552)."""
    await service.remove_membership(principal, membership_id)
    await session.commit()
    return Response(status_code=204)


@router.put(
    "/memberships/{membership_id}/represents",
    response_model=MembershipOut,
    responses=_errors(401, 403, 404, 422),
)
async def set_represents(
    membership_id: UUID,
    body: RepresentsIn,
    service: ServiceDep,
    principal: Member,
    session: DbSession,
) -> MembershipOut:
    """Set the voting members that a substitute represents (spec 003563)."""
    out = await service.set_represents(principal, membership_id, body.principal_ids)
    await session.commit()
    return out


@router.get("/admin/role-teams", response_model=list[RoleTeamOut], responses=_errors(401, 403))
async def list_role_teams(service: ServiceDep, principal: Member) -> list[RoleTeamOut]:
    """List the teams of the filter of the admin area "Rollen" (spec 003902)."""
    return await service.list_role_teams(principal)


@router.get(
    "/admin/oidc-mappings", response_model=list[OidcMappingOut], responses=_errors(401, 403)
)
async def list_mappings(service: ServiceDep, principal: RolesAdmin) -> list[OidcMappingOut]:
    """List the OIDC mappings."""
    del principal
    return await service.list_mappings()


@router.post(
    "/admin/oidc-mappings",
    response_model=OidcMappingOut,
    status_code=201,
    responses=_errors(401, 403, 404, 409, 422),
)
async def create_mapping(
    body: OidcMappingCreate, service: ServiceDep, principal: RolesAdmin, session: DbSession
) -> OidcMappingOut:
    """Make an OIDC mapping."""
    out = await service.create_mapping(principal, body)
    await session.commit()
    return out


@router.delete(
    "/admin/oidc-mappings/{mapping_id}", status_code=204, responses=_errors(401, 403, 404)
)
async def delete_mapping(
    mapping_id: UUID, service: ServiceDep, principal: RolesAdmin, session: DbSession
) -> Response:
    """Delete an OIDC mapping."""
    await service.delete_mapping(principal, mapping_id)
    await session.commit()
    return Response(status_code=204)
