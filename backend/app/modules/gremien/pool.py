"""The substitute pool of a team, read through ``app.modules.teams.substitutes``.

The pool of a team is the set of the holders of its roles with
``delegation.substitute`` (spec 003524). Every path that reads the pool uses the
helpers of this module: the delegation create (`via_pool`), the lead entry during a
live meeting, the recipient list, the meeting context, the roster guard, the meeting
visibility, `/auth/me` (`inSubstitutePool`), the pool seats (`pool_seat.py`) and the
pool rows of the attendance matrix.
"""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sqlalchemy import ScalarSelect, Select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams import substitutes
from app.modules.teams.models import Membership


async def substitutes_for(session: AsyncSession, gremium_id: UUID, member_id: UUID) -> set[UUID]:
    """Return every substitute that may represent `member_id` in the team."""
    return await substitutes.substitutes_for(session, gremium_id, member_id)


async def pool_substitutes(session: AsyncSession, gremium_id: UUID) -> set[UUID]:
    """Return every substitute of the team."""
    return await substitutes.substitute_ids(session, gremium_id)


async def members_for_substitute(
    session: AsyncSession, gremium_id: UUID, substitute_id: UUID
) -> tuple[set[UUID], bool]:
    """Return the members that `substitute_id` may represent, and True for every member."""
    return await substitutes.members_for_substitute(session, gremium_id, substitute_id)


def substitute_gremien_stmt(principal: UUID | ScalarSelect[UUID]) -> Select[Any]:
    """Select the teams in which `principal` is a substitute."""
    return substitutes.substitute_team_ids_stmt(principal)


async def substitute_gremien_for_sub(session: AsyncSession, sub: str) -> set[UUID]:
    """Return the teams in which the account with `sub` is a substitute."""
    return await substitutes.substitute_team_ids_for_sub(session, sub)


async def pool_entries_of(session: AsyncSession, principal_id: UUID) -> list[Membership]:
    """Return the substitute memberships that name `principal_id` as substitute or member."""
    return await substitutes.substitute_memberships_of(session, principal_id)


def pool_principals_stmt(ids: list[UUID]) -> list[Select[Any]]:
    """Select the accounts of `ids` that are a substitute or a represented member."""
    return list(substitutes.substitute_or_represented_stmt(ids))
