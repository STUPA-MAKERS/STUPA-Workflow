"""(spec 003283): the platform has no ticket routes."""

from __future__ import annotations

from fastapi.testclient import TestClient

from app.main import create_app

_PATHS = (
    ("GET", "/api/tickets"),
    ("POST", "/api/tickets"),
    ("GET", "/api/tickets/mine"),
    ("GET", "/api/admin/ticket-areas"),
    ("GET", "/api/admin/help-tickets"),
)


def test_no_ticket_route_exists() -> None:
    app = create_app()
    assert not [p for p in (getattr(r, "path", "") for r in app.routes) if "ticket" in p]
    client = TestClient(app)
    assert [client.request(method, path).status_code for method, path in _PATHS] == [404] * 5
