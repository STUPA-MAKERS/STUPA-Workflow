"""RBAC resolution: a principal row becomes a Principal through the holder query."""

from __future__ import annotations

from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.auth import rbac
from app.modules.auth.models import Principal as PrincipalRow
from tests._support.auth_fakes import fake_session
from tests._support.principals import patch_holdings

NOW = datetime(2026, 6, 5, 12, 0, tzinfo=UTC)
ROOT = uuid4()
TEAM = uuid4()


def _row(sub: str, groups: list[str] | None = None) -> PrincipalRow:
    row = PrincipalRow(sub=sub, email="e@x.de", display_name="N", oidc_groups=groups)
    row.id = uuid4()
    return row


async def test_resolve_principal_no_roles(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve a principal without memberships to no roles and no rights."""
    patch_holdings(monkeypatch, root=ROOT)
    p = await rbac.resolve_principal(fake_session(), _row("u1"), NOW)
    assert p.sub == "u1"
    assert p.email == "e@x.de"
    assert p.permissions == set()
    assert p.roles == []
    assert p.groups == set()
    assert dict(p.team_permissions) == {}


async def test_resolve_principal_full_path(monkeypatch: pytest.MonkeyPatch) -> None:
    """Split the root rights from the team rights (specs 003538, 003540).

    The keys of the root roles are the roles. The role ``member`` of the root team
    lets the account see the root team. A team role with ``team.vote.cast`` adds the
    namespaced vote group, and the OIDC groups stay as they are.
    """
    patch_holdings(
        monkeypatch,
        root=ROOT,
        roles=[
            SimpleNamespace(key="member", team_id=ROOT),
            SimpleNamespace(key="manager", team_id=ROOT),
            SimpleNamespace(key="vorstand", team_id=TEAM),
        ],
        by_team={
            ROOT: frozenset({"org.application.view", "team.view"}),
            TEAM: frozenset({"team.vote.cast", "team.view"}),
        },
    )
    p = await rbac.resolve_principal(fake_session(), _row("u2", ["grpA"]), NOW)
    assert p.permissions == {"org.application.view", "team.view"}
    assert p.roles == ["manager", "member"]
    assert p.groups == {"grpA", rbac.vote_group_key(TEAM)}
    assert dict(p.team_permissions) == {
        TEAM: frozenset({"team.vote.cast", "team.view"}),
        ROOT: frozenset({"team.view"}),
    }


async def test_reserved_vote_claim_is_dropped(monkeypatch: pytest.MonkeyPatch) -> None:
    """An OIDC claim in the ``vote:`` namespace never reaches the groups."""
    patch_holdings(monkeypatch, root=None)
    row = _row("u4", [rbac.vote_group_key(TEAM), "grpB"])
    p = await rbac.resolve_principal(fake_session(), row, NOW)
    assert p.groups == {"grpB"}
