"""Board rules: the rights from the team permissions, the read scope and the members.

Specs 003067, 003585, 003587.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest

from app.modules.auth.principal import Principal
from app.modules.todos import access as access_mod
from app.modules.todos.access import BoardAccess, ReadScope
from app.shared.errors import ConflictError
from tests.unit.modules.todos.fakes import ME, OTHER, ScriptedSession, board

G1 = uuid.UUID(int=11)
G2 = uuid.UUID(int=12)
OFF = uuid.UUID(int=13)
GONE = uuid.UUID(int=14)

_PERSONAL_MINE = {"kind": "personal", "team_id": None, "owner_id": ME}
_PERSONAL_OTHER = {"kind": "personal", "team_id": None, "owner_id": OTHER}


def _p(*, team: dict[uuid.UUID, set[str]] | None = None, **kw: Any) -> Principal:
    """A principal with root permissions (``permissions``) and team permissions."""
    teams = {tid: frozenset(perms) for tid, perms in (team or {}).items()}
    return Principal(sub=kw.pop("sub", "me-sub"), team_permissions=teams, **kw)


def _access(*, scalar: list[Any] | None = None) -> BoardAccess:
    """An access whose teams G1 and G2 have ``board`` on and OFF has it off."""
    access = BoardAccess(ScriptedSession(scalar=scalar or [ME]))  # type: ignore[arg-type]
    access._teams.update(  # pyright: ignore[reportPrivateUsage]
        {
            G1: access_mod._TeamState(board_on=True, archived=False),  # pyright: ignore[reportPrivateUsage]
            G2: access_mod._TeamState(board_on=True, archived=True),  # pyright: ignore[reportPrivateUsage]
            OFF: access_mod._TeamState(board_on=False, archived=False),  # pyright: ignore[reportPrivateUsage]
        }
    )
    return access


def test_read_scope_condition() -> None:
    assert str(ReadScope().condition()) == "false"
    full = str(ReadScope(all_teams=True, owner_id=ME).condition())
    assert "todo_board.kind" in full and "owner_id" in full
    assert "team.archived_at IS NULL" in full and "features" in full
    some = str(ReadScope(team_ids={G1}).condition())
    assert "todo_board.team_id IN" in some and "owner_id" not in some


async def test_me_is_cached_per_sub() -> None:
    session = ScriptedSession(scalar=[ME])
    access = BoardAccess(session)  # type: ignore[arg-type]
    assert await access.me(_p()) == ME
    assert await access.me(_p()) == ME
    assert len(session.statements) == 1


async def test_the_team_state_is_read_once() -> None:
    session = ScriptedSession(execute=[[(True, datetime(2026, 1, 1, tzinfo=UTC))], []])
    access = BoardAccess(session)  # type: ignore[arg-type]
    assert await access.team_archived(board(team_id=G1))
    assert await access.team_archived(board(team_id=G1))
    assert not await access.team_archived(board(team_id=GONE))
    assert not await access.team_archived(board(**_PERSONAL_MINE))
    assert len(session.statements) == 2
    with pytest.raises(ConflictError) as err:
        await access.require_active(board(team_id=G1))
    assert err.value.code == "team_archived"
    await access.require_active(board(**_PERSONAL_MINE))


@pytest.mark.parametrize(
    ("perms", "reads", "writes", "configures"),
    [
        (set(), False, False, False),
        ({"todo.read"}, True, False, False),
        ({"todo.read", "todo.write"}, True, True, False),
        ({"todo.read", "todo.write", "todo.configure"}, True, True, True),
        ({"todo.write", "todo.configure"}, False, False, False),
    ],
)
async def test_the_team_permissions_give_the_rights(
    perms: set[str], reads: bool, writes: bool, configures: bool
) -> None:
    """``todo.read`` reads, ``todo.write`` writes, ``todo.configure`` configures (003587)."""
    access = _access()
    user = _p(team={G1: perms})
    assert await access.can_read(board(team_id=G1), user) is reads
    assert await access.can_write(board(team_id=G1), user) is writes
    assert await access.can_configure(board(team_id=G1), user) is configures
    assert await access.can_comment(board(team_id=G1), user) is reads
    assert not await access.can_read(board(team_id=G2), user)


async def test_a_root_role_acts_in_each_team() -> None:
    """A permission of a role of the root team acts in each team (spec 003538)."""
    access = _access()
    root = _p(permissions={"todo.read", "todo.write"})
    assert await access.can_write(board(team_id=G1), root)
    assert await access.can_read(board(team_id=G2), root)
    assert not await access.can_configure(board(team_id=G1), root)
    assert await access.scope(root) == ReadScope(all_teams=True, owner_id=ME)


async def test_a_team_without_the_feature_board_gives_no_right() -> None:
    """The board of a team with ``board`` off answers 404 to each person (spec 003534)."""
    access = _access()
    user = _p(permissions={"todo.read", "todo.write", "todo.configure"})
    assert not await access.can_read(board(team_id=OFF), user)
    assert not await access.can_read(board(team_id=None), user)


async def test_personal_boards_are_for_the_owner_only() -> None:
    access = _access()
    user = _p(permissions={"todo.read", "todo.write", "todo.configure"})
    assert await access.can_configure(board(**_PERSONAL_MINE), user)
    assert await access.can_write(board(**_PERSONAL_MINE), user)
    assert not await access.can_read(board(**_PERSONAL_OTHER), user)
    reader = _p(scope_permissions=frozenset({"todo.read"}))
    assert not await access.can_read(board(**_PERSONAL_MINE), reader)


@pytest.mark.parametrize(
    ("scope", "reads", "writes"),
    [
        (frozenset({"todo.read"}), True, False),
        (frozenset({"todo.read", "todo.write"}), True, True),
        (frozenset({"vote.manage"}), False, False),
    ],
)
async def test_the_scope_caps_the_permissions(
    scope: frozenset[str], reads: bool, writes: bool
) -> None:
    access = _access()
    token = _p(team={G1: {"todo.read", "todo.write"}}, scope_permissions=scope)
    assert await access.can_read(board(team_id=G1), token) is reads
    assert await access.can_write(board(team_id=G1), token) is writes


async def test_the_scope_of_a_team_member() -> None:
    access = _access()
    member = _p(team={G1: {"todo.read"}, G2: {"todo.write"}})
    assert await access.scope(member) == ReadScope(team_ids=frozenset({G1}), owner_id=ME)
    assert await access.scope(member) is await access.scope(member)
    token = _p(team={G1: {"todo.read"}}, scope_permissions=frozenset({"todo.read"}))
    assert await access.scope(token) == ReadScope(team_ids=frozenset({G1}))


async def test_an_assignee_with_a_read_right_edits_the_own_card() -> None:
    card = uuid.uuid4()
    access = _access(scalar=[ME, card, None])
    reader = _p(team={G1: {"todo.read"}})
    assert await access.can_edit_card(board(team_id=G1), card, reader)
    assert not await access.can_edit_card(board(team_id=G1), uuid.uuid4(), reader)
    assignees = {card: frozenset({ME}), uuid.uuid4(): frozenset({OTHER})}
    assert await access.editable_cards(board(team_id=G1), assignees, reader) == {card}
    assert await access.editable_cards(board(team_id=G2), assignees, reader) == frozenset()
    writer = _p(team={G1: {"todo.read", "todo.write"}})
    assert await access.editable_cards(board(team_id=G1), assignees, writer) == set(assignees)
    assert await access.can_edit_card(board(team_id=G1), card, writer)
    assert not await access.can_edit_card(board(team_id=G2), card, _p())


async def test_members_are_the_owner_or_the_readers_of_the_team() -> None:
    session = ScriptedSession(
        execute=[[(ME, "Ada", None)], [(OTHER, None, "o@x.de"), (ME, "Ada", None)]]
    )
    access = BoardAccess(session)  # type: ignore[arg-type]
    personal = await access.members(board(**_PERSONAL_MINE))
    assert [(m.principal_id, m.display_name) for m in personal] == [(ME, "Ada")]
    assert await access.member_ids(board(team_id=G1)) == {ME, OTHER}
    assert "team_membership" in str(session.statements[-1])
    assert await access.member_ids(board(team_id=None)) == set()


async def test_agenda_gremien_need_the_feature_meetings(monkeypatch: pytest.MonkeyPatch) -> None:
    """Only the Gremium of a team with ``meetings`` on takes a card (spec 003585)."""
    gremium = uuid.UUID(int=31)

    async def _gremien(_session: Any, teams: Any) -> dict[uuid.UUID, uuid.UUID]:
        return dict.fromkeys((t for t in teams if t == G1), gremium)

    async def _on(_session: Any, team: uuid.UUID, _feature: str) -> bool:
        return team in {G1, G2}

    monkeypatch.setattr(access_mod, "gremien_of_teams", _gremien)
    monkeypatch.setattr(access_mod.features, "is_on", _on)
    access = BoardAccess(ScriptedSession())  # type: ignore[arg-type]
    assert await access.agenda_gremien(board(team_id=G1)) == {gremium}
    assert await access.agenda_gremien(board(team_id=G2)) == set()
    assert await access.agenda_gremien(board(team_id=OFF)) == set()
    assert await access.agenda_gremien(board(**_PERSONAL_MINE)) == set()
    assert await access.gremium_of(board(team_id=G1)) == gremium
    assert await access.gremium_of(board(**_PERSONAL_MINE)) is None


def test_the_token_gate_lets_every_read_key_through() -> None:
    assert access_mod.token_reads(_p())
    for key in ("todo.write", "todo.read"):
        assert access_mod.token_reads(_p(scope_permissions=frozenset({key})))
    assert not access_mod.token_reads(_p(scope_permissions=frozenset({"todo.configure"})))
    assert access_mod.reads_all(_p(permissions={"todo.read"}))
    assert not access_mod.reads_all(_p(permissions={"todo.write"}))
