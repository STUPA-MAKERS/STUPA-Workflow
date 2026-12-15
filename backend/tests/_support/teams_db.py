"""Rows of the organisation model for integration tests (spec 003513).

A test gives a person a role in a team with these helpers instead of the tables of the
old model. A Gremium has a team with its own id (spec 003514); ``gremium_role`` makes
that team when it is missing. A membership starts on 2000-01-01 by default, so that it
counts for every date of a test.
"""

from __future__ import annotations

import uuid
from collections.abc import Iterable
from datetime import date

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams.holders import root_team_id
from app.modules.teams.members import ensure_gremium_team
from app.modules.teams.models import Membership, MembershipRepresents, Role, RolePermission, Team

#: The first day of a membership that a test makes.
SINCE = date(2000, 1, 1)


async def team_role(
    session: AsyncSession,
    team_id: uuid.UUID,
    key: str,
    permissions: Iterable[str] = (),
    *,
    name: str | None = None,
    holder_limit: int | None = None,
) -> uuid.UUID:
    """Return the role ``key`` of a team, made when missing, with ``permissions`` added."""
    role_id = await session.scalar(select(Role.id).where(Role.team_id == team_id, Role.key == key))
    if role_id is None:
        role = Role(
            team_id=team_id,
            key=key,
            name_i18n={"de": name or key, "en": name or key},
            source="manual",
            holder_limit=holder_limit,
        )
        session.add(role)
        await session.flush()
        role_id = role.id
    for perm in permissions:
        await session.execute(
            insert(RolePermission).values(role_id=role_id, permission=perm).on_conflict_do_nothing()
        )
    return role_id


async def gremium_role(
    session: AsyncSession,
    gremium_id: uuid.UUID,
    key: str,
    permissions: Iterable[str] = (),
    *,
    name: str | None = None,
) -> uuid.UUID:
    """Return the role ``key`` of the team of a Gremium; make the team when missing."""
    await ensure_gremium_team(session, gremium_id)
    return await team_role(session, gremium_id, key, permissions, name=name)


async def root_role(session: AsyncSession, key: str) -> uuid.UUID:
    """Return the id of the role ``key`` of the root team (``admin``, ``member``)."""
    root = await root_team_id(session)
    assert root is not None
    role_id = await session.scalar(select(Role.id).where(Role.team_id == root, Role.key == key))
    assert role_id is not None, key
    return role_id


async def add_membership(
    session: AsyncSession,
    principal_id: uuid.UUID,
    role_id: uuid.UUID,
    *,
    valid_from: date = SINCE,
    valid_until: date | None = None,
    source: str = "manual",
    granted_by: str = "test",
) -> uuid.UUID:
    """Give a person a role for a term."""
    row = Membership(
        principal_id=principal_id,
        role_id=role_id,
        valid_from=valid_from,
        valid_until=valid_until,
        source=source,
        granted_by=granted_by,
    )
    session.add(row)
    await session.flush()
    return row.id


async def add_member(
    session: AsyncSession,
    gremium_id: uuid.UUID,
    principal_id: uuid.UUID,
    permissions: Iterable[str] = ("vote.cast",),
    *,
    key: str = "member",
    valid_from: date = SINCE,
    valid_until: date | None = None,
) -> uuid.UUID:
    """Give a person the role ``key`` of a Gremium team; return the membership id."""
    role_id = await gremium_role(session, gremium_id, key, permissions)
    return await add_membership(
        session, principal_id, role_id, valid_from=valid_from, valid_until=valid_until
    )


async def add_substitute(
    session: AsyncSession,
    gremium_id: uuid.UUID,
    principal_id: uuid.UUID,
    represents: Iterable[uuid.UUID] = (),
    *,
    granted_by: str = "test",
) -> uuid.UUID:
    """Make a person a substitute of a Gremium team (spec 003524).

    The team gets the feature ``substitutes``; ``represents`` lists the represented
    members, empty for all.
    """
    await ensure_gremium_team(session, gremium_id)
    await session.execute(
        update(Team)
        .where(Team.id == gremium_id)
        .values(features=Team.features + ["substitutes"])
        .where(~Team.features.any("substitutes"))
    )
    role_id = await gremium_role(session, gremium_id, "substitute", ("delegation.substitute",))
    membership_id = await add_membership(session, principal_id, role_id, granted_by=granted_by)
    for member in represents:
        session.add(MembershipRepresents(membership_id=membership_id, principal_id=member))
    await session.flush()
    return membership_id


async def drop_memberships(
    session: AsyncSession, principal_id: uuid.UUID, team_id: uuid.UUID | None = None
) -> None:
    """Delete the memberships of a person, in one team or in all teams."""
    stmt = delete(Membership).where(Membership.principal_id == principal_id)
    if team_id is not None:
        stmt = stmt.where(Membership.role_id.in_(select(Role.id).where(Role.team_id == team_id)))
    await session.execute(stmt)


async def give_root_role(
    session: AsyncSession, principal_id: uuid.UUID, key: str, permissions: Iterable[str]
) -> uuid.UUID:
    """Give a person the role ``key`` of the root team with ``permissions``."""
    root = await root_team_id(session)
    assert root is not None
    return await add_membership(
        session, principal_id, await team_role(session, root, key, permissions)
    )
