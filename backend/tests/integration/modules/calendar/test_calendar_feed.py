"""Integration (real Postgres, testcontainers): the calendar feed.

These tests run against the migrated schema. They prove:
* `calendar_token` rotates. `principal_by_calendar_token` and `get_calendar_token`
  resolve it back.
* `member_meetings` returns **only** dated meetings of the Teams the principal belongs
  to. A meeting of another Team and a meeting without a date drop out. This is a real
  SQL join.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import date as _date
from datetime import time as _time

import pytest
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.calendar import service
from app.modules.meetings.models import Meeting
from app.modules.teams.models import Team
from tests._support.teams_db import (
    add_meeting_team,
    add_membership,
    meeting_team_role,
    team_role,
)

pytestmark = pytest.mark.integration


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _member_of(session: AsyncSession, team: Team) -> PrincipalRow:
    p = PrincipalRow(sub=f"s-{uuid.uuid4()}", display_name="Max", email="m@x.de")
    session.add(p)
    await session.flush()
    role = await meeting_team_role(session, team.id, f"r-{uuid.uuid4()}")
    await session.flush()
    await add_membership(session, p.id, role)
    await session.flush()
    return p


async def test_calendar_token_round_trip(session: AsyncSession) -> None:
    """Round-trip the calendar token.

    An unknown token gives None. An inactive principal blocks the feed, so nothing leaks and
    the endpoint answers 404.
    """
    team = await add_meeting_team(session, name="StuPa")
    await session.flush()
    member = await _member_of(session, team)
    await session.commit()

    token = await service.rotate_calendar_token(session, member.sub)
    await session.commit()
    assert token

    assert await service.get_calendar_token(session, member.sub) == token
    resolved = await service.principal_by_calendar_token(session, token)
    assert resolved is not None and resolved.sub == member.sub
    assert await service.principal_by_calendar_token(session, "nope") is None
    resolved.active = False
    await session.flush()
    assert await service.principal_by_calendar_token(session, token) is None


async def test_member_meetings_filters(session: AsyncSession) -> None:
    """Filter the meetings of a member.

    A meeting without a date and a meeting of another Team drop out.
    """
    home = await add_meeting_team(session, name="StuPa")
    other = await add_meeting_team(session, name="AStA")
    await session.flush()
    member = await _member_of(session, home)
    session.add_all(
        [
            Meeting(
                team_id=home.id,
                title="GV",
                date=_date(2026, 7, 1),
                start_time=_time(18, 0),
                status="planned",
            ),
            Meeting(team_id=home.id, title="ohne Datum", status="planned"),
            Meeting(
                team_id=other.id,
                title="fremd",
                date=_date(2026, 7, 2),
                status="planned",
            ),
        ]
    )
    await session.commit()

    pairs = await service.member_meetings(session, member.sub)
    assert [(m.title, name) for m, name in pairs] == [("GV", "StuPa")]


async def test_member_meetings_need_the_meeting_read(session: AsyncSession) -> None:
    """(spec 003576): a member without ``team.meeting.view`` gets no meeting of the team."""
    home = await add_meeting_team(session, name="StuPa")
    await session.flush()
    person = PrincipalRow(sub=f"s-{uuid.uuid4()}", display_name="Nora", email="n@x.de")
    session.add(person)
    session.add(Meeting(team_id=home.id, title="GV", date=_date(2026, 7, 1), status="planned"))
    await session.flush()
    await add_membership(session, person.id, await team_role(session, home.id, "blind"))
    await session.commit()

    assert await service.member_meetings(session, person.sub) == []
