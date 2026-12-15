"""The tables of the organisation model (spec 003513).

Every group of persons is a ``team`` (spec 003514): the root team stands for the
organisation, a Gremium is a team with the feature ``meetings`` and the id of the Gremium,
a free team and a free board are teams too. A team has roles (``team_role``) with
permissions of one catalogue (``team_role_permission``, spec 003537). A person holds a
role through a ``team_membership`` with a term and a source (spec 003518). An
``oidc_mapping`` gives a role to the members of an OIDC group (spec 003521).

``team_member`` is a table of the old model. The migration took its rows into
memberships; no code reads it (spec 003564).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    PrimaryKeyConstraint,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column
from sqlalchemy.types import Uuid

from app.db import Base, CreatedAtMixin, UUIDPkMixin

#: The roles of a member of a free team in the old model (table ``team_member``).
TEAM_ROLES: tuple[str, ...] = ("member", "manager")
#: The features of a team (spec 003515).
TEAM_FEATURES: tuple[str, ...] = ("meetings", "substitutes", "board", "info", "calendar")
#: The features of a new team (spec 003533).
NEW_TEAM_FEATURES: tuple[str, ...] = ("board", "info")
#: The sources of a role (spec 003504) and of a membership (spec 003518).
ROLE_SOURCES: tuple[str, ...] = ("oidc", "manual")
MEMBERSHIP_SOURCES: tuple[str, ...] = ("oidc", "manual", "bootstrap")


#: The most delegations of one delegate in one meeting, for a team without its own value.
DEFAULT_DELEGATION_MAX_PER_DELEGATE = 2
#: The upper end of the setting ``delegation_max_per_delegate``.
MAX_DELEGATIONS_PER_DELEGATE = 20
#: The start month of a term when no setting gives one: October.
DEFAULT_TERM_START_MONTH = 10
#: The features of a team that the old model called a Gremium.
GREMIUM_FEATURES: tuple[str, ...] = ("meetings", "board", "info", "calendar")


def _in(values: tuple[str, ...]) -> str:
    return ", ".join(f"'{v}'" for v in values)


class Team(UUIDPkMixin, CreatedAtMixin, Base):
    """A group of persons: the root team or any other team (spec 003514)."""

    __tablename__ = "team"

    #: The name of the team.
    name: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: The unique slug of the team (spec 003531).
    slug: Mapped[str | None] = mapped_column(Text, nullable=True, unique=True)
    #: True for the one root team (spec 003529).
    is_root: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    #: The features that are on (spec 003515).
    features: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default="{board,info}", default=lambda: list(NEW_TEAM_FEATURES)
    )
    #: The role whose one holder signs as the Vorsitz (spec 003381).
    chair_role_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(
            "team_role.id", ondelete="SET NULL", use_alter=True, name="fk_team_chair_role_id"
        ),
        nullable=True,
    )
    #: The language of the mails and documents of the team.
    default_lang: Mapped[str] = mapped_column(Text, server_default="de", default="de")
    #: The corporate-design variant of the documents of the team.
    cd_variant_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("cd_variant.id", ondelete="SET NULL"), nullable=True
    )
    #: Set while the team is archived (spec 003567).
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    #: The parent team. RESTRICT: a team with sub-teams is not deleted (409).
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("team.id", ondelete="RESTRICT"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("parent_id IS NULL OR parent_id <> id", name="not_own_parent"),
        CheckConstraint("NOT is_root OR parent_id IS NULL", name="root_parent"),
        CheckConstraint(f"features <@ ARRAY[{_in(TEAM_FEATURES)}]::text[]", name="features"),
        CheckConstraint(
            "NOT ('substitutes' = ANY(features)) OR 'meetings' = ANY(features)",
            name="substitutes_need_meetings",
        ),
        Index("ix_team_parent_id", "parent_id"),
        Index("uq_team_root", "is_root", unique=True, postgresql_where=text("is_root")),
    )


class TeamMeetingSettings(Base):
    """The settings of the feature ``meetings`` of a team: the former columns of ``gremium``.

    A team keeps its row when ``meetings`` goes off (spec 003516); the row goes with the team.
    """

    __tablename__ = "team_meeting_settings"

    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team.id", ondelete="CASCADE"), primary_key=True
    )
    #: Vote delegation allowed in this team.
    allow_vote_delegation: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False
    )
    #: Lead time in minutes before the meeting start for a delegation outside the pool.
    delegation_lead_minutes: Mapped[int] = mapped_column(Integer, server_default="0", default=0)
    #: Allow a delegation to a person outside the team and the substitutes.
    delegation_allow_external: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False
    )
    #: The most delegations that one delegate holds in one meeting.
    delegation_max_per_delegate: Mapped[int] = mapped_column(
        Integer,
        server_default=str(DEFAULT_DELEGATION_MAX_PER_DELEGATE),
        default=DEFAULT_DELEGATION_MAX_PER_DELEGATE,
    )
    #: An election takes the ballot of a delegation.
    delegation_in_elections: Mapped[bool] = mapped_column(
        Boolean, server_default="false", default=False
    )
    #: Default quorum of the votes in percent. NULL = no default.
    quorum_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The least number of present persons for the quorum. NULL = only the percent counts.
    quorum_min_present: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The quorum in a Wiederholungssitzung in percent. NULL = ``quorum_percent``.
    repeat_quorum_percent: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The month on whose first day a term starts, 1 to 12 (spec 000948).
    term_start_month: Mapped[int] = mapped_column(
        Integer, server_default=str(DEFAULT_TERM_START_MONTH), default=DEFAULT_TERM_START_MONTH
    )
    #: Admitted guests of a public meeting may vote.
    guests_may_vote: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    #: The final protocols appear without login on the public protocols page.
    protocols_public: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    #: Extra addresses that get the final protocol in addition to the members.
    protocol_recipients: Mapped[list[str]] = mapped_column(
        ARRAY(Text), server_default="{}", default=list
    )

    __table_args__ = (
        CheckConstraint(
            f"delegation_max_per_delegate BETWEEN 1 AND {MAX_DELEGATIONS_PER_DELEGATE}",
            name="delegation_max_per_delegate",
        ),
    )


class TeamMember(Base):
    """A member of a free team, with the role ``member`` or ``manager``."""

    __tablename__ = "team_member"

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id", ondelete="CASCADE"))
    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("principal.id", ondelete="CASCADE"))
    role: Mapped[str] = mapped_column(Text, server_default="member")

    __table_args__ = (
        PrimaryKeyConstraint("team_id", "principal_id"),
        CheckConstraint("role IN ('member', 'manager')", name="role"),
        Index("ix_team_member_principal_id", "principal_id"),
    )


class TeamInfo(Base):
    """The Info tab of a free team: one Markdown text and a list of labelled links.

    The same shape as ``gremium_info``: one row per team, created by the first save, the
    links as ``[{"label": ..., "url": ...}]`` in the order of the editor, and ``version``
    counting the saves so two editors cannot overwrite each other unseen (409).
    """

    __tablename__ = "team_info"

    team_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team.id", ondelete="CASCADE"), primary_key=True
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


class Role(UUIDPkMixin, CreatedAtMixin, Base):
    """A role of one team (spec 003517)."""

    __tablename__ = "team_role"

    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id", ondelete="CASCADE"))
    key: Mapped[str] = mapped_column(Text)
    name_i18n: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}", default=dict)
    source: Mapped[str] = mapped_column(Text, server_default="oidc", default="oidc")
    #: The most holders on one day (spec 003505). NULL = no limit.
    holder_limit: Mapped[int | None] = mapped_column(Integer, nullable=True)
    #: The default end of a term as day and month (spec 003512).
    term_end_day: Mapped[int | None] = mapped_column(Integer, nullable=True)
    term_end_month: Mapped[int | None] = mapped_column(Integer, nullable=True)

    __table_args__ = (
        UniqueConstraint("team_id", "key", name="uq_team_role_team_key"),
        CheckConstraint(f"source IN ({_in(ROLE_SOURCES)})", name="source"),
        CheckConstraint("holder_limit IS NULL OR holder_limit >= 1", name="holder_limit"),
        CheckConstraint("(term_end_day IS NULL) = (term_end_month IS NULL)", name="term_end_pair"),
        Index("ix_team_role_team_id", "team_id"),
    )


class RolePermission(Base):
    """One permission of the catalogue held by a role (spec 003537)."""

    __tablename__ = "team_role_permission"

    role_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_role.id", ondelete="CASCADE"), primary_key=True
    )
    permission: Mapped[str] = mapped_column(Text, primary_key=True)


class Membership(UUIDPkMixin, CreatedAtMixin, Base):
    """A person holds a role in a term, from a source (spec 003518)."""

    __tablename__ = "team_membership"

    principal_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("principal.id", ondelete="CASCADE"))
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team_role.id", ondelete="RESTRICT"))
    valid_from: Mapped[date] = mapped_column(Date)
    #: The last day of the term. NULL = open end.
    valid_until: Mapped[date | None] = mapped_column(Date, nullable=True)
    source: Mapped[str] = mapped_column(Text)
    #: The sub of the person who made the membership by hand, or ``system``.
    granted_by: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint(f"source IN ({_in(MEMBERSHIP_SOURCES)})", name="source"),
        CheckConstraint("valid_until IS NULL OR valid_until >= valid_from", name="term"),
        Index("ix_team_membership_principal_id", "principal_id"),
        Index("ix_team_membership_role_id", "role_id"),
    )


class MembershipRepresents(Base):
    """A voting member whom a substitute represents (spec 003563)."""

    __tablename__ = "team_membership_represents"

    membership_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("team_membership.id", ondelete="CASCADE"), primary_key=True
    )
    principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("principal.id", ondelete="CASCADE"), primary_key=True
    )


class OidcMapping(UUIDPkMixin, Base):
    """An OIDC group gives a role with the source ``oidc`` (spec 003521)."""

    __tablename__ = "oidc_mapping"

    oidc_group: Mapped[str] = mapped_column(Text)
    role_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team_role.id", ondelete="CASCADE"))

    __table_args__ = (
        UniqueConstraint("oidc_group", "role_id", name="uq_oidc_mapping_group_role"),
        Index("ix_oidc_mapping_oidc_group", "oidc_group"),
    )


class TeamIdAlias(Base):
    """The old id of the own team of a Gremium and the team it went into (spec 003525)."""

    __tablename__ = "team_id_alias"

    old_id: Mapped[uuid.UUID] = mapped_column(Uuid, primary_key=True)
    team_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("team.id", ondelete="CASCADE"))
