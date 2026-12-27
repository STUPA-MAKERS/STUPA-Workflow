"""Unit: the OAuth scopes carry the keys of the new catalogue (spec 003590)."""

from __future__ import annotations

import pytest

from app.modules.auth.oauth import OPEN_SCOPES, SCOPES, scope_permissions
from app.shared.permissions import PERMISSION_CATALOGUE

#: The permissions of the table of spec 003590, by scope.
TABLE: dict[str, set[str]] = {
    "read": {"team.view", "team.meeting.view", "team.board.view"},
    "todos:write": {"team.board.edit", "team.board.configure"},
    "meetings:write": {
        "team.meeting.edit",
        "team.meeting.run",
        "team.protocol.edit",
        "team.protocol.finalize",
    },
    "teams:write": {"team.info.edit", "team.member.notify"},
    "admin:write": {"org.admin.team.manage", "org.admin.status.manage"},
}
#: The keys that no scope carries.
NEVER = {
    "team.role.manage",
    "org.admin.role.manage",
    "org.admin.office.assign",
    "org.admin.integration.manage",
    "org.admin.calendar.manage",
    "org.privacy.erase",
    "org.privacy.export",
    "org.admin.privacy.manage",
}


@pytest.mark.parametrize("scope", sorted(TABLE))
def test_each_scope_carries_the_keys_of_the_table(scope: str) -> None:
    assert TABLE[scope] <= scope_permissions([scope])


@pytest.mark.parametrize("scope", sorted(set(SCOPES) - OPEN_SCOPES))
def test_no_scope_carries_a_browser_only_key_or_an_unknown_key(scope: str) -> None:
    """An open scope carries a mark that no role holds (spec 003263), so it is left out."""
    keys = scope_permissions([scope])
    assert not keys & NEVER
    assert keys <= set(PERMISSION_CATALOGUE), keys - set(PERMISSION_CATALOGUE)


def test_a_write_scope_includes_the_read_of_what_it_writes() -> None:
    """(spec 003577): a token with only a write scope reads what it writes."""
    from app.modules.auth.oauth import FORBIDDEN_PERMISSIONS, scope_permissions

    todos = scope_permissions(["todos:write"])
    assert {"team.board.edit", "team.board.view"} <= todos
    assert "team.meeting.view" in scope_permissions(["meetings:write"])
    assert not todos & FORBIDDEN_PERMISSIONS
