"""Document versions store the public key of their signer.

The upgrade adds the columns ``signer_key`` and ``signer_name`` to ``document_version``
(spec 003474). Each version with the state ``signed`` was made with the key of the
platform, so the upgrade writes the public key and the name of the current
``DOCUMENT_SIGNING_KEY`` into them. Without a key in the settings the columns stay NULL.
The step is idempotent.

The downgrade drops the columns.

Revision ID: 8c82b18747ce
Revises: 57ec84701455
Create Date: 2026-12-14 15:00:00.000000
"""

from __future__ import annotations

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

from app.modules.document_store.signing import public_key
from app.settings import get_settings

revision: str = "8c82b18747ce"
down_revision: str | None = "57ec84701455"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    """Add the signer columns and fill them for the versions of the platform."""
    op.execute(
        """
        ALTER TABLE document_version
            ADD COLUMN IF NOT EXISTS signer_key text,
            ADD COLUMN IF NOT EXISTS signer_name text
        """
    )
    settings = get_settings()
    if not settings.document_signing_key:
        return
    op.get_bind().execute(
        sa.text(
            "UPDATE document_version SET signer_key = :key, signer_name = :name "
            "WHERE signature = 'signed' AND signer_key IS NULL"
        ),
        {"key": public_key(settings), "name": settings.document_signing_key_name or ""},
    )


def downgrade() -> None:
    """Drop the signer columns."""
    op.execute(
        """
        ALTER TABLE document_version
            DROP COLUMN IF EXISTS signer_key,
            DROP COLUMN IF EXISTS signer_name
        """
    )
