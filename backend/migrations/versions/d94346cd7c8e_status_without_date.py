"""Status lists: a status sets no date of a Bestellung any more.

The upgrade drops the column ``status_def.sets_date`` and its check, because the setting
"Setzt Datum" is removed (F/administration/admin/003040, F/finance/orders/002853). The
dates of the Bestellungen stay as they are. The step is idempotent.

The downgrade adds the column and its check again, empty, so no status sets a date.

Revision ID: d94346cd7c8e
Revises: cc20972a480e
Create Date: 2026-12-10 23:30:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "d94346cd7c8e"
down_revision: str | None = "cc20972a480e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Drop the date setting of the statuses."""
    op.execute("ALTER TABLE status_def DROP CONSTRAINT IF EXISTS ck_status_def_sets_date")
    op.execute("ALTER TABLE status_def DROP COLUMN IF EXISTS sets_date")


def downgrade() -> None:
    """Add the empty date setting of the statuses again."""
    op.execute("ALTER TABLE status_def ADD COLUMN IF NOT EXISTS sets_date text")
    op.execute("ALTER TABLE status_def DROP CONSTRAINT IF EXISTS ck_status_def_sets_date")
    op.execute(
        """
        ALTER TABLE status_def ADD CONSTRAINT ck_status_def_sets_date CHECK (
            sets_date IS NULL
            OR (list_kind = 'order' AND sets_date IN ('orderedOn', 'deliveredOn'))
        )
        """
    )
