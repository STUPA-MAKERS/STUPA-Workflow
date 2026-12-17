"""The Paperless integration on a real Postgres, against a fake Paperless instance.

(spec 002511) the admin page saves the connection. (spec 002512) the insert is off with its
switch. (spec 002514) the host allowlist. (spec 002515) no read returns the token. (spec
002524) the search needs `org.integration.paperless.use`. (spec 002527, 002528, 002529), 002534 the
insert: the search and the copy. (spec 002531) the audit entries. (spec 002762) the links need only
the connection. (spec 002813) a new address needs the token again. (spec 002844) the address
for links changes without the token, the calls go to the address.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import date
from typing import Any

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.deps import DbSession, get_current_principal
from app.modules.audit.models import AuditEntry
from app.modules.auth.principal import Principal
from app.modules.media.models import MarkdownDocument
from app.modules.media.router import get_media_service
from app.modules.media.service import MediaService
from app.modules.meetings.models import Meeting
from app.modules.paperless.connection import ConnectionService
from app.modules.paperless.router import get_connection_service
from app.modules.paperless.schemas import ConnectionIn
from app.modules.teams.members import ensure_meeting_team
from app.settings import Settings
from tests._support.guest_apps import build_api, guest_settings
from tests._support.memory_storage import MemoryStorage
from tests._support.paperless_fakes import BASE_URL, HOST, TOKEN, FakePaperless
from tests._support.principals import ROOT_TEAM_PERMISSIONS
from tests._support.teams_db import add_meeting_team
from tests.unit.modules.media.test_media_documents import make_pdf

pytestmark = pytest.mark.integration

_ADMIN = Principal(
    sub="admin-sub",
    roles=["admin"],
    email="admin@example.org",
    permissions=set(ROOT_TEAM_PERMISSIONS),
)
_MEMBER = Principal(sub="member-sub", roles=["member"], email="member@example.org")
_USER = Principal(sub="user-sub", roles=["member"], permissions={"org.integration.paperless.use"})

Maker = async_sessionmaker[AsyncSession]


@pytest.fixture
async def maker(migrated: tuple[str, str]) -> AsyncIterator[Maker]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@pytest.fixture
def settings(migrated: tuple[str, str]) -> Settings:
    return guest_settings(migrated[1]).model_copy(update={"paperless_host_allowlist": [HOST]})


@pytest.fixture
def fake() -> FakePaperless:
    return FakePaperless()


@pytest.fixture
def storage() -> MemoryStorage:
    return MemoryStorage()


async def _connect(maker: Maker, settings: Settings, *, insert: bool) -> None:
    """Save the connection with the insert switch of a test."""
    async with maker() as session:
        await ConnectionService(session, settings).save(
            ConnectionIn.model_validate(
                {"baseUrl": BASE_URL, "token": TOKEN, "insertEnabled": insert}
            ),
            actor=_ADMIN.sub,
        )
        await session.commit()


async def _meeting(maker: Maker) -> uuid.UUID:
    """Write a Sitzung and return its id."""
    tag = uuid.uuid4().hex[:8]
    async with maker() as session:
        team = await add_meeting_team(session, name=f"StuPa {tag}")
        await session.flush()
        await ensure_meeting_team(session, team.id, team.name)
        meeting = Meeting(team_id=team.id, title="3. Sitzung", date=date(2026, 11, 2))
        session.add(meeting)
        await session.commit()
        return meeting.id


def _client(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
    principal: Principal | None,
) -> TestClient:
    from app.deps import get_session

    api = build_api(migrated[1], settings, monkeypatch)

    async def _connection() -> AsyncIterator[ConnectionService]:
        async for session in api.dependency_overrides[get_session]():
            yield ConnectionService(session, settings, fake.client)

    api.dependency_overrides[get_connection_service] = _connection
    api.dependency_overrides[get_current_principal] = lambda: principal
    return TestClient(api)


_BODY = {"baseUrl": f"{BASE_URL}/", "token": TOKEN, "insertEnabled": False}


def test_the_admin_routes_need_the_admin_permission(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    with _client(migrated, settings, monkeypatch, fake, _USER) as client:
        assert client.get("/api/admin/paperless").status_code == 403
        assert client.put("/api/admin/paperless", json=_BODY).status_code == 403
        assert client.post("/api/admin/paperless/test").status_code == 403


def test_the_connection_saves_and_no_read_returns_the_token(
    migrated: tuple[str, str],
    engine: Engine,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        first = client.get("/api/admin/paperless")
        assert first.status_code == 200
        assert first.json() == {
            "baseUrl": None,
            "publicUrl": None,
            "tokenSet": False,
            "insertEnabled": False,
            "allowedHosts": [HOST],
            "importEnabled": False,
            "importTagInbox": None,
            "importTagDone": None,
            "importTagRefused": None,
            "importInterval": 5,
            "importBatch": 20,
        }
        assert client.post("/api/admin/paperless/test").json() == {
            "ok": False,
            "error": "not_configured",
        }

        saved = client.put("/api/admin/paperless", json=_BODY)
        assert saved.status_code == 200
        assert saved.json()["baseUrl"] == BASE_URL
        assert saved.json()["tokenSet"] is True
        assert saved.json()["insertEnabled"] is False
        assert TOKEN not in saved.text
        assert TOKEN not in client.get("/api/admin/paperless").text

        assert client.post("/api/admin/paperless/test").json() == {"ok": True, "error": None}
        assert fake.requests[-1].headers["Authorization"] == f"Token {TOKEN}"

        # A save without a token keeps the stored token.
        kept = client.put("/api/admin/paperless", json={**_BODY, "token": None})
        assert kept.json()["tokenSet"] is True
        cleared = client.put(
            "/api/admin/paperless", json={**_BODY, "token": None, "clearToken": True}
        )
        assert cleared.json()["tokenSet"] is False

    with engine.connect() as conn:
        entries = conn.execute(
            select(AuditEntry.actor, AuditEntry.data)
            .where(AuditEntry.action == "paperless_connection")
            .order_by(AuditEntry.id)
        ).all()
    assert [entry.data["tokenChanged"] for entry in entries] == [True, False, True]
    assert entries[0].actor == _ADMIN.sub
    assert entries[0].data["baseUrl"] == BASE_URL
    assert all(TOKEN not in str(entry.data) for entry in entries)


def test_a_new_address_needs_the_token_again(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    """(spec 002813): the stored token does not follow a new address."""
    moved = f"{BASE_URL}/dms"
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        assert client.put("/api/admin/paperless", json=_BODY).status_code == 200
        refused = client.put(
            "/api/admin/paperless", json={**_BODY, "baseUrl": moved, "token": None}
        )
        assert refused.status_code == 422
        assert refused.json()["code"] == "token_required"
        assert client.get("/api/admin/paperless").json()["baseUrl"] == BASE_URL

        same = client.put("/api/admin/paperless", json={**_BODY, "token": None})
        assert same.status_code == 200
        moved_ok = client.put("/api/admin/paperless", json={**_BODY, "baseUrl": moved})
        assert moved_ok.status_code == 200
        assert moved_ok.json()["baseUrl"] == moved


_PUBLIC = "https://paperless.example.org"


def test_the_address_for_links_changes_without_the_token(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    """(spec 002844): no call goes to the address for links, so 002813 does not apply to it."""
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        assert client.put("/api/admin/paperless", json=_BODY).status_code == 200
        saved = client.put(
            "/api/admin/paperless", json={**_BODY, "publicUrl": f"{_PUBLIC}/", "token": None}
        )
        assert saved.status_code == 200
        assert saved.json()["publicUrl"] == _PUBLIC
        assert saved.json()["baseUrl"] == BASE_URL
        assert saved.json()["tokenSet"] is True
        assert client.post("/api/admin/paperless/test").json() == {"ok": True, "error": None}
        assert fake.requests[-1].url.host == HOST

        emptied = client.put("/api/admin/paperless", json={**_BODY, "token": None})
        assert emptied.json()["publicUrl"] is None
        assert emptied.json()["tokenSet"] is True


@pytest.mark.parametrize("value", ["ftp://paperless.example.org", "paperless.example.org"])
def test_the_address_for_links_needs_http_or_https(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
    value: str,
) -> None:
    """: the address for links is outside the allowlist, but it must be a web address.

    Specs: (spec 002844).
    """
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        assert client.put("/api/admin/paperless", json=_BODY).status_code == 200
        refused = client.put("/api/admin/paperless", json={**_BODY, "publicUrl": value})
        assert refused.status_code == 422
        assert refused.json()["code"] == "paperless_link_address_invalid"
        assert client.get("/api/admin/paperless").json()["publicUrl"] is None


def test_a_host_outside_the_allowlist_is_refused(
    migrated: tuple[str, str],
    engine: Engine,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        refused = client.put(
            "/api/admin/paperless", json={**_BODY, "baseUrl": "https://other.test"}
        )
        assert refused.status_code == 422
        assert refused.json()["code"] == "paperless_host_not_allowed"
        assert client.get("/api/admin/paperless").json()["baseUrl"] is None

    closed = settings.model_copy(update={"paperless_host_allowlist": []})
    with _client(migrated, closed, monkeypatch, fake, _ADMIN) as client:
        assert client.put("/api/admin/paperless", json=_BODY).status_code == 422


def _archive(fake: FakePaperless, document_id: int, title: str, content: bytes) -> None:
    """Put one document with its PDF version into the fake archive."""
    fake.documents[document_id] = {
        "id": document_id,
        "title": title,
        "created": "2026-10-30",
        "document_type": None,
        "tags": [],
        "custom_fields": [],
    }
    fake.files[document_id] = content


def test_the_search_needs_the_permission_and_the_switch(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    """(spec 002524, 002512) the search needs the Paperless key and is off with its switch."""
    _archive(fake, 41, "Angebot Beamer", b"")
    _archive(fake, 42, "Bescheid", b"")
    body = {**_BODY, "insertEnabled": False}
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        assert client.put("/api/admin/paperless", json=body).status_code == 200
    with _client(migrated, settings, monkeypatch, fake, _MEMBER) as client:
        assert client.get("/api/paperless/insert").status_code == 403
        assert client.get("/api/paperless/search").status_code == 403
    with _client(migrated, settings, monkeypatch, fake, _USER) as client:
        state = client.get("/api/paperless/insert").json()
        # The links need only the connection (spec 002762).
        assert state == {"enabled": False, "linkEnabled": True}
        assert client.get("/api/paperless/search").status_code == 404
    assert [r for r in fake.requests if r.url.path == "/api/documents/"] == []

    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        on = client.put("/api/admin/paperless", json={**body, "insertEnabled": True})
        assert on.status_code == 200
    with _client(migrated, settings, monkeypatch, fake, _USER) as client:
        assert client.get("/api/paperless/insert").json() == {"enabled": True, "linkEnabled": True}
        newest = client.get("/api/paperless/search")
        assert [hit["documentId"] for hit in newest.json()] == [42, 41]
        found = client.get("/api/paperless/search", params={"q": "beamer"})
        assert found.json() == [
            {
                "documentId": 41,
                "title": "Angebot Beamer",
                "documentType": None,
                "created": "2026-10-30",
            }
        ]


def test_the_links_need_the_address_and_the_token(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    """(spec 002762): the links have no switch; without the token they are off."""
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        cleared = {**_BODY, "token": None, "clearToken": True}
        assert client.put("/api/admin/paperless", json=_BODY).status_code == 200
        assert client.put("/api/admin/paperless", json=cleared).status_code == 200
    with _client(migrated, settings, monkeypatch, fake, _USER) as client:
        state = client.get("/api/paperless/insert").json()
    assert state == {"enabled": False, "linkEnabled": False}


def test_the_search_tells_an_outage(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    """(spec 002529): a Paperless that fails answers 503 `paperless_unavailable`."""
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        assert (
            client.put("/api/admin/paperless", json={**_BODY, "insertEnabled": True}).status_code
            == 200
        )
        fake.down = True
        answer = client.get("/api/paperless/search", params={"q": "x"})
    assert answer.status_code == 503
    assert answer.json()["code"] == "paperless_unavailable"
    assert TOKEN not in answer.text


async def test_an_insert_copies_the_document_as_an_embedded_pdf(
    migrated: tuple[str, str],
    maker: Maker,
    settings: Settings,
    storage: MemoryStorage,
    fake: FakePaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The copy is a stored PDF with the document number; the audit entry.

    Specs: (spec 002528), (spec 002531).
    """
    meeting_id = await _meeting(maker)
    pdf = make_pdf(2)
    _archive(fake, 41, "Angebot Beamer", pdf)
    _archive(fake, 42, "Kein PDF", b"plain text")
    path = f"/api/meetings/{meeting_id}/documents/paperless"

    def _media(db: DbSession) -> MediaService:
        return MediaService(db, storage=storage, settings=settings)

    def _with_media(principal: Principal) -> TestClient:
        client = _client(migrated, settings, monkeypatch, fake, principal)
        api: Any = client.app
        api.dependency_overrides[get_media_service] = _media
        return client

    # With the part off there is no copy (spec 002512).
    await _connect(maker, settings, insert=False)
    with _with_media(_ADMIN) as client:
        assert client.post(path, json={"documentId": 41}).status_code == 404

    await _connect(maker, settings, insert=True)
    with _with_media(_MEMBER) as client:
        assert client.post(path, json={"documentId": 41}).status_code == 403
    with _with_media(_USER) as client:
        # `org.integration.paperless.use` alone does not write the protocol of the Sitzung.
        assert client.post(path, json={"documentId": 41}).status_code == 403
    with _with_media(_ADMIN) as client:
        assert client.post(path, json={"documentId": 42}).status_code == 415
        created = client.post(path, json={"documentId": 41})
        assert created.status_code == 201
        body = created.json()
        assert body["name"] == "Angebot Beamer.pdf"
        assert body["pages"] == 2
        assert body["url"] == f"/api/media/documents/{body['id']}"
        fake.down = True
        down = client.post(path, json={"documentId": 41})
        assert down.status_code == 503
        assert down.json()["code"] == "paperless_unavailable"

    async with maker() as session:
        row = await session.get(MarkdownDocument, uuid.UUID(body["id"]))
        assert row is not None
        assert (row.meeting_id, row.paperless_document_id) == (meeting_id, 41)
        assert storage.blobs[row.storage_key] == pdf
        entries = (
            await session.scalars(
                select(AuditEntry).where(AuditEntry.action == "paperless_inserted")
            )
        ).all()
    mine = [entry for entry in entries if entry.target_id == body["id"]]
    assert len(mine) == 1
    assert mine[0].actor == _ADMIN.sub
    assert mine[0].data == {"meetingId": str(meeting_id), "documentId": 41}


async def test_the_tags_of_the_import_must_differ_and_come_from_paperless(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    fake: FakePaperless,
) -> None:
    fake.names["tags"] = {"Workflow": 1, "Übernommen": 2, "Abgelehnt": 3}
    with _client(migrated, settings, monkeypatch, fake, _ADMIN) as client:
        body = {"baseUrl": BASE_URL, "token": TOKEN}
        assert client.put("/api/admin/paperless", json=body).status_code == 200
        tags = client.get("/api/admin/paperless/tags")
        assert tags.status_code == 200, tags.text
        assert [t["name"] for t in tags.json()] == ["Abgelehnt", "Workflow", "Übernommen"]
        same = client.put(
            "/api/admin/paperless",
            json={**body, "importTagInbox": 1, "importTagDone": 2, "importTagRefused": 2},
        )
        assert same.status_code == 422
        assert same.json()["code"] == "paperless_tags_not_distinct"
        saved = client.put(
            "/api/admin/paperless",
            json={
                **body,
                "importEnabled": True,
                "importTagInbox": 1,
                "importTagDone": 2,
                "importTagRefused": 3,
                "importInterval": 10,
                "importBatch": 50,
            },
        )
        assert saved.status_code == 200, saved.text
        assert (saved.json()["importTagRefused"], saved.json()["importBatch"]) == (3, 50)
    assert not any(r.method != "GET" and r.url.path == "/api/tags/" for r in fake.requests)
