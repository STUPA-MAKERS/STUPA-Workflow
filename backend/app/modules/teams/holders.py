"""The holder query: who holds a role or a permission in a team on a date (spec 003706).

Only this module reads the memberships. A membership counts on a date when the date is
in its term. For today or a later date an account that is not active or that is merged
does not count; for a date before today it does (spec 003557). "Today" is the day in
the time zone of the setting ``local_timezone``.

Each active account holds the role ``member`` of the root team without a row (spec
003540). That role gives ``team.view`` in the root team only. A permission of the scope
``team`` in a role of the root team acts in each team (spec 003538), but its holder is
no member of those teams (spec 003575). A permission that writes includes the one that
reads (spec 003577).
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable, Mapping
from dataclasses import dataclass
from datetime import date, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import (
    Boolean,
    ColumnElement,
    Select,
    Text,
    Uuid,
    and_,
    column,
    literal,
    or_,
    select,
    table,
    true,
    union,
)
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.modules.teams.models import Membership, MembershipRepresents, Role, RolePermission, Team
from app.modules.teams.terms import overlaps
from app.settings import get_settings
from app.shared.permissions import IMPLIED_PERMISSIONS, PERMISSION_SCOPE, with_implied

#: The columns of the accounts that the holder query reads. The module ``teams`` is the
#: lowest module, so it names the table instead of importing the model of ``auth``.
ACCOUNT = table(
    "principal",
    column("id", Uuid),
    column("active", Boolean),
    column("merged_into", Uuid),
    column("sub", Text),
)

#: The key of the role that each active account holds in the root team (spec 003540).
MEMBER_ROLE_KEY = "member"
#: The key of the role that holds each organisation permission (spec 003539).
ADMIN_ROLE_KEY = "admin"
#: The permission that the role ``member`` gives in the root team (spec 003540).
TEAM_VIEW = "team.view"


def local_today() -> date:
    """Return today in the time zone of the setting ``local_timezone``."""
    return datetime.now(ZoneInfo(get_settings().local_timezone)).date()


def _day(on: date | None) -> date:
    return local_today() if on is None else on


def valid_on(
    on: date | ColumnElement[date | None] | InstrumentedAttribute[date | None],
) -> ColumnElement[bool]:
    """The condition: the term of the membership holds ``on``, a day or a column of days."""
    return and_(
        Membership.valid_from <= on,
        or_(Membership.valid_until.is_(None), Membership.valid_until >= on),
    )


def account_counts(on: date) -> ColumnElement[bool]:
    """The condition on ``ACCOUNT``: the account counts on ``on`` (spec 003557)."""
    if on < local_today():
        return true()
    return and_(ACCOUNT.c.active.is_(True), ACCOUNT.c.merged_into.is_(None))


def holding_keys(permission: str) -> set[str]:
    """Return the keys whose holder holds ``permission`` (the key and its writers)."""
    return {permission} | {k for k, v in IMPLIED_PERMISSIONS.items() if v == permission}


def root_team_id_stmt() -> Select[uuid.UUID]:
    """Select the id of the root team."""
    return select(Team.id).where(Team.is_root.is_(True))


async def root_team_id(session: AsyncSession) -> uuid.UUID | None:
    """Return the id of the root team (None before the migration made it)."""
    return await session.scalar(root_team_id_stmt())


def membership_stmt(on: date) -> Select[Membership, Role]:
    """Select the memberships that count on ``on`` with their role."""
    return (
        select(Membership, Role)
        .join(Role, Role.id == Membership.role_id)
        .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
        .where(valid_on(on), account_counts(on))
    )


def _role_ids_with(permission: str) -> Select[uuid.UUID]:
    return select(RolePermission.role_id).where(
        RolePermission.permission.in_(holding_keys(permission))
    )


def role_holder_ids_stmt(role_ids: Collection[uuid.UUID], on: date) -> Select[uuid.UUID]:
    """Select the accounts that hold one of ``role_ids`` on ``on`` by a membership."""
    return (
        select(Membership.principal_id)
        .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
        .where(Membership.role_id.in_(role_ids), valid_on(on), account_counts(on))
    )


def _implicit_member_stmt(on: date) -> Select[uuid.UUID]:
    """Select the accounts that hold the role ``member`` of the root team without a row.

    The role belongs to each active account today. For a past date no account holds it
    without a row: the platform keeps no history of the accounts that were active then.
    """
    if on < local_today():
        return select(ACCOUNT.c.id).where(literal(False))
    return select(ACCOUNT.c.id).where(account_counts(on))


def permission_holder_ids_stmt(
    permission: str,
    team_id: uuid.UUID | None = None,
    *,
    on: date | None = None,
    through_root: bool = True,
) -> Select[uuid.UUID]:
    """Select the accounts that hold ``permission`` on ``on``.

    ``team_id`` names the team of a permission of the scope ``team``. A role of that
    team counts, and a role of the root team when ``through_root`` is true (spec
    003538). ``team_id`` None means the root team, so a permission of the scope
    ``organisation`` comes from the roles of the root team only (spec 003517).
    """
    day = _day(on)
    root = root_team_id_stmt().scalar_subquery()
    in_root = Role.team_id == root
    where_team = (
        in_root
        if team_id is None
        else or_(Role.team_id == team_id, *((in_root,) if through_root else ()))
    )
    roles = select(Role.id).where(where_team, Role.id.in_(_role_ids_with(permission)))
    member_gives = (
        select(literal(1))
        .select_from(Role)
        .where(in_root, Role.key == MEMBER_ROLE_KEY, Role.id.in_(_role_ids_with(permission)))
        .exists()
    )
    # The role member gives team.view in the root team only (spec 003540).
    member_holds = (
        (true() if team_id is None else literal(team_id) == root)
        if permission == TEAM_VIEW
        else and_(literal(team_id) == root, member_gives)
        if team_id is not None and not through_root
        else member_gives
    )
    stmt = union(
        role_holder_ids_stmt(roles, day),  # type: ignore[arg-type]
        _implicit_member_stmt(day).where(member_holds),
    ).subquery()
    return select(stmt.c[0])


async def permission_holder_ids(
    session: AsyncSession,
    permission: str,
    team_id: uuid.UUID | None = None,
    *,
    on: date | None = None,
    through_root: bool = True,
) -> set[uuid.UUID]:
    """Return the accounts of ``permission_holder_ids_stmt``."""
    stmt = permission_holder_ids_stmt(permission, team_id, on=on, through_root=through_root)
    return set((await session.execute(stmt)).scalars().all())


async def role_holder_ids(
    session: AsyncSession, role_id: uuid.UUID, *, on: date | None = None
) -> set[uuid.UUID]:
    """Return the accounts that hold the role ``role_id`` on ``on``."""
    day = _day(on)
    role = await session.get(Role, role_id)
    if role is None:
        return set()
    if role.key == MEMBER_ROLE_KEY and await _is_root(session, role.team_id):
        return set((await session.execute(_implicit_member_stmt(day))).scalars().all())
    return set((await session.execute(role_holder_ids_stmt([role_id], day))).scalars().all())


async def _is_root(session: AsyncSession, team_id: uuid.UUID) -> bool:
    return bool(await session.scalar(select(Team.is_root).where(Team.id == team_id)))


def no_substitute_role() -> ColumnElement[bool]:
    """The condition: the role does not hold ``team.vote.substitute`` (spec 003563)."""
    return Role.id.not_in(
        select(RolePermission.role_id).where(RolePermission.permission == "team.vote.substitute")
    )


@dataclass(frozen=True, slots=True)
class MemberTerm:
    """One term of a member of a team, also an ended or a later one."""

    principal_id: uuid.UUID
    role_key: str
    role_name: Mapping[str, str]
    valid_from: date
    valid_until: date | None
    active: bool

    def counts_on(self, day: date) -> bool:
        """Tell if the person is a member on ``day`` (spec 003557)."""
        return overlaps(self.valid_from, self.valid_until, day, day) and (
            self.active or day < local_today()
        )


async def member_terms(session: AsyncSession, team_id: uuid.UUID) -> tuple[MemberTerm, ...]:
    """Return each term of the members of the team, the substitutes apart, oldest first."""
    rows = await session.execute(
        select(
            Membership.principal_id,
            Role.key,
            Role.name_i18n,
            Membership.valid_from,
            Membership.valid_until,
            and_(ACCOUNT.c.active.is_(True), ACCOUNT.c.merged_into.is_(None)),
        )
        .join(Role, Role.id == Membership.role_id)
        .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
        .where(Role.team_id == team_id, no_substitute_role())
        .order_by(Membership.valid_from, Membership.id)
    )
    return tuple(
        MemberTerm(pid, key, dict(names or {}), start, end, bool(active))
        for pid, key, names, start, end, active in rows.tuples()
    )


def member_ids_stmt(
    team_ids: Collection[uuid.UUID], *, on: date | None = None, substitutes: bool = True
) -> Select[uuid.UUID]:
    """Select the members of ``team_ids``: a membership of a role of the team counts.

    The implicit role ``member`` of the root team is no membership (spec 003540), and a
    role of the root team makes nobody a member of a different team (spec 003575).
    With ``substitutes`` false, a role that holds ``team.vote.substitute`` makes no
    member, so a list can show the substitutes apart (spec 003563).
    """
    day = _day(on)
    return (
        select(Membership.principal_id)
        .join(Role, Role.id == Membership.role_id)
        .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
        .where(
            Role.team_id.in_(team_ids),
            valid_on(day),
            account_counts(day),
            *(() if substitutes else (no_substitute_role(),)),
        )
        .distinct()
    )


async def member_ids(
    session: AsyncSession, team_ids: Collection[uuid.UUID], *, on: date | None = None
) -> set[uuid.UUID]:
    """Return the members of ``team_ids`` on ``on``."""
    if not team_ids:
        return set()
    return set((await session.execute(member_ids_stmt(team_ids, on=on))).scalars().all())


def team_ids_of_account_stmt(
    principal_id: uuid.UUID, *, on: date | None = None, permission: str | None = None
) -> Select[uuid.UUID]:
    """Select the teams of which the account is a member on ``on``.

    With ``permission``, only the teams where a role of the team gives it to the account.
    """
    day = _day(on)
    return (
        select(Role.team_id)
        .join(Membership, Membership.role_id == Role.id)
        .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
        .where(Membership.principal_id == principal_id, valid_on(day), account_counts(day))
        .where(*([] if permission is None else [Role.id.in_(_role_ids_with(permission))]))
        .distinct()
    )


async def team_ids_of_account(
    session: AsyncSession,
    principal_id: uuid.UUID,
    *,
    on: date | None = None,
    permission: str | None = None,
) -> frozenset[uuid.UUID]:
    """Return the teams of which the account is a member on ``on``.

    With ``permission``, only the teams where a role of the team gives it to the account.
    """
    stmt = team_ids_of_account_stmt(principal_id, on=on, permission=permission)
    return frozenset((await session.execute(stmt)).scalars().all())


async def held_roles(
    session: AsyncSession, principal_id: uuid.UUID, *, on: date | None = None
) -> list[Role]:
    """Return the roles that the account holds on ``on``, the implicit ``member`` included."""
    day = _day(on)
    rows = (
        await session.execute(membership_stmt(day).where(Membership.principal_id == principal_id))
    ).all()
    member = await _implicit_member_role(session, principal_id, day)
    implicit = {} if member is None else {member.id: member}
    return list(({role.id: role for _, role in rows} | implicit).values())


async def _implicit_member_role(
    session: AsyncSession, principal_id: uuid.UUID, day: date
) -> Role | None:
    """Return the role ``member`` of the root team when the account counts on ``day``."""
    root = await root_team_id(session)
    if root is None or day < local_today():
        return None
    counts = await session.scalar(
        select(ACCOUNT.c.id).where(ACCOUNT.c.id == principal_id, account_counts(day))
    )
    if counts is None:
        return None
    return await session.scalar(
        select(Role).where(Role.team_id == root, Role.key == MEMBER_ROLE_KEY)
    )


async def permissions_by_team(
    session: AsyncSession,
    principal_id: uuid.UUID,
    *,
    on: date | None = None,
    member_view: bool = True,
) -> dict[uuid.UUID, frozenset[str]]:
    """Return the permissions that the account holds in each team on ``on``.

    The permissions of the root team stand under the id of the root team; the caller
    applies them to each team (spec 003538). The role ``member`` of the root team adds
    ``team.view`` there (spec 003540), unless ``member_view`` is false: that ``team.view``
    reads only the root team, so the login keeps it apart from the rights for each team.
    """
    roles = await held_roles(session, principal_id, on=on)
    if not roles:
        return {}
    perms = await role_permissions(session, [r.id for r in roles])
    root = await root_team_id(session)

    def given(role: Role) -> frozenset[str]:
        view = member_view and role.team_id == root and role.key == MEMBER_ROLE_KEY
        return perms.get(role.id, frozenset()) | ({TEAM_VIEW} if view else set())

    return {
        tid: frozenset(with_implied(set().union(*(given(r) for r in roles if r.team_id == tid))))
        for tid in {r.team_id for r in roles}
    }


async def role_permissions(
    session: AsyncSession, role_ids: Iterable[uuid.UUID]
) -> Mapping[uuid.UUID, frozenset[str]]:
    """Return the permissions of each role of ``role_ids``."""
    ids = list(role_ids)
    if not ids:
        return {}
    rows = await session.execute(
        select(RolePermission.role_id, RolePermission.permission).where(
            RolePermission.role_id.in_(ids)
        )
    )
    pairs = rows.tuples().all()
    return {rid: frozenset(perm for r, perm in pairs if r == rid) for rid in {r for r, _ in pairs}}


def is_team_permission(permission: str) -> bool:
    """Tell if ``permission`` has the scope ``team``."""
    return PERMISSION_SCOPE.get(permission) == "team"


def represented_ids_stmt(membership_ids: Select[uuid.UUID]) -> Select[uuid.UUID]:
    """Select the members that the memberships of ``membership_ids`` represent."""
    return select(MembershipRepresents.principal_id).where(
        MembershipRepresents.membership_id.in_(membership_ids)
    )


async def account_id_of_sub(session: AsyncSession, sub: str) -> uuid.UUID | None:
    """Return the id of the account that counts today with the subject ``sub``."""
    return await session.scalar(
        select(ACCOUNT.c.id).where(ACCOUNT.c.sub == sub, account_counts(local_today()))
    )


def voting_member_ids_stmt(team_id: uuid.UUID, *, on: date | None = None) -> Select[uuid.UUID]:
    """Select the members of a team who hold ``team.vote.cast`` in it by an own role.

    They count for the members, the quorum and the mails of a team with meetings
    (spec 003563). A team without meetings counts each member (spec 003579).
    """
    return permission_holder_ids_stmt("team.vote.cast", team_id, on=on, through_root=False)


async def member_permissions(
    session: AsyncSession, team_id: uuid.UUID, *, on: date | None = None
) -> dict[uuid.UUID, frozenset[str]]:
    """Return the permissions of each member of the team from its own roles of the team."""
    day = _day(on)
    rows = (
        (
            await session.execute(
                select(Membership.principal_id, Membership.role_id)
                .join(Role, Role.id == Membership.role_id)
                .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
                .where(Role.team_id == team_id, valid_on(day), account_counts(day))
            )
        )
        .tuples()
        .all()
    )
    perms = await role_permissions(session, {rid for _, rid in rows})
    return {
        pid: frozenset(
            with_implied(set().union(*(perms.get(rid, frozenset()) for p, rid in rows if p == pid)))
        )
        for pid in {p for p, _ in rows}
    }


async def chair_role_id(session: AsyncSession, team_id: uuid.UUID) -> uuid.UUID | None:
    """Return the Vorsitz role of the team (spec 003381)."""
    return await session.scalar(select(Team.chair_role_id).where(Team.id == team_id))


async def counted_member_ids_stmt(
    session: AsyncSession, team_id: uuid.UUID, *, on: date | None = None
) -> Select[uuid.UUID]:
    """Select the members that a team counts and mails.

    A team with meetings counts the holders of ``team.vote.cast``; a team without meetings
    counts each member (spec 003563).
    """
    features = await session.scalar(select(Team.features).where(Team.id == team_id))
    if features is not None and "meetings" in features:
        return voting_member_ids_stmt(team_id, on=on)
    return member_ids_stmt([team_id], on=on)


def _uuid_or_none(text: str) -> uuid.UUID | None:
    """Return the UUID that ``text`` spells, else None."""
    try:
        return uuid.UUID(text)
    except ValueError:
        return None


async def role_ids_by_ref(session: AsyncSession, ref: str) -> set[uuid.UUID]:
    """Return the role of a reference: a role id, else the key of a role of the root team."""
    role_id = _uuid_or_none(ref)
    if role_id is not None:
        found = await session.scalar(select(Role.id).where(Role.id == role_id))
        return {found} if found is not None else set()
    rows = (
        await session.execute(
            select(Role.id).where(Role.key == ref, Role.team_id.in_(root_team_id_stmt()))
        )
    ).scalars()
    return set(rows.all())


async def role_ref_holder_ids(
    session: AsyncSession, ref: str, *, on: date | None = None
) -> set[uuid.UUID]:
    """Return the holders of the role of the reference ``ref`` on ``on``."""
    return set().union(
        *[await role_holder_ids(session, rid, on=on) for rid in await role_ids_by_ref(session, ref)]
    )


async def role_refs_by_account(
    session: AsyncSession, account_ids: Collection[uuid.UUID], *, on: date | None = None
) -> dict[uuid.UUID, frozenset[str]]:
    """Return per account the references of its roles on ``on`` (spec 003707).

    A reference is the id of a held role, and the key of a held role of the root team,
    so a guard ``roleIs`` with a key of the root team works as before.
    """
    if not account_ids:
        return {}
    day = _day(on)
    root = await root_team_id(session)
    rows = (
        (
            await session.execute(
                select(Membership.principal_id, Role.id, Role.key, Role.team_id)
                .join(Role, Role.id == Membership.role_id)
                .join(ACCOUNT, ACCOUNT.c.id == Membership.principal_id)
                .where(Membership.principal_id.in_(account_ids), valid_on(day), account_counts(day))
            )
        )
        .tuples()
        .all()
    )
    out: dict[uuid.UUID, set[str]] = {pid: set() for pid in account_ids}
    for pid, rid, key, team in rows:
        out[pid].add(str(rid))
        if team == root:
            out[pid].add(key)
    if root is not None and day >= local_today():
        member = await session.scalar(
            select(Role.id).where(Role.team_id == root, Role.key == MEMBER_ROLE_KEY)
        )
        counting = set(
            (
                (
                    await session.execute(
                        select(ACCOUNT.c.id).where(
                            ACCOUNT.c.id.in_(account_ids), account_counts(day)
                        )
                    )
                ).scalars()
            ).all()
        )
        for pid in counting:
            out[pid].add(MEMBER_ROLE_KEY)
            if member is not None:
                out[pid].add(str(member))
    return {pid: frozenset(refs) for pid, refs in out.items()}


async def role_refs_of_sub(session: AsyncSession, sub: str | None) -> frozenset[str]:
    """Return the references of the roles of the account with the subject ``sub``."""
    if not sub:
        return frozenset()
    account = await account_id_of_sub(session, sub)
    if account is None:
        return frozenset()
    return (await role_refs_by_account(session, [account])).get(account, frozenset())


#: The roles of a new team (spec 003545): key, names, permissions.
NEW_TEAM_ROLES: tuple[tuple[str, dict[str, str], tuple[str, ...]], ...] = (
    (
        "leitung",
        {"de": "Leitung", "en": "Lead"},
        (
            "team.view",
            "team.board.view",
            "team.board.edit",
            "team.role.manage",
            "team.board.configure",
            "team.info.edit",
        ),
    ),
    (
        "mitglied",
        {"de": "Mitglied", "en": "Member"},
        ("team.view", "team.board.view", "team.board.edit"),
    ),
)


async def make_new_team_roles(session: AsyncSession, team_id: uuid.UUID) -> uuid.UUID | None:
    """Make the roles "Leitung" and "Mitglied" of a new team (spec 003545).

    The new team has no member: the person who makes it gets no membership. The
    caller commits.

    Returns:
        The id of the role "Leitung", or None when the team had a role already.
    """
    if await session.scalar(select(Role.id).where(Role.team_id == team_id)) is not None:
        return None
    roles = [
        Role(team_id=team_id, key=key, name_i18n=dict(names), source="manual")
        for key, names, _ in NEW_TEAM_ROLES
    ]
    session.add_all(roles)
    await session.flush()
    session.add_all(
        RolePermission(role_id=role.id, permission=p)
        for role, (_, _, perms) in zip(roles, NEW_TEAM_ROLES, strict=True)
        for p in perms
    )
    await session.flush()
    return roles[0].id if roles else None
