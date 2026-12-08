"""Documents: the tables, the link kind ``document`` and the permissions.

The upgrade (spec 003302, 003303, 003304, 003309):

1. creates ``document``: one row per document with its number, type, edition, title,
   correspondent, source element (``from_kind``, ``from_id``), variant and current version.
2. creates ``document_version``: one row per PDF of a document, and ``document_mapping``:
   the mappings of the document types and the forms (spec 003310, 003311).
3. adds the kinds ``document``, ``protocol`` and ``plan_version`` (spec 003317) to the
   kind checks of ``link`` and the trigger ``link_drop_ends`` to ``document``,
   ``protocol`` and ``budget_plan_version``, so a deleted row takes its links with it.
4. grants ``document.view``, ``document.manage`` and ``admin.documents`` to the ``admin``
   role.

Every step is idempotent. A fresh database already gets the tables and the checks from
the ``create_all`` baseline (0001), because the models sit in ``app.models``.

The downgrade removes the links with a document end, because the old kind checks do not
accept them.

Revision ID: 2c9a2dcb3986
Revises: 31e8e4609b1a
Create Date: 2026-12-08 19:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "2c9a2dcb3986"
down_revision: str | None = "31e8e4609b1a"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The link kinds before this revision.
_OLD: tuple[str, ...] = (
    "application",
    "meeting",
    "agenda_item",
    "vote",
    "appointment",
    "gremium",
    "invoice",
    "expense",
    "order",
    "event",
    "budget",
    "todo",
    "paperless",
    "nextcloud",
)
_NEW: tuple[str, ...] = (
    *_OLD[:3],
    "protocol",
    *_OLD[3:11],
    "plan_version",
    _OLD[11],
    "document",
    *_OLD[12:],
)
#: The tables of the new link kinds; a trigger on each drops the links of a deleted row.
_TABLES: dict[str, str] = {
    "document": "document",
    "protocol": "protocol",
    "plan_version": "budget_plan_version",
}
_PERMISSIONS: tuple[str, ...] = ("document.view", "document.manage", "admin.documents")


def _kind_checks(kinds: tuple[str, ...]) -> None:
    listed = ", ".join(f"'{kind}'" for kind in kinds)
    for side in ("a", "b"):
        op.execute(f"ALTER TABLE link DROP CONSTRAINT IF EXISTS ck_link_{side}_kind")
        op.execute(
            f"ALTER TABLE link ADD CONSTRAINT ck_link_{side}_kind CHECK ({side}_kind IN ({listed}))"
        )


def upgrade() -> None:
    """Upgrade the schema to this revision."""
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS document (
            id uuid CONSTRAINT pk_document PRIMARY KEY DEFAULT gen_random_uuid(),
            number text NOT NULL CONSTRAINT uq_document_number UNIQUE,
            type text,
            edition text,
            title text,
            correspondent text,
            from_kind text,
            from_id uuid,
            variant text,
            current integer NOT NULL DEFAULT 1,
            created_by uuid
                CONSTRAINT fk_document_created_by_principal
                REFERENCES principal (id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_document_from_pair CHECK ((from_kind IS NULL) = (from_id IS NULL)),
            CONSTRAINT ck_document_current CHECK (current >= 1)
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_document_from ON document (from_kind, from_id)")
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS document_version (
            id uuid CONSTRAINT pk_document_version PRIMARY KEY DEFAULT gen_random_uuid(),
            document_id uuid NOT NULL
                CONSTRAINT fk_document_version_document_id_document
                REFERENCES document (id) ON DELETE CASCADE,
            number integer NOT NULL,
            origin text NOT NULL,
            storage_key text NOT NULL,
            size integer NOT NULL,
            dataset jsonb,
            read_source text,
            signature text NOT NULL,
            read_date date,
            created_by uuid
                CONSTRAINT fk_document_version_created_by_principal
                REFERENCES principal (id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_document_version_number UNIQUE (document_id, number),
            CONSTRAINT ck_document_version_origin CHECK (origin IN ('generated', 'uploaded')),
            CONSTRAINT ck_document_version_read_source CHECK (
                read_source IS NULL OR read_source IN ('attachment', 'markers', 'none')
            ),
            CONSTRAINT ck_document_version_signature CHECK (
                signature IN ('valid', 'invalid', 'unknown_key', 'absent')
            ),
            CONSTRAINT ck_document_version_number CHECK (number >= 1)
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_version_document_id "
        "ON document_version (document_id)"
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS document_mapping (
            id uuid CONSTRAINT pk_document_mapping PRIMARY KEY DEFAULT gen_random_uuid(),
            type text NOT NULL,
            edition text NOT NULL,
            source_kind text NOT NULL,
            application_type_id uuid
                CONSTRAINT fk_document_mapping_application_type_id_application_type
                REFERENCES application_type (id) ON DELETE CASCADE,
            fields jsonb NOT NULL DEFAULT '{}'::jsonb,
            updated_by uuid
                CONSTRAINT fk_document_mapping_updated_by_principal
                REFERENCES principal (id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_document_mapping_source_kind CHECK (source_kind IN ('application'))
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_document_mapping_type "
        "ON document_mapping (type, edition, source_kind) WHERE application_type_id IS NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_document_mapping_form "
        "ON document_mapping (application_type_id) WHERE application_type_id IS NOT NULL"
    )
    _kind_checks(_NEW)
    for kind, table in _TABLES.items():
        op.execute(f"DROP TRIGGER IF EXISTS link_drop_ends ON {table}")
        op.execute(
            f"CREATE TRIGGER link_drop_ends AFTER DELETE ON {table} "
            f"FOR EACH ROW EXECUTE FUNCTION link_drop_ends('{kind}')"
        )
    for permission in _PERMISSIONS:
        op.execute(
            "INSERT INTO role_permission (role_id, permission) "
            f"SELECT r.id, '{permission}' FROM role r WHERE r.key = 'admin' "
            "ON CONFLICT DO NOTHING"
        )


def downgrade() -> None:
    """Downgrade the schema from this revision."""
    listed = ", ".join(f"'{p}'" for p in _PERMISSIONS)
    op.execute(f"DELETE FROM role_permission WHERE permission IN ({listed})")
    new = ", ".join(f"'{kind}'" for kind in _TABLES)
    op.execute(f"DELETE FROM link WHERE a_kind IN ({new}) OR b_kind IN ({new})")
    for table in ("protocol", "budget_plan_version"):
        op.execute(f"DROP TRIGGER IF EXISTS link_drop_ends ON {table}")
    _kind_checks(_OLD)
    op.execute("DROP TABLE IF EXISTS document_mapping")
    op.execute("DROP TABLE IF EXISTS document_version")
    op.execute("DROP TABLE IF EXISTS document")
