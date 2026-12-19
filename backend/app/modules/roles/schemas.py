"""The wire shapes of the roles, the memberships and the OIDC mappings."""

from __future__ import annotations

import uuid
from datetime import date
from typing import Annotated, Literal

from pydantic import Field, StringConstraints

from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

RoleSource = Literal["oidc", "manual"]


class PermissionOut(FrozenCamelModel, frozen=True):
    """A permission of the catalogue with its scope (spec 003537)."""

    key: str
    scope: Literal["team", "organisation"]


class RoleOut(FrozenCamelModel, frozen=True):
    """A role of a team."""

    id: uuid.UUID
    team_id: uuid.UUID = Field(serialization_alias="teamId")
    team_name: str = Field(serialization_alias="teamName")
    key: str
    name: dict[str, str]
    source: RoleSource
    holder_limit: int | None = Field(default=None, serialization_alias="holderLimit")
    term_end_day: int | None = Field(default=None, serialization_alias="termEndDay")
    term_end_month: int | None = Field(default=None, serialization_alias="termEndMonth")
    permissions: list[str]
    #: The roles ``admin`` and ``member`` of the root team are not deleted (spec 003539).
    protected: bool = False


class RoleCreate(FrozenStrictCamelModel, frozen=True):
    """A new role of a team."""

    key: str = Field(min_length=1, max_length=64, pattern=r"^[a-z0-9][a-z0-9_.-]*$")
    name: dict[str, str] = Field(default_factory=dict)
    source: RoleSource = "manual"
    holder_limit: int | None = Field(alias="holderLimit", default=None, ge=1)
    term_end_day: int | None = Field(alias="termEndDay", default=None, ge=1, le=31)
    term_end_month: int | None = Field(alias="termEndMonth", default=None, ge=1, le=12)
    permissions: list[str] = Field(default_factory=list)


class RolePatch(FrozenStrictCamelModel, frozen=True):
    """A change of a role; a field that is not sent stays."""

    name: dict[str, str] | None = None
    source: RoleSource | None = None
    holder_limit: int | None = Field(alias="holderLimit", default=None, ge=1)
    term_end_day: int | None = Field(alias="termEndDay", default=None, ge=1, le=31)
    term_end_month: int | None = Field(alias="termEndMonth", default=None, ge=1, le=12)
    permissions: list[str] | None = None


class HolderOut(FrozenCamelModel, frozen=True):
    """A holder of a role on a date."""

    principal_id: uuid.UUID = Field(serialization_alias="principalId")
    display_name: str | None = Field(serialization_alias="displayName")


class MembershipOut(FrozenCamelModel, frozen=True):
    """A membership of a role with its term and source (spec 003518)."""

    id: uuid.UUID
    role_id: uuid.UUID = Field(serialization_alias="roleId")
    principal_id: uuid.UUID = Field(serialization_alias="principalId")
    display_name: str | None = Field(serialization_alias="displayName")
    valid_from: date = Field(serialization_alias="validFrom")
    valid_until: date | None = Field(serialization_alias="validUntil")
    source: Literal["oidc", "manual", "bootstrap"]
    granted_by: str | None = Field(serialization_alias="grantedBy")
    represents: list[uuid.UUID] = Field(default_factory=list)
    #: The OIDC sync does not start this ended membership again (spec 003563).
    sync_stopped: bool = Field(default=False, serialization_alias="syncStopped")


class MembershipCreate(FrozenStrictCamelModel, frozen=True):
    """A new membership of a role with the source ``manual``."""

    principal_id: uuid.UUID = Field(alias="principalId")
    valid_from: date = Field(alias="validFrom")
    valid_until: date | None = Field(default=None, alias="validUntil")


class MembershipPatch(FrozenStrictCamelModel, frozen=True):
    """A change of the term of a membership."""

    valid_from: date | None = Field(default=None, alias="validFrom")
    valid_until: date | None = Field(default=None, alias="validUntil")


class RepresentsIn(FrozenStrictCamelModel, frozen=True):
    """The voting members that a substitute membership represents (spec 003563)."""

    principal_ids: list[uuid.UUID] = Field(alias="principalIds", default_factory=list)


#: The name of an OIDC group in a list of an OIDC mapping.
GroupName = Annotated[str, StringConstraints(min_length=1, max_length=255)]


class OidcMappingOut(FrozenCamelModel, frozen=True):
    """An OIDC group that gives a role (spec 003704)."""

    id: uuid.UUID
    oidc_group: str = Field(serialization_alias="oidcGroup")
    role_id: uuid.UUID = Field(serialization_alias="roleId")
    role_key: str = Field(serialization_alias="roleKey")
    team_id: uuid.UUID = Field(serialization_alias="teamId")
    team_name: str = Field(serialization_alias="teamName")
    required_groups: list[str] = Field(serialization_alias="requiredGroups")
    excluded_groups: list[str] = Field(serialization_alias="excludedGroups")


class OidcMappingCreate(FrozenStrictCamelModel, frozen=True):
    """A new OIDC mapping."""

    oidc_group: str = Field(alias="oidcGroup", min_length=1, max_length=255)
    role_id: uuid.UUID = Field(alias="roleId")
    required_groups: list[GroupName] = Field(alias="requiredGroups", default_factory=list)
    excluded_groups: list[GroupName] = Field(alias="excludedGroups", default_factory=list)


class OidcMappingPatch(FrozenStrictCamelModel, frozen=True):
    """A change of the two lists of groups of an OIDC mapping (spec 003710)."""

    required_groups: list[GroupName] | None = Field(alias="requiredGroups", default=None)
    excluded_groups: list[GroupName] | None = Field(alias="excludedGroups", default=None)
