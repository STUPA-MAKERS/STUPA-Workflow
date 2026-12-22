"""Routes of the feature Personal (spec 003600, 003601, 003632).

Every route needs a session. A person without an employment and without a key of the
feature gets 404 from every route, as for an element that does not exist (spec 003601).
The own data needs no permission; the data of the other employees opens through
``org.staff.absence.view``, ``org.staff.approve`` and ``org.staff.manage`` (spec 003602).
"""

from __future__ import annotations

import logging
from collections.abc import AsyncIterator, Awaitable, Callable, Sequence
from datetime import UTC, date, datetime
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Path, Query, Request, Response, status

from app.db import get_sessionmaker
from app.deps import DbSession, SettingsDep, require_principal
from app.modules.auth.principal import Principal
from app.modules.document_store.service import DocumentStore, build_printer
from app.modules.files.storage import ObjectStorage
from app.modules.notifications.provider import mail_queue_from_pool
from app.modules.staff.absences import AbsenceService
from app.modules.staff.documents import StaffDocuments, make_pending
from app.modules.staff.export import year_export
from app.modules.staff.mails import StaffMail, send_staff_mail
from app.modules.staff.schemas import (
    AbsenceIn,
    AbsenceOut,
    AbsentOut,
    ApprovalsOut,
    CorrectionIn,
    EmploymentCreate,
    EmploymentDetailOut,
    EmploymentOut,
    EmploymentUpdate,
    EntitlementIn,
    EntryIn,
    EntryOut,
    HintsOut,
    KindOut,
    MeOut,
    MonthOut,
    MonthRowOut,
    OptionalReasonIn,
    PersonOut,
    PreviewOut,
    ReasonIn,
    StartValueIn,
    ValueSetIn,
)
from app.modules.staff.service import StaffService
from app.settings import Settings
from app.shared.errors import ForbiddenError
from app.shared.xlsx import XLSX_MEDIA_TYPE

router = APIRouter(prefix="/staff", tags=["staff"])
logger = logging.getLogger("app.staff")

_ERRORS: dict[int | str, dict[str, object]] = {
    code: {"description": "problem+json"} for code in (401, 403, 404, 409, 422)
}

Member = Annotated[Principal, Depends(require_principal())]
Year = Annotated[int, Path(ge=2000, le=2100)]
Month = Annotated[int, Path(ge=1, le=12)]


def no_agent_token(principal: Member) -> None:
    """Refuse each agent token with 403 (spec 003631).

    The route needs ``org.staff.approve`` or ``org.staff.manage``, and no OAuth scope
    carries these keys.
    """
    if principal.scope_permissions is not None:
        raise ForbiddenError("An agent token does not use this route.", code="staff_no_token")


_HUMAN = [Depends(no_agent_token)]

#: Sends the mails of a write after the commit.
StaffMailSender = Callable[[Settings, Sequence[StaffMail], object], Awaitable[None]]


async def _deliver_staff_mails(
    settings: Settings, mails: Sequence[StaffMail], pool: object
) -> None:
    """Send each mail with a session of its own; a failure never fails the write."""
    queue = mail_queue_from_pool(pool)  # type: ignore[arg-type]
    maker = get_sessionmaker()

    async def send_one(mail: StaffMail) -> None:
        try:
            async with maker() as session:
                await send_staff_mail(session, queue=queue, settings=settings, mail=mail)
                await session.commit()
        except Exception:
            logger.exception("%s mail failed", mail.key)

    _ = [await send_one(mail) for mail in mails]


#: Renders the marked documents of the feature after the commit of a write.
StaffDocumentMaker = Callable[[Request, Settings], Awaitable[None]]


async def _make_staff_documents(request: Request, settings: Settings) -> None:
    """Render the marked documents with a session of its own (best effort)."""
    storage: ObjectStorage | None = getattr(request.app.state, "object_storage", None)
    try:
        async with get_sessionmaker()() as session:
            store = DocumentStore(
                session, storage=storage, printer=build_printer(settings), settings=settings
            )
            await make_pending(StaffDocuments(store, settings.local_timezone))
            await session.commit()
    except Exception:
        logger.exception("staff documents failed")


def get_staff_document_maker() -> StaffDocumentMaker:
    """Return the injectable document maker that a test can override."""
    return _make_staff_documents


def get_staff_mail_sender() -> StaffMailSender:
    """Return the injectable mail sender that a test can override."""
    return _deliver_staff_mails


async def get_staff_service(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    principal: Member,
    send: Annotated[StaffMailSender, Depends(get_staff_mail_sender)],
    make: Annotated[StaffDocumentMaker, Depends(get_staff_document_maker)],
) -> AsyncIterator[StaffService]:
    """Build the service for the caller; after the route and its commit the mails go out.

    Then the marked documents render (spec 003612, 003624). A failure of the document
    service fails no write: the worker renders the document later.

    A route that raises sends none (spec 003622).
    """
    service = StaffService(db, principal, now=datetime.now(UTC), timezone=settings.local_timezone)
    yield service
    if service.outbox:
        await send(settings, list(service.outbox), getattr(request.app.state, "arq_pool", None))
        await make(request, settings)


ServiceDep = Annotated[StaffService, Depends(get_staff_service)]


def get_absence_service(staff: ServiceDep) -> AbsenceService:
    """Build the service of the absences on the staff service."""
    return AbsenceService(staff)


AbsencesDep = Annotated[AbsenceService, Depends(get_absence_service)]


# --------------------------------------------------------------------- own


@router.get("/me", response_model=MeOut, responses=_ERRORS)
async def get_me(db: DbSession, service: ServiceDep) -> MeOut:
    """Return what the caller is in the feature: the own employment and the keys."""
    out = await service.me()
    await db.commit()
    return out


@router.get("/hints", response_model=HintsOut, responses=_ERRORS)
async def get_hints(db: DbSession, service: ServiceDep) -> HintsOut:
    """Return the optional text of each mark from the settings (spec 003609)."""
    await service.actor()
    hints = dict((await service.settings()).hints)
    await db.commit()
    return HintsOut(hints=hints)


@router.post("/clock/in", response_model=EntryOut, status_code=201, responses=_ERRORS)
async def clock_in(db: DbSession, service: ServiceDep) -> EntryOut:
    """Start an entry of the caller now (spec 003606)."""
    out = await service.clock_in()
    await db.commit()
    return out


@router.post("/clock/out", response_model=EntryOut, responses=_ERRORS)
async def clock_out(db: DbSession, service: ServiceDep) -> EntryOut:
    """End the open entry of the caller now (spec 003606)."""
    out = await service.clock_out()
    await db.commit()
    return out


# ------------------------------------------------------------- employments


@router.get("/people", response_model=list[PersonOut], responses=_ERRORS, dependencies=_HUMAN)
async def search_people(
    service: ServiceDep, q: Annotated[str, Query(max_length=100)] = ""
) -> list[PersonOut]:
    """Search the accounts that can get an employment (spec 003604)."""
    return await service.people(q)


@router.get(
    "/employments", response_model=list[EmploymentOut], responses=_ERRORS, dependencies=_HUMAN
)
async def list_employments(service: ServiceDep) -> list[EmploymentOut]:
    """List the employments for a manager or an approver (spec 003604, 003643)."""
    return await service.employments()


@router.post(
    "/employments",
    response_model=EmploymentDetailOut,
    status_code=201,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def create_employment(
    db: DbSession, service: ServiceDep, body: EmploymentCreate
) -> EmploymentDetailOut:
    """Make the employment of an account with its first value set (spec 003604)."""
    out = await service.create_employment(body)
    await db.commit()
    return out


@router.get("/employments/{employment_id}", response_model=EmploymentDetailOut, responses=_ERRORS)
async def get_employment(
    db: DbSession, service: ServiceDep, employment_id: UUID
) -> EmploymentDetailOut:
    """Return an employment with its value sets and balances."""
    out = await service.detail(employment_id)
    await db.commit()
    return out


@router.patch(
    "/employments/{employment_id}",
    response_model=EmploymentDetailOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def update_employment(
    db: DbSession, service: ServiceDep, employment_id: UUID, body: EmploymentUpdate
) -> EmploymentDetailOut:
    """Change the start or the end of an employment."""
    out = await service.update_employment(employment_id, body)
    await db.commit()
    return out


@router.delete(
    "/employments/{employment_id}", status_code=204, responses=_ERRORS, dependencies=_HUMAN
)
async def delete_employment(db: DbSession, service: ServiceDep, employment_id: UUID) -> Response:
    """Delete an employment without data."""
    await service.delete_employment(employment_id)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put(
    "/employments/{employment_id}/value-sets",
    response_model=EmploymentDetailOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def put_value_set(
    db: DbSession, service: ServiceDep, employment_id: UUID, body: ValueSetIn
) -> EmploymentDetailOut:
    """Store the value set that holds from a date (spec 003604)."""
    out = await service.put_value_set(employment_id, body)
    await db.commit()
    return out


@router.delete(
    "/employments/{employment_id}/value-sets/{value_set_id}",
    response_model=EmploymentDetailOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def delete_value_set(
    db: DbSession, service: ServiceDep, employment_id: UUID, value_set_id: UUID
) -> EmploymentDetailOut:
    """Delete a value set; the first one stays."""
    out = await service.delete_value_set(employment_id, value_set_id)
    await db.commit()
    return out


@router.put(
    "/employments/{employment_id}/start-values",
    response_model=EmploymentDetailOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def put_start_value(
    db: DbSession, service: ServiceDep, employment_id: UUID, body: StartValueIn
) -> EmploymentDetailOut:
    """Store the start values of a date (spec 003618)."""
    out = await service.put_start_value(employment_id, body)
    await db.commit()
    return out


@router.delete(
    "/employments/{employment_id}/start-values/{start_id}",
    response_model=EmploymentDetailOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def delete_start_value(
    db: DbSession, service: ServiceDep, employment_id: UUID, start_id: UUID
) -> EmploymentDetailOut:
    """Delete start values."""
    out = await service.delete_start_value(employment_id, start_id)
    await db.commit()
    return out


@router.post(
    "/employments/{employment_id}/corrections",
    response_model=EmploymentDetailOut,
    status_code=201,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def add_correction(
    db: DbSession, service: ServiceDep, employment_id: UUID, body: CorrectionIn
) -> EmploymentDetailOut:
    """Correct a balance with a reason (spec 003616)."""
    out = await service.add_correction(employment_id, body)
    await db.commit()
    return out


@router.put(
    "/employments/{employment_id}/entitlements/{year}",
    response_model=EmploymentDetailOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def confirm_entitlement(
    db: DbSession, service: ServiceDep, employment_id: UUID, year: Year, body: EntitlementIn
) -> EmploymentDetailOut:
    """Confirm the vacation days of a partial year (spec 003617)."""
    out = await service.confirm_entitlement(employment_id, year, body.days)
    await db.commit()
    return out


# ------------------------------------------------------ entries and months


@router.post(
    "/employments/{employment_id}/entries",
    response_model=EntryOut,
    status_code=201,
    responses=_ERRORS,
)
async def add_entry(
    db: DbSession, service: ServiceDep, employment_id: UUID, body: EntryIn
) -> EntryOut:
    """Add a time entry (spec 003605)."""
    out = await service.add_entry(employment_id, body)
    await db.commit()
    return out


@router.patch("/entries/{entry_id}", response_model=EntryOut, responses=_ERRORS)
async def update_entry(
    db: DbSession, service: ServiceDep, entry_id: UUID, body: EntryIn
) -> EntryOut:
    """Change a time entry."""
    out = await service.update_entry(entry_id, body)
    await db.commit()
    return out


@router.post("/entries/{entry_id}/delete", status_code=204, responses=_ERRORS)
async def delete_entry(
    db: DbSession, service: ServiceDep, entry_id: UUID, body: OptionalReasonIn
) -> Response:
    """Delete a time entry; a closed month needs a reason (spec 003621)."""
    await service.delete_entry(entry_id, body.reason)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get(
    "/employments/{employment_id}/months", response_model=list[MonthRowOut], responses=_ERRORS
)
async def list_months(
    db: DbSession,
    service: ServiceDep,
    employment_id: UUID,
    year: Annotated[int, Query(ge=2000, le=2100)],
) -> list[MonthRowOut]:
    """List the months of a year with their state and sums."""
    out = await service.months(employment_id, year)
    await db.commit()
    return out


@router.get(
    "/employments/{employment_id}/months/{year}/{month}",
    response_model=MonthOut,
    responses=_ERRORS,
)
async def get_month(
    db: DbSession, service: ServiceDep, employment_id: UUID, year: Year, month: Month
) -> MonthOut:
    """Return one month with its days, sums and marks (spec 003607, 003609)."""
    out = await service.month(employment_id, year, month)
    await db.commit()
    return out


@router.post(
    "/employments/{employment_id}/months/{year}/{month}/close",
    response_model=MonthOut,
    responses=_ERRORS,
)
async def close_month(
    db: DbSession, service: ServiceDep, employment_id: UUID, year: Year, month: Month
) -> MonthOut:
    """Close the own month (spec 003619)."""
    out = await service.close_month(employment_id, year, month)
    await db.commit()
    return out


@router.post(
    "/employments/{employment_id}/months/{year}/{month}/return",
    response_model=MonthOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def return_month(
    db: DbSession,
    service: ServiceDep,
    employment_id: UUID,
    year: Year,
    month: Month,
    body: ReasonIn,
) -> MonthOut:
    """Return a closed month with a reason (spec 003620)."""
    out = await service.return_month(employment_id, year, month, body.reason)
    await db.commit()
    return out


@router.post(
    "/employments/{employment_id}/months/{year}/{month}/sign-off",
    response_model=MonthOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def sign_off_month(
    db: DbSession, service: ServiceDep, employment_id: UUID, year: Year, month: Month
) -> MonthOut:
    """Sign off a closed month (spec 003620)."""
    out = await service.sign_off_month(employment_id, year, month)
    await db.commit()
    return out


@router.get("/employments/{employment_id}/export/{year}.xlsx", responses=_ERRORS)
async def export_year(
    db: DbSession,
    service: ServiceDep,
    employment_id: UUID,
    year: Year,
    locale: Annotated[str | None, Query(max_length=35)] = None,
) -> Response:
    """Return the year of an employee as an XLSX file (spec 003630).

    ``locale`` is the UI language of the reader; the headings follow it.
    """
    content = await year_export(service, employment_id, year, locale)
    await db.commit()
    return Response(
        content=content,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": f'attachment; filename="staff-{year}.xlsx"'},
    )


# ---------------------------------------------------------------- absences


@router.get("/kinds", response_model=list[KindOut], responses=_ERRORS)
async def list_kinds(db: DbSession, service: ServiceDep, absences: AbsencesDep) -> list[KindOut]:
    """List the kinds that the caller can use (spec 003610)."""
    await service.settings()
    out = await absences.kinds()
    await db.commit()
    return out


@router.get("/absent", response_model=list[AbsentOut], responses=_ERRORS)
async def list_absent(
    absences: AbsencesDep,
    first: Annotated[date, Query()],
    last: Annotated[date, Query()],
) -> list[AbsentOut]:
    """List who is absent in a span: the name and the span only (spec 003602)."""
    return await absences.absent(first, last)


@router.get("/approvals", response_model=ApprovalsOut, responses=_ERRORS, dependencies=_HUMAN)
async def list_approvals(db: DbSession, absences: AbsencesDep) -> ApprovalsOut:
    """List the open requests and the closed months of the others (spec 003632)."""
    out = await absences.approvals()
    await db.commit()
    return out


@router.get(
    "/employments/{employment_id}/absences", response_model=list[AbsenceOut], responses=_ERRORS
)
async def list_absences(
    db: DbSession,
    absences: AbsencesDep,
    employment_id: UUID,
    year: Annotated[int, Query(ge=2000, le=2100)],
) -> list[AbsenceOut]:
    """List the absences and the requests of an employment in a year."""
    out = await absences.of_year(employment_id, year)
    await db.commit()
    return out


@router.post(
    "/employments/{employment_id}/absences/preview",
    response_model=PreviewOut,
    responses=_ERRORS,
)
async def preview_absence(
    db: DbSession, absences: AbsencesDep, employment_id: UUID, body: AbsenceIn
) -> PreviewOut:
    """Return the work days and the balance after a request (spec 003612, 003614)."""
    out = await absences.preview(employment_id, body)
    await db.commit()
    return out


@router.post(
    "/employments/{employment_id}/absences",
    response_model=AbsenceOut,
    status_code=201,
    responses=_ERRORS,
)
async def create_absence(
    db: DbSession, absences: AbsencesDep, employment_id: UUID, body: AbsenceIn
) -> AbsenceOut:
    """Send a request or enter an absence, by the kind (spec 003612, 003615)."""
    out = await absences.create(employment_id, body)
    await db.commit()
    return out


@router.get("/absences/{absence_id}", response_model=AbsenceOut, responses=_ERRORS)
async def get_absence(db: DbSession, absences: AbsencesDep, absence_id: UUID) -> AbsenceOut:
    """Return one absence or request."""
    out = await absences.get(absence_id)
    await db.commit()
    return out


@router.patch(
    "/absences/{absence_id}", response_model=AbsenceOut, responses=_ERRORS, dependencies=_HUMAN
)
async def update_absence(
    db: DbSession, absences: AbsencesDep, absence_id: UUID, body: AbsenceIn
) -> AbsenceOut:
    """Change an entered absence (spec 003615)."""
    out = await absences.update(absence_id, body)
    await db.commit()
    return out


@router.post(
    "/absences/{absence_id}/delete", status_code=204, responses=_ERRORS, dependencies=_HUMAN
)
async def delete_absence(
    db: DbSession, absences: AbsencesDep, absence_id: UUID, body: OptionalReasonIn
) -> Response:
    """Delete an entered absence; a closed month needs a reason (spec 003615, 003621)."""
    await absences.delete(absence_id, body.reason)
    await db.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post(
    "/absences/{absence_id}/approve",
    response_model=AbsenceOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def approve_absence(db: DbSession, absences: AbsencesDep, absence_id: UUID) -> AbsenceOut:
    """Approve a request (spec 003612)."""
    out = await absences.approve(absence_id)
    await db.commit()
    return out


@router.post(
    "/absences/{absence_id}/reject",
    response_model=AbsenceOut,
    responses=_ERRORS,
    dependencies=_HUMAN,
)
async def reject_absence(
    db: DbSession, absences: AbsencesDep, absence_id: UUID, body: ReasonIn
) -> AbsenceOut:
    """Reject a request with a reason (spec 003612)."""
    out = await absences.reject(absence_id, body.reason)
    await db.commit()
    return out


@router.post("/absences/{absence_id}/withdraw", response_model=AbsenceOut, responses=_ERRORS)
async def withdraw_absence(db: DbSession, absences: AbsencesDep, absence_id: UUID) -> AbsenceOut:
    """Withdraw an open request (spec 003612)."""
    out = await absences.withdraw(absence_id)
    await db.commit()
    return out


@router.post("/absences/{absence_id}/cancel", response_model=AbsenceOut, responses=_ERRORS)
async def cancel_absence(
    db: DbSession, absences: AbsencesDep, absence_id: UUID, body: OptionalReasonIn
) -> AbsenceOut:
    """Cancel an approved absence (spec 003613)."""
    out = await absences.cancel(absence_id, body.reason)
    await db.commit()
    return out
