"""Account merge ("Konten zusammenführen") against a real Postgres.

The tests seed one old principal (a Keycloak-era `sub`) with a row in every area
that references a principal, and one new principal. They prove:

* the preview counts what the merge then does, and writes nothing,
* the merge rewrites every reference, combines harmless duplicates and removes the
  sessions, tokens, memberships and the feed token of the old principal,
* each real conflict blocks the preview and the merge, and the merge then writes
  nothing,
* a secret ballot stays anonymous: only the voted marker moves,
* the old principal is locked: no login, no reactivation, no second merge,
* the displays (timeline, versions, comments, audit list, budget) follow the merge,
* the audit log keeps its rows and gets one `principal_merge` entry,
* a failure inside the merge rolls back everything,
* the routes need `org.admin.user.merge`.
"""

from __future__ import annotations

import secrets
import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.admin import principal_merge as merge_mod
from app.modules.admin.principal_merge import PrincipalMergeService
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
from app.modules.applications.service import ApplicationsService
from app.modules.audit.models import AuditEntry, AuditVerification
from app.modules.audit.service import AuditService
from app.modules.auth import oidc
from app.modules.auth.models import AuthSession, LoginSettings
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.oauth_models import OAuthAuthorizationCode, OAuthToken
from app.modules.auth.principal import Principal
from app.modules.auth.service import upsert_principal
from app.modules.backup.models import Backup
from app.modules.budget.tree_models import Budget, BudgetExpense, FiscalYear, Invoice
from app.modules.calendar.models import Appointment as CalendarAppointment
from app.modules.config_revision.models import ConfigRevision
from app.modules.delegations.models import MeetingDelegation
from app.modules.document_store.models import Document, DocumentVersion
from app.modules.events.models import Event
from app.modules.forms.models import FormVersion
from app.modules.meetings.models import (
    Meeting,
    MeetingAgendaItem,
    MeetingAttendance,
    MeetingGuest,
    MeetingSettings,
    ProtocolKeeperPeriod,
)
from app.modules.meetings.protocol_models import Protocol
from app.modules.notifications.models import NotificationPreference
from app.modules.orders.models import PurchaseOrder
from app.modules.paperless.models import PaperlessSettings
from app.modules.pretix.models import PretixEventLink
from app.modules.privacy.models import ErasureRequest
from app.modules.site_config.models import PdfAsset, SiteConfigVersion
from app.modules.staff.models import (
    StaffAbsence,
    StaffAbsenceKind,
    StaffCorrection,
    StaffEmployment,
    StaffMonth,
)
from app.modules.teams.erase import end_memberships_of
from app.modules.teams.holders import local_today, root_team_id
from app.modules.teams.models import Membership, MembershipRepresents, OidcMapping, Team, TeamInfo
from app.modules.todos.models import (
    Link,
    TodoAssignee,
    TodoBoard,
    TodoCard,
    TodoColumn,
    TodoComment,
    TodoEvent,
    TodoEventSeries,
)
from app.modules.translations.models import UiLanguage, UiTranslation
from app.modules.voting.models import SecretBallot, Vote, VotedMarker
from app.shared.errors import ConflictError, ForbiddenError, NotFoundError, ValidationProblem
from tests._support.guest_apps import build_api, guest_settings
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.read_models import (
    ReadSeed,
    create_app,
    fire,
    patch,
    seed_read_world,
)
from tests._support.teams_db import (
    SINCE,
    add_member,
    add_membership,
    add_substitute,
    drop_memberships,
    give_root_role,
    meeting_team_role,
    team_role,
)

pytestmark = pytest.mark.integration

OLD_NAME = "Erika Alt"
NEW_NAME = "Erika Neu"
ADMIN_SUB = "merge-admin"
_VOTE_CONFIG: dict[str, Any] = {"options": ["yes", "no", "abstain"]}


@pytest.fixture
async def maker(
    migrated: tuple[str, str], engine: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


#: The rows of a test that the `engine` fixture does not clear: the principals with their
#: tokens, preferences and roles, the budget, the bookings, the backups and the site config
#: versions. Without the cleanup they leak into the later tests of the session (a list of
#: all invoices or of all OAuth grants then counts them).
_CREATED: list[tuple[list[uuid.UUID], list[str], uuid.UUID | None]] = []


@pytest.fixture(autouse=True)
def _cleanup(engine: Engine) -> Iterator[None]:
    """Delete the rows in ``_CREATED`` and the roles of ``_plain_actor``.

    The permissions of those roles go by CASCADE.
    """
    yield
    with engine.begin() as conn:
        for ids, subs, budget_id in _CREATED:
            p = {"ids": ids, "subs": subs}
            for table, column in (
                ("oauth_token", "principal_id"),
                ("oauth_authorization_code", "principal_id"),
                ("auth_session", "principal_id"),
                ("notification_preference", "principal_id"),
                ("team_membership", "principal_id"),
                ("erasure_request", "principal_id"),
            ):
                conn.execute(text(f"DELETE FROM {table} WHERE {column} = ANY(:ids)"), p)
            for table, column in (
                ("erasure_request", "requested_by"),
                ("backup", "created_by"),
                ("site_config_version", "created_by"),
                ("invoice", "actor"),
                ("budget_expense", "actor"),
            ):
                conn.execute(text(f"DELETE FROM {table} WHERE {column} = ANY(:subs)"), p)
            if budget_id is not None:
                for stmt in (
                    "DELETE FROM budget_expense WHERE budget_id = :b",
                    "DELETE FROM fiscal_year WHERE budget_id = :b",
                    "DELETE FROM budget WHERE id = :b",
                ):
                    conn.execute(text(stmt), {"b": budget_id})
        conn.execute(text("DELETE FROM team_role WHERE key LIKE 'merger\\_%'"))
    _CREATED.clear()


@dataclass
class World:
    seed: ReadSeed
    old_id: uuid.UUID
    old_sub: str
    new_id: uuid.UUID
    new_sub: str
    other_id: uuid.UUID
    team_id: uuid.UUID
    app_id: uuid.UUID
    meeting_id: uuid.UUID
    second_meeting_id: uuid.UUID
    first_vote_id: uuid.UUID
    secret_vote_id: uuid.UUID


def _tag() -> str:
    return uuid.uuid4().hex[:8]


async def _people(
    maker: async_sessionmaker[AsyncSession], seed: ReadSeed
) -> tuple[PrincipalRow, PrincipalRow, PrincipalRow]:
    """The old (Keycloak-era) principal, the new one and a third person."""
    tag = _tag()
    async with maker() as session:
        old = PrincipalRow(
            sub=f"e03ad7d7-{tag}",
            display_name=OLD_NAME,
            email=f"alt-{tag}@example.org",
            calendar_token=f"cal-{tag}",
            oidc_groups=[],
        )
        new = PrincipalRow(
            sub=f"authentik-{tag}", display_name=NEW_NAME, email=f"neu-{tag}@example.org"
        )
        other = PrincipalRow(sub=f"other-{tag}", display_name="Otto Andere")
        session.add_all([old, new, other])
        await session.commit()
        return old, new, other


async def _role(session: AsyncSession, key: str) -> uuid.UUID:
    """The role ``key`` of the root team, made when missing."""
    root = await root_team_id(session)
    assert root is not None
    return await team_role(session, root, key)


async def _admin_actor(session: AsyncSession) -> uuid.UUID:
    """The acting admin: a principal row with the global role ``admin``.

    The privilege rule compares the rights of the source with the rights of the actor,
    so the actor needs a real row.
    """
    actor = await session.scalar(select(PrincipalRow).where(PrincipalRow.sub == ADMIN_SUB))
    if actor is None:
        actor = PrincipalRow(sub=ADMIN_SUB, display_name="Admin")
        session.add(actor)
        await session.flush()
    if not await session.scalar(
        select(func.count()).select_from(Membership).where(Membership.principal_id == actor.id)
    ):
        await add_membership(
            session,
            actor.id,
            await _role(session, "admin"),
            source="bootstrap",
            granted_by="system",
        )
    return actor.id


async def _meeting(session: AsyncSession, team_id: uuid.UUID, title: str) -> Meeting:
    meeting = Meeting(team_id=team_id, title=title, date=date(2025, 3, 1))
    session.add(meeting)
    await session.flush()
    return meeting


async def _vote(
    session: AsyncSession,
    team_id: uuid.UUID,
    question: str,
    *,
    meeting_id: uuid.UUID | None = None,
) -> Vote:
    vote = Vote(
        eligible_group=str(team_id),
        question=question,
        config={**_VOTE_CONFIG, "secret": True},
        status="closed",
        meeting_id=meeting_id,
    )
    session.add(vote)
    await session.flush()
    return vote


async def _seed(maker: async_sessionmaker[AsyncSession]) -> World:
    """Give the old principal one row in every area that references a principal.

    The old account is the creator of an application, fires a transition, writes a
    version and a comment, and decides by a manual transition. In meetings it is the
    minute-taker with a keeper period, writes the protocol, attends, ticks an agenda item
    and decides on a guest. A third person delegates to it in meeting A, and it delegates
    its seat in meeting B. It casts two ballots (each a marker and an anonymous
    choice), sits in the substitute pool, books, invoices and closes a fiscal
    year. Its personal to-do board holds a card that it created, holds, comments on (with
    a mention of itself), changes and links to the application. It also has config, roles, privacy
    requests, backups and stored audit checks. Its own assignment goes; the one it
    granted to a third person is rewritten to the new account. Its one audit entry must
    stay as it is.
    """
    seed = await seed_read_world(maker)
    old, new, other = await _people(maker, seed)
    tag = _tag()

    app_id = await create_app(maker, seed, actor=old.sub, title="Antrag Alt")
    await fire(
        maker,
        app_id,
        seed.to_review_id,
        Principal(sub=old.sub, roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS)),
    )
    await patch(maker, app_id, {"title": "Antrag Alt 2"}, changed_by=old.sub)
    async with maker() as session:
        await ApplicationsService(session).add_comment(
            app_id, author=old.sub, author_kind="principal", body="Hallo", visibility="internal"
        )

    async with maker() as session:
        app = await session.get(Application, app_id)
        assert app is not None
        app.captured_by = old.sub
        session.add(GuestApplicationSettings(id=1, updated_by=old.sub))
        session.add(MeetingSettings(id=1, updated_by=old.sub))
        await session.merge(
            LoginSettings(id=1, web_session_days=90, pwa_session_days=180, updated_by=old.sub)
        )
        session.add(ApplicationDecision(application_id=app_id, decided_by=old.sub))
        session.add(
            ApplicationObserver(
                application_id=app_id, email="observer@example.org", added_by=old.sub
            )
        )
        now = datetime.now(UTC)
        session.add(
            UiLanguage(
                code="fr",
                name="Français",
                active=False,
                created_at=now,
                updated_at=now,
                updated_by=old.sub,
            )
        )
        session.add(
            UiTranslation(
                locale="de",
                key="meetings.overview.open",
                value="Öffnen",
                updated_at=now,
                updated_by=old.sub,
            )
        )

        meeting = await _meeting(session, seed.team_id, f"Sitzung A {tag}")
        meeting.created_by = old.sub
        meeting.protokollant_id = old.id
        second = await _meeting(session, seed.team_id, f"Sitzung B {tag}")
        session.add_all(
            [
                ProtocolKeeperPeriod(meeting_id=meeting.id, principal_id=old.id),
                MeetingAgendaItem(
                    meeting_id=meeting.id,
                    title="TOP 1",
                    position=0,
                    done_at=datetime.now(UTC),
                ),
                MeetingGuest(
                    meeting_id=meeting.id,
                    seq=1,
                    display_name="Gast",
                    status="admitted",
                    requested_at=datetime.now(UTC),
                    decided_by=old.id,
                ),
                Protocol(
                    meeting_id=meeting.id,
                    team_id=seed.team_id,
                    author=old.sub,
                    approved_by=old.sub,
                    approved_at=datetime.now(UTC),
                ),
                MeetingAttendance(
                    meeting_id=meeting.id, principal_id=old.id, status="present", source="self"
                ),
                MeetingDelegation(
                    meeting_id=meeting.id,
                    team_id=seed.team_id,
                    delegator_principal_id=other.id,
                    delegate_principal_id=old.id,
                    created_by=other.sub,
                ),
                MeetingDelegation(
                    meeting_id=second.id,
                    team_id=seed.team_id,
                    delegator_principal_id=old.id,
                    delegate_principal_id=other.id,
                    delegate_voting=True,
                    created_by=old.sub,
                ),
            ]
        )

        first_vote = await _vote(session, seed.team_id, "Erste Frage")
        secret_vote = await _vote(session, seed.team_id, "Geheime Frage")
        session.add_all(
            [
                VotedMarker(vote_id=first_vote.id, voter_sub=old.sub),
                SecretBallot(vote_id=first_vote.id, choice="yes"),
                VotedMarker(vote_id=secret_vote.id, voter_sub=old.sub),
                SecretBallot(vote_id=secret_vote.id, choice="no"),
                VotedMarker(vote_id=first_vote.id, voter_sub=other.sub),
                SecretBallot(vote_id=first_vote.id, choice="no"),
            ]
        )

        await add_substitute(session, seed.team_id, old.id, (other.id,), granted_by=old.sub)

        budget = Budget(parent_id=None, key=f"M{tag}", path_key=f"M{tag}", name="Merge")
        session.add(budget)
        await session.flush()
        year = FiscalYear(
            budget_id=budget.id,
            year=2025,
            start_date=date(2025, 1, 1),
            end_date=date(2025, 12, 31),
            closed_at=datetime.now(UTC),
        )
        session.add(year)
        await session.flush()
        session.add_all(
            [
                BudgetExpense(
                    budget_id=budget.id,
                    fiscal_year_id=year.id,
                    amount=Decimal("10.00"),
                    description="Kaffee",
                    actor=old.sub,
                ),
                Invoice(gross_amount=Decimal("10.00"), actor=old.sub),
            ]
        )

        board = TodoBoard(name="Meine To-Dos", kind="personal", owner_id=old.id)
        session.add(board)
        await session.flush()
        column = TodoColumn(board_id=board.id, name="Offen", position=0)
        session.add_all(
            [column, TodoColumn(board_id=board.id, name="Erledigt", position=1, is_done=True)]
        )
        await session.flush()
        card = TodoCard(
            board_id=board.id, column_id=column.id, rank="m", title="Aufgabe", created_by=old.id
        )
        session.add(card)
        await session.flush()
        order_id = uuid.uuid4()
        document_id = uuid.uuid4()
        team = Team(name=f"Team {tag}")
        session.add(team)
        await session.flush()
        event_id = uuid.uuid4()
        session.add(
            Event(
                id=event_id,
                team_id=team.id,
                status="planned",
                title=f"Fest {tag}",
                created_by=old.id,
            )
        )
        await session.flush()
        session.add_all(
            [
                PretixEventLink(
                    event_id=event_id, organizer="stupa", slug=f"fest-{tag}", created_by=old.id
                ),
                TodoAssignee(card_id=card.id, principal_id=old.id),
                TodoComment(
                    card_id=card.id, author_id=old.id, body="Merken", mentions=[str(old.id)]
                ),
                TodoEvent(card_id=card.id, actor_id=old.id, kind="created"),
                Link.between(("todo", card.id), ("application", app_id), old.id),
                TodoEventSeries(name=f"Reihe {tag}", created_by=old.id),
                PurchaseOrder(
                    id=order_id,
                    application_id=app_id,
                    title=f"Bestellung {tag}",
                    status="planned",
                    created_by=old.sub,
                    buyer_id=old.id,
                ),
                ApplicationOrderEvent(
                    application_id=app_id, order_id=order_id, actor=old.sub, kind="created"
                ),
                Document(id=document_id, title=f"Dokument {tag}", created_by=old.id),
                CalendarAppointment(
                    title=f"Termin {tag}",
                    starts_on=date(2031, 5, 5),
                    ends_on=date(2031, 5, 5),
                    creator_id=old.id,
                ),
            ]
        )

        role = await _role(session, "member")
        admin_id = await _admin_actor(session)
        await session.execute(delete(PdfAsset).where(PdfAsset.slot == "footer"))
        info_team = Team(name=f"merge-{tag}")
        session.add(info_team)
        await session.flush()
        session.add_all(
            [
                DocumentVersion(
                    document_id=document_id,
                    number=1,
                    origin="uploaded",
                    storage_key=f"documents/{document_id}/1.pdf",
                    size=1,
                    signature="absent",
                    created_by=old.id,
                ),
                SiteConfigVersion(version=secrets.randbelow(10**8) + 10**6, created_by=old.sub),
                PdfAsset(slot="footer", builtin="Skyline", created_by=old.sub),
                ConfigRevision(
                    entity_type="flow", entity_id=f"merge-{tag}", version=1, created_by=old.sub
                ),
                FormVersion(application_type_id=seed.type_id, version=99, created_by=old.id),
                TeamInfo(team_id=info_team.id, updated_by=old.id),
                PaperlessSettings(id=1, import_actor=old.id),
                Membership(
                    principal_id=old.id,
                    role_id=role,
                    valid_from=SINCE,
                    source="bootstrap",
                    granted_by="system",
                ),
                Membership(
                    principal_id=other.id,
                    role_id=role,
                    valid_from=SINCE,
                    source="manual",
                    granted_by=old.sub,
                ),
                ErasureRequest(
                    subject_type="applicant",
                    application_id=app_id,
                    status="executed",
                    requested_by=old.sub,
                    handled_by=old.sub,
                ),
                Backup(created_by=old.sub),
                AuditVerification(
                    started_at=datetime.now(UTC),
                    valid=True,
                    checked=0,
                    trigger="manual",
                    triggered_by=old.sub,
                ),
                NotificationPreference(principal_id=old.id, kind="comment", enabled=False),
                AuthSession(
                    sid=f"sid-{tag}",
                    principal_id=old.id,
                    expires_at=datetime.now(UTC) + timedelta(hours=1),
                ),
                OAuthAuthorizationCode(
                    code_hash=uuid.uuid4().bytes,
                    principal_id=old.id,
                    client_id="mcp",
                    redirect_uri="http://127.0.0.1/cb",
                    code_challenge="x",
                    scope="read",
                    expires_at=datetime.now(UTC) + timedelta(minutes=1),
                ),
                OAuthToken(
                    principal_id=old.id,
                    client_id="mcp",
                    access_token_hash=uuid.uuid4().bytes,
                    scope="read",
                ),
            ]
        )
        employment = StaffEmployment(principal_id=old.id, starts_on=date(2026, 1, 1))
        kind = StaffAbsenceKind(name="Urlaub", effect="vacation", needs_decision=True)
        session.add_all([employment, kind])
        await session.flush()
        session.add_all(
            [
                StaffAbsence(
                    employment_id=employment.id,
                    kind_id=kind.id,
                    first_day=date(2026, 3, 2),
                    last_day=date(2026, 3, 3),
                    state="approved",
                    requested_by=old.id,
                    decided_by=old.id,
                ),
                StaffMonth(
                    employment_id=employment.id,
                    year=2026,
                    month=1,
                    state="signed_off",
                    closed_by=old.id,
                    signed_by=old.id,
                ),
                StaffCorrection(
                    employment_id=employment.id,
                    on_date=date(2026, 2, 1),
                    reason="Korrektur",
                    created_by=old.id,
                ),
            ]
        )
        await add_member(session, seed.team_id, old.id)
        await AuditService(session).record(
            actor=old.sub, action="login", target_type="principal", target_id=str(old.id)
        )
        await session.commit()
        _CREATED.append(
            ([old.id, new.id, other.id, admin_id], [old.sub, new.sub, other.sub], budget.id)
        )
        return World(
            seed=seed,
            old_id=old.id,
            old_sub=old.sub,
            new_id=new.id,
            new_sub=new.sub,
            other_id=other.id,
            team_id=seed.team_id,
            app_id=app_id,
            meeting_id=meeting.id,
            second_meeting_id=second.id,
            first_vote_id=first_vote.id,
            secret_vote_id=secret_vote.id,
        )


async def _count(session: AsyncSession, column: Any, value: object) -> int:
    return int(
        await session.scalar(select(func.count()).select_from(column.class_).where(column == value))
        or 0
    )


def _areas(body: Any) -> dict[str, dict[str, int]]:
    areas = body["areas"] if isinstance(body, dict) else [a.model_dump() for a in body.areas]
    return {a["area"]: {k: a[k] for k in ("rewritten", "combined", "removed")} for a in areas}


SUB_REFS = [c for _, c in merge_mod.SUB_COLUMNS]
ID_REFS = [c for _, c in merge_mod.ID_COLUMNS]


async def test_merge_rewrites_every_area(maker: async_sessionmaker[AsyncSession]) -> None:
    """Rewrite every sub and id column of the old account to the new one.

    Before the merge every column has a row of the old account, and the preview writes
    nothing. The to-dos count card, comment, event, link, assignee, mention
    and personal board. The memberships of the old account move (spec 003511). The
    erasure request stays on the old account, because it is the proof. The old
    row keeps its name for the admin list. The audit log keeps the old rows and gets one
    merge entry. The config revisions are append-only too: they keep the old sub, and the
    version sidebar resolves it to the new name.
    """
    w = await _seed(maker)

    async with maker() as session:
        preview = await PrincipalMergeService(session).preview(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert preview.can_merge is True
    assert preview.conflicts == []
    assert preview.source.display_name == OLD_NAME
    assert preview.target.display_name == NEW_NAME
    before = _areas(preview)
    async with maker() as session:
        for column in SUB_REFS:
            assert await _count(session, column, w.old_sub) >= 1, str(column)
        for column in ID_REFS:
            assert await _count(session, column, w.old_id) >= 1, str(column)
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None

    async with maker() as session:
        result = await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    after = _areas(result)
    assert after == before
    assert after["timeline"]["rewritten"] >= 2
    assert after["votes"] == {"rewritten": 2, "combined": 0, "removed": 0}
    assert after["sessions"] == {"rewritten": 0, "combined": 0, "removed": 3}
    assert after["memberships"]["rewritten"] == 3
    assert after["calendar"]["removed"] == 1
    assert after["todos"] == {"rewritten": 10, "combined": 0, "removed": 0}

    async with maker() as session:
        for column in SUB_REFS:
            assert await _count(session, column, w.old_sub) == 0, str(column)
            assert await _count(session, column, w.new_sub) >= 1, str(column)
        for column in ID_REFS:
            assert await _count(session, column, w.old_id) == 0, str(column)
            assert await _count(session, column, w.new_id) >= 1, str(column)
        for column in (
            AuthSession.principal_id,
            OAuthToken.principal_id,
            OAuthAuthorizationCode.principal_id,
            Membership.principal_id,
        ):
            assert await _count(session, column, w.old_id) == 0, str(column)
        assert await _count(session, NotificationPreference.principal_id, w.new_id) == 1
        assert await _count(session, Membership.principal_id, w.new_id) == 3
        assert await _count(session, MeetingAttendance.principal_id, w.new_id) == 1
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None
        assert old.merged_into == w.new_id
        assert old.merged_at is not None
        assert old.active is False
        assert old.calendar_token is None
        assert old.display_name == OLD_NAME

        entries = (await session.scalars(select(AuditEntry).order_by(AuditEntry.id))).all()
        assert any(e.actor == w.old_sub and e.action == "login" for e in entries)
        merge_entry = [e for e in entries if e.action == "principal_merge"]
        assert len(merge_entry) == 1
        assert merge_entry[0].actor == ADMIN_SUB
        assert merge_entry[0].target_id == str(w.old_id)
        assert merge_entry[0].data["sourceId"] == str(w.old_id)
        assert merge_entry[0].data["targetId"] == str(w.new_id)
        assert merge_entry[0].data["counts"]["votes"] == {"rewritten": 2}
        verification = await AuditService(session).verify_chain()
        assert verification.valid is True
        assert await _count(session, ConfigRevision.created_by, w.old_sub) == 1
        names = await AuditService(session).resolve_actor_names([w.old_sub])
        assert names == {w.old_sub: NEW_NAME}


async def test_secret_ballot_stays_anonymous(maker: async_sessionmaker[AsyncSession]) -> None:
    """Move only the identity half of a secret vote (who voted).

    The choice half has no identity and does not change at all.
    """
    w = await _seed(maker)
    async with maker() as session:
        before = (
            (
                await session.execute(
                    text("SELECT * FROM secret_ballot WHERE vote_id = :v"), {"v": w.secret_vote_id}
                )
            )
            .mappings()
            .all()
        )
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    async with maker() as session:
        after = (
            (
                await session.execute(
                    text("SELECT * FROM secret_ballot WHERE vote_id = :v"), {"v": w.secret_vote_id}
                )
            )
            .mappings()
            .all()
        )
        marker = (
            await session.scalars(
                select(VotedMarker.voter_sub).where(VotedMarker.vote_id == w.secret_vote_id)
            )
        ).all()
    assert [dict(r) for r in after] == [dict(r) for r in before]
    assert all("sub" not in k and "principal" not in k for k in after[0])
    assert marker == [w.new_sub]


async def test_duplicates_are_combined(maker: async_sessionmaker[AsyncSession]) -> None:
    """Combine a duplicate preference, attendance and the overlapping memberships.

    The new account holds the root role ``member`` and is a substitute for itself in the
    Team; the old account holds the same roles. Each pair of memberships of one role
    becomes one (spec 003511). The represented list joins and loses the target itself,
    because a person never represents themselves.
    """
    w = await _seed(maker)
    async with maker() as session:
        session.add_all(
            [
                NotificationPreference(principal_id=w.new_id, kind="comment", enabled=True),
                MeetingAttendance(
                    meeting_id=w.meeting_id, principal_id=w.new_id, status="present", source="lead"
                ),
            ]
        )
        await add_membership(session, w.new_id, await _role(session, "member"))
        await add_substitute(session, w.team_id, w.new_id, (w.old_id,))
        await session.commit()

    async with maker() as session:
        preview = await PrincipalMergeService(session).preview(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert preview.conflicts == []
    async with maker() as session:
        result = await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    counts = _areas(result)
    assert counts["notifications"] == {"rewritten": 0, "combined": 1, "removed": 0}
    assert counts["attendance"] == {"rewritten": 0, "combined": 1, "removed": 0}
    assert counts["memberships"]["combined"] == 2
    # The Team membership moves, and the represented row of the old account points
    # at the target first; the join then drops it, because nobody represents themselves.
    assert counts["memberships"]["rewritten"] == 2
    assert _areas(preview)["memberships"]["combined"] == 2

    async with maker() as session:
        prefs = (
            await session.scalars(
                select(NotificationPreference).where(
                    NotificationPreference.principal_id == w.new_id
                )
            )
        ).all()
        assert [(p.kind, p.enabled) for p in prefs] == [("comment", True)]
        att = (
            await session.scalars(
                select(MeetingAttendance).where(MeetingAttendance.meeting_id == w.meeting_id)
            )
        ).all()
        assert [(a.principal_id, a.source) for a in att] == [(w.new_id, "lead")]
        assert await _count(session, Membership.principal_id, w.old_id) == 0
        assert await _count(session, Membership.principal_id, w.new_id) == 3
        represented = (
            await session.scalars(
                select(MembershipRepresents.principal_id)
                .join(Membership, Membership.id == MembershipRepresents.membership_id)
                .where(Membership.principal_id == w.new_id)
            )
        ).all()
        assert represented == [w.other_id]


async def test_an_emptied_list_of_represented_persons_ends_the_membership(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """A substitute for one person does not become the substitute of each member.

    The merge and the erasure end the membership whose list loses its last person. A list
    that was always empty keeps its meaning (spec 003563).
    """
    w = await _seed(maker)
    async with maker() as session:
        await drop_memberships(session, w.new_id)
        await drop_memberships(session, w.old_id, w.team_id)
        only_old = await add_substitute(session, w.team_id, w.new_id, (w.old_id,))
        only_new = await add_substitute(session, w.team_id, w.other_id, (w.new_id,))
        await session.commit()
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    yesterday = local_today() - timedelta(days=1)
    async with maker() as session:
        assert (await session.get_one(Membership, only_old)).valid_until == yesterday
        assert (await session.get_one(Membership, only_new)).valid_until is None
        await end_memberships_of(session, w.new_id)
        await session.commit()
    async with maker() as session:
        assert (await session.get_one(Membership, only_new)).valid_until == yesterday
        other_for_all = await add_substitute(session, w.team_id, w.other_id)
        await end_memberships_of(session, w.old_id)
        await session.commit()
        assert (await session.get_one(Membership, other_for_all)).valid_until is None


async def test_legacy_self_absent_attendance_becomes_a_lead_entry(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """Move an older self report ``absent`` as a lead entry.

    The test writes the row with raw SQL, because the NOT VALID check refuses it today.
    """
    w = await _seed(maker)
    async with maker() as session:
        await session.execute(
            text("ALTER TABLE meeting_attendance DROP CONSTRAINT ck_meeting_attendance_self_status")
        )
        await session.execute(
            text(
                "INSERT INTO meeting_attendance (id, meeting_id, principal_id, status, source) "
                "VALUES (gen_random_uuid(), :m, :p, 'absent', 'self')"
            ),
            {"m": w.second_meeting_id, "p": w.old_id},
        )
        await session.execute(
            text(
                "ALTER TABLE meeting_attendance ADD CONSTRAINT "
                "ck_meeting_attendance_self_status "
                "CHECK (source <> 'self' OR status IN ('present','excused')) NOT VALID"
            )
        )
        await session.commit()
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    async with maker() as session:
        rows = (
            await session.execute(
                select(MeetingAttendance.status, MeetingAttendance.source).where(
                    MeetingAttendance.meeting_id == w.second_meeting_id,
                    MeetingAttendance.principal_id == w.new_id,
                )
            )
        ).all()
    assert rows == [("absent", "lead")]


async def _add(maker: async_sessionmaker[AsyncSession], *rows: object) -> None:
    async with maker() as session:
        session.add_all(list(rows))
        await session.commit()


async def _conflict_world(
    maker: async_sessionmaker[AsyncSession], kind: str
) -> tuple[World, str | None]:
    """Seed the world plus the rows of one conflict kind.

    For ``delegation_chain`` a third person delegates to the new account in meeting B,
    where the old account is a delegator.
    """
    w = await _seed(maker)
    meeting_title: str | None = None
    async with maker() as session:
        meeting = await session.get(Meeting, w.second_meeting_id)
        assert meeting is not None
        meeting_title = meeting.title
    if kind == "ballot_secret":
        await _add(maker, VotedMarker(vote_id=w.secret_vote_id, voter_sub=w.new_sub))
        return w, "Geheime Frage"
    if kind == "delegation_same_meeting":
        await _add(
            maker,
            MeetingDelegation(
                meeting_id=w.second_meeting_id,
                team_id=w.team_id,
                delegator_principal_id=w.new_id,
                delegate_principal_id=w.other_id,
            ),
        )
        return w, meeting_title
    if kind == "delegation_vote_twice":
        async with maker() as session:
            third = PrincipalRow(sub=f"third-{_tag()}", display_name="Dritte")
            fourth = PrincipalRow(sub=f"fourth-{_tag()}", display_name="Vierte")
            session.add_all([third, fourth])
            await session.flush()
            async with maker() as _:
                pass
            for delegator, delegate in ((third.id, w.old_id), (fourth.id, w.new_id)):
                session.add(
                    MeetingDelegation(
                        meeting_id=w.meeting_id,
                        team_id=w.team_id,
                        delegator_principal_id=delegator,
                        delegate_principal_id=delegate,
                        delegate_voting=True,
                    )
                )
            await session.commit()
        async with maker() as session:
            meeting = await session.get(Meeting, w.meeting_id)
            assert meeting is not None
            return w, meeting.title
    if kind == "delegation_chain":
        async with maker() as session:
            third = PrincipalRow(sub=f"third-{_tag()}", display_name="Dritte")
            session.add(third)
            await session.flush()
            session.add(
                MeetingDelegation(
                    meeting_id=w.second_meeting_id,
                    team_id=w.team_id,
                    delegator_principal_id=third.id,
                    delegate_principal_id=w.new_id,
                )
            )
            await session.commit()
        return w, meeting_title
    if kind == "delegation_to_each_other":
        await _add(
            maker,
            MeetingDelegation(
                meeting_id=w.meeting_id,
                team_id=w.team_id,
                delegator_principal_id=w.new_id,
                delegate_principal_id=w.old_id,
            ),
        )
        async with maker() as session:
            meeting = await session.get(Meeting, w.meeting_id)
            assert meeting is not None
            return w, meeting.title
    if kind == "attendance_differs":
        await _add(
            maker,
            MeetingAttendance(
                meeting_id=w.meeting_id, principal_id=w.new_id, status="excused", source="self"
            ),
        )
        async with maker() as session:
            meeting = await session.get(Meeting, w.meeting_id)
            assert meeting is not None
            return w, meeting.title
    assert kind == "erasure_open"
    await _add(maker, ErasureRequest(subject_type="principal", principal_id=w.new_id))
    return w, None


_CONFLICTS = {
    "ballot_secret": "ballot_same_vote",
    "delegation_same_meeting": "delegation_same_meeting",
    "delegation_vote_twice": "delegation_vote_twice",
    "delegation_chain": "delegation_chain",
    "delegation_to_each_other": "delegation_chain",
    "attendance_differs": "attendance_differs",
    "erasure_open": "erasure_open",
}


@pytest.mark.parametrize("case", sorted(_CONFLICTS))
async def test_each_conflict_blocks_the_merge(
    maker: async_sessionmaker[AsyncSession], case: str
) -> None:
    """Refuse the merge on each conflict kind and change nothing."""
    w, label = await _conflict_world(maker, case)
    kind = _CONFLICTS[case]
    async with maker() as session:
        preview = await PrincipalMergeService(session).preview(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert preview.can_merge is False
    assert [(c.kind, c.label) for c in preview.conflicts] == [(kind, label)]

    async with maker() as session:
        with pytest.raises(ConflictError) as exc:
            await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert exc.value.code == "merge_conflict"
    assert exc.value.errors is not None
    assert [(e.field, e.msg) for e in exc.value.errors] == [(kind, label or "")]

    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None and old.active is True
        assert await _count(session, Application.created_by, w.old_sub) == 1
        assert await _count(session, AuthSession.principal_id, w.old_id) == 1
        assert (
            await session.scalar(
                select(func.count())
                .select_from(AuditEntry)
                .where(AuditEntry.action == "principal_merge")
            )
            == 0
        )


async def test_failure_inside_the_merge_rolls_back_everything(
    maker: async_sessionmaker[AsyncSession], monkeypatch: pytest.MonkeyPatch
) -> None:
    w = await _seed(maker)

    async def boom(*_args: object, **_kwargs: object) -> bool:
        raise RuntimeError("sync failed")

    monkeypatch.setattr(merge_mod, "sync_principal_memberships", boom)
    async with maker() as session:
        with pytest.raises(RuntimeError):
            await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None and old.active is True
        for column in SUB_REFS:
            assert await _count(session, column, w.new_sub) == 0, str(column)
        assert await _count(session, AuthSession.principal_id, w.old_id) == 1
        assert await _count(session, VotedMarker.voter_sub, w.old_sub) == 2


async def test_a_clash_written_during_the_merge_gives_409(
    maker: async_sessionmaker[AsyncSession], monkeypatch: pytest.MonkeyPatch
) -> None:
    """A ballot cast after the conflict check makes the unique key fail: 409, no write."""
    w = await _seed(maker)

    async def no_conflicts(*_args: object, **_kwargs: object) -> list[object]:
        return []

    await _add(maker, VotedMarker(vote_id=w.first_vote_id, voter_sub=w.new_sub))
    monkeypatch.setattr(PrincipalMergeService, "_conflicts", no_conflicts)
    async with maker() as session:
        with pytest.raises(ConflictError) as exc:
            await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert exc.value.code == "merge_conflict"
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None


async def test_preconditions(maker: async_sessionmaker[AsyncSession]) -> None:
    w = await _seed(maker)
    async with maker() as session:
        svc = PrincipalMergeService(session)
        with pytest.raises(ValidationProblem) as same:
            await svc.preview(w.old_id, w.old_id, actor=ADMIN_SUB)
        assert same.value.code == "merge_same_principal"
        with pytest.raises(NotFoundError):
            await svc.preview(uuid.uuid4(), w.new_id, actor=ADMIN_SUB)
        with pytest.raises(NotFoundError):
            await svc.preview(w.old_id, uuid.uuid4(), actor=ADMIN_SUB)
    async with maker() as session:
        with pytest.raises(ConflictError) as own:
            await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=w.old_sub)
        assert own.value.code == "merge_own_account"
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    async with maker() as session:
        svc = PrincipalMergeService(session)
        with pytest.raises(ConflictError) as again:
            await svc.preview(w.old_id, w.other_id, actor=ADMIN_SUB)
        assert again.value.code == "principal_already_merged"
        with pytest.raises(ConflictError) as target:
            await svc.preview(w.other_id, w.old_id, actor=ADMIN_SUB)
        assert target.value.code == "merge_target_merged"


async def test_earlier_merges_move_on_to_the_new_target(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """An even older account merged into the old account now points to the new one."""
    w = await _seed(maker)
    async with maker() as session:
        older = PrincipalRow(sub=f"older-{_tag()}", display_name="Ganz Alt")
        session.add(older)
        await session.commit()
        older_id = older.id
    async with maker() as session:
        await PrincipalMergeService(session).merge(older_id, w.old_id, actor=ADMIN_SUB)
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    async with maker() as session:
        older_row = await session.get(PrincipalRow, older_id)
        assert older_row is not None and older_row.merged_into == w.new_id
        names = await AuditService(session).resolve_actor_names([older_row.sub])
        assert names == {older_row.sub: NEW_NAME}


async def test_old_sub_cannot_log_in(maker: async_sessionmaker[AsyncSession]) -> None:
    """Refuse a login with the old sub and change nothing."""
    w = await _seed(maker)
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    claims = oidc.OidcClaims(
        sub=w.old_sub, email="changed@example.org", name="Changed", groups=["stupa"]
    )
    async with maker() as session:
        with pytest.raises(ForbiddenError) as exc:
            await upsert_principal(session, claims)
        assert exc.value.code == "account_merged"
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None
        assert old.display_name == OLD_NAME
        assert old.oidc_groups == []
        assert old.last_login is None


def _api(
    migrated: tuple[str, str], monkeypatch: pytest.MonkeyPatch, principal: Principal
) -> FastAPI:
    from app.deps import get_current_principal

    api = build_api(migrated[1], guest_settings(migrated[1]), monkeypatch)
    api.dependency_overrides[get_current_principal] = lambda: principal
    return api


_MERGE_ADMIN = Principal(
    sub=ADMIN_SUB,
    roles=[],
    permissions={
        "org.admin.user.manage",
        "org.admin.user.merge",
        "org.audit.view",
        "org.application.view_all",
    },
)


async def test_routes_and_display_follow_the_merge(
    migrated: tuple[str, str],
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The routes and the displays follow the merge.

    The user list marks the old account, which cannot be activated again. Rows that still
    hold the old sub (the audit log, and here a comment written with the old sub after
    the merge) show the new name. In the audit log the actor follows the merge, and the
    target names the old account itself.
    """
    w = await _seed(maker)
    api = _api(migrated, monkeypatch, _MERGE_ADMIN)
    with TestClient(api) as client:
        got = client.get(
            f"/api/admin/principals/{w.old_id}/merge-preview", params={"targetId": str(w.new_id)}
        )
        assert got.status_code == 200, got.text
        body = got.json()
        assert body["canMerge"] is True
        assert body["source"]["displayName"] == OLD_NAME
        assert {a["area"] for a in body["areas"]} == set(merge_mod.AREAS)

        done = client.post(
            f"/api/admin/principals/{w.old_id}/merge", json={"targetId": str(w.new_id)}
        )
        assert done.status_code == 200, done.text
        assert done.json()["mergedAt"]
        assert _areas(done.json()) == _areas(body)

        again = client.post(
            f"/api/admin/principals/{w.old_id}/merge", json={"targetId": str(w.new_id)}
        )
        assert again.status_code == 409
        assert again.json()["code"] == "principal_already_merged"
        assert again.headers["content-type"].startswith("application/problem+json")

        users = client.get("/api/admin/principals", params={"q": OLD_NAME}).json()
        old_row = next(u for u in users if u["id"] == str(w.old_id))
        assert old_row["mergedIntoId"] == str(w.new_id)
        assert old_row["mergedIntoName"] == NEW_NAME
        assert old_row["mergedAt"]
        assert old_row["active"] is False

        react = client.patch(f"/api/admin/principals/{w.old_id}", json={"active": True})
        assert react.status_code == 409
        assert react.json()["code"] == "principal_merged"

    async with maker() as session:
        session.add(
            Comment(
                application_id=w.app_id,
                author=w.old_sub,
                author_kind="principal",
                body="spät",
                visibility="internal",
            )
        )
        session.add(
            StatusEvent(application_id=w.app_id, to_state_id=w.seed.pruefung_id, actor=w.old_sub)
        )
        session.add(
            SubmissionVersion(application_id=w.app_id, version=50, data={}, changed_by=w.old_sub)
        )
        await session.commit()

    with TestClient(api) as client:
        comments = client.get(f"/api/applications/{w.app_id}/comments").json()
        assert {c["authorInfo"]["displayName"] for c in comments} == {NEW_NAME}
        assert {c["authorInfo"]["principalId"] for c in comments} == {str(w.new_id)}
        timeline = client.get(f"/api/applications/{w.app_id}/timeline").json()
        names = {e["actorInfo"]["displayName"] for e in timeline if e["actorInfo"]}
        assert names == {NEW_NAME}
        versions = client.get(f"/api/applications/{w.app_id}/versions").json()
        assert OLD_NAME not in str(versions)
        assert NEW_NAME in str(versions)

        audit = client.get("/api/admin/audit").json()["items"]
        login = next(e for e in audit if e["action"] == "login")
        assert login["actor"] == w.old_sub
        assert login["actorName"] == NEW_NAME
        assert login["targetLabel"] == OLD_NAME
        merge_row = next(e for e in audit if e["action"] == "principal_merge")
        assert merge_row["actor"] == ADMIN_SUB
        assert merge_row["targetLabel"] == OLD_NAME
        actors = client.get("/api/admin/audit/actors").json()
        assert {"sub": w.old_sub, "name": NEW_NAME} in actors


@pytest.mark.parametrize(
    "permissions", [set(), {"org.admin.user.manage"}, {"org.admin.user.manage", "org.audit.view"}]
)
async def test_routes_need_the_merge_permission(
    migrated: tuple[str, str],
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
    permissions: set[str],
) -> None:
    w = await _seed(maker)
    api = _api(migrated, monkeypatch, Principal(sub="someone", permissions=permissions))
    with TestClient(api) as client:
        got = client.get(
            f"/api/admin/principals/{w.old_id}/merge-preview", params={"targetId": str(w.new_id)}
        )
        assert got.status_code == 403
        done = client.post(
            f"/api/admin/principals/{w.old_id}/merge", json={"targetId": str(w.new_id)}
        )
        assert done.status_code == 403
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None


async def test_an_agent_token_cannot_merge(
    migrated: tuple[str, str],
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """No OAuth scope carries `org.admin.user.merge`, also not for an admin."""
    from app.modules.auth.oauth import SCOPES, scope_permissions

    w = await _seed(maker)
    token = Principal(
        sub=ADMIN_SUB,
        roles=["admin"],
        scope_permissions=scope_permissions(list(SCOPES)),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    api = _api(migrated, monkeypatch, token)
    with TestClient(api) as client:
        done = client.post(
            f"/api/admin/principals/{w.old_id}/merge", json={"targetId": str(w.new_id)}
        )
        assert done.status_code == 403


async def test_merge_conflict_is_problem_json(
    migrated: tuple[str, str],
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    w, label = await _conflict_world(maker, "ballot_secret")
    api = _api(migrated, monkeypatch, _MERGE_ADMIN)
    with TestClient(api) as client:
        done = client.post(
            f"/api/admin/principals/{w.old_id}/merge", json={"targetId": str(w.new_id)}
        )
    assert done.status_code == 409
    assert done.headers["content-type"].startswith("application/problem+json")
    body = done.json()
    assert body["code"] == "merge_conflict"
    assert body["errors"] == [{"field": "ballot_same_vote", "msg": label}]


async def test_merged_principal_gets_no_membership_and_no_bootstrap_admin(
    migrated: tuple[str, str], maker: async_sessionmaker[AsyncSession]
) -> None:
    """A merged principal gets no team membership and no bootstrap admin.

    The test deletes its mapping, because the mapping table is not cleared between tests.
    """
    from app.modules.auth.bootstrap import ensure_bootstrap_admins
    from app.modules.auth.membership_sync import sync_all_memberships
    from app.settings import load_settings

    w = await _seed(maker)
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    group = f"grp-{_tag()}"
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None
        old.oidc_groups = [group]
        role = await meeting_team_role(session, w.team_id, "member")
        session.add(OidcMapping(oidc_group=group, role_id=role))
        await session.commit()
    async with maker() as session:
        await sync_all_memberships(session)
        settings = load_settings(
            database_url=migrated[1],
            session_secret="session-secret-merge-test-000000",
            magic_link_secret="magic-link-secret-merge-test-00",
            bootstrap_admin_subjects=w.old_sub,
        )
        granted = await ensure_bootstrap_admins(session, settings)
        await session.commit()
        assert granted == 0
        assert await _count(session, Membership.principal_id, w.old_id) == 0
        await session.execute(text("DELETE FROM oidc_mapping WHERE oidc_group = :g"), {"g": group})
        await session.commit()


async def _plain_actor(maker: async_sessionmaker[AsyncSession], perms: set[str]) -> str:
    """A principal without the admin role; its global rights come from one role."""
    tag = _tag()
    async with maker() as session:
        actor = PrincipalRow(sub=f"merger-{tag}", display_name="Merger")
        session.add(actor)
        await session.flush()
        await give_root_role(session, actor.id, f"merger_{tag}", perms)
        await session.commit()
        _CREATED.append(([actor.id], [actor.sub], None))
        return actor.sub


async def _give_old_admin(maker: async_sessionmaker[AsyncSession], w: World) -> None:
    async with maker() as session:
        await add_membership(session, w.old_id, await _role(session, "admin"))
        await session.commit()


async def test_extra_rights_of_the_source_block_a_merge_by_a_weaker_actor(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """A holder of the merge right cannot take over the admin role of another account.

    Without the admin role the extra right is the team right of the old membership.
    With the admin role the old account holds every right, and one entry says so.
    """
    w = await _seed(maker)
    actor = await _plain_actor(maker, {"org.admin.user.manage", "org.admin.user.merge"})
    async with maker() as session:
        preview = await PrincipalMergeService(session).preview(w.old_id, w.new_id, actor=actor)
    assert preview.can_merge is False
    assert preview.actor_holds_extra is False
    assert ("team.vote.cast", "StuPa") in {(p.key, p.team) for p in preview.extra_permissions}
    await _give_old_admin(maker, w)
    async with maker() as session:
        preview = await PrincipalMergeService(session).preview(w.old_id, w.new_id, actor=actor)
    assert [(p.key, p.team) for p in preview.extra_permissions] == [("admin", None)]
    async with maker() as session:
        with pytest.raises(ConflictError) as exc:
            await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=actor)
    assert exc.value.code == "merge_privileges"
    assert exc.value.errors is not None
    assert [e.msg for e in exc.value.errors] == ["admin"]
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None
        assert await _count(session, Membership.principal_id, w.old_id) == 4


async def test_an_admin_actor_may_merge_extra_rights_and_the_memberships_move(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """The admin may merge; the memberships of the source move (spec 003511)."""
    w = await _seed(maker)
    await _give_old_admin(maker, w)
    async with maker() as session:
        result = await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert _areas(result)["memberships"]["rewritten"] == 4
    async with maker() as session:
        assert await _count(session, Membership.principal_id, w.new_id) == 4
        entry = (
            await session.scalars(select(AuditEntry).where(AuditEntry.action == "principal_merge"))
        ).one()
        assert entry.data["counts"]["memberships"]["rewritten"] == 4
        assert "admin" in entry.data["extraPermissions"]


async def test_the_own_old_account_merges_when_the_target_holds_its_rights(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """The main use case: an admin merges their own old account into their account.

    The new account itself is the actor and holds no merge-relevant extra right.
    """
    w = await _seed(maker)
    async with maker() as session:
        await add_member(session, w.team_id, w.new_id)
        await add_substitute(session, w.team_id, w.new_id)
        await add_membership(session, w.new_id, await _role(session, "member"))
        new = await session.get(PrincipalRow, w.new_id)
        assert new is not None
        await session.commit()
        new_sub = new.sub
    async with maker() as session:
        preview = await PrincipalMergeService(session).preview(w.old_id, w.new_id, actor=new_sub)
    assert preview.extra_permissions == []
    assert preview.can_merge is True
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=new_sub)


@pytest.mark.parametrize("mark", ["request", "audit"])
@pytest.mark.parametrize("side", ["source", "target"])
async def test_an_erased_account_cannot_be_merged(
    maker: async_sessionmaker[AsyncSession], mark: str, side: str
) -> None:
    """An executed erasure request or the erasure audit entry blocks the merge."""
    w = await _seed(maker)
    pid = w.old_id if side == "source" else w.new_id
    async with maker() as session:
        if mark == "request":
            session.add(
                ErasureRequest(subject_type="principal", principal_id=pid, status="executed")
            )
        else:
            await AuditService(session).record(
                actor="admin",
                action="principal_erased",
                target_type="principal",
                target_id=str(pid),
            )
        await session.commit()
    for call in ("preview", "merge"):
        async with maker() as session:
            svc = PrincipalMergeService(session)
            with pytest.raises(ConflictError) as exc:
                if call == "preview":
                    await svc.preview(w.old_id, w.new_id, actor=ADMIN_SUB)
                else:
                    await svc.merge(w.old_id, w.new_id, actor=ADMIN_SUB)
            assert exc.value.code == "principal_erased"
    async with maker() as session:
        old = await session.get(PrincipalRow, w.old_id)
        assert old is not None and old.merged_into is None


async def test_a_deactivated_target_is_refused(maker: async_sessionmaker[AsyncSession]) -> None:
    w = await _seed(maker)
    async with maker() as session:
        new = await session.get(PrincipalRow, w.new_id)
        assert new is not None
        new.active = False
        await session.commit()
    async with maker() as session:
        with pytest.raises(ConflictError) as exc:
            await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    assert exc.value.code == "merge_target_inactive"


async def test_auskunft_names_the_live_account_of_a_shared_address(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """An old account that keeps the address never hides the live account."""
    from app.modules.privacy.service import AuskunftService

    w = await _seed(maker)
    shared = f"geteilt-{_tag()}@example.org"
    async with maker() as session:
        for pid in (w.old_id, w.new_id):
            row = await session.get(PrincipalRow, pid)
            assert row is not None
            row.email = shared
        await session.commit()
    async with maker() as session:
        await PrincipalMergeService(session).merge(w.old_id, w.new_id, actor=ADMIN_SUB)
    async with maker() as session:
        result = await AuskunftService(session).collect(shared)
    assert result["principal"]["sub"] == w.new_sub
    assert result["principal"]["displayName"] == NEW_NAME


async def _old_admin_account(
    maker: async_sessionmaker[AsyncSession], *, active: bool, valid_from: date
) -> uuid.UUID:
    """An account with a membership of the role ``admin`` that the merge would move."""
    tag = _tag()
    async with maker() as session:
        old = PrincipalRow(sub=f"old-admin-{tag}", display_name="Alt", active=active)
        session.add(old)
        await session.flush()
        await add_membership(
            session,
            old.id,
            await _role(session, "admin"),
            valid_from=valid_from,
            source="bootstrap",
        )
        await session.commit()
        _CREATED.append(([old.id], [old.sub], None))
        return old.id


@pytest.mark.parametrize(
    ("active", "starts_in_days"),
    [(False, -30), (True, 1)],
    ids=["deactivated-source", "future-membership"],
)
async def test_each_membership_that_moves_counts_for_the_privilege_guard(
    maker: async_sessionmaker[AsyncSession], active: bool, starts_in_days: int
) -> None:
    """A holder of only the merge right does not merge an admin membership into the own account.

    The resolver of today leaves out a source that is not active and a membership that
    starts later, but the merge moves both rows (spec 003511, 000157).
    """
    actor = await _plain_actor(maker, {"org.admin.user.merge"})
    old_id = await _old_admin_account(
        maker, active=active, valid_from=date.today() + timedelta(days=starts_in_days)
    )
    async with maker() as session:
        actor_id = await session.scalar(select(PrincipalRow.id).where(PrincipalRow.sub == actor))
        assert actor_id is not None
        preview = await PrincipalMergeService(session).preview(old_id, actor_id, actor=actor)
    assert preview.can_merge is False
    assert [(p.key, p.team) for p in preview.extra_permissions] == [("admin", None)]
    async with maker() as session:
        with pytest.raises(ConflictError) as exc:
            await PrincipalMergeService(session).merge(old_id, actor_id, actor=actor)
    assert exc.value.code == "merge_privileges"
    async with maker() as session:
        assert await _count(session, Membership.principal_id, old_id) == 1
