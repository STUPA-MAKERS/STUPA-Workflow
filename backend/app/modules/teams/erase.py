"""The memberships of an erased account (spec 003558)."""

from __future__ import annotations

import uuid
from datetime import timedelta

from sqlalchemy import ColumnElement, delete, exists, or_, select, update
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
    await leave_lists(session, MembershipRepresents.principal_id == principal_id)


async def leave_lists(session: AsyncSession, gone: ColumnElement[bool]) -> None:
    """Delete the rows ``gone`` of the lists of represented persons.

    A membership whose list loses its last person ends with the rule of the removal: a
    running one ends yesterday, one that starts today or later goes (spec 003563, 003552).
    It does not become the substitute of each member. A membership with the source
    ``oidc`` stays in each case, with the mark ``sync_stopped``, so the OIDC sync does not
    start it again with an empty list: one that started today is kept as the one day
    before. The function does not commit.
    """
    today = local_today()
    listed = (await session.scalars(select(MembershipRepresents.membership_id).where(gone))).all()
    await session.execute(
        delete(MembershipRepresents).where(gone).execution_options(synchronize_session=False)
    )
    emptied = Membership.id.in_(listed) & ~exists().where(
        MembershipRepresents.membership_id == Membership.id
    )
    yesterday = today - timedelta(days=1)
    from_sync = Membership.source == "oidc"
    await session.execute(
        update(Membership)
        .where(emptied, from_sync, Membership.valid_from >= today)
        .values(valid_from=yesterday, valid_until=yesterday, sync_stopped=True)
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        delete(Membership)
        .where(emptied, ~from_sync, Membership.valid_from >= today)
        .execution_options(synchronize_session=False)
    )
    await session.execute(
        update(Membership)
        .where(emptied, or_(Membership.valid_until.is_(None), Membership.valid_until >= today))
        .values(valid_until=yesterday, sync_stopped=from_sync)
        .execution_options(synchronize_session=False)
    )
