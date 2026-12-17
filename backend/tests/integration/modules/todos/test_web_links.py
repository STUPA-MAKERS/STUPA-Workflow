"""Web links on a real Postgres.

(spec 003390) a web address is a kind of link end, stored once with one title, and two
addresses do not link. (spec 003391) the address check. (spec 003394) the page
"Link-Hosts". (spec 003395) the search takes a pasted address. (spec 003396) each reader
of the other element sees the address. (spec 003397) a host that leaves the list hides its
links. (spec 003399) the graph. (spec 002923) the audit entry names the address.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import replace
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.admin.schemas import LinkHostsSettings
from app.modules.admin.site_config_service import SiteConfigService
from app.modules.audit.models import AuditEntry
from app.modules.auth.principal import Principal
from app.modules.todos.models import TodoCard
from app.modules.web_links.models import LinkedUrl
from tests.integration.modules.todos.conftest import Api, add_member, add_person, add_team

pytestmark = pytest.mark.integration

Maker = async_sessionmaker[AsyncSession]
ADDRESS = "https://Wiki.Example.org/seite?x=1#teil"
NORMAL = "https://wiki.example.org/seite?x=1"


def _ok(resp: Any, status: int = 200) -> Any:
    assert resp.status_code == status, resp.text
    return resp.json() if resp.content else None


async def _hosts(maker: Maker, *hosts: str) -> None:
    async with maker() as session:
        await SiteConfigService(session).put_link_hosts(
            LinkHostsSettings(hosts=list(hosts)), "admin-sub"
        )
        await session.commit()


@pytest.fixture
async def allowed(maker: Maker) -> AsyncIterator[None]:
    """The list allows the subdomains of example.org; an empty list after the test."""
    await _hosts(maker, "*.example.org")
    yield
    await _hosts(maker)


async def _people(maker: Maker) -> tuple[uuid.UUID, Principal, Principal]:
    """A board with a writer and a reader."""
    gid, board = await add_team(maker, "Kultur")
    user, uid = await add_person(maker, "Ada")
    reader, _rid = await add_person(maker, "Bea")
    await add_member(maker, gid, uid, "team.board.edit")
    return (
        board,
        replace(user, permissions={"org.graph.view"}),
        replace(reader, permissions={"org.graph.view", "team.board.view"}),
    )


def _card(client: TestClient, board: uuid.UUID, title: str) -> str:
    made = _ok(client.post("/api/todos/cards", json={"boardId": str(board), "title": title}), 201)
    return made["id"]


def _link(client: TestClient, card: str, url: str, title: str | None = None) -> Any:
    end: dict[str, str] = {"kind": "url", "url": url, **({"title": title} if title else {})}
    return client.post("/api/links", json={"a": {"kind": "todo", "id": card}, "b": end})


async def test_a_card_links_an_address_once_with_one_title(
    api: Api, maker: Maker, allowed: None
) -> None:
    """(spec 003390), 003391, 003395: the search hit, the link, one row and its title."""
    board, user, _reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        first, second = _card(client, board, "Wiki lesen"), _card(client, board, "Wiki pflegen")
        (hit,) = _ok(client.get("/api/links/targets", params={"q": ADDRESS}))
        assert (hit["kind"], hit["title"], hit["detail"]["address"]) == (
            "url",
            "wiki.example.org/seite?x=1",
            NORMAL,
        )
        assert _ok(client.get("/api/links/targets", params={"q": "https://evil.net/"})) == []

        (row,) = _ok(_link(client, first, ADDRESS, "Wiki"), 201)["links"]
        assert (row["kind"], row["title"], row["url"], row["accessible"]) == (
            "url",
            "Wiki",
            NORMAL,
            True,
        )
        assert row["targetId"] == hit["targetId"]
        (again,) = _ok(client.get("/api/links/targets", params={"kind": "url", "q": NORMAL}))
        assert again["title"] == "Wiki"

        _ok(_link(client, second, NORMAL), 201)
        (kept,) = _ok(client.get("/api/links", params={"kind": "todo", "id": first}))["links"]
        assert kept["title"] == "Wiki"
        _ok(client.delete(f"/api/links/{row['id']}"), 204)
        _ok(_link(client, first, NORMAL, "Das Wiki"), 201)
        (renamed,) = _ok(client.get("/api/links", params={"kind": "todo", "id": second}))["links"]
        assert renamed["title"] == "Das Wiki"

        assert _link(client, first, ADDRESS).status_code == 409
        for url, code in (
            ("http://wiki.example.org/", "link_url_invalid"),
            ("https://wiki.example.org:8443/", "link_url_invalid"),
            ("https://example.org/", "link_url_host_not_allowed"),
            ("https://evil.net/", "link_url_host_not_allowed"),
        ):
            refused = _link(client, first, url)
            assert (refused.status_code, refused.json()["code"]) == (422, code)
        pair = client.post(
            "/api/links",
            json={
                "a": {"kind": "url", "url": "https://a.example.org/"},
                "b": {"kind": "url", "url": "https://b.example.org/"},
            },
        )
        assert (pair.status_code, pair.json()["code"]) == (422, "link_url_pair")
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(LinkedUrl)) == 1


async def test_the_last_link_takes_the_row(api: Api, maker: Maker, allowed: None) -> None:
    """(spec 003390): the row goes with its last link, also when the row of the card goes."""
    board, user, _reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        card = _card(client, board, "Wiki lesen")
        (row,) = _ok(_link(client, card, ADDRESS), 201)["links"]
        _ok(client.delete(f"/api/links/{row['id']}"), 204)
        async with maker() as session:
            assert await session.scalar(select(func.count()).select_from(LinkedUrl)) == 0
        _ok(_link(client, card, ADDRESS), 201)
    async with maker() as session:
        await session.execute(delete(TodoCard).where(TodoCard.id == uuid.UUID(card)))
        await session.commit()
    async with maker() as session:
        assert await session.scalar(select(func.count()).select_from(LinkedUrl)) == 0


async def test_a_new_card_takes_an_address_as_link(api: Api, maker: Maker, allowed: None) -> None:
    """(spec 003390), 003391: the new card stores the address with its title."""
    board, user, _reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        made = client.post(
            "/api/todos/cards",
            json={
                "boardId": str(board),
                "title": "Wiki lesen",
                "links": [{"kind": "url", "url": ADDRESS, "title": "Wiki"}],
            },
        )
        card = _ok(made, 201)["id"]
        (row,) = _ok(client.get("/api/links", params={"kind": "todo", "id": card}))["links"]
        assert (row["kind"], row["title"], row["url"]) == ("url", "Wiki", NORMAL)
        refused = client.post(
            "/api/todos/cards",
            json={
                "boardId": str(board),
                "title": "Fremd",
                "links": [{"kind": "url", "url": "https://evil.net/"}],
            },
        )
        assert (refused.status_code, refused.json()["code"]) == (422, "link_url_host_not_allowed")


async def test_each_reader_sees_the_address_and_only_a_writer_changes_it(
    api: Api, maker: Maker, allowed: None
) -> None:
    """(spec 003396): a reader of the card sees it, but cannot add or remove a link."""
    board, user, reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        card = _card(client, board, "Wiki lesen")
        (row,) = _ok(_link(client, card, ADDRESS, "Wiki"), 201)["links"]
    api.login(reader)
    with TestClient(api.app) as client:
        (seen,) = _ok(client.get("/api/links", params={"kind": "todo", "id": card}))["links"]
        assert (seen["title"], seen["url"], seen["removable"]) == ("Wiki", NORMAL, False)
        refused = _link(client, card, "https://other.example.org/")
        assert (refused.status_code, refused.json()["code"]) == (403, "link_forbidden")
        gone = client.delete(f"/api/links/{row['id']}")
        assert (gone.status_code, gone.json()["code"]) == (403, "link_forbidden")


async def test_a_host_that_leaves_the_list_hides_its_links(
    api: Api, maker: Maker, allowed: None
) -> None:
    """(spec 003397): hidden, kept, removable, and back with the host."""
    board, user, _reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        card = _card(client, board, "Wiki lesen")
        (row,) = _ok(_link(client, card, ADDRESS, "Wiki"), 201)["links"]
        await _hosts(maker, "other.org")
        assert _ok(client.get("/api/links", params={"kind": "todo", "id": card}))["links"] == []
        assert _ok(client.get("/api/links/targets", params={"q": ADDRESS})) == []
        nodes = _ok(client.get("/api/graph", params={"relations": "links"}))["nodes"]
        assert "url" not in {n["kind"] for n in nodes}
        await _hosts(maker, "*.example.org")
        (back,) = _ok(client.get("/api/links", params={"kind": "todo", "id": card}))["links"]
        assert back["title"] == "Wiki"
        await _hosts(maker)
        assert _ok(client.get("/api/links/targets", params={"kind": "url", "q": ADDRESS})) == []
        _ok(client.delete(f"/api/links/{row['id']}"), 204)


async def test_the_graph_shows_the_address_beside_a_read_element(
    api: Api, maker: Maker, allowed: None
) -> None:
    """(spec 003399): a node with its title for a reader, nothing for another person."""
    board, user, _reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        card = _card(client, board, "Wiki lesen")
        _ok(_link(client, card, ADDRESS, "Wiki"), 201)
        page = _ok(client.get("/api/graph", params={"relations": "links"}))
        kinds = {n["kind"]: n for n in page["nodes"]}
        assert kinds["url"]["title"] == "Wiki"
        assert len(page["edges"]) == 1
    stranger, _sid = await add_person(maker, "Cem")
    api.login(replace(stranger, permissions={"org.graph.view"}))
    with TestClient(api.app) as client:
        for params in (
            {"relations": "links", "noAccess": True},
            {"single": True},
            {"q": "Wiki"},
        ):
            page = _ok(client.get("/api/graph", params=params))
            assert "url" not in {n["kind"] for n in page["nodes"]}


async def test_the_audit_names_the_address(api: Api, maker: Maker, allowed: None) -> None:
    """(spec 002923): `link_add` names the address of the end."""
    board, user, _reader = await _people(maker)
    api.login(user)
    with TestClient(api.app) as client:
        card = _card(client, board, "Wiki lesen")
        (row,) = _ok(_link(client, card, ADDRESS), 201)["links"]
    async with maker() as session:
        entry = await session.scalar(
            select(AuditEntry).where(
                AuditEntry.action == "link_add", AuditEntry.target_id == row["id"]
            )
        )
        assert entry is not None
        ends = [entry.data["a"], entry.data["b"]]
        assert {"kind": "url", "id": row["targetId"], "url": NORMAL} in ends


async def test_the_page_link_hosts_needs_its_permission(api: Api, maker: Maker) -> None:
    """(spec 003394): the right, the refused entries, the public flag and the revert."""
    user, _uid = await add_person(maker, "Ada")
    api.login(user)
    with TestClient(api.app) as client:
        assert client.get("/api/admin/link-hosts").status_code == 403
        assert client.put("/api/admin/link-hosts", json={"hosts": []}).status_code == 403
    admin = replace(
        user, permissions={"org.admin.integration.manage", "org.audit.view", "org.audit.revert"}
    )
    api.login(admin)
    with TestClient(api.app) as client:
        assert _ok(client.get("/api/admin/link-hosts")) == {"hosts": []}
        assert _ok(client.get("/api/site-config"))["webLinks"] is False
        for wrong in ("https://example.org", "10.0.0.1", "example.org/x", "localhost"):
            refused = client.put("/api/admin/link-hosts", json={"hosts": ["ok.org", wrong]})
            assert (refused.status_code, refused.json()["code"]) == (422, "link_host_invalid")
        saved = _ok(
            client.put(
                "/api/admin/link-hosts", json={"hosts": ["Example.org", "*.uni.de", "example.org"]}
            )
        )
        assert saved == {"hosts": ["example.org", "*.uni.de"]}
        assert _ok(client.get("/api/site-config"))["webLinks"] is True
        assert "linkHosts" not in _ok(client.get("/api/site-config"))["branding"]
    async with maker() as session:
        entry = await session.scalar(
            select(AuditEntry)
            .where(AuditEntry.data["section"].astext == "linkHosts")
            .order_by(AuditEntry.id.desc())
        )
        assert entry is not None
        entry_id = entry.id
    with TestClient(api.app) as client:
        _ok(client.post(f"/api/admin/audit/{entry_id}/revert"))
        assert _ok(client.get("/api/admin/link-hosts")) == {"hosts": []}
