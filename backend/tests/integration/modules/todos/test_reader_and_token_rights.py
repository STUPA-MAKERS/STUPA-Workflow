"""Integration: what a reader and an OAuth token do on a team board (real Postgres).

* A reader with an own role of the team comments and edits an own assigned card; a
  read-only token of the same person does neither (spec 003293, spec 003294).
* A person who reads the board only through a role of the root team does not comment
  (spec 003575).
* A token with only `todos:write` reads and writes the board (spec 003577).
"""

from __future__ import annotations

from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.oauth import scope_permissions
from tests._support.teams_db import give_root_role
from tests.integration.modules.todos.conftest import Api, add_member, add_person, add_team

pytestmark = pytest.mark.integration


def _card(client: TestClient, board_id: str, title: str, **kw: Any) -> dict[str, Any]:
    made = client.post("/api/todos/cards", json={"boardId": board_id, "title": title, **kw})
    assert made.status_code == 201, made.text
    return made.json()


async def test_a_read_token_writes_nothing_on_the_board(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003293, 003294): the comment and the edit of an own card are writes."""
    gid, bid = await add_team(maker)
    writer, writer_id = await add_person(maker, "Wera")
    reader, reader_id = await add_person(maker, "Rolf")
    await add_member(maker, gid, writer_id, "team.board.edit")
    await add_member(maker, gid, reader_id, "team.board.view")
    token = replace(reader, scope_permissions=scope_permissions(["read"]))
    with TestClient(api.app) as client:
        api.login(writer)
        card = _card(client, str(bid), "Plakat", assigneeIds=[str(reader_id)])
        api.login(token)
        seen = client.get(f"/api/todos/cards/{card['id']}")
        note = client.post(f"/api/todos/cards/{card['id']}/comments", json={"body": "Hi"})
        edit = client.patch(
            f"/api/todos/cards/{card['id']}", json={"title": "Neu", "version": card["version"]}
        )
        api.login(reader)
        own_note = client.post(f"/api/todos/cards/{card['id']}/comments", json={"body": "Hi"})
        own_edit = client.patch(
            f"/api/todos/cards/{card['id']}", json={"title": "Neu", "version": card["version"]}
        )
    assert seen.status_code == 200, seen.text
    assert seen.json()["canEdit"] is False
    assert note.status_code == 403, note.text
    assert edit.status_code == 403, edit.text
    assert own_note.status_code == 201, own_note.text
    assert own_edit.status_code == 200, own_edit.text


async def test_a_reader_through_the_root_team_does_not_comment(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003575): the read of each board from the root team gives no comment."""
    gid, bid = await add_team(maker)
    writer, writer_id = await add_person(maker, "Wera")
    auditor, auditor_id = await add_person(maker, "Arno")
    await add_member(maker, gid, writer_id, "team.board.edit")
    async with maker() as session:
        await give_root_role(session, auditor_id, "leser", ("team.view", "team.board.view"))
        await session.commit()
    with TestClient(api.app) as client:
        api.login(writer)
        card = _card(client, str(bid), "Plakat", assigneeIds=[str(writer_id)])
        api.login(auditor)
        seen = client.get(f"/api/todos/cards/{card['id']}")
        note = client.post(f"/api/todos/cards/{card['id']}/comments", json={"body": "Hi"})
    assert seen.status_code == 200, seen.text
    assert note.status_code == 403, note.text


async def test_a_write_token_reads_and_writes_the_board(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003577): the write of a board includes its read, also in a token scope."""
    gid, bid = await add_team(maker)
    writer, writer_id = await add_person(maker, "Wera")
    await add_member(maker, gid, writer_id, "team.board.edit")
    token = replace(writer, scope_permissions=scope_permissions(["todos:write"]))
    with TestClient(api.app) as client:
        api.login(token)
        board = client.get(f"/api/todos/boards/{bid}")
        card = client.post("/api/todos/cards", json={"boardId": str(bid), "title": "Per Token"})
    assert board.status_code == 200, board.text
    assert card.status_code == 201, card.text
