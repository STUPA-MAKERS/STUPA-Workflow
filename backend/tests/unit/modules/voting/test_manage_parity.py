"""The `canManageVotes` flag and the vote lifecycle gate must agree.

The meeting payload advertises `canManageVotes`. The client renders the open, close and
delete buttons from it. `MeetingRules.can_manage_votes` computes it for the session
manager, the protokollant, and a gremium role with `vote.manage`. A lifecycle gate that
admits only `vote.manage` lets the protokollant create, open and delete a vote of the
meeting, but never close it, so the open vote strands until a `vote.manage` holder steps
in.

These tests pin the invariant: the capability the API advertises equals the capability
the gate admits.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.auth.principal import Principal
from app.modules.gremien import gremium_roles as gremium_roles_mod
from app.modules.meetings import rules as permissions_mod
from app.modules.meetings.rules import MeetingRules
from app.modules.voting.service import VotingService
from app.shared.errors import ForbiddenError
from tests._support.flow_fakes import fake_session, result
from tests._support.principals import ROOT_TEAM_PERMISSIONS, patch_held

GID = uuid4()
PID = uuid4()


def _meeting(**over: Any) -> Any:
    base: dict[str, Any] = {
        "id": uuid4(),
        "gremium_id": GID,
        "protokollant_id": PID,
        "status": "live",
    }
    base.update(over)
    return SimpleNamespace(**base)


def _patch_gremium_perms(monkeypatch: pytest.MonkeyPatch, mapping: dict[str, set[UUID]]) -> None:
    """Give both call sites the same per-permission gremium answer."""

    async def _fake(_session: object, _sub: str, perm: str, _now: object = None) -> set[UUID]:
        return mapping.get(perm, set())

    monkeypatch.setattr(permissions_mod, "gremium_ids_with_permission", _fake)

    patch_held(monkeypatch, _fake)
    monkeypatch.setattr(gremium_roles_mod, "gremium_ids_with_permission", _fake)


async def _advertised(meeting: Any, principal: Principal) -> bool:
    """Run the rule the meeting payload publishes as `canManageVotes`.

    The fake session serves ``_principal_id`` for the protokollant check.
    """
    db = fake_session(result(PID))
    return await MeetingRules(db).can_manage_votes(meeting, principal)


async def _admitted(meeting: Any, principal: Principal) -> bool:
    """Run the gate that guards close, cancel and open."""
    vote = SimpleNamespace(id=uuid4(), eligible_group=str(GID), meeting_id=meeting.id)
    db = fake_session(result(vote), result(PID))
    db.get_results = [meeting]
    try:
        await VotingService(db).assert_can_manage_vote(vote.id, principal)
    except ForbiddenError:
        return False
    return True


async def _parity(meeting: Any, principal: Principal) -> bool:
    advertised = await _advertised(meeting, principal)
    assert advertised == await _admitted(meeting, principal)
    return advertised


async def test_protokollant_may_close_the_vote_it_opened(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The person who runs the session finishes the vote they started."""
    _patch_gremium_perms(monkeypatch, {})
    assert await _parity(_meeting(), Principal(sub="protokoll")) is True


async def test_session_manager_may_close_the_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A gremium `session.manage` role manages the votes of its meetings."""
    _patch_gremium_perms(monkeypatch, {"session.manage": {GID}})
    meeting = _meeting(protokollant_id=uuid4())
    assert await _parity(meeting, Principal(sub="manager")) is True


async def test_admin_may_close_the_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The admin sees the flag through the bypass, so the gate must admit it too."""
    _patch_gremium_perms(monkeypatch, {})
    meeting = _meeting(protokollant_id=uuid4())
    assert (
        await _parity(
            meeting, Principal(sub="ops", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
        )
        is True
    )


async def test_former_global_meeting_manage_no_longer_manages(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The global `meeting.manage` key is gone; a stale grant opens nothing."""
    _patch_gremium_perms(monkeypatch, {})
    meeting = _meeting(protokollant_id=uuid4())
    principal = Principal(sub="ops", permissions={"meeting.manage"})
    assert await _parity(meeting, principal) is False


async def test_read_token_of_protokollant_may_not_close_the_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The scope cap also stops the protokollant path and the gremium roles."""
    _patch_gremium_perms(monkeypatch, {"vote.manage": {GID}, "session.manage": {GID}})
    principal = Principal(sub="protokoll", scope_permissions=frozenset({"application.read"}))
    assert await _parity(_meeting(), principal) is False


async def test_gremium_vote_manage_may_close_the_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    _patch_gremium_perms(monkeypatch, {"vote.manage": {GID}})
    meeting = _meeting(protokollant_id=uuid4())
    assert await _parity(meeting, Principal(sub="chair")) is True


async def test_plain_member_may_not_close_the_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Fail-closed stays fail-closed: an ordinary member gets no lifecycle right."""
    _patch_gremium_perms(monkeypatch, {})
    meeting = _meeting(protokollant_id=uuid4())
    assert await _parity(meeting, Principal(sub="member")) is False


async def test_vanished_meeting_falls_back_to_the_gremium_rule(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A vote whose meeting no longer exists keeps the gremium-scoped `vote.manage`.

    ``get`` finds no meeting.
    """
    _patch_gremium_perms(monkeypatch, {})
    vote = SimpleNamespace(id=uuid4(), eligible_group=str(GID), meeting_id=uuid4())
    db = fake_session(result(vote))
    with pytest.raises(ForbiddenError, match="manage"):
        await VotingService(db).assert_can_manage_vote(vote.id, Principal(sub="x"))


async def test_run_vote_needs_the_protokollant_for_a_meeting_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Open and close of a meeting vote follow the minutes; a loose vote does not."""
    from uuid import uuid4

    from app.modules.meetings.rules import MeetingRules
    from app.modules.voting.service import VotingService
    from app.shared.errors import ForbiddenError

    meeting_id = uuid4()
    checked: list[object] = []

    async def _manage(_self: object, _vote_id: object, _principal: object) -> None:
        return None

    async def _meeting(_self: object, _vote_id: object) -> object:
        return meeting_id

    async def _refuse(_self: object, mid: object, _principal: object) -> None:
        checked.append(mid)
        raise ForbiddenError("only the protokollant may open or close a vote")

    monkeypatch.setattr(VotingService, "assert_can_manage_vote", _manage)
    monkeypatch.setattr(VotingService, "meeting_id_of", _meeting)
    monkeypatch.setattr(MeetingRules, "assert_can_run_votes", _refuse)
    svc = VotingService(object())  # type: ignore[arg-type]
    with pytest.raises(ForbiddenError):
        await svc.assert_can_run_vote(uuid4(), object())  # type: ignore[arg-type]
    assert checked == [meeting_id]

    async def _loose(_self: object, _vote_id: object) -> None:
        return None

    monkeypatch.setattr(VotingService, "meeting_id_of", _loose)
    await svc.assert_can_run_vote(uuid4(), object())  # type: ignore[arg-type]


async def test_admin_votes_token_may_close_the_vote(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An admin token with `vote.manage` but no `session.manage` passes the gremium rule."""
    _patch_gremium_perms(monkeypatch, {})
    meeting = _meeting(protokollant_id=uuid4())
    principal = Principal(
        sub="ops",
        roles=["admin"],
        scope_permissions=frozenset({"vote.manage"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert await _parity(meeting, principal) is True
