"""The OIDC sync: start and end the memberships with the source ``oidc`` (spec 003555).

The sync compares the cached OIDC groups of an account with the OIDC mappings (spec
003704). It starts a membership with the start date today for each role that a group
maps to and that the account does not hold today through such a membership. It ends
each membership with the source ``oidc`` that is valid today when no group maps to its
role: the end date is yesterday, and a membership that started today goes. It never
changes a membership with the source ``manual`` or ``bootstrap``. It starts no membership
of a role for a person who has a membership of it with the mark ``sync_stopped`` (spec
003563).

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
from app.modules.teams.models import Membership, OidcMapping, Role

#: The writer of the memberships of the sync (spec 003518).
SYNC_ACTOR = "system"


async def _desired_roles(session: AsyncSession, groups: set[str]) -> set[UUID]:
    """Return the roles that the groups map to.

    A mapping counts when the person has one of its required groups, or it requires none,
    and the person has none of its excluded groups (spec 003710).
    """
    if not groups:
        return set()
    rows = await session.scalars(select(OidcMapping).where(OidcMapping.oidc_group.in_(groups)))
    return {
        m.role_id
        for m in rows.all()
        if (not m.required_groups or groups & set(m.required_groups))
        and not groups & set(m.excluded_groups)
    }


async def sync_principal_memberships(session: AsyncSession, row: PrincipalRow) -> bool:
    """Make the memberships with the source ``oidc`` of one account match its groups.

    The function does not commit. The caller owns the transaction. Each started, ended
    or deleted membership gets an audit entry. The function locks the rows of the mapped
    roles before it reads the memberships, so two parallel syncs of one account start
    one membership of a role, not two (spec 003550).

    Returns:
        True when the function changed at least one membership.
    """
    today = holders.local_today()
    yesterday = today - timedelta(days=1)
    groups = set() if row.merged_into is not None else {str(g) for g in (row.oidc_groups or [])}
    stopped = await session.scalars(
        select(Membership.role_id).where(
            Membership.principal_id == row.id, Membership.sync_stopped.is_(True)
        )
    )
    desired = await _desired_roles(session, groups) - set(stopped.all())
    await session.execute(
        select(Role.id).where(Role.id.in_(desired)).order_by(Role.id).with_for_update()
    )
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
    gone = [m for m in running if m.role_id not in desired]
    deleted = [m for m in gone if m.valid_from >= today]
    ended = [m for m in gone if m.valid_from < today]
    for membership in deleted:
        await session.delete(membership)
    for membership in ended:
        membership.valid_until = yesterday
    added = [
        Membership(
            principal_id=row.id,
            role_id=role_id,
            valid_from=today,
            source="oidc",
            granted_by=SYNC_ACTOR,
        )
        for role_id in sorted(desired - held, key=str)
    ]
    session.add_all(added)
    await session.flush()
    changes = [
        *(("deleted", m.id, m.role_id) for m in deleted),
        *(("ended", m.id, m.role_id) for m in ended),
        *(("started", m.id, m.role_id) for m in added),
    ]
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
