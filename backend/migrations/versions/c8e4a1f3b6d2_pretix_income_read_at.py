"""The moment of the first complete read of the income of a pretix link (spec 003086).

The upgrade adds ``income_read_at`` to ``pretix_event_link``. It starts NULL, so the next
run reads each link with an ``Einnahmen-Kostenstelle`` once more, also an Event that ended
more than 30 days ago, and books its paid orders. Idempotent, because a fresh database gets
the column from the ``create_all`` baseline (0001).

The downgrade drops the column.

Revision ID: c8e4a1f3b6d2
Revises: b3f7c2e91a4d
Create Date: 2026-12-03 20:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "c8e4a1f3b6d2"
down_revision: str | None = "b3f7c2e91a4d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the column, NULL for every link."""
    op.execute(
        "ALTER TABLE pretix_event_link ADD COLUMN IF NOT EXISTS income_read_at "
        "TIMESTAMP WITH TIME ZONE"
    )


def downgrade() -> None:
    """Drop the column."""
    op.execute("ALTER TABLE pretix_event_link DROP COLUMN IF EXISTS income_read_at")
