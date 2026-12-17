"""The memberships of an erased account (spec 003558)."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import delete, or_, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams.holders import local_today
from app.modules.teams.models import Membership, MembershipRepresents


async def end_memberships_of(session: AsyncSession, principal_id: uuid.UUID) -> None:
    """End the memberships of an erased account and keep them as history.

    A running membership ends yesterday, a membership that starts today or later goes
    (spec 003552). The account leaves each list of represented persons (spec 003563).
    The function does not commit.
    """
    today = local_today()
    mine = Membership.principal_id == principal_id
    await session.execute(
        delete(Membership)
        .where(mine, Membership.valid_from >= today)
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        update(Membership)
        .where(mine, or_(Membership.valid_until.is_(None), Membership.valid_until >= today))
        .values(valid_until=today - timedelta(days=1))
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        delete(MembershipRepresents)
        .where(MembershipRepresents.principal_id == principal_id)
        .execution_options(synchronize_session=False)
    )
