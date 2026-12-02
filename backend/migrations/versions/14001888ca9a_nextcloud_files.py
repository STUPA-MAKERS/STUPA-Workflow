"""Nextcloud: linked accounts and Nextcloud files as a kind of link end.

The upgrade (spec 003254, 003255, 003256):

1. creates ``nextcloud_account``: one row per person and cloud, with the user id in
   Nextcloud and the sealed token pair.
2. creates ``nextcloud_file``: one row per linked file, with the key of its cloud and its
   `fileId`, without a name or a path.
3. adds the kind ``nextcloud`` to the kind checks of ``link`` and adds the check
   ``ck_link_one_nextcloud``: two Nextcloud files do not link each other.
4. adds the trigger ``link_drop_ends`` to ``nextcloud_file``, so a deleted row takes its
   links with it.

Every step is idempotent. A fresh database already gets the tables and the checks from
the ``create_all`` baseline (0001), because the models sit in ``app.models``.

The downgrade removes the links with a Nextcloud end, because the old kind checks do not
accept them.

Revision ID: 14001888ca9a
Revises: 42c869a02abe
Create Date: 2026-12-02 23:30:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "14001888ca9a"
down_revision: str | None = "42c869a02abe"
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
    "ticket",
    "todo",
    "paperless",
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
        CREATE TABLE IF NOT EXISTS nextcloud_account (
            id uuid CONSTRAINT pk_nextcloud_account PRIMARY KEY DEFAULT gen_random_uuid(),
            principal_id uuid NOT NULL
                CONSTRAINT fk_nextcloud_account_principal_id_principal
                REFERENCES principal (id) ON DELETE CASCADE,
            cloud_key text NOT NULL,
            user_id text NOT NULL,
            display_name text NOT NULL DEFAULT '',
            access_token text,
            refresh_token text,
            expires_at timestamptz,
            linked_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_nextcloud_account_cloud UNIQUE (principal_id, cloud_key)
        )
        """
    )
    op.execute(
        "CREATE INDEX IF NOT EXISTS ix_nextcloud_account_principal_id "
        "ON nextcloud_account (principal_id)"
    )
    op.execute(
        """
        CREATE TABLE IF NOT EXISTS nextcloud_file (
            id uuid CONSTRAINT pk_nextcloud_file PRIMARY KEY,
            cloud_key text NOT NULL,
            file_id bigint NOT NULL,
            stored_at timestamptz NOT NULL DEFAULT now(),
            CONSTRAINT uq_nextcloud_file_ref UNIQUE (cloud_key, file_id)
        )
        """
    )
    _kind_checks((*_OLD, "nextcloud"))
    op.execute("ALTER TABLE link DROP CONSTRAINT IF EXISTS ck_link_one_nextcloud")
    op.execute(
        "ALTER TABLE link ADD CONSTRAINT ck_link_one_nextcloud "
        "CHECK (NOT (a_kind = 'nextcloud' AND b_kind = 'nextcloud'))"
    )
    op.execute("DROP TRIGGER IF EXISTS link_drop_ends ON nextcloud_file")
    op.execute(
        "CREATE TRIGGER link_drop_ends AFTER DELETE ON nextcloud_file "
        "FOR EACH ROW EXECUTE FUNCTION link_drop_ends('nextcloud')"
    )


def downgrade() -> None:
    """Downgrade the schema from this revision."""
    op.execute("DELETE FROM link WHERE a_kind = 'nextcloud' OR b_kind = 'nextcloud'")
    op.execute("ALTER TABLE link DROP CONSTRAINT IF EXISTS ck_link_one_nextcloud")
    _kind_checks(_OLD)
    op.execute("DROP TABLE IF EXISTS nextcloud_file")
    op.execute("DROP TABLE IF EXISTS nextcloud_account")
