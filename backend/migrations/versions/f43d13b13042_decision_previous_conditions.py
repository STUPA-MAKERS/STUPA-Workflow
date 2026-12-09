"""The conditions before a later change of an approval.

``application_decision`` gets ``previous_conditions`` (spec 001621): a change of the
approval (spec 001620) keeps the old conditions beside the new ones, so the timeline
shows both. An older change has none and shows only the amounts.

Idempotent, because a fresh database gets the column from the ``create_all`` baseline (0001).

Revision ID: f43d13b13042
Revises: 31e8e4609b1a
Create Date: 2026-12-09 12:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "f43d13b13042"
down_revision: str | None = "31e8e4609b1a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the old conditions of a change of the approval."""
    op.execute(
        "ALTER TABLE application_decision ADD COLUMN IF NOT EXISTS previous_conditions jsonb"
    )


def downgrade() -> None:
    """Drop the old conditions of a change of the approval."""
    op.execute("ALTER TABLE application_decision DROP COLUMN IF EXISTS previous_conditions")
