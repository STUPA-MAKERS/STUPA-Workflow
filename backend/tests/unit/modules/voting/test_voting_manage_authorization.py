"""Unit tests for the VotingService write and lifecycle authorization.

The suite runs without a database. It covers every branch of `_vote_team_id`,
`assert_can_manage_group`, `assert_can_manage` and `assert_can_manage_vote`, because
this module is critical and needs 100 % branch coverage. The cases are the admin role,
a stale global `team.vote.run` that grants nothing, and a per-Team role with
`team.vote.run` or `team.meeting.run` that allows or denies. They
also cover a Team that does not resolve and the meeting-bound resolution through
`meeting_id`.
"""

from __future__ import annotations

from types import SimpleNamespace
from uuid import uuid4

import pytest

from app.modules.auth.principal import Principal
from app.modules.teams import held_roles as team_roles_mod
from app.modules.voting.service import VotingService, manages_votes_in_team
from app.shared.errors import ForbiddenError
from tests._support.flow_fakes import fake_session, result
from tests._support.principals import ROOT_TEAM_PERMISSIONS, patch_held


def _patch_permitted(monkeypatch: pytest.MonkeyPatch, permitted: set[object]) -> None:
    async def _fake(_session: object, _sub: str, _perm: str, _now: object = None) -> set[object]:
        return permitted

    monkeypatch.setattr(team_roles_mod, "team_ids_with_permission", _fake)

    patch_held(monkeypatch, _fake)  # type: ignore[arg-type]


async def test_manage_admin_ok() -> None:
    """The `admin` role may manage every vote (first branch)."""
    principal = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    await VotingService(fake_session()).assert_can_manage_group("stupa", None, principal)


async def test_manage_root_vote_manage_acts_in_every_team() -> None:
    """`team.vote.run` of a root role acts in every team (spec 003538)."""
    principal = Principal(sub="m", permissions={"team.vote.run"})
    await VotingService(fake_session()).assert_can_manage_group("stupa", None, principal)


async def test_manage_admin_read_token_denied() -> None:
    """The admin bypass is scope-capped: an admin `read` token cannot manage."""
    principal = Principal(
        sub="a",
        roles=["admin"],
        scope_permissions=frozenset({"org.application.view"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    with pytest.raises(ForbiddenError):
        await VotingService(fake_session()).assert_can_manage_group("stupa", None, principal)


async def test_manage_team_session_manage_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    """The team permission `team.meeting.run` alone manages a standalone vote.

    The lead of another team gets 403.
    """
    gid = uuid4()

    async def _fake(_session: object, _sub: str, perm: str, _now: object = None) -> set[object]:
        return {gid} if perm == "team.meeting.run" else set()

    monkeypatch.setattr(team_roles_mod, "team_ids_with_permission", _fake)

    patch_held(monkeypatch, _fake)  # type: ignore[arg-type]
    principal = Principal(sub="lead")
    service = VotingService(fake_session())
    await service.assert_can_manage_group(str(gid), None, principal)
    with pytest.raises(ForbiddenError):
        await service.assert_can_manage_group(str(uuid4()), None, principal)


async def test_manage_team_role_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    """A per-Team role with `team.vote.run` for the Team of the vote allows it.

    The service resolves the Team from `eligible_group`, a UUID as text, without a
    `meeting_id`.
    """
    gid = uuid4()
    _patch_permitted(monkeypatch, {gid})
    principal = Principal(sub="g")
    await VotingService(fake_session()).assert_can_manage_group(str(gid), None, principal)


async def test_manage_team_role_capped_by_scope(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A token without `team.vote.run` in its scope gets nothing from the role."""
    gid = uuid4()
    _patch_permitted(monkeypatch, {gid})
    principal = Principal(sub="g", scope_permissions=frozenset({"org.application.view"}))
    with pytest.raises(ForbiddenError):
        await VotingService(fake_session()).assert_can_manage_group(str(gid), None, principal)


async def test_manage_team_role_denied(monkeypatch: pytest.MonkeyPatch) -> None:
    """The Team resolves, but the principal holds no `team.vote.run` there, so 403."""
    gid = uuid4()
    _patch_permitted(monkeypatch, set())
    principal = Principal(sub="g")
    with pytest.raises(ForbiddenError):
        await VotingService(fake_session()).assert_can_manage_group(str(gid), None, principal)


async def test_manage_unresolvable_group_denied() -> None:
    """A free group key without a UUID and without a meeting resolves no Team: 403."""
    principal = Principal(sub="x")
    with pytest.raises(ForbiddenError):
        await VotingService(fake_session()).assert_can_manage_group("freikey", None, principal)


async def test_manage_resolves_team_via_meeting(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A meeting-bound vote inherits the Team of the meeting (`meeting_id` branch).

    The scalar is ``Meeting.team_id``.
    """
    gid = uuid4()
    _patch_permitted(monkeypatch, {gid})
    db = fake_session()
    db.scalar_results = [gid]
    principal = Principal(sub="g")
    await VotingService(db).assert_can_manage_group("ignored", uuid4(), principal)


async def test_manage_meeting_without_team_falls_back_to_group(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A `meeting_id` without a resolvable Team falls back to the `eligible_group`.

    The meeting lookup returns nothing.
    """
    gid = uuid4()
    _patch_permitted(monkeypatch, {gid})
    db = fake_session()
    db.scalar_results = [None]
    principal = Principal(sub="g")
    await VotingService(db).assert_can_manage_group(str(gid), uuid4(), principal)


async def test_assert_can_manage_loaded_vote_delegates() -> None:
    """`assert_can_manage` delegates to the group variant (admin short circuit)."""
    vote = SimpleNamespace(eligible_group="stupa", meeting_id=None)
    principal = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    await VotingService(fake_session()).assert_can_manage(
        vote,  # pyright: ignore[reportArgumentType]
        principal,
    )


async def test_assert_can_manage_vote_loads_then_checks() -> None:
    """`assert_can_manage_vote` loads the vote, raises 404 if it is gone, then checks."""
    vote = SimpleNamespace(id=uuid4(), eligible_group="stupa", meeting_id=None)
    principal = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    await VotingService(fake_session(result(vote))).assert_can_manage_vote(vote.id, principal)


async def test_manage_admin_standalone_team_vote_ok(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The team rule admits the admin role without a team role (admin bypass)."""
    _patch_permitted(monkeypatch, set())
    principal = Principal(sub="a", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    await VotingService(fake_session()).assert_can_manage_group(str(uuid4()), None, principal)


async def test_team_rule_admin_token_scope_capped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """`manages_votes_in_team` caps the admin bypass and the roles by the scope."""
    gid = uuid4()
    _patch_permitted(monkeypatch, set())
    votes_token = Principal(
        sub="a",
        roles=["admin"],
        scope_permissions=frozenset({"team.vote.run"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    read_token = Principal(
        sub="a",
        roles=["admin"],
        scope_permissions=frozenset({"org.application.view"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert await manages_votes_in_team(fake_session(), gid, votes_token) is True
    assert await manages_votes_in_team(fake_session(), gid, read_token) is False
