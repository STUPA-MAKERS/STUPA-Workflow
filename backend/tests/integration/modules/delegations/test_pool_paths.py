"""The substitute pool on all six read paths.

The pool is the table `delegation_substitute`. The helpers in
`delegations.pool` are its only source. The six paths are:

1. the create (`viaPool`, no lead-time deadline),
2. the recipient list,
3. the meeting context,
4. the roster guard (`_assert_can_view_team`),
5. the meeting visibility (`_visible_team_ids`),
6. `/auth/me` (`in_substitute_pool`).
"""

from __future__ import annotations

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.teams.models import TeamMeetingSettings
from app.modules.teams.substitutes import (
    substitute_team_ids_for_sub,
    substitutes_for,
)
from tests.integration.modules.delegations.conftest import (
    act,
    meeting,
    member,
    person,
    pool_entry,
    team,
)

pytestmark = pytest.mark.integration


async def test_pool_substitute_on_all_six_paths(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """Give a pool substitute standing on all six paths.

    The long lead time leaves only a pool delegation open. The paths: 1. create without a
    lead-time deadline, 2. the recipients of the member, 3. the meeting context, 4. the
    roster guard, 5. the meeting visibility without a membership, 6. `/auth/me`.
    """
    gid = await team(maker)
    async with maker() as session:
        await session.execute(
            update(TeamMeetingSettings)
            .where(TeamMeetingSettings.team_id == gid)
            .values(delegation_lead_minutes=60 * 24 * 60)
        )
        await session.commit()
    mia_sub, mia = await member(maker, gid, "Mia")
    sam_sub, sam = await person(maker, "Sam")
    await pool_entry(maker, gid, sam, for_member=mia)
    mid = await meeting(maker, gid)

    with TestClient(api) as client:
        act(api, sam_sub)
        me = client.get("/api/auth/me")
        detail = client.get(f"/api/meetings/{mid}")
        timeline = client.get("/api/meetings")
        pool = client.get("/api/delegations/substitutes", params={"teamId": str(gid)})
        act(api, mia_sub)
        context = client.get(f"/api/delegations/meetings/{mid}/context")
        recipients = client.get(f"/api/delegations/meetings/{mid}/recipients")
        created = client.post(
            "/api/delegations",
            json={"meetingId": str(mid), "delegateId": str(sam)},
        )

    assert me.status_code == 200, me.text
    assert me.json()["in_substitute_pool"] is True
    assert detail.status_code == 200, detail.text
    assert timeline.status_code == 200, timeline.text
    assert str(mid) in {m["id"] for m in timeline.json()}
    assert pool.status_code == 200, pool.text
    assert context.status_code == 200, context.text
    ctx_sam = next(r for r in context.json()["recipients"] if r["principalId"] == str(sam))
    assert ctx_sam["viaPool"] is True
    assert "substituteGroupName" not in ctx_sam
    assert recipients.status_code == 200, recipients.text
    rec_sam = next(r for r in recipients.json() if r["principalId"] == str(sam))
    assert (rec_sam["viaPool"], rec_sam["isMember"]) == (True, False)
    assert created.status_code == 201, created.text
    assert created.json()["viaPool"] is True


async def test_outsider_has_no_pool_standing(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """Give an outsider no pool standing.

    The faculty-group routes are gone. The meeting of a different team answers 404
    (spec 003576).
    """
    gid = await team(maker)
    out_sub, _ = await person(maker, "Out")
    mid = await meeting(maker, gid)
    act(api, out_sub)
    with TestClient(api) as client:
        me = client.get("/api/auth/me")
        detail = client.get(f"/api/meetings/{mid}")
        groups = client.get("/api/delegations/substitute-groups", params={"teamId": str(gid)})
    assert me.json()["in_substitute_pool"] is False
    assert detail.status_code == 404
    assert groups.status_code in {404, 405}


async def test_personal_and_team_wide_entries(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """Resolve the personal and the team-wide pool entries.

    Ben has no personal entry, only the team-wide entry. A member gives no pool standing.
    """
    gid = await team(maker)
    mia_sub, mia = await member(maker, gid, "Mia")
    _, ben = await member(maker, gid, "Ben")
    personal_sub, personal = await person(maker, "P")
    wide_sub, wide = await person(maker, "W")
    foreign_sub, foreign = await person(maker, "F")
    other = await team(maker)
    await pool_entry(maker, gid, personal, for_member=mia)
    await pool_entry(maker, gid, wide)
    await pool_entry(maker, other, foreign, for_member=mia)
    async with maker() as session:
        assert await substitutes_for(session, gid, mia) == {personal, wide}
        assert await substitutes_for(session, gid, ben) == {wide}
        assert await substitute_team_ids_for_sub(session, personal_sub) == {gid}
        assert await substitute_team_ids_for_sub(session, foreign_sub) == {other}
        assert await substitute_team_ids_for_sub(session, wide_sub) == {gid}
        assert await substitute_team_ids_for_sub(session, mia_sub) == set()
