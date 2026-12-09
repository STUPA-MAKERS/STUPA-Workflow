"""Paperless: drop the filing; Paperless is for links and the insert only.

The upgrade drops the table ``paperless_filing`` with its rows, and the columns of the
filing switches and of the link switch in ``paperless_settings``. The links with a
Paperless end have no switch of their own (spec 002762). The insert keeps its switch
``insert_enabled`` (spec 002512). The documents in Paperless stay. The audit entries of
old filings stay. Each step is idempotent.

The downgrade makes the table and the columns again, empty and off. The rows of the
filings do not come back.

Revision ID: d81e5b3c0a47
Revises: 7f3c1a9e2b54
Create Date: 2026-12-09 18:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "d81e5b3c0a47"
down_revision: str | None = "7f3c1a9e2b54"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The switch columns of ``paperless_settings`` that the upgrade drops, with their type.
_SETTINGS_COLUMNS: tuple[tuple[str, str], ...] = (
    ("file_protocols", "boolean NOT NULL DEFAULT false"),
    ("protocols_since", "timestamptz"),
    ("file_applications", "boolean NOT NULL DEFAULT false"),
    ("applications_since", "timestamptz"),
    ("file_plans", "boolean NOT NULL DEFAULT false"),
    ("plans_since", "timestamptz"),
    ("file_documents", "boolean NOT NULL DEFAULT false"),
    ("documents_since", "timestamptz"),
    ("link_enabled", "boolean NOT NULL DEFAULT false"),
)

_FILING_TABLE = """
    CREATE TABLE IF NOT EXISTS paperless_filing (
        id uuid DEFAULT gen_random_uuid() NOT NULL,
        created_at timestamptz NOT NULL DEFAULT now(),
        kind text NOT NULL,
        element_id uuid NOT NULL,
        source_id uuid NOT NULL,
        source_at timestamptz NOT NULL,
        application_id uuid,
        version_id uuid CONSTRAINT fk_paperless_filing_version_id_document_version
            REFERENCES document_version (id) ON DELETE SET NULL,
        title text NOT NULL DEFAULT '',
        link text,
        actor text,
        state text NOT NULL DEFAULT 'pending',
        attempts integer NOT NULL DEFAULT 0,
        due_at timestamptz NOT NULL DEFAULT now(),
        last_error text,
        failed_at timestamptz,
        task_id text,
        uploaded_at timestamptz,
        document_id integer,
        filed_at timestamptz,
        replaced_at timestamptz,
        CONSTRAINT pk_paperless_filing PRIMARY KEY (id),
        CONSTRAINT ck_paperless_filing_kind CHECK (
            kind IN ('protocol','protocol_public','application','attachment','plan','document')
        ),
        CONSTRAINT ck_paperless_filing_state CHECK (
            state IN ('pending','uploaded','filed','failed')
        ),
        CONSTRAINT uq_paperless_filing_source UNIQUE (kind, source_id, source_at)
    )
"""

_FILING_INDEXES: tuple[str, ...] = (
    "CREATE INDEX IF NOT EXISTS ix_paperless_filing_element ON paperless_filing (kind, element_id)",
    "CREATE INDEX IF NOT EXISTS ix_paperless_filing_application_id "
    "ON paperless_filing (application_id)",
    "CREATE INDEX IF NOT EXISTS ix_paperless_filing_open "
    "ON paperless_filing (due_at) WHERE state IN ('pending','uploaded')",
)


def upgrade() -> None:
    """Upgrade the schema to this revision."""
    op.execute("DROP TABLE IF EXISTS paperless_filing")
    for name, _type in _SETTINGS_COLUMNS:
        op.execute(f"ALTER TABLE paperless_settings DROP COLUMN IF EXISTS {name}")


def downgrade() -> None:
    """Downgrade the schema to the previous revision."""
    for name, column_type in _SETTINGS_COLUMNS:
        op.execute(f"ALTER TABLE paperless_settings ADD COLUMN IF NOT EXISTS {name} {column_type}")
    op.execute(_FILING_TABLE)
    for stmt in _FILING_INDEXES:
        op.execute(stmt)
