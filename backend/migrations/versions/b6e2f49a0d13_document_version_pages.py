"""Documents: the printed version and the pages of an uploaded scan.

The upgrade adds two columns to ``document_version``: ``printed_version``, the version
that the printed copy of an upload shows (spec 003307), and ``pages``, the page number and
the alignment of each page of a scan (spec 003383). Both are NULL for the versions that
exist. Each step is idempotent.

The downgrade drops the two columns.

Revision ID: b6e2f49a0d13
Revises: d81e5b3c0a47
Create Date: 2026-12-09 19:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "b6e2f49a0d13"
down_revision: str | None = "d81e5b3c0a47"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the columns ``printed_version`` and ``pages``."""
    op.execute("ALTER TABLE document_version ADD COLUMN IF NOT EXISTS printed_version integer")
    op.execute("ALTER TABLE document_version ADD COLUMN IF NOT EXISTS pages jsonb")


def downgrade() -> None:
    """Drop the columns ``printed_version`` and ``pages``."""
    op.execute("ALTER TABLE document_version DROP COLUMN IF EXISTS pages")
    op.execute("ALTER TABLE document_version DROP COLUMN IF EXISTS printed_version")
