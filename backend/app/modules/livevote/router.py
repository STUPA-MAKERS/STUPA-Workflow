"""Live-vote/meeting router (REST + WebSocket).

Auth is fail-closed. REST answers 401 or 403 through ``require_principal``. The
WebSocket closes with ``4401`` (no session) or ``4403`` (not eligible) after a
``not_eligible`` error frame.

The dependency providers below read the broker, the locker and the services from the app
state. Tests replace them through ``dependency_overrides``.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, WebSocket
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import DbSession, require_principal
from app.feature_gate import MEETINGS_ON
from app.modules.auth.principal import Principal
from app.modules.budget.access import has_budget_read
from app.modules.budget.plan_schemas import AssignablePlansOut
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.flow.dispatch import ActionDispatcher
from app.modules.flow.router import get_action_dispatcher
from app.modules.gremien.gremium_roles import gremium_reader_ids
from app.modules.livevote.broker import InMemoryBroker, MeetingBroker
from app.modules.livevote.connection import (
    WS_FORBIDDEN,
    WS_NOT_FOUND,
    WS_UNAUTHENTICATED,
    LiveVoteConnection,
    resolve_ws_principal,
)
from app.modules.livevote.events import ErrorEvent
from app.modules.livevote.guests import GuestService
from app.modules.livevote.locks import InMemoryLocker, Locker
from app.modules.livevote.mails import MeetingMailer, get_meeting_mailer
from app.modules.livevote.open_window import load_meeting_settings
from app.modules.livevote.schemas import (
    AgendaAddBody,
    AgendaBodyBody,
    AgendaDoneBody,
    AgendaDurationBody,
    AgendaReorderBody,
    AttendanceSelfBody,
    AttendanceSetBody,
    GuestNameBody,
    JoinLinkOut,
    JoinTargetOut,
    LateExcuseBody,
    MeetingCreate,
    MeetingDefaultsOut,
    MeetingGremiumOut,
    MeetingGuestOut,
    MeetingOut,
    MeetingPage,
    MeetingPatch,
    MeetingVoteBody,
    MeetingVoteOpenBody,
    ProtokollantHandoverBody,
)
from app.modules.livevote.service import BrokerPublisher, MeetingService
from app.modules.livevote.vote_build import build_meeting_vote
from app.modules.livevote.vote_open import (
    assert_application_votable,
    assert_no_open_vote,
    assert_vote_window,
    draft_open_checks,
)
from app.modules.livevote.vote_repeat import (
    assert_reopenable,
    reopen_application,
    repeat_source,
)
from app.modules.meetings.agenda_service import AgendaService
from app.modules.meetings.attendance_service import AttendanceService
from app.modules.meetings.schemas import (
    AgendaItemOut,
    AssignableApplicationOut,
    AttendanceOut,
    MeetingMemberOut,
)
from app.modules.todos.live import publish_pings, todo_broker
from app.modules.todos.service import TodoService
from app.modules.voting.service import VotingService
from app.settings import Settings, get_settings
from app.shared.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    ProblemDetail,
    ValidationProblem,
)

router = APIRouter(tags=["livevote"], dependencies=[MEETINGS_ON])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}

#: Single-process fallback for the case where the lifespan does not wire a broker
#: or a locker onto the app state, for example in tests. Production uses Redis.
_FALLBACK_BROKER = InMemoryBroker()
_FALLBACK_LOCKER = InMemoryLocker()

#: Cap the concurrent WebSocket connections per meeting and principal as a
#: denial-of-service guard. One user cannot open unbounded sockets. Each socket
#: holds a subscription plus a receive task. The counter is per process. A
#: distributed limit would live at Redis or at the ingress.
_MAX_CONNECTIONS_PER_PRINCIPAL = 5
_connection_counts: dict[tuple[UUID, str], int] = {}


def _try_acquire_slot(meeting_id: UUID, sub: str) -> bool:
    """Take a connection slot (``False`` when the limit is reached)."""
    key = (meeting_id, sub)
    current = _connection_counts.get(key, 0)
    if current >= _MAX_CONNECTIONS_PER_PRINCIPAL:
        return False
    _connection_counts.update({key: current + 1})
    return True


def _release_slot(meeting_id: UUID, sub: str) -> None:
    """Release a connection slot.

    The call is idempotent. It drops the entry when the count reaches zero.
    """
    key = (meeting_id, sub)
    current = _connection_counts.get(key, 0)
    if current <= 1:
        _connection_counts.pop(key, None)
    else:
        _connection_counts.update({key: current - 1})


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_broker_rest(request: Request) -> MeetingBroker:
    """Return the broker of the app, or the process-local fallback."""
    return getattr(request.app.state, "broker", None) or _FALLBACK_BROKER


def get_broker_ws(websocket: WebSocket) -> MeetingBroker:
    """Return the broker of the app for a WebSocket, or the process-local fallback."""
    return getattr(websocket.app.state, "broker", None) or _FALLBACK_BROKER


def get_locker_ws(websocket: WebSocket) -> Locker:
    """Return the locker of the app for a WebSocket, or the process-local fallback."""
    return getattr(websocket.app.state, "locker", None) or _FALLBACK_LOCKER


def get_meeting_service(
    session: DbSession,
    broker: Annotated[MeetingBroker, Depends(get_broker_rest)],
) -> MeetingService:
    """Return the meeting service with the broker-backed publisher."""
    return MeetingService(session, BrokerPublisher(broker))


def get_meeting_service_ws(
    session: DbSession,
    broker: Annotated[MeetingBroker, Depends(get_broker_ws)],
) -> MeetingService:
    """Meeting service for the WebSocket path (broker from the WebSocket app state)."""
    return MeetingService(session, BrokerPublisher(broker))


def get_attendance_service(session: DbSession) -> AttendanceService:
    """Return the attendance service of the request."""
    return AttendanceService(session)


def get_agenda_service(session: DbSession) -> AgendaService:
    """Return the agenda service of the request."""
    return AgendaService(session)


def get_voting_service(
    session: DbSession,
    dispatcher: Annotated[ActionDispatcher, Depends(get_action_dispatcher)],
) -> VotingService:
    """Voting service with the app flow dispatcher (override in `app.main`)."""
    return VotingService(session, dispatcher)


def get_voting_service_ws(
    session: DbSession,
    dispatcher: Annotated[ActionDispatcher, Depends(get_action_dispatcher)],
) -> VotingService:
    """Voting service for the WebSocket cast path, with the app flow dispatcher."""
    return VotingService(session, dispatcher)


async def get_ws_principal(
    websocket: WebSocket,
    session: DbSession,
    settings: Annotated[Settings, Depends(get_settings)],
) -> Principal | None:
    """Handshake principal from the session cookie (``None`` without a valid session)."""
    return await resolve_ws_principal(websocket, session, settings)


def get_guest_service(
    session: DbSession,
    broker: Annotated[MeetingBroker, Depends(get_broker_rest)],
    settings: Annotated[Settings, Depends(get_settings)],
) -> GuestService:
    """Guest service of the public meeting with the broker and the base URL."""
    return GuestService(session, BrokerPublisher(broker), base_url=settings.public_base_url)


ServiceDep = Annotated[MeetingService, Depends(get_meeting_service)]
GuestServiceDep = Annotated[GuestService, Depends(get_guest_service)]
AttendanceDep = Annotated[AttendanceService, Depends(get_attendance_service)]
AgendaDep = Annotated[AgendaService, Depends(get_agenda_service)]
VotingDep = Annotated[VotingService, Depends(get_voting_service)]
BrokerRestDep = Annotated[MeetingBroker, Depends(get_broker_rest)]
ReaderDep = Annotated[Principal, Depends(require_principal())]
SettingsDep = Annotated[Settings, Depends(get_settings)]
MeetingMailerDep = Annotated[MeetingMailer, Depends(get_meeting_mailer)]
BrokerWsDep = Annotated[MeetingBroker, Depends(get_broker_ws)]
LockerWsDep = Annotated[Locker, Depends(get_locker_ws)]
MeetingServiceWsDep = Annotated[MeetingService, Depends(get_meeting_service_ws)]
VotingServiceWsDep = Annotated[VotingService, Depends(get_voting_service_ws)]
WsPrincipalDep = Annotated[Principal | None, Depends(get_ws_principal)]


@router.post("/meetings", response_model=MeetingOut, responses=_errors(400, 401, 403, 422))
async def create_meeting(
    payload: MeetingCreate,
    service: ServiceDep,
    principal: ReaderDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    mailer: MeetingMailerDep,
) -> MeetingOut:
    """Create a meeting in status ``planned``.

    The caller must hold the gremium permission ``session.manage`` in the Gremium of
    the meeting, the global ``agenda.write`` or the admin role. The service raises
    403 otherwise. The members of the Gremium receive a meeting mail.
    """
    meeting = await service.create(payload, principal)
    pool = getattr(request.app.state, "arq_pool", None)
    background.add_task(mailer.meeting_created, settings, meeting.id, pool)
    return meeting


@router.get(
    "/committees/{gremium_id}/meeting-members",
    response_model=list[MeetingMemberOut],
    responses=_errors(401, 403, 404),
)
async def list_meeting_members(
    gremium_id: UUID,
    attendance: AttendanceDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[MeetingMemberOut]:
    """List the current Gremium members as protokollant candidates.

    The caller must be able to create a meeting of the Gremium (``session.manage``,
    ``agenda.write`` or admin). The list fills the protokollant picker in the create
    dialog before a roster exists. ``canKeepProtocol`` marks the members with
    ``protocol.write``: only they can be the protokollant.
    """
    if not await service.can_edit_settings(gremium_id, principal):
        raise ForbiddenError("not allowed to manage meetings for this committee")
    return await attendance.members(gremium_id)


@router.get(
    "/committees/{gremium_id}/meeting-defaults",
    response_model=MeetingDefaultsOut,
    responses=_errors(401, 403, 404),
)
async def get_meeting_defaults(
    gremium_id: UUID, service: ServiceDep, principal: ReaderDep
) -> MeetingDefaultsOut:
    """What a new meeting of the gremium allows.

    Guests vote only where the Gremium allows it and, while ``guestsWatchWithQuorum`` is
    on, has no quorum (spec 000905); the create dialog
    reads it before the meeting exists. The caller must be able to create a meeting of the
    gremium (``session.manage``, ``agenda.write`` or admin).
    """
    if not await service.can_edit_settings(gremium_id, principal):
        raise ForbiddenError("not allowed to manage meetings for this committee")
    quorum = await service.gremium_quorum_percent(gremium_id)
    periods = await load_meeting_settings(service.session)
    return MeetingDefaultsOut(
        guestsVoteAllowed=await service.guests_vote_allowed(gremium_id),
        quorumPercent=quorum,
        inviteDaysOrdinary=periods.invite_days_ordinary,
        inviteDaysExtraordinary=periods.invite_days_extraordinary,
    )


@router.get("/meetings", response_model=list[MeetingOut], responses=_errors(401, 403, 422))
async def list_meetings(
    service: ServiceDep,
    principal: ReaderDep,
    gremium_id: Annotated[UUID | None, Query(alias="gremiumId")] = None,
    date_from: Annotated[date | None, Query(alias="dateFrom")] = None,
    date_to: Annotated[date | None, Query(alias="dateTo")] = None,
) -> list[MeetingOut]:
    """List the meetings, newest first, with an optional Gremium filter.

    ``dateFrom`` and ``dateTo`` (``YYYY-MM-DD``, both included) limit the list to
    the meetings with a planned date in this range. The calendar view of the
    overview reads one month this way. A range with ``dateFrom`` after ``dateTo``
    gives 422.
    """
    if date_from is not None and date_to is not None and date_from > date_to:
        raise ValidationProblem(
            "dateFrom is after dateTo.",
            code="invalid_date_range",
            errors=[{"field": "dateFrom", "msg": "must not be after dateTo"}],
        )
    return await service.list(principal, gremium_id, date_from=date_from, date_to=date_to)


@router.get("/meetings/timeline", response_model=MeetingPage, responses=_errors(400, 401, 403))
async def list_meetings_timeline(
    service: ServiceDep,
    principal: ReaderDep,
    direction: Annotated[Literal["past", "upcoming"], Query()] = "upcoming",
    cursor: Annotated[str | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 20,
    gremium_id: Annotated[UUID | None, Query(alias="gremiumId")] = None,
    q: Annotated[str | None, Query()] = None,
) -> MeetingPage:
    """Keyset-paginated meeting timeline around *now*.

    ``upcoming`` returns the upcoming meetings forward. ``past`` returns the past
    meetings backward. ``cursor`` comes from the ``nextCursor`` of the previous
    page. ``None`` starts at *now*. With ``q`` the timeline collapses into one
    relevance-sorted list (fuzzy search). ``direction`` then has no effect,
    ``cursor`` carries an offset, and ``nextCursor === null`` ends the results.
    """
    return await service.list_timeline(
        principal,
        direction=direction,
        cursor=cursor,
        limit=limit,
        gremium_id=gremium_id,
        q=q,
    )


@router.get(
    "/meetings/committees",
    response_model=list[MeetingGremiumOut],
    responses=_errors(401, 403),
)
async def list_meeting_filter_gremien(
    service: ServiceDep,
    principal: ReaderDep,
) -> list[MeetingGremiumOut]:
    """Gremien for the meeting-overview filter.

    The result holds the Gremien where the principal has at least one readable
    meeting. It is not the list of Gremien the principal belongs to. This route
    must precede ``/meetings/{meeting_id}``, or the UUID path captures ``gremien``.
    """
    return await service.list_filter_gremien(principal)


@router.get(
    "/meetings/join/{code}",
    response_model=JoinTargetOut,
    responses=_errors(401, 403, 404),
)
async def meeting_of_join_code(
    code: str, service: ServiceDep, guests: GuestServiceDep, principal: ReaderDep
) -> JoinTargetOut:
    """Return the meeting of a join code to a principal who can read it.

    "Mitglied? Mit Konto anmelden" on the join page `/j/{code}` returns there after the
    login. The page then asks this route and opens the meeting in the app. The code of
    an open meeting is enough, also when the meeting is no longer public. A closed
    meeting or an unknown code gives 404 ``join_code_unknown``, a principal without
    read access 403.
    """
    meeting_id = await guests.member_meeting_id(code)
    await service.assert_can_read(meeting_id, principal)
    return JoinTargetOut(meetingId=meeting_id)


@router.get("/meetings/{meeting_id}", response_model=MeetingOut, responses=_errors(401, 403, 404))
async def get_meeting(meeting_id: UUID, service: ServiceDep, principal: ReaderDep) -> MeetingOut:
    """Meeting state."""
    await service.assert_can_read(meeting_id, principal)
    return await service.get(meeting_id, principal)


@router.delete("/meetings/{meeting_id}", status_code=204, responses=_errors(401, 403, 404, 409))
async def delete_meeting(meeting_id: UUID, service: ServiceDep, principal: ReaderDep) -> None:
    """Delete a meeting.

    Only a meeting manager (``session.manage``) or an admin may delete a meeting.
    A meeting with an open vote gives 409 ``open_vote``. A final protocol needs
    ``meeting.delete_finalized`` (403). The delete deletes every vote of the
    meeting, each with a ``vote_delete`` audit entry.
    """
    await service.delete(meeting_id, principal)


@router.patch(
    "/meetings/{meeting_id}",
    response_model=MeetingOut,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def patch_meeting(
    meeting_id: UUID,
    payload: MeetingPatch,
    service: ServiceDep,
    principal: ReaderDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    mailer: MeetingMailerDep,
) -> MeetingOut:
    """Control or plan a meeting and broadcast ``meeting_state``.

    The service applies RBAC per field. Status and active application need
    ``canWrite`` (protokollant or manager). Date, time and protokollant need
    ``canManage`` (meeting manager). A new protokollant needs ``protocol.write`` in
    the Gremium (422). While the meeting is live, a new protokollant is a
    handover ``now``. On the start transition (planned to live) the
    router creates the protocol, and that step is idempotent. The protocol is
    created only here, never by hand. The service has already checked that a
    protokollant is set, else it answers 409.

    The status runs only planned, live, closed (409 ``invalid_status_transition``
    otherwise). The close answers 409 ``open_vote`` while a vote of the meeting is
    open, and it cancels the draft votes of the meeting. The start has an open window
    (``opensAt`` of the meeting): before ``opensAt`` it answers 409
    ``meeting_too_early``.

    The close of an ordinary meeting sends the mail ``absence_limit`` to the persons
    with ``session.manage`` for each member whose unexcused absences of the term reach
    ``absenceLimit`` minus 1 or ``absenceLimit``.

    The protocol service is imported locally, because ``protocol`` depends on ``livevote``
    and a module-level import would cycle. The protocol uses the session of the service, so
    the work stays in one transaction and one commit. The route reads the meeting again, so
    the response carries the new ``protocolId``.
    """
    updated = await service.patch(meeting_id, payload, principal)
    if payload.status == "live" and updated.status == "live":
        from app.modules.protocol.service import ProtocolService

        await ProtocolService(service.session).get_or_create(meeting_id, author=principal.sub)
        return await service.get(meeting_id, principal)
    if payload.status == "closed" and updated.status == "closed":
        pool = getattr(request.app.state, "arq_pool", None)
        background.add_task(mailer.absence_limit, settings, meeting_id, pool)
    return updated


@router.post(
    "/meetings/{meeting_id}/minute-taker-handover",
    response_model=MeetingOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def hand_over_protokollant(
    meeting_id: UUID,
    payload: ProtokollantHandoverBody,
    service: ServiceDep,
    principal: ReaderDep,
) -> MeetingOut:
    """Hand the minutes of a live meeting over to another member.

    ``mode=now`` hands over at once. ``mode=next_item`` plans the handover for the
    next forward move of the current agenda item and replaces an older plan. The
    session lead (``session.manage``) or the current protokollant may call it. The
    new protokollant is an active member (403) with ``protocol.write`` (422
    ``protokollant_needs_protocol_write``). 409 ``meeting_not_live`` outside a live
    meeting, 409 ``already_protokollant`` for the current protokollant, 409
    ``no_next_item`` for ``next_item`` on the last agenda item. Writes
    ``protokollant_handover`` and sends ``meeting_state``.
    """
    return await service.hand_over(meeting_id, payload.principal_id, payload.mode, principal)


@router.delete(
    "/meetings/{meeting_id}/minute-taker-handover",
    response_model=MeetingOut,
    responses=_errors(401, 403, 404, 409),
)
async def cancel_protokollant_handover(
    meeting_id: UUID, service: ServiceDep, principal: ReaderDep
) -> MeetingOut:
    """Discard the planned handover of a live meeting.

    The same callers as for the handover. 404 ``no_planned_handover`` without a
    planned handover. Writes ``protokollant_handover`` (mode ``cancel``) and sends
    ``meeting_state``.
    """
    return await service.cancel_handover(meeting_id, principal)


@router.get(
    "/meetings/{meeting_id}/attendance",
    response_model=list[AttendanceOut],
    responses=_errors(401, 403, 404),
)
async def list_attendance(
    meeting_id: UUID,
    attendance: AttendanceDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AttendanceOut]:
    """Attendance roster of the meeting and the status of each entry.

    The roster holds the members of the Gremium, plus each principal with an
    attendance record for the meeting. The reason of an excuse (`note`) goes only
    to the member and to the meeting lead (`canWrite`).

    Only a principal that may read the meeting sees the names and the emails.
    """
    await service.assert_can_read(meeting_id, principal)
    can_write = await service.can_write_meeting(meeting_id, principal)
    return await attendance.roster(meeting_id, principal.sub, can_write=can_write)


@router.put(
    "/meetings/{meeting_id}/attendance/me",
    response_model=list[AttendanceOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def set_own_attendance(
    meeting_id: UUID,
    payload: AttendanceSelfBody,
    attendance: AttendanceDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AttendanceOut]:
    """Report the attendance of the caller (Gremium members only).

    The status is `present` or `excused`, else 422. A `note` (the reason) is
    allowed only with `excused`. The meeting must be `planned` or `live`, else
    409. When the meeting lead set the record, the member cannot change it: 409
    `attendance_set_by_lead`. `present` gives 409 `delegation_active` while
    the caller has a delegation for this meeting.
    """
    can_write = await service.can_write_meeting(meeting_id, principal)
    return await attendance.set_self(
        meeting_id,
        payload.status,
        principal.sub,
        note=payload.clean_note(),
        replace_note=payload.note_given,
        can_write=can_write,
    )


@router.post(
    "/meetings/{meeting_id}/attendance/me/late-excuse",
    response_model=list[AttendanceOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def excuse_own_absence(
    meeting_id: UUID,
    payload: LateExcuseBody,
    attendance: AttendanceDep,
    service: ServiceDep,
    principal: ReaderDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    mailer: MeetingMailerDep,
) -> list[AttendanceOut]:
    """Change the own ``absent`` of a closed meeting to ``excused``.

    The reason (``note``) is required. The window ends ``lateExcuseDays`` days after
    the close (409 ``late_excuse_expired``). A meeting that is not closed answers 409
    ``meeting_not_closed``, a caller without an ``absent`` record 409 ``not_absent``.
    The change writes ``attendance_set`` with ``late: true``, never with the reason.
    The excuse applies at once. The mail ``late_excuse`` tells the persons with
    ``session.manage`` in the Gremium of it, with the reason.
    """
    await service.assert_can_read(meeting_id, principal)
    can_write = await service.can_write_meeting(meeting_id, principal)
    roster = await attendance.excuse_late(
        meeting_id, principal.sub, payload.note, now=datetime.now(UTC), can_write=can_write
    )
    await attendance.session.commit()
    pool = getattr(request.app.state, "arq_pool", None)
    background.add_task(mailer.late_excuse, settings, meeting_id, principal.sub, pool)
    return roster


async def _require_lead(service: MeetingService, meeting_id: UUID, principal: Principal) -> None:
    """Allow only the meeting lead (`canWrite`): manager, protokollant or `protocol.write`."""
    if not await service.can_write_meeting(meeting_id, principal):
        raise ForbiddenError("not allowed to set members' attendance")


@router.put(
    "/meetings/{meeting_id}/attendance/{principal_id}",
    response_model=list[AttendanceOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def set_member_attendance(
    meeting_id: UUID,
    principal_id: UUID,
    payload: AttendanceSetBody,
    attendance: AttendanceDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AttendanceOut]:
    """Set the attendance of a member as the meeting lead (`canWrite`).

    The lead's record wins over the own report of the member. `present`
    gives 409 `delegation_active` while the member has a delegation for this
    meeting. The change writes `attendance_set` without the note.
    """
    await _require_lead(service, meeting_id, principal)
    return await attendance.set_for(
        meeting_id,
        principal_id,
        payload.status,
        principal.sub,
        note=payload.clean_note(),
        replace_note=payload.note_given,
    )


@router.delete(
    "/meetings/{meeting_id}/attendance/{principal_id}",
    response_model=list[AttendanceOut],
    responses=_errors(401, 403, 404, 409),
)
async def reset_member_attendance(
    meeting_id: UUID,
    principal_id: UUID,
    attendance: AttendanceDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AttendanceOut]:
    """Reset the attendance of a member to "open" as the meeting lead (`canWrite`).

    The record goes away, so the member can report again. The reset writes
    `attendance_reset`. A closed meeting gives 409.
    """
    await _require_lead(service, meeting_id, principal)
    return await attendance.reset(meeting_id, principal_id, principal.sub)


@router.get(
    "/meetings/{meeting_id}/agenda",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404),
)
async def list_agenda(
    meeting_id: UUID, agenda: AgendaDep, service: ServiceDep, principal: ReaderDep
) -> list[AgendaItemOut]:
    """Meeting agenda: the assigned applications in order."""
    await service.assert_can_read(meeting_id, principal)
    return await agenda.list(meeting_id)


@router.post(
    "/meetings/{meeting_id}/votes",
    response_model=MeetingOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def open_meeting_vote(
    meeting_id: UUID,
    payload: MeetingVoteOpenBody,
    service: ServiceDep,
    voting: VotingDep,
    agenda: AgendaDep,
    broker: BrokerRestDep,
    principal: ReaderDep,
) -> MeetingOut:
    """Open a live vote on an agenda item of this meeting, or prepare it as a draft.

    The route creates the vote and opens it in one step. With ``draft`` it only
    creates the vote: the question waits as a ``draft`` until
    ``POST /meetings/{id}/votes/{voteId}/open`` opens it. A draft can be prepared in a
    planned or a live meeting, an open vote needs a live meeting (409
    ``meeting_not_started`` / ``meeting_closed``). A draft needs ``canManageVotes``.
    An open vote also needs the protokollant of the meeting (403), because the
    person who keeps the minutes runs the room. An application
    agenda item allows exactly one vote, because that vote fires the pass or fail
    branch on close. An agenda item of a Haushaltsplan allows exactly one vote too: a
    motion of the members, with the quorum of the Gremium. Its version must wait for
    the Gremium of the meeting (409 ``plan_step_not_waiting``), and an accepted vote
    passes the step while a refused vote sends the version back to the draft. A
    free-text agenda item allows several generic questions.
    ``eligibleGroup`` is the Gremium of the meeting. The server derives the quorum
    denominator from the roster (members with ``vote.cast``) and never from client
    input. The route broadcasts ``vote_opened``, or ``meeting_state`` for a draft.

    The lead prepares a draft; only the protokollant opens a vote. The admitted guests vote
    too when the meeting lets them and the item is public; in an election they vote only
    when the lead switches them on. Such a vote has no quorum: only the majority of the cast
    ballots counts. An election and a poll never have an application, so they never fire a
    flow branch. A meeting vote has no casting vote: a tie is ``rejected``, and the body has
    no ``tieBreak`` to change this. Without an explicit percent, the vote inherits the
    percent quorum of the Gremium; a vote with guests and a poll have no quorum. The other
    managers of the meeting see a prepared question at once.

    Every vote is secret: a motion, an election and a poll. ``secret`` false gives 422
    ``open_vote_unavailable``.

    ``repeatOf`` repeats a closed vote of the same agenda item ("erneut abstimmen", see
    ``vote_repeat``): an application item then takes the new vote too. When the new
    vote opens at once, the route first moves the application back into its vote
    state; a prepared repeat does that at its open. 409 ``application_moved_on`` when
    the application changed its status after the closed vote.
    """
    meeting = await service.get(meeting_id, principal)
    if not meeting.can_manage_votes:
        raise ForbiddenError("not allowed to open a vote in this meeting")
    if not payload.draft:
        await service.assert_can_run_votes(meeting_id, principal)
    assert_vote_window(meeting, draft=payload.draft)
    if not payload.draft:
        assert_no_open_vote(meeting)
    item = await agenda.item(meeting_id, payload.agenda_item_id)
    plan_version_id: UUID | None = getattr(item, "plan_version_id", None)
    source = (
        await repeat_source(service.session, meeting_id, item.id, payload.repeat_of)
        if payload.repeat_of is not None
        else None
    )
    if (
        (item.application_id is not None or plan_version_id is not None)
        and source is None
        and await service.agenda_item_has_vote(item.id)
    ):
        raise ConflictError(
            "this application TOP already has a decision vote",
            code="agenda_decision_vote_exists",
        )
    built = await build_meeting_vote(service, meeting, item, payload)
    if plan_version_id is not None:
        await BudgetTreeService(service.session, actor=principal.sub).waiting_plan(
            plan_version_id, meeting.gremium_id
        )
    if item.application_id is not None:
        moved_on = (
            source is not None and await assert_reopenable(service.session, source) is not None
        )
        reopens = moved_on and not payload.draft
        if reopens and source is not None:
            await reopen_application(service.session, source, actor=principal.sub)
        if not moved_on or reopens:
            await assert_application_votable(service, meeting, item.application_id)
    of_plan = built.model_copy(update={"plan_version_id": plan_version_id})
    create = (
        of_plan.model_copy(update={"repeat_of_id": source.id, "attempt": (source.attempt or 1) + 1})
        if source is not None
        else of_plan
    )
    vote = await voting.create_internal(
        item.application_id,
        create,
        meeting_id=meeting_id,
        agenda_item_id=item.id,
        planned_ok=payload.draft,
        actor=principal.sub,
    )
    if payload.draft:
        await service.broadcast_state(meeting_id, principal)
        return await service.get(meeting_id, principal)
    opened = await voting.open(vote.id, now=datetime.now(UTC), actor=principal.sub)
    await BrokerPublisher(broker).vote_opened(opened)
    return await service.get(meeting_id, principal)


@router.post(
    "/meetings/{meeting_id}/votes/{vote_id}/open",
    response_model=MeetingOut,
    responses=_errors(401, 403, 404, 409),
)
async def open_prepared_meeting_vote(
    meeting_id: UUID,
    vote_id: UUID,
    service: ServiceDep,
    voting: VotingDep,
    agenda: AgendaDep,
    broker: BrokerRestDep,
    principal: ReaderDep,
) -> MeetingOut:
    """Open a prepared draft vote of this meeting.

    The caller must hold ``canManageVotes`` and be the protokollant of the meeting
    (403), as for an open create. The meeting must be live. The draft can wait a
    long time, so the route runs the checks of the create again: the application
    must still be in a vote state that the Gremium of the meeting decides, and a
    vote with guests needs a meeting where guests vote and a public agenda item
    (409 ``guests_vote_unavailable``). The quorum denominator comes from the current
    roster, not from the roster at the create. The route broadcasts
    ``vote_opened``. 404 when the meeting has no such vote, 409 when the vote is no
    longer a draft.
    """
    meeting = await service.get(meeting_id, principal)
    if not meeting.can_manage_votes:
        raise ForbiddenError("not allowed to open a vote in this meeting")
    await service.assert_can_run_votes(meeting_id, principal)
    eligible = await draft_open_checks(service, agenda, meeting, vote_id, actor=principal.sub)
    opened = await voting.open(
        vote_id, now=datetime.now(UTC), actor=principal.sub, eligible_count=eligible
    )
    await BrokerPublisher(broker).vote_opened(opened)
    return await service.get(meeting_id, principal)


@router.put(
    "/meetings/{meeting_id}/votes/{vote_id}",
    response_model=MeetingOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def update_meeting_vote(
    meeting_id: UUID,
    vote_id: UUID,
    payload: MeetingVoteBody,
    service: ServiceDep,
    voting: VotingDep,
    agenda: AgendaDep,
    principal: ReaderDep,
) -> MeetingOut:
    """Change a prepared vote: its question, its rules, its candidates or its options.

    The body is the body of the create without ``draft`` and ``repeatOf``. It
    replaces the whole vote, with the checks of the create (``build_meeting_vote``).
    ``agendaItemId`` must name the agenda item of the vote (422
    ``agenda_item_mismatch``): a vote does not move between items. The caller needs
    ``canManageVotes``, as for the prepare. Only a draft changes (409
    ``vote_not_editable``), in a planned or live meeting (409 ``meeting_closed``). The
    route writes ``vote_update`` and broadcasts ``meeting_state``.
    """
    meeting = await service.get(meeting_id, principal)
    if not meeting.can_manage_votes:
        raise ForbiddenError("not allowed to change a vote in this meeting")
    assert_vote_window(meeting, draft=True)
    current = next((v for v in meeting.votes if v.id == vote_id), None)
    if current is None:
        raise NotFoundError(f"vote {vote_id} not found in this meeting")
    if current.agenda_item_id != payload.agenda_item_id:
        raise ValidationProblem(
            "A vote stays on its agenda item.",
            code="agenda_item_mismatch",
            errors=[{"field": "agendaItemId", "msg": "not the agenda item of the vote"}],
        )
    item = await agenda.item(meeting_id, payload.agenda_item_id)
    create = await build_meeting_vote(service, meeting, item, payload)
    await voting.update_draft(vote_id, create, meeting_id=meeting_id, actor=principal.sub)
    await service.broadcast_state(meeting_id, principal)
    return await service.get(meeting_id, principal)


@router.delete(
    "/meetings/{meeting_id}/votes/{vote_id}",
    response_model=MeetingOut,
    responses=_errors(401, 403, 404, 409),
)
async def delete_meeting_vote(
    meeting_id: UUID,
    vote_id: UUID,
    service: ServiceDep,
    voting: VotingDep,
    principal: ReaderDep,
) -> MeetingOut:
    """Delete a vote and its ballots.

    The caller must be the manager, the protokollant, or hold the gremium permission
    ``vote.manage``. A ``draft``, ``cancelled`` or ``closed`` vote can go, in a
    meeting of any status (spec 003140); an open vote gives 409 ``vote_not_deletable``.
    A closed vote of a final protocol gives 409 ``protocol_finalized`` (spec 003142),
    and in a draft protocol its callout leaves the text in the same commit. The rules
    of a closed vote (successor, plan step, application) live in
    ``VotingService.delete``. Every delete writes ``vote_delete``.

    The protocol service is imported locally, because ``protocol`` depends on
    ``livevote``.
    """
    meeting = await service.get(meeting_id, principal)
    if not meeting.can_manage_votes:
        raise ForbiddenError("not allowed to delete a vote in this meeting")
    from app.modules.protocol.service import ProtocolService

    vote = await voting.lock_deletable(vote_id, meeting_id=meeting_id)
    await ProtocolService(service.session).drop_vote_callout(meeting_id, vote)
    await voting.delete(vote_id, meeting_id=meeting_id, actor=principal.sub)
    await service.broadcast_state(meeting_id, principal)
    return await service.get(meeting_id, principal)


@router.get(
    "/meetings/{meeting_id}/agenda/assignable",
    response_model=list[AssignableApplicationOut],
    responses=_errors(401, 403, 404),
)
async def list_assignable(
    meeting_id: UUID, agenda: AgendaDep, service: ServiceDep, principal: ReaderDep
) -> list[AssignableApplicationOut]:
    """Applications of this Gremium in a vote state that are not yet on the agenda."""
    await service.assert_can_read(meeting_id, principal)
    return await agenda.assignable(meeting_id)


async def _budget_scope(session: AsyncSession, principal: Principal) -> set[UUID] | None:
    """Return the Gremien that give the person a view of budgets, or ``None`` for all."""
    return None if has_budget_read(principal) else await gremium_reader_ids(session, principal.sub)


@router.get(
    "/meetings/{meeting_id}/agenda/assignable-plans",
    response_model=AssignablePlansOut,
    responses=_errors(401, 403, 404),
)
async def list_assignable_plans(
    meeting_id: UUID, agenda: AgendaDep, service: ServiceDep, principal: ReaderDep
) -> AssignablePlansOut:
    """The plan versions that the agenda can take and that are not yet on it.

    These are the versions that wait for this Gremium, and the drafts of the budgets
    whose plan the Gremium decides in a step and that the person can read, for a
    reading without a decision. ``decides`` says if the Gremium decides a plan at all,
    so the dialog shows the plans only there (spec 000876).

    Only a person who can edit the agenda reads them (403), because the list names
    plans that the Gremium did not see yet.
    """
    meeting = await service.get(meeting_id, principal)
    if not (meeting.can_write or meeting.can_edit):
        raise ForbiddenError("not allowed to edit the agenda")
    on_agenda = {item.plan_version_id for item in await agenda.list(meeting_id)}
    budget = BudgetTreeService(agenda.session, actor=principal.sub)
    waiting = await budget.waiting_plans(meeting.gremium_id)
    drafts = await budget.reading_plans(
        meeting.gremium_id, await _budget_scope(agenda.session, principal)
    )
    return AssignablePlansOut(
        decides=bool(waiting) or bool(await budget.plan_budget_ids(meeting.gremium_id)),
        plans=tuple(plan for plan in (*waiting, *drafts) if plan.plan_version_id not in on_agenda),
    )


@router.post(
    "/meetings/{meeting_id}/agenda",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def add_agenda_item(
    meeting_id: UUID,
    payload: AgendaAddBody,
    agenda: AgendaDep,
    service: ServiceDep,
    principal: ReaderDep,
    request: Request,
) -> list[AgendaItemOut]:
    """Add an agenda item: an application, a free-text item, a to-do card or a plan.

    With ``planVersionId`` the version of the Haushaltsplan must wait for the decision
    of the Gremium of the meeting (409 ``plan_step_not_waiting``), or be a draft of a
    budget that the person can read (403), for a reading; a second item of the
    same version answers 409 ``plan_already_on_agenda``. The item takes the budget, the
    fiscal year, the version and the step as its title.

    Only the meeting lead or an admin may edit the agenda. A closed meeting answers
    409 ``meeting_closed``. With ``todoId`` the card must be readable (404), live
    and on the board of the meeting gremium (422 ``todo_archived`` /
    ``todo_wrong_board``); a second item of the same card answers 409
    ``todo_already_on_agenda``. The item takes the card title, and the card gets a
    link to the item.

    A to-do card that gets a link makes the board ping it on the to-do live channel, after
    the commit.
    """
    meeting = await service.get(meeting_id, principal)
    if not (meeting.can_write or meeting.can_edit):
        raise ForbiddenError("not allowed to edit the agenda")
    if payload.todo_id is not None:
        todos = TodoService(agenda.session)
        card = await todos.card_for_agenda(payload.todo_id, meeting.gremium_id, principal)
        item = await agenda.add_todo_in_tx(
            meeting_id,
            todo_id=card.id,
            title=card.title,
            non_public=payload.non_public,
            actor=principal.sub,
            estimated_minutes=payload.estimated_minutes,
        )
        await todos.link_agenda_item(card, item.id, principal)
        await agenda.session.commit()
        await publish_pings(todo_broker(request.app.state), todos.pings.drain())
        return await agenda.list(meeting_id)
    if payload.plan_version_id is not None:
        budget = BudgetTreeService(agenda.session, actor=principal.sub)
        plan = await budget.reading_plan(
            payload.plan_version_id,
            meeting.gremium_id,
            await _budget_scope(agenda.session, principal),
        ) or await budget.waiting_plan(payload.plan_version_id, meeting.gremium_id)
        await agenda.add_plan_in_tx(
            meeting_id,
            plan_version_id=plan.plan_version_id,
            title=plan.title,
            non_public=payload.non_public,
            actor=principal.sub,
            estimated_minutes=payload.estimated_minutes,
        )
        await agenda.session.commit()
        return await agenda.list(meeting_id)
    return await agenda.add(
        meeting_id,
        payload.application_id,
        payload.title,
        non_public=payload.non_public,
        actor=principal.sub,
        description=payload.description,
        estimated_minutes=payload.estimated_minutes,
    )


@router.delete(
    "/meetings/{meeting_id}/agenda/{item_id}",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404, 409),
)
async def remove_agenda_item(
    meeting_id: UUID,
    item_id: UUID,
    agenda: AgendaDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AgendaItemOut]:
    """Remove an agenda item.

    Only the meeting lead or an admin may edit the agenda. A closed meeting answers
    409 ``meeting_closed``. An item with an open or closed vote answers 409
    ``agenda_item_has_vote``. The draft and cancelled votes of the item go with it.
    To delete them the caller also needs ``canManageVotes``, as on
    ``DELETE /meetings/{id}/votes/{voteId}``, else 403.
    """
    meeting = await service.get(meeting_id, principal)
    if not (meeting.can_write or meeting.can_edit):
        raise ForbiddenError("not allowed to edit the agenda")
    return await agenda.remove(
        meeting_id,
        item_id,
        actor=principal.sub,
        may_delete_votes=meeting.can_manage_votes,
    )


@router.put(
    "/meetings/{meeting_id}/agenda/order",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def reorder_agenda(
    meeting_id: UUID,
    payload: AgendaReorderBody,
    agenda: AgendaDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AgendaItemOut]:
    """Reorder the agenda items.

    Only the meeting lead or an admin may edit the agenda. A closed meeting answers
    409 ``meeting_closed``.
    """
    meeting = await service.get(meeting_id, principal)
    if not (meeting.can_write or meeting.can_edit):
        raise ForbiddenError("not allowed to edit the agenda")
    return await agenda.reorder(meeting_id, payload.item_ids, actor=principal.sub)


@router.patch(
    "/meetings/{meeting_id}/agenda/{item_id}",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def set_agenda_body(
    meeting_id: UUID,
    item_id: UUID,
    payload: AgendaBodyBody,
    agenda: AgendaDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AgendaItemOut]:
    """Set the markdown body or the title of an agenda item.

    The per-item editor calls this route. Only the meeting lead or an admin may
    edit the agenda (``canWrite``). The body needs a planned or live meeting, or a
    closed meeting whose protocol is still a draft: the minute-taker can write
    the minutes before the start. A rename follows the same window (spec 000982).
    The service answers 409 ``protocol_final`` otherwise.

    In a live meeting with a protokollant only the protokollant writes the body (403
    ``not_protokollant``). Two writers in one text overwrite each other, and a reader
    with ``canWrite`` (the meeting lead) once saved the stale text of its own view.

    A save of the text alone sends ``agenda_changed``, because the protokollant saves
    on every pause in typing and the followers then need the agenda only. A change of
    the title or of the non-public mark sends ``meeting_state``: the guest channel reads
    the visibility of the votes again on it.
    """
    meeting = await service.get(meeting_id, principal)
    if not (meeting.can_write or meeting.can_edit):
        raise ForbiddenError("not allowed to edit the agenda")
    if payload.body is not None:
        _assert_live_minutes_writer(meeting)
    items = await agenda.set_body(
        meeting_id,
        item_id,
        body=payload.body,
        title=payload.title,
        non_public=payload.non_public,
        actor=principal.sub,
    )
    if payload.title is None and payload.non_public is None:
        await service.broadcast_agenda(meeting_id, item_id)
    else:
        await service.broadcast_state(meeting_id, principal)
    return items


@router.put(
    "/meetings/{meeting_id}/agenda/{item_id}/duration",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def set_agenda_duration(
    meeting_id: UUID,
    item_id: UUID,
    payload: AgendaDurationBody,
    agenda: AgendaDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AgendaItemOut]:
    """Set or clear the estimated duration of an agenda item (spec 001140).

    Only the meeting lead or an admin may edit the agenda (``canWrite``). A closed
    meeting answers 409 ``meeting_closed``, as an add or a move does. The time plan of
    the agenda reads the durations (spec 001141). Sends ``agenda_changed``.
    """
    meeting = await service.get(meeting_id, principal)
    if not (meeting.can_write or meeting.can_edit):
        raise ForbiddenError("not allowed to edit the agenda")
    await agenda.set_duration_in_tx(meeting_id, item_id, payload.minutes, actor=principal.sub)
    await agenda.session.commit()
    await service.broadcast_agenda(meeting_id, item_id)
    return await agenda.list(meeting_id)


@router.put(
    "/meetings/{meeting_id}/agenda/{item_id}/done",
    response_model=list[AgendaItemOut],
    responses=_errors(401, 403, 404, 409, 422),
)
async def set_agenda_done(
    meeting_id: UUID,
    item_id: UUID,
    payload: AgendaDoneBody,
    agenda: AgendaDep,
    service: ServiceDep,
    principal: ReaderDep,
) -> list[AgendaItemOut]:
    """Set or remove the done mark of an agenda item ("TOP abhaken").

    The gate is the gate of the item text: ``canWrite``, and in a live meeting with a
    protokollant only the protokollant (403 ``not_protokollant``). A closed meeting
    whose protocol is no longer a draft answers 409 ``protocol_final``. Writes
    ``agenda_item_done`` or ``agenda_item_reopened`` and sends ``agenda_changed``.
    """
    meeting = await service.get(meeting_id, principal)
    if not meeting.can_write:
        raise ForbiddenError("not allowed to edit the agenda")
    _assert_live_minutes_writer(meeting)
    items = await agenda.set_done(meeting_id, item_id, done=payload.done, actor=principal.sub)
    await service.broadcast_agenda(meeting_id, item_id)
    return items


def _assert_live_minutes_writer(meeting: MeetingOut) -> None:
    """Refuse a minutes write of a live meeting by anybody but its protokollant.

    The item text and the done mark follow this rule. Two writers in one text
    overwrite each other, and a reader with ``canWrite`` (the meeting lead) once saved
    the stale text of its own view.

    Raises:
        ForbiddenError: The meeting is live, has a protokollant, and the caller is
            not the protokollant (``not_protokollant``).
    """
    if (
        meeting.status == "live"
        and meeting.protokollant_id is not None
        and not meeting.is_protokollant
    ):
        raise ForbiddenError(
            "only the protokollant writes the minutes of a live meeting",
            code="not_protokollant",
        )


async def _require_manage(service: MeetingService, meeting_id: UUID, principal: Principal) -> None:
    """Allow only the meeting lead with ``session.manage`` in the gremium (or admin)."""
    gremium_id = await service.meeting_gremium_id(meeting_id)
    if not await service.can_manage(gremium_id, principal):
        raise ForbiddenError("not allowed to manage the guests of this meeting")


@router.get(
    "/meetings/{meeting_id}/guests",
    response_model=list[MeetingGuestOut],
    responses=_errors(401, 403, 404),
)
async def list_meeting_guests(
    meeting_id: UUID, service: ServiceDep, guests: GuestServiceDep, principal: ReaderDep
) -> list[MeetingGuestOut]:
    """List the join requests and the guests of a public meeting.

    The open requests come first. Only the meeting lead (``session.manage``) sees the
    names.
    """
    await _require_manage(service, meeting_id, principal)
    return await guests.list(meeting_id)


@router.post(
    "/meetings/{meeting_id}/guests/admit-all",
    response_model=list[MeetingGuestOut],
    responses=_errors(401, 403, 404, 409),
)
async def admit_all_meeting_guests(
    meeting_id: UUID, service: ServiceDep, guests: GuestServiceDep, principal: ReaderDep
) -> list[MeetingGuestOut]:
    """Admit every waiting guest. Writes ``guest_admit_all`` with the count."""
    await _require_manage(service, meeting_id, principal)
    return await guests.admit_all(meeting_id, actor_sub=principal.sub)


@router.post(
    "/meetings/{meeting_id}/guests/{guest_id}/admit",
    response_model=MeetingGuestOut,
    responses=_errors(401, 403, 404, 409),
)
async def admit_meeting_guest(
    meeting_id: UUID,
    guest_id: UUID,
    service: ServiceDep,
    guests: GuestServiceDep,
    principal: ReaderDep,
) -> MeetingGuestOut:
    """Admit a waiting guest. 409 ``guest_not_pending`` for any other status.

    A guest admitted while a vote with guests is open votes in it too.
    """
    await _require_manage(service, meeting_id, principal)
    return await guests.admit(meeting_id, guest_id, actor_sub=principal.sub)


@router.post(
    "/meetings/{meeting_id}/guests/{guest_id}/reject",
    response_model=MeetingGuestOut,
    responses=_errors(401, 403, 404, 409),
)
async def reject_meeting_guest(
    meeting_id: UUID,
    guest_id: UUID,
    service: ServiceDep,
    guests: GuestServiceDep,
    principal: ReaderDep,
) -> MeetingGuestOut:
    """Reject a waiting guest. The device may ask again after 3 minutes."""
    await _require_manage(service, meeting_id, principal)
    return await guests.reject(meeting_id, guest_id, actor_sub=principal.sub)


@router.post(
    "/meetings/{meeting_id}/guests/{guest_id}/remove",
    response_model=MeetingGuestOut,
    responses=_errors(401, 403, 404, 409),
)
async def remove_meeting_guest(
    meeting_id: UUID,
    guest_id: UUID,
    service: ServiceDep,
    guests: GuestServiceDep,
    principal: ReaderDep,
) -> MeetingGuestOut:
    """Remove an admitted guest. The cast ballots stay counted."""
    await _require_manage(service, meeting_id, principal)
    return await guests.remove(meeting_id, guest_id, actor_sub=principal.sub)


@router.post(
    "/meetings/{meeting_id}/guests/{guest_id}/rename",
    response_model=MeetingGuestOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def rename_meeting_guest(
    meeting_id: UUID,
    guest_id: UUID,
    payload: GuestNameBody,
    service: ServiceDep,
    guests: GuestServiceDep,
    principal: ReaderDep,
) -> MeetingGuestOut:
    """Give a guest another name. The audit entry holds the guest id only."""
    await _require_manage(service, meeting_id, principal)
    return await guests.rename(meeting_id, guest_id, payload.display_name, actor_sub=principal.sub)


@router.get(
    "/meetings/{meeting_id}/join-link",
    response_model=JoinLinkOut,
    responses=_errors(401, 403, 404, 409),
)
async def get_meeting_join_link(
    meeting_id: UUID, service: ServiceDep, guests: GuestServiceDep, principal: ReaderDep
) -> JoinLinkOut:
    """Return the join link and its QR code; 409 when the meeting is not public."""
    await _require_manage(service, meeting_id, principal)
    return await guests.join_link(meeting_id)


@router.post(
    "/meetings/{meeting_id}/join-code/rotate",
    response_model=JoinLinkOut,
    responses=_errors(401, 403, 404, 409),
)
async def rotate_meeting_join_code(
    meeting_id: UUID, service: ServiceDep, guests: GuestServiceDep, principal: ReaderDep
) -> JoinLinkOut:
    """Replace the join code. The old link stops working; open requests are void.

    The admitted guests stay. Writes ``meeting_join_code_rotated``.
    """
    await _require_manage(service, meeting_id, principal)
    return await guests.rotate(meeting_id, actor_sub=principal.sub)


async def _authorize(
    websocket: WebSocket,
    meeting_id: UUID,
    principal: Principal | None,
    meetings: MeetingService,
    *,
    beamer: bool,
) -> tuple[Principal, bool] | None:
    """Check the handshake authentication and the RBAC.

    The voter channel admits active Gremium members and the external substitutes that hold a
    delegation for this meeting. The vote right itself is gated separately through the
    gremium ``vote.cast`` and the delegation check. The read-only beamer channel needs
    ``session.manage`` in the Gremium of the meeting, or the admin role.

    Returns:
        The principal and its ``canManage`` flag (the guest events with names
        reach only the meeting lead), or ``None`` when the socket is already closed.
    """
    if principal is None:
        await websocket.close(code=WS_UNAUTHENTICATED)
        return None
    try:
        meeting = await meetings.get(meeting_id, principal)
    except NotFoundError:
        await websocket.close(code=WS_NOT_FOUND)
        return None
    eligible = (
        await meetings.can_manage(meeting.gremium_id, principal)
        if beamer
        else await meetings.is_participant(meeting_id, meeting.gremium_id, principal)
    )
    if not eligible:
        await websocket.accept()
        await websocket.send_json(ErrorEvent(code="not_eligible").dump())
        await websocket.close(code=WS_FORBIDDEN)
        return None
    return principal, meeting.can_manage


async def _serve(
    websocket: WebSocket,
    meeting_id: UUID,
    principal: Principal | None,
    meetings: MeetingService,
    voting: VotingService,
    broker: MeetingBroker,
    locker: Locker,
    *,
    beamer: bool,
) -> None:
    """Authorize the handshake, then run one live connection.

    The handshake reads the session, the principal and the meeting. That transaction ends
    before the socket opens, because the socket keeps its request session for its whole
    life, and an open transaction would hold a pool connection.

    The connection cap per meeting and principal applies before the accept, so a flooding
    client never opens a socket. Above the cap the server sends a ``too_many_connections``
    frame and closes with 4403, the code that the RBAC rejection also uses.
    """
    try:
        authorization = await _authorize(websocket, meeting_id, principal, meetings, beamer=beamer)
    finally:
        await voting.session.rollback()
    if authorization is None:
        return
    authorized, can_manage = authorization
    if not _try_acquire_slot(meeting_id, authorized.sub):
        await websocket.accept()
        await websocket.send_json(ErrorEvent(code="too_many_connections").dump())
        await websocket.close(code=WS_FORBIDDEN)
        return
    try:
        await websocket.accept()
        await LiveVoteConnection(
            websocket,
            meeting_id,
            beamer=beamer,
            principal=authorized,
            meetings=meetings,
            voting=voting,
            broker=broker,
            locker=locker,
            can_manage=can_manage,
        ).run()
    finally:
        _release_slot(meeting_id, authorized.sub)


@router.websocket("/ws/meetings/{meeting_id}")
async def meeting_socket(
    websocket: WebSocket,
    meeting_id: UUID,
    principal: WsPrincipalDep,
    meetings: MeetingServiceWsDep,
    voting: VotingServiceWsDep,
    broker: BrokerWsDep,
    locker: LockerWsDep,
) -> None:
    """Voter channel: live state, ``cast`` (lock + unique), ``subscribe`` (reconnect)."""
    await _serve(websocket, meeting_id, principal, meetings, voting, broker, locker, beamer=False)


@router.websocket("/ws/meetings/{meeting_id}/projector")
async def beamer_socket(
    websocket: WebSocket,
    meeting_id: UUID,
    principal: WsPrincipalDep,
    meetings: MeetingServiceWsDep,
    voting: VotingServiceWsDep,
    broker: BrokerWsDep,
    locker: LockerWsDep,
) -> None:
    """Read-only beamer stream: only ``meeting_state|vote_opened|vote_tally|vote_closed``."""
    await _serve(websocket, meeting_id, principal, meetings, voting, broker, locker, beamer=True)
