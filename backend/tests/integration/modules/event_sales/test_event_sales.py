"""The pretix and Mollie integrations on a real Postgres, against a fake pretix and Mollie.

(spec 003080), mollie/003092 the admin pages save the connection, test it and
need their permission. (spec 003100), 003101 the allowlist and no read returns
the token. (spec 003083) the link, its shop and 409 for a second Event.
(spec 003084) the section "Verkauf". (spec 003085) the action "Aktualisieren", once a minute.
(spec 003086) one booking per paid order and per refund, each once, and a failure with its cause.
(spec 003090) the audit entries. (spec 003094, 003095, 003096, 003097), 003103 the read of the
payments, the fees with one sub-booking per Event, and the money without an Event.
(spec 003104) the action "Daten abrufen" and 409 `sync_running`.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, text, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.deps import get_current_principal
from app.modules.audit.models import AuditEntry
from app.modules.auth.principal import Principal
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_models import BudgetExpense
from app.modules.budget.tree_schemas import BudgetNodeCreate, FiscalYearCreate
from app.modules.event_sales.router import get_factories
from app.modules.event_sales.sync import Factories, try_lock
from app.modules.pretix.models import PretixEventLink
from app.modules.todos.models import Link
from app.settings import Settings
from tests._support.guest_apps import build_api, guest_settings
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.sales_fakes import (
    MOLLIE_TOKEN,
    ORGANIZER,
    PRETIX_HOST,
    PRETIX_TOKEN,
    PRETIX_URL,
    FakeMollie,
    FakePretix,
    money,
)
from tests.integration.conftest import clear_privacy_tables
from tests.integration.modules.todos.conftest import (
    add_member,
    add_person,
    add_team,
    delete_made_teams,
    team_of,
)

pytestmark = pytest.mark.integration

Maker = async_sessionmaker[AsyncSession]

_ADMIN = Principal(
    sub="sales-admin",
    roles=["admin"],
    email="admin@example.org",
    permissions=set(ROOT_TEAM_PERMISSIONS),
)
_NOBODY = Principal(sub="sales-nobody", roles=["member"], email="nobody@example.org")

_SALES_TABLES = (
    "pretix_settings, pretix_event_link, pretix_booking, mollie_settings, mollie_payment, "
    "mollie_move, mollie_settlement, mollie_booking, sales_sync_state"
)


def _clear(eng: Engine) -> None:
    clear_privacy_tables(eng)
    with eng.begin() as conn:
        conn.execute(text(f"TRUNCATE {_SALES_TABLES} RESTART IDENTITY CASCADE"))
    delete_made_teams(eng)


@pytest.fixture
def clean(engine: Engine) -> Iterator[Engine]:
    _clear(engine)
    try:
        yield engine
    finally:
        _clear(engine)


@pytest.fixture
async def maker(migrated: tuple[str, str], clean: Engine) -> AsyncIterator[Maker]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@pytest.fixture
def settings(migrated: tuple[str, str]) -> Settings:
    return guest_settings(migrated[1]).model_copy(update={"pretix_host_allowlist": [PRETIX_HOST]})


def _pretix() -> FakePretix:
    return FakePretix(
        events=[
            {
                "slug": "party",
                "name": {"de": "Semesterparty"},
                "date_from": "2026-12-11T20:00:00Z",
                "public_url": f"{PRETIX_URL}/{ORGANIZER}/party/",
                "currency": "EUR",
            },
            {
                "slug": "fahrt",
                "name": "Erstifahrt",
                "date_from": "2026-10-01T08:00:00Z",
                "currency": "EUR",
            },
        ],
        items={"party": [{"id": 1, "name": "Vorverkauf"}]},
        quotas={"party": [{"name": "Einlass", "available_number": 98}]},
        orders={
            "party": [
                {
                    "code": "AAA11",
                    "status": "p",
                    "total": "10.00",
                    "payment_date": "2026-11-20",
                    "positions": [{"item": 1}],
                    "payments": [{"local_id": 1, "state": "confirmed", "amount": "10.00"}],
                },
                {
                    "code": "TTT99",
                    "status": "p",
                    "testmode": True,
                    "total": "10.00",
                    "payment_date": "2026-11-20",
                    "positions": [{"item": 1}],
                    "payments": [{"local_id": 1, "state": "confirmed", "amount": "10.00"}],
                },
                {
                    "code": "CCC33",
                    "status": "c",
                    "total": "10.00",
                    "payment_date": "2026-11-21",
                    "positions": [{"item": 1}],
                    "payments": [{"local_id": 1, "state": "confirmed", "amount": "10.00"}],
                    "refunds": [
                        {
                            "local_id": 1,
                            "state": "done",
                            "amount": "10.00",
                            "execution_date": "2026-11-22",
                        }
                    ],
                },
            ]
        },
    )


def _mollie() -> FakeMollie:
    return FakeMollie(
        payments=[
            {
                "id": "tr_party",
                "mode": "live",
                "amount": money("10.00"),
                "status": "paid",
                "createdAt": "2026-11-20T10:00:00+00:00",
                "paidAt": "2026-11-20T10:01:00+00:00",
                "settlementId": "stl_1",
                "metadata": {"organizer": ORGANIZER, "event": "party"},
            },
            {
                "id": "tr_loose",
                "mode": "live",
                "amount": money("5.00"),
                "status": "paid",
                "createdAt": "2026-11-21T10:00:00+00:00",
                "paidAt": "2026-11-21T10:01:00+00:00",
            },
            {
                "id": "tr_unlinked",
                "mode": "live",
                "amount": money("7.00"),
                "status": "paid",
                "createdAt": "2026-11-21T11:00:00+00:00",
                "paidAt": "2026-11-21T11:01:00+00:00",
                "metadata": {"organizer": ORGANIZER, "event": "unbekannt"},
            },
        ],
        refunds=[
            {
                "id": "re_loose",
                "paymentId": "tr_loose",
                "amount": money("1.00"),
                "status": "refunded",
                "createdAt": "2026-11-22T10:00:00+00:00",
            }
        ],
        settlements=[
            {
                "id": "stl_1",
                "reference": "1234.2611.01",
                "status": "paidout",
                "settledAt": "2026-11-26T08:00:00+00:00",
                "amount": money("9.40"),
                "periods": {"2026": {"11": {"costs": [{"amountGross": money("0.60")}]}}},
            }
        ],
        transactions=[
            {"type": "payment", "context": {"paymentId": "tr_party"}, "deductions": money("-0.32")}
        ],
    )


@dataclass
class World:
    app: FastAPI
    pretix: FakePretix
    mollie: FakeMollie

    def login(self, principal: Principal | None) -> None:
        self.app.dependency_overrides[get_current_principal] = lambda: principal


@pytest.fixture
def world(
    migrated: tuple[str, str], settings: Settings, maker: Maker, monkeypatch: pytest.MonkeyPatch
) -> World:
    app = build_api(migrated[1], settings, monkeypatch)
    state = World(app=app, pretix=_pretix(), mollie=_mollie())
    app.dependency_overrides[get_factories] = lambda: Factories(
        pretix=state.pretix.client, mollie=state.mollie.client
    )
    state.login(None)
    return state


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


def _code(resp: Any, status: int) -> str:
    assert resp.status_code == status, resp.text
    return resp.json()["code"]


async def _unthrottle(maker: Maker) -> None:
    """Forget the newest manual run, so the next one starts at once (spec 003104)."""
    async with maker() as session:
        await session.execute(text("UPDATE sales_sync_state SET manual_run_at = NULL"))
        await session.commit()


async def _cost_centres(maker: Maker) -> tuple[uuid.UUID, uuid.UUID, uuid.UUID]:
    """A Kostenstelle with two leaves and the fiscal year 2026. Return parent and leaves."""
    async with maker() as session:
        svc = BudgetTreeService(session, actor="tester")
        top = await svc.create_node(
            BudgetNodeCreate(key=f"S{uuid.uuid4().hex[:6]}", name="Veranstaltungen")
        )
        income = await svc.create_node(BudgetNodeCreate(key="1", name="Einnahmen", parentId=top.id))
        fees = await svc.create_node(BudgetNodeCreate(key="2", name="Gebühren", parentId=top.id))
        await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))
        await session.commit()
        return top.id, income.id, fees.id


async def _person(maker: Maker, *permissions: str) -> tuple[Principal, uuid.UUID]:
    """A member of a Team whose team holds the Events, with global permissions."""
    gid, _board = await add_team(maker, "Kultur")
    person, pid = await add_person(maker, "Ada")
    await add_member(maker, gid, pid)
    principal = Principal(
        sub=person.sub, email=person.email, display_name="Ada", permissions=set(permissions)
    )
    return principal, await team_of(maker, gid)


def _connect_pretix(client: TestClient, **switches: bool) -> None:
    _ok(
        client.put(
            "/api/admin/pretix",
            json={
                "baseUrl": f"{PRETIX_URL}/",
                "organizer": ORGANIZER,
                "token": PRETIX_TOKEN,
                "showSales": switches.get("show", True),
                "bookIncome": switches.get("book", True),
            },
        )
    )


async def _expenses(maker: Maker) -> list[BudgetExpense]:
    async with maker() as session:
        return list(
            (await session.scalars(select(BudgetExpense).order_by(BudgetExpense.description))).all()
        )


async def _event_links(maker: Maker, event_id: str) -> set[uuid.UUID]:
    async with maker() as session:
        rows = (
            await session.scalars(
                select(Link).where(Link.a_kind == "event", Link.a_id == uuid.UUID(event_id))
            )
        ).all()
        rows_b = (
            await session.scalars(
                select(Link).where(Link.b_kind == "event", Link.b_id == uuid.UUID(event_id))
            )
        ).all()
        return {r.b_id for r in rows} | {r.a_id for r in rows_b}


def test_the_admin_routes_need_their_permission(world: World) -> None:
    world.login(_NOBODY)
    with TestClient(world.app) as client:
        assert client.get("/api/admin/pretix").status_code == 403
        assert client.put("/api/admin/pretix", json={}).status_code in (403, 422)
        assert client.post("/api/admin/pretix/test").status_code == 403
        assert client.get("/api/admin/pretix/failed-bookings").status_code == 403
        assert client.get("/api/admin/mollie").status_code == 403
        assert client.post("/api/admin/mollie/test").status_code == 403
        assert client.get("/api/admin/mollie/failed-bookings").status_code == 403
        assert client.get("/api/pretix/events").status_code == 403
        assert (
            _code(client.post("/api/sales-sync", params={"page": "bookings"}), 403)
            == "sync_forbidden"
        )


async def test_the_connections_save_test_and_never_return_the_token(
    world: World, maker: Maker
) -> None:
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        empty = _ok(client.get("/api/admin/pretix"))
        assert empty["tokenSet"] is False
        assert empty["allowedHosts"] == [PRETIX_HOST]
        assert _ok(client.post("/api/admin/pretix/test")) == {
            "ok": False,
            "error": "not_configured",
            "name": None,
        }
        refused = client.put(
            "/api/admin/pretix",
            json={
                "baseUrl": "https://evil.test",
                "organizer": ORGANIZER,
                "token": "x" * 10,
                "showSales": True,
                "bookIncome": False,
            },
        )
        assert _code(refused, 422) == "pretix_host_not_allowed"
        _connect_pretix(client)
        saved = _ok(client.get("/api/admin/pretix"))
        assert saved["baseUrl"] == PRETIX_URL
        assert saved["tokenSet"] is True
        assert PRETIX_TOKEN not in str(saved)
        assert _ok(client.post("/api/admin/pretix/test"))["ok"] is True
        moved = client.put(
            "/api/admin/pretix",
            json={
                "baseUrl": f"{PRETIX_URL}/other",
                "organizer": ORGANIZER,
                "showSales": True,
                "bookIncome": True,
            },
        )
        assert _code(moved, 422) == "token_required"
        world.pretix.status = 401
        assert _ok(client.post("/api/admin/pretix/test"))["error"] == "unauthorized"

        assert _ok(client.get("/api/admin/mollie"))["tokenSet"] is False
        mollie = _ok(client.put("/api/admin/mollie", json={"token": MOLLIE_TOKEN}))
        assert mollie["tokenSet"] is True
        assert MOLLIE_TOKEN not in str(mollie)
        assert _ok(client.post("/api/admin/mollie/test")) == {
            "ok": True,
            "error": None,
            "name": "Studierendenschaft",
        }
        assert _ok(client.get("/api/admin/mollie"))["organization"] == "Studierendenschaft"
        assert _ok(client.get("/api/sales-sync")) == {"pretix": True, "mollie": True}
        _ok(client.put("/api/admin/mollie", json={"clearToken": True}))
        assert _ok(client.get("/api/sales-sync")) == {"pretix": True, "mollie": False}
    async with maker() as session:
        actions = (await session.scalars(select(AuditEntry.action))).all()
    assert "pretix_connection" in actions
    assert "mollie_connection" in actions


async def test_link_sales_refresh_and_one_booking_per_order(world: World, maker: Maker) -> None:
    parent, income, fees = await _cost_centres(maker)
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        first = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Party"}), 201)
        second = _ok(
            client.post("/api/events", json={"teamId": str(team), "title": "Party 2"}), 201
        )
        assert [e["taken"] for e in _ok(client.get("/api/pretix/events"))] == [False, False]

        link = _ok(client.put(f"/api/pretix/links/{first['id']}", json={"slug": "party"}))
        assert link["name"] == "Semesterparty"
        assert (
            _ok(client.get(f"/api/events/{first['id']}"))["shopUrl"]
            == f"{PRETIX_URL}/{ORGANIZER}/party/"
        )
        taken = client.put(f"/api/pretix/links/{second['id']}", json={"slug": "party"})
        assert _code(taken, 409) == "pretix_event_taken"
        unknown = client.put(f"/api/pretix/links/{second['id']}", json={"slug": "nope"})
        assert _code(unknown, 404) == "pretix_event_unknown"
        assert [e["taken"] for e in _ok(client.get("/api/pretix/events"))] == [True, False]

        before = _ok(client.get(f"/api/events/{first['id']}/sales"))
        assert before["link"]["slug"] == "party"
        assert before["pretix"] is None
        assert before["refreshable"] is True

        _ok(
            client.put(
                f"/api/pretix/links/{first['id']}/income-budget", json={"budgetId": str(parent)}
            )
        )
        failed = _ok(client.post(f"/api/events/{first['id']}/sales/refresh"))
        assert failed["booked"] == 0
        assert {f["cause"] for f in failed["failures"]} == {"cost_centre_not_leaf"}
        assert (
            _code(client.post(f"/api/events/{first['id']}/sales/refresh"), 429)
            == "refresh_too_soon"
        )

        world.login(_ADMIN)
        listed = _ok(client.get("/api/admin/pretix/failed-bookings"))["items"]
        assert {item["key"] for item in listed} == {"AAA11-P1", "CCC33-P1", "CCC33-1"}
        world.login(person)

        _ok(
            client.put(
                f"/api/pretix/links/{first['id']}/income-budget", json={"budgetId": str(income)}
            )
        )
        await _unthrottle(maker)
        booked = _ok(client.post("/api/sales-sync", params={"page": "events"}))
        assert booked == {"booked": 3, "failures": []}
        await _unthrottle(maker)
        again = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
        assert again == {"booked": 0, "failures": []}

        sales = _ok(client.get(f"/api/events/{first['id']}/sales"))
        assert sales["pretix"]["paidSum"] == "10.00"
        assert sales["pretix"]["refundSum"] == "10.00"
        assert sales["pretix"]["products"] == [
            {"name": "Vorverkauf", "paid": 1, "pending": 0, "cancelled": 1}
        ]
        assert sales["pretix"]["quotas"] == [{"name": "Einlass", "available": 98}]
        assert sales["link"]["incomeBudgetName"]

        world.login(_ADMIN)
        assert _ok(client.get("/api/admin/pretix/failed-bookings"))["items"] == []
        world.login(person)
        _ok(client.delete(f"/api/pretix/links/{first['id']}"), 204)
        assert _ok(client.get(f"/api/events/{first['id']}/sales"))["link"] is None

    expenses = await _expenses(maker)
    assert sorted((e.kind, e.amount) for e in expenses) == [
        ("expense", Decimal("10.00")),
        ("income", Decimal("10.00")),
        ("income", Decimal("10.00")),
    ]
    assert {e.budget_id for e in expenses} == {income}
    assert await _event_links(maker, first["id"]) == {e.id for e in expenses}
    assert fees
    assert {r.method for r in world.pretix.requests} == {"GET"}
    async with maker() as session:
        actions = (await session.scalars(select(AuditEntry.action))).all()
    assert {"pretix_link", "pretix_unlink"} <= set(actions)


async def test_mollie_books_fees_per_event_and_money_without_an_event(
    world: World, maker: Maker
) -> None:
    _parent, income, fees = await _cost_centres(maker)
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Party"}), 201)
        _ok(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}))
        world.login(_ADMIN)
        _ok(
            client.put(
                "/api/admin/mollie",
                json={
                    "token": MOLLIE_TOKEN,
                    "feeBudgetId": str(fees),
                    "unassignedBudgetId": str(income),
                },
            )
        )
        world.login(person)
        result = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
        assert result["booked"] == 3
        assert result["failures"] == []
        await _unthrottle(maker)
        assert _ok(client.post("/api/sales-sync", params={"page": "bookings"}))["booked"] == 0

        money_out = _ok(client.get(f"/api/events/{event['id']}/sales"))["mollie"]
        assert money_out["paid"] == "10.00"
        assert money_out["fees"] == "0.32"
        assert [s["reference"] for s in money_out["settlements"]] == ["1234.2611.01"]

        world.pretix.status = 500
        world.mollie.status = 503
        await _unthrottle(maker)
        broken = _ok(client.post("/api/sales-sync", params={"page": "events"}))
        assert {(f["integration"], f["cause"]) for f in broken["failures"]} >= {
            ("mollie", "status")
        }
        world.login(_ADMIN)
        state = _ok(client.get("/api/admin/mollie"))
        assert {(e["part"], e["cause"]) for e in state["readErrors"]} == {
            ("payments", "status"),
            ("refunds", "status"),
            ("chargebacks", "status"),
            ("settlements", "status"),
            ("fees", "status"),
        }
        assert state["readOkAt"] is not None
        failed = _ok(client.get("/api/admin/mollie/failed-bookings"))["items"]
        assert [(f["key"], f["error"]) for f in failed] == [
            ("tr_unlinked", "pretix_event_unlinked")
        ]

    expenses = await _expenses(maker)
    fee = next(e for e in expenses if e.budget_id == fees and e.parent_expense_id is None)
    parts = sorted(e.amount for e in expenses if e.parent_expense_id == fee.id)
    assert fee.amount == Decimal("0.60")
    assert parts == [Decimal("0.28"), Decimal("0.32")]
    loose = sorted((e.kind, e.amount) for e in expenses if e.budget_id == income)
    assert loose == [("expense", Decimal("1.00")), ("income", Decimal("5.00"))]
    event_part = next(
        e for e in expenses if e.parent_expense_id == fee.id and e.amount == Decimal("0.32")
    )
    assert await _event_links(maker, event["id"]) == {event_part.id}
    assert {r.method for r in world.mollie.requests} == {"GET"}


async def test_a_second_run_during_a_run_gets_409(world: World, maker: Maker) -> None:
    person, _team = await _person(maker, "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        async with maker() as holder:
            assert await try_lock(holder)
            busy = client.post("/api/sales-sync", params={"page": "bookings"})
            await holder.rollback()
        assert _code(busy, 409) == "sync_running"
        await _unthrottle(maker)
        assert _ok(client.post("/api/sales-sync", params={"page": "bookings"}))["booked"] == 0


async def test_without_a_connection_the_sync_and_the_picker_are_off(
    world: World, maker: Maker
) -> None:
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(person)
    with TestClient(world.app) as client:
        assert _ok(client.get("/api/sales-sync")) == {"pretix": False, "mollie": False}
        assert (
            _code(client.post("/api/sales-sync", params={"page": "bookings"}), 404)
            == "feature_disabled"
        )
        assert _code(client.get("/api/pretix/events"), 404) == "pretix_off"
        event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "X"}), 201)
        assert (
            _code(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}), 404)
            == "pretix_off"
        )
        sales = _ok(client.get(f"/api/events/{event['id']}/sales"))
        assert sales["connected"] is False
        assert sales["linkable"] is False
        assert _ok(client.post(f"/api/events/{event['id']}/sales/refresh")) == {
            "booked": 0,
            "failures": [],
        }
        world.login(_ADMIN)
        _connect_pretix(client)
        world.pretix.down = True
        world.login(person)
        assert _code(client.get("/api/pretix/events"), 503) == "pretix_unavailable"
        assert (
            _code(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}), 503)
            == "pretix_unavailable"
        )


async def test_the_worker_reads_the_active_links(
    world: World, maker: Maker, settings: Settings
) -> None:
    from worker.event_sales import read_mollie_money, read_pretix_sales

    _parent, income, _fees = await _cost_centres(maker)
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Party"}), 201)
        _ok(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}))
        _ok(
            client.put(
                f"/api/pretix/links/{event['id']}/income-budget", json={"budgetId": str(income)}
            )
        )
    ctx: dict[str, Any] = {
        "settings": settings,
        "sales_sessionmaker": maker,
        "sales_factories": Factories(pretix=world.pretix.client, mollie=world.mollie.client),
    }
    await read_pretix_sales(ctx)
    await read_mollie_money(ctx)
    await read_pretix_sales(ctx)
    async with maker() as session:
        row = await session.scalar(select(PretixEventLink))
        assert row is not None
        assert row.sales_ok_at is not None
        await session.execute(
            update(PretixEventLink).values(sales_ok_at=datetime.now(UTC) - timedelta(days=1))
        )
        await session.commit()
    assert len(await _expenses(maker)) == 3


async def test_a_token_reads_the_sums_and_never_calls_pretix_or_mollie(
    world: World, maker: Maker
) -> None:
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Party"}), 201)
        token = Principal(
            sub=person.sub,
            email=person.email,
            permissions={"org.integration.pretix.use", "org.finance.booking.manage"},
            scope_permissions=frozenset(
                {"org.integration.pretix.use", "org.finance.booking.manage", "team.board.edit"}
            ),
        )
        world.login(token)
        assert _ok(client.get(f"/api/events/{event['id']}/sales"))["connected"] is True
        refused = [
            client.get("/api/pretix/events"),
            client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}),
            client.delete(f"/api/pretix/links/{event['id']}"),
            client.put(f"/api/pretix/links/{event['id']}/income-budget", json={"budgetId": None}),
            client.post(f"/api/events/{event['id']}/sales/refresh"),
            client.post("/api/sales-sync", params={"page": "bookings"}),
        ]
        assert [_code(r, 403) for r in refused] == ["cookie_session_required"] * len(refused)
        admin_token = Principal(
            sub="sales-admin",
            roles=["admin"],
            scope_permissions=frozenset({"org.admin.integration.manage"}),
            permissions=set(ROOT_TEAM_PERMISSIONS),
        )
        world.login(admin_token)
        assert _code(client.post("/api/admin/pretix/test"), 403) == "cookie_session_required"
        assert _code(client.post("/api/admin/mollie/test"), 403) == "cookie_session_required"
    assert world.pretix.requests == []


async def _linked_event(
    world: World, maker: Maker, client: TestClient, budget: uuid.UUID | None
) -> tuple[Principal, dict[str, Any]]:
    """An Event linked to the pretix event `party`, with its income cost centre."""
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(_ADMIN)
    _connect_pretix(client)
    world.login(person)
    event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Party"}), 201)
    _ok(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}))
    if budget is not None:
        _ok(
            client.put(
                f"/api/pretix/links/{event['id']}/income-budget", json={"budgetId": str(budget)}
            )
        )
    return person, event


async def test_the_test_orders_count_nowhere(world: World, maker: Maker) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    with TestClient(world.app) as client:
        _person, event = await _linked_event(world, maker, client, income)
        _ok(client.post("/api/sales-sync", params={"page": "events"}))
        sales = _ok(client.get(f"/api/events/{event['id']}/sales"))
    assert sales["pretix"]["paidSum"] == "10.00"
    assert {e.reference_number for e in await _expenses(maker)} == {"AAA11", "CCC33"}


async def test_the_booking_texts_come_from_the_admin_page(world: World, maker: Maker) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    with TestClient(world.app) as client:
        person, _event = await _linked_event(world, maker, client, income)
        world.login(_ADMIN)
        body = {
            "baseUrl": PRETIX_URL,
            "organizer": ORGANIZER,
            "token": PRETIX_TOKEN,
            "showSales": True,
            "bookIncome": True,
        }
        wrong = client.put("/api/admin/pretix", json={**body, "textIncome": "Ticket {name}"})
        assert _code(wrong, 422) == "template_placeholder_unknown"
        bad_mollie = client.put(
            "/api/admin/mollie", json={"token": MOLLIE_TOKEN, "textFees": "{gebühr}"}
        )
        assert _code(bad_mollie, 422) == "template_placeholder_unknown"
        _ok(client.put("/api/admin/pretix", json={**body, "textIncome": "Ticket {code} – {event}"}))
        assert _ok(client.get("/api/admin/pretix"))["textIncome"] == "Ticket {code} – {event}"
        world.login(person)
        _ok(client.post("/api/sales-sync", params={"page": "events"}))
    texts = sorted(e.description for e in await _expenses(maker))
    assert texts == ["CCC33", "Ticket AAA11 – Semesterparty", "Ticket CCC33 – Semesterparty"]


async def test_mollie_refuses_a_foreign_currency_and_reads_each_part_alone(
    world: World, maker: Maker
) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    world.mollie = FakeMollie(
        payments=[
            {
                "id": "tr_chf",
                "mode": "live",
                "amount": {"value": "12.00", "currency": "CHF"},
                "status": "paid",
                "createdAt": "2026-11-21T10:00:00+00:00",
                "paidAt": "2026-11-21T10:01:00+00:00",
            }
        ],
        refused=frozenset({"/balances"}),
    )
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        _ok(
            client.put(
                "/api/admin/mollie",
                json={"token": MOLLIE_TOKEN, "unassignedBudgetId": str(income)},
            )
        )
        _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
        state = _ok(client.get("/api/admin/mollie"))
        failed = _ok(client.get("/api/admin/mollie/failed-bookings"))["items"]
    assert [(e["part"], e["cause"]) for e in state["readErrors"]] == [("fees", "unauthorized")]
    assert [(f["key"], f["error"]) for f in failed] == [("tr_chf", "currency")]
    assert await _expenses(maker) == []


async def test_a_chargeback_of_an_event_payment_is_booked_once_through_pretix(
    world: World, maker: Maker
) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    world.mollie.chargebacks = [
        {
            "id": "chb_1",
            "paymentId": "tr_party",
            "amount": money("10.00"),
            "createdAt": "2026-11-25T10:00:00+00:00",
        }
    ]
    world.pretix.orders = {
        "party": [
            {
                "code": "AAA11",
                "status": "p",
                "total": "10.00",
                "payment_date": "2026-11-20",
                "positions": [{"item": 1}],
                "payments": [{"local_id": 1, "state": "confirmed", "amount": "10.00"}],
                "refunds": [
                    {
                        "local_id": 1,
                        "state": "external",
                        "amount": "10.00",
                        "execution_date": "2026-11-25",
                    }
                ],
            }
        ]
    }
    with TestClient(world.app) as client:
        person, event = await _linked_event(world, maker, client, income)
        world.login(_ADMIN)
        _ok(client.put("/api/admin/mollie", json={"token": MOLLIE_TOKEN}))
        world.login(person)
        assert _ok(client.post("/api/sales-sync", params={"page": "events"}))["booked"] == 2
        await _unthrottle(maker)
        assert _ok(client.post("/api/sales-sync", params={"page": "bookings"}))["booked"] == 0
    expenses = await _expenses(maker)
    back = [e for e in expenses if e.kind == "expense"]
    assert [(e.amount, e.budget_id, e.reference_number) for e in back] == [
        (Decimal("10.00"), income, "AAA11")
    ]
    assert await _event_links(maker, event["id"]) == {e.id for e in expenses}


async def test_fees_above_the_costs_are_not_booked(world: World, maker: Maker) -> None:
    _parent, _income, fees = await _cost_centres(maker)
    world.mollie.settlements[0]["periods"] = {
        "2026": {"11": {"costs": [{"amountGross": money("0.20")}]}}
    }
    world.mollie.payments = world.mollie.payments[:1]
    with TestClient(world.app) as client:
        await _linked_event(world, maker, client, None)
        world.login(_ADMIN)
        _ok(client.put("/api/admin/mollie", json={"token": MOLLIE_TOKEN, "feeBudgetId": str(fees)}))
        result = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
    assert result["booked"] == 0
    assert [(f["key"], f["cause"]) for f in result["failures"]] == [("stl_1", "fees_exceed_costs")]
    assert await _expenses(maker) == []


async def test_a_settlement_waits_while_its_fees_are_not_read(world: World, maker: Maker) -> None:
    _parent, _income, fees = await _cost_centres(maker)
    world.mollie.payments = world.mollie.payments[:1]
    world.mollie.refused = frozenset({"/balances/bal_1/transactions"})
    with TestClient(world.app) as client:
        await _linked_event(world, maker, client, None)
        world.login(_ADMIN)
        _ok(client.put("/api/admin/mollie", json={"token": MOLLIE_TOKEN, "feeBudgetId": str(fees)}))
        first = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
        assert first["booked"] == 0
        assert await _expenses(maker) == []
        world.mollie.refused = frozenset()
        await _unthrottle(maker)
        second = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
    assert second["booked"] == 1
    expenses = await _expenses(maker)
    fee = next(e for e in expenses if e.parent_expense_id is None)
    parts = sorted(e.amount for e in expenses if e.parent_expense_id == fee.id)
    assert fee.amount == Decimal("0.60")
    assert parts == [Decimal("0.28"), Decimal("0.32")]


async def test_a_second_manual_run_within_a_minute_gets_429(world: World, maker: Maker) -> None:
    person, _team = await _person(maker, "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
        again = client.post("/api/sales-sync", params={"page": "events"})
        assert _code(again, 429) == "refresh_too_soon"


async def test_a_link_belongs_to_its_organizer(world: World, maker: Maker) -> None:
    with TestClient(world.app) as client:
        person, event = await _linked_event(world, maker, client, None)
        assert _ok(client.get(f"/api/events/{event['id']}/sales"))["link"]["slug"] == "party"
        world.login(_ADMIN)
        _ok(
            client.put(
                "/api/admin/pretix",
                json={
                    "baseUrl": PRETIX_URL,
                    "organizer": "andere",
                    "token": PRETIX_TOKEN,
                    "showSales": True,
                    "bookIncome": True,
                },
            )
        )
        world.login(person)
        assert _ok(client.get(f"/api/events/{event['id']}/sales"))["link"] is None
    async with maker() as session:
        row = await session.scalar(select(PretixEventLink))
    assert row is not None
    assert row.organizer == ORGANIZER


async def test_a_public_address_that_is_no_web_address_is_not_the_shop(
    world: World, maker: Maker
) -> None:
    world.pretix.events[0]["public_url"] = "javascript:alert(1)"
    with TestClient(world.app) as client:
        _person, event = await _linked_event(world, maker, client, None)
        assert _ok(client.get(f"/api/events/{event['id']}"))["shopUrl"] is None


async def test_a_pretix_event_without_a_currency_is_not_booked(world: World, maker: Maker) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    del world.pretix.events[0]["currency"]
    with TestClient(world.app) as client:
        await _linked_event(world, maker, client, income)
        result = _ok(client.post("/api/sales-sync", params={"page": "events"}))
    assert result["booked"] == 0
    assert {f["cause"] for f in result["failures"]} == {"currency"}
    assert await _expenses(maker) == []


async def test_without_a_complete_pretix_connection_mollie_books_nothing(
    world: World, maker: Maker
) -> None:
    _parent, income, fees = await _cost_centres(maker)
    person, _team = await _person(maker, "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _ok(client.put("/api/admin/pretix", json={"showSales": True, "bookIncome": True}))
        _ok(
            client.put(
                "/api/admin/mollie",
                json={
                    "token": MOLLIE_TOKEN,
                    "feeBudgetId": str(fees),
                    "unassignedBudgetId": str(income),
                },
            )
        )
        world.login(person)
        result = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
    assert result["booked"] == 0
    assert await _expenses(maker) == []


async def test_a_payment_of_another_pretix_organizer_is_not_booked_without_an_event(
    world: World, maker: Maker
) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    world.mollie = FakeMollie(
        payments=[
            {
                "id": "tr_other",
                "mode": "live",
                "amount": money("8.00"),
                "status": "paid",
                "createdAt": "2026-11-21T10:00:00+00:00",
                "paidAt": "2026-11-21T10:01:00+00:00",
                "metadata": {"organizer": "frueher", "event": "party"},
            }
        ]
    )
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        _ok(
            client.put(
                "/api/admin/mollie",
                json={"token": MOLLIE_TOKEN, "unassignedBudgetId": str(income)},
            )
        )
        result = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
        failed = _ok(client.get("/api/admin/mollie/failed-bookings"))["items"]
    assert result["booked"] == 0
    assert result["failures"] == []
    assert [(f["key"], f["error"]) for f in failed] == [("tr_other", "pretix_event_unlinked")]
    assert await _expenses(maker) == []


async def test_a_test_payment_of_mollie_counts_nowhere(world: World, maker: Maker) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    world.mollie.payments = [
        {**row, "mode": "test"} if row["id"] == "tr_loose" else row for row in world.mollie.payments
    ]
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        _ok(
            client.put(
                "/api/admin/mollie",
                json={"token": MOLLIE_TOKEN, "unassignedBudgetId": str(income)},
            )
        )
        result = _ok(client.post("/api/sales-sync", params={"page": "bookings"}))
    assert result["booked"] == 0
    assert await _expenses(maker) == []


async def test_the_cost_centres_of_the_page_mollie_need_budget_book(
    world: World, maker: Maker
) -> None:
    _parent, income, fees = await _cost_centres(maker)
    keeper = Principal(
        sub="mollie-keeper",
        email="keeper@example.org",
        permissions={"org.admin.integration.manage"},
    )
    booker = Principal(
        sub="mollie-booker",
        email="booker@example.org",
        permissions={"org.admin.integration.manage", "org.finance.booking.manage"},
    )
    with TestClient(world.app) as client:
        world.login(keeper)
        refused = client.put(
            "/api/admin/mollie", json={"token": MOLLIE_TOKEN, "feeBudgetId": str(fees)}
        )
        assert _code(refused, 403) == "budget_book_required"
        _ok(client.put("/api/admin/mollie", json={"token": MOLLIE_TOKEN, "textFees": "Gebühren"}))
        world.login(booker)
        unknown = client.put("/api/admin/mollie", json={"feeBudgetId": str(uuid.uuid4())})
        assert _code(unknown, 422) == "budget_not_found"
        saved = _ok(
            client.put(
                "/api/admin/mollie",
                json={"feeBudgetId": str(fees), "unassignedBudgetId": str(income)},
            )
        )
        assert (saved["feeBudgetName"], saved["unassignedBudgetName"]) == ("Gebühren", "Einnahmen")
        world.login(keeper)
        kept = _ok(
            client.put(
                "/api/admin/mollie",
                json={
                    "feeBudgetId": str(fees),
                    "unassignedBudgetId": str(income),
                    "textFees": "Kosten",
                },
            )
        )
        assert kept["feeBudgetId"] == str(fees)


async def test_an_old_event_gets_its_orders_booked_once_after_the_field_is_set(
    world: World, maker: Maker
) -> None:
    from app.modules.event_sales.pretix_sync import active_links
    from app.modules.events.models import Event

    _parent, income, _fees = await _cost_centres(maker)
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Party"}), 201)
        _ok(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "party"}))
        long_ago = datetime.now(UTC).date() - timedelta(days=400)
        async with maker() as session:
            await session.execute(
                update(Event).values(status="gone", starts_on=long_ago, ends_on=long_ago)
            )
            await session.commit()
            assert await active_links(session, ORGANIZER, datetime.now(UTC).date()) == []
        _ok(
            client.put(
                f"/api/pretix/links/{event['id']}/income-budget", json={"budgetId": str(income)}
            )
        )
        booked = _ok(client.post("/api/sales-sync", params={"page": "events"}))
    assert booked["booked"] > 0
    assert booked["failures"] == []
    async with maker() as session:
        row = await session.scalar(select(PretixEventLink))
        assert row is not None
        assert row.income_read_at is not None
        assert await active_links(session, ORGANIZER, datetime.now(UTC).date()) == []


def _add_series(world: World) -> None:
    """The series `ball` with the dates 11 (May) and 12 (June) and two orders.

    The order MIX01 buys one ticket of 6.00 for May and one of 4.00 for June, JUN01 one
    ticket of 4.00 for June (spec 003296). Mollie paid MIX01 with a fee of 0.50.
    """
    world.pretix.events.append(
        {
            "slug": "ball",
            "name": "Ball",
            "date_from": "2027-05-01T19:00:00Z",
            "public_url": f"{PRETIX_URL}/{ORGANIZER}/ball/",
            "currency": "EUR",
            "has_subevents": True,
        }
    )
    world.pretix.subevents["ball"] = [
        {"id": 11, "name": "Ball Mai", "date_from": "2027-05-01T19:00:00Z"},
        {"id": 12, "name": "Ball Juni", "date_from": "2027-06-01T19:00:00Z"},
    ]
    world.pretix.items["ball"] = [{"id": 5, "name": "Ticket"}]
    world.pretix.quotas["ball"] = [
        {"name": "Mai", "available_number": 40, "subevent": 11},
        {"name": "Juni", "available_number": 50, "subevent": 12},
    ]
    world.pretix.orders["ball"] = [
        {
            "code": "MIX01",
            "status": "p",
            "total": "10.00",
            "payment_date": "2026-11-20",
            "positions": [
                {"item": 5, "price": "6.00", "subevent": 11},
                {"item": 5, "price": "4.00", "subevent": 12},
            ],
            "payments": [{"local_id": 1, "state": "confirmed", "amount": "10.00"}],
        },
        {
            "code": "JUN01",
            "status": "p",
            "total": "4.00",
            "payment_date": "2026-11-21",
            "positions": [{"item": 5, "price": "4.00", "subevent": 12}],
            "payments": [{"local_id": 1, "state": "confirmed", "amount": "4.00"}],
        },
    ]
    world.mollie.payments = [
        {
            "id": "tr_mix",
            "mode": "live",
            "amount": money("10.00"),
            "status": "paid",
            "createdAt": "2026-11-20T10:00:00+00:00",
            "paidAt": "2026-11-20T10:01:00+00:00",
            "settlementId": "stl_1",
            "metadata": {"organizer": ORGANIZER, "event": "ball", "order": "MIX01"},
        }
    ]
    world.mollie.refunds = []
    world.mollie.transactions = [
        {"type": "payment", "context": {"paymentId": "tr_mix"}, "deductions": money("-0.50")}
    ]


async def test_two_dates_of_a_series_link_two_events_and_split_the_money(
    world: World, maker: Maker
) -> None:
    _parent, income, fees = await _cost_centres(maker)
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    _add_series(world)
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        may, june, whole = (
            _ok(client.post("/api/events", json={"teamId": str(team), "title": title}), 201)
            for title in ("Mai", "Juni", "Ganze Reihe")
        )
        series = next(e for e in _ok(client.get("/api/pretix/events")) if e["slug"] == "ball")
        assert series["series"] is True

        link = _ok(
            client.put(f"/api/pretix/links/{may['id']}", json={"slug": "ball", "subeventId": 11})
        )
        assert (link["subeventId"], link["subeventName"]) == (11, "Ball Mai")
        assert (
            _ok(client.get(f"/api/events/{may['id']}"))["shopUrl"]
            == f"{PRETIX_URL}/{ORGANIZER}/ball/11/"
        )
        _ok(client.put(f"/api/pretix/links/{june['id']}", json={"slug": "ball", "subeventId": 12}))
        same = client.put(
            f"/api/pretix/links/{whole['id']}", json={"slug": "ball", "subeventId": 12}
        )
        assert _code(same, 409) == "pretix_event_taken"
        all_of_it = client.put(f"/api/pretix/links/{whole['id']}", json={"slug": "ball"})
        assert _code(all_of_it, 409) == "pretix_event_taken"
        unknown = client.put(
            f"/api/pretix/links/{whole['id']}", json={"slug": "ball", "subeventId": 99}
        )
        assert _code(unknown, 404) == "pretix_subevent_unknown"
        no_series = client.put(
            f"/api/pretix/links/{whole['id']}", json={"slug": "party", "subeventId": 11}
        )
        assert _code(no_series, 404) == "pretix_subevent_unknown"
        dates = _ok(client.get("/api/pretix/events/ball/subevents"))
        assert [(d["id"], d["taken"]) for d in dates] == [(12, True), (11, True)]

        for event in (may, june):
            _ok(
                client.put(
                    f"/api/pretix/links/{event['id']}/income-budget",
                    json={"budgetId": str(income)},
                )
            )
        world.login(_ADMIN)
        _ok(client.put("/api/admin/mollie", json={"token": MOLLIE_TOKEN, "feeBudgetId": str(fees)}))
        world.login(person)
        first = _ok(client.post("/api/sales-sync", params={"page": "events"}))
        assert first["failures"] == []
        await _unthrottle(maker)
        again = _ok(client.post("/api/sales-sync", params={"page": "events"}))
        assert again == {"booked": 0, "failures": []}

        may_sales = _ok(client.get(f"/api/events/{may['id']}/sales"))
        june_sales = _ok(client.get(f"/api/events/{june['id']}/sales"))
        assert may_sales["pretix"]["products"] == [
            {"name": "Ticket", "paid": 1, "pending": 0, "cancelled": 0}
        ]
        assert may_sales["pretix"]["paidSum"] == "6.00"
        assert may_sales["pretix"]["quotas"] == [{"name": "Mai", "available": 40}]
        assert june_sales["pretix"]["paidSum"] == "8.00"
        assert june_sales["pretix"]["products"][0]["paid"] == 2
        assert may_sales["mollie"]["paid"] == "6.00"
        assert may_sales["mollie"]["fees"] == "0.30"
        assert june_sales["mollie"]["paid"] == "4.00"
        assert june_sales["mollie"]["fees"] == "0.20"

    expenses = await _expenses(maker)
    income_rows = sorted((e.reference_number, e.amount) for e in expenses if e.budget_id == income)
    assert income_rows == [
        ("JUN01", Decimal("4.00")),
        ("MIX01", Decimal("4.00")),
        ("MIX01", Decimal("6.00")),
    ]
    fee = next(e for e in expenses if e.budget_id == fees and e.parent_expense_id is None)
    parts = {e.id: e.amount for e in expenses if e.parent_expense_id == fee.id}
    assert sorted(parts.values()) == [Decimal("0.10"), Decimal("0.20"), Decimal("0.30")]
    may_links = await _event_links(maker, may["id"])
    june_links = await _event_links(maker, june["id"])
    assert {parts[i] for i in may_links if i in parts} == {Decimal("0.30")}
    assert {parts[i] for i in june_links if i in parts} == {Decimal("0.20")}
    assert not may_links & june_links


async def test_a_change_from_the_whole_series_to_a_date_books_nothing_twice(
    world: World, maker: Maker
) -> None:
    _parent, income, _fees = await _cost_centres(maker)
    person, team = await _person(maker, "org.integration.pretix.use", "org.finance.booking.manage")
    _add_series(world)
    world.login(_ADMIN)
    with TestClient(world.app) as client:
        _connect_pretix(client)
        world.login(person)
        event = _ok(client.post("/api/events", json={"teamId": str(team), "title": "Ball"}), 201)
        _ok(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "ball"}))
        _ok(
            client.put(
                f"/api/pretix/links/{event['id']}/income-budget", json={"budgetId": str(income)}
            )
        )
        assert _ok(client.post("/api/sales-sync", params={"page": "events"}))["booked"] == 2
        _ok(client.put(f"/api/pretix/links/{event['id']}", json={"slug": "ball", "subeventId": 11}))
        _ok(
            client.put(
                f"/api/pretix/links/{event['id']}/income-budget", json={"budgetId": str(income)}
            )
        )
        await _unthrottle(maker)
        assert _ok(client.post("/api/sales-sync", params={"page": "events"})) == {
            "booked": 0,
            "failures": [],
        }
    assert sorted(e.amount for e in await _expenses(maker)) == [Decimal("4.00"), Decimal("10.00")]
