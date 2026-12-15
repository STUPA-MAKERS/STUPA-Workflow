"""Rows of the organisation model for integration tests (spec 003513).

A test gives a person a role in a team with these helpers instead of the tables of the
old model. A Gremium has a team with its own id (spec 003514); ``gremium_role`` makes
that team when it is missing. A membership starts on 2000-01-01 by default, so that it
counts for every date of a test.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Iterable
from dataclasses import replace
from datetime import UTC, date, datetime

from sqlalchemy import all_, delete, literal, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import DbSession
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.auth.rbac import resolve_principal
from app.modules.teams.holders import root_team_id
from app.modules.teams.members import ensure_gremium_team
from app.modules.teams.models import (
    GREMIUM_FEATURES,
    Membership,
    MembershipRepresents,
    Role,
    RolePermission,
    Team,
    TeamMeetingSettings,
)

#: The reads that the migration gives each role of the team of a Gremium (spec 003562).
GREMIUM_ROLE_READS = ("team.view", "meeting.view", "todo.read")

#: The first day of a membership that a test makes.
SINCE = date(2000, 1, 1)


async def _gremium_team(session: AsyncSession, gremium_id: uuid.UUID) -> None:
    team = await session.get(Team, gremium_id)
    await ensure_gremium_team(session, gremium_id, team.name if team else None)


async def add_meeting_team(
    session: AsyncSession, *, name: str, slug: str | None = None, **settings: object
) -> Team:
    """Add a team with the features of the meetings and its meeting settings."""
    team = Team(
        name=name,
        slug=slug if slug is not None else f"t-{uuid.uuid4().hex[:12]}",
        features=list(GREMIUM_FEATURES),
    )
    session.add(team)
    await session.flush()
    session.add(TeamMeetingSettings(team_id=team.id, **settings))
    await session.flush()
    return team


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
    """Return the role ``key`` of the team of a Gremium; make the team when missing.

    The team gets the name and the slug of the Team, as the admin service gives them.
    Each role also gets ``team.view``, ``meeting.view`` and ``todo.read``, as the
    migration gives them to each role of the team of a Gremium (spec 003562).
    """
    await _gremium_team(session, gremium_id)
    return await team_role(session, gremium_id, key, (*GREMIUM_ROLE_READS, *permissions), name=name)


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
    await _gremium_team(session, gremium_id)
    await session.execute(
        update(Team)
        .where(Team.id == gremium_id)
        .values(features=Team.features + ["substitutes"])
        .where(literal("substitutes") != all_(Team.features))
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


async def principal_of(
    session: AsyncSession,
    sub: str,
    *,
    permissions: Iterable[str] = (),
    scope: frozenset[str] | None = None,
) -> Principal:
    """Resolve the principal of ``sub`` as the login does, with its roles in each team.

    ``permissions`` adds rights of the root team; ``scope`` caps them as a token does. A
    sub without an account gives a principal with ``permissions`` only.
    """
    row = await session.scalar(select(PrincipalRow).where(PrincipalRow.sub == sub))
    base = (
        await resolve_principal(session, row, datetime.now(UTC))
        if row is not None
        else Principal(sub=sub)
    )
    return replace(
        base, permissions=set(base.permissions) | set(permissions), scope_permissions=scope
    )


def resolved(
    sub: str, *, permissions: Iterable[str] = (), scope: frozenset[str] | None = None
) -> Callable[..., Awaitable[Principal]]:
    """Give a dependency override that resolves ``sub`` in the session of each request."""
    extra = tuple(permissions)

    async def override(session: DbSession) -> Principal:
        return await principal_of(session, sub, permissions=extra, scope=scope)

    return override


async def ensure_root_holder(session: AsyncSession, sub: str, key: str) -> uuid.UUID:
    """Give the account ``sub`` the role ``key`` of the root team, once; return its id.

    A flow guard ``roleIs`` reads the held roles from the memberships (spec 003523), so
    an actor of a manual transition needs a row and a membership.
    """
    row = (
        await session.execute(select(PrincipalRow).where(PrincipalRow.sub == sub))
    ).scalar_one_or_none()
    if row is None:
        row = PrincipalRow(sub=sub, display_name=sub)
        session.add(row)
        await session.flush()
    root = await root_team_id(session)
    assert root is not None
    role_id = await team_role(session, root, key)
    held = await session.scalar(
        select(Membership.id).where(
            Membership.principal_id == row.id, Membership.role_id == role_id
        )
    )
    if held is None:
        await add_membership(session, row.id, role_id)
    await session.commit()
    return row.id


def logged_in(principal: Principal) -> Callable[..., Awaitable[Principal]]:
    """Give a dependency override that resolves ``principal`` as the login does.

    The memberships come from the database at each request; the fields of ``principal``
    (its extra rights in the root team and in each team, scope, roles, grant, mail
    and name) stay on top.
    """

    async def override(session: DbSession) -> Principal:
        found = await principal_of(
            session,
            principal.sub,
            permissions=principal.permissions,
            scope=principal.scope_permissions,
        )
        return replace(
            found,
            email=principal.email or found.email,
            display_name=principal.display_name or found.display_name,
            roles=sorted(set(found.roles) | set(principal.roles)),
            grant=principal.grant,
            team_permissions={
                tid: found.team_permissions.get(tid, frozenset())
                | principal.team_permissions.get(tid, frozenset())
                for tid in {*found.team_permissions, *principal.team_permissions}
            },
        )

    return override
