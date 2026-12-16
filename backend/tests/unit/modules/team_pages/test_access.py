"""Unit tests of the gate of the tab "Teams": member, ``team.view``, admin, else 404."""

from __future__ import annotations

import uuid
from types import SimpleNamespace

import pytest

from app.modules.auth.principal import Principal
from app.modules.teams import access
from app.shared.errors import NotFoundError
from tests._support.auth_fakes import fake_session, result
from tests._support.principals import ROOT_TEAM_PERMISSIONS

GID = uuid.uuid4()
ROLE = SimpleNamespace(permissions=[])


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
        scope_permissions=frozenset({"application.read"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert not access.views_all(token)


async def test_require_team_for_view_all_reads_no_membership() -> None:
    """Open the team by view_all alone, without a membership read."""
    row = SimpleNamespace(id=GID)
    db = fake_session(result(row))
    assert (
        await access.require_team(
            db, Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS)), GID
        )
        is row
    )


async def test_require_team_for_a_member() -> None:
    """A role of the team with ``team.view`` shows the team (spec 003543)."""
    row = SimpleNamespace(id=GID)
    db = fake_session(result(row))
    member = Principal(sub="a", team_permissions={GID: frozenset({"team.view"})})
    assert await access.require_team(db, member, GID) is row


async def test_require_team_hides_a_member_team_from_a_capped_token() -> None:
    """Hide a member team from a capped token; no membership query runs."""
    token = Principal(sub="a", scope_permissions=frozenset({"budget.write"}))
    db = fake_session(gets=[SimpleNamespace(id=GID)])
    with pytest.raises(NotFoundError):
        await access.require_team(db, token, GID)


@pytest.mark.parametrize("exists", [True, False])
async def test_require_team_404(exists: bool) -> None:
    """Give the same 404 for an unknown team and a hidden team."""
    gets = [SimpleNamespace(id=GID)] if exists else [None]
    db = fake_session(result((uuid.uuid4(), ROLE)), gets=gets)
    with pytest.raises(NotFoundError) as err:
        await access.require_team(db, Principal(sub="a"), GID)
    assert err.value.code == "team_not_found"
