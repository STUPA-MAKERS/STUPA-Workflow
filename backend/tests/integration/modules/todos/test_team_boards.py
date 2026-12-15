"""Integration: the board of a team (real Postgres).

Covers a board as the board of a team (spec 003067, 003585), the new board as a new team
(spec 003586), the rights from the to-do permissions of the team (spec 003587), the mail
of a new reader (spec 001071), the assignees and the comments of a reader (spec 003292,
003293, 003294), the agenda (spec 003585) and the shared picker (spec 003071).
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.principal import Principal
from app.modules.teams.holders import local_today
from tests._support import teams_db
from tests.integration.modules.todos.conftest import Api, add_gremium, add_person

pytestmark = pytest.mark.integration

READ = ("team.view", "todo.read")
WRITE = (*READ, "todo.write")
CONFIGURE = (*WRITE, "todo.configure")


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


def _problem(resp: Any, status: int, code: str) -> None:
    assert resp.status_code == status, resp.text
    assert resp.json()["code"] == code


def _creator(principal: Principal, *perms: str) -> Principal:
    return Principal(
        sub=principal.sub,
        email=principal.email,
        display_name=principal.display_name,
        permissions=set(perms or ("team.create",)),
    )


async def _board_team(maker: async_sessionmaker[AsyncSession], name: str) -> tuple[Any, Any]:
    """Write a team with only ``board`` on and its board; return the team and board ids."""
    from app.modules.teams.models import Team
    from app.modules.todos.boards import ensure_team_board

    async with maker() as session:
        team = Team(name=name, slug=f"b-{uuid.uuid4().hex[:8]}", features=["board"])
        session.add(team)
        await session.flush()
        await ensure_team_board(session, team.id, name)
        await session.commit()
        board = (
            await session.execute(
                text("SELECT id FROM todo_board WHERE team_id = :t"), {"t": team.id}
            )
        ).scalar_one()
        return team.id, board


async def _give(
    maker: async_sessionmaker[AsyncSession],
    team_id: uuid.UUID,
    person: uuid.UUID,
    perms: tuple[str, ...],
) -> uuid.UUID:
    """Give a person a role of the team with ``perms``; return the role id."""
    async with maker() as session:
        role = await teams_db.team_role(session, team_id, f"r-{uuid.uuid4().hex[:6]}", perms)
        await teams_db.add_membership(session, person, role)
        await session.commit()
        return role


async def test_a_new_board_is_a_team_with_only_the_feature_board(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """``Neues Board`` makes a team; the maker manages its board (spec 003585, 003586)."""
    plain, _ = await add_person(maker, "Paul")
    maker_p, _ = await add_person(maker, "Mara")
    with TestClient(api.app) as client:
        api.login(plain)
        _problem(
            client.post("/api/teams", json={"name": "X", "features": ["board"]}),
            403,
            "team_create_required",
        )
        api.login(_creator(maker_p))
        assert client.post("/api/todos/boards", json={"name": "X"}).status_code == 405
        _problem(
            client.post("/api/teams", json={"name": "X", "features": ["board", "meetings"]}),
            403,
            "admin_teams_required",
        )
        team = _ok(client.post("/api/teams", json={"name": "Ersti", "features": ["board"]}), 201)
        team = team["team"]
        assert team["features"] == ["board"]
        board = _ok(client.get(f"/api/todos/boards/{team['boardId']}"))
        assert (board["kind"], board["name"], board["teamId"]) == ("team", "Ersti", team["id"])
        assert board["canConfigure"] is True and board["agendaGremiumIds"] == []
        assert [c["isDone"] for c in board["columns"]] == [False, False, False, True]
        for gone in ("entries", "archive", "restore"):
            path = f"/api/todos/boards/{board['id']}/{gone}"
            assert client.post(path, json={}).status_code in {404, 405}
        assert client.delete(f"/api/todos/boards/{board['id']}").status_code == 405


async def test_the_to_do_permissions_of_the_team_give_the_rights(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """``todo.read`` reads, ``todo.write`` writes, ``todo.configure`` configures (003587)."""
    reader, reader_id = await add_person(maker, "Rita")
    writer, writer_id = await add_person(maker, "Willi")
    lead, lead_id = await add_person(maker, "Lea")
    outsider, _ = await add_person(maker, "Otto")
    team, bid = await _board_team(maker, "Plattform")
    await _give(maker, team, reader_id, READ)
    await _give(maker, team, writer_id, WRITE)
    await _give(maker, team, lead_id, CONFIGURE)
    with TestClient(api.app) as client:
        api.login(reader)
        board = _ok(client.get(f"/api/todos/boards/{bid}"))
        assert (board["canWrite"], board["canConfigure"]) == (False, False)
        _problem(
            client.post("/api/todos/cards", json={"boardId": str(bid), "title": "A"}),
            403,
            "todo_write_required",
        )
        api.login(writer)
        _ok(client.post("/api/todos/cards", json={"boardId": str(bid), "title": "A"}), 201)
        _problem(
            client.post(f"/api/todos/boards/{bid}/columns", json={"name": "Später"}),
            403,
            "todo_configure_required",
        )
        api.login(lead)
        _ok(client.post(f"/api/todos/boards/{bid}/columns", json={"name": "Später"}), 201)
        _ok(client.patch(f"/api/todos/boards/{bid}", json={"archiveAfterDays": 14}))
        assert client.patch(f"/api/todos/boards/{bid}", json={"name": "Neu"}).status_code == 422
        members = {m["principalId"] for m in _ok(client.get(f"/api/todos/boards/{bid}/members"))}
        assert members == {str(reader_id), str(writer_id), str(lead_id)}
        api.login(outsider)
        assert client.get(f"/api/todos/boards/{bid}").status_code == 404
        assert all(b["id"] != str(bid) for b in _ok(client.get("/api/todos/boards")))


async def test_a_team_without_board_or_an_archived_team(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """``board`` off answers 404 (spec 003534); an archived team is read-only (003568)."""
    lead, lead_id = await add_person(maker, "Lea")
    root = Principal(sub=lead.sub, display_name="Lea", permissions={"todo.read", "todo.write"})
    team, bid = await _board_team(maker, "Plattform")
    await _give(maker, team, lead_id, CONFIGURE)
    with TestClient(api.app) as client:
        api.login(lead)
        _ok(client.get(f"/api/todos/boards/{bid}"))
        async with maker() as session:
            await session.execute(
                text("UPDATE team SET archived_at = now() WHERE id = :t"), {"t": team}
            )
            await session.commit()
        api.login(root)
        board = _ok(client.get(f"/api/todos/boards/{bid}"))
        assert board["archived"] is True
        assert all(b["id"] != str(bid) for b in _ok(client.get("/api/todos/boards")))
        _problem(
            client.post("/api/todos/cards", json={"boardId": str(bid), "title": "A"}),
            409,
            "team_archived",
        )
        async with maker() as session:
            await session.execute(
                text("UPDATE team SET archived_at = NULL, features = '{}' WHERE id = :t"),
                {"t": team},
            )
            await session.commit()
        assert client.get(f"/api/todos/boards/{bid}").status_code == 404


async def test_a_reader_is_assigned_comments_and_works_on_the_own_card(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """A reader is assigned and mentioned, comments, and edits only the own card.

    Spec 003292, 003293, 003294.
    """
    owner, owner_id = await add_person(maker, "Mara")
    reader, reader_id = await add_person(maker, "Rita")
    team, bid = await _board_team(maker, "Projekt")
    await _give(maker, team, owner_id, CONFIGURE)
    await _give(maker, team, reader_id, READ)
    with TestClient(api.app) as client:
        api.login(owner)
        own = _ok(client.post("/api/todos/cards", json={"boardId": str(bid), "title": "A"}), 201)
        other = _ok(client.post("/api/todos/cards", json={"boardId": str(bid), "title": "B"}), 201)
        _ok(
            client.post(
                f"/api/todos/cards/{own['id']}/assignees", json={"principalId": str(reader_id)}
            )
        )
        _ok(
            client.post(
                f"/api/todos/cards/{other['id']}/comments",
                json={"body": "@Rita", "mentions": [str(reader_id)]},
            ),
            201,
        )
        api.login(reader)
        board = _ok(client.get(f"/api/todos/boards/{bid}"))
        assert board["canWrite"] is False
        assert {c["title"]: c["canEdit"] for c in board["cards"]} == {"A": True, "B": False}
        detail = _ok(client.get(f"/api/todos/cards/{other['id']}"))
        assert (detail["canWrite"], detail["canComment"], detail["canEdit"]) == (
            False,
            True,
            False,
        )
        _ok(client.post(f"/api/todos/cards/{other['id']}/comments", json={"body": "Frage"}), 201)
        _problem(
            client.patch(
                f"/api/todos/cards/{other['id']}", json={"version": other["version"], "title": "X"}
            ),
            403,
            "todo_write_required",
        )
        changed = _ok(
            client.patch(
                f"/api/todos/cards/{own['id']}", json={"version": own["version"], "title": "A2"}
            )
        )
        assert changed["title"] == "A2"
        _problem(
            client.post(
                f"/api/todos/cards/{own['id']}/assignees", json={"principalId": str(owner_id)}
            ),
            403,
            "todo_write_required",
        )


async def test_a_new_reader_by_hand_gets_one_mail(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """A membership by hand of a role with ``todo.read`` sends ``todo_board_added`` (001071)."""
    lead, lead_id = await add_person(maker, "Lea")
    _, new_id = await add_person(maker, "Nina")
    team, bid = await _board_team(maker, "Projekt")
    async with maker() as session:
        await teams_db.add_membership(
            session,
            lead_id,
            await teams_db.team_role(session, team, "leitung", (*CONFIGURE, "team.roles")),
        )
        readers = await teams_db.team_role(session, team, "lesen", READ)
        writers = await teams_db.team_role(session, team, "schreiben", WRITE)
        viewers = await teams_db.team_role(session, team, "sehen", ("team.view",))
        await session.commit()
    body = {"principalId": str(new_id), "validFrom": local_today().isoformat()}
    with TestClient(api.app) as client:
        api.login(lead)
        _ok(client.post(f"/api/roles/{viewers}/memberships", json=body), 201)
        assert api.mails == []
        _ok(client.post(f"/api/roles/{readers}/memberships", json=body), 201)
        _ok(client.post(f"/api/roles/{writers}/memberships", json=body), 201)
    assert [(m.kind, m.recipients, m.board_id, m.role_id) for m in api.mails] == [
        ("board_added", (new_id,), bid, readers)
    ]


async def test_only_a_team_with_meetings_takes_a_card_on_the_agenda(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """The agenda action shows only on the board of a team with ``meetings`` (003585)."""
    lead, lead_id = await add_person(maker, "Lea")
    gid, gboard = await add_gremium(maker, "AStA")
    team, bid = await _board_team(maker, "Projekt")
    await _give(maker, team, lead_id, CONFIGURE)
    await _give(maker, gid, lead_id, CONFIGURE)
    with TestClient(api.app) as client:
        api.login(lead)
        assert _ok(client.get(f"/api/todos/boards/{bid}"))["agendaGremiumIds"] == []
        assert _ok(client.get(f"/api/todos/boards/{gboard}"))["agendaGremiumIds"] == [str(gid)]
        listed = {b["id"]: b["agendaGremiumIds"] for b in _ok(client.get("/api/todos/boards"))}
        assert listed[str(bid)] == [] and listed[str(gboard)] == [str(gid)]


async def test_the_picker_finds_teams_and_persons(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Find teams by name and persons from two characters on.

    Specs: (spec github.com/STUPA-MAKERS/ui-kit:001074, 003071).
    """
    tag = f"Zq{uuid.uuid4().hex[:8]}"
    me, _ = await add_person(maker, "Mara")
    await add_person(maker, f"{tag} Astrid")
    gid, _ = await add_gremium(maker, f"{tag} AStA")
    await add_gremium(maker, "Fachschaft")
    with TestClient(api.app) as client:
        api.login(me)
        every = _ok(client.get("/api/todos/entry-options"))
        assert {g["name"] for g in every["teams"]} >= {f"{tag} AStA", "Fachschaft"}
        assert every["persons"] == []
        hits = _ok(client.get("/api/todos/entry-options", params={"q": tag.lower()}))
        assert [(g["gremiumId"], g["logoUrl"]) for g in hits["teams"]] == [(str(gid), None)]
        assert [p["name"] for p in hits["persons"]] == [f"{tag} Astrid"]
        assert "email" not in hits["persons"][0]
