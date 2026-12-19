"""Account merge: merge an old principal into a new one ("Konten zusammenführen").

The OIDC provider moved from Keycloak to authentik. Each principal from the Keycloak
time has an old ``sub``, so the history shows one person as two people. An admin with
``org.admin.user.merge`` merges the old principal (the source) into the new one (the
target):

- ``preview`` counts per area what the merge rewrites, combines and removes, and lists
  the real conflicts. It writes nothing.
- ``merge`` runs the same checks under row locks and applies the merge in ONE
  transaction. A real conflict refuses the whole merge with 409 ``merge_conflict``.

What the merge does with each reference:

- It rewrites every column that stores the ``sub`` or the id of the source to the target.
  That covers applications (creator, archiver, capturer), versions, the timeline,
  comments, ballots and the voted markers of secret votes, delegations, attendance,
  meetings (creator, minute-taker, keeper periods), protocols, budget bookings and
  invoices, config versions, the grantor of a membership, privacy requests, backups,
  the stored audit checks and to-dos (cards, comments with their mentions, events,
  links). The mentions of the application comments move too.
- It moves the personal to-do board of the source to the target. When the target has
  one already, the cards of the source board move into it (``todos/merge.py``).
- It combines harmless duplicates: a notification preference, a represented person, an
  equal attendance or a to-do assignment that the target already has. The row
  of the target wins, the row of the source goes.
- It moves the memberships of the source to the target. Two memberships of one role
  whose terms overlap or touch become one (spec 003511). A result over the holder limit
  of a role refuses the merge with 409 ``holder_limit_exceeded``. Then the OIDC sync of
  the target runs (spec 003556).
- It removes the sessions and the OAuth codes and tokens of the source, its push
  devices (a device subscribes again under the target at its next opt-in) and its feed
  token.
- It never touches the audit log (append-only and hash-chained) or the config
  revisions (append-only). Their displays resolve the old ``sub`` through
  ``principal.merged_into`` (``auth/identity.py``).
- It never reads ``secret_ballot``. A secret ballot has no identity, and the merge must
  not link one to a voter. Only the voted marker (the identity, no choice) moves.

Privileges: the merge moves ownership and memberships. It
therefore refuses with 409 ``merge_privileges`` when the source holds an effective
right (role of the root team, or team role per team) that the target does not hold, unless
the acting admin holds every such right. Without this rule a holder of
``org.admin.user.merge`` could merge the old account of an admin into their own account.
It also refuses an erased account (``principal_erased``) and a deactivated target
(``merge_target_inactive``).

The source stays as a locked reference: ``merged_into`` names the target, ``active`` is
false, and a login with its ``sub`` fails (``auth/service.upsert_principal``). Earlier
merges into the source move on to the target, so a chain never has more than one step.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from datetime import UTC, date, datetime
from typing import Any, cast
from uuid import UUID

from sqlalchemy import (
    ColumnElement,
    Select,
    and_,
    case,
    delete,
    exists,
    func,
    or_,
    select,
    update,
)
from sqlalchemy.engine import CursorResult, Result
from sqlalchemy.exc import DBAPIError, IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute, aliased

from app.db import Base
from app.modules.admin.schemas import (
    MergeArea,
    MergeAreaOut,
    MergeConflictKind,
    MergeConflictOut,
    MergePermissionOut,
    MergePreviewOut,
    MergePrincipalOut,
    MergeResultOut,
)
from app.modules.applications.models import (
    Application,
    ApplicationDecision,
    ApplicationObserver,
    ApplicationOrderEvent,
    Comment,
    GuestApplicationSettings,
    StatusEvent,
    SubmissionVersion,
)
from app.modules.audit.actions import AuditAction
from app.modules.audit.models import AuditEntry, AuditVerification
from app.modules.audit.service import AuditService
from app.modules.auth.membership_sync import sync_principal_memberships
from app.modules.auth.models import AuthSession, LoginSettings
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.oauth_models import OAuthAuthorizationCode, OAuthToken
from app.modules.auth.rbac import resolve_principal
from app.modules.backup.models import Backup
from app.modules.budget.tree_models import BudgetExpense, Invoice
from app.modules.calendar.models import Answer as CalendarAnswer
from app.modules.calendar.models import Appointment as CalendarAppointment
from app.modules.calendar.models import Invitation as CalendarInvitation
from app.modules.delegations.models import MeetingDelegation
from app.modules.document_store.models import Document, DocumentVersion
from app.modules.events.models import Event
from app.modules.forms.models import FormVersion
from app.modules.meetings.models import (
    Meeting,
    MeetingAttendance,
    MeetingGuest,
    MeetingSettings,
    ProtocolKeeperPeriod,
)
from app.modules.meetings.protocol_models import Protocol
from app.modules.nextcloud.models import NextcloudAccount
from app.modules.notifications.models import NotificationPreference
from app.modules.notifications.push_models import PushPreference, PushSubscription
from app.modules.orders.models import PurchaseOrder
from app.modules.paperless.models import PaperlessSettings
from app.modules.pretix.models import PretixEventLink
from app.modules.privacy.models import ErasureRequest
from app.modules.site_config.models import PdfAsset, SiteConfigVersion
from app.modules.staff.models import (
    StaffAbsence,
    StaffCorrection,
    StaffEmployment,
    StaffMonth,
)
from app.modules.teams.holders import ADMIN_ROLE_KEY, local_today, role_permissions
from app.modules.teams.models import Membership, MembershipRepresents, Role, Team, TeamInfo
from app.modules.teams.terms import join_terms, most_on_one_day
from app.modules.todos.merge import fold_personal_board, rewrite_mentions
from app.modules.todos.models import (
    Link,
    TodoAssignee,
    TodoBoard,
    TodoCard,
    TodoComment,
    TodoEvent,
    TodoEventSeries,
)
from app.modules.translations.models import UiLanguage, UiTranslation
from app.modules.voting.models import Vote, VotedMarker
from app.shared.errors import ConflictError, FieldError, NotFoundError, ValidationProblem
from app.shared.permissions import with_implied

#: The key of the admin role in an effective-rights set: it holds every right.
ALL_RIGHTS = "*"

#: SQLSTATE deadlock_detected and serialization_failure: a retry can succeed.
_RETRY_SQLSTATES = frozenset({"40P01", "40001"})

#: The display order of the areas. It matches the ``MergeArea`` literal.
AREAS: tuple[MergeArea, ...] = (
    "applications",
    "versions",
    "timeline",
    "comments",
    "votes",
    "delegations",
    "substitutes",
    "attendance",
    "meetings",
    "budget",
    "config",
    "notifications",
    "roles",
    "privacy",
    "backups",
    "sessions",
    "memberships",
    "calendar",
    "todos",
)

#: Every text column that stores the ``sub`` of a principal, by area. The merge
#: rewrites each one to the target ``sub``. ``VotedMarker.voter_sub`` covers the own and
#: the represented ballots, because a delegate votes under the ``sub`` of the delegator.
#: ``VotedMarker`` is the identity half of a vote; the merge never reads the choice
#: half. ``audit_entry.actor`` and ``config_revision.created_by`` are NOT here,
#: because a trigger keeps their table append-only. Their displays resolve the old
#: ``sub`` through ``principal.merged_into`` (``auth/identity.py``).
SUB_COLUMNS: tuple[tuple[MergeArea, InstrumentedAttribute[Any]], ...] = (
    ("applications", Application.created_by),
    ("applications", Application.captured_by),
    ("applications", ApplicationDecision.decided_by),
    ("applications", ApplicationObserver.added_by),
    ("versions", SubmissionVersion.changed_by),
    ("timeline", StatusEvent.actor),
    ("timeline", ApplicationOrderEvent.actor),
    ("comments", Comment.author),
    ("votes", VotedMarker.voter_sub),
    ("delegations", MeetingDelegation.created_by),
    ("meetings", Meeting.created_by),
    ("meetings", Protocol.author),
    ("meetings", Protocol.approved_by),
    ("budget", BudgetExpense.actor),
    ("budget", Invoice.actor),
    ("budget", PurchaseOrder.created_by),
    ("config", SiteConfigVersion.created_by),
    ("config", PdfAsset.created_by),
    ("config", GuestApplicationSettings.updated_by),
    ("config", MeetingSettings.updated_by),
    ("config", LoginSettings.updated_by),
    ("config", UiLanguage.updated_by),
    ("config", UiTranslation.updated_by),
    ("roles", Membership.granted_by),
    ("privacy", ErasureRequest.requested_by),
    ("privacy", ErasureRequest.handled_by),
    ("backups", Backup.created_by),
    ("backups", AuditVerification.triggered_by),
)

#: Every principal id column without a uniqueness rule, by area. The merge rewrites
#: each one to the target id. ``erasure_request.principal_id`` stays on the source,
#: because the request is the proof of what happened to that account.
ID_COLUMNS: tuple[tuple[MergeArea, InstrumentedAttribute[Any]], ...] = (
    ("delegations", MeetingDelegation.delegator_principal_id),
    ("delegations", MeetingDelegation.delegate_principal_id),
    ("meetings", Meeting.protokollant_id),
    ("meetings", ProtocolKeeperPeriod.principal_id),
    ("meetings", MeetingGuest.decided_by),
    ("config", FormVersion.created_by),
    ("config", TeamInfo.updated_by),
    ("config", PaperlessSettings.import_actor),
    ("todos", TodoCard.created_by),
    ("todos", TodoComment.author_id),
    ("todos", TodoEvent.actor_id),
    ("todos", Link.created_by),
    ("todos", TodoEventSeries.created_by),
    ("todos", Event.created_by),
    ("todos", PretixEventLink.created_by),
    ("calendar", CalendarAppointment.creator_id),
    ("budget", PurchaseOrder.buyer_id),
    ("applications", Document.created_by),
    ("applications", DocumentVersion.created_by),
    ("config", StaffEmployment.principal_id),
    ("config", StaffAbsence.requested_by),
    ("config", StaffAbsence.decided_by),
    ("config", StaffMonth.closed_by),
    ("config", StaffMonth.signed_by),
    ("config", StaffCorrection.created_by),
)

#: The rows of the source that the merge deletes, by area. A push device of the
#: source goes, so it never pushes the target without its own opt-in.
REMOVED_ROWS: tuple[tuple[MergeArea, InstrumentedAttribute[Any]], ...] = (
    ("sessions", AuthSession.principal_id),
    ("sessions", OAuthAuthorizationCode.principal_id),
    ("sessions", OAuthToken.principal_id),
    ("sessions", PushSubscription.principal_id),
)


#: The principal columns with a uniqueness rule. ``_combined_tables`` drops the
#: duplicates of the source and rewrites the rest.
COMBINED_COLUMNS: tuple[InstrumentedAttribute[Any], ...] = (
    NotificationPreference.principal_id,
    PushPreference.principal_id,
    MeetingAttendance.principal_id,
    TodoAssignee.principal_id,
    MembershipRepresents.principal_id,
    NextcloudAccount.principal_id,
    CalendarInvitation.principal_id,
    CalendarAnswer.principal_id,
)

#: The principal columns that the merge leaves alone, with the reason. A guard test
#: fails when a model gains a principal column that no list names.
EXCLUDED_COLUMNS: dict[str, str] = {
    "principal.merged_into": "the merge reference itself; `_source_row` re-points it",
    "audit_entry.actor": "append-only hash chain; the display follows merged_into",
    "config_revision.created_by": "append-only (trigger); the display follows merged_into",
    "erasure_request.principal_id": "the proof of the request; an open one blocks",
    "team_membership.principal_id": "`_memberships` moves and joins them (spec 003511)",
    "todo_board.owner_id": "one personal board per person; `_todos` moves or folds it",
    "activity_visit.principal_id": "a read mark of the activity page; the target keeps its own",
}


@dataclass(frozen=True)
class _Counts:
    """The counts of one area. No slots, because the audit data reads ``vars``."""

    rewritten: int = 0
    combined: int = 0
    removed: int = 0


@dataclass(frozen=True, slots=True)
class _Tally:
    """The counts per area that the steps of a preview or a merge add up.

    The steps share one tally and each one adds its counts. ``add`` swaps in a new
    ``_Counts`` for the area and never changes one in place.
    """

    by_area: dict[MergeArea, _Counts] = field(default_factory=lambda: {a: _Counts() for a in AREAS})

    def add(
        self, area: MergeArea, *, rewritten: int = 0, combined: int = 0, removed: int = 0
    ) -> None:
        """Add counts to one area."""
        c = self.by_area[area]
        self.by_area[area] = _Counts(
            rewritten=c.rewritten + rewritten,
            combined=c.combined + combined,
            removed=c.removed + removed,
        )

    def out(self) -> list[MergeAreaOut]:
        """Return the counts of every area in display order."""
        return [
            MergeAreaOut(area=a, rewritten=c.rewritten, combined=c.combined, removed=c.removed)
            for a, c in self.by_area.items()
        ]

    def data(self) -> dict[str, dict[str, int]]:
        """Return the non-zero counts for the audit entry (counts only, no PII)."""
        return {
            a: {k: v for k, v in vars(c).items() if v}
            for a, c in self.by_area.items()
            if c.rewritten or c.combined or c.removed
        }


def _permission_out(key: str, names: Mapping[UUID, str]) -> MergePermissionOut:
    """Turn one effective right (``key`` or ``key@<team id>``) into its preview entry."""
    match key.split("@", 1):
        case [perm, team_id]:
            return MergePermissionOut(key=perm, team=names.get(UUID(team_id)))
        case _:
            return MergePermissionOut(key="admin" if key == ALL_RIGHTS else key)


def _iso(value: datetime | None) -> str | None:
    return value.isoformat() if value is not None else None


def _principal_out(row: PrincipalRow) -> MergePrincipalOut:
    return MergePrincipalOut(
        id=row.id,
        display_name=row.display_name,
        email=row.email,
        last_login=_iso(row.last_login),
    )


def _table(column: InstrumentedAttribute[Any]) -> type[Base]:
    """Return the mapped class of a column, as a DML target."""
    return cast("type[Base]", column.class_)


def _rowcount(result: Result[Any]) -> int:
    return cast(CursorResult[Any], result).rowcount


def _keeper(items: list[Membership], new: UUID) -> Membership:
    """Return the membership of a joined group that stays: the one of the target first."""
    return next((m for m in items if m.principal_id == new), items[0])


def _write(row: object, **values: object) -> None:
    """Write the columns of a row that the session flushes."""
    for name, value in values.items():
        setattr(row, name, value)


class PrincipalMergeService:
    """Preview and run the merge of an old principal into a new one."""

    def __init__(self, session: AsyncSession) -> None:
        """Bind the service to a database session."""
        self.session = session

    async def _load(
        self, source_id: UUID, target_id: UUID, *, lock: bool
    ) -> tuple[PrincipalRow, PrincipalRow]:
        """Load both principals and check the preconditions.

        With ``lock`` the rows are locked ``FOR UPDATE`` in id order, so two merges
        that touch the same accounts cannot deadlock.

        Raises:
            ValidationProblem: The source and the target are the same (422).
            NotFoundError: One of the principals does not exist (404).
            ConflictError: The source is already merged (``principal_already_merged``)
                or the target is merged (``merge_target_merged``) (409).
        """
        if source_id == target_id:
            raise ValidationProblem(
                "An account cannot be merged into itself.",
                code="merge_same_principal",
                errors=[{"field": "targetId", "msg": "equals the source"}],
            )
        query = (
            select(PrincipalRow)
            .where(PrincipalRow.id.in_([source_id, target_id]))
            .order_by(PrincipalRow.id)
        )
        stmt = query.with_for_update() if lock else query
        rows = {r.id: r for r in (await self.session.scalars(stmt)).all()}
        source = rows.get(source_id)
        target = rows.get(target_id)
        if source is None:
            raise NotFoundError(f"principal {source_id} not found")
        if target is None:
            raise NotFoundError(f"principal {target_id} not found")
        if source.merged_into is not None:
            raise ConflictError("This account is already merged.", code="principal_already_merged")
        if target.merged_into is not None:
            raise ConflictError(
                "The target account is merged into another account.",
                code="merge_target_merged",
            )
        if target.active is False:
            raise ConflictError("The target account is deactivated.", code="merge_target_inactive")
        if await self._erased([source.id, target.id]):
            raise ConflictError("An erased account cannot be merged.", code="principal_erased")
        return source, target

    async def _erased(self, ids: list[UUID]) -> bool:
        """Tell whether one of the principals was erased (GDPR Art. 17).

        Two marks count: an executed erasure request for the principal, and the audit
        entry ``principal_erased`` that ``PrincipalService.erase`` writes (also for a
        direct erasure without a request).
        """
        requests = await self._count(
            select(func.count())
            .select_from(ErasureRequest)
            .where(
                ErasureRequest.status == "executed",
                ErasureRequest.subject_type == "principal",
                ErasureRequest.principal_id.in_(ids),
            )
        )
        if requests:
            return True
        entries = await self._count(
            select(func.count())
            .select_from(AuditEntry)
            .where(
                AuditEntry.action == AuditAction.PRINCIPAL_ERASED.value,
                AuditEntry.target_type == "principal",
                AuditEntry.target_id.in_([str(i) for i in ids]),
            )
        )
        return bool(entries)

    async def _effective(self, row: PrincipalRow | None, now: datetime) -> frozenset[str]:
        """Return the effective rights of a principal as the RBAC resolver sees them today.

        A global permission is its key. A team permission is ``key@<team id>``.
        The ``admin`` role holds every right and gives the single key ``*``.
        """
        if row is None:
            return frozenset()
        principal = await resolve_principal(self.session, row, now)
        if "admin" in principal.roles:
            return frozenset({ALL_RIGHTS})
        team_keys = frozenset(
            f"{p}@{team_id}" for team_id, perms in principal.team_permissions.items() for p in perms
        )
        return frozenset(principal.permissions) | team_keys

    async def _moved(self, source: PrincipalRow) -> frozenset[str]:
        """Return the rights of each membership of the source that the merge moves.

        The merge moves every membership row, so each row counts whose term has not
        ended: also the row of a source that is not active, and a row that starts
        later. The resolver of today leaves both out, and the guard would then let
        the old account of an admin pass. The keys have the form of ``_effective``.
        """
        today = local_today()
        rows = (
            await self.session.execute(
                select(Role.id, Role.key, Role.team_id, Team.is_root)
                .join(Membership, Membership.role_id == Role.id)
                .join(Team, Team.id == Role.team_id)
                .where(
                    Membership.principal_id == source.id,
                    or_(Membership.valid_until.is_(None), Membership.valid_until >= today),
                )
            )
        ).all()
        if any(is_root and key == ADMIN_ROLE_KEY for _, key, _, is_root in rows):
            return frozenset({ALL_RIGHTS})
        perms = await role_permissions(self.session, {role_id for role_id, *_ in rows})
        return frozenset(
            perm if is_root else f"{perm}@{team_id}"
            for role_id, _, team_id, is_root in rows
            for perm in with_implied(set(perms.get(role_id, frozenset())))
        )

    async def _privileges(
        self, source: PrincipalRow, target: PrincipalRow, actor: str
    ) -> tuple[list[MergePermissionOut], bool]:
        """Return the rights of the source that the target lacks, and whether the actor holds them.

        Returns:
            The extra rights (sorted, with the team name), and True when the acting
            admin holds every one of them (or there is none).
        """
        now = datetime.now(UTC)
        have_source = await self._effective(source, now) | await self._moved(source)
        have_target = await self._effective(target, now)
        if ALL_RIGHTS in have_target:
            return [], True
        extra = sorted(have_source - have_target)
        if not extra:
            return [], True
        actor_row = await self.session.scalar(select(PrincipalRow).where(PrincipalRow.sub == actor))
        have_actor = await self._effective(actor_row, now)
        covered = ALL_RIGHTS in have_actor or set(extra) <= have_actor
        team_ids = {UUID(k.split("@", 1)[1]) for k in extra if "@" in k}
        names = await self._team_names(team_ids)
        return [_permission_out(key, names) for key in extra], covered

    async def _team_names(self, team_ids: set[UUID]) -> dict[UUID, str]:
        """Return the name of each team. No id means no query."""
        if not team_ids:
            return {}
        rows = await self.session.execute(select(Team.id, Team.name).where(Team.id.in_(team_ids)))
        return {tid: name or "" for tid, name in rows.tuples()}

    async def _conflicts(
        self, source: PrincipalRow, target: PrincipalRow
    ) -> list[MergeConflictOut]:
        """Find every real conflict. Each one names the vote or the meeting.

        The conflicts are: two ballots in the same vote (a ``voted_marker`` of each
        account); both accounts delegated their seat, or
        both received a vote transfer, in the same meeting; one account is delegator
        and the other delegate in the same meeting, because after the merge one person
        would be both, which the no-chain rule forbids; a different attendance in the
        same meeting (an equal one is a harmless duplicate); an open erasure request,
        because its execution would erase the account that it names.
        """

        async def found(kind: MergeConflictKind, stmt: Select[Any]) -> list[MergeConflictOut]:
            rows = (await self.session.execute(stmt)).all()
            return [MergeConflictOut(kind=kind, label=label) for (label,) in rows]

        old_sub, new_sub = source.sub, target.sub
        old, new = source.id, target.id
        vote_label = func.coalesce(Vote.question, Meeting.title)

        a, b = aliased(VotedMarker), aliased(VotedMarker)
        ballots = await found(
            "ballot_same_vote",
            select(vote_label)
            .select_from(Vote)
            .outerjoin(Meeting, Meeting.id == Vote.meeting_id)
            .where(
                exists().where(a.vote_id == Vote.id, a.voter_sub == old_sub),
                exists().where(b.vote_id == Vote.id, b.voter_sub == new_sub),
            )
            .order_by(Vote.created_at),
        )

        def meeting_where(*conds: ColumnElement[bool]) -> Select[Any]:
            return select(Meeting.title).where(*conds).order_by(Meeting.date, Meeting.title)

        def deleg(**cols: object) -> ColumnElement[bool]:
            d = aliased(MeetingDelegation)
            return exists().where(
                d.meeting_id == Meeting.id,
                *(getattr(d, name) == value for name, value in cols.items()),
            )

        same_meeting = await found(
            "delegation_same_meeting",
            meeting_where(deleg(delegator_principal_id=old), deleg(delegator_principal_id=new)),
        )
        vote_twice = await found(
            "delegation_vote_twice",
            meeting_where(
                deleg(delegate_principal_id=old, delegate_voting=True),
                deleg(delegate_principal_id=new, delegate_voting=True),
            ),
        )
        chain = await found(
            "delegation_chain",
            meeting_where(
                or_(
                    and_(
                        deleg(delegator_principal_id=old),
                        deleg(delegate_principal_id=new),
                    ),
                    and_(
                        deleg(delegator_principal_id=new),
                        deleg(delegate_principal_id=old),
                    ),
                )
            ),
        )
        a_old, a_new = aliased(MeetingAttendance), aliased(MeetingAttendance)
        attendance = await found(
            "attendance_differs",
            select(Meeting.title)
            .join(a_old, and_(a_old.meeting_id == Meeting.id, a_old.principal_id == old))
            .join(a_new, and_(a_new.meeting_id == Meeting.id, a_new.principal_id == new))
            .where(a_old.status != a_new.status)
            .order_by(Meeting.date, Meeting.title),
        )
        open_erasures = await self._count(
            select(func.count())
            .select_from(ErasureRequest)
            .where(
                ErasureRequest.status == "open",
                ErasureRequest.principal_id.in_([old, new]),
            )
        )
        erasures = [MergeConflictOut(kind="erasure_open") for _ in range(open_erasures)]
        return [*ballots, *same_meeting, *vote_twice, *chain, *attendance, *erasures]

    async def _count(self, stmt: Select[Any]) -> int:
        return int(await self.session.scalar(stmt) or 0)

    async def _plain_columns(
        self, source: PrincipalRow, target: PrincipalRow, tally: _Tally, *, apply: bool
    ) -> None:
        """Delete the removed rows, then rewrite the plain columns.

        The delete runs first, so a removed row (an own role assignment) is never
        rewritten.
        """
        for area, column in REMOVED_ROWS:
            tally.add(area, removed=await self._remove(column, source.id, apply=apply))
        for area, column in SUB_COLUMNS:
            await self._rewrite(area, column, source.sub, target.sub, tally, apply=apply)
        for area, column in ID_COLUMNS:
            await self._rewrite(area, column, source.id, target.id, tally, apply=apply)

    async def _remove(self, column: InstrumentedAttribute[Any], old: UUID, *, apply: bool) -> int:
        """Delete the rows whose ``column`` is ``old``, or count them. Return the number."""
        table = _table(column)
        return (
            _rowcount(await self.session.execute(delete(table).where(column == old)))
            if apply
            else await self._count(select(func.count()).select_from(table).where(column == old))
        )

    async def _rewrite(
        self,
        area: MergeArea,
        column: InstrumentedAttribute[Any],
        old: object,
        new: object,
        tally: _Tally,
        *,
        apply: bool,
    ) -> None:
        table = _table(column)
        n = (
            _rowcount(
                await self.session.execute(
                    update(table)
                    .where(column == old)
                    .values({column.key: new})
                    .execution_options(synchronize_session=False)
                )
            )
            if apply
            else await self._count(select(func.count()).select_from(table).where(column == old))
        )
        tally.add(area, rewritten=n)

    async def _combine(
        self,
        area: MergeArea,
        column: InstrumentedAttribute[Any],
        old: UUID,
        new: UUID,
        duplicate: ColumnElement[bool],
        tally: _Tally,
        *,
        apply: bool,
        extra: dict[str, Any] | None = None,
    ) -> None:
        """Drop the source rows that ``duplicate`` marks, then rewrite the rest.

        ``duplicate`` is a condition on the source row (``column == old``): the target
        already has the same row. ``extra`` sets more columns on the rewritten rows.
        """
        dup = and_(column == old, duplicate)
        rewritten, combined = (
            await self._combine_apply(column, old, {column.key: new, **(extra or {})}, dup)
            if apply
            else await self._combine_count(column, old, dup)
        )
        tally.add(area, rewritten=rewritten, combined=combined)

    async def _combine_apply(
        self,
        column: InstrumentedAttribute[Any],
        old: UUID,
        values: dict[str, Any],
        dup: ColumnElement[bool],
    ) -> tuple[int, int]:
        """Delete the duplicate rows, then rewrite the rest with ``values``.

        Returns:
            The rewritten and the combined row counts.
        """
        table = _table(column)
        combined = _rowcount(
            await self.session.execute(
                delete(table).where(dup).execution_options(synchronize_session=False)
            )
        )
        rewritten = _rowcount(
            await self.session.execute(
                update(table)
                .where(column == old)
                .values(values)
                .execution_options(synchronize_session=False)
            )
        )
        return rewritten, combined

    async def _combine_count(
        self, column: InstrumentedAttribute[Any], old: UUID, dup: ColumnElement[bool]
    ) -> tuple[int, int]:
        """Count the duplicate rows and the rest, and write nothing.

        Returns:
            The rewritten and the combined row counts.
        """
        table = _table(column)
        combined = await self._count(select(func.count()).select_from(table).where(dup))
        total = await self._count(select(func.count()).select_from(table).where(column == old))
        return total - combined, combined

    async def _combined_tables(
        self, source: PrincipalRow, target: PrincipalRow, tally: _Tally, *, apply: bool
    ) -> None:
        """Combine the rows of the tables with a uniqueness rule.

        The row of the target wins for a notification kind, an attendance, a represented
        person, a to-do assignment, a board entry, a sender block, and an invitation and
        an answer of a Termin. A different attendance is a
        conflict and never reaches this step. A moved self report ``absent`` becomes a
        lead entry, because the NOT VALID check ``self_status`` refuses such a row on
        every change; the status stays, so it matches the protocol PDF.
        """
        old, new = source.id, target.id

        np = aliased(NotificationPreference)
        await self._combine(
            "notifications",
            NotificationPreference.principal_id,
            old,
            new,
            exists().where(np.principal_id == new, np.kind == NotificationPreference.kind),
            tally,
            apply=apply,
        )

        pp = aliased(PushPreference)
        await self._combine(
            "notifications",
            PushPreference.principal_id,
            old,
            new,
            exists().where(pp.principal_id == new, pp.kind == PushPreference.kind),
            tally,
            apply=apply,
        )

        att = aliased(MeetingAttendance)
        await self._combine(
            "attendance",
            MeetingAttendance.principal_id,
            old,
            new,
            exists().where(att.principal_id == new, att.meeting_id == MeetingAttendance.meeting_id),
            tally,
            apply=apply,
            extra={
                "source": case(
                    (
                        and_(
                            MeetingAttendance.source == "self",
                            MeetingAttendance.status == "absent",
                        ),
                        "lead",
                    ),
                    else_=MeetingAttendance.source,
                )
            },
        )

        ta = aliased(TodoAssignee)
        await self._combine(
            "todos",
            TodoAssignee.principal_id,
            old,
            new,
            exists().where(ta.principal_id == new, ta.card_id == TodoAssignee.card_id),
            tally,
            apply=apply,
        )
        mr = aliased(MembershipRepresents)
        await self._combine(
            "memberships",
            MembershipRepresents.principal_id,
            old,
            new,
            exists().where(
                mr.principal_id == new, mr.membership_id == MembershipRepresents.membership_id
            ),
            tally,
            apply=apply,
        )
        nca = aliased(NextcloudAccount)
        await self._combine(
            "sessions",
            NextcloudAccount.principal_id,
            old,
            new,
            exists().where(nca.principal_id == new, nca.cloud_key == NextcloudAccount.cloud_key),
            tally,
            apply=apply,
        )

        ci = aliased(CalendarInvitation)
        await self._combine(
            "calendar",
            CalendarInvitation.principal_id,
            old,
            new,
            exists().where(
                ci.principal_id == new, ci.appointment_id == CalendarInvitation.appointment_id
            ),
            tally,
            apply=apply,
        )
        ca = aliased(CalendarAnswer)
        await self._combine(
            "calendar",
            CalendarAnswer.principal_id,
            old,
            new,
            exists().where(
                ca.principal_id == new, ca.appointment_id == CalendarAnswer.appointment_id
            ),
            tally,
            apply=apply,
        )

    async def _memberships(
        self, source: PrincipalRow, target: PrincipalRow, tally: _Tally, *, apply: bool
    ) -> None:
        """Move the memberships of the source to the target and join the overlaps.

        Two memberships of one role whose terms overlap or touch become one, with the
        earliest start and the latest end; their lists of represented persons become
        one list (spec 003511). The row of the target wins. A represented person that
        is the target itself goes, because a person never represents themselves.

        Raises:
            ConflictError: The result breaks the holder limit of a role
                (``holder_limit_exceeded``) (409).
        """
        old, new = source.id, target.id
        rows = (
            await self.session.scalars(
                select(Membership).where(Membership.principal_id.in_([old, new]))
            )
        ).all()
        by_role = {
            role_id: [m for m in rows if m.role_id == role_id]
            for role_id in {m.role_id for m in rows if m.principal_id == old}
        }
        plan = [
            (role_id, _keeper(items, new), start, end, items)
            for role_id, members in by_role.items()
            for items, start, end in join_terms([(m, m.valid_from, m.valid_until) for m in members])
        ]
        tally.add(
            "memberships",
            rewritten=sum(1 for _, keep, _, _, _ in plan if keep.principal_id == old),
            combined=sum(len(items) - 1 for *_, items in plan),
        )
        if apply:
            for _, keep, start, end, items in plan:
                await self._join(keep, [m for m in items if m is not keep], new, start, end)
            for role_id in by_role:
                await self._check_limit(role_id)
        if apply:
            await self.session.execute(
                delete(MembershipRepresents)
                .where(
                    MembershipRepresents.principal_id == new,
                    MembershipRepresents.membership_id.in_(
                        select(Membership.id).where(Membership.principal_id == new)
                    ),
                )
                .execution_options(synchronize_session=False)
            )

    async def _join(
        self,
        keep: Membership,
        gone: list[Membership],
        new: UUID,
        start: date,
        end: date | None,
    ) -> None:
        """Make ``keep`` the joined membership of the target and delete ``gone``."""
        if gone:
            ids = [m.id for m in gone]
            represented = (
                await self.session.scalars(
                    select(MembershipRepresents.principal_id).where(
                        MembershipRepresents.membership_id.in_([keep.id, *ids])
                    )
                )
            ).all()
            await self.session.execute(
                delete(MembershipRepresents)
                .where(MembershipRepresents.membership_id.in_([keep.id, *ids]))
                .execution_options(synchronize_session=False)
            )
            for pid in sorted(set(represented), key=str):
                self.session.add(MembershipRepresents(membership_id=keep.id, principal_id=pid))
            await self.session.execute(
                delete(Membership)
                .where(Membership.id.in_(ids))
                .execution_options(synchronize_session=False)
            )
        _write(keep, principal_id=new, valid_from=start, valid_until=end)
        await self.session.flush()

    async def _check_limit(self, role_id: UUID) -> None:
        limit = await self.session.scalar(select(Role.holder_limit).where(Role.id == role_id))
        if limit is None:
            return
        terms = (
            (
                await self.session.execute(
                    select(Membership.valid_from, Membership.valid_until).where(
                        Membership.role_id == role_id
                    )
                )
            )
            .tuples()
            .all()
        )
        if most_on_one_day(list(terms), local_today()) > limit:
            raise ConflictError(
                "The merge gives the role more holders than its limit.",
                code="holder_limit_exceeded",
                errors=[FieldError(field="roleId", msg=str(role_id))],
            )

    async def _staff_employments(self, source: PrincipalRow, target: PrincipalRow) -> None:
        """Refuse the merge of two accounts that both have an employment (spec 003635).

        With one employment, ``ID_COLUMNS`` moves it to the account that stays.

        Raises:
            ConflictError: Both accounts have an employment (``staff_employment_conflict``).
        """
        found = await self._count(
            select(func.count())
            .select_from(StaffEmployment)
            .where(StaffEmployment.principal_id.in_([source.id, target.id]))
        )
        if found > 1:
            raise ConflictError(
                "Both accounts have an employment. End or delete one of them first.",
                code="staff_employment_conflict",
            )

    async def _chat_mentions(
        self, source: PrincipalRow, target: PrincipalRow, tally: _Tally, *, apply: bool
    ) -> None:
        """Replace the source by the target in the mentions of the application comments.

        The application comments count in the area ``comments``. The to-do comments are
        part of `_todos`.
        """
        comments = await rewrite_mentions(
            self.session, source.id, target.id, apply=apply, table="comment"
        )
        tally.add("comments", rewritten=comments)

    async def _todos(
        self, source: PrincipalRow, target: PrincipalRow, tally: _Tally, *, apply: bool
    ) -> None:
        """Move the personal board and the mentions of the source to the target.

        Without a personal board of the target the board of the source changes its
        owner. With one, ``fold_personal_board`` moves the cards of the source board
        into it and deletes the source board (one combined row).
        """
        mentions = await rewrite_mentions(self.session, source.id, target.id, apply=apply)
        tally.add("todos", rewritten=mentions)
        rows = (
            await self.session.execute(
                select(TodoBoard.id, TodoBoard.owner_id).where(
                    TodoBoard.kind == "personal",
                    TodoBoard.owner_id.in_([source.id, target.id]),
                )
            )
        ).all()
        boards = {owner: board_id for board_id, owner in rows}
        mine = boards.get(source.id)
        if mine is None:
            return
        theirs = boards.get(target.id)
        if theirs is None:
            tally.add("todos", rewritten=1)
            if apply:
                await self.session.execute(
                    update(TodoBoard)
                    .where(TodoBoard.id == mine)
                    .values(owner_id=target.id)
                    .execution_options(synchronize_session=False)
                )
            return
        moved = (
            await fold_personal_board(self.session, mine, theirs)
            if apply
            else await self._count(
                select(func.count()).select_from(TodoCard).where(TodoCard.board_id == mine)
            )
        )
        tally.add("todos", rewritten=moved, combined=1)

    async def _source_row(
        self, source: PrincipalRow, target: PrincipalRow, tally: _Tally, *, apply: bool
    ) -> datetime | None:
        """Lock the source as a reference to the target. Return the merge time.

        Earlier merges into the source move on to the target, so a chain is one step
        only. The OIDC sync of the target runs after the move of the memberships
        (spec 003556).
        """
        tally.add("calendar", removed=1 if source.calendar_token else 0)
        if not apply:
            return None
        now = datetime.now(UTC)
        await self.session.execute(
            update(PrincipalRow)
            .where(PrincipalRow.merged_into == source.id)
            .values(merged_into=target.id)
            .execution_options(synchronize_session=False)
        )
        _write(source, merged_into=target.id, merged_at=now, active=False, calendar_token=None)
        await self.session.flush()
        await sync_principal_memberships(self.session, target)
        return now

    async def preview(self, source_id: UUID, target_id: UUID, *, actor: str) -> MergePreviewOut:
        """Count what a merge would do and list the conflicts. Write nothing.

        ``actor`` is the ``sub`` of the admin. The extra rights of the source block the
        merge (``canMerge`` false) unless the admin holds them all.
        """
        source, target = await self._load(source_id, target_id, lock=False)
        conflicts = await self._conflicts(source, target)
        extra, covered = await self._privileges(source, target, actor)
        tally = _Tally()
        await self._plain_columns(source, target, tally, apply=False)
        await self._combined_tables(source, target, tally, apply=False)
        await self._memberships(source, target, tally, apply=False)
        await self._todos(source, target, tally, apply=False)
        await self._chat_mentions(source, target, tally, apply=False)
        await self._source_row(source, target, tally, apply=False)
        return MergePreviewOut(
            source=_principal_out(source),
            target=_principal_out(target),
            areas=tally.out(),
            conflicts=conflicts,
            extra_permissions=extra,
            actor_holds_extra=covered,
            can_merge=not conflicts and covered,
        )

    async def merge(self, source_id: UUID, target_id: UUID, *, actor: str) -> MergeResultOut:
        """Merge the source into the target in one transaction and commit.

        ``actor`` is the ``sub`` of the admin.

        Raises:
            ValidationProblem: The source and the target are the same (422).
            NotFoundError: One of the principals does not exist (404).
            ConflictError: A precondition fails, the admin merges their own account
                away (``merge_own_account``), or a real conflict exists
                (``merge_conflict``, the ``errors`` list each one as
                ``{field: kind, msg: label}``) (409). A row that a parallel request
                wrote after the conflict check also gives ``merge_conflict``, and a
                deadlock or serialization failure gives ``merge_retry``, because the
                same merge can run again. Nothing is written then.
        """
        try:
            source, target = await self._load(source_id, target_id, lock=True)
            if source.sub == actor:
                raise ConflictError(
                    "You cannot merge your own account into another one.",
                    code="merge_own_account",
                )
            conflicts = await self._conflicts(source, target)
            if conflicts:
                raise _conflict_error(conflicts)
            await self._staff_employments(source, target)
            extra, covered = await self._privileges(source, target, actor)
            if not covered:
                raise ConflictError(
                    "The old account holds rights that the target and you lack.",
                    code="merge_privileges",
                    errors=[
                        FieldError(field="permission", msg=_permission_label(p)) for p in extra
                    ],
                )
            tally = _Tally()
            await self._combined_tables(source, target, tally, apply=True)
            await self._memberships(source, target, tally, apply=True)
            await self._plain_columns(source, target, tally, apply=True)
            await self._todos(source, target, tally, apply=True)
            await self._chat_mentions(source, target, tally, apply=True)
            merged_at = await self._source_row(source, target, tally, apply=True)
            assert merged_at is not None
            await AuditService(self.session).record(
                actor=actor,
                action=AuditAction.PRINCIPAL_MERGE,
                target_type="principal",
                target_id=str(source.id),
                data={
                    "sourceId": str(source.id),
                    "targetId": str(target.id),
                    "counts": tally.data(),
                    "extraPermissions": [_permission_label(p) for p in extra],
                },
            )
            await self.session.commit()
        except IntegrityError as exc:
            await self.session.rollback()
            raise ConflictError(
                "The data changed during the merge. Check the preview again.",
                code="merge_conflict",
            ) from exc
        except DBAPIError as exc:
            await self.session.rollback()
            if _sqlstate(exc) in _RETRY_SQLSTATES:
                raise ConflictError(
                    "The merge met a parallel change. Try again.", code="merge_retry"
                ) from exc
            raise
        except BaseException:
            await self.session.rollback()
            raise
        return MergeResultOut(
            source=_principal_out(source),
            target=_principal_out(target),
            areas=tally.out(),
            merged_at=merged_at.isoformat(),
        )


def _sqlstate(exc: DBAPIError) -> str | None:
    """Return the SQLSTATE of a driver error (psycopg ``pgcode``, asyncpg ``sqlstate``)."""
    for err in (exc.orig, getattr(exc.orig, "__cause__", None)):
        code = getattr(err, "pgcode", None) or getattr(err, "sqlstate", None)
        if isinstance(code, str):
            return code
    return None


def _permission_label(p: MergePermissionOut) -> str:
    return f"{p.key} ({p.team})" if p.team else p.key


def _conflict_error(conflicts: Sequence[MergeConflictOut]) -> ConflictError:
    return ConflictError(
        "The accounts have conflicting data. Resolve the conflicts first.",
        code="merge_conflict",
        errors=[FieldError(field=c.kind, msg=c.label or "") for c in conflicts],
    )
