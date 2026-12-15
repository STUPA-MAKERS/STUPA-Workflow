"""The admin route of the permission keys; the roles are in ``app.modules.roles``."""

from __future__ import annotations

from fastapi import APIRouter

from app.modules.admin.router.deps import (
    _ROLES,
    ServiceDep,
    _errors,
)

router = APIRouter(prefix="/admin", tags=["admin"])


@router.get(
    "/permissions",
    response_model=list[str],
    dependencies=[_ROLES],
    responses=_errors(401, 403),
)
async def list_permissions(service: ServiceDep) -> list[str]:
    """List the selectable permission keys for the roles UI."""
    return service.list_permissions()
