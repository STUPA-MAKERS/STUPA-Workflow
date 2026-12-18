"""Integration test for per-Team protocol permissions (real Postgres).

The protocol write and read paths follow the Team roles, not global permissions. A
global gate would lock out a protocol writer assigned per Team and the holder of a
Team role with ``team.protocol.edit``, who may edit the agenda item bodies in the live
stack. ``resolve_principal`` keeps the Team role permissions out of
``principal.permissions`` on purpose. The protocol service therefore delegates to
``MeetingService`` (``can_write`` and ``assert_can_read``).

The tests run against the migrated schema.

* A member with the Team role ``team.protocol.edit`` may write the protocol of ITS OWN
  meeting. The member may also read it. See ``authorize_write`` and ``authorize_read``.
* The same principal gets 403 on the protocol of a FOREIGN meeting. There is no
  cross-tenant access.
* ``authorize_finalize`` also needs ``team.protocol.finalize``, here through a Team role.
  Plain ``team.protocol.edit`` is NOT enough.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.service import ProtocolService
from app.modules.teams.models import Team
from app.shared.errors import ForbiddenError, NotFoundError
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.teams_db import (
    add_meeting_team,
    add_membership,
    meeting_team_role,
    principal_of,
)

pytestmark = pytest.mark.integration


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _team_with_protocol(
    session: AsyncSession, *, role_perms: list[str]
) -> tuple[Team, Meeting, Protocol, PrincipalRow]:
    """Create a Team with a live meeting, a protocol and one member.

    The `role_perms` list holds the permissions of the Team role that the member
    holds.
    """
    team = await add_meeting_team(session, name="StuPa")
    await session.flush()
    member = PrincipalRow(sub=f"s-{uuid.uuid4()}", display_name="Pia Protokoll", email="pia@x.de")
    session.add(member)
    await session.flush()
    role = await meeting_team_role(session, team.id, f"r-{uuid.uuid4()}", role_perms)
    await session.flush()
    await add_membership(session, member.id, role)
    meeting = Meeting(team_id=team.id, title="Sitzung", status="live")
    session.add(meeting)
    await session.flush()
    protocol = Protocol(meeting_id=meeting.id, team_id=team.id, markdown="", status="draft")
    session.add(protocol)
    await session.commit()
    return team, meeting, protocol, member


async def test_team_protocol_write_role_can_write_and_read_own(
    session: AsyncSession,
) -> None:
    """A Team role with team.protocol.edit writes and reads the OWN protocol.

    The principal holds NO global permissions.
    """
    _, meeting, protocol, member = await _team_with_protocol(
        session, role_perms=["team.protocol.edit"]
    )
    svc = ProtocolService(session)
    principal = await principal_of(session, member.sub)

    await svc.authorize_write_meeting(meeting.id, principal)
    await svc.authorize_write(protocol.id, principal)
    await svc.authorize_read(protocol.id, principal)
    await svc.authorize_read_meeting(meeting.id, principal)


async def test_team_protocol_write_role_forbidden_on_other_team(
    session: AsyncSession,
) -> None:
    """The same role is forbidden on the protocol of a second, FOREIGN Team.

    The read of a meeting of a different team answers 404 (spec 003576).
    """
    _, _, _, member = await _team_with_protocol(session, role_perms=["team.protocol.edit"])
    _, other_meeting, other_protocol, _ = await _team_with_protocol(
        session, role_perms=["team.protocol.edit"]
    )
    svc = ProtocolService(session)
    principal = await principal_of(session, member.sub)

    with pytest.raises(ForbiddenError):
        await svc.authorize_write(other_protocol.id, principal)
    with pytest.raises(ForbiddenError):
        await svc.authorize_write_meeting(other_meeting.id, principal)
    with pytest.raises(NotFoundError):
        await svc.authorize_read(other_protocol.id, principal)


async def test_finalize_requires_protocol_finalize_permission(
    session: AsyncSession,
) -> None:
    """A member with only ``team.protocol.edit`` writes but must NOT finalize.

    A Team role with ``team.protocol.finalize`` plus write may finalize.
    """
    _, _, write_protocol, write_member = await _team_with_protocol(
        session, role_perms=["team.protocol.edit"]
    )
    svc = ProtocolService(session)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(
            write_protocol.id, await principal_of(session, write_member.sub)
        )

    _, _, fin_protocol, fin_member = await _team_with_protocol(
        session, role_perms=["team.protocol.edit", "team.protocol.finalize"]
    )
    await svc.authorize_finalize(fin_protocol.id, await principal_of(session, fin_member.sub))


async def test_former_global_keys_grant_nothing(session: AsyncSession) -> None:
    """The global ``meeting.manage`` and ``team.protocol.finalize`` keys are gone.

    A stale grant of these keys opens neither the write nor the finalize path.

    The global ``team.meeting.view`` still reads every team.
    """
    _, meeting, protocol, _ = await _team_with_protocol(session, role_perms=[])
    svc = ProtocolService(session)
    stale = Principal(sub="org-mgr", permissions={"meeting.manage", "team.protocol.finalize"})
    with pytest.raises(ForbiddenError):
        await svc.authorize_write_meeting(meeting.id, stale)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(protocol.id, stale)
    viewer = Principal(sub="org-view", permissions={"team.meeting.view"})
    await svc.authorize_read(protocol.id, viewer)


async def test_admin_writes_and_finalizes_unless_scope_caps(
    session: AsyncSession,
) -> None:
    """The admin bypass grants write and finalize; a ``read`` token caps both."""
    _, meeting, protocol, _ = await _team_with_protocol(session, role_perms=[])
    svc = ProtocolService(session)
    admin = Principal(sub="org-admin", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    await svc.authorize_write_meeting(meeting.id, admin)
    await svc.authorize_finalize(protocol.id, admin)
    read_token = Principal(
        sub="org-admin",
        roles=["admin"],
        scope_permissions=frozenset({"org.application.view", "team.meeting.view"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    await svc.authorize_read(protocol.id, read_token)
    with pytest.raises(ForbiddenError):
        await svc.authorize_write_meeting(meeting.id, read_token)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(protocol.id, read_token)


async def test_scope_caps_team_finalize(session: AsyncSession) -> None:
    """A token without ``team.protocol.finalize`` in its scope cannot finalize."""
    _, _, protocol, member = await _team_with_protocol(
        session, role_perms=["team.protocol.edit", "team.protocol.finalize"]
    )
    svc = ProtocolService(session)
    token = await principal_of(session, member.sub, scope=frozenset({"team.protocol.edit"}))
    await svc.authorize_write(protocol.id, token)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(protocol.id, token)
