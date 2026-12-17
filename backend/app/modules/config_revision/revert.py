"""Revert an audited operation from the audit log (``org.audit.revert``).

``RevertService`` dispatches on the audit entry. A config change carries
``data.revisionId``. The service replays the predecessor snapshot, but only while the
entity did not change after that entry (``head == R``). If it changed, the service
answers 409. A status change resets the application to the prior state. A budget
mutation gets its inverse: the service deletes an additive operation and restores an
update from the captured prior state. Every revert is itself an audit entry, and it
is revertable where that makes sense.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import (
    REVERTABLE_BUDGET_ACTIONS,
    REVERTABLE_ORDER_ACTIONS,
    AuditAction,
)
from app.modules.audit.models import AuditEntry
from app.modules.auth.principal import Principal
from app.modules.config_revision.reapply import reapply_snapshot
from app.modules.config_revision.service import (
    ENTITY_DOCUMENT_TYPE,
    ENTITY_FLOW,
    ENTITY_FORM,
    ENTITY_SITE_CONFIG,
    ENTITY_STATUS_LIST,
    ConfigRevisionService,
)
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError
from app.shared.permissions import STATUS_LIST_PERMISSIONS

if TYPE_CHECKING:
    from app.modules.meetings.publisher import MeetingPublisher

#: Permission per entity that the original config change needed. This is the same gate
#: as the sidebar restore. A revert is an equally strong mutation, so it must require
#: the same granular permission, not only the global ``org.audit.revert``.
_CONFIG_REVERT_PERM: dict[str, str] = {
    ENTITY_FORM: "org.admin.form.manage",
    ENTITY_FLOW: "org.admin.flow.manage",
    ENTITY_SITE_CONFIG: "org.admin.site.manage",
    ENTITY_DOCUMENT_TYPE: "org.admin.doc_template.manage",
}

#: Budget mutations need the same permission as the original mutation. Structure work
#: on nodes and allocations needs ``org.finance.budget.configure``. Bookings and transfers move
#: money and need ``org.finance.booking.manage``.
_BUDGET_REVERT_PERM: dict[AuditAction, str] = {
    AuditAction.BUDGET_NODE_CREATE: "org.finance.budget.configure",
    AuditAction.BUDGET_NODE_UPDATE: "org.finance.budget.configure",
    AuditAction.BUDGET_ALLOCATION_SET: "org.finance.budget.configure",
    AuditAction.BUDGET_TRANSFER_CREATE: "org.finance.booking.manage",
    AuditAction.BUDGET_EXPENSE_CREATE: "org.finance.booking.manage",
    AuditAction.BUDGET_EXPENSE_UPDATE: "org.finance.booking.manage",
}


#: A save of the feature switches needs ``org.admin.feature.manage``, not ``org.admin.site.manage``,
#: and so does its revert.
FEATURES_REVERT_PERM = "org.admin.feature.manage"
#: The permission of each page that saves one part of the site config, and of its revert.
SECTION_REVERT_PERM: dict[str, str] = {
    "features": FEATURES_REVERT_PERM,
    "linkHosts": "org.admin.integration.manage",
}


def _saved_section(entity_type: str, data: Mapping[str, object]) -> str | None:
    """Return the part of the site config that the audit entry saved alone, or None.

    A save of the feature switches carries ``section = features``, a save of the page
    "Link-Hosts" ``section = linkHosts`` (spec 003394). Its revert sets only that part
    back, and a revert of that revert is again a save of that part.
    """
    section = data.get("section")
    if entity_type == ENTITY_SITE_CONFIG and isinstance(section, str):
        return section if section in SECTION_REVERT_PERM else None
    return None


def _uuid_or_none(raw: object) -> UUID | None:
    """Read a stored UUID string; anything else gives None."""
    return UUID(raw) if isinstance(raw, str) and raw else None


@dataclass(frozen=True, slots=True)
class RevertResult:
    """What a revert changed, and the audit entry it reverted."""

    entity_type: str
    entity_id: str
    reverted_audit_id: int


@dataclass(frozen=True, slots=True)
class RevertService:
    """Run the audit-log revert, bound to an ``AsyncSession``.

    The publisher sends ``vote_cancelled`` when a status revert cancels the votes of a
    state.
    """

    session: AsyncSession
    publisher: MeetingPublisher | None = None

    async def revert(
        self,
        audit_entry_id: int,
        actor: str,
        principal: Principal | None = None,
    ) -> RevertResult:
        """Revert the operation described by ``audit_entry_id``.

        The service checks the granular permission of the original operation again, on
        top of the ``org.audit.revert`` gate of the router. A delegated ``org.audit.revert``
        role therefore gets no config or money authority.

        ``actor`` is the OIDC ``sub`` to record on the new audit entry. ``principal``
        is the caller. Pass ``None`` for an internal caller or a test to skip the extra
        permission check. The production path always passes the principal through.

        Returns:
            The entity that the revert changed and the audit entry it reverted.

        Raises:
            NotFoundError: The audit entry does not exist (404).
            ConflictError: The entry is not revertable, is stale, or was reverted
                before (409).
            ForbiddenError: The principal lacks the permission of the original
                operation (403).
        """
        entry = (
            await self.session.execute(select(AuditEntry).where(AuditEntry.id == audit_entry_id))
        ).scalar_one_or_none()
        if entry is None:
            raise NotFoundError(f"audit entry {audit_entry_id} not found")

        data = entry.data or {}
        if data.get("revisionId"):
            return await self._revert_config(entry, actor, principal)
        if entry.action == AuditAction.STATUS_CHANGE:
            return await self._revert_status(entry, actor, principal)
        if entry.action in REVERTABLE_BUDGET_ACTIONS:
            return await self._revert_budget(entry, actor, principal)
        if entry.action in REVERTABLE_ORDER_ACTIONS:
            return await self._revert_order(entry, actor, principal)
        if entry.action == AuditAction.ROLE_CHANGE and entry.target_type == "team_membership":
            return await self._revert_membership(entry, actor, principal)
        raise ConflictError("This audit entry is not revertable.", code="not_revertable")

    @staticmethod
    def _require(principal: Principal | None, perm: str, what: str) -> None:
        """Check the permission of the original operation, on top of ``org.audit.revert``.

        ``principal`` is the caller. ``None`` skips the check, for an internal caller
        or a test. ``what`` names the reverted operation for the error message.

        Raises:
            ForbiddenError: The principal does not hold ``perm``.
        """
        if principal is not None and not principal.has(perm):
            raise ForbiddenError(f"Missing permission to revert {what} (requires {perm}).")

    async def _revert_config(
        self, entry: AuditEntry, actor: str, principal: Principal | None
    ) -> RevertResult:
        """Revert a config change: replay the predecessor snapshot as the active version."""
        revision_id = str((entry.data or {}).get("revisionId") or "")
        revisions = ConfigRevisionService(self.session)
        recorded = await revisions.get(revision_id)
        if recorded is None:
            raise NotFoundError(f"config revision {revision_id} not found")

        section = _saved_section(recorded.entity_type, entry.data or {})
        perm = (
            SECTION_REVERT_PERM[section]
            if section is not None
            else STATUS_LIST_PERMISSIONS.get(recorded.entity_id)
            if recorded.entity_type == ENTITY_STATUS_LIST
            else _CONFIG_REVERT_PERM.get(recorded.entity_type)
        )
        if perm is None:
            raise ForbiddenError(f"Cannot revert unknown config entity {recorded.entity_type}.")
        self._require(principal, perm, f"{recorded.entity_type} config")

        if recorded.prev_revision_id is None:
            raise ConflictError(
                "Cannot revert the first config state (nothing to revert to).",
                code="nothing_to_revert",
            )
        prev = await revisions.get(recorded.prev_revision_id)
        if prev is None:  # pragma: no cover - prev is append-only, cannot be missing
            raise NotFoundError("previous config revision not found")

        head = await revisions.head(recorded.entity_type, recorded.entity_id)
        if head is None or head.id != recorded.id:
            raise ConflictError(
                "A newer change exists for this config; revert that first.",
                code="stale_revert",
            )

        await reapply_snapshot(
            self.session,
            entity_type=prev.entity_type,
            entity_id=prev.entity_id,
            snapshot=prev.snapshot or {},
            actor=actor,
            action=AuditAction.CONFIG_REVERT,
            extra_data={
                "revertedAuditId": entry.id,
                "revertedRevisionId": str(recorded.id),
            },
            section=section,
        )
        return RevertResult(
            entity_type=recorded.entity_type,
            entity_id=recorded.entity_id,
            reverted_audit_id=entry.id,
        )

    async def _revert_status(
        self, entry: AuditEntry, actor: str, principal: Principal | None
    ) -> RevertResult:
        """Revert an application status transition back to the prior state.

        The application leaves its current state, so the flow cancels the votes of
        that state and the publisher sends ``vote_cancelled``. The revert needs
        ``org.application.status.change``, because a status reset is a state transition like
        one that a user fires by hand. The decision that the change wrote gives way to
        the one before it. A reverted revert that swapped decisions swaps them back.
        """
        from app.modules.applications.decision import DecisionSwap
        from app.modules.flow.service import FlowService

        self._require(principal, "org.application.status.change", "an application status change")

        data = entry.data or {}
        app_id = entry.target_id
        from_raw = data.get("fromStateId")
        to_raw = data.get("toStateId")
        if not app_id or not from_raw or not to_raw:
            raise ConflictError("This status change is not revertable.", code="not_revertable")
        event_raw = data.get("statusEventId")
        swap = (
            DecisionSwap(
                undone_id=_uuid_or_none(data.get("decisionUndoneId")),
                restored_id=_uuid_or_none(data.get("decisionRestoredId")),
            )
            if "decisionUndoneId" in data or "decisionRestoredId" in data
            else None
        )
        await FlowService(self.session, publisher=self.publisher).revert_status(
            UUID(app_id),
            from_state_id=UUID(from_raw),
            to_state_id=UUID(to_raw),
            actor=actor,
            reverted_audit_id=entry.id,
            reverted_status_event_id=UUID(event_raw) if event_raw else None,
            decision_swap=swap,
        )
        return RevertResult(
            entity_type="application",
            entity_id=app_id,
            reverted_audit_id=entry.id,
        )

    async def _revert_order(
        self, entry: AuditEntry, actor: str, principal: Principal | None
    ) -> RevertResult:
        """Take back a change of a Bestellung (needs ``org.finance.order.manage``)."""
        from app.modules.orders.service import MANAGE_PERMISSION, OrderService

        self._require(principal, MANAGE_PERMISSION, "a change of a Bestellung")
        await OrderService(self.session).revert_audit(entry, actor)
        return RevertResult(
            entity_type="order", entity_id=entry.target_id or "", reverted_audit_id=entry.id
        )

    async def _revert_membership(
        self, entry: AuditEntry, actor: str, principal: Principal | None
    ) -> RevertResult:
        """Take back a membership change by hand (spec 003551)."""
        from app.modules.roles.service import RoleService

        await RoleService(self.session).revert_membership(entry, actor, principal)
        return RevertResult(
            entity_type="team_membership",
            entity_id=entry.target_id or "",
            reverted_audit_id=entry.id,
        )

    async def _revert_budget(
        self, entry: AuditEntry, actor: str, principal: Principal | None
    ) -> RevertResult:
        """Revert a budget mutation with the inverse operation for its action type."""
        from app.modules.budget.tree.service import BudgetTreeService

        perm = _BUDGET_REVERT_PERM.get(AuditAction(entry.action))
        if perm is None:  # pragma: no cover - covered by REVERTABLE_BUDGET_ACTIONS
            raise ConflictError("This audit entry is not revertable.", code="not_revertable")
        self._require(principal, perm, "a budget money mutation")

        await BudgetTreeService(self.session, actor=actor).revert_audit(entry, actor)
        return RevertResult(
            entity_type=entry.target_type or "budget",
            entity_id=entry.target_id or "",
            reverted_audit_id=entry.id,
        )
