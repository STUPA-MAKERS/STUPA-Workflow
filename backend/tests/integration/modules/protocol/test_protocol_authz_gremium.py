"""Integration test for per-Gremium protocol permissions (real Postgres).

The protocol write and read paths follow the Gremium roles, not global permissions. A
global gate would lock out a protocol writer assigned per Gremium and the holder of a
Gremium role with ``protocol.write``, who may edit the agenda item bodies in the live
stack. ``resolve_principal`` keeps the Gremium role permissions out of
``principal.permissions`` on purpose. The protocol service therefore delegates to
``MeetingService`` (``can_write`` and ``assert_can_read``).

The tests run against the migrated schema.

* A member with the Gremium role ``protocol.write`` may write the protocol of ITS OWN
  meeting. The member may also read it. See ``authorize_write`` and ``authorize_read``.
* The same principal gets 403 on the protocol of a FOREIGN meeting. There is no
  cross-tenant access.
* ``authorize_finalize`` also needs ``protocol.finalize``, here through a Gremium role.
  Plain ``protocol.write`` is NOT enough.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.gremien.models import Gremium, GremiumMembership, GremiumRole
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.service import ProtocolService
from app.shared.errors import ForbiddenError
from tests._support.principals import ROOT_TEAM_PERMISSIONS

pytestmark = pytest.mark.integration


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _gremium_with_protocol(
    session: AsyncSession, *, role_perms: list[str]
) -> tuple[Gremium, Meeting, Protocol, PrincipalRow]:
    """Create a Gremium with a live meeting, a protocol and one member.

    The `role_perms` list holds the permissions of the Gremium role that the member
    holds.
    """
    gremium = Gremium(name="StuPa", slug=f"g-{uuid.uuid4()}")
    session.add(gremium)
    await session.flush()
    member = PrincipalRow(sub=f"s-{uuid.uuid4()}", display_name="Pia Protokoll", email="pia@x.de")
    session.add(member)
    await session.flush()
    role = GremiumRole(
        gremium_id=gremium.id,
        key=f"r-{uuid.uuid4()}",
        name_i18n={"de": "Protokollant"},
        permissions=role_perms,
    )
    session.add(role)
    await session.flush()
    session.add(
        GremiumMembership(
            principal_id=member.id,
            gremium_id=gremium.id,
            gremium_role_id=role.id,
        )
    )
    meeting = Meeting(gremium_id=gremium.id, title="Sitzung", status="live")
    session.add(meeting)
    await session.flush()
    protocol = Protocol(meeting_id=meeting.id, gremium_id=gremium.id, markdown="", status="draft")
    session.add(protocol)
    await session.commit()
    return gremium, meeting, protocol, member


async def test_gremium_protocol_write_role_can_write_and_read_own(
    session: AsyncSession,
) -> None:
    """A Gremium role with protocol.write writes and reads the OWN protocol.

    The principal holds NO global permissions.
    """
    _, meeting, protocol, member = await _gremium_with_protocol(
        session, role_perms=["protocol.write"]
    )
    svc = ProtocolService(session)
    principal = Principal(sub=member.sub)

    await svc.authorize_write_meeting(meeting.id, principal)
    await svc.authorize_write(protocol.id, principal)
    await svc.authorize_read(protocol.id, principal)
    await svc.authorize_read_meeting(meeting.id, principal)


async def test_gremium_protocol_write_role_forbidden_on_other_gremium(
    session: AsyncSession,
) -> None:
    """The same role is forbidden on the protocol of a second, FOREIGN Gremium."""
    _, _, _, member = await _gremium_with_protocol(session, role_perms=["protocol.write"])
    _, other_meeting, other_protocol, _ = await _gremium_with_protocol(
        session, role_perms=["protocol.write"]
    )
    svc = ProtocolService(session)
    principal = Principal(sub=member.sub)

    with pytest.raises(ForbiddenError):
        await svc.authorize_write(other_protocol.id, principal)
    with pytest.raises(ForbiddenError):
        await svc.authorize_write_meeting(other_meeting.id, principal)
    with pytest.raises(ForbiddenError):
        await svc.authorize_read(other_protocol.id, principal)


async def test_finalize_requires_protocol_finalize_permission(
    session: AsyncSession,
) -> None:
    """A member with only ``protocol.write`` writes but must NOT finalize.

    A Gremium role with ``protocol.finalize`` plus write may finalize.
    """
    _, _, write_protocol, write_member = await _gremium_with_protocol(
        session, role_perms=["protocol.write"]
    )
    svc = ProtocolService(session)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(write_protocol.id, Principal(sub=write_member.sub))

    _, _, fin_protocol, fin_member = await _gremium_with_protocol(
        session, role_perms=["protocol.write", "protocol.finalize"]
    )
    await svc.authorize_finalize(fin_protocol.id, Principal(sub=fin_member.sub))


async def test_former_global_keys_grant_nothing(session: AsyncSession) -> None:
    """The global ``meeting.manage`` and ``protocol.finalize`` keys are gone.

    A stale grant of these keys opens neither the write nor the finalize path.

    The global ``meeting.view`` still reads every gremium.
    """
    _, meeting, protocol, _ = await _gremium_with_protocol(session, role_perms=[])
    svc = ProtocolService(session)
    stale = Principal(sub="org-mgr", permissions={"meeting.manage", "protocol.finalize"})
    with pytest.raises(ForbiddenError):
        await svc.authorize_write_meeting(meeting.id, stale)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(protocol.id, stale)
    viewer = Principal(sub="org-view", permissions={"meeting.view"})
    await svc.authorize_read(protocol.id, viewer)


async def test_admin_writes_and_finalizes_unless_scope_caps(
    session: AsyncSession,
) -> None:
    """The admin bypass grants write and finalize; a ``read`` token caps both."""
    _, meeting, protocol, _ = await _gremium_with_protocol(session, role_perms=[])
    svc = ProtocolService(session)
    admin = Principal(sub="org-admin", roles=["admin"], permissions=set(ROOT_TEAM_PERMISSIONS))
    await svc.authorize_write_meeting(meeting.id, admin)
    await svc.authorize_finalize(protocol.id, admin)
    read_token = Principal(
        sub="org-admin",
        roles=["admin"],
        scope_permissions=frozenset({"application.read", "meeting.view"}),
        permissions=set(ROOT_TEAM_PERMISSIONS),
    )
    await svc.authorize_read(protocol.id, read_token)
    with pytest.raises(ForbiddenError):
        await svc.authorize_write_meeting(meeting.id, read_token)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(protocol.id, read_token)


async def test_scope_caps_gremium_finalize(session: AsyncSession) -> None:
    """A token without ``protocol.finalize`` in its scope cannot finalize."""
    _, _, protocol, member = await _gremium_with_protocol(
        session, role_perms=["protocol.write", "protocol.finalize"]
    )
    svc = ProtocolService(session)
    token = Principal(sub=member.sub, scope_permissions=frozenset({"protocol.write"}))
    await svc.authorize_write(protocol.id, token)
    with pytest.raises(ForbiddenError):
        await svc.authorize_finalize(protocol.id, token)
