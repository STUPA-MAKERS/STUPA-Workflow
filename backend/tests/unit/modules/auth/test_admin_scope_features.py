"""The scope ``admin:write`` holds ``org.admin.feature.manage`` (spec 003431)."""

from __future__ import annotations

from types import SimpleNamespace
from unittest.mock import AsyncMock

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.deps import Principal, get_current_principal
from app.main import create_app
from app.modules.admin.router import get_site_config_service
from app.modules.auth import oauth
from app.modules.site_config.features import FeatureSwitches


class _FakeSite:
    def __init__(self) -> None:
        # The route only commits; the save itself is faked, so no query runs.
        self.session = SimpleNamespace(commit=AsyncMock())
        self.stored = FeatureSwitches()

    async def features(self) -> FeatureSwitches:
        return self.stored

    async def put_features(self, payload: FeatureSwitches, actor: str) -> FeatureSwitches:
        del actor
        self.stored = payload
        return payload


@pytest.fixture
def app() -> FastAPI:
    application = create_app()
    site = _FakeSite()
    application.dependency_overrides[get_site_config_service] = lambda: site
    return application


def _token(app: FastAPI, scopes: list[str]) -> None:
    """Act as an admin token with ``scopes``."""
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="admin",
        roles=["admin"],
        permissions={"org.admin.feature.manage"},
        scope_permissions=oauth.scope_permissions(scopes),
    )


def test_admin_write_holds_admin_features() -> None:
    assert "org.admin.feature.manage" in oauth.SCOPES["admin:write"]
    assert all(
        "org.admin.feature.manage" not in perms
        for key, perms in oauth.SCOPES.items()
        if key != "admin:write"
    )


def test_a_token_with_admin_write_reads_and_saves_the_switches(app: FastAPI) -> None:
    _token(app, ["read", "admin:write"])
    client = TestClient(app)
    assert client.get("/api/admin/features").status_code == 200
    body = FeatureSwitches().model_dump(by_alias=True) | {"activity": False}
    saved = client.put("/api/admin/features", json=body)
    assert saved.status_code == 200
    assert saved.json()["activity"] is False


def test_a_token_without_admin_write_gets_403(app: FastAPI) -> None:
    _token(app, ["read", "applications:write"])
    client = TestClient(app)
    assert client.get("/api/admin/features").status_code == 403
    body = FeatureSwitches().model_dump(by_alias=True)
    assert client.put("/api/admin/features", json=body).status_code == 403
