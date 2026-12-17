"""Integration: the board keys ``view`` and ``edit`` in the root team (real Postgres).

A ``team.board.view`` holder reads every board of a team, never a foreign personal board, gets
``canWrite: false`` and 403 ``todo_write_required`` on every card write; a comment stays
open to a reader (spec 003293). A holder of ``team.board.view`` and ``team.board.edit`` writes
there, still cannot configure a board and is no member (not assignable, not mentionable). The
OAuth scope ``read`` carries ``team.board.view``; the role ``admin`` keeps both keys.
"""

from __future__ import annotations

import uuid
from typing import Any

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.oauth import scope_permissions
from app.modules.auth.principal import Principal
from app.modules.todos.service import TodoService
from app.shared.errors import ForbiddenError
from tests._support.migrations import down
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests.integration.modules.todos.conftest import (
    Api,
    add_member,
    add_person,
    add_team,
    add_team_board,
)

pytestmark = pytest.mark.integration


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


def _problem(resp: Any, status: int, code: str) -> None:
    assert resp.status_code == status, resp.text
    assert resp.headers["content-type"].startswith("application/problem+json")
    assert resp.json()["code"] == code


class _World:
    """The boards and the card that a writer prepared for the readers."""

    team_id: uuid.UUID
    gboard: str
    team: str
    personal: str
    card: dict[str, Any]
    item: str
    link: str
    comment: str
    label: str
    writer_id: uuid.UUID
    reader: Principal
    reader_id: uuid.UUID
    reader_board: str
    private: str


async def _world(api: Api, maker: async_sessionmaker[AsyncSession]) -> _World:
    w = _World()
    w.team_id, gboard = await add_team(maker, "StuPa")
    w.gboard = str(gboard)
    writer, w.writer_id = await add_person(maker, "Wanda")
    w.team = str(await add_team_board(maker, w.writer_id))
    await add_member(
        maker, w.team_id, w.writer_id, "team.board.edit", "team.board.configure", "team.manage"
    )
    reader, w.reader_id = await add_person(maker, "Rita")
    w.reader = Principal(sub=reader.sub, permissions={"team.board.view"})
    api.login(writer)
    with TestClient(api.app) as client:
        w.personal = next(
            b["id"] for b in _ok(client.get("/api/todos/boards")) if b["kind"] == "personal"
        )
        w.private = _ok(
            client.post("/api/todos/cards", json={"boardId": w.personal, "title": "Privat"}), 201
        )["id"]
        w.label = _ok(
            client.post(
                f"/api/todos/boards/{w.gboard}/labels", json={"name": "Eilig", "color": "red"}
            ),
            201,
        )["id"]
        card = _ok(
            client.post(
                "/api/todos/cards",
                json={
                    "boardId": w.gboard,
                    "title": "Plakat",
                    "assigneeIds": [str(w.writer_id)],
                    "labelIds": [w.label],
                    "links": [{"kind": "todo", "targetId": w.private}],
                },
            ),
            201,
        )
        _ok(client.post(f"/api/todos/cards/{card['id']}/checklist", json={"text": "Druck"}))
        w.comment = _ok(
            client.post(f"/api/todos/cards/{card['id']}/comments", json={"body": "Los"}), 201
        )["id"]
        w.card = _ok(client.get(f"/api/todos/cards/{card['id']}"))
        w.item = w.card["checklistItems"][0]["id"]
        w.link = w.card["links"][0]["id"]
    api.login(w.reader)
    with TestClient(api.app) as client:
        w.reader_board = next(
            b["id"] for b in _ok(client.get("/api/todos/boards")) if b["kind"] == "personal"
        )
    return w


async def test_a_read_all_holder_reads_every_shared_board_but_no_foreign_personal_one(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Let a ``team.board.view`` holder read every shared board, but no foreign personal one.

    The holder is no member. The cross-board reads see the shared card too. The personal
    board of the writer and its card stay 404. Configuration needs ``team.board.configure``.
    """
    w = await _world(api, maker)
    api.login(w.reader)
    with TestClient(api.app) as client:
        boards = {b["id"]: b for b in _ok(client.get("/api/todos/boards"))}
        assert set(boards) == {w.reader_board, w.gboard, w.team}
        assert boards[w.reader_board]["canWrite"] is True
        for shared in (w.gboard, w.team):
            assert boards[shared]["canWrite"] is False
            assert boards[shared]["canConfigure"] is False
        board = _ok(client.get(f"/api/todos/boards/{w.gboard}"))
        assert (board["canWrite"], board["canConfigure"]) == (False, False)
        assert [c["id"] for c in board["cards"]] == [w.card["id"]]
        assert _ok(client.get(f"/api/todos/boards/{w.team}"))["canWrite"] is False
        detail = _ok(client.get(f"/api/todos/cards/{w.card['id']}"))
        assert detail["canWrite"] is False and detail["comments"][0]["body"] == "Los"
        members = _ok(client.get(f"/api/todos/boards/{w.gboard}/members"))
        assert [m["principalId"] for m in members] == [str(w.writer_id)]
        assert _ok(client.get(f"/api/todos/boards/{w.gboard}/archive"))["total"] == 0
        assert client.get(f"/api/links?kind=todo&id={w.private}").status_code == 404
        linked = _ok(client.get(f"/api/links?kind=todo&id={w.card['id']}"))
        assert linked["canLink"] is False
        assert linked["links"] == []
        targets = _ok(client.get("/api/links/targets?q=Plakat&kind=todo"))
        assert [t["targetId"] for t in targets] == [w.card["id"]]
        assert client.get(f"/api/todos/boards/{w.personal}").status_code == 404
        assert _ok(client.get("/api/links/targets?q=Privat&kind=todo")) == []
        _problem(
            client.patch(f"/api/todos/boards/{w.gboard}", json={"archiveAfterDays": 5}),
            403,
            "todo_configure_required",
        )


def _write_calls(w: _World) -> list[tuple[str, str, dict[str, Any] | None]]:
    cid = w.card["id"]
    first = w.card["columns"][1]["id"]
    return [
        ("POST", "/api/todos/cards", {"boardId": w.gboard, "title": "Neu"}),
        ("POST", "/api/todos/cards", {"boardId": w.team, "title": "Neu"}),
        ("PATCH", f"/api/todos/cards/{cid}", {"version": w.card["version"], "title": "Y"}),
        ("POST", f"/api/todos/cards/{cid}/move", {"columnId": first}),
        ("POST", f"/api/todos/cards/{cid}/transfer", {"boardId": w.reader_board}),
        ("DELETE", f"/api/todos/cards/{cid}", None),
        ("POST", f"/api/todos/cards/{cid}/restore", None),
        ("POST", f"/api/todos/cards/{cid}/assignees", {"principalId": str(w.writer_id)}),
        ("DELETE", f"/api/todos/cards/{cid}/assignees/{w.writer_id}", None),
        ("POST", f"/api/todos/cards/{cid}/labels", {"labelId": w.label}),
        ("DELETE", f"/api/todos/cards/{cid}/labels/{w.label}", None),
        ("POST", f"/api/todos/cards/{cid}/checklist", {"text": "Mehr"}),
        ("PATCH", f"/api/todos/cards/{cid}/checklist/{w.item}", {"done": True}),
        ("DELETE", f"/api/todos/cards/{cid}/checklist/{w.item}", None),
    ]


_WRITE_ROUTES = [
    "create-team",
    "create-team",
    "patch",
    "move",
    "transfer",
    "archive",
    "restore",
    "assign",
    "unassign",
    "label",
    "unlabel",
    "check-add",
    "check-patch",
    "check-delete",
]


@pytest.mark.parametrize("route", _WRITE_ROUTES)
async def test_every_card_write_of_a_read_all_holder_is_403(
    api: Api, maker: async_sessionmaker[AsyncSession], route: str
) -> None:
    w = await _world(api, maker)
    method, url, body = dict(zip(_WRITE_ROUTES, _write_calls(w), strict=True))[route]
    api.login(w.reader)
    with TestClient(api.app) as client:
        before = client.get(f"/api/todos/boards/{w.gboard}").headers["ETag"]
        _problem(client.request(method, url, json=body), 403, "todo_write_required")
        assert client.get(f"/api/todos/boards/{w.gboard}").headers["ETag"] == before


async def test_a_read_all_holder_links_nothing_on_a_shared_board(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 001404): reading both ends is not enough, one needs a change right.

    The personal card of the existing link stays unreadable, so its removal names the
    missing end.
    """
    w = await _world(api, maker)
    async with maker() as session:
        writer = await session.get(PrincipalRow, w.writer_id)
        assert writer is not None
    api.login(Principal(sub=writer.sub))
    with TestClient(api.app) as client:
        second = _ok(
            client.post("/api/todos/cards", json={"boardId": w.gboard, "title": "Zweite"}), 201
        )
    api.login(w.reader)
    with TestClient(api.app) as client:
        before = client.get(f"/api/todos/boards/{w.gboard}").headers["ETag"]
        pair = {
            "a": {"kind": "todo", "id": w.card["id"]},
            "b": {"kind": "todo", "id": second["id"]},
        }
        _problem(client.post("/api/links", json=pair), 403, "link_forbidden")
        _problem(client.delete(f"/api/links/{w.link}"), 422, "link_target_not_found")
        assert client.get(f"/api/todos/boards/{w.gboard}").headers["ETag"] == before


async def test_a_transfer_needs_write_on_both_boards(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    w = await _world(api, maker)
    api.login(w.reader)
    with TestClient(api.app) as client:
        own = _ok(
            client.post("/api/todos/cards", json={"boardId": w.reader_board, "title": "Meins"}),
            201,
        )
        _problem(
            client.post(f"/api/todos/cards/{own['id']}/transfer", json={"boardId": w.gboard}),
            403,
            "todo_write_required",
        )
        assert _ok(client.get(f"/api/todos/cards/{own['id']}"))["boardId"] == w.reader_board


async def test_the_agenda_coupling_needs_the_write_right(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Require the write right to take a card onto an agenda."""
    w = await _world(api, maker)
    async with maker() as session:
        with pytest.raises(ForbiddenError) as agenda:
            await TodoService(session).card_for_agenda(uuid.UUID(w.card["id"]), w.team_id, w.reader)
    assert agenda.value.code == "todo_write_required"


async def test_an_all_holder_writes_every_shared_board_but_configures_none(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Let a holder of ``team.board.view`` and ``team.board.edit`` write every shared board.

    The holder configures none of them.

    The holder is no member, so not assignable and not mentionable. Configuration stays
    ``team.board.configure``. The personal board of the writer stays 404.
    """
    w = await _world(api, maker)
    holder, holder_id = await add_person(maker, "Alma")
    api.login(Principal(sub=holder.sub, permissions={"team.board.view", "team.board.edit"}))
    with TestClient(api.app) as client:
        boards = {b["id"]: b for b in _ok(client.get("/api/todos/boards"))}
        assert w.personal not in boards
        for shared in (w.gboard, w.team):
            assert (boards[shared]["canWrite"], boards[shared]["canConfigure"]) == (True, False)
        cid = w.card["id"]
        patched = _ok(
            client.patch(f"/api/todos/cards/{cid}", json={"version": 1, "title": "Plakat 2"})
        )
        assert patched["canWrite"] is True
        _ok(client.post(f"/api/todos/cards/{cid}/comments", json={"body": "Erledige ich"}), 201)
        moved = _ok(client.post(f"/api/todos/cards/{cid}/transfer", json={"boardId": w.team}))
        assert moved["boardId"] == w.team
        team_card = _ok(
            client.post("/api/todos/cards", json={"boardId": w.team, "title": "Team"}), 201
        )
        _problem(
            client.post(
                f"/api/todos/cards/{team_card['id']}/assignees",
                json={"principalId": str(holder_id)},
            ),
            422,
            "assignee_not_allowed",
        )
        _problem(
            client.post(
                f"/api/todos/cards/{team_card['id']}/comments",
                json={"body": "@Alma", "mentions": [str(holder_id)]},
            ),
            422,
            "mention_not_member",
        )
        _problem(
            client.post(f"/api/todos/boards/{w.gboard}/labels", json={"name": "N", "color": "red"}),
            403,
            "todo_configure_required",
        )
        _problem(
            client.patch(f"/api/todos/boards/{w.team}", json={"archiveAfterDays": 5}),
            403,
            "todo_configure_required",
        )
        assert client.get(f"/api/todos/boards/{w.personal}").status_code == 404


async def test_the_token_scope_decides_reads_and_writes(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Let the token scope decide the reads and writes.

    The personal board needs ``team.board.edit`` in the scope. A token with ``read`` reads the
    shared boards, the team board "Plattform" too, and writes none.
    """
    w = await _world(api, maker)
    read_token = Principal(
        sub=w.reader.sub,
        permissions={"team.board.view"},
        scope_permissions=scope_permissions(["read"]),
    )
    api.login(read_token)
    with TestClient(api.app) as client:
        boards = _ok(client.get("/api/todos/boards"))
        assert {b["id"] for b in boards} == {w.gboard, w.team}
        assert all(b["canWrite"] is False for b in boards)
        assert _ok(client.get(f"/api/todos/boards/{w.team}"))["canWrite"] is False
        assert _ok(client.get("/api/todos/mine")) == {"items": [], "dueSoonCount": 0}
        _problem(
            client.post("/api/todos/cards", json={"boardId": w.gboard, "title": "Neu"}),
            403,
            "todo_write_required",
        )
    api.login(
        Principal(
            sub=w.reader.sub,
            permissions={"team.board.view"},
            scope_permissions=scope_permissions(["votes:write"]),
        )
    )
    with TestClient(api.app) as client:
        assert client.get("/api/todos/boards").status_code == 403
        assert client.get(f"/api/todos/boards/{w.gboard}").status_code == 404
    admin, _ = await add_person(maker, "Ada")
    api.login(
        Principal(
            sub=admin.sub,
            roles=["admin"],
            scope_permissions=scope_permissions(["read"]),
            permissions=set(ROOT_TEAM_PERMISSIONS),
        )
    )
    with TestClient(api.app) as client:
        assert {b["id"] for b in _ok(client.get("/api/todos/boards"))} == {w.gboard, w.team}
        assert {b["id"] for b in _ok(client.get("/api/todos/all/boards"))} == {w.gboard, w.team}
        _problem(
            client.post(f"/api/todos/cards/{w.card['id']}/checklist", json={"text": "x"}),
            403,
            "todo_write_required",
        )


def _admin_board_keys(engine: Engine) -> list[str]:
    with engine.connect() as conn:
        return sorted(
            conn.execute(
                text(
                    "SELECT rp.permission FROM team_role_permission rp "
                    "JOIN team_role r ON r.id = rp.role_id "
                    "JOIN team t ON t.id = r.team_id "
                    "WHERE r.key = 'admin' AND t.parent_id IS NULL "
                    "AND rp.permission LIKE 'team.board.%'"
                )
            ).scalars()
        )


def test_the_admin_role_keeps_both_board_keys(alembic_cfg: Config, engine: Engine) -> None:
    """Keep the old ``todo.all`` of the role ``admin`` as the board keys ``view`` and ``edit``.

    The keys sit on the role ``admin`` of the root team, so no person loses a right
    (spec 003539, 003562). The test runs the migration itself: an earlier migration test
    may leave the roles of the seed without ``todo.all``.
    """
    down(alembic_cfg, engine, "8c82b18747ce")
    try:
        with engine.begin() as conn:
            conn.execute(
                text(
                    "INSERT INTO role_permission (role_id, permission) "
                    "SELECT id, 'todo.all' FROM role WHERE key = 'admin' ON CONFLICT DO NOTHING"
                )
            )
    finally:
        command.upgrade(alembic_cfg, "head")
    assert _admin_board_keys(engine) == ["team.board.edit", "team.board.view"]
