"""The meeting settings of a team against a real Postgres (spec 003598, 003381, 000358).

The service reads and changes the settings, checks the Vorsitz role, writes the old and
the new value of ``protocolsPublic`` into the audit entry, counts the protocols that the
switch would publish and keeps the extra protocol recipients.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import Engine, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.audit.models import AuditEntry
from app.modules.team_pages.meeting_settings import TeamMeetingSettingsService
from app.modules.team_pages.schemas import TeamMailRecipients, TeamMeetingSettingsPatch
from app.modules.teams.models import TeamMeetingSettings
from app.shared.errors import NotFoundError, ValidationProblem
from tests._support.teams_db import add_meeting_team, meeting_team_role

pytestmark = pytest.mark.integration


@pytest.fixture
async def maker(
    migrated: tuple[str, str], engine: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


async def _team(session: AsyncSession, **settings: object) -> uuid.UUID:
    team = await add_meeting_team(session, name=f"StuPa {uuid.uuid4().hex[:6]}", **settings)
    await session.commit()
    return team.id


async def test_the_patch_changes_the_sent_fields_only(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    async with maker() as session:
        team_id = await _team(session, quorum_percent=50)
        svc = TeamMeetingSettingsService(session)
        out = await svc.patch(
            team_id,
            TeamMeetingSettingsPatch.model_validate(
                {
                    "allowVoteDelegation": True,
                    "delegationLeadMinutes": 5,
                    "delegationAllowExternal": True,
                    "delegationMaxPerDelegate": 3,
                    "delegationInElections": True,
                    "repeatQuorumPercent": 25,
                    "termStartMonth": 4,
                }
            ),
            "admin",
        )
        await session.commit()
        assert out.allow_vote_delegation and out.delegation_allow_external
        assert (out.delegation_lead_minutes, out.delegation_max_per_delegate) == (5, 3)
        assert out.delegation_in_elections and out.term_start_month == 4
        assert (out.quorum_percent, out.repeat_quorum_percent) == (50, 25)
        assert await svc.read(team_id) == out


async def test_an_explicit_null_clears_the_quorum(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    async with maker() as session:
        team_id = await _team(session, quorum_percent=50)
        out = await TeamMeetingSettingsService(session).patch(
            team_id, TeamMeetingSettingsPatch.model_validate({"quorumPercent": None}), "admin"
        )
        assert out.quorum_percent is None


@pytest.mark.parametrize("limit", [0, 21])
def test_the_delegation_limit_has_bounds(limit: int) -> None:
    with pytest.raises(ValueError, match="delegationMaxPerDelegate"):
        TeamMeetingSettingsPatch.model_validate({"delegationMaxPerDelegate": limit})


async def test_the_vorsitz_is_a_role_of_the_own_team(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """Spec 003381: a role of the team is the Vorsitz; a foreign role is refused."""
    async with maker() as session:
        team_id = await _team(session)
        other_id = await _team(session)
        own = await meeting_team_role(session, team_id, "vorsitz")
        foreign = await meeting_team_role(session, other_id, "vorsitz")
        await session.commit()
        svc = TeamMeetingSettingsService(session)
        out = await svc.patch(
            team_id, TeamMeetingSettingsPatch.model_validate({"chairRoleId": str(own)}), "admin"
        )
        assert out.chair_role_id == own
        with pytest.raises(ValidationProblem):
            await svc.patch(
                team_id,
                TeamMeetingSettingsPatch.model_validate({"chairRoleId": str(foreign)}),
                "admin",
            )
        out = await svc.patch(
            team_id, TeamMeetingSettingsPatch.model_validate({"chairRoleId": None}), "admin"
        )
        assert out.chair_role_id is None


async def test_the_switch_audits_the_old_and_the_new_value(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    async with maker() as session:
        team_id = await _team(session)
        svc = TeamMeetingSettingsService(session)
        assert await svc.protocols_public(team_id) is False
        await svc.patch(team_id, TeamMeetingSettingsPatch(protocolsPublic=True), "admin")
        await session.commit()
        assert await svc.protocols_public(team_id) is True
        entry = await session.scalar(
            select(AuditEntry)
            .where(AuditEntry.target_type == "team", AuditEntry.target_id == str(team_id))
            .order_by(AuditEntry.id.desc())
            .limit(1)
        )
        assert entry is not None
        assert entry.data["old"] is False and entry.data["new"] is True
        assert await svc.protocols_public(uuid.uuid4()) is False


async def test_the_public_preview_counts_and_answers_404(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    async with maker() as session:
        team_id = await _team(session)
        svc = TeamMeetingSettingsService(session)
        preview = await svc.public_preview(team_id)
        assert (preview.final_count, preview.missing_count) == (0, 0)
        with pytest.raises(NotFoundError):
            await svc.public_preview(uuid.uuid4())


async def test_the_mail_recipients_are_kept_without_duplicates(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    async with maker() as session:
        team_id = await _team(session)
        svc = TeamMeetingSettingsService(session)
        assert (await svc.mail_recipients(team_id)).recipients == []
        await svc.set_mail_recipients(
            team_id, TeamMailRecipients(recipients=["a@x.de", "b@y.org"]), "admin"
        )
        await session.commit()
        row = await session.get_one(TeamMeetingSettings, team_id)
        row.protocol_recipients = ["a@x.de", "a@x.de", "b@y.org"]
        await session.commit()
        assert (await svc.mail_recipients(team_id)).recipients == ["a@x.de", "b@y.org"]
        await svc.set_mail_recipients(team_id, TeamMailRecipients(recipients=[]), "admin")
        assert (await svc.mail_recipients(team_id)).recipients == []
        with pytest.raises(NotFoundError):
            await svc.mail_recipients(uuid.uuid4())
