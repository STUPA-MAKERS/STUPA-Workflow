"""The shared team policy: the admin bypass, the own role and the scope cap."""

from __future__ import annotations

from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.auth import oauth, policy
from app.modules.auth.policy import (
    ALL_TEAMS,
    expand,
    has_team_permission,
    holds_team_permission,
    team_scope_with,
)
from app.modules.auth.principal import Principal
from app.modules.teams import held_roles
from tests._support.flow_fakes import fake_session
from tests._support.principals import ROOT_TEAM_PERMISSIONS, patch_held

_REAL_HELD = policy.held_team_ids
GID = uuid4()
OTHER = uuid4()
DB = fake_session()


@pytest.fixture(autouse=True)
def roles(monkeypatch: pytest.MonkeyPatch) -> list[str]:
    """Every principal holds ``team.meeting.run`` in GID; the list records the reads."""
    reads: list[str] = []

    async def _ids(_s: Any, _sub: str, perm: str, _now: object = None) -> set[UUID]:
        reads.append(perm)
        return {GID} if perm == "team.meeting.run" else set()

    monkeypatch.setattr(held_roles, "team_ids_with_permission", _ids)

    patch_held(monkeypatch, _ids)
    return reads


def _token(*scopes: str, roles: list[str] | None = None) -> Principal:
    """A token; the role ``admin`` holds the team permissions in the root team."""
    roles = roles or []
    return Principal(
        sub="t",
        roles=roles,
        permissions=set(ROOT_TEAM_PERMISSIONS) if "admin" in roles else set(),
        scope_permissions=oauth.scope_permissions(list(scopes)),
    )


def test_all_teams_holds_every_id() -> None:
    assert GID in ALL_TEAMS
    assert None in ALL_TEAMS
    assert repr(ALL_TEAMS) == "ALL_TEAMS"


def test_expand_turns_the_bypass_into_the_given_ids() -> None:
    assert expand(ALL_TEAMS, [GID, OTHER]) == {GID, OTHER}
    assert expand({GID}, [GID, OTHER]) == {GID}


async def test_held_team_ids_reads_the_own_role(roles: list[str]) -> None:
    assert await policy.held_team_ids(DB, Principal(sub="m"), "team.meeting.run") == {GID}
    assert roles == ["team.meeting.run"]


async def test_held_team_ids_caps_by_scope_without_a_read(roles: list[str]) -> None:
    assert await policy.held_team_ids(DB, _token("read"), "team.meeting.run") == set()
    assert roles == []


async def test_held_team_ids_skips_the_admin_bypass() -> None:
    admin = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    assert await policy.held_team_ids(DB, admin, "team.vote.run") == set()
    assert not await holds_team_permission(DB, admin, "team.vote.run", GID)


async def test_team_ids_with_gives_all_teams_to_the_admin(roles: list[str]) -> None:
    admin = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    assert await team_scope_with(DB, admin, "team.vote.run") is ALL_TEAMS
    assert roles == []


async def test_team_ids_with_caps_the_admin_token() -> None:
    token = _token("read", roles=["admin"])
    assert await team_scope_with(DB, token, "team.meeting.run") == set()
    meetings = _token("meetings:write", roles=["admin"])
    assert await team_scope_with(DB, meetings, "team.meeting.run") is ALL_TEAMS


async def test_has_team_permission_per_team() -> None:
    member = Principal(sub="m")
    assert await has_team_permission(DB, member, "team.meeting.run", GID)
    assert not await has_team_permission(DB, member, "team.meeting.run", OTHER)
    assert await holds_team_permission(DB, member, "team.meeting.run", GID)
    admin = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    assert await has_team_permission(DB, admin, "team.vote.run", OTHER)


def test_admin_bypass_needs_the_role_and_the_scope() -> None:
    assert policy.admin_bypass(
        Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS)), "team.vote.run"
    )
    assert not policy.admin_bypass(_token("read", roles=["admin"]), "team.vote.run")
    assert not policy.admin_bypass(Principal(sub="m"), "team.vote.run")


async def test_team_view_scope_per_principal(monkeypatch: pytest.MonkeyPatch) -> None:
    """``team.view`` of a root role sees every team, of a team role that team (003543)."""
    monkeypatch.setattr(policy, "held_team_ids", _REAL_HELD)
    view_all = Principal(sub="v", permissions={"team.view"})
    member = Principal(sub="m", team_permissions={GID: frozenset({"team.view"})})
    assert await policy.team_view_scope(DB, view_all) is None
    assert await policy.team_view_scope(DB, member) == {GID}
    assert await policy.team_view_scope(DB, _token("budget:write")) == set()
    assert await policy.can_view_team(DB, view_all, OTHER)
    assert await policy.can_view_team(DB, member, GID)
    assert not await policy.can_view_team(DB, member, OTHER)
