"""Core auth types.

This is a leaf module. It imports nothing from `app.deps`, which breaks the import cycle
between `app.deps` and this package. `app.deps` re-exports `Principal` and `Applicant`.
"""

from __future__ import annotations

from collections.abc import Mapping
from dataclasses import dataclass, field
from types import MappingProxyType
from uuid import UUID

from app.shared.permissions import ADMIN_OPTIONAL_PERMISSIONS, PERMISSION_SCOPE

_NO_TEAMS: Mapping[UUID, frozenset[str]] = MappingProxyType({})


@dataclass(frozen=True, slots=True)
class Principal:
    """An account with its roles, its permissions and its groups.

    ``roles`` holds the keys of the roles of the root team, ``permissions`` the
    permissions of those roles: each permission of the scope ``organisation`` and each
    permission of the scope ``team`` that acts in each team (spec 003538).
    ``team_permissions`` holds the permissions of the roles of each other team.
    """

    sub: str
    email: str | None = None
    display_name: str | None = None
    roles: list[str] = field(default_factory=list)
    permissions: set[str] = field(default_factory=set)
    groups: set[str] = field(default_factory=set)
    #: OAuth scope cap for MCP. `None` marks an unscoped session cookie with the full
    #: range. A set makes only these permissions reachable. The cap also applies to an
    #: admin, so a scoped token cannot bypass it through the admin role.
    scope_permissions: frozenset[str] | None = None
    #: The grant of the OAuth token (``{"id": …, "client": …}``), `None` for a session
    #: cookie. The audit log names it (spec 002923).
    grant: dict[str, str] | None = None
    #: The id of the account, ``None`` for a principal without a row (tests, system).
    account_id: UUID | None = None
    #: The permissions in each team other than the root team (spec 003706).
    team_permissions: Mapping[UUID, frozenset[str]] = field(default=_NO_TEAMS)

    def has(self, perm: str) -> bool:
        """Tell whether the principal holds ``perm`` through a role of the root team.

        The scope cap comes first: a permission outside the token scope stays
        unreachable, whatever the role says. The role ``admin`` holds each permission
        of the scope ``organisation`` (spec 003539), but a permission of the scope
        ``team`` and one of the three ``org.staff`` keys only when its role holds it.
        This is the single RBAC chokepoint.
        """
        if not self.scope_allows(perm):
            return False
        if perm in self.permissions:
            return True
        if perm in ADMIN_OPTIONAL_PERMISSIONS:
            return False
        return "admin" in self.roles and PERMISSION_SCOPE.get(perm) == "organisation"

    def has_in(self, team_id: UUID, perm: str) -> bool:
        """Tell whether the principal holds ``perm`` in the team ``team_id``.

        A role of the team counts, and a role of the root team (spec 003538).
        """
        if not self.scope_allows(perm):
            return False
        return perm in self.permissions or perm in self.team_permissions.get(team_id, ())

    def team_ids_with(self, perm: str) -> frozenset[UUID]:
        """Return the teams where an own role of the team holds ``perm`` (no root team)."""
        if not self.scope_allows(perm):
            return frozenset()
        return frozenset(tid for tid, perms in self.team_permissions.items() if perm in perms)

    @property
    def is_admin(self) -> bool:
        """Tell if the principal holds the global `admin` role.

        This flag does not apply the scope cap. Use `scope_allows` together with it,
        or use `app.modules.auth.policy.admin_bypass`.
        """
        return "admin" in self.roles

    def scope_allows(self, perm: str) -> bool:
        """Tell if the OAuth scope cap lets `perm` through.

        An unscoped session cookie lets every permission through. A scoped token lets
        through only the permissions of its scope set. This check also caps the
        team permissions (`team.meeting.run`, `team.protocol.edit`, `team.vote.run`,
        `team.protocol.finalize`), which do not go through `has`.
        """
        return self.scope_permissions is None or perm in self.scope_permissions

    def in_group(self, group: str) -> bool:
        """Tell whether the principal is in the OIDC group ``group``."""
        return group in self.groups


@dataclass(frozen=True, slots=True)
class Applicant:
    """Magic-link applicant: bound to one `application_id` or to one `email`.

    The link of one Antrag binds the session to its `application_id`. The e-mail
    login binds it to an address: `app.deps` then reads the Antrag ids of that
    address at each request into `application_ids`, so an anonymized Antrag drops
    out and a new one joins.

    The applicant has no scope: each action checks the current state of the
    application, and the edit service answers 409 in a locked state.
    """

    application_id: str | None = None
    email: str | None = None
    application_ids: frozenset[str] = frozenset()

    def covers(self, application_id: object) -> bool:
        """Tell whether the session reaches the application ``application_id``."""
        wanted = str(application_id)
        return wanted == self.application_id or wanted in self.application_ids

    @property
    def identity(self) -> str:
        """Return a stable key of the session binding, for the rate limits."""
        return self.application_id if self.application_id is not None else f"email:{self.email}"
