"""Admin privacy router (`/admin/privacy`, three rights, spec 003584).

The router serves the erasure-request queue (list, execute, reject), the direct
principal erasure, the direct erasure of an address without an account, the GDPR
access export (XLSX, Art. 15), and the global retention default. It sends the erasure
notifications best-effort as background tasks.
"""

from __future__ import annotations

from typing import Annotated, Any
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Query, Request, Response
from pydantic import EmailStr, TypeAdapter, ValidationError

from app.deps import (
    DbSession,
    Principal,
    SettingsDep,
    require_any_permission,
    require_principal,
)
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.files.service import FilesService
from app.modules.notifications.provider import mail_queue_from_pool
from app.modules.privacy.mails import notify_erasure_executed, notify_erasure_rejected
from app.modules.privacy.models import ErasureRequest
from app.modules.privacy.nextcloud import account_rows
from app.modules.privacy.schemas import (
    EmailErasureBody,
    EmailErasureOut,
    ErasureRejectBody,
    ErasureRequestOut,
    KeptDocumentOut,
    PrincipalErasureOut,
    PrivacySettingsOut,
    PrivacySettingsUpdate,
    StaffKeptOut,
)
from app.modules.privacy.service import (
    AuskunftService,
    ErasureRequestService,
    PrincipalService,
    PrivacySettingsService,
    build_auskunft_workbook,
    erase_email,
)
from app.modules.staff.privacy import staff_kept
from app.shared.errors import ProblemDetail, ValidationProblem
from app.shared.xlsx import XLSX_MEDIA_TYPE

router = APIRouter(prefix="/admin/privacy", tags=["privacy"])

_EMAIL_ADAPTER: TypeAdapter[str] = TypeAdapter(EmailStr)


def _canonical_email(raw: str) -> str:
    """Trim the address, validate it against the RFC, and lowercase it.

    This keeps the `pii_export` audit `target_id` a valid canonical email. It also
    stops a typo from producing a silently empty export.

    Raises:
        ValidationProblem: The value is not a valid email address. The client gets
            a 422 response.
    """
    try:
        return _EMAIL_ADAPTER.validate_python(raw.strip()).lower()
    except ValidationError as exc:
        raise ValidationProblem(
            "email is not a valid e-mail address", code="invalid_email"
        ) from exc


_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
#: The privacy rights are split (spec 003584): ``org.privacy.erase`` runs the erasures,
#: ``org.privacy.export`` reads the export, ``org.admin.privacy.manage`` changes the settings.
_ERASE = Depends(require_principal("org.privacy.erase"))
ErasePrincipal = Annotated[Principal, Depends(require_principal("org.privacy.erase"))]
_ANY_PRIVACY = Depends(
    require_any_permission("org.privacy.erase", "org.privacy.export", "org.admin.privacy.manage")
)
_SETTINGS = Depends(require_principal("org.admin.privacy.manage"))
ExportPrincipal = Annotated[Principal, Depends(require_principal("org.privacy.export"))]


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_erasure_service(session: DbSession) -> ErasureRequestService:
    """Build the erasure-request service."""
    return ErasureRequestService(session)


def get_settings_service(session: DbSession) -> PrivacySettingsService:
    """Build the privacy-settings service."""
    return PrivacySettingsService(session)


def _files_with_storage(session: DbSession, request: Request) -> FilesService:
    """Build a FilesService that uses the object storage of the app state.

    Anonymization then also removes the attachment objects.
    """
    storage = getattr(request.app.state, "object_storage", None)
    return FilesService(session, storage=storage)


ErasureServiceDep = Annotated[ErasureRequestService, Depends(get_erasure_service)]
SettingsServiceDep = Annotated[PrivacySettingsService, Depends(get_settings_service)]


def _out(request_row: ErasureRequest) -> ErasureRequestOut:
    return ErasureRequestOut.model_validate(request_row, from_attributes=True)


@router.get(
    "/erasures",
    response_model=list[ErasureRequestOut],
    dependencies=[_ERASE],
    responses=_errors(401, 403),
)
async def list_erasures(
    service: ErasureServiceDep,
    status: Annotated[str | None, Query()] = None,
) -> list[ErasureRequestOut]:
    """List the erasure requests, optionally by status."""
    rows = await service.list(status=status)
    return [_out(r) for r in rows]


@router.post(
    "/erasures/{request_id}/execute",
    response_model=ErasureRequestOut,
    dependencies=[_ERASE],
    responses=_errors(401, 403, 404, 409),
)
async def execute_erasure(
    request_id: UUID,
    service: ErasureServiceDep,
    principal: ErasePrincipal,
    session: DbSession,
    request: Request,
    background: BackgroundTasks,
    settings: SettingsDep,
) -> ErasureRequestOut:
    """Execute an erasure request and mail the confirmation in the background."""
    files = _files_with_storage(session, request)
    result = await service.execute(request_id, actor=principal.sub, files=files)
    pool = getattr(request.app.state, "arq_pool", None)
    background.add_task(
        notify_erasure_executed,
        queue=mail_queue_from_pool(pool),
        settings=settings,
        request_id=result.id,
        email=result.email,
        subject_type=result.subject_type,
    )
    return _out(result)


@router.post(
    "/erasures/{request_id}/reject",
    response_model=ErasureRequestOut,
    dependencies=[_ERASE],
    responses=_errors(401, 403, 404, 409),
)
async def reject_erasure(
    request_id: UUID,
    body: ErasureRejectBody,
    service: ErasureServiceDep,
    principal: ErasePrincipal,
    request: Request,
    background: BackgroundTasks,
    settings: SettingsDep,
) -> ErasureRequestOut:
    """Reject an erasure request and mail the reason in the background."""
    result = await service.reject(request_id, actor=principal.sub, reason=body.reason)
    pool = getattr(request.app.state, "arq_pool", None)
    background.add_task(
        notify_erasure_rejected,
        queue=mail_queue_from_pool(pool),
        settings=settings,
        request_id=result.id,
        email=result.email,
        reason=result.reason,
    )
    return _out(result)


@router.post(
    "/principals/{principal_id}/erase",
    response_model=PrincipalErasureOut,
    dependencies=[_ERASE],
    responses=_errors(401, 403, 404, 409),
)
async def erase_principal(
    principal_id: UUID,
    principal: ErasePrincipal,
    session: DbSession,
    request: Request,
) -> PrincipalErasureOut:
    """Erase a principal (GDPR Art. 17)."""
    await PrincipalService(session).erase(
        principal_id,
        actor=principal.sub,
        files=_files_with_storage(session, request),
    )
    kept = await staff_kept(session, principal_id)
    await session.commit()
    return PrincipalErasureOut(
        staff=None
        if kept is None
        else StaffKeptOut(
            employment_id=kept.employment_id,
            last_year=kept.last_year,
            deleted_on=kept.deleted_on,
            documents=tuple(KeptDocumentOut.model_validate(d) for d in kept.documents),
        )
    )


@router.post(
    "/erase-email",
    response_model=EmailErasureOut,
    dependencies=[_ERASE],
    responses=_errors(401, 403, 422),
)
async def erase_by_email(
    body: EmailErasureBody,
    principal: ErasePrincipal,
    session: DbSession,
    request: Request,
) -> EmailErasureOut:
    """Anonymize the applications of one address (Art. 17).

    This covers a person without an account, who has no application to file an
    erasure request from. An
    account under the address stays and comes back as ``principalId``.
    """
    email = _canonical_email(body.email)
    result = await erase_email(
        session,
        email,
        actor=principal.sub,
        files=_files_with_storage(session, request),
    )
    return EmailErasureOut.model_validate(result)


@router.get(
    "/settings",
    response_model=PrivacySettingsOut,
    dependencies=[_ANY_PRIVACY],
    responses=_errors(401, 403),
)
async def get_settings(service: SettingsServiceDep) -> PrivacySettingsOut:
    """Read the privacy settings."""
    settings = await service.get()
    return PrivacySettingsOut.model_validate(settings, from_attributes=True)


@router.put(
    "/settings",
    response_model=PrivacySettingsOut,
    dependencies=[_SETTINGS],
    responses=_errors(401, 403, 422),
)
async def put_settings(
    body: PrivacySettingsUpdate, service: SettingsServiceDep
) -> PrivacySettingsOut:
    """Change the global retention default."""
    settings = await service.update(default_retention_months=body.default_retention_months)
    return PrivacySettingsOut.model_validate(settings, from_attributes=True)


@router.get("/export", responses=_errors(401, 403, 422))
async def auskunft(
    session: DbSession,
    principal: ExportPrincipal,
    email: Annotated[str, Query(min_length=1)],
) -> Response:
    """Export all personal data stored for `email` as XLSX (GDPR Art. 15).

    The route writes a `pii_export` audit entry with the canonical email as
    `target_id`. The audit log therefore shows whose data left the platform.
    """
    email = _canonical_email(email)
    data = await AuskunftService(session).collect(email)
    workbook = build_auskunft_workbook(
        **data,
        nextcloud_accounts=await account_rows(session, email),
    )
    await audit_record(
        session,
        actor=principal.sub,
        action=AuditAction.PII_EXPORT,
        target_type="auskunft",
        target_id=email,
        data={
            "email": email,
            "applications": len(data["applications"]),
            "comments": len(data["comments"]),
            "attachments": len(data["attachments"]),
            "attendance": len(data["attendance"]),
            "todos": len(data["todos"]),
            "todoComments": len(data["todo_comments"]),
            "appointments": len(data["appointments"]),
            "orders": len(data["orders"]),
            "staffEntries": len(data["staff"]["entries"]),
            "staffAbsences": len(data["staff"]["absences"]),
            "hasPrincipal": data["principal"] is not None,
        },
    )
    await session.commit()
    return Response(
        content=workbook,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="auskunft.xlsx"'},
    )
