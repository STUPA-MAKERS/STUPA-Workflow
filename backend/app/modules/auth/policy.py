"""The shared policy of the permissions of the scope ``team``.

This module is the one place for a check of a permission in a team. A permission of
the scope ``organisation`` goes through ``Principal.has``. The functions here apply
the OAuth scope cap (``Principal.scope_allows``) to every path:

* ``admin_bypass`` — a role of the root team holds ``perm``, so it acts in every team
  (spec 003538). The role ``admin`` holds a team permission only when it is given
  (spec 003539).
* ``held_team_ids`` / ``holds_team_permission`` — an own role of the team only.
* ``team_scope_with`` / ``has_team_permission`` — a role of the root team or an
  own role of the team. ``team_scope_with`` gives ``ALL_TEAMS`` for the root team.
* ``can_view_team`` / ``team_view_scope`` — the visibility of a team.
* ``reads_team`` — the visibility of one team with the rule of an archived team.

The sub-based ``team_roles.team_ids_with_permission`` stays for the system
and roster paths that have no request principal (quorum count, delegation
eligibility, mail recipients).
"""

from __future__ import annotations

from collections.abc import Iterable
from datetime import datetime, timedelta
from typing import Final, final
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.principal import Principal
from app.modules.teams import holders
from app.settings import get_settings

TEAM_VIEW: Final = "team.view"
#: The organisation permission that reads and manages each team (spec 003526, 003574).
ADMIN_TEAMS: Final = "org.admin.team.manage"
ADMIN_ROLES: Final = "org.admin.role.manage"
ADMIN_OFFICES: Final = "org.admin.office.assign"
TEAM_ROLES: Final = "team.role.manage"


@final
class AllTeams:
    """Every team: the answer of ``team_scope_with`` for the admin bypass.

    ``team_id in ALL_TEAMS`` is True for every id, so a caller that only tests
    membership treats the bypass and a set the same way.
    """

    __slots__ = ()

    def __contains__(self, team_id: object) -> bool:
        """Return True for every team id."""
        return True

    def __repr__(self) -> str:
        """Return the name of the sentinel."""
        return "ALL_TEAMS"


ALL_TEAMS: Final = AllTeams()

type Teamscope = set[UUID] | AllTeams


def expand(scope: Teamscope, every: Iterable[UUID]) -> set[UUID]:
    """Return ``scope`` as a set: the ids of ``every`` for ``ALL_TEAMS``."""
    if isinstance(scope, AllTeams):
        return set(every)
    return scope


def admin_bypass(principal: Principal, perm: str) -> bool:
    """Tell if a role of the root team lets ``principal`` use ``perm`` in every team.

    The check applies the scope cap: a token without ``perm`` in its scope does not
    get it.
    """
    return perm in principal.permissions and principal.scope_allows(perm)


def reads_root_roles(principal: Principal) -> bool:
    """Tell if ``principal`` reads the permissions and holders of a root role (spec 003909)."""
    return principal.has(ADMIN_ROLES) or principal.has(ADMIN_OFFICES)


def reads_role_history(principal: Principal, team_id: UUID, *, root: bool) -> bool:
    """Tell if ``principal`` reads the ended memberships of the team (spec 003572).

    ``root`` tells that the team is the root team (spec 003909).
    """
    return reads_root_roles(principal) or (not root and principal.has_in(team_id, TEAM_ROLES))


async def held_team_ids(
    session: AsyncSession,
    principal: Principal,
    perm: str,
) -> set[UUID]:
    """Return the teams where an own role of the team grants ``perm``, scope-capped.

    A role of the root team does not count. A scoped OAuth token gets the empty set
    when its scope does not contain ``perm``.
    """
    del session
    return set(principal.team_ids_with(perm))


async def holds_team_permission(
    session: AsyncSession,
    principal: Principal,
    perm: str,
    team_id: UUID,
) -> bool:
    """Tell if an own role of the team grants ``perm`` in ``team_id``."""
    return team_id in await held_team_ids(session, principal, perm)


async def team_scope_with(
    session: AsyncSession,
    principal: Principal,
    perm: str,
) -> Teamscope:
    """Return the teams where ``principal`` uses ``perm``.

    Returns:
        ``ALL_TEAMS`` for a role of the root team, else ``held_team_ids``.
    """
    if admin_bypass(principal, perm):
        return ALL_TEAMS
    return await held_team_ids(session, principal, perm)


async def has_team_permission(
    session: AsyncSession,
    principal: Principal,
    perm: str,
    team_id: UUID,
) -> bool:
    """Tell if ``principal`` uses ``perm`` in ``team_id``."""
    return team_id in await team_scope_with(session, principal, perm)


async def can_view_team(
    session: AsyncSession,
    principal: Principal,
    team_id: UUID,
) -> bool:
    """Tell if ``principal`` may see the team ``team_id``.

    A principal sees a team when it holds ``team.view`` there, by a role of the team
    or of the root team, or holds ``org.admin.team.manage`` (spec 003574). A read route that
    refuses answers 404, not 403, so the answer does not tell that the team exists.
    """
    visible = await team_view_scope(session, principal)
    return visible is None or team_id in visible


async def team_view_scope(
    session: AsyncSession,
    principal: Principal,
) -> set[UUID] | None:
    """Return the teams that ``principal`` may see: ``None`` for every team.

    The set form of ``can_view_team``, for a reader that checks many teams at once.
    """
    if admin_bypass(principal, TEAM_VIEW) or principal.has(ADMIN_TEAMS):
        return None
    return await held_team_ids(session, principal, TEAM_VIEW)


async def reads_team(
    session: AsyncSession,
    principal: Principal,
    team_id: UUID,
    archived_at: datetime | None,
) -> bool:
    """Tell if ``principal`` reads the team, archived or not (specs 003574, 003568).

    A person reads a team with ``team.view`` in it, by a role of the team or of the
    root team, or with ``org.admin.team.manage``. An archived team (``archived_at`` is
    set) has no members any more, so it reads for ``org.admin.team.manage``, for
    ``team.view`` in a role of the root team, and for each person who held
    ``team.view`` in it on the day before the archive.
    """
    if principal.has(ADMIN_TEAMS):
        return True
    if archived_at is None:
        return principal.has_in(team_id, TEAM_VIEW)
    if admin_bypass(principal, TEAM_VIEW):
        return True
    if principal.account_id is None or not principal.scope_allows(TEAM_VIEW):
        return False
    day = archived_at.astimezone(ZoneInfo(get_settings().local_timezone)).date() - timedelta(days=1)
    held = await holders.permissions_by_team(session, principal.account_id, on=day)
    return TEAM_VIEW in held.get(team_id, frozenset())
