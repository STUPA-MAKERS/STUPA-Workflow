"""Paperless scan import: settings, the record of each read document, the version source.

The upgrade adds the settings of the scan import to ``paperless_settings`` (spec 003460,
003461, 003462, 003473), the table ``paperless_import`` (spec 003467), the origin
``paperless`` and the columns ``file_sha256`` and ``paperless_id`` of
``document_version`` (spec 003468, 003469, 003470). The switch starts off. The step is
idempotent.

The downgrade drops the table and the columns. A version with the origin ``paperless``
becomes ``uploaded``.

Revision ID: a161d4f0786d
Revises: d94346cd7c8e
Create Date: 2026-12-13 23:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "a161d4f0786d"
down_revision: str | None = "d94346cd7c8e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the scan import."""
    op.execute(
        """
        ALTER TABLE paperless_settings
            ADD COLUMN IF NOT EXISTS import_enabled boolean NOT NULL DEFAULT false,
            ADD COLUMN IF NOT EXISTS import_tag_inbox integer,
            ADD COLUMN IF NOT EXISTS import_tag_done integer,
            ADD COLUMN IF NOT EXISTS import_tag_refused integer,
            ADD COLUMN IF NOT EXISTS import_interval integer NOT NULL DEFAULT 5,
            ADD COLUMN IF NOT EXISTS import_batch integer NOT NULL DEFAULT 20,
            ADD COLUMN IF NOT EXISTS import_actor uuid
                REFERENCES principal (id) ON DELETE SET NULL,
            ADD COLUMN IF NOT EXISTS import_started_at timestamptz,
            ADD COLUMN IF NOT EXISTS import_accepted integer NOT NULL DEFAULT 0,
            ADD COLUMN IF NOT EXISTS import_refused integer NOT NULL DEFAULT 0,
            ADD COLUMN IF NOT EXISTS import_error text
        """
    )
    op.execute(
        "ALTER TABLE paperless_settings"
        " DROP CONSTRAINT IF EXISTS ck_paperless_settings_import_interval"
    )
    op.execute(
        "ALTER TABLE paperless_settings ADD CONSTRAINT ck_paperless_settings_import_interval"
        " CHECK (import_interval BETWEEN 1 AND 1440)"
    )
    op.execute(
        "ALTER TABLE paperless_settings"
        " DROP CONSTRAINT IF EXISTS ck_paperless_settings_import_batch"
    )
    op.execute(
        "ALTER TABLE paperless_settings ADD CONSTRAINT ck_paperless_settings_import_batch"
        " CHECK (import_batch BETWEEN 1 AND 500)"
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS paperless_import (
            paperless_id integer PRIMARY KEY,
            result text NOT NULL,
            attempts integer NOT NULL DEFAULT 0,
            code text,
            document_id uuid REFERENCES document (id) ON DELETE SET NULL,
            marked boolean NOT NULL DEFAULT false,
            processed_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_paperless_import_result
                CHECK (result IN ('accepted', 'refused', 'pending'))
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_paperless_import_unmarked ON paperless_import"
        " (paperless_id) WHERE NOT marked AND result <> 'pending'"
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_paperless_import_refused ON paperless_import"
        " (processed_at) WHERE result = 'refused'"
    )
    op.execute(
        """
        ALTER TABLE document_version
            ADD COLUMN IF NOT EXISTS file_sha256 text,
            ADD COLUMN IF NOT EXISTS paperless_id integer
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_version_file_sha256 ON document_version"
        " (file_sha256) WHERE file_sha256 IS NOT NULL"
    )
    op.execute("ALTER TABLE document_version DROP CONSTRAINT IF EXISTS ck_document_version_origin")
    op.execute(
        "ALTER TABLE document_version ADD CONSTRAINT ck_document_version_origin"
        " CHECK (origin IN ('generated', 'uploaded', 'paperless'))"
    )


def downgrade() -> None:
    """Drop the scan import."""
    op.execute("UPDATE document_version SET origin = 'uploaded' WHERE origin = 'paperless'")
    op.execute("ALTER TABLE document_version DROP CONSTRAINT IF EXISTS ck_document_version_origin")
    op.execute(
        "ALTER TABLE document_version ADD CONSTRAINT ck_document_version_origin"
        " CHECK (origin IN ('generated', 'uploaded'))"
    )
    op.execute("DROP INDEX IF EXISTS ix_document_version_file_sha256")
    op.execute(
        "ALTER TABLE document_version DROP COLUMN IF EXISTS file_sha256,"
        " DROP COLUMN IF EXISTS paperless_id"
    )
    op.execute("DROP TABLE IF EXISTS paperless_import")
    op.execute(
        "ALTER TABLE paperless_settings"
        " DROP CONSTRAINT IF EXISTS ck_paperless_settings_import_interval,"
        " DROP CONSTRAINT IF EXISTS ck_paperless_settings_import_batch"
    )
    op.execute(
        """
        ALTER TABLE paperless_settings
            DROP COLUMN IF EXISTS import_enabled,
            DROP COLUMN IF EXISTS import_tag_inbox,
            DROP COLUMN IF EXISTS import_tag_done,
            DROP COLUMN IF EXISTS import_tag_refused,
            DROP COLUMN IF EXISTS import_interval,
            DROP COLUMN IF EXISTS import_batch,
            DROP COLUMN IF EXISTS import_actor,
            DROP COLUMN IF EXISTS import_started_at,
            DROP COLUMN IF EXISTS import_accepted,
            DROP COLUMN IF EXISTS import_refused,
            DROP COLUMN IF EXISTS import_error
        """
    )
