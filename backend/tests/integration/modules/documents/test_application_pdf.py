"""The PDF export of an Antrag on a real Postgres.

(spec 000880) a reader of the Antrag downloads it, a stranger gets
the gate of the detail page. (spec 000882) the PDF of an observer has no ``isPII`` answer and
no applicant e-mail. (spec 000883) the download name is ``Antrag_<Titel>_<Datum>.pdf``.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import UTC, datetime, timedelta

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import Engine, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.deps import get_current_applicant, get_current_principal, get_session
from app.modules.admin.service.forms import FormVersionWriter
from app.modules.application_types.models import ApplicationType
from app.modules.applications.models import ApplicationDecision
from app.modules.applications.router import get_comment_mail_sender, get_magic_link_sender
from app.modules.applications.schemas import ApplicationCreate
from app.modules.applications.service import ApplicationsService
from app.modules.auth.principal import Applicant, Principal
from app.modules.document_store.client import DatasetRejected, DocumentServiceError, FieldError
from app.modules.documents.router import get_pdf_service
from app.modules.documents.service import ApplicationPdfService
from app.modules.forms.schemas import FormVersionCreate
from app.modules.voting.models import Vote
from app.settings import Settings
from app.shared.config_schemas import FormFieldDef
from tests._support.document_service import FakeDocumentClient, printer, rows
from tests._support.guest_apps import GuestSeed, build_api, guest_settings, seed_guest_flow
from tests._support.memory_storage import MemoryStorage

pytestmark = pytest.mark.integration

_STORAGE = MemoryStorage()
_OWNER = Principal(sub="owner-sub", roles=["member"], email="luis@example.org", display_name="Luis")
_STRANGER = Principal(sub="other-sub", roles=["member"], email="other@example.org")
_READER = Principal(
    sub="reader-sub", roles=["member"], permissions={"application.read"}, email="r@example.org"
)
_ADRIAN = "adrian@example.org"


@pytest.fixture
async def maker(
    migrated: tuple[str, str], engine: Engine
) -> AsyncIterator[async_sessionmaker[AsyncSession]]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@pytest.fixture
def settings(migrated: tuple[str, str]) -> Settings:
    return guest_settings(migrated[1])


@pytest.fixture
async def seed(maker: async_sessionmaker[AsyncSession]) -> GuestSeed:
    seed = await seed_guest_flow(maker)
    async with maker() as session:
        await FormVersionWriter(session).create_form_version(
            seed.type_id,
            FormVersionCreate(
                fields=[
                    FormFieldDef(key="title", type="text", label={"de": "Titel"}, required=True),
                    FormFieldDef(key="zweck", type="text", label={"de": "Zweck"}),
                    FormFieldDef.model_validate(
                        {"key": "iban", "type": "text", "label": {"de": "IBAN"}, "isPII": True}
                    ),
                ],
                activate=True,
            ),
            "tester",
        )
    return seed


async def _create(maker: async_sessionmaker[AsyncSession], seed: GuestSeed) -> uuid.UUID:
    payload = ApplicationCreate.model_validate(
        {
            "typeId": str(seed.type_id),
            "data": {
                "title": "Druckauftrag: Plakate",
                "zweck": "Werbung",
                "iban": "DE02120300000000202051",
            },
            "applicantEmail": _OWNER.email,
            "applicantName": "Luis Meyer",
        }
    )
    async with maker() as session:
        app, _ = await ApplicationsService(session).create(
            payload, actor=_OWNER.sub, email_confirmed=True
        )
        return app.id


def _client(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    client: FakeDocumentClient,
    principal: Principal | None,
    applicant: Applicant | None = None,
) -> TestClient:
    async def _no_mail(*_args: object) -> None:
        return None

    api = build_api(migrated[1], settings, monkeypatch)

    async def _pdf_service() -> AsyncIterator[ApplicationPdfService]:
        async for session in api.dependency_overrides[get_session]():
            yield ApplicationPdfService(
                session, storage=_STORAGE, printer=printer(client, settings), settings=settings
            )

    api.dependency_overrides[get_current_principal] = lambda: principal
    api.dependency_overrides[get_current_applicant] = lambda: applicant
    api.dependency_overrides[get_magic_link_sender] = lambda: _no_mail
    api.dependency_overrides[get_comment_mail_sender] = lambda: _no_mail
    api.dependency_overrides[get_pdf_service] = _pdf_service
    return TestClient(api)


async def test_a_reader_downloads_the_antrag_with_every_field(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
) -> None:
    """+: the PDF streams with its name; the reader sees the PII field.

    Specs: (spec 000880), (spec 000883).
    """
    app_id = await _create(maker, seed)
    client = FakeDocumentClient()
    reader = _client(migrated, settings, monkeypatch, client, _READER)
    response = reader.get(f"/api/applications/{app_id}/pdf")
    assert response.status_code == 200, response.text
    assert response.headers["content-type"] == "application/pdf"
    assert response.content.startswith(b"%PDF")
    disposition = response.headers["content-disposition"]
    assert disposition.startswith("attachment;")
    assert "Antrag_Druckauftrag_Plakate_" in disposition
    dataset = client.datasets[0]
    assert "type" not in dataset
    found = [(label, value) for _, label, value in rows(dataset["data"])]
    assert ("Zweck", "Werbung") in found
    assert ("IBAN", "DE02120300000000202051") in found
    applicant = {"kind": "link", "text": "Luis Meyer\nluis@example.org"}
    assert ("Antragsteller", applicant | {"link": "mailto:luis@example.org"}) in found


async def test_the_decision_names_only_the_gremium_of_its_vote(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
) -> None:
    """(spec 000881): no Gremium in the head; the Beschluss names the Gremium of its vote."""
    app_id = await _create(maker, seed)
    client = FakeDocumentClient()
    reader = _client(migrated, settings, monkeypatch, client, _READER)

    async with maker() as session:
        manual = ApplicationDecision(application_id=app_id, decided_by="someone")
        session.add(manual)
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    first = rows(client.datasets[-1]["data"])
    assert any(section == "Beschluss" for section, _, _ in first)
    assert all(label != "Gremium" for _, label, _ in first)

    async with maker() as session:
        vote = Vote(
            application_id=app_id, eligible_group=str(seed.gremium_id), config={}, status="closed"
        )
        session.add(vote)
        await session.flush()
        old = await session.get(ApplicationDecision, manual.id)
        assert old is not None
        old.superseded_at = datetime.now(UTC)
        await session.flush()
        session.add(ApplicationDecision(application_id=app_id, vote_id=vote.id))
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    found = rows(client.datasets[-1]["data"])
    assert [r for r in found if r[1] == "Gremium"] == [("Beschluss", "Gremium", "G")]
    assert ("Beschluss", "Ergebnis", "Angenommen") in found


async def test_a_vote_without_a_decision_row_still_gives_the_beschluss(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
) -> None:
    """(spec 000881): the newest closed vote is the decision when no decision row exists."""
    app_id = await _create(maker, seed)
    client = FakeDocumentClient()
    reader = _client(migrated, settings, monkeypatch, client, _READER)
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    assert all(section != "Beschluss" for section, _, _ in rows(client.datasets[-1]["data"]))

    start = datetime.now(UTC)
    common = {"application_id": app_id, "eligible_group": str(seed.gremium_id), "config": {}}
    async with maker() as session:
        session.add_all(
            [
                Vote(**common, status="closed", result="passed", closed_at=start),
                Vote(**common, status="cancelled", closed_at=start + timedelta(minutes=5)),
            ]
        )
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    found = rows(client.datasets[-1]["data"])
    assert ("Beschluss", "Gremium", "G") in found
    assert ("Beschluss", "Ergebnis", "Angenommen") in found
    assert ("Beschluss", "Bewilligter Betrag", "wie beantragt") in found

    async with maker() as session:
        later = start + timedelta(minutes=10)
        session.add(Vote(**common, status="closed", result="rejected", closed_at=later))
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    found = rows(client.datasets[-1]["data"])
    assert ("Beschluss", "Ergebnis", "Abgelehnt") in found
    assert all(label != "Bewilligter Betrag" for _, label, _ in found)

    async with maker() as session:
        latest = start + timedelta(minutes=15)
        session.add(Vote(**common, status="closed", result="tie", closed_at=latest))
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    found = rows(client.datasets[-1]["data"])
    assert ("Beschluss", "Ergebnis", "Abgelehnt") in found
    assert "Stimmengleichheit" not in str(client.datasets[-1]["data"])


async def test_the_rows_of_the_antragsart_add_the_signature_section(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
) -> None:
    """(spec 003009): no signature section with an empty list, the rows of the type with one."""
    app_id = await _create(maker, seed)
    client = FakeDocumentClient()
    reader = _client(migrated, settings, monkeypatch, client, _READER)
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    assert "signatures" not in client.datasets[-1]["data"]
    async with maker() as session:
        await session.execute(
            update(ApplicationType)
            .where(ApplicationType.id == seed.type_id)
            .values(
                signature_rows=[
                    {"label": "Geprüft", "signer": "Kasse"},
                    {"label": "Frei", "signer": "Vorsitz"},
                ],
            )
        )
        await session.commit()
    assert reader.get(f"/api/applications/{app_id}/pdf").status_code == 200
    assert client.datasets[-1]["data"]["signatures"] == [
        {"role": "Geprüft", "name": "Kasse"},
        {"role": "Frei", "name": "Vorsitz"},
    ]


async def test_a_stranger_gets_the_gate_of_the_detail_page(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
) -> None:
    """(spec 000880): without read access there is no PDF and no render."""
    app_id = await _create(maker, seed)
    client = FakeDocumentClient()
    stranger = _client(migrated, settings, monkeypatch, client, _STRANGER)
    assert stranger.get(f"/api/applications/{app_id}/pdf").status_code == 403
    missing = stranger.get(f"/api/applications/{uuid.uuid4()}/pdf")
    assert missing.status_code in {403, 404}
    assert client.datasets == []


async def test_an_observer_gets_no_pii_and_no_applicant_mail(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
) -> None:
    """(spec 000882): the observer PDF follows the observer view."""
    app_id = await _create(maker, seed)
    client = FakeDocumentClient()
    owner = _client(migrated, settings, monkeypatch, client, _OWNER)
    assert owner.post(f"/api/applications/{app_id}/observers", json={"email": _ADRIAN}).is_success
    observer = _client(migrated, settings, monkeypatch, client, None, Applicant(email=_ADRIAN))
    response = observer.get(f"/api/applications/{app_id}/pdf")
    assert response.status_code == 200, response.text
    data = client.datasets[-1]["data"]
    found = rows(data)
    assert "DE02120300000000202051" not in str(data)
    assert ("IBAN", "(nicht sichtbar)") in {(label, value) for _, label, value in found}
    assert "luis@example.org" not in str(data)
    assert ("Antrag", "Antragsteller", "Luis Meyer") in found


@pytest.mark.parametrize(
    ("error", "status"),
    [
        (DatasetRejected((FieldError(path="/data/title", message="too long"),)), 422),
        (DocumentServiceError("down"), 503),
    ],
)
async def test_a_render_error_is_a_problem(
    migrated: tuple[str, str],
    settings: Settings,
    monkeypatch: pytest.MonkeyPatch,
    maker: async_sessionmaker[AsyncSession],
    seed: GuestSeed,
    error: Exception,
    status: int,
) -> None:
    """A refused dataset is 422, an outage is 503, both as problem+json."""
    app_id = await _create(maker, seed)
    reader = _client(migrated, settings, monkeypatch, FakeDocumentClient(error=error), _READER)
    response = reader.get(f"/api/applications/{app_id}/pdf")
    assert response.status_code == status
    assert response.headers["content-type"].startswith("application/problem+json")
