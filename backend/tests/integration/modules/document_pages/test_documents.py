"""The documents on a real Postgres, with the document service faked.

(spec 003299) without the service a route that makes a PDF answers 503, the key 404.
(spec 003301) the public key and its name. (spec 003302) a document has a number ``D-…``.
(spec 003304) the read: ``document.view`` or the read of the element. (spec 003313,
003320) the filter and the search of the tab. (spec 003338, 003343) a document from an
active document form, without ``from``. (spec 003307, 003366) an upload with the document
UUID adds a version, an upload without it is a new document. (spec 003382) images
become one PDF. (spec 003383) a scan shows one printed copy, in the sequence of its
pages. (spec 003309) an earlier version comes back. (spec 003324) the title changes.
(spec 003359) only a document without an element is deleted. (spec 003365) the empty
print. (spec 003311) the assignments of the Antragsarten. (spec 003384) the job examines
a scan with the dataset of its printed copy. (spec 003388) the fields with handwriting and
their images. (spec 003420) the title of the type beside its ID. (spec 003422, 003423,
003424) the backend checks the typed values. (spec 003427, 003428) a chosen element is a
link object, the version stores it and the document links it. (spec 003474, 003475) a
version stores the key of its signer. (spec 003476) a check stores nothing. (spec 003477) an
upload with the bytes of a version adds no version.
"""

from __future__ import annotations

import base64
import io
import uuid
import zipfile
from collections.abc import AsyncIterator
from typing import Any

import pytest
from fastapi import Request
from fastapi.testclient import TestClient
from PIL import Image
from pypdf import PdfReader, PdfWriter
from sqlalchemy import Engine, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.deps import DbSession, SettingsDep, get_current_applicant, get_current_principal
from app.modules.applications.models import Applicant
from app.modules.applications.schemas import ApplicationCreate
from app.modules.applications.service import ApplicationsService
from app.modules.audit.models import AuditEntry
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.document_pages.router import get_store
from app.modules.document_store.client import (
    DocumentServiceError,
    ReadAnswer,
    ReadField,
    ReadSigner,
    ScanAnswer,
)
from app.modules.document_store.models import Document, DocumentVersion
from app.modules.document_store.service import DocumentStore
from app.modules.document_store.signing import public_key
from app.modules.documents.router import get_pdf_service
from app.modules.documents.service import ApplicationPdfService
from app.settings import Settings
from tests._support.document_service import FakeDocumentClient, printer, signing
from tests._support.guest_apps import GuestSeed, build_api, guest_settings, seed_guest_flow
from tests._support.memory_storage import MemoryStorage
from worker.documents import examine_scans

pytestmark = pytest.mark.integration

_READ = {"application.read", "application.read_all"}
_MANAGER = Principal(sub="doc-manager", roles=["member"], permissions={*_READ, "document.manage"})
_VIEWER = Principal(sub="doc-viewer", roles=["member"], permissions={"document.view"})
_READER = Principal(sub="doc-reader", roles=["member"], permissions=_READ)
_ADMIN = Principal(
    sub="doc-admin", roles=["member"], permissions={*_READ, "document.manage", "admin.documents"}
)
_STRANGER = Principal(sub="doc-stranger", roles=["member"], permissions=set())
_FORM: dict[str, Any] = {
    "key": "VS-FIN-KAS-01",
    "edition": "2026-12.1",
    "title": "Ausgabe Handkasse",
    "content": {
        "sections": [
            {
                "kind": "fields",
                "title": "Angaben",
                "rows": [{"label": "Zweck"}, {"label": "Betrag", "value": {"kind": "amount"}}],
            }
        ],
        "signatures": [{"role": "Kassenwart"}],
    },
}
_VALUES = {"sections": [{"values": ["Stifte", 1250]}], "signatures": ["Luis Meyer"]}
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
    return signing(guest_settings(migrated[1])).model_copy(
        update={
            "document_service_url": "http://docs.test:8080",
            "public_base_url": "https://workflow.example.org",
        }
    )


@pytest.fixture
async def seed(maker: async_sessionmaker[AsyncSession]) -> GuestSeed:
    async with maker() as session:
        for person in (_MANAGER, _VIEWER, _READER, _STRANGER, _ADMIN):
            await session.execute(
                insert(PrincipalRow)
                .values(sub=person.sub, email=f"{person.sub}@example.org", active=True)
                .on_conflict_do_nothing(index_elements=["sub"])
            )
        await session.commit()
    return await seed_guest_flow(maker)


class _Api:
    """One app with a fake service; `as_` switches the caller."""

    def __init__(
        self,
        migrated: tuple[str, str],
        settings: Settings,
        monkeypatch: pytest.MonkeyPatch,
        client: FakeDocumentClient | None,
    ) -> None:
        self.storage = MemoryStorage()
        self.client = client
        self.principal: Principal | None = None
        api = build_api(migrated[1], settings, monkeypatch)
        api.state.object_storage = self.storage
        api.dependency_overrides[get_current_principal] = lambda: self.principal
        api.dependency_overrides[get_current_applicant] = lambda: None
        if client is not None:
            own = printer(client, settings)

            def store(request: Request, session: DbSession, cfg: SettingsDep) -> DocumentStore:
                del request
                return DocumentStore(session, storage=self.storage, printer=own, settings=cfg)

            def pdfs(session: DbSession, cfg: SettingsDep) -> ApplicationPdfService:
                return ApplicationPdfService(
                    session, storage=self.storage, printer=own, settings=cfg
                )

            api.dependency_overrides[get_store] = store
            api.dependency_overrides[get_pdf_service] = pdfs
        self.http = TestClient(api)

    def as_(self, principal: Principal | None) -> TestClient:
        self.principal = principal
        return self.http


@pytest.fixture
def api(
    migrated: tuple[str, str], settings: Settings, monkeypatch: pytest.MonkeyPatch, seed: GuestSeed
) -> _Api:
    del seed
    return _Api(migrated, settings, monkeypatch, FakeDocumentClient(echo=True, pages=1))


def _form(api: _Api, body: dict[str, Any] | None = None) -> dict[str, Any]:
    made = api.as_(_ADMIN).post("/api/admin/documents/forms", json=body or _FORM)
    assert made.status_code == 201, made.text
    return made.json()


def _make(api: _Api, form_id: str) -> dict[str, Any]:
    made = api.as_(_MANAGER).post("/api/documents", json={"formId": form_id, "values": _VALUES})
    assert made.status_code == 201, made.text
    return made.json()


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


def _scan(api: _Api, *, document: bool, signature: str = "valid") -> None:
    """Answer a read of `_SCAN` with the metadata of the last rendered dataset."""
    assert api.client is not None
    dataset = api.client.datasets[-1]
    found = dict(dataset["metadata"])
    if not document:
        found.pop("d", None)
    api.client.reads[_SCAN] = ReadAnswer.model_validate(
        {
            "source": "attachment",
            "type": dataset.get("type"),
            "version": dataset.get("version"),
            "metadata": found,
            "signature": signature,
            "dataset": dataset,
        }
    )


def _upload(api: _Api) -> Any:
    return api.as_(_MANAGER).post(
        "/api/documents/upload", files={"file": ("scan.pdf", _SCAN, "application/pdf")}
    )


async def test_without_the_service_a_print_answers_503(
    migrated: tuple[str, str], settings: Settings, monkeypatch: pytest.MonkeyPatch, seed: GuestSeed
) -> None:
    del seed
    bare = settings.model_copy(update={"document_service_url": None})
    api = _Api(migrated, bare, monkeypatch, None)
    form = _form(api)
    http = api.as_(_MANAGER)
    assert http.get("/api/documents").status_code == 200
    made = http.post("/api/documents", json={"formId": form["id"], "values": {}})
    assert made.status_code == 503
    assert made.json()["code"] == "documents_not_configured"
    assert http.get("/.well-known/document-key").status_code == 404


async def test_the_key_names_the_public_key(api: _Api) -> None:
    got = api.as_(None).get("/.well-known/document-key")
    assert got.status_code == 200, got.text
    assert got.json()["name"] == "test"
    assert got.json()["algorithm"] == "Ed25519"


async def test_a_form_makes_a_document_without_an_element(
    api: _Api, maker: async_sessionmaker[AsyncSession]
) -> None:
    form = _form(api)
    listed = api.as_(_MANAGER).get("/api/documents/forms").json()
    assert [f["id"] for f in listed] == [form["id"]]
    doc = _make(api, form["id"])
    assert doc["number"].startswith("D-")
    assert doc["from"] is None
    assert doc["correspondent"] is None
    assert (doc["type"], doc["edition"], doc["title"]) == (
        "VS-FIN-KAS-01",
        "2026-12.1",
        "Ausgabe Handkasse",
    )
    assert doc["canDelete"] is True
    assert api.client is not None
    dataset = api.client.datasets[-1]
    assert dataset["uri"] == f"https://workflow.example.org/documents/{doc['id']}"
    assert set(dataset["metadata"]) == {"t", "r", "d", "v"}
    assert dataset["metadata"]["v"] == 1
    assert dataset["data"]["signatures"] == [{"name": "Luis Meyer", "role": "Kassenwart"}]
    pdf = api.as_(_VIEWER).get(f"/api/documents/{doc['id']}/pdf")
    assert pdf.status_code == 200
    assert pdf.content.startswith(b"%PDF")
    async with maker() as session:
        entries = (
            await session.scalars(select(AuditEntry).where(AuditEntry.target_id == doc["id"]))
        ).all()
    assert entries
    assert all("Stifte" not in str(e.data) for e in entries)


async def test_a_form_that_is_not_active_makes_nothing(api: _Api) -> None:
    form = _form(api)
    off = api.as_(_ADMIN).put(
        f"/api/admin/documents/forms/{form['id']}/active", json={"active": False}
    )
    assert off.status_code == 200, off.text
    assert api.as_(_MANAGER).get("/api/documents/forms").json() == []
    made = api.as_(_MANAGER).post("/api/documents", json={"formId": form["id"], "values": {}})
    assert made.status_code == 404


async def test_the_empty_print_has_no_document_and_stores_nothing(api: _Api) -> None:
    form = _form(api)
    got = api.as_(_MANAGER).post(f"/api/documents/forms/{form['id']}/print")
    assert got.status_code == 200, got.text
    assert api.client is not None
    dataset = api.client.datasets[-1]
    assert "d" not in dataset["metadata"]
    assert "date" not in dataset["data"]
    assert api.as_(_MANAGER).get("/api/documents").json()["total"] == 0


async def test_a_print_for_filling_by_hand_holds_the_typed_value_and_stores_nothing(
    api: _Api,
) -> None:
    form = _form(api)
    got = api.as_(_MANAGER).post(
        f"/api/documents/forms/{form['id']}/print",
        json={"values": {"sections": [{"values": ["Stifte"]}]}},
    )
    assert got.status_code == 200, got.text
    assert api.client is not None
    dataset = api.client.datasets[-1]
    assert dataset["type"] == form["key"]
    assert set(dataset["metadata"]) == {"t", "r"}
    assert "date" not in dataset["data"]
    assert "Stifte" in str(dataset["data"])
    assert "1250" not in str(dataset["data"])
    assert api.as_(_MANAGER).get("/api/documents").json()["total"] == 0


_PICK_FORM: dict[str, Any] = {
    "key": "VS-FIN-ERS-01",
    "edition": "2026-12.1",
    "title": "Erstattung",
    "content": {
        "sections": [
            {
                "kind": "fields",
                "rows": [
                    {"label": "Antrag", "value": {"kind": "element", "kinds": ["application"]}},
                    {"label": "Telefon", "format": {"kind": "phone"}, "required": True},
                ],
            }
        ]
    },
}


async def test_a_typed_value_that_fails_a_check_is_refused(api: _Api) -> None:
    form = _form(api, _PICK_FORM)
    made = api.as_(_MANAGER).post(
        "/api/documents",
        json={"formId": form["id"], "values": {"sections": [{"values": [None, "dsfsadf"]}]}},
    )
    assert made.status_code == 422, made.text
    assert made.json()["code"] == "document_data_invalid"
    assert [e["field"] for e in made.json()["errors"]] == ["sections.0.fields.1.value"]
    empty = api.as_(_MANAGER).post(
        "/api/documents", json={"formId": form["id"], "values": {"sections": [{"values": []}]}}
    )
    assert empty.status_code == 422
    printed = api.as_(_MANAGER).post(
        f"/api/documents/forms/{form['id']}/print", json={"values": {}}
    )
    assert printed.status_code == 200, printed.text


async def test_a_chosen_element_is_a_link_and_the_document_links_it(
    api: _Api,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr("app.modules.todos.links.get_settings", lambda: settings)
    antrag = await _antrag(maker, seed)
    form = _form(api, _PICK_FORM)
    pick = {"kind": "application", "id": str(antrag)}
    hidden = api.as_(_STRANGER).post(
        "/api/documents",
        json={"formId": form["id"], "values": {"sections": [{"values": [pick, "07121 1"]}]}},
    )
    assert hidden.status_code in {403, 422}
    made = api.as_(_MANAGER).post(
        "/api/documents",
        json={"formId": form["id"], "values": {"sections": [{"values": [pick, "07121 271-0"]}]}},
    )
    assert made.status_code == 201, made.text
    assert api.client is not None
    fields = api.client.datasets[-1]["data"]["sections"][0]["fields"]
    assert fields[0]["value"]["kind"] == "link"
    assert fields[0]["value"]["text"].endswith("Kasse")
    assert fields[0]["value"]["link"] == f"https://workflow.example.org/applications/{antrag}"
    assert fields[1]["value"] == {"kind": "link", "text": "07121 271-0", "link": "tel:071212710"}
    doc_id = made.json()["id"]
    async with maker() as session:
        version = (
            await session.scalars(
                select(DocumentVersion).where(DocumentVersion.document_id == uuid.UUID(doc_id))
            )
        ).one()
    assert version.elements == {"sections.0.fields.0.value": pick}
    links = api.as_(_MANAGER).get(f"/api/links?kind=document&id={doc_id}")
    assert links.status_code == 200, links.text
    assert str(antrag) in links.text
    missing = api.as_(_MANAGER).post(
        "/api/documents",
        json={
            "formId": form["id"],
            "values": {"sections": [{"values": [{**pick, "id": str(uuid.uuid4())}, "071211"]}]},
        },
    )
    assert missing.status_code == 422
    assert [e["field"] for e in missing.json()["errors"]] == ["sections.0.fields.0.value"]


async def test_an_upload_with_the_document_adds_a_version(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    got = _upload(api)
    assert got.status_code == 200, got.text
    assert got.json()["created"] is False
    assert got.json()["document"]["id"] == doc["id"]
    assert got.json()["document"]["current"] == 2
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert [(v["number"], v["origin"], v["current"]) for v in versions] == [
        (2, "uploaded", True),
        (1, "generated", False),
    ]


async def test_an_upload_shows_its_typed_fields_but_no_signature(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    assert api.client is not None
    answer = api.client.reads[_SCAN]
    api.client.reads[_SCAN] = answer.model_copy(
        update={
            "fields": (
                ReadField(path="/sections/0/fields/0/value", kind="text", value="Papier"),
                ReadField(path="/sections/0/fields/1/value", kind="text", value=""),
                ReadField(path="/signatures/0", kind="signature", value=True),
            )
        }
    )
    assert _upload(api).status_code == 200
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert versions[0]["fields"] == [{"label": "Zweck", "kind": "text", "value": "Papier"}]
    assert versions[1]["fields"] == []


async def test_an_upload_of_an_empty_print_is_a_new_document(api: _Api) -> None:
    form = _form(api)
    api.as_(_MANAGER).post(f"/api/documents/forms/{form['id']}/print")
    _scan(api, document=False)
    got = _upload(api)
    assert got.status_code == 200, got.text
    assert got.json()["created"] is True
    assert got.json()["document"]["origin"] == "uploaded"
    assert got.json()["document"]["type"] == "VS-FIN-KAS-01"


async def test_an_unknown_or_changed_upload_is_refused(api: _Api) -> None:
    got = _upload(api)
    assert got.status_code == 422
    assert got.json()["code"] == "document_not_recognized"
    _make(api, _form(api)["id"])
    _scan(api, document=True, signature="invalid")
    changed = _upload(api)
    assert changed.status_code == 422
    assert changed.json()["code"] == "document_signature_invalid"


def _blank(count: int) -> bytes:
    writer = PdfWriter()
    for index in range(count):
        writer.add_blank_page(width=100 + index, height=100)
    out = io.BytesIO()
    writer.write(out)
    return out.getvalue()


def _png() -> bytes:
    out = io.BytesIO()
    Image.new("RGB", (20, 10), "white").save(out, "PNG")
    return out.getvalue()


def _markers(api: _Api, numbers: list[int | None], *, offset: int = 0) -> ReadAnswer:
    """A read of a scan whose pages show the pages ``numbers`` of the last rendered dataset."""
    assert api.client is not None
    found = dict(api.client.datasets[-1]["metadata"])
    return ReadAnswer.model_validate(
        {
            "source": "markers",
            "metadata": found,
            "pages": [
                {
                    "number": index + 1,
                    "aligned": True,
                    "symbol": {"page": number + offset, "data": found} if number else None,
                }
                for index, number in enumerate(numbers)
            ],
        }
    )


def _send(api: _Api, *files: tuple[str, bytes, str]) -> Any:
    return api.as_(_MANAGER).post("/api/documents/upload", files=[("file", item) for item in files])


async def test_images_become_one_pdf_of_a_version(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    assert api.client is not None
    client = api.client
    client.read_by = lambda pdf: _markers(api, [1, None]) if pdf.startswith(b"%PDF") else None
    got = _send(api, ("a.png", _png(), "image/png"), ("b.png", _png(), "image/png"))
    assert got.status_code == 200, got.text
    assert len(PdfReader(io.BytesIO(client.read_calls[-1])).pages) == 2
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert versions[0]["printedVersion"] == 1
    assert versions[0]["pages"] == [{"page": 1, "aligned": True}, {"page": None, "aligned": True}]
    stored = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/pdf")
    assert len(PdfReader(io.BytesIO(stored.content)).pages) == 2


async def test_a_mix_or_a_false_image_is_refused(api: _Api) -> None:
    _make(api, _form(api)["id"])
    mixed = _send(api, ("a.pdf", _blank(1), "application/pdf"), ("b.png", _png(), "image/png"))
    assert mixed.json()["code"] == "document_not_recognized"
    false = _send(api, ("scan.png", b"not an image at all", "image/png"))
    assert false.json()["code"] == "document_not_recognized"
    assert api.as_(_MANAGER).get("/api/documents").json()["total"] == 1


async def test_two_printed_copies_are_refused_and_nothing_is_stored(api: _Api) -> None:
    form = _form(api)
    api.as_(_MANAGER).post(f"/api/documents/forms/{form['id']}/print")
    scan = _blank(4)
    assert api.client is not None
    answer = _markers(api, [1, 2, 1, 2])
    api.client.reads[scan] = answer
    got = _send(api, ("scan.pdf", scan, "application/pdf"))
    assert got.status_code == 422
    assert got.json()["code"] == "document_scan_mixed"
    assert [e["field"] for e in got.json()["errors"]] == ["pages.3", "pages.4"]
    assert api.as_(_MANAGER).get("/api/documents").json()["total"] == 0


async def test_the_pages_of_a_scan_are_sorted(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    scan = _blank(2)
    assert api.client is not None
    api.client.reads[scan] = _markers(api, [2, 1])
    assert _send(api, ("scan.pdf", scan, "application/pdf")).status_code == 200
    stored = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/pdf").content
    widths = [float(p.mediabox.width) for p in PdfReader(io.BytesIO(stored)).pages]
    assert widths == [101.0, 100.0]


async def test_a_long_scan_is_read_in_parts_and_a_too_long_one_is_refused(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    assert api.client is not None
    client = api.client
    long_scan = _blank(25)
    client.reads[long_scan] = _markers(api, list(range(1, 21)))
    client.read_by = lambda pdf: _markers(api, [1, 2, 3, 4, 5], offset=20)
    client.read_calls.clear()
    got = _send(api, ("scan.pdf", long_scan, "application/pdf"))
    assert got.status_code == 200, got.text
    assert len(client.read_calls) == 2
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert [p["page"] for p in versions[0]["pages"]] == list(range(1, 26))
    too_long = _blank(101)
    client.reads[too_long] = _markers(api, list(range(1, 21)))
    refused = _send(api, ("scan.pdf", too_long, "application/pdf"))
    assert refused.json()["code"] == "document_scan_too_long"


async def test_a_scan_without_each_page_of_its_printed_copy_is_refused(api: _Api) -> None:
    assert api.client is not None
    client = api.client
    client.pages = 3
    doc = _make(api, _form(api)["id"])
    scan = _blank(2)
    client.reads[scan] = _markers(api, [1, 2])
    got = _send(api, ("scan.pdf", scan, "application/pdf"))
    assert got.status_code == 422
    assert got.json()["code"] == "document_scan_incomplete"
    assert [e["field"] for e in got.json()["errors"]] == ["pages.3"]
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert len(versions) == 1


async def test_a_whole_scan_of_an_empty_print_makes_a_new_document(api: _Api) -> None:
    assert api.client is not None
    client = api.client
    client.pages = 2
    form = _form(api)
    api.as_(_MANAGER).post(f"/api/documents/forms/{form['id']}/print")
    scan = _blank(2)
    client.reads[scan] = _markers(api, [2, 1])
    got = _send(api, ("scan.pdf", scan, "application/pdf"))
    assert got.status_code == 200, got.text
    assert got.json()["created"] is True


async def test_a_printed_copy_without_page_numbers_is_not_checked(api: _Api) -> None:
    assert api.client is not None
    client = api.client
    client.pages = 3
    doc = _make(api, _form(api)["id"])
    found = dict(client.datasets[-1]["metadata"])
    scan = _blank(1)
    client.reads[scan] = ReadAnswer.model_validate(
        {
            "source": "markers",
            "metadata": found,
            "pages": [{"number": 1, "aligned": True, "symbol": {"data": found}}],
        }
    )
    assert _send(api, ("scan.pdf", scan, "application/pdf")).status_code == 200
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert len(versions) == 2


async def test_an_earlier_version_comes_back_and_the_title_changes(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    assert _upload(api).status_code == 200
    http = api.as_(_MANAGER)
    back = http.post(f"/api/documents/{doc['id']}/versions/1/restore")
    assert back.status_code == 200, back.text
    assert back.json()["current"] == 1
    renamed = http.patch(f"/api/documents/{doc['id']}", json={"title": "Stifte Dezember"})
    assert renamed.status_code == 200, renamed.text
    assert renamed.json()["title"] == "Stifte Dezember"
    old = http.get(f"/api/documents/{doc['id']}/pdf", params={"version": 2})
    assert old.status_code == 200


async def test_the_read_rule_and_the_filter(
    api: _Api, maker: async_sessionmaker[AsyncSession], seed: GuestSeed
) -> None:
    free = _make(api, _form(api)["id"])
    app_id = await _antrag(maker, seed)
    assert api.as_(_READER).get(f"/api/applications/{app_id}/pdf").status_code == 200
    async with maker() as session:
        element = await session.scalar(select(Document).where(Document.from_id == app_id))
    assert element is not None
    element_id = str(element.id)

    viewer = api.as_(_VIEWER)
    assert viewer.get("/api/documents").json()["total"] == 2
    forms = viewer.get("/api/documents", params={"segment": "forms"}).json()
    assert [d["id"] for d in forms["items"]] == [free["id"]]
    elements = viewer.get("/api/documents", params={"segment": "elements"}).json()
    assert [d["id"] for d in elements["items"]] == [element_id]
    found = viewer.get("/api/documents", params={"q": "handkasse"}).json()
    assert [d["id"] for d in found["items"]] == [free["id"]]

    reader = api.as_(_READER)
    assert [d["id"] for d in reader.get("/api/documents").json()["items"]] == [element_id]
    assert reader.get(f"/api/documents/{element_id}").json()["from"]["kind"] == "application"
    assert reader.get(f"/api/documents/{free['id']}").status_code == 404

    stranger = api.as_(_STRANGER)
    assert stranger.get("/api/documents").json()["total"] == 0
    assert stranger.get(f"/api/documents/{element_id}").status_code == 404


async def test_several_documents_download_as_one_zip(api: _Api) -> None:
    form_id = _form(api)["id"]
    first, second = _make(api, form_id), _make(api, form_id)
    ids = [first["id"], second["id"], first["id"]]
    got = api.as_(_VIEWER).post("/api/documents/download", json={"ids": ids})
    assert got.status_code == 200, got.text
    assert got.headers["content-type"] == "application/zip"
    assert "Dokumente.zip" in got.headers["content-disposition"]
    names = zipfile.ZipFile(io.BytesIO(got.content)).namelist()
    assert names == [f"{first['number']}_v1.pdf", f"{second['number']}_v1.pdf"]

    refused = api.as_(_READER).post("/api/documents/download", json={"ids": ids})
    assert refused.status_code == 404
    unknown = api.as_(_VIEWER).post("/api/documents/download", json={"ids": [str(uuid.uuid4())]})
    assert unknown.status_code == 404
    assert api.as_(_VIEWER).post("/api/documents/download", json={"ids": []}).status_code == 422


async def test_only_a_document_without_an_element_is_deleted(
    api: _Api, maker: async_sessionmaker[AsyncSession], seed: GuestSeed
) -> None:
    free = _make(api, _form(api)["id"])
    app_id = await _antrag(maker, seed)
    assert api.as_(_READER).get(f"/api/applications/{app_id}/pdf").status_code == 200
    async with maker() as session:
        element = await session.scalar(select(Document).where(Document.from_id == app_id))
    assert element is not None
    http = api.as_(_MANAGER)
    refused = http.delete(f"/api/documents/{element.id}")
    assert refused.status_code == 409
    assert refused.json()["code"] == "document_of_element"
    assert http.delete(f"/api/documents/{free['id']}").status_code == 204
    assert http.get(f"/api/documents/{free['id']}").status_code == 404
    assert all(free["id"] not in key for key in api.storage.blobs)


async def test_the_anonymization_keeps_the_document_of_its_antrag(
    api: _Api, maker: async_sessionmaker[AsyncSession], seed: GuestSeed
) -> None:
    """Spec 003358: the anonymization leaves the document and its versions as they are."""
    app_id = await _antrag(maker, seed)
    reader = api.as_(_READER)
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    async with maker() as session:
        applicant = await session.scalar(
            select(Applicant).where(Applicant.application_id == app_id)
        )
        assert applicant is not None
        applicant.name = "Luis Maier"
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    async with maker() as session:
        document = await session.scalar(select(Document).where(Document.from_id == app_id))
        assert document is not None
        before = (
            await session.execute(
                select(DocumentVersion.number, DocumentVersion.storage_key)
                .where(DocumentVersion.document_id == document.id)
                .order_by(DocumentVersion.number)
            )
        ).all()
    assert len(before) == 2
    stored = {key: api.storage.blobs[key] for _, key in before}
    async with maker() as session:
        await ApplicationsService(session).anonymize(app_id, actor="admin-sub")
    async with maker() as session:
        after = (
            await session.execute(
                select(DocumentVersion.number, DocumentVersion.storage_key)
                .where(DocumentVersion.document_id == document.id)
                .order_by(DocumentVersion.number)
            )
        ).all()
    assert after == before
    assert {key: api.storage.blobs[key] for _, key in after} == stored


async def test_the_assignments_name_each_antragsart(api: _Api, seed: GuestSeed) -> None:
    got = api.as_(_ADMIN).get("/api/admin/documents/assignments")
    assert got.status_code == 200, got.text
    kinds = {(a["kind"], a["applicationTypeId"]) for a in got.json()}
    assert ("application", str(seed.type_id)) in kinds
    assert ("protocol", None) in kinds
    assert api.as_(_MANAGER).get("/api/admin/documents/assignments").status_code == 403


async def test_a_document_shows_the_title_that_its_type_has_now(api: _Api) -> None:
    """(spec 003420): the title of the type beside the ID, read at the time of the read."""
    form = _form(api)
    doc = _make(api, form["id"])
    assert doc["typeTitle"] == "Ausgabe Handkasse"
    renamed = api.as_(_ADMIN).put(
        f"/api/admin/documents/forms/{form['id']}", json={**_FORM, "title": "Handkasse"}
    )
    assert renamed.status_code == 200, renamed.text
    read = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}").json()
    assert (read["type"], read["typeTitle"]) == ("VS-FIN-KAS-01", "Handkasse")


async def test_the_protocol_keeps_a_chair_signer(api: _Api, seed: GuestSeed) -> None:
    """(spec 003350): the signer ``chair`` saves; an unknown signer is 422."""
    http = api.as_(_ADMIN)
    rows = http.get("/api/admin/documents/assignments").json()
    protocol = next(a for a in rows if a["kind"] == "protocol")
    url = f"/api/admin/documents/assignments/{protocol['typeId']}"
    refused = http.put(url, json={"protocol": {"signatures": [{"role": "V", "signer": "x"}]}})
    assert refused.status_code == 422, refused.text
    saved = http.put(url, json={"protocol": {"signatures": [{"role": "V", "signer": "chair"}]}})
    assert saved.status_code == 200, saved.text
    assert saved.json()["protocol"]["signatures"][0]["signer"] == "chair"


def _stroke() -> str:
    out = io.BytesIO()
    Image.new("L", (40, 12), "white").save(out, "PNG")
    return base64.b64encode(out.getvalue()).decode()


def _scan_answer(pages: list[int | None]) -> ScanAnswer:
    image = _stroke()
    return ScanAnswer.model_validate(
        {
            "pages": [{"page": page, "aligned": page is not None} for page in pages],
            "fields": [
                {
                    "path": "/sections/0/fields/0/value",
                    "kind": "text",
                    "page": 1,
                    "state": "read",
                    "filled": True,
                    "ink": 0.04,
                    "image": image,
                },
                {
                    "path": "/sections/0/fields/1/value",
                    "kind": "text",
                    "page": 1,
                    "state": "read",
                    "filled": False,
                    "ink": 0.0,
                },
                {
                    "path": "/sections/0/fields/1/value#long",
                    "kind": "choice",
                    "page": 1,
                    "state": "read",
                    "filled": True,
                    "value": ["Bar"],
                    "ink": [0.2, 0.0],
                    "image": image,
                },
                {
                    "path": "/signatures/0",
                    "kind": "signature",
                    "page": 1,
                    "state": "read",
                    "filled": True,
                    "ink": 0.03,
                    "image": image,
                },
            ],
        }
    )


async def _examine(api: _Api, settings: Settings, maker: async_sessionmaker[AsyncSession]) -> int:
    assert api.client is not None
    ctx: dict[str, Any] = {
        "document_printer": printer(api.client, settings),
        "object_storage": api.storage,
        "settings": settings,
        "documents_sessionmaker": maker,
    }
    return await examine_scans(ctx)


async def test_a_scan_is_examined_and_shows_its_fields_with_handwriting(
    api: _Api, settings: Settings, maker: async_sessionmaker[AsyncSession]
) -> None:
    doc = _make(api, _form(api)["id"])
    assert api.client is not None
    client = api.client
    printed = client.datasets[-1]
    scan = _blank(1)
    client.reads[scan] = _markers(api, [1])
    assert _send(api, ("scan.pdf", scan, "application/pdf")).status_code == 200
    http = api.as_(_MANAGER)
    versions = http.get(f"/api/documents/{doc['id']}/versions").json()
    assert versions[0]["scanState"] == "pending"
    assert versions[0]["scanFields"] == []
    assert versions[1]["scanState"] is None

    client.scan_answer = _scan_answer([1])
    assert await _examine(api, settings, maker) == 1
    sent_pdf, sent = client.scan_calls[-1]
    assert sent == printed
    assert sent_pdf == http.get(f"/api/documents/{doc['id']}/pdf", params={"version": 2}).content
    versions = http.get(f"/api/documents/{doc['id']}/versions").json()
    assert versions[0]["scanState"] == "done"
    fields = versions[0]["scanFields"]
    assert [(f["index"], f["kind"], f["image"]) for f in fields] == [
        (0, "text", True),
        (2, "choice", True),
        (3, "signature", True),
    ]
    assert fields[0]["label"] == "Zweck"
    assert fields[1]["value"] == ["Bar"]
    assert all("ink" not in f for f in fields)

    image = http.get(f"/api/documents/{doc['id']}/versions/2/fields/3/image")
    assert image.status_code == 200
    assert image.headers["content-type"] == "image/png"
    assert http.get(f"/api/documents/{doc['id']}/versions/2/fields/1/image").status_code == 404
    stranger = api.as_(_STRANGER)
    assert stranger.get(f"/api/documents/{doc['id']}/versions/2/fields/3/image").status_code == 404

    assert await _examine(api, settings, maker) == 0
    assert api.as_(_MANAGER).delete(f"/api/documents/{doc['id']}").status_code == 204
    assert all(doc["id"] not in key for key in api.storage.blobs)


async def test_a_scan_of_an_empty_print_is_examined_with_the_dataset_of_its_revision(
    api: _Api, settings: Settings, maker: async_sessionmaker[AsyncSession]
) -> None:
    form = _form(api)
    api.as_(_MANAGER).post(f"/api/documents/forms/{form['id']}/print")
    assert api.client is not None
    client = api.client
    scan = _blank(1)
    found = dict(client.datasets[-1]["metadata"])
    client.reads[scan] = ReadAnswer.model_validate(
        {
            "source": "markers",
            "type": "VS-FIN-KAS-01",
            "version": "2026-12.1",
            "metadata": found,
            "pages": [{"number": 1, "aligned": True, "symbol": {"page": 1, "data": found}}],
        }
    )
    got = _send(api, ("scan.pdf", scan, "application/pdf"))
    assert got.status_code == 200, got.text
    client.scan_answer = _scan_answer([1])
    assert await _examine(api, settings, maker) == 1
    _, sent = client.scan_calls[-1]
    assert "d" not in sent["metadata"]
    assert (sent["type"], sent["version"]) == ("VS-FIN-KAS-01", "2026-12.1")


async def test_a_scan_that_fails_five_times_or_shows_no_page_gets_its_state(
    api: _Api, settings: Settings, maker: async_sessionmaker[AsyncSession]
) -> None:
    doc = _make(api, _form(api)["id"])
    assert api.client is not None
    client = api.client
    scan = _blank(1)
    client.reads[scan] = _markers(api, [1])
    assert _send(api, ("scan.pdf", scan, "application/pdf")).status_code == 200
    client.scan_error = DocumentServiceError("down", status=500)
    for _ in range(5):
        await _examine(api, settings, maker)
    http = api.as_(_MANAGER)
    assert http.get(f"/api/documents/{doc['id']}/versions").json()[0]["scanState"] == "failed"
    assert len(client.scan_calls) == 5

    other = _blank(2)
    client.reads[other] = _markers(api, [1])
    assert _send(api, ("scan.pdf", other, "application/pdf")).status_code == 200
    client.scan_error = None
    client.scan_answer = _scan_answer([None])
    await _examine(api, settings, maker)
    assert http.get(f"/api/documents/{doc['id']}/versions").json()[0]["scanState"] == "unreadable"

    third = _blank(3)
    client.reads[third] = _markers(api, [1])
    assert _send(api, ("scan.pdf", third, "application/pdf")).status_code == 200
    client.scan_error = DocumentServiceError("refused", status=422)
    await _examine(api, settings, maker)
    assert http.get(f"/api/documents/{doc['id']}/versions").json()[0]["scanState"] == "unreadable"


_OTHER_KEY = base64.b64encode(b"\x01" * 32).decode()


def _signed_by(api: _Api, name: str, key: str | None, signature: str = "valid") -> None:
    """Let the read of `_SCAN` name a signer (rule 000041 version 4)."""
    assert api.client is not None
    answer = api.client.reads[_SCAN]
    api.client.reads[_SCAN] = answer.model_copy(
        update={"signature": signature, "signer": ReadSigner(name=name, key=key)}
    )


def _check(api: _Api, who: Principal) -> Any:
    return api.as_(who).post(
        "/api/documents/check", files={"file": ("scan.pdf", _SCAN, "application/pdf")}
    )


async def test_a_version_stores_the_key_of_its_signer(
    api: _Api, settings: Settings, maker: async_sessionmaker[AsyncSession]
) -> None:
    doc = _make(api, _form(api)["id"])
    own = public_key(settings)
    head = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}").json()
    assert (head["signerKey"], head["signerOwn"]) == (own, True)
    _scan(api, document=True)
    _signed_by(api, "other-platform", _OTHER_KEY)
    assert _upload(api).status_code == 200
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert [(v["signerKey"], v["signerOwn"]) for v in versions] == [
        (_OTHER_KEY, False),
        (own, True),
    ]
    async with maker() as session:
        names = (
            await session.scalars(
                select(DocumentVersion.signer_name)
                .where(DocumentVersion.document_id == uuid.UUID(doc["id"]))
                .order_by(DocumentVersion.number)
            )
        ).all()
    assert names == ["test", "other-platform"]


async def test_a_check_stores_nothing_and_names_the_signer(
    api: _Api, settings: Settings, maker: async_sessionmaker[AsyncSession]
) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    _signed_by(api, "test", public_key(settings))
    async with maker() as session:
        audit = len((await session.scalars(select(AuditEntry))).all())

    got = _check(api, _VIEWER)
    assert got.status_code == 200, got.text
    body = got.json()
    assert body["signature"] == "valid"
    assert body["signer"] == {"name": "test", "key": public_key(settings), "own": True}
    assert body["sameFile"] is None
    assert body["document"] == {
        "id": doc["id"],
        "number": doc["number"],
        "title": doc["title"],
        "version": None,
    }
    assert body["type"]["key"] == "VS-FIN-KAS-01"
    assert (body["possible"], body["refusal"]) == (True, None)

    hidden = _check(api, _STRANGER).json()["document"]
    assert hidden == {"id": None, "number": None, "title": None, "version": None}
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert len(versions) == 1
    async with maker() as session:
        assert len((await session.scalars(select(AuditEntry))).all()) == audit


async def test_a_check_tells_the_refusal_and_an_unknown_key(api: _Api) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    _signed_by(api, "other-platform", _OTHER_KEY, "invalid")
    changed = _check(api, _VIEWER).json()
    assert (changed["possible"], changed["refusal"]) == (False, "document_signature_invalid")
    assert changed["signer"] == {"name": "other-platform", "key": _OTHER_KEY, "own": False}
    _signed_by(api, "nobody", None, "unknown_key")
    unknown = _check(api, _VIEWER).json()
    assert unknown["signer"] == {"name": "nobody", "key": None, "own": False}
    assert unknown["possible"] is True


async def test_an_upload_with_the_bytes_of_a_version_adds_no_version(api: _Api) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    assert _upload(api).status_code == 200
    again = _upload(api)
    assert again.status_code == 200, again.text
    assert (again.json()["created"], again.json()["document"]["id"]) == (False, doc["id"])
    versions = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert [v["number"] for v in versions] == [2, 1]
    same = _check(api, _VIEWER).json()["sameFile"]
    assert (same["id"], same["version"]) == (doc["id"], 2)
