"""Wiring and RBAC of the config_revision and revert routers, without a DB.

The tests override `get_current_principal` and the service dependency. They mock the
heavy paths `reapply_snapshot` and `RevertService`. The subject is the router logic:
permission gating, 404 and response mapping, not the DB mutation.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.deps import get_current_principal
from app.main import create_app
from app.modules.auth.principal import Principal
from app.modules.config_revision.models import ConfigRevision
from app.modules.config_revision.revert import RevertResult
from app.modules.config_revision.router import get_service


def _principal(*perms: str, admin: bool = False) -> Principal:
    return Principal(
        sub="kc|admin",
        roles=["admin"] if admin else [],
        permissions=set(perms),
    )


def _rev(entity_type: str = "flow", version: int = 2, **kw: Any) -> ConfigRevision:
    row = ConfigRevision(entity_type=entity_type, entity_id="global", version=version, **kw)
    row.id = uuid.uuid4()
    row.at = datetime(2026, 6, 10, tzinfo=UTC)
    return row


class _FakeService:
    def __init__(
        self,
        *,
        revisions: list[ConfigRevision] | None = None,
        get: Any = None,
        diff: dict[str, Any] | None = None,
    ) -> None:
        """Store the canned results.

        The list handler passes `session` to AuditService.resolve_actor_names. With
        `created_by=None` that call short-circuits and reads no DB.
        """
        from tests._support.auth_fakes import fake_session

        self.session = fake_session()
        self._revisions = revisions or []
        self._get = get
        self._diff = diff or {"added": {}, "removed": {}, "changed": {}}

    async def list_for(self, _et: str, _eid: str) -> list[ConfigRevision]:
        return self._revisions

    async def get(self, _rid: Any) -> Any:
        return self._get

    async def diff(self, _rev: ConfigRevision) -> dict[str, Any]:
        return self._diff


def _client(principal: Principal, service: _FakeService) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_current_principal] = lambda: principal
    app.dependency_overrides[get_service] = lambda: service
    return TestClient(app)


def test_list_requires_a_readable_permission() -> None:
    client = _client(_principal(), _FakeService())
    r = client.get(
        "/api/admin/config-revisions",
        params={"entityType": "flow", "entityId": "global"},
    )
    assert r.status_code == 403


def test_list_returns_revisions_marking_head_current() -> None:
    revs = [_rev(version=3, created_by=None), _rev(version=2, created_by=None)]
    client = _client(_principal("org.audit.view"), _FakeService(revisions=revs))
    r = client.get(
        "/api/admin/config-revisions",
        params={"entityType": "flow", "entityId": "global"},
    )
    assert r.status_code == 200
    body = r.json()
    assert [x["version"] for x in body] == [3, 2]
    assert body[0]["isCurrent"] is True
    assert body[1]["isCurrent"] is False


def test_diff_404_when_revision_missing() -> None:
    client = _client(_principal("org.audit.view"), _FakeService(get=None))
    r = client.get(f"/api/admin/config-revisions/{uuid.uuid4()}/diff")
    assert r.status_code == 404


def test_diff_returns_field_diff() -> None:
    rev = _rev(created_by=None)
    diff = {"added": {}, "removed": {}, "changed": {"state:s": {"old": "a", "new": "b"}}}
    client = _client(_principal("org.admin.flow.manage"), _FakeService(get=rev, diff=diff))
    r = client.get(f"/api/admin/config-revisions/{rev.id}/diff")
    assert r.status_code == 200
    assert r.json()["diff"]["changed"]["state:s"]["new"] == "b"


def test_restore_404_when_revision_missing() -> None:
    client = _client(_principal(admin=True), _FakeService(get=None))
    r = client.post(f"/api/admin/config-revisions/{uuid.uuid4()}/restore")
    assert r.status_code == 404


def test_restore_403_without_entity_permission() -> None:
    """Refuse the restore to a principal with org.audit.view but without org.admin.flow.manage."""
    rev = _rev(entity_type="flow", created_by=None)
    client = _client(_principal("org.audit.view"), _FakeService(get=rev))
    r = client.post(f"/api/admin/config-revisions/{rev.id}/restore")
    assert r.status_code == 403


def test_restore_calls_reapply_with_entity_permission(monkeypatch: pytest.MonkeyPatch) -> None:
    rev = _rev(entity_type="flow", created_by=None)
    calls: list[dict[str, Any]] = []

    async def _fake_reapply(_session: Any, **kw: Any) -> None:
        calls.append(kw)

    monkeypatch.setattr("app.modules.config_revision.router.reapply_snapshot", _fake_reapply)
    client = _client(_principal("org.admin.flow.manage"), _FakeService(get=rev))
    r = client.post(f"/api/admin/config-revisions/{rev.id}/restore")
    assert r.status_code == 204
    assert calls and calls[0]["entity_type"] == "flow"


def test_audit_revert_requires_audit_revert_permission() -> None:
    app = create_app()
    app.dependency_overrides[get_current_principal] = lambda: _principal("org.audit.view")
    client = TestClient(app)
    r = client.post("/api/admin/audit/7/revert")
    assert r.status_code == 403


def test_audit_revert_delegates_to_revert_service(monkeypatch: pytest.MonkeyPatch) -> None:
    """Delegate the audit revert to the RevertService.

    The principal holds org.audit.revert for the router gate and the granular
    org.admin.flow.manage. The router passes the principal as the third argument, so the
    RevertService can re-assert the granular permission of the original operation.
    """
    seen: list[Principal | None] = []

    class _FakeRevert:
        def __init__(self, _session: Any, _publisher: Any = None) -> None: ...

        async def revert(
            self, entry_id: int, _actor: str, principal: Principal | None = None
        ) -> RevertResult:
            seen.append(principal)
            return RevertResult(entity_type="flow", entity_id="global", reverted_audit_id=entry_id)

    monkeypatch.setattr("app.modules.audit_log.router.RevertService", _FakeRevert)
    app = create_app()
    app.dependency_overrides[get_current_principal] = lambda: _principal(
        "org.audit.revert", "org.admin.flow.manage"
    )
    client = TestClient(app)
    r = client.post("/api/admin/audit/7/revert")
    assert r.status_code == 200
    body = r.json()
    assert body["revertedAuditId"] == 7
    assert body["entityType"] == "flow"
    assert seen and seen[0] is not None
    assert seen[0].has("org.admin.flow.manage")
