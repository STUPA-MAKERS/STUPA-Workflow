"""Router tests for forms: endpoint wiring without a DB.

`dependency_overrides` replaces the DB-backed `FormsService` with a fake. Auth runs
through `get_current_principal`. The integration suite covers the real DB paths.
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import Principal, get_current_principal
from app.main import create_app
from app.modules.admin.forms_router import get_form_version_writer
from app.modules.budget.form_options import budget_field_options
from app.modules.forms.router import get_budget_options, get_form_gate, get_forms_service
from app.modules.forms.schemas import (
    EffectiveFormOut,
    FormSectionOut,
    FormVersionCreate,
    FormVersionOut,
)
from app.shared.config_schemas import FormFieldDef
from app.shared.errors import NotFoundError


class _FakeService:
    def __init__(self) -> None:
        self.created: tuple[object, FormVersionCreate] | None = None

    async def get_effective_form(self, type_id):
        if str(type_id).startswith("00000000"):
            raise NotFoundError("application type not found")
        sections = [
            FormSectionOut(
                key="main",
                label={"de": "Antrag"},
                fields=[FormFieldDef(key="title", type="text", label={"de": "Titel"})],
            )
        ]
        return EffectiveFormOut(
            applicationTypeId=type_id,
            formVersionId=uuid4(),
            hasBudget=False,
            sections=sections,
        )

    async def create_form_version(
        self, type_id, payload: FormVersionCreate, _actor="sub", **_kw
    ):
        self.created = (type_id, payload)
        return FormVersionOut(
            id=uuid4(),
            applicationTypeId=type_id,
            version=1,
            active=payload.activate,
            fields=payload.fields,
        )


@pytest.fixture
def fake_service() -> _FakeService:
    return _FakeService()


@pytest.fixture
def app(fake_service: _FakeService) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_forms_service] = lambda: fake_service
    application.dependency_overrides[get_form_version_writer] = lambda: fake_service
    application.dependency_overrides[get_form_gate] = lambda: _gate_open
    return application


async def _gate_open(*_args: object) -> bool:
    return True


async def _gate_closed(*_args: object) -> bool:
    return False


def test_get_effective_form_outside_audience_404(app: FastAPI, app_client: TestClient) -> None:
    """A type outside the audience of the caller answers 404 (spec 003451)."""
    app.dependency_overrides[get_form_gate] = lambda: _gate_closed
    resp = app_client.get(f"/api/application-types/{uuid4()}/form")
    assert resp.status_code == 404


@pytest.fixture
def app_client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _as_admin(app: FastAPI) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="admin", permissions={"form.configure"}
    )


def test_get_effective_form_main_only(app_client: TestClient) -> None:
    type_id = uuid4()
    r = app_client.get(f"/api/application-types/{type_id}/form")
    assert r.status_code == 200
    body = r.json()
    assert body["applicationTypeId"] == str(type_id)
    assert [s["key"] for s in body["sections"]] == ["main"]
    assert body["sections"][0]["fields"][0]["key"] == "title"


def test_get_effective_form_carries_has_budget(app_client: TestClient) -> None:
    type_id = uuid4()
    r = app_client.get(f"/api/application-types/{type_id}/form")
    assert r.status_code == 200
    assert r.json()["hasBudget"] is False


def test_get_effective_form_unknown_type_404(app_client: TestClient) -> None:
    type_id = "00000000-0000-0000-0000-000000000000"
    r = app_client.get(f"/api/application-types/{type_id}/form")
    assert r.status_code == 404
    assert r.json()["code"] == "not_found"


def test_get_effective_form_bad_uuid_422(app_client: TestClient) -> None:
    r = app_client.get("/api/application-types/not-a-uuid/form")
    assert r.status_code == 422


def _payload() -> dict[str, Any]:
    return {
        "fields": [
            {"key": "title", "type": "text", "label": {"de": "Titel"}, "required": True}
        ],
        "activate": True,
    }


def test_create_form_version_requires_auth(app_client: TestClient) -> None:
    type_id = uuid4()
    r = app_client.post(
        f"/api/admin/application-types/{type_id}/form-versions", json=_payload()
    )
    assert r.status_code == 401


def test_create_form_version_forbidden_without_perm(
    app: FastAPI, app_client: TestClient
) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="u", permissions=set()
    )
    type_id = uuid4()
    r = app_client.post(
        f"/api/admin/application-types/{type_id}/form-versions", json=_payload()
    )
    assert r.status_code == 403


def test_create_form_version_ok(
    app: FastAPI, app_client: TestClient, fake_service: _FakeService
) -> None:
    _as_admin(app)
    type_id = uuid4()
    r = app_client.post(
        f"/api/admin/application-types/{type_id}/form-versions", json=_payload()
    )
    assert r.status_code == 201
    body = r.json()
    assert body["version"] == 1
    assert body["active"] is True
    assert body["fields"][0]["key"] == "title"
    assert fake_service.created is not None


def test_create_form_version_rejects_empty_fields(
    app: FastAPI, app_client: TestClient
) -> None:
    _as_admin(app)
    type_id = uuid4()
    r = app_client.post(
        f"/api/admin/application-types/{type_id}/form-versions",
        json={"fields": [], "activate": True},
    )
    assert r.status_code == 422


def test_openapi_declares_error_responses(app_client: TestClient) -> None:
    """Declare the error statuses in the OpenAPI spec for Schemathesis.

    The error hook rewrites a 4xx to problem+json.
    """
    spec = app_client.get("/openapi.json").json()
    get_form = spec["paths"]["/api/application-types/{type_id}/form"]["get"]
    assert "404" in get_form["responses"]
    post = spec["paths"]["/api/admin/application-types/{type_id}/form-versions"]["post"]
    assert {"400", "401", "403", "404", "422"} <= set(post["responses"])
    assert "application/problem+json" in get_form["responses"]["404"]["content"]


def test_budget_options_come_from_the_app() -> None:
    """Wire the cost-center options of `budget` in the app (spec 000651)."""
    application = create_app()
    assert application.dependency_overrides[get_budget_options]() is budget_field_options
    with pytest.raises(RuntimeError, match="not wired"):
        get_budget_options()
