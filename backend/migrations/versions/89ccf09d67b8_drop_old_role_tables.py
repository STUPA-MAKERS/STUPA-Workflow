"""The eleven tables of the old role model go away (spec 003564).

Revision ID: 89ccf09d67b8
Revises: 7b2b903d54bd
Create Date: 2026-12-16

7b2b903d54bd made the rows of the new model from their rows, so no reader needs them any
more. The downgrade makes each table again with its columns and its constraints. Only the
role ``admin`` comes back, with each key of the old catalogue: an older release then
starts, its bootstrap makes an admin, and the admin sets the roles again.
"""

from __future__ import annotations

import json
from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "89ccf09d67b8"
down_revision: str | Sequence[str] | None = "7b2b903d54bd"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_NAMES = (
    "gremium_membership",
    "gremium_membership_mapping",
    "gremium_role_mapping",
    "gremium_role",
    "delegation_substitute",
    "gremium_info",
    "role_assignment",
    "group_mapping",
    "role_permission",
    "role",
    "team_member",
)

_FROZEN_TABLES = (
    """
    CREATE TABLE gremium_role (
        gremium_id UUID NOT NULL,
        key TEXT NOT NULL,
        name_i18n JSONB DEFAULT '{}' NOT NULL,
        permissions JSONB DEFAULT '[]' NOT NULL,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_gremium_role PRIMARY KEY (id),
        CONSTRAINT uq_gremium_role_gremium_key UNIQUE (gremium_id, key),
        CONSTRAINT fk_gremium_role_gremium_id_gremium FOREIGN KEY(gremium_id) REFERENCES
            team_meeting_settings (team_id) ON DELETE CASCADE
        )
    """,
    """
    CREATE TABLE gremium_membership (
        principal_id UUID NOT NULL,
        gremium_id UUID NOT NULL,
        gremium_role_id UUID NOT NULL,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_gremium_membership PRIMARY KEY (id),
        CONSTRAINT uq_gremium_membership_principal_gremium UNIQUE (principal_id, gremium_id),
        CONSTRAINT fk_gremium_membership_principal_id_principal FOREIGN KEY(principal_id)
            REFERENCES principal (id) ON DELETE CASCADE,
        CONSTRAINT fk_gremium_membership_gremium_id_gremium FOREIGN KEY(gremium_id) REFERENCES
            team_meeting_settings (team_id) ON DELETE CASCADE,
        CONSTRAINT fk_gremium_membership_gremium_role_id_gremium_role FOREIGN
            KEY(gremium_role_id) REFERENCES gremium_role (id) ON DELETE RESTRICT
        )
    """,
    """
    CREATE INDEX ix_gremium_membership_principal ON gremium_membership (principal_id)
    """,
    """
    CREATE INDEX ix_gremium_membership_gremium ON gremium_membership (gremium_id)
    """,
    """
    CREATE TABLE gremium_membership_mapping (
        gremium_id UUID NOT NULL,
        oidc_group TEXT NOT NULL,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_gremium_membership_mapping PRIMARY KEY (id),
        CONSTRAINT uq_gremium_membership_mapping_gremium_group UNIQUE (gremium_id,
            oidc_group),
        CONSTRAINT fk_gremium_membership_mapping_gremium_id_gremium FOREIGN KEY(gremium_id)
            REFERENCES team_meeting_settings (team_id) ON DELETE CASCADE
        )
    """,
    """
    CREATE INDEX ix_gremium_membership_mapping_oidc_group ON gremium_membership_mapping
            (oidc_group)
    """,
    """
    CREATE TABLE gremium_role_mapping (
        gremium_role_id UUID NOT NULL,
        oidc_group TEXT NOT NULL,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_gremium_role_mapping PRIMARY KEY (id),
        CONSTRAINT uq_gremium_role_mapping_role_group UNIQUE (gremium_role_id, oidc_group),
        CONSTRAINT fk_gremium_role_mapping_gremium_role_id_gremium_role FOREIGN
            KEY(gremium_role_id) REFERENCES gremium_role (id) ON DELETE RESTRICT
        )
    """,
    """
    CREATE INDEX ix_gremium_role_mapping_oidc_group ON gremium_role_mapping (oidc_group)
    """,
    """
    CREATE TABLE delegation_substitute (
        gremium_id UUID NOT NULL,
        member_principal_id UUID,
        substitute_principal_id UUID NOT NULL,
        created_by TEXT,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
        CONSTRAINT pk_delegation_substitute PRIMARY KEY (id),
        CONSTRAINT uq_delegation_substitute UNIQUE (gremium_id, member_principal_id,
            substitute_principal_id),
        CONSTRAINT fk_delegation_substitute_gremium_id_gremium FOREIGN KEY(gremium_id)
            REFERENCES team_meeting_settings (team_id) ON DELETE CASCADE,
        CONSTRAINT fk_delegation_substitute_member_principal_id_principal FOREIGN
            KEY(member_principal_id) REFERENCES principal (id) ON DELETE CASCADE,
        CONSTRAINT fk_delegation_substitute_substitute_principal_id_principal FOREIGN
            KEY(substitute_principal_id) REFERENCES principal (id) ON DELETE CASCADE
        )
    """,
    """
    CREATE UNIQUE INDEX uq_delegation_substitute_gremiumwide ON delegation_substitute
            (gremium_id, substitute_principal_id) WHERE member_principal_id IS NULL
    """,
    """
    CREATE INDEX ix_delegation_substitute_gremium ON delegation_substitute (gremium_id)
    """,
    """
    CREATE TABLE gremium_info (
        gremium_id UUID NOT NULL,
        body_md TEXT DEFAULT '' NOT NULL,
        links JSONB DEFAULT '[]' NOT NULL,
        version INTEGER DEFAULT '0' NOT NULL,
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
        updated_by UUID,
        CONSTRAINT pk_gremium_info PRIMARY KEY (gremium_id),
        CONSTRAINT fk_gremium_info_gremium_id_gremium FOREIGN KEY(gremium_id) REFERENCES
            team_meeting_settings (team_id) ON DELETE CASCADE,
        CONSTRAINT fk_gremium_info_updated_by_principal FOREIGN KEY(updated_by) REFERENCES
            principal (id) ON DELETE SET NULL
        )
    """,
    """
    CREATE INDEX ix_gremium_info_updated_by ON gremium_info (updated_by)
    """,
    """
    CREATE TABLE role (
        key TEXT NOT NULL,
        name_i18n JSONB DEFAULT '{}' NOT NULL,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_role PRIMARY KEY (id),
        CONSTRAINT uq_role_key UNIQUE (key)
        )
    """,
    """
    CREATE TABLE role_permission (
        role_id UUID NOT NULL,
        permission TEXT NOT NULL,
        CONSTRAINT pk_role_permission PRIMARY KEY (role_id, permission),
        CONSTRAINT fk_role_permission_role_id_role FOREIGN KEY(role_id) REFERENCES role (id)
            ON DELETE CASCADE
        )
    """,
    """
    CREATE TABLE role_assignment (
        principal_id UUID NOT NULL,
        role_id UUID NOT NULL,
        granted_by TEXT,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_role_assignment PRIMARY KEY (id),
        CONSTRAINT fk_role_assignment_principal_id_principal FOREIGN KEY(principal_id)
            REFERENCES principal (id) ON DELETE CASCADE,
        CONSTRAINT fk_role_assignment_role_id_role FOREIGN KEY(role_id) REFERENCES role (id)
            ON DELETE CASCADE
        )
    """,
    """
    CREATE INDEX ix_role_assignment_principal_id ON role_assignment (principal_id)
    """,
    """
    CREATE TABLE group_mapping (
        oidc_group TEXT NOT NULL,
        role_id UUID NOT NULL,
        id UUID DEFAULT gen_random_uuid() NOT NULL,
        CONSTRAINT pk_group_mapping PRIMARY KEY (id),
        CONSTRAINT fk_group_mapping_role_id_role FOREIGN KEY(role_id) REFERENCES role (id) ON
            DELETE CASCADE
        )
    """,
    """
    CREATE TABLE team_member (
        team_id UUID NOT NULL,
        principal_id UUID NOT NULL,
        role TEXT DEFAULT 'member' NOT NULL,
        CONSTRAINT pk_team_member PRIMARY KEY (team_id, principal_id),
        CONSTRAINT ck_team_member_role CHECK (role IN ('member', 'manager')),
        CONSTRAINT fk_team_member_team_id_team FOREIGN KEY(team_id) REFERENCES team (id) ON
            DELETE CASCADE,
        CONSTRAINT fk_team_member_principal_id_principal FOREIGN KEY(principal_id) REFERENCES
            principal (id) ON DELETE CASCADE
        )
    """,
    """
    CREATE INDEX ix_team_member_principal_id ON team_member (principal_id)
    """,
)


#: The permission catalogue before the team model. The role ``admin`` gets each key back
#: in the downgrade (spec 003564).
_OLD_CATALOGUE = (
    "application.read",
    "application.read_all",
    "application.transition",
    "application.force_status",
    "application.record_decision",
    "application.amend_decision",
    "application.manage",
    "application.edit_any",
    "application.delete",
    "application.archive",
    "application.create_on_behalf",
    "application.change_type",
    "form.configure",
    "flow.configure",
    "meeting.view_all",
    "meeting.delete_finalized",
    "meeting.edit_all",
    "gremium.view_all",
    "budget.view",
    "budget.structure",
    "budget.book",
    "finance.export",
    "budget.plan.set_state",
    "application.export",
    "webhook.manage",
    "audit.read",
    "audit.verify",
    "audit.revert",
    "admin.site",
    "admin.gremien",
    "admin.types",
    "admin.types_delete",
    "admin.roles",
    "admin.users",
    "admin.users.merge",
    "admin.users.revoke_groups",
    "admin.group_mappings",
    "gremien.gremium_roles",
    "admin.cd_variants",
    "admin.delegations",
    "admin.deadlines",
    "admin.translations",
    "admin.notifications",
    "privacy.manage",
    "backup.manage",
    "mcp.use",
    "order.manage",
    "invoice.manage",
    "todo.read_all",
    "todo.all",
    "todo.create_board",
    "team.create",
    "calendar.manage",
    "calendar.publish",
    "admin.calendars",
    "admin.features",
    "admin.link_hosts",
    "graph.view",
    "admin.paperless",
    "admin.order_statuses",
    "admin.event_statuses",
    "paperless.use",
    "admin.pretix",
    "admin.mollie",
    "pretix.use",
    "document.view",
    "document.manage",
    "admin.documents",
)


def upgrade() -> None:
    """Drop the eleven tables, the referencing ones first."""
    op.execute(f"DROP TABLE {', '.join(_NAMES)}")


def downgrade() -> None:
    """Make the eleven tables again, empty except for the role ``admin`` (spec 003564).

    An older release makes no role: its bootstrap only looks for the role with the key
    ``admin``. The role comes back with the id of the role ``admin`` of the root team and
    with each key of the old catalogue, so the bootstrap makes an admin again.
    """
    for ddl in _FROZEN_TABLES:
        op.execute(ddl)
    conn = op.get_bind()
    admin = conn.execute(
        sa.text(
            "SELECT r.id, r.name_i18n FROM team_role r JOIN team t ON t.id = r.team_id "
            "WHERE t.is_root AND r.key = 'admin'"
        )
    ).first()
    role_id = conn.execute(
        sa.text(
            "INSERT INTO role (id, key, name_i18n) VALUES "
            "(COALESCE(:id, gen_random_uuid()), 'admin', CAST(:names AS JSONB)) RETURNING id"
        ),
        {
            "id": None if admin is None else admin[0],
            "names": json.dumps({"de": "Admin", "en": "Admin"} if admin is None else admin[1]),
        },
    ).scalar_one()
    conn.execute(
        sa.text("INSERT INTO role_permission (role_id, permission) VALUES (:r, :p)"),
        [{"r": role_id, "p": key} for key in _OLD_CATALOGUE],
    )
