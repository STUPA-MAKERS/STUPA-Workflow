"""Principals for tests of the team model."""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from typing import Any
from uuid import UUID

from app.shared.permissions import ROOT_FORBIDDEN_PERMISSIONS, TEAM_PERMISSIONS

#: The team permissions that a role of the root team can hold. Held there, each one acts
#: in every team (spec 003538), like the old admin bypass did.
ROOT_TEAM_PERMISSIONS: frozenset[str] = frozenset(TEAM_PERMISSIONS) - ROOT_FORBIDDEN_PERMISSIONS


def patch_held(monkeypatch: Any, fake: Callable[..., Awaitable[Iterable[UUID]]]) -> None:
    """Feed ``policy.held_gremium_ids`` from a fake of the old sub-based team lookup.

    The fake takes ``(session, sub, permission)`` like ``gremium_ids_with_permission``.
    The scope cap of the token still applies.
    """
    from app.modules.auth import policy

    async def _held(session: Any, principal: Any, perm: str) -> set[UUID]:
        if not principal.scope_allows(perm):
            return set()
        return set(await fake(session, principal.sub, perm))

    monkeypatch.setattr(policy, "held_gremium_ids", _held)


def patch_holdings(
    monkeypatch: Any,
    *,
    root: UUID | None,
    roles: Iterable[Any] = (),
    by_team: dict[UUID, frozenset[str]] | None = None,
    member_sees: bool = True,
) -> None:
    """Feed the holder query that ``resolve_principal`` reads (spec 003522).

    ``roles`` are the held roles (each with ``key`` and ``team_id``), ``by_team`` the
    permissions per team. ``member_sees`` tells whether the role ``member`` of the root
    team holds ``team.view``.
    """
    from app.modules.teams import holders

    held = list(roles)
    perms = dict(by_team or {})

    async def _root(_s: Any) -> UUID | None:
        return root

    async def _held(_s: Any, _pid: Any, **_k: Any) -> list[Any]:
        return held

    async def _by_team(_s: Any, _pid: Any, **_k: Any) -> dict[UUID, frozenset[str]]:
        return perms

    async def _gives(_s: Any, _team: Any, _key: str, _perm: str) -> bool:
        return member_sees

    monkeypatch.setattr(holders, "root_team_id", _root)
    monkeypatch.setattr(holders, "held_roles", _held)
    monkeypatch.setattr(holders, "permissions_by_team", _by_team)
    monkeypatch.setattr(holders, "role_gives", _gives)
