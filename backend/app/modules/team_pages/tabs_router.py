"""Routes of the tabs of a team under ``/api/teams/{id}`` (spec 003074).

Every route reads, except ``POST /teams/{id}/notify``, the message to the members
(permission ``team.member.notify`` in the team, see ``notify``). The attendance export
writes one ``export`` audit entry and nothing else. The Info tab lives in ``router``.

Every route first runs the gate ``access.require_team``: a person who reads the team
(spec 003574), else 404 problem+json.
"""

from __future__ import annotations

from datetime import date
from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request, Response

from app.deps import DbSession, Principal, SettingsDep, require_principal
from app.feature_gate import MEETINGS_ON, TeamId
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.policy import has_team_permission
from app.modules.notifications.provider import mail_queue_from_pool
from app.modules.notifications.queue import MailQueue
from app.modules.team_pages import notify as team_notify
from app.modules.team_pages.access import require_meeting_read, require_team
from app.modules.team_pages.attendance_export import attendance_export, export_workbook
from app.modules.team_pages.tab_schemas import (
    AttendanceOut,
    DecisionKind,
    DecisionPageOut,
    DecisionResultFilter,
    MemberAttendanceOut,
    TeamMeetingOut,
    TeamMemberOut,
    TeamNotifyIn,
    TeamNotifyOut,
)
from app.modules.team_pages.tabs_service import TeamTabsService
from app.shared.errors import ForbiddenError, ProblemDetail, ValidationProblem
from app.shared.xlsx import XLSX_MEDIA_TYPE

router = APIRouter(prefix="/teams", tags=["teams"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_FIRST_DAY = date(1900, 1, 1)
_LAST_DAY = date(2099, 12, 31)
_MONTH = r"^(19|20)\d{2}-(0[1-9]|1[0-2])$"

ReaderDep = Annotated[Principal, Depends(require_principal())]


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def _service(db: DbSession, settings: SettingsDep) -> TeamTabsService:
    return TeamTabsService(db, settings.local_timezone)


ServiceDep = Annotated[TeamTabsService, Depends(_service)]


def get_notify_queue(request: Request) -> MailQueue | None:
    """Return the mail queue of the app, ``None`` without Redis; a test overrides it."""
    return mail_queue_from_pool(getattr(request.app.state, "arq_pool", None))


NotifyQueueDep = Annotated[MailQueue | None, Depends(get_notify_queue)]


@router.get(
    "/{team_id}/members",
    response_model=list[TeamMemberOut],
    responses=_errors(401, 403, 404),
)
async def team_members(
    team_id: TeamId,
    principal: ReaderDep,
    db: DbSession,
    service: ServiceDep,
    former: bool = False,
) -> list[TeamMemberOut]:
    """List the members of a team by role, or the former members with ``former=true``.

    The former members need a right to manage the roles of the team (spec 003572).
    """
    await require_team(db, principal, team_id)
    return await service.members(team_id, principal, former=former)


@router.get(
    "/{team_id}/meetings",
    dependencies=[MEETINGS_ON],
    response_model=list[TeamMeetingOut],
    responses=_errors(401, 404),
)
async def team_meetings(
    team_id: TeamId, principal: ReaderDep, db: DbSession, service: ServiceDep
) -> list[TeamMeetingOut]:
    """List the meetings of a team, the newest first, with attendance and protocol state."""
    await require_team(db, principal, team_id)
    await require_meeting_read(db, principal, team_id)
    return await service.meetings(team_id, principal)


@router.get(
    "/{team_id}/attendance",
    dependencies=[MEETINGS_ON],
    response_model=AttendanceOut,
    responses=_errors(401, 404, 422),
)
async def team_attendance(
    team_id: TeamId,
    principal: ReaderDep,
    db: DbSession,
    service: ServiceDep,
    from_month: Annotated[str | None, Query(alias="from", pattern=_MONTH)] = None,
    to_month: Annotated[str | None, Query(alias="to", pattern=_MONTH)] = None,
    term: Annotated[date | None, Query()] = None,
) -> AttendanceOut:
    """Give the attendance per member and month (``YYYY-MM``, at most 24 months).

    Without a range the matrix holds the last six months. A start after the end or a
    longer range gives 422 ``invalid_month_range``. ``term`` is a day of the term whose
    unexcused absences the rows count, the current term without it. With ``term`` and
    without a range the matrix holds the months of this term. A day out of the range
    of the calendar gives 422 ``invalid_date_range``.
    """
    await require_team(db, principal, team_id)
    await require_meeting_read(db, principal, team_id)
    if term is not None and not _FIRST_DAY <= term <= _LAST_DAY:
        raise ValidationProblem("term is out of the calendar", code="invalid_date_range")
    return await service.attendance(
        team_id, principal, from_month=from_month, to_month=to_month, term=term
    )


@router.get(
    "/{team_id}/attendance/export.xlsx",
    dependencies=[MEETINGS_ON],
    responses=_errors(401, 403, 404, 422),
)
async def export_team_attendance(
    team_id: TeamId,
    principal: ReaderDep,
    db: DbSession,
    first: Annotated[date, Query(alias="from")],
    last: Annotated[date, Query(alias="to")],
) -> Response:
    """Export the attendance of a date range as ``.xlsx``.

    The file counts the closed meetings of the counted kinds from ``from`` to ``to`` (both days
    included): one row for each person with the number of meetings with the status
    present, and an own row for each pool substitute with the number of seats taken.
    The caller needs ``team.meeting.run`` in the team (403). A start after the end
    gives 422 ``invalid_date_range``. The export writes an ``export`` audit entry.
    """
    await require_team(db, principal, team_id)
    if not await has_team_permission(db, principal, "team.meeting.run", team_id):
        raise ForbiddenError("not allowed to export the attendance of this team")
    if not _FIRST_DAY <= first <= last <= _LAST_DAY:
        raise ValidationProblem("from must not lie after to", code="invalid_date_range")
    export = await attendance_export(db, team_id, first, last)
    await audit_record(
        db,
        actor=principal.sub,
        action=AuditAction.EXPORT,
        target_type="export",
        target_id="attendance.xlsx",
        data={"teamId": str(team_id), "rows": len(export.rows)},
    )
    await db.commit()
    return Response(
        content=export_workbook(export),
        media_type=XLSX_MEDIA_TYPE,
        headers={
            "Content-Disposition": (
                f'attachment; filename="anwesenheit-{first.isoformat()}-{last.isoformat()}.xlsx"'
            )
        },
    )


@router.get(
    "/{team_id}/attendance/{principal_id}",
    dependencies=[MEETINGS_ON],
    response_model=MemberAttendanceOut,
    responses=_errors(401, 404, 422),
)
async def team_member_attendance(
    team_id: TeamId,
    principal_id: UUID,
    principal: ReaderDep,
    db: DbSession,
    service: ServiceDep,
    month: Annotated[str, Query(pattern=_MONTH)],
    pool: Annotated[bool, Query()] = False,
) -> MemberAttendanceOut:
    """Give the closed meetings of one month with the state of one member.

    The state is present, excused, absent or delegated (with the delegate). The excuse
    text is never in the answer. With ``pool`` the person is read as a pool substitute:
    the state is seat (with the represented member) or no_seat.
    """
    await require_team(db, principal, team_id)
    await require_meeting_read(db, principal, team_id)
    return await service.member_attendance(
        team_id, principal_id, month, requester_sub=principal.sub, pool=pool
    )


@router.get(
    "/{team_id}/decisions",
    dependencies=[MEETINGS_ON],
    response_model=DecisionPageOut,
    responses=_errors(400, 401, 404, 422),
)
async def team_decisions(
    team_id: TeamId,
    principal: ReaderDep,
    db: DbSession,
    service: ServiceDep,
    cursor: str | None = None,
    q: Annotated[str | None, Query(max_length=200)] = None,
    result: DecisionResultFilter | None = None,
    kind: DecisionKind | None = None,
    since: date | None = None,
) -> DecisionPageOut:
    """List the closed votes of a team, the newest first, 30 per page.

    The read scope of the vote list applies. ``result`` (passed, rejected), ``kind``
    (application, election, motion), ``since`` (a day) and ``q`` (question or meeting
    title) filter.
    """
    if since is not None and not _FIRST_DAY <= since <= _LAST_DAY:
        raise ValidationProblem(
            f"since must lie between {_FIRST_DAY} and {_LAST_DAY}", code="invalid_since"
        )
    await require_team(db, principal, team_id)
    await require_meeting_read(db, principal, team_id)
    return await service.decisions(
        team_id, principal, cursor=cursor, q=q, result=result, kind=kind, since=since
    )


@router.post(
    "/{team_id}/notify",
    response_model=TeamNotifyOut,
    responses=_errors(401, 403, 404, 422),
)
async def notify_team_members(
    team_id: TeamId,
    body: TeamNotifyIn,
    principal: ReaderDep,
    db: DbSession,
    settings: SettingsDep,
    queue: NotifyQueueDep,
) -> TeamNotifyOut:
    """Send a message by mail to each member and pool substitute, the sender included.

    The caller needs ``team.member.notify`` in the team (403). The subject holds 1 to 200
    characters and the message 1 to 10000 characters (422). The answer tells the number
    of recipients only. The send writes a ``team_notify`` audit entry.
    """
    await require_team(db, principal, team_id)
    sent = await team_notify.notify_members(
        db, principal, team_id, body, queue=queue, settings=settings
    )
    await db.commit()
    return sent
