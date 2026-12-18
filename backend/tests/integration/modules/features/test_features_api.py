"""Integration: the feature switches end to end (real Postgres).

(spec 000756): the switches and their default.
(spec 000757): a feature that is off is closed on the server.
(spec 000758): the search and the public config follow the switches.
(spec 000759): a switch keeps the data.
(spec 000760): `Rechnungen` needs `Budget`.
(spec 000761): a feature in use cannot go off.
(spec 000762): the page needs ``org.admin.feature.manage``, and a save is a
version with an audit entry that a revert sets back.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.application_types.models import ApplicationType
from app.modules.audit.models import AuditEntry
from app.modules.auth.principal import Principal
from app.modules.site_config.features import Feature
from app.modules.site_config.models import SiteConfigVersion
from tests._support.guest_apps import seed_guest_flow
from tests._support.teams_db import add_meeting_team
from tests.integration.app_support import ADMIN, Api, add_principal

pytestmark = pytest.mark.integration

ALL_ON = {feature.value: True for feature in Feature}
#: The switches of a new installation: each feature is on, `Personal` is off (spec 000756).
DEFAULT = {**ALL_ON, Feature.STAFF.value: False}
SITE_ONLY = Principal(
    sub="site-sub", email="site@example.org", permissions={"org.admin.site.manage"}
)
REVERT_ONLY = Principal(
    sub="rev-sub",
    email="rev@example.org",
    permissions={"org.audit.revert", "org.admin.site.manage"},
)

#: One read route and one write route of each feature.
ROUTES: dict[Feature, tuple[tuple[str, str], ...]] = {
    Feature.ACTIVITY: (("GET", "/api/activity"), ("POST", "/api/activity/seen")),
    Feature.TODOS: (("GET", "/api/todos/boards"), ("POST", "/api/todos/cards")),
    Feature.CALENDAR: (
        ("GET", "/api/calendar/entries"),
        ("POST", "/api/calendar/appointments"),
        ("GET", "/api/admin/calendars"),
    ),
    Feature.MEETINGS: (
        ("GET", "/api/meetings"),
        ("POST", "/api/meetings"),
        ("GET", "/api/delegations"),
    ),
    Feature.VOTING: (
        ("GET", "/api/votes"),
        ("POST", f"/api/votes/{uuid.uuid4()}/ballot"),
        ("POST", f"/api/applications/{uuid.uuid4()}/votes"),
        ("GET", f"/api/teams/{uuid.uuid4()}/decisions"),
    ),
    Feature.BUDGET: (
        ("GET", "/api/budgets"),
        ("POST", "/api/budgets"),
        ("GET", "/api/expenses"),
    ),
    Feature.INVOICES: (("GET", "/api/invoices"), ("POST", "/api/invoices/parse")),
    #: (spec 003013). The Bestellungen of an invoice close with `Rechnungen` too.
    Feature.ORDERS: (
        ("GET", "/api/orders"),
        ("GET", "/api/orders/applications"),
        ("GET", f"/api/applications/{uuid.uuid4()}/orders"),
    ),
    #: (spec 003022).
    Feature.EVENTS: (
        ("GET", "/api/events"),
        ("POST", "/api/events"),
        ("GET", "/api/events/refs"),
    ),
    Feature.GRAPH: (("GET", "/api/graph"),),
    Feature.PUSH: (("GET", "/api/push/key"), ("GET", "/api/push/devices")),
    #: (spec 002762). The copy route is a route of `Sitzungen` too.
    Feature.PAPERLESS: (
        ("GET", "/api/paperless/insert"),
        ("GET", "/api/admin/paperless"),
        ("POST", f"/api/meetings/{uuid.uuid4()}/documents/paperless"),
    ),
    #: (spec 003081) and (spec 003093).
    Feature.PRETIX: (("GET", "/api/pretix/events"), ("GET", "/api/admin/pretix")),
    Feature.MOLLIE: (("GET", "/api/admin/mollie"), ("GET", "/api/admin/mollie/failed-bookings")),
    #: (spec 003253).
    Feature.NEXTCLOUD: (("GET", "/api/nextcloud/accounts"),),
    #: (spec 003300).
    Feature.DOCUMENTS: (
        ("GET", "/api/documents"),
        ("GET", "/api/admin/documents/forms"),
    ),
    Feature.STAFF: (
        ("GET", "/api/staff/me"),
        ("GET", "/api/admin/staff/settings"),
    ),
    #: Each public page also needs the feature of its records, so these routes close with
    #: `Sitzungen` and with `Kalender` too (spec 000756).
    Feature.PUBLIC: (
        ("GET", "/api/public/protocols"),
        ("GET", "/api/public/decisions"),
        ("GET", "/api/public/calendar/entries"),
    ),
}

#: The routes of other features that close with a feature: the routes of the features
#: that need it and the public routes of its records.
CLOSED_WITH: dict[Feature, int] = {
    Feature.BUDGET: len(ROUTES[Feature.INVOICES]) + len(ROUTES[Feature.ORDERS]),
    Feature.MEETINGS: 3,
    Feature.CALENDAR: 1,
    Feature.EVENTS: len(ROUTES[Feature.PRETIX]) + len(ROUTES[Feature.MOLLIE]),
}


def _save(client: TestClient, **switches: bool) -> None:
    resp = client.put("/api/admin/features", json={**ALL_ON, **switches})
    assert resp.status_code == 200, resp.text


def _disabled(client: TestClient, method: str, path: str) -> bool:
    resp = client.request(method, path)
    return resp.status_code == 404 and resp.json()["code"] == "feature_disabled"


async def _admin(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    await add_principal(maker, sub=ADMIN.sub, email=ADMIN.email, role="admin")
    api.login(ADMIN)


async def test_each_feature_but_staff_is_on_without_a_configuration(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        assert client.get("/api/admin/features").json() == DEFAULT
        assert client.get("/api/site-config").json()["features"] == DEFAULT
        assert "features" not in client.get("/api/site-config").json()["branding"]


async def test_an_unknown_feature_key_is_refused(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        resp = client.put("/api/admin/features", json={**ALL_ON, "wiki": False})
    assert resp.status_code == 422


async def test_the_switches_need_their_own_permission(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await add_principal(maker, sub=SITE_ONLY.sub, email=SITE_ONLY.email)
    with TestClient(api.app) as client:
        assert client.get("/api/admin/features").status_code == 401
        api.login(SITE_ONLY)
        assert client.get("/api/admin/features").status_code == 403
        assert client.put("/api/admin/features", json=ALL_ON).status_code == 403


@pytest.mark.parametrize("feature", list(Feature))
async def test_a_feature_that_is_off_answers_feature_disabled_to_the_admin(
    api: Api, maker: async_sessionmaker[AsyncSession], feature: Feature
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        _save(client)
        assert not any(_disabled(client, method, path) for method, path in ROUTES[feature])
        _save(client, **{feature.value: False})
        assert all(_disabled(client, method, path) for method, path in ROUTES[feature])
        others = [route for other in Feature if other != feature for route in ROUTES[other]]
        still_open = [route for route in others if not _disabled(client, *route)]
        closed_with_it = CLOSED_WITH.get(feature, 0)
        assert len(still_open) == len(others) - closed_with_it
        api.login(None)
        assert all(_disabled(client, method, path) for method, path in ROUTES[feature])


async def test_a_vote_in_a_meeting_needs_both_features(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    path = f"/api/meetings/{uuid.uuid4()}/votes"
    with TestClient(api.app) as client:
        _save(client, meetings=False)
        assert _disabled(client, "POST", path)
        _save(client, voting=False)
        assert _disabled(client, "POST", path)
        assert not _disabled(client, "GET", "/api/meetings")


async def test_invoices_go_off_with_budget_and_return_to_their_state(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        _save(client, budget=False)
        assert _disabled(client, "GET", "/api/invoices")
        assert client.get("/api/admin/features").json()["invoices"] is True
        public = client.get("/api/site-config").json()["features"]
        assert (public["budget"], public["invoices"]) == (False, False)
        _save(client)
        assert not _disabled(client, "GET", "/api/invoices")
        _save(client, invoices=False)
        assert _disabled(client, "GET", "/api/invoices")
        assert not _disabled(client, "GET", "/api/budgets")


async def test_orders_go_off_with_budget_and_with_their_own_switch(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003013)."""
    await _admin(api, maker)
    by_invoice = f"/api/invoices/{uuid.uuid4()}/orders"
    with TestClient(api.app) as client:
        _save(client, budget=False)
        assert _disabled(client, "GET", "/api/orders")
        assert client.get("/api/admin/features").json()["orders"] is True
        _save(client, orders=False)
        assert _disabled(client, "GET", "/api/orders")
        assert _disabled(client, "GET", by_invoice)
        assert not _disabled(client, "GET", "/api/invoices")
        _save(client, invoices=False)
        assert _disabled(client, "GET", by_invoice)
        _save(client)
        assert not _disabled(client, "GET", "/api/orders")


async def test_a_switch_keeps_the_records_and_the_search_follows_it(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        boards = client.get("/api/todos/boards").json()
        personal = next(b["id"] for b in boards if b["kind"] == "personal")
        created = client.post(
            "/api/todos/cards", json={"boardId": personal, "title": "Schalterprobe"}
        )
        assert created.status_code == 201, created.text

        def hits() -> list[str]:
            found = client.get("/api/search", params={"q": "Schalterprobe"}).json()
            assert found["failed"] == []
            return [hit["kind"] for hit in found["hits"]]

        def link_targets() -> list[str]:
            found = client.get("/api/links/targets", params={"q": "Schalterprobe"})
            assert found.status_code == 200, found.text
            return [target["kind"] for target in found.json()]

        assert hits() == ["todo"]
        assert link_targets() == ["todo"]
        _save(client, todos=False)
        assert hits() == []
        _save(client)
        assert hits() == ["todo"]
        card = client.get(f"/api/todos/cards/{created.json()['id']}").json()
    assert card["title"] == "Schalterprobe"


async def test_a_save_writes_a_version_and_an_audit_entry_that_a_revert_sets_back(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    await add_principal(maker, sub=REVERT_ONLY.sub, email=REVERT_ONLY.email)
    with TestClient(api.app) as client:
        _save(client)
        _save(client, todos=False)
        async with maker() as session:
            versions = (
                await session.scalars(select(SiteConfigVersion).order_by(SiteConfigVersion.version))
            ).all()
            entry = (
                await session.scalars(select(AuditEntry).order_by(AuditEntry.id.desc()))
            ).first()
        assert [(v.version, v.active, v.branding["features"]["todos"]) for v in versions] == [
            (1, False, True),
            (2, True, False),
        ]
        assert entry is not None
        assert entry.data["section"] == "features"
        assert entry.data["siteConfigVersion"] == 2

        api.login(REVERT_ONLY)
        refused = client.post(f"/api/admin/audit/{entry.id}/revert")
        assert refused.status_code == 403
        assert "org.admin.feature.manage" in refused.json()["detail"]

        api.login(ADMIN)
        assert client.post(f"/api/admin/audit/{entry.id}/revert").status_code == 200
        assert client.get("/api/admin/features").json() == ALL_ON
        assert not _disabled(client, "GET", "/api/todos/boards")


async def test_a_branding_save_and_its_revert_keep_the_switches(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        _save(client, calendar=False)
        stale = {"appName": "Neu", "features": ALL_ON}
        assert client.put("/api/admin/site-config", json=stale).status_code == 200
        assert client.get("/api/admin/features").json()["calendar"] is False
        _save(client)
        assert client.put("/api/admin/site-config", json={"appName": "X"}).status_code == 200
        async with maker() as session:
            entry = (
                await session.scalars(select(AuditEntry).order_by(AuditEntry.id.desc()))
            ).first()
        assert entry is not None
        assert client.post(f"/api/admin/audit/{entry.id}/revert").status_code == 200
        assert client.get("/api/admin/features").json() == ALL_ON
        assert client.get("/api/admin/site-config").json()["branding"]["appName"] == "Neu"


def _vote_graph(team_id: uuid.UUID, *, to_meeting: bool) -> dict[str, object]:
    actions = [{"type": "addToNextSession"}] if to_meeting else []
    return {
        "graph": {
            "states": [
                {"key": "eingang", "label": {"de": "Eingang"}, "isInitial": True},
                {
                    "key": "abstimmung",
                    "label": {"de": "Abstimmung"},
                    "kind": "vote",
                    "config": {"teamId": str(team_id)},
                },
                {"key": "ja", "label": {"de": "Angenommen"}, "isApproved": True},
                {"key": "nein", "label": {"de": "Abgelehnt"}, "isDenied": True},
            ],
            "transitions": [
                {"from": "eingang", "to": "abstimmung", "actions": actions},
                {"from": "abstimmung", "to": "ja", "branch": "pass"},
                {"from": "abstimmung", "to": "nein", "branch": "fail"},
            ],
        }
    }


async def _team(maker: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with maker() as session:
        row = await add_meeting_team(session, name="Parlament")
        await session.commit()
        return row.id


async def test_a_feature_in_use_by_the_flow_cannot_go_off(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    team_id = await _team(maker)
    with TestClient(api.app) as client:
        saved = client.post(
            "/api/admin/flow-versions/global", json=_vote_graph(team_id, to_meeting=True)
        )
        assert saved.status_code == 201, saved.text
        refused = client.put(
            "/api/admin/features", json={**ALL_ON, "voting": False, "meetings": False}
        )
        assert refused.status_code == 409
        body = refused.json()
        assert body["code"] == "feature_in_use"
        assert body["errors"] == [
            {"field": "voting", "msg": "state:Abstimmung"},
            {"field": "meetings", "msg": "transition:Eingang → Abstimmung"},
        ]
        assert client.get("/api/admin/features").json() == DEFAULT
        _save(client, todos=False, budget=False)


async def test_a_flow_cannot_start_to_use_a_feature_that_is_off(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    team_id = await _team(maker)
    with TestClient(api.app) as client:
        _save(client, voting=False)
        refused = client.post(
            "/api/admin/flow-versions/global", json=_vote_graph(team_id, to_meeting=False)
        )
        assert refused.status_code == 422
        assert refused.json()["errors"] == [{"field": "voting", "msg": "state:Abstimmung"}]
        _save(client)
        assert (
            client.post(
                "/api/admin/flow-versions/global",
                json=_vote_graph(team_id, to_meeting=False),
            ).status_code
            == 201
        )


async def test_a_revert_cannot_switch_off_a_feature_in_use(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    team_id = await _team(maker)
    with TestClient(api.app) as client:
        _save(client, voting=False)
        _save(client)
        async with maker() as session:
            entry = (
                await session.scalars(select(AuditEntry).order_by(AuditEntry.id.desc()))
            ).first()
        assert entry is not None
        graph = _vote_graph(team_id, to_meeting=False)
        assert client.post("/api/admin/flow-versions/global", json=graph).status_code == 201
        refused = client.post(f"/api/admin/audit/{entry.id}/revert")
        assert (refused.status_code, refused.json()["code"]) == (409, "feature_in_use")


async def test_budget_is_in_use_while_an_antragsart_has_a_budget(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    seed = await seed_guest_flow(maker)
    new_type = {"key": f"fin-{uuid.uuid4().hex[:6]}", "nameI18n": {"de": "Finanzantrag"}}
    with TestClient(api.app) as client:
        _save(client, budget=False)
        with_budget = client.post(
            "/api/admin/application-types", json={**new_type, "hasBudget": True}
        )
        assert with_budget.status_code == 422
        assert with_budget.json()["errors"] == [{"field": "hasBudget", "msg": "feature_disabled"}]
        patched = client.patch(
            f"/api/admin/application-types/{seed.type_id}", json={"hasBudget": True}
        )
        assert patched.status_code == 422
        created = client.post("/api/admin/application-types", json=new_type)
        assert created.status_code == 201, created.text

        _save(client)
        type_id = created.json()["id"]
        assert (
            client.patch(
                f"/api/admin/application-types/{type_id}", json={"hasBudget": True}
            ).status_code
            == 200
        )
        refused = client.put("/api/admin/features", json={**ALL_ON, "budget": False})
        assert refused.status_code == 409
        assert refused.json()["errors"] == [{"field": "budget", "msg": "type:Finanzantrag"}]
        # A type that keeps its budget saves other fields while the feature is on.
        assert (
            client.patch(
                f"/api/admin/application-types/{type_id}", json={"hasBudget": True}
            ).status_code
            == 200
        )
    async with maker() as session:
        await session.execute(
            text(
                "UPDATE document_type SET deleted_at = now() WHERE application_type_id IS NOT NULL"
            )
        )
        await session.execute(text("DELETE FROM application_type"))
        assert (await session.scalars(select(ApplicationType))).first() is None
        await session.commit()


async def test_the_navigation_status_answers_without_the_activity_dot(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    await _admin(api, maker)
    with TestClient(api.app) as client:
        _save(client, activity=False)
        resp = client.get("/api/navigation/status")
    assert resp.status_code == 200, resp.text
    assert resp.json()["activity"] is False
