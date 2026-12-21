"""Shared dependencies of the admin routes: service factories, permission gates, error maps."""

from __future__ import annotations

from typing import Annotated, Any

from fastapi import Depends, Request

from app.deps import DbSession, Principal, SettingsDep, require_any_permission, require_principal
from app.modules.admin.principal_merge import PrincipalMergeService
from app.modules.admin.principal_revoke import PrincipalRevokeService
from app.modules.admin.service import CdVariantService, ConfigService
from app.modules.admin.service.pdf_branding import PdfBrandingService
from app.modules.admin.site_config_service import SiteConfigService
from app.modules.delegations.mails import DelegationMailer, get_delegation_mailer
from app.shared.antiabuse import body_cap
from app.shared.errors import ProblemDetail

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_config_service(session: DbSession, request: Request) -> ConfigService:
    """Build the config service.

    The storage removes the file objects of the to-do comments of a deleted team.
    Without MinIO only the rows go.
    """
    return ConfigService(session, storage=getattr(request.app.state, "object_storage", None))


def get_site_config_service(session: DbSession, settings: SettingsDep) -> SiteConfigService:
    """Build the site-config service."""
    return SiteConfigService(session, settings=settings)


def get_principal_merge_service(session: DbSession) -> PrincipalMergeService:
    """Build the account-merge service."""
    return PrincipalMergeService(session)


def get_principal_revoke_service(session: DbSession) -> PrincipalRevokeService:
    """Build the rights-revoke service."""
    return PrincipalRevokeService(session)


def get_cd_variant_service(
    session: DbSession, request: Request, settings: SettingsDep
) -> CdVariantService:
    """Build the CD-variant service.

    Only the logo upload and download touch the object storage. Without MinIO
    (development, contract CI) those two routes answer 503.
    """
    storage = getattr(request.app.state, "object_storage", None)
    return CdVariantService(session, storage=storage, settings=settings)


def get_pdf_branding_service(
    session: DbSession, request: Request, settings: SettingsDep
) -> PdfBrandingService:
    """Build the PDF branding service. Without MinIO the upload and the file answer 503."""
    storage = getattr(request.app.state, "object_storage", None)
    return PdfBrandingService(session, storage=storage, settings=settings)


ServiceDep = Annotated[ConfigService, Depends(get_config_service)]


PdfBrandingServiceDep = Annotated[PdfBrandingService, Depends(get_pdf_branding_service)]


SiteServiceDep = Annotated[SiteConfigService, Depends(get_site_config_service)]


CdVariantServiceDep = Annotated[CdVariantService, Depends(get_cd_variant_service)]


MergeServiceDep = Annotated[PrincipalMergeService, Depends(get_principal_merge_service)]


RevokeServiceDep = Annotated[PrincipalRevokeService, Depends(get_principal_revoke_service)]


DelegationMailerDep = Annotated[DelegationMailer, Depends(get_delegation_mailer)]


#: Content-Length cap for a logo upload, applied before FastAPI buffers the body.
#: Defense in depth next to the nginx cap and the authoritative in-service check.
_enforce_cd_logo_body = body_cap("attachment_max_bytes")


TeamsAdmin = Annotated[Principal, Depends(require_principal("org.admin.team.manage"))]


TypesAdmin = Annotated[Principal, Depends(require_principal("org.admin.type.manage"))]


#: Deleting an application type is destructive, so it has its own permission.
TypesDeleteAdmin = Annotated[Principal, Depends(require_principal("org.admin.type.delete"))]


SiteAdmin = Annotated[Principal, Depends(require_principal("org.admin.site.manage"))]


#: The feature switches change the platform for every person, so they have their own key.
FeaturesAdmin = Annotated[Principal, Depends(require_principal("org.admin.feature.manage"))]
#: The page "Link-Hosts" decides where a web link may lead (spec 003394).
LinkHostsAdmin = Annotated[Principal, Depends(require_principal("org.admin.integration.manage"))]


RolesAdmin = Annotated[Principal, Depends(require_principal("org.admin.role.manage"))]


WebhookAdmin = Annotated[Principal, Depends(require_principal("org.admin.webhook.manage"))]


UsersAdmin = Annotated[Principal, Depends(require_principal("org.admin.user.manage"))]


#: A separate key, because the merge rewrites the history of two accounts and cannot
#: be undone.
MergeAdmin = Annotated[Principal, Depends(require_principal("org.admin.user.merge"))]


#: Revoke the rights of a person ("Rechte entziehen"). A separate key, because it
#: clears whole Teams, the pool entries and the delegations of planned meetings. No
#: OAuth scope carries it, so it is a web-only action.
RevokeAdmin = Annotated[Principal, Depends(require_principal("org.admin.user.revoke_groups"))]


CdVariantsAdmin = Annotated[Principal, Depends(require_principal("org.admin.cd_variant.manage"))]


#: The global flow save accepts EITHER key. ``create_global_flow`` gives the reason.
FlowVersionAdmin = Annotated[
    Principal, Depends(require_any_permission("org.admin.type.manage", "org.admin.flow.manage"))
]


#: All admin area permissions, for ANY-of reads and the admin landing page.
_ALL_ADMIN_AREAS = (
    "org.admin.site.manage",
    "org.admin.team.manage",
    "org.admin.type.manage",
    "org.admin.role.manage",
    "org.admin.office.assign",
    "org.admin.user.manage",
    "org.admin.cd_variant.manage",
    "org.admin.deadline.manage",
)


_TEAMS = Depends(require_principal("org.admin.team.manage"))


_TYPES = Depends(require_principal("org.admin.type.manage"))


_SITE = Depends(require_principal("org.admin.site.manage"))


_ROLES = Depends(require_principal("org.admin.role.manage"))


_USERS = Depends(require_principal("org.admin.user.manage"))


_WEBHOOK = Depends(require_principal("org.admin.webhook.manage"))


_CD_VARIANTS = Depends(require_principal("org.admin.cd_variant.manage"))


#: The teams page needs the CD-variant list as a dropdown source.
_CD_VARIANT_OPTIONS = Depends(
    require_any_permission("org.admin.team.manage", "org.admin.cd_variant.manage")
)


_ANY_ADMIN_AREA = Depends(require_any_permission(*_ALL_ADMIN_AREAS))


#: The principal search serves the user page, the person picker of the memberships
#: (dialog "Inhaber", spec 003549) and the person picker of the account erasure.
_PRINCIPAL_READERS = Depends(
    require_any_permission(
        "org.admin.team.manage",
        "org.admin.role.manage",
        "org.admin.user.manage",
        "org.admin.office.assign",
        "org.privacy.erase",
    )
)


#: The flow editor and the budget tree read the global flow. Writes stay on the
#: strict permission.
_FLOW_READABLE = Depends(
    require_any_permission(
        "org.admin.type.manage", "org.admin.flow.manage", "org.finance.budget.configure"
    )
)


_WEBHOOK_OR_FLOW = Depends(
    require_any_permission("org.admin.webhook.manage", "org.admin.flow.manage")
)


_TYPES_OR_FORM = Depends(require_any_permission("org.admin.type.manage", "org.admin.form.manage"))
