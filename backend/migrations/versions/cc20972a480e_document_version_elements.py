"""Documents: the chosen elements of a version of a document form.

The upgrade adds the column ``elements`` to ``document_version``: the kind and the id of
each element that a person chose in a row of the kind ``element``, by the dotted path of
its value in ``data`` (spec 003427). The versions that exist get NULL. The step is
idempotent.

The downgrade drops the column.

Revision ID: cc20972a480e
Revises: cef5fb7528ca
Create Date: 2026-12-10 19:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "cc20972a480e"
down_revision: str | None = "cef5fb7528ca"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the column of the chosen elements."""
    op.execute("ALTER TABLE document_version ADD COLUMN IF NOT EXISTS elements jsonb")


def downgrade() -> None:
    """Drop the column of the chosen elements."""
    op.execute("ALTER TABLE document_version DROP COLUMN IF EXISTS elements")
