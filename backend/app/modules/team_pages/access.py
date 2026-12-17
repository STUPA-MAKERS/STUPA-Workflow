"""Who reads a team: one rule for the list, the page and each tab (spec 003574, 003568).

A person reads a team with ``team.view`` in it, by a role of the team or of the root
team, or with ``org.admin.team.manage``. An archived team reads for ``org.admin.team.manage``, for
``team.view`` in a role of the root team, and for each person who held ``team.view``
in it on the day before the archive. A hidden team and an unknown team give the same
404 ``team_not_found``, so the API does not tell that a team exists.
"""

from __future__ import annotations

from datetime import timedelta
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth import policy
from app.modules.auth.principal import Principal
from app.modules.teams import holders
from app.modules.teams.members import TeamSummary, team_infos
from app.modules.teams.models import Team
from app.settings import get_settings
from app.shared.errors import NotFoundError

#: The organisation permission that manages each team (spec 003526).
ADMIN_TEAMS = "org.admin.team.manage"
TEAM_VIEW = "team.view"
TEAM_NOT_FOUND = "team_not_found"


def views_all(principal: Principal) -> bool:
    """Tell if ``principal`` reads every team that is not archived."""
    return principal.has(ADMIN_TEAMS) or policy.admin_bypass(principal, TEAM_VIEW)


async def can_read_team(session: AsyncSession, info: TeamSummary, principal: Principal) -> bool:
    """Tell if the principal reads the team (spec 003574, 003568)."""
    if principal.has(ADMIN_TEAMS):
        return True
    if not info.archived:
        return principal.has_in(info.id, TEAM_VIEW)
    if policy.admin_bypass(principal, TEAM_VIEW):
        return True
    if principal.account_id is None or not principal.scope_allows(TEAM_VIEW):
        return False
    archived_at = await session.scalar(select(Team.archived_at).where(Team.id == info.id))
    if archived_at is None:
        return False
    day = archived_at.astimezone(ZoneInfo(get_settings().local_timezone)).date() - timedelta(days=1)
    held = await holders.permissions_by_team(session, principal.account_id, on=day)
    return TEAM_VIEW in held.get(info.id, frozenset())


async def require_team(session: AsyncSession, principal: Principal, team_id: UUID) -> TeamSummary:
    """Return the team when ``principal`` reads it.

    Raises:
        NotFoundError: The team does not exist or ``principal`` does not read it (404
            ``team_not_found`` in both cases).
    """
    infos = await team_infos(session, ids=(team_id,))
    if not infos or not await can_read_team(session, infos[0], principal):
        raise NotFoundError("team not found", code=TEAM_NOT_FOUND)
    return infos[0]
