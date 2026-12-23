"""The guard of the last person who manages the roles (spec 003916)."""

from __future__ import annotations

from collections.abc import AsyncGenerator
from contextlib import asynccontextmanager
from typing import Final

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams.holders import permission_holder_ids_stmt
from app.modules.teams.models import Team
from app.shared.errors import ConflictError

MANAGE_ROLES: Final = "org.admin.role.manage"


async def _managed(session: AsyncSession) -> bool:
    """Tell if an active account holds ``org.admin.role.manage`` today."""
    found = await session.scalar(permission_holder_ids_stmt(MANAGE_ROLES).limit(1))
    return found is not None


@asynccontextmanager
async def keeps_role_admin(session: AsyncSession) -> AsyncGenerator[None]:
    """Refuse the writes of the block when they take the last holder of the permission.

    The row of the root team stays locked until the commit, so two parallel requests that
    each take one of the last two holders run one after the other. A platform that had no
    holder before the block, such as a new one, is not refused.

    Raises:
        ConflictError: No active account holds ``org.admin.role.manage`` after the block
            (409 ``last_role_admin``).
    """
    await session.execute(
        select(Team.id).where(Team.is_root.is_(True)).with_for_update(key_share=True)
    )
    managed = await _managed(session)
    yield
    await session.flush()
    if managed and not await _managed(session):
        raise ConflictError("The last person who manages the roles stays.", code="last_role_admin")
