"""The substitutes of a team: the holders of a role with ``delegation.substitute``.

A substitute membership can name the voting members that it represents; an empty list
represents each voting member of the team (spec 003563). A role of the root team never
holds ``delegation.substitute`` (spec 003578), so only the roles of the team count.
"""

from __future__ import annotations

import uuid
from datetime import date
from itertools import groupby

from sqlalchemy import Select, any_, exists, literal, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.teams import holders
from app.modules.teams.models import Membership, MembershipRepresents, Role, RolePermission, Team

SUBSTITUTE = "delegation.substitute"


def substitute_memberships_stmt(
    team_ids: Select[uuid.UUID] | list[uuid.UUID] | None = None,
    *,
    on: date | None = None,
) -> Select[Membership]:
    """Select the substitute memberships that count on ``on``, of ``team_ids`` or of each team."""
    day = holders.local_today() if on is None else on
    roles = select(RolePermission.role_id).where(RolePermission.permission == SUBSTITUTE)
    # While the feature substitutes is off, the permission gives nothing (spec 003524).
    teams_on = select(Team.id).where(literal("substitutes") == any_(Team.features))
    stmt = (
        select(Membership)
        .join(Role, Role.id == Membership.role_id)
        .join(holders.ACCOUNT, holders.ACCOUNT.c.id == Membership.principal_id)
        .where(
            Role.id.in_(roles),
            Role.team_id.in_(teams_on),
            holders.valid_on(day),
            holders.account_counts(day),
        )
    )
    return stmt if team_ids is None else stmt.where(Role.team_id.in_(team_ids))


def _represents(member_id: uuid.UUID) -> object:
    """The condition: the membership represents ``member_id`` (an empty list is everyone)."""
    listed = select(MembershipRepresents.membership_id).where(
        MembershipRepresents.membership_id == Membership.id
    )
    return or_(
        ~exists(listed),
        exists(listed.where(MembershipRepresents.principal_id == member_id)),
    )


async def substitutes_for(
    session: AsyncSession, team_id: uuid.UUID, member_id: uuid.UUID
) -> set[uuid.UUID]:
    """Return each substitute who may represent ``member_id`` in the team today."""
    stmt = substitute_memberships_stmt([team_id]).where(_represents(member_id))  # type: ignore[arg-type]
    return {m.principal_id for m in (await session.execute(stmt)).scalars().all()}


async def substitute_ids(session: AsyncSession, team_id: uuid.UUID) -> set[uuid.UUID]:
    """Return each substitute of the team today."""
    stmt = substitute_memberships_stmt([team_id])
    return {m.principal_id for m in (await session.execute(stmt)).scalars().all()}


async def members_for_substitute(
    session: AsyncSession, team_id: uuid.UUID, substitute_id: uuid.UUID
) -> tuple[set[uuid.UUID], bool]:
    """Return the members that ``substitute_id`` may represent in the team today.

    Returns:
        The members of the lists, and True when a membership with an empty list lets the
        substitute represent each voting member.
    """
    memberships = (
        (
            await session.execute(
                substitute_memberships_stmt([team_id]).where(
                    Membership.principal_id == substitute_id
                )
            )
        ).scalars()
    ).all()
    if not memberships:
        return set(), False
    rows = (
        (
            await session.execute(
                select(MembershipRepresents.membership_id, MembershipRepresents.principal_id).where(
                    MembershipRepresents.membership_id.in_([m.id for m in memberships])
                )
            )
        )
        .tuples()
        .all()
    )
    listed = {mid for mid, _ in rows}
    return {pid for _, pid in rows}, any(m.id not in listed for m in memberships)


def substitute_team_ids_stmt(principal_id: object) -> Select[uuid.UUID]:
    """Select the teams in which ``principal_id`` is a substitute today."""
    inner = substitute_memberships_stmt().where(Membership.principal_id == principal_id).subquery()
    return select(Role.team_id).where(Role.id.in_(select(inner.c.role_id))).distinct()


async def substitute_team_ids_for_sub(session: AsyncSession, sub: str) -> set[uuid.UUID]:
    """Return the teams in which the account with ``sub`` is a substitute today."""
    account = await holders.account_id_of_sub(session, sub)
    if account is None:
        return set()
    return set((await session.execute(substitute_team_ids_stmt(account))).scalars().all())


async def substitute_memberships_of(
    session: AsyncSession, principal_id: uuid.UUID
) -> list[Membership]:
    """Return the substitute memberships that name ``principal_id`` as substitute or member."""
    represented = select(MembershipRepresents.membership_id).where(
        MembershipRepresents.principal_id == principal_id
    )
    stmt = substitute_memberships_stmt().where(
        or_(Membership.principal_id == principal_id, Membership.id.in_(represented))
    )
    return list((await session.execute(stmt)).scalars().all())


def substitute_or_represented_stmt(ids: list[uuid.UUID]) -> list[Select[uuid.UUID]]:
    """Select the accounts of ``ids`` that are a substitute or a represented member today."""
    inner = substitute_memberships_stmt().subquery()
    return [
        select(inner.c.principal_id).where(inner.c.principal_id.in_(ids)),
        select(MembershipRepresents.principal_id).where(
            MembershipRepresents.principal_id.in_(ids),
            MembershipRepresents.membership_id.in_(select(inner.c.id)),
        ),
    ]


async def represented_by(
    session: AsyncSession, membership_ids: list[uuid.UUID]
) -> dict[uuid.UUID, set[uuid.UUID]]:
    """Return the represented members of each membership (an empty list is missing)."""
    if not membership_ids:
        return {}
    rows = (
        (
            await session.execute(
                select(MembershipRepresents.membership_id, MembershipRepresents.principal_id).where(
                    MembershipRepresents.membership_id.in_(membership_ids)
                )
            )
        )
        .tuples()
        .all()
    )
    return {
        mid: {pid for _, pid in group}
        for mid, group in groupby(sorted(rows, key=lambda r: str(r[0])), key=lambda r: r[0])
    }
