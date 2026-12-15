"""Integration test: finalizing a protocol needs the gremium permission.

The global `protocol.finalize` is gone. A principal finalizes when it has the write
access to the meeting AND its gremium role holds `protocol.finalize`. The forced roles
`vorstand` and `manager` carry the key by default. A custom role with `session.manage`
but without the key can run the meeting and write the minutes, but gets 403 on
finalize. The `canFinalize` flag of the meeting tells the frontend the same.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.livevote.service import MeetingService
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.service import ProtocolService
from app.modules.teams.models import Team
from app.shared.errors import ForbiddenError
from app.shared.permissions import PERMISSION_SCOPE
from tests._support.teams_db import add_meeting_team, add_membership, gremium_role, principal_of

pytestmark = pytest.mark.integration


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _setup(session: AsyncSession) -> tuple[Team, Meeting, Protocol]:
    """Create a gremium with a team, a closed meeting and a draft protocol."""
    gremium = await add_meeting_team(session, name="StuPa", slug=f"g-{uuid.uuid4()}")
    await session.flush()
    meeting = Meeting(gremium_id=gremium.id, title="Sitzung", status="closed")
    session.add(meeting)
    await session.flush()
    protocol = Protocol(meeting_id=meeting.id, gremium_id=gremium.id, markdown="", status="draft")
    session.add(protocol)
    await session.commit()
    return gremium, meeting, protocol


async def _member(session: AsyncSession, gremium: Team, role: uuid.UUID) -> Principal:
    row = PrincipalRow(sub=f"s-{uuid.uuid4()}", display_name="M", email="m@x.de")
    session.add(row)
    await session.flush()
    await add_membership(session, row.id, role)
    await session.commit()
    return await principal_of(session, row.sub)


#: The roles of the old forced Gremium roles: all team rights, or a vote and the board.
_ROLE_PERMS: dict[str, tuple[str, ...]] = {
    "manager": tuple(k for k, scope in PERMISSION_SCOPE.items() if scope == "team"),
    "member": ("vote.cast", "todo.write"),
    "vorstand": tuple(k for k, scope in PERMISSION_SCOPE.items() if scope == "team"),
}


async def _forced(session: AsyncSession, gremium: Team, key: str) -> uuid.UUID:
    return await gremium_role(session, gremium.id, key, _ROLE_PERMS[key])


async def test_forced_manager_role_finalizes(session: AsyncSession) -> None:
    gremium, meeting, protocol = await _setup(session)
    manager = await _member(session, gremium, await _forced(session, gremium, "manager"))
    out = await MeetingService(session).get(meeting.id, manager)
    assert out.can_manage is True
    assert out.can_finalize is True
    await ProtocolService(session).authorize_finalize(protocol.id, manager)


async def test_forced_member_role_cannot_finalize(session: AsyncSession) -> None:
    gremium, meeting, protocol = await _setup(session)
    member = await _member(session, gremium, await _forced(session, gremium, "member"))
    out = await MeetingService(session).get(meeting.id, member)
    assert (out.can_write, out.can_finalize) == (False, False)
    with pytest.raises(ForbiddenError):
        await ProtocolService(session).authorize_finalize(protocol.id, member)


async def test_custom_session_manage_role_without_finalize_gets_403(
    session: AsyncSession,
) -> None:
    gremium, meeting, protocol = await _setup(session)
    role = await gremium_role(
        session, gremium.id, "sitzungsleitung", ("session.manage", "protocol.write")
    )
    chair = await _member(session, gremium, role)
    out = await MeetingService(session).get(meeting.id, chair)
    assert (out.can_manage, out.can_write, out.can_finalize) == (True, True, False)
    svc = ProtocolService(session)
    await svc.authorize_write(protocol.id, chair)
    with pytest.raises(ForbiddenError, match="protocol.finalize"):
        await svc.authorize_finalize(protocol.id, chair)


async def test_finalize_right_counts_only_in_its_own_gremium(session: AsyncSession) -> None:
    gremium, _, _ = await _setup(session)
    _, _, other_protocol = await _setup(session)
    board = await _member(session, gremium, await _forced(session, gremium, "vorstand"))
    with pytest.raises(ForbiddenError):
        await ProtocolService(session).authorize_finalize(other_protocol.id, board)
