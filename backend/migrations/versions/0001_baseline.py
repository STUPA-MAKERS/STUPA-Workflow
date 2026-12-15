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
    for ddl in _GREMIUM_SHIM:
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
    reason: 7b2b903d54bd removed its model. The foreign key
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
