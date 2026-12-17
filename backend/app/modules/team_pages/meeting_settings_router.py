"""Routes of the meeting settings of a team (spec 003074, 003598).

``GET /teams/{id}/meeting-settings`` reads for each person who reads the team (spec
003574). The change, the count before the protocols go public and the extra protocol
recipients need ``org.admin.team.manage`` (spec 003526, 000358). Each route needs ``meetings``
on in the team. The router commits.
"""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request

from app.deps import DbSession, Principal, SettingsDep, require_principal
from app.feature_gate import MEETINGS_ON, TeamId
from app.modules.team_pages.access import ADMIN_TEAMS, require_team
from app.modules.team_pages.meeting_settings import TeamMeetingSettingsService
from app.modules.team_pages.schemas import (
    TeamMailRecipients,
    TeamMeetingSettingsOut,
    TeamMeetingSettingsPatch,
    TeamPublicPreview,
)
from app.shared.errors import ProblemDetail

router = APIRouter(prefix="/teams", tags=["teams"], dependencies=[MEETINGS_ON])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}

ReaderDep = Annotated[Principal, Depends(require_principal())]
AdminDep = Annotated[Principal, Depends(require_principal(ADMIN_TEAMS))]


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


@router.get(
    "/{team_id}/meeting-settings",
    response_model=TeamMeetingSettingsOut,
    responses=_errors(401, 404),
)
async def read_meeting_settings(
    team_id: TeamId, principal: ReaderDep, db: DbSession
) -> TeamMeetingSettingsOut:
    """Give the meeting settings of a team that the caller reads."""
    await require_team(db, principal, team_id)
    return await TeamMeetingSettingsService(db).read(team_id)


@router.patch(
    "/{team_id}/meeting-settings",
    response_model=TeamMeetingSettingsOut,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def patch_meeting_settings(
    team_id: TeamId,
    payload: TeamMeetingSettingsPatch,
    principal: AdminDep,
    db: DbSession,
    request: Request,
    settings: SettingsDep,
) -> TeamMeetingSettingsOut:
    """Change the meeting settings of a team.

    A switch of ``protocolsPublic`` from off to on publishes each final protocol of the
    team: a job builds the missing public versions (public PDF and snapshot). Until the
    job has built one, that protocol stays hidden.
    """
    service = TeamMeetingSettingsService(db)
    was_public = await service.protocols_public(team_id)
    out = await service.patch(team_id, payload, principal.sub)
    await db.commit()
    if out.protocols_public and not was_public:
        from app.modules.protocol.router import schedule_public_backfill

        await schedule_public_backfill(request, db, settings, team_id)
    return out


@router.get(
    "/{team_id}/public-preview",
    response_model=TeamPublicPreview,
    responses=_errors(401, 403, 404),
)
async def public_preview(team_id: TeamId, _principal: AdminDep, db: DbSession) -> TeamPublicPreview:
    """Count the protocols that the switch ``protocolsPublic`` would publish.

    The admin page asks before the save with these numbers.
    """
    return await TeamMeetingSettingsService(db).public_preview(team_id)


@router.get(
    "/{team_id}/mail-recipients",
    response_model=TeamMailRecipients,
    responses=_errors(401, 403, 404),
)
async def read_mail_recipients(
    team_id: TeamId, _principal: AdminDep, db: DbSession
) -> TeamMailRecipients:
    """Read the extra recipients of the protocol mail of the team."""
    return await TeamMeetingSettingsService(db).mail_recipients(team_id)


@router.put(
    "/{team_id}/mail-recipients",
    response_model=TeamMailRecipients,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def set_mail_recipients(
    team_id: TeamId, payload: TeamMailRecipients, principal: AdminDep, db: DbSession
) -> TeamMailRecipients:
    """Replace the extra recipients of the protocol mail of the team (idempotent).

    These addresses get the final protocols beside the members of the team.
    """
    out = await TeamMeetingSettingsService(db).set_mail_recipients(team_id, payload, principal.sub)
    await db.commit()
    return out
