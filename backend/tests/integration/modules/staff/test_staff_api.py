"""The routes of the feature Personal on a real Postgres.

(spec 003600) the feature switch. (spec 003622) the mails go out after the commit.
(spec 003626) the Kalender shows an absence only as absent. (spec 003631) an agent token
acts only on the own data.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass, field, replace
from io import BytesIO

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from openpyxl import load_workbook
from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.deps import get_current_principal
from app.modules.admin.site_config_service import SiteConfigService
from app.modules.auth import oauth
from app.modules.auth.principal import Principal
from app.modules.site_config.features import FeatureSwitches
from app.modules.site_config.models import SiteConfigVersion
from app.modules.staff.access import APPROVE, MANAGE, VIEW
from app.modules.staff.mails import StaffMail
from app.modules.staff.router import get_staff_mail_sender
from app.settings import Settings
from tests._support import teams_db
from tests._support.guest_apps import build_api
from tests.integration.modules.todos.conftest import add_person, clean, maker, settings

__all__ = ["clean", "maker", "settings"]

pytestmark = pytest.mark.integration

WEEK = [480, 480, 480, 480, 480, 0, 0]


@dataclass
class StaffApi:
    """The app with a login switch and the collected mails."""

    app: FastAPI
    mails: list[StaffMail] = field(default_factory=list)

    def login(self, principal: Principal | None) -> None:
        self.app.dependency_overrides[get_current_principal] = (
            (lambda: None) if principal is None else teams_db.logged_in(principal)
        )


@pytest.fixture
async def api(
    migrated: tuple[str, str],
    settings: Settings,
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> AsyncIterator[StaffApi]:
    app = build_api(migrated[1], settings, monkeypatch)
    state = StaffApi(app=app)

    async def _send(_settings: Settings, mails: list[StaffMail], _pool: object) -> None:
        state.mails.extend(mails)

    app.dependency_overrides[get_staff_mail_sender] = lambda: _send
    app.dependency_overrides[get_current_principal] = lambda: None
    await _switch(maker, staff=True)
    yield state
    async with maker() as session:
        await session.execute(delete(SiteConfigVersion))
        await session.commit()


async def _switch(maker: async_sessionmaker[AsyncSession], **switches: bool) -> None:
    async with maker() as session:
        await SiteConfigService(session).put_features(FeatureSwitches(**switches), "test")
        await session.commit()


async def _person(
    maker: async_sessionmaker[AsyncSession], name: str, *permissions: str
) -> tuple[Principal, uuid.UUID]:
    principal, account = await add_person(maker, name)
    if permissions:
        async with maker() as session:
            await teams_db.give_root_role(session, account, f"role-{name}", permissions)
            await session.commit()
    return principal, account


def _token(principal: Principal, *scopes: str) -> Principal:
    return replace(principal, scope_permissions=oauth.scope_permissions(list(scopes)))


def _employ(client: TestClient, account: uuid.UUID) -> str:
    body = {
        "principalId": str(account),
        "startsOn": "2026-01-01",
        "values": {"validFrom": "2026-01-01", "sollMinutes": WEEK, "vacationDays": "30"},
    }
    resp = client.post("/api/staff/employments", json=body)
    assert resp.status_code == 201, resp.text
    return resp.json()["id"]


def _kind(client: TestClient, *, decision: bool) -> str:
    kinds = client.get("/api/staff/kinds").json()
    return next(k["id"] for k in kinds if k["needsDecision"] is decision)


async def test_the_switch_hides_each_route_and_a_request_sends_its_mail(
    api: StaffApi, maker: async_sessionmaker[AsyncSession]
) -> None:
    manager, _ = await _person(maker, "Mara", MANAGE)
    approver, _ = await _person(maker, "Arne", APPROVE)
    employee, employee_id = await _person(maker, "Emil")
    with TestClient(api.app) as client:
        api.login(manager)
        employment = _employ(client, employee_id)
        api.login(employee)
        assert client.get("/api/staff/me").json()["employment"]["id"] == employment
        span = {"kindId": _kind(client, decision=True), "firstDay": "2031-07-01"}
        made = client.post(
            f"/api/staff/employments/{employment}/absences", json={**span, "lastDay": "2031-07-03"}
        )
        assert made.status_code == 201, made.text
        assert [m.key for m in api.mails] == ["staff_request_made"]
        refused = client.post(
            f"/api/staff/employments/{employment}/absences", json={**span, "lastDay": "2031-06-01"}
        )
        assert refused.status_code == 422
        assert len(api.mails) == 1

        api.login(approver)
        absence = made.json()["id"]
        assert client.post(f"/api/staff/absences/{absence}/approve").status_code == 200
        assert [m.key for m in api.mails] == ["staff_request_made", "staff_request_approved"]

        await _switch(maker, staff=False)
        assert client.get("/api/staff/me").status_code == 404
        assert client.get("/api/staff/approvals").status_code == 404
        assert client.get("/api/admin/staff/settings").status_code == 404
        entries = client.get(
            "/api/calendar/entries", params={"from": "2031-07-01", "to": "2031-07-31"}
        )
        assert [e["kind"] for e in entries.json()["items"]] == []

        await _switch(maker, staff=True)
        entries = client.get(
            "/api/calendar/entries", params={"from": "2031-07-01", "to": "2031-07-31"}
        )
        assert [(e["kind"], e["title"]) for e in entries.json()["items"]] == [("absence", "Emil")]


async def test_an_agent_token_acts_only_on_the_own_data(
    api: StaffApi, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003631): 404 without the scope, the own data with it, 403 for a decision."""
    manager, _ = await _person(maker, "Mara", MANAGE)
    approver, approver_id = await _person(maker, "Arne", APPROVE, VIEW)
    employee, employee_id = await _person(maker, "Emil")
    with TestClient(api.app) as client:
        api.login(manager)
        employment = _employ(client, employee_id)
        other = _employ(client, approver_id)
        month = f"/api/staff/employments/{employment}/months/2026/6"

        api.login(_token(employee, "read", "todos:write"))
        assert client.get(month).status_code == 404
        assert client.get("/api/staff/me").status_code == 404

        api.login(_token(employee, "staff:use"))
        assert client.get(month).status_code == 200
        assert client.post("/api/staff/clock/in").status_code == 201
        span = {
            "kindId": _kind(client, decision=True),
            "firstDay": "2031-07-01",
            "lastDay": "2031-07-03",
        }
        made = client.post(f"/api/staff/employments/{employment}/absences", json=span)
        assert made.status_code == 201, made.text
        assert client.get(f"/api/staff/employments/{other}").status_code == 404
        assert (
            client.get(
                "/api/staff/absent", params={"first": "2031-07-01", "last": "2031-07-31"}
            ).status_code
            == 404
        )

        export = f"/api/staff/employments/{employment}/export/2026.xlsx"
        book = client.get(export, params={"locale": "en"})
        assert book.status_code == 200
        sheets = load_workbook(BytesIO(book.content))
        assert len(sheets.sheetnames) == 12
        assert sheets["2026-01"].cell(row=1, column=1).value == "Date"
        assert client.get(f"/api/staff/employments/{other}/export/2026.xlsx").status_code == 404

        api.login(_token(approver, "staff:use", "read", "admin:write"))
        absence = made.json()["id"]
        assert client.post(f"/api/staff/absences/{absence}/approve").status_code == 403
        assert client.get("/api/staff/approvals").status_code == 403
        assert client.post(f"{month}/sign-off", json={}).status_code == 403
        assert client.get("/api/admin/staff/settings").status_code == 403
        absent = client.get(
            "/api/staff/absent", params={"first": "2031-07-01", "last": "2031-07-31"}
        )
        assert absent.status_code == 200

        api.login(_token(manager, "staff:use"))
        assert client.get("/api/staff/employments").status_code == 403
        assert client.get(f"/api/staff/employments/{employment}").status_code == 404


def test_the_scope_is_opt_in_and_carries_no_decision_key() -> None:
    assert "staff:use" in oauth.OPT_IN_SCOPES
    assert "staff:use" in oauth.DEFAULT_SCOPE.split()
    every = oauth.scope_permissions(oauth.parse_scope(oauth.DEFAULT_SCOPE))
    assert VIEW in every
    assert not {APPROVE, MANAGE, "org.admin.staff.manage"} & every
