"""Router tests for admin and config: endpoint wiring and RBAC with a faked service.

These tests prove four things.

1. Each area keeps its own permission gate: admin.config, org.admin.role.manage,
   org.admin.webhook.manage.
2. The DTOs serialize to camelCase.
3. The site-config read returns ``{version, branding}`` for the frontend, a save bumps
   the version, and the public read needs no auth.
4. Every mutation with a body declares ``400`` as problem+json (be-contract).
"""

from __future__ import annotations

from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import Principal, get_current_principal
from app.main import create_app
from app.modules.admin.router import get_config_service, get_site_config_service
from app.modules.admin.schemas import (
    ApplicationTypeOut,
    FlowVersionOut,
    PrincipalOut,
    PublicSiteConfigOut,
    RoleAssignmentOut,
    RoleOut,
    SiteConfigOut,
    WebhookOut,
)
from app.modules.site_config.branding import Branding, PublicBranding
from app.shared.errors import ConflictError, NotFoundError

_ALL_PERMS = {
    "org.admin.site.manage",
    "org.admin.team.manage",
    "org.admin.type.manage",
    "org.admin.type.delete",
    "org.admin.role.manage",
    "org.admin.user.manage",
    "org.admin.office.assign",
    "org.admin.deadline.manage",
    "org.admin.webhook.manage",
}


class _FakeConfig:
    async def list_application_types(self):
        return [
            ApplicationTypeOut(
                id=uuid4(),
                team_id=None,
                key="grant",
                name_i18n={"de": "Antrag"},
                has_budget=False,
                comparison_offers=None,
                active_form_version_id=None,
            )
        ]

    async def create_application_type(self, payload, actor):
        return ApplicationTypeOut(
            id=uuid4(),
            team_id=payload.team_id,
            key=payload.key,
            name_i18n=payload.name_i18n,
            has_budget=payload.has_budget,
            comparison_offers=None,
            active_form_version_id=None,
        )

    async def update_application_type(self, type_id, payload, actor):
        return ApplicationTypeOut(
            id=type_id,
            team_id=None,
            key="grant",
            name_i18n={"de": "x"},
            has_budget=True,
            comparison_offers=None,
            active_form_version_id=None,
        )

    async def delete_application_type(self, type_id, actor):
        return None

    async def list_roles(self):
        return [
            RoleOut(
                id=uuid4(),
                key="admin",
                label={"de": "Admin"},
                permissions=["org.admin.team.manage"],
            )
        ]

    async def get_active_global_flow(self):
        """Return an empty flow, which is enough for the gate tests."""
        return None

    async def create_global_flow_version(self, payload, actor):
        return FlowVersionOut(id=uuid4(), version=2, active=True)

    async def create_role(self, payload, actor):
        return RoleOut(
            id=uuid4(),
            key=payload.key,
            label=payload.label,
            permissions=payload.permissions,
        )

    async def update_role(self, role_id, payload, actor):
        return RoleOut(
            id=role_id,
            key="admin",
            label={"de": "A"},
            permissions=payload.permissions or [],
        )

    async def list_role_assignments(self):
        return []

    async def search_principals(self, query, limit=50, **_filters):
        return [
            PrincipalOut(
                id=uuid4(),
                sub="kc|max",
                email="max@x.de",
                display_name="Max",
                last_login="2026-06-07T09:00:00+00:00",
                oidc_groups=["stupa"],
                assignments=[
                    RoleAssignmentOut(
                        id=uuid4(),
                        principal_id=uuid4(),
                        role_id=uuid4(),
                        granted_by="admin",
                    )
                ]
                if query != "none"
                else [],
            )
        ]

    def list_permissions(self):
        return ["org.admin.flow.manage", "org.admin.role.manage"]

    async def list_webhooks(self):
        return [
            WebhookOut(
                id=uuid4(),
                name="n8n",
                url="https://h/x",
                active=True,
            )
        ]

    async def create_webhook(self, payload, actor):
        if payload.name == "dup":
            raise ConflictError("exists")
        return WebhookOut(
            id=uuid4(),
            name=payload.name,
            url=payload.url,
            active=payload.active,
        )

    async def update_webhook(self, webhook_id, payload, actor):
        if str(webhook_id).startswith("00000000"):
            raise NotFoundError("nope")
        return WebhookOut(
            id=webhook_id,
            name="n8n",
            url="https://h/x",
            active=False,
        )

    async def delete_webhook(self, webhook_id, actor):
        if str(webhook_id).startswith("00000000"):
            raise NotFoundError("nope")
        self.deleted_webhook = webhook_id


class _FakeSite:
    def __init__(self) -> None:
        self._branding = Branding()
        self._version = 1

    async def get(self):
        return SiteConfigOut(version=self._version, branding=self._branding)

    async def save(self, branding, actor):
        self._branding = branding
        self._version += 1
        return await self.get()

    async def help_page(self):
        from app.modules.admin.schemas import HelpPageSettings

        return getattr(self, "_help", HelpPageSettings())

    async def put_help_page(self, payload, actor):
        from app.modules.site_config.branding import report_url_valid
        from app.shared.errors import ValidationProblem

        if not report_url_valid(payload.report_url):
            raise ValidationProblem("bad address", code="help_report_url_invalid")
        self._help = payload
        return payload

    async def public(self):
        return PublicSiteConfigOut(
            version=self._version,
            branding=PublicBranding.model_validate(self._branding.model_dump(by_alias=True)),
        )


@pytest.fixture
def app() -> FastAPI:
    """Build the app with one fake instance per app, so the state survives between calls."""
    application = create_app()
    config, site = _FakeConfig(), _FakeSite()
    application.dependency_overrides[get_config_service] = lambda: config
    application.dependency_overrides[get_site_config_service] = lambda: site
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _as(app: FastAPI, perms: set[str]) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="admin", permissions=perms
    )


def _as_admin(app: FastAPI) -> None:
    _as(app, set(_ALL_PERMS))


def test_requires_auth_401(client: TestClient) -> None:
    assert client.get("/api/admin/webhooks").status_code == 401


def test_forbidden_without_permission(app: FastAPI, client: TestClient) -> None:
    _as(app, set())
    r = client.get("/api/admin/webhooks")
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


def test_webhooks_need_webhook_manage(app: FastAPI, client: TestClient) -> None:
    _as(
        app,
        {
            "org.admin.site.manage",
            "org.admin.team.manage",
            "org.admin.type.manage",
            "org.admin.role.manage",
        },
    )
    assert client.get("/api/admin/webhooks").status_code == 403


def test_config_schemas_includes_branding(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get("/api/admin/config-schemas")
    assert r.status_code == 200
    body = r.json()
    assert "Branding" in body and "FlowGraph" in body


def test_application_types_crud(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    assert client.get("/api/admin/application-types").json()[0]["key"] == "grant"
    r = client.post(
        "/api/admin/application-types",
        json={"key": "grant", "nameI18n": {"de": "Antrag"}},
    )
    assert r.status_code == 201 and r.json()["hasBudget"] is False
    patched = client.patch(f"/api/admin/application-types/{uuid4()}", json={"hasBudget": True})
    assert patched.status_code == 200


def test_application_type_delete_requires_own_permission(app: FastAPI, client: TestClient) -> None:
    """The delete needs the separate permission org.admin.type.delete, not org.admin.type.manage.

    org.admin.type.manage alone covers create and update, but not the delete. With the separate
    delete permission the call returns 204.
    """
    type_id = uuid4()
    _as(app, {"org.admin.type.manage"})
    assert client.delete(f"/api/admin/application-types/{type_id}").status_code == 403
    _as(app, {"org.admin.type.delete"})
    assert client.delete(f"/api/admin/application-types/{type_id}").status_code == 204


def test_list_principals_camelcase(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get("/api/admin/principals?q=max")
    assert r.status_code == 200
    body = r.json()[0]
    assert body["sub"] == "kc|max"
    assert body["displayName"] == "Max"
    assert body["lastLogin"] == "2026-06-07T09:00:00+00:00"
    assert len(body["assignments"]) == 1


def test_list_principals_needs_admin_roles(app: FastAPI, client: TestClient) -> None:
    """Refuse the principal list to an area admin without teams or roles."""
    _as(app, {"org.admin.type.manage"})
    assert client.get("/api/admin/principals").status_code == 403


def test_flow_editor_can_read_its_sources_without_admin_types(
    app: FastAPI, client: TestClient
) -> None:
    """The flow editor runs under org.admin.flow.manage.

    The editor reads the global flow and the webhooks as option sources. These reads
    must work without org.admin.type.manage and org.admin.webhook.manage. Otherwise the editor
    starts empty. The roles come from ``GET /api/roles``, which every account reads.
    """
    _as(app, {"org.admin.flow.manage"})
    assert client.get("/api/admin/flow-versions/global").status_code == 200
    assert client.get("/api/admin/webhooks").status_code == 200


_FLOW_GRAPH = {"graph": {"states": [], "transitions": [], "layout": None}}


def test_flow_save_accepts_flow_configure(app: FastAPI, client: TestClient) -> None:
    """Let `org.admin.flow.manage` open the editor and save it.

    The route gate and the save gate must agree. Otherwise the editor opens on
    `org.admin.flow.manage` and the save answers 403 without `org.admin.type.manage`.
    """
    _as(app, {"org.admin.flow.manage"})
    r = client.post("/api/admin/flow-versions/global", json=_FLOW_GRAPH)
    assert r.status_code == 201


def test_flow_save_still_accepts_admin_types(app: FastAPI, client: TestClient) -> None:
    """Keep the save for an `org.admin.type.manage` holder, because the gate is any-of."""
    _as(app, {"org.admin.type.manage"})
    r = client.post("/api/admin/flow-versions/global", json=_FLOW_GRAPH)
    assert r.status_code == 201


def test_flow_save_forbidden_without_either(app: FastAPI, client: TestClient) -> None:
    """Answer 403 as problem+json without either key; a read-only key is not enough."""
    _as(app, {"org.finance.budget.configure"})
    r = client.post("/api/admin/flow-versions/global", json=_FLOW_GRAPH)
    assert r.status_code == 403
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "forbidden"


def test_global_flow_readable_by_budget_structure(app: FastAPI, client: TestClient) -> None:
    """The budget tree (org.finance.budget.configure) reads the global flow.

    The tree needs the flow for the status dropdowns (accepted and denied).
    """
    _as(app, {"org.finance.budget.configure"})
    assert client.get("/api/admin/flow-versions/global").status_code == 200


def test_application_types_readable_by_form_configure(app: FastAPI, client: TestClient) -> None:
    """The form editor (org.admin.form.manage) reads the application-type list."""
    _as(app, {"org.admin.form.manage"})
    assert client.get("/api/admin/application-types").status_code == 200


def test_editor_source_reads_still_gated_for_unrelated_area(
    app: FastAPI, client: TestClient
) -> None:
    """org.admin.notification.manage covers none of these areas, so each read stays 403."""
    _as(app, {"org.admin.notification.manage"})
    assert client.get("/api/admin/flow-versions/global").status_code == 403
    assert client.get("/api/admin/webhooks").status_code == 403
    assert client.get("/api/admin/application-types").status_code == 403


def test_list_permissions_catalogue(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get("/api/admin/permissions")
    assert r.status_code == 200
    assert "org.admin.flow.manage" in r.json()


def test_permissions_need_admin_roles(app: FastAPI, client: TestClient) -> None:
    _as(app, {"org.admin.type.manage"})
    assert client.get("/api/admin/permissions").status_code == 403


def test_role_assignment_delete_is_gone(app: FastAPI, client: TestClient) -> None:
    """Nobody can revoke a role by hand. The roles come from the OIDC groups."""
    _as_admin(app)
    assert client.delete(f"/api/admin/role-assignments/{uuid4()}").status_code == 404


def test_webhooks_crud_and_validation(app: FastAPI, client: TestClient) -> None:
    """Create, read, update and validate webhooks.

    A non-http URL fails the schema with 422. The frontend posts the full object with an
    empty id, and the server ignores that id.
    """
    _as_admin(app)
    assert client.get("/api/admin/webhooks").json()[0]["name"] == "n8n"
    ok = client.post(
        "/api/admin/webhooks",
        json={"name": "h", "url": "https://h/x"},
    )
    assert ok.status_code == 201
    bad = client.post(
        "/api/admin/webhooks",
        json={"name": "h", "url": "ftp://h/x"},
    )
    assert bad.status_code == 422
    withid = client.post(
        "/api/admin/webhooks",
        json={
            "id": "",
            "name": "h",
            "url": "https://h/y",
            "active": True,
        },
    )
    assert withid.status_code == 201
    patched = client.patch(f"/api/admin/webhooks/{uuid4()}", json={"active": False})
    assert patched.status_code == 200


def test_webhook_delete_204_404_and_gate(app: FastAPI, client: TestClient) -> None:
    """DELETE /admin/webhooks/{id}: 204 happy path, 404 unknown, 403 without the gate.

    A wrong area permission gives 403.
    """
    assert client.delete(f"/api/admin/webhooks/{uuid4()}").status_code == 401
    _as_admin(app)
    assert client.delete(f"/api/admin/webhooks/{uuid4()}").status_code == 204
    missing = "00000000-0000-0000-0000-000000000000"
    assert client.delete(f"/api/admin/webhooks/{missing}").status_code == 404
    _as(app, {"org.admin.team.manage"})
    assert client.delete(f"/api/admin/webhooks/{uuid4()}").status_code == 403


def test_team_group_mapping_routes_are_gone(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    gid = uuid4()
    assert client.get(f"/api/admin/teams/{gid}/group-mappings").status_code == 404
    assert client.delete(f"/api/admin/team-group-mappings/{gid}").status_code == 404


def test_site_config_save_cycle(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get("/api/admin/site-config")
    assert r.status_code == 200
    empty = Branding().model_dump(by_alias=True)
    assert r.json() == {"version": 1, "branding": empty}
    put = client.put(
        "/api/admin/site-config",
        json={"copyright": {"de": "© 2026"}, "accentColor": "#0075bf"},
    )
    assert put.status_code == 200
    body = put.json()
    assert body["version"] == 2
    assert body["branding"]["copyright"] == {"de": "© 2026"}
    assert body["branding"]["accentColor"] == "#0075bf"


def test_site_config_rejects_a_bad_accent_422(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.put("/api/admin/site-config", json={"accentColor": "green"})
    assert r.status_code == 422


def test_site_config_rejects_inline_svg_422(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    branding = {
        "logos": {
            "favicon": {
                "url": "data:image/svg+xml;base64,PHN2Zz4=",
                "filename": "f.svg",
                "mime": "image/png",
                "size": 10,
            }
        }
    }
    r = client.put("/api/admin/site-config", json=branding)
    assert r.status_code == 422


def test_public_site_config_no_auth_and_cache_header(client: TestClient) -> None:
    r = client.get("/api/site-config")
    assert r.status_code == 200
    assert r.headers["cache-control"] == "public, max-age=300"
    assert "branding" in r.json()


def test_mutating_endpoints_declare_400(app: FastAPI) -> None:
    spec = app.openapi()
    cases = [
        ("/api/teams/{team_id}/meeting-settings", "patch"),
        ("/api/teams/{team_id}/mail-recipients", "put"),
        ("/api/admin/application-types", "post"),
        ("/api/admin/application-types/{type_id}", "patch"),
        ("/api/admin/webhooks", "post"),
        ("/api/admin/webhooks/{webhook_id}", "patch"),
        ("/api/admin/site-config", "put"),
    ]
    for path, method in cases:
        responses = spec["paths"][path][method]["responses"]
        assert "400" in responses, f"{method.upper()} {path} missing 400"
        assert list(responses["400"]["content"]) == ["application/problem+json"]


def test_privacy_admin_reads_principals_for_the_erasure_picker(
    app: FastAPI, client: TestClient
) -> None:
    """The account erasure on the privacy page picks a person by name or e-mail.

    `org.privacy.erase` alone must read the principal search, and nothing else of the
    user administration.
    """
    _as(app, {"org.privacy.erase"})
    assert client.get("/api/admin/principals?q=max").status_code == 200
    patched = client.patch(f"/api/admin/principals/{uuid4()}", json={"active": False})
    assert patched.status_code == 403


def test_role_admin_reads_principals_for_the_holders_picker(
    app: FastAPI, client: TestClient
) -> None:
    """The dialog "Inhaber" picks an account by name or e-mail (spec 003549).

    `org.admin.role.manage` alone must read the principal search, and nothing else of the
    user administration.
    """
    _as(app, {"org.admin.role.manage"})
    assert client.get("/api/admin/principals?q=max").status_code == 200
    patched = client.patch(f"/api/admin/principals/{uuid4()}", json={"active": False})
    assert patched.status_code == 403


def test_help_page_read_and_save_need_admin_site(app: FastAPI, client: TestClient) -> None:
    assert client.get("/api/admin/help").status_code == 401
    _as(app, {"org.admin.team.manage"})
    assert client.get("/api/admin/help").status_code == 403
    assert client.put("/api/admin/help", json={}).status_code == 403
    _as(app, {"org.admin.site.manage"})
    assert client.get("/api/admin/help").json()["reportUrl"] == ""
    body = {"wikiUrl": "https://w.example.org", "reportUrl": "mailto:it@example.org"}
    saved = client.put("/api/admin/help", json=body)
    assert saved.status_code == 200
    assert saved.json() == body
    assert client.get("/api/admin/help").json() == body
    for bad in ({"wikiUrl": "mailto:x"}, {"reportUrl": "javascript:x"}, {"other": 1}):
        resp = client.put("/api/admin/help", json={**body, **bad})
        assert resp.status_code == 422
        assert resp.headers["content-type"] == "application/problem+json"
    bad = client.put("/api/admin/help", json={**body, "reportUrl": "ftp://x"})
    assert bad.json()["code"] == "help_report_url_invalid"
