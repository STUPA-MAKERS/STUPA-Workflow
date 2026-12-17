"""Fixtures of the to-do integration tests (real Postgres).

Each test starts without principals and boards: ``clear_privacy_tables`` truncates
``principal`` (and with it every board and card through CASCADE) before and after,
and the ``engine`` fixture truncates ``todo_board``. A test writes the accounts,
the teams and the boards it needs with the helpers below.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass, field

import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.deps import get_current_principal
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.teams.members import ensure_meeting_team
from app.modules.todos.boards import ensure_team_board
from app.modules.todos.models import TodoBoard
from app.modules.todos.router import get_todo_mail_sender
from app.modules.todos.service import TodoMail
from app.settings import Settings
from tests._support import teams_db
from tests._support.guest_apps import build_api, guest_settings
from tests._support.teams_db import add_meeting_team
from tests.integration.conftest import clear_privacy_tables

#: The teams that ``add_team`` made; ``_clear`` deletes them.
_MADE: set[uuid.UUID] = set()


def delete_made_teams(eng: Engine) -> None:
    """Delete the teams that ``add_team`` made and each team without meeting settings."""
    made = [str(team_id) for team_id in _MADE]
    with eng.begin() as conn:
        conn.execute(
            text(
                "DELETE FROM team t WHERE NOT t.is_root AND (t.id = ANY(CAST(:made AS uuid[])) "
                "OR NOT EXISTS (SELECT 1 FROM team_meeting_settings s WHERE s.team_id = t.id))"
            ),
            {"made": made},
        )
    _MADE.clear()


def _clear(eng: Engine) -> None:
    clear_privacy_tables(eng)
    delete_made_teams(eng)


@pytest.fixture
def clean(engine: Engine) -> Iterator[Engine]:
    _clear(engine)
    try:
        yield engine
    finally:
        _clear(engine)


@pytest.fixture
async def maker(
    migrated: tuple[str, str], clean: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@pytest.fixture
def settings(migrated: tuple[str, str]) -> Settings:
    return guest_settings(migrated[1])


@dataclass
class Api:
    app: FastAPI
    mails: list[TodoMail] = field(default_factory=list)

    def login(self, principal: Principal | None) -> None:
        self.app.dependency_overrides[get_current_principal] = (
            (lambda: None) if principal is None else teams_db.logged_in(principal)
        )


@pytest.fixture
def api(
    migrated: tuple[str, str],
    settings: Settings,
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> Api:
    app = build_api(migrated[1], settings, monkeypatch)
    state = Api(app=app)

    async def _send(_settings: Settings, mails: list[TodoMail], _pool: object) -> None:
        state.mails.extend(mails)

    app.dependency_overrides[get_todo_mail_sender] = lambda: _send
    app.dependency_overrides[get_current_principal] = lambda: None
    return state


async def add_person(
    maker: async_sessionmaker[AsyncSession], name: str, *, sub: str | None = None
) -> tuple[Principal, uuid.UUID]:
    """Write an account and return its session principal and its id."""
    sub = sub or f"{name.lower()}-{uuid.uuid4().hex[:8]}"
    async with maker() as session:
        row = PrincipalRow(sub=sub, display_name=name, email=f"{sub}@example.org")
        session.add(row)
        await session.commit()
        return Principal(sub=sub, email=row.email, display_name=name), row.id


async def add_team(
    maker: async_sessionmaker[AsyncSession], name: str = "StuPa"
) -> tuple[uuid.UUID, uuid.UUID]:
    """Write a team with its inherent team and its board; return the team and board ids."""
    async with maker() as session:
        row = await add_meeting_team(session, name=name)
        _MADE.add(row.id)
        await session.flush()
        team_id = await ensure_meeting_team(session, row.id, row.name)
        await ensure_team_board(session, team_id, name)
        await session.commit()
        board_id = (
            await session.execute(
                text("SELECT id FROM todo_board WHERE team_id = :t"), {"t": team_id}
            )
        ).scalar_one()
        return row.id, board_id


async def team_of(maker: async_sessionmaker[AsyncSession], team_id: uuid.UUID) -> uuid.UUID:
    """The id of the team of a team: the same id since the fold."""
    async with maker() as session:
        return (
            await session.execute(text("SELECT id FROM team WHERE id = :g"), {"g": team_id})
        ).scalar_one()


async def add_member(
    maker: async_sessionmaker[AsyncSession],
    team_id: uuid.UUID,
    person_id: uuid.UUID,
    *permissions: str,
) -> None:
    """Give an account a membership with a role of ``permissions`` in the team.

    A to-do permission brings ``team.view`` and ``team.board.view`` with it, because a board
    without the read right answers 404 (spec 003587).
    """
    perms = set(permissions)
    if any(p.startswith("team.board.") for p in perms):
        perms |= {"team.view", "team.board.view"}
    async with maker() as session:
        await teams_db.add_member(
            session, team_id, person_id, sorted(perms), key=f"r-{uuid.uuid4().hex[:8]}"
        )
        await session.commit()


async def add_team_board(
    maker: async_sessionmaker[AsyncSession], *managers: uuid.UUID
) -> uuid.UUID:
    """Write the board "Plattform" of a team without a Team (spec 003282).

    The team has the given accounts as managers; the board has the default columns.
    """
    from app.modules.teams.holders import make_new_team_roles
    from app.modules.teams.models import Team
    from app.modules.todos.boards import add_default_columns

    async with maker() as session:
        team = Team(name="Plattform")
        session.add(team)
        await session.flush()
        lead = await make_new_team_roles(session, team.id)
        assert lead is not None
        for person in managers:
            await teams_db.add_membership(session, person, lead)
        row = TodoBoard(name="Plattform", kind="team", team_id=team.id)
        session.add(row)
        await session.flush()
        add_default_columns(session, row.id)
        await session.commit()
        return row.id


async def resolve(maker: async_sessionmaker[AsyncSession], principal: Principal) -> Principal:
    """Resolve ``principal`` as the login does, with the rights of its roles in each team.

    A test that calls a service directly needs it: the rights on a board of a team come
    from the roles in the team (spec 003587).
    """
    async with maker() as session:
        return await teams_db.principal_of(
            session,
            principal.sub,
            permissions=principal.permissions,
            scope=principal.scope_permissions,
        )
