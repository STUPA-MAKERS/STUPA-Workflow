"""Unit tests of the routes of the meeting settings of a team (spec 003074, 003598).

The service is a fake. The tests read the gates (``org.admin.team.manage`` for the change, the
count and the recipients), the backfill of the public protocols on the switch, and the
check of the recipient addresses.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from typing import Any, cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db import get_session
from app.deps import Principal, get_current_principal
from app.main import create_app
from app.modules.team_pages import meeting_settings_router as router_module
from app.modules.team_pages.meeting_settings import TeamMeetingSettingsService
from app.modules.team_pages.schemas import (
    TeamMailRecipients,
    TeamMeetingSettingsOut,
    TeamPublicPreview,
)
from app.shared.errors import NotFoundError
from tests._support.auth_fakes import fake_session

MISSING = uuid.UUID(int=0)


class _Fake:
    """The state of the fake service of one test."""

    def __init__(self) -> None:
        self.public = False
        self.recipients: list[str] = ["list@x.de"]
        self.backfills: list[uuid.UUID] = []


@pytest.fixture
def fake(monkeypatch: pytest.MonkeyPatch) -> _Fake:
    state = _Fake()

    async def _protocols_public(_self: Any, _team_id: uuid.UUID) -> bool:
        return state.public

    async def _patch(
        _self: Any, _team_id: uuid.UUID, payload: Any, _actor: str
    ) -> TeamMeetingSettingsOut:
        if payload.protocols_public is not None:
            state.public = payload.protocols_public
        return TeamMeetingSettingsOut(protocols_public=state.public)

    async def _preview(_self: Any, team_id: uuid.UUID) -> TeamPublicPreview:
        if team_id == MISSING:
            raise NotFoundError("Team not found.", code="team_not_found")
        return TeamPublicPreview(final_count=6, missing_count=5)

    async def _recipients(_self: Any, _team_id: uuid.UUID) -> TeamMailRecipients:
        return TeamMailRecipients(recipients=state.recipients)

    async def _set_recipients(
        _self: Any, _team_id: uuid.UUID, payload: TeamMailRecipients, _actor: str
    ) -> TeamMailRecipients:
        state.recipients = list(payload.recipients)
        return payload

    async def _backfill(_request: Any, _db: Any, _settings: Any, team_id: uuid.UUID) -> None:
        state.backfills.append(team_id)

    monkeypatch.setattr(TeamMeetingSettingsService, "protocols_public", _protocols_public)
    monkeypatch.setattr(TeamMeetingSettingsService, "patch", _patch)
    monkeypatch.setattr(TeamMeetingSettingsService, "public_preview", _preview)
    monkeypatch.setattr(TeamMeetingSettingsService, "mail_recipients", _recipients)
    monkeypatch.setattr(TeamMeetingSettingsService, "set_mail_recipients", _set_recipients)
    from app.modules.protocol import router as protocol_router

    monkeypatch.setattr(protocol_router, "schedule_public_backfill", _backfill)
    return state


def _app(perms: set[str] | None) -> FastAPI:
    app = create_app()

    async def _db() -> AsyncIterator[object]:
        yield fake_session()

    async def _on() -> None:
        return None

    app.dependency_overrides[get_session] = _db
    for dep in router_module.router.dependencies:
        dependency = cast(Any, dep).dependency
        if dependency is not None:
            app.dependency_overrides[dependency] = _on
    if perms is not None:
        app.dependency_overrides[get_current_principal] = lambda: Principal(
            sub="admin", permissions=perms
        )
    return app


def _client(perms: set[str] | None = None) -> TestClient:
    return TestClient(_app(perms))


def test_the_routes_need_a_login(fake: _Fake) -> None:
    client = _client()
    gid = uuid.uuid4()
    assert client.get(f"/api/teams/{gid}/public-preview").status_code == 401
    assert client.get(f"/api/teams/{gid}/mail-recipients").status_code == 401


def test_the_admin_routes_need_admin_teams(fake: _Fake) -> None:
    client = _client({"team.view"})
    gid = uuid.uuid4()
    assert client.get(f"/api/teams/{gid}/public-preview").status_code == 403
    assert client.get(f"/api/teams/{gid}/mail-recipients").status_code == 403
    assert client.patch(f"/api/teams/{gid}/meeting-settings", json={}).status_code == 403


def test_the_public_preview_counts_and_answers_404(fake: _Fake) -> None:
    client = _client({"org.admin.team.manage"})
    assert client.get(f"/api/teams/{uuid.uuid4()}/public-preview").json() == {
        "finalCount": 6,
        "missingCount": 5,
    }
    assert client.get(f"/api/teams/{MISSING}/public-preview").status_code == 404


def test_the_mail_recipients_round_trip(fake: _Fake) -> None:
    """GET lists the recipients; PUT replaces them without case-insensitive duplicates."""
    client = _client({"org.admin.team.manage"})
    gid = uuid.uuid4()
    assert client.get(f"/api/teams/{gid}/mail-recipients").json() == {"recipients": ["list@x.de"]}
    res = client.put(
        f"/api/teams/{gid}/mail-recipients",
        json={"recipients": ["a@x.de", " a@X.de ", "b@y.org"]},
    )
    assert res.status_code == 200
    assert res.json() == {"recipients": ["a@x.de", "b@y.org"]}


def test_the_mail_recipients_refuse_a_bad_address(fake: _Fake) -> None:
    client = _client({"org.admin.team.manage"})
    res = client.put(
        f"/api/teams/{uuid.uuid4()}/mail-recipients", json={"recipients": ["not-an-email"]}
    )
    assert res.status_code == 422


def test_the_switch_on_schedules_the_backfill_once(fake: _Fake) -> None:
    """Off to on schedules the public backfill once; on to on and off do not."""
    client = _client({"org.admin.team.manage"})
    gid = uuid.uuid4()
    res = client.patch(f"/api/teams/{gid}/meeting-settings", json={"protocolsPublic": True})
    assert res.status_code == 200 and res.json()["protocolsPublic"] is True
    assert fake.backfills == [gid]
    client.patch(f"/api/teams/{gid}/meeting-settings", json={"protocolsPublic": True})
    client.patch(f"/api/teams/{gid}/meeting-settings", json={"protocolsPublic": False})
    assert fake.backfills == [gid]
