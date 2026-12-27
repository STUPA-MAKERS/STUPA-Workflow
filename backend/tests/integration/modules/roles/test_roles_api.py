"""Integration: roles, memberships and OIDC mappings of the organisation model (real Postgres).

(spec 003505): a role with a holder limit refuses a membership over the limit.
(spec 003517): a role of a team holds team permissions only.
(spec 003518): a person holds a role through a membership with a term.
(spec 003704, 003556): an OIDC mapping gives the role; the sync ends a membership with a date.
(spec 003706): the holder query answers the holders of a date.
(spec 003539): a role with memberships cannot be deleted.
(spec 000158): the revoke ends the memberships with the source oidc.
(spec 003558): the erasure keeps the memberships as history.
(spec 003528): ``org.admin.role.manage`` lists each team that is not archived.
(spec 003563): the sync does not start a substitute membership again that lost its list.
(spec 003551): a membership change by hand is audited and reverts.
(spec 003547): ``team.role.manage`` assigns no role with a voting permission; only
``org.admin.role.manage`` assigns a role with a key of the area ``org.admin.``.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.admin.principal_revoke import PrincipalRevokeService
from app.modules.admin.schemas import PrincipalRevokeIn
from app.modules.audit.models import AuditEntry
from app.modules.auth.membership_sync import sync_principal_memberships
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.privacy.service import PrincipalService
from app.modules.teams.holders import local_today, root_team_id
from app.modules.teams.members import ensure_meeting_team
from app.modules.teams.models import Membership, OidcMapping, Role
from tests._support.teams_db import (
    add_meeting_team,
    add_member,
    add_membership,
    add_substitute,
    principal_of,
    team_role,
)
from tests.integration.app_support import ADMIN, Api, add_principal

pytestmark = pytest.mark.integration


async def _team(maker: async_sessionmaker[AsyncSession]) -> uuid.UUID:
    async with maker() as session:
        row = await add_meeting_team(session, name="Rollenteam")
        await session.flush()
        await ensure_meeting_team(session, row.id, row.name)
        await session.commit()
        return row.id


def _role(client: TestClient, team_id: uuid.UUID, key: str, **body: object) -> str:
    res = client.post(f"/api/teams/{team_id}/roles", json={"key": key, **body})
    assert res.status_code == 201, res.text
    return str(res.json()["id"])


def _grant(
    client: TestClient, role_id: str, person: uuid.UUID, start: date, end: date | None = None
) -> object:
    return client.post(
        f"/api/roles/{role_id}/memberships",
        json={
            "principalId": str(person),
            "validFrom": start.isoformat(),
            "validUntil": None if end is None else end.isoformat(),
        },
    )


async def test_holder_limit_terms_and_holders(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """A role with the limit 1 takes a second holder only after the first term ends."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    bo = await add_principal(maker, name="Bo")
    today = local_today()
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "kasse", name={"de": "Kasse"}, holderLimit=1)
        first = _grant(client, role, ada, today, today + timedelta(days=9))
        assert first.status_code == 201, first.text  # type: ignore[attr-defined]
        full = _grant(client, role, bo, today + timedelta(days=5))
        assert full.status_code == 409  # type: ignore[attr-defined]
        assert full.json()["code"] == "holder_limit_exceeded"  # type: ignore[attr-defined]
        overlap = _grant(client, role, ada, today + timedelta(days=3))
        assert overlap.json()["code"] == "membership_overlap"  # type: ignore[attr-defined]
        later = _grant(client, role, bo, today + timedelta(days=10))
        assert later.status_code == 201, later.text  # type: ignore[attr-defined]

        def holders(day: date) -> set[str]:
            res = client.get(f"/api/roles/{role}/holders", params={"date": day.isoformat()})
            assert res.status_code == 200, res.text
            return {h["principalId"] for h in res.json()}

        assert holders(today) == {str(ada)}
        assert holders(today + timedelta(days=10)) == {str(bo)}
        assert len(client.get(f"/api/roles/{role}/memberships").json()) == 2


async def test_a_team_role_holds_team_permissions_only(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """An organisation permission in a role of a Team team is 422."""
    team = await _team(maker)
    api.login(ADMIN)
    with TestClient(api.app) as client:
        res = client.post(
            f"/api/teams/{team}/roles",
            json={"key": "falsch", "permissions": ["org.admin.user.manage"]},
        )
        assert res.status_code == 422, res.text
        unknown = client.post(
            f"/api/teams/{team}/roles", json={"key": "neu", "permissions": ["no.such"]}
        )
        assert unknown.status_code == 422


async def test_a_role_with_memberships_is_not_deleted(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """The delete of a used role is 409; without memberships it goes."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "protokoll", permissions=["team.protocol.edit"])
        membership = _grant(client, role, ada, local_today())
        assert membership.status_code == 201  # type: ignore[attr-defined]
        refused = client.delete(f"/api/roles/{role}")
        assert refused.status_code == 409
        assert refused.json()["code"] == "role_has_memberships"
        mid = membership.json()["id"]  # type: ignore[attr-defined]
        assert client.delete(f"/api/memberships/{mid}").status_code == 204
        assert client.delete(f"/api/roles/{role}").status_code == 204


async def test_team_roles_assigns_no_voting_role(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """``team.role.manage`` assigns a plain role, but not one with ``team.vote.cast``."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        plain = _role(client, team, "info", permissions=["team.info.edit"])
        voting = _role(client, team, "stimme", permissions=["team.vote.cast"])
    lead = Principal(sub="lead-sub", team_permissions={team: frozenset({"team.role.manage"})})
    api.login(lead)
    with TestClient(api.app) as client:
        assert _grant(client, plain, ada, local_today()).status_code == 201  # type: ignore[attr-defined]
        assert _grant(client, voting, ada, local_today()).status_code == 403  # type: ignore[attr-defined]


async def test_only_role_manage_assigns_a_role_of_the_admin_area(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """Each key of the area ``org.admin.`` guards the role, also the form key (spec 003547)."""
    async with maker() as session:
        root = await root_team_id(session)
    assert root is not None
    ada = await add_principal(maker, name="Ada")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        forms = _role(
            client, root, "formulare", source="manual", permissions=["org.admin.form.manage"]
        )
    offices = Principal(sub="office-sub", permissions={"org.admin.office.assign"})
    api.login(offices)
    with TestClient(api.app) as client:
        assert _grant(client, forms, ada, local_today()).status_code == 403  # type: ignore[attr-defined]
    roles = Principal(sub="roles-sub", permissions={"org.admin.role.manage"})
    api.login(roles)
    with TestClient(api.app) as client:
        assert _grant(client, forms, ada, local_today()).status_code == 201  # type: ignore[attr-defined]


async def test_oidc_mapping_gives_and_ends_the_role(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """The sync starts a membership for a mapped group and ends it with a date."""
    group = f"grp-{uuid.uuid4().hex[:8]}"
    ada = await add_principal(maker, name="Ada", groups=[group])
    async with maker() as session:
        root = await root_team_id(session)
    assert root is not None
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(
            client, root, "finanzen", source="oidc", permissions=["org.finance.booking.manage"]
        )
        res = client.post("/api/admin/oidc-mappings", json={"oidcGroup": group, "roleId": role})
        assert res.status_code == 201, res.text
        assert {m["oidcGroup"] for m in client.get("/api/admin/oidc-mappings").json()} >= {group}
    async with maker() as session:
        row = await session.get(PrincipalRow, ada)
        assert row is not None
        await sync_principal_memberships(session, row)
        await session.commit()
        membership = (
            await session.scalars(select(Membership).where(Membership.principal_id == ada))
        ).one()
        assert (membership.source, membership.valid_until) == ("oidc", None)
        membership.valid_from = local_today() - timedelta(days=30)
        row.oidc_groups = []
        await session.commit()
        await sync_principal_memberships(session, row)
        await session.commit()
        await session.refresh(membership)
        assert membership.valid_until == local_today() - timedelta(days=1)


async def test_one_group_gives_each_of_its_roles(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """One OIDC group maps to several roles, and a mapping has no other field (spec 003704)."""
    tag = uuid.uuid4().hex[:8]
    group = f"g-{tag}"
    person = await add_principal(maker, groups=[group])
    async with maker() as session:
        root = await root_team_id(session)
    assert root is not None
    api.login(ADMIN)
    with TestClient(api.app) as client:
        first = _role(client, root, f"eins-{tag}", source="oidc")
        second = _role(client, root, f"zwei-{tag}", source="oidc")
        made = [
            client.post("/api/admin/oidc-mappings", json={"oidcGroup": group, "roleId": role})
            for role in (first, second)
        ]
        assert [res.status_code for res in made] == [201, 201]
        assert set(made[0].json()) == {"id", "oidcGroup", "roleId", "roleKey", "teamId", "teamName"}
        with_field = client.post(
            "/api/admin/oidc-mappings",
            json={"oidcGroup": f"x-{tag}", "roleId": first, "requiredGroups": ["m"]},
        )
        assert with_field.status_code == 422
        assert (
            client.patch(f"/api/admin/oidc-mappings/{made[0].json()['id']}", json={}).status_code
            == 405
        )
    async with maker() as session:
        held = await session.scalars(
            select(Membership.role_id).where(
                Membership.principal_id == person, Membership.valid_until.is_(None)
            )
        )
        assert {uuid.UUID(first), uuid.UUID(second)} <= set(held.all())


async def test_oidc_membership_of_today_goes_with_its_group(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """A membership with the source oidc that started today goes when its group goes."""
    group = f"grp-{uuid.uuid4().hex[:8]}"
    ada = await add_principal(maker, name="Ada", groups=[group])
    async with maker() as session:
        root = await root_team_id(session)
    assert root is not None
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(
            client, root, "heute", source="oidc", permissions=["org.finance.booking.manage"]
        )
        res = client.post("/api/admin/oidc-mappings", json={"oidcGroup": group, "roleId": role})
        assert res.status_code == 201, res.text
    async with maker() as session:
        row = await session.get(PrincipalRow, ada)
        assert row is not None
        await sync_principal_memberships(session, row)
        await session.commit()
        today = await session.scalars(select(Membership).where(Membership.principal_id == ada))
        assert [m.valid_from for m in today.all()] == [local_today()]
        row.oidc_groups = []
        await session.commit()
        assert await sync_principal_memberships(session, row)
        await session.commit()
        left = await session.scalars(select(Membership).where(Membership.principal_id == ada))
        assert left.all() == []


async def _memberships(
    session: AsyncSession, person: uuid.UUID
) -> dict[str, tuple[str, date | None]]:
    rows = (
        await session.execute(
            select(Role.key, Membership.source, Membership.valid_until)
            .join(Role, Role.id == Membership.role_id)
            .where(Membership.principal_id == person)
        )
    ).tuples()
    return {key: (source, until) for key, source, until in rows}


async def test_revoke_ends_the_oidc_memberships_only(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 000158): the revoke ends the two oidc memberships; the manual one stays."""
    group = f"grp-{uuid.uuid4().hex[:8]}"
    ada = await add_principal(maker, name="Ada", groups=[group])
    team = await _team(maker)
    since = local_today() - timedelta(days=30)
    async with maker() as session:
        for key, source in (("a", "oidc"), ("b", "oidc"), ("c", "manual")):
            role = Role(team_id=team, key=key, name_i18n={}, source=source)
            session.add(role)
            await session.flush()
            if source == "oidc":
                session.add(OidcMapping(oidc_group=group, role_id=role.id))
            session.add(
                Membership(principal_id=ada, role_id=role.id, valid_from=since, source=source)
            )
        await session.commit()
    async with maker() as session:
        out = await PrincipalRevokeService(session).revoke(
            ada, PrincipalRevokeIn(), actor="admin-sub"
        )
    assert out.ended_memberships == 2
    yesterday = local_today() - timedelta(days=1)
    async with maker() as session:
        assert await _memberships(session, ada) == {
            "a": ("oidc", yesterday),
            "b": ("oidc", yesterday),
            "c": ("manual", None),
        }
        row = await session.get(PrincipalRow, ada)
        assert row is not None and row.oidc_groups == []


async def test_erasure_keeps_the_memberships_as_history(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003558): the running membership ends yesterday; the history shows no name."""
    ada = await add_principal(maker, name="Ada Erased")
    team = await _team(maker)
    today = local_today()
    async with maker() as session:
        role = Role(team_id=team, key="kasse", name_i18n={}, source="manual")
        session.add(role)
        await session.flush()
        role_id = role.id
        session.add_all(
            [
                Membership(
                    principal_id=ada,
                    role_id=role_id,
                    valid_from=today - timedelta(days=400),
                    valid_until=today - timedelta(days=200),
                    source="manual",
                ),
                Membership(
                    principal_id=ada,
                    role_id=role_id,
                    valid_from=today - timedelta(days=100),
                    source="manual",
                ),
            ]
        )
        await session.commit()
    async with maker() as session:
        await PrincipalService(session).erase(ada, actor="admin-sub")
    api.login(ADMIN)
    with TestClient(api.app) as client:
        history = client.get(f"/api/roles/{role_id}/memberships").json()
    assert sorted(m["validUntil"] for m in history) == sorted(
        [
            (today - timedelta(days=200)).isoformat(),
            (today - timedelta(days=1)).isoformat(),
        ]
    )
    assert all(m["displayName"] != "Ada Erased" for m in history)


async def test_the_sync_leaves_an_emptied_substitute_membership_ended(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003563): only a person with a new list starts the membership again."""
    group = f"grp-{uuid.uuid4().hex[:8]}"
    ada = await add_principal(maker, name="Ada", groups=[group])
    max_ = await add_principal(maker, name="Max")
    mia = await add_principal(maker, name="Mia")
    team = await _team(maker)
    today = local_today()
    async with maker() as session:
        await add_member(session, team, max_)
        await add_member(session, team, mia)
        old = await add_substitute(session, team, ada, [max_])
        membership = await session.get(Membership, old)
        assert membership is not None
        membership.source = "oidc"
        role = await session.get(Role, membership.role_id)
        assert role is not None
        role.source = "oidc"
        session.add(OidcMapping(oidc_group=group, role_id=role.id))
        await session.commit()
    async with maker() as session:
        await PrincipalService(session).erase(max_, actor="admin-sub")
    async with maker() as session:
        row = await session.get(PrincipalRow, ada)
        assert row is not None
        assert await sync_principal_memberships(session, row) is False
        await session.commit()
        rows = (
            await session.scalars(select(Membership).where(Membership.principal_id == ada))
        ).all()
        assert [(m.valid_until, m.sync_stopped) for m in rows] == [
            (today - timedelta(days=1), True)
        ]
    api.login(ADMIN)
    with TestClient(api.app) as client:
        empty = client.put(f"/api/memberships/{old}/represents", json={"principalIds": []})
        assert empty.status_code == 422, empty.text
        res = client.put(f"/api/memberships/{old}/represents", json={"principalIds": [str(mia)]})
        assert res.status_code == 200, res.text
    body = res.json()
    assert body["id"] != str(old)
    assert (body["source"], body["validFrom"], body["syncStopped"]) == (
        "oidc",
        today.isoformat(),
        False,
    )
    async with maker() as session:
        row = await session.get(PrincipalRow, ada)
        assert row is not None
        assert await sync_principal_memberships(session, row) is False
        marks = await session.scalars(
            select(Membership.sync_stopped).where(Membership.principal_id == ada)
        )
        assert sorted(marks.all()) == [False, False]


async def test_the_roles_area_lists_each_team_that_is_not_archived(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003902): the filter needs no role of a team; an archived team is not in it."""
    team = await _team(maker)
    async with maker() as session:
        gone = await add_meeting_team(session, name="Altes Team")
        gone.archived_at = datetime.now(UTC)
        await session.commit()
        gone_id = gone.id
    with TestClient(api.app) as client:
        api.login(Principal(sub="rollen", permissions={"org.admin.role.manage"}))
        teams = client.get("/api/admin/role-teams").json()
        assert teams[0]["isRoot"] is True
        ids = {t["id"] for t in teams}
        assert str(team) in ids and str(gone_id) not in ids
        assert [t["name"] for t in teams[1:]] == sorted(t["name"] for t in teams[1:])
        api.login(Principal(sub="amt", permissions={"org.admin.office.assign"}))
        assert client.get("/api/admin/role-teams").json() == teams
        api.login(Principal(sub="niemand", permissions={"org.admin.user.manage"}))
        assert client.get("/api/admin/role-teams").status_code == 403


async def test_a_manager_of_team_roles_finds_only_the_teams_that_it_changes(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003902): with ``team.role.manage`` in one team only this team is in the filter."""
    team, other = await _team(maker), await _team(maker)
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "vorsitz")
        api.login(Principal(sub="eins", team_permissions={team: frozenset({"team.role.manage"})}))
        teams = client.get("/api/admin/role-teams").json()
        assert [(t["id"], t["isRoot"]) for t in teams] == [(str(team), False)]
        shown = client.get("/api/roles", params={"teamId": str(team)}).json()
        assert "vorsitz" in {r["key"] for r in shown}
        assert client.get(f"/api/roles/{role}").status_code == 200
        await add_principal(maker, name="Quirin Kandidat")
        hits = client.get(f"/api/roles/{role}/candidates", params={"q": "quirin"}).json()
        assert {h["displayName"] for h in hits} == {"Quirin Kandidat"}
        api.login(
            Principal(sub="woanders", team_permissions={other: frozenset({"team.role.manage"})})
        )
        assert client.get(f"/api/roles/{role}/candidates", params={"q": "qu"}).status_code == 403
        api.login(Principal(sub="alle", permissions={"team.role.manage"}))
        every = client.get("/api/admin/role-teams").json()
        assert {str(team), str(other)} <= {t["id"] for t in every}
        assert not any(t["isRoot"] for t in every)


async def test_the_choices_of_a_substitute_are_the_voting_members_of_the_team(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003549, 003563): the picker lists the voters, the membership names the chosen."""
    team = await _team(maker)
    max_ = await add_principal(maker, name="Max")
    sub = await add_principal(maker, name="Sina")
    async with maker() as session:
        await add_member(session, team, max_)
        seat = await add_substitute(session, team, sub, [max_])
        role = await session.scalar(select(Membership.role_id).where(Membership.id == seat))
        await session.commit()
    api.login(Principal(sub="amt", permissions={"org.admin.office.assign"}))
    with TestClient(api.app) as client:
        assert client.get(f"/api/roles/{role}/voting-members").json() == [
            {"principalId": str(max_), "displayName": "Max"}
        ]
        rows = client.get(f"/api/roles/{role}/memberships").json()
        assert rows[0]["represents"] == [{"principalId": str(max_), "displayName": "Max"}]
        api.login(Principal(sub="rolle", team_permissions={team: frozenset({"team.role.manage"})}))
        assert client.get(f"/api/roles/{role}/voting-members").status_code == 403


async def test_membership_changes_are_audited_and_revert(
    api: Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    """(spec 003551): add, change, remove give three entries; the revert follows the rules."""
    team = await _team(maker)
    ada = await add_principal(maker, name="Ada")
    bo = await add_principal(maker, name="Bo")
    today = local_today()
    api.login(ADMIN)
    with TestClient(api.app) as client:
        role = _role(client, team, "vorsitz", holderLimit=1)
        added = _grant(client, role, ada, today - timedelta(days=10))
        mid = added.json()["id"]  # type: ignore[attr-defined]
        end = (today + timedelta(days=30)).isoformat()
        assert client.patch(f"/api/memberships/{mid}", json={"validUntil": end}).status_code == 200
        assert client.delete(f"/api/memberships/{mid}").status_code == 204
        async with maker() as session:
            entries = (
                await session.scalars(
                    select(AuditEntry)
                    .where(AuditEntry.target_type == "team_membership", AuditEntry.target_id == mid)
                    .order_by(AuditEntry.id)
                )
            ).all()
        assert [e.data["change"] for e in entries] == ["added", "changed", "ended"]
        ended = entries[-1].id
        assert client.post(f"/api/admin/audit/{ended}/revert").status_code == 200
        async with maker() as session:
            row = await session.get(Membership, uuid.UUID(mid))
            assert row is not None and row.valid_until == today + timedelta(days=30)
        assert _grant(client, role, bo, today + timedelta(days=31)).status_code == 201  # type: ignore[attr-defined]
        changed = entries[1].id
        refused = client.post(f"/api/admin/audit/{changed}/revert")
        assert refused.status_code == 409, refused.text
        assert refused.json()["code"] == "holder_limit_exceeded"


async def test_team_view_of_a_root_role_reads_each_team(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """``team.view`` in a root role acts in each team, also beside ``member`` (spec 003538).

    The role ``member`` gives ``team.view`` only in the root team (spec 003540).
    """
    team = await _team(maker)
    async with maker() as session:
        root = await root_team_id(session)
        assert root is not None
        reader = PrincipalRow(sub=f"tv-{uuid.uuid4().hex[:8]}", display_name="Tilda")
        plain = PrincipalRow(sub=f"pl-{uuid.uuid4().hex[:8]}", display_name="Pia")
        session.add_all([reader, plain])
        await session.flush()
        member = await team_role(session, root, "member")
        viewer = await team_role(session, root, f"viewer-{uuid.uuid4().hex[:6]}", ("team.view",))
        for row in (reader, plain):
            await add_membership(session, row.id, member)
        await add_membership(session, reader.id, viewer)
        await session.commit()
    async with maker() as session:
        sees = await principal_of(session, reader.sub)
        not_sees = await principal_of(session, plain.sub)
    assert sees.has("team.view") and sees.has_in(team, "team.view")
    assert not not_sees.has("team.view")
    assert not not_sees.has_in(team, "team.view")
    assert not_sees.has_in(root, "team.view")
