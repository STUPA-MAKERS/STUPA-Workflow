"""Stored Vorgänger become links; the Vorgänger tables go.

The upgrade copies each row of ``application_link`` to a row of ``link`` between the
two Anträge (spec 003523). The link keeps the time of the Vorgänger. Its creator is the
principal whose ``sub`` set the Vorgänger, else the principal who created the
Folgeantrag. A row without such a principal and a pair that already has a link are not
copied. The ends of a link stand in the stored order of ``link``: both kinds are
``application``, so the smaller id is the end ``a``. The rows of
``application_link_event`` are not copied. Then both tables are dropped. The entries
of the audit log stay.

Each step is idempotent: a fresh database never had the tables.

The downgrade creates both tables again, empty. The copied links stay.

Revision ID: e376d9a66ce2
Revises: 8c82b18747ce
Create Date: 2026-12-16 22:30:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "e376d9a66ce2"
down_revision: str | None = "8c82b18747ce"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


_COPY = """
INSERT INTO link (id, a_kind, a_id, b_kind, b_id, created_by, created_at)
SELECT gen_random_uuid(), 'application', LEAST(l.application_id, l.predecessor_id),
       'application', GREATEST(l.application_id, l.predecessor_id),
       COALESCE(setter.id, creator.id), l.linked_at
FROM application_link AS l
JOIN application AS a ON a.id = l.application_id
LEFT JOIN principal AS setter ON setter.sub = l.linked_by
LEFT JOIN principal AS creator ON creator.sub = a.created_by
WHERE COALESCE(setter.id, creator.id) IS NOT NULL
ORDER BY l.linked_at
ON CONFLICT DO NOTHING
"""


def upgrade() -> None:
    """Copy the Vorgänger to ``link`` and drop the Vorgänger tables."""
    if op.get_bind().scalar(sa.text("SELECT to_regclass('application_link')")) is not None:
        op.execute(_COPY)
    op.execute("DROP TABLE IF EXISTS application_link_event")
    op.execute("DROP TABLE IF EXISTS application_link")


def downgrade() -> None:
    """Create both tables again, empty, as revision 9f1cd0d72646 made them."""
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS application_link (
            application_id uuid NOT NULL,
            predecessor_id uuid NOT NULL,
            linked_by text,
            linked_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT pk_application_link PRIMARY KEY (application_id),
            CONSTRAINT fk_application_link_application_id_application
                FOREIGN KEY (application_id) REFERENCES application (id) ON DELETE CASCADE,
            CONSTRAINT fk_application_link_predecessor_id_application
                FOREIGN KEY (predecessor_id) REFERENCES application (id) ON DELETE CASCADE,
            CONSTRAINT ck_application_link_not_self CHECK (application_id <> predecessor_id)
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_application_link_predecessor_id "
        "ON application_link (predecessor_id)"
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS application_link_event (
            id uuid PRIMARY KEY DEFAULT gen_random_uuid(),
            application_id uuid NOT NULL,
            predecessor_id uuid,
            action text NOT NULL,
            actor text,
            at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT fk_application_link_event_application_id_application
                FOREIGN KEY (application_id) REFERENCES application (id) ON DELETE CASCADE,
            CONSTRAINT fk_application_link_event_predecessor_id_application
                FOREIGN KEY (predecessor_id) REFERENCES application (id) ON DELETE SET NULL,
            CONSTRAINT ck_application_link_event_action CHECK (action IN ('set','removed'))
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_application_link_event_application_id_at "
        "ON application_link_event (application_id, at)"
    )
