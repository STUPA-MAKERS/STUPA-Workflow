"""The roles that an account holds in the teams, read by the subject of the account.

The holder query of the module ``teams`` answers (spec 003522). These helpers serve
the paths without a request principal: the quorum count, the delegation rules and the
mail recipients. A request path uses ``app.modules.auth.policy``.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams import holders
from app.shared.permissions import TEAM_PERMISSIONS, with_implied

#: The permissions of the scope ``team`` (spec 003537).
GREMIUM_PERMISSIONS: tuple[str, ...] = TEAM_PERMISSIONS


@dataclass(frozen=True, slots=True)
class HeldRole:
    """A role that an account holds in a team other than the root team."""

    id: UUID
    team_id: UUID
    key: str
    name_i18n: dict[str, str]
    permissions: list[str]


async def active_gremium_roles(session: AsyncSession, sub: str) -> list[tuple[UUID, HeldRole]]:
    """Return the (team, role) pairs that the account holds today (spec 003522).

    The roles of the root team stay out: they give no membership (spec 003575).
    """
    account = await holders.account_id_of_sub(session, sub)
    if account is None:
        return []
    root = await holders.root_team_id(session)
    roles = [r for r in await holders.held_roles(session, account) if r.team_id != root]
    perms = await holders.role_permissions(session, [r.id for r in roles])
    return [
        (
            r.team_id,
            HeldRole(
                r.id,
                r.team_id,
                r.key,
                dict(r.name_i18n or {}),
                sorted(with_implied(perms.get(r.id, frozenset()))),
            ),
        )
        for r in roles
    ]


async def gremium_ids_with_permission(session: AsyncSession, sub: str, perm: str) -> set[UUID]:
    """Return the teams where an own role of the account holds ``perm`` today.

    This is the roster read without a request principal. A request path uses
    ``app.modules.auth.policy``, which adds the OAuth scope cap and the roles of the
    root team.
    """
    return {
        gid for gid, role in await active_gremium_roles(session, sub) if perm in role.permissions
    }


async def gremium_member_ids(session: AsyncSession, sub: str) -> set[UUID]:
    """Return the teams of which the account is a member today (any role)."""
    return {gid for gid, _ in await active_gremium_roles(session, sub)}


async def gremium_reader_ids(session: AsyncSession, sub: str) -> set[UUID]:
    """Return the teams whose read scope the account holds as a member.

    A substitute holds a role of the team, so the substitutes are members too (spec
    003563).
    """
    return await gremium_member_ids(session, sub)
