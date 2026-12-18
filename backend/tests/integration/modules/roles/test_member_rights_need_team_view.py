"""Integration: a member needs `team.view` for the rights that name no permission.

A role with one small right, for example only `team.board.view`, makes a member but gives
no read of the Anträge and the Kostenstellen of the team, no `isInTeam`, no Antragsart of
the team and no Event of the team. `team.view` from a role of the root team does not count
for a different team (spec 003708).
"""

from __future__ import annotations

import uuid

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.events.access import event_team_ids
from app.modules.flow.context import team_ids_for_sub
from app.modules.teams.held_roles import team_member_ids, team_view_ids
from app.modules.teams.holders import root_team_id
from app.modules.teams.members import member_team_ids, view_team_ids
from app.modules.teams.models import Team
from tests._support.teams_db import add_membership, team_role
from tests.integration.app_support import add_principal

pytestmark = pytest.mark.integration


async def _rights(session: AsyncSession, sub: str, team_id: uuid.UUID) -> list[bool]:
    """Tell for each right of the rule if the person has it in the team."""
    principal = Principal(sub=sub, permissions=set(), roles=[])
    return [
        team_id in await team_view_ids(session, sub),
        str(team_id) in await team_ids_for_sub(session, sub),
        team_id in await view_team_ids(session, principal),
        team_id in await event_team_ids(session, principal),
    ]


async def test_a_member_without_team_view_gets_none_of_the_rights(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    person = await add_principal(maker)
    async with maker() as session:
        sub = await session.scalar(select(PrincipalRow.sub).where(PrincipalRow.id == person))
        assert sub is not None
        team = Team(name="Nur Board", features=["board"])
        session.add(team)
        await session.flush()
        board_only = await team_role(session, team.id, "board-lesen", ("team.board.view",))
        await add_membership(session, person, board_only)
        root = await root_team_id(session)
        assert root is not None
        await add_membership(
            session, person, await team_role(session, root, "alle-teams", ("team.view",))
        )
        await session.commit()

        # The person is a member of the team, with none of the rights of the rule.
        assert team.id in await team_member_ids(session, sub)
        assert team.id in await member_team_ids(session, Principal(sub=sub, permissions=set()))
        assert await _rights(session, sub, team.id) == [False, False, False, False]

        await add_membership(
            session, person, await team_role(session, team.id, "mitglied", ("team.view",))
        )
        await session.commit()
        assert await _rights(session, sub, team.id) == [True, True, True, True]
