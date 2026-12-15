"""Tables of the committees: ``gremium``, its roles, its memberships and the OIDC group mappings."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    join,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, column_property, mapped_column

from app.db import Base, CreatedAtMixin, UUIDPkMixin
from app.modules.teams.models import (
    DEFAULT_DELEGATION_MAX_PER_DELEGATE,
    DEFAULT_TERM_START_MONTH,
    GREMIUM_FEATURES,
    MAX_DELEGATIONS_PER_DELEGATE,
    Team,
    TeamMeetingSettings,
)

__all__ = [
    "DEFAULT_DELEGATION_MAX_PER_DELEGATE",
    "DEFAULT_TERM_START_MONTH",
    "MAX_DELEGATIONS_PER_DELEGATE",
    "DelegationSubstitute",
    "Gremium",
    "GremiumInfo",
    "GremiumMembership",
    "GremiumMembershipMapping",
    "GremiumOld",
    "GremiumRole",
    "GremiumRoleMapping",
]

_TEAM = Team.__table__
_SETTINGS = TeamMeetingSettings.__table__


class Gremium(Base):
    """A team with the settings of the feature ``meetings``, read through one class.

    The class reads the join of ``team`` and ``team_meeting_settings``, so the code that
    knew a Gremium keeps its reads until the frontend works on teams (spec 003513). The
    code writes only through ``Team`` and ``TeamMeetingSettings``; a test inserts through
    this class, which writes both rows. ``session.get`` answers None for a team without
    the settings.
    """

    __table__ = join(_TEAM, _SETTINGS, _TEAM.c.id == _SETTINGS.c.team_id)

    id = column_property(_TEAM.c.id, _SETTINGS.c.team_id)
    created_at: Mapped[datetime]
    name: Mapped[str]
    slug: Mapped[str]
    is_root: Mapped[bool]
    features: Mapped[list[str]]
    chair_role_id: Mapped[uuid.UUID | None]
    default_lang: Mapped[str]
    cd_variant_id: Mapped[uuid.UUID | None]
    archived_at: Mapped[datetime | None]
    parent_id: Mapped[uuid.UUID | None]
    allow_vote_delegation: Mapped[bool]
    delegation_lead_minutes: Mapped[int]
    delegation_allow_external: Mapped[bool]
    delegation_max_per_delegate: Mapped[int]
    delegation_in_elections: Mapped[bool]
    quorum_percent: Mapped[int | None]
    quorum_min_present: Mapped[int | None]
    repeat_quorum_percent: Mapped[int | None]
    term_start_month: Mapped[int]
    guests_may_vote: Mapped[bool]
    protocols_public: Mapped[bool]
    protocol_recipients: Mapped[list[str]]

    def __init__(self, **kw: object) -> None:
        """Give a new row the features of a former Gremium unless the caller names them."""
        kw.setdefault("features", list(GREMIUM_FEATURES))
        super().__init__(**kw)


class GremiumOld(UUIDPkMixin, CreatedAtMixin, Base):
    """The frozen table ``gremium`` of the old model, kept for the downgrade (spec 003564).

    No code reads or writes it; ``team`` and ``team_meeting_settings`` hold its data.
    """

    __tablename__ = "gremium"

    name: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text, unique=True)
    #: Corporate design of the rendered documents. NULL = no variant, so the
    #: render path falls back to the renderer default. The FK is RESTRICT: a variant
    #: that a gremium still references cannot be deleted (the service answers 409).
    cd_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cd_variant.id", ondelete="RESTRICT"), nullable=True
    )
    default_lang: Mapped[str] = mapped_column(Text, server_default="de")
    #: Vote delegation allowed in this gremium (per gremium, not per assignment).
    allow_vote_delegation: Mapped[bool] = mapped_column(Boolean, server_default="false")
    #: Lead time in minutes before the meeting start. A non-pool delegation must
    #: be set up before this lead time. 0 = until the meeting start.
    delegation_lead_minutes: Mapped[int] = mapped_column(Integer, server_default="0")
    #: Allow delegation to users outside gremium & substitute pool.
    delegation_allow_external: Mapped[bool] = mapped_column(Boolean, server_default="false")
    #: The most delegations that one delegate holds in one meeting. A pool seat does
    #: not count.
    delegation_max_per_delegate: Mapped[int] = mapped_column(
        Integer,
        server_default=str(DEFAULT_DELEGATION_MAX_PER_DELEGATE),
        default=DEFAULT_DELEGATION_MAX_PER_DELEGATE,
    )
    #: An election takes the ballot of a delegation. Off: an election refuses it.
    delegation_in_elections: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False
    )
    #: Default quorum for the votes of this gremium. It is the percentage of
    #: eligible voters that must take part, from 0 to 100. NULL = no default.
    quorum_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The least number of present roster persons for the quorum of a meeting vote.
    #: NULL = no least number, only the percent counts.
    quorum_min_present: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The quorum of a vote in a Wiederholungssitzung (meeting kind ``repeat``), in
    #: percent. NULL = such a vote uses ``quorum_percent``.
    repeat_quorum_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The month on whose first day a term (Amtszeit) of this Gremium starts, 1 to 12.
    #: A new Gremium takes the value of the meeting settings (spec 000948).
    term_start_month: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_TERM_START_MONTH), default=DEFAULT_TERM_START_MONTH
    )
    #: Admitted guests of a public meeting may vote. Off: guests only watch. A Gremium
    #: with a quorum never lets guests vote, whatever this switch says.
    guests_may_vote: Mapped[bool] = mapped_column(Boolean, server_default="false")
    #: The final protocols of this gremium appear without login on the public
    #: protocols page, as the public version only. Off by default.
    protocols_public: Mapped[bool] = mapped_column(Boolean, server_default="false")
    #: Extra addresses that get the final protocol in addition to the members.
    protocol_recipients: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    #: The role of this Gremium whose one holder signs as the Vorsitz (spec 003381).
    #: NULL = no Vorsitz role. The delete of the role clears it.
    chair_role_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "team_role.id",
            ondelete="SET NULL",
            use_alter=True,
            name="fk_gremium_chair_role_id_gremium_role",
        ),
        nullable=True,
    )

    __table_args__ = (
        CheckConstraint(
            f"delegation_max_per_delegate BETWEEN 1 AND {MAX_DELEGATIONS_PER_DELEGATE}",
            name="delegation_max_per_delegate",
        ),
    )


class GremiumRole(UUIDPkMixin, Base):
    """Gremium-specific role.

    Each gremium maintains its own role set, separate from the global roles
    (``role``). `GremiumRoleMapping` maps an OIDC group to a role.
    `GremiumMembership` holds the derived membership.
    """

    __tablename__ = "gremium_role"

    gremium_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gremium.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(Text)
    name_i18n: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    #: Granular meeting-domain permissions of this role, as a list of keys:
    #: session.manage, vote.manage, vote.cast, protocol.write, protocol.finalize,
    #: todo.write, todo.configure, info.write.
    permissions: Mapped[list[str]] = mapped_column(JSONB, server_default="[]")

    __table_args__ = (UniqueConstraint("gremium_id", "key", name="uq_gremium_role_gremium_key"),)


class GremiumMembership(UUIDPkMixin, Base):
    """Membership of a principal in a gremium, derived from the OIDC groups.

    ``membership_sync`` is the only writer. It derives the rows from
    ``principal.oidc_groups``, ``GremiumMembershipMapping`` and
    ``GremiumRoleMapping``. A membership has no term: a row exists while the
    OIDC groups make the principal a member, and the sync deletes it when they
    stop. The unique constraint keeps one row, and so one role, per
    (principal, gremium) pair. It closes the TOCTOU gap of parallel inserts.
    """

    __tablename__ = "gremium_membership"

    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("principal.id", ondelete="CASCADE"))
    gremium_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gremium.id", ondelete="CASCADE"))
    gremium_role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gremium_role.id", ondelete="RESTRICT")
    )

    __table_args__ = (
        Index("ix_gremium_membership_principal", "principal_id"),
        Index("ix_gremium_membership_gremium", "gremium_id"),
        UniqueConstraint(
            "principal_id", "gremium_id", name="uq_gremium_membership_principal_gremium"
        ),
    )


class GremiumMembershipMapping(UUIDPkMixin, Base):
    """Map an OIDC group to the membership in one gremium.

    The IdP is the only source of gremium membership. A principal whose
    ``oidc_groups`` contain ``oidc_group`` is a member of the gremium. The role in
    the gremium comes from ``GremiumRoleMapping``, or else it is the forced role
    ``member``. ``membership_sync`` writes the ``gremium_membership`` rows.
    """

    __tablename__ = "gremium_membership_mapping"

    gremium_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gremium.id", ondelete="CASCADE"))
    oidc_group: Mapped[str] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint(
            "gremium_id", "oidc_group", name="uq_gremium_membership_mapping_gremium_group"
        ),
        Index("ix_gremium_membership_mapping_oidc_group", "oidc_group"),
    )


class GremiumRoleMapping(UUIDPkMixin, Base):
    """Map an OIDC group to a role in a gremium.

    The mapping gives the role only to a principal who is a member of the gremium
    through ``GremiumMembershipMapping``. It never makes a principal a member.
    """

    __tablename__ = "gremium_role_mapping"

    gremium_role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gremium_role.id", ondelete="RESTRICT")
    )
    oidc_group: Mapped[str] = mapped_column(Text)

    __table_args__ = (
        UniqueConstraint(
            "gremium_role_id", "oidc_group", name="uq_gremium_role_mapping_role_group"
        ),
        Index("ix_gremium_role_mapping_oidc_group", "oidc_group"),
    )


class DelegationSubstitute(UUIDPkMixin, CreatedAtMixin, Base):
    """Pool entry that lets a substitute represent a member.

    The substitute acts without the lead-time deadline. A NULL
    `member_principal_id` lets the substitute represent every member.

    A partial unique index deduplicates the gremium-wide entries, because `UniqueConstraint` treats
    NULL values as distinct.
    """

    __tablename__ = "delegation_substitute"

    gremium_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("gremium.id", ondelete="CASCADE"))
    #: NULL marks a gremium-wide substitute that represents every member.
    member_principal_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="CASCADE"), nullable=True
    )
    substitute_principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("principal.id", ondelete="CASCADE")
    )
    created_by: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        UniqueConstraint(
            "gremium_id",
            "member_principal_id",
            "substitute_principal_id",
            name="uq_delegation_substitute",
        ),
        Index(
            "uq_delegation_substitute_gremiumwide",
            "gremium_id",
            "substitute_principal_id",
            unique=True,
            postgresql_where=text("member_principal_id IS NULL"),
        ),
        Index("ix_delegation_substitute_gremium", "gremium_id"),
    )


class GremiumInfo(Base):
    """The Info tab of a Gremium: one Markdown text and a list of labelled links.

    One row per Gremium, created by the first save. ``links`` holds the list as
    ``[{"label": ..., "url": ...}]`` in the order of the editor, because text and links
    save together in one request. ``version`` counts the saves: a save sends the version
    it read, so two editors cannot overwrite each other unseen (409).
    """

    __tablename__ = "gremium_info"

    gremium_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("gremium.id", ondelete="CASCADE"), primary_key=True
    )
    body_md: Mapped[str] = mapped_column(Text, server_default="")
    links: Mapped[list[dict[str, str]]] = mapped_column(JSONB, server_default="[]")
    version: Mapped[int] = mapped_column(Integer, server_default="0")
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=text("now()")
    )
    updated_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True, index=True
    )
