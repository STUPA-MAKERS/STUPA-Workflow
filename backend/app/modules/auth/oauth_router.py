"""OAuth2 authorization-server endpoints for native and MCP clients.

The flow is authorization code plus PKCE (RFC 6749 and RFC 7636).

1. `/authorize` validates the client_id, the redirect_uri (loopback only) and the PKCE
   challenge. It stores the request signed in the `ap_oauth_tx` cookie. It then sends the
   browser through the existing OIDC login.
2. `/finish` runs after the OIDC callback and leads to the consent screen. The consent
   mints a one-time authorization code.
3. `/token` exchanges a code or a refresh token for an opaque, scoped token pair.

A plaintext token appears only in the body of the token response. The database holds
SHA-256 hashes only. A scope caps the permissions at runtime.
"""

from __future__ import annotations

from datetime import UTC, datetime
from typing import Annotated, Any
from urllib.parse import urlencode, urlparse
from uuid import UUID

from fastapi import APIRouter, Depends, Form, Query, Request, Response, status
from fastapi.responses import JSONResponse, RedirectResponse
from sqlalchemy import select

from app.deps import DbSession, Principal, SettingsDep, require_principal
from app.modules.auth import oauth, oauth_service, sessions
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.oauth_models import OAuthToken
from app.modules.auth.oauth_service import IssuedTokens
from app.modules.teams.held_roles import active_team_roles
from app.settings import Settings
from app.shared.errors import BadRequestError, ForbiddenError, NotFoundError, ProblemDetail
from app.shared.schemas import FrozenModel

router = APIRouter(prefix="/oauth", tags=["oauth"])
well_known_router = APIRouter(tags=["oauth"])

#: 10-minute window from authorize to finish across the OIDC hop.
_TX_MAX_AGE = 600
_LOOPBACK_HOSTS = {"127.0.0.1", "localhost", "::1"}

#: The AppError-based endpoints return problem+json. The token endpoint follows the RFC
#: 6749 OAuth error JSON instead. See below.
_PROBLEM: dict[str, Any] = {"model": ProblemDetail}
_REDIRECT = {"description": "Redirect (protocol error back to the loopback redirect_uri)."}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


class OAuthError(FrozenModel, frozen=True):
    """RFC 6749 token error body with `error` and `error_description`.

    This body is not problem+json on purpose. OAuth and MCP clients expect exactly this
    schema. The `x-error-contract` marker exempts the token endpoint from the app-wide
    rewrite.
    """

    error: str
    error_description: str | None = None


#: The token route documents its own 4xx as application/json with OAuthError. The 422 keeps
#: the app-wide problem+json body of the global validation handler.
_OAUTH_ERR: dict[str, Any] = {"model": OAuthError}
_PROBLEM_JSON: dict[str, Any] = {
    "description": "Validation Error",
    "content": {
        "application/problem+json": {"schema": {"$ref": "#/components/schemas/ProblemDetail"}}
    },
}


def _is_loopback_redirect(redirect_uri: str) -> bool:
    """Allow only http loopback redirects, the native-app pattern of RFC 8252."""
    try:
        u = urlparse(redirect_uri)
    except ValueError:
        return False
    return u.scheme == "http" and (u.hostname or "") in _LOOPBACK_HOSTS


def _redirect_error(redirect_uri: str, *, error: str, state: str) -> RedirectResponse:
    params = {"error": error, **({"state": state} if state else {})}
    return RedirectResponse(
        _loopback_redirect(redirect_uri, params),
        status_code=status.HTTP_302_FOUND,
    )


@router.get(
    "/authorize",
    status_code=status.HTTP_307_TEMPORARY_REDIRECT,
    responses={302: _REDIRECT, **_errors(400, 404)},
)
def authorize(
    settings: SettingsDep,
    response_type: Annotated[str, Query()] = "",
    client_id: Annotated[str, Query()] = "",
    redirect_uri: Annotated[str, Query()] = "",
    code_challenge: Annotated[str, Query()] = "",
    code_challenge_method: Annotated[str, Query()] = "",
    scope: Annotated[str, Query()] = "",
    state: Annotated[str, Query()] = "",
) -> RedirectResponse:
    """Validate the authorize request and start the OIDC login.

    The signed `ap_oauth_tx` cookie carries the request across the OIDC hop.

    The client_id and the redirect_uri are checked first and answer 400, because a
    redirect to an invalid redirect_uri is an open redirect. After that check the
    route reports protocol errors to the redirect_uri. It then starts the OIDC
    login; with the ``ap_oauth_tx`` cookie present, the callback redirects to
    ``/api/oauth/finish`` (``auth/router.callback``).
    """
    if not settings.oidc_enabled:
        raise NotFoundError("OAuth is not configured.")
    if client_id != settings.oauth_mcp_client_id:
        raise BadRequestError("Unknown client_id.")
    if not _is_loopback_redirect(redirect_uri):
        raise BadRequestError("redirect_uri must be an http loopback URI.")
    if response_type != "code":
        return _redirect_error(redirect_uri, error="unsupported_response_type", state=state)
    if code_challenge_method != "S256" or not code_challenge:
        return _redirect_error(redirect_uri, error="invalid_request", state=state)
    try:
        scopes = oauth.parse_scope(scope)
    except oauth.OAuthError as exc:
        return _redirect_error(redirect_uri, error=exc.error, state=state)

    tx = sessions.issue_oauth_tx(
        settings.session_secret,
        {
            "client_id": client_id,
            "redirect_uri": redirect_uri,
            "code_challenge": code_challenge,
            "scope": " ".join(scopes),
            "state": state,
        },
    )
    login_url = settings.public_base_url.rstrip("/") + "/api/auth/login"
    resp = RedirectResponse(login_url, status_code=status.HTTP_307_TEMPORARY_REDIRECT)
    resp.set_cookie(
        settings.oauth_tx_cookie_name,
        tx,
        max_age=_TX_MAX_AGE,
        **sessions.cookie_kwargs(settings),  # type: ignore[arg-type]
    )
    return resp


@router.get("/finish", status_code=status.HTTP_302_FOUND, responses=_errors(400, 401))
async def finish(
    request: Request,
    settings: SettingsDep,
    _principal: Annotated[Principal, Depends(require_principal())],
) -> RedirectResponse:
    """Redirect to the in-app consent screen after the OIDC login.

    This route mints nothing. The user first confirms the scope and the lifetime on
    `/oauth/consent`. `POST /api/oauth/consent` then mints the code.
    """
    tx_cookie = request.cookies.get(settings.oauth_tx_cookie_name)
    if (
        not tx_cookie
        or sessions.load_oauth_tx(settings.session_secret, tx_cookie, _TX_MAX_AGE) is None
    ):
        raise BadRequestError("Invalid or expired OAuth transaction.")
    dest = settings.public_base_url.rstrip("/") + "/oauth/consent"
    return RedirectResponse(dest, status_code=status.HTTP_302_FOUND)


def _token_error(error: str, description: str, code: int = 400) -> JSONResponse:
    return JSONResponse({"error": error, "error_description": description}, status_code=code)


async def _grant(
    db: DbSession,
    settings: Settings,
    *,
    grant_type: str,
    code: str,
    code_verifier: str,
    redirect_uri: str,
    refresh_token: str,
    client_id: str,
) -> IssuedTokens | None:
    """Run the grant that `grant_type` names.

    Returns:
        The new token pair, or `None` for a grant type the server does not support.

    Raises:
        OAuthError: The code or the refresh token is refused.
    """
    now = datetime.now(UTC)
    match grant_type:
        case "authorization_code":
            return await oauth_service.exchange_code(
                db,
                code=code,
                code_verifier=code_verifier,
                redirect_uri=redirect_uri,
                client_id=client_id,
                now=now,
                access_ttl=settings.oauth_access_ttl_seconds,
                refresh_ttl=settings.oauth_refresh_ttl_seconds,
            )
        case "refresh_token":
            return await oauth_service.refresh_tokens(
                db,
                refresh_token=refresh_token,
                client_id=client_id,
                now=now,
                access_ttl=settings.oauth_access_ttl_seconds,
                refresh_ttl=settings.oauth_refresh_ttl_seconds,
            )
        case _:
            return None


@router.post(
    "/token",
    openapi_extra={"x-error-contract": "oauth"},
    responses={400: _OAUTH_ERR, 401: _OAUTH_ERR, 404: _OAUTH_ERR, 422: _PROBLEM_JSON},
)
async def token(
    db: DbSession,
    settings: SettingsDep,
    grant_type: Annotated[str, Form()] = "",
    code: Annotated[str, Form()] = "",
    code_verifier: Annotated[str, Form()] = "",
    redirect_uri: Annotated[str, Form()] = "",
    refresh_token: Annotated[str, Form()] = "",
    client_id: Annotated[str, Form()] = "",
) -> JSONResponse:
    """Exchange an authorization code or a refresh token for a scoped token pair.

    The token pair is opaque. The endpoint follows RFC 6749.

    An OAuth error still commits, because the refresh-reuse detection can
    cascade-revoke a token family before it raises ``invalid_grant``. A pure
    validation error leaves no pending change, so that commit does nothing.
    """
    if not settings.oidc_enabled:
        return _token_error("invalid_request", "OAuth is not configured.", 404)
    if client_id != settings.oauth_mcp_client_id:
        return _token_error("invalid_client", "unknown client_id.", 401)
    try:
        issued = await _grant(
            db,
            settings,
            grant_type=grant_type,
            code=code,
            code_verifier=code_verifier,
            redirect_uri=redirect_uri,
            refresh_token=refresh_token,
            client_id=client_id,
        )
    except oauth.OAuthError as exc:
        await db.commit()
        return _token_error(exc.error, exc.description)
    if issued is None:
        return _token_error("unsupported_grant_type", f"grant_type={grant_type!r}")
    await db.commit()
    return JSONResponse(
        {
            "access_token": issued.access_token,
            "token_type": "Bearer",
            "expires_in": issued.expires_in,
            "refresh_token": issued.refresh_token,
            "scope": issued.scope,
        }
    )


async def _principal_row_id(db: DbSession, principal: Principal) -> UUID | None:
    return (
        await db.execute(select(PrincipalRow.id).where(PrincipalRow.sub == principal.sub))
    ).scalar_one_or_none()


def _loopback_redirect(redirect_uri: str, params: dict[str, str]) -> str:
    sep = "&" if urlparse(redirect_uri).query else "?"
    return f"{redirect_uri}{sep}{urlencode(params)}"


@router.get("/consent-request", responses=_errors(400, 401))
async def consent_request(
    request: Request,
    db: DbSession,
    settings: SettingsDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> dict[str, Any]:
    """Return the pending authorize request for the consent UI.

    The response holds the client, the requested scopes and the selectable lifetimes. It
    also marks the scopes that the user holds. That mark is a UX hint only, because
    the server caps the permissions at runtime. An admin holds all of them. A key
    counts when the user holds it globally OR through a team role in any team;
    otherwise a team chair would see ``meetings:write`` as not held. An opt-in scope
    (``paperless:use``) shows only when the user holds it, and ``optIn`` tells the page to
    start it unticked (spec 002920).
    """
    tx_cookie = request.cookies.get(settings.oauth_tx_cookie_name)
    tx = (
        sessions.load_oauth_tx(settings.session_secret, tx_cookie, _TX_MAX_AGE)
        if tx_cookie
        else None
    )
    if tx is None:
        raise BadRequestError("Invalid or expired OAuth transaction.")
    requested = oauth.parse_scope(tx["scope"])
    team_perms = {
        p
        for _, role in await active_team_roles(db, principal.sub)
        for p in (role.permissions or [])
    }
    held = {
        s
        for s in requested
        if s in oauth.OPEN_SCOPES
        or any(principal.has(p) or p in team_perms for p in oauth.SCOPES.get(s, frozenset()))
    }
    return {
        "clientId": tx["client_id"],
        "canUseMcp": principal.has("org.integration.mcp.use"),
        "requestedScopes": [
            {"key": s, "held": s in held, "optIn": s in oauth.OPT_IN_SCOPES}
            for s in oauth.offered_scopes(requested, held)
        ],
        "lifetimes": list(oauth.LIFETIMES.keys()),
        "defaultLifetime": oauth.DEFAULT_LIFETIME,
    }


class _ConsentBody(FrozenModel, frozen=True):
    approve: bool
    scopes: tuple[str, ...] = ()
    lifetime: str | None = None


@router.post("/consent", responses=_errors(400, 401, 403))
async def consent(
    body: _ConsentBody,
    request: Request,
    response: Response,
    db: DbSession,
    settings: SettingsDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> dict[str, str]:
    """Process the consent of the user.

    On approval the endpoint mints a code with the chosen scope and lifetime. On denial it
    reports `error=access_denied` to the loopback redirect_uri. The tx is single-use,
    so the cookie goes in every case. The chosen scopes must be known and requested,
    which blocks an escalation past the request of the client.

    Returns:
        The redirect URL. The frontend does the redirect.
    """
    tx_cookie = request.cookies.get(settings.oauth_tx_cookie_name)
    tx = (
        sessions.load_oauth_tx(settings.session_secret, tx_cookie, _TX_MAX_AGE)
        if tx_cookie
        else None
    )
    if tx is None:
        raise BadRequestError("Invalid or expired OAuth transaction.")
    state = {"state": tx["state"]} if tx["state"] else {}
    response.delete_cookie(settings.oauth_tx_cookie_name, path="/")

    if not body.approve:
        return {
            "redirect": _loopback_redirect(tx["redirect_uri"], {"error": "access_denied", **state})
        }

    if not principal.has("org.integration.mcp.use"):
        raise ForbiddenError("Missing permission: org.integration.mcp.use")
    requested = set(oauth.parse_scope(tx["scope"]))
    chosen = [s for s in body.scopes if s in requested and s in oauth.SCOPES]
    if not chosen:
        raise BadRequestError("Select at least one valid scope.")
    row_id = await _principal_row_id(db, principal)
    if row_id is None:
        raise BadRequestError("Principal not found.")

    code = await oauth_service.create_authorization_code(
        db,
        principal_id=row_id,
        client_id=tx["client_id"],
        redirect_uri=tx["redirect_uri"],
        code_challenge=tx["code_challenge"],
        scope=" ".join(chosen),
        now=datetime.now(UTC),
        ttl_seconds=settings.oauth_code_ttl_seconds,
        access_ttl_seconds=oauth.resolve_lifetime(body.lifetime),
    )
    await db.commit()
    return {"redirect": _loopback_redirect(tx["redirect_uri"], {"code": code, **state})}


@router.get("/grants", responses=_errors(401))
async def list_grants(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_principal())],
) -> list[dict[str, Any]]:
    """List the OAuth grants of the logged-in user that are not revoked (self-service).

    A null expiry means that the token never expires.
    """
    pid = await _principal_row_id(db, principal)
    if pid is None:
        return []
    rows = (
        (
            await db.execute(
                select(OAuthToken)
                .where(OAuthToken.principal_id == pid, OAuthToken.revoked_at.is_(None))
                .order_by(OAuthToken.created_at.desc())
            )
        )
        .scalars()
        .all()
    )
    return [
        {
            "id": str(r.id),
            "clientId": r.client_id,
            "scope": r.scope,
            "createdAt": r.created_at.isoformat() if r.created_at else None,
            "accessExpiresAt": (r.access_expires_at.isoformat() if r.access_expires_at else None),
            "refreshExpiresAt": (
                r.refresh_expires_at.isoformat() if r.refresh_expires_at else None
            ),
        }
        for r in rows
    ]


@router.delete(
    "/grants/{grant_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    responses=_errors(401, 404),
)
async def revoke_grant(
    grant_id: str,
    db: DbSession,
    principal: Annotated[Principal, Depends(require_principal())],
) -> None:
    """Revoke a grant of the logged-in user.

    The access token and the refresh token become invalid at once. A grant of another user
    gives a 404. An administrator revokes a grant of another user through
    `DELETE /api/admin/oauth-grants/{grant_id}`, which uses the same service call.
    """
    pid = await _principal_row_id(db, principal)
    row = await oauth_service.load_grant(db, grant_id)
    if row is None or pid is None or row.principal_id != pid:
        raise NotFoundError("Grant not found.")
    if oauth_service.revoke_grant(row, datetime.now(UTC)):
        await db.commit()


@router.delete("/grants", status_code=status.HTTP_204_NO_CONTENT, responses=_errors(401))
async def revoke_all_grants(
    db: DbSession,
    principal: Annotated[Principal, Depends(require_principal())],
) -> None:
    """Revoke every grant of the logged-in user.

    This is the kill switch for all agents of this user.
    """
    pid = await _principal_row_id(db, principal)
    if pid is None:
        return
    await oauth_service.revoke_all_grants(db, principal_id=pid, now=datetime.now(UTC))
    await db.commit()


@well_known_router.get("/.well-known/oauth-authorization-server")
def authorization_server_metadata(settings: SettingsDep) -> JSONResponse:
    """Return the RFC 8414 authorization-server metadata for client discovery."""
    base = settings.public_base_url.rstrip("/")
    return JSONResponse(
        {
            "issuer": base,
            "authorization_endpoint": f"{base}/api/oauth/authorize",
            "token_endpoint": f"{base}/api/oauth/token",
            "response_types_supported": ["code"],
            "grant_types_supported": ["authorization_code", "refresh_token"],
            "code_challenge_methods_supported": ["S256"],
            "token_endpoint_auth_methods_supported": ["none"],
            "scopes_supported": sorted(oauth.SCOPES.keys()),
        }
    )


@well_known_router.get("/.well-known/oauth-protected-resource")
def protected_resource_metadata(settings: SettingsDep) -> JSONResponse:
    """Return the RFC 9728 protected-resource metadata for MCP discovery."""
    base = settings.public_base_url.rstrip("/")
    return JSONResponse(
        {
            "resource": f"{base}/api",
            "authorization_servers": [base],
            "scopes_supported": sorted(oauth.SCOPES.keys()),
        }
    )
