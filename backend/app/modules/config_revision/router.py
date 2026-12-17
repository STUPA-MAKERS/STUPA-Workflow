"""``config_revision`` API router: list, diff and restore.

An audit reader can read, and so can a config editor. A restore needs the config
permission of the entity: ``org.admin.form.manage``, ``org.admin.flow.manage`` or
``org.admin.site.manage``.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query

from app.deps import DbSession, Principal, require_any_permission, require_principal
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import AuditService
from app.modules.config_revision.models import ConfigRevision
from app.modules.config_revision.reapply import reapply_snapshot
from app.modules.config_revision.schemas import (
    ConfigRevisionDiffOut,
    ConfigRevisionOut,
)
from app.modules.config_revision.service import (
    ENTITY_DOCUMENT_TYPE,
    ENTITY_FLOW,
    ENTITY_FORM,
    ENTITY_SITE_CONFIG,
    ENTITY_STATUS_LIST,
    ConfigRevisionService,
)
from app.shared.errors import ForbiddenError, NotFoundError, ProblemDetail
from app.shared.permissions import STATUS_LIST_PERMISSIONS

router = APIRouter(prefix="/admin/config-revisions", tags=["config-revision"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_AUTH_ERRORS: dict[int | str, dict[str, Any]] = {401: _PROBLEM, 403: _PROBLEM}

#: Reads: an audit reader or a config editor. The sidebar lives in the editors.
_READABLE = Depends(
    require_any_permission(
        "org.audit.view", "org.admin.form.manage", "org.admin.flow.manage", "org.admin.site.manage"
    )
)

_RESTORE_PERM: dict[str, str] = {
    ENTITY_FORM: "org.admin.form.manage",
    ENTITY_FLOW: "org.admin.flow.manage",
    ENTITY_SITE_CONFIG: "org.admin.site.manage",
    ENTITY_DOCUMENT_TYPE: "org.admin.doc_template.manage",
}


def get_service(session: DbSession) -> ConfigRevisionService:
    """Build the config-revision service."""
    return ConfigRevisionService(session)


ServiceDep = Annotated[ConfigRevisionService, Depends(get_service)]


def _require_restore_perm(principal: Principal, entity_type: str, entity_id: str) -> None:
    perm = (
        STATUS_LIST_PERMISSIONS.get(entity_id)
        if entity_type == ENTITY_STATUS_LIST
        else _RESTORE_PERM.get(entity_type)
    )
    if perm is None or not principal.has(perm):
        raise ForbiddenError(f"Missing permission to restore {entity_type} config.")


@router.get(
    "",
    response_model=list[ConfigRevisionOut],
    dependencies=[_READABLE],
    responses=_AUTH_ERRORS,
)
async def list_config_revisions(
    service: ServiceDep,
    entity_type: Annotated[str, Query(alias="entityType")],
    entity_id: Annotated[str, Query(alias="entityId")],
) -> list[ConfigRevisionOut]:
    """List the snapshots of an entity, newest first, for the version sidebar."""
    rows = await service.list_for(entity_type, entity_id)
    names = await AuditService(service.session).resolve_actor_names([r.created_by for r in rows])
    head_id = rows[0].id if rows else None
    return [
        ConfigRevisionOut.from_row(
            r,
            created_by_name=names.get(r.created_by or ""),
            is_current=(r.id == head_id),
        )
        for r in rows
    ]


@router.get(
    "/{revision_id}/diff",
    response_model=ConfigRevisionDiffOut,
    dependencies=[_READABLE],
    responses={**_AUTH_ERRORS, 404: _PROBLEM},
)
async def get_config_revision_diff(
    revision_id: UUID,
    service: ServiceDep,
) -> ConfigRevisionDiffOut:
    """Return the field diff of a snapshot against its predecessor."""
    revision = await service.get(revision_id)
    if revision is None:
        raise NotFoundError(f"config revision {revision_id} not found")
    prev = (
        await service.get(revision.prev_revision_id)
        if revision.prev_revision_id is not None
        else None
    )
    diff = await service.diff(revision)
    return ConfigRevisionDiffOut(
        id=revision.id,
        entityType=revision.entity_type,
        entityId=revision.entity_id,
        version=revision.version,
        prevVersion=prev.version if prev is not None else None,
        diff=diff,
    )


@router.post(
    "/{revision_id}/restore",
    status_code=204,
    responses={**_AUTH_ERRORS, 404: _PROBLEM},
)
async def restore_config_revision(
    revision_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> None:
    """Replay an earlier snapshot as the new active version (sidebar restore).

    This is a forward operation with no conflict block. It makes the chosen state
    current again and keeps the earlier versions. The caller needs the config
    permission of the entity: form, flow or site_config.
    """
    revision: ConfigRevision | None = await service.get(revision_id)
    if revision is None:
        raise NotFoundError(f"config revision {revision_id} not found")
    _require_restore_perm(principal, revision.entity_type, revision.entity_id)
    await reapply_snapshot(
        service.session,
        entity_type=revision.entity_type,
        entity_id=revision.entity_id,
        snapshot=revision.snapshot or {},
        actor=principal.sub,
        action=AuditAction.CONFIG_CHANGE,
        extra_data={"restoredFromVersion": revision.version},
    )
