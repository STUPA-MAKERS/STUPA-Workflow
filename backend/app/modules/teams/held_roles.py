"""The roles that an account holds in the teams, read by the subject of the account.

The holder query of the module ``teams`` answers (spec 003706). These helpers serve
the paths without a request principal: the quorum count, the delegation rules and the
mail recipients. A request path uses ``app.modules.auth.policy``.
"""

from __future__ import annotations

from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams import holders
from app.shared.permissions import with_implied


@dataclass(frozen=True, slots=True)
class HeldRole:
    """A role that an account holds in a team other than the root team."""

    id: UUID
    team_id: UUID
    key: str
    name_i18n: dict[str, str]
    permissions: list[str]


async def active_team_roles(session: AsyncSession, sub: str) -> list[tuple[UUID, HeldRole]]:
    """Return the (team, role) pairs that the account holds today (spec 003706).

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


async def team_ids_with_permission(session: AsyncSession, sub: str, perm: str) -> set[UUID]:
    """Return the teams where an own role of the account holds ``perm`` today.

    This is the roster read without a request principal. A request path uses
    ``app.modules.auth.policy``, which adds the OAuth scope cap and the roles of the
    root team.
    """
    return {gid for gid, role in await active_team_roles(session, sub) if perm in role.permissions}


async def team_member_ids(session: AsyncSession, sub: str) -> set[UUID]:
    """Return the teams of which the account is a member today (any role).

    The root team stays out, unlike ``teams.members.member_team_ids``.
    """
    return {gid for gid, _ in await active_team_roles(session, sub)}


async def team_view_ids(session: AsyncSession, sub: str) -> set[UUID]:
    """Return the teams where an own role of the team gives the account ``team.view``.

    A right that a rule gives to a member and that names no permission needs it: the read
    of the Anträge and of the Kostenstellen of the team (spec 003708). A role with one
    small right, for example only ``team.board.view``, gives none of them.
    """
    return await team_ids_with_permission(session, sub, holders.TEAM_VIEW)
