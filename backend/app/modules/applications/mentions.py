"""The mentionable persons of the comments of one application.

A comment mentions only a person who reads the internal comments of the
application, because the mention mail links the comment and a mention of anybody
else names a person who cannot open it. `mentionable_people` returns exactly the
principals that `resolve_app_read` admits with ``can_see_internal``:

1. the active holders of ``org.application.view`` or ``org.application.view_all``
   (``permission_holders``: role assignments, OIDC group mappings, the admin role);
2. the active members of the team Teams of the application
   (`actor_team_ids`: the budget view Teams, the vote Team, the Teams
   of the meetings that voted on it), because a member reads through the Team
   read scope;
3. the creator (``created_by``), but only while the creator holds
   ``org.application.edit``, ``org.application.status.change`` or ``org.application.edit_locked``.
   Without one of them the creator reads as the applicant and sees no internal
   comment.

A merged or inactive account never counts, and a person with no name left (an
erased account) drops out. The list is sorted by display name (casefold), then id.
"""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select, union
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.access import (
    MEMBER_PERMISSIONS,
    READ_ALL_PERMISSION,
    READ_PERMISSION,
    actor_team_ids,
)
from app.modules.applications.models import Application
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.people import PersonRef, permission_holders, person_of
from app.modules.teams import holders

Row = tuple[UUID, str | None, str | None]


async def _team_members(session: AsyncSession, teams: set[UUID]) -> list[Row]:
    """Return the members of the Teams who hold ``team.view`` in their team (spec 003708)."""
    if not teams:
        return []
    readers = union(
        *(
            holders.permission_holder_ids_stmt(holders.TEAM_VIEW, team_id=team, through_root=False)
            for team in sorted(teams)
        )
    ).subquery()
    rows = (
        await session.execute(
            select(PrincipalRow.id, PrincipalRow.display_name, PrincipalRow.email).where(
                PrincipalRow.id.in_(select(readers.c[0]))
            )
        )
    ).all()
    return [(pid, name, email) for pid, name, email in rows]


async def _creator_as_member(session: AsyncSession, application_id: UUID) -> list[Row]:
    """Return the creator when the creator holds a member right, else nothing."""
    created_by = await session.scalar(
        select(Application.created_by).where(Application.id == application_id)
    )
    if created_by is None:
        return []
    creator = await session.scalar(select(PrincipalRow.id).where(PrincipalRow.sub == created_by))
    if creator is None:
        return []
    for perm in MEMBER_PERMISSIONS:
        rows = await permission_holders(session, perm, principal_id=creator)
        if rows:
            return rows
    return []


async def mentionable_people(session: AsyncSession, application_id: UUID) -> list[PersonRef]:
    """Return the persons whom a comment on the application may mention.

    The caller checked that the application exists and that it reads the internal
    comments.
    """
    readers = await permission_holders(session, READ_PERMISSION)
    all_readers = await permission_holders(session, READ_ALL_PERMISSION)
    teams = await actor_team_ids(session, application_id)
    members = await _team_members(session, teams)
    creator = await _creator_as_member(session, application_id)
    refs = (
        (pid, person_of(pid, name, email))
        for pid, name, email in (*readers, *all_readers, *members, *creator)
    )
    people = {pid: ref for pid, ref in refs if ref.principal_id is not None}
    return sorted(
        people.values(),
        key=lambda p: ((p.display_name or "").casefold(), str(p.principal_id)),
    )


async def mentionable_ids(session: AsyncSession, application_id: UUID) -> set[UUID]:
    """Return the ids of `mentionable_people`."""
    return {
        p.principal_id
        for p in await mentionable_people(session, application_id)
        if p.principal_id is not None
    }
