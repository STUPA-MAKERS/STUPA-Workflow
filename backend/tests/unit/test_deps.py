"""TDD for the auth dependencies with real resolution."""

from __future__ import annotations

from datetime import UTC, datetime, timedelta
from types import SimpleNamespace

import pytest
from starlette.requests import Request

from app import deps
from app.deps import (
    Applicant,
    Principal,
    get_current_applicant,
    get_current_principal,
    require_applicant,
    require_group,
    require_principal,
)
from app.modules.auth import sessions
from app.modules.auth.models import ApplicantSession, AuthSession
from app.settings import Settings, load_settings
from app.shared.errors import ForbiddenError, UnauthorizedError
from tests._support.auth_fakes import fake_session, result

SECRET = "deps-secret-0123456"


def _settings() -> Settings:
    return load_settings(
        database_url="postgresql+asyncpg://x/y",
        session_secret=SECRET,
        magic_link_secret="magic-link-secret-0",
    )


def _request(
    *, cookies: dict[str, str] | None = None, headers: dict[str, str] | None = None, query: str = ""
) -> Request:
    raw: list[tuple[bytes, bytes]] = []
    if cookies:
        raw.append((b"cookie", "; ".join(f"{k}={v}" for k, v in cookies.items()).encode()))
    for k, v in (headers or {}).items():
        raw.append((k.lower().encode(), v.encode()))
    return Request({"type": "http", "headers": raw, "query_string": query.encode()})


def test_require_principal_no_session_unauthorized() -> None:
    with pytest.raises(UnauthorizedError):
        require_principal("org.application.view")(principal=None)


def test_require_principal_missing_perm_forbidden() -> None:
    p = Principal(sub="u", permissions={"org.application.view"})
    with pytest.raises(ForbiddenError):
        require_principal("admin.config")(principal=p)


def test_require_principal_ok() -> None:
    p = Principal(sub="u", permissions={"org.application.view"})
    assert require_principal("org.application.view")(principal=p) is p


def test_require_group_no_session_unauthorized() -> None:
    with pytest.raises(UnauthorizedError):
        require_group("stupa")(principal=None)


def test_require_group_not_member_forbidden() -> None:
    p = Principal(sub="u", groups={"asta"})
    with pytest.raises(ForbiddenError):
        require_group("stupa")(principal=p)


def test_require_group_ok() -> None:
    p = Principal(sub="u", groups={"stupa"})
    assert require_group("stupa")(principal=p) is p


def test_require_applicant_no_token_unauthorized() -> None:
    with pytest.raises(UnauthorizedError):
        require_applicant()(applicant=None)


def test_require_applicant_ok() -> None:
    a = Applicant(application_id="a1")
    assert require_applicant()(applicant=a) is a


def _applicant_row(
    *,
    sid: str = "as1",
    application_id: str = "a1",
    expired: bool = False,
    revoked: bool = False,
) -> ApplicantSession:
    """Build an applicant session row; a signed opaque sid maps to such a server-side row."""
    now = datetime.now(UTC)
    row = ApplicantSession(
        sid=sid,
        application_id=application_id,
        expires_at=now - timedelta(seconds=1) if expired else now + timedelta(hours=1),
    )
    if revoked:
        row.revoked_at = now
    return row


def _cookie(sid: str = "as1") -> str:
    return sessions._sign_applicant_sid(SECRET, sid)


async def test_get_current_applicant_bearer() -> None:
    req = _request(headers={"Authorization": f"Bearer {_cookie()}"})
    db = fake_session(result(_applicant_row(application_id="a1")))
    applicant = await get_current_applicant(req, db, _settings(), _unused_resolver)
    assert applicant is not None
    assert applicant.application_id == "a1"


async def _unused_resolver(_db: object, _email: str) -> Applicant:
    raise AssertionError("no e-mail session in this test")


async def test_get_current_applicant_email_session_uses_the_given_resolver() -> None:
    """The lookup that the app wires in resolves an e-mail session (spec 000649)."""
    seen: list[str] = []

    async def _resolve(_db: object, email: str) -> Applicant:
        seen.append(email)
        return Applicant(email=email, application_ids=frozenset({"a7"}))

    row = _applicant_row()
    row.application_id = None
    row.email = "x@y.de"
    req = _request(headers={"Authorization": f"Bearer {_cookie()}"})
    applicant = await get_current_applicant(req, fake_session(result(row)), _settings(), _resolve)
    assert seen == ["x@y.de"]
    assert applicant is not None
    assert applicant.covers("a7")


def test_email_session_resolver_is_unset_without_the_app() -> None:
    """The bare dependency fails loudly, so a missing wiring never opens a session."""
    with pytest.raises(RuntimeError):
        deps.get_email_session_resolver()


def test_create_app_wires_the_email_session_resolver() -> None:
    """`create_app` overrides the dependency with the lookup of `applications`."""
    from app.main import create_app
    from app.modules.applications.email_login import resolve_session

    override = create_app().dependency_overrides[deps.get_email_session_resolver]
    assert override() is resolve_session


async def test_get_current_applicant_query_param_not_accepted() -> None:
    """Reject the ``?t=`` query parameter, because a token in the query string leaks."""
    req = _request(query=f"t={_cookie()}")
    assert await get_current_applicant(req, fake_session(), _settings(), _unused_resolver) is None


async def test_get_current_applicant_cookie() -> None:
    req = _request(cookies={_settings().applicant_cookie_name: _cookie()})
    db = fake_session(result(_applicant_row(application_id="a3")))
    applicant = await get_current_applicant(req, db, _settings(), _unused_resolver)
    assert applicant is not None
    assert applicant.application_id == "a3"


async def test_get_current_applicant_no_token() -> None:
    applicant = await get_current_applicant(
        _request(), fake_session(), _settings(), _unused_resolver
    )
    assert applicant is None


async def test_get_current_applicant_invalid_token() -> None:
    req = _request(headers={"Authorization": "Bearer garbage"})
    assert await get_current_applicant(req, fake_session(), _settings(), _unused_resolver) is None


async def test_get_current_applicant_forged_secret_no_row() -> None:
    """Resolve a correctly signed sid without a database row to None."""
    req = _request(headers={"Authorization": f"Bearer {_cookie('forged')}"})
    applicant = await get_current_applicant(
        req, fake_session(result()), _settings(), _unused_resolver
    )
    assert applicant is None


async def test_get_current_applicant_revoked() -> None:
    req = _request(headers={"Authorization": f"Bearer {_cookie()}"})
    db = fake_session(result(_applicant_row(revoked=True)))
    assert await get_current_applicant(req, db, _settings(), _unused_resolver) is None


async def test_get_current_principal_no_cookie() -> None:
    assert await get_current_principal(_request(), fake_session(), _settings()) is None


async def test_get_current_principal_invalid_session(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _none(*a: object, **k: object) -> None:
        return None

    monkeypatch.setattr(deps.sessions, "load_principal_session", _none)
    req = _request(cookies={_settings().session_cookie_name: "x"})
    assert await get_current_principal(req, fake_session(), _settings()) is None


async def test_get_current_principal_orphan_session(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _sess(*a: object, **k: object) -> AuthSession:
        return AuthSession(sid="s", principal_id="pid")

    monkeypatch.setattr(deps.sessions, "load_principal_session", _sess)
    req = _request(cookies={_settings().session_cookie_name: "x"})
    assert await get_current_principal(req, fake_session(result()), _settings()) is None


async def test_get_current_principal_ok(monkeypatch: pytest.MonkeyPatch) -> None:
    """Resolve the principal of a valid session.

    The session was checked at the IdP a moment ago, so the renewal is not due.
    """

    async def _sess(*a: object, **k: object) -> AuthSession:
        return AuthSession(sid="s", principal_id="pid", revalidated_at=datetime.now(UTC))

    async def _resolve(*a: object, **k: object) -> Principal:
        return Principal(sub="u1", permissions={"org.application.view"})

    monkeypatch.setattr(deps.sessions, "load_principal_session", _sess)
    monkeypatch.setattr(deps.rbac, "resolve_principal", _resolve)
    req = _request(cookies={_settings().session_cookie_name: "x"})
    principal = await get_current_principal(
        req, fake_session(result(SimpleNamespace(active=True))), _settings()
    )
    assert principal is not None
    assert principal.sub == "u1"


async def test_get_current_principal_deactivated(monkeypatch: pytest.MonkeyPatch) -> None:
    """Do not resolve a deactivated principal (active=False)."""

    async def _sess(*a: object, **k: object) -> AuthSession:
        return AuthSession(sid="s", principal_id="pid")

    monkeypatch.setattr(deps.sessions, "load_principal_session", _sess)
    req = _request(cookies={_settings().session_cookie_name: "x"})
    principal = await get_current_principal(
        req, fake_session(result(SimpleNamespace(active=False))), _settings()
    )
    assert principal is None


async def test_get_current_principal_renewal_ends_session(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def _sess(*a: object, **k: object) -> AuthSession:
        return AuthSession(sid="s", principal_id="pid")

    async def _renew(*a: object, **k: object) -> bool:
        return False

    monkeypatch.setattr(deps.sessions, "load_principal_session", _sess)
    monkeypatch.setattr(deps, "renew_principal_session", _renew)
    req = _request(cookies={_settings().session_cookie_name: "x"})
    principal = await get_current_principal(
        req, fake_session(result(SimpleNamespace(active=True))), _settings()
    )
    assert principal is None


async def test_get_current_principal_deactivated_by_renewal(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    row = SimpleNamespace(active=True)

    async def _sess(*a: object, **k: object) -> AuthSession:
        return AuthSession(sid="s", principal_id="pid")

    async def _renew(*a: object, **k: object) -> bool:
        row.active = False
        return True

    monkeypatch.setattr(deps.sessions, "load_principal_session", _sess)
    monkeypatch.setattr(deps, "renew_principal_session", _renew)
    req = _request(cookies={_settings().session_cookie_name: "x"})
    assert await get_current_principal(req, fake_session(result(row)), _settings()) is None
