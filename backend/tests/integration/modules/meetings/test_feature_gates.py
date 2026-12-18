"""The feature `meetings` and the archive of a team outside the routes of the team.

These reads and writes take the team from a join code, from the body or from a join,
so the gate of the path does not see it (spec 003534, spec 003536, spec 003568).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.meetings.models import Meeting
from app.modules.teams.models import Team, TeamMeetingSettings
from tests.integration.modules.delegations.conftest import act, meeting, member, team

pytestmark = pytest.mark.integration


async def _set_team(
    maker: async_sessionmaker[AsyncSession], team_id: uuid.UUID, **values: object
) -> None:
    async with maker() as session:
        await session.execute(update(Team).where(Team.id == team_id).values(**values))
        await session.commit()


async def test_the_public_pages_follow_the_feature_and_the_archive(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003536, 003568): no join page and no public team without open meetings."""
    team_id = await team(maker)
    meeting_id = await meeting(maker, team_id, status="live")
    code = "K7Q4MPX2"
    async with maker() as session:
        await session.execute(
            update(Meeting).where(Meeting.id == meeting_id).values(join_code=code, public_join=True)
        )
        await session.execute(
            update(TeamMeetingSettings)
            .where(TeamMeetingSettings.team_id == team_id)
            .values(protocols_public=True)
        )
        await session.commit()
    with TestClient(api) as client:
        head = client.get(f"/api/public/meetings/{code}")
        teams = client.get("/api/public/calendar/teams")
        await _set_team(maker, team_id, archived_at=datetime.now(UTC))
        archived = client.get(f"/api/public/meetings/{code}")
        await _set_team(maker, team_id, archived_at=None, features=["board", "info"])
        off = client.get(f"/api/public/meetings/{code}")
        teams_off = client.get("/api/public/calendar/teams")
    assert head.status_code == 200, head.text
    assert str(team_id) in {row["id"] for row in teams.json()}
    assert archived.status_code == 404, archived.text
    assert off.status_code == 404, off.text
    assert str(team_id) not in {row["id"] for row in teams_off.json()}


async def test_the_activity_shows_no_meeting_of_a_team_without_meetings(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003536): the feed of a member holds no meeting of a feature that is off."""
    team_id = await team(maker)
    reader, _ = await member(maker, team_id, "Lea")
    meeting_id = await meeting(maker, team_id)
    with TestClient(api) as client:
        changed = client.patch(f"/api/meetings/{meeting_id}", json={"title": "Neu"})
        assert changed.status_code == 200, changed.text
        act(api, reader)
        before = client.get("/api/activity", params={"kind": "meeting"})
        await _set_team(maker, team_id, features=["board", "info"])
        after = client.get("/api/activity", params={"kind": "meeting"})
    assert before.status_code == 200, before.text
    assert [e["itemId"] for e in before.json()["entries"]] == [str(meeting_id)]
    assert after.json()["entries"] == []


async def test_an_archived_team_takes_no_event_write(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003568): no new Event, no change and no delete in an archived team."""
    team_id = await team(maker)
    planner, _ = await member(maker, team_id, "Eva")
    with TestClient(api) as client:
        act(api, planner)
        made = client.post("/api/events", json={"teamId": str(team_id), "title": "Fest"})
        assert made.status_code == 201, made.text
        event = made.json()
        await _set_team(maker, team_id, archived_at=datetime.now(UTC))
        answers = [
            client.post("/api/events", json={"teamId": str(team_id), "title": "Zweites"}),
            client.patch(
                f"/api/events/{event['id']}", json={"title": "Neu", "version": event["version"]}
            ),
            client.delete(f"/api/events/{event['id']}"),
        ]
    for answer in answers:
        assert answer.status_code == 409, answer.text
        assert answer.json()["code"] == "team_archived"
