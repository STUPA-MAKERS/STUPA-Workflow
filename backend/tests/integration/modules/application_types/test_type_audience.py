"""Integration (real Postgres): the audience of an Antragsart (spec 003450, 003451).

The admin sets the switch "Öffentlich" and the teams. The public list holds only the
types of the audience of the caller; a holder of `org.application.view` gets every type with
``usable``. A deleted team leaves the list of its types.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator

import pytest
from sqlalchemy import Engine, delete, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.admin.schemas import ApplicationTypeCreate, ApplicationTypeUpdate
from app.modules.admin.service import ConfigService
from app.modules.application_types.audience import may_file, sees_all, teams_of
from app.modules.application_types.models import ApplicationType
from app.modules.application_types.service import ApplicationTypesService
from app.modules.applications.type_audience import check_may_file, may_read_form
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.forms.models import FormVersion
from app.modules.teams.members import view_team_ids
from app.modules.teams.models import Membership, Role, Team
from app.shared.errors import NotFoundError, ValidationProblem
from tests._support.teams_db import add_membership, team_role

pytestmark = pytest.mark.integration

_ACTOR = "oidc|admin"


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _type(svc: ConfigService, name: str) -> uuid.UUID:
    created = await svc.create_application_type(
        ApplicationTypeCreate.model_validate(
            {"key": f"{name.lower()}-{uuid.uuid4().hex[:8]}", "nameI18n": {"de": name}}
        ),
        _ACTOR,
    )
    return created.id


async def _offer(session: AsyncSession, type_id: uuid.UUID) -> None:
    """Give a type an active form version, so the public list offers it."""
    version = FormVersion(application_type_id=type_id, version=1, active=True)
    session.add(version)
    await session.flush()
    row = await session.get(ApplicationType, type_id)
    assert row is not None
    row.active_form_version_id = version.id
    await session.commit()


async def _team_with_member(session: AsyncSession) -> tuple[uuid.UUID, Principal]:
    """A free team with one active member; return the team and the member."""
    sub = f"s-{uuid.uuid4()}"
    account = PrincipalRow(sub=sub, display_name="Mara")
    team = Team(name=f"Team {uuid.uuid4().hex[:6]}")
    session.add_all([account, team])
    await session.flush()
    await add_membership(
        session, account.id, await team_role(session, team.id, "mitglied", ("team.view",))
    )
    await session.commit()
    return team.id, Principal(sub=sub)


async def _member_with(session: AsyncSession, team: uuid.UUID, permission: str) -> Principal:
    """A second member of the team whose only role holds ``permission``."""
    sub = f"s-{uuid.uuid4()}"
    account = PrincipalRow(sub=sub, display_name="Bo")
    session.add(account)
    await session.flush()
    key = f"rolle-{uuid.uuid4().hex[:6]}"
    await add_membership(session, account.id, await team_role(session, team, key, (permission,)))
    await session.commit()
    return Principal(sub=sub)


async def _names(session: AsyncSession, principal: Principal | None) -> dict[str, bool]:
    page = await ApplicationTypesService(session).list_types(
        limit=100,
        offset=0,
        teams=await teams_of(session, principal, view_team_ids),
        see_all=sees_all(principal),
    )
    return {item.name: item.usable for item in page.items}


async def test_admin_sets_the_audience_and_new_types_are_public(session: AsyncSession) -> None:
    svc = ConfigService(session)
    team, _ = await _team_with_member(session)
    type_id = await _type(svc, "Neu")
    listed = {t.id: t for t in await svc.list_application_types()}
    assert listed[type_id].public is True
    assert listed[type_id].team_ids == []

    out = await svc.update_application_type(
        type_id,
        ApplicationTypeUpdate.model_validate({"public": False, "teamIds": [str(team)] * 2}),
        _ACTOR,
    )
    assert out.public is False
    assert out.team_ids == [team]

    kept = await svc.update_application_type(
        type_id, ApplicationTypeUpdate.model_validate({"nameI18n": {"de": "Neu 2"}}), _ACTOR
    )
    assert kept.public is False
    assert kept.team_ids == [team]

    with pytest.raises(ValidationProblem):
        await svc.update_application_type(
            type_id,
            ApplicationTypeUpdate.model_validate({"teamIds": [str(uuid.uuid4())]}),
            _ACTOR,
        )
    await session.rollback()

    await session.execute(
        delete(Membership).where(
            Membership.role_id.in_(select(Role.id).where(Role.team_id == team))
        )
    )
    await session.execute(delete(Team).where(Team.id == team))
    await session.commit()
    gone = {t.id: t for t in await svc.list_application_types()}[type_id]
    assert gone.team_ids == []
    assert gone.public is False


async def test_the_list_holds_the_audience_of_the_caller(session: AsyncSession) -> None:
    svc = ConfigService(session)
    team, member = await _team_with_member(session)
    tag = uuid.uuid4().hex[:6]
    public = await _type(svc, f"Offen {tag}")
    internal = await _type(svc, f"Intern {tag}")
    teamed = await _type(svc, f"Team {tag}")
    for type_id in (public, internal, teamed):
        await _offer(session, type_id)
    await svc.update_application_type(
        internal, ApplicationTypeUpdate.model_validate({"public": False}), _ACTOR
    )
    await svc.update_application_type(
        teamed,
        ApplicationTypeUpdate.model_validate({"public": False, "teamIds": [str(team)]}),
        _ACTOR,
    )
    other = Principal(sub=f"s-{uuid.uuid4()}")
    reader = Principal(sub=f"s-{uuid.uuid4()}", permissions={"org.application.view"})

    visitor = await _names(session, None)
    assert f"Offen {tag}" in visitor
    assert f"Intern {tag}" not in visitor
    assert f"Team {tag}" not in visitor

    signed_in = await _names(session, other)
    assert signed_in[f"Intern {tag}"] is True
    assert f"Team {tag}" not in signed_in

    assert (await _names(session, member))[f"Team {tag}"] is True

    every = await _names(session, reader)
    assert every[f"Team {tag}"] is False
    assert every[f"Offen {tag}"] is True

    assert await may_file(session, member, teamed, view_team_ids)
    assert not await may_file(session, other, teamed, view_team_ids)
    assert not await may_file(session, None, internal, view_team_ids)
    with pytest.raises(NotFoundError):
        await check_may_file(session, other, teamed)
    await check_may_file(session, member, teamed)

    capturer = Principal(sub=f"s-{uuid.uuid4()}", permissions={"org.application.create_on_behalf"})
    assert await may_read_form(session, capturer, teamed)
    assert not await may_read_form(session, other, teamed)


async def test_a_member_without_team_view_is_not_in_the_audience(session: AsyncSession) -> None:
    """A team of the audience counts only for a holder of ``team.view`` (spec 003708)."""
    svc = ConfigService(session)
    team, reader = await _team_with_member(session)
    board_only = await _member_with(session, team, "team.board.view")
    tag = uuid.uuid4().hex[:6]
    teamed = await _type(svc, f"Sicht {tag}")
    await _offer(session, teamed)
    await svc.update_application_type(
        teamed,
        ApplicationTypeUpdate.model_validate({"public": False, "teamIds": [str(team)]}),
        _ACTOR,
    )

    assert (await _names(session, reader))[f"Sicht {tag}"] is True
    assert f"Sicht {tag}" not in await _names(session, board_only)
    assert not await may_read_form(session, board_only, teamed)
    with pytest.raises(NotFoundError):
        await check_may_file(session, board_only, teamed)
    await check_may_file(session, reader, teamed)
