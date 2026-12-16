"""The bodies of the team routes (F/collaboration/teams/003074)."""

from __future__ import annotations

from collections.abc import Mapping
from typing import Literal
from uuid import UUID

from pydantic import Field, field_validator

from app.modules.team_pages.tab_schemas import NextMeetingOut
from app.modules.teams.models import (
    DEFAULT_DELEGATION_MAX_PER_DELEGATE,
    DEFAULT_TERM_START_MONTH,
    MAX_DELEGATIONS_PER_DELEGATE,
)
from app.shared.i18n import Lang
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

TeamFeature = Literal["meetings", "substitutes", "board", "info", "calendar"]


class TeamOut(FrozenCamelModel, frozen=True):
    """A team in the list of the page Teams (spec 003527).

    ``parentId`` marks a sub-team. ``isMember``, ``roleKey`` and ``roleName`` tell the
    own role of the caller in the team. ``boardId`` is the board of the team when the
    caller reads it (spec 003418). ``memberCount`` counts the voting members of a team
    with ``meetings`` and each member of another team (spec 003543). ``live`` and
    ``nextMeeting`` are empty while the site feature Sitzungen is off (spec 000757).
    """

    id: UUID
    name: str
    parent_id: UUID | None = Field(default=None, serialization_alias="parentId")
    parent_name: str | None = Field(default=None, serialization_alias="parentName")
    board_id: UUID | None = Field(default=None, serialization_alias="boardId")
    member_count: int = Field(default=0, serialization_alias="memberCount")
    is_member: bool = Field(default=False, serialization_alias="isMember")
    role_key: str | None = Field(default=None, serialization_alias="roleKey")
    role_name: Mapping[str, str] | None = Field(default=None, serialization_alias="roleName")
    live: bool = False
    next_meeting: NextMeetingOut | None = Field(default=None, serialization_alias="nextMeeting")
    logo_url: str | None = Field(default=None, serialization_alias="logoUrl")
    #: The features that are on (spec 003515).
    features: tuple[str, ...] = ()
    is_root: bool = Field(default=False, serialization_alias="isRoot")
    archived: bool = False
    #: The language of the mails and documents of the team (spec 000359).
    default_lang: str = Field(default="de", serialization_alias="defaultLang")
    #: The corporate-design variant of the documents of the team (spec 000359).
    cd_variant_id: UUID | None = Field(default=None, serialization_alias="cdVariantId")


class TeamDetailOut(FrozenCamelModel, frozen=True):
    """A team with its sub-teams. The members come from ``/teams/{id}/members``."""

    team: TeamOut
    sub_teams: tuple[TeamOut, ...] = Field(default=(), serialization_alias="subTeams")


class TeamCreate(FrozenStrictCamelModel, frozen=True):
    """A new team: its name, its parent (null for a team at the top) and its settings."""

    name: str = Field(min_length=1, max_length=120)
    parent_id: UUID | None = Field(default=None, alias="parentId")
    #: The features that are on; null takes ``board`` and ``info`` (spec 003533).
    features: tuple[TeamFeature, ...] | None = None
    default_lang: Lang = Field(default="de", alias="defaultLang")
    cd_variant_id: UUID | None = Field(default=None, alias="cdVariantId")


class TeamPatch(FrozenStrictCamelModel, frozen=True):
    """A change of the settings of a team (spec 003598).

    ``parentId`` null moves the team to the top; ``cdVariantId`` null clears the
    variant. A field that the body does not hold stays.
    """

    name: str | None = Field(default=None, min_length=1, max_length=120)
    parent_id: UUID | None = Field(default=None, alias="parentId")
    #: The features that are on after the change (spec 003569); null keeps them.
    features: tuple[TeamFeature, ...] | None = None
    default_lang: Lang | None = Field(default=None, alias="defaultLang")
    cd_variant_id: UUID | None = Field(default=None, alias="cdVariantId")


class TeamMeetingSettingsOut(FrozenCamelModel, frozen=True):
    """The meeting settings of a team with ``meetings`` on (spec 003598)."""

    #: The role of the team whose one holder signs as the Vorsitz (spec 003381).
    chair_role_id: UUID | None = Field(default=None, serialization_alias="chairRoleId")
    #: The month on whose first day a term (Amtszeit) of the team starts.
    term_start_month: int = Field(
        default=DEFAULT_TERM_START_MONTH, serialization_alias="termStartMonth"
    )
    #: The final protocols of the team appear on the public protocols page.
    protocols_public: bool = Field(default=False, serialization_alias="protocolsPublic")
    #: Admitted guests of a public meeting may vote. A quorum overrides the switch.
    guests_may_vote: bool = Field(default=False, serialization_alias="guestsMayVote")
    allow_vote_delegation: bool = Field(default=False, serialization_alias="allowVoteDelegation")
    #: Lead time in minutes before the meeting start, for a delegation outside the pool.
    #: 0 = until the meeting start.
    delegation_lead_minutes: int = Field(default=0, serialization_alias="delegationLeadMinutes")
    #: Allow a delegation to a person outside the team and its substitutes.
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
    #: The quorum in percent of the eligible voters, from 0 to 100; null: no quorum.
    quorum_percent: int | None = Field(default=None, serialization_alias="quorumPercent")
    #: The least number of present persons for the quorum; null: no least number.
    quorum_min_present: int | None = Field(default=None, serialization_alias="quorumMinPresent")
    #: The quorum of a vote in a Wiederholungssitzung; null: ``quorumPercent`` applies.
    repeat_quorum_percent: int | None = Field(
        default=None, serialization_alias="repeatQuorumPercent"
    )


class TeamMeetingSettingsPatch(FrozenStrictCamelModel, frozen=True):
    """A change of the meeting settings. A field that the body does not hold stays.

    ``chairRoleId`` and the three quorum fields can be cleared to null.
    """

    chair_role_id: UUID | None = Field(default=None, alias="chairRoleId")
    term_start_month: int | None = Field(default=None, alias="termStartMonth", ge=1, le=12)
    protocols_public: bool | None = Field(default=None, alias="protocolsPublic")
    guests_may_vote: bool | None = Field(default=None, alias="guestsMayVote")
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


class TeamPublicPreview(FrozenCamelModel, frozen=True):
    """The counts for the confirm dialog before the protocols of a team go public.

    ``finalCount`` is the number of final protocols that are not held back.
    ``missingCount`` is the part of them without a public version yet. The
    backfill job builds those after the save, and they appear only then.
    """

    final_count: int = Field(serialization_alias="finalCount")
    missing_count: int = Field(serialization_alias="missingCount")


class TeamMailRecipients(FrozenCamelModel, frozen=True):
    """The extra recipients of the protocol mail of a team (spec 000358).

    These addresses receive the final protocols beside the members. The validator
    runs a light plausibility check instead of a full RFC validation.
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
