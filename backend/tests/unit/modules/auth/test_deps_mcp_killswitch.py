"""Unit: the `org.integration.mcp.use` kill switch in the OAuth access-token path (`app.deps`).

Access tokens come only from the OAuth grant flow. That flow gates the consent step on
`org.integration.mcp.use`. If the permission goes away later, every token that is already issued
must stop working at once. The check runs against the UNSCOPED permission set, before the
scope narrows it. The suite uses fakes and needs no database.
"""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from app import deps
from app.modules.auth.oauth_service import AccessGrant
from app.modules.auth.principal import Principal
from tests._support.principals import ROOT_TEAM_PERMISSIONS

NOW = datetime(2026, 6, 16, 12, 0, tzinfo=UTC)


class _DB:
    """Minimal `AsyncSession` stub that returns an active principal row."""

    async def execute(self, _stmt: object) -> Any:
        return SimpleNamespace(scalar_one_or_none=lambda: SimpleNamespace(active=True))


def _patch(monkeypatch: pytest.MonkeyPatch, principal: Principal) -> None:
    async def _resolve(*_a: object, **_k: object) -> AccessGrant:
        return AccessGrant(principal_id=uuid4(), scope="read", grant_id=uuid4(), client_id="mcp")

    async def _rbac(*_a: object, **_k: object) -> Principal:
        return principal

    monkeypatch.setattr(deps.oauth_service, "resolve_access_grant", _resolve)
    monkeypatch.setattr(deps.rbac, "resolve_principal", _rbac)


async def test_killswitch_rejects_principal_without_mcp_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Reject the token of a principal that does not hold `org.integration.mcp.use`."""
    _patch(monkeypatch, Principal(sub="agent", permissions={"org.application.view"}))
    out = await deps._principal_from_access_token(
        _DB(),  # type: ignore[arg-type]
        "apat_x",
        NOW,
    )
    assert out is None


async def test_killswitch_allows_principal_with_mcp_use(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Allow the token of a principal that holds `org.integration.mcp.use` explicitly.

    The token stays valid and the scope caps it. The recheck runs against the unscoped
    set, and the scope is set afterwards.
    """
    _patch(
        monkeypatch,
        Principal(sub="agent", permissions={"org.integration.mcp.use", "org.application.view"}),
    )
    out = await deps._principal_from_access_token(
        _DB(),  # type: ignore[arg-type]
        "apat_x",
        NOW,
    )
    assert out is not None
    assert out.scope_permissions is not None


async def test_killswitch_admin_passes_via_bypass(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Allow an admin token, because the unscoped admin bypass holds `org.integration.mcp.use`."""
    _patch(
        monkeypatch, Principal(sub="root", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    )
    out = await deps._principal_from_access_token(
        _DB(),  # type: ignore[arg-type]
        "apat_x",
        NOW,
    )
    assert out is not None
