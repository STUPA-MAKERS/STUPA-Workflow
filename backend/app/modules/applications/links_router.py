"""Routes of the versions of an application.

- ``GET .../links`` shows the older and the newer versions of an application. A
  linked application shows only when the reader can open it.
- ``POST .../new-version`` creates the new version of a denied or returned Antrag
  ("Neue Fassung"). The applicant and a person with ``org.application.edit`` may.
"""

from __future__ import annotations

from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, BackgroundTasks, Depends, Request, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.deps import SettingsDep, get_current_applicant, get_current_principal
from app.modules.applications.access import (
    MANAGE_PERMISSION,
    Access,
    hidden_pii_keys,
    require_app_applicant,
    require_app_edit,
    require_app_view,
    resolve_app_read,
)
from app.modules.applications.router import (
    MagicLinkSender,
    get_applications_service,
    get_magic_link_sender,
)
from app.modules.applications.schemas import ApplicationLinksOut, NewVersionCreated
from app.modules.applications.service import ApplicationsService
from app.modules.auth.principal import Applicant, Principal
from app.modules.flow.dispatch import ActionDispatcher
from app.modules.flow.router import get_action_dispatcher
from app.shared.errors import ForbiddenError, UnauthorizedError

router = APIRouter(tags=["applications"])


ServiceDep = Annotated[ApplicationsService, Depends(get_applications_service)]
PrincipalDep = Annotated[Principal | None, Depends(get_current_principal)]
ApplicantDep = Annotated[Applicant | None, Depends(get_current_applicant)]

_ERRORS: dict[int | str, dict[str, object]] = {
    code: {"description": "problem+json"} for code in (401, 403, 404, 422)
}


async def _can_read(
    db: AsyncSession,
    application_id: UUID,
    principal: Principal | None,
    applicant: Applicant | None,
) -> bool:
    """Tell whether the caller opens an application, by the read rule of the detail."""
    try:
        await resolve_app_read(db, application_id, principal, applicant)
    except (ForbiddenError, UnauthorizedError):
        return False
    return True


async def _links_out(service: ApplicationsService, access: Access) -> ApplicationLinksOut:
    """Build the links of one application as the caller may see them."""
    db = service.session
    application_id = access.application_id
    replaces = await service.replaces_of(application_id)
    replaced_by = await service.replaced_by_of(application_id)
    candidates = {
        *([replaces] if replaces else []),
        *replaced_by,
    }
    readable = {i for i in candidates if await _can_read(db, i, access.principal, access.applicant)}
    shown = await service.linked_out(readable)
    return ApplicationLinksOut(
        replaces=shown.get(replaces) if replaces else None,
        replacedBy=tuple(shown[i] for i in replaced_by if i in shown),
    )


@router.get(
    "/applications/{application_id}/links",
    response_model=ApplicationLinksOut,
    responses=_ERRORS,
)
async def get_links(
    service: ServiceDep,
    access: Annotated[Access, Depends(require_app_view)],
) -> ApplicationLinksOut:
    """Read the older and the newer versions of an application.

    A linked application appears only when the caller can open it.
    """
    return await _links_out(service, access)


_NEW_VERSION_ERRORS: dict[int | str, dict[str, object]] = {
    **_ERRORS,
    409: {"description": "problem+json"},
}


async def _new_version_access(
    application_id: UUID,
    db: AsyncSession,
    principal: Principal | None,
    applicant: Applicant | None,
) -> Access:
    """The applicant, or else a person with ``org.application.edit`` and the edit right."""
    manager = principal is not None and principal.has(MANAGE_PERMISSION)
    try:
        return await require_app_applicant(application_id, db, principal, applicant)
    except ForbiddenError:
        if not manager:
            raise
    return await require_app_edit(application_id, db, principal, applicant)


@router.post(
    "/applications/{application_id}/new-version",
    response_model=NewVersionCreated,
    status_code=status.HTTP_201_CREATED,
    responses=_NEW_VERSION_ERRORS,
)
async def create_new_version(
    application_id: UUID,
    service: ServiceDep,
    settings: SettingsDep,
    background: BackgroundTasks,
    request: Request,
    principal: PrincipalDep,
    applicant: ApplicantDep,
    send_magic_link: Annotated[MagicLinkSender, Depends(get_magic_link_sender)],
    dispatcher: Annotated[ActionDispatcher, Depends(get_action_dispatcher)],
) -> NewVersionCreated:
    """Create the new version of a denied or returned Antrag (spec 001720).

    The applicant (the magic link, the e-mail login or the logged-in creator) and a
    person with ``org.application.edit`` may. The new draft gets the answers of the old
    Antrag that fit the current form, without files and without the ``isPII`` answers
    that the caller may not read. It names the old Antrag, and the submit of the draft
    closes the old one. A magic link of one Antrag does not reach the new draft, so a
    login link to the address goes out by mail then (``linkSent``).

    The route answers 403 for another caller, 404 for an unknown Antrag and 409
    ``new_version_not_allowed`` when the state offers no new version or the applicant is
    anonymized.
    """
    db = service.session
    access = await _new_version_access(application_id, db, principal, applicant)
    hidden = await hidden_pii_keys(db, access)
    app, email = await service.new_version(
        access.application_id, actor=access.actor, hidden=hidden, dispatcher=dispatcher
    )
    link_sent = access.applicant is not None and access.applicant.email is None
    if link_sent:
        pool = getattr(request.app.state, "arq_pool", None)
        background.add_task(send_magic_link, settings, email, app.id, pool)
    return NewVersionCreated(applicationId=app.id, linkSent=link_sent)
