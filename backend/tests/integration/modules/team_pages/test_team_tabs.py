"""The reads of the tab "Teams" against a real Postgres.

The unit suite checks every branch with fakes. This suite checks that the SQL holds:
the gate (member, ``team.view``, admin, else 404), the attendance aggregation
(present, excused, vote transfer, pool substitute, member months), the meeting counts
and the decisions with their sums.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import Engine
from sqlalchemy import delete as sa_delete
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine
from sqlalchemy.pool import NullPool

import app.main as main_mod
from app.db import get_session
from app.deps import get_current_principal
from app.main import create_app
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.delegations.models import MeetingDelegation
from app.modules.meetings.models import Meeting, MeetingAgendaItem, MeetingAttendance
from app.modules.meetings.protocol_models import Protocol
from app.modules.site_config.models import CdVariant, CdVariantLogo
from app.modules.teams.models import Team
from app.modules.todos.models import TodoBoard
from app.modules.voting.models import SecretBallot, Vote, VotedMarker
from app.settings import get_settings, load_settings
from app.shared.config_schemas import VoteConfig
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.teams_db import (
    add_meeting_team,
    add_membership,
    add_substitute,
    logged_in,
    meeting_team_role,
)

pytestmark = pytest.mark.integration

PLAIN = VoteConfig.model_validate(
    {"options": ["yes", "no", "abstain"], "majorityRule": "simple", "secret": True}
).model_dump(by_alias=True)
SECRET = VoteConfig.model_validate(
    {"options": ["yes", "no", "abstain"], "majorityRule": "two_thirds", "secret": True}
).model_dump(by_alias=True)
ELECTION = {
    "seats": 1,
    "candidates": [{"id": "c1", "name": "Jonas Albrecht"}, {"id": "c2", "name": "Mara Keller"}],
    "secret": True,
}


@pytest.fixture
async def maker(
    migrated: tuple[str, str], engine: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@dataclass
class World:
    team_id: uuid.UUID
    other_id: uuid.UUID
    me: Principal
    ids: dict[str, uuid.UUID] = field(default_factory=dict)


@pytest.fixture
def app_for(migrated: tuple[str, str], monkeypatch: pytest.MonkeyPatch) -> Iterator[FastAPI]:
    settings = load_settings(
        database_url=migrated[1],
        session_secret="session-secret-teams-tab-000",
        magic_link_secret="magic-link-secret-teams-tab0",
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
    try:
        yield application
    finally:
        application.dependency_overrides.clear()


def _client(app: FastAPI, principal: Principal) -> TestClient:
    app.dependency_overrides[get_current_principal] = logged_in(principal)
    return TestClient(app)


async def _world(maker: async_sessionmaker[AsyncSession]) -> World:
    """Seed the team world, in which the account of the member Bob is deactivated."""
    tag = uuid.uuid4().hex[:8]
    async with maker() as s:
        g = await add_meeting_team(s, name=f"STUPA {tag}", quorum_percent=50)
        other = await add_meeting_team(s, name=f"AStA {tag}")
        await s.flush()
        vorstand = await meeting_team_role(s, g.id, "vorstand", name="Vorstand")
        member = await meeting_team_role(s, g.id, "member", ("team.vote.cast",))
        other_member = await meeting_team_role(s, other.id, "member")
        people: dict[str, PrincipalRow] = {}
        for name in ("me", "alice", "bob", "sub", "outsider"):
            row = PrincipalRow(
                sub=f"{name}-{tag}",
                display_name=name.title(),
                email=f"{name}-{tag}@x.de",
                active=name != "bob",
            )
            s.add(row)
            people[name] = row
        await s.flush()
        for name, role in (
            ("me", vorstand),
            ("alice", member),
            ("bob", member),
            ("outsider", other_member),
        ):
            await add_membership(s, people[name].id, role)
        meetings: dict[str, Meeting] = {}
        for key, day, status in (
            ("m1", date(2026, 5, 10), "closed"),
            ("m2", date(2026, 5, 20), "closed"),
            ("m3", date(2026, 6, 5), "closed"),
            ("m4", date(2099, 1, 1), "planned"),
            ("m5", date(2099, 2, 1), "planned"),
        ):
            m = Meeting(
                team_id=g.id,
                title=f"Sitzung {key}",
                date=day,
                start_time=time(18, 0),
                status=status,
            )
            s.add(m)
            meetings[key] = m
        await s.flush()
        s.add_all(
            [
                MeetingAgendaItem(meeting_id=meetings["m1"].id, title="TOP 1", position=0),
                MeetingAgendaItem(meeting_id=meetings["m1"].id, title="TOP 2", position=1),
                Protocol(meeting_id=meetings["m1"].id, team_id=g.id, status="final"),
                Protocol(meeting_id=meetings["m3"].id, team_id=g.id, status="draft"),
                MeetingAttendance(
                    meeting_id=meetings["m1"].id,
                    principal_id=people["me"].id,
                    status="present",
                    note="x",
                ),
                MeetingAttendance(
                    meeting_id=meetings["m1"].id,
                    principal_id=people["alice"].id,
                    status="excused",
                    note="krank",
                ),
                MeetingAttendance(
                    meeting_id=meetings["m1"].id, principal_id=people["sub"].id, status="present"
                ),
                MeetingAttendance(
                    meeting_id=meetings["m1"].id, principal_id=people["bob"].id, status="present"
                ),
                MeetingAttendance(
                    meeting_id=meetings["m2"].id, principal_id=people["me"].id, status="present"
                ),
                MeetingAttendance(
                    meeting_id=meetings["m2"].id, principal_id=people["alice"].id, status="present"
                ),
                MeetingAttendance(
                    meeting_id=meetings["m3"].id, principal_id=people["me"].id, status="excused"
                ),
                MeetingDelegation(
                    meeting_id=meetings["m1"].id,
                    team_id=g.id,
                    delegator_principal_id=people["alice"].id,
                    delegate_principal_id=people["sub"].id,
                    delegate_voting=True,
                    via_pool=True,
                ),
            ]
        )
        await s.flush()
        closed = datetime(2026, 5, 10, 19, 0, tzinfo=UTC)
        motion = Vote(
            meeting_id=meetings["m1"].id,
            eligible_group=str(g.id),
            question="Lastenrad",
            config=PLAIN,
            status="closed",
            result="passed",
            closed_at=closed,
        )
        secret = Vote(
            meeting_id=meetings["m1"].id,
            eligible_group=str(g.id),
            question="Geschäftsordnung § 7",
            config=SECRET,
            status="closed",
            result="rejected",
            closed_at=datetime(2026, 5, 10, 19, 30, tzinfo=UTC),
        )
        election = Vote(
            meeting_id=meetings["m1"].id,
            eligible_group=str(g.id),
            question="Wahl der Sitzungsleitung",
            config=ELECTION,
            kind="election",
            status="closed",
            result="elected",
            election_result={"counts": {"c1": 2, "c2": 1}, "ballots": 3, "elected": ["c1"]},
            closed_at=datetime(2026, 5, 10, 20, 0, tzinfo=UTC),
        )
        draft = Vote(
            meeting_id=meetings["m1"].id,
            eligible_group=str(g.id),
            question="Entwurf",
            config=PLAIN,
            status="draft",
        )
        foreign = Vote(
            eligible_group=str(other.id),
            question="Fremd",
            config=PLAIN,
            status="closed",
            result="passed",
            closed_at=closed,
        )
        s.add_all([motion, secret, election, draft, foreign])
        await s.flush()
        s.add_all(
            [
                *(VotedMarker(vote_id=motion.id, voter_sub=sub) for sub in "abcd"),
                *(
                    SecretBallot(vote_id=motion.id, choice=choice)
                    for choice in ("yes", "yes", "no", "abstain")
                ),
                VotedMarker(vote_id=secret.id, voter_sub="a"),
                VotedMarker(vote_id=secret.id, voter_sub="b"),
                SecretBallot(vote_id=secret.id, choice="no"),
                SecretBallot(vote_id=secret.id, choice="yes"),
            ]
        )
        await s.commit()
        me = Principal(sub=people["me"].sub, display_name="Me")
        world = World(team_id=g.id, other_id=other.id, me=me)
        world.ids = {k: v.id for k, v in people.items()} | {k: v.id for k, v in meetings.items()}
        world.ids |= {"motion": motion.id, "secret": secret.id, "election": election.id}
        return world


async def test_overview_member_and_view_all(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """List the team for a member and for view-all; it counts the voting members (003543).

    Alice votes; me (Vorstand, no team.vote.cast) and the inactive Bob do not count.
    """
    w = await _world(maker)
    rows = [r for r in _client(app_for, w.me).get("/api/teams").json() if not r["isRoot"]]
    assert [r["id"] for r in rows] == [str(w.team_id)]
    row = rows[0]
    assert row["isMember"] is True
    assert row["roleKey"] == "vorstand"
    assert row["roleName"] == {"de": "Vorstand", "en": "Vorstand"}
    assert row["memberCount"] == 1
    assert row["nextMeeting"]["id"] == str(w.ids["m4"])
    assert row["live"] is False
    assert row["logoUrl"] is None

    viewer = Principal(sub="viewer-x", permissions={"team.view"})
    ids = {r["id"] for r in _client(app_for, viewer).get("/api/teams").json()}
    assert {str(w.team_id), str(w.other_id)} <= ids


async def test_overview_board_id_only_for_readers(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """(spec 003418): ``boardId`` names the board of the team of the Team for a reader."""
    w = await _world(maker)
    async with maker() as s:
        board = TodoBoard(name="STUPA", kind="team", team_id=w.team_id)
        s.add(board)
        await s.commit()
        board_id = board.id
    rows = [r for r in _client(app_for, w.me).get("/api/teams").json() if not r["isRoot"]]
    assert rows[0]["boardId"] == str(board_id)
    viewer = Principal(sub="viewer-b", permissions={"team.view"})
    row = next(
        r for r in _client(app_for, viewer).get("/api/teams").json() if r["id"] == str(w.team_id)
    )
    assert row["boardId"] is None


async def test_overview_logo_url_follows_the_square_logo(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """Follow the square logo in the overview logo URL.

    The test leaves no seeded variant behind, because other suites count them.
    """
    w = await _world(maker)
    async with maker() as s:
        variant = CdVariant(key=f"v-{uuid.uuid4().hex[:8]}", name="STUPA")
        s.add(variant)
        await s.flush()
        s.add(
            CdVariantLogo(
                variant_id=variant.id,
                slot="square",
                object_key=f"cd-logos/{uuid.uuid4()}.png",
                file_name="stupa.png",
                mime="image/png",
                size=100,
            )
        )
        team = await s.get(Team, w.team_id)
        assert team is not None
        team.cd_variant_id = variant.id
        await s.commit()
    try:
        row = next(
            r for r in _client(app_for, w.me).get("/api/teams").json() if r["id"] == str(w.team_id)
        )
        assert row["logoUrl"] == f"/api/teams/{w.team_id}/logo"
    finally:
        async with maker() as s:
            team = await s.get(Team, w.team_id)
            assert team is not None
            team.cd_variant_id = None
            await s.flush()
            await s.execute(sa_delete(CdVariant).where(CdVariant.id == variant.id))
            await s.commit()


async def test_gate_hides_foreign_team(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    w = await _world(maker)
    outsider = Principal(sub=f"outsider-{w.me.sub.split('-', 1)[1]}")
    client = _client(app_for, outsider)
    for path in ("members", "meetings", "attendance", "decisions"):
        resp = client.get(f"/api/teams/{w.team_id}/{path}")
        assert resp.status_code == 404, path
        assert resp.headers["content-type"].startswith("application/problem+json")
        assert resp.json()["code"] == "team_not_found"
    assert client.get(f"/api/teams/{uuid.uuid4()}/members").status_code == 404
    admin = Principal(sub="admin-x", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    assert _client(app_for, admin).get(f"/api/teams/{w.team_id}/members").status_code == 200


async def test_members_and_former(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    w = await _world(maker)
    client = _client(app_for, w.me)
    rows = client.get(f"/api/teams/{w.team_id}/members").json()
    assert [r["displayName"] for r in rows] == ["Me", "Alice"]
    assert rows[0]["isSelf"] is True and rows[0]["roleKey"] == "vorstand"
    assert rows[1]["email"].startswith("alice-")
    past = {"params": {"former": "true"}}
    assert client.get(f"/api/teams/{w.team_id}/members", **past).status_code == 403
    office = Principal(sub=w.me.sub, permissions={"org.admin.office.assign"})
    former = _client(app_for, office).get(f"/api/teams/{w.team_id}/members", **past).json()
    assert [r["displayName"] for r in former] == ["Bob"]


async def test_meetings_counts(maker: async_sessionmaker[AsyncSession], app_for: FastAPI) -> None:
    """Count the meetings per person.

    The first meeting counts me, sub and bob as present. Its roster holds the members me,
    alice and bob, and sub, who is recorded.
    """
    w = await _world(maker)
    rows = _client(app_for, w.me).get(f"/api/teams/{w.team_id}/meetings").json()
    by_id = {r["id"]: r for r in rows}
    assert [r["id"] for r in rows][:2] == [str(w.ids["m5"]), str(w.ids["m4"])]
    m1 = by_id[str(w.ids["m1"])]
    assert m1["agendaItemCount"] == 2
    assert m1["presentCount"] == 3
    assert m1["memberCount"] == 4
    assert m1["protocolStatus"] == "final"
    assert by_id[str(w.ids["m3"])]["protocolStatus"] == "draft"
    assert by_id[str(w.ids["m4"])]["protocolStatus"] is None


async def test_meetings_rights(maker: async_sessionmaker[AsyncSession], app_for: FastAPI) -> None:
    """Give canEdit and canDelete as the read of one meeting does (spec 003419)."""
    w = await _world(maker)
    path = f"/api/teams/{w.team_id}/meetings"
    m1, m3 = str(w.ids["m1"]), str(w.ids["m3"])

    def rights(principal: Principal) -> dict[str, tuple[bool, bool]]:
        rows = _client(app_for, principal).get(path).json()
        return {r["id"]: (r["canEdit"], r["canDelete"]) for r in rows}

    assert rights(w.me)[m1] == (False, False)
    edit_all = Principal(sub=w.me.sub, permissions={"team.meeting.edit"})
    assert rights(edit_all)[m3] == (True, False)
    async with maker() as s:
        await meeting_team_role(s, w.team_id, "vorstand", ("team.meeting.run",))
        await s.commit()
    manager = rights(w.me)
    assert manager[m3] == (True, True)
    assert manager[m1] == (True, False)
    final_ok = Principal(sub=w.me.sub, permissions={"team.meeting.delete_final"})
    assert rights(final_ok)[m1] == (True, True)
    admin = Principal(sub="admin-x", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    assert rights(admin)[m1] == (True, True)


async def test_attendance_matrix(maker: async_sessionmaker[AsyncSession], app_for: FastAPI) -> None:
    """Build the attendance matrix.

    The excuse of m1 is a vote transfer, so it counts as delegated only. The pool
    substitute is no member, so the present record does not count, and the pool seat
    shows in an own pool row (spec 001310).
    """
    w = await _world(maker)
    resp = _client(app_for, w.me).get(
        f"/api/teams/{w.team_id}/attendance", params={"from": "2026-05", "to": "2026-07"}
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["fromMonth"] == "2026-05" and body["toMonth"] == "2026-07"
    assert body["months"] == [
        {"month": "2026-05", "meetings": 2},
        {"month": "2026-06", "meetings": 1},
        {"month": "2026-07", "meetings": 0},
    ]
    rows = {r["displayName"]: r for r in body["rows"] if not r["pool"]}
    pool = {r["displayName"]: r for r in body["rows"] if r["pool"]}
    assert set(rows) == {"Me", "Alice", "Bob"}
    assert set(pool) == {"Sub"}
    assert [r["pool"] for r in body["rows"]][-1] is True
    may = lambda name: rows[name]["cells"][0]  # noqa: E731
    assert may("Me") == {
        "month": "2026-05",
        "member": True,
        "present": 2,
        "excused": 0,
        "delegated": 0,
    }
    assert may("Alice") == {
        "month": "2026-05",
        "member": True,
        "present": 1,
        "excused": 0,
        "delegated": 1,
    }
    assert [(c["member"], c["present"]) for c in pool["Sub"]["cells"]] == [
        (True, 1),
        (True, 0),
        (True, 0),
    ]
    assert pool["Sub"]["roleKey"] is None and pool["Sub"]["unexcused"] == 0
    assert rows["Bob"]["cells"][1]["member"] is True
    assert rows["Me"]["cells"][1]["excused"] == 1
    assert rows["Me"]["isSelf"] is True
    assert "note" not in str(body)


async def test_an_ended_membership_counts_only_in_its_term(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """A person who left counts in the meetings of the own term and in no later one."""
    w = await _world(maker)

    def counts() -> dict[str, int]:
        rows = _client(app_for, w.me).get(f"/api/teams/{w.team_id}/meetings").json()
        return {r["id"]: r["memberCount"] for r in rows}

    before = counts()
    async with maker() as s:
        role = await meeting_team_role(s, w.team_id, "member", ("team.vote.cast",))
        gone, left, helper = (
            PrincipalRow(sub=f"{n}-{uuid.uuid4().hex[:8]}", display_name=n, active=True)
            for n in ("Gone", "Left", "Helper")
        )
        s.add_all([gone, left, helper])
        await s.flush()
        await add_membership(s, gone.id, role, valid_until=date(2025, 12, 31))
        await add_membership(s, left.id, role, valid_until=date(2026, 5, 15))
        await add_substitute(s, w.team_id, helper.id)
        await s.commit()
    after = counts()
    assert {k: after[k] - before[k] for k in before if after[k] != before[k]} == {
        str(w.ids["m1"]): 1
    }
    matrix = _client(app_for, w.me).get(
        f"/api/teams/{w.team_id}/attendance", params={"from": "2026-05", "to": "2026-06"}
    )
    rows = {(r["displayName"], r["pool"]): r for r in matrix.json()["rows"]}
    assert ("Gone", False) not in rows
    assert ("Helper", False) not in rows and ("Helper", True) in rows
    assert [c["member"] for c in rows["Left", False]["cells"]] == [True, False]


async def test_attendance_range_errors(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    w = await _world(maker)
    client = _client(app_for, w.me)
    url = f"/api/teams/{w.team_id}/attendance"
    too_long = client.get(url, params={"from": "2024-01", "to": "2026-01"})
    assert too_long.status_code == 422
    assert too_long.json()["code"] == "invalid_month_range"
    assert client.get(url, params={"from": "2026-07", "to": "2026-05"}).status_code == 422
    assert client.get(url, params={"from": "2026-13"}).status_code == 422
    assert client.get(url).status_code == 200


async def test_member_attendance_detail(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    w = await _world(maker)
    client = _client(app_for, w.me)
    body = client.get(
        f"/api/teams/{w.team_id}/attendance/{w.ids['alice']}", params={"month": "2026-05"}
    ).json()
    assert body["displayName"] == "Alice"
    states = [(m["title"], m["status"], m["delegateName"]) for m in body["meetings"]]
    assert states == [("Sitzung m1", "delegated", "Sub"), ("Sitzung m2", "present", None)]
    assert "krank" not in str(body)
    june = client.get(
        f"/api/teams/{w.team_id}/attendance/{w.ids['alice']}", params={"month": "2026-06"}
    ).json()
    assert [m["status"] for m in june["meetings"]] == ["absent"]
    outsider = client.get(
        f"/api/teams/{w.team_id}/attendance/{w.ids['outsider']}",
        params={"month": "2026-05"},
    )
    assert outsider.status_code == 404
    assert outsider.json()["code"] == "member_not_found"


async def test_pool_attendance_detail(
    maker: async_sessionmaker[AsyncSession], app_for: FastAPI
) -> None:
    """(spec 001310): a pool cell lists the seats with the member."""
    w = await _world(maker)
    client = _client(app_for, w.me)
    url = f"/api/teams/{w.team_id}/attendance/{w.ids['sub']}"
    body = client.get(url, params={"month": "2026-05", "pool": "true"}).json()
    states = [(m["title"], m["status"], m["delegateName"]) for m in body["meetings"]]
    assert states == [("Sitzung m1", "seat", "Alice"), ("Sitzung m2", "no_seat", None)]
    alice = client.get(
        f"/api/teams/{w.team_id}/attendance/{w.ids['alice']}",
        params={"month": "2026-05", "pool": "true"},
    )
    assert alice.status_code == 404


async def test_decisions(maker: async_sessionmaker[AsyncSession], app_for: FastAPI) -> None:
    w = await _world(maker)
    client = _client(app_for, w.me)
    url = f"/api/teams/{w.team_id}/decisions"
    page = client.get(url).json()
    assert page["nextCursor"] is None
    items = page["items"]
    assert [i["question"] for i in items] == [
        "Wahl der Sitzungsleitung",
        "Geschäftsordnung § 7",
        "Lastenrad",
    ]
    election, secret, motion = items
    assert election["kind"] == "election" and election["elected"] == ["Jonas Albrecht"]
    assert election["ballots"] == 3 and election["counts"] is None
    assert secret["secret"] is True and secret["counts"] == {"yes": 1, "no": 1, "abstain": 0}
    assert secret["majorityRule"] == "two_thirds"
    assert motion["counts"] == {"yes": 2, "no": 1, "abstain": 1} and motion["ballots"] == 4
    assert motion["kind"] == "motion" and motion["meetingTitle"] == "Sitzung m1"
    assert [
        i["question"] for i in client.get(url, params={"kind": "election"}).json()["items"]
    ] == ["Wahl der Sitzungsleitung"]
    assert [
        i["question"] for i in client.get(url, params={"result": "rejected"}).json()["items"]
    ] == ["Geschäftsordnung § 7"]
    assert [i["question"] for i in client.get(url, params={"q": "lasten"}).json()["items"]] == [
        "Lastenrad"
    ]
    assert client.get(url, params={"kind": "application"}).json()["items"] == []
    assert client.get(url, params={"since": "2026-06-01"}).json()["items"] == []
    assert client.get(url, params={"cursor": "%%%"}).status_code == 400
