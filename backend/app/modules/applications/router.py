"""Applications API router.

The create route is public and ALTCHA-guarded. The other routes accept an
applicant or a principal. They cover the detail view, the patch that writes a
new version, the timeline, the versions and the comments.
Only a principal reads the PII and the internal comments.
"""

from __future__ import annotations

import json
from collections.abc import Awaitable, Callable
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID
from zoneinfo import ZoneInfo

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response, status

from app.db import get_sessionmaker
from app.deps import (
    Applicant,
    DbSession,
    Principal,
    SettingsDep,
    get_current_principal,
    require_applicant,
    require_principal,
)
from app.modules.applications import email_login
from app.modules.applications.access import (
    ARCHIVE_PERMISSION,
    DELETE_PERMISSION,
    EDIT_ANY_PERMISSION,
    MANAGE_PERMISSION,
    Access,
    can_read_pii,
    principal_reads_all,
    principal_reads_pii,
    require_app_edit,
    require_app_read,
    require_app_view,
    resolve_app_read,
)
from app.modules.applications.captured_mail import notify_application_captured
from app.modules.applications.mail_data import resolve_application_lang
from app.modules.applications.mention_mails import notify_comment_mentions
from app.modules.applications.observers import observed_ids
from app.modules.applications.schemas import (
    ApplicantApplicationsOut,
    ApplicantCandidateOut,
    ApplicationCreate,
    ApplicationCreated,
    ApplicationListItem,
    ApplicationOut,
    ApplicationPatch,
    BulkCommentCreate,
    CommentCreate,
    CommentOut,
    CommentPatch,
    OnBehalfCreate,
    TimelineEventOut,
    TypeChangeIn,
    TypeChangePreviewOut,
    VersionOut,
)
from app.modules.applications.service import ApplicationsService
from app.modules.applications.type_audience import TypeGate, get_type_gate
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.people import PersonRef
from app.modules.document_store.service import drop_keys
from app.modules.files.service import FilesService
from app.modules.flow.dispatch import ActionDispatcher
from app.modules.flow.router import get_action_dispatcher, get_flow_service
from app.modules.flow.schemas import BulkItemResult, BulkResult
from app.modules.flow.service import FlowService
from app.modules.forms.schemas import EffectiveFormOut
from app.modules.notifications.chat_mail import comment_mail_text
from app.modules.notifications.provider import mail_queue_from_pool
from app.modules.notifications.service import NotificationService
from app.settings import Settings
from app.shared.antiabuse import (
    enforce_application_payload_limit,
    rate_limit_applicant_search,
    rate_limit_applications,
    verify_altcha_unless_authenticated,
)
from app.shared.errors import (
    AppError,
    ForbiddenError,
    PayloadTooLargeError,
    ProblemDetail,
    ValidationProblem,
)
from app.shared.paging import Page, PageParams

router = APIRouter(tags=["applications"])

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}

#: Anti-DoS cap for the synchronous XLSX export. The request builds the whole workbook
#: in memory. A larger result set answers 413, and the user must narrow the filter.
EXPORT_MAX_ROWS = 10_000


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_applications_service(session: DbSession) -> ApplicationsService:
    """Build the applications service of a request."""
    return ApplicationsService(session)


ServiceDep = Annotated[ApplicationsService, Depends(get_applications_service)]
TypeGateDep = Annotated[TypeGate, Depends(get_type_gate)]
FlowServiceDep = Annotated[FlowService, Depends(get_flow_service)]


async def _deliver_magic_link(
    settings: Settings, email: str, application_id: UUID, pool: object
) -> None:
    """Issue and send the login link for a new application in its own session.

    This runs as a background task after the 201 response. The link is the e-mail
    login of the address (`email_login.issue_confirm_link`): it opens every Antrag of
    the address and ends with the confirmation window. The mail is in the language
    of the application, because this is the first mail the applicant gets and it
    gates the confirmation. The mail queue delivers the message. Without an arq
    pool, `NotificationService` logs the mail and drops it.
    """
    queue = mail_queue_from_pool(pool)  # type: ignore[arg-type]
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as db:
        link = await email_login.issue_confirm_link(db, settings, email=email)
        lang = await resolve_application_lang(db, application_id=application_id, settings=settings)
        await NotificationService(db, queue=queue, settings=settings).send_email_login(
            email=email, link=link, lang=lang
        )
        await db.commit()


MagicLinkSender = Callable[[Settings, str, UUID, object], Awaitable[None]]


def get_magic_link_sender() -> MagicLinkSender:
    """Return the injectable magic-link sender that a test can override."""
    return _deliver_magic_link


@router.post(
    "/applications",
    response_model=ApplicationCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[
        Depends(enforce_application_payload_limit),
        Depends(rate_limit_applications),
        Depends(verify_altcha_unless_authenticated),
    ],
    responses=_errors(400, 403, 404, 413, 422, 429),
)
async def create_application(
    payload: ApplicationCreate,
    service: ServiceDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    principal: Annotated[Principal | None, Depends(get_current_principal)],
    send_magic_link: Annotated[MagicLinkSender, Depends(get_magic_link_sender)],
    dispatcher: Annotated[ActionDispatcher, Depends(get_action_dispatcher)],
    gate: TypeGateDep,
    session: DbSession,
) -> ApplicationCreated:
    """Create an application.

    The route splits out the PII, writes version 1 and enqueues the magic-link
    mail. A logged-in user needs no ALTCHA. The route derives a missing
    ``applicantEmail`` or ``applicantName`` from the account and audits the
    ``sub`` of that account as the actor. An anonymous submission requires
    ALTCHA and ``applicantEmail``.

    A logged-in submission with the account email is confirmed at once, and its
    flow starts in this request. An anonymous submission rests in the flow until
    the magic-link verify. So does a logged-in submission for another email
    address (compared without case): the account does not prove that the
    person owns that address.

    ``attachmentIds`` and ``draftToken`` bind the draft uploads of the wizard
    (``POST /apply/attachments``) in the same transaction. A missing,
    expired, foreign or infected draft answers 422 and names the ids. A draft
    whose scan is still pending is allowed; it stays quarantined.

    The body cap answers 413. It bounds Content-Length and reads the body under a cap, also
    for a chunked body. The authoritative check on the serialized field values runs after
    parsing and does not depend on Content-Length. ALTCHA applies to an anonymous submission
    only. An explicit identity value wins over the logged-in account. The route answers 400
    for malformed JSON or an invalid ALTCHA, 413 for a body that is too large, 422 for a
    failed form or schema validation and 429 at the rate limit.

    ``predecessorId`` links a Vorgänger. Only a logged-in caller who reads it may name it
    (403 otherwise), and it must have the same type (422).
    """
    if len(json.dumps(payload.data)) > settings.max_application_payload_bytes:
        raise PayloadTooLargeError(
            f"Application data exceeds {settings.max_application_payload_bytes} bytes."
        )
    email = (
        str(payload.applicant_email)
        if payload.applicant_email
        else (principal.email if principal else None)
    )
    if not email:
        raise ValidationProblem(
            "Applicant email required.",
            errors=[{"field": "applicantEmail", "msg": "required for anonymous submissions"}],
        )
    name = (
        principal.display_name
        if principal and not payload.applicant_name
        else payload.applicant_name
    )
    await gate(session, principal, payload.type_id)
    if payload.predecessor_id is not None:
        if principal is None:
            raise ForbiddenError("A Vorgänger needs a login.")
        await resolve_app_read(service.session, payload.predecessor_id, principal, None)
    filled = payload.model_copy(update={"applicant_email": email, "applicant_name": name})
    actor = principal.sub if principal else "applicant"
    email_confirmed = (
        principal is not None
        and principal.email is not None
        and principal.email.casefold() == email.casefold()
    )

    app, link_email = await service.create(
        filled,
        actor=actor,
        dispatcher=dispatcher,
        email_confirmed=email_confirmed,
        draft_pepper=settings.magic_link_secret,
    )
    pool = getattr(request.app.state, "arq_pool", None)
    background.add_task(send_magic_link, settings, link_email, app.id, pool)
    return ApplicationCreated(applicationId=app.id)


#: The permission of the capture on behalf of an applicant.
CREATE_ON_BEHALF_PERMISSION = "application.create_on_behalf"

OnBehalfCapturer = Annotated[Principal, Depends(require_principal(CREATE_ON_BEHALF_PERMISSION))]


async def _deliver_capture_mail(
    settings: Settings, email: str, application_id: UUID, guest: bool, pool: object
) -> None:
    """Send the mail to the applicant of a captured application (background task)."""
    await notify_application_captured(
        queue=mail_queue_from_pool(pool),  # type: ignore[arg-type]
        settings=settings,
        application_id=application_id,
        email=email,
        guest=guest,
    )


CaptureMailSender = Callable[[Settings, str, UUID, bool, object], Awaitable[None]]


def get_capture_mail_sender() -> CaptureMailSender:
    """Return the injectable sender of the capture mail that a test can override."""
    return _deliver_capture_mail


@router.post(
    "/applications/on-behalf",
    response_model=ApplicationCreated,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(enforce_application_payload_limit)],
    responses=_errors(401, 403, 404, 413, 422),
)
async def create_application_on_behalf(
    payload: OnBehalfCreate,
    service: ServiceDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    principal: OnBehalfCapturer,
    send_capture_mail: Annotated[CaptureMailSender, Depends(get_capture_mail_sender)],
    dispatcher: Annotated[ActionDispatcher, Depends(get_action_dispatcher)],
    gate: TypeGateDep,
    session: DbSession,
) -> ApplicationCreated:
    """Capture and submit an application on behalf of an applicant.

    The applicant is an account (``applicantPrincipalId``) or a guest
    (``applicantName`` and ``applicantEmail``). The application belongs to the
    applicant exactly as after an own submission: an account owns it through
    ``created_by``, a guest reads it through the magic link. The capturing person
    shows only in the history and in the audit log (``application_create_on_behalf``).

    The data goes through the validation of a normal submission against the effective
    form. The application is confirmed at once and its flow starts in this request.
    ``receivedOn`` defaults to today in the local timezone and must not lie in the
    future or more than a year back. A guest e-mail of an active account (without
    case) makes the application an account application of that account. After the
    commit the applicant gets the mail ``application_captured``: an account gets the
    normal link, a guest a magic link.

    The body cap applies. The rate limit and ALTCHA do not, because the route needs a
    session with ``application.create_on_behalf``. When a guest e-mail turned the
    application into an account application, the owner decides the link of the mail, not the
    request. ``predecessorId`` links a Vorgänger that the capturing person reads.
    """
    if len(json.dumps(payload.data)) > settings.max_application_payload_bytes:
        raise PayloadTooLargeError(
            f"Application data exceeds {settings.max_application_payload_bytes} bytes."
        )
    if payload.predecessor_id is not None:
        await resolve_app_read(service.session, payload.predecessor_id, principal, None)
    today = datetime.now(ZoneInfo(settings.local_timezone)).date()
    app, email = await service.create_on_behalf(
        payload,
        actor=principal.sub,
        today=today,
        dispatcher=dispatcher,
        draft_pepper=settings.magic_link_secret,
    )
    pool = getattr(request.app.state, "arq_pool", None)
    guest = app.created_by is None
    background.add_task(send_capture_mail, settings, email, app.id, guest, pool)
    return ApplicationCreated(applicationId=app.id)


@router.get(
    "/applications/on-behalf/applicants",
    response_model=list[ApplicantCandidateOut],
    dependencies=[Depends(rate_limit_applicant_search)],
    responses=_errors(401, 403, 429),
)
async def search_on_behalf_applicants(
    service: ServiceDep,
    _principal: OnBehalfCapturer,
    q: Annotated[str, Query(max_length=200)] = "",
) -> list[ApplicantCandidateOut]:
    """Search the accounts that the capture dialog offers as the applicant.

    The search matches the name and the e-mail of the active accounts. It needs at
    least two characters and returns at most 20 accounts. The route needs
    ``application.create_on_behalf``, because it discloses e-mail addresses, and it
    has a limit per principal (``rl_applicant_search_per_hour``, 429).
    """
    return await service.search_applicants(q)


@router.get(
    "/applications/tasks",
    response_model=list[ApplicationListItem],
    responses=_errors(401, 403),
)
async def list_tasks(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> list[ApplicationListItem]:
    """List the open tasks of the principal.

    A task is an application that the principal can read (the rule of
    ``GET /applications``) and act on now: an open vote that takes a ballot of the
    principal, or a manual transition with ``requiresAction`` that the transition
    routes let the principal fire. The dashboard and the task badge of the
    navigation read this list.
    """
    return await service.list_tasks(principal)


@router.get(
    "/applications",
    response_model=Page[ApplicationListItem],
    responses=_errors(401, 403),
)
async def list_applications(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
    page: Annotated[PageParams, Depends()],
    state_ids: Annotated[list[UUID] | None, Query(alias="state")] = None,
    gremium_id: Annotated[UUID | None, Query(alias="gremium")] = None,
    type_id: Annotated[UUID | None, Query(alias="type")] = None,
    budget_id: Annotated[UUID | None, Query(alias="budget")] = None,
    q: Annotated[str | None, Query()] = None,
    amount_min: Annotated[Decimal | None, Query(alias="amountMin", ge=0)] = None,
    amount_max: Annotated[Decimal | None, Query(alias="amountMax", ge=0)] = None,
    created_from: Annotated[date | None, Query(alias="createdFrom")] = None,
    created_to: Annotated[date | None, Query(alias="createdTo")] = None,
    sort: Annotated[Literal["createdAt", "amount", "stateSince"], Query()] = "createdAt",
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
    mine: Annotated[bool, Query()] = False,
    archived: Annotated[Literal["false", "true", "all"], Query()] = "false",
) -> Page[ApplicationListItem]:
    """List applications with filters, sorting and paging.

    A principal without ``application.read`` and without the admin role sees the
    own applications (``created_by``) plus the committee read scope.
    ``mine=true`` forces the pure owner filter, also for an authorized reader.

    ``archived`` hides archived applications by default. A tri-state string rather than a
    boolean, because "only the archived ones" and "both" are different questions and a
    boolean can only answer one of them.

    ``state`` can repeat: ``?state=a&state=b`` lists the applications in state
    ``a`` or ``b``. Each item carries ``stateSince``. ``sort=stateSince`` sorts by
    that time, so a list that shows the date of the last status change is in the order
    of that date.

    ``mine=true`` exists because a principal with ``application.read`` otherwise sees every
    application. The read check goes through ``Principal.has``, the single RBAC chokepoint:
    it grants every right to the admin role AND applies the OAuth scope cap. A direct read
    of ``principal.roles`` skips the cap, so a narrowly scoped agent token would read as a
    full admin. The committee read scope applies to a restricted principal only, and
    ``mine`` stays owner-only. A reader without the PII right must not find an application
    by the value of an ``isPII`` field. The own applications stay searchable in full.
    """
    can_read = principal_reads_all(principal)
    restricted = not can_read and not mine
    return await service.list_applications(
        state_ids=state_ids,
        gremium_id=gremium_id,
        type_id=type_id,
        budget_id=budget_id,
        q=q,
        archived={"false": False, "true": True, "all": None}[archived],
        amount_min=amount_min,
        amount_max=amount_max,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
        order=order,
        owner_sub=principal.sub if (mine or not can_read) else None,
        committee_sub=principal.sub if restricted else None,
        observer_email=principal.email,
        hide_pii_in_search=not can_read,
        limit=page.limit,
        offset=page.offset,
    )


@router.get(
    "/applications/export.xlsx",
    responses=_errors(401, 403, 413),
)
async def export_applications_xlsx(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("application.export"))],
    state_ids: Annotated[list[UUID] | None, Query(alias="state")] = None,
    gremium_id: Annotated[UUID | None, Query(alias="gremium")] = None,
    type_id: Annotated[UUID | None, Query(alias="type")] = None,
    budget_id: Annotated[UUID | None, Query(alias="budget")] = None,
    q: Annotated[str | None, Query()] = None,
    amount_min: Annotated[Decimal | None, Query(alias="amountMin", ge=0)] = None,
    amount_max: Annotated[Decimal | None, Query(alias="amountMax", ge=0)] = None,
    created_from: Annotated[date | None, Query(alias="createdFrom")] = None,
    created_to: Annotated[date | None, Query(alias="createdTo")] = None,
    sort: Annotated[Literal["createdAt", "amount", "stateSince"], Query()] = "createdAt",
    order: Annotated[Literal["asc", "desc"], Query()] = "desc",
    archived: Annotated[Literal["false", "true", "all"], Query()] = "false",
) -> Response:
    """Export the application list as ``.xlsx``.

    The filters work as in ``GET /applications``, also the repeated ``state`` and
    ``archived``. The workbook holds no form field values, so it holds no ``isPII``
    field either.

    An exporter without the PII right must not filter on ``isPII`` values. The query asks
    for one row over the cap, so it detects "more than ``EXPORT_MAX_ROWS``" even when it
    does not count ``total``. A result set over the cap answers 413 instead of building a
    huge workbook in the request.
    """
    from app.shared.xlsx import XLSX_MEDIA_TYPE, build_applications_workbook

    page = await service.list_applications(
        state_ids=state_ids,
        gremium_id=gremium_id,
        type_id=type_id,
        budget_id=budget_id,
        q=q,
        amount_min=amount_min,
        amount_max=amount_max,
        created_from=created_from,
        created_to=created_to,
        archived={"false": False, "true": True, "all": None}[archived],
        sort=sort,
        order=order,
        hide_pii_in_search=not principal_reads_pii(principal),
        limit=EXPORT_MAX_ROWS + 1,
        offset=0,
    )
    if page.total > EXPORT_MAX_ROWS or len(page.items) > EXPORT_MAX_ROWS:
        raise PayloadTooLargeError(
            f"Export exceeds {EXPORT_MAX_ROWS} rows; please narrow the filter."
        )
    type_names, gremium_names = await service.name_maps()
    data = build_applications_workbook(
        page.items, type_names=type_names, gremium_names=gremium_names
    )
    await audit_record(
        service.session,
        actor=principal.sub,
        action=AuditAction.EXPORT,
        target_type="export",
        target_id="applications.xlsx",
        data={"rows": len(page.items)},
    )
    await service.session.commit()
    return Response(
        content=data,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="applications.xlsx"'},
    )


@router.get(
    "/applications/{application_id}",
    response_model=ApplicationOut,
    responses=_errors(401, 403, 404),
)
async def get_application(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_view)],
) -> ApplicationOut:
    """Read an application.

    Only a principal gets the applicant block and the internal view. A reader
    without the PII right (``application.read``, ``application.read_all``, admin,
    or the own application) gets ``data`` without the ``isPII`` fields and no
    applicant block. ``stateSince`` is the time of the last status change.

    The applicant block goes to a principal with the PII right, also to the logged-in
    creator. The magic-link applicant gets none. ``canEditLocked`` is true for a
    holder of ``application.edit_any``, whose edit the state lock does not stop.

    An observer gets ``observer: true``, ``submittedBy`` with the applicant name, no
    edit flag, no applicant block and no ``isPII`` field.
    """
    principal = access.principal if not access.is_observer else None
    pii = await can_read_pii(service.session, access)
    return await service.get(
        access.application_id,
        include_pii=principal is not None and pii,
        requester_sub=principal.sub if principal is not None else None,
        requester_can_manage=principal.has("application.manage")
        if principal is not None
        else False,
        requester_edits_any=principal is not None and principal.has(EDIT_ANY_PERMISSION),
        allow_unconfirmed=access.is_owning_applicant,
        strip_pii_fields=not pii,
        applicant_view=access.is_applicant_view,
        magic_link_view=access.is_owning_applicant,
        observer=access.is_observer,
    )


@router.get(
    "/applications/{application_id}/form",
    response_model=EffectiveFormOut,
    responses=_errors(401, 403, 404),
)
async def get_application_form(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_view)],
) -> EffectiveFormOut:
    """Return the effective form of the pinned version of the application.

    The detail view shows and edits the same field set that validates the
    answers. This holds after a later form change.
    """
    return await service.effective_form(
        access.application_id, allow_unconfirmed=access.is_owning_applicant
    )


@router.patch(
    "/applications/{application_id}",
    response_model=ApplicationOut,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def patch_application(
    payload: ApplicationPatch,
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_edit)],
) -> ApplicationOut:
    """Update the application data as a new version.

    A locked state answers 409, unless the caller holds ``application.edit_any``.

    An editor without the PII right cannot see the ``isPII`` fields. The
    patch keeps their stored values, so a form that was read without them does
    not erase them.
    """
    bypass = access.principal is not None and access.principal.has(EDIT_ANY_PERMISSION)
    return await service.patch(
        access.application_id,
        payload.data,
        changed_by=access.actor,
        bypass_state_lock=bypass,
        allow_unconfirmed=access.is_owning_applicant,
        preserve_pii=not await can_read_pii(service.session, access),
    )


@router.delete(
    "/applications/{application_id}",
    status_code=204,
    responses=_errors(401, 403, 404),
)
async def delete_application(
    application_id: UUID,
    request: Request,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal(DELETE_PERMISSION))],
) -> None:
    """Delete an application.

    The route gates on ``application.delete``. An admin holds that permission
    through the role bypass, and any other role holds it through an explicit
    grant. ``application.manage`` alone is not enough, and the creator may not
    delete either. The delete is irreversible. The documents of the Antrag leave with it
    (spec 003364).
    """
    keys = await service.delete(application_id, actor=principal.sub)
    await drop_keys(getattr(request.app.state, "object_storage", None), keys)


@router.post(
    "/applications/{application_id}/archive",
    response_model=ApplicationOut,
    responses=_errors(401, 403, 404),
)
async def archive_application(
    application_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal(ARCHIVE_PERMISSION))],
) -> ApplicationOut:
    """Move an application out of the working list.

    Reversible, and nothing is hidden or deleted: an archived application stays fully
    readable to everyone who could read it before. This is NOT the DSGVO erasure, which
    lives in `be-privacy` and destroys PII.

    Archiving from any state is allowed on purpose. The flow records where a decision
    stands; this records whether anyone still needs to look.

    Archiving an already archived application answers 200 and changes nothing, rather
    than failing: a second click should not be an error, and it must not overwrite who
    archived it first.
    """
    return await service.set_archived(
        application_id,
        archived=True,
        actor=principal.sub,
        strip_pii_fields=not await _principal_reads_pii(service, application_id, principal),
    )


@router.delete(
    "/applications/{application_id}/archive",
    response_model=ApplicationOut,
    responses=_errors(401, 403, 404),
)
async def unarchive_application(
    application_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal(ARCHIVE_PERMISSION))],
) -> ApplicationOut:
    """Bring an application back into the working list. Audited like the archive."""
    return await service.set_archived(
        application_id,
        archived=False,
        actor=principal.sub,
        strip_pii_fields=not await _principal_reads_pii(service, application_id, principal),
    )


#: Change the Antragsart of a submitted application (spec 001660).
CHANGE_TYPE_PERMISSION = "application.change_type"

TypeChanger = Annotated[Principal, Depends(require_principal(CHANGE_TYPE_PERMISSION))]


@router.get(
    "/applications/{application_id}/type-change",
    response_model=TypeChangePreviewOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def preview_type_change(
    application_id: UUID,
    type_id: Annotated[UUID, Query(alias="typeId")],
    service: ServiceDep,
    flow: FlowServiceDep,
    principal: TypeChanger,
    gate: TypeGateDep,
    session: DbSession,
) -> TypeChangePreviewOut:
    """Show what a change of the Antragsart to ``typeId`` does (spec 001661).

    The answer lists the carried, the missing and the dropped fields. With a missing
    required value it lists the manual transitions into a state with ``editAllowed``
    that the caller may fire. The caller must read the application.
    """
    await resolve_app_read(service.session, application_id, principal, None)
    await gate(session, principal, type_id)
    return await service.type_change_preview(application_id, type_id, principal, flow)


@router.post(
    "/applications/{application_id}/type-change",
    response_model=ApplicationOut,
    responses=_errors(401, 403, 404, 409, 422),
)
async def change_application_type(
    application_id: UUID,
    payload: TypeChangeIn,
    service: ServiceDep,
    flow: FlowServiceDep,
    principal: TypeChanger,
    gate: TypeGateDep,
    session: DbSession,
) -> ApplicationOut:
    """Change the Antragsart of a submitted application (spec 001660, 001661, 001662, 001663).

    The change writes a new version in the form of the new type and keeps the old
    version. With a missing required value it fires ``transitionId`` back to the
    applicant, with the missing fields in the note. The caller must read the application.
    """
    await resolve_app_read(service.session, application_id, principal, None)
    await gate(session, principal, payload.type_id)
    strip = not await _principal_reads_pii(service, application_id, principal)
    staged = await service.stage_type_change(application_id, payload, principal, flow)
    await service.session.commit()
    if staged is not None:
        await flow.after_commit(staged)
    # The flow writes server-side values (updated_at) that the session does not hold, and
    # reading such an expired column outside the greenlet raises MissingGreenlet.
    service.session.expire_all()
    return await service.get(application_id, include_pii=False, strip_pii_fields=strip)


async def _principal_reads_pii(
    service: ApplicationsService, application_id: UUID, principal: Principal
) -> bool:
    """Apply the PII rule to a route that gates on a permission only."""
    return await can_read_pii(service.session, Access(application_id, principal, None))


@router.get(
    "/applications/{application_id}/timeline",
    response_model=list[TimelineEventOut],
    responses=_errors(401, 403, 404),
)
async def get_timeline(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_view)],
) -> list[TimelineEventOut]:
    """Status timeline of the application.

    Each event carries ``transitionLabel``. The applicant view (magic link or
    creator without read permission) shows the Gremium as the actor of every event
    that the applicant did not do.
    """
    return await service.timeline(
        access.application_id,
        allow_unconfirmed=access.is_owning_applicant,
        applicant_view=access.is_applicant_view,
        magic_link_view=access.is_owning_applicant,
    )


@router.get(
    "/applications/{application_id}/versions",
    response_model=list[VersionOut],
    responses=_errors(401, 403, 404),
)
async def get_versions(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_view)],
) -> list[VersionOut]:
    """Return the version history.

    Every identity that reads the application reads its versions:

    * The applicant view (magic link, or creator without read permission) gets
      the metadata only: number, time, changed keys and the editor.
      The editor is the Gremium for every edit that the applicant did not do.
    * A principal with the PII right gets ``data``, ``diff`` and ``changedKeys``.
    * Any other reader (Gremium read scope) gets them without the ``isPII``
      fields.

    An unconfirmed guest submission stays invisible to a principal and answers 404, like the
    list. The magic-link applicant reads it.
    """
    return await service.versions(
        access.application_id,
        allow_unconfirmed=access.is_owning_applicant,
        applicant_view=access.is_applicant_view,
        magic_link_view=access.is_owning_applicant,
        strip_pii=not await can_read_pii(service.session, access),
    )


async def _deliver_comment_mails(
    settings: Settings,
    application_id: UUID,
    comment_id: UUID,
    author_kind: str,
    visibility: str,
    body: str,
    author_name: str | None,
    pool: object,
) -> None:
    """Send the comment mails in an own session, in the background after the 201."""
    from app.modules.applications.comment_mails import send_comment_notifications

    queue = mail_queue_from_pool(pool)  # type: ignore[arg-type]
    sessionmaker = get_sessionmaker()
    async with sessionmaker() as db:
        await send_comment_notifications(
            db,
            queue=queue,
            settings=settings,
            application_id=application_id,
            comment_id=comment_id,
            author_kind=author_kind,
            visibility=visibility,
            body=body,
            author_name=author_name,
        )


CommentMailSender = Callable[
    [Settings, UUID, UUID, str, str, str, str | None, object], Awaitable[None]
]


def get_comment_mail_sender() -> CommentMailSender:
    """Return the injectable comment-mail sender that a test can override."""
    return _deliver_comment_mails


async def _deliver_mention_mails(
    settings: Settings,
    comment_id: UUID,
    recipients: list[UUID],
    actor_sub: str,
    pool: object,
) -> None:
    """Send the mention mails in an own session, in the background after the commit."""
    await notify_comment_mentions(
        queue=mail_queue_from_pool(pool),  # type: ignore[arg-type]
        settings=settings,
        comment_id=comment_id,
        recipients=recipients,
        actor_sub=actor_sub,
    )


#: Sends ``comment_mentioned`` to the new mentions of a comment (background task).
MentionMailSender = Callable[[Settings, UUID, list[UUID], str, object], Awaitable[None]]


def get_mention_mail_sender() -> MentionMailSender:
    """Return the injectable mention-mail sender that a test can override."""
    return _deliver_mention_mails


def _queue_mention_mails(
    background: BackgroundTasks,
    send: MentionMailSender,
    settings: Settings,
    request: Request,
    access: Access,
    comment_id: UUID,
    added: list[UUID],
) -> None:
    """Queue the mention mails of the mentions that a write added; none, no task."""
    if not added or access.principal is None:
        return
    pool = getattr(request.app.state, "arq_pool", None)
    background.add_task(send, settings, comment_id, added, access.principal.sub, pool)


@router.get(
    "/applications/{application_id}/mentionable",
    response_model=list[PersonRef],
    responses=_errors(401, 403, 404),
)
async def list_mentionable(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_read)],
) -> list[PersonRef]:
    """List the persons whom a comment on this application may mention.

    These are the principals who read the internal comments of the application: the
    holders of ``application.read`` or ``application.read_all``, the active members
    of the committee Gremien of the application (budget view Gremien, vote Gremium,
    the Gremien of the meetings that voted on it) and the creator while the creator
    holds a member right. Sorted by display name, then id. A caller who does not read
    the internal comments (the applicant view) gets 403.
    """
    if not access.can_see_internal:
        raise ForbiddenError("Only a member reads the mentionable persons.")
    return await service.mentionable(access.application_id)


@router.post(
    "/applications/{application_id}/comments",
    response_model=CommentOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(400, 401, 403, 404, 422),
)
async def add_comment(
    payload: CommentCreate,
    service: ServiceDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    send_comment_mails: Annotated[CommentMailSender, Depends(get_comment_mail_sender)],
    send_mention_mails: Annotated[MentionMailSender, Depends(get_mention_mail_sender)],
    access: Annotated[Access, Depends(require_app_read)],
) -> CommentOut:
    """Add a comment.

    An applicant may post a ``public`` comment only. An internal comment from an
    applicant answers 403. This also holds for the logged-in creator without a
    read permission, who reads as the applicant.

    The route triggers comment mails. A public principal comment goes to the
    applicant. An applicant comment goes to everybody who can act on the current
    state.

    ``attachmentIds`` and ``draftToken`` bind up to five draft uploads to the
    comment. The body may be empty then. A draft that is missing, expired, foreign
    or infected gives 422 ``draft_attachments_missing``.

    ``mentions`` names members from ``GET .../mentionable``; another id, or any
    mention by a caller in the applicant view, gives 422 ``mention_not_member``. Each
    mentioned member except the author gets the mail ``comment_mentioned``, for an
    internal comment too.

    The route depends on ``require_app_read``, because the view scope is enough: a comment
    is communication, not a data change. An applicant still posts a public question while
    the state is locked to view-only. The team mail names the author; the applicant mail
    names the Gremium.
    """
    if payload.visibility == "internal" and not access.can_see_internal:
        raise ForbiddenError("Applicants may only post public comments.")
    author = access.principal.sub if access.principal is not None else None
    comment = await service.add_comment(
        access.application_id,
        author=author,
        author_kind=access.author_kind,
        body=payload.body,
        visibility=payload.visibility,
        allow_unconfirmed=access.is_owning_applicant,
        attachment_ids=payload.attachment_ids,
        draft_token=payload.draft_token,
        pepper=settings.magic_link_secret,
        mentions=payload.mentions,
        may_mention=access.can_see_internal,
    )
    pool = getattr(request.app.state, "arq_pool", None)
    _queue_mention_mails(
        background,
        send_mention_mails,
        settings,
        request,
        access,
        comment.id,
        list(service.added_mentions),
    )
    background.add_task(
        send_comment_mails,
        settings,
        access.application_id,
        comment.id,
        access.author_kind,
        payload.visibility,
        comment_mail_text(payload.body, [a.filename for a in comment.attachments]),
        comment.author,
        pool,
    )
    return comment


@router.get(
    "/applications/{application_id}/comments",
    response_model=list[CommentOut],
    responses=_errors(401, 403, 404),
)
async def list_comments(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_view)],
) -> list[CommentOut]:
    """List the comments.

    An applicant sees the ``public`` comments only. So does the logged-in creator
    without a read permission. The applicant view names the Gremium as the author
    of a member comment.
    """
    return await service.list_comments(
        access.application_id,
        include_internal=access.can_see_internal,
        allow_unconfirmed=access.is_owning_applicant,
        viewer_sub=access.principal.sub if access.principal is not None else None,
        viewer_is_applicant=access.is_owning_applicant,
        applicant_view=access.is_applicant_view,
    )


@router.patch(
    "/applications/{application_id}/comments/{comment_id}",
    response_model=CommentOut,
    responses=_errors(400, 401, 403, 404, 422),
)
async def update_comment(
    comment_id: UUID,
    payload: CommentPatch,
    service: ServiceDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    send_mention_mails: Annotated[MentionMailSender, Depends(get_mention_mail_sender)],
    access: Annotated[Access, Depends(require_app_read)],
) -> CommentOut:
    """Replace the body of a comment.

    Only the AUTHOR of the comment or a principal with ``application.manage``
    may do this. The author comes from the session, never from the body. A
    comment keeps no version history, so the new text replaces the old one and
    the audit log records the change.

    ``mentions`` null keeps the stored mentions; a list replaces them, with the
    rules of the create. Only a member that the list adds gets the mail
    ``comment_mentioned``, never the editor.

    The route depends on ``require_app_read`` like the create, because a comment is
    communication, not a data change. The service runs the per-comment author check.
    """
    comment = await service.update_comment(
        access.application_id,
        comment_id,
        body=payload.body,
        actor=access.actor,
        viewer_sub=access.principal.sub if access.principal is not None else None,
        viewer_is_applicant=access.is_owning_applicant,
        can_manage=access.principal is not None and access.principal.has(MANAGE_PERMISSION),
        allow_unconfirmed=access.is_owning_applicant,
        mentions=payload.mentions,
        may_mention=access.can_see_internal,
    )
    _queue_mention_mails(
        background,
        send_mention_mails,
        settings,
        request,
        access,
        comment.id,
        list(service.added_mentions),
    )
    return comment


@router.delete(
    "/applications/{application_id}/comments/{comment_id}",
    status_code=204,
    responses=_errors(401, 403, 404),
)
async def delete_comment(
    comment_id: UUID,
    service: ServiceDep,
    request: Request,
    access: Annotated[Access, Depends(require_app_read)],
) -> None:
    """Delete a comment.

    Only the AUTHOR of the comment or a principal with ``application.manage``
    may do this. The delete is final and the audit log records it. Before this
    route existed, a comment posted with the wrong visibility could only be
    removed by anonymizing the whole application. The files of the comment go
    with it, objects included.
    """
    storage = getattr(request.app.state, "object_storage", None)
    await service.delete_comment(
        access.application_id,
        comment_id,
        actor=access.actor,
        viewer_sub=access.principal.sub if access.principal is not None else None,
        viewer_is_applicant=access.is_owning_applicant,
        can_manage=access.principal is not None and access.principal.has(MANAGE_PERMISSION),
        allow_unconfirmed=access.is_owning_applicant,
        files=FilesService(service.session, storage=storage),
    )


@router.get(
    "/applicant/applications",
    response_model=ApplicantApplicationsOut,
    responses=_errors(401),
)
async def list_applicant_applications(
    service: ServiceDep,
    applicant: Annotated[Applicant, Depends(require_applicant())],
) -> ApplicantApplicationsOut:
    """List the Anträge of the applicant session, newest first.

    An e-mail session lists every Antrag of its address as it is now, and every Antrag
    that the address observes (``observed: true``); the link of one Antrag lists that
    Antrag. 401 without an applicant session.
    """
    ids = (
        applicant.application_ids
        if applicant.email is not None
        else frozenset({applicant.application_id} if applicant.application_id else ())
    )
    items = await service.list_for_applicant(
        ids, await observed_ids(service.session, applicant.email)
    )
    return ApplicantApplicationsOut(email=applicant.email, items=tuple(items))


@router.post(
    "/bulk/applications/comments",
    response_model=BulkResult,
    responses=_errors(400, 401, 403, 422),
)
async def add_bulk_comment(
    payload: BulkCommentCreate,
    service: ServiceDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    send_comment_mails: Annotated[CommentMailSender, Depends(get_comment_mail_sender)],
    principal: Annotated[Principal, Depends(require_principal(MANAGE_PERMISSION))],
) -> BulkResult:
    """Add the same public comment to each selected Antrag (spec 001702).

    Each comment is a normal public comment of the caller in its own transaction, and
    each sends the normal comment mail to its applicant. An Antrag that the caller cannot
    read, or another error at one Antrag, does not stop the others: its entry carries the
    code and the text of the error (spec github.com/STUPA-MAKERS/ui-kit:001703).
    """
    pool = getattr(request.app.state, "arq_pool", None)
    results = [
        await _bulk_comment_one(
            service, settings, background, send_comment_mails, principal, app_id, payload.body, pool
        )
        for app_id in dict.fromkeys(payload.application_ids)
    ]
    return BulkResult(results=tuple(results))


async def _bulk_comment_one(
    service: ApplicationsService,
    settings: Settings,
    background: BackgroundTasks,
    send_comment_mails: CommentMailSender,
    principal: Principal,
    application_id: UUID,
    body: str,
    pool: object,
) -> BulkItemResult:
    """Add the comment of a bulk message to one Antrag and queue its mail."""
    try:
        await resolve_app_read(service.session, application_id, principal, None)
        comment = await service.add_comment(
            application_id,
            author=principal.sub,
            author_kind="principal",
            body=body,
            visibility="public",
            allow_unconfirmed=False,
        )
    except AppError as exc:
        await service.session.rollback()
        return BulkItemResult(applicationId=application_id, ok=False, code=exc.code, error=str(exc))
    background.add_task(
        send_comment_mails,
        settings,
        application_id,
        comment.id,
        "principal",
        "public",
        comment_mail_text(body, []),
        comment.author,
        pool,
    )
    return BulkItemResult(applicationId=application_id, ok=True)
