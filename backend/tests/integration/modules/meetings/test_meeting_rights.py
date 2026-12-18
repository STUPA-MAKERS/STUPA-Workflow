"""Who reads, edits and makes a meeting of a team, on a real Postgres.

* A meeting read needs `team.meeting.view` in the team (spec 003576, spec 003538).
* A meeting of a different team answers 404 (spec 003576).
* `team.meeting.edit` and `team.meeting.delete_final` work from a role of the team
  (spec 003538).
* A team without the feature `meetings` answers 404 (spec 003534, spec 003536), and an
  archived team answers 409 `team_archived` to a write (spec 003568).
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.teams.models import Team
from tests._support.teams_db import add_membership, team_role
from tests.integration.modules.delegations.conftest import act, meeting, member, person, team

pytestmark = pytest.mark.integration

WHEN = {"date": "2027-03-01", "startTime": "18:00"}


async def _plain_member(
    maker: async_sessionmaker[AsyncSession], team_id: uuid.UUID, permissions: tuple[str, ...]
) -> str:
    """Write a member whose role holds only `permissions`, without the meeting reads."""
    sub, pid = await person(maker, "Plain")
    async with maker() as session:
        role_id = await team_role(session, team_id, f"p-{uuid.uuid4().hex[:8]}", permissions)
        await add_membership(session, pid, role_id)
        await session.commit()
    return sub


async def _switch_off(maker: async_sessionmaker[AsyncSession], team_id: uuid.UUID) -> None:
    async with maker() as session:
        await session.execute(
            update(Team).where(Team.id == team_id).values(features=["board", "info"])
        )
        await session.commit()


async def _archive(maker: async_sessionmaker[AsyncSession], team_id: uuid.UUID) -> None:
    async with maker() as session:
        await session.execute(
            update(Team).where(Team.id == team_id).values(archived_at=datetime.now(UTC))
        )
        await session.commit()


async def test_a_meeting_read_needs_meeting_view(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003576): a role with `team.view` alone reads no meeting of its team."""
    team_id = await team(maker)
    reader = await _plain_member(maker, team_id, ("team.view",))
    viewer, _ = await member(maker, team_id, "Sicht", ())
    meeting_id = await meeting(maker, team_id)
    with TestClient(api) as client:
        act(api, reader)
        one = client.get(f"/api/meetings/{meeting_id}")
        listed = client.get("/api/meetings")
        tab = client.get(f"/api/teams/{team_id}/meetings")
        context = client.get(f"/api/delegations/meetings/{meeting_id}/context")
        act(api, viewer)
        seen = client.get(f"/api/meetings/{meeting_id}")
        seen_tab = client.get(f"/api/teams/{team_id}/meetings")
    assert one.status_code == 404, one.text
    assert listed.status_code == 200 and listed.json() == []
    assert tab.status_code == 404, tab.text
    assert context.status_code in {403, 404}, context.text
    assert seen.status_code == 200, seen.text
    assert seen_tab.status_code == 200, seen_tab.text


async def test_a_meeting_of_another_team_answers_404(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003576): the meeting of a different team is not found, not forbidden."""
    team_id = await team(maker)
    outsider, _ = await member(maker, await team(maker), "Fremd")
    meeting_id = await meeting(maker, team_id)
    with TestClient(api) as client:
        act(api, outsider)
        got = client.get(f"/api/meetings/{meeting_id}")
    assert got.status_code == 404, got.text


async def test_meeting_edit_works_from_a_team_role(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003538): `team.meeting.edit` of a team role makes and edits a meeting there."""
    team_id = await team(maker)
    other = await team(maker)
    editor, _ = await member(maker, team_id, "Planung", ("team.meeting.edit",))
    with TestClient(api) as client:
        act(api, editor)
        made = client.post("/api/meetings", json={"teamId": str(team_id), "title": "A", **WHEN})
        elsewhere = client.post("/api/meetings", json={"teamId": str(other), "title": "B", **WHEN})
        assert made.status_code == 200, made.text
        body = made.json()
        changed = client.patch(f"/api/meetings/{body['id']}", json={"title": "Neu"})
    assert body["canEdit"] is True
    assert changed.status_code == 200, changed.text
    assert elsewhere.status_code == 403, elsewhere.text


async def test_delete_final_works_from_a_team_role(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003538): a final meeting goes with `team.meeting.delete_final` of a team role."""
    team_id = await team(maker)
    lead, _ = await member(maker, team_id, "Leitung", ("team.meeting.run",))
    full, _ = await member(
        maker, team_id, "Voll", ("team.meeting.run", "team.meeting.delete_final")
    )
    meeting_id = await meeting(maker, team_id, status="closed")
    async with maker() as session:
        session.add(Protocol(meeting_id=meeting_id, team_id=team_id, status="final"))
        await session.commit()
    with TestClient(api) as client:
        act(api, lead)
        refused = client.delete(f"/api/meetings/{meeting_id}")
        act(api, full)
        gone = client.delete(f"/api/meetings/{meeting_id}")
    assert refused.status_code == 403, refused.text
    assert gone.status_code == 204, gone.text


async def test_a_team_without_meetings_takes_no_meeting(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003534): the create with the team in the body answers 404 when the feature is off."""
    team_id = await team(maker)
    await _switch_off(maker, team_id)
    with TestClient(api) as client:
        made = client.post("/api/meetings", json={"teamId": str(team_id), "title": "A", **WHEN})
    async with maker() as session:
        count = len((await session.scalars(Meeting.__table__.select())).all())
    assert made.status_code == 404, made.text
    assert count == 0


async def test_an_archived_team_takes_no_meeting(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003568): the create answers 409 `team_archived` for an archived team."""
    team_id = await team(maker)
    await _archive(maker, team_id)
    with TestClient(api) as client:
        made = client.post("/api/meetings", json={"teamId": str(team_id), "title": "A", **WHEN})
    assert made.status_code == 409, made.text
    assert made.json()["code"] == "team_archived"


async def test_delegations_follow_the_feature_and_the_archive(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003534, 003568): no delegation of a team without meetings or of an archived team."""
    team_id = await team(maker)
    anna, _ = await member(maker, team_id, "Anna")
    _, bert = await member(maker, team_id, "Bert")
    meeting_id = await meeting(maker, team_id)
    payload = {"meetingId": str(meeting_id), "delegateId": str(bert)}
    with TestClient(api) as client:
        act(api, anna)
        assert client.post("/api/delegations", json=payload).status_code == 201
        await _archive(maker, team_id)
        archived = client.post("/api/delegations", json=payload)
        await _switch_off(maker, team_id)
        off = client.post("/api/delegations", json=payload)
        mine = client.get("/api/delegations")
        of_meeting = client.get("/api/delegations", params={"meetingId": str(meeting_id)})
    assert archived.status_code == 409 and archived.json()["code"] == "team_archived"
    assert off.status_code == 404, off.text
    assert mine.status_code == 200 and mine.json() == []
    assert of_meeting.status_code == 404, of_meeting.text


async def test_the_next_meeting_and_the_votes_follow_the_feature(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003536, 003534): no next meeting and no new vote of a team without meetings."""
    team_id = await team(maker)
    await meeting(maker, team_id)
    vote = {
        "kind": "circular",
        "eligibleGroup": str(team_id),
        "question": "Soll es ein Lastenrad geben?",
        "closesAt": (datetime.now(UTC) + timedelta(days=30)).isoformat(),
    }
    with TestClient(api) as client:
        before = client.get("/api/teams").json()
        await _switch_off(maker, team_id)
        after = client.get("/api/teams").json()
        made = client.post("/api/votes", json=vote)
    shown = {row["id"]: row.get("nextMeeting") for row in before}
    hidden = {row["id"]: row.get("nextMeeting") for row in after}
    assert shown[str(team_id)] is not None
    assert hidden[str(team_id)] is None
    assert made.status_code == 404, made.text
