"""Route dependencies that answer 404 while a feature of the team is off (spec 003534).

The dependency reads the team from the path of the request: ``gremium_id`` or ``team_id`` names it,
``meeting_id``, ``protocol_id``, ``vote_id`` and ``delegation_id`` lead to it through
their meeting or their Gremium. A route without one of these parameters is not checked
here; its list filters the teams itself (spec 003536). The answer is the same for each
person, also for a person with ``admin.teams``. A write to an archived team gets 409
``team_archived`` (spec 003568).
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Mapping
from typing import Annotated, Any

from fastapi import Depends
from fastapi.requests import HTTPConnection
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.modules.delegations.models import MeetingDelegation
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.teams.features import require_active, require_on
from app.modules.teams.members import canonical_team_id
from app.modules.voting.models import Vote

#: The methods that only read; each other method writes (spec 003568).
_READS = frozenset({"GET", "HEAD", "OPTIONS"})


def _uuid(params: Mapping[str, Any], name: str) -> uuid.UUID | None:
    raw = params.get(name)
    if raw is None:
        return None
    try:
        return uuid.UUID(str(raw))
    except ValueError:
        return None


async def _vote_team(session: AsyncSession, vote_id: uuid.UUID) -> uuid.UUID | None:
    row = (
        await session.execute(
            select(Meeting.gremium_id, Vote.eligible_group)
            .select_from(Vote)
            .outerjoin(Meeting, Meeting.id == Vote.meeting_id)
            .where(Vote.id == vote_id)
        )
    ).first()
    if row is None:
        return None
    if row[0] is not None:
        return row[0]
    try:
        return uuid.UUID(row[1])
    except (ValueError, TypeError):
        return None


async def team_of_path(session: AsyncSession, params: Mapping[str, Any]) -> uuid.UUID | None:
    """Return the team that the path parameters lead to, or None for no team."""
    for name in ("gremium_id", "team_id"):
        if (team := _uuid(params, name)) is not None:
            return await canonical_team_id(session, team)
    if (meeting := _uuid(params, "meeting_id")) is not None:
        return await session.scalar(select(Meeting.gremium_id).where(Meeting.id == meeting))
    if (protocol := _uuid(params, "protocol_id")) is not None:
        return await session.scalar(
            select(Meeting.gremium_id)
            .join(Protocol, Protocol.meeting_id == Meeting.id)
            .where(Protocol.id == protocol)
        )
    if (vote := _uuid(params, "vote_id")) is not None:
        return await _vote_team(session, vote)
    if (delegation := _uuid(params, "delegation_id")) is not None:
        return await session.scalar(
            select(Meeting.gremium_id)
            .join(MeetingDelegation, MeetingDelegation.meeting_id == Meeting.id)
            .where(MeetingDelegation.id == delegation)
        )
    return None


def require_feature(feature: str) -> Callable[..., Awaitable[None]]:
    """Give a route dependency: 404 while ``feature`` is off in the team of the path."""

    async def check(
        connection: HTTPConnection, session: Annotated[AsyncSession, Depends(get_session)]
    ) -> None:
        team = await team_of_path(session, connection.path_params)
        await require_on(session, team, feature)
        if connection.scope.get("method", "GET") not in _READS:
            await require_active(session, team)

    return check


#: The gate of the routes of the meetings of a team: meetings, agenda items, votes,
#: attendance, delegations and protocols.
MEETINGS_ON = Depends(require_feature("meetings"))
INFO_ON = Depends(require_feature("info"))


async def _canonical(
    team_id: uuid.UUID, session: Annotated[AsyncSession, Depends(get_session)]
) -> uuid.UUID:
    return await canonical_team_id(session, team_id)


#: The path parameter ``team_id``, with an old id of the own team of a Gremium read as
#: the id of the Gremium (spec 003525).
TeamId = Annotated[uuid.UUID, Depends(_canonical)]
