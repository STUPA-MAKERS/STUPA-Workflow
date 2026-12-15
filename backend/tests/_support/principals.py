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
