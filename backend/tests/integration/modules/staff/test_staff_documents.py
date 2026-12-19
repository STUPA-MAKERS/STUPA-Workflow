"""The documents of the feature Personal on a real Postgres.

(spec 003612, 003623) the document of a request and its assignment. (spec 003624) the
month record. (spec 003621) a correction makes a new version. (spec 003625, 003304) the
read rule. (spec 003628) the worker deletes the documents with their data.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, date, datetime
from typing import Any

import pytest
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.admin.site_config_service import SiteConfigService
from app.modules.document_pages.reading import DocumentReader
from app.modules.document_pages.types import DocumentTypes, TypeTexts
from app.modules.document_store.client import DocumentServiceError
from app.modules.document_store.models import Document, DocumentType
from app.modules.document_store.service import DocumentStore
from app.modules.site_config.features import FeatureSwitches
from app.modules.site_config.models import SiteConfigVersion
from app.modules.staff.access import MANAGE
from app.modules.staff.documents import StaffDocuments, make_pending
from app.modules.staff.models import StaffAbsence, StaffEmployment, StaffMonth
from app.modules.staff.privacy import staff_export
from app.modules.staff.schemas import EntryIn
from app.modules.todos.service import TodoService
from app.settings import Settings, get_settings
from tests._support.document_service import FakeDocumentClient, printer, rows
from tests._support.memory_storage import MemoryStorage
from tests.integration.modules.staff.test_staff import (
    World,
    _absences,
    _account,
    _kind,
    _span,
    _staff,
    session,
    world,
)

__all__ = ["session", "world"]

pytestmark = pytest.mark.integration

ZONE = "Europe/Berlin"


@pytest.fixture
async def switches(session: AsyncSession) -> AsyncIterator[None]:
    """Switch the feature Personal on; the feature documents is on by default."""
    await SiteConfigService(session).put_features(FeatureSwitches(staff=True), "test")
    await session.flush()
    yield
    await session.rollback()
    await session.execute(delete(SiteConfigVersion))
    await session.commit()


class Desk:
    """The fake document service, a storage and the maker of the documents."""

    def __init__(self, db: AsyncSession) -> None:
        self.client = FakeDocumentClient()
        self.storage = MemoryStorage()
        settings: Settings = get_settings()
        self.store = DocumentStore(
            db,
            storage=self.storage,
            printer=printer(self.client, settings),
            settings=settings,
        )
        self.documents = StaffDocuments(self.store, ZONE)

    async def make(self) -> int:
        return await make_pending(self.documents)

    def data(self, at: int = -1) -> dict[str, Any]:
        return self.client.datasets[at]["data"]


@pytest.fixture
def desk(session: AsyncSession, switches: None) -> Desk:
    return Desk(session)


async def _assign(db: AsyncSession, kind: str, key: str) -> None:
    row = await db.scalar(select(DocumentType).where(DocumentType.kind == kind))
    assert row is not None
    await DocumentTypes(db).save(row, TypeTexts(key, "2026-12", "Formular", {}), "test")


async def _approved(db: AsyncSession, w: World) -> uuid.UUID:
    await _staff(db, w.employee).settings()
    vacation = await _kind(db, "vacation")
    made = await _absences(db, w.employee).create(
        w.employment, _span(vacation, date(2026, 7, 6), date(2026, 7, 8), lastHalf=True)
    )
    await _absences(db, w.approver).approve(made.id)
    return made.id


async def test_an_approval_makes_the_document_only_with_the_assignment(
    session: AsyncSession, world: World, desk: Desk
) -> None:
    first = await _approved(session, world)
    assert await desk.make() == 1
    absence = await session.get(StaffAbsence, first)
    assert absence is not None
    assert absence.document_id is None
    assert not absence.document_pending
    assert desk.client.datasets == []

    await _assign(session, "staff_request", "VS-PER-01")
    vacation = await _kind(session, "vacation")
    made = await _absences(session, world.employee).create(
        world.employment, _span(vacation, date(2026, 8, 3), date(2026, 8, 4), firstHalf=True)
    )
    await _absences(session, world.approver).approve(made.id)
    assert await desk.make() == 1
    second = await session.get(StaffAbsence, made.id)
    assert second is not None
    assert second.document_id is not None
    dataset = desk.client.datasets[-1]
    assert dataset["type"] == "VS-PER-01"
    assert dataset["version"] == "2026-12"
    assert dataset["data"]["title"] == "Formular"
    fields = {label: value for _title, label, value in rows(dataset["data"])}
    assert fields["Beschäftigte Person"] == "employee"
    assert fields["Art"] == "Urlaub"
    assert fields["Halbe Tage"] == "2026-08-03 (halber Tag)"
    assert str(fields["Beantragt von"]).startswith("employee, 2")
    assert str(fields["Genehmigt von"]).startswith("approver, 2026-06-10 12:00")
    assert "signatures" not in dataset["data"]


async def test_a_decision_stands_while_the_document_service_does_not_answer(
    session: AsyncSession, world: World, desk: Desk
) -> None:
    await _assign(session, "staff_request", "VS-PER-01")
    desk.client.error = DocumentServiceError("down", status=503)
    absence_id = await _approved(session, world)
    assert await desk.make() == 0
    absence = await session.get(StaffAbsence, absence_id)
    assert absence is not None
    assert (absence.state, absence.document_pending, absence.document_id) == (
        "approved",
        True,
        None,
    )
    desk.client.error = None
    assert await desk.make() == 1
    assert absence.document_id is not None


async def _signed_month(db: AsyncSession, w: World, *, closer: str = "employee") -> StaffMonth:
    staff = _staff(db, w.employee)
    await staff.settings()
    await staff.add_entry(
        w.employment,
        EntryIn(
            beginsAt=datetime(2026, 5, 4, 6, 0, tzinfo=UTC),
            endsAt=datetime(2026, 5, 4, 14, 30, tzinfo=UTC),
            breakMinutes=30,
        ),
    )
    sickness = await _kind(db, "ist_equals_soll")
    await _absences(db, w.manager).create(
        w.employment, _span(sickness, date(2026, 5, 5), date(2026, 5, 5))
    )
    await _staff(db, w.employee if closer == "employee" else w.manager).close_month(
        w.employment, 2026, 5
    )
    await _staff(db, w.approver).sign_off_month(w.employment, 2026, 5)
    month = await db.scalar(select(StaffMonth).where(StaffMonth.employment_id == w.employment))
    assert month is not None
    return month


async def test_the_month_record_lists_the_days_and_names_two_persons(
    session: AsyncSession, world: World, desk: Desk
) -> None:
    month = await _signed_month(session, world, closer="manager")
    assert await desk.make() == 1
    assert month.document_id is not None
    dataset = desk.client.datasets[-1]
    assert "type" not in dataset
    data = dataset["data"]
    assert data["title"] == "Monatsnachweis"
    table = next(s for s in data["sections"] if s["kind"] == "table")
    assert len(table["rows"]) == 31
    assert [c["label"] for c in table["columns"]][:3] == ["Datum", "Beginn", "Ende"]
    monday = table["rows"][3]
    assert (monday["date"], monday["begin"], monday["end"], monday["ist"]) == (
        "2026-05-04",
        "08:00",
        "16:30",
        "8:00",
    )
    # A kind without a decision shows only as absent (spec 003624).
    assert table["rows"][4]["absence"] == "abwesend"
    signatures = [(label, value) for title, label, value in rows(data) if title == "Unterschriften"]
    assert [label for label, _ in signatures] == ["Abgeschlossen von", "Gegengezeichnet von"]
    assert str(signatures[0][1]).startswith("manager, ")
    assert str(signatures[1][1]).startswith("approver, ")
    assert "signatures" not in data


async def test_a_correction_of_a_signed_off_month_makes_a_second_version(
    session: AsyncSession, world: World, desk: Desk
) -> None:
    month = await _signed_month(session, world)
    await desk.make()
    assert month.document_id is not None
    document = await session.get(Document, month.document_id)
    assert document is not None
    fix = EntryIn(
        beginsAt=datetime(2026, 5, 6, 6, 0, tzinfo=UTC),
        endsAt=datetime(2026, 5, 6, 10, 0, tzinfo=UTC),
        reason="forgotten",
    )
    await _staff(session, world.manager).add_entry(world.employment, fix)
    assert month.document_pending
    assert await desk.make() == 1
    assert month.state == "signed_off"
    assert sorted(v.number for v in await desk.store.versions(document)) == [1, 2]
    named = [(label, value) for title, label, value in rows(desk.data()) if title == "Korrekturen"]
    assert [value for _label, value in named] == ["forgotten"]
    assert str(named[0][0]).startswith("manager, ")


async def test_a_document_of_the_feature_opens_only_by_the_rule_of_the_feature(
    session: AsyncSession, world: World, desk: Desk
) -> None:
    month = await _signed_month(session, world)
    await desk.make()
    assert month.document_id is not None
    document = await session.get(Document, month.document_id)
    assert document is not None
    reader = DocumentReader(session, TodoService(session))
    wide = await _account(session, "wide", "org.document.view", "org.document.manage")
    assert not await reader.readable(document, wide)
    assert not await reader.manages(document, wide)
    listed, total = await reader.page(wide, segment="all", limit=50, offset=0)
    assert (listed, total) == ([], 0)
    assert await reader.readable(document, world.employee)
    assert not await reader.manages(document, world.employee)
    assert await reader.readable(document, world.approver)
    assert not await reader.manages(document, world.approver)
    assert await reader.manages(document, world.manager)
    other = await _account(session, "other", MANAGE)
    assert await reader.manages(document, other)
    employment = await session.get(StaffEmployment, world.employment)
    assert employment is not None
    exported = await staff_export(session, [employment.principal_id])
    assert exported["months"]
    assert "documents" not in exported
    await SiteConfigService(session).put_features(FeatureSwitches(staff=False), "test")
    await session.flush()
    assert not await reader.readable(document, world.employee)


async def test_the_worker_deletes_the_documents_with_their_data(
    session: AsyncSession, world: World, desk: Desk, migrated: tuple[str, str]
) -> None:
    from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

    from worker import staff as jobs

    month = await _signed_month(session, world)
    await desk.make()
    document_id = month.document_id
    assert document_id is not None
    assert desk.storage.blobs
    await session.commit()
    eng = create_async_engine(migrated[1])
    ctx = {
        "staff_sessionmaker": async_sessionmaker(eng, expire_on_commit=False),
        "object_storage": desk.storage,
    }
    assert await jobs.purge_staff_data(ctx, datetime(2029, 1, 2, tzinfo=UTC)) == 1
    await eng.dispose()
    session.expire_all()
    assert await session.get(Document, document_id) is None
    assert not desk.storage.blobs
