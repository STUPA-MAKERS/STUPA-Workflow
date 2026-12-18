"""Integration: the board of an archived team and the links of a team without meetings.

* A card on the board of an archived team takes no link and loses none, and the
  archive cron leaves its cards (spec 003568).
* A link shows no meeting of a team with `meetings` off (spec 003536).
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.meetings.models import Meeting
from app.modules.teams.models import Team
from app.modules.todos.models import TodoColumn
from tests.integration.modules.todos.conftest import Api, add_member, add_person, add_team
from worker.todos import archive_done_todos

pytestmark = pytest.mark.integration


def _card(client: TestClient, board_id: uuid.UUID, title: str, **kw: Any) -> dict[str, Any]:
    made = client.post("/api/todos/cards", json={"boardId": str(board_id), "title": title, **kw})
    assert made.status_code == 201, made.text
    return made.json()


async def _set_team(
    maker: async_sessionmaker[AsyncSession], team_id: uuid.UUID, **values: object
) -> None:
    async with maker() as session:
        await session.execute(update(Team).where(Team.id == team_id).values(**values))
        await session.commit()


async def test_the_board_of_an_archived_team_keeps_its_links_and_cards(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003568): no new link, no removed link and no archived card by the cron."""
    gid, bid = await add_team(maker)
    writer, writer_id = await add_person(maker, "Wera")
    await add_member(maker, gid, writer_id, "team.board.edit")
    async with maker() as session:
        done = await session.scalar(
            select(TodoColumn.id).where(TodoColumn.board_id == bid, TodoColumn.is_done.is_(True))
        )
    with TestClient(api.app) as client:
        api.login(writer)
        a = _card(client, bid, "A")
        b = _card(client, bid, "B")
        c = _card(client, bid, "C", columnId=str(done))
        pair = {"a": {"kind": "todo", "id": a["id"]}, "b": {"kind": "todo", "id": b["id"]}}
        linked = client.post("/api/links", json=pair)
        assert linked.status_code == 201, linked.text
        link_id = linked.json()["links"][0]["id"]
        async with maker() as session:
            await session.execute(
                text(
                    "UPDATE todo_card SET completed_at = now() - interval '90 days' WHERE id = :c"
                ),
                {"c": c["id"]},
            )
            await session.execute(
                text("UPDATE todo_board SET archive_after_days = 30 WHERE id = :b"), {"b": bid}
            )
            await session.commit()
        await _set_team(maker, gid, archived_at=datetime.now(UTC))
        other = {"a": {"kind": "todo", "id": a["id"]}, "b": {"kind": "todo", "id": c["id"]}}
        added = client.post("/api/links", json=other)
        removed = client.delete(f"/api/links/{link_id}")
    ctx = {"todos_sessionmaker": maker}
    skipped = await archive_done_todos(ctx)
    await _set_team(maker, gid, archived_at=None)
    taken = await archive_done_todos(ctx)
    assert added.status_code == 409, added.text
    assert added.json()["code"] == "team_archived"
    assert removed.status_code == 409, removed.text
    assert (skipped, taken) == (0, 1)


async def test_a_link_shows_no_meeting_of_a_team_without_meetings(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003536): the link of a card does not open a meeting of a feature that is off."""
    gid, bid = await add_team(maker)
    writer, writer_id = await add_person(maker, "Wera")
    await add_member(maker, gid, writer_id, "team.board.edit")
    async with maker() as session:
        meeting = Meeting(
            team_id=gid, title="Geheime Sitzung", date=date.today() + timedelta(days=3)
        )
        session.add(meeting)
        await session.commit()
    with TestClient(api.app) as client:
        api.login(writer)
        card = _card(
            client, bid, "Vorbereitung", links=[{"kind": "meeting", "targetId": str(meeting.id)}]
        )
        shown = client.get(f"/api/todos/cards/{card['id']}").json()["links"][0]
        await _set_team(maker, gid, features=["board", "info"])
        hidden = client.get(f"/api/todos/cards/{card['id']}").json()["links"][0]
    assert (shown["accessible"], shown["title"]) == (True, "Geheime Sitzung")
    assert (hidden["accessible"], hidden["title"]) == (False, None)
