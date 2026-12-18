"""The message of a Team to its members against a real Postgres.

Specs: (spec 001850, 001851, 001852, 001853, 001854).

The send needs ``team.member.notify`` from the own team role: no admin bypass, and the OAuth
scope caps it. Each active member and pool substitute with an address gets one mail with
the Reply-To of the sender; a deactivated account gets none, a member in the pool one. Each send
writes one audit entry without addresses and without the text.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass
from datetime import date, timedelta

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.main as main_mod
from app.db import get_session
from app.deps import get_current_principal
from app.main import create_app
from app.modules.audit.models import AuditEntry
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.notifications.mail import CapturingMailSender, build_email_message
from app.modules.notifications.queue import DirectMailQueue
from app.modules.team_pages.tabs_router import get_notify_queue
from app.modules.teams.models import Team
from app.settings import get_settings, load_settings
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.teams_db import (
    add_meeting_team,
    add_membership,
    add_substitute,
    logged_in,
    meeting_team_role,
    team_role,
)

SENT = CapturingMailSender()

pytestmark = pytest.mark.integration


@pytest.fixture
async def maker(
    migrated: tuple[str, str], engine: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@pytest.fixture
def app_for(migrated: tuple[str, str], monkeypatch: pytest.MonkeyPatch) -> Iterator[FastAPI]:
    settings = load_settings(
        database_url=migrated[1],
        session_secret="session-secret-team-notify0",
        magic_link_secret="magic-link-secret-team-notf",
        cookie_secure=False,
    )
    request_maker = async_sessionmaker(
        create_async_engine(migrated[1], poolclass=NullPool), expire_on_commit=False
    )

    async def _request_session() -> AsyncIterator[AsyncSession]:
        async with request_maker() as db:
            yield db

    monkeypatch.setattr(main_mod, "get_sessionmaker", lambda: request_maker)
    application = create_app(settings)
    application.dependency_overrides[get_settings] = lambda: settings
    application.dependency_overrides[get_session] = _request_session
    application.dependency_overrides[get_notify_queue] = lambda: DirectMailQueue(SENT)
    try:
        yield application
    finally:
        application.dependency_overrides.clear()


def _client(app: FastAPI, principal: Principal) -> TestClient:
    app.dependency_overrides[get_current_principal] = logged_in(principal)
    return TestClient(app)


@dataclass(frozen=True)
class World:
    team_id: uuid.UUID
    manager: Principal
    member: Principal
    tag: str


async def _world(maker: async_sessionmaker[AsyncSession]) -> World:
    """Seed a Team: a manager, a member (also in the pool), an inactive member, a pool person."""
    tag = uuid.uuid4().hex[:8]
    async with maker() as s:
        g = await add_meeting_team(s, name=f"STUPA {tag}")
        await s.flush()
        manager_role = await meeting_team_role(s, g.id, "manager", ("team.member.notify",))
        member_role = await meeting_team_role(s, g.id, "member", ("team.vote.cast",))
        manager = PrincipalRow(sub=f"mgr-{tag}", display_name="Mara Keller", email=f"m-{tag}@x.de")
        member = PrincipalRow(sub=f"mem-{tag}", display_name="Jonas", email=f"j-{tag}@x.de")
        gone = PrincipalRow(
            sub=f"off-{tag}", display_name="Off", email=f"o-{tag}@x.de", active=False
        )
        pool = PrincipalRow(sub=f"pool-{tag}", display_name="Pool", email=f"p-{tag}@x.de")
        s.add_all([manager, member, gone, pool])
        await s.flush()
        await add_membership(s, manager.id, manager_role)
        await add_membership(s, member.id, member_role)
        await add_membership(s, gone.id, member_role)
        await add_substitute(s, g.id, pool.id)
        await add_substitute(s, g.id, member.id)
        await s.commit()
        return World(
            team_id=g.id,
            manager=Principal(sub=manager.sub, display_name="Mara Keller"),
            member=Principal(sub=member.sub, display_name="Jonas"),
            tag=tag,
        )


def _body(**extra: object) -> dict[str, object]:
    return {"subject": "Klausurtagung", "message": "Bitte bis Freitag anmelden.", **extra}


def _mine(tag: str) -> list[tuple[str, ...]]:
    return [m.to for m in SENT.sent if any(tag in addr for addr in m.to)]


async def test_manager_notifies_every_active_member(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """,,: one mail per member and pool person, Reply-To, audit.

    Specs: (spec 001850), (spec 001852), (spec 001854).
    """
    w = await _world(maker)
    resp = _client(app_for, w.manager).post(f"/api/teams/{w.team_id}/notify", json=_body())
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"recipients": 3}
    mails = [m for m in SENT.sent if any(w.tag in addr for addr in m.to)]
    assert sorted(m.to for m in mails) == [
        (f"j-{w.tag}@x.de",),
        (f"m-{w.tag}@x.de",),
        (f"p-{w.tag}@x.de",),
    ]
    for mail in mails:
        assert mail.reply_to == f"m-{w.tag}@x.de"
        assert "Klausurtagung" in mail.subject
        assert "Bitte bis Freitag anmelden." in mail.text
        assert "Mara Keller" in mail.text
        assert f"/teams/{w.team_id}" in mail.text
        email = build_email_message(mail, get_settings())
        assert email["Reply-To"] == f"m-{w.tag}@x.de"

    async with maker() as s:
        entries = (
            (
                await s.execute(
                    select(AuditEntry).where(
                        AuditEntry.action == "team_notify",
                        AuditEntry.target_id == str(w.team_id),
                    )
                )
            )
            .scalars()
            .all()
        )
    assert len(entries) == 1
    assert entries[0].data == {
        "teamId": str(w.team_id),
        "subject": "Klausurtagung",
        "recipients": 3,
    }


async def test_team_without_meetings_is_named_and_a_former_member_gets_no_mail(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """The mail names a team that has no meetings; an ended membership gets none.

    Specs: (spec 001852).
    """
    tag = uuid.uuid4().hex[:8]
    async with maker() as s:
        team = Team(name=f"Technik {tag}", features=[])
        s.add(team)
        await s.flush()
        role = await team_role(s, team.id, "lead", ("team.member.notify", "team.view"))
        lead = PrincipalRow(sub=f"lead-{tag}", display_name="Lea", email=f"l-{tag}@x.de")
        former = PrincipalRow(sub=f"old-{tag}", display_name="Olaf", email=f"old-{tag}@x.de")
        s.add_all([lead, former])
        await s.flush()
        await add_membership(s, lead.id, role)
        await add_membership(
            s,
            former.id,
            role,
            valid_from=date.today() - timedelta(days=30),
            valid_until=date.today() - timedelta(days=1),
        )
        await s.commit()
        team_id = team.id
    resp = _client(app_for, Principal(sub=lead.sub, display_name="Lea")).post(
        f"/api/teams/{team_id}/notify", json=_body()
    )
    assert resp.status_code == 200, resp.text
    assert resp.json() == {"recipients": 1}
    mails = [m for m in SENT.sent if any(tag in addr for addr in m.to)]
    assert [m.to for m in mails] == [(f"l-{tag}@x.de",)]
    assert f"Technik {tag}" in mails[0].subject + mails[0].text


async def test_only_members_notify_sends(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """(spec 001851): a member, an admin without membership and a capped token get 403."""
    w = await _world(maker)
    admin = Principal(sub=f"admin-{w.tag}", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    capped = Principal(
        sub=w.manager.sub, scope_permissions=frozenset({"team.view", "team.info.edit"})
    )
    for principal in (w.member, admin, capped):
        resp = _client(app_for, principal).post(f"/api/teams/{w.team_id}/notify", json=_body())
        assert resp.status_code == 403, principal.sub
        assert resp.headers["content-type"].startswith("application/problem+json")
    assert _mine(w.tag) == []
    scoped = Principal(
        sub=w.manager.sub, scope_permissions=frozenset({"team.member.notify", "team.view"})
    )
    resp = _client(app_for, scoped).post(f"/api/teams/{w.team_id}/notify", json=_body())
    assert resp.status_code == 200


async def test_stranger_gets_404(maker: async_sessionmaker[AsyncSession], app_for: FastAPI) -> None:
    """(spec 001850): a principal who does not see the Team gets 404."""
    w = await _world(maker)
    resp = _client(app_for, Principal(sub=f"stranger-{w.tag}")).post(
        f"/api/teams/{w.team_id}/notify", json=_body()
    )
    assert resp.status_code == 404


@pytest.mark.parametrize(
    "extra",
    [
        {"subject": ""},
        {"subject": "   "},
        {"subject": "x" * 201},
        {"message": ""},
        {"message": "x" * 10_001},
    ],
)
async def test_limits_give_422(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI, extra: dict[str, object]
) -> None:
    """(spec 001854): an empty or long subject or message gives 422 and sends nothing."""
    w = await _world(maker)
    resp = _client(app_for, w.manager).post(f"/api/teams/{w.team_id}/notify", json=_body(**extra))
    assert resp.status_code == 422
    assert _mine(w.tag) == []
