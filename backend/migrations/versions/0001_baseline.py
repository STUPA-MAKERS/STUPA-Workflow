"""Baseline: extensions, the full schema through create_all, and raw DDL (squashed).

Revision ID: 0001_baseline
Revises:
Create Date: 2026-06-10 00:00:01

Pre-alpha squash (#initialdata): two migrations replace the ~48 incremental revisions
that came before. This file holds the schema baseline. `0002_seed` holds the data. No
installed database is left, because every one of them was reset. A clean restart is
therefore safe. The squash also removes the broken up and down chain that `create_all`
plus later ALTER statements produced (duplicate columns).

Single source: `app.db.Base.metadata` (filled through `app.models`) builds the whole
schema, so the models and the migration always agree. This file adds only what
`create_all` cannot express:

* Extensions `pgcrypto` (`gen_random_uuid()`) and `citext` (case-insensitive email).
  They run before `create_all`, because column defaults and types need them.
* Audit append-only: the `BEFORE UPDATE/DELETE` (row) and `BEFORE TRUNCATE` (statement)
  triggers run `RAISE EXCEPTION`. A least-privilege grant goes to `audit_writer`.
* Materialized view `mv_status_distribution` (Gremium × state).
  Each view carries a unique index for `REFRESH … CONCURRENTLY` (worker).
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

import app.models  # noqa: F401  — fills Base.metadata
from app.db import Base

revision: str = "0001_baseline"
down_revision: str | None = None
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_AUDIT_WRITER_ROLE = "audit_writer"

_TRIGGER_FN = """
CREATE OR REPLACE FUNCTION audit_entry_append_only() RETURNS trigger AS $$
BEGIN
    RAISE EXCEPTION 'audit_entry is append-only; % denied', TG_OP
        USING ERRCODE = 'restrict_violation';
END;
$$ LANGUAGE plpgsql;
"""

_GRANT = f"""
DO $$
BEGIN
    IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{_AUDIT_WRITER_ROLE}') THEN
        REVOKE UPDATE, DELETE, TRUNCATE ON TABLE audit_entry FROM {_AUDIT_WRITER_ROLE};
        GRANT INSERT, SELECT ON TABLE audit_entry TO {_AUDIT_WRITER_ROLE};
    END IF;
END $$;
"""

_MV_STATUS = """
CREATE MATERIALIZED VIEW mv_status_distribution AS
SELECT a.gremium_id       AS gremium_id,
       a.current_state_id AS current_state_id,
       COUNT(*)           AS application_count
FROM application a
GROUP BY a.gremium_id, a.current_state_id
WITH DATA
"""


#: The eleven tables of the old role model. No model knows them any more (spec 003564),
#: but the later migrations of a fresh database still read and change them, so the
#: baseline builds them here with the shape the models had, before the gremium shim.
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

_FROZEN_NAMES = (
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


_GREMIUM_SHIM = (
    "ALTER TABLE team_meeting_settings DROP CONSTRAINT fk_team_meeting_settings_team_id_team",
    "ALTER TABLE team_meeting_settings RENAME CONSTRAINT pk_team_meeting_settings TO pk_gremium",
    "ALTER TABLE team_meeting_settings RENAME CONSTRAINT "
    "ck_team_meeting_settings_delegation_max_per_delegate "
    "TO ck_gremium_delegation_max_per_delegate",
    "ALTER TABLE team_meeting_settings RENAME COLUMN team_id TO id",
    "ALTER TABLE team_meeting_settings RENAME TO gremium",
    "ALTER TABLE gremium ALTER COLUMN id SET DEFAULT gen_random_uuid(), "
    "ADD COLUMN name TEXT NOT NULL, ADD COLUMN slug TEXT NOT NULL, "
    "ADD COLUMN cd_variant_id UUID, ADD COLUMN default_lang TEXT DEFAULT 'de' NOT NULL, "
    "ADD COLUMN chair_role_id UUID, "
    "ADD COLUMN created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL, "
    "ADD CONSTRAINT uq_gremium_slug UNIQUE (slug), "
    "ADD CONSTRAINT fk_gremium_cd_variant_id_cd_variant FOREIGN KEY (cd_variant_id) "
    "REFERENCES cd_variant (id) ON DELETE RESTRICT, "
    "ADD CONSTRAINT fk_gremium_chair_role_id_gremium_role FOREIGN KEY (chair_role_id) "
    "REFERENCES team_role (id) ON DELETE SET NULL",
)

#: The models name the columns of a team ``team_id`` (spec 003702), but the later
#: migrations of a fresh database still read the old names until 1c4971716c7c renames
#: them. So the baseline gives each such column, its foreign key and its index the old
#: name, gives ``team`` its slug and lists the old link kind (spec 003514, 003703).
_OLD_TEAM_COLUMNS: tuple[tuple[str, str, str, bool, bool], ...] = (
    ("application", "team_id", "gremium_id", True, True),
    ("application", "vote_team_id", "vote_gremium_id", True, True),
    ("application_decision", "basis_team_id", "basis_gremium_id", False, False),
    ("application_type", "team_id", "gremium_id", True, False),
    ("budget", "team_id", "gremium_id", True, True),
    ("budget", "view_team_id", "view_gremium_id", True, True),
    ("budget", "decision_team_id", "decision_gremium_id", True, True),
    ("budget_plan_step", "team_id", "gremium_id", True, False),
    ("meeting", "team_id", "gremium_id", True, True),
    ("meeting_delegation", "team_id", "gremium_id", True, False),
    ("protocol", "team_id", "gremium_id", True, True),
    ("webhook", "team_ids", "gremium_ids", False, False),
)


def _old_team_names() -> list[str]:
    """Return the DDL that gives the columns, the slug and the link kind the old names."""
    from app.modules.todos.models import LINK_KINDS

    out: list[str] = []
    for table, new, old, has_fk, has_index in _OLD_TEAM_COLUMNS:
        out.append(f"ALTER TABLE {table} RENAME COLUMN {new} TO {old}")
        if has_fk:
            out.append(
                f"ALTER TABLE {table} RENAME CONSTRAINT fk_{table}_{new}_team "
                f"TO fk_{table}_{old}_team"
            )
        if has_index:
            out.append(f"ALTER INDEX IF EXISTS ix_{table}_{new} RENAME TO ix_{table}_{old}")
    out.append("ALTER TABLE team ADD COLUMN slug TEXT, ADD CONSTRAINT uq_team_slug UNIQUE (slug)")
    kinds = ", ".join(f"'{'gremium' if k == 'team' else k}'" for k in LINK_KINDS)
    for side in ("a", "b"):
        out.append(f"ALTER TABLE link DROP CONSTRAINT ck_link_{side}_kind")
        out.append(
            f"ALTER TABLE link ADD CONSTRAINT ck_link_{side}_kind CHECK ({side}_kind IN ({kinds}))"
        )
    return out


def upgrade() -> None:
    """Create the extensions, the whole schema, the audit triggers and the views.

    The extensions come before ``create_all``, because column defaults and types need them.
    btree_gist gives the uuid equality operator class for the GIST EXCLUDE constraint
    ``ex_gremium_membership_no_overlap``, which ``create_all`` emits inline from the model;
    without it CREATE TABLE fails with "data type uuid has no default operator class for
    gist". An installed database ran 0001 without the constraint, and 0038 adds it there.
    ``REFRESH … CONCURRENTLY`` needs a unique index on each materialized view.
    """
    bind = op.get_bind()
    op.execute("CREATE EXTENSION IF NOT EXISTS pgcrypto")
    op.execute("CREATE EXTENSION IF NOT EXISTS citext")
    op.execute("CREATE EXTENSION IF NOT EXISTS btree_gist")

    Base.metadata.create_all(bind=bind)
    for ddl in (*_FROZEN_TABLES, *_GREMIUM_SHIM, *_old_team_names()):
        op.execute(ddl)

    op.execute(_TRIGGER_FN)
    op.execute(
        "CREATE TRIGGER trg_audit_entry_no_update BEFORE UPDATE ON audit_entry "
        "FOR EACH ROW EXECUTE FUNCTION audit_entry_append_only();"
    )
    op.execute(
        "CREATE TRIGGER trg_audit_entry_no_delete BEFORE DELETE ON audit_entry "
        "FOR EACH ROW EXECUTE FUNCTION audit_entry_append_only();"
    )
    op.execute(
        "CREATE TRIGGER trg_audit_entry_no_truncate BEFORE TRUNCATE ON audit_entry "
        "FOR EACH STATEMENT EXECUTE FUNCTION audit_entry_append_only();"
    )
    op.execute(_GRANT)

    op.execute(_MV_STATUS)
    op.execute(
        "CREATE UNIQUE INDEX uq_mv_status_distribution "
        "ON mv_status_distribution (gremium_id, current_state_id) NULLS NOT DISTINCT"
    )


def downgrade() -> None:
    """Drop the views, the schema, the function and the extensions.

    The views go first, because they depend on the tables. ``deadline`` and
    ``deadline_policy`` go before ``drop_all``, because they reference ``application``;
    e5b16898d639 removed their models, and its downgrade recreates them. ``ballot`` and
    ``mail_list`` go before ``drop_all`` for the same reason: c71e5a0d9f42 removed their
    models, and its downgrade recreates them. ``todo_board_entry`` goes first for the same
    reason: 7b2b903d54bd removed its model. The eleven tables of the old role model go
    first too, because no model knows them. The foreign key
    ``role_assignment.gremium_id`` that the same downgrade recreates goes first too,
    because the models do not know it, so ``drop_all`` would drop ``gremium`` before it.
    Each other foreign key to ``gremium`` goes first for the same reason: the downgrade of
    7b2b903d54bd points the references of a Gremium back to ``gremium``.
    """
    bind = op.get_bind()
    op.execute("DROP MATERIALIZED VIEW IF EXISTS mv_status_distribution")
    op.execute("DROP TABLE IF EXISTS deadline")
    op.execute("DROP TABLE IF EXISTS deadline_policy")
    op.execute("DROP TABLE IF EXISTS ballot")
    op.execute("DROP TABLE IF EXISTS mail_list")
    op.execute("DROP TABLE IF EXISTS todo_board_entry")
    op.execute(f"DROP TABLE IF EXISTS {', '.join(_FROZEN_NAMES)} CASCADE")
    op.execute(
        "ALTER TABLE IF EXISTS role_assignment "
        "DROP CONSTRAINT IF EXISTS fk_role_assignment_gremium_id_gremium"
    )
    op.execute(
        """
        DO $$
        DECLARE fk record;
        BEGIN
            FOR fk IN
                SELECT conrelid::regclass AS tbl, conname FROM pg_constraint
                WHERE contype = 'f' AND confrelid = to_regclass('gremium')
            LOOP
                EXECUTE format('ALTER TABLE %s DROP CONSTRAINT %I', fk.tbl, fk.conname);
            END LOOP;
        END $$
        """
    )
    op.execute("DROP TABLE IF EXISTS gremium")
    Base.metadata.drop_all(bind=bind)
    op.execute("DROP FUNCTION IF EXISTS audit_entry_append_only()")
    op.execute("DROP EXTENSION IF EXISTS btree_gist")
    op.execute("DROP EXTENSION IF EXISTS citext")
    op.execute("DROP EXTENSION IF EXISTS pgcrypto")
