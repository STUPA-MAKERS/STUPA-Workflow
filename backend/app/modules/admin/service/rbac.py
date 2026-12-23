"""The user list of the admin: the accounts with their memberships of today.

The roles, the memberships and the OIDC mappings are in ``app.modules.roles``.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date
from uuid import UUID

from sqlalchemy import ColumnElement, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.principal_revoke import (
    has_groups_filter,
    last_login_filter,
    principals_with_access,
)
from app.modules.admin.schemas import PrincipalOut, RoleAssignmentOut
from app.modules.admin.service.service_base import ConfigServiceBase, _iso
from app.modules.audit.actions import AuditAction
from app.modules.auth.models import Principal
from app.modules.auth.sessions import end_principal_sessions
from app.modules.teams import holders
from app.modules.teams.last_admin import keeps_role_admin
from app.modules.teams.models import Membership
from app.shared.errors import ConflictError, NotFoundError
from app.shared.permissions import PERMISSION_CATALOGUE
from app.shared.search import escape_like


def _assignment_out(row: Membership) -> RoleAssignmentOut:
    return RoleAssignmentOut(
        id=row.id,
        principal_id=row.principal_id,
        role_id=row.role_id,
        granted_by=row.granted_by,
    )


async def _assignments(session: AsyncSession, ids: list[UUID]) -> list[Membership]:
    """Return the memberships of the accounts that are valid today (spec 003706)."""
    if not ids:
        return []
    today = holders.local_today()
    rows = await session.scalars(
        select(Membership).where(Membership.principal_id.in_(ids), holders.valid_on(today))
    )
    return list(rows.all())


def _principal_out(
    row: Principal,
    assignments: list[Membership],
    merged_names: dict[UUID, str | None] | None = None,
    *,
    has_access: bool = False,
) -> PrincipalOut:
    return PrincipalOut(
        id=row.id,
        sub=row.sub,
        email=row.email,
        display_name=row.display_name,
        last_login=_iso(row.last_login),
        active=True if row.active is None else row.active,
        assignments=[_assignment_out(a) for a in assignments],
        oidc_groups=[str(g) for g in (row.oidc_groups or [])],
        merged_into_id=row.merged_into,
        merged_into_name=((merged_names or {}).get(row.merged_into) if row.merged_into else None),
        merged_at=_iso(row.merged_at),
        has_access=has_access,
    )


def _search_clause(query: str) -> ColumnElement[bool]:
    """Match ``query`` as a case-insensitive substring of the sub, the e-mail or the name."""
    like = f"%{escape_like(query)}%"
    return or_(
        Principal.sub.ilike(like, escape="\\"),
        Principal.email.ilike(like, escape="\\"),
        Principal.display_name.ilike(like, escape="\\"),
    )


class RbacOps(ConfigServiceBase):
    """Roles, role assignments, principals and OIDC group mappings."""

    async def search_principals(
        self,
        query: str | None,
        limit: int = 50,
        *,
        last_login_before: date | None = None,
        include_never: bool = False,
        has_groups: bool | None = None,
    ) -> list[PrincipalOut]:
        """Search principals (users) by OIDC ``sub``, name or e-mail.

        ``query`` matches as a case-insensitive substring. The e-mail column is
        CITEXT and therefore case-insensitive anyway. Without ``query`` the
        search returns the first ``limit`` principals.

        The filters of the user list: ``last_login_before`` keeps the people
        whose last login is before that day, ``include_never`` adds the people who
        never logged in (alone: only those), ``has_groups`` keeps the people with
        (true) or without (false) OIDC groups.

        Returns:
            The principals with their role assignments and ``hasAccess``. One
            follow-up query loads the assignments and one the access ties, so there
            is no N+1.

        The search escapes the LIKE metacharacters, because otherwise ``%`` and ``_``
        act as wildcards and allow wildcard injection or an index bypass.
        """
        filters = tuple(
            clause
            for clause in (
                last_login_filter(last_login_before, include_never),
                has_groups_filter(has_groups),
            )
            if clause is not None
        )
        search = (_search_clause(query),) if query else ()
        stmt = (
            select(Principal)
            .where(*filters, *search)
            .order_by(Principal.display_name, Principal.sub)
            .limit(limit)
        )
        rows = (await self.session.scalars(stmt)).all()
        ids = [r.id for r in rows]
        assignments = await _assignments(self.session, ids)
        access = await principals_with_access(self.session, ids)
        merged_names = await self._merged_names(rows)
        return [
            _principal_out(
                r,
                [a for a in assignments if a.principal_id == r.id],
                merged_names,
                has_access=r.id in access,
            )
            for r in rows
        ]

    async def _merged_names(self, rows: Sequence[Principal]) -> dict[UUID, str | None]:
        """Name the accounts that the merged rows point at. One query."""
        from app.modules.auth.identity import refs_by_id

        refs = await refs_by_id(self.session, {r.merged_into for r in rows if r.merged_into})
        return {pid: ref.name for pid, ref in refs.items()}

    async def set_principal_active(
        self, principal_id: UUID, active: bool, actor: str
    ) -> PrincipalOut:
        """Activate or deactivate a user.

        ``actor`` is the OIDC ``sub`` of the caller.

        Raises:
            NotFoundError: No principal has this id (404).
            ConflictError: The caller tries to deactivate their own account (the
                self-lockout guard), or to activate a merged account, which is a
                locked reference that never logs in again.
        """
        principal = await self.session.get(Principal, principal_id)
        if principal is None:
            raise NotFoundError(f"principal {principal_id} not found")
        if not active and principal.sub == actor:
            raise ConflictError("you cannot deactivate your own account", code="self_deactivation")
        if active and principal.merged_into is not None:
            raise ConflictError("a merged account cannot be activated", code="principal_merged")
        async with keeps_role_admin(self.session):
            principal.active = active
        if not active:
            await end_principal_sessions(self.session, principal.id)
        await self._audit(actor, AuditAction.ROLE_CHANGE, "principal", principal.id)
        await self.session.commit()
        assignments = await _assignments(self.session, [principal_id])
        merged_names = await self._merged_names([principal])
        access = await principals_with_access(self.session, [principal.id])
        return _principal_out(
            principal, list(assignments), merged_names, has_access=principal.id in access
        )

    def list_permissions(self) -> list[str]:
        """Return the catalog of permission keys for the roles and permissions UI."""
        return list(PERMISSION_CATALOGUE)
