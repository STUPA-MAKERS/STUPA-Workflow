"""Integration: the rules of the roles of the organisation (real Postgres).

(spec 003547): only ``org.admin.role.manage`` assigns a role with a sensitive permission.
(spec 003909): only the persons who manage or assign roles see the permissions and the
holders of a role of the root team.
(spec 003916): the last person who manages the roles stays.
"""

from __future__ import annotations

import uuid
from collections.abc import Callable

import pytest
from fastapi.testclient import TestClient
from httpx import Response
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.admin.principal_revoke import PrincipalRevokeService
from app.modules.admin.schemas import PrincipalRevokeIn
from app.modules.auth.membership_sync import sync_principal_memberships
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.privacy.service import PrincipalService
from app.modules.teams.holders import local_today, permission_holder_ids, root_team_id
from app.modules.teams.models import Membership, OidcMapping, Role, RolePermission
from app.shared.errors import ConflictError
from tests.integration.app_support import ADMIN, Api, add_principal

pytestmark = pytest.mark.integration

MANAGE = "org.admin.role.manage"
OFFICES = Principal(sub="office-sub", permissions={"org.admin.office.assign"})


async def _root(maker: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with maker() as session:
        root = await root_team_id(session)
    assert root is not None
    return root


async def _manager_role(
    maker: async_sessionmaker[AsyncSession], source: str = "manual"
) -> uuid.UUID:
    """Make a role of the root team that holds ``org.admin.role.manage``."""
    root = await _root(maker)
    async with maker() as session:
        role = Role(
            team_id=root, key=f"verwaltung-{uuid.uuid4().hex[:6]}", name_i18n={}, source=source
        )
        session.add(role)
        await session.flush()
        session.add(RolePermission(role_id=role.id, permission=MANAGE))
        await session.commit()
        return role.id


async def _holder(
    maker: async_sessionmaker[AsyncSession], role_id: uuid.UUID, name: str
) -> tuple[uuid.UUID, uuid.UUID]:
    """Give the role to a new account. Return the account and the membership."""
    person = await add_principal(maker, name=name)
    async with maker() as session:
        row = Membership(
            principal_id=person, role_id=role_id, valid_from=local_today(), source="manual"
        )
        session.add(row)
        await session.commit()
        return person, row.id


async def _managers(maker: async_sessionmaker[AsyncSession]) -> set[uuid.UUID]:
    async with maker() as session:
        return await permission_holder_ids(session, MANAGE)


@pytest.mark.parametrize(
    "permission",
    [
        "org.admin.site.manage",
        "org.backup.manage",
        "org.audit.revert",
        "org.privacy.export",
        "org.privacy.erase",
    ],
)
async def test_only_role_manage_assigns_a_sensitive_role(
    api: Api, maker: async_sessionmaker[AsyncSession], permission: str
) -> None:
    root = await _root(maker)
    person = await add_principal(maker, name="Ada")
    body = {"principalId": str(person), "validFrom": local_today().isoformat()}
    api.login(ADMIN)
    with TestClient(api.app) as client:
        made = client.post(
            f"/api/teams/{root}/roles",
            json={"key": f"heikel-{uuid.uuid4().hex[:6]}", "permissions": [permission]},
        )
        role = made.json()["id"]
    api.login(OFFICES)
    with TestClient(api.app) as client:
        refused = client.post(f"/api/roles/{role}/memberships", json=body)
    api.login(ADMIN)
    with TestClient(api.app) as client:
        given = client.post(f"/api/roles/{role}/memberships", json=body)
    assert refused.status_code == 403, refused.text
    assert given.status_code == 201, given.text
    api.login(OFFICES)
    with TestClient(api.app) as client:
        removed = client.delete(f"/api/memberships/{given.json()['id']}")
    assert removed.status_code == 403, removed.text


async def test_a_plain_account_reads_only_the_names_of_the_root_roles(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    root = await _root(maker)
    async with maker() as session:
        admin = await session.scalar(
            select(Role.id).where(Role.team_id == root, Role.key == "admin")
        )

    def reads(principal: Principal) -> tuple[Response, Response, Response, Response]:
        api.login(principal)
        with TestClient(api.app) as client:
            return (
                client.get("/api/roles", params={"teamId": str(root)}),
                client.get(f"/api/roles/{admin}"),
                client.get(f"/api/roles/{admin}/holders"),
                client.get(f"/api/teams/{root}/members"),
            )

    plain = Principal(sub="plain-sub", team_permissions={root: frozenset({"team.view"})})
    listed, one, holders, members = reads(plain)
    assert {r["key"] for r in listed.json()} >= {"admin", "member"}
    assert {r["permissions"] for r in [*listed.json(), one.json()]} == {None}
    assert (holders.status_code, members.status_code) == (404, 404)

    in_team = Principal(
        sub="lead-sub", team_permissions={root: frozenset({"team.view", "team.role.manage"})}
    )
    assert reads(in_team)[2].status_code == 404

    offices = Principal(
        sub="office-sub",
        permissions={"org.admin.office.assign"},
        team_permissions={root: frozenset({"team.view"})},
    )
    listed, one, holders, members = reads(offices)
    assert MANAGE in one.json()["permissions"]
    assert all(r["permissions"] is not None for r in listed.json())
    assert (holders.status_code, members.status_code) == (200, 200)


async def test_the_last_manager_of_the_roles_stays(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    role = await _manager_role(maker)
    ada, membership = await _holder(maker, role, "Ada")
    assert await _managers(maker) == {ada}
    yesterday = {"validFrom": "2020-01-01", "validUntil": "2020-01-02"}
    requests: tuple[Callable[[TestClient], Response], ...] = (
        lambda c: c.delete(f"/api/memberships/{membership}"),
        lambda c: c.patch(f"/api/memberships/{membership}", json=yesterday),
        lambda c: c.patch(f"/api/roles/{role}", json={"permissions": []}),
        lambda c: c.patch(f"/api/admin/principals/{ada}", json={"active": False}),
    )
    api.login(ADMIN)
    with TestClient(api.app) as client:
        for request in requests:
            answer = request(client)
            assert answer.status_code == 409, answer.text
            assert answer.json()["code"] == "last_role_admin"
    async with maker() as session:
        with pytest.raises(ConflictError) as erased:
            await PrincipalService(session).erase(ada, actor="admin-sub")
    assert erased.value.code == "last_role_admin"
    assert await _managers(maker) == {ada}

    await _holder(maker, role, "Bea")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        assert client.delete(f"/api/memberships/{membership}").status_code == 204


async def test_the_last_manager_from_an_oidc_group_stays(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    role = await _manager_role(maker, "oidc")
    ada = await add_principal(maker, name="Ada", groups=["leitung"])
    async with maker() as session:
        mapping = OidcMapping(oidc_group="leitung", role_id=role)
        session.add(mapping)
        await session.flush()
        row = await session.get(PrincipalRow, ada)
        assert row is not None
        await sync_principal_memberships(session, row)
        await session.commit()
        mapping_id = mapping.id
    assert await _managers(maker) == {ada}
    api.login(ADMIN)
    with TestClient(api.app) as client:
        deleted = client.delete(f"/api/admin/oidc-mappings/{mapping_id}")
    assert deleted.status_code == 409, deleted.text
    async with maker() as session:
        with pytest.raises(ConflictError) as revoked:
            await PrincipalRevokeService(session).revoke(
                ada, PrincipalRevokeIn(deactivate=False), actor="admin-sub"
            )
    assert revoked.value.code == "last_role_admin"
    assert await _managers(maker) == {ada}
