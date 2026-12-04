"""pretix series dates: a link to one date, the weights of the dates of an order.

- ``pretix_event_link`` gets ``subevent_id``, ``subevent_name`` and ``subevent_date``
  (spec 003083). The unique key moves from the organizer and the slug to the organizer,
  the slug and the date, with NULLS NOT DISTINCT, so the whole event stays unique.
- ``pretix_order_dates`` keeps the weights of the dates of an order of a linked date
  (spec 003296), so a Mollie payment finds its dates (spec 003095).
- ``mollie_payment.order_code`` keeps the code of the order of the metadata. An old
  payment of a pretix shop has none, so the next read reads it again (spec 003094).

Idempotent, because a fresh database gets the tables from the ``create_all`` baseline (0001).

Revision ID: 31e8e4609b1a
Revises: 4d203bb210d7
Create Date: 2026-12-04 11:30:00
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "31e8e4609b1a"
down_revision: str | None = "4d203bb210d7"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UP = (
    "ALTER TABLE pretix_event_link ADD COLUMN IF NOT EXISTS subevent_id INTEGER",
    "ALTER TABLE pretix_event_link ADD COLUMN IF NOT EXISTS subevent_name TEXT",
    "ALTER TABLE pretix_event_link ADD COLUMN IF NOT EXISTS subevent_date DATE",
    "ALTER TABLE pretix_event_link DROP CONSTRAINT IF EXISTS uq_pretix_event_link_organizer_slug",
    """
    DO $$ BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint
            WHERE conname = 'uq_pretix_event_link_organizer_slug_date'
        ) THEN
            ALTER TABLE pretix_event_link ADD CONSTRAINT uq_pretix_event_link_organizer_slug_date
                UNIQUE NULLS NOT DISTINCT (organizer, slug, subevent_id);
        END IF;
    END $$
    """,
    """
    CREATE TABLE IF NOT EXISTS pretix_order_dates (
        id UUID NOT NULL,
        organizer TEXT NOT NULL,
        slug TEXT NOT NULL,
        code TEXT NOT NULL,
        weights JSONB NOT NULL,
        updated_at TIMESTAMP WITH TIME ZONE DEFAULT now() NOT NULL,
        CONSTRAINT pk_pretix_order_dates PRIMARY KEY (id),
        CONSTRAINT uq_pretix_order_dates_code UNIQUE (organizer, slug, code)
    )
    """,
    "ALTER TABLE mollie_payment ADD COLUMN IF NOT EXISTS order_code TEXT",
)

_DOWN = (
    "ALTER TABLE mollie_payment DROP COLUMN IF EXISTS order_code",
    "DROP TABLE IF EXISTS pretix_order_dates",
    "DELETE FROM pretix_event_link WHERE subevent_id IS NOT NULL",
    """
    ALTER TABLE pretix_event_link
        DROP CONSTRAINT IF EXISTS uq_pretix_event_link_organizer_slug_date
    """,
    """
    ALTER TABLE pretix_event_link ADD CONSTRAINT uq_pretix_event_link_organizer_slug
        UNIQUE (organizer, slug)
    """,
    "ALTER TABLE pretix_event_link DROP COLUMN IF EXISTS subevent_date",
    "ALTER TABLE pretix_event_link DROP COLUMN IF EXISTS subevent_name",
    "ALTER TABLE pretix_event_link DROP COLUMN IF EXISTS subevent_id",
)


def upgrade() -> None:
    """Add the date of a link, the order weights and the order code of a payment."""
    for statement in _UP:
        op.execute(statement)


def downgrade() -> None:
    """Drop them again; a link to a date goes, because the old key allows one per event."""
    for statement in _DOWN:
        op.execute(statement)
