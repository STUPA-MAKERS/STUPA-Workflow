"""The audience of an Antragsart: the switch "Öffentlich" and a list of teams (spec 003450).

The upgrade gives ``application_type`` the column ``public`` (default true, so every
existing type stays public) and creates ``application_type_team``. A deleted type or team
deletes its rows (``ON DELETE CASCADE``).

Idempotent. A fresh database already has the table and the column from the
``create_all`` baseline (0001), because the models sit in ``app.models``. The default
privileges in ``deploy/db/roles.sql`` give the ``app`` role access to the new table.

Revision ID: 57ec84701455
Revises: a161d4f0786d
Create Date: 2026-12-13 23:00:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "57ec84701455"
down_revision: str | None = "a161d4f0786d"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UPGRADE: tuple[str, ...] = (
    "ALTER TABLE application_type ADD COLUMN IF NOT EXISTS public boolean DEFAULT true NOT NULL",
    """
    CREATE TABLE IF NOT EXISTS application_type_team (
        type_id uuid NOT NULL,
        team_id uuid NOT NULL,
        CONSTRAINT pk_application_type_team PRIMARY KEY (type_id, team_id),
        CONSTRAINT fk_application_type_team_type_id_application_type
            FOREIGN KEY (type_id) REFERENCES application_type (id) ON DELETE CASCADE,
        CONSTRAINT fk_application_type_team_team_id_team
            FOREIGN KEY (team_id) REFERENCES team (id) ON DELETE CASCADE
    )
    """,
    "CREATE INDEX IF NOT EXISTS ix_application_type_team_team_id"
    " ON application_type_team (team_id)",
)


def upgrade() -> None:
    """Add the audience of the Antragsarten."""
    for statement in _UPGRADE:
        op.execute(statement)


def downgrade() -> None:
    """Drop the audience of the Antragsarten."""
    op.execute("DROP TABLE IF EXISTS application_type_team")
    op.execute("ALTER TABLE application_type DROP COLUMN IF EXISTS public")
