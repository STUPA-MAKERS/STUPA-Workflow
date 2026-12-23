"""Doubles for the live-vote socket."""

from __future__ import annotations

import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.principal import Principal
from app.modules.livevote import connection


def keep_rights(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let a cast act with the principal of the handshake while the session finds an account."""

    async def acting(db: AsyncSession, held: Principal) -> Principal | None:
        return held if await db.scalar(connection.account_stmt(held.sub)) else None

    monkeypatch.setattr(connection, "acting_principal", acting)
