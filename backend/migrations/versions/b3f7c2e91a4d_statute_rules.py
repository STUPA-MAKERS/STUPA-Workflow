"""The rules of the statute in the meeting settings (spec 003285).

The upgrade adds four columns to ``meeting_settings``: ``plan_vote_rule``,
``circular_vote_rule``, ``guests_watch_with_quorum`` and ``attendance_kinds``. Their
start values keep the behaviour of the code before: the members majority for a plan and
an Umlaufverfahren, guests of a Gremium with a quorum only watch, and the attendance
counts the ordinary meetings. Idempotent, because a fresh database gets the columns from
the ``create_all`` baseline (0001).

The downgrade drops the four columns.

Revision ID: b3f7c2e91a4d
Revises: fb614779595e
Create Date: 2026-12-03 12:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "b3f7c2e91a4d"
down_revision: str | None = "fb614779595e"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_COLUMNS = (
    "plan_vote_rule TEXT NOT NULL DEFAULT 'members_majority'",
    "circular_vote_rule TEXT NOT NULL DEFAULT 'members_majority'",
    "guests_watch_with_quorum BOOLEAN NOT NULL DEFAULT true",
    "attendance_kinds JSONB NOT NULL DEFAULT '[\"ordinary\"]'::jsonb",
)


def upgrade() -> None:
    """Add the four columns with their start values."""
    for column in _COLUMNS:
        op.execute(f"ALTER TABLE meeting_settings ADD COLUMN IF NOT EXISTS {column}")


def downgrade() -> None:
    """Drop the four columns."""
    for column in _COLUMNS:
        op.execute(f"ALTER TABLE meeting_settings DROP COLUMN IF EXISTS {column.split()[0]}")
