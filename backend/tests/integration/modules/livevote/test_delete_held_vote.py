"""The delete of a closed application vote moves the application back (spec 003141).

The application goes back into the vote state that the branch of the vote left, with
the note ``vote:deleted``, while it still sits in the state that the branch entered. An
application that moved on keeps its state, and the delete still goes ahead.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.applications.models import Application, StatusEvent
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.livevote.broker import InMemoryBroker
from app.modules.livevote.service import BrokerPublisher
from app.modules.meetings.models import Meeting, MeetingAgendaItem
from app.modules.meetings.publisher import get_meeting_publisher
from app.modules.voting.models import Vote
from tests.integration.modules.livevote.conftest import ADMIN_SUB
from tests.integration.modules.voting.vote_support import seed_vote_flow

pytestmark = pytest.mark.integration


@pytest.fixture
def app_api(api: FastAPI) -> FastAPI:
    """The app of ``api`` with the vote close publishing to an in-memory broker."""
    api.dependency_overrides[get_meeting_publisher] = lambda: BrokerPublisher(InMemoryBroker())
    return api


async def _closed_vote(
    maker: async_sessionmaker[AsyncSession], client: TestClient
) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID, dict[str, uuid.UUID]]:
    """Close the vote of an application in a live meeting; return meeting, vote, app, states."""
    async with maker() as session:
        flow = await seed_vote_flow(session)
        row = (
            await session.execute(select(PrincipalRow).where(PrincipalRow.sub == ADMIN_SUB))
        ).scalar_one_or_none()
        if row is None:
            row = PrincipalRow(sub=ADMIN_SUB, display_name="Admin", email="admin@x.de")
            session.add(row)
            await session.flush()
        meeting = Meeting(
            gremium_id=flow.gremium_id, title="Sitzung", status="live", protokollant_id=row.id
        )
        session.add(meeting)
        await session.flush()
        item = MeetingAgendaItem(meeting_id=meeting.id, application_id=flow.app_id, position=0)
        session.add(item)
        await session.commit()
        meeting_id, item_id = meeting.id, item.id
    [vote] = client.post(
        f"/api/meetings/{meeting_id}/votes", json={"agendaItemId": str(item_id)}
    ).json()["votes"]
    closed = client.post(f"/api/votes/{vote['id']}/close")
    assert closed.status_code == 200, closed.text
    assert closed.json()["branchFired"] is True
    return meeting_id, uuid.UUID(vote["id"]), flow.app_id, flow.states


async def _state(maker: async_sessionmaker[AsyncSession], app_id: uuid.UUID) -> uuid.UUID | None:
    async with maker() as session:
        app = await session.get(Application, app_id)
        assert app is not None
        return app.current_state_id


async def test_the_delete_moves_the_application_back_into_the_vote_state(
    maker: async_sessionmaker[AsyncSession], app_api: FastAPI
) -> None:
    with TestClient(app_api) as client:
        meeting_id, vote_id, app_id, states = await _closed_vote(maker, client)
        assert await _state(maker, app_id) == states["rejected"]
        resp = client.delete(f"/api/meetings/{meeting_id}/votes/{vote_id}")
    assert resp.status_code == 200, resp.text
    assert await _state(maker, app_id) == states["voting"]
    async with maker() as session:
        assert await session.get(Vote, vote_id) is None
        events = (
            (
                await session.execute(
                    select(StatusEvent)
                    .where(StatusEvent.application_id == app_id)
                    .order_by(StatusEvent.at)
                )
            )
            .scalars()
            .all()
        )
    assert events[-1].note == "vote:deleted"
    assert events[-1].from_state_id == states["rejected"]
    assert events[-2].vote_id is None


async def test_an_application_that_moved_on_keeps_its_state(
    maker: async_sessionmaker[AsyncSession], app_api: FastAPI
) -> None:
    with TestClient(app_api) as client:
        meeting_id, vote_id, app_id, states = await _closed_vote(maker, client)
        async with maker() as session:
            app = await session.get(Application, app_id)
            assert app is not None
            app.current_state_id = states["review"]
            await session.commit()
        resp = client.delete(f"/api/meetings/{meeting_id}/votes/{vote_id}")
    assert resp.status_code == 200, resp.text
    assert await _state(maker, app_id) == states["review"]
    async with maker() as session:
        assert await session.get(Vote, vote_id) is None
