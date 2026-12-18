"""Who reads a team: one rule for the list, the page and each tab (spec 003574, 003568).

A person reads a team with ``team.view`` in it, by a role of the team or of the root
team, or with ``org.admin.team.manage``. An archived team reads for ``org.admin.team.manage``, for
``team.view`` in a role of the root team, and for each person who held ``team.view``
in it on the day before the archive. A hidden team and an unknown team give the same
404 ``team_not_found``, so the API does not tell that a team exists.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth import policy
from app.modules.auth.principal import Principal
from app.modules.teams.members import TeamSummary, team_infos
from app.modules.teams.models import Team
from app.shared.errors import NotFoundError

#: The organisation permission that manages each team (spec 003526).
ADMIN_TEAMS = "org.admin.team.manage"
TEAM_VIEW = "team.view"
TEAM_NOT_FOUND = "team_not_found"
#: The permission that reads the meetings of a team (spec 003576).
MEETING_VIEW = "team.meeting.view"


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
    archived_at = await session.scalar(select(Team.archived_at).where(Team.id == info.id))
    if archived_at is None:
        return False
    return await policy.reads_team(session, principal, info.id, archived_at)


async def require_meeting_read(session: AsyncSession, principal: Principal, team_id: UUID) -> None:
    """Refuse a reader of the team who does not read its meetings.

    The tabs of the meetings need ``team.meeting.view`` in the team, by a role of the
    team or of the root team (spec 003576, 003538). ``team.view`` and
    ``org.admin.team.manage`` read the team but not its meetings (spec 003574). The
    answer is the 404 of a team without meetings, so the tab is not there for the person.

    Raises:
        NotFoundError: ``principal`` does not hold ``team.meeting.view`` in the team.
    """
    if not await policy.has_team_permission(session, principal, MEETING_VIEW, team_id):
        raise NotFoundError("the team has no meetings")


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
