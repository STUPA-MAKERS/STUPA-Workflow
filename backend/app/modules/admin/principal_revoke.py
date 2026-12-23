"""Revoke the memberships of a person who no longer logs in ("Rechte entziehen").

The OIDC groups of an account come from the last login. A person whom the IdP removed
from a group, and who never logs in again, keeps the memberships of that group. A
holder of ``org.admin.user.revoke_groups`` clears the stored groups here; the OIDC sync
then ends each membership with the source ``oidc`` of the account (spec 000158, 003555,
003556). A membership with the source ``manual`` or ``bootstrap`` stays.

The revoke ends every session of the person, because a session renews itself at the
IdP and would set the groups again. Optionally the account is deactivated.
"""

from __future__ import annotations

from datetime import UTC, date, datetime, time
from uuid import UUID

from sqlalchemy import ColumnElement, case, func, select, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.schemas import (
    PrincipalRevokeIn,
    RevokeMembershipOut,
    RevokePreviewOut,
    RevokePrincipalOut,
    RevokeResultOut,
)
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import AuditService
from app.modules.auth.membership_sync import sync_principal_memberships
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.sessions import end_principal_sessions
from app.modules.teams.holders import local_today, valid_on
from app.modules.teams.last_admin import keeps_role_admin
from app.modules.teams.models import Membership, Role, Team
from app.shared.errors import ConflictError, NotFoundError

_OIDC = "oidc"


def last_login_filter(before: date | None, include_never: bool) -> ColumnElement[bool] | None:
    """Return the WHERE clause of the user-list filter "Letzter Login".

    ``before`` keeps the people whose last login is before that day (UTC);
    ``include_never`` adds the people who never logged in. Without ``before``,
    ``include_never`` keeps only those. Neither gives None (no filter).
    """
    never = PrincipalRow.last_login.is_(None)
    if before is not None:
        older = PrincipalRow.last_login < datetime.combine(before, time.min, tzinfo=UTC)
        return older | never if include_never else older
    return never if include_never else None


def has_groups_filter(has_groups: bool | None) -> ColumnElement[bool] | None:
    """Return the WHERE clause of the user-list filter "Hat SSO-Gruppen" (None: no filter).

    ``oidc_groups`` can be SQL NULL, a JSON ``null`` or an array, so the length is read
    only for an array (a CASE, because SQL does not short-circuit an AND).
    """
    if has_groups is None:
        return None
    col = PrincipalRow.oidc_groups
    length = case((func.jsonb_typeof(col) == "array", func.jsonb_array_length(col)), else_=0)
    return length > 0 if has_groups else length == 0


async def principals_with_access(session: AsyncSession, ids: list[UUID]) -> set[UUID]:
    """Return the principals of ``ids`` that a revoke can change.

    That is a stored OIDC group or a running membership with the source ``oidc``. One
    UNION query.
    """
    if not ids:
        return set()
    col = PrincipalRow.oidc_groups
    length = case((func.jsonb_typeof(col) == "array", func.jsonb_array_length(col)), else_=0)
    stmt = union(
        select(PrincipalRow.id).where(PrincipalRow.id.in_(ids), length > 0),
        select(Membership.principal_id).where(
            Membership.principal_id.in_(ids),
            Membership.source == _OIDC,
            valid_on(local_today()),
        ),
    )
    return {r for r in (await session.execute(stmt)).scalars().all() if r is not None}


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


class PrincipalRevokeService:
    """Preview and run the revoke of the OIDC memberships of one person."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to a session."""
        self.session = session

    async def _principal(self, principal_id: UUID, *, lock: bool) -> PrincipalRow:
        """Load the principal (``FOR UPDATE`` with ``lock``).

        Raises:
            NotFoundError: No principal has this id (404).
            ConflictError: The account is merged (``principal_merged``) (409).
        """
        query = select(PrincipalRow).where(PrincipalRow.id == principal_id)
        stmt = query.with_for_update() if lock else query
        row = (await self.session.scalars(stmt)).first()
        if row is None:
            raise NotFoundError(f"principal {principal_id} not found")
        if row.merged_into is not None:
            raise ConflictError("A merged account holds no rights.", code="principal_merged")
        return row

    async def _oidc_memberships(self, principal_id: UUID) -> list[RevokeMembershipOut]:
        """Return the running memberships with the source ``oidc``, by team and role."""
        rows = await self.session.execute(
            select(Membership.id, Team.id, Team.name, Role.id, Role.name_i18n)
            .join(Role, Role.id == Membership.role_id)
            .join(Team, Team.id == Role.team_id)
            .where(
                Membership.principal_id == principal_id,
                Membership.source == _OIDC,
                valid_on(local_today()),
            )
            .order_by(Team.name, Role.key, Membership.id)
        )
        return [
            RevokeMembershipOut(
                id=mid,
                team_id=tid,
                team_name=tname or "",
                role_id=rid,
                role_label=dict(names or {}),
            )
            for mid, tid, tname, rid, names in rows.tuples()
        ]

    async def preview(self, principal_id: UUID, *, actor: str) -> RevokePreviewOut:
        """List the stored groups and the memberships that the revoke ends. Writes nothing.

        Raises:
            NotFoundError: No principal has this id (404).
            ConflictError: The account is merged (``principal_merged``) (409).
        """
        row = await self._principal(principal_id, lock=False)
        return RevokePreviewOut(
            principal=RevokePrincipalOut(
                id=row.id,
                display_name=row.display_name,
                email=row.email,
                last_login=_iso(row.last_login),
                active=row.active is not False,
            ),
            groups=[str(g) for g in (row.oidc_groups or [])],
            memberships=await self._oidc_memberships(row.id),
            is_self=row.sub == actor,
        )

    async def revoke(
        self, principal_id: UUID, payload: PrincipalRevokeIn, *, actor: str
    ) -> RevokeResultOut:
        """Clear the stored groups, run the OIDC sync and commit.

        Raises:
            NotFoundError: No principal has this id (404).
            ConflictError: The own account (``revoke_own_account``) or a merged
                account (``principal_merged``) (409).
        """
        try:
            row = await self._principal(principal_id, lock=True)
            if row.sub == actor:
                raise ConflictError(
                    "You cannot revoke the rights of your own account.",
                    code="revoke_own_account",
                )
            ending = await self._oidc_memberships(row.id)
            removed = [str(g) for g in (row.oidc_groups or [])]
            async with keeps_role_admin(self.session):
                deactivated = await self._apply(row, removed, ending, actor, payload.deactivate)
            await self.session.commit()
        except BaseException:
            await self.session.rollback()
            raise
        return RevokeResultOut(
            removed_groups=removed,
            ended_memberships=len(ending),
            deactivated=deactivated,
        )

    async def _apply(
        self,
        row: PrincipalRow,
        removed: list[str],
        ending: list[RevokeMembershipOut],
        actor: str,
        deactivate: bool,
    ) -> bool:
        """Write the revoke. Does not commit. Returns True when it deactivated the account."""
        s = self.session
        audit = AuditService(s)
        row.oidc_groups = []
        await s.flush()
        await sync_principal_memberships(s, row)
        await end_principal_sessions(s, row.id)
        deactivated = deactivate and row.active is not False
        if deactivated:
            row.active = False
            await audit.record(
                actor=actor,
                action=AuditAction.ROLE_CHANGE,
                target_type="principal",
                target_id=str(row.id),
            )
        await audit.record(
            actor=actor,
            action=AuditAction.PRINCIPAL_ACCESS_REVOKE,
            target_type="principal",
            target_id=str(row.id),
            data={
                "removedGroups": removed,
                "membershipIds": [str(m.id) for m in ending],
                "deactivated": deactivated,
            },
        )
        return deactivated
