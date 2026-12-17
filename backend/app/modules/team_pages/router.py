"""Routes of the teams under ``/api/teams`` (F/collaboration/teams/003074).

Every route needs a signed-in person. A team reads for ``team.view`` in it and for
``org.admin.team.manage`` (spec 003574). Only ``org.admin.team.manage`` makes, changes, archives and
deletes a team (spec 003565, 003583, 003566, 003567, 003569); ``TeamService`` checks it. The
Info tab saves with ``team.info.edit`` in the team (spec 001011). The router commits.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Response, status

from app.deps import DbSession, Principal, require_principal
from app.feature_gate import INFO_ON, TeamId
from app.modules.team_pages.info import TeamInfoService
from app.modules.team_pages.schemas import (
    TeamCreate,
    TeamDetailOut,
    TeamOut,
    TeamPatch,
)
from app.modules.team_pages.service import TeamService
from app.modules.team_pages.tab_schemas import TeamInfoIn, TeamInfoOut
from app.shared.errors import ProblemDetail

router = APIRouter(prefix="/teams", tags=["teams"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}

ReaderDep = Annotated[Principal, Depends(require_principal())]


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


@router.get("", response_model=list[TeamOut], responses=_errors(401))
async def list_teams(principal: ReaderDep, db: DbSession, archived: bool = False) -> list[TeamOut]:
    """The teams that the caller reads, by name (spec 003574).

    ``archived=true`` gives the archived teams instead (filter "Archiviert", spec 003568).
    """
    return await TeamService(db).listing(principal, archived=archived)


@router.post(
    "",
    response_model=TeamDetailOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 422),
)
async def create_team(payload: TeamCreate, principal: ReaderDep, db: DbSession) -> TeamDetailOut:
    """Make a team with its roles and its board; nobody becomes a member (spec 003545)."""
    out = await TeamService(db).create(payload, principal)
    await db.commit()
    return out


@router.get("/{team_id}", response_model=TeamDetailOut, responses=_errors(401, 404))
async def get_team(team_id: TeamId, principal: ReaderDep, db: DbSession) -> TeamDetailOut:
    """A team with its sub-teams; the members come from ``/teams/{id}/members``."""
    return await TeamService(db).detail(team_id, principal)


@router.patch(
    "/{team_id}", response_model=TeamDetailOut, responses=_errors(401, 403, 404, 409, 422)
)
async def patch_team(
    team_id: TeamId, payload: TeamPatch, principal: ReaderDep, db: DbSession
) -> TeamDetailOut:
    """Change the name, the parent, the features, the language or the CD variant."""
    out = await TeamService(db).patch(team_id, payload, principal)
    await db.commit()
    return out


@router.delete(
    "/{team_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    response_class=Response,
    responses=_errors(401, 403, 404, 409),
)
async def delete_team(team_id: TeamId, principal: ReaderDep, db: DbSession) -> Response:
    """Delete a team that was never used (spec 003566)."""
    await TeamService(db).delete(team_id, principal)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/{team_id}/archive", response_model=TeamDetailOut, responses=_errors(401, 403, 404, 409)
)
async def archive_team(team_id: TeamId, principal: ReaderDep, db: DbSession) -> TeamDetailOut:
    """Archive a team and end its memberships (spec 003567)."""
    out = await TeamService(db).archive(team_id, principal)
    await db.commit()
    return out


@router.delete(
    "/{team_id}/archive", response_model=TeamDetailOut, responses=_errors(401, 403, 404, 409)
)
async def unarchive_team(team_id: TeamId, principal: ReaderDep, db: DbSession) -> TeamDetailOut:
    """Undo the archive of a team; no membership starts again (spec 003567)."""
    out = await TeamService(db).unarchive(team_id, principal)
    await db.commit()
    return out


@router.get(
    "/{team_id}/info",
    response_model=TeamInfoOut,
    responses=_errors(401, 404),
    dependencies=[INFO_ON],
)
async def read_team_info(team_id: TeamId, principal: ReaderDep, db: DbSession) -> TeamInfoOut:
    """Give the Info tab of a team: the Markdown text, the links and ``canEdit``.

    Each person who reads the team reads it (404 else). A team without a saved Info
    gives the empty Info with version 0.
    """
    return await TeamInfoService(db).read_info(team_id, principal)


@router.put(
    "/{team_id}/info",
    response_model=TeamInfoOut,
    responses=_errors(401, 403, 404, 409, 422),
    dependencies=[INFO_ON],
)
async def save_team_info(
    team_id: TeamId, body: TeamInfoIn, principal: ReaderDep, db: DbSession
) -> TeamInfoOut:
    """Save the text and the links of the Info tab of a team together.

    Only a holder of ``team.info.edit`` in the team saves (403). ``version`` is the version
    that the editor read: another version gives 409 ``team_info_version_conflict``. The
    save writes a ``team_info_update`` audit entry.
    """
    saved = await TeamInfoService(db).save_info(team_id, principal, body)
    await db.commit()
    return saved
