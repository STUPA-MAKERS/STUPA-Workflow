"""The writes and reads of the roles, the memberships and the OIDC mappings.

Rights (specs 003506, 003546, 003547, 003548, 003583):

* roles — ``org.admin.role.manage`` makes, changes and deletes each role; ``team.role.manage`` in a
  team the roles of the team, but no role with ``team.vote.cast`` or ``team.vote.substitute``,
  and no source ``oidc``. Only ``org.admin.role.manage`` acts on a role of the root team and on
  a role that holds an organisation permission, and only it gives such a permission:
  ``team.role.manage`` from a role of the root team acts in each other team, not in the root
  team itself. Without this rule its holder could give the own role each admin right.
* memberships by hand — only of a role with the source ``manual``: ``org.admin.office.assign``
  for each such role, ``team.role.manage`` in a team for its roles without ``team.vote.cast`` and
  ``team.vote.substitute``, and not for a role of the root team. A role with a
  sensitive permission only by ``org.admin.role.manage``.
  ``org.admin.office.assign`` without ``org.admin.role.manage`` does not add or change an own
  membership.
* OIDC mappings — only ``org.admin.role.manage``.

Each write goes into the audit log. No method commits; the router commits.
"""

from __future__ import annotations

import uuid
from collections.abc import Collection, Iterable
from datetime import date, timedelta

from sqlalchemy import delete, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.models import AuditEntry
from app.modules.audit.service import record as audit_record
from app.modules.auth import policy
from app.modules.auth.membership_sync import sync_all_memberships
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.people import active_people
from app.modules.auth.policy import ADMIN_OFFICES, ADMIN_ROLES, TEAM_ROLES
from app.modules.auth.principal import Principal
from app.modules.flow.models import FlowVersion, Transition
from app.modules.roles.schemas import (
    HolderOut,
    MembershipCreate,
    MembershipOut,
    MembershipPatch,
    OidcMappingCreate,
    OidcMappingOut,
    PermissionOut,
    RoleCreate,
    RoleOut,
    RolePatch,
    RoleTeamOut,
)
from app.modules.teams import features, holders
from app.modules.teams.last_admin import keeps_role_admin
from app.modules.teams.members import team_infos
from app.modules.teams.models import (
    Membership,
    MembershipRepresents,
    OidcMapping,
    Role,
    RolePermission,
    Team,
)
from app.modules.teams.terms import most_on_one_day, overlaps
from app.modules.todos.models import TodoBoard
from app.modules.todos.service import TodoMail
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError, ValidationProblem
from app.shared.guards import guard_role_refs
from app.shared.permissions import (
    ADMIN_OPTIONAL_PERMISSIONS,
    ORGANISATION_PERMISSIONS,
    PERMISSION_CATALOGUE,
    PERMISSION_SCOPE,
    ROOT_FORBIDDEN_PERMISSIONS,
    SENSITIVE_PERMISSIONS,
    VOTING_PERMISSIONS,
)

TEAM_VIEW = "team.view"
SUBSTITUTE = "team.vote.substitute"
#: The permissions of a role that only ``org.admin.role.manage`` changes and deletes: the
#: voting keys (spec 003546) and each organisation permission.
_ADMIN_ONLY = VOTING_PERMISSIONS | frozenset(ORGANISATION_PERMISSIONS)
_DAYS_IN_MONTH = (31, 29, 31, 30, 31, 30, 31, 31, 30, 31, 30, 31)


def _iso(day: date | None) -> str | None:
    return day.isoformat() if day is not None else None


def _day(raw: object) -> date | None:
    return date.fromisoformat(raw) if isinstance(raw, str) else None


def _invalid(field: str, msg: str, code: str | None = None) -> ValidationProblem:
    return ValidationProblem(msg, code=code, errors=[{"field": field, "msg": msg}])


TODO_READ = "team.board.view"


def _keys(perms: Iterable[str]) -> str | None:
    """Return the permission keys as one sorted text for an audit entry, None for none."""
    return ", ".join(sorted(perms)) or None


def _write(row: object, **values: object) -> None:
    """Write the columns of a row that the session flushes."""
    for name, value in values.items():
        setattr(row, name, value)


class RoleService:
    """The role, membership and mapping requests of one session."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to the session of the request."""
        self.session = session
        #: The mails ``todo_board_added`` that the router sends after the commit.
        self.outbox: list[TodoMail] = []

    # ----- helpers -----

    async def _audit(
        self, actor: Principal, target_type: str, target_id: object, **data: str | int | None
    ) -> None:
        await audit_record(
            self.session,
            actor=actor.sub,
            action=AuditAction.ROLE_CHANGE,
            target_type=target_type,
            target_id=str(target_id),
            data={k: v for k, v in data.items() if v is not None},
        )

    async def _role(self, role_id: uuid.UUID, *, lock: bool = False) -> Role:
        """Load a role; ``lock`` holds its row until the commit.

        Each write of a membership of the role and each change of its holder limit
        takes the lock first. Two parallel requests then check the holder limit and
        the overlap rule one after the other (specs 003505, 003550).
        """
        role = await self.session.get(
            Role, role_id, with_for_update=lock or None, populate_existing=lock
        )
        if role is None:
            raise NotFoundError(f"role {role_id} not found")
        return role

    async def _team(self, team_id: uuid.UUID) -> Team:
        team = await self.session.get(Team, team_id)
        if team is None:
            raise NotFoundError(f"team {team_id} not found")
        return team

    async def _perms(self, role_id: uuid.UUID) -> set[str]:
        rows = await self.session.scalars(
            select(RolePermission.permission).where(RolePermission.role_id == role_id)
        )
        return set(rows.all())

    async def _out(self, principal: Principal, role: Role) -> RoleOut:
        team = await self._team(role.team_id)
        shown = not team.is_root or policy.reads_root_roles(principal)
        return RoleOut(
            id=role.id,
            team_id=role.team_id,
            team_name=team.name or "",
            key=role.key,
            name=dict(role.name_i18n or {}),
            source=role.source,  # type: ignore[arg-type]
            holder_limit=role.holder_limit,
            term_end_day=role.term_end_day,
            term_end_month=role.term_end_month,
            permissions=sorted(await self._perms(role.id)) if shown else None,
            protected=team.is_root
            and role.key in (holders.ADMIN_ROLE_KEY, holders.MEMBER_ROLE_KEY),
        )

    @staticmethod
    def _can_edit_roles(principal: Principal, team: Team) -> bool:
        """Tell if the principal makes, changes and deletes the roles of the team.

        ``team.role.manage`` does not act on the roles of the root team: those roles hold
        the organisation permissions, so only ``org.admin.role.manage`` edits them.
        """
        return principal.has(ADMIN_ROLES) or (
            not team.is_root and principal.has_in(team.id, TEAM_ROLES)
        )

    async def _reads_roles(self, principal: Principal, team_id: uuid.UUID) -> bool:
        """Tell if the principal reads the roles of a team.

        A person who reads the team reads its roles (specs 003574, 003568), and so does a
        person who changes them (spec 003902).
        """
        team = await self._team(team_id)
        return self._can_edit_roles(principal, team) or await policy.reads_team(
            self.session, principal, team.id, team.archived_at
        )

    async def _is_root_role(self, role: Role) -> bool:
        return (await self._team(role.team_id)).is_root

    async def _is_root_member_role(self, role: Role) -> bool:
        return role.key == holders.MEMBER_ROLE_KEY and await self._is_root_role(role)

    # ----- catalogue -----

    @staticmethod
    def catalogue() -> list[PermissionOut]:
        """Return the permission catalogue with the scope of each key (spec 003537)."""
        return [
            PermissionOut(key=key, scope=PERMISSION_SCOPE[key])  # type: ignore[arg-type]
            for key in PERMISSION_CATALOGUE
        ]

    # ----- roles -----

    async def list_roles(self, principal: Principal, team_id: uuid.UUID | None) -> list[RoleOut]:
        """List the roles, of one team or of each team, that the caller may read.

        ``org.admin.role.manage`` reads each role; ``org.admin.office.assign`` each role with the
        source ``manual`` (spec 003549); a reader of a team the roles of that team, also
        with ``org.admin.team.manage`` and of an archived team (specs 003574, 003568);
        ``team.role.manage`` the roles of its teams (spec 003902).
        """
        stmt = (
            select(Role)
            .where(*(() if team_id is None else (Role.team_id == team_id,)))
            .order_by(Role.team_id, Role.key)
        )
        roles = (await self.session.scalars(stmt)).all()
        readable = {
            tid: await self._reads_roles(principal, tid) for tid in {r.team_id for r in roles}
        }
        return [
            await self._out(principal, r)
            for r in roles
            if principal.has(ADMIN_ROLES)
            or (principal.has(ADMIN_OFFICES) and r.source == "manual")
            or readable[r.team_id]
        ]

    async def get_role(self, principal: Principal, role_id: uuid.UUID) -> RoleOut:
        """Read one role (404 for a caller who may not read its team)."""
        role = await self._role(role_id)
        if not (
            principal.has(ADMIN_ROLES)
            or (principal.has(ADMIN_OFFICES) and role.source == "manual")
            or await self._reads_roles(principal, role.team_id)
        ):
            raise NotFoundError(f"role {role_id} not found")
        return await self._out(principal, role)

    async def _check_permissions(
        self, principal: Principal, team: Team, perms: set[str], *, role_key: str | None
    ) -> None:
        unknown = sorted(perms - set(PERMISSION_CATALOGUE))
        if unknown:
            raise _invalid(
                "permissions", f"unknown permission {unknown[0]!r}", "unknown_permission"
            )
        if perms & set(ORGANISATION_PERMISSIONS) and not principal.has(ADMIN_ROLES):
            raise ForbiddenError("Only org.admin.role.manage gives an organisation permission.")
        if team.is_root and perms & ROOT_FORBIDDEN_PERMISSIONS:
            raise _invalid(
                "permissions",
                "a role of the root team holds neither team.vote.cast nor team.vote.substitute",
                "permission_not_for_root_role",
            )
        if not team.is_root and perms & set(ORGANISATION_PERMISSIONS):
            raise _invalid(
                "permissions",
                "a permission of the scope organisation belongs to a role of the root team",
                "permission_scope",
            )
        if perms & VOTING_PERMISSIONS and not principal.has(ADMIN_ROLES):
            raise ForbiddenError(
                "Only org.admin.role.manage gives team.vote.cast or team.vote.substitute."
            )
        if team.is_root and role_key == holders.ADMIN_ROLE_KEY:
            missing = set(ORGANISATION_PERMISSIONS) - ADMIN_OPTIONAL_PERMISSIONS - perms
            if missing:
                raise ConflictError(
                    "the role admin holds each organisation permission",
                    code="admin_role_permissions",
                )

    @staticmethod
    def _check_term_end(day: int | None, month: int | None) -> None:
        if (day is None) != (month is None):
            raise _invalid("termEndDay", "day and month go together")
        if day is not None and month is not None and day > _DAYS_IN_MONTH[month - 1]:
            raise _invalid("termEndDay", "the month has no such day")

    async def create_role(
        self, principal: Principal, team_id: uuid.UUID, body: RoleCreate
    ) -> RoleOut:
        """Make a role of a team (specs 003517, 003546)."""
        team = await self._team(team_id)
        if not self._can_edit_roles(principal, team):
            raise ForbiddenError("Only org.admin.role.manage or team.role.manage makes a role.")
        await features.require_active(self.session, team_id)
        if body.source == "oidc" and not principal.has(ADMIN_ROLES):
            raise ForbiddenError("Only org.admin.role.manage makes a role with the source oidc.")
        perms = set(body.permissions)
        await self._check_permissions(principal, team, perms, role_key=body.key)
        self._check_term_end(body.term_end_day, body.term_end_month)
        manual = body.source == "manual"
        taken = await self.session.scalar(
            select(Role.id).where(Role.team_id == team_id, Role.key == body.key)
        )
        if taken is not None:
            raise ConflictError("the key is taken in the team", code="role_key_taken")
        role = Role(
            team_id=team_id,
            key=body.key,
            name_i18n=dict(body.name),
            source=body.source,
            holder_limit=body.holder_limit if manual else None,
            term_end_day=body.term_end_day if manual else None,
            term_end_month=body.term_end_month if manual else None,
        )
        self.session.add(role)
        await self.session.flush()
        self.session.add_all(RolePermission(role_id=role.id, permission=p) for p in sorted(perms))
        await self.session.flush()
        await self._audit(
            principal,
            "team_role",
            role.id,
            change="created",
            teamId=str(team_id),
            key=role.key,
            permissionsAdded=_keys(perms),
        )
        return await self._out(principal, role)

    async def update_role(
        self, principal: Principal, role_id: uuid.UUID, body: RolePatch
    ) -> RoleOut:
        """Change a role (specs 003505, 003512, 003546, 003553)."""
        role = await self._role(role_id, lock=True)
        team = await self._team(role.team_id)
        if not self._can_edit_roles(principal, team):
            raise ForbiddenError("Only org.admin.role.manage or team.role.manage changes a role.")
        await features.require_active(self.session, role.team_id)
        current = await self._perms(role.id)
        if current & _ADMIN_ONLY and not principal.has(ADMIN_ROLES):
            raise ForbiddenError(
                "Only org.admin.role.manage changes a role with a voting permission "
                "or an organisation permission."
            )
        sent = body.model_fields_set
        if "source" in sent and body.source is not None and body.source != role.source:
            await self._change_source(principal, role, body.source)
        if "permissions" in sent and body.permissions is not None:
            perms = set(body.permissions)
            await self._check_permissions(principal, team, perms, role_key=role.key)
            async with keeps_role_admin(self.session):
                await self.session.execute(
                    delete(RolePermission).where(RolePermission.role_id == role.id)
                )
                self.session.add_all(
                    RolePermission(role_id=role.id, permission=p) for p in sorted(perms)
                )
        if "name" in sent and body.name is not None:
            _write(role, name_i18n=dict(body.name))
        if role.source == "manual":
            if "holder_limit" in sent:
                await self._check_limit(role, body.holder_limit)
                _write(role, holder_limit=body.holder_limit)
            if "term_end_day" in sent or "term_end_month" in sent:
                day = body.term_end_day if "term_end_day" in sent else role.term_end_day
                month = body.term_end_month if "term_end_month" in sent else role.term_end_month
                self._check_term_end(day, month)
                _write(role, term_end_day=day, term_end_month=month)
        await self.session.flush()
        after = await self._perms(role.id)
        await self._audit(
            principal,
            "team_role",
            role.id,
            change="updated",
            holderLimit=role.holder_limit,
            source=role.source,
            permissionsAdded=_keys(after - current),
            permissionsRemoved=_keys(current - after),
        )
        return await self._out(principal, role)

    async def _change_source(self, principal: Principal, role: Role, source: str) -> None:
        if not principal.has(ADMIN_ROLES):
            raise ForbiddenError("Only org.admin.role.manage changes the source of a role.")
        today = holders.local_today()
        running = await self.session.scalar(
            select(Membership.id).where(
                Membership.role_id == role.id,
                or_(Membership.valid_until.is_(None), Membership.valid_until >= today),
            )
        )
        if running is not None:
            raise ConflictError("the role has valid holders", code="role_source_in_use")
        if source == "manual":
            mapped = await self.session.scalar(
                select(OidcMapping.id).where(OidcMapping.role_id == role.id)
            )
            if mapped is not None:
                raise ConflictError("an OIDC mapping names the role", code="role_source_in_use")
        else:
            _write(role, holder_limit=None, term_end_day=None, term_end_month=None)
        _write(role, source=source)

    async def _check_limit(self, role: Role, limit: int | None) -> None:
        if limit is None:
            return
        terms = await self._terms(role.id)
        if most_on_one_day(terms, holders.local_today()) > limit:
            raise ConflictError(
                "more memberships hold on one day than the limit", code="holder_limit_exceeded"
            )

    async def _terms(
        self, role_id: uuid.UUID, *, without: uuid.UUID | None = None
    ) -> list[tuple[date, date | None]]:
        stmt = select(Membership.valid_from, Membership.valid_until).where(
            Membership.role_id == role_id,
            *(() if without is None else (Membership.id != without,)),
        )
        return list((await self.session.execute(stmt)).tuples().all())

    async def delete_role(self, principal: Principal, role_id: uuid.UUID) -> None:
        """Delete a role without memberships and references (specs 003539, 003541, 003544)."""
        role = await self._role(role_id)
        team = await self._team(role.team_id)
        if not self._can_edit_roles(principal, team):
            raise ForbiddenError("Only org.admin.role.manage or team.role.manage deletes a role.")
        await features.require_active(self.session, role.team_id)
        held = await self._perms(role.id)
        if held & _ADMIN_ONLY and not principal.has(ADMIN_ROLES):
            raise ForbiddenError(
                "Only org.admin.role.manage deletes a role with a voting permission "
                "or an organisation permission."
            )
        if team.is_root and role.key in (holders.ADMIN_ROLE_KEY, holders.MEMBER_ROLE_KEY):
            raise ConflictError("the roles admin and member stay", code="role_protected")
        used = await self.session.scalar(select(Membership.id).where(Membership.role_id == role.id))
        if used is not None:
            raise ConflictError("the role has memberships", code="role_has_memberships")
        refs = await self._references(role)
        if refs:
            raise ConflictError(
                "a configuration names the role: " + ", ".join(refs), code="role_in_use"
            )
        await self.session.delete(role)
        await self.session.flush()
        await self._audit(
            principal,
            "team_role",
            role_id,
            change="deleted",
            key=role.key,
            permissionsRemoved=_keys(held),
        )

    async def _references(self, role: Role) -> list[str]:
        """Return the configurations that name the role (spec 003544).

        A guard `roleIs` or `applicantRoleIs` names a role by its id, and a role of the
        root team also by its key (spec 003707).
        """
        chairs = await self.session.scalars(select(Team.name).where(Team.chair_role_id == role.id))
        active = select(func.max(FlowVersion.version)).where(FlowVersion.active.is_(True))
        stored = await self.session.scalars(
            select(Transition.guard)
            .join(FlowVersion, FlowVersion.id == Transition.flow_version_id)
            .where(
                or_(FlowVersion.active.is_(True), FlowVersion.version > active.scalar_subquery()),
                Transition.guard.is_not(None),
            )
        )
        names = {str(role.id)} | ({role.key} if await self._is_root_role(role) else set())
        guards = sum(1 for guard in stored.all() if names & set(guard_role_refs(guard)))
        return [
            *(f"Vorsitz: {name}" for name in chairs.all()),
            *((f"Ablauf: {guards}",) if guards else ()),
        ]

    # ----- memberships -----

    async def _may_assign(self, principal: Principal, role: Role) -> None:
        """Check the right to write a membership by hand (specs 003506, 003547)."""
        if role.source != "manual":
            raise _invalid("roleId", "a role with the source oidc gets its holders from the IdP")
        if await self._is_root_member_role(role):
            raise _invalid("roleId", "each active account holds the role member")
        perms = await self._perms(role.id)
        if perms & SENSITIVE_PERMISSIONS and not principal.has(ADMIN_ROLES):
            raise ForbiddenError(
                "Only org.admin.role.manage assigns a role with a sensitive permission."
            )
        if principal.has(ADMIN_OFFICES) or principal.has(ADMIN_ROLES):
            return
        if (
            principal.has_in(role.team_id, TEAM_ROLES)
            and not perms & VOTING_PERMISSIONS
            and not await self._is_root_role(role)
        ):
            return
        raise ForbiddenError("Only org.admin.office.assign or team.role.manage assigns the role.")

    def _no_self(self, principal: Principal, principal_id: uuid.UUID) -> None:
        """Refuse an own membership through org.admin.office.assign alone (spec 003548)."""
        if principal.has(ADMIN_ROLES) or principal.account_id != principal_id:
            return
        if principal.has(ADMIN_OFFICES):
            raise ForbiddenError(
                "org.admin.office.assign does not assign a role to the own account."
            )

    async def _check_term(
        self,
        role: Role,
        principal_id: uuid.UUID,
        valid_from: date,
        valid_until: date | None,
        *,
        without: uuid.UUID | None = None,
    ) -> None:
        if valid_until is not None and valid_until < valid_from:
            raise _invalid("validUntil", "the end lies before the start")
        others = select(Membership.valid_from, Membership.valid_until).where(
            Membership.role_id == role.id,
            Membership.principal_id == principal_id,
            *(() if without is None else (Membership.id != without,)),
        )
        for start, end in (await self.session.execute(others)).tuples().all():
            if overlaps(valid_from, valid_until, start, end):
                raise ConflictError("the terms share a day", code="membership_overlap")
        if role.holder_limit is not None:
            terms = await self._terms(role.id, without=without)
            mine = [
                *(t for t in terms if overlaps(valid_from, valid_until, t[0], t[1])),
                (valid_from, valid_until),
            ]
            if most_on_one_day(mine, valid_from) > role.holder_limit:
                raise ConflictError(
                    "the role has no free seat in the term", code="holder_limit_exceeded"
                )

    async def _membership_out(self, rows: Iterable[Membership]) -> list[MembershipOut]:
        items = list(rows)
        found = await self.session.execute(
            select(MembershipRepresents.membership_id, MembershipRepresents.principal_id).where(
                MembershipRepresents.membership_id.in_([m.id for m in items])
            )
        )
        pairs = {(mid, pid) for mid, pid in found.tuples()}
        people = {
            p.principal_id: p
            for p in await self._people({m.principal_id for m in items} | {pid for _, pid in pairs})
        }
        return [
            MembershipOut(
                id=m.id,
                role_id=m.role_id,
                principal_id=m.principal_id,
                display_name=people[m.principal_id].display_name,
                valid_from=m.valid_from,
                valid_until=m.valid_until,
                source=m.source,  # type: ignore[arg-type]
                granted_by=m.granted_by,
                represents=[p for p in people.values() if (m.id, p.principal_id) in pairs],
                sync_stopped=m.sync_stopped,
            )
            for m in items
        ]

    async def holders_of(
        self, principal: Principal, role_id: uuid.UUID, on: date | None
    ) -> list[HolderOut]:
        """Return the holders of a role on a date (spec 003510)."""
        role = await self._role(role_id)
        root = await self._is_root_role(role)
        history = policy.reads_role_history(principal, role.team_id, root=root)
        if not (history or (not root and await self._reads_roles(principal, role.team_id))):
            raise NotFoundError(f"role {role_id} not found")
        today = holders.local_today()
        if on is not None and on < today and not history:
            raise ForbiddenError("Only the managers of the roles read an earlier date.")
        if await self._is_root_member_role(role):
            return []
        return await self._people(await holders.role_holder_ids(self.session, role_id, on=on))

    async def _people(self, ids: Collection[uuid.UUID]) -> list[HolderOut]:
        """Return the accounts of ``ids`` with their names, by name."""
        if not ids:
            return []
        name = func.coalesce(PrincipalRow.display_name, PrincipalRow.email)
        rows = await self.session.execute(
            select(PrincipalRow.id, name).where(PrincipalRow.id.in_(ids)).order_by(name)
        )
        return [HolderOut(principal_id=pid, display_name=label) for pid, label in rows.tuples()]

    async def candidates(self, principal: Principal, role_id: uuid.UUID, q: str) -> list[HolderOut]:
        """Search the active accounts by name, for a new membership of a role (spec 003549)."""
        await self._may_assign(principal, await self._role(role_id))
        return [
            HolderOut(principal_id=pid, display_name=name)
            for pid, name in await active_people(self.session, q)
        ]

    async def voting_members_of(self, principal: Principal, role_id: uuid.UUID) -> list[HolderOut]:
        """Return the voting members of today of the team of a role (spec 003549).

        They are the choices of the persons that a substitute of the role represents.
        """
        role = await self._role(role_id)
        if not principal.has(ADMIN_OFFICES):
            raise ForbiddenError("Only org.admin.office.assign sets the represented members.")
        return await self._people(await self._voter_ids(role.team_id))

    async def _voter_ids(self, team_id: uuid.UUID) -> set[uuid.UUID]:
        return set((await self.session.scalars(holders.voting_member_ids_stmt(team_id))).all())

    async def memberships_of(self, principal: Principal, role_id: uuid.UUID) -> list[MembershipOut]:
        """Return the memberships of a role with the history, current ones first."""
        role = await self._role(role_id)
        root = await self._is_root_role(role)
        if not policy.reads_role_history(principal, role.team_id, root=root):
            raise ForbiddenError("Only the managers of the roles read the memberships.")
        today = holders.local_today()
        rows = (
            await self.session.scalars(
                select(Membership)
                .where(Membership.role_id == role_id)
                .order_by(
                    (Membership.valid_until.is_not(None) & (Membership.valid_until < today)),
                    Membership.valid_from.desc(),
                )
            )
        ).all()
        return await self._membership_out(rows)

    async def add_membership(
        self, principal: Principal, role_id: uuid.UUID, body: MembershipCreate
    ) -> MembershipOut:
        """Add a membership by hand (specs 003505-003507, 003550, 003551)."""
        role = await self._role(role_id, lock=True)
        await self._may_assign(principal, role)
        await features.require_active(self.session, role.team_id)
        self._no_self(principal, body.principal_id)
        await self._check_account(body.principal_id)
        await self._check_term(role, body.principal_id, body.valid_from, body.valid_until)
        read_before = body.principal_id in await holders.permission_holder_ids(
            self.session, TODO_READ, role.team_id
        )
        row = Membership(
            principal_id=body.principal_id,
            role_id=role.id,
            valid_from=body.valid_from,
            valid_until=body.valid_until,
            source="manual",
            granted_by=principal.sub,
        )
        self.session.add(row)
        await self.session.flush()
        await self._membership_audit(principal, row, "added")
        if not read_before:
            await self._board_mail(principal, role, body.principal_id)
        return (await self._membership_out([row]))[0]

    async def _check_account(self, principal_id: uuid.UUID) -> None:
        """Refuse a membership for an account that is not active or that is merged."""
        account = await self.session.get(PrincipalRow, principal_id)
        if account is None or not account.active or account.merged_into is not None:
            raise _invalid("principalId", "the account is not active")

    async def _board_mail(self, principal: Principal, role: Role, person: uuid.UUID) -> None:
        """Queue ``todo_board_added`` for a new reader of the team board (spec 001071).

        Only a role with ``team.board.view`` in a team with ``board`` on; never to the actor.
        """
        perms = (await holders.role_permissions(self.session, (role.id,))).get(role.id, frozenset())
        actor = await holders.account_id_of_sub(self.session, principal.sub)
        if TODO_READ not in perms or actor is None or actor == person:
            return
        if not await features.is_on(self.session, role.team_id, features.BOARD):
            return
        board = await self.session.scalar(
            select(TodoBoard.id).where(TodoBoard.team_id == role.team_id, TodoBoard.kind == "team")
        )
        if board is not None:
            self.outbox.append(
                TodoMail("board_added", None, (person,), actor, board_id=board, role_id=role.id)
            )

    async def _membership(
        self, membership_id: uuid.UUID, *, lock: bool = False
    ) -> tuple[Membership, Role]:
        """Load a membership with its role; ``lock`` holds the role row (``_role``)."""
        found = await self.session.get(Membership, membership_id)
        if found is None:
            raise NotFoundError(f"membership {membership_id} not found")
        role = await self._role(found.role_id, lock=lock)
        if lock:
            await self.session.refresh(found)
        return found, role

    async def _membership_audit(
        self,
        principal: Principal,
        row: Membership,
        change: str,
        before: tuple[date, date | None] | None = None,
    ) -> None:
        """Write the audit entry of a membership change by hand (spec 003551).

        ``before`` is the term before a change or an end; the revert sets it back.
        """
        await self._membership_record(principal.sub, row, change, before)

    async def _membership_record(
        self,
        actor: str,
        row: Membership,
        change: str,
        before: tuple[date, date | None] | None = None,
        reverted: int | None = None,
    ) -> None:
        listed = await self.session.scalars(
            select(MembershipRepresents.principal_id).where(
                MembershipRepresents.membership_id == row.id
            )
        )
        represents = sorted(str(pid) for pid in listed) if change == "deleted" else []
        data: dict[str, object] = {
            "change": change,
            "roleId": str(row.role_id),
            "principalId": str(row.principal_id),
            "validFrom": row.valid_from.isoformat(),
            "validUntil": _iso(row.valid_until),
            **(
                {}
                if before is None
                else {"oldValidFrom": before[0].isoformat(), "oldValidUntil": _iso(before[1])}
            ),
            **({} if reverted is None else {"revertedAuditId": reverted}),
            **({} if not represents else {"represents": represents}),
        }
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.ROLE_CHANGE,
            target_type="team_membership",
            target_id=str(row.id),
            data=data,
        )

    async def update_membership(
        self, principal: Principal, membership_id: uuid.UUID, body: MembershipPatch
    ) -> MembershipOut:
        """Change the term of a membership by hand."""
        row, role = await self._membership(membership_id, lock=True)
        await self._may_assign(principal, role)
        await features.require_active(self.session, role.team_id)
        self._no_self(principal, row.principal_id)
        sent = body.model_fields_set
        valid_from = body.valid_from if "valid_from" in sent and body.valid_from else row.valid_from
        valid_until = body.valid_until if "valid_until" in sent else row.valid_until
        await self._check_term(role, row.principal_id, valid_from, valid_until, without=row.id)
        before = (row.valid_from, row.valid_until)
        async with keeps_role_admin(self.session):
            _write(row, valid_from=valid_from, valid_until=valid_until)
        await self._membership_audit(principal, row, "changed", before)
        return (await self._membership_out([row]))[0]

    async def remove_membership(self, principal: Principal, membership_id: uuid.UUID) -> None:
        """Remove a membership by hand (spec 003552)."""
        row, role = await self._membership(membership_id)
        await self._may_assign(principal, role)
        today = holders.local_today()
        if row.valid_until is not None and row.valid_until < today:
            raise ConflictError("the membership has ended", code="membership_ended")
        async with keeps_role_admin(self.session):
            if row.valid_from >= today:
                await self._membership_audit(principal, row, "deleted")
                await self.session.delete(row)
            else:
                before = (row.valid_from, row.valid_until)
                _write(row, valid_until=today - timedelta(days=1))
                await self._membership_audit(principal, row, "ended", before)

    async def revert_membership(
        self, entry: AuditEntry, actor: str, principal: Principal | None
    ) -> None:
        """Take back a membership change by hand from the audit log (spec 003551).

        An add goes, a change or an end gets its old term, a removal comes back. The
        term rules hold: a revert over the holder limit or onto an own term is 409.
        ``principal`` None skips the right check, for an internal caller. A revert that
        gives a membership back or makes its term longer follows the rules of an add:
        the own-account rule (spec 003548), an active account, and no write to an
        archived team (spec 003568). The revert of an add only takes a membership away,
        so these rules do not apply to it.

        Raises:
            ConflictError: The entry holds no term (``not_revertable``), the membership
                changed since (``stale_revert``) or is gone (``already_reverted``), or the
                term breaks a rule (409).
            ForbiddenError: The principal may not assign the role, or the membership is
                of the own account and the principal has only ``org.admin.office.assign``
                (403).
            ValidationProblem: The account of a membership that comes back is not
                active (422).
        """
        data = entry.data or {}
        change = data.get("change")
        start, end = _day(data.get("validFrom")), _day(data.get("validUntil"))
        role_raw, person_raw = data.get("roleId"), data.get("principalId")
        if start is None or not isinstance(role_raw, str) or not isinstance(person_raw, str):
            raise ConflictError("This audit entry is not revertable.", code="not_revertable")
        role = await self._role(uuid.UUID(role_raw), lock=True)
        person = uuid.UUID(person_raw)
        if principal is not None:
            await self._may_assign(principal, role)
            if change != "added":
                self._no_self(principal, person)
        if change != "added":
            await features.require_active(self.session, role.team_id)
            await self._check_account(person)
        membership_id = uuid.UUID(entry.target_id or "")
        row = await self.session.get(Membership, membership_id, populate_existing=True)
        if change == "deleted":
            if row is not None:
                raise ConflictError("The membership exists.", code="already_reverted")
            await self._check_term(role, person, start, end)
            restored = Membership(
                id=membership_id,
                principal_id=person,
                role_id=role.id,
                valid_from=start,
                valid_until=end,
                source="manual",
                granted_by=actor,
            )
            self.session.add(restored)
            await self.session.flush()
            await self._represents_again(restored, role, data.get("represents"))
            await self._membership_record(actor, restored, "added", reverted=entry.id)
            return
        if row is None:
            raise ConflictError("The membership is gone.", code="already_reverted")
        if (row.valid_from, row.valid_until) != (start, end):
            raise ConflictError("A newer change exists; revert that first.", code="stale_revert")
        if change == "added":
            async with keeps_role_admin(self.session):
                await self._membership_record(actor, row, "deleted", reverted=entry.id)
                await self.session.delete(row)
            return
        old_start = _day(data.get("oldValidFrom"))
        if change not in ("changed", "ended") or old_start is None:
            raise ConflictError("This audit entry is not revertable.", code="not_revertable")
        old_end = _day(data.get("oldValidUntil"))
        await self._check_term(role, row.principal_id, old_start, old_end, without=row.id)
        before = (row.valid_from, row.valid_until)
        async with keeps_role_admin(self.session):
            _write(row, valid_from=old_start, valid_until=old_end)
        await self._membership_record(actor, row, "changed", before, reverted=entry.id)

    async def _represents_again(self, row: Membership, role: Role, listed: object) -> None:
        """Give a restored substitute membership its list back (spec 003563).

        Raises:
            ConflictError: No person of the list is a voting member today
                (``stale_revert``). An empty list would represent each voting member (409).
        """
        if not isinstance(listed, list):
            return
        voters = await self._voter_ids(role.team_id)
        kept = voters & {uuid.UUID(str(raw)) for raw in listed}
        if not kept:
            raise ConflictError("No represented person votes in the team.", code="stale_revert")
        self.session.add_all(
            MembershipRepresents(membership_id=row.id, principal_id=pid) for pid in kept
        )
        await self.session.flush()

    async def set_represents(
        self, principal: Principal, membership_id: uuid.UUID, member_ids: list[uuid.UUID]
    ) -> MembershipOut:
        """Set the voting members that a substitute membership represents (spec 003563)."""
        row, role = await self._membership(membership_id)
        if not principal.has(ADMIN_OFFICES):
            raise ForbiddenError("Only org.admin.office.assign sets the represented members.")
        self._no_self(principal, row.principal_id)
        await features.require_active(self.session, role.team_id)
        if SUBSTITUTE not in await self._perms(role.id):
            raise _invalid("membershipId", "the role holds no team.vote.substitute")
        voters = await self._voter_ids(role.team_id)
        strangers = [pid for pid in member_ids if pid not in voters]
        if strangers:
            raise _invalid("principalIds", "a represented person is no voting member today")
        target = await self._started_again(principal, row, member_ids) if row.sync_stopped else row
        await self.session.execute(
            delete(MembershipRepresents).where(MembershipRepresents.membership_id == target.id)
        )
        self.session.add_all(
            MembershipRepresents(membership_id=target.id, principal_id=pid)
            for pid in set(member_ids)
        )
        await self.session.flush()
        await self._audit(
            principal,
            "team_membership",
            target.id,
            change="represents",
            count=len(set(member_ids)),
        )
        return (await self._membership_out([target]))[0]

    async def _started_again(
        self, principal: Principal, stopped: Membership, member_ids: list[uuid.UUID]
    ) -> Membership:
        """Start a membership again that the OIDC sync does not start (spec 003563).

        The new membership starts today with the source ``oidc`` and takes the new list,
        which must hold a person. The mark leaves the ended membership.
        """
        if not member_ids:
            raise _invalid("principalIds", "a membership starts again only with a list")
        await self._check_account(stopped.principal_id)
        row = Membership(
            principal_id=stopped.principal_id,
            role_id=stopped.role_id,
            valid_from=holders.local_today(),
            source="oidc",
            granted_by=principal.sub,
        )
        self.session.add(row)
        _write(stopped, sync_stopped=False)
        await self.session.flush()
        await self._membership_audit(principal, row, "added")
        return row

    # ----- teams of the admin area -----

    async def list_role_teams(self, principal: Principal) -> list[RoleTeamOut]:
        """List the teams of the filter of the area "Rollen", the root team first (spec 003902).

        ``org.admin.role.manage`` and ``org.admin.office.assign`` find each team that is not
        archived, ``team.role.manage`` the teams whose roles it changes (403 for none).
        """
        every = principal.has(ADMIN_ROLES) or principal.has(ADMIN_OFFICES)
        teams = [
            t
            for t in await team_infos(self.session)
            if not t.archived and (every or (not t.is_root and principal.has_in(t.id, TEAM_ROLES)))
        ]
        if not (teams or every):
            raise ForbiddenError("Only the managers of the roles read the teams of the filter.")
        return [
            RoleTeamOut(id=t.id, name=t.name, is_root=t.is_root)
            for t in sorted(teams, key=lambda t: not t.is_root)
        ]

    # ----- OIDC mappings -----

    async def list_mappings(self) -> list[OidcMappingOut]:
        """List the OIDC mappings (spec 003704)."""
        rows = (
            (
                await self.session.execute(
                    select(OidcMapping, Role.key, Role.team_id, Team.name)
                    .join(Role, Role.id == OidcMapping.role_id)
                    .join(Team, Team.id == Role.team_id)
                    .order_by(OidcMapping.oidc_group, Team.name, Role.key)
                )
            )
            .tuples()
            .all()
        )
        return [
            OidcMappingOut(
                id=m.id,
                oidc_group=m.oidc_group,
                role_id=m.role_id,
                role_key=key,
                team_id=team_id,
                team_name=name or "",
            )
            for m, key, team_id, name in rows
        ]

    async def create_mapping(self, principal: Principal, body: OidcMappingCreate) -> OidcMappingOut:
        """Make an OIDC mapping and run the sync for each account (spec 003556)."""
        role = await self._role(body.role_id)
        if role.source != "oidc":
            raise _invalid("roleId", "an OIDC mapping needs a role with the source oidc")
        if await self._is_root_member_role(role):
            raise _invalid("roleId", "each active account holds the role member")
        await features.require_active(self.session, role.team_id)
        found = await self.session.scalar(
            select(OidcMapping.id).where(
                OidcMapping.oidc_group == body.oidc_group, OidcMapping.role_id == role.id
            )
        )
        if found is not None:
            raise ConflictError("the mapping exists", code="oidc_mapping_exists")
        row = OidcMapping(oidc_group=body.oidc_group, role_id=role.id)
        self.session.add(row)
        await self.session.flush()
        await self._audit(
            principal,
            "oidc_mapping",
            row.id,
            change="created",
            roleId=str(role.id),
            oidcGroup=row.oidc_group,
        )
        await sync_all_memberships(self.session)
        return next(m for m in await self.list_mappings() if m.id == row.id)

    async def delete_mapping(self, principal: Principal, mapping_id: uuid.UUID) -> None:
        """Delete an OIDC mapping and run the sync for each account (spec 003556)."""
        row = await self.session.get(OidcMapping, mapping_id)
        if row is None:
            raise NotFoundError(f"mapping {mapping_id} not found")
        async with keeps_role_admin(self.session):
            await self.session.delete(row)
            await self.session.flush()
            await self._audit(
                principal,
                "oidc_mapping",
                mapping_id,
                change="deleted",
                roleId=str(row.role_id),
                oidcGroup=row.oidc_group,
            )
            await sync_all_memberships(self.session)
