"""Documents: the types, the tables, the link kinds, the permissions and the old PDFs.

The upgrade (spec 003302, 003303, 003304, 003309, 003368, 003371):

1. creates ``document_type`` (one row per document type, ``id`` = the Type UUID),
   ``document`` and ``document_version``.
2. makes the document types of the protocol and of the Haushaltsplan and one for each
   Antragsart, each with its first revision as a config revision ``document_type``.
3. makes the documents ``internal`` and ``public`` of each final protocol with a stored
   PDF: the PDF becomes version 1, and the document gets the mark ``rerender`` (spec
   003361). The migration reads no object and makes no HTTP request, so the size of such
   a version is 0 until the worker renders it again.
4. binds each Paperless filing of such a PDF to its version (spec 003378) and adds the
   filing kind ``document`` and the switch ``file_documents`` (spec 003374).
5. adds the kinds ``document``, ``protocol`` and ``plan_version`` (spec 003317) to the
   kind checks of ``link`` and the trigger ``link_drop_ends`` to the three tables.
6. grants ``document.view``, ``document.manage`` and ``admin.documents`` to ``admin``.
7. adds ``protocol.signer_names`` for the names of the role signers (spec 003350).

Every step is idempotent. A fresh database gets the tables from the ``create_all``
baseline (0001), because the models sit in ``app.models``; the data steps still run.

The downgrade removes the links with a new end, because the old kind checks do not accept
them.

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


#: The alphabet of a number (spec 002855), as in `app.shared.numbers`.
_ALPHABET = "23456789ABCDEFGHJKMNPQRSTUVWXYZ"

_REVISION = """
    INSERT INTO config_revision (id, entity_type, entity_id, version, snapshot, created_by)
    SELECT gen_random_uuid(), 'document_type', t.id::text, 1,
           jsonb_build_object('kind', t.kind, 'key', t.key, 'edition', t.edition,
                              'title', t.title, 'content', t.content),
           NULL
    FROM document_type t
    WHERE NOT EXISTS (
        SELECT 1 FROM config_revision c
        WHERE c.entity_type = 'document_type' AND c.entity_id = t.id::text
    )
"""


def _tables() -> None:
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS document_type (
            id uuid CONSTRAINT pk_document_type PRIMARY KEY DEFAULT gen_random_uuid(),
            kind text NOT NULL,
            application_type_id uuid
                CONSTRAINT fk_document_type_application_type_id_application_type
                REFERENCES application_type (id) ON DELETE SET NULL,
            key text,
            edition text,
            title text,
            content jsonb NOT NULL DEFAULT '{}'::jsonb,
            active boolean NOT NULL DEFAULT true,
            revision_id uuid
                CONSTRAINT fk_document_type_revision_id_config_revision
                REFERENCES config_revision (id) ON DELETE RESTRICT,
            deleted_at timestamptz,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_document_type_kind
                CHECK (kind IN ('form', 'application', 'protocol', 'plan')),
            CONSTRAINT ck_document_type_application_pair CHECK (
                (kind = 'application')
                = (application_type_id IS NOT NULL OR deleted_at IS NOT NULL)
            ),
            CONSTRAINT ck_document_type_form_key CHECK (kind <> 'form' OR key IS NOT NULL)
        )
        """
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_document_type_form_key ON document_type (key) "
        "WHERE kind = 'form' AND deleted_at IS NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_document_type_application "
        "ON document_type (application_type_id) WHERE application_type_id IS NOT NULL"
    )
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_document_type_single ON document_type (kind) "
        "WHERE kind IN ('protocol', 'plan')"
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS document (
            id uuid CONSTRAINT pk_document PRIMARY KEY DEFAULT gen_random_uuid(),
            number text NOT NULL CONSTRAINT uq_document_number UNIQUE,
            format text NOT NULL DEFAULT 'form',
            type_id uuid
                CONSTRAINT fk_document_type_id_document_type
                REFERENCES document_type (id) ON DELETE RESTRICT,
            type text,
            edition text,
            title text,
            correspondent text,
            from_kind text,
            from_id uuid,
            variant text,
            current integer NOT NULL DEFAULT 1,
            rerender boolean NOT NULL DEFAULT false,
            created_by uuid
                CONSTRAINT fk_document_created_by_principal
                REFERENCES principal (id) ON DELETE SET NULL,
            created_at timestamptz NOT NULL DEFAULT now(),
            updated_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT ck_document_from_pair CHECK ((from_kind IS NULL) = (from_id IS NULL)),
            CONSTRAINT ck_document_current CHECK (current >= 1),
            CONSTRAINT ck_document_format CHECK (format IN ('form', 'minutes'))
        )
        """
    )
    op.execute("CREATE INDEX IF NOT EXISTS ix_document_from ON document (from_kind, from_id)")
    op.execute(
        "CREATE UNIQUE INDEX IF NOT EXISTS uq_document_from_variant "
        "ON document (from_kind, from_id, coalesce(variant, '')) WHERE from_kind IS NOT NULL"
    )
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
            revision_id uuid
                CONSTRAINT fk_document_version_revision_id_config_revision
                REFERENCES config_revision (id) ON DELETE RESTRICT,
            content_hash text,
            dataset jsonb,
            fields jsonb,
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
                signature IN ('signed', 'valid', 'invalid', 'unknown_key', 'absent')
            ),
            CONSTRAINT ck_document_version_number CHECK (number >= 1)
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_document_version_document_id "
        "ON document_version (document_id)"
    )


def _types() -> None:
    """Make the types of the protocol, the plan and each Antragsart, each with revision 1."""
    op.execute(
        "INSERT INTO document_type (kind) SELECT k FROM (VALUES ('protocol'), ('plan')) v(k) "
        "WHERE NOT EXISTS (SELECT 1 FROM document_type t WHERE t.kind = v.k)"
    )
    op.execute(
        "INSERT INTO document_type (kind, application_type_id) "
        "SELECT 'application', a.id FROM application_type a WHERE NOT EXISTS "
        "(SELECT 1 FROM document_type t WHERE t.application_type_id = a.id)"
    )
    op.execute(_REVISION)
    op.execute(
        "UPDATE document_type t SET revision_id = c.id FROM config_revision c "
        "WHERE t.revision_id IS NULL AND c.entity_type = 'document_type' "
        "AND c.entity_id = t.id::text AND c.version = 1"
    )


def _protocol_documents() -> None:
    """Make the documents of each final protocol from its stored PDFs (spec 003361)."""
    for variant, column, size in (
        ("internal", "pdf_storage_key", "0"),
        ("public", "public_pdf_storage_key", "coalesce(p.public_pdf_size, 0)"),
    ):
        op.execute(
            f"""
            INSERT INTO document (number, format, type_id, from_kind, from_id, variant,
                                  current, rerender, created_at)
            SELECT (SELECT string_agg(substr('{_ALPHABET}', 1 + floor(random() * 31)::int, 1), '')
                    FROM generate_series(1, 8 + 0 * length(p.id::text))),
                   'minutes', (SELECT id FROM document_type WHERE kind = 'protocol'),
                   'protocol', p.id, '{variant}', 1, true, coalesce(p.finalized_at, now())
            FROM protocol p
            WHERE p.status = 'final' AND p.{column} IS NOT NULL
              AND NOT EXISTS (
                SELECT 1 FROM document d
                WHERE d.from_kind = 'protocol' AND d.from_id = p.id AND d.variant = '{variant}'
              )
            """
        )
        op.execute(
            f"""
            INSERT INTO document_version (document_id, number, origin, storage_key, size,
                                          signature, created_at)
            SELECT d.id, 1, 'generated', p.{column}, {size}, 'absent', d.created_at
            FROM document d JOIN protocol p ON p.id = d.from_id
            WHERE d.from_kind = 'protocol' AND d.variant = '{variant}'
              AND NOT EXISTS (SELECT 1 FROM document_version v WHERE v.document_id = d.id)
            """
        )


def _paperless() -> None:
    """Bind the filings of the old protocol PDFs (spec 003378); add the new switch."""
    op.execute(
        "ALTER TABLE paperless_settings ADD COLUMN IF NOT EXISTS file_documents boolean "
        "NOT NULL DEFAULT false"
    )
    op.execute(
        "ALTER TABLE paperless_settings ADD COLUMN IF NOT EXISTS documents_since timestamptz"
    )
    op.execute(
        "ALTER TABLE paperless_filing ADD COLUMN IF NOT EXISTS version_id uuid "
        "CONSTRAINT fk_paperless_filing_version_id_document_version "
        "REFERENCES document_version (id) ON DELETE SET NULL"
    )
    op.execute("ALTER TABLE paperless_filing DROP CONSTRAINT IF EXISTS ck_paperless_filing_kind")
    op.execute(
        "ALTER TABLE paperless_filing ADD CONSTRAINT ck_paperless_filing_kind CHECK "
        "(kind IN ('protocol','protocol_public','application','attachment','plan','document'))"
    )
    for kind, variant in (("protocol", "internal"), ("protocol_public", "public")):
        op.execute(
            f"""
            UPDATE paperless_filing f SET version_id = v.id
            FROM document d JOIN document_version v ON v.document_id = d.id AND v.number = 1
            WHERE f.kind = '{kind}' AND f.version_id IS NULL
              AND d.from_kind = 'protocol' AND d.from_id = f.element_id
              AND d.variant = '{variant}'
            """
        )


def upgrade() -> None:
    """Upgrade the schema to this revision."""
    _tables()
    _types()
    _protocol_documents()
    _paperless()
    op.execute("ALTER TABLE protocol ADD COLUMN IF NOT EXISTS signer_names JSONB")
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
    op.execute("ALTER TABLE protocol DROP COLUMN IF EXISTS signer_names")
    op.execute("DELETE FROM paperless_filing WHERE kind = 'document'")
    op.execute("ALTER TABLE paperless_filing DROP CONSTRAINT IF EXISTS ck_paperless_filing_kind")
    op.execute(
        "ALTER TABLE paperless_filing ADD CONSTRAINT ck_paperless_filing_kind CHECK "
        "(kind IN ('protocol','protocol_public','application','attachment','plan'))"
    )
    op.execute("ALTER TABLE paperless_filing DROP COLUMN IF EXISTS version_id")
    op.execute("ALTER TABLE paperless_settings DROP COLUMN IF EXISTS documents_since")
    op.execute("ALTER TABLE paperless_settings DROP COLUMN IF EXISTS file_documents")
    op.execute("DROP TABLE IF EXISTS document_version")
    op.execute("DROP TABLE IF EXISTS document")
    op.execute("DROP TABLE IF EXISTS document_type")
    op.execute("ALTER TABLE config_revision DISABLE TRIGGER trg_config_revision_no_delete")
    op.execute("DELETE FROM config_revision WHERE entity_type = 'document_type'")
    op.execute("ALTER TABLE config_revision ENABLE TRIGGER trg_config_revision_no_delete")
