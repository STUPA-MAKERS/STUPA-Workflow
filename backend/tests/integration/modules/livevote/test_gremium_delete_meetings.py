"""A Gremium delete applies the rules of the meeting delete to its meetings, real Postgres.

The meeting row cascades with the Team, and the votes of a meeting only detach
(``vote.meeting_id`` SET NULL). Without the rules, a final protocol would go without
``meeting.delete_finalized``, an open vote would stay open without its meeting, and no
vote would get a ``vote_delete`` audit entry. The Gremium delete therefore runs the
meeting delete for each meeting first. A vote of the Gremium without a meeting stays,
but an open one refuses the delete.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.admin.service import ConfigService
from app.modules.auth.principal import Principal
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.teams.members import meeting_team
from app.modules.voting.models import SecretBallot, Vote, VotedMarker
from app.shared.errors import ForbiddenError
from tests.integration.modules.livevote.conftest import CONFIG, audit_actions, seed

pytestmark = pytest.mark.integration


async def _standalone_vote(
    maker: async_sessionmaker[AsyncSession], gremium_id: uuid.UUID, status: str
) -> uuid.UUID:
    """Write a vote of the Gremium without a meeting."""
    async with maker() as session:
        vote = Vote(
            application_id=None,
            meeting_id=None,
            eligible_group=str(gremium_id),
            config=CONFIG,
            status=status,
            result="passed" if status == "closed" else None,
        )
        session.add(vote)
        await session.commit()
        return vote.id


async def test_gremium_delete_deletes_meetings_and_keeps_votes_without_a_meeting(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    s = await seed(maker, status="closed", votes=("draft", "closed"), protocol="final")
    standalone = await _standalone_vote(maker, s.gremium_id, "closed")
    async with maker() as session:
        session.add(VotedMarker(vote_id=s.vote_ids["closed"], voter_sub="s1"))
        session.add(SecretBallot(vote_id=s.vote_ids["closed"], choice="yes"))
        await session.commit()

    with TestClient(api) as client:
        resp = client.delete(f"/api/admin/committees/{s.gremium_id}")
    assert resp.status_code == 204, resp.text

    async with maker() as session:
        assert await meeting_team(session, s.gremium_id) is None
        assert await session.get(Meeting, s.meeting_id) is None
        assert await session.get(Protocol, s.protocol_id) is None
        for vote_id in s.vote_ids.values():
            assert await session.get(Vote, vote_id) is None
        kept = await session.get(Vote, standalone)
        assert kept is not None
        assert kept.status == "closed"
        for model in (VotedMarker, SecretBallot):
            rows = await session.scalars(select(model).where(model.vote_id == s.vote_ids["closed"]))
            assert rows.all() == []

    [meeting_entry] = await audit_actions(maker, target_id=s.meeting_id)
    assert meeting_entry.action == "meeting_delete"
    assert meeting_entry.data["reason"] == "gremium_deleted"
    assert meeting_entry.data["finalizedProtocol"] is True
    assert sorted(meeting_entry.data["deletedVoteIds"]) == sorted(
        str(v) for v in s.vote_ids.values()
    )
    for vote_id in s.vote_ids.values():
        [entry] = await audit_actions(maker, target_id=vote_id)
        assert entry.action == "vote_delete"
        assert entry.data["reason"] == "meeting_deleted"
    assert await audit_actions(maker, target_id=standalone) == []
    [gremium_entry] = await audit_actions(maker, target_id=s.gremium_id)
    assert gremium_entry.action == "config_change"


@pytest.mark.parametrize("where", ["meeting", "standalone"])
async def test_gremium_delete_with_an_open_vote_is_refused(
    maker: async_sessionmaker[AsyncSession], api: FastAPI, where: str
) -> None:
    """An open vote, in a meeting or without one, stops the delete; nothing changes."""
    s = await seed(maker, status="live", votes=("open",) if where == "meeting" else ("draft",))
    if where == "standalone":
        await _standalone_vote(maker, s.gremium_id, "open")

    with TestClient(api) as client:
        resp = client.delete(f"/api/admin/committees/{s.gremium_id}")
    assert resp.status_code == 409, resp.text
    assert resp.headers["content-type"] == "application/problem+json"
    assert resp.json()["code"] == "open_vote"

    async with maker() as session:
        assert await meeting_team(session, s.gremium_id) is not None
        assert await session.get(Meeting, s.meeting_id) is not None
        for vote_id in s.vote_ids.values():
            assert await session.get(Vote, vote_id) is not None
    assert await audit_actions(maker, target_id=s.meeting_id) == []
    assert await audit_actions(maker, target_id=s.gremium_id) == []


async def test_gremium_delete_with_a_final_protocol_needs_the_permission(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """``admin.teams`` alone does not delete a final protocol.

    A draft protocol needs no further right.
    """
    s = await seed(maker, status="closed", votes=("closed",), protocol="final")
    gremien_admin = Principal(sub="gremien-admin", permissions={"admin.teams"})
    async with maker() as session:
        with pytest.raises(ForbiddenError, match="delete_finalized") as err:
            await ConfigService(session).delete_gremium(s.gremium_id, gremien_admin)
    assert err.value.code == "meeting_finalized"

    async with maker() as session:
        assert await meeting_team(session, s.gremium_id) is not None
        assert await session.get(Meeting, s.meeting_id) is not None
        assert await session.get(Vote, s.vote_ids["closed"]) is not None
    assert await audit_actions(maker, target_id=s.meeting_id) == []

    draft = await seed(maker, status="closed", votes=("closed",), protocol="draft")
    async with maker() as session:
        await ConfigService(session).delete_gremium(draft.gremium_id, gremien_admin)
    async with maker() as session:
        assert await meeting_team(session, draft.gremium_id) is None
        assert await session.get(Vote, draft.vote_ids["closed"]) is None


async def test_gremium_delete_removes_the_files_of_its_to_do_comments(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """The board cascade drops the rows; the delete removes the objects with them."""
    from app.modules.auth.models import Principal as PrincipalRow
    from app.modules.files.models import Attachment
    from app.modules.teams.members import ensure_gremium_team
    from app.modules.todos.boards import ensure_team_board
    from app.modules.todos.models import TodoBoard, TodoCard, TodoColumn, TodoComment
    from tests._support.memory_storage import MemoryStorage

    s = await seed(maker, status="closed")
    storage = MemoryStorage()
    key = f"attachments/{uuid.uuid4()}/beleg.pdf"
    await storage.put(key, b"data", "application/pdf")
    async with maker() as session:
        gremium = await meeting_team(session, s.gremium_id)
        assert gremium is not None
        team_id = await ensure_gremium_team(session, s.gremium_id, gremium.name)
        await ensure_team_board(session, team_id, "G")
        author = PrincipalRow(sub=f"a-{uuid.uuid4().hex[:8]}", display_name="A")
        session.add(author)
        await session.flush()
        board = await session.scalar(select(TodoBoard.id).where(TodoBoard.team_id == team_id))
        column = await session.scalar(select(TodoColumn.id).where(TodoColumn.board_id == board))
        assert board is not None and column is not None
        card = TodoCard(
            id=uuid.uuid4(),
            board_id=board,
            column_id=column,
            rank="m",
            title="Karte",
            created_by=author.id,
        )
        session.add(card)
        await session.flush()
        comment = TodoComment(id=uuid.uuid4(), card_id=card.id, author_id=author.id, body="b")
        session.add(comment)
        await session.flush()
        attachment = Attachment(
            id=uuid.uuid4(),
            todo_comment_id=comment.id,
            filename="beleg.pdf",
            mime="application/pdf",
            size=4,
            storage_key=key,
            scanned=True,
            scan_result="clean",
        )
        session.add(attachment)
        await session.commit()

    admin = Principal(sub="gremien-admin", permissions={"admin.teams"})
    async with maker() as session:
        await ConfigService(session, storage=storage).delete_gremium(s.gremium_id, admin)

    assert key not in storage.blobs
    async with maker() as session:
        assert await session.get(Attachment, attachment.id) is None
    [entry] = await audit_actions(maker, target_id=attachment.id)
    assert entry.action == "attachment_delete"
    assert entry.actor == "gremien-admin"
