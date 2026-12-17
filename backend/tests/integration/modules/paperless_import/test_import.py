"""The scan import from Paperless on a real Postgres, with Paperless and the service faked.

(spec 003460) the switch and the three tags gate each call. (spec 003461) the tags of the
admin page differ. (spec 003462) the interval and the batch, the newest first.
(spec 003463) a scan goes the path of an upload; a scan without ``d`` makes a document.
(spec 003464) the marks and the note of a refusal. (spec 003465) an outage is tried five
times. (spec 003466) a run without the write right stops. (spec 003467) a document is never
imported twice. (spec 003468) the same file adds no version. (spec 003469) the version
names its Paperless document and the document links it. (spec 003470) the origin
``paperless``. (spec 003471) the audit entries of the system. (spec 003472) malware.
(spec 003473) the state of the last run.
"""

from __future__ import annotations

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import pytest
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.audit.models import AuditEntry
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.document_store.client import DocumentServiceError, ReadAnswer
from app.modules.document_store.models import DocumentVersion
from app.modules.paperless import links as paperless_links
from app.modules.paperless.connection import ConnectionService
from app.modules.paperless.links import document_ref
from app.modules.paperless.models import PaperlessImport, PaperlessSettings
from app.modules.todos.models import Link
from app.settings import Settings
from app.shared.errors import UnsupportedMediaTypeError
from tests._support.document_service import printer
from tests._support.paperless_fakes import BASE_URL, HOST, TOKEN, FakePaperless
from tests.integration.modules.document_pages.test_documents import (
    _MANAGER,
    _SCAN,
    _Api,
    _form,
    _make,
    _scan,
    _upload,
)
from worker import paperless_import as import_run
from worker.paperless_import import ImportRun, Outcome

pytestmark = pytest.mark.integration

INBOX, DONE, REFUSED = 1, 2, 3
_NOW = datetime(2026, 12, 14, 10, 0, tzinfo=UTC)


@pytest.fixture
def paperless(monkeypatch: pytest.MonkeyPatch, settings: Settings) -> FakePaperless:
    fake = FakePaperless()
    fake.names["tags"] = {"Workflow": INBOX, "Übernommen": DONE, "Abgelehnt": REFUSED}
    allowed = settings.model_copy(update={"paperless_host_allowlist": [HOST]})
    monkeypatch.setattr(
        paperless_links,
        "connection_of",
        lambda session: ConnectionService(session, allowed, _factory(fake)),
    )
    return fake


def _factory(fake: FakePaperless) -> Any:
    return lambda base_url, token, allowlist: fake.client(base_url, token, allowlist)


async def _connect(maker: async_sessionmaker[AsyncSession], **values: Any) -> None:
    async with maker() as session:
        actor = await session.scalar(
            select(PrincipalRow.id).where(PrincipalRow.sub == _MANAGER.sub)
        )
        row = {
            "base_url": BASE_URL,
            "token": TOKEN,
            "import_enabled": True,
            "import_tag_inbox": INBOX,
            "import_tag_done": DONE,
            "import_tag_refused": REFUSED,
            "import_actor": actor,
            **values,
        }
        await session.execute(
            insert(PaperlessSettings)
            .values(id=1, **row)
            .on_conflict_do_update(index_elements=[PaperlessSettings.id], set_=row)
        )
        await session.commit()


def _runner(
    api: _Api,
    maker: async_sessionmaker[AsyncSession],
    settings: Settings,
    fake: FakePaperless,
    now: datetime = _NOW,
) -> ImportRun:
    assert api.client is not None
    return ImportRun(
        maker,
        settings.model_copy(update={"paperless_host_allowlist": [HOST]}),
        api.storage,
        printer(api.client, settings),
        now,
        _factory(fake),
    )


def _scanned(fake: FakePaperless, number: int, data: bytes = _SCAN) -> None:
    fake.documents[number] = {
        "id": number,
        "title": f"Scan {number}",
        "created": "2026-12-13",
        "document_type": None,
        "tags": [INBOX],
    }
    fake.originals[number] = data


async def _versions(maker: async_sessionmaker[AsyncSession]) -> list[DocumentVersion]:
    async with maker() as session:
        return list(
            (await session.scalars(select(DocumentVersion).order_by(DocumentVersion.number))).all()
        )


async def test_the_switch_and_each_tag_gate_each_call(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    await _connect(maker, import_enabled=False)
    assert await _runner(api, maker, settings, paperless).run() is None
    await _connect(maker, import_tag_refused=None)
    assert await _runner(api, maker, settings, paperless).run() is None
    assert paperless.requests == []


async def test_a_scan_becomes_a_version_and_gets_the_done_tag(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    _scanned(paperless, 40)
    await _connect(maker)

    outcome = await _runner(api, maker, settings, paperless).run()

    assert outcome == Outcome(accepted=1, refused=0)
    versions = await _versions(maker)
    assert [(v.number, v.origin, v.paperless_id) for v in versions] == [
        (1, "generated", None),
        (2, "paperless", 40),
    ]
    assert versions[1].signature == "valid"
    assert DONE in paperless.documents[40]["tags"]
    assert INBOX in paperless.documents[40]["tags"]
    shown = api.as_(_MANAGER).get(f"/api/documents/{doc['id']}/versions").json()
    assert shown[0]["origin"] == "paperless"
    assert shown[0]["paperlessUrl"] == f"{BASE_URL}/documents/40/details"
    async with maker() as session:
        link = await session.scalar(select(Link).where(Link.a_kind.in_(("document", "paperless"))))
        assert link is not None
        assert {link.a_id, link.b_id} == {uuid.UUID(doc["id"]), document_ref(40)}
        entries = (
            await session.scalars(
                select(AuditEntry).where(AuditEntry.action == "paperless_imported")
            )
        ).all()
        assert [(e.actor, e.data["paperlessId"]) for e in entries] == [("system", 40)]
        row = await session.get(PaperlessSettings, 1)
        assert row is not None
        assert (row.import_started_at, row.import_accepted, row.import_error) == (_NOW, 1, None)


async def test_a_scan_without_d_makes_a_new_document(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    form = _form(api)
    api.as_(_MANAGER).post(f"/api/documents/forms/{form['id']}/print")
    _scan(api, document=False)
    _scanned(paperless, 41)
    await _connect(maker)

    assert await _runner(api, maker, settings, paperless).run() == Outcome(accepted=1)
    assert [(v.number, v.origin) for v in await _versions(maker)] == [(1, "paperless")]


async def test_an_unknown_revision_is_refused_with_its_note(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    assert api.client is not None
    answer = api.client.reads[_SCAN]
    metadata = {**(answer.metadata or {}), "r": answer.metadata and answer.metadata["t"]}
    api.client.reads[_SCAN] = answer.model_copy(update={"metadata": metadata})
    _scanned(paperless, 42)
    await _connect(maker)

    outcome = await _runner(api, maker, settings, paperless).run()

    assert outcome == Outcome(accepted=0, refused=1)
    assert [v.origin for v in await _versions(maker)] == ["generated"]
    assert REFUSED in paperless.documents[42]["tags"]
    assert paperless.notes[42] == ["document_not_recognized: no_revision"]
    async with maker() as session:
        found = await session.get(PaperlessImport, 42)
        assert found is not None
        assert (found.result, found.code, found.marked) == (
            "refused",
            "document_not_recognized: no_revision",
            True,
        )


async def test_a_processed_document_is_never_read_again(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    _scanned(paperless, 43)
    await _connect(maker)
    await _runner(api, maker, settings, paperless).run()
    paperless.documents[43]["tags"] = [INBOX]
    assert api.client is not None
    reads = len(api.client.read_calls)

    later = _NOW + timedelta(minutes=5)
    assert await _runner(api, maker, settings, paperless, later).run() == Outcome()

    assert len(api.client.read_calls) == reads
    assert len(await _versions(maker)) == 2


async def test_an_outage_counts_attempts_and_the_fifth_refuses(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    assert api.client is not None
    api.client.read_error = DocumentServiceError("down", status=503)
    _scanned(paperless, 44)
    await _connect(maker)

    for minute in range(4):
        moment = _NOW + timedelta(minutes=5 * minute)
        assert await _runner(api, maker, settings, paperless, moment).run() == Outcome()
    async with maker() as session:
        found = await session.get(PaperlessImport, 44)
        assert found is not None
        assert (found.result, found.attempts) == ("pending", 4)
    assert paperless.documents[44]["tags"] == [INBOX]

    fifth = _NOW + timedelta(minutes=20)
    assert await _runner(api, maker, settings, paperless, fifth).run() == Outcome(refused=1)
    assert paperless.notes[44] == ["import_failed: document_service"]
    assert REFUSED in paperless.documents[44]["tags"]


async def test_a_later_run_takes_a_scan_after_the_outage(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    _scanned(paperless, 45)
    paperless.original_status = 502
    await _connect(maker)
    assert await _runner(api, maker, settings, paperless).run() == Outcome()
    assert paperless.documents[45]["tags"] == [INBOX]

    paperless.original_status = None
    later = _NOW + timedelta(minutes=5)
    assert await _runner(api, maker, settings, paperless, later).run() == Outcome(accepted=1)


async def test_a_run_without_the_write_right_imports_nothing(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    _scanned(paperless, 46)
    paperless.permissions = ["documents.view_document"]
    await _connect(maker)

    outcome = await _runner(api, maker, settings, paperless).run()

    assert outcome == Outcome(error="paperless_no_write_right")
    assert len(await _versions(maker)) == 1
    async with maker() as session:
        row = await session.get(PaperlessSettings, 1)
        assert row is not None
        assert row.import_error == "paperless_no_write_right"


async def test_a_refused_mark_stops_the_run_and_a_later_run_marks_it(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _make(api, _form(api)["id"])
    _scan(api, document=True)
    _scanned(paperless, 47)
    paperless.mark_status = 403
    await _connect(maker)

    outcome = await _runner(api, maker, settings, paperless).run()

    assert outcome == Outcome(error="paperless_no_write_right")
    assert paperless.documents[47]["tags"] == [INBOX]
    paperless.mark_status = None
    later = _NOW + timedelta(minutes=5)
    await _runner(api, maker, settings, paperless, later).run()
    assert DONE in paperless.documents[47]["tags"]
    assert len(await _versions(maker)) == 2


async def test_the_bytes_of_an_existing_version_add_no_version(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    doc = _make(api, _form(api)["id"])
    _scan(api, document=True)
    assert _upload(api).status_code == 200
    _scanned(paperless, 48)
    await _connect(maker)

    assert await _runner(api, maker, settings, paperless).run() == Outcome(accepted=1)

    assert [v.origin for v in await _versions(maker)] == ["generated", "uploaded"]
    assert DONE in paperless.documents[48]["tags"]
    async with maker() as session:
        found = await session.get(PaperlessImport, 48)
        assert found is not None
        assert found.document_id == uuid.UUID(doc["id"])
        assert await session.scalar(select(Link).where(Link.b_id == document_ref(48))) or (
            await session.scalar(select(Link).where(Link.a_id == document_ref(48)))
        )


async def test_malware_is_refused_and_nothing_is_stored(
    api: _Api,
    maker: async_sessionmaker[AsyncSession],
    settings: Settings,
    paperless: FakePaperless,
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    async def infected(_data: bytes, _settings: Settings) -> None:
        raise UnsupportedMediaTypeError("File rejected by virus scan: Eicar")

    monkeypatch.setattr(import_run.scanner, "scan_or_raise", infected)
    _scanned(paperless, 49)
    await _connect(maker)

    assert await _runner(api, maker, settings, paperless).run() == Outcome(refused=1)
    assert paperless.notes[49] == ["malware_found"]
    assert await _versions(maker) == []
    assert not any(key.startswith("documents/") for key in api.storage.blobs)


async def test_the_interval_and_the_batch_take_the_newest_first(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    for number in (50, 51, 52):
        _scanned(paperless, number, b"%PDF-1.7 other " + bytes([number]))
    assert api.client is not None
    api.client.reads.update(
        {
            paperless.originals[number]: ReadAnswer.model_validate(
                {"source": "none", "signature": "absent"}
            )
            for number in (50, 51, 52)
        }
    )
    await _connect(maker, import_interval=10, import_batch=2)

    assert await _runner(api, maker, settings, paperless).run() == Outcome(refused=2)
    assert {52, 51} <= set(paperless.notes)
    soon = _NOW + timedelta(minutes=5)
    assert await _runner(api, maker, settings, paperless, soon).run() is None
    later = _NOW + timedelta(minutes=10)
    assert await _runner(api, maker, settings, paperless, later).run() == Outcome(refused=1)
    assert paperless.notes[50] == ["document_not_recognized: no_source"]


async def test_the_admin_page_shows_the_run_and_the_refusals(
    api: _Api, maker: async_sessionmaker[AsyncSession], settings: Settings, paperless: FakePaperless
) -> None:
    _scanned(paperless, 53, b"%PDF-1.7 unknown")
    assert api.client is not None
    api.client.reads[b"%PDF-1.7 unknown"] = ReadAnswer.model_validate(
        {"source": "none", "signature": "absent"}
    )
    await _connect(maker)
    await _runner(api, maker, settings, paperless).run()
    admin = Principal(
        sub=_MANAGER.sub, roles=["member"], permissions={"org.admin.integration.manage"}
    )
    state = api.as_(admin).get("/api/admin/paperless/import")

    assert state.status_code == 200, state.text
    body = state.json()
    assert (body["accepted"], body["refused"], body["error"]) == (0, 1, None)
    assert [(r["paperlessId"], r["code"]) for r in body["refusals"]] == [
        (53, "document_not_recognized: no_source")
    ]
