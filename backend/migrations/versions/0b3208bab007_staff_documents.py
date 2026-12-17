"""The documents of the feature Personal (spec 003612, 003623, 003624).

Revision ID: 0b3208bab007
Revises: 619034225463
Create Date: 2026-12-17

The upgrade allows the two kinds ``staff_request`` and ``staff_month`` of a document
type, makes one type of each with its first revision, and adds the columns that join a
request and a month with their document. Each step checks the database first, so it
changes nothing on a fresh database whose baseline already has the new shape. The
downgrade removes the columns and the two types with their revisions and their documents.
The files of these documents stay in the object storage.
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op
from sqlalchemy.dialects import postgresql

revision: str = "0b3208bab007"
down_revision: str | None = "619034225463"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OLD = "'form', 'application', 'protocol', 'plan'"
_NEW = f"{_OLD}, 'staff_request', 'staff_month'"
_OLD_SINGLE = "'protocol', 'plan'"
_NEW_SINGLE = f"{_OLD_SINGLE}, 'staff_request', 'staff_month'"

_REVISION = """
    INSERT INTO config_revision (id, entity_type, entity_id, version, snapshot, created_by)
    SELECT gen_random_uuid(), 'document_type', t.id::text, 1,
           jsonb_build_object('kind', t.kind, 'key', t.key, 'edition', t.edition,
                              'title', t.title, 'content', t.content),
           NULL
    FROM document_type t
    WHERE t.kind IN ('staff_request', 'staff_month') AND NOT EXISTS (
        SELECT 1 FROM config_revision c
        WHERE c.entity_type = 'document_type' AND c.entity_id = t.id::text
    )
"""


def _kinds(kinds: str, single: str) -> None:
    op.execute("ALTER TABLE document_type DROP CONSTRAINT IF EXISTS ck_document_type_kind")
    op.execute(
        f"ALTER TABLE document_type ADD CONSTRAINT ck_document_type_kind CHECK (kind IN ({kinds}))"
    )
    op.execute("DROP INDEX IF EXISTS uq_document_type_single")
    op.execute(
        "CREATE UNIQUE INDEX uq_document_type_single ON document_type (kind) "
        f"WHERE kind IN ({single})"
    )


def _columns(table: str) -> set[str]:
    return {column["name"] for column in sa.inspect(op.get_bind()).get_columns(table)}


def upgrade() -> None:
    """Allow the kinds, make the two types and add the columns."""
    _kinds(_NEW, _NEW_SINGLE)
    op.execute(
        "INSERT INTO document_type (kind) "
        "SELECT k FROM (VALUES ('staff_request'), ('staff_month')) v(k) "
        "WHERE NOT EXISTS (SELECT 1 FROM document_type t WHERE t.kind = v.k)"
    )
    op.execute(_REVISION)
    op.execute(
        "UPDATE document_type t SET revision_id = c.id FROM config_revision c "
        "WHERE t.revision_id IS NULL AND c.entity_type = 'document_type' "
        "AND c.entity_id = t.id::text AND c.version = 1"
    )
    pending = sa.Column(
        "document_pending", sa.Boolean(), server_default=sa.text("false"), nullable=False
    )
    if "document_id" not in _columns("staff_absence"):
        op.add_column("staff_absence", sa.Column("document_id", sa.Uuid(), nullable=True))
        op.create_foreign_key(
            "fk_staff_absence_document_id_document",
            "staff_absence",
            "document",
            ["document_id"],
            ["id"],
            ondelete="SET NULL",
        )
    if "document_pending" not in _columns("staff_absence"):
        op.add_column("staff_absence", pending.copy())
    if "document_pending" not in _columns("staff_month"):
        op.add_column("staff_month", pending.copy())
    if "fixes" not in _columns("staff_month"):
        op.add_column(
            "staff_month",
            sa.Column(
                "fixes",
                postgresql.JSONB(),
                server_default=sa.text("'[]'::jsonb"),
                nullable=False,
            ),
        )


def downgrade() -> None:
    """Remove the columns and the two types with their documents."""
    op.drop_column("staff_month", "fixes")
    op.drop_column("staff_month", "document_pending")
    op.drop_column("staff_absence", "document_pending")
    op.drop_constraint("fk_staff_absence_document_id_document", "staff_absence", type_="foreignkey")
    op.drop_column("staff_absence", "document_id")
    op.execute("DELETE FROM document WHERE from_kind IN ('staff_absence', 'staff_month')")
    op.execute("UPDATE document_type SET revision_id = NULL WHERE kind LIKE 'staff_%'")
    op.execute("ALTER TABLE config_revision DISABLE TRIGGER trg_config_revision_no_delete")
    op.execute(
        "DELETE FROM config_revision WHERE entity_type = 'document_type' AND entity_id IN "
        "(SELECT id::text FROM document_type WHERE kind LIKE 'staff_%')"
    )
    op.execute("ALTER TABLE config_revision ENABLE TRIGGER trg_config_revision_no_delete")
    op.execute("DELETE FROM document_type WHERE kind LIKE 'staff_%'")
    _kinds(_OLD, _OLD_SINGLE)
