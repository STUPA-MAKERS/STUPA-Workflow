"""Only a voting member of the team of the meeting delegates (spec 000364, spec 003543).

* A member whose roles hold no `team.vote.cast` gets 403 on the create.
* A member of a different team gets 403 on the create.
* A member who loses `team.vote.cast` after the create gives no ballot at the cast.
"""

from __future__ import annotations

import uuid

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.deps import get_current_principal
from app.modules.auth.principal import Principal
from app.modules.auth.rbac import vote_group_key
from app.modules.delegations.models import MeetingDelegation
from app.modules.teams.models import Membership, RolePermission
from app.modules.voting.models import Vote, VotedMarker
from app.shared.config_schemas import VoteConfig
from tests.integration.modules.delegations.conftest import (
    act,
    meeting,
    member,
    set_status,
    team,
)

pytestmark = pytest.mark.integration

MOTION = VoteConfig.model_validate(
    {"options": ["yes", "no", "abstain"], "majorityRule": "simple", "secret": True}
).model_dump(by_alias=True)


async def _delegations(maker: async_sessionmaker[AsyncSession], meeting_id: uuid.UUID) -> int:
    async with maker() as session:
        rows = await session.scalars(
            select(MeetingDelegation.id).where(MeetingDelegation.meeting_id == meeting_id)
        )
        return len(rows.all())


async def test_a_member_without_the_voting_right_does_not_delegate(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003543): a role without `team.vote.cast` makes no voting member."""
    team_id = await team(maker)
    _, voter = await member(maker, team_id, "Voter")
    guest, _ = await member(maker, team_id, "Gast", ())
    meeting_id = await meeting(maker, team_id)
    with TestClient(api) as client:
        act(api, guest)
        made = client.post(
            "/api/delegations", json={"meetingId": str(meeting_id), "delegateId": str(voter)}
        )
        context = client.get(f"/api/delegations/meetings/{meeting_id}/context")
    assert made.status_code == 403, made.text
    assert context.json()["canDelegate"] is False
    assert await _delegations(maker, meeting_id) == 0


async def test_a_member_of_another_team_does_not_delegate(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 000364): the voting right of a different team does not count."""
    team_id = await team(maker)
    other_team = await team(maker)
    _, voter = await member(maker, team_id, "Voter")
    outsider, _ = await member(maker, other_team, "Fremd")
    meeting_id = await meeting(maker, team_id)
    with TestClient(api) as client:
        act(api, outsider)
        made = client.post(
            "/api/delegations", json={"meetingId": str(meeting_id), "delegateId": str(voter)}
        )
    assert made.status_code in {403, 404}, made.text
    assert await _delegations(maker, meeting_id) == 0


async def test_a_delegator_who_lost_the_voting_right_gives_no_ballot(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 003543): the cast checks the voting right of the delegator again."""
    team_id = await team(maker)
    anna, anna_id = await member(maker, team_id, "Anna")
    dora, dora_id = await member(maker, team_id, "Dora")
    meeting_id = await meeting(maker, team_id)
    with TestClient(api) as client:
        act(api, anna)
        made = client.post(
            "/api/delegations", json={"meetingId": str(meeting_id), "delegateId": str(dora_id)}
        )
        assert made.status_code == 201, made.text
        await set_status(maker, meeting_id, "live")
        async with maker() as session:
            await session.execute(
                delete(RolePermission).where(
                    RolePermission.permission == "team.vote.cast",
                    RolePermission.role_id.in_(
                        select(Membership.role_id).where(Membership.principal_id == anna_id)
                    ),
                )
            )
            vote = Vote(
                application_id=None,
                meeting_id=meeting_id,
                eligible_group=str(team_id),
                config=MOTION,
                kind="motion",
                status="open",
            )
            session.add(vote)
            await session.commit()
            vote_id = vote.id
        principal = Principal(sub=dora, groups={vote_group_key(str(team_id))})
        api.dependency_overrides[get_current_principal] = lambda: principal
        cast = client.post(f"/api/votes/{vote_id}/ballot", json={"choice": "yes"})
    assert cast.status_code == 200, cast.text
    assert cast.json()["ballots"] == 1
    async with maker() as session:
        voters = set(
            (
                await session.scalars(
                    select(VotedMarker.voter_sub).where(VotedMarker.vote_id == vote_id)
                )
            ).all()
        )
    assert voters == {dora}
