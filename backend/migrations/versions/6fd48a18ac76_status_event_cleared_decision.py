"""The decision that a move out of the approved states cleared.

``status_event`` gets ``cleared_decision_id`` (spec 003380): a manual move into a state
that is not approved clears the approval, and its status event names the cleared
decision, so that a revert of the move makes the decision valid again.

Idempotent, because a fresh database gets the column from the ``create_all`` baseline (0001).

Revision ID: 6fd48a18ac76
Revises: f43d13b13042
Create Date: 2026-12-09 13:10:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "6fd48a18ac76"
down_revision: str | None = "f43d13b13042"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the cleared decision of a status event."""
    op.execute("ALTER TABLE status_event ADD COLUMN IF NOT EXISTS cleared_decision_id uuid")
    op.execute(
        """
        DO $$ BEGIN
            ALTER TABLE status_event
                ADD CONSTRAINT fk_status_event_cleared_decision_id_application_decision
                FOREIGN KEY (cleared_decision_id) REFERENCES application_decision (id)
                ON DELETE SET NULL;
        EXCEPTION WHEN duplicate_object THEN NULL;
        END $$;
        """
    )


def downgrade() -> None:
    """Drop the cleared decision of a status event."""
    op.execute(
        "ALTER TABLE status_event DROP CONSTRAINT IF EXISTS "
        "fk_status_event_cleared_decision_id_application_decision"
    )
    op.execute("ALTER TABLE status_event DROP COLUMN IF EXISTS cleared_decision_id")
