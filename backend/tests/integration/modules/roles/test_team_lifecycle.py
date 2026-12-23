"""Integration: the features, the visibility, the archive and the delete of a team.

Specs 003533, 003532, 003534, 003535, 003566, 003567, 003568, 003569, 003570, 003574 and
003529 (real Postgres).
"""

from __future__ import annotations

import uuid
from datetime import timedelta
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.application_types.models import ApplicationType
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.meetings.models import Meeting
from app.modules.teams.holders import local_today, root_team_id
from app.modules.teams.members import ensure_meeting_team
from app.modules.teams.models import Membership, Role, TeamIdAlias
from tests._support.teams_db import add_meeting_team, add_membership, team_role
from tests.integration.app_support import ADMIN, Api

pytestmark = pytest.mark.integration


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


def _problem(resp: Any, status: int, code: str | None = None) -> None:
    assert resp.status_code == status, resp.text
    if code is not None:
        assert resp.json()["code"] == code, resp.text


async def _person(
    maker: async_sessionmaker[AsyncSession], name: str
) -> tuple[Principal, uuid.UUID]:
    sub = f"{name.lower()}-{uuid.uuid4().hex[:8]}"
    async with maker() as session:
        row = PrincipalRow(sub=sub, display_name=name, email=f"{sub}@example.org")
        session.add(row)
        await session.commit()
        return Principal(sub=sub, display_name=name), row.id


async def _team(maker: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with maker() as session:
        row = await add_meeting_team(session, name=f"Rat {uuid.uuid4().hex[:4]}")
        await session.flush()
        await ensure_meeting_team(session, row.id, row.name)
        await session.commit()
        return row.id


async def _grant(
    maker: async_sessionmaker[AsyncSession],
    team_id: uuid.UUID,
    person: uuid.UUID,
    *perms: str,
    start_in: int = 0,
) -> uuid.UUID:
    async with maker() as session:
        role = await team_role(session, team_id, f"r-{uuid.uuid4().hex[:6]}", perms)
        mid = await add_membership(
            session, person, role, valid_from=local_today() + timedelta(days=start_in)
        )
        await session.commit()
        return mid


async def test_features_switch_and_404(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    """A new team has board and info; only org.admin.team.manage switches; off is 404 for all."""
    lead, _ = await _person(maker, "Lea")
    api.login(Principal(sub=lead.sub, permissions={"team.role.manage"}))
    with TestClient(api.app) as client:
        _problem(client.post("/api/teams", json={"name": "AG"}), 403, "admin_teams_required")
        api.login(ADMIN)
        team = _ok(client.post("/api/teams", json={"name": "AG"}), 201)["team"]
        assert team["features"] == ["board", "info"]
        tid = team["id"]
        on = _ok(
            client.patch(f"/api/teams/{tid}", json={"features": ["board", "info", "calendar"]})
        )
        assert on["team"]["features"] == ["board", "info", "calendar"]
        api.login(lead)
        _problem(
            client.patch(f"/api/teams/{tid}", json={"features": ["meetings", "board"]}),
            403,
            "admin_teams_required",
        )
        api.login(ADMIN)
        off = _ok(client.patch(f"/api/teams/{tid}", json={"features": ["board"]}))
        assert off["team"]["features"] == ["board"]
        _problem(client.get(f"/api/teams/{tid}/info"), 404)
        _problem(
            client.patch(f"/api/teams/{tid}", json={"features": ["substitutes"]}),
            422,
            "feature_needs_meetings",
        )
        both = _ok(
            client.patch(f"/api/teams/{tid}", json={"features": ["meetings", "substitutes"]})
        )
        assert both["team"]["features"] == ["meetings", "substitutes"]
        none = _ok(client.patch(f"/api/teams/{tid}", json={"features": ["substitutes"]}))
        assert none["team"]["features"] == []


async def test_meetings_off_is_blocked_by_a_live_meeting(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """A live meeting keeps meetings on; after its end the switch works and the meeting 404s."""
    gid = await _team(maker)
    async with maker() as session:
        meeting = Meeting(team_id=gid, title="Sitzung", status="live")
        session.add(meeting)
        await session.commit()
        meeting_id = meeting.id
    api.login(ADMIN)
    with TestClient(api.app) as client:
        _ok(client.get(f"/api/meetings/{meeting_id}"))
        res = client.patch(f"/api/teams/{gid}", json={"features": ["board", "info"]})
        _problem(res, 409, "team_feature_in_use")
        assert [e["field"] for e in res.json()["errors"]] == ["meeting"]
        async with maker() as session:
            row = await session.get(Meeting, meeting_id)
            assert row is not None
            row.status = "closed"
            await session.commit()
        _ok(client.patch(f"/api/teams/{gid}", json={"features": ["board", "info"]}))
        _problem(client.get(f"/api/meetings/{meeting_id}"), 404)
        _problem(client.get(f"/api/teams/{gid}/meetings"), 404)
        _ok(client.patch(f"/api/teams/{gid}", json={"features": ["meetings", "board", "info"]}))
        _ok(client.get(f"/api/meetings/{meeting_id}"))


async def test_team_visibility(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    """team.view in the team or in a root role or org.admin.team.manage reads; others get 404."""
    gid = await _team(maker)
    viewer, viewer_id = await _person(maker, "Vera")
    blind, blind_id = await _person(maker, "Bert")
    stranger, _ = await _person(maker, "Sina")
    await _grant(maker, gid, viewer_id, "team.view")
    await _grant(maker, gid, blind_id, "team.board.view")
    with TestClient(api.app) as client:
        api.login(viewer)
        _ok(client.get(f"/api/teams/{gid}"))
        assert str(gid) in {t["id"] for t in _ok(client.get("/api/teams"))}
        for nobody in (blind, stranger):
            api.login(nobody)
            _problem(client.get(f"/api/teams/{gid}"), 404)
            ids = {t["id"] for t in _ok(client.get("/api/teams"))}
            assert str(gid) not in ids
        api.login(Principal(sub=stranger.sub, permissions={"org.admin.team.manage"}))
        _ok(client.get(f"/api/teams/{gid}"))
        api.login(Principal(sub=stranger.sub, permissions={"team.view"}))
        _ok(client.get(f"/api/teams/{gid}"))


async def test_archive_ends_memberships_and_reads_for_old_members(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """The archive ends today's memberships, deletes later ones; old members still read."""
    gid = await _team(maker)
    member, member_id = await _person(maker, "Mia")
    later, later_id = await _person(maker, "Leo")
    manager, manager_id = await _person(maker, "Max")
    running = await _grant(maker, gid, member_id, "team.view")
    await _grant(maker, gid, later_id, "team.view", start_in=1)
    await _grant(maker, gid, manager_id, "team.role.manage", "team.view")
    async with maker() as session:
        await session.execute(
            update(Membership)
            .where(Membership.id == running)
            .values(valid_from=local_today() - timedelta(days=5))
        )
        await session.commit()
    with TestClient(api.app) as client:
        api.login(manager)
        _problem(client.post(f"/api/teams/{gid}/archive"), 403, "admin_teams_required")
        api.login(ADMIN)
        done = _ok(client.post(f"/api/teams/{gid}/archive"))
        assert done["team"]["archived"] is True
        _problem(client.post(f"/api/teams/{gid}/archive"), 409, "team_archived")
        assert str(gid) not in {t["id"] for t in _ok(client.get("/api/teams"))}
        assert str(gid) in {t["id"] for t in _ok(client.get("/api/teams?archived=true"))}
        _problem(
            client.patch(f"/api/teams/{gid}", json={"features": ["board"]}), 409, "team_archived"
        )
        _problem(client.post(f"/api/teams/{gid}/roles", json={"key": "neu"}), 409, "team_archived")
    async with maker() as session:
        ended = await session.get(Membership, running)
        assert ended is not None and ended.valid_until == local_today() - timedelta(days=1)
        roles = select(Role.id).where(Role.team_id == gid)
        left = (
            await session.scalars(
                select(Membership.principal_id).where(Membership.role_id.in_(roles))
            )
        ).all()
        assert later_id not in left
    with TestClient(api.app) as client:
        api.login(member)
        _ok(client.get(f"/api/teams/{gid}"))
        api.login(later)
        _problem(client.get(f"/api/teams/{gid}"), 404)
        api.login(ADMIN)
        back = _ok(client.delete(f"/api/teams/{gid}/archive"))
        assert back["team"]["archived"] is False and back["team"]["memberCount"] == 0


async def test_archive_is_blocked_and_the_root_stays(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """An OIDC mapping blocks the archive; the root team is neither archived nor deleted."""
    gid = await _team(maker)
    async with maker() as session:
        root = await root_team_id(session)
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _ok(
            client.post(f"/api/teams/{gid}/roles", json={"key": "idp", "source": "oidc"}), 201
        )["id"]
        mapping = _ok(
            client.post("/api/admin/oidc-mappings", json={"oidcGroup": "g-x", "roleId": role}), 201
        )["id"]
        _problem(client.post(f"/api/teams/{gid}/archive"), 409, "team_has_oidc_mappings")
        _ok(client.delete(f"/api/admin/oidc-mappings/{mapping}"), 204)
        _ok(client.post(f"/api/teams/{gid}/archive"))
        _problem(
            client.post("/api/admin/oidc-mappings", json={"oidcGroup": "g-y", "roleId": role}),
            409,
            "team_archived",
        )
        _problem(client.post(f"/api/teams/{root}/archive"), 409, "team_is_root")
        _problem(client.delete(f"/api/teams/{root}"), 409, "team_is_root")
        _problem(
            client.patch(f"/api/teams/{root}", json={"parentId": str(gid)}), 422, "team_is_root"
        )


async def test_only_an_unused_team_is_deleted(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """A new team has no member and goes; a team with a past membership stays."""
    _, mona_id = await _person(maker, "Mona")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        team = _ok(client.post("/api/teams", json={"name": "Fehler"}), 201)["team"]
        _ok(client.delete(f"/api/teams/{team['id']}"), 204)
        used = _ok(client.post("/api/teams", json={"name": "Benutzt"}), 201)["team"]
    await _grant(maker, uuid.UUID(used["id"]), mona_id, "team.view", start_in=-5)
    with TestClient(api.app) as client:
        _problem(client.delete(f"/api/teams/{used['id']}"), 409, "team_has_history")


async def test_a_team_with_an_own_application_type_is_not_deleted(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003566): an Antragsart of the team is content; it does not go with the team."""
    api.login(ADMIN)
    with TestClient(api.app) as client:
        team = _ok(client.post("/api/teams", json={"name": "Mit Antragsart"}), 201)["team"]
        async with maker() as session:
            row = ApplicationType(
                team_id=uuid.UUID(team["id"]), key=f"own-{uuid.uuid4().hex[:8]}", name_i18n={}
            )
            session.add(row)
            await session.commit()
            type_id = row.id
        _problem(client.delete(f"/api/teams/{team['id']}"), 409, "team_has_content")
    async with maker() as session:
        assert await session.get(ApplicationType, type_id) is not None


async def test_old_team_id(api: Api, maker: async_sessionmaker[AsyncSession]) -> None:
    """An old id of the own team answers the Team (003525)."""
    gid = await _team(maker)
    old = uuid.uuid4()
    async with maker() as session:
        session.add(TeamIdAlias(old_id=old, team_id=gid))
        await session.commit()
    api.login(ADMIN)
    with TestClient(api.app) as client:
        assert _ok(client.get(f"/api/teams/{old}"))["team"]["id"] == str(gid)
