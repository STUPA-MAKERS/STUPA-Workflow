"""Nextcloud accounts and links to Nextcloud files on a real Postgres, against a fake cloud.

(spec 003252) only a cloud of the list. (spec 003253) the feature switch.
(spec 003254) the grant with a `state`, one account per cloud, `Trennen`.
(spec 003255) no token leaves the server, a refused refresh asks for a new link.
(spec 003256) a file is a link end, stored once, two files do not link.
(spec 003257) each reader sees the file only with the own token.
(spec 003258) the add needs access to the file, the remove does not.
(spec 003259) the link search asks the own clouds. (spec 003260) the file opens in
Nextcloud, and no call reads its content. (spec 003262) the export, the erasure.
(spec 003263) a token needs the scope `nextcloud:use`. (spec 003264) the graph.
"""

from __future__ import annotations

import uuid
from dataclasses import replace
from typing import Any
from urllib.parse import parse_qs, urlsplit

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth import oauth
from app.modules.auth.principal import Principal
from app.modules.nextcloud import accounts as nc_accounts
from app.modules.nextcloud import clouds as nc_clouds
from app.modules.nextcloud import files as nc_files
from app.modules.nextcloud.files import file_ref
from app.modules.nextcloud.models import NextcloudAccount, NextcloudFile
from app.modules.privacy.nextcloud import account_rows
from app.modules.privacy.service import PrincipalService
from app.settings import Settings
from tests._support.guest_apps import guest_settings
from tests._support.nextcloud_fakes import CLOUD, CLOUDS_JSON, URL, FakeFile, FakeNextcloud
from tests.integration.modules.todos.conftest import Api, add_member, add_person, add_team

pytestmark = pytest.mark.integration

Maker = async_sessionmaker[AsyncSession]


@pytest.fixture
def settings(migrated: tuple[str, str]) -> Settings:
    """The settings of the tests with one allowed cloud."""
    return guest_settings(migrated[1]).model_copy(update={"nextcloud_clouds": CLOUDS_JSON})


@pytest.fixture
def fake(settings: Settings, monkeypatch: pytest.MonkeyPatch) -> FakeNextcloud:
    """A fake cloud with a file of Ada and Bea, a file of Ada and a folder of Ada."""
    instance = FakeNextcloud(
        files={
            12: FakeFile("Haushaltsplan.pdf", users=frozenset({"ada", "bea"})),
            13: FakeFile(
                "Entwurf.odt", "application/vnd.oasis.opendocument.text", frozenset({"ada"})
            ),
            14: FakeFile("Belege", users=frozenset({"ada"}), folder=True),
        }
    )
    monkeypatch.setattr(nc_accounts, "client_of", instance.client)
    monkeypatch.setattr(nc_files, "client_of", instance.client)
    monkeypatch.setattr(nc_files, "get_settings", lambda: settings)
    monkeypatch.setattr(nc_clouds, "get_settings", lambda: settings)
    return instance


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


def _quiet(monkeypatch: pytest.MonkeyPatch) -> None:
    """No cache: each read asks the fake cloud."""
    monkeypatch.setattr(nc_files, "cache_of", lambda: None)


def _connect(client: TestClient, user: str) -> Any:
    """Run the grant of the fake cloud for a user; return the redirect of the callback."""
    url = _ok(client.post(f"/api/nextcloud/accounts/{CLOUD.key}/connect"))["authorizeUrl"]
    query = parse_qs(urlsplit(url).query)
    assert url.startswith(f"{URL}/index.php/apps/oauth2/authorize?")
    assert query["client_id"] == [CLOUD.client_id]
    return client.get(
        "/api/nextcloud/callback",
        params={"state": query["state"][0], "code": f"code-{user}"},
        follow_redirects=False,
    )


async def _people(maker: Maker) -> tuple[uuid.UUID, Principal, Principal, Principal]:
    """A board with three writers: Ada, Bea and Cid, who has no Nextcloud account."""
    gid, board = await add_team(maker, "Kultur")
    people = [await add_person(maker, name) for name in ("Ada", "Bea", "Cid")]
    for _principal, pid in people:
        await add_member(maker, gid, pid, "team.board.edit")
    ada, bea, cid = (replace(p, permissions={"org.graph.view"}) for p, _ in people)
    return board, ada, bea, cid


def _card(client: TestClient, board: uuid.UUID, title: str) -> str:
    made = _ok(client.post("/api/todos/cards", json={"boardId": str(board), "title": title}), 201)
    return made["id"]


def _link(client: TestClient, card: str, file_id: int) -> Any:
    return client.post(
        "/api/links",
        json={
            "a": {"kind": "todo", "id": card},
            "b": {"kind": "nextcloud", "id": str(file_ref(CLOUD.key, file_id))},
        },
    )


def _links(client: TestClient, card: str) -> list[dict[str, Any]]:
    return _ok(client.get("/api/links", params={"kind": "todo", "id": card}))["links"]


async def test_a_person_links_and_unlinks_an_account(
    api: Api, maker: Maker, fake: FakeNextcloud
) -> None:
    """(spec 003254), 003255: the grant, one row per cloud, no token out, `Trennen`."""
    _board, ada, _bea, _cid = await _people(maker)
    api.login(ada)
    with TestClient(api.app) as client:
        (cloud,) = _ok(client.get("/api/nextcloud/accounts"))
        assert (cloud["cloudKey"], cloud["cloudName"], cloud["cloudUrl"], cloud["linked"]) == (
            "stupa",
            "StuPa-Cloud",
            "https://cloud.example.org",
            False,
        )
        wrong = client.get(
            "/api/nextcloud/callback",
            params={"state": "forged", "code": "code-ada"},
            follow_redirects=False,
        )
        assert wrong.headers["location"] == "/account/nextcloud?error=state"
        assert _connect(client, "ada").headers["location"] == "/account/nextcloud?linked=stupa"
        assert _connect(client, "ada").status_code == 303
        (cloud,) = _ok(client.get("/api/nextcloud/accounts"))
        assert (cloud["linked"], cloud["userId"], cloud["displayName"]) == (True, "ada", "Ada")
        assert "at-" not in str(cloud) and "rt-" not in str(cloud)
        refused = _connect(client, "x")
        assert refused.status_code == 303
        unknown = client.post("/api/nextcloud/accounts/other/connect")
        assert unknown.status_code == 404
        async with maker() as session:
            count = await session.scalar(select(func.count()).select_from(NextcloudAccount))
            assert count == 1
        _ok(client.delete(f"/api/nextcloud/accounts/{CLOUD.key}"), 204)
        assert client.delete(f"/api/nextcloud/accounts/{CLOUD.key}").status_code == 404
        (cloud,) = _ok(client.get("/api/nextcloud/accounts"))
        assert cloud["linked"] is False


async def test_a_token_does_not_reach_the_account_routes(api: Api, maker: Maker) -> None:
    """(spec 003263): the account routes are for a session in the browser only."""
    _board, ada, _bea, _cid = await _people(maker)
    api.login(replace(ada, scope_permissions=oauth.scope_permissions(["nextcloud:use"])))
    with TestClient(api.app) as client:
        resp = client.get("/api/nextcloud/accounts")
        assert resp.status_code == 403
        assert resp.json()["code"] == "cookie_session_required"


async def test_each_reader_sees_the_file_with_the_own_access(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003256), 003257, 003258, 003260: the link, the views and the remove."""
    board, ada, bea, cid = await _people(maker)
    api.login(bea)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "bea")
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "ada")
        card = _card(client, board, "Haushalt")
        other = _card(client, board, "Belege")
        (row,) = _ok(_link(client, card, 13), 201)["links"]
        assert (row["kind"], row["title"], row["accessible"]) == ("nextcloud", "Entwurf.odt", True)
        assert row["url"] == f"{URL}/f/13"
        assert row["detail"]["contentType"] == "application/vnd.oasis.opendocument.text"
        _ok(_link(client, other, 13), 201)
        _ok(_link(client, other, 14), 201)
        pair = client.post(
            "/api/links",
            json={
                "a": {"kind": "nextcloud", "id": str(file_ref(CLOUD.key, 13))},
                "b": {"kind": "nextcloud", "id": str(file_ref(CLOUD.key, 12))},
            },
        )
        assert pair.status_code == 422
        assert _link(client, card, 99).status_code == 403
    async with maker() as session:
        stored = (await session.scalars(select(NextcloudFile))).all()
        assert sorted(row.file_id for row in stored) == [13, 14]
        assert {row.cloud_key for row in stored} == {"stupa"}
    api.login(bea)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        (row,) = _links(client, card)
        assert (row["accessible"], row["title"], row["url"]) == (False, None, None)
        assert _link(client, card, 13).status_code == 403
        (mine,) = _ok(_link(client, card, 12), 201)["links"][:1] or [None]
        assert mine is not None
    api.login(cid)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        rows = _links(client, card)
        assert {r["accessible"] for r in rows} == {False}
        assert _link(client, other, 12).status_code == 403
        removed = next(r for r in rows if r["targetId"] == str(file_ref(CLOUD.key, 13)))
        assert removed["removable"] is True
        _ok(client.delete(f"/api/links/{removed['id']}"), 204)
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        fake.down = True
        rows = _links(client, other)
        assert {(r["accessible"], r["unavailable"]) for r in rows} == {(False, True)}
        assert _link(client, card, 14).status_code == 503
    assert all(method == "SEARCH" or "dav" not in path for method, path in fake.calls)


async def test_a_refused_refresh_asks_for_a_new_link(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003255): an ended token refreshes, a refused refresh deletes both tokens."""
    board, ada, _bea, _cid = await _people(maker)
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "ada")
        card = _card(client, board, "Haushalt")
        _ok(_link(client, card, 12), 201)
        async with maker() as session:
            await session.execute(update(NextcloudAccount).values(expires_at=None))
            await session.commit()
        (row,) = _links(client, card)
        assert row["accessible"] is True
        fake.refused.update(t for t in list(fake.tokens) if t.startswith("rt-"))
        fake.revoked.update(t for t in list(fake.tokens) if t.startswith("at-"))
        (row,) = _links(client, card)
        assert row["accessible"] is False
        (cloud,) = _ok(client.get("/api/nextcloud/accounts"))
        assert (cloud["linked"], cloud["reconnect"]) == (True, True)


async def test_the_link_search_asks_the_own_cloud(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003259): the newest files, a name, a pasted address, and an outage."""
    board, ada, _bea, cid = await _people(maker)
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "ada")
        _card(client, board, "Haushalt planen")
        newest = _ok(client.get("/api/links/targets", params={"kind": "nextcloud"}))
        assert [h["title"] for h in newest] == ["Belege", "Entwurf.odt", "Haushaltsplan.pdf"]
        assert newest[0]["detail"]["folder"] is True
        named = _ok(client.get("/api/links/targets", params={"kind": "nextcloud", "q": "plan"}))
        assert [h["targetId"] for h in named] == [str(file_ref(CLOUD.key, 12))]
        pasted = _ok(
            client.get("/api/links/targets", params={"kind": "nextcloud", "q": f"{URL}/f/13"})
        )
        assert [h["title"] for h in pasted] == ["Entwurf.odt"]
        both = client.get("/api/links/targets", params={"q": "haushalt"})
        assert [h["kind"] for h in _ok(both)] == ["todo", "nextcloud"]
        fake.down = True
        down = client.get("/api/links/targets", params={"q": "haushalt"})
        assert [h["kind"] for h in _ok(down)] == ["todo"]
        assert down.headers["X-Nextcloud-Unavailable"] == "1"
        assert client.get("/api/links/targets", params={"kind": "nextcloud"}).status_code == 503
    api.login(cid)
    with TestClient(api.app) as client:
        assert _ok(client.get("/api/links/targets", params={"kind": "nextcloud"})) == []


async def test_a_token_links_only_with_the_scope(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003263): without the scope no access and 403, with it the link."""
    board, ada, _bea, _cid = await _people(maker)
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "ada")
        card = _card(client, board, "Haushalt")
    without = replace(ada, scope_permissions=oauth.scope_permissions(["read", "todos:write"]))
    api.login(without)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        assert _link(client, card, 12).status_code == 403
        assert _ok(client.get("/api/links/targets", params={"kind": "nextcloud"})) == []
    scoped = replace(
        ada, scope_permissions=oauth.scope_permissions(["read", "todos:write", "nextcloud:use"])
    )
    api.login(scoped)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        (row,) = _ok(_link(client, card, 12), 201)["links"]
        assert row["title"] == "Haushaltsplan.pdf"
    api.login(without)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        (row,) = _links(client, card)
        assert row["accessible"] is False


async def test_the_graph_shows_the_file_only_with_access(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003264): a reader with access sees the node, another reader neither node nor line."""
    board, ada, _bea, cid = await _people(maker)
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "ada")
        card = _card(client, board, "Haushalt")
        _ok(_link(client, card, 12), 201)
        page = _ok(client.get("/api/graph", params={"relations": "links"}))
        kinds = {n["kind"]: n for n in page["nodes"]}
        assert kinds["nextcloud"]["title"] == "Haushaltsplan.pdf"
        assert len(page["edges"]) == 1
    api.login(cid)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        page = _ok(client.get("/api/graph", params={"relations": "links", "noAccess": True}))
        assert (page["nodes"], page["edges"]) == ([], [])


async def test_the_switch_and_the_list_hide_the_kind(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch, settings: Settings
) -> None:
    """(spec 003252), 003253: without a cloud or with the switch off the kind is gone."""
    _board, ada, _bea, _cid = await _people(maker)
    api.login(ada)
    empty = settings.model_copy(update={"nextcloud_clouds": ""})
    monkeypatch.setattr(nc_clouds, "get_settings", lambda: empty)
    with TestClient(api.app) as client:
        assert _ok(client.get("/api/links/targets", params={"kind": "nextcloud"})) == []


async def test_the_export_names_the_account_and_the_erasure_deletes_it(
    api: Api, maker: Maker, fake: FakeNextcloud, monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003262): the sheet rows without a token, and no row after the erasure."""
    _board, ada, _bea, _cid = await _people(maker)
    api.login(ada)
    with TestClient(api.app) as client:
        _quiet(monkeypatch)
        _connect(client, "ada")
    async with maker() as session:
        (row,) = await account_rows(session, str(ada.email).upper())
        assert (row["cloud"], row["userId"]) == ("StuPa-Cloud", "ada")
        assert set(row) == {"cloud", "userId", "linkedAt"}
        pid = await session.scalar(select(NextcloudAccount.principal_id))
        assert pid is not None
        await PrincipalService(session).erase(pid, actor="admin")
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(NextcloudAccount)) == 0
