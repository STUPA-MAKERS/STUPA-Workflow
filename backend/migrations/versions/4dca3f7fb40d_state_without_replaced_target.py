"""Flow states: no state takes replaced Anträge any more.

The upgrade drops the column ``state.is_replaced_target``, because spec 001722 is
removed: a new version starts only from a terminal Antrag, so no old Antrag closes. A
state that had the flag stays as a normal state. The step is idempotent.

The downgrade adds the column again, false for every state.

Revision ID: 4dca3f7fb40d
Revises: d94346cd7c8e
Create Date: 2026-12-13 21:40:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "4dca3f7fb40d"
down_revision: str | None = "d94346cd7c8e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Drop the flag of the target for replaced Anträge."""
    op.execute("ALTER TABLE state DROP COLUMN IF EXISTS is_replaced_target")


def downgrade() -> None:
    """Add the flag again, false for every state."""
    op.execute(
        "ALTER TABLE state ADD COLUMN IF NOT EXISTS is_replaced_target boolean "
        "NOT NULL DEFAULT false"
    )
