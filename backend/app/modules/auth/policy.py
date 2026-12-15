"""The shared policy of the permissions of the scope ``team``.

This module is the one place for a check of a permission in a team. A permission of
the scope ``organisation`` goes through ``Principal.has``. The functions here apply
the OAuth scope cap (``Principal.scope_allows``) to every path:

* ``admin_bypass`` — a role of the root team holds ``perm``, so it acts in every team
  (spec 003538). The role ``admin`` holds a team permission only when it is given
  (spec 003539).
* ``held_gremium_ids`` / ``holds_gremium_permission`` — an own role of the team only.
* ``gremium_ids_with`` / ``has_gremium_permission`` — a role of the root team or an
  own role of the team. ``gremium_ids_with`` gives ``ALL_GREMIEN`` for the root team.
* ``can_view_gremium`` / ``gremium_view_scope`` — the visibility of a team.

The sub-based ``gremium_roles.gremium_ids_with_permission`` stays for the system
and roster paths that have no request principal (quorum count, delegation
eligibility, mail recipients).
"""

from __future__ import annotations

from collections.abc import Iterable
from typing import Final, final
from uuid import UUID

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.principal import Principal

TEAM_VIEW: Final = "team.view"


@final
class AllGremien:
    """Every gremium: the answer of ``gremium_ids_with`` for the admin bypass.

    ``gremium_id in ALL_GREMIEN`` is True for every id, so a caller that only tests
    membership treats the bypass and a set the same way.
    """

    __slots__ = ()

    def __contains__(self, gremium_id: object) -> bool:
        """Return True for every gremium id."""
        return True

    def __repr__(self) -> str:
        """Return the name of the sentinel."""
        return "ALL_GREMIEN"


ALL_GREMIEN: Final = AllGremien()

type GremiumScope = set[UUID] | AllGremien


def expand(scope: GremiumScope, every: Iterable[UUID]) -> set[UUID]:
    """Return ``scope`` as a set: the ids of ``every`` for ``ALL_GREMIEN``."""
    if isinstance(scope, AllGremien):
        return set(every)
    return scope


def admin_bypass(principal: Principal, perm: str) -> bool:
    """Tell if a role of the root team lets ``principal`` use ``perm`` in every team.

    The check applies the scope cap: a token without ``perm`` in its scope does not
    get it.
    """
    return perm in principal.permissions and principal.scope_allows(perm)


async def held_gremium_ids(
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


async def holds_gremium_permission(
    session: AsyncSession,
    principal: Principal,
    perm: str,
    gremium_id: UUID,
) -> bool:
    """Tell if an own role of the team grants ``perm`` in ``gremium_id``."""
    return gremium_id in await held_gremium_ids(session, principal, perm)


async def gremium_ids_with(
    session: AsyncSession,
    principal: Principal,
    perm: str,
) -> GremiumScope:
    """Return the teams where ``principal`` uses ``perm``.

    Returns:
        ``ALL_GREMIEN`` for a role of the root team, else ``held_gremium_ids``.
    """
    if admin_bypass(principal, perm):
        return ALL_GREMIEN
    return await held_gremium_ids(session, principal, perm)


async def has_gremium_permission(
    session: AsyncSession,
    principal: Principal,
    perm: str,
    gremium_id: UUID,
) -> bool:
    """Tell if ``principal`` uses ``perm`` in ``gremium_id``."""
    return gremium_id in await gremium_ids_with(session, principal, perm)


async def can_view_gremium(
    session: AsyncSession,
    principal: Principal,
    gremium_id: UUID,
) -> bool:
    """Tell if ``principal`` may see the team ``gremium_id``.

    A principal sees a team when it holds ``team.view`` there, by a role of the team
    or of the root team (spec 003543). A read route that refuses answers 404, not
    403, so the answer does not tell that the team exists.
    """
    visible = await gremium_view_scope(session, principal)
    return visible is None or gremium_id in visible


async def gremium_view_scope(
    session: AsyncSession,
    principal: Principal,
) -> set[UUID] | None:
    """Return the teams that ``principal`` may see: ``None`` for every team.

    The set form of ``can_view_gremium``, for a reader that checks many teams at once.
    """
    if admin_bypass(principal, TEAM_VIEW):
        return None
    return await held_gremium_ids(session, principal, TEAM_VIEW)
