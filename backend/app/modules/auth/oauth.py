"""Pure OAuth2 helpers without database access: scope catalog, PKCE check, tokens.

A scope caps the rights of the logged-in principal. A scoped token gets exactly the
intersection of the RBAC permissions of the user and the permission set of the scope. See
`Principal.scope_permissions`. This also applies to an admin. The admin bypass in
`Principal.has` works only for in-scope permissions.

The cap applies to the team permissions too (`session.manage`, `protocol.write`,
`protocol.finalize`, `vote.manage`). A team role grants such a permission to a token
only when the scope of the token contains the key. See `Principal.scope_allows` and
`app.modules.auth.policy`.

``FORBIDDEN_PERMISSIONS`` go to no agent, whatever the scope or the admin status says.
Every scope resolution removes them, so ``scope_allows("vote.cast")`` is False for every
token. A ballot (``vote.cast``) stays strictly human. ``backup.manage`` stays human,
because a backup holds the whole database in readable form and a restore replaces it.
``admin.users.merge`` stays human, because a merge rewrites the history of two people and
cannot be undone. ``admin.users.revoke_groups`` stays human, because it changes the
identity data of a person (SSO groups, pool, delegations) and is a web-only action.

``SCOPES`` maps a scope key to the allowed permission keys. ``read`` covers every reading
endpoint, and the ``*:write`` scopes add the mutations. ``votes:write`` covers vote
management (create, open, close), never ``vote.cast``. ``vote.manage``,
``session.manage``, ``protocol.write`` and ``protocol.finalize`` are team permissions:
a team role grants them, and the scope only lets them through. The meeting lead
(``session.manage``) includes the votes of the team, so a ``meetings:write`` token of a
lead can manage those votes without ``votes:write``. ``read`` holds the global read keys
``meeting.view``, ``team.view`` and ``todo.read``, so an admin token keeps
the view over every team. ``read`` also holds ``graph.view``, the page "Graph", and
``document.view``, the page "Dokumente". ``applications:write`` holds ``document.manage``,
the writes of the documents, and ``admin:write`` holds ``admin.documents``, their mappings.
``admin:write`` also holds ``admin.features``, the page "Funktionen" (spec 003431).
``todos:write`` holds ``todo.write``, the global write key of
the to-do cards. The to-dos read with any of ``todo.write``, ``todo.write`` and
``todo.read`` in the scope and write with ``todo.write`` or ``todo.write``.
``teams:write`` lets the team permissions ``info.write`` and ``members.notify``
through: the edit of the Info tab of a team and the message to its members.
``paperless:use`` holds exactly ``paperless.use``: the links with a Paperless end and
their search (spec 002920). It is part of
``DEFAULT_SCOPE``, so the MCP asks for it without a setting, but it is an opt-in scope: the
consent page offers it only to a holder of ``paperless.use`` and shows it unticked, so the
person gives it on purpose. No scope holds ``admin.integrations``.
``nextcloud:use`` holds the mark ``nextcloud.use``, which no role holds: it lets a token act
with the linked Nextcloud accounts of its owner (spec 003263). Each person may give it, so
it is an open scope: the consent page offers it to every person, unticked.
``staff:use`` holds the mark ``org.staff.own.use``, which no role holds, and
``org.staff.absence.view``: a token acts as its person on the own data of the feature
Personal and reads the absences of the other employees when the person holds the key
(spec 003631). It is an open opt-in scope, because the employment and no role makes a
person an employee. No scope holds ``org.staff.approve``, ``org.staff.manage`` or
``org.admin.staff.manage``.
"""

from __future__ import annotations

import base64
import hashlib
import hmac
import secrets

FORBIDDEN_PERMISSIONS: frozenset[str] = frozenset(
    {"vote.cast", "backup.manage", "admin.users.merge", "admin.users.revoke_groups"}
)

SCOPES: dict[str, frozenset[str]] = {
    "read": frozenset(
        {
            "application.read",
            "application.export",
            "budget.view",
            "finance.export",
            "audit.read",
            "audit.verify",
            "team.view",
            "meeting.view",
            "todo.read",
            "graph.view",
            "document.view",
        }
    ),
    "applications:write": frozenset(
        {
            "application.transition",
            "application.manage",
            "application.create_on_behalf",
            "application.change_type",
            "document.manage",
        }
    ),
    "votes:write": frozenset({"vote.manage"}),
    "budget:write": frozenset(
        {"budget.structure", "budget.book", "order.manage", "invoice.manage"}
    ),
    "meetings:write": frozenset(
        {"agenda.write", "session.manage", "protocol.write", "protocol.finalize"}
    ),
    "todos:write": frozenset({"todo.write", "todo.configure"}),
    "teams:write": frozenset({"info.write", "members.notify"}),
    "paperless:use": frozenset({"paperless.use"}),
    "nextcloud:use": frozenset({"nextcloud.use"}),
    "staff:use": frozenset({"org.staff.own.use", "org.staff.absence.view"}),
    "forms:write": frozenset({"form.configure"}),
    "flows:write": frozenset({"flow.configure"}),
    "admin:write": frozenset(
        {
            "admin.site",
            "admin.teams",
            "admin.types",
            "admin.roles",
            "admin.users",
            "admin.cd_variants",
            "admin.deadlines",
            "admin.translations",
            "admin.statuses",
            "admin.documents",
            "admin.features",
            "webhook.manage",
        }
    ),
}

#: The opt-in scopes: the consent page shows them only to a holder and starts them unticked
#: (spec 002920).
OPT_IN_SCOPES: frozenset[str] = frozenset({"paperless:use", "nextcloud:use", "staff:use"})

#: The scopes that each person holds: they carry no permission of a role
#: (spec 003263).
OPEN_SCOPES: frozenset[str] = frozenset({"nextcloud:use", "staff:use"})

#: The full curated range that MCP requests by default, the opt-in scopes included. The
#: server caps it to the rights of the logged-in user. A non-admin gets only their own subset.
DEFAULT_SCOPE = " ".join(SCOPES)

#: Hard cap in seconds for every finite token lifetime. This value bounds even the
#: longest finite selectable lifetime.
MAX_LIFETIME_SECONDS = 90 * 24 * 3600

#: The selectable token lifetimes of the consent UI, mapped to the access-token TTL in
#: seconds. The order is the display order. `None` ("never") means that the token does
#: not expire: the access and the refresh token stay valid until a revoke on the grants
#: page ends them.
LIFETIMES: dict[str, int | None] = {
    "1h": 3600,
    "8h": 8 * 3600,
    "1d": 24 * 3600,
    "30d": 30 * 24 * 3600,
    "90d": 90 * 24 * 3600,
    "never": None,
}
DEFAULT_LIFETIME = "30d"


def resolve_lifetime(key: str | None) -> int | None:
    """Map a lifetime key to an access TTL in seconds.

    An unknown key and `None` both fall back to the default. A finite result is capped
    by `MAX_LIFETIME_SECONDS`. The key "never" gives `None`, a token that never expires.
    """
    if key is None or key not in LIFETIMES:
        key = DEFAULT_LIFETIME
    ttl = LIFETIMES[key]
    return None if ttl is None else min(ttl, MAX_LIFETIME_SECONDS)


#: Display order of the scopes in the consent UI. The i18n keys live in the frontend.
SCOPE_ORDER: tuple[str, ...] = (
    "read",
    "applications:write",
    "votes:write",
    "meetings:write",
    "todos:write",
    "teams:write",
    "budget:write",
    "paperless:use",
    "nextcloud:use",
    "staff:use",
    "forms:write",
    "flows:write",
    "admin:write",
)


def offered_scopes(requested: list[str], held: set[str]) -> list[str]:
    """The requested scopes that the consent page shows, in display order.

    The page shows every requested scope, held or not, except an opt-in scope that the
    user does not hold (spec 002920).
    """
    return [s for s in SCOPE_ORDER if s in requested and (s not in OPT_IN_SCOPES or s in held)]


#: Token prefixes: antragsplattform access token and refresh token.
_ACCESS_PREFIX = "apat_"
_REFRESH_PREFIX = "aprt_"
_TOKEN_BYTES = 32


class OAuthError(ValueError):
    """OAuth2 protocol error, mapped to a 400 invalid_request or invalid_grant."""

    def __init__(self, error: str, description: str = "") -> None:
        """Keep the RFC 6749 error code and its description."""
        super().__init__(description or error)
        self.error = error
        self.description = description


def parse_scope(raw: str | None) -> list[str]:
    """Parse a space-separated scope string into a validated list without duplicates.

    An empty string falls back to the default scope.

    Raises:
        OAuthError: A scope is unknown. The error code is `invalid_scope`.
    """
    requested = (raw if raw and raw.strip() else DEFAULT_SCOPE).split()
    unknown = next((tok for tok in requested if tok not in SCOPES), None)
    if unknown is not None:
        raise OAuthError("invalid_scope", f"unknown scope: {unknown}")
    return list(dict.fromkeys(requested))


def scope_permissions(scopes: list[str]) -> frozenset[str]:
    """Return the union of the permission sets of the scopes, minus the forbidden ones.

    The function subtracts `FORBIDDEN_PERMISSIONS`, so it always removes `vote.cast`,
    `backup.manage` and `admin.users.merge`. The removal holds even when a scope ever
    contains one of them, and it holds for an admin. The scope cap in `Principal.has`
    stops the admin bypass.
    """
    granted = frozenset[str]().union(*(SCOPES.get(s, frozenset()) for s in scopes))
    return granted - FORBIDDEN_PERMISSIONS


def is_access_token(token: str) -> bool:
    """Tell whether ``token`` has the access-token prefix."""
    return token.startswith(_ACCESS_PREFIX)


def generate_access_token() -> str:
    """Generate a new opaque access token."""
    return _ACCESS_PREFIX + secrets.token_urlsafe(_TOKEN_BYTES)


def generate_refresh_token() -> str:
    """Generate a new opaque refresh token."""
    return _REFRESH_PREFIX + secrets.token_urlsafe(_TOKEN_BYTES)


def hash_token(token: str) -> bytes:
    """Return the SHA-256 digest of a token.

    The database stores this digest. It never stores the plaintext token.
    """
    return hashlib.sha256(token.encode("utf-8")).digest()


def verify_pkce_s256(verifier: str, challenge: str) -> bool:
    """Check `base64url(sha256(verifier)) == challenge` in constant time (RFC 7636 S256)."""
    digest = hashlib.sha256(verifier.encode("ascii")).digest()
    expected = base64.urlsafe_b64encode(digest).rstrip(b"=").decode("ascii")
    return hmac.compare_digest(expected, challenge)
