"""Shared fixtures of the API integration tests (real Postgres).

Each test starts without principals and without site-config versions: the fixtures
clear the principal tables (``clear_privacy_tables``) and the site-config versions
before and after. A ``conftest.py`` imports the fixtures it needs from here.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator, Iterator
from dataclasses import dataclass

import pytest
from fastapi import FastAPI
from sqlalchemy import Engine, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.deps import get_current_principal
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.settings import Settings
from tests._support.guest_apps import build_api, guest_settings
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.teams_db import add_membership, logged_in, root_role
from tests.integration.conftest import clear_privacy_tables


def _clear(eng: Engine) -> None:
    clear_privacy_tables(eng)
    with eng.begin() as conn:
        conn.execute(text("DELETE FROM site_config_version"))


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

    def login(self, principal: Principal | None) -> None:
        """Sign in as ``principal``; its memberships come from the database per request."""
        self.app.dependency_overrides[get_current_principal] = (
            (lambda: None) if principal is None else logged_in(principal)
        )


@pytest.fixture
def api(
    migrated: tuple[str, str],
    settings: Settings,
    maker: async_sessionmaker[AsyncSession],
    monkeypatch: pytest.MonkeyPatch,
) -> Api:
    app = build_api(migrated[1], settings, monkeypatch)
    app.dependency_overrides[get_current_principal] = lambda: None
    return Api(app=app)


async def add_principal(
    maker: async_sessionmaker[AsyncSession],
    *,
    sub: str | None = None,
    email: str | None = None,
    name: str | None = None,
    role: str | None = None,
    groups: list[str] | None = None,
    active: bool = True,
) -> uuid.UUID:
    """Insert an account, optionally with a role of the root team (``admin``, ``member``)."""
    tag = uuid.uuid4().hex[:8]
    async with maker() as session:
        row = PrincipalRow(
            sub=sub or f"sub-{tag}",
            email=email if email is not None else f"{tag}@example.org",
            display_name=name,
            oidc_groups=groups,
            active=active,
        )
        session.add(row)
        await session.flush()
        if role is not None:
            await add_membership(session, row.id, await root_role(session, role))
        await session.commit()
        return row.id


ADMIN = Principal(
    sub="admin-sub",
    email="admin@example.org",
    roles=["admin"],
    permissions=set(ROOT_TEAM_PERMISSIONS),
)
