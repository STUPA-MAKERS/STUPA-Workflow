"""The reads and writes of the teams (F/collaboration/teams/003074).

Rights, checked here on the server:

* read — a person reads a team with ``team.view`` in it, by a role of the team or of
  the root team, or with ``org.admin.team.manage`` (spec 003574, 003568), in ``access``.
* write — only ``org.admin.team.manage`` makes a team, changes its name, its parent, its
  features, its language and its CD variant, archives it and deletes it (spec 003565,
  003583, 003566, 003567, 003569). A new team gets the roles "Leitung" and
  "Mitglied" and no member (spec 003545).

A team with sub-teams is not deleted, and neither is a team with history or content
(spec 003566).

No method commits; the router commits.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import aliased

from app.modules.application_types.models import ApplicationType, ApplicationTypeTeam
from app.modules.applications.models import Application
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.principal import Principal
from app.modules.budget.tree.service_base import lock_tree
from app.modules.budget.tree_models import Budget
from app.modules.calendar.models import Invitation
from app.modules.events.models import Event
from app.modules.meetings.models import (
    DEFAULT_TEAM_DELEGATION_LEAD_MINUTES,
    DEFAULT_TEAM_DELEGATION_MAX_PER_DELEGATE,
    DEFAULT_TEAM_QUORUM_PERCENT,
    DEFAULT_TEAM_REPEAT_QUORUM_PERCENT,
    Meeting,
    MeetingSettings,
)
from app.modules.site_config.features import Feature, feature_on
from app.modules.site_config.models import CdVariant
from app.modules.site_config.square_logos import team_logo_url
from app.modules.team_pages.access import ADMIN_TEAMS, can_read_team
from app.modules.team_pages.schemas import (
    TeamCreate,
    TeamDetailOut,
    TeamOut,
    TeamPatch,
)
from app.modules.team_pages.tabs_service import TeamTabsService
from app.modules.teams import features, holders
from app.modules.teams.members import (
    TeamSummary,
    ensure_meeting_settings,
    team_infos,
)
from app.modules.teams.models import (
    NEW_TEAM_FEATURES,
    TEAM_FEATURES,
    Membership,
    OidcMapping,
    Role,
    Team,
    TeamInfo,
)
from app.modules.todos.boards import ensure_team_board
from app.modules.todos.models import TodoBoard, TodoCard
from app.modules.voting.models import Vote
from app.settings import get_settings
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError, ValidationProblem


def _set_columns(row: Team, **values: object) -> None:
    """Write the columns of a row that the session flushes."""
    for name, value in values.items():
        setattr(row, name, value)


def _check_features(wanted: set[str]) -> None:
    """Refuse ``substitutes`` without ``meetings`` (422 ``feature_needs_meetings``)."""
    if features.SUBSTITUTES in wanted and features.MEETINGS not in wanted:
        raise ValidationProblem(
            "The substitutes need the meetings.",
            code="feature_needs_meetings",
            errors=[{"field": "features", "msg": "substitutes needs meetings"}],
        )


def _require_admin(principal: Principal, what: str) -> None:
    """Raise 403 ``admin_teams_required`` without ``org.admin.team.manage`` (spec 003565)."""
    if not principal.has(ADMIN_TEAMS):
        raise ForbiddenError(f"Only org.admin.team.manage {what}.", code="admin_teams_required")


class TeamService:
    """The team reads and writes of one request."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to the session of the request."""
        self.session = session

    async def _row(self, team_id: uuid.UUID, *, lock: bool = False) -> Team:
        """Return the team row.

        Raises:
            NotFoundError: No team has the id (404).
        """
        stmt = select(Team).where(Team.id == team_id)
        row = await self.session.scalar(
            (stmt.with_for_update() if lock else stmt).execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError(f"team {team_id} not found", code="team_not_found")
        return row

    async def _meeting_defaults(self) -> dict[str, object]:
        """The values that a team starts its meetings with (spec 000906)."""
        row = await self.session.get(MeetingSettings, 1)
        if row is None:
            return {
                "quorum_percent": DEFAULT_TEAM_QUORUM_PERCENT,
                "repeat_quorum_percent": DEFAULT_TEAM_REPEAT_QUORUM_PERCENT,
                "delegation_lead_minutes": DEFAULT_TEAM_DELEGATION_LEAD_MINUTES,
                "delegation_max_per_delegate": DEFAULT_TEAM_DELEGATION_MAX_PER_DELEGATE,
            }
        return {
            "quorum_percent": row.default_quorum_percent,
            "repeat_quorum_percent": row.default_repeat_quorum_percent,
            "guests_may_vote": row.default_guests_may_vote,
            "allow_vote_delegation": row.default_allow_vote_delegation,
            "delegation_lead_minutes": row.default_delegation_lead_minutes,
            "delegation_max_per_delegate": row.default_delegation_max_per_delegate,
        }

    # ----- reads -----

    async def _outs(self, infos: list[TeamSummary], principal: Principal) -> list[TeamOut]:
        """Build the rows of the page Teams (spec 003527, 003543, 003418, 000757)."""
        if not infos:
            return []
        ids = [t.id for t in infos]
        tabs = TeamTabsService(self.session, get_settings().local_timezone)
        own = await tabs.own_roles(principal)
        counts = await tabs.counted_members(ids)
        upcoming = (
            await tabs.next_meetings(
                [i for i in ids if principal.has_in(i, "team.meeting.view")],
                tabs.today(datetime.now(UTC)),
            )
            if await feature_on(self.session, Feature.MEETINGS)
            else {}
        )
        logos = await tabs.square_logos(ids)
        boards = await tabs.readable_boards(ids, principal)
        return [
            TeamOut(
                id=t.id,
                name=t.name,
                parent_id=t.parent_id,
                parent_name=t.parent_name,
                board_id=boards.get(t.id),
                member_count=counts.get(t.id, 0),
                is_member=role is not None,
                role_key=role[0] if role else None,
                role_name=role[1] if role else None,
                live=nxt is not None and nxt.status == "live",
                next_meeting=nxt,
                logo_url=team_logo_url(t.id) if t.id in logos else None,
                features=tuple(f for f in TEAM_FEATURES if f in t.features),
                is_root=t.is_root,
                archived=t.archived,
                default_lang=t.default_lang,
                cd_variant_id=t.cd_variant_id,
            )
            for t in infos
            for role in (own.get(t.id),)
            for nxt in (upcoming.get(t.id),)
        ]

    async def can_read(self, info: TeamSummary, principal: Principal) -> bool:
        """Tell if the principal reads the team (spec 003574, 003568)."""
        return await can_read_team(self.session, info, principal)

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
        """A team with its sub-teams that the principal reads.

        Raises:
            NotFoundError: No team has the id, or the principal does not read it (404).
        """
        infos = await team_infos(self.session, ids=(team_id,))
        if not infos or not await self.can_read(infos[0], principal):
            raise NotFoundError(f"team {team_id} not found", code="team_not_found")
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
        return TeamDetailOut(team=team, sub_teams=tuple(subs))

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

    async def _check_parent(self, parent_id: uuid.UUID | None, *, moving: uuid.UUID | None) -> None:
        """Check that a team can stand under ``parent_id`` (or at the top for None).

        Raises:
            NotFoundError: The parent does not exist (404).
            ConflictError: The parent is archived (409 ``team_archived``).
            ValidationProblem: The move makes a cycle (422 ``team_cycle``).
        """
        if parent_id is None:
            return
        parent = await self._row(parent_id)
        if parent.archived_at is not None:
            raise ConflictError("The team is archived.", code="team_archived")
        if moving is not None and moving in await self._ancestors(parent_id):
            raise ValidationProblem(
                "A team cannot be under itself.",
                code="team_cycle",
                errors=[{"field": "parentId", "msg": "cycle"}],
            )

    async def _require_cd_variant(self, variant_id: uuid.UUID | None) -> None:
        """Check the CD variant on the server; the id of the client is untrusted.

        Raises:
            ValidationProblem: No CD variant has this id (422).
        """
        if variant_id is not None and await self.session.get(CdVariant, variant_id) is None:
            raise ValidationProblem(
                "Unknown CD variant.",
                errors=[{"field": "cdVariantId", "msg": f"{variant_id} does not exist"}],
            )

    async def create(self, payload: TeamCreate, principal: Principal) -> TeamDetailOut:
        """Make a team with its roles and its board; nobody becomes a member (spec 003545).

        Raises:
            ForbiddenError: No ``org.admin.team.manage`` (403 ``admin_teams_required``).
            NotFoundError: The parent does not exist (404).
        """
        _require_admin(principal, "makes a team")
        await self._check_parent(payload.parent_id, moving=None)
        wanted = list(NEW_TEAM_FEATURES if payload.features is None else payload.features)
        _check_features(set(wanted))
        await self._require_cd_variant(payload.cd_variant_id)
        name = payload.name.strip() or payload.name
        team = Team(
            id=uuid.uuid4(),
            name=name,
            parent_id=payload.parent_id,
            features=[f for f in TEAM_FEATURES if f in wanted],
            default_lang=payload.default_lang,
            cd_variant_id=payload.cd_variant_id,
        )
        self.session.add(team)
        await self.session.flush()
        if features.MEETINGS in wanted:
            await ensure_meeting_settings(self.session, team.id, await self._meeting_defaults())
        await holders.make_new_team_roles(self.session, team.id)
        await ensure_team_board(self.session, team.id, name)
        await self._audit(principal, team.id, {"op": "create"})
        await self.session.flush()
        return await self.detail(team.id, principal)

    async def patch(
        self, team_id: uuid.UUID, payload: TeamPatch, principal: Principal
    ) -> TeamDetailOut:
        """Change the name, the parent, the features, the language or the CD variant.

        Raises:
            ForbiddenError: No ``org.admin.team.manage`` (403 ``admin_teams_required``).
            NotFoundError: No team has the id (404).
            ConflictError: The team is archived (409 ``team_archived``).
            ValidationProblem: The root team takes no parent, or the move makes a cycle
                (422).
        """
        team = await self._row(team_id, lock=True)
        _require_admin(principal, "changes a team")
        if team.archived_at is not None:
            raise ConflictError("The team is archived.", code="team_archived")
        fields = payload.model_fields_set
        moves = "parent_id" in fields and payload.parent_id != team.parent_id
        if moves:
            if team.is_root:
                raise ValidationProblem(
                    "The root team has no parent.",
                    code="team_is_root",
                    errors=[{"field": "parentId", "msg": "root team"}],
                )
            await self._check_parent(payload.parent_id, moving=team.id)
        if payload.features is not None:
            await self._switch_features(team, set(payload.features), principal)
        if "cd_variant_id" in fields:
            await self._require_cd_variant(payload.cd_variant_id)
        name = None if payload.name is None else (payload.name.strip() or team.name)
        changes = {
            **({"parent_id": payload.parent_id} if moves else {}),
            **({"name": name} if name is not None else {}),
            **({"default_lang": payload.default_lang} if payload.default_lang else {}),
            **({"cd_variant_id": payload.cd_variant_id} if "cd_variant_id" in fields else {}),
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

    async def _switch_features(self, team: Team, wanted: set[str], principal: Principal) -> None:
        """Switch the features of a team (spec 003532, 003535, 003569).

        A switch-off of ``meetings`` switches ``substitutes`` off too. A feature keeps
        its data while it is off (spec 003516). The caller checked ``org.admin.team.manage``.

        Raises:
            ValidationProblem: ``substitutes`` without ``meetings`` (422
                ``feature_needs_meetings``).
            ConflictError: ``meetings`` off while the team uses it (409
                ``team_feature_in_use``).
        """
        before = set(team.features or ())
        if features.MEETINGS in before - wanted:
            wanted.discard(features.SUBSTITUTES)
        if not before ^ wanted:
            return
        _check_features(wanted)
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
            await ensure_meeting_settings(self.session, team.id, await self._meeting_defaults())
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
            select(Meeting.id).where(Meeting.team_id == team_id, Meeting.status == "live").limit(1)
        )
        open_vote = await self.session.scalar(
            select(Vote.id)
            .outerjoin(Meeting, Meeting.id == Vote.meeting_id)
            .where(
                Vote.status == "open",
                or_(Meeting.team_id == team_id, Vote.eligible_group == str(team_id)),
            )
            .limit(1)
        )
        app_type = await self.session.scalar(
            select(ApplicationType.id).where(ApplicationType.team_id == team_id).limit(1)
        )
        found = (("meeting", live), ("vote", open_vote), ("applicationType", app_type))
        return [name for name, row in found if row is not None]

    async def _content(self, team_id: uuid.UUID) -> list[str]:
        """The kinds of content of a free team (spec 003566)."""
        reads = {
            "card": select(TodoCard.id)
            .join(TodoBoard, TodoBoard.id == TodoCard.board_id)
            .where(TodoBoard.team_id == team_id),
            "info": select(TeamInfo.team_id).where(
                TeamInfo.team_id == team_id, TeamInfo.version > 0
            ),
            "appointment": select(Invitation.id).where(Invitation.team_id == team_id),
            "event": select(Event.id).where(Event.team_id == team_id),
            "applicationType": select(ApplicationType.id)
            .outerjoin(ApplicationTypeTeam)
            .where(or_(ApplicationType.team_id == team_id, ApplicationTypeTeam.team_id == team_id)),
            "meeting": select(Meeting.id).where(Meeting.team_id == team_id),
            "vote": select(Vote.id).where(Vote.eligible_group == str(team_id)),
            "application": select(Application.id).where(
                or_(Application.team_id == team_id, Application.vote_team_id == team_id)
            ),
        }
        found = [(kind, await self.session.scalar(stmt.limit(1))) for kind, stmt in reads.items()]
        return [kind for kind, row in found if row is not None]

    async def archive(self, team_id: uuid.UUID, principal: Principal) -> TeamDetailOut:
        """Archive a team and end its memberships (spec 003567, 003570).

        A membership that is valid today ends yesterday; one that starts today or later
        goes.

        Raises:
            ForbiddenError: No ``org.admin.team.manage`` (403 ``admin_teams_required``).
            ConflictError: The root team (``team_is_root``), an archived team
                (``team_archived``), an OIDC mapping (``team_has_oidc_mappings``), a use
                of the meetings (``team_feature_in_use``) or a child team that is not
                archived (``team_has_sub_teams``) (409).
        """
        team = await self._row(team_id, lock=True)
        if not principal.has(ADMIN_TEAMS):
            raise ForbiddenError(
                "Only org.admin.team.manage archives a team.", code="admin_teams_required"
            )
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
        return await self.detail(team.id, principal)

    async def unarchive(self, team_id: uuid.UUID, principal: Principal) -> TeamDetailOut:
        """Make an archived team a normal team again; no membership starts (spec 003567).

        Raises:
            ForbiddenError: No ``org.admin.team.manage`` (403 ``admin_teams_required``).
            ConflictError: The team is not archived (409 ``team_not_archived``).
        """
        team = await self._row(team_id, lock=True)
        if not principal.has(ADMIN_TEAMS):
            raise ForbiddenError(
                "Only org.admin.team.manage archives a team.", code="admin_teams_required"
            )
        if team.archived_at is None:
            raise ConflictError("The team is not archived.", code="team_not_archived")
        _set_columns(team, archived_at=None)
        await self._audit(principal, team.id, {"op": "unarchive"})
        await self.session.flush()
        return await self.detail(team.id, principal)

    async def _lock_budget_trees(self, team_id: uuid.UUID) -> None:
        """Lock the tree of each Kostenstelle that names the team, before the team (spec 000927).

        The delete clears ``view_team_id`` and ``decision_team_id`` of those Kostenstellen
        through the foreign key, so it writes in their trees. A write in a tree takes the
        lock of the tree first and the team second; the delete keeps that order. The ids
        are in a fixed order, so two deletes do not wait for each other.
        """
        named = (
            await self.session.scalars(
                select(Budget.id)
                .where(or_(Budget.view_team_id == team_id, Budget.decision_team_id == team_id))
                .order_by(Budget.id)
            )
        ).all()
        for budget_id in named:
            await lock_tree(self.session, budget_id)

    async def delete(self, team_id: uuid.UUID, principal: Principal) -> None:
        """Delete a free team that was never used: no membership, sub-team or card.

        Raises:
            ForbiddenError: No ``org.admin.team.manage`` (403 ``admin_teams_required``).
            ConflictError: The root team (``team_is_root``), a
                role with a membership, also an ended one (``team_has_history``), a team
                with sub-teams (``team_has_sub_teams``), a budget of the team
                (``team_has_budget``, spec 000844) or content of the team
                (``team_has_content``) (409).
        """
        if not principal.has(ADMIN_TEAMS):
            raise ForbiddenError(
                "Only org.admin.team.manage deletes a team.", code="admin_teams_required"
            )
        await self._lock_budget_trees(team_id)
        team = await self._row(team_id, lock=True)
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
        if await self.session.scalar(select(Budget.id).where(Budget.team_id == team.id).limit(1)):
            raise ConflictError(
                "A budget belongs to the team. Delete the budget first.", code="team_has_budget"
            )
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
