"""The Info tab of a team (F/collaboration/teams/003077, 001010, 001011, 001014).

Each person who reads the team reads its Info (spec 003574), else 404; the router
checks that ``info`` is on (spec 003515). Only a holder of ``team.info.edit`` in the team
saves it, by a role of the team or of the root team (spec 001011, 003538). A save sends
the version that the editor read: an older version gives 409
``team_info_version_conflict``, so two editors do not overwrite each other unseen.
Each save writes one ``team_info_update`` audit entry with counts only, never the text
or a link.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Final
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert as pg_insert

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth import policy
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.team_pages.access import require_team
from app.modules.team_pages.service import TeamService
from app.modules.team_pages.tab_schemas import TeamInfoIn, TeamInfoLink, TeamInfoOut
from app.modules.teams.models import TeamInfo
from app.shared.errors import ConflictError, ForbiddenError

INFO_WRITE: Final = "team.info.edit"
VERSION_CONFLICT: Final = "team_info_version_conflict"


class TeamInfoService(TeamService):
    """The read and the save of the Info of a team (spec 003574)."""

    async def _can_edit(self, team_id: UUID, principal: Principal) -> bool:
        """Check that the caller reads the team; return ``canEdit`` (``team.info.edit``).

        Raises:
            NotFoundError: No team has the id, or the caller does not read it (404).
        """
        await require_team(self.session, principal, team_id)
        return await policy.has_team_permission(self.session, principal, INFO_WRITE, team_id)

    async def _editor_name(self, principal_id: UUID | None) -> str | None:
        if principal_id is None:
            return None
        return (
            await self.session.execute(
                select(PrincipalRow.display_name).where(PrincipalRow.id == principal_id)
            )
        ).scalar_one_or_none()

    async def _out(self, row: TeamInfo | None, *, can_edit: bool) -> TeamInfoOut:
        if row is None:
            return TeamInfoOut(
                body_md="",
                links=(),
                version=0,
                updated_at=None,
                updated_by_name=None,
                can_edit=can_edit,
            )
        return TeamInfoOut(
            body_md=row.body_md,
            links=tuple(TeamInfoLink.model_validate(link) for link in row.links),
            version=row.version,
            updated_at=row.updated_at,
            updated_by_name=await self._editor_name(row.updated_by),
            can_edit=can_edit,
        )

    async def read_info(self, team_id: UUID, principal: Principal) -> TeamInfoOut:
        """Return the Info of a team with ``canEdit``; empty with version 0 unsaved."""
        can_edit = await self._can_edit(team_id, principal)
        return await self._out(await self.session.get(TeamInfo, team_id), can_edit=can_edit)

    async def save_info(self, team_id: UUID, principal: Principal, body: TeamInfoIn) -> TeamInfoOut:
        """Save text and links together and write the audit entry, without a commit.

        Raises:
            NotFoundError: The caller does not read the team (404).
            ForbiddenError: The caller does not hold ``team.info.edit`` in the team (403).
            ConflictError: ``version`` is not the stored version (409
                ``team_info_version_conflict``).
        """
        if not await self._can_edit(team_id, principal):
            raise ForbiddenError("Only team.info.edit edits the info of this team.")
        row = (
            await self.session.execute(
                select(TeamInfo).where(TeamInfo.team_id == team_id).with_for_update()
            )
        ).scalar_one_or_none()
        stored = 0 if row is None else row.version
        if body.version != stored:
            raise ConflictError("the info changed since it was read", code=VERSION_CONFLICT)
        editor_id = (
            await self.session.execute(
                select(PrincipalRow.id).where(PrincipalRow.sub == principal.sub)
            )
        ).scalar_one_or_none()
        values = {
            "body_md": body.body_md,
            "links": [link.model_dump() for link in body.links],
            "version": stored + 1,
            "updated_at": datetime.now(UTC),
            "updated_by": editor_id,
        }
        upsert = (
            pg_insert(TeamInfo)
            .values(team_id=team_id, **values)
            .on_conflict_do_update(index_elements=[TeamInfo.team_id], set_=values)
            .returning(TeamInfo)
            .execution_options(populate_existing=True)
        )
        target = (await self.session.execute(upsert)).scalar_one()
        await audit_record(
            self.session,
            actor=principal.sub,
            action=AuditAction.TEAM_INFO_UPDATE,
            target_type="team",
            target_id=str(team_id),
            data={
                "teamId": str(team_id),
                "version": target.version,
                "textLength": len(body.body_md),
                "links": len(body.links),
            },
        )
        return await self._out(target, can_edit=True)
