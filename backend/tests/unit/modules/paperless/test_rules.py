"""The pure rules of the Paperless integration (no database).

(spec 002920) only the scope `paperless:use` carries a Paperless permission.
(spec 002512, 002762) the links need a connection, the insert also its switch.
"""

from __future__ import annotations

from app.modules.auth import oauth
from app.modules.auth.principal import Principal
from app.modules.paperless.connection import insert_on, links_on
from app.modules.paperless.models import PaperlessSettings
from app.shared.permissions import PERMISSION_CATALOGUE
from tests._support.principals import ROOT_TEAM_PERMISSIONS


def _settings(**values: object) -> PaperlessSettings:
    base = {"base_url": "https://paperless.test", "token": "t", "insert_enabled": False}
    return PaperlessSettings(**{**base, **values})


def test_only_the_paperless_scope_carries_a_paperless_permission() -> None:
    """(spec 002920): `paperless:use` alone carries it; the default asks for it."""
    assert {"org.admin.integration.manage", "org.integration.paperless.use"} <= set(
        PERMISSION_CATALOGUE
    )
    carriers = {
        name
        for name, scope in oauth.SCOPES.items()
        if scope & {"org.admin.integration.manage", "org.integration.paperless.use"}
    }
    assert carriers == {"paperless:use"}
    default = Principal(
        sub="agent",
        roles=["admin"],
        scope_permissions=oauth.scope_permissions(oauth.parse_scope(None)),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    everything = Principal(
        sub="agent",
        roles=["admin"],
        scope_permissions=oauth.scope_permissions(list(oauth.SCOPES)),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    assert default.has("org.integration.paperless.use")
    assert not everything.has("org.admin.integration.manage")
    assert everything.has("org.integration.paperless.use")


def test_the_links_need_a_connection_and_the_insert_its_switch() -> None:
    """(spec 002512, 002762): the links have no switch; the insert has one."""
    assert links_on(_settings())
    assert not insert_on(_settings())
    assert insert_on(_settings(insert_enabled=True))
    assert not links_on(_settings(token=None))
    assert not insert_on(_settings(token=None, insert_enabled=True))
    assert not links_on(_settings(base_url=None))
