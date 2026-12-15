"""Who is a member and who manages a team, read through the holder query.

A member of a team holds a role of the team by a membership that counts today (spec
003519). A role of the root team makes nobody a member of a different team (spec
003575). A sub-team does not add its members to the parent and the parent does not add
its members to the sub-team (spec 003064), so no read walks the tree.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import ColumnElement, Select, case, exists, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.teams import holders
from app.modules.teams.models import GREMIUM_FEATURES, Team, TeamIdAlias, TeamMeetingSettings

#: The team permission that manages a team (spec 003541).
TEAM_MANAGE = "team.manage"
#: The organisation permission that creates a team without a parent.
TEAM_CREATE = "team.create"


class Account(Protocol):
    """What the reads of this module need of a principal."""

    @property
    def sub(self) -> str:
        """The subject of the account."""
        ...

    def team_ids_with(self, perm: str) -> frozenset[uuid.UUID]:
        """The teams where an own role of the team holds ``perm``."""
        ...


def member_ids_stmt(team_ids: Collection[uuid.UUID]) -> Select[uuid.UUID]:
    """Select the active accounts that are members of one of ``team_ids`` today."""
    return holders.member_ids_stmt(team_ids)


async def member_ids(session: AsyncSession, team_ids: Collection[uuid.UUID]) -> set[uuid.UUID]:
    """Return the ids of the active members of ``team_ids``."""
    return await holders.member_ids(session, team_ids)


async def team_ids_of_account(session: AsyncSession, account_id: uuid.UUID) -> frozenset[uuid.UUID]:
    """Return the teams of which the account is a member today."""
    return await holders.team_ids_of_account(session, account_id)


async def member_team_ids(session: AsyncSession, principal: Account) -> frozenset[uuid.UUID]:
    """Return the teams of the principal; empty for an inactive or merged account."""
    account = await holders.account_id_of_sub(session, principal.sub)
    return frozenset() if account is None else await team_ids_of_account(session, account)


async def managed_team_ids(session: AsyncSession, principal: Account) -> frozenset[uuid.UUID]:
    """Return the teams where an own role of the team holds ``team.manage``.

    A role of the root team with ``team.manage`` acts in each team; the caller checks
    it with ``Principal.has``. The OAuth scope cap applies through ``team_ids_with``.
    """
    del session
    return principal.team_ids_with(TEAM_MANAGE)


def team_name() -> Select[uuid.UUID, str | None]:
    """Select the id and the name of every team."""
    return select(Team.id, Team.name)


async def team_names(
    session: AsyncSession, team_ids: Collection[uuid.UUID]
) -> Mapping[uuid.UUID, str]:
    """Return the name of each team of ``team_ids`` that exists."""
    if not team_ids:
        return {}
    rows = await session.execute(team_name().where(Team.id.in_(team_ids)))
    return {row[0]: row[1] or "" for row in rows}


async def gremien_of_teams(
    session: AsyncSession, team_ids: Collection[uuid.UUID]
) -> Mapping[uuid.UUID, uuid.UUID]:
    """Return the Gremium of each team among ``team_ids`` that has meetings."""
    if not team_ids:
        return {}
    rows = await session.scalars(
        select(TeamMeetingSettings.team_id).where(TeamMeetingSettings.team_id.in_(team_ids))
    )
    return {tid: tid for tid in rows}


async def teams_of_gremien(
    session: AsyncSession, gremium_ids: Collection[uuid.UUID]
) -> Mapping[uuid.UUID, uuid.UUID]:
    """Return the team of each Gremium among ``gremium_ids`` (the same id, spec 003525)."""
    if not gremium_ids:
        return {}
    rows = await session.scalars(
        select(TeamMeetingSettings.team_id).where(TeamMeetingSettings.team_id.in_(gremium_ids))
    )
    return {gid: gid for gid in rows}


async def ensure_gremium_team(
    session: AsyncSession, gremium_id: uuid.UUID, name: str | None = None
) -> uuid.UUID:
    """Create a team with the features of a former Gremium and its meeting settings.

    The team takes the id ``gremium_id``. Each insert skips a conflict on the id, so two
    parallel calls create one team. The caller commits.
    """
    await session.execute(
        insert(Team)
        .values(id=gremium_id, name=name, features=list(GREMIUM_FEATURES))
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await ensure_meeting_settings(session, gremium_id)
    return gremium_id


async def ensure_meeting_settings(session: AsyncSession, team_id: uuid.UUID) -> None:
    """Give a team its row of meeting settings when it has none (spec 003516).

    The row keeps the defaults. The caller commits.
    """
    await session.execute(
        insert(TeamMeetingSettings)
        .values(team_id=team_id)
        .on_conflict_do_nothing(index_elements=["team_id"])
    )


async def meeting_team(session: AsyncSession, team_id: uuid.UUID) -> Team | None:
    """Return the team ``team_id`` when it has meeting settings (spec 003516), else None."""
    return await session.scalar(
        select(Team)
        .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
        .where(Team.id == team_id)
    )


async def meeting_settings(session: AsyncSession, team_id: uuid.UUID) -> TeamMeetingSettings:
    """Return the meeting settings of ``team_id``; a team without them gets the defaults."""
    row = await session.get(TeamMeetingSettings, team_id)
    return row if row is not None else TeamMeetingSettings(team_id=team_id)


def meeting_team_id() -> ColumnElement[uuid.UUID | None]:
    """The id of a team that has meeting settings, else NULL: the former Gremium id."""
    has = exists().where(TeamMeetingSettings.team_id == Team.id)
    return case((has, Team.id), else_=None)


@dataclass(frozen=True, slots=True)
class TeamInfo:
    """What a list shows of a team: the name, its Gremium and its parent's name."""

    id: uuid.UUID
    name: str
    gremium_id: uuid.UUID | None
    cd_variant_id: uuid.UUID | None
    parent_id: uuid.UUID | None
    parent_name: str | None
    features: tuple[str, ...] = ()
    is_root: bool = False
    archived: bool = False
    slug: str = ""


async def team_infos(
    session: AsyncSession,
    *,
    ids: Collection[uuid.UUID] | None = None,
    pattern: str | None = None,
) -> list[TeamInfo]:
    """Return the teams of ``ids`` (every team for None), by name.

    ``pattern`` is an ``ILIKE`` pattern on the name, escaped by ``escape_like``.
    """
    if ids is not None and not ids:
        return []
    parent = aliased(Team)
    stmt = (
        select(
            Team.id,
            Team.name,
            meeting_team_id(),
            Team.cd_variant_id,
            Team.parent_id,
            parent.name,
            Team.features,
            Team.is_root,
            Team.archived_at,
            Team.slug,
        )
        .outerjoin(parent, parent.id == Team.parent_id)
        .where(
            *((Team.id.in_(ids),) if ids is not None else ()),
            *((Team.name.ilike(pattern, escape="\\"),) if pattern is not None else ()),
        )
        .order_by(Team.name, Team.id)
    )
    rows = (await session.execute(stmt)).tuples().all()
    return [
        TeamInfo(
            tid,
            name or "",
            gid,
            variant,
            pid,
            pname,
            tuple(features or ()),
            is_root,
            archived_at is not None,
            slug or "",
        )
        for tid, name, gid, variant, pid, pname, features, is_root, archived_at, slug in rows
    ]


async def canonical_team_id(session: AsyncSession, team_id: uuid.UUID) -> uuid.UUID:
    """Return the team of an old id of the own team of a Team, else ``team_id``.

    A request with such an old id acts like a request with the id of the Team
    (spec 003525).
    """
    found = await session.scalar(select(TeamIdAlias.team_id).where(TeamIdAlias.old_id == team_id))
    return team_id if found is None else found
