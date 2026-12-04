"""The protocol step of a vote delete, called on the service (spec 003142).

A closed vote leaves the text of its agenda item and the protocol text while the
protocol is a draft. A final protocol refuses (409 ``protocol_finalized``). A vote that
is not closed has no callout, so nothing changes.
"""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.meetings.models import MeetingAgendaItem
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.service import ProtocolService
from app.modules.protocol.service.snippets import _snippet, _vote_title
from app.modules.voting.models import Vote
from app.modules.voting.service import VotingService
from app.shared.errors import ConflictError
from tests.integration.modules.livevote.conftest import seed

pytestmark = pytest.mark.integration


async def test_a_closed_vote_leaves_the_item_text_and_the_protocol_text(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    s = await seed(maker, status="closed", votes=("closed",), protocol="draft")
    vote_id = s.vote_ids["closed"]
    async with maker() as session:
        view = await VotingService(session).get(vote_id)
        item = await session.get(MeetingAgendaItem, s.item_ids[0])
        protocol = await session.get(Protocol, s.protocol_id)
        assert item is not None
        assert protocol is not None
        item.body = f"Vorher.\n\n{_snippet(view, 'Beschlussfrage')}\n\nNachher."
        title = _vote_title(view.application_id, view.question)
        protocol.markdown = f"Vorwort\n\n{_snippet(view, title)}\n"
        await session.commit()
    async with maker() as session:
        vote = await session.get(Vote, vote_id)
        assert vote is not None
        await ProtocolService(session).drop_vote_callout(s.meeting_id, vote)
        await session.commit()
    async with maker() as session:
        item = await session.get(MeetingAgendaItem, s.item_ids[0])
        protocol = await session.get(Protocol, s.protocol_id)
        assert item is not None
        assert protocol is not None
        assert item.body == "Vorher.\n\nNachher."
        assert protocol.markdown == "Vorwort"


async def test_a_closed_vote_without_texts_changes_nothing(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    s = await seed(maker, status="closed", votes=("closed",))
    async with maker() as session:
        vote = await session.get(Vote, s.vote_ids["closed"])
        assert vote is not None
        vote.agenda_item_id = None
        await ProtocolService(session).drop_vote_callout(s.meeting_id, vote)


@pytest.mark.parametrize("status", ["final", "rendering"])
async def test_a_final_protocol_refuses(
    maker: async_sessionmaker[AsyncSession], status: str
) -> None:
    s = await seed(maker, status="closed", votes=("closed",), protocol=status)
    async with maker() as session:
        vote = await session.get(Vote, s.vote_ids["closed"])
        assert vote is not None
        with pytest.raises(ConflictError) as err:
            await ProtocolService(session).drop_vote_callout(s.meeting_id, vote)
    assert err.value.code == "protocol_finalized"


async def test_a_vote_that_is_not_closed_changes_nothing(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    s = await seed(maker, status="closed", votes=("cancelled",), protocol="final")
    async with maker() as session:
        vote = await session.get(Vote, s.vote_ids["cancelled"])
        assert vote is not None
        await ProtocolService(session).drop_vote_callout(s.meeting_id, vote)
