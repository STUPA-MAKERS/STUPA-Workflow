"""Gremium: the Vorsitz role (spec 003381) instead of the signature lines.

The upgrade adds ``gremium.chair_role_id``, a reference to a role of the gremium. The
delete of the role sets it to NULL. A fresh database gets the column from the
``create_all`` baseline (0001), so the step is idempotent. The upgrade drops
``gremium.protocol_signatures``: the protocol PDF takes its signature fields from the
assignment of the protocol (spec 003350).

Revision ID: 7f3c1a9e2b54
Revises: 2c9a2dcb3986
Create Date: 2026-12-09 14:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "7f3c1a9e2b54"
down_revision: str | None = "2c9a2dcb3986"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Upgrade the schema to this revision."""
    op.execute("ALTER TABLE gremium ADD COLUMN IF NOT EXISTS chair_role_id UUID")
    op.execute(
        "DO $$ BEGIN "
        "IF NOT EXISTS (SELECT 1 FROM pg_constraint "
        "WHERE conname = 'fk_gremium_chair_role_id_gremium_role') THEN "
        "ALTER TABLE gremium ADD CONSTRAINT fk_gremium_chair_role_id_gremium_role "
        "FOREIGN KEY (chair_role_id) REFERENCES gremium_role (id) ON DELETE SET NULL; "
        "END IF; END $$"
    )
    op.execute("ALTER TABLE gremium DROP COLUMN IF EXISTS protocol_signatures")


def downgrade() -> None:
    """Give back the signature lines, empty; keep ``chair_role_id``, like 9c2e7d41b8f0.

    The baseline (0001) makes the foreign key from the models with ``use_alter``, and
    its downgrade drops it by name, so the column must stay until then.
    """
    op.execute(
        "ALTER TABLE gremium ADD COLUMN IF NOT EXISTS protocol_signatures TEXT[] "
        "NOT NULL DEFAULT '{}'"
    )
