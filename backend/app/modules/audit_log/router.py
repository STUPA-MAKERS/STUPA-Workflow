"""Audit API router (``/api/admin/audit``): read, verify, revert.

The chain check has two forms. ``GET /verify`` computes the result live and stores
nothing; the MCP tool uses it. ``POST /verify`` computes the result and stores it in
``audit_verification``. ``GET /verify/latest`` reads the newest stored result for the
admin tile, without the cost of a full check.

RBAC is fail-closed. A request without a session gets 401. A request without the
permission gets 403. The read view resolves actor subs, target ids and ``data``
UUIDs to display names on the server.

WARNING: ``org.audit.view`` is a GLOBAL platform-wide read permission with no Team
scope. The resolved log exposes PII across all Teams. Grant it to the ``admin``
role only. There is no "scoped" auditing.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Query
from pydantic import AwareDatetime

from app.deps import DbSession, Principal, require_principal
from app.modules.audit.schemas import (
    AuditActorOut,
    AuditEntryOut,
    AuditPageOut,
    AuditRevertOut,
    AuditVerificationOut,
    ChainVerificationOut,
)
from app.modules.audit_log.service import AuditLogService, data_uuid_strings
from app.modules.config_revision.revert import RevertService
from app.modules.meetings.publisher import MeetingPublisher, get_meeting_publisher
from app.shared.errors import ProblemDetail
from app.shared.paging import DEFAULT_LIMIT, MAX_LIMIT

router = APIRouter(prefix="/admin/audit", tags=["audit"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_AUTH_ERRORS: dict[int | str, dict[str, Any]] = {401: _PROBLEM, 403: _PROBLEM}


def get_audit_service(session: DbSession) -> AuditLogService:
    """Build the audit service."""
    return AuditLogService(session)


ServiceDep = Annotated[AuditLogService, Depends(get_audit_service)]


@router.get(
    "",
    response_model=AuditPageOut,
    dependencies=[Depends(require_principal("org.audit.view"))],
    responses=_AUTH_ERRORS,
)
async def list_audit(
    service: ServiceDep,
    action: Annotated[str | None, Query()] = None,
    actor: Annotated[str | None, Query()] = None,
    since: Annotated[AwareDatetime | None, Query()] = None,
    until: Annotated[AwareDatetime | None, Query()] = None,
    before: Annotated[int | None, Query(ge=1)] = None,
    limit: Annotated[int, Query(ge=1, le=MAX_LIMIT)] = DEFAULT_LIMIT,
    q: Annotated[str | None, Query(max_length=200)] = None,
    label_action: Annotated[list[str] | None, Query(alias="labelAction", max_length=100)] = None,
) -> AuditPageOut:
    """Read the audit log with keyset paging.

    The ``before`` cursor pages backwards and the newest entry comes first. Filter
    by ``action``, by ``actor``, or by the time window ``since``/``until``. ``q`` is
    the search of the page (spec 002693); ``labelAction`` names the action keys whose shown
    label holds the search, because the labels live in the frontend. The
    window bounds must carry a time zone, because the ``at`` column is timestamptz
    and asyncpg rejects a naive value with a 500; Pydantic rejects it with 422.
    """
    items, has_more = await service.query_cursor(
        action=action,
        actor=actor,
        since=since,
        until=until,
        before=before,
        limit=limit,
        q=q,
        label_actions=tuple(label_action or ()),
    )
    names = await service.resolve_actor_names([e.actor for e in items])
    labels = await service.resolve_target_labels([(e.target_type, e.target_id) for e in items])
    resolved_ids = await service.resolve_data_ids([e.data for e in items])
    revertable = await service.revertable_flags(items)
    out = tuple(
        AuditEntryOut.from_entry(
            e,
            names.get(e.actor or ""),
            labels.get((e.target_type or "", e.target_id or "")),
            {k: resolved_ids[k] for k in data_uuid_strings(e.data) if k in resolved_ids},
            revertable=revertable.get(e.id, False),
        )
        for e in items
    )
    return AuditPageOut(
        items=out,
        nextCursor=items[-1].id if (has_more and items) else None,
        hasMore=has_more,
    )


@router.get(
    "/actors",
    response_model=list[AuditActorOut],
    dependencies=[Depends(require_principal("org.audit.view"))],
    responses=_AUTH_ERRORS,
)
async def list_audit_actors(service: ServiceDep) -> list[AuditActorOut]:
    """List distinct log actors for the actor filter, with resolved names."""
    return [AuditActorOut(sub=sub, name=name) for sub, name in await service.list_actors()]


@router.get(
    "/verify",
    response_model=ChainVerificationOut,
    dependencies=[Depends(require_principal("org.audit.view"))],
    responses=_AUTH_ERRORS,
)
async def verify_audit_chain(service: ServiceDep) -> ChainVerificationOut:
    """Recompute the hash chain and report ``valid`` plus the first break, if any.

    The check needs ``org.audit.view``, like the reads (spec 003594).
    """
    result = await service.verify_chain()
    return ChainVerificationOut(
        valid=result.valid,
        checked=result.checked,
        brokenAt=result.broken_at,
        reason=result.reason,
    )


@router.post(
    "/verify",
    response_model=AuditVerificationOut,
    responses={**_AUTH_ERRORS, 409: _PROBLEM, 429: _PROBLEM},
)
async def run_audit_verification(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.audit.view"))],
) -> AuditVerificationOut:
    """Verify the whole chain now and store the result (``trigger = manual``).

    The call reads the whole log, so it takes as long as the live check. Only one
    check runs at a time, and a manual check can run again only after a cooldown of
    5 minutes. The store keeps the newest 100 results, the first failed result of
    each break and the newest result of each trigger. Another running check gives
    409; a call inside the cooldown gives 429 with Retry-After.
    """
    row = await service.run_manual_verification(triggered_by=principal.sub)
    return AuditVerificationOut.from_row(row)


@router.get(
    "/verify/latest",
    response_model=AuditVerificationOut | None,
    dependencies=[Depends(require_principal("org.audit.view"))],
    responses=_AUTH_ERRORS,
)
async def latest_audit_verification(service: ServiceDep) -> AuditVerificationOut | None:
    """Read the newest stored chain check. ``null`` before the first check."""
    row = await service.latest_verification()
    return AuditVerificationOut.from_row(row) if row is not None else None


@router.post(
    "/{entry_id}/revert",
    response_model=AuditRevertOut,
    dependencies=[Depends(require_principal("org.audit.revert"))],
    responses={**_AUTH_ERRORS, 404: _PROBLEM, 409: _PROBLEM},
)
async def revert_audit_entry(
    entry_id: int,
    session: DbSession,
    principal: Annotated[Principal, Depends(require_principal("org.audit.revert"))],
    publisher: Annotated[MeetingPublisher, Depends(get_meeting_publisher)],
) -> AuditRevertOut:
    """Revert the change that ``entry_id`` describes.

    The call restores the prior state. It answers 404 when the entry or the revision
    is missing, and 409 when it is not revertable or stale. The platform logs the
    revert itself, and that log entry is revertable too.

    The revert is destructive, so it has its own permission ``org.audit.revert``.
    ``RevertService`` also re-asserts the granular permission of the original
    operation, so the route passes the principal through. A status revert that
    leaves a vote state cancels its votes, and the publisher sends
    ``vote_cancelled`` to the live clients of the meeting. The route commits, because
    the revert of a Bestellung or a membership leaves the commit to its caller.
    """
    result = await RevertService(session, publisher).revert(entry_id, principal.sub, principal)
    await session.commit()
    return AuditRevertOut(
        revertedAuditId=result.reverted_audit_id,
        entityType=result.entity_type,
        entityId=result.entity_id,
    )
