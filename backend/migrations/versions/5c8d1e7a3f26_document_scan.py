"""Documents: the examination of a scan and its fields.

The upgrade adds three columns to ``document_version``: ``scan_state`` (``pending``,
``done``, ``failed`` or ``unreadable``), ``scan_tries`` and ``scan_fields``, the fields of
the examined scan without their images (spec 003384, 003385). A partial index finds the
pending versions. The versions that exist get no state. Each step is idempotent.

The downgrade drops the index and the three columns.

Revision ID: 5c8d1e7a3f26
Revises: b6e2f49a0d13
Create Date: 2026-12-09 20:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "5c8d1e7a3f26"
down_revision: str | None = "b6e2f49a0d13"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the columns of the examination of a scan and the index of the pending ones."""
    op.execute("ALTER TABLE document_version ADD COLUMN IF NOT EXISTS scan_state text")
    op.execute(
        "ALTER TABLE document_version ADD COLUMN IF NOT EXISTS scan_tries integer "
        "NOT NULL DEFAULT 0"
    )
    op.execute("ALTER TABLE document_version ADD COLUMN IF NOT EXISTS scan_fields jsonb")
    op.execute(
        """
        DO $$ BEGIN
            ALTER TABLE document_version ADD CONSTRAINT ck_document_version_scan_state
                CHECK (scan_state IS NULL
                       OR scan_state IN ('pending', 'done', 'failed', 'unreadable'));
        EXCEPTION WHEN duplicate_object THEN NULL; END $$
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_version_scan_pending "
        "ON document_version (created_at) WHERE scan_state = 'pending'"
    )


def downgrade() -> None:
    """Drop the index and the columns of the examination of a scan."""
    op.execute("DROP INDEX IF EXISTS ix_document_version_scan_pending")
    op.execute(
        "ALTER TABLE document_version DROP CONSTRAINT IF EXISTS ck_document_version_scan_state"
    )
    op.execute("ALTER TABLE document_version DROP COLUMN IF EXISTS scan_fields")
    op.execute("ALTER TABLE document_version DROP COLUMN IF EXISTS scan_tries")
    op.execute("ALTER TABLE document_version DROP COLUMN IF EXISTS scan_state")
