"""The MCP server reads the teams, the roles and the memberships, and writes none (spec 003554).

Each read tool must call the matching route with GET. No tool may create, change or end
a team, a role, a membership or an OIDC mapping.
"""

from __future__ import annotations

import asyncio
from typing import Any

import pytest
from mcp.server.fastmcp import FastMCP

from antragsplattform_mcp.tools import _common, admin, register_all


class _FakeApi:
    """Record each call and answer with a fixed body."""

    def __init__(self) -> None:
        self.calls: list[tuple[str, str, Any]] = []

    async def get(self, path: str, **kw: Any) -> dict[str, Any]:
        self.calls.append(("GET", path, kw.get("params")))
        return {"status": "ok"}


@pytest.fixture
def fake_api(monkeypatch: pytest.MonkeyPatch) -> _FakeApi:
    fake = _FakeApi()
    monkeypatch.setattr(_common, "_client", fake)
    return fake


def _tool_names() -> set[str]:
    server = FastMCP("test")
    register_all(server)
    return {tool.name for tool in asyncio.run(server.list_tools())}


def test_the_read_tools_are_registered() -> None:
    names = _tool_names()
    for present in (
        "list_permission_catalogue",
        "list_team_roles",
        "get_role",
        "list_role_holders",
        "list_role_memberships",
        "list_oidc_mappings",
    ):
        assert present in names


def test_no_tool_writes_a_team_a_role_or_a_membership() -> None:
    names = _tool_names()
    for gone in (
        "create_role",
        "update_role",
        "delete_role",
        "create_team",
        "update_team",
        "delete_team",
        "set_team_member",
        "remove_team_member",
        "create_gremium",
        "update_gremium",
        "delete_gremium",
        "create_substitute",
        "delete_substitute",
        "create_group_mapping",
        "delete_group_mapping",
    ):
        assert gone not in names
    writes = {n for n in names if n.startswith(("create_", "update_", "delete_", "set_"))}
    assert not {n for n in writes if any(k in n for k in ("role", "membership", "oidc"))}


def test_the_read_tools_call_their_routes(fake_api: _FakeApi) -> None:
    asyncio.run(admin.list_permission_catalogue())
    asyncio.run(admin.list_team_roles("t1"))
    asyncio.run(admin.get_role("r1"))
    asyncio.run(admin.list_role_holders("r1", "2026-12-15"))
    asyncio.run(admin.list_role_memberships("r1"))
    asyncio.run(admin.list_oidc_mappings())
    assert [(m, p) for m, p, _ in fake_api.calls] == [
        ("GET", "/permissions"),
        ("GET", "/roles"),
        ("GET", "/roles/r1"),
        ("GET", "/roles/r1/holders"),
        ("GET", "/roles/r1/memberships"),
        ("GET", "/admin/oidc-mappings"),
    ]
    assert fake_api.calls[1][2] == {"teamId": "t1"}
    assert fake_api.calls[3][2] == {"date": "2026-12-15"}
