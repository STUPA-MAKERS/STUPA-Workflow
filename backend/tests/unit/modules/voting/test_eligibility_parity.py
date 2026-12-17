"""The quorum roster and the cast gate must admit the same people.

`MeetingService.vote_eligible_count` builds the quorum denominator from the team
roster: every active member whose team role carries `team.vote.cast`. `VotingService.cast`
gates the ballot. If the two use different rules, a vote counts a member who cannot
cast, and a percent quorum can become unreachable. A 75 % quorum over four counted
members needs three ballots, so two structurally blocked members make it impossible.

These tests pin the invariant: the set the quorum counts equals the set the gate admits.
They also pin the two rules that keep the gate trustworthy. Only an active `team.vote.cast`
membership writes the namespaced `vote:<team_id>` key, and only a human session can
cast a ballot.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from types import SimpleNamespace
from typing import Any

import pytest

from app.modules.auth import rbac
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.livevote.service import MeetingService
from app.modules.voting.service import VotingService
from app.shared.config_schemas import VoteConfig
from app.shared.errors import ForbiddenError
from tests._support import auth_fakes
from tests._support.flow_fakes import fake_session, result
from tests._support.principals import patch_holdings

NOW = datetime(2026, 6, 6, 12, 0, tzinfo=UTC)
GID = uuid.UUID("00000000-0000-0000-0000-0000000060e1")
OPTIONS = ["yes", "no"]

#: The roster of the measured team: the sub, the permissions of the team role, and
#: the permissions of the global role. The global `team.vote.cast` is gone from the catalog.
#: A stale role row that still holds it must grant nothing, so some entries keep it.
#: `manager` and `protokoll` are ordinary roles of people who also sit in the team.
#: `guest` is a member without the voting role, `outsider` a non-member with the global right.
_ALL_TEAM_PERMS = ["team.meeting.run", "team.vote.run", "team.vote.cast", "team.protocol.edit"]
_ROSTER: tuple[tuple[str, list[str] | None, set[str]], ...] = (
    ("admin", _ALL_TEAM_PERMS, {"team.vote.cast"}),
    ("member", ["team.vote.cast"], {"team.vote.cast"}),
    ("manager", _ALL_TEAM_PERMS, set()),
    ("protokoll", ["team.vote.cast"], set()),
    ("guest", ["team.protocol.edit"], set()),
    ("outsider", None, {"team.vote.cast"}),
)


def _config(**over: Any) -> dict[str, Any]:
    base: dict[str, Any] = {"options": OPTIONS, "majorityRule": "simple"}
    base.update(over)
    return VoteConfig.model_validate(base).model_dump(by_alias=True)


def _vote(**over: Any) -> SimpleNamespace:
    base: dict[str, Any] = {
        "id": uuid.uuid4(),
        "application_id": uuid.uuid4(),
        "meeting_id": None,
        "eligible_group": str(GID),
        "config": _config(),
        "eligible_count": 4,
        "opens_at": None,
        "closes_at": None,
        "status": "open",
        "result": None,
    }
    base.update(over)
    return SimpleNamespace(**base)


ROOT = uuid.UUID("00000000-0000-0000-0000-0000000000a1")


async def _resolve(
    monkeypatch: pytest.MonkeyPatch,
    sub: str,
    team_perms: list[str] | None,
    global_perms: set[str],
) -> Principal:
    """Resolve a principal through the real RBAC resolver over a fake holder query.

    ``team_perms`` are the rights of the roles in the team GID, ``global_perms``
    the rights of the roles in the root team.
    """
    row = PrincipalRow(sub=sub, email=None, display_name=None, oidc_groups=None)
    row.id = uuid.uuid4()
    by_team: dict[uuid.UUID, frozenset[str]] = {}
    if global_perms:
        by_team[ROOT] = frozenset(global_perms)
    if team_perms is not None:
        by_team[GID] = frozenset(team_perms)
    patch_holdings(monkeypatch, root=ROOT, by_team=by_team)
    return await rbac.resolve_principal(auth_fakes.fake_session(), row, NOW)


async def _casts(principal: Principal) -> bool:
    """Run the real cast path and report whether the ballot is accepted."""
    vote = _vote()
    db = fake_session(result(vote), result(SimpleNamespace(inserted=True)))
    try:
        await VotingService(db).cast(vote.id, principal, "yes", now=NOW)
    except ForbiddenError:
        return False
    return True


async def test_team_role_without_global_permission_may_cast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The bug: a `Sachbearbeitung` or `Protokoll` member counts, so the member votes."""
    assert await _casts(await _resolve(monkeypatch, "manager", _ALL_TEAM_PERMS, set())) is True
    assert await _casts(await _resolve(monkeypatch, "protokoll", ["team.vote.cast"], set())) is True


async def test_team_role_with_global_permission_may_cast(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        await _casts(await _resolve(monkeypatch, "member", ["team.vote.cast"], {"team.vote.cast"}))
        is True
    )


async def test_neither_team_role_nor_global_permission_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    assert (
        await _casts(await _resolve(monkeypatch, "guest", ["team.protocol.edit"], set())) is False
    )


async def test_global_permission_without_membership_is_refused(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The global right alone never reaches the roster of a team vote."""
    assert await _casts(await _resolve(monkeypatch, "outsider", None, {"team.vote.cast"})) is False


async def test_quorum_roster_equals_cast_gate(monkeypatch: pytest.MonkeyPatch) -> None:
    """The invariant: the set the quorum counts equals the set the gate admits."""
    rows = [sub for sub, perms, _ in _ROSTER if perms is not None and "team.vote.cast" in perms]
    counted = await MeetingService(fake_session(result(*rows))).vote_eligible_count(GID)
    admitted = [
        sub for sub, gp, glob in _ROSTER if await _casts(await _resolve(monkeypatch, sub, gp, glob))
    ]
    assert admitted == ["admin", "member", "manager", "protokoll"]
    assert len(admitted) == counted == 4


async def test_forged_oidc_group_claim_never_reaches_the_roster(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A raw IdP group named `vote:<team_id>` must not grant the cast right.

    The gate trusts the namespaced key on its own, so the resolver must keep the
    reserved namespace for real memberships.

    The principal holds no role.
    """
    row = PrincipalRow(
        sub="forger",
        email=None,
        display_name=None,
        oidc_groups=[rbac.vote_group_key(GID)],
    )
    row.id = uuid.uuid4()
    patch_holdings(monkeypatch, root=ROOT)
    principal = await rbac.resolve_principal(auth_fakes.fake_session(), row, NOW)
    assert rbac.vote_group_key(GID) not in principal.groups
    assert await _casts(principal) is False


async def test_free_group_key_admits_nobody() -> None:
    """A non-UUID group key proves no membership, and no global right casts in it."""
    vote = _vote(eligible_group="stupa")
    holder = Principal(sub="a", roles=["admin"], permissions={"team.vote.cast"}, groups={"stupa"})
    db = fake_session(result(vote))
    with pytest.raises(ForbiddenError, match="Not eligible"):
        await VotingService(db).cast(vote.id, holder, "yes", now=NOW)


async def test_agent_token_cannot_cast_an_own_ballot() -> None:
    """Voting stays human: a scoped OAuth token never casts, whatever group it holds."""
    vote = _vote()
    agent = Principal(
        sub="agent",
        permissions={"team.vote.cast"},
        groups={rbac.vote_group_key(GID)},
        scope_permissions=frozenset({"team.vote.run"}),
    )
    db = fake_session(result(vote))
    with pytest.raises(ForbiddenError, match="human"):
        await VotingService(db).cast(vote.id, agent, "yes", now=NOW)


async def test_agent_token_cannot_cast_a_delegated_ballot() -> None:
    """The human rule also covers the represented ballot of a delegation."""
    vote = _vote(meeting_id=uuid.uuid4())
    agent = Principal(
        sub="agent",
        permissions=set(),
        groups=set(),
        scope_permissions=frozenset({"team.vote.run"}),
    )
    db = fake_session(result(vote), result((False, True, False, "delegator-1", uuid.uuid4())))
    with pytest.raises(ForbiddenError, match="human"):
        await VotingService(db).cast(vote.id, agent, "yes", now=NOW, as_delegation=True)
