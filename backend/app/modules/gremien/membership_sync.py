"""The OIDC sync: start and end the memberships with the source ``oidc`` (spec 003555).

The sync compares the cached OIDC groups of an account with the OIDC mappings (spec
003521). It starts a membership with the start date today for each role that a group
maps to and that the account does not hold today through such a membership. It ends
each membership with the source ``oidc`` that is valid today when no group maps to its
role: the end date is yesterday, and a membership that started today goes. It never
changes a membership with the source ``manual`` or ``bootstrap``.

The sync runs at each OIDC login and check at the IdP, for each account after a change
of an OIDC mapping, for the account that stays after a merge, and after a clear of the
groups (spec 003556). A merged account holds no group.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import AuditService
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.teams import holders
from app.modules.teams.models import Membership, OidcMapping

#: The writer of the memberships of the sync (spec 003518).
SYNC_ACTOR = "system"


async def _desired_roles(session: AsyncSession, groups: set[str]) -> set[UUID]:
    """Return the roles that the groups map to."""
    if not groups:
        return set()
    rows = await session.scalars(
        select(OidcMapping.role_id).where(OidcMapping.oidc_group.in_(groups))
    )
    return set(rows.all())


async def sync_principal_memberships(session: AsyncSession, row: PrincipalRow) -> bool:
    """Make the memberships with the source ``oidc`` of one account match its groups.

    The function does not commit. The caller owns the transaction. Each started, ended
    or deleted membership gets an audit entry.

    Returns:
        True when the function changed at least one membership.
    """
    today = holders.local_today()
    yesterday = today - timedelta(days=1)
    groups = set() if row.merged_into is not None else {str(g) for g in (row.oidc_groups or [])}
    desired = await _desired_roles(session, groups)
    running = (
        await session.scalars(
            select(Membership).where(
                Membership.principal_id == row.id,
                Membership.source == "oidc",
                holders.valid_on(today),
            )
        )
    ).all()
    held = {m.role_id for m in running}
    changes: list[tuple[str, UUID, UUID]] = []
    for membership in running:
        if membership.role_id in desired:
            continue
        if membership.valid_from >= today:
            await session.delete(membership)
            changes.append(("deleted", membership.id, membership.role_id))
        else:
            membership.valid_until = yesterday
            changes.append(("ended", membership.id, membership.role_id))
    for role_id in sorted(desired - held, key=str):
        added = Membership(
            principal_id=row.id,
            role_id=role_id,
            valid_from=today,
            source="oidc",
            granted_by=SYNC_ACTOR,
        )
        session.add(added)
        await session.flush()
        changes.append(("started", added.id, role_id))
    if changes:
        await session.flush()
    audit = AuditService(session)
    for change, membership_id, role_id in changes:
        await audit.record(
            actor="oidc-sync",
            action=AuditAction.ROLE_CHANGE,
            target_type="team_membership",
            target_id=str(membership_id),
            data={"principalId": str(row.id), "roleId": str(role_id), "change": change},
        )
    return bool(changes)


async def sync_all_memberships(session: AsyncSession) -> int:
    """Run the sync for every account. The function does not commit.

    Returns:
        The number of accounts whose memberships changed.
    """
    principals = (await session.scalars(select(PrincipalRow))).all()
    return sum([await sync_principal_memberships(session, row) for row in principals])
