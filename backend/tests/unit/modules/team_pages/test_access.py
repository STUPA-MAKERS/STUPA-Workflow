"""Unit tests of the gate of the tab "Teams": member, ``team.view``, admin, else 404."""

from __future__ import annotations

import uuid

import pytest

from app.modules.auth.principal import Principal
from app.modules.team_pages import access
from app.modules.teams.members import TeamSummary
from app.shared.errors import NotFoundError
from tests._support.auth_fakes import fake_session
from tests._support.principals import ROOT_TEAM_PERMISSIONS

GID = uuid.uuid4()


def test_views_all_for_permission_and_admin() -> None:
    assert access.views_all(Principal(sub="a", permissions={"team.view"}))
    assert access.views_all(
        Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    )
    assert not access.views_all(Principal(sub="a"))


def test_views_all_respects_the_scope_cap() -> None:
    token = Principal(
        sub="a",
        roles=["admin"],
        scope_permissions=frozenset({"org.application.view"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert not access.views_all(token)


def _infos(monkeypatch: pytest.MonkeyPatch, found: bool = True) -> TeamSummary:
    """Let ``team_infos`` find the team ``GID`` (or no team)."""
    info = TeamSummary(id=GID, name="StuPa", cd_variant_id=None, parent_id=None, parent_name=None)

    async def _found(_session: object, *, ids: object = None) -> list[TeamSummary]:
        return [info] if found else []

    monkeypatch.setattr(access, "team_infos", _found)
    return info


async def test_require_team_for_admin_teams(monkeypatch: pytest.MonkeyPatch) -> None:
    """``org.admin.team.manage`` reads each team."""
    info = _infos(monkeypatch)
    admin = Principal(sub="a", permissions={"org.admin.team.manage"})
    assert await access.require_team(fake_session(), admin, GID) is info


async def test_require_team_for_a_member(monkeypatch: pytest.MonkeyPatch) -> None:
    """A role of the team with ``team.view`` shows the team (spec 003543)."""
    info = _infos(monkeypatch)
    member = Principal(sub="a", team_permissions={GID: frozenset({"team.view"})})
    assert await access.require_team(fake_session(), member, GID) is info


async def test_require_team_hides_a_member_team_from_a_capped_token(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Hide a member team from a capped token."""
    _infos(monkeypatch)
    token = Principal(
        sub="a",
        team_permissions={GID: frozenset({"team.view"})},
        scope_permissions=frozenset({"budget.write"}),
    )
    with pytest.raises(NotFoundError):
        await access.require_team(fake_session(), token, GID)


@pytest.mark.parametrize("exists", [True, False])
async def test_require_team_404(monkeypatch: pytest.MonkeyPatch, exists: bool) -> None:
    """Give the same 404 for an unknown team and a hidden team."""
    _infos(monkeypatch, found=exists)
    with pytest.raises(NotFoundError) as err:
        await access.require_team(fake_session(), Principal(sub="a"), GID)
    assert err.value.code == "team_not_found"
