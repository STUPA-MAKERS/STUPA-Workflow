"""Unit: the OAuth scopes carry the keys of the new catalogue (spec 003590)."""

from __future__ import annotations

import pytest

from app.modules.auth.oauth import OPEN_SCOPES, SCOPES, scope_permissions
from app.shared.permissions import PERMISSION_CATALOGUE

#: The permissions of the table of spec 003590, by scope.
TABLE: dict[str, set[str]] = {
    "read": {"team.view", "meeting.view", "todo.read"},
    "todos:write": {"todo.write", "todo.configure"},
    "meetings:write": {"agenda.write", "session.manage", "protocol.write", "protocol.finalize"},
    "committees:write": {"info.write", "members.notify", "team.create", "team.manage"},
    "admin:write": {"admin.teams", "admin.statuses"},
}
#: The keys that no scope carries.
NEVER = {
    "team.roles",
    "admin.offices",
    "admin.integrations",
    "privacy.erase",
    "privacy.export",
    "admin.privacy",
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
