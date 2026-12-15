"""Gremium CRUD plus the per-gremium protocol mail-recipient list."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import func, or_, select, update

from app.modules.admin.schemas import (
    GremiumAdminOut,
    GremiumCreate,
    GremiumMailRecipients,
    GremiumOut,
    GremiumPublicPreview,
    GremiumUpdate,
)
from app.modules.admin.service.service_base import ConfigServiceBase
from app.modules.application_types.models import ApplicationType
from app.modules.audit.actions import AuditAction
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.files.service import FilesService
from app.modules.gremien.models import DEFAULT_TERM_START_MONTH
from app.modules.meetings.models import Meeting, MeetingSettings
from app.modules.meetings.periods import guests_may_vote, statute_rules
from app.modules.site_config.models import CdVariant
from app.modules.teams import holders
from app.modules.teams.members import ensure_gremium_team, meeting_team
from app.modules.teams.models import GREMIUM_FEATURES, Membership, Team, TeamMeetingSettings
from app.modules.teams.models import Role as TeamRole
from app.modules.todos.boards import ensure_team_board
from app.modules.todos.models import TodoBoard, TodoCard, TodoComment
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem


def _gremium_out(row: Team, settings: TeamMeetingSettings) -> GremiumOut:
    return GremiumOut(
        id=row.id,
        name=row.name or "",
        slug=row.slug or "",
        cd_variant_id=row.cd_variant_id,
        default_lang=row.default_lang,
        allow_vote_delegation=settings.allow_vote_delegation,
        delegation_lead_minutes=settings.delegation_lead_minutes,
        delegation_allow_external=settings.delegation_allow_external,
        delegation_max_per_delegate=settings.delegation_max_per_delegate,
        delegation_in_elections=bool(settings.delegation_in_elections),
        quorum_percent=settings.quorum_percent,
        quorum_min_present=settings.quorum_min_present,
        repeat_quorum_percent=settings.repeat_quorum_percent,
        guests_may_vote=bool(settings.guests_may_vote),
        term_start_month=settings.term_start_month,
        protocols_public=bool(settings.protocols_public),
        chair_role_id=row.chair_role_id,
    )


def _set_chair_role(row: Team, role_id: UUID | None) -> None:
    """Write the Vorsitz role of the gremium (spec 003381)."""
    row.chair_role_id = role_id


def _guests_vote(row: TeamMeetingSettings, watch_with_quorum: bool) -> bool:
    """Tell if guests can get a ballot by the rule of (spec 000904, 000905)."""
    return guests_may_vote(bool(row.guests_may_vote), row.quorum_percent, watch_with_quorum)


def _apply_quorum(row: TeamMeetingSettings, payload: GremiumUpdate) -> None:
    """Write the quorum fields, the guest switch and the term start that the patch sent.

    The three quorum fields can be cleared to null.
    """
    nullable = ("quorum_percent", "quorum_min_present", "repeat_quorum_percent")
    writes: dict[str, int | bool | None] = {
        **{name: getattr(payload, name) for name in nullable if name in payload.model_fields_set},
        **({} if payload.guests_may_vote is None else {"guests_may_vote": payload.guests_may_vote}),
        **(
            {}
            if payload.term_start_month is None
            else {"term_start_month": payload.term_start_month}
        ),
    }
    for name, value in writes.items():
        setattr(row, name, value)


_DELEGATION_FIELDS = (
    "allow_vote_delegation",
    "delegation_lead_minutes",
    "delegation_allow_external",
    "delegation_max_per_delegate",
    "delegation_in_elections",
)


def _apply_delegation(row: TeamMeetingSettings, payload: GremiumUpdate) -> None:
    """Write the delegation settings that the patch sent. None means "not sent"."""
    writes = {name: getattr(payload, name) for name in _DELEGATION_FIELDS}
    for name, value in writes.items():
        if value is not None:
            setattr(row, name, value)


class GremiumOps(ConfigServiceBase):
    """Gremium CRUD and the protocol recipient list."""

    async def list_gremien(self) -> list[GremiumOut]:
        """List the gremien by name."""
        rows = (
            await self.session.execute(
                select(Team, TeamMeetingSettings)
                .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                .order_by(Team.name)
            )
        ).tuples()
        return [_gremium_out(r, settings) for r, settings in rows]

    async def list_gremien_admin(self) -> list[GremiumAdminOut]:
        """List the gremien with the number of members and of gremium roles.

        Two grouped counts give the numbers for all gremien at once, so the admin
        list needs no request per gremium.

        The member count holds the memberships of active principals only. The
        membership list marks each row with the same rule (``active``), and the
        members page counts only the active rows.
        """
        rows = (
            (
                await self.session.execute(
                    select(Team, TeamMeetingSettings)
                    .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
                    .order_by(Team.name)
                )
            )
            .tuples()
            .all()
        )
        today = holders.local_today()
        member_rows = (
            await self.session.execute(
                select(TeamRole.team_id, func.count(func.distinct(Membership.principal_id)))
                .join(Membership, Membership.role_id == TeamRole.id)
                .join(holders.ACCOUNT, holders.ACCOUNT.c.id == Membership.principal_id)
                .where(holders.valid_on(today), holders.account_counts(today))
                .group_by(TeamRole.team_id)
            )
        ).all()
        members: dict[UUID, int] = {gid: int(n) for gid, n in member_rows}
        role_rows = (
            await self.session.execute(
                select(TeamRole.team_id, func.count(TeamRole.id)).group_by(TeamRole.team_id)
            )
        ).all()
        roles: dict[UUID, int] = {gid: int(n) for gid, n in role_rows}
        return [
            GremiumAdminOut(
                **_gremium_out(r, settings).model_dump(),
                member_count=members.get(r.id, 0),
                role_count=roles.get(r.id, 0),
            )
            for r, settings in rows
        ]

    async def create_gremium(self, payload: GremiumCreate, actor: str) -> GremiumOut:
        """Create a gremium with its forced roles and its default to-do board.

        Raises:
            ConflictError: The slug exists already.
        """
        if await self._slug_taken(payload.slug, None):
            raise ConflictError(
                f"gremium slug {payload.slug!r} already exists",
                code="gremium_slug_exists",
            )
        await self._require_cd_variant(payload.cd_variant_id)
        row = Team(
            name=payload.name,
            slug=payload.slug,
            cd_variant_id=payload.cd_variant_id,
            default_lang=payload.default_lang,
            features=list(GREMIUM_FEATURES),
        )
        self.session.add(row)
        await self.session.flush()
        settings = TeamMeetingSettings(
            team_id=row.id,
            allow_vote_delegation=payload.allow_vote_delegation,
            delegation_lead_minutes=payload.delegation_lead_minutes,
            delegation_allow_external=payload.delegation_allow_external,
            delegation_max_per_delegate=payload.delegation_max_per_delegate,
            delegation_in_elections=payload.delegation_in_elections,
            quorum_percent=payload.quorum_percent,
            quorum_min_present=payload.quorum_min_present,
            repeat_quorum_percent=payload.repeat_quorum_percent,
            guests_may_vote=payload.guests_may_vote,
            term_start_month=await self._term_start_month(payload.term_start_month),
            protocols_public=payload.protocols_public,
        )
        self.session.add(settings)
        await self.session.flush()
        team_id = await ensure_gremium_team(self.session, row.id, row.name)
        creator = await self.session.scalar(
            select(PrincipalRow.id).where(PrincipalRow.sub == actor)
        )
        await holders.make_new_team_roles(self.session, team_id, creator, actor)
        await ensure_team_board(self.session, team_id, payload.name)
        await self._audit(
            actor,
            AuditAction.CONFIG_CHANGE,
            "gremium",
            row.id,
            {"protocolsPublic": settings.protocols_public} if settings.protocols_public else None,
        )
        await self.session.commit()
        return _gremium_out(row, settings)

    async def _term_start_month(self, given: int | None) -> int:
        """Return the term start of a new gremium: the given month, else the setting.

        The value of the meeting settings is only this start value (spec 000948).
        """
        if given is not None:
            return given
        stored = await self.session.scalar(
            select(MeetingSettings.term_start_month).where(MeetingSettings.id == 1)
        )
        return DEFAULT_TERM_START_MONTH if stored is None else int(stored)

    async def gremium_protocols_public(self, gremium_id: UUID) -> bool:
        """Return the flag ``protocols_public`` of a gremium, False when it is missing."""
        value = await self.session.scalar(
            select(TeamMeetingSettings.protocols_public).where(
                TeamMeetingSettings.team_id == gremium_id
            )
        )
        return bool(value)

    async def gremium_public_preview(self, gremium_id: UUID) -> GremiumPublicPreview:
        """Count the protocols that a switch to public would publish.

        Raises:
            NotFoundError: No gremium has this id (404).
        """
        if await meeting_team(self.session, gremium_id) is None:
            raise NotFoundError(f"gremium {gremium_id} not found")
        from app.modules.meetings.protocol_models import Protocol

        base = (
            select(func.count())
            .select_from(Protocol)
            .where(
                Protocol.gremium_id == gremium_id,
                Protocol.status == "final",
                Protocol.public_withheld.is_(False),
            )
        )
        final_count = int(await self.session.scalar(base) or 0)
        missing_count = int(
            await self.session.scalar(
                base.where(
                    or_(
                        Protocol.public_content.is_(None),
                        Protocol.public_pdf_storage_key.is_(None),
                    )
                )
            )
            or 0
        )
        return GremiumPublicPreview(final_count=final_count, missing_count=missing_count)

    async def update_gremium(
        self, gremium_id: UUID, payload: GremiumUpdate, actor: str
    ) -> GremiumOut:
        """Update a gremium.

        ``cdVariantId`` and ``quorumPercent`` are clearable to null, so
        ``model_fields_set`` separates "not sent" from "set to null". A change of the
        publication flag puts the old and the new value into the audit entry, because
        the switch publishes or hides protocols at once.

        Raises:
            NotFoundError: No gremium has this id.
            ConflictError: The new slug exists already.
        """
        row = await meeting_team(self.session, gremium_id)
        settings = await self.session.get(TeamMeetingSettings, gremium_id)
        if row is None or settings is None:
            raise NotFoundError(f"gremium {gremium_id} not found")
        if payload.slug is not None and payload.slug != row.slug:
            if await self._slug_taken(payload.slug, row.id):
                raise ConflictError(
                    f"gremium slug {payload.slug!r} already exists",
                    code="gremium_slug_exists",
                )
            row.slug = payload.slug
        if payload.name is not None:
            row.name = payload.name
        if "cd_variant_id" in payload.model_fields_set:
            await self._require_cd_variant(payload.cd_variant_id)
            row.cd_variant_id = payload.cd_variant_id
        if payload.default_lang is not None:
            row.default_lang = payload.default_lang
        _apply_delegation(settings, payload)
        watch = (await statute_rules(self.session)).guests_watch_with_quorum
        guests_voted = _guests_vote(settings, watch)
        _apply_quorum(settings, payload)
        if guests_voted and not _guests_vote(settings, watch):
            await self._guests_only_watch(row)
        publish = payload.protocols_public
        data: dict[str, object] | None = (
            {"field": "protocolsPublic", "old": bool(settings.protocols_public), "new": publish}
            if publish is not None and publish != bool(settings.protocols_public)
            else None
        )
        if data is not None and publish is not None:
            settings.protocols_public = publish
        if "chair_role_id" in payload.model_fields_set:
            await self._require_own_role(row.id, payload.chair_role_id)
            _set_chair_role(row, payload.chair_role_id)
        await self._audit(actor, AuditAction.CONFIG_CHANGE, "gremium", row.id, data)
        await self.session.commit()
        return _gremium_out(row, settings)

    async def _guests_only_watch(self, row: Team) -> None:
        """Set the open meetings of the Gremium to the guest mode ``watch``.

        The mode of a meeting must not outlive the rule of its Gremium: a quorum or
        the switch ``guests_may_vote`` off takes the ballot from the guests.
        """
        await self.session.execute(
            update(Meeting)
            .where(
                Meeting.gremium_id == row.id,
                Meeting.status != "closed",
                Meeting.guests_mode == "vote",
            )
            .values(guests_mode="watch")
        )

    async def delete_gremium(self, gremium_id: UUID, principal: Principal) -> None:
        """Delete a gremium.

        Role assignments cascade through the FK ``ON DELETE CASCADE``. The meetings
        of the gremium do not go by the cascade alone: each one goes through the
        rules of the meeting delete (``MeetingService.check_deletable`` and
        ``write_delete``). A meeting with an open vote refuses the delete, a final
        protocol needs ``meeting.delete_finalized``, and every vote of the meeting
        goes with a ``vote_delete`` audit entry. A vote of the gremium without a
        meeting stays, because it records a decision,
        for example the vote of an application. An open one refuses the delete.
        One refusal stops the whole delete, and nothing changes.

        A pre-check refuses a gremium that still holds applications, directly or
        through one of its types, because ``application.type_id`` is RESTRICT and
        ``application.gremium_id`` has no ON DELETE: the delete would break an FK and
        end in a 500. A type can move to another gremium, so both ways count. The
        pre-check runs first, so no audit entry is written for a doomed delete. A
        gremium that decides a running vote (``application.vote_gremium_id``) is
        refused too, because the application would stay in its vote state without a
        deciding gremium. A gremium that a budget belongs to is refused as well,
        because ``budget.gremium_id`` is CASCADE: the delete would take the cost
        centres, the bookings and the Haushaltsplan along without the rules of the
        budget delete and without an audit entry for them.

        The to-do comment file rows are locked before the first audit entry, because
        ``finalize_scan`` of an infected file locks its row first and then waits for
        the lock of the audit chain. The board cascade deletes those rows but not
        their objects, which can hold personal data, so the rows go first with an
        audit entry each. The objects go only after the commit, because a failed
        commit brings the rows back and a row without its object is a broken file.

        The delete locks the tree of each cost center that names the gremium, and then
        the gremium row (`_lock_budget_trees`). A concurrent insert of a meeting
        (or a vote of one) takes a key-share lock on that row through its foreign
        key, so it waits for the delete and then fails on the missing gremium. It
        never lands in the cascade without the rules.

        Raises:
            NotFoundError: No gremium has this id (404).
            ForbiddenError: A meeting of the gremium has a final protocol, and the
                caller does not hold ``meeting.delete_finalized``
                (``meeting_finalized``, 403).
            ConflictError: An application of this gremium or of one of its
                application types still exists, the gremium decides the running vote of an
                application (`gremium_decides_vote`), a budget belongs to the
                gremium (`gremium_has_budget`), or a vote of the gremium is open
                (`open_vote`), or the team of the gremium has sub-teams
                (`team_has_sub_teams`, F/collaboration/teams/003062), or a role of
                its team has or had a membership (`team_has_history`, spec 003566)
                (409).
        """
        await self._lock_budget_trees(gremium_id)
        row = await self.session.scalar(
            select(Team)
            .join(TeamMeetingSettings, TeamMeetingSettings.team_id == Team.id)
            .where(Team.id == gremium_id)
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if row is None:
            raise NotFoundError(f"gremium {gremium_id} not found")
        history = await self.session.scalar(
            select(Membership.id)
            .join(TeamRole, TeamRole.id == Membership.role_id)
            .where(TeamRole.team_id == gremium_id)
        )
        if history is not None:
            raise ConflictError("a role of the team has a membership", code="team_has_history")
        from app.modules.applications.models import Application

        in_use = await self.session.scalar(
            select(Application.id)
            .join(ApplicationType, Application.type_id == ApplicationType.id)
            .where(
                or_(
                    ApplicationType.gremium_id == gremium_id,
                    Application.gremium_id == gremium_id,
                )
            )
            .limit(1)
        )
        if in_use is not None:
            raise ConflictError(
                "gremium has existing applications and cannot be deleted",
                code="gremium_in_use",
            )
        deciding = await self.session.scalar(
            select(Application.id).where(Application.vote_gremium_id == gremium_id).limit(1)
        )
        if deciding is not None:
            raise ConflictError(
                "The Gremium decides a running vote of an application. Move the "
                "application out of its vote state first.",
                code="gremium_decides_vote",
            )
        from app.modules.budget.tree_models import Budget

        budget = await self.session.scalar(
            select(Budget.id).where(Budget.gremium_id == gremium_id).limit(1)
        )
        if budget is not None:
            raise ConflictError(
                "A budget belongs to the Gremium. Delete the budget first.",
                code="gremium_has_budget",
            )
        sub_team = await self.session.scalar(
            select(Team.id).where(Team.parent_id == gremium_id).limit(1)
        )
        if sub_team is not None:
            raise ConflictError(
                "The team of the Gremium has sub-teams. Move or delete them first.",
                code="team_has_sub_teams",
            )
        comment_ids = await self._lock_gremium_todos(gremium_id)
        files = FilesService(self.session, storage=self.storage)
        await files.lock_for_messages("todo_comment", comment_ids)
        await self._delete_gremium_votes(gremium_id, principal)
        storage_keys = await files.drop_for_messages(
            "todo_comment", comment_ids, actor=principal.sub
        )
        await self.session.delete(row)
        await self._audit(principal.sub, AuditAction.CONFIG_CHANGE, "gremium", gremium_id)
        await self.session.commit()
        await files.remove_objects(storage_keys)

    async def _lock_budget_trees(self, gremium_id: UUID) -> None:
        """Lock the tree of each cost center that names the gremium, before the gremium.

        The delete clears `view_gremium_id` and `decision_gremium_id` of those cost
        centers through the foreign key, so it writes in their trees. A write in a tree
        takes the lock of the tree first and the gremium second. The delete keeps that
        order, because two requests that take the two locks in two orders stop each
        other and the database ends one of them with an error. The ids are in a fixed
        order, so two deletes do not wait for each other.
        """
        from app.modules.budget.tree.service_base import lock_tree
        from app.modules.budget.tree_models import Budget

        named = (
            await self.session.scalars(
                select(Budget.id)
                .where(
                    or_(
                        Budget.view_gremium_id == gremium_id,
                        Budget.decision_gremium_id == gremium_id,
                    )
                )
                .order_by(Budget.id)
            )
        ).all()
        for budget_id in named:
            await lock_tree(self.session, budget_id)

    async def _lock_gremium_todos(self, gremium_id: UUID) -> list[UUID]:
        """Lock the board of the team of a gremium and its cards; return its comment ids.

        The board goes first and then the cards, the order of every to-do write. The
        card lock is ``FOR UPDATE``, which waits for the key-share lock of a comment
        insert. A comment that binds files therefore commits before the ids are read,
        or its insert waits and then fails on the deleted card. Otherwise its files
        would lose their row through the cascade and keep their object.
        """
        boards = select(TodoBoard.id).where(TodoBoard.team_id == gremium_id)
        await self.session.execute(boards.order_by(TodoBoard.id).with_for_update())
        await self.session.execute(
            select(TodoCard.id)
            .where(TodoCard.board_id.in_(boards))
            .order_by(TodoCard.id)
            .with_for_update()
        )
        return list(
            (
                await self.session.scalars(
                    select(TodoComment.id)
                    .join(TodoCard, TodoCard.id == TodoComment.card_id)
                    .where(TodoCard.board_id.in_(boards))
                    .order_by(TodoComment.id)
                )
            ).all()
        )

    async def _delete_gremium_votes(self, gremium_id: UUID, principal: Principal) -> None:
        """Delete the meetings of a gremium and their votes by their own rules, without a commit.

        The method takes every lock and runs every refusal check BEFORE its first
        audit entry: the meeting rows, then the rules of each meeting, then all
        affected votes in one statement in id order. The first audit write takes the
        advisory lock of the audit chain until the commit, and a vote cancel or
        close locks its vote first and audits after it. A row lock after the first
        audit entry could therefore close a deadlock cycle.

        The vote lock also holds the votes without a meeting, so an open one refuses
        the delete. Those votes stay; only the votes of the meetings go. The imports
        are local, because livevote and voting import the admin models.
        """
        from app.modules.livevote.service import MeetingService
        from app.modules.meetings.models import Meeting
        from app.modules.voting.service import VotingService

        meetings = (
            await self.session.scalars(
                select(Meeting)
                .where(Meeting.gremium_id == gremium_id)
                .order_by(Meeting.id)
                .with_for_update()
                .execution_options(populate_existing=True)
            )
        ).all()
        meeting_service = MeetingService(self.session)
        voting = VotingService(self.session)
        finalized = {
            meeting.id: await meeting_service.check_deletable(meeting, principal)
            for meeting in meetings
        }
        votes = await voting.lock_for_gremium_delete(gremium_id, list(finalized))
        for meeting in meetings:
            deleted = await voting.delete_locked_votes(
                [vote for vote in votes if vote.meeting_id == meeting.id],
                actor=principal.sub,
                reason="meeting_deleted",
            )
            await meeting_service.write_delete(
                meeting,
                principal,
                finalized=finalized[meeting.id],
                deleted_votes=deleted,
                reason="gremium_deleted",
            )

    async def _require_cd_variant(self, variant_id: UUID | None) -> None:
        """Check the CD variant server-side. The client id is untrusted.

        Raises:
            ValidationProblem: No CD variant has this id (422).
        """
        if variant_id is None:
            return
        if await self.session.get(CdVariant, variant_id) is None:
            raise ValidationProblem(
                "Unknown CD variant.",
                errors=[{"field": "cdVariantId", "msg": f"{variant_id} does not exist"}],
            )

    async def _require_own_role(self, gremium_id: UUID, role_id: UUID | None) -> None:
        """Check that the Vorsitz role is a role of this gremium (spec 003381).

        Raises:
            ValidationProblem: The role does not exist or is a role of a different
                gremium (422).
        """
        if role_id is None:
            return
        role = await self.session.get(TeamRole, role_id)
        if role is None or role.team_id != gremium_id:
            raise ValidationProblem(
                "The Vorsitz role is no role of this gremium.",
                errors=[{"field": "chairRoleId", "msg": "not_a_role_of_this_gremium"}],
            )

    async def _slug_taken(self, slug: str, own: UUID | None) -> bool:
        """Tell if another team has ``slug`` (spec 003531)."""
        taken = select(Team.id).where(Team.slug == slug, *((Team.id != own,) if own else ()))
        return (await self.session.scalars(taken.limit(1))).first() is not None

    async def get_gremium_mail_recipients(self, gremium_id: UUID) -> GremiumMailRecipients:
        """Return the extra protocol recipients (``gremium.protocol_recipients``)."""
        gremium = await self.session.get(TeamMeetingSettings, gremium_id)
        if gremium is None:
            raise NotFoundError(f"gremium {gremium_id} not found")
        return GremiumMailRecipients(
            recipients=list(dict.fromkeys(gremium.protocol_recipients or []))
        )

    async def set_gremium_mail_recipients(
        self, gremium_id: UUID, payload: GremiumMailRecipients, actor: str
    ) -> GremiumMailRecipients:
        """Replace the extra protocol recipients (idempotent PUT).

        The list replaces ``gremium.protocol_recipients``. An empty list means no
        extra recipients. The members still receive the protocol.
        """
        gremium = await self.session.get(TeamMeetingSettings, gremium_id)
        if gremium is None:
            raise NotFoundError(f"gremium {gremium_id} not found")
        gremium.protocol_recipients = list(payload.recipients)
        await self._audit(actor, AuditAction.CONFIG_CHANGE, "gremium", gremium_id)
        await self.session.commit()
        return GremiumMailRecipients(recipients=payload.recipients)
