"""The entries of the cost-centre actions of the Ablauf that assigned nothing (spec 003287).

The upgrade creates application_budget_skip: the timeline of an Antrag reads each row
as "Keine Kostenstelle zugewiesen: <Grund>". Idempotent, because a fresh database gets the
table from the create_all baseline (0001).

The downgrade drops the table.

Revision ID: 4d203bb210d7
Revises: c8e4a1f3b6d2
Create Date: 2026-12-03 21:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "4d203bb210d7"
down_revision: str | None = "c8e4a1f3b6d2"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Create the table and its index."""
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS application_budget_skip (
            application_id UUID NOT NULL,
            action TEXT NOT NULL,
            reason TEXT NOT NULL,
            year TEXT,
            created_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
            id UUID DEFAULT gen_random_uuid() NOT NULL,
            CONSTRAINT pk_application_budget_skip PRIMARY KEY (id),
            CONSTRAINT fk_application_budget_skip_application_id_application
                FOREIGN KEY(application_id)
                REFERENCES application (id) ON DELETE CASCADE
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_application_budget_skip_application_id "
        "ON application_budget_skip (application_id)"
    )


def downgrade() -> None:
    """Drop the table."""
    op.execute("DROP TABLE IF EXISTS application_budget_skip")
