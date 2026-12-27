"""Unit tests of the calendar endpoints with TestClient and dependency_overrides."""

from __future__ import annotations

import re
import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime, time
from types import SimpleNamespace

import pytest
from fastapi.testclient import TestClient

from app.db import get_session
from app.deps import Principal, get_current_principal
from app.main import create_app
from app.modules.calendar import service as calendar_service
from app.modules.calendar.ics import AppointmentEvent, CardEvent, DueCard, ExternalEvent
from app.settings import get_settings, load_settings
from tests._support.auth_fakes import fake_session, result

SETTINGS = load_settings(
    database_url="postgresql+asyncpg://x/y",
    session_secret="session-secret-0123",
    magic_link_secret="magic-link-secret-0",
    public_base_url="https://stupa.example",
    cookie_secure=False,
)


def _client(db: object, principal: Principal | None = None) -> TestClient:
    app = create_app(SETTINGS)

    async def _fake_db() -> AsyncIterator[object]:
        yield db

    app.dependency_overrides[get_settings] = lambda: SETTINGS
    app.dependency_overrides[get_session] = _fake_db
    if principal is not None:
        app.dependency_overrides[get_current_principal] = lambda: principal
    return TestClient(app, follow_redirects=False)


def test_me_without_token_returns_null_url() -> None:
    db = fake_session(result(SimpleNamespace(calendar_token=None)))
    resp = _client(db, Principal(sub="u1")).get("/api/calendar/me")
    assert resp.status_code == 200
    assert resp.json() == {"url": None}


def test_me_with_token_returns_feed_url() -> None:
    db = fake_session(result(SimpleNamespace(calendar_token="TOK123")))
    resp = _client(db, Principal(sub="u1")).get("/api/calendar/me")
    assert resp.json() == {"url": "https://stupa.example/api/calendar/TOK123.ics"}


def test_me_requires_authentication() -> None:
    """Answer 401 without a cookie: the real resolver runs and reads no database."""
    resp = _client(fake_session()).get("/api/calendar/me")
    assert resp.status_code == 401


def test_rotate_generates_feed_url() -> None:
    """Rotate the token and return the new feed URL."""
    row = SimpleNamespace(calendar_token=None)
    client = _client(fake_session(result(row)), Principal(sub="u1"))
    resp = client.post("/api/calendar/me/rotate")
    assert resp.status_code == 200
    url = resp.json()["url"]
    assert re.fullmatch(r"https://stupa\.example/api/calendar/[\w-]+\.ics", url)
    assert row.calendar_token is not None


def test_feed_unknown_token_is_404() -> None:
    resp = _client(fake_session(result())).get("/api/calendar/nope.ics")
    assert resp.status_code == 404


def test_feed_returns_ics_with_meeting(monkeypatch: pytest.MonkeyPatch) -> None:
    """Serve the ICS body: 18:00 CEST is 16:00Z, 20:00 CEST is 18:00Z."""
    event = CardEvent(
        uid="c1",
        title="Erstiparty",
        start=date(2026, 11, 20),
        end=date(2026, 11, 21),
        stamp=datetime(2026, 1, 1, tzinfo=UTC),
        place="Mensa",
        team_name="Kultur",
    )

    async def _events(_db: object, _row: object) -> list[CardEvent]:
        return [event]

    monkeypatch.setattr(calendar_service, "readable_events", _events)
    due = DueCard(
        uid="d1",
        title="Raum buchen",
        due=date(2026, 11, 18),
        stamp=datetime(2026, 1, 1, tzinfo=UTC),
        board_name="Kultur",
        url="https://stupa.example.org/todos?card=d1",
    )

    async def _due(_db: object, _row: object, _base: str) -> list[DueCard]:
        return [due]

    monkeypatch.setattr(calendar_service, "due_cards", _due)
    termin = AppointmentEvent(
        uid="a1",
        title="Klausurtagung",
        starts_on=date(2026, 12, 1),
        ends_on=date(2026, 12, 1),
        start_time=time(9, 0),
        end_time=time(10, 0),
        stamp=datetime(2026, 1, 1, tzinfo=UTC),
        attendee="u1@example.org",
        answer="accept",
    )

    async def _termine(_db: object, _row: object) -> list[AppointmentEvent]:
        return [termin]

    monkeypatch.setattr(calendar_service, "feed_appointments", _termine)
    extern = ExternalEvent(
        uid="x1",
        title="Vorlesungsbeginn",
        starts_on=date(2026, 10, 5),
        ends_on=date(2026, 10, 5),
        start_time=None,
        end_time=None,
        stamp=datetime(2026, 1, 1, tzinfo=UTC),
        calendar="Hochschule",
    )

    async def _external(_db: object, _row: object) -> list[ExternalEvent]:
        return [extern]

    monkeypatch.setattr(calendar_service, "feed_external", _external)
    principal_row = SimpleNamespace(sub="u1")
    gid = uuid.uuid4()
    meeting = SimpleNamespace(
        id=uuid.uuid4(),
        title="Vollversammlung",
        date=date(2026, 7, 1),
        start_time=time(18, 0),
        end_time=time(20, 0),
        created_at=datetime(2026, 1, 1, tzinfo=UTC),
    )

    async def _teams(_db: object, _sub: str, _perm: str) -> set[uuid.UUID]:
        return {gid}

    monkeypatch.setattr(calendar_service, "team_ids_with_permission", _teams)
    db = fake_session(
        result(principal_row),
        result((meeting, "StuPa")),
        result(),
    )
    resp = _client(db).get("/api/calendar/abctoken.ics")
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith("text/calendar")
    assert 'filename="kalender.ics"' in resp.headers["content-disposition"]
    body = resp.text
    assert "BEGIN:VCALENDAR" in body
    assert "X-WR-CALNAME:Kalender" in body
    assert "SUMMARY:Vollversammlung" in body
    assert "DTSTART:20260701T160000Z" in body
    assert "DTEND:20260701T180000Z" in body
    assert "SUMMARY:Erstiparty" in body
    assert "DTSTART;VALUE=DATE:20261120" in body
    assert "DTEND;VALUE=DATE:20261122" in body
    assert "SUMMARY:Klausurtagung" in body
    assert "SUMMARY:Vorlesungsbeginn" in body and "CATEGORIES:Hochschule" in body
    assert "PARTSTAT=ACCEPTED" in body
    assert "LOCATION:Mensa" in body
    assert "SUMMARY:Raum buchen" in body
    assert "DTSTART;VALUE=DATE:20261118" in body


@pytest.mark.parametrize(
    ("method", "path"),
    [
        ("GET", "/api/admin/calendars"),
        ("POST", "/api/admin/calendars"),
        ("PUT", f"/api/admin/calendars/{uuid.uuid4()}"),
        ("DELETE", f"/api/admin/calendars/{uuid.uuid4()}"),
        ("POST", f"/api/admin/calendars/{uuid.uuid4()}/fetch"),
    ],
)
def test_external_calendar_routes_need_admin_calendars(method: str, path: str) -> None:
    """(spec 000729): each route answers 403 without `org.admin.calendar.manage`."""
    other = Principal(sub="u1", permissions={"org.calendar.manage", "org.admin.integration.manage"})
    body = {"name": "Hochschule", "url": "https://example.org/a.ics"}
    resp = _client(fake_session(), other).request(method, path, json=body)
    assert resp.status_code == 403
