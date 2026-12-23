"""The features of a team: which parts a team uses (spec 003515).

A feature that is off keeps its data (spec 003516). Each route of the feature answers
404 to each person (spec 003534), and no list, search, graph or public page shows its
data (spec 003536). ``on_clause`` filters a query, ``require_on`` guards one team.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection

from sqlalchemy import ColumnElement, any_, literal, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.modules.teams.models import TEAM_FEATURES, Team
from app.shared.errors import ConflictError, NotFoundError

MEETINGS = "meetings"
SUBSTITUTES = "substitutes"
BOARD = "board"
INFO = "info"
CALENDAR = "calendar"

type _TeamColumn = ColumnElement[uuid.UUID | None] | InstrumentedAttribute[uuid.UUID | None]


def has_feature(feature: str) -> ColumnElement[bool]:
    """The condition: the feature is on in the team of the row of ``Team``."""
    assert feature in TEAM_FEATURES
    return literal(feature) == any_(Team.features)


def on_clause(team_id: _TeamColumn, feature: str) -> ColumnElement[bool]:
    """The condition: ``team_id`` names a team whose ``feature`` is on.

    A row without a team (``team_id`` is NULL) does not pass; the caller adds such rows
    with ``or_`` when it shows them.
    """
    return team_id.in_(select(Team.id).where(has_feature(feature)))


async def with_feature(
    session: AsyncSession, team_ids: Collection[uuid.UUID], feature: str
) -> frozenset[uuid.UUID]:
    """Return the teams of ``team_ids`` whose ``feature`` is on."""
    if not team_ids:
        return frozenset()
    rows = await session.scalars(select(Team.id).where(Team.id.in_(team_ids), has_feature(feature)))
    return frozenset(rows.all())


async def is_on(session: AsyncSession, team_id: uuid.UUID, feature: str) -> bool:
    """Tell if ``feature`` is on in the team ``team_id``; False for a team that is gone."""
    found = await session.scalar(select(Team.id).where(Team.id == team_id, has_feature(feature)))
    return found is not None


async def require_on(session: AsyncSession, team_id: uuid.UUID | None, feature: str) -> None:
    """Answer 404 when ``feature`` is off in the team ``team_id`` (spec 003534).

    A ``team_id`` of None names no team, so nothing is checked.

    Raises:
        NotFoundError: The feature is off, also for a person with ``org.admin.team.manage``.
    """
    if team_id is not None and not await is_on(session, team_id, feature):
        raise NotFoundError(f"the team has no {feature}")


async def require_active(session: AsyncSession, team_id: uuid.UUID | None) -> None:
    """Answer 409 ``team_archived`` for a write to an archived team (spec 003568).

    Raises:
        ConflictError: The team is archived.
    """
    if team_id is None:
        return
    archived = await session.scalar(
        select(Team.id).where(Team.id == team_id, Team.archived_at.is_not(None))
    )
    if archived is not None:
        raise ConflictError("The team is archived.", code="team_archived")
