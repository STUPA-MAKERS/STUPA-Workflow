"""API schemas for the admin/config module.

The JSON uses camelCase. The models also accept the field names. The out models
carry the JSON name in ``serialization_alias``. The field, flow and comparison
definitions come from the ``config_schemas`` models. The branding model is
``admin.branding.Branding``.
"""

from __future__ import annotations

from datetime import datetime
from typing import Any, Literal
from uuid import UUID

from pydantic import Field, field_validator, model_validator

from app.modules.applications.models import (
    DEFAULT_CONFIRM_TTL_HOURS,
    MAX_CONFIRM_TTL_HOURS,
)
from app.modules.auth.models import MAX_SESSION_DAYS
from app.modules.gremien.models import (
    DEFAULT_DELEGATION_MAX_PER_DELEGATE,
    DEFAULT_TERM_START_MONTH,
    MAX_DELEGATIONS_PER_DELEGATE,
)
from app.modules.gremien.role_schemas import ROLE_KEY_PATTERN
from app.modules.livevote.schemas import MeetingKind
from app.modules.meetings.models import MAX_ABSENCE_LIMIT, MAX_LEAD_MINUTES, MAX_PERIOD_DAYS
from app.modules.site_config.branding import (
    DEFAULT_WIKI_URL,
    Branding,
    PublicBranding,
    check_http_url,
)
from app.modules.site_config.cd_logos import LogoSlot, RenderSlot, VendoredLogoName
from app.modules.site_config.features import FeatureSwitches
from app.modules.webhooks.catalog import EVENTS as WEBHOOK_EVENTS
from app.modules.webhooks.catalog import WebhookEventName
from app.shared.config_schemas import ComparisonOffers, FlowGraph, MajorityRule
from app.shared.i18n import I18nMap, Lang
from app.shared.permissions import PERMISSION_CATALOGUE
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

#: A CD-variant key is a slug. It is the stable handle of the variant and never
#: changes after the create.
CD_VARIANT_KEY_PATTERN = r"^[a-z0-9]+(?:-[a-z0-9]+)*$"


def _validate_permissions(perms: list[str] | None) -> list[str] | None:
    """Reject a key that is not in PERMISSION_CATALOGUE, keep the order, drop duplicates.

    Raises:
        ValueError: A key is unknown. Pydantic turns this into a 422.
    """
    if perms is None:
        return None
    catalogue = set(PERMISSION_CATALOGUE)
    unknown = [p for p in perms if p not in catalogue]
    if unknown:
        raise ValueError(f"unknown permission(s): {', '.join(sorted(set(unknown)))}")
    return list(dict.fromkeys(perms))


class CdVariantLogoOut(FrozenCamelModel, frozen=True):
    """One logo of a CD variant. Exactly one of vendoredName / fileName is set."""

    id: UUID
    slot: LogoSlot
    position: int
    vendored_name: str | None = Field(default=None, serialization_alias="vendoredName")
    file_name: str | None = Field(default=None, serialization_alias="fileName")
    mime: str | None = None
    size: int | None = None


class PdfAssetOut(FrozenCamelModel, frozen=True):
    """A graphic of the PDF branding (spec 000891, 000892).

    An upload has its name, sniffed type and size.
    """

    file_name: str | None = Field(default=None, serialization_alias="fileName")
    mime: str | None = None
    size: int | None = None


class CdVariantOut(FrozenCamelModel, frozen=True):
    """A CD variant with its logos, ordered by slot and position."""

    id: UUID
    key: str
    name: str
    logos: list[CdVariantLogoOut] = Field(default_factory=list)


class CdVariantOptionOut(FrozenCamelModel, frozen=True):
    """Slim option for the Gremium dropdown."""

    id: UUID
    key: str
    name: str


class CdVariantCreate(FrozenCamelModel, frozen=True):
    """New CD variant."""

    key: str = Field(min_length=1, max_length=64, pattern=CD_VARIANT_KEY_PATTERN)
    name: str = Field(min_length=1, max_length=200)


class CdVariantUpdate(FrozenCamelModel, frozen=True):
    """Patch of a CD variant. ``key`` is immutable — a different value gives 409."""

    key: str | None = Field(default=None, max_length=64)
    name: str | None = Field(default=None, min_length=1, max_length=200)


class CdVariantLogoVendoredCreate(FrozenCamelModel, frozen=True):
    """Add a logo that the render service ships. No upload and no object storage involved.

    Deprecated: the admin UI offers only the upload. A vendored logo goes to a
    render slot only, because the square slot needs a raster upload.
    """

    slot: RenderSlot
    vendored_name: VendoredLogoName = Field(alias="vendoredName")


class CdVariantLogoReorder(FrozenCamelModel, frozen=True):
    """Full new order of one slot. The list must name every logo of that slot."""

    slot: LogoSlot
    logo_ids: list[UUID] = Field(alias="logoIds")


#: The most signature rows of one Antragsart (spec 003005).
MAX_SIGNATURE_ROWS = 10


class GremiumOut(FrozenCamelModel, frozen=True):
    """A gremium with its delegation, quorum and publication settings."""

    id: UUID
    name: str
    slug: str
    cd_variant_id: UUID | None = Field(default=None, serialization_alias="cdVariantId")
    default_lang: str = Field(serialization_alias="defaultLang")
    allow_vote_delegation: bool = Field(serialization_alias="allowVoteDelegation")
    #: Lead time in minutes before the meeting start, for non-pool delegations.
    #: 0 = until the meeting start.
    delegation_lead_minutes: int = Field(default=0, serialization_alias="delegationLeadMinutes")
    #: Allow delegation to users outside gremium & substitute pool.
    delegation_allow_external: bool = Field(
        default=False, serialization_alias="delegationAllowExternal"
    )
    #: The most delegations that one delegate holds in one meeting.
    delegation_max_per_delegate: int = Field(
        default=DEFAULT_DELEGATION_MAX_PER_DELEGATE,
        serialization_alias="delegationMaxPerDelegate",
    )
    #: An election takes the ballot of a delegation.
    delegation_in_elections: bool = Field(
        default=False, serialization_alias="delegationInElections"
    )
    #: Default quorum as a percentage of the eligible voters, from 0 to 100.
    #: A None value means no quorum.
    quorum_percent: int | None = Field(default=None, serialization_alias="quorumPercent")
    #: The least number of present roster persons for the quorum of a meeting vote.
    #: A None value means no least number.
    quorum_min_present: int | None = Field(default=None, serialization_alias="quorumMinPresent")
    #: The quorum of a vote in a Wiederholungssitzung. None: ``quorumPercent`` applies.
    repeat_quorum_percent: int | None = Field(
        default=None, serialization_alias="repeatQuorumPercent"
    )
    #: Admitted guests of a public meeting may vote. A quorum overrides the switch.
    guests_may_vote: bool = Field(default=False, serialization_alias="guestsMayVote")
    #: The month on whose first day a term (Amtszeit) of the gremium starts.
    term_start_month: int = Field(
        default=DEFAULT_TERM_START_MONTH, serialization_alias="termStartMonth"
    )
    #: The final protocols of the gremium appear on the public protocols page.
    protocols_public: bool = Field(default=False, serialization_alias="protocolsPublic")
    #: The role of the gremium whose one holder signs as the Vorsitz (spec 003381).
    chair_role_id: UUID | None = Field(default=None, serialization_alias="chairRoleId")


class GremiumAdminOut(GremiumOut, frozen=True):
    """A gremium in the admin list (``GET /admin/committees``), with its counts.

    ``memberCount`` is the number of persons with a membership in the gremium.
    ``roleCount`` is the number of gremium roles, the forced roles included. The
    public master-data list (``GET /committees``) does not have these fields.
    """

    member_count: int = Field(default=0, serialization_alias="memberCount")
    role_count: int = Field(default=0, serialization_alias="roleCount")


class GremiumCreate(FrozenCamelModel, frozen=True):
    """New gremium."""

    name: str = Field(min_length=1)
    slug: str = Field(min_length=1)
    cd_variant_id: UUID | None = Field(default=None, alias="cdVariantId")
    default_lang: Lang = Field(default="de", alias="defaultLang")
    allow_vote_delegation: bool = Field(default=False, alias="allowVoteDelegation")
    delegation_lead_minutes: int = Field(
        default=0, alias="delegationLeadMinutes", ge=0, le=60 * 24 * 30
    )
    delegation_allow_external: bool = Field(default=False, alias="delegationAllowExternal")
    delegation_max_per_delegate: int = Field(
        default=DEFAULT_DELEGATION_MAX_PER_DELEGATE,
        alias="delegationMaxPerDelegate",
        ge=1,
        le=MAX_DELEGATIONS_PER_DELEGATE,
    )
    delegation_in_elections: bool = Field(default=False, alias="delegationInElections")
    quorum_percent: int | None = Field(default=None, alias="quorumPercent", ge=0, le=100)
    quorum_min_present: int | None = Field(default=None, alias="quorumMinPresent", ge=1, le=1000)
    repeat_quorum_percent: int | None = Field(
        default=None, alias="repeatQuorumPercent", ge=0, le=100
    )
    guests_may_vote: bool = Field(default=False, alias="guestsMayVote")
    #: Without a value the gremium takes ``termStartMonth`` of the meeting settings.
    term_start_month: int | None = Field(default=None, alias="termStartMonth", ge=1, le=12)
    protocols_public: bool = Field(default=False, alias="protocolsPublic")


class GremiumUpdate(FrozenCamelModel, frozen=True):
    """Partial update of a gremium."""

    name: str | None = None
    slug: str | None = None
    #: Clearable to null: `model_fields_set` separates "not sent" from "set to null".
    cd_variant_id: UUID | None = Field(default=None, alias="cdVariantId")
    default_lang: Lang | None = Field(default=None, alias="defaultLang")
    allow_vote_delegation: bool | None = Field(default=None, alias="allowVoteDelegation")
    delegation_lead_minutes: int | None = Field(
        default=None, alias="delegationLeadMinutes", ge=0, le=60 * 24 * 30
    )
    delegation_allow_external: bool | None = Field(default=None, alias="delegationAllowExternal")
    delegation_max_per_delegate: int | None = Field(
        default=None, alias="delegationMaxPerDelegate", ge=1, le=MAX_DELEGATIONS_PER_DELEGATE
    )
    delegation_in_elections: bool | None = Field(default=None, alias="delegationInElections")
    quorum_percent: int | None = Field(default=None, alias="quorumPercent", ge=0, le=100)
    quorum_min_present: int | None = Field(default=None, alias="quorumMinPresent", ge=1, le=1000)
    repeat_quorum_percent: int | None = Field(
        default=None, alias="repeatQuorumPercent", ge=0, le=100
    )
    guests_may_vote: bool | None = Field(default=None, alias="guestsMayVote")
    term_start_month: int | None = Field(default=None, alias="termStartMonth", ge=1, le=12)
    protocols_public: bool | None = Field(default=None, alias="protocolsPublic")
    #: Clearable to null: a role of this gremium, or no Vorsitz role (spec 003381).
    chair_role_id: UUID | None = Field(default=None, alias="chairRoleId")


class GremiumPublicPreview(FrozenCamelModel, frozen=True):
    """The counts for the confirm dialog before the protocols of a gremium go public.

    ``finalCount`` is the number of final protocols that are not held back.
    ``missingCount`` is the part of them without a public version yet. The
    backfill job builds those after the save, and they appear only then.
    """

    final_count: int = Field(serialization_alias="finalCount")
    missing_count: int = Field(serialization_alias="missingCount")


class GremiumMailRecipients(FrozenCamelModel, frozen=True):
    """Additional protocol recipients of a gremium.

    These addresses receive the finalized protocols in addition to the active
    gremium members. The validator runs a light plausibility check instead of a
    full RFC validation.
    """

    recipients: list[str] = Field(default_factory=list)

    @field_validator("recipients")
    @classmethod
    def _emails_plausible(cls, v: list[str]) -> list[str]:
        cleaned: list[str] = []
        for raw in v:
            addr = raw.strip()
            if not addr:
                continue
            if "@" not in addr[1:-1] or " " in addr:
                raise ValueError(f"not a plausible email address: {addr!r}")
            cleaned.append(addr)
        seen: set[str] = set()
        return [a for a in cleaned if not (a.lower() in seen or seen.add(a.lower()))]


def _check_oidc_group(value: str) -> str:
    """Refuse a group name in the ``vote:`` namespace that the RBAC resolver reserves."""
    if value.startswith("vote:"):
        raise ValueError("the prefix 'vote:' is reserved")
    return value


class _OidcGroupField(FrozenCamelModel, frozen=True):
    """The OIDC group name of a mapping, outside the reserved ``vote:`` namespace."""

    @field_validator("oidc_group", check_fields=False)
    @classmethod
    def _group(cls, value: str | None) -> str | None:
        return None if value is None else _check_oidc_group(value)


class GremiumMembershipMappingOut(FrozenCamelModel, frozen=True):
    """OIDC group → membership in one gremium."""

    id: UUID
    gremium_id: UUID = Field(serialization_alias="gremiumId")
    oidc_group: str = Field(serialization_alias="oidcGroup")


class GremiumMembershipMappingCreate(_OidcGroupField, frozen=True):
    """New OIDC group to gremium membership mapping."""

    oidc_group: str = Field(alias="oidcGroup", min_length=1, max_length=256)
    gremium_id: UUID = Field(alias="gremiumId")


class GremiumMembershipMappingUpdate(_OidcGroupField, frozen=True):
    """Change the group or the gremium of one membership mapping."""

    oidc_group: str | None = Field(default=None, alias="oidcGroup", min_length=1, max_length=256)
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")

    @model_validator(mode="after")
    def _at_least_one(self) -> GremiumMembershipMappingUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field required")
        return self


class GremiumRoleMappingOut(FrozenCamelModel, frozen=True):
    """OIDC group → role in a gremium. ``gremiumId`` is the gremium of the role."""

    id: UUID
    gremium_id: UUID = Field(serialization_alias="gremiumId")
    gremium_role_id: UUID = Field(serialization_alias="gremiumRoleId")
    oidc_group: str = Field(serialization_alias="oidcGroup")


class GremiumRoleMappingCreate(_OidcGroupField, frozen=True):
    """New OIDC group to gremium role mapping."""

    oidc_group: str = Field(alias="oidcGroup", min_length=1, max_length=256)
    gremium_role_id: UUID = Field(alias="gremiumRoleId")


class GremiumRoleMappingUpdate(_OidcGroupField, frozen=True):
    """Change the group or the gremium role of one role mapping."""

    oidc_group: str | None = Field(default=None, alias="oidcGroup", min_length=1, max_length=256)
    gremium_role_id: UUID | None = Field(default=None, alias="gremiumRoleId")

    @model_validator(mode="after")
    def _at_least_one(self) -> GremiumRoleMappingUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field required")
        return self


class SignatureRow(FrozenStrictCamelModel, frozen=True):
    """One signature row of the Antrag PDF (spec 003005).

    Attributes:
        label: The label of the row, for example "Sachlich richtig".
        signer: The caption of the signature line, for example "Finanzreferent:in".
    """

    label: str = Field(min_length=1, max_length=120)
    signer: str = Field(min_length=1, max_length=120)


class ApplicationTypeOut(FrozenCamelModel, frozen=True):
    """An application type."""

    id: UUID
    gremium_id: UUID | None = Field(serialization_alias="gremiumId")
    key: str
    name_i18n: I18nMap = Field(serialization_alias="nameI18n")
    has_budget: bool = Field(serialization_alias="hasBudget")
    signature_rows: list[SignatureRow] = Field(
        default_factory=list[SignatureRow], serialization_alias="signatureRows"
    )
    #: The Antrag needs a file before the submit (spec 001732).
    attachment_required: bool = Field(default=False, serialization_alias="attachmentRequired")
    comparison_offers: dict[Any, Any] | None = Field(serialization_alias="comparisonOffers")
    retention_months: int | None = Field(default=None, serialization_alias="retentionMonths")
    #: The group in step 1 of the apply wizard (spec 001180), ``None`` = no group.
    group_id: UUID | None = Field(default=None, serialization_alias="groupId")
    #: The order inside the group (spec 001183).
    position: int = 0
    active_form_version_id: UUID | None = Field(serialization_alias="activeFormVersionId")
    #: The number of the active form version. ``None`` while no version is active.
    active_form_version: int | None = Field(default=None, serialization_alias="activeFormVersion")
    #: The switch "Öffentlich" of the audience (spec 003450).
    public: bool = True
    #: The teams of the audience, in no order (spec 003450).
    team_ids: list[UUID] = Field(default_factory=list[UUID], serialization_alias="teamIds")


class ApplicationTypeCreate(FrozenCamelModel, frozen=True):
    """New application type."""

    key: str = Field(min_length=1)
    name_i18n: I18nMap = Field(alias="nameI18n")
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    has_budget: bool = Field(default=False, alias="hasBudget")
    signature_rows: list[SignatureRow] = Field(
        default_factory=list[SignatureRow], alias="signatureRows", max_length=MAX_SIGNATURE_ROWS
    )
    attachment_required: bool = Field(default=False, alias="attachmentRequired")
    comparison_offers: ComparisonOffers | None = Field(default=None, alias="comparisonOffers")
    retention_months: int | None = Field(default=None, alias="retentionMonths", ge=1)
    group_id: UUID | None = Field(default=None, alias="groupId")
    #: The audience (spec 003450): a new type is public and has no team.
    public: bool = True
    team_ids: list[UUID] = Field(default_factory=list[UUID], alias="teamIds", max_length=200)


class ApplicationTypeUpdate(FrozenCamelModel, frozen=True):
    """Partial update of an application type."""

    name_i18n: I18nMap | None = Field(default=None, alias="nameI18n")
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    has_budget: bool | None = Field(default=None, alias="hasBudget")
    #: A sent list replaces the rows; an omitted field keeps them.
    signature_rows: list[SignatureRow] | None = Field(
        default=None, alias="signatureRows", max_length=MAX_SIGNATURE_ROWS
    )
    attachment_required: bool | None = Field(default=None, alias="attachmentRequired")
    comparison_offers: ComparisonOffers | None = Field(default=None, alias="comparisonOffers")
    retention_months: int | None = Field(default=None, alias="retentionMonths", ge=1)
    #: A sent null takes the type out of its group. An omitted field keeps the group.
    group_id: UUID | None = Field(default=None, alias="groupId")
    #: The audience (spec 003450). An omitted field keeps the value; a sent list replaces
    #: the teams.
    public: bool | None = None
    team_ids: list[UUID] | None = Field(default=None, alias="teamIds", max_length=200)


class ApplicationTypeGroupOut(FrozenCamelModel, frozen=True):
    """A group of Antragsarten (spec 001180)."""

    id: UUID
    name_i18n: I18nMap = Field(serialization_alias="nameI18n")
    text_i18n: I18nMap = Field(serialization_alias="textI18n")
    position: int


class ApplicationTypeGroupCreate(FrozenStrictCamelModel, frozen=True):
    """A new group of Antragsarten. It goes to the end of the order (spec 001183)."""

    name_i18n: I18nMap = Field(alias="nameI18n")
    text_i18n: I18nMap = Field(default_factory=dict, alias="textI18n")

    @field_validator("name_i18n")
    @classmethod
    def _needs_german_name(cls, value: I18nMap) -> I18nMap:
        """A group needs a German name (spec 001180)."""
        if not value.get("de", "").strip():
            raise ValueError("a group needs a German name")
        return value


class ApplicationTypeGroupUpdate(FrozenStrictCamelModel, frozen=True):
    """Partial update of a group of Antragsarten."""

    name_i18n: I18nMap | None = Field(default=None, alias="nameI18n")
    text_i18n: I18nMap | None = Field(default=None, alias="textI18n")

    @field_validator("name_i18n")
    @classmethod
    def _keeps_german_name(cls, value: I18nMap | None) -> I18nMap | None:
        """A sent name keeps a German name (spec 001180)."""
        if value is not None and not value.get("de", "").strip():
            raise ValueError("a group needs a German name")
        return value


class OrderMove(FrozenStrictCamelModel, frozen=True):
    """Move a group or an Antragsart one place up (-1) or down (+1) (spec 001183)."""

    by: Literal[-1, 1]


class FlowVersionCreate(FrozenCamelModel, frozen=True):
    """Create a new flow version (graph checked via ``validate_flow_graph``)."""

    graph: FlowGraph
    activate: bool = True


class FlowVersionOut(FrozenCamelModel, frozen=True):
    """The single global flow. There are no per-type flows."""

    id: UUID
    version: int
    active: bool


class RoleOut(FrozenCamelModel, frozen=True):
    """A global role with its permissions."""

    id: UUID
    key: str
    label: I18nMap
    permissions: list[str]


class RoleCreate(FrozenCamelModel, frozen=True):
    """New global role."""

    key: str = Field(min_length=1, pattern=ROLE_KEY_PATTERN)
    label: I18nMap = Field(default_factory=dict)
    permissions: list[str] = Field(default_factory=list)

    @field_validator("permissions")
    @classmethod
    def _check_permissions(cls, value: list[str]) -> list[str]:
        return _validate_permissions(value) or []


class RoleUpdate(FrozenCamelModel, frozen=True):
    """Partial update of a global role."""

    label: I18nMap | None = None
    permissions: list[str] | None = None

    @field_validator("permissions")
    @classmethod
    def _check_permissions(cls, value: list[str] | None) -> list[str] | None:
        return _validate_permissions(value)


class RoleAssignmentOut(FrozenCamelModel, frozen=True):
    """A role assignment."""

    id: UUID
    principal_id: UUID = Field(serialization_alias="principalId")
    role_id: UUID = Field(serialization_alias="roleId")
    granted_by: str | None = Field(serialization_alias="grantedBy")


class PrincipalOut(FrozenCamelModel, frozen=True):
    """OIDC principal plus its role assignments (roles/permissions UI)."""

    id: UUID
    sub: str
    email: str | None
    display_name: str | None = Field(serialization_alias="displayName")
    last_login: str | None = Field(serialization_alias="lastLogin")
    active: bool = True
    assignments: list[RoleAssignmentOut]
    #: The OIDC groups as of the last login. They drive the group mappings.
    oidc_groups: list[str] = Field(default_factory=list, serialization_alias="oidcGroups")
    #: Account merge: set when an admin merged this (old) account into another one.
    #: The account is then a locked reference and shows "merged into <name>".
    merged_into_id: UUID | None = Field(default=None, serialization_alias="mergedIntoId")
    merged_into_name: str | None = Field(default=None, serialization_alias="mergedIntoName")
    merged_at: str | None = Field(default=None, serialization_alias="mergedAt")
    #: Revoke rights: true when the person has something that "Rechte entziehen"
    #: can take away: an OIDC group, a gremium membership, a role assignment other than
    #: the implicit `member`, a pool entry or a delegation in a planned or live meeting.
    has_access: bool = Field(default=False, serialization_alias="hasAccess")


#: Account merge (``admin/principal_merge.py``). The areas of the preview and the result,
#: in display order. Each area counts the rows that the merge rewrites to the new account,
#: the duplicate rows that it combines (drops, because the new account has the same row),
#: and the rows that it removes (sessions, tokens, derived memberships, the feed token).
MergeArea = Literal[
    "applications",
    "versions",
    "timeline",
    "comments",
    "votes",
    "delegations",
    "substitutes",
    "attendance",
    "meetings",
    "budget",
    "config",
    "notifications",
    "roles",
    "privacy",
    "backups",
    "sessions",
    "memberships",
    "calendar",
    "todos",
]

#: A real conflict blocks the merge. Each kind names a rule that the merged data would
#: break:
#: - ``ballot_same_vote``: both accounts voted in the same vote (open or secret).
#: - ``delegation_same_meeting``: both accounts delegated their seat in the same meeting.
#: - ``delegation_vote_twice``: both accounts received a vote transfer in the same meeting.
#: - ``delegation_chain``: one account delegated to the other, or is delegator while the
#:   other is delegate, in the same meeting.
#: - ``attendance_differs``: both accounts have a different attendance in the same meeting.
#: - ``erasure_open``: an erasure request for one of the accounts is still open.
MergeConflictKind = Literal[
    "ballot_same_vote",
    "delegation_same_meeting",
    "delegation_vote_twice",
    "delegation_chain",
    "attendance_differs",
    "erasure_open",
]


class PrincipalMergeIn(FrozenCamelModel, frozen=True):
    """Body of ``POST /admin/principals/{id}/merge``: the account that stays."""

    target_id: UUID = Field(alias="targetId")


class MergePrincipalOut(FrozenCamelModel, frozen=True):
    """One side of a merge: the old account (source) or the account that stays."""

    id: UUID
    display_name: str | None = Field(serialization_alias="displayName")
    email: str | None
    last_login: str | None = Field(serialization_alias="lastLogin")


class MergeAreaOut(FrozenCamelModel, frozen=True):
    """The counts of one area of a merge."""

    area: MergeArea
    rewritten: int = 0
    combined: int = 0
    removed: int = 0


class MergeConflictOut(FrozenCamelModel, frozen=True):
    """One real conflict. ``label`` names the vote or the meeting, never an id."""

    kind: MergeConflictKind
    label: str | None = None


class MergePermissionOut(FrozenCamelModel, frozen=True):
    """A right of the old account that the target lacks.

    ``key`` is a permission key, or ``admin`` for the admin role (every right).
    ``gremium`` names the gremium of a gremium permission, else null.
    """

    key: str
    gremium: str | None = None


class MergePreviewOut(FrozenCamelModel, frozen=True):
    """``GET /admin/principals/{id}/merge-preview``: what a merge would do."""

    source: MergePrincipalOut
    target: MergePrincipalOut
    areas: list[MergeAreaOut]
    conflicts: list[MergeConflictOut]
    #: The rights of the old account that the target lacks. The merge moves no right,
    #: but it moves ownership, so these block it unless the admin holds them all.
    extra_permissions: list[MergePermissionOut] = Field(
        default_factory=list, serialization_alias="extraPermissions"
    )
    actor_holds_extra: bool = Field(default=True, serialization_alias="actorHoldsExtra")
    can_merge: bool = Field(serialization_alias="canMerge")


class MergeResultOut(FrozenCamelModel, frozen=True):
    """``POST /admin/principals/{id}/merge``: what the merge did."""

    source: MergePrincipalOut
    target: MergePrincipalOut
    areas: list[MergeAreaOut]
    merged_at: str = Field(serialization_alias="mergedAt")


class RevokePrincipalOut(FrozenCamelModel, frozen=True):
    """The person of a revoke: the header of the dialog."""

    id: UUID
    display_name: str | None = Field(serialization_alias="displayName")
    email: str | None
    last_login: str | None = Field(serialization_alias="lastLogin")
    active: bool = True


class RevokeMembershipOut(FrozenCamelModel, frozen=True):
    """The derived membership in one Gremium and the SSO groups that cause it."""

    role_key: str = Field(serialization_alias="roleKey")
    role_label: dict[str, str] = Field(serialization_alias="roleLabel")
    groups: list[str]


class RevokeAssignmentOut(FrozenCamelModel, frozen=True):
    """A global role assignment."""

    id: UUID
    role_id: UUID = Field(serialization_alias="roleId")
    role_key: str = Field(serialization_alias="roleKey")
    role_label: dict[str, str] = Field(serialization_alias="roleLabel")
    #: The name of the account that granted it, or ``bootstrap``. Never a ``sub``:
    #: an unknown or nameless grantor gives None.
    granted_by: str | None = Field(serialization_alias="grantedBy")
    #: The bootstrap `admin` of a person who is still a configured bootstrap admin:
    #: the startup sweep or the next login grants it again.
    returns_automatically: bool = Field(default=False, serialization_alias="returnsAutomatically")


class RevokePoolEntryOut(FrozenCamelModel, frozen=True):
    """A pool entry of the person in one Gremium.

    ``asSubstitute`` true: the person substitutes for ``memberName`` (null with
    ``gremiumWide``: for every member). False: the person is the member and
    ``substituteName`` substitutes for them.
    """

    id: UUID
    as_substitute: bool = Field(serialization_alias="asSubstitute")
    gremium_wide: bool = Field(serialization_alias="gremiumWide")
    member_name: str | None = Field(serialization_alias="memberName")
    substitute_name: str | None = Field(serialization_alias="substituteName")


class RevokeDelegationOut(FrozenCamelModel, frozen=True):
    """A delegation of the person in a planned or a live meeting."""

    id: UUID
    meeting_id: UUID = Field(serialization_alias="meetingId")
    meeting_title: str = Field(serialization_alias="meetingTitle")
    meeting_date: str | None = Field(serialization_alias="meetingDate")
    #: True: the person delegated; false: the person is the delegate.
    as_delegator: bool = Field(serialization_alias="asDelegator")
    other_name: str | None = Field(serialization_alias="otherName")
    voting: bool


class RevokeGremiumOut(FrozenCamelModel, frozen=True):
    """Everything that ties the person to one Gremium. A revoke clears all of it."""

    gremium_id: UUID = Field(serialization_alias="gremiumId")
    name: str
    membership: RevokeMembershipOut | None = None
    #: Every SSO group of the person that leads into this Gremium. A revoke removes them.
    groups: list[str] = Field(default_factory=list)
    pool_entries: list[RevokePoolEntryOut] = Field(
        default_factory=list, serialization_alias="poolEntries"
    )
    #: Delegations in meetings that have not started. A revoke revokes them.
    planned_delegations: list[RevokeDelegationOut] = Field(
        default_factory=list, serialization_alias="plannedDelegations"
    )
    #: Delegations in live meetings. A revoke keeps them until the meeting ends.
    live_delegations: list[RevokeDelegationOut] = Field(
        default_factory=list, serialization_alias="liveDelegations"
    )
    #: Open votes of the Gremium that still wait for a ballot of the person.
    open_tasks: int = Field(default=0, serialization_alias="openTasks")


class RevokeGlobalRoleOut(FrozenCamelModel, frozen=True):
    """A global role of the person and its origin (SSO groups, manual assignments)."""

    role_id: UUID = Field(serialization_alias="roleId")
    role_key: str = Field(serialization_alias="roleKey")
    role_label: dict[str, str] = Field(serialization_alias="roleLabel")
    groups: list[str] = Field(default_factory=list)
    assignments: list[RevokeAssignmentOut] = Field(default_factory=list)


class RevokeGroupOut(FrozenCamelModel, frozen=True):
    """One SSO group of the person and every entry of the preview it leads to."""

    group: str
    gremium_ids: list[UUID] = Field(serialization_alias="gremiumIds")
    global_role_ids: list[UUID] = Field(serialization_alias="globalRoleIds")


class RevokePreviewOut(FrozenCamelModel, frozen=True):
    """``GET /admin/principals/{id}/revoke-preview``: what the person has, per Gremium.

    The preview groups everything by Gremium, then by global role. Each SSO group
    lists every Gremium and global role it leads to, so the dialog can select the
    co-affected entries.
    """

    principal: RevokePrincipalOut
    gremien: list[RevokeGremiumOut]
    global_roles: list[RevokeGlobalRoleOut] = Field(serialization_alias="globalRoles")
    groups: list[RevokeGroupOut]
    #: The own account: the revoke refuses it (409 ``revoke_own_account``).
    is_self: bool = Field(serialization_alias="isSelf")


class PrincipalRevokeIn(FrozenStrictCamelModel, frozen=True):
    """Body of ``POST /admin/principals/{id}/revoke``."""

    gremium_ids: list[UUID] = Field(default_factory=list, alias="gremiumIds", max_length=500)
    global_role_ids: list[UUID] = Field(default_factory=list, alias="globalRoleIds", max_length=500)
    deactivate: bool = False


class RevokeResultOut(FrozenCamelModel, frozen=True):
    """``POST /admin/principals/{id}/revoke``: what the revoke did."""

    gremium_ids: list[UUID] = Field(serialization_alias="gremiumIds")
    global_role_ids: list[UUID] = Field(serialization_alias="globalRoleIds")
    removed_groups: list[str] = Field(serialization_alias="removedGroups")
    deleted_assignments: int = Field(serialization_alias="deletedAssignments")
    deleted_pool_entries: int = Field(serialization_alias="deletedPoolEntries")
    revoked_delegations: int = Field(serialization_alias="revokedDelegations")
    kept_live_delegations: int = Field(serialization_alias="keptLiveDelegations")
    deactivated: bool


class PrincipalUpdate(FrozenCamelModel, frozen=True):
    """Body of ``PATCH /admin/principals/{id}``: activate or deactivate a user."""

    active: bool


class GroupMappingOut(FrozenCamelModel, frozen=True):
    """OIDC group → global role. A global role has no gremium scope."""

    id: UUID
    oidc_group: str = Field(serialization_alias="oidcGroup")
    role_id: UUID = Field(serialization_alias="roleId")


class GroupMappingCreate(_OidcGroupField, frozen=True):
    """New OIDC group to global role mapping."""

    oidc_group: str = Field(alias="oidcGroup", min_length=1, max_length=256)
    role_id: UUID = Field(alias="roleId")


class GroupMappingUpdate(_OidcGroupField, frozen=True):
    """Partial update of a group mapping."""

    oidc_group: str | None = Field(default=None, alias="oidcGroup", min_length=1, max_length=256)
    role_id: UUID | None = Field(default=None, alias="roleId")


class WebhookSubscription(FrozenCamelModel, frozen=True):
    """One subscribed event of a webhook and the fields of its ``data`` object.

    The event comes from the catalog (spec 002411). A field that the
    event does not have gives 422 (spec 002412).
    """

    event: WebhookEventName
    fields: list[str] = Field(default_factory=list)

    @model_validator(mode="after")
    def _known_fields(self) -> WebhookSubscription:
        unknown = sorted(set(self.fields) - WEBHOOK_EVENTS[self.event].field_keys)
        if unknown:
            raise ValueError(f"event {self.event} has no field(s) {', '.join(unknown)}")
        if len(set(self.fields)) != len(self.fields):
            raise ValueError("a field is listed twice")
        return self


def _one_per_event(subs: list[WebhookSubscription] | None) -> list[WebhookSubscription] | None:
    """Refuse a second subscription of the same event."""
    if subs is not None and len({s.event for s in subs}) != len(subs):
        raise ValueError("an event is subscribed twice")
    return subs


def _http(v: str | None) -> str | None:
    if v is not None and not v.lower().startswith(("http://", "https://")):
        raise ValueError("webhook url must be http(s)")
    return v


class WebhookOut(FrozenCamelModel, frozen=True):
    """A webhook with its event subscriptions and filters."""

    id: UUID
    name: str
    url: str
    active: bool
    subscriptions: list[WebhookSubscription] = Field(default_factory=list)
    gremium_ids: list[UUID] = Field(default_factory=list, alias="gremiumIds")
    type_ids: list[UUID] = Field(default_factory=list, alias="typeIds")
    state_keys: list[str] = Field(default_factory=list, alias="stateKeys")


class WebhookCreate(FrozenCamelModel, frozen=True):
    """New webhook. The model ignores an empty ``id`` from the frontend."""

    name: str = Field(min_length=1)
    url: str = Field(min_length=1)
    active: bool = True
    subscriptions: list[WebhookSubscription] = Field(default_factory=list)
    gremium_ids: list[UUID] = Field(default_factory=list, alias="gremiumIds")
    type_ids: list[UUID] = Field(default_factory=list, alias="typeIds")
    state_keys: list[str] = Field(default_factory=list, alias="stateKeys")

    @field_validator("url")
    @classmethod
    def _http_url(cls, v: str) -> str:
        _http(v)
        return v

    @field_validator("subscriptions")
    @classmethod
    def _subscriptions(cls, v: list[WebhookSubscription]) -> list[WebhookSubscription]:
        _one_per_event(v)
        return v


class WebhookUpdate(FrozenCamelModel, frozen=True):
    """Partial update of a webhook. A list that is given replaces the stored one."""

    name: str | None = None
    url: str | None = None
    active: bool | None = None
    subscriptions: list[WebhookSubscription] | None = None
    gremium_ids: list[UUID] | None = Field(default=None, alias="gremiumIds")
    type_ids: list[UUID] | None = Field(default=None, alias="typeIds")
    state_keys: list[str] | None = Field(default=None, alias="stateKeys")

    @field_validator("url")
    @classmethod
    def _http_url(cls, v: str | None) -> str | None:
        return _http(v)

    @field_validator("subscriptions")
    @classmethod
    def _subscriptions(
        cls, v: list[WebhookSubscription] | None
    ) -> list[WebhookSubscription] | None:
        return _one_per_event(v)


class WebhookCatalogField(FrozenCamelModel, frozen=True):
    """One field of a catalog event, with its example value for the preview."""

    key: str
    personal: bool
    example: Any = None


class WebhookCatalogEvent(FrozenCamelModel, frozen=True):
    """One event of the webhook catalog (spec 002411)."""

    name: str
    group: str
    id_keys: list[str] = Field(alias="idKeys")
    fields: list[WebhookCatalogField]


class WebhookTestOut(FrozenCamelModel, frozen=True):
    """The test delivery that was queued (spec 002416)."""

    delivery_id: UUID = Field(alias="deliveryId")


class WebhookDeliveryStatusOut(FrozenCamelModel, frozen=True):
    """Diagnostic view of the latest delivery state per webhook.

    The model exposes no resolved IP or host topology and no response body. It
    holds the status class, the HTTP status code if there is one, and the
    attempt count. An operator can diagnose a mistyped or internal webhook
    without a leak of network details. ``last_state`` is condensed to
    ``pending``, ``sent`` or ``dead``.
    """

    webhook_id: UUID = Field(serialization_alias="webhookId")
    last_state: str = Field(serialization_alias="lastState")
    reason_class: str = Field(serialization_alias="reasonClass")
    response_code: int | None = Field(default=None, serialization_alias="responseCode")
    attempts: int = 0
    last_at: str | None = Field(default=None, serialization_alias="lastAt")


class SiteConfigOut(FrozenCamelModel, frozen=True):
    """The active branding config and its version (0 without one)."""

    version: int
    branding: Branding


class AttachmentLimitsOut(FrozenCamelModel, frozen=True):
    """Upload limits of the wizard, for the text below the drop zone.

    ``maxFileBytes`` is the cap of one file. ``maxDraftFiles`` and
    ``maxDraftBytes`` are the caps of all draft files of one draft token. The
    server checks all three on each upload; the values only tell the applicant
    the rules before a file is refused.
    """

    max_file_bytes: int = Field(serialization_alias="maxFileBytes")
    max_draft_files: int = Field(serialization_alias="maxDraftFiles")
    max_draft_bytes: int = Field(serialization_alias="maxDraftBytes")


class PublicHelpOut(FrozenCamelModel, frozen=True):
    """The public part of the help settings: the handbook and the report address."""

    wiki_url: str = Field(serialization_alias="wikiUrl")
    report_url: str = Field(default="", serialization_alias="reportUrl")


class LinkHostsSettings(FrozenStrictCamelModel, frozen=True):
    """The admin page "Link-Hosts" (``GET``/``PUT /admin/link-hosts``, spec 003394).

    Each entry is a host name, such as ``example.org``, or a host name after ``*.``. The
    service refuses another entry with 422 ``link_host_invalid``.
    """

    hosts: list[str] = Field(default_factory=list, max_length=200)

    @field_validator("hosts")
    @classmethod
    def _short(cls, v: list[str]) -> list[str]:
        if any(len(entry) > 260 for entry in v):
            raise ValueError("an entry has at most 260 characters")
        return v


class HelpPageSettings(FrozenStrictCamelModel, frozen=True):
    """The admin page "Hilfe" (``GET``/``PUT /admin/help``).

    ``wikiUrl`` takes http(s) only. ``reportUrl`` is the address of "Problem melden"
    (spec 003280); the service refuses a value that is not empty, http(s) or
    ``mailto:`` with 422 ``help_report_url_invalid``.
    """

    wiki_url: str = Field(default=DEFAULT_WIKI_URL, alias="wikiUrl", max_length=2048)
    report_url: str = Field(default="", alias="reportUrl", max_length=2048)

    @field_validator("wiki_url")
    @classmethod
    def _http_only(cls, v: str) -> str:
        return check_http_url(v)


class PublicSiteConfigOut(FrozenCamelModel, frozen=True):
    """Public (auth-free) active branding config for frontend rendering.

    ``confirmTtlHours`` is the time a guest has to confirm the email. The
    confirmation page of the wizard shows it. ``linkTtlDays`` is the lifetime of a
    new magic link in days; null means that the link does not expire. The
    confirmation page and the status page show it. ``attachmentLimits`` holds the
    upload limits of the wizard. ``help`` holds the public part of the help settings;
    ``branding`` omits it. ``features`` names the state of
    each feature, so the public pages follow the switches without a session.
    """

    version: int
    branding: PublicBranding
    confirm_ttl_hours: int = Field(
        default=DEFAULT_CONFIRM_TTL_HOURS, serialization_alias="confirmTtlHours"
    )
    link_ttl_days: int | None = Field(default=None, serialization_alias="linkTtlDays")
    attachment_limits: AttachmentLimitsOut | None = Field(
        default=None, serialization_alias="attachmentLimits"
    )
    help: PublicHelpOut | None = None
    #: The features that are on. A feature that needs a feature that is off reads as off.
    features: FeatureSwitches = Field(default_factory=FeatureSwitches)
    #: The page "Link-Hosts" has at least one entry, so the kind `Web-Link` shows
    #: (spec 003394). The entries themselves stay out.
    web_links: bool = Field(default=False, serialization_alias="webLinks")


#: The API caps the link lifetime at ten years. A larger value adds nothing, and a
#: far-future expiry can overflow the datetime arithmetic.
MAX_LINK_TTL_DAYS = 3650


class LoginSettingsOut(FrozenCamelModel, frozen=True):
    """Lifetimes of an OIDC login in days after the last use (browser and app)."""

    web_session_days: int = Field(serialization_alias="webSessionDays")
    pwa_session_days: int = Field(serialization_alias="pwaSessionDays")
    updated_at: datetime | None = Field(default=None, serialization_alias="updatedAt")
    updated_by: str | None = Field(default=None, serialization_alias="updatedBy")


class LoginSettingsUpdate(FrozenStrictCamelModel, frozen=True):
    """Full replacement of both lifetimes, each 1 to 400 days."""

    web_session_days: int = Field(alias="webSessionDays", ge=1, le=MAX_SESSION_DAYS)
    pwa_session_days: int = Field(alias="pwaSessionDays", ge=1, le=MAX_SESSION_DAYS)


class GuestSettingsOut(FrozenCamelModel, frozen=True):
    """Settings for applications without an account.

    ``linkTtlDays`` null means: a new magic link has no expiry.
    """

    confirm_ttl_hours: int = Field(serialization_alias="confirmTtlHours")
    link_ttl_days: int | None = Field(serialization_alias="linkTtlDays")
    updated_at: datetime | None = Field(default=None, serialization_alias="updatedAt")
    updated_by: str | None = Field(default=None, serialization_alias="updatedBy")


class MeetingSettingsOut(FrozenCamelModel, frozen=True):
    """The earliest open of meetings, in minutes before the planned start."""

    open_lead_minutes: int = Field(serialization_alias="openLeadMinutes")
    updated_at: datetime | None = Field(default=None, serialization_alias="updatedAt")
    updated_by: str | None = Field(default=None, serialization_alias="updatedBy")


class MeetingSettingsUpdate(FrozenStrictCamelModel, frozen=True):
    """Full replacement of the meeting settings."""

    open_lead_minutes: int = Field(alias="openLeadMinutes", ge=0, le=MAX_LEAD_MINUTES)


class GremiumDefaults(FrozenStrictCamelModel, frozen=True):
    """The values that the form of a new Gremium starts with.

    ``GET`` and ``PUT /admin/gremium-defaults`` read and replace them. A change
    touches no Gremium that exists. The two quorum values can be null.
    """

    quorum_percent: int | None = Field(alias="quorumPercent", ge=0, le=100)
    repeat_quorum_percent: int | None = Field(alias="repeatQuorumPercent", ge=0, le=100)
    guests_may_vote: bool = Field(alias="guestsMayVote")
    allow_vote_delegation: bool = Field(alias="allowVoteDelegation")
    delegation_lead_minutes: int = Field(alias="delegationLeadMinutes", ge=0, le=MAX_LEAD_MINUTES)
    delegation_max_per_delegate: int = Field(
        alias="delegationMaxPerDelegate", ge=1, le=MAX_DELEGATIONS_PER_DELEGATE
    )


class MeetingPeriods(FrozenStrictCamelModel, frozen=True):
    """The periods of the Geschäftsordnung (spec 000917).

    ``GET`` and ``PUT /admin/meeting-periods`` read and replace them. The days count
    calendar days. ``termStartMonth`` is the month (1 to 12) on whose first day a term
    starts; it is only the start value of a new Gremium, because each Gremium has its
    own (spec 000948). The two invitation periods, ``lateExcuseDays``
    and ``circularMinDays`` are 1 day or more, because a period of 0 days is no period
    (spec 000942). The rules of the statute (spec 003285): ``planVoteRule`` and
    ``circularVoteRule`` are majorities of a vote, ``guestsWatchWithQuorum`` lets guests
    of a Gremium with a quorum only watch, and ``attendanceKinds`` holds at least one
    meeting kind.
    """

    invite_days_ordinary: int = Field(alias="inviteDaysOrdinary", ge=1, le=MAX_PERIOD_DAYS)
    invite_days_extraordinary: int = Field(
        alias="inviteDaysExtraordinary", ge=1, le=MAX_PERIOD_DAYS
    )
    late_excuse_days: int = Field(alias="lateExcuseDays", ge=1, le=MAX_PERIOD_DAYS)
    absence_limit: int = Field(alias="absenceLimit", ge=1, le=MAX_ABSENCE_LIMIT)
    circular_min_days: int = Field(alias="circularMinDays", ge=1, le=MAX_PERIOD_DAYS)
    term_start_month: int = Field(alias="termStartMonth", ge=1, le=12)
    #: The rules of the statute (spec 003285).
    plan_vote_rule: MajorityRule = Field(alias="planVoteRule")
    circular_vote_rule: MajorityRule = Field(alias="circularVoteRule")
    guests_watch_with_quorum: bool = Field(alias="guestsWatchWithQuorum")
    attendance_kinds: list[MeetingKind] = Field(alias="attendanceKinds", min_length=1, max_length=4)

    @field_validator("attendance_kinds")
    @classmethod
    def _distinct_kinds(cls, value: list[MeetingKind]) -> list[MeetingKind]:
        """Refuse a meeting kind that stands twice."""
        if len(set(value)) != len(value):
            raise ValueError("each meeting kind stands once")
        return value


class GuestSettingsUpdate(FrozenStrictCamelModel, frozen=True):
    """Full replacement of the guest settings. Send ``linkTtlDays: null`` for no expiry."""

    confirm_ttl_hours: int = Field(alias="confirmTtlHours", ge=1, le=MAX_CONFIRM_TTL_HOURS)
    link_ttl_days: int | None = Field(alias="linkTtlDays", ge=1, le=MAX_LINK_TTL_DAYS)
