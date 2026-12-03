"""The delete of a meeting vote: a draft, a cancelled or a closed vote (spec 003140).

Every delete writes ``vote_delete``; a closed vote keeps its question, result and counts
in it (spec 003143). An open vote is still running (409 ``vote_not_deletable``), so its
agenda item stays. A final protocol keeps its votes (409 ``protocol_finalized``, spec
003142), and a draft loses the callout of the vote. A repeat that is not cancelled keeps
the vote it repeats (409 ``vote_has_successor``, spec 003144).
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.meetings.models import MeetingAgendaItem
from app.modules.meetings.protocol_models import Protocol, ProtocolVoteRef
from app.modules.protocol.service.snippets import _snippet, _vote_title
from app.modules.voting.models import Vote
from app.modules.voting.service import VotingService
from tests.integration.modules.livevote.conftest import ADMIN_SUB, CONFIG, audit_actions, seed

pytestmark = pytest.mark.integration


@pytest.mark.parametrize(
    ("meeting", "vote"),
    [
        ("planned", "draft"),
        ("live", "draft"),
        ("live", "cancelled"),
        ("live", "closed"),
        ("closed", "closed"),
        ("closed", "cancelled"),
    ],
)
async def test_delete_meeting_vote_is_audited(
    maker: async_sessionmaker[AsyncSession], api: FastAPI, meeting: str, vote: str
) -> None:
    s = await seed(maker, status=meeting, votes=(vote,))
    vote_id = s.vote_ids[vote]
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{vote_id}")
    assert resp.status_code == 200, resp.text
    assert resp.json()["votes"] == []
    async with maker() as session:
        assert await session.get(Vote, vote_id) is None
    [entry] = await audit_actions(maker, target_id=vote_id)
    assert entry.action == "vote_delete"
    assert entry.actor == ADMIN_SUB
    assert entry.data["meetingId"] == str(s.meeting_id)
    assert entry.data["agendaItemId"] == str(s.item_ids[0])
    assert entry.data["status"] == vote
    if vote == "closed":
        assert entry.data["result"] == "passed"
        assert entry.data["counts"] == {"yes": 0, "no": 0, "abstain": 0}
        assert "question" in entry.data
    else:
        assert "result" not in entry.data


@pytest.mark.parametrize("protocol", ["final", "rendering"])
async def test_delete_of_a_closed_vote_waits_for_a_draft_protocol(
    maker: async_sessionmaker[AsyncSession], api: FastAPI, protocol: str
) -> None:
    s = await seed(maker, status="closed", votes=("closed",), protocol=protocol)
    vote_id = s.vote_ids["closed"]
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{vote_id}")
    assert resp.status_code == 409, resp.text
    assert resp.json()["code"] == "protocol_finalized"
    async with maker() as session:
        assert await session.get(Vote, vote_id) is not None
    assert await audit_actions(maker, target_id=vote_id) == []


async def test_delete_of_a_closed_vote_removes_its_callout_from_a_draft(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    s = await seed(maker, status="closed", votes=("closed",), protocol="draft")
    vote_id = s.vote_ids["closed"]
    async with maker() as session:
        view = await VotingService(session).get(vote_id)
        callout = _snippet(view, "Beschlussfrage")
        item = await session.get(MeetingAgendaItem, s.item_ids[0])
        assert item is not None
        item.body = f"Vor dem Beschluss.\n\n{callout}\n\n> Ein Zitat bleibt.\n\nDanach."
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        embedded = _snippet(view, _vote_title(view.application_id, view.question))
        protocol.markdown = f"Vorwort\n\n{embedded}\n"
        await session.commit()
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{vote_id}")
    assert resp.status_code == 200, resp.text
    async with maker() as session:
        item = await session.get(MeetingAgendaItem, s.item_ids[0])
        assert item is not None
        assert item.body == "Vor dem Beschluss.\n\n> Ein Zitat bleibt.\n\nDanach."
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert protocol.markdown == "Vorwort"


async def test_delete_keeps_the_callout_of_another_vote_with_the_same_question(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    s = await seed(maker, status="closed", votes=("closed",), protocol="draft")
    first_id = s.vote_ids["closed"]
    async with maker() as session:
        second = Vote(
            meeting_id=s.meeting_id,
            agenda_item_id=s.item_ids[0],
            eligible_group=str(s.gremium_id),
            config=CONFIG,
            status="closed",
            attempt=1,
        )
        session.add(second)
        await session.flush()
        second_id = second.id
        voting = VotingService(session)
        first_view, second_view = await voting.get(first_id), await voting.get(second_id)
        first = _snippet(first_view, _vote_title(first_view.application_id, first_view.question))
        edited = _snippet(
            second_view, _vote_title(second_view.application_id, second_view.question)
        )
        edited += "\n> Von Hand ergänzt."
        assert first.split("\n", 1)[0] == edited.split("\n", 1)[0]
        session.add_all(
            [
                ProtocolVoteRef(protocol_id=s.protocol_id, vote_id=first_id),
                ProtocolVoteRef(protocol_id=s.protocol_id, vote_id=second_id),
            ]
        )
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        protocol.markdown = f"Vorwort\n\n{first}\n\n{edited}\n"
        await session.commit()
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{second_id}")
    assert resp.status_code == 200, resp.text
    async with maker() as session:
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert protocol.markdown == f"Vorwort\n\n{first}"


@pytest.mark.parametrize(("successor", "status"), [("draft", 409), ("cancelled", 200)])
async def test_a_repeat_keeps_the_vote_it_repeats(
    maker: async_sessionmaker[AsyncSession], api: FastAPI, successor: str, status: int
) -> None:
    s = await seed(maker, status="live", votes=("closed",))
    vote_id = s.vote_ids["closed"]
    async with maker() as session:
        session.add(
            Vote(
                meeting_id=s.meeting_id,
                agenda_item_id=s.item_ids[0],
                eligible_group=str(s.gremium_id),
                config=CONFIG,
                status=successor,
                repeat_of_id=vote_id,
                attempt=2,
            )
        )
        await session.commit()
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{vote_id}")
    assert resp.status_code == status, resp.text
    if status == 409:
        assert resp.json()["code"] == "vote_has_successor"


async def test_delete_of_an_unknown_vote_is_not_found(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    s = await seed(maker, status="live")
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{uuid.uuid4()}")
    assert resp.status_code == 404, resp.text


async def test_delete_open_meeting_vote_is_refused(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """Two deletes do not get around the delete rule: the vote stays, so the agenda item stays."""
    s = await seed(maker, status="live", votes=("open",))
    vote_id = s.vote_ids["open"]
    with TestClient(api) as client:
        resp = client.delete(f"/api/meetings/{s.meeting_id}/votes/{vote_id}")
        assert resp.status_code == 409, resp.text
        assert resp.json()["code"] == "vote_not_deletable"
        top = client.delete(f"/api/meetings/{s.meeting_id}/agenda/{s.item_ids[0]}")
    assert top.status_code == 409, top.text
    assert top.json()["code"] == "agenda_item_has_vote"
    async with maker() as session:
        assert await session.get(Vote, vote_id) is not None
        assert await session.get(MeetingAgendaItem, s.item_ids[0]) is not None
    assert await audit_actions(maker, target_id=vote_id) == []
