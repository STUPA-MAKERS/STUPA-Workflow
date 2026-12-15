"""The reads and writes of the teams (F/collaboration/teams/003060-003066, 003074).

Rights, checked here on the server:

* read — every signed-in person reads the list of the teams and the sub-teams of a
  team, because the picker of the boards and the Termine offers every team by name. The
  members of a team show only to its members, its managers and the admin.
* create — a team at the top needs ``team.create`` (or the admin role); a sub-team needs
  a manager of the parent (spec 003065). The creator becomes the first manager.
* manage — rename, move, delete and the members of a free team need a manager of the
  team: the role ``manager`` of a free team, the Gremium role with ``team.manage`` of
  an inherent team (spec 003066), or the admin role. A token needs ``team.manage`` in
  its scope.

An inherent team keeps its Gremium's name, has no parent, has no hand-made members and
goes only with its Gremium (spec 003061). A team with sub-teams is not deleted (spec
003062), and neither is a team whose board still holds cards, because the cards and
their files have no other place.

No method commits; the router commits.
"""

from __future__ import annotations

import re
import uuid
from dataclasses import dataclass, replace
from datetime import timedelta
from itertools import chain, count
from zoneinfo import ZoneInfo

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.application_types.models import ApplicationType, ApplicationTypeTeam
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth import policy
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.people import person_of
from app.modules.auth.principal import Principal
from app.modules.calendar.models import Invitation
from app.modules.events.models import Event
from app.modules.meetings.models import Meeting
from app.modules.team_pages.schemas import (
    TeamCreate,
    TeamDetailOut,
    TeamMemberOut,
    TeamOut,
    TeamPatch,
)
from app.modules.teams import features, holders
from app.modules.teams.members import (
    TEAM_CREATE,
    TEAM_MANAGE,
    TeamInfo,
    ensure_meeting_settings,
    managed_team_ids,
    member_ids_stmt,
    member_team_ids,
    team_infos,
)
from app.modules.teams.models import (
    NEW_TEAM_FEATURES,
    TEAM_FEATURES,
    Membership,
    OidcMapping,
    Role,
    Team,
)
from app.modules.teams.models import TeamInfo as TeamInfoRow
from app.modules.todos.boards import ensure_team_board
from app.modules.todos.models import TodoBoard, TodoCard
from app.modules.voting.models import Vote
from app.settings import get_settings
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError, ValidationProblem

#: The organisation permission that manages each team (spec 003526).
ADMIN_TEAMS = "admin.teams"
TEAM_VIEW = "team.view"


def _set_columns(row: Team, **values: object) -> None:
    """Write the columns of a row that the session flushes."""
    for name, value in values.items():
        setattr(row, name, value)


@dataclass(frozen=True)
class _Rights:
    """The teams of the caller, read once per request and forgotten after a write."""

    managed: frozenset[uuid.UUID] | None = None
    mine: frozenset[uuid.UUID] | None = None


class TeamService:
    """The team reads and writes of one request."""

    #: The frozen default is shared; a read replaces it on the instance.
    _rights: _Rights = _Rights()

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to the session of the request."""
        self.session = session

    def _forget(self) -> None:
        """Drop the read rights after a write that changes them."""
        self._rights = _Rights()

    # ----- rights -----

    async def _my_teams(self, principal: Principal) -> frozenset[uuid.UUID]:
        if self._rights.mine is None:
            self._rights = replace(
                self._rights, mine=await member_team_ids(self.session, principal)
            )
        return self._rights.mine or frozenset()

    async def can_manage(self, team_id: uuid.UUID, principal: Principal) -> bool:
        """Tell if the principal manages the team (own role or the admin role)."""
        if policy.admin_bypass(principal, TEAM_MANAGE) or principal.has(ADMIN_TEAMS):
            return True
        if not principal.scope_allows(TEAM_MANAGE):
            return False
        if self._rights.managed is None:
            self._rights = replace(
                self._rights, managed=await managed_team_ids(self.session, principal)
            )
        return team_id in (self._rights.managed or frozenset())

    async def _require_manage(self, team_id: uuid.UUID, principal: Principal) -> None:
        if not await self.can_manage(team_id, principal):
            raise ForbiddenError(
                "Only a manager of the team does this.", code="team_manage_required"
            )

    async def _row(self, team_id: uuid.UUID, *, lock: bool = False) -> Team:
        stmt = select(Team).where(Team.id == team_id)
        row = await self.session.scalar(
            (stmt.with_for_update() if lock else stmt).execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError(f"team {team_id} not found")
        return row

    # ----- reads -----

    async def _outs(self, infos: list[TeamInfo], principal: Principal) -> list[TeamOut]:
        boards = dict(
            (
                await self.session.execute(
                    select(TodoBoard.team_id, TodoBoard.id).where(
                        TodoBoard.team_id.in_([t.id for t in infos])
                    )
                )
            )
            .tuples()
            .all()
        )
        counts = {
            t.id: len(await holders.member_ids(self.session, [t.id]))
            for t in infos
            if t.gremium_id is None
        }
        mine = await self._my_teams(principal)
        return [
            TeamOut(
                id=t.id,
                name=t.name,
                gremium_id=t.gremium_id,
                parent_id=t.parent_id,
                parent_name=t.parent_name,
                board_id=boards.get(t.id),
                member_count=counts.get(t.id, 0) if t.gremium_id is None else None,
                is_member=t.id in mine,
                can_manage=await self.can_manage(t.id, principal),
                slug=t.slug,
                features=tuple(f for f in TEAM_FEATURES if f in t.features),
                is_root=t.is_root,
                archived=t.archived,
            )
            for t in infos
        ]

    async def can_read(self, info: TeamInfo, principal: Principal) -> bool:
        """Tell if the principal reads the team (spec 003574, 003568).

        ``team.view`` in the team or in a role of the root team, or ``admin.teams``. An
        archived team reads for ``admin.teams``, for ``team.view`` in a role of the root
        team, and for each person who held ``team.view`` in it on the day before the
        archive.
        """
        if principal.has(ADMIN_TEAMS):
            return True
        if not info.archived:
            return principal.has_in(info.id, TEAM_VIEW)
        if policy.admin_bypass(principal, TEAM_VIEW):
            return True
        if principal.account_id is None or not principal.scope_allows(TEAM_VIEW):
            return False
        archived_at = await self.session.scalar(select(Team.archived_at).where(Team.id == info.id))
        if archived_at is None:
            return False
        day = archived_at.astimezone(ZoneInfo(get_settings().local_timezone)).date() - timedelta(
            days=1
        )
        held = await holders.permissions_by_team(self.session, principal.account_id, on=day)
        return TEAM_VIEW in held.get(info.id, frozenset())

    async def listing(self, principal: Principal, *, archived: bool = False) -> list[TeamOut]:
        """The teams that the principal reads, by name (spec 003574).

        ``archived`` gives the archived teams instead of the others (spec 003568).
        """
        infos = [
            t
            for t in await team_infos(self.session)
            if t.archived == archived and await self.can_read(t, principal)
        ]
        return await self._outs(infos, principal)

    async def detail(self, team_id: uuid.UUID, principal: Principal) -> TeamDetailOut:
        """A team with its members (for members and managers) and its sub-teams.

        Raises:
            NotFoundError: No team has the id (404).
        """
        infos = await team_infos(self.session, ids=(team_id,))
        if not infos or not await self.can_read(infos[0], principal):
            raise NotFoundError(f"team {team_id} not found")
        team = (await self._outs(infos, principal))[0]
        children = list(
            (await self.session.scalars(select(Team.id).where(Team.parent_id == team_id))).all()
        )
        subs = await self._outs(
            [
                t
                for t in await team_infos(self.session, ids=children)
                if await self.can_read(t, principal)
            ],
            principal,
        )
        return TeamDetailOut(
            team=team,
            members=tuple(await self._members(team)),
            sub_teams=tuple(subs),
        )

    async def _members(self, team: TeamOut) -> list[TeamMemberOut]:
        perms = await holders.member_permissions(self.session, team.id)
        rows = (
            await self.session.execute(
                select(PrincipalRow.id, PrincipalRow.display_name, PrincipalRow.email).where(
                    PrincipalRow.id.in_(member_ids_stmt((team.id,)))
                )
            )
        ).all()
        outs = [
            TeamMemberOut(
                principal_id=pid,
                display_name=person_of(pid, name, email).display_name or "",
                role="manager" if TEAM_MANAGE in perms.get(pid, frozenset()) else "member",
            )
            for pid, name, email in rows
        ]
        return sorted(outs, key=lambda m: (m.display_name.casefold(), str(m.principal_id)))

    # ----- writes -----

    async def _audit(self, principal: Principal, team_id: uuid.UUID, data: dict[str, str]) -> None:
        await audit_record(
            self.session,
            actor=principal.sub,
            action=AuditAction.CONFIG_CHANGE,
            target_type="team",
            target_id=str(team_id),
            data=data,
        )

    async def _ancestors(self, team_id: uuid.UUID) -> set[uuid.UUID]:
        """The team and every team above it, by one recursive query."""
        up = select(Team.id, Team.parent_id).where(Team.id == team_id).cte(recursive=True)
        above = aliased(Team)
        chain = up.union(select(above.id, above.parent_id).join(up, above.id == up.c.parent_id))
        return set((await self.session.scalars(select(chain.c.id))).all())

    async def _check_parent(
        self, parent_id: uuid.UUID | None, principal: Principal, *, moving: uuid.UUID | None
    ) -> None:
        """The caller may put a team under ``parent_id`` (or at the top for None)."""
        if parent_id is None:
            if not (principal.has(TEAM_CREATE) or principal.has(ADMIN_TEAMS)):
                raise ForbiddenError(
                    "A team at the top needs team.create.", code="team_create_required"
                )
            return
        parent = await self._row(parent_id)
        if parent.archived_at is not None:
            raise ConflictError("The team is archived.", code="team_archived")
        await self._require_manage(parent_id, principal)
        if moving is not None and moving in await self._ancestors(parent_id):
            raise ValidationProblem(
                "A team cannot be under itself.",
                code="team_cycle",
                errors=[{"field": "parentId", "msg": "cycle"}],
            )

    async def create(self, payload: TeamCreate, principal: Principal) -> TeamDetailOut:
        """Create a free team with its board; the creator becomes its manager.

        Raises:
            ForbiddenError: No ``team.create`` for a team at the top, or no manager of
                the parent (403).
            NotFoundError: The parent does not exist (404).
        """
        await self._check_parent(payload.parent_id, principal, moving=None)
        wanted = list(NEW_TEAM_FEATURES if payload.features is None else payload.features)
        self._check_new_features(set(wanted), principal)
        me = await self.session.scalar(
            select(PrincipalRow.id).where(PrincipalRow.sub == principal.sub)
        )
        name = payload.name.strip() or payload.name
        team = Team(
            id=uuid.uuid4(),
            name=name,
            slug=await self._taken_check(payload.slug)
            if payload.slug is not None
            else await self._free_slug(name),
            parent_id=payload.parent_id,
            features=[f for f in TEAM_FEATURES if f in wanted],
        )
        self.session.add(team)
        await self.session.flush()
        if features.MEETINGS in wanted:
            await ensure_meeting_settings(self.session, team.id)
        await holders.make_new_team_roles(self.session, team.id, me, principal.sub)
        await ensure_team_board(self.session, team.id, name)
        await self._audit(principal, team.id, {"op": "create"})
        await self.session.flush()
        self._forget()
        if me is not None:
            # The principal was resolved before the new membership; add its rights.
            principal = replace(
                principal,
                team_permissions={
                    **principal.team_permissions,
                    team.id: frozenset(holders.NEW_TEAM_ROLES[0][2]),
                },
            )
        return await self.detail(team.id, principal)

    async def patch(
        self, team_id: uuid.UUID, payload: TeamPatch, principal: Principal
    ) -> TeamDetailOut:
        """Rename a free team or move a team under another parent.

        Raises:
            ForbiddenError: Not a manager of the team or of the new parent (403).
            ConflictError: An inherent team takes no name and no parent (409
                ``inherent_team``).
            ValidationProblem: The move makes a cycle (422 ``team_cycle``).
        """
        team = await self._row(team_id, lock=True)
        await self._require_readable(team, principal)
        if team.archived_at is not None:
            raise ConflictError("The team is archived.", code="team_archived")
        fields = payload.model_fields_set
        if "parent_id" in fields and payload.parent_id != team.parent_id:
            if not principal.has(ADMIN_TEAMS):
                raise ForbiddenError(
                    "Only admin.teams changes the parent of a team.",
                    code="admin_teams_required",
                )
            if team.is_root:
                raise ValidationProblem(
                    "The root team has no parent.",
                    code="team_is_root",
                    errors=[{"field": "parentId", "msg": "root team"}],
                )
        if payload.features is not None:
            await self._switch_features(team, set(payload.features), principal)
            if fields <= {"features"}:
                await self.session.flush()
                return await self.detail(team.id, principal)
        await self._require_manage(team_id, principal)
        if payload.slug is not None and payload.slug != team.slug:
            _set_columns(team, slug=await self._taken_check(payload.slug))
        moves = "parent_id" in fields and payload.parent_id != team.parent_id
        if moves:
            await self._check_parent(payload.parent_id, principal, moving=team.id)
        name = None if payload.name is None else (payload.name.strip() or team.name)
        changes = {
            **({"parent_id": payload.parent_id} if moves else {}),
            **({"name": name} if name is not None else {}),
        }
        if changes:
            await self.session.execute(update(Team).where(Team.id == team.id).values(**changes))
        if name is not None:
            await self.session.execute(
                update(TodoBoard).where(TodoBoard.team_id == team.id).values(name=name)
            )
        await self._audit(principal, team.id, {"op": "update"})
        await self.session.flush()
        return await self.detail(team.id, principal)

    @staticmethod
    def _check_new_features(wanted: set[str], principal: Principal) -> None:
        """Check the features of a new team (spec 003565).

        Raises:
            ForbiddenError: ``meetings`` or ``substitutes`` without ``admin.teams``
                (403 ``admin_teams_required``).
            ValidationProblem: ``substitutes`` without ``meetings`` (422
                ``feature_needs_meetings``).
        """
        if wanted - features.TEAM_SWITCHED and not principal.has(ADMIN_TEAMS):
            raise ForbiddenError(
                "Only admin.teams makes a team with meetings or substitutes.",
                code="admin_teams_required",
            )
        if features.SUBSTITUTES in wanted and features.MEETINGS not in wanted:
            raise ValidationProblem(
                "The substitutes need the meetings.",
                code="feature_needs_meetings",
                errors=[{"field": "features", "msg": "substitutes needs meetings"}],
            )

    async def _switch_features(self, team: Team, wanted: set[str], principal: Principal) -> None:
        """Switch the features of a team (spec 003532, 003535, 003569).

        A switch-off of ``meetings`` switches ``substitutes`` off too. A feature keeps
        its data while it is off (spec 003516).

        Raises:
            ForbiddenError: ``meetings`` or ``substitutes`` without ``admin.teams``
                (``admin_teams_required``), another feature without ``team.manage``
                (``team_manage_required``) (403).
            ValidationProblem: ``substitutes`` without ``meetings`` (422
                ``feature_needs_meetings``).
            ConflictError: ``meetings`` off while the team uses it (409
                ``team_feature_in_use``).
        """
        before = set(team.features or ())
        if features.MEETINGS in before - wanted:
            wanted.discard(features.SUBSTITUTES)
        changed = before ^ wanted
        if not changed:
            return
        if changed - features.TEAM_SWITCHED and not principal.has(ADMIN_TEAMS):
            raise ForbiddenError(
                "Only admin.teams switches meetings and substitutes.",
                code="admin_teams_required",
            )
        if changed & features.TEAM_SWITCHED:
            await self._require_manage(team.id, principal)
        if features.SUBSTITUTES in wanted and features.MEETINGS not in wanted:
            raise ValidationProblem(
                "The substitutes need the meetings.",
                code="feature_needs_meetings",
                errors=[{"field": "features", "msg": "substitutes needs meetings"}],
            )
        if features.MEETINGS in before - wanted:
            blockers = await self._meetings_in_use(team.id)
            if blockers:
                raise ConflictError(
                    "The team uses its meetings.",
                    code="team_feature_in_use",
                    errors=[{"field": b, "msg": f"{b} uses the meetings"} for b in blockers],
                )
        team.features = [f for f in TEAM_FEATURES if f in wanted]
        if features.MEETINGS in wanted - before:
            await ensure_meeting_settings(self.session, team.id)
        await self._audit(
            principal,
            team.id,
            {
                "op": "features",
                "on": ",".join(sorted(wanted - before)),
                "off": ",".join(sorted(before - wanted)),
            },
        )

    async def _meetings_in_use(self, team_id: uuid.UUID) -> list[str]:
        """What keeps ``meetings`` on: a live meeting, an open vote, an Antragsart."""
        live = await self.session.scalar(
            select(Meeting.id)
            .where(Meeting.gremium_id == team_id, Meeting.status == "live")
            .limit(1)
        )
        open_vote = await self.session.scalar(
            select(Vote.id)
            .outerjoin(Meeting, Meeting.id == Vote.meeting_id)
            .where(
                Vote.status == "open",
                or_(Meeting.gremium_id == team_id, Vote.eligible_group == str(team_id)),
            )
            .limit(1)
        )
        app_type = await self.session.scalar(
            select(ApplicationType.id).where(ApplicationType.gremium_id == team_id).limit(1)
        )
        found = (("meeting", live), ("vote", open_vote), ("applicationType", app_type))
        return [name for name, row in found if row is not None]

    async def _require_readable(self, team: Team, principal: Principal) -> None:
        infos = await team_infos(self.session, ids=(team.id,))
        if not infos or not await self.can_read(infos[0], principal):
            raise NotFoundError(f"team {team.id} not found")

    async def _content(self, team_id: uuid.UUID) -> list[str]:
        """The kinds of content of a free team (spec 003566)."""
        reads = {
            "card": select(TodoCard.id)
            .join(TodoBoard, TodoBoard.id == TodoCard.board_id)
            .where(TodoBoard.team_id == team_id),
            "info": select(TeamInfoRow.team_id).where(
                TeamInfoRow.team_id == team_id, TeamInfoRow.version > 0
            ),
            "appointment": select(Invitation.id).where(Invitation.team_id == team_id),
            "event": select(Event.id).where(Event.team_id == team_id),
            "applicationType": select(ApplicationTypeTeam.team_id).where(
                ApplicationTypeTeam.team_id == team_id
            ),
            "meeting": select(Meeting.id).where(Meeting.gremium_id == team_id),
        }
        found = [(kind, await self.session.scalar(stmt.limit(1))) for kind, stmt in reads.items()]
        return [kind for kind, row in found if row is not None]

    async def archive(self, team_id: uuid.UUID, principal: Principal) -> TeamDetailOut:
        """Archive a team and end its memberships (spec 003567, 003570).

        A membership that is valid today ends yesterday; one that starts today or later
        goes.

        Raises:
            ForbiddenError: No ``admin.teams`` (403 ``admin_teams_required``).
            ConflictError: The root team (``team_is_root``), an archived team
                (``team_archived``), an OIDC mapping (``team_has_oidc_mappings``), a use
                of the meetings (``team_feature_in_use``) or a child team that is not
                archived (``team_has_sub_teams``) (409).
        """
        team = await self._row(team_id, lock=True)
        if not principal.has(ADMIN_TEAMS):
            raise ForbiddenError("Only admin.teams archives a team.", code="admin_teams_required")
        if team.is_root:
            raise ConflictError("The root team stays.", code="team_is_root")
        if team.archived_at is not None:
            raise ConflictError("The team is archived.", code="team_archived")
        roles = select(Role.id).where(Role.team_id == team.id)
        if await self.session.scalar(
            select(OidcMapping.id).where(OidcMapping.role_id.in_(roles)).limit(1)
        ):
            raise ConflictError("The IdP gives a role of the team.", code="team_has_oidc_mappings")
        blockers = await self._meetings_in_use(team.id)
        if blockers:
            raise ConflictError(
                "The team uses its meetings.",
                code="team_feature_in_use",
                errors=[{"field": b, "msg": f"{b} uses the meetings"} for b in blockers],
            )
        if await self.session.scalar(
            select(Team.id).where(Team.parent_id == team.id, Team.archived_at.is_(None)).limit(1)
        ):
            raise ConflictError("A child team is not archived.", code="team_has_sub_teams")
        today = holders.local_today()
        await self.session.execute(
            delete(Membership).where(Membership.role_id.in_(roles), Membership.valid_from >= today)
        )
        await self.session.execute(
            update(Membership)
            .where(
                Membership.role_id.in_(roles),
                or_(Membership.valid_until.is_(None), Membership.valid_until >= today),
            )
            .values(valid_until=today - timedelta(days=1))
        )
        _set_columns(team, archived_at=func.now())
        await self._audit(principal, team.id, {"op": "archive"})
        await self.session.flush()
        self._forget()
        return await self.detail(team.id, principal)

    async def unarchive(self, team_id: uuid.UUID, principal: Principal) -> TeamDetailOut:
        """Make an archived team a normal team again; no membership starts (spec 003567).

        Raises:
            ForbiddenError: No ``admin.teams`` (403 ``admin_teams_required``).
            ConflictError: The team is not archived (409 ``team_not_archived``).
        """
        team = await self._row(team_id, lock=True)
        if not principal.has(ADMIN_TEAMS):
            raise ForbiddenError("Only admin.teams archives a team.", code="admin_teams_required")
        if team.archived_at is None:
            raise ConflictError("The team is not archived.", code="team_not_archived")
        _set_columns(team, archived_at=None)
        await self._audit(principal, team.id, {"op": "unarchive"})
        await self.session.flush()
        return await self.detail(team.id, principal)

    async def delete(self, team_id: uuid.UUID, principal: Principal) -> None:
        """Delete a free team that was never used: no membership, sub-team or card.

        Raises:
            ForbiddenError: No ``admin.teams`` (403 ``admin_teams_required``).
            ConflictError: The root team (``team_is_root``), a
                role with a membership, also an ended one (``team_has_history``), a team
                with sub-teams (``team_has_sub_teams``) or a board with cards
                (``team_board_not_empty``) (409).
        """
        team = await self._row(team_id, lock=True)
        if not principal.has(ADMIN_TEAMS):
            raise ForbiddenError("Only admin.teams deletes a team.", code="admin_teams_required")
        if team.is_root:
            raise ConflictError("The root team stays.", code="team_is_root")
        history = await self.session.scalar(
            select(Membership.id)
            .join(Role, Role.id == Membership.role_id)
            .where(Role.team_id == team.id)
            .limit(1)
        )
        if history is not None:
            raise ConflictError("A role of the team has a membership.", code="team_has_history")
        if await self.session.scalar(select(Team.id).where(Team.parent_id == team.id).limit(1)):
            raise ConflictError("The team has sub-teams.", code="team_has_sub_teams")
        content = await self._content(team.id)
        if content:
            raise ConflictError(
                "The team has content.",
                code="team_has_content",
                errors=[{"field": c, "msg": f"the team has {c}"} for c in content],
            )
        await self.session.execute(delete(Role).where(Role.team_id == team.id))
        await self.session.execute(delete(Team).where(Team.id == team.id))
        await self._audit(principal, team.id, {"op": "delete"})

    async def _taken_check(self, slug: str) -> str:
        """Return ``slug`` when no team has it (409 ``team_slug_taken``, spec 003531)."""
        if await self.session.scalar(select(Team.id).where(Team.slug == slug)) is not None:
            raise ConflictError("Another team has the slug.", code="team_slug_taken")
        return slug

    async def _free_slug(self, name: str) -> str:
        """Return a slug from the name that no team has (spec 003531)."""
        base = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-") or "team"
        taken = set(
            (
                await self.session.scalars(
                    select(Team.slug).where(or_(Team.slug == base, Team.slug.like(f"{base}-%")))
                )
            ).all()
        )
        return next(
            candidate
            for candidate in chain((base,), (f"{base}-{n}" for n in count(2)))
            if candidate not in taken
        )
