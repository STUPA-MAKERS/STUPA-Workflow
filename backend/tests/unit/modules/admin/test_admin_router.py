"""Router tests for admin and config: endpoint wiring and RBAC with a faked service.

These tests prove four things.

1. Each area keeps its own permission gate: admin.config, admin.roles, webhook.manage.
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
from app.modules.admin.router import (
    get_config_service,
    get_gremium_role_service,
    get_oidc_mapping_service,
    get_site_config_service,
)
from app.modules.admin.schemas import (
    ApplicationTypeOut,
    FlowVersionOut,
    GremiumAdminOut,
    GremiumMailRecipients,
    GremiumMembershipMappingOut,
    GremiumOut,
    GremiumPublicPreview,
    GremiumRoleMappingOut,
    GroupMappingOut,
    PrincipalOut,
    PublicSiteConfigOut,
    RoleAssignmentOut,
    RoleOut,
    SiteConfigOut,
    WebhookOut,
)
from app.modules.gremien.role_schemas import GremiumMembershipOut, GremiumRoleOut
from app.modules.site_config.branding import Branding, PublicBranding
from app.shared.errors import ConflictError, NotFoundError

_ALL_PERMS = {
    "admin.site",
    "admin.gremien",
    "admin.types",
    "admin.types_delete",
    "admin.roles",
    "admin.users",
    "admin.group_mappings",
    "gremien.gremium_roles",
    "admin.delegations",
    "admin.deadlines",
    "webhook.manage",
}


class _FakeConfig:
    async def list_gremien_admin(self):
        return [
            GremiumAdminOut(
                id=uuid4(),
                name="StuPa",
                slug="stupa",
                cd_variant_id=None,
                default_lang="de",
                allow_vote_delegation=False,
                member_count=23,
                role_count=4,
            )
        ]

    async def list_gremien(self):
        return [
            GremiumOut(
                id=uuid4(),
                name="StuPa",
                slug="stupa",
                cd_variant_id=None,
                default_lang="de",
                allow_vote_delegation=False,
            )
        ]

    async def create_gremium(self, payload, actor):
        return GremiumOut(
            id=uuid4(),
            name=payload.name,
            slug=payload.slug,
            cd_variant_id=payload.cd_variant_id,
            default_lang=payload.default_lang,
            allow_vote_delegation=payload.allow_vote_delegation,
        )

    session = None
    was_public = False

    async def gremium_protocols_public(self, gremium_id):
        return self.was_public

    async def gremium_public_preview(self, gremium_id):
        if str(gremium_id).startswith("00000000"):
            raise NotFoundError("nope")
        return GremiumPublicPreview(final_count=6, missing_count=5)

    async def update_gremium(self, gremium_id, payload, actor):
        if str(gremium_id).startswith("00000000"):
            raise NotFoundError("nope")
        return GremiumOut(
            id=gremium_id,
            name=payload.name or "X",
            slug="stupa",
            cd_variant_id=None,
            default_lang="de",
            allow_vote_delegation=False,
            protocols_public=bool(payload.protocols_public),
        )

    async def get_gremium_mail_recipients(self, gremium_id):
        return GremiumMailRecipients(recipients=["list@x.de"])

    async def set_gremium_mail_recipients(self, gremium_id, payload, actor):
        self.mail_recipients = list(payload.recipients)
        return payload

    async def list_application_types(self):
        return [
            ApplicationTypeOut(
                id=uuid4(),
                gremium_id=None,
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
            gremium_id=payload.gremium_id,
            key=payload.key,
            name_i18n=payload.name_i18n,
            has_budget=payload.has_budget,
            comparison_offers=None,
            active_form_version_id=None,
        )

    async def update_application_type(self, type_id, payload, actor):
        return ApplicationTypeOut(
            id=type_id,
            gremium_id=None,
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
                permissions=["admin.gremien"],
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
        return ["flow.configure", "admin.roles"]

    async def list_group_mappings(self):
        return []

    async def create_group_mapping(self, payload, actor):
        return GroupMappingOut(
            id=uuid4(),
            oidc_group=payload.oidc_group,
            role_id=payload.role_id,
        )

    async def update_group_mapping(self, mapping_id, payload, actor):
        return GroupMappingOut(id=mapping_id, oidc_group="g", role_id=uuid4())

    async def delete_group_mapping(self, mapping_id, actor):
        self.deleted_mapping = mapping_id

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


class _FakeGremiumRoles:
    """Minimal fake for the Gremium roles and memberships (gate tests)."""

    async def list_roles(self, gremium_id):
        return [
            GremiumRoleOut(
                id=uuid4(),
                gremium_id=gremium_id,
                key="member",
                name={"de": "Mitglied"},
                forced=True,
                permissions=[],
            )
        ]

    async def list_memberships(self, gremium_id):
        return [
            GremiumMembershipOut(
                id=uuid4(),
                principal_id=uuid4(),
                gremium_id=gremium_id,
                gremium_role_id=uuid4(),
            )
        ]


class _FakeOidcMappings:
    """Fake for the gremium membership and gremium role mappings."""

    async def list_membership_mappings(self):
        return []

    async def create_membership_mapping(self, payload, actor):
        return GremiumMembershipMappingOut(
            id=uuid4(), gremium_id=payload.gremium_id, oidc_group=payload.oidc_group
        )

    async def update_membership_mapping(self, mapping_id, payload, actor):
        if str(mapping_id).startswith("00000000"):
            raise NotFoundError("nope")
        return GremiumMembershipMappingOut(
            id=mapping_id,
            gremium_id=payload.gremium_id or uuid4(),
            oidc_group=payload.oidc_group or "stupa",
        )

    async def delete_membership_mapping(self, mapping_id, actor):
        if str(mapping_id).startswith("00000000"):
            raise NotFoundError("nope")

    async def list_role_mappings(self):
        return []

    async def create_role_mapping(self, payload, actor):
        return GremiumRoleMappingOut(
            id=uuid4(),
            gremium_id=uuid4(),
            gremium_role_id=payload.gremium_role_id,
            oidc_group=payload.oidc_group,
        )

    async def update_role_mapping(self, mapping_id, payload, actor):
        if str(mapping_id).startswith("00000000"):
            raise NotFoundError("nope")
        return GremiumRoleMappingOut(
            id=mapping_id,
            gremium_id=uuid4(),
            gremium_role_id=payload.gremium_role_id or uuid4(),
            oidc_group=payload.oidc_group or "stupa-board",
        )

    async def delete_role_mapping(self, mapping_id, actor):
        if str(mapping_id).startswith("00000000"):
            raise NotFoundError("nope")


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
    assert client.get("/api/admin/committees").status_code == 401


def test_forbidden_without_permission(app: FastAPI, client: TestClient) -> None:
    _as(app, set())
    r = client.get("/api/admin/committees")
    assert r.status_code == 403
    assert r.json()["code"] == "forbidden"


def test_roles_write_needs_admin_roles_not_just_config(app: FastAPI, client: TestClient) -> None:
    """Refuse a role write to a principal that may only read config areas."""
    _as(app, {"admin.types"})
    assert client.get("/api/admin/roles").status_code == 200
    r = client.post("/api/admin/roles", json={"key": "x", "label": {}, "permissions": []})
    assert r.status_code == 403


def test_webhooks_need_webhook_manage(app: FastAPI, client: TestClient) -> None:
    _as(app, {"admin.site", "admin.gremien", "admin.types", "admin.roles"})
    assert client.get("/api/admin/webhooks").status_code == 403


def test_config_schemas_includes_branding(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get("/api/admin/config-schemas")
    assert r.status_code == 200
    body = r.json()
    assert "Branding" in body and "FlowGraph" in body


def test_list_create_update_gremium(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    assert client.get("/api/admin/committees").json()[0]["cdVariantId"] is None
    r = client.post("/api/admin/committees", json={"name": "AStA", "slug": "asta"})
    assert r.status_code == 201 and r.json()["defaultLang"] == "de"
    patched = client.patch(f"/api/admin/committees/{uuid4()}", json={"name": "Neu"})
    assert patched.status_code == 200


def test_admin_gremien_list_has_counts(app: FastAPI, client: TestClient) -> None:
    """The admin list names the member and role counts; the public list does not."""
    _as_admin(app)
    row = client.get("/api/admin/committees").json()[0]
    assert row["memberCount"] == 23
    assert row["roleCount"] == 4
    public = client.get("/api/committees").json()[0]
    assert "memberCount" not in public and "roleCount" not in public


def test_update_gremium_404(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.patch(
        "/api/admin/committees/00000000-0000-0000-0000-000000000000", json={"name": "x"}
    )
    assert r.status_code == 404


def test_gremium_mail_recipients_roundtrip(app: FastAPI, client: TestClient) -> None:
    """Round-trip the protocol recipients: GET lists them, PUT replaces them validated.

    The server drops case-insensitive duplicates and keeps the order.
    """
    _as_admin(app)
    gid = uuid4()
    r = client.get(f"/api/admin/committees/{gid}/mail-recipients")
    assert r.status_code == 200 and r.json() == {"recipients": ["list@x.de"]}
    r = client.put(
        f"/api/admin/committees/{gid}/mail-recipients",
        json={"recipients": ["a@x.de", " a@X.de ", "b@y.org"]},
    )
    assert r.status_code == 200
    assert r.json() == {"recipients": ["a@x.de", "b@y.org"]}


def test_gremium_mail_recipients_rejects_implausible_address(
    app: FastAPI, client: TestClient
) -> None:
    _as_admin(app)
    r = client.put(
        f"/api/admin/committees/{uuid4()}/mail-recipients",
        json={"recipients": ["not-an-email"]},
    )
    assert r.status_code == 422


def test_gremien_authed_list_without_admin_perm(app: FastAPI, client: TestClient) -> None:
    """Every logged-in principal may read `GET /api/committees`.

    The endpoint feeds a dropdown, so it also works without ``admin.config``.

    The test principal is logged in, but has no permission.
    """
    _as(app, set())
    r = client.get("/api/committees")
    assert r.status_code == 200
    assert r.json()[0]["cdVariantId"] is None


def test_gremien_authed_requires_auth_401(client: TestClient) -> None:
    assert client.get("/api/committees").status_code == 401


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


def test_application_type_delete_requires_own_permission(
    app: FastAPI, client: TestClient
) -> None:
    """The delete needs the separate permission admin.types_delete, not admin.types.

    admin.types alone covers create and update, but not the delete. With the separate
    delete permission the call returns 204.
    """
    type_id = uuid4()
    _as(app, {"admin.types"})
    assert client.delete(f"/api/admin/application-types/{type_id}").status_code == 403
    _as(app, {"admin.types_delete"})
    assert client.delete(f"/api/admin/application-types/{type_id}").status_code == 204


def test_roles_and_assignments_and_mappings(app: FastAPI, client: TestClient) -> None:
    """Read the roles, the assignments and the mappings.

    Role assignments are read-only, because the roles come from the OIDC group mappings.
    """
    _as_admin(app)
    assert client.get("/api/admin/roles").json()[0]["permissions"] == ["admin.gremien"]
    created = client.post(
        "/api/admin/roles",
        json={"key": "r", "label": {"de": "R"}, "permissions": ["audit.read"]},
    )
    assert created.status_code == 201
    patched = client.patch(f"/api/admin/roles/{uuid4()}", json={"permissions": ["audit.read"]})
    assert patched.status_code == 200
    pid, rid = str(uuid4()), str(uuid4())
    assert client.get("/api/admin/role-assignments").status_code == 200
    r = client.post("/api/admin/role-assignments", json={"principalId": pid, "roleId": rid})
    assert r.status_code == 405
    assert client.patch(f"/api/admin/role-assignments/{uuid4()}", json={}).status_code == 404
    gm = client.post("/api/admin/group-mappings", json={"oidcGroup": "fsr", "roleId": rid})
    assert gm.status_code == 201 and gm.json()["oidcGroup"] == "fsr"
    gmu = client.patch(f"/api/admin/group-mappings/{uuid4()}", json={"oidcGroup": "x"})
    assert gmu.status_code == 200
    assert client.get("/api/admin/group-mappings").status_code == 200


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
    """Refuse the principal list to an area admin without gremien or roles."""
    _as(app, {"admin.types"})
    assert client.get("/api/admin/principals").status_code == 403


def test_gremien_admin_can_manage_members_without_admin_roles(
    app: FastAPI, client: TestClient
) -> None:
    """The members subpage runs under admin.gremien.

    A principal without admin.roles must still read the memberships, the Gremium roles for
    the role dropdown and the principals for the name typeahead. Without these reads the
    table stays empty. The test principal deliberately has no admin.roles.
    """
    app.dependency_overrides[get_gremium_role_service] = lambda: _FakeGremiumRoles()
    _as(app, {"admin.gremien"})
    gid = uuid4()
    assert client.get(f"/api/admin/committees/{gid}/memberships").status_code == 200
    assert client.get(f"/api/admin/committees/{gid}/roles").status_code == 200
    assert client.get("/api/admin/principals").status_code == 200


def test_delegations_admin_reads_members_and_principals(app: FastAPI, client: TestClient) -> None:
    """The substitute pool on the delegations page runs under admin.delegations.

    It needs the members of a gremium for the "represents" choice and the principal
    search for the person picker. The gremium roles stay closed to it.
    """
    app.dependency_overrides[get_gremium_role_service] = lambda: _FakeGremiumRoles()
    _as(app, {"admin.delegations"})
    gid = uuid4()
    assert client.get(f"/api/admin/committees/{gid}/memberships").status_code == 200
    assert client.get("/api/admin/principals?q=max").status_code == 200
    assert client.get(f"/api/admin/committees/{gid}/roles").status_code == 403


def test_members_endpoints_forbidden_for_unrelated_area(app: FastAPI, client: TestClient) -> None:
    """admin.types is neither gremien nor roles, so the member reads stay forbidden."""
    app.dependency_overrides[get_gremium_role_service] = lambda: _FakeGremiumRoles()
    _as(app, {"admin.types"})
    gid = uuid4()
    assert client.get(f"/api/admin/committees/{gid}/memberships").status_code == 403
    assert client.get(f"/api/admin/committees/{gid}/roles").status_code == 403


def test_flow_editor_can_read_its_sources_without_admin_types(
    app: FastAPI, client: TestClient
) -> None:
    """The flow editor runs under flow.configure.

    The editor reads the global flow, the roles and the webhooks as option sources. These
    reads must work without admin.types, admin.roles and webhook.manage. Otherwise the
    editor starts empty.
    """
    _as(app, {"flow.configure"})
    assert client.get("/api/admin/flow-versions/global").status_code == 200
    assert client.get("/api/admin/roles").status_code == 200
    assert client.get("/api/admin/webhooks").status_code == 200


_FLOW_GRAPH = {"graph": {"states": [], "transitions": [], "layout": None}}


def test_flow_save_accepts_flow_configure(app: FastAPI, client: TestClient) -> None:
    """Let `flow.configure` open the editor and save it.

    The route gate and the save gate must agree. Otherwise the editor opens on
    `flow.configure` and the save answers 403 without `admin.types`.
    """
    _as(app, {"flow.configure"})
    r = client.post("/api/admin/flow-versions/global", json=_FLOW_GRAPH)
    assert r.status_code == 201


def test_flow_save_still_accepts_admin_types(app: FastAPI, client: TestClient) -> None:
    """Keep the save for an `admin.types` holder, because the gate is any-of."""
    _as(app, {"admin.types"})
    r = client.post("/api/admin/flow-versions/global", json=_FLOW_GRAPH)
    assert r.status_code == 201


def test_flow_save_forbidden_without_either(app: FastAPI, client: TestClient) -> None:
    """Answer 403 as problem+json without either key; a read-only key is not enough."""
    _as(app, {"budget.structure"})
    r = client.post("/api/admin/flow-versions/global", json=_FLOW_GRAPH)
    assert r.status_code == 403
    assert r.headers["content-type"].startswith("application/problem+json")
    assert r.json()["code"] == "forbidden"


def test_global_flow_readable_by_budget_structure(app: FastAPI, client: TestClient) -> None:
    """The budget tree (budget.structure) reads the global flow.

    The tree needs the flow for the status dropdowns (accepted and denied).
    """
    _as(app, {"budget.structure"})
    assert client.get("/api/admin/flow-versions/global").status_code == 200


def test_application_types_readable_by_form_configure(app: FastAPI, client: TestClient) -> None:
    """The form editor (form.configure) reads the application-type list."""
    _as(app, {"form.configure"})
    assert client.get("/api/admin/application-types").status_code == 200


def test_editor_source_reads_still_gated_for_unrelated_area(
    app: FastAPI, client: TestClient
) -> None:
    """admin.notifications covers none of these areas, so each read stays 403."""
    _as(app, {"admin.notifications"})
    assert client.get("/api/admin/flow-versions/global").status_code == 403
    assert client.get("/api/admin/webhooks").status_code == 403
    assert client.get("/api/admin/application-types").status_code == 403
    assert client.get("/api/admin/roles").status_code == 403


def test_list_permissions_catalogue(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get("/api/admin/permissions")
    assert r.status_code == 200
    assert "flow.configure" in r.json()


def test_permissions_need_admin_roles(app: FastAPI, client: TestClient) -> None:
    _as(app, {"admin.types"})
    assert client.get("/api/admin/permissions").status_code == 403


def test_role_assignment_delete_is_gone(app: FastAPI, client: TestClient) -> None:
    """Nobody can revoke a role by hand. The roles come from the OIDC groups."""
    _as_admin(app)
    assert client.delete(f"/api/admin/role-assignments/{uuid4()}").status_code == 404


def test_group_mapping_delete_204_and_gate(app: FastAPI, client: TestClient) -> None:
    """Let admin.roles delete a group mapping; a wrong area permission gives 403."""
    _as_admin(app)
    assert client.delete(f"/api/admin/group-mappings/{uuid4()}").status_code == 204
    _as(app, {"admin.types"})
    assert client.delete(f"/api/admin/group-mappings/{uuid4()}").status_code == 403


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
    _as(app, {"admin.gremien"})
    assert client.delete(f"/api/admin/webhooks/{uuid4()}").status_code == 403


def test_gremium_membership_writes_are_gone(app: FastAPI, client: TestClient) -> None:
    """The memberships come from the OIDC groups. The API has no write route for them."""
    app.dependency_overrides[get_gremium_role_service] = lambda: _FakeGremiumRoles()
    _as_admin(app)
    gid, mid = uuid4(), uuid4()
    body = {"principalId": str(uuid4()), "gremiumRoleId": str(uuid4())}
    assert client.post(f"/api/admin/committees/{gid}/memberships", json=body).status_code == 405
    assert client.patch(f"/api/admin/gremium-memberships/{mid}", json={}).status_code == 404
    assert client.delete(f"/api/admin/gremium-memberships/{mid}").status_code == 404
    listed = client.get(f"/api/admin/committees/{gid}/memberships").json()
    assert "validFrom" not in listed[0] and listed[0]["gremiumId"] == str(gid)


def test_global_group_mapping_has_no_gremium(app: FastAPI, client: TestClient) -> None:
    """A global role mapping carries no gremium scope in the answer."""
    _as(app, {"admin.group_mappings"})
    body = {"oidcGroup": "fsr", "roleId": str(uuid4())}
    created = client.post("/api/admin/group-mappings", json=body)
    assert created.status_code == 201
    assert set(created.json()) == {"id", "oidcGroup", "roleId"}


@pytest.mark.parametrize(
    ("base", "body", "patch_body"),
    [
        (
            "/api/admin/committee-membership-mappings",
            {"oidcGroup": "stupa", "gremiumId": str(uuid4())},
            {"oidcGroup": "asta"},
        ),
        (
            "/api/admin/committee-role-mappings",
            {"oidcGroup": "stupa-board", "gremiumRoleId": str(uuid4())},
            {"oidcGroup": "stupa-chair"},
        ),
    ],
)
def test_gremium_mappings_crud_and_gate(
    app: FastAPI,
    client: TestClient,
    base: str,
    body: dict[str, str],
    patch_body: dict[str, str],
) -> None:
    """Both gremium mappings: CRUD under admin.group_mappings, 401, 403, 404, 422.

    The permission of the gremien page is not enough.
    """
    app.dependency_overrides[get_oidc_mapping_service] = lambda: _FakeOidcMappings()
    mid, missing = uuid4(), "00000000-0000-0000-0000-000000000000"
    assert client.post(base, json=body).status_code == 401
    _as(app, {"admin.group_mappings"})
    assert client.get(base).json() == []
    created = client.post(base, json=body)
    assert created.status_code == 201
    assert {k: created.json()[k] for k in body} == body
    reserved = {**body, "oidcGroup": "vote:x"}
    assert client.post(base, json=reserved).status_code == 422
    patched = client.patch(f"{base}/{mid}", json=patch_body)
    assert patched.status_code == 200
    assert patched.json()["oidcGroup"] == patch_body["oidcGroup"]
    assert client.patch(f"{base}/{mid}", json={}).status_code == 422
    assert client.patch(f"{base}/{missing}", json=patch_body).status_code == 404
    assert client.delete(f"{base}/{mid}").status_code == 204
    assert client.delete(f"{base}/{missing}").status_code == 404
    _as(app, {"admin.gremien"})
    assert client.get(base).status_code == 403
    assert client.delete(f"{base}/{mid}").status_code == 403


def test_gremium_group_mapping_routes_are_gone(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    gid = uuid4()
    assert client.get(f"/api/admin/committees/{gid}/group-mappings").status_code == 404
    assert client.delete(f"/api/admin/gremium-group-mappings/{gid}").status_code == 404


def test_group_mappings_page_reads_gremium_roles(app: FastAPI, client: TestClient) -> None:
    """The gremium role dropdown of the mappings page needs the roles of a gremium."""
    app.dependency_overrides[get_gremium_role_service] = lambda: _FakeGremiumRoles()
    _as(app, {"admin.group_mappings"})
    assert client.get(f"/api/admin/committees/{uuid4()}/roles").status_code == 200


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
        ("/api/admin/committees", "post"),
        ("/api/admin/committees/{gremium_id}", "patch"),
        ("/api/admin/application-types", "post"),
        ("/api/admin/application-types/{type_id}", "patch"),
        ("/api/admin/roles", "post"),
        ("/api/admin/roles/{role_id}", "patch"),
        ("/api/admin/committee-membership-mappings", "post"),
        ("/api/admin/committee-membership-mappings/{mapping_id}", "patch"),
        ("/api/admin/committee-role-mappings", "post"),
        ("/api/admin/committee-role-mappings/{mapping_id}", "patch"),
        ("/api/admin/group-mappings", "post"),
        ("/api/admin/group-mappings/{mapping_id}", "patch"),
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

    `privacy.manage` alone must read the principal search, and nothing else of the
    user administration.
    """
    _as(app, {"privacy.manage"})
    assert client.get("/api/admin/principals?q=max").status_code == 200
    patched = client.patch(f"/api/admin/principals/{uuid4()}", json={"active": False})
    assert patched.status_code == 403


def test_gremium_switch_on_schedules_the_backfill(
    app: FastAPI, client: TestClient, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Off to on schedules the public backfill once; on to on and off do not."""
    from app.modules.protocol import router as protocol_router

    seen: list[object] = []

    async def _schedule(request, session, settings, gremium_id):
        seen.append(gremium_id)

    monkeypatch.setattr(protocol_router, "schedule_public_backfill", _schedule)
    _as_admin(app)
    gid = uuid4()
    r = client.patch(f"/api/admin/committees/{gid}", json={"protocolsPublic": True})
    assert r.status_code == 200 and r.json()["protocolsPublic"] is True
    assert seen == [gid]
    client.patch(f"/api/admin/committees/{gid}", json={"protocolsPublic": False})
    assert seen == [gid]


def test_gremium_public_preview(app: FastAPI, client: TestClient) -> None:
    _as_admin(app)
    r = client.get(f"/api/admin/committees/{uuid4()}/public-preview")
    assert r.json() == {"finalCount": 6, "missingCount": 5}
    r = client.get("/api/admin/committees/00000000-0000-0000-0000-000000000000/public-preview")
    assert r.status_code == 404


def test_help_page_read_and_save_need_admin_site(app: FastAPI, client: TestClient) -> None:
    assert client.get("/api/admin/help").status_code == 401
    _as(app, {"admin.gremien"})
    assert client.get("/api/admin/help").status_code == 403
    assert client.put("/api/admin/help", json={}).status_code == 403
    _as(app, {"admin.site"})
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
