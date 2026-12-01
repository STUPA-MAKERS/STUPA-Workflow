"""pretix and mollie review: texts, currency, the organizer of a link, one booking per payment.

- ``pretix_settings`` and ``mollie_settings`` get the texts of the bookings (spec 003243).
- ``pretix_event_link.organizer`` keeps the organizer of the connection at the moment of
  the link (spec 003083). An old link gets the organizer of the connection. The unique key
  moves from the slug to the organizer and the slug.
- ``pretix_booking`` books one row per payment (spec 003086): an old row of the source
  ``order`` becomes the source ``payment`` of the first payment of its order.
- ``mollie_payment``, ``mollie_move`` and ``mollie_settlement`` keep the currency of the
  amount (spec 003241). The old rows were read as euro.
- ``mollie_settings.read_error`` now holds ``part:cause`` per failed part (spec 003094);
  an old value is dropped.
- ``sales_sync_state`` keeps the start of the newest manual run (spec 003104).

Idempotent: a fresh database already has the new columns and the table from the
``create_all`` baseline (0001).

Revision ID: 42c869a02abe
Revises: 75d610e3b5f3
Create Date: 2026-12-01 22:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

from alembic import op

revision: str = "42c869a02abe"
down_revision: str | None = "75d610e3b5f3"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_UPGRADE: tuple[str, ...] = (
    "ALTER TABLE pretix_settings ADD COLUMN IF NOT EXISTS text_income TEXT",
    "ALTER TABLE pretix_settings ADD COLUMN IF NOT EXISTS text_refund TEXT",
    "ALTER TABLE mollie_settings ADD COLUMN IF NOT EXISTS text_fees TEXT",
    "ALTER TABLE mollie_settings ADD COLUMN IF NOT EXISTS text_unassigned TEXT",
    "ALTER TABLE mollie_settings ADD COLUMN IF NOT EXISTS text_refund TEXT",
    "ALTER TABLE mollie_settings ADD COLUMN IF NOT EXISTS text_chargeback TEXT",
    "UPDATE mollie_settings SET read_error = NULL",
    "ALTER TABLE mollie_payment ADD COLUMN IF NOT EXISTS currency TEXT NOT NULL DEFAULT 'EUR'",
    "ALTER TABLE mollie_move ADD COLUMN IF NOT EXISTS currency TEXT NOT NULL DEFAULT 'EUR'",
    "ALTER TABLE mollie_settlement ADD COLUMN IF NOT EXISTS currency TEXT NOT NULL DEFAULT 'EUR'",
    "ALTER TABLE pretix_event_link ADD COLUMN IF NOT EXISTS organizer TEXT",
    """
    UPDATE pretix_event_link SET organizer = COALESCE(
        (SELECT organizer FROM pretix_settings WHERE id = 1), ''
    ) WHERE organizer IS NULL
    """,
    "ALTER TABLE pretix_event_link ALTER COLUMN organizer SET NOT NULL",
    "ALTER TABLE pretix_event_link DROP CONSTRAINT IF EXISTS uq_pretix_event_link_slug",
    """
    DO $$ BEGIN
        IF NOT EXISTS (
            SELECT 1 FROM pg_constraint WHERE conname = 'uq_pretix_event_link_organizer_slug'
        ) THEN
            ALTER TABLE pretix_event_link ADD CONSTRAINT uq_pretix_event_link_organizer_slug
                UNIQUE (organizer, slug);
        END IF;
    END $$
    """,
    "ALTER TABLE pretix_booking DROP CONSTRAINT IF EXISTS ck_pretix_booking_source",
    """
    UPDATE pretix_booking SET source = 'payment', source_key = source_key || '-P1'
    WHERE source = 'order'
    """,
    """
    ALTER TABLE pretix_booking ADD CONSTRAINT ck_pretix_booking_source
        CHECK (source IN ('payment','refund'))
    """,
    """
    CREATE TABLE IF NOT EXISTS sales_sync_state (
            id INTEGER NOT NULL,
            manual_run_at TIMESTAMP WITH TIME ZONE,
            CONSTRAINT pk_sales_sync_state PRIMARY KEY (id),
            CONSTRAINT ck_sales_sync_state_singleton CHECK (id = 1)
    )
    """,
)

_DOWNGRADE: tuple[str, ...] = (
    "DROP TABLE IF EXISTS sales_sync_state",
    "ALTER TABLE pretix_booking DROP CONSTRAINT IF EXISTS ck_pretix_booking_source",
    """
    UPDATE pretix_booking SET source = 'order', source_key = left(source_key, -3)
    WHERE source = 'payment' AND source_key LIKE '%-P1'
    """,
    "DELETE FROM pretix_booking WHERE source = 'payment'",
    """
    ALTER TABLE pretix_booking ADD CONSTRAINT ck_pretix_booking_source
        CHECK (source IN ('order','refund'))
    """,
    """
    ALTER TABLE pretix_event_link
        DROP CONSTRAINT IF EXISTS uq_pretix_event_link_organizer_slug
    """,
    "ALTER TABLE pretix_event_link ADD CONSTRAINT uq_pretix_event_link_slug UNIQUE (slug)",
    "ALTER TABLE pretix_event_link DROP COLUMN IF EXISTS organizer",
    "ALTER TABLE mollie_settlement DROP COLUMN IF EXISTS currency",
    "ALTER TABLE mollie_move DROP COLUMN IF EXISTS currency",
    "ALTER TABLE mollie_payment DROP COLUMN IF EXISTS currency",
    "ALTER TABLE mollie_settings DROP COLUMN IF EXISTS text_chargeback",
    "ALTER TABLE mollie_settings DROP COLUMN IF EXISTS text_refund",
    "ALTER TABLE mollie_settings DROP COLUMN IF EXISTS text_unassigned",
    "ALTER TABLE mollie_settings DROP COLUMN IF EXISTS text_fees",
    "ALTER TABLE pretix_settings DROP COLUMN IF EXISTS text_refund",
    "ALTER TABLE pretix_settings DROP COLUMN IF EXISTS text_income",
)


def upgrade() -> None:
    """Add the texts, the currency, the organizer of a link and the state of the runs."""
    for stmt in _UPGRADE:
        op.execute(stmt)


def downgrade() -> None:
    """Drop the new columns and the table; the bookings of second payments go."""
    for stmt in _DOWNGRADE:
        op.execute(stmt)
