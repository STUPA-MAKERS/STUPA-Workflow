"""The documents on a real Postgres, with the document service mocked.

(spec 003299) without the service and the key every route answers 404. (spec 003302) a
document has a number ``D-…``. (spec 003303) the source is a link. (spec 003304) the read:
``document.view`` or the read of the source; the applicant reads the documents of the
Antrag. (spec 003306) the dataset carries the own address and the signature. (spec 003307)
an upload with that address adds a version. (spec 003308) an upload without a known
address is a new document without a source. (spec 003309) an earlier version comes back.
(spec 003314) the audit entries carry no data of the dataset. (spec 003310) the admin
stores a mapping of a type, (spec 003311) of a form, else the fallback type takes all
answers. (spec 003312) the mapping reads the view of the Antrag.
"""

from __future__ import annotations

import base64
import json
import uuid
from collections.abc import AsyncIterator, Iterator
from typing import Any

import httpx
import pytest
import respx
from fastapi.testclient import TestClient
from sqlalchemy import Engine, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.db import Base
from app.deps import get_current_applicant, get_current_principal
from app.modules.applications.schemas import ApplicationCreate
from app.modules.applications.service import ApplicationsService
from app.modules.audit.models import AuditEntry
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Applicant, Principal
from app.modules.document_store.catalog import CATALOG_CACHE
from app.modules.document_store.models import Document
from app.modules.document_store.signing import verify
from app.settings import Settings
from tests._support.guest_apps import GuestSeed, build_api, guest_settings, seed_guest_flow
from tests._support.memory_storage import MemoryStorage

pytestmark = pytest.mark.integration

_BASE = "http://docs.test:8080"
_SEED = base64.b64encode(bytes(range(32))).decode()
_READ = {"application.read"}
_MANAGER = Principal(sub="doc-manager", roles=["member"], permissions={*_READ, "document.manage"})
_VIEWER = Principal(sub="doc-viewer", roles=["member"], permissions={"document.view"})
_ADMIN = Principal(
    sub="doc-admin",
    roles=["member"],
    permissions={*_READ, "document.manage", "admin.documents"},
)
_STRANGER = Principal(sub="doc-stranger", roles=["member"], permissions=set())
_CATALOG = {
    "fallback": {"schema": {"type": "object"}},
    "types": [
        {
            "number": "VS-FIN-KAS-01",
            "title": "Ausgabe Handkasse",
            "newest": "2026-12.1",
            "editions": [{"edition": "2026-12.1", "schema": {"type": "object"}}],
        },
        {
            "number": "VS-FIN-ERS-01",
            "title": "Erstattung",
            "newest": "2026-12.1",
            "editions": [
                {
                    "edition": "2026-12.1",
                    "schema": {"type": "object"},
                    "recommended": {
                        "properties": {
                            "sections": {
                                "prefixItems": [
                                    {
                                        "properties": {
                                            "kind": {"const": "fields"},
                                            "title": {"const": "Angaben"},
                                            "fields": {
                                                "prefixItems": [
                                                    {"properties": {"label": {"const": "Antrag"}}}
                                                ]
                                            },
                                        }
                                    }
                                ]
                            },
                            "signatures": {
                                "prefixItems": [
                                    {"properties": {"role": {"const": "Antragsteller:in"}}}
                                ]
                            },
                        }
                    },
                }
            ],
        },
    ],
}
_PDF = b"%PDF-1.7\n%rendered\n"
_SCAN = b"%PDF-1.7\n%signed scan\n"


@pytest.fixture
async def maker(
    migrated: tuple[str, str], engine: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@pytest.fixture
def settings(migrated: tuple[str, str]) -> Settings:
    return guest_settings(migrated[1]).model_copy(
        update={
            "document_service_url": _BASE,
            "document_signing_key": _SEED,
            "document_signing_key_name": "workflow-test",
            "public_base_url": "https://workflow.example.org",
        }
    )


@pytest.fixture
async def seed(maker: async_sessionmaker[AsyncSession]) -> GuestSeed:
    async with maker() as session:
        for person in (_MANAGER, _VIEWER, _STRANGER, _ADMIN):
            await session.execute(
                insert(PrincipalRow)
                .values(sub=person.sub, email=f"{person.sub}@example.org", active=True)
                .on_conflict_do_nothing(index_elements=["sub"])
            )
        await session.commit()
    return await seed_guest_flow(maker)


@pytest.fixture(autouse=True)
def _fresh_catalog() -> None:
    CATALOG_CACHE.clear()


@pytest.fixture
def service() -> Iterator[respx.MockRouter]:
    with respx.mock(assert_all_called=False) as mock:
        mock.get(f"{_BASE}/documents").mock(return_value=httpx.Response(200, json=_CATALOG))
        mock.post(f"{_BASE}/documents").mock(
            return_value=httpx.Response(
                200, content=_PDF, headers={"content-type": "application/pdf"}
            )
        )
        mock.route(host="testserver").pass_through()
        yield mock


def _client(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    principal: Principal | None,
    storage: MemoryStorage,
    applicant: Applicant | None = None,
) -> TestClient:
    api = build_api(migrated[1], settings, monkeypatch)
    api.dependency_overrides[get_current_principal] = lambda: principal
    api.dependency_overrides[get_current_applicant] = lambda: applicant
    api.state.object_storage = storage
    return TestClient(api)


async def _antrag(maker: async_sessionmaker[AsyncSession], seed: GuestSeed) -> uuid.UUID:
    payload = ApplicationCreate.model_validate(
        {
            "typeId": str(seed.type_id),
            "data": {"title": "Kasse"},
            "applicantEmail": "luis@example.org",
            "applicantName": "Luis Meyer",
        }
    )
    async with maker() as session:
        app, _ = await ApplicationsService(session).create(
            payload, actor="owner-sub", email_confirmed=True
        )
        await session.commit()
        return app.id


def _read_answer(service: respx.MockRouter, **facts: Any) -> None:
    body = {"source": "attachment", "signature": "valid", **facts}
    service.post(f"{_BASE}/documents/read").mock(return_value=httpx.Response(200, json=body))


def _make(api: TestClient, app_id: uuid.UUID | None) -> dict[str, Any]:
    body: dict[str, Any] = {
        "type": "VS-FIN-KAS-01",
        "edition": "2026-12.1",
        "data": {"betrag": "12.50", "zweck": "Stifte"},
    }
    if app_id is not None:
        body["from"] = {"kind": "application", "id": str(app_id)}
    made = api.post("/api/documents", json=body)
    assert made.status_code == 201, made.text
    return made.json()


async def test_without_the_service_every_route_answers_404(
    migrated: tuple[str, str], monkeypatch: pytest.MonkeyPatch
) -> None:
    """(spec 003299): without the service, the key and its name nothing is there."""
    bare = guest_settings(migrated[1])
    api = _client(migrated, bare, monkeypatch, _MANAGER, MemoryStorage())
    for path in ("/api/documents", "/api/documents/catalog", "/.well-known/document-key"):
        answer = api.get(path)
        assert (answer.status_code, answer.json()["code"]) == (404, "documents_not_configured")


async def test_the_public_key_checks_the_signature_of_a_made_document(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003301) + (spec 003302) + (spec 003303) + (spec 003306) + (spec 003314)."""
    storage = MemoryStorage()
    api = _client(migrated, settings, monkeypatch, _MANAGER, storage)
    app_id = await _antrag(maker, seed)
    made = _make(api, app_id)
    assert made["number"].startswith("D-")
    assert made["from"] == {"kind": "application", "id": str(app_id)}
    assert (made["current"], made["origin"], made["title"]) == (1, "generated", "Ausgabe Handkasse")

    sent = json.loads(service.calls.last.request.content)
    assert sent["uri"] == f"https://workflow.example.org/documents/{made['number']}"
    assert (sent["type"], sent["version"]) == ("VS-FIN-KAS-01", "2026-12.1")
    key = api.get("/.well-known/document-key").json()
    assert (key["name"], key["algorithm"]) == ("workflow-test", "Ed25519")
    assert sent["signature"]["key"] == "workflow-test"
    assert verify(sent["data"], sent["signature"]["value"], key["key"])

    pdf = api.get(f"/api/documents/{made['id']}/pdf")
    assert (pdf.status_code, pdf.content) == (200, _PDF)
    assert api.get(f"/api/documents/{made['number']}").json()["id"] == made["id"]

    async with maker() as session:
        link = Base.metadata.tables["link"]
        ends = (await session.execute(select(link.c.a_kind, link.c.b_kind))).all()
        assert ("application", "document") in [tuple(row) for row in ends]
        entries = list(
            await session.scalars(select(AuditEntry).where(AuditEntry.target_type == "document"))
        )
    assert [e.action for e in entries] == ["document_create"]
    assert "Stifte" not in json.dumps(entries[0].data)


async def test_the_read_follows_the_right_or_the_source(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003304): document.view, the read of the source, the applicant, else 404."""
    storage = MemoryStorage()
    manager = _client(migrated, settings, monkeypatch, _MANAGER, storage)
    app_id = await _antrag(maker, seed)
    of_app = _make(manager, app_id)
    loose = _make(manager, None)

    managed = {d["id"] for d in manager.get("/api/documents").json()["items"]}
    assert of_app["id"] in managed
    assert loose["id"] not in managed
    viewer = _client(migrated, settings, monkeypatch, _VIEWER, storage)
    seen = {d["id"] for d in viewer.get("/api/documents").json()["items"]}
    assert {of_app["id"], loose["id"]} <= seen
    unassigned = viewer.get("/api/documents", params={"segment": "unassigned"}).json()
    assert loose["id"] in {d["id"] for d in unassigned["items"]}
    assert of_app["id"] not in {d["id"] for d in unassigned["items"]}
    assert viewer.post("/api/documents", json={}).status_code == 403

    stranger = _client(migrated, settings, monkeypatch, _STRANGER, storage)
    assert stranger.get("/api/documents").json()["total"] == 0
    assert stranger.get(f"/api/documents/{of_app['id']}").status_code == 404
    assert stranger.get(f"/api/documents/{of_app['id']}/pdf").status_code == 404

    applicant = _client(
        migrated, settings, monkeypatch, None, storage, Applicant(application_id=str(app_id))
    )
    listed = applicant.get(f"/api/applications/{app_id}/documents").json()
    assert [d["id"] for d in listed] == [of_app["id"]]
    own = applicant.get(f"/api/applications/{app_id}/documents/{of_app['id']}/pdf")
    assert (own.status_code, own.content) == (200, _PDF)
    other = applicant.get(f"/api/applications/{app_id}/documents/{loose['id']}/pdf")
    assert other.status_code == 404


async def test_an_upload_replaces_its_document_and_the_old_version_comes_back(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003307) + (spec 003309): the scan is version 2; version 1 can be restored."""
    storage = MemoryStorage()
    api = _client(migrated, settings, monkeypatch, _MANAGER, storage)
    made = _make(api, await _antrag(maker, seed))
    _read_answer(
        service,
        type="VS-FIN-KAS-01",
        version="2026-12.1",
        uri=f"https://workflow.example.org/documents/{made['number']}",
        dataset={"data": {}},
    )
    taken = api.post(
        "/api/documents/upload", files={"file": ("scan.pdf", _SCAN, "application/pdf")}
    )
    assert taken.status_code == 200, taken.text
    assert (taken.json()["created"], taken.json()["document"]["id"]) == (False, made["id"])
    assert taken.json()["document"]["current"] == 2
    assert api.get(f"/api/documents/{made['id']}/pdf").content == _SCAN

    versions = api.get(f"/api/documents/{made['id']}/versions").json()
    assert [(v["number"], v["origin"], v["current"]) for v in versions] == [
        (2, "uploaded", True),
        (1, "generated", False),
    ]
    restored = api.post(f"/api/documents/{made['id']}/versions/1/restore")
    assert restored.json()["current"] == 1
    assert api.get(f"/api/documents/{made['id']}/pdf").content == _PDF
    assert api.get(f"/api/documents/{made['id']}/pdf", params={"version": 2}).content == _SCAN


async def test_an_unknown_upload_is_a_new_document_without_a_source(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003308): no address of the platform, so a new document without a source."""
    api = _client(migrated, settings, monkeypatch, _MANAGER, MemoryStorage())
    _read_answer(service, source="none", signature="absent")
    taken = api.post("/api/documents/upload", files={"file": ("x.pdf", _SCAN, "application/pdf")})
    assert taken.status_code == 200, taken.text
    document = taken.json()["document"]
    assert (taken.json()["created"], document["from"], document["origin"]) == (
        True,
        None,
        "uploaded",
    )
    refused = api.post("/api/documents", json={"type": "VS-NOPE-01", "edition": "1", "data": {}})
    assert (refused.status_code, refused.json()["code"]) == (422, "document_type_unknown")


def _sent(service: respx.MockRouter) -> dict[str, Any]:
    return json.loads(service.calls.last.request.content)


async def test_an_antrag_without_a_form_mapping_fills_the_fallback_document(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003311): no mapping, so the fallback document without a type."""
    api = _client(migrated, settings, monkeypatch, _MANAGER, MemoryStorage())
    app_id = await _antrag(maker, seed)
    made = api.post(f"/api/applications/{app_id}/documents", json={})
    assert made.status_code == 201, made.text
    assert (made.json()["type"], made.json()["from"]["id"]) == (None, str(app_id))
    sent = _sent(service)
    assert "type" not in sent and "version" not in sent
    assert sent["data"]["title"] == "Kasse"
    assert sent["data"]["sections"][0]["kind"] == "fields"
    viewer = _client(migrated, settings, monkeypatch, _VIEWER, MemoryStorage())
    assert viewer.post(f"/api/applications/{app_id}/documents", json={}).status_code == 403


async def test_the_admin_maps_a_form_and_a_type(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003310) + (spec 003311) + (spec 003312): the mappings and their fill."""
    admin = _client(migrated, settings, monkeypatch, _ADMIN, MemoryStorage())
    manager = _client(migrated, settings, monkeypatch, _MANAGER, MemoryStorage())
    base = "/api/admin/documents/mappings"
    assert manager.get(base).status_code == 403

    fields = {
        "zweck": {"var": "answers.title"},
        "person.name": {"cat": ["Antrag: ", {"var": "application.title"}]},
    }
    unknown = admin.put(f"{base}/types", json={"type": "VS-NOPE", "edition": "1", "fields": {}})
    assert (unknown.status_code, unknown.json()["code"]) == (422, "document_type_unknown")
    wrong = admin.put(
        f"{base}/types",
        json={"type": "VS-FIN-KAS-01", "edition": "2026-12.1", "fields": {"x": {"map": []}}},
    )
    assert (wrong.status_code, wrong.json()["code"]) == (422, "document_mapping_invalid")
    typed = admin.put(
        f"{base}/types", json={"type": "VS-FIN-KAS-01", "edition": "2026-12.1", "fields": fields}
    )
    assert typed.status_code == 200, typed.text
    assert typed.json()["applicationTypeId"] is None

    app_id = await _antrag(maker, seed)
    prefill = manager.get(
        f"/api/applications/{app_id}/documents/prefill",
        params={"type": "VS-FIN-KAS-01", "edition": "2026-12.1"},
    )
    assert prefill.status_code == 200, prefill.text
    assert prefill.json()["data"] == {"zweck": "Kasse", "person": {"name": "Antrag: Kasse"}}

    form = admin.put(
        f"{base}/forms/{seed.type_id}",
        json={
            "type": "VS-FIN-KAS-01",
            "edition": "2026-12.1",
            "fields": {"z": {"var": "answers.title"}},
        },
    )
    assert form.status_code == 200, form.text
    made = manager.post(f"/api/applications/{app_id}/documents", json={"title": "Kasse"})
    assert made.status_code == 201, made.text
    assert made.json()["type"] == "VS-FIN-KAS-01"
    assert _sent(service)["data"] == {"z": "Kasse"}

    listed = admin.get(base).json()
    assert {m["id"] for m in listed} >= {typed.json()["id"], form.json()["id"]}
    assert admin.delete(f"{base}/{form.json()['id']}").status_code == 204
    assert admin.delete(f"{base}/{form.json()['id']}").status_code == 404
    async with maker() as session:
        actions = list(
            await session.scalars(
                select(AuditEntry.action).where(AuditEntry.target_type == "document_mapping")
            )
        )
    assert actions.count("document_mapping") >= 3


async def test_the_list_searches_the_documents_that_the_person_sees(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003320): number, title and type, in a segment, only what the person reads."""
    storage = MemoryStorage()
    manager = _client(migrated, settings, monkeypatch, _MANAGER, storage)
    app_id = await _antrag(maker, seed)
    of_app = _make(manager, app_id)
    loose = _make(manager, None)
    async with maker() as session:
        await session.execute(
            update(Document)
            .where(Document.id == uuid.UUID(loose["id"]))
            .values(title="Kasse 100% Sommerfest")
        )
        await session.commit()

    def found(api: TestClient, **params: str) -> set[str]:
        return {d["id"] for d in api.get("/api/documents", params=params).json()["items"]}

    viewer = _client(migrated, settings, monkeypatch, _VIEWER, storage)
    assert found(viewer, q="sommerFEST") == {loose["id"]}
    assert found(viewer, q="100%") == {loose["id"]}
    assert found(viewer, q="0_") == set()
    assert found(viewer, q=of_app["number"][2:]) == {of_app["id"]}
    assert {of_app["id"], loose["id"]} <= found(viewer, q="fin-kas")
    assert found(viewer, q="sommerfest", segment="unassigned") == {loose["id"]}
    assert found(manager, q="sommerfest") == set()
    assert of_app["id"] in found(manager, q="FIN-KAS")


async def test_a_type_with_a_recommended_content_fills_its_slots(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    service: respx.MockRouter,
) -> None:
    """(spec 003305, 003310, 003313): the catalog gives the form; values and the mapping fill it."""
    admin = _client(migrated, settings, monkeypatch, _ADMIN, MemoryStorage())
    manager = _client(migrated, settings, monkeypatch, _MANAGER, MemoryStorage())
    types = {t["type"]: t for t in manager.get("/api/documents/catalog").json()["types"]}
    form = types["VS-FIN-ERS-01"]["editions"][0]["form"]
    assert form["slots"] == ["date", "s0.f0", "g0.name"]
    assert form["sections"][0]["fields"] == [{"label": "Antrag", "kind": "text"}]
    assert types["VS-FIN-KAS-01"]["editions"][0]["form"] is None

    made = manager.post(
        "/api/documents",
        json={"type": "VS-FIN-ERS-01", "edition": "2026-12.1", "values": {"s0.f0": "A-1"}},
    )
    assert made.status_code == 201, made.text
    assert _sent(service)["data"] == {
        "sections": [
            {"kind": "fields", "title": "Angaben", "fields": [{"label": "Antrag", "value": "A-1"}]}
        ],
        "signatures": [{"name": None, "role": "Antragsteller:in"}],
    }
    for body in (
        {"type": "VS-FIN-KAS-01", "edition": "2026-12.1", "values": {}},
        {"type": "VS-FIN-ERS-01", "edition": "2026-12.1"},
    ):
        refused = manager.post("/api/documents", json=body)
        assert (refused.status_code, refused.json()["code"]) == (422, "document_data_invalid")

    mapped = admin.put(
        "/api/admin/documents/mappings/types",
        json={
            "type": "VS-FIN-ERS-01",
            "edition": "2026-12.1",
            "fields": {
                "s0.f0": {"var": "application.title"},
                "g0.name": {"var": "application.applicant"},
            },
        },
    )
    assert mapped.status_code == 200, mapped.text
    app_id = await _antrag(maker, seed)
    prefill = manager.get(
        f"/api/applications/{app_id}/documents/prefill",
        params={"type": "VS-FIN-ERS-01", "edition": "2026-12.1"},
    ).json()
    assert prefill["values"] == {"s0.f0": "Kasse", "g0.name": "Luis Meyer"}
    assert prefill["data"]["signatures"] == [{"name": "Luis Meyer", "role": "Antragsteller:in"}]
