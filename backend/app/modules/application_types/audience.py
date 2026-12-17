"""The audience of an Antragsart: who may see and file it (spec 003450, 003451).

While "Öffentlich" is on, every person is in the audience, a visitor too. While it is
off, a signed-in person is in it when the type has no team or when the person is a
member of one of its teams (the membership of the team pages). The module ``teams`` sits
in the same layer, so the read of the teams of a person comes in as ``TeamsRead``: the
app wires ``teams.members.member_team_ids`` (spec 000651).
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable, Iterable
from typing import TYPE_CHECKING
from uuid import UUID

from sqlalchemy import ColumnElement, exists, false, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.application_types.models import ApplicationType, ApplicationTypeTeam

if TYPE_CHECKING:
    from app.modules.auth.principal import Principal

#: The read of the teams of a signed-in person.
TeamsRead = Callable[[AsyncSession, "Principal"], Awaitable[frozenset[UUID]]]

#: A holder of one of these permissions reads every Antragsart in the list, each with
#: ``usable`` (spec 003451).
SEE_ALL_PERMISSIONS: tuple[str, ...] = (
    "org.admin.form.manage",
    "org.application.view",
    "org.application.create_on_behalf",
)


def sees_all(principal: Principal | None) -> bool:
    """Tell if the list shows every Antragsart to ``principal`` (spec 003451)."""
    return principal is not None and any(principal.has(p) for p in SEE_ALL_PERMISSIONS)


async def teams_of(
    session: AsyncSession, principal: Principal | None, read: TeamsRead
) -> frozenset[UUID] | None:
    """Return the teams of a signed-in person, or ``None`` for a visitor."""
    return None if principal is None else await read(session, principal)


def in_audience(teams: frozenset[UUID] | None) -> ColumnElement[bool]:
    """The SQL condition: the audience of the ``ApplicationType`` row holds the person.

    ``teams`` is the result of ``teams_of``: ``None`` for a visitor.
    """
    public = ApplicationType.public.is_(True)
    if teams is None:
        return public
    has_team = exists().where(ApplicationTypeTeam.type_id == ApplicationType.id)
    in_team = (
        exists().where(
            ApplicationTypeTeam.type_id == ApplicationType.id,
            ApplicationTypeTeam.team_id.in_(teams),
        )
        if teams
        else false()
    )
    return or_(public, ~has_team, in_team)


async def may_file(
    session: AsyncSession, principal: Principal | None, type_id: UUID, read: TeamsRead
) -> bool:
    """Tell if the audience of the type ``type_id`` holds the person (spec 003451).

    A missing type is not in any audience.
    """
    teams = await teams_of(session, principal, read)
    found = await session.scalar(
        select(ApplicationType.id).where(ApplicationType.id == type_id, in_audience(teams))
    )
    return found is not None


async def team_ids_by_type(
    session: AsyncSession, type_ids: Iterable[UUID]
) -> dict[UUID, list[UUID]]:
    """Return the teams of the audience of each type, in one query."""
    ids = list(type_ids)
    result: dict[UUID, list[UUID]] = {i: [] for i in ids}
    if not ids:
        return result
    rows = await session.execute(
        select(ApplicationTypeTeam.type_id, ApplicationTypeTeam.team_id).where(
            ApplicationTypeTeam.type_id.in_(ids)
        )
    )
    for type_id, team_id in rows.all():
        result[type_id].append(team_id)
    return result
