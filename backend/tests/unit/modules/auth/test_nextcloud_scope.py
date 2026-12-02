"""The OAuth scope `nextcloud:use` (spec 003263), without a database."""

from __future__ import annotations

from app.modules.auth import oauth
from app.modules.auth.principal import Principal
from app.modules.nextcloud.files import NEXTCLOUD_USE


def test_the_scope_is_open_opt_in_and_in_the_default() -> None:
    """Every person may give it, it starts unticked, and the MCP asks for it."""
    assert oauth.SCOPES["nextcloud:use"] == frozenset({NEXTCLOUD_USE})
    assert "nextcloud:use" in oauth.OPT_IN_SCOPES
    assert "nextcloud:use" in oauth.OPEN_SCOPES
    assert "nextcloud:use" in oauth.DEFAULT_SCOPE.split()
    assert oauth.offered_scopes(["read", "nextcloud:use"], {"nextcloud:use"}) == [
        "read",
        "nextcloud:use",
    ]


def test_only_a_token_with_the_scope_passes_the_cap() -> None:
    """A session passes, a token passes only with the scope, and no role holds the mark."""
    session = Principal(sub="a")
    read = Principal(sub="a", scope_permissions=oauth.scope_permissions(["read"]))
    scoped = Principal(sub="a", scope_permissions=oauth.scope_permissions(["nextcloud:use"]))
    assert session.scope_allows(NEXTCLOUD_USE)
    assert not read.scope_allows(NEXTCLOUD_USE)
    assert scoped.scope_allows(NEXTCLOUD_USE)
    assert not session.has(NEXTCLOUD_USE)
