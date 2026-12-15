"""Integration: the team routes under ``/api/teams`` (real Postgres).

Covers the team of a Gremium (spec 003060, 003061), the sub-teams (spec 003062), the
create right and the roles of a new team (spec 003065, 003545), the delete of a team that
was never used (spec 003566) and the list and the detail (spec 003074). The memberships
of a team change through the roles API (``tests/integration/modules/roles``).
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.principal import Principal
from app.modules.teams.models import Role
from tests._support.teams_db import add_membership
from tests.integration.modules.todos.conftest import (
    Api,
    add_gremium,
    add_member,
    add_person,
    team_of,
)

pytestmark = pytest.mark.integration


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


def _problem(resp: Any, status: int, code: str | None = None) -> None:
    assert resp.status_code == status, resp.text
    if code is not None:
        assert resp.json()["code"] == code


def _with(principal: Principal, *permissions: str) -> Principal:
    return Principal(
        sub=principal.sub,
        email=principal.email,
        display_name=principal.display_name,
        permissions=set(permissions),
    )


async def _join(
    maker: async_sessionmaker[AsyncSession], team_id: str, person_id: uuid.UUID
) -> None:
    """Give a person the role "Mitglied" of a new team."""
    async with maker() as session:
        role = (
            await session.scalars(
                select(Role.id).where(Role.team_id == uuid.UUID(team_id), Role.key == "mitglied")
            )
        ).one()
        await add_membership(session, person_id, role)
        await session.commit()


async def test_the_team_of_a_gremium(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    """A Gremium is its team: members by role, managers by team.manage, a used team stays."""
    boss, boss_id = await add_person(maker, "Berta")
    member, member_id = await add_person(maker, "Moritz")
    outsider, _ = await add_person(maker, "Olga")
    gid, board_id = await add_gremium(maker, "AStA")
    tid = await team_of(maker, gid)
    assert tid == gid
    await add_member(maker, gid, boss_id, "team.manage", "team.view")
    await add_member(maker, gid, member_id, "team.view")
    with TestClient(api.app) as client:
        api.login(None)
        _problem(client.get("/api/teams"), 401)
        api.login(member)
        rows = {t["id"]: t for t in _ok(client.get("/api/teams"))}
        team = rows[str(tid)]
        assert team["name"] == "AStA" and team["gremiumId"] == str(gid)
        assert team["boardId"] == str(board_id)
        assert team["isMember"] is True and team["canManage"] is False
        detail = _ok(client.get(f"/api/teams/{tid}"))
        assert {m["displayName"]: m["role"] for m in detail["members"]} == {
            "Berta": "manager",
            "Moritz": "member",
        }
        _problem(client.patch(f"/api/teams/{tid}", json={"name": "X"}), 403, "team_manage_required")
        api.login(outsider)
        _problem(client.get(f"/api/teams/{tid}"), 404)
        api.login(boss)
        assert _ok(client.get(f"/api/teams/{tid}"))["team"]["canManage"] is True
        assert _ok(client.patch(f"/api/teams/{tid}", json={"name": "X"}))["team"]["name"] == "X"
        _problem(client.delete(f"/api/teams/{tid}"), 403, "admin_teams_required")
        api.login(_with(boss, "admin.teams"))
        _problem(client.delete(f"/api/teams/{tid}"), 409, "team_has_history")


async def test_a_free_team_with_sub_teams(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Create, rename and move a free team; the creator leads it, a used team stays."""
    creator, creator_id = await add_person(maker, "Clara")
    plain, plain_id = await add_person(maker, "Paul")
    with TestClient(api.app) as client:
        api.login(plain)
        _problem(client.post("/api/teams", json={"name": "Ersti"}), 403, "team_create_required")
        api.login(_with(creator, "team.create"))
        top = _ok(client.post("/api/teams", json={"name": " Ersti "}), 201)
        top_id = top["team"]["id"]
        assert top["team"]["name"] == "Ersti" and top["team"]["canManage"] is True
        assert top["team"]["boardId"] is not None
        assert top["team"]["memberCount"] == 1
        assert top["members"] == [
            {"principalId": str(creator_id), "displayName": "Clara", "role": "manager"}
        ]
        api.login(creator)
        sub = _ok(client.post("/api/teams", json={"name": "Party", "parentId": top_id}), 201)
        sub_id = sub["team"]["id"]
        assert sub["team"]["parentName"] == "Ersti"
        detail = _ok(client.get(f"/api/teams/{top_id}"))
        assert [t["id"] for t in detail["subTeams"]] == [sub_id]
        renamed = _ok(client.patch(f"/api/teams/{sub_id}", json={"name": "Feier"}))
        assert renamed["team"]["name"] == "Feier"
        _problem(
            client.patch(f"/api/teams/{sub_id}", json={"parentId": None}),
            403,
            "admin_teams_required",
        )
        api.login(_with(creator, "admin.teams"))
        _problem(client.patch(f"/api/teams/{top_id}", json={"parentId": sub_id}), 422, "team_cycle")
        moved = _ok(client.patch(f"/api/teams/{sub_id}", json={"parentId": None}))
        assert moved["team"]["parentId"] is None
        api.login(creator)
        _problem(client.post("/api/teams", json={"name": "X", "parentId": str(creator_id)}), 404)
        _problem(client.delete(f"/api/teams/{sub_id}"), 403, "admin_teams_required")
        api.login(_with(creator, "admin.teams"))
        _problem(client.delete(f"/api/teams/{sub_id}"), 409, "team_has_history")

    await _join(maker, top_id, plain_id)
    with TestClient(api.app) as client:
        api.login(plain)
        detail = _ok(client.get(f"/api/teams/{top_id}"))
        assert detail["team"]["isMember"] is True and detail["team"]["canManage"] is False
        assert {m["displayName"]: m["role"] for m in detail["members"]} == {
            "Clara": "manager",
            "Paul": "member",
        }


async def test_only_an_unused_team_goes(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    """A team without memberships goes, unless its board holds a card (spec 003566)."""
    creator, creator_id = await add_person(maker, "Clara")
    api.login(_with(creator, "team.create", "admin.teams", "todo.read", "todo.write"))
    with TestClient(api.app) as client:
        team = _ok(client.post("/api/teams", json={"name": "Ersti"}), 201)["team"]
        empty = _ok(client.post("/api/teams", json={"name": "Leer"}), 201)["team"]
    async with maker() as session:
        await session.execute(
            text("DELETE FROM team_membership WHERE principal_id = :p"), {"p": creator_id}
        )
        await session.commit()
    with TestClient(api.app) as client:
        _ok(
            client.post("/api/todos/cards", json={"boardId": team["boardId"], "title": "Karte"}),
            201,
        )
        _problem(client.delete(f"/api/teams/{team['id']}"), 409, "team_has_content")
        _ok(client.delete(f"/api/teams/{empty['id']}"), 204)
    async with maker() as session:
        left = (
            await session.execute(
                text("SELECT count(*) FROM team WHERE id = :t"), {"t": empty["id"]}
            )
        ).scalar_one()
        assert left == 0


async def test_the_info_of_a_free_team(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    """A member reads the Info, only a manager saves it, an old version gives 409 (spec 003077)."""
    creator, _ = await add_person(maker, "Clara")
    plain, plain_id = await add_person(maker, "Paul")
    outsider, _ = await add_person(maker, "Olga")
    gid, _ = await add_gremium(maker, "AStA")
    inherent = await team_of(maker, gid)
    with TestClient(api.app) as client:
        api.login(_with(creator, "team.create"))
        tid = _ok(client.post("/api/teams", json={"name": "Ersti"}), 201)["team"]["id"]
    await _join(maker, tid, plain_id)
    with TestClient(api.app) as client:
        api.login(creator)
        empty = _ok(client.get(f"/api/teams/{tid}/info"))
        assert empty["version"] == 0 and empty["bodyMd"] == "" and empty["canEdit"] is True
        body = {"bodyMd": "# Hallo", "links": [{"label": "Wiki", "url": "https://x"}], "version": 0}
        saved = _ok(client.put(f"/api/teams/{tid}/info", json=body))
        assert saved["version"] == 1 and saved["updatedByName"] == "Clara"
        _problem(client.put(f"/api/teams/{tid}/info", json=body), 409, "team_info_version_conflict")
        _problem(client.get(f"/api/teams/{inherent}/info"), 403, "team_member_required")

        api.login(plain)
        read = _ok(client.get(f"/api/teams/{tid}/info"))
        assert read["bodyMd"] == "# Hallo" and read["canEdit"] is False
        body["version"] = 1
        _problem(client.put(f"/api/teams/{tid}/info", json=body), 403)
        assert _ok(client.get("/api/auth/me"))["in_any_team"] is True

        api.login(outsider)
        _problem(client.get(f"/api/teams/{tid}/info"), 403, "team_member_required")
        assert _ok(client.get("/api/auth/me"))["in_any_team"] is False
