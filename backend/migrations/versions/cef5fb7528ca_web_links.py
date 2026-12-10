"""Web links: linked web addresses as a kind of link end, and the right of "Link-Hosts".

The upgrade (spec 003390, 003394):

1. creates ``linked_url``: one row per linked address, with its normal form, its host
   and the title that a person typed.
2. adds the kind ``url`` to the kind checks of ``link`` and adds the check
   ``ck_link_one_url``: two addresses do not link each other.
3. adds the trigger ``link_drop_ends`` to ``linked_url``, so a deleted row takes its links
   with it, and the trigger ``link_drop_url`` to ``link``, so the last deleted link of an
   address takes its row with it.
4. grants ``admin.link_hosts`` to the ``admin`` role. The list itself lives in the
   branding of ``site_config_version`` and needs no column.

Every step is idempotent. A fresh database already gets the table and the checks from
the ``create_all`` baseline (0001), because the model sits in ``app.models``.

The downgrade removes the links with an address end, because the old kind checks do not
accept them.

Revision ID: cef5fb7528ca
Revises: 5c8d1e7a3f26
Create Date: 2026-12-09 21:30:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "cef5fb7528ca"
down_revision: str | None = "5c8d1e7a3f26"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

#: The link kinds before this revision.
_OLD: tuple[str, ...] = (
    "application",
    "meeting",
    "agenda_item",
    "protocol",
    "vote",
    "appointment",
    "gremium",
    "invoice",
    "expense",
    "order",
    "event",
    "budget",
    "plan_version",
    "todo",
    "document",
    "paperless",
    "nextcloud",
)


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
        CREATE TABLE IF NOT EXISTS linked_url (
            id uuid CONSTRAINT pk_linked_url PRIMARY KEY,
            url text NOT NULL CONSTRAINT uq_linked_url_url UNIQUE,
            host text NOT NULL,
            title text,
            stored_at timestamptz NOT NULL DEFAULT now()
        )
        """
    )
    _kind_checks((*_OLD, "url"))
    op.execute("ALTER TABLE link DROP CONSTRAINT IF EXISTS ck_link_one_url")
    op.execute(
        "ALTER TABLE link ADD CONSTRAINT ck_link_one_url "
        "CHECK (NOT (a_kind = 'url' AND b_kind = 'url'))"
    )
    op.execute("DROP TRIGGER IF EXISTS link_drop_ends ON linked_url")
    op.execute(
        "CREATE TRIGGER link_drop_ends AFTER DELETE ON linked_url "
        "FOR EACH ROW EXECUTE FUNCTION link_drop_ends('url')"
    )
    op.execute(
        """
        CREATE OR REPLACE FUNCTION link_drop_url() RETURNS trigger
        LANGUAGE plpgsql AS $$
        BEGIN
            DELETE FROM linked_url u
            WHERE ((OLD.a_kind = 'url' AND u.id = OLD.a_id)
                   OR (OLD.b_kind = 'url' AND u.id = OLD.b_id))
              AND NOT EXISTS (
                  SELECT 1 FROM link l
                  WHERE (l.a_kind = 'url' AND l.a_id = u.id)
                     OR (l.b_kind = 'url' AND l.b_id = u.id)
              );
            RETURN NULL;
        END
        $$
        """
    )
    op.execute("DROP TRIGGER IF EXISTS link_drop_url ON link")
    op.execute(
        "CREATE TRIGGER link_drop_url AFTER DELETE ON link "
        "FOR EACH ROW WHEN (OLD.a_kind = 'url' OR OLD.b_kind = 'url') "
        "EXECUTE FUNCTION link_drop_url()"
    )
    op.execute(
        "INSERT INTO role_permission (role_id, permission) "
        "SELECT r.id, 'admin.link_hosts' FROM role r "
        "WHERE r.key = 'admin' "
        "ON CONFLICT DO NOTHING"
    )


def downgrade() -> None:
    """Downgrade the schema from this revision."""
    op.execute("DELETE FROM role_permission WHERE permission = 'admin.link_hosts'")
    op.execute("DROP TRIGGER IF EXISTS link_drop_url ON link")
    op.execute("DROP FUNCTION IF EXISTS link_drop_url()")
    op.execute("DELETE FROM link WHERE a_kind = 'url' OR b_kind = 'url'")
    op.execute("ALTER TABLE link DROP CONSTRAINT IF EXISTS ck_link_one_url")
    _kind_checks(_OLD)
    op.execute("DROP TABLE IF EXISTS linked_url")
