"""Tables of the committees: ``gremium``, its roles, its memberships and the OIDC group mappings."""

from __future__ import annotations

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import (
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin, UUIDPkMixin
from app.modules.teams.models import (
    DEFAULT_DELEGATION_MAX_PER_DELEGATE,
    DEFAULT_TERM_START_MONTH,
    MAX_DELEGATIONS_PER_DELEGATE,
    Team,
    TeamMeetingSettings,
)

__all__ = [
    "DEFAULT_DELEGATION_MAX_PER_DELEGATE",
    "DEFAULT_TERM_START_MONTH",
    "MAX_DELEGATIONS_PER_DELEGATE",
    "DelegationSubstitute",
    "GremiumInfo",
    "GremiumMembership",
    "GremiumMembershipMapping",
    "GremiumRole",
    "GremiumRoleMapping",
]

_TEAM = Team.__table__
_SETTINGS = TeamMeetingSettings.__table__


class GremiumRole(UUIDPkMixin, Base):
    """Gremium-specific role.

    Each gremium maintains its own role set, separate from the global roles
    (``role``). `GremiumRoleMapping` maps an OIDC group to a role.
    `GremiumMembership` holds the derived membership.
    """

    __tablename__ = "gremium_role"

    gremium_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            "team_meeting_settings.team_id",
            ondelete="CASCADE",
            name="fk_gremium_role_gremium_id_gremium",
        )
    )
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
    gremium_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            "team_meeting_settings.team_id",
            ondelete="CASCADE",
            name="fk_gremium_membership_gremium_id_gremium",
        )
    )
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

    gremium_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            "team_meeting_settings.team_id",
            ondelete="CASCADE",
            name="fk_gremium_membership_mapping_gremium_id_gremium",
        )
    )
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

    gremium_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(
            "team_meeting_settings.team_id",
            ondelete="CASCADE",
            name="fk_delegation_substitute_gremium_id_gremium",
        )
    )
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
        ForeignKey(
            "team_meeting_settings.team_id",
            ondelete="CASCADE",
            name="fk_gremium_info_gremium_id_gremium",
        ),
        primary_key=True,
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
