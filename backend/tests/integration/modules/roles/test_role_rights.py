"""Integration: who edits, reads and reverts the roles of a team (real Postgres).

* Only `org.admin.role.manage` acts on a role of the root team and gives an organisation
  permission; `team.role.manage` acts in each other team (owner decision 2026-12-18).
* A write to a role or a membership of an archived team answers 409 (spec 003568).
* `org.admin.team.manage` and the reader of an archived team read the roles and their
  holders (specs 003574, 003568).
* A role of the root team that a guard names by its key is not deleted (specs 003544,
  003707).
* The revert of a membership change follows the own-account rule and needs an active
  account (spec 003548).
* A revert gives a substitute membership its list back, and the own list follows the
  own-account rule (specs 003563, 003548).
* A membership write locks the row of its role (specs 003505, 003550).
* `/auth/me` gives the union of the permissions of each role of a team (spec 003542).
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import event, func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.audit.models import AuditEntry
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.flow.models import FlowVersion, State, Transition
from app.modules.roles.schemas import MembershipCreate
from app.modules.roles.service import RoleService
from app.modules.teams.holders import local_today, root_team_id
from app.modules.teams.members import ensure_meeting_team
from app.modules.teams.models import Membership, MembershipRepresents, Team
from tests._support.teams_db import (
    add_meeting_team,
    add_member,
    add_membership,
    add_substitute,
    team_role,
)
from tests.integration.app_support import ADMIN, Api, add_principal

pytestmark = pytest.mark.integration


async def _team(maker: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with maker() as session:
        row = await add_meeting_team(session, name="Rechte")
        await session.flush()
        await ensure_meeting_team(session, row.id, row.name)
        await session.commit()
        return row.id


async def _root(maker: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with maker() as session:
        root = await root_team_id(session)
    assert root is not None
    return root


def _role(client: TestClient, team_id: uuid.UUID, key: str, **body: object) -> str:
    res = client.post(f"/api/teams/{team_id}/roles", json={"key": key, **body})
    assert res.status_code == 201, res.text
    return str(res.json()["id"])


def _grant(client: TestClient, role_id: str, person: uuid.UUID, start: date) -> dict[str, str]:
    res = client.post(
        f"/api/roles/{role_id}/memberships",
        json={"principalId": str(person), "validFrom": start.isoformat(), "validUntil": None},
    )
    assert res.status_code == 201, res.text
    return res.json()


async def _entry(maker: async_sessionmaker[AsyncSession], membership: str, change: str) -> int:
    async with maker() as session:
        rows = await session.scalars(
            select(AuditEntry).where(
                AuditEntry.target_type == "team_membership", AuditEntry.target_id == membership
            )
        )
        return next(e.id for e in rows.all() if (e.data or {}).get("change") == change)


async def test_team_role_manage_does_not_act_on_the_root_team(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """`team.role.manage` of a root role edits the roles of each team but the root team."""
    team, root = await _team(maker), await _root(maker)
    ada = await add_principal(maker, name="Ada")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        plain = _role(client, root, "helfer", source="manual", permissions=["team.view"])
    api.login(Principal(sub="lead-sub", permissions={"team.role.manage", "team.view"}))
    with TestClient(api.app) as client:
        made = client.post(f"/api/teams/{team}/roles", json={"key": "neu"})
        in_root = client.post(f"/api/teams/{root}/roles", json={"key": "eigen", "source": "manual"})
        with_org = client.post(
            f"/api/teams/{root}/roles",
            json={"key": "mehr", "source": "manual", "permissions": ["org.admin.role.manage"]},
        )
        changed = client.patch(
            f"/api/roles/{plain}", json={"permissions": ["team.view", "org.audit.view"]}
        )
        deleted = client.delete(f"/api/roles/{plain}")
        granted = client.post(
            f"/api/roles/{plain}/memberships",
            json={"principalId": str(ada), "validFrom": local_today().isoformat()},
        )
    assert made.status_code == 201, made.text
    assert in_root.status_code == 403, in_root.text
    assert with_org.status_code == 403, with_org.text
    assert changed.status_code == 403, changed.text
    assert deleted.status_code == 403, deleted.text
    assert granted.status_code == 403, granted.text


async def test_an_archived_team_takes_no_role_write(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003568): the roles and the memberships of an archived team do not change."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "kasse", permissions=["team.view"])
        spare = _role(client, team, "leer")
        membership = _grant(client, role, ada, local_today() - timedelta(days=5))
        async with maker() as session:
            await session.execute(
                update(Team).where(Team.id == team).values(archived_at=datetime.now(UTC))
            )
            await session.commit()
        answers = [
            client.patch(f"/api/roles/{role}", json={"permissions": []}),
            client.delete(f"/api/roles/{spare}"),
            client.patch(
                f"/api/memberships/{membership['id']}",
                json={"validUntil": (local_today() + timedelta(days=9)).isoformat()},
            ),
            client.post(
                f"/api/roles/{role}/memberships",
                json={"principalId": str(ada), "validFrom": local_today().isoformat()},
            ),
        ]
    for answer in answers:
        assert answer.status_code == 409, answer.text
        assert answer.json()["code"] == "team_archived"


async def test_team_manage_and_the_archive_reader_read_the_roles(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(specs 003574, 003568): the roles and the holders read as the team reads."""
    team = await _team(maker)
    ada = await add_principal(maker, sub="ada-reads", name="Ada")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "mitglied", permissions=["team.view"])
        _grant(client, role, ada, local_today() - timedelta(days=30))
    api.login(Principal(sub="teams-sub", permissions={"org.admin.team.manage"}))
    with TestClient(api.app) as client:
        one = client.get(f"/api/roles/{role}")
        holders = client.get(f"/api/roles/{role}/holders")
        listed = client.get("/api/roles", params={"teamId": str(team)})
    assert one.status_code == 200, one.text
    assert holders.status_code == 200, holders.text
    assert role in {r["id"] for r in listed.json()}
    api.login(ADMIN)
    with TestClient(api.app) as client:
        assert client.post(f"/api/teams/{team}/archive").status_code in {200, 204}
    api.login(Principal(sub="ada-reads"))
    with TestClient(api.app) as client:
        after = client.get(f"/api/roles/{role}")
        after_holders = client.get(f"/api/roles/{role}/holders")
    api.login(Principal(sub="nobody-sub"))
    with TestClient(api.app) as client:
        stranger = client.get(f"/api/roles/{role}")
    assert after.status_code == 200, after.text
    assert after_holders.status_code == 200, after_holders.text
    assert stranger.status_code == 404, stranger.text


async def test_a_root_role_named_by_its_key_is_not_deleted(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(specs 003544, 003707): a guard names a role of the root team by its key."""
    root = await _root(maker)
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, root, "pruefung", source="manual")
        async with maker() as session:
            flow = FlowVersion(version=9100, active=True)
            session.add(flow)
            await session.flush()
            state = State(flow_version_id=flow.id, key="s")
            session.add(state)
            await session.flush()
            session.add(
                Transition(
                    flow_version_id=flow.id,
                    from_state_id=state.id,
                    to_state_id=state.id,
                    guard={"or": [{"roleIs": "pruefung"}]},
                )
            )
            await session.commit()
        refused = client.delete(f"/api/roles/{role}")
        async with maker() as session:
            await session.delete(await session.get(FlowVersion, flow.id))
            await session.commit()
        gone = client.delete(f"/api/roles/{role}")
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "role_in_use"
    assert gone.status_code == 204, gone.text


async def test_the_revert_follows_the_rules_of_an_add(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003548): no own membership by `org.admin.office.assign`, no inactive account."""
    team = await _team(maker)
    office = await add_principal(maker, sub="office-self", name="Olga")
    bo = await add_principal(maker, name="Bo")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "kasse", permissions=["team.view"])
        own = _grant(client, role, office, local_today() - timedelta(days=5))
        other = _grant(client, role, bo, local_today() - timedelta(days=5))
        assert client.delete(f"/api/memberships/{own['id']}").status_code == 204
        assert client.delete(f"/api/memberships/{other['id']}").status_code == 204
    own_entry = await _entry(maker, own["id"], "ended")
    other_entry = await _entry(maker, other["id"], "ended")
    async with maker() as session:
        await session.execute(
            update(PrincipalRow).where(PrincipalRow.id == bo).values(active=False)
        )
        await session.commit()
    api.login(
        Principal(sub="office-self", permissions={"org.admin.office.assign", "org.audit.revert"})
    )
    with TestClient(api.app) as client:
        mine = client.post(f"/api/admin/audit/{own_entry}/revert")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        inactive = client.post(f"/api/admin/audit/{other_entry}/revert")
    assert mine.status_code == 403, mine.text
    assert inactive.status_code == 422, inactive.text


async def test_a_membership_write_locks_the_role(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(specs 003505, 003550): the limit and the overlap are checked under a row lock."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    async with maker() as session:
        role_id = await team_role(session, team, "vorsitz", holder_limit=1)
        await session.commit()
    seen: list[str] = []
    async with maker() as session:
        engine = session.bind.sync_engine  # type: ignore[union-attr]

        def _note(_conn: object, _cursor: object, statement: str, *_rest: object) -> None:
            seen.append(statement)

        event.listen(engine, "before_cursor_execute", _note)
        try:
            await RoleService(session).add_membership(
                ADMIN,
                role_id,
                MembershipCreate.model_validate(
                    {"principalId": str(ada), "validFrom": local_today().isoformat()}
                ),
            )
        finally:
            event.remove(engine, "before_cursor_execute", _note)
        await session.rollback()
    locks = [s for s in seen if "FOR UPDATE" in s and "team_role" in s]
    first_write = next(i for i, s in enumerate(seen) if s.startswith("INSERT INTO team_membership"))
    assert locks, seen
    assert seen.index(locks[0]) < first_write


async def test_me_gives_the_union_of_the_roles_of_a_team(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003542): two roles in one team give the permissions of both."""
    team = await _team(maker)
    ada = await add_principal(maker, sub="ada-union", name="Ada")
    async with maker() as session:
        one = await team_role(session, team, "eins", ("team.view", "team.board.view"))
        two = await team_role(session, team, "zwei", ("team.info.edit",))
        await add_membership(session, ada, one)
        await add_membership(session, ada, two)
        await session.commit()
    api.login(Principal(sub="ada-union"))
    with TestClient(api.app) as client:
        me = client.get("/api/auth/me")
    assert me.status_code == 200, me.text
    held = set(me.json()["team_permissions"][str(team)])
    assert {"team.view", "team.board.view", "team.info.edit"} <= held


async def test_a_revert_gives_the_represented_list_back(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003563): without the list the substitute would represent each member."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    max_ = await add_principal(maker, name="Max")
    mia = await add_principal(maker, name="Mia")
    async with maker() as session:
        seat = await add_member(session, team, max_)
        await add_member(session, team, mia)
        substitute = await add_substitute(session, team, ada, [max_])
        await session.execute(
            update(Membership).where(Membership.id == substitute).values(valid_from=local_today())
        )
        await session.commit()
    api.login(ADMIN)
    with TestClient(api.app) as client:
        assert client.delete(f"/api/memberships/{substitute}").status_code == 204
        entry = await _entry(maker, str(substitute), "deleted")
        back = client.post(f"/api/admin/audit/{entry}/revert")
        assert back.status_code == 200, back.text
        async with maker() as session:
            listed = await session.scalars(
                select(MembershipRepresents.principal_id).where(
                    MembershipRepresents.membership_id == substitute
                )
            )
            assert listed.all() == [max_]

        assert client.delete(f"/api/memberships/{substitute}").status_code == 204
        assert client.delete(f"/api/memberships/{seat}").status_code == 204
        async with maker() as session:
            last = await session.scalar(
                select(func.max(AuditEntry.id)).where(AuditEntry.target_id == str(substitute))
            )
        refused = client.post(f"/api/admin/audit/{last}/revert")
    assert refused.status_code == 409, refused.text
    assert refused.json()["code"] == "stale_revert"


async def test_office_assign_does_not_set_the_own_represented_list(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003548): an emptied own list would represent each voting member."""
    team = await _team(maker)
    sub = f"olga-{uuid.uuid4().hex[:8]}"
    olga = await add_principal(maker, sub=sub, name="Olga")
    max_ = await add_principal(maker, name="Max")
    async with maker() as session:
        await add_member(session, team, max_)
        own = await add_substitute(session, team, olga, [max_])
        await session.commit()
    api.login(Principal(sub=sub, account_id=olga, permissions={"org.admin.office.assign"}))
    with TestClient(api.app) as client:
        res = client.put(f"/api/memberships/{own}/represents", json={"principalIds": []})
    assert res.status_code == 403, res.text
