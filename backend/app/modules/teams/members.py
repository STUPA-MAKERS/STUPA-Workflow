"""Who is a member and who manages a team, read through the holder query.

A member of a team holds a role of the team by a membership that counts today (spec
003519). A role of the root team makes nobody a member of a different team (spec
003575). A sub-team does not add its members to the parent and the parent does not add
its members to the sub-team (spec 003530), so no read walks the tree.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Mapping
from dataclasses import dataclass
from typing import Protocol

from sqlalchemy import Select, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.teams import holders
from app.modules.teams.models import MEETING_TEAM_FEATURES, Team, TeamIdAlias, TeamMeetingSettings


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


async def view_team_ids(session: AsyncSession, principal: Account) -> frozenset[uuid.UUID]:
    """Return the teams where a role of the team gives the principal ``team.view``.

    The rights of a member that name no permission need it (spec 003708).
    """
    account = await holders.account_id_of_sub(session, principal.sub)
    if account is None:
        return frozenset()
    return await holders.team_ids_of_account(session, account, permission=holders.TEAM_VIEW)


async def read_team_name(session: AsyncSession, team_id: uuid.UUID | None) -> str | None:
    """Return the name of the team; none without a team or without a name."""
    if team_id is None:
        return None
    return await session.scalar(select(Team.name).where(Team.id == team_id))


async def team_names(
    session: AsyncSession, team_ids: Collection[uuid.UUID | None]
) -> Mapping[uuid.UUID, str]:
    """Return the name of each team of ``team_ids`` that exists."""
    ids = {tid for tid in team_ids if tid is not None}
    if not ids:
        return {}
    rows = await session.execute(select(Team.id, Team.name).where(Team.id.in_(ids)))
    return {row[0]: row[1] or "" for row in rows}


async def meeting_teams_of(
    session: AsyncSession, team_ids: Collection[uuid.UUID]
) -> Mapping[uuid.UUID, uuid.UUID]:
    """Map each team among ``team_ids`` that has meetings to itself (spec 003525)."""
    if not team_ids:
        return {}
    rows = await session.scalars(
        select(TeamMeetingSettings.team_id).where(TeamMeetingSettings.team_id.in_(team_ids))
    )
    return {tid: tid for tid in rows}


async def ensure_meeting_team(
    session: AsyncSession, team_id: uuid.UUID, name: str | None = None
) -> uuid.UUID:
    """Create a team with the features of a former Team and its meeting settings.

    The team takes the id ``team_id``. Each insert skips a conflict on the id, so two
    parallel calls create one team. The caller commits.
    """
    await session.execute(
        insert(Team)
        .values(id=team_id, name=name, features=list(MEETING_TEAM_FEATURES))
        .on_conflict_do_nothing(index_elements=["id"])
    )
    await ensure_meeting_settings(session, team_id)
    return team_id


async def ensure_meeting_settings(
    session: AsyncSession, team_id: uuid.UUID, start: Mapping[str, object] | None = None
) -> None:
    """Give a team its row of meeting settings when it has none (spec 003516).

    A new row takes the values of ``start`` (the meeting defaults, spec 000906) and the
    column defaults for the rest. A row that exists stays. The caller commits.
    """
    await session.execute(
        insert(TeamMeetingSettings)
        .values(team_id=team_id, **(start or {}))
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


@dataclass(frozen=True, slots=True)
class TeamSummary:
    """What a list shows of a team: the name, the features and the parent's name."""

    id: uuid.UUID
    name: str
    cd_variant_id: uuid.UUID | None
    parent_id: uuid.UUID | None
    parent_name: str | None
    features: tuple[str, ...] = ()
    is_root: bool = False
    archived: bool = False
    default_lang: str = "de"

    @property
    def has_meetings(self) -> bool:
        """Tell if the team has the feature ``meetings``."""
        return "meetings" in self.features


async def team_infos(
    session: AsyncSession,
    *,
    ids: Collection[uuid.UUID] | None = None,
    pattern: str | None = None,
) -> list[TeamSummary]:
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
            Team.cd_variant_id,
            Team.parent_id,
            parent.name,
            Team.features,
            Team.is_root,
            Team.archived_at,
            Team.default_lang,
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
        TeamSummary(
            tid,
            name or "",
            variant,
            pid,
            pname,
            tuple(features or ()),
            is_root,
            archived_at is not None,
            lang or "de",
        )
        for tid, name, variant, pid, pname, features, is_root, archived_at, lang in rows
    ]


async def canonical_team_id(session: AsyncSession, team_id: uuid.UUID) -> uuid.UUID:
    """Return the team of an old team id that the migration merged, else ``team_id``.

    A request with such an old id acts like a request with the id of the team
    (spec 003525).
    """
    found = await session.scalar(select(TeamIdAlias.team_id).where(TeamIdAlias.old_id == team_id))
    return team_id if found is None else found
