"""FastAPI auth dependencies.

`get_current_principal` resolves a session cookie or an OAuth bearer token to an
RBAC-resolved principal. `get_current_applicant` resolves a signed opaque `sid`
from a bearer header or a cookie to an applicant session.
`require_principal`, `require_group` and `require_applicant` raise 401 without
authentication. `require_principal` and `require_group` raise 403 when the
permission or the group is missing.

`Principal` and `Applicant` come from `app.modules.auth.principal`. That module is
a leaf, so the re-export avoids an import cycle between `deps` and `auth`.
"""

from __future__ import annotations

from collections.abc import Awaitable, Callable
from dataclasses import replace
from datetime import UTC, datetime
from typing import Annotated

from fastapi import Depends, Request
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import get_session
from app.modules.auth import oauth, oauth_service, rbac, sessions
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Applicant, Principal
from app.modules.auth.session_renewal import renew_principal_session
from app.settings import Settings, get_settings
from app.shared.errors import ForbiddenError, UnauthorizedError

__all__ = [
    "Applicant",
    "DbSession",
    "Principal",
    "get_current_applicant",
    "get_current_principal",
    "get_email_session_resolver",
    "require_applicant",
    "require_group",
    "require_principal",
]

DbSession = Annotated[AsyncSession, Depends(get_session)]
SettingsDep = Annotated[Settings, Depends(get_settings)]
#: The lookup that turns the address of an e-mail session into an `Applicant`.
EmailSessionResolver = Callable[[AsyncSession, str], Awaitable[Applicant]]


def get_email_session_resolver() -> EmailSessionResolver:
    """Return the lookup of the e-mail sessions. `create_app` overrides this dependency.

    The module `applications` owns the lookup, and this file must import no module
    above `auth` (spec 000649). So the app wires the lookup in, and an
    app without it fails loudly at the first e-mail session.
    """
    raise RuntimeError("The e-mail session resolver is not configured.")


def _bearer_token(request: Request, settings: Settings) -> str | None:
    """Read the applicant token from `Authorization: Bearer` or the HttpOnly cookie.

    The function does not accept a `?t=` query parameter on purpose. A token in the
    query string leaks through the Referer header, the browser history and the logs.
    The magic link carries its token in the URL fragment. The frontend exchanges the
    fragment for the cookie with a POST request.
    """
    auth = request.headers.get("Authorization", "")
    if auth.startswith("Bearer "):
        return auth[7:]
    return request.cookies.get(settings.applicant_cookie_name)


def _principal_bearer_token(request: Request) -> str | None:
    """Return the OAuth access token from `Authorization: Bearer apat_…`, else `None`.

    Only the `apat_` prefix counts as a principal token. This function ignores a
    signed applicant bearer token from a magic link. The applicant path handles it.
    """
    auth = request.headers.get("Authorization", "")
    if not auth.startswith("Bearer "):
        return None
    token = auth[7:]
    return token if oauth.is_access_token(token) else None


async def _principal_from_access_token(
    db: AsyncSession, token: str, now: datetime
) -> Principal | None:
    """Resolve an OAuth access token to a scoped principal.

    Returns:
        The scoped principal, or `None` when the token is invalid or expired.

    The kill switch re-checks ``org.integration.mcp.use`` against the UNSCOPED permission set
    (before the
    scope cap), because revoking ``org.integration.mcp.use`` must invalidate the tokens already
    issued.
    """
    resolved = await oauth_service.resolve_access_grant(db, token=token, now=now)
    if resolved is None:
        return None
    principal_id, scope = resolved.principal_id, resolved.scope
    row = (
        await db.execute(select(PrincipalRow).where(PrincipalRow.id == principal_id))
    ).scalar_one_or_none()
    if row is None or row.active is False:
        return None
    principal = await rbac.resolve_principal(db, row, now)
    if not principal.has("org.integration.mcp.use"):
        return None
    return replace(
        principal,
        scope_permissions=oauth.scope_permissions(oauth.parse_scope(scope)),
        grant={"id": str(resolved.grant_id), "client": resolved.client_id},
    )


async def get_current_principal(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
) -> Principal | None:
    """Resolve the principal from an OAuth bearer token (MCP) or the session cookie.

    The function tries a `Bearer apat_…` token first and caps the permissions to
    the token scope. Without such a token it falls back to the session cookie.

    Returns:
        The resolved principal, or `None` when no credential is valid.

    A long session checks the account at the IdP from time to time. The check can end the
    session and can change the groups and memberships of the row.
    """
    now = datetime.now(UTC)
    bearer = _principal_bearer_token(request)
    if bearer is not None:
        return await _principal_from_access_token(db, bearer, now)
    cookie = request.cookies.get(settings.session_cookie_name)
    if not cookie:
        return None
    session = await sessions.load_principal_session(
        db,
        secret=settings.session_secret,
        cookie_value=cookie,
        now=now,
        max_age=sessions.SESSION_COOKIE_MAX_AGE,
    )
    if session is None:
        return None
    row = (
        await db.execute(select(PrincipalRow).where(PrincipalRow.id == session.principal_id))
    ).scalar_one_or_none()
    if row is None or row.active is False:
        return None
    if not await renew_principal_session(db, settings, session=session, principal=row, now=now):
        return None
    if row.active is False:
        return None
    return await rbac.resolve_principal(db, row, now)


async def get_current_applicant(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    resolve_email_session: Annotated[EmailSessionResolver, Depends(get_email_session_resolver)],
) -> Applicant | None:
    """Resolve the server-side magic-link session (signed opaque `sid`) to an Applicant.

    The function checks the signature of the `sid` first. It then looks the `sid` up
    in `applicant_session`. Access needs a row that exists, is not revoked and is not
    expired. A token forged from `SESSION_SECRET` alone matches no row and gives
    `None`.

    An applicant session has no scope: each action checks the current state, and the
    edit service answers 409 in a locked state.

    A session of the e-mail login is bound to an address. It is resolved fresh at
    each request, so the applications of the address are read again. The module
    `applications` owns this lookup (`get_email_session_resolver`).
    """
    token = _bearer_token(request, settings)
    if not token:
        return None
    row = await sessions.load_applicant_session(
        db,
        secret=settings.session_secret,
        cookie_value=token,
        now=datetime.now(UTC),
        max_age=settings.applicant_session_ttl_hours * 3600,
    )
    if row is None:
        return None
    if row.email is not None:
        return await resolve_email_session(db, row.email)
    return Applicant(application_id=str(row.application_id))


def require_principal(*perms: str) -> Callable[..., Principal]:
    """Return a dependency: 401 without a session, 403 on missing permission."""

    def dependency(
        principal: Annotated[Principal | None, Depends(get_current_principal)],
    ) -> Principal:
        if principal is None:
            raise UnauthorizedError("Authentication required.")
        missing = [p for p in perms if not principal.has(p)]
        if missing:
            raise ForbiddenError(f"Missing permission(s): {', '.join(missing)}")
        return principal

    return dependency


def refuse_agent_token(principal: Principal, detail: str) -> None:
    """Refuse an OAuth token with 403 ``cookie_session_required``.

    Call it after the permission check, so a token without the permission still gets
    the plain 403 of the missing permission. A route that only a person in the browser
    may use calls it, whatever the scope says (spec 002921).
    """
    if principal.scope_permissions is not None:
        raise ForbiddenError(detail, code="cookie_session_required")


def require_any_permission(*perms: str) -> Callable[..., Principal]:
    """Return a dependency: 401 without a session, 403 unless ANY permission matches.

    Use this for a shared read endpoint that serves several admin areas. One example
    is `/admin/config-schemas`, which the type editor and the branding editor both
    read.
    """

    def dependency(
        principal: Annotated[Principal | None, Depends(get_current_principal)],
    ) -> Principal:
        if principal is None:
            raise UnauthorizedError("Authentication required.")
        if not any(principal.has(p) for p in perms):
            raise ForbiddenError(f"Missing permission(s): one of {', '.join(perms)}")
        return principal

    return dependency


def require_group(group: str) -> Callable[..., Principal]:
    """Return a dependency: 401 without a session, 403 if not in the (team) group."""

    def dependency(
        principal: Annotated[Principal | None, Depends(get_current_principal)],
    ) -> Principal:
        if principal is None:
            raise UnauthorizedError("Authentication required.")
        if not principal.in_group(group):
            raise ForbiddenError(f"Not a member of group: {group}")
        return principal

    return dependency


def require_applicant() -> Callable[..., Applicant]:
    """Return a dependency: 401 without a valid magic-link token."""

    def dependency(
        applicant: Annotated[Applicant | None, Depends(get_current_applicant)],
    ) -> Applicant:
        if applicant is None:
            raise UnauthorizedError("Valid magic-link required.")
        return applicant

    return dependency
