"""The draft mail and the approval mark of a protocol through the real stack.

* ``POST /protocols/{id}/draft-mail`` sends the PDF with the watermark "Entwurf" to the
  members and leaves the protocol a draft (spec 000925).
* ``PUT`` and ``DELETE /protocols/{id}/approval`` mark a final protocol as approved by
  another meeting of the same Gremium; a draft answers 409
  (spec 000924).
* The meeting list of the Gremium page carries the mark.
"""

from __future__ import annotations

import uuid
from collections.abc import Mapping
from datetime import UTC, datetime, timedelta
from datetime import date as _date
from typing import cast

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.files.storage import ObjectStorage
from app.modules.gremien.models import GremiumMembership, GremiumRole
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.notifications.mail import MailMessage
from app.modules.notifications.models import NotificationPreference
from app.modules.pdf.typst_client import TypstClient
from app.modules.protocol.draft_mail import WATERMARK, DraftMailer
from app.modules.protocol.service import ProtocolService
from app.shared.errors import ConflictError, ServiceUnavailableError
from tests._support.document_service import PDF, FakeDocumentClient, echo_printer
from tests.integration.modules.livevote.conftest import ADMIN_SUB, audit_actions, seed

pytestmark = pytest.mark.integration


class _Storage:
    async def put(self, key: str, data: bytes, content_type: str) -> None:
        raise AssertionError("a draft mail stores nothing")

    async def get(self, key: str) -> bytes:
        raise KeyError(key)

    async def remove(self, key: str) -> None:
        return None


class _Typst:
    def __init__(self) -> None:
        self.configs: list[Mapping[str, object]] = []

    async def render_pdf(
        self,
        markdown: str,
        *,
        variant: str | None = None,
        config: Mapping[str, object] | None = None,
        assets: Mapping[str, bytes] | None = None,
    ) -> bytes:
        self.configs.append(dict(config or {}))
        return b"%PDF-draft"


class _Queue:
    def __init__(self) -> None:
        self.sent: list[MailMessage] = []

    async def enqueue(self, msg: MailMessage) -> None:
        self.sent.append(msg)


async def _members(
    maker: async_sessionmaker[AsyncSession], gremium_id: uuid.UUID, names: tuple[str, ...]
) -> dict[str, PrincipalRow]:
    tag = uuid.uuid4().hex[:8]
    async with maker() as session:
        role = GremiumRole(
            gremium_id=gremium_id, key=f"m-{tag}", name_i18n={"de": "Mitglied"}, permissions=[]
        )
        rows = {
            name: PrincipalRow(sub=f"{name}-{tag}", display_name=name, email=f"{name}-{tag}@x.de")
            for name in names
        }
        session.add_all([role, *rows.values()])
        await session.flush()
        session.add_all(
            [
                GremiumMembership(
                    principal_id=row.id, gremium_id=gremium_id, gremium_role_id=role.id
                )
                for row in rows.values()
            ]
        )
        await session.commit()
        return rows


async def test_draft_mail_goes_to_the_members_and_keeps_the_draft(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    s = await seed(maker, status="closed", items=1, protocol="draft")
    assert s.protocol_id is not None
    people = await _members(maker, s.gremium_id, ("anna", "ben"))
    async with maker() as session:
        session.add(
            NotificationPreference(principal_id=people["ben"].id, kind="protocol", enabled=False)
        )
        await session.commit()
    typst, queue, client = _Typst(), _Queue(), FakeDocumentClient()
    now = datetime.now(UTC)
    async with maker() as session:
        service = ProtocolService(
            session,
            storage=cast("ObjectStorage", _Storage()),
            printer=echo_printer(client),
            typst=cast("TypstClient", typst),
            mail_queue=queue,
        )
        sent = await DraftMailer(service).send(s.protocol_id, now=now, actor=ADMIN_SUB)
        await session.commit()
    assert sent == 1
    assert client.datasets[-1]["data"]["watermark"] == WATERMARK
    assert len(queue.sent) == 1
    message = queue.sent[0]
    assert message.to == (people["anna"].email,)
    assert message.subject.startswith("Protokollentwurf G")
    assert "20.06.2026" in message.subject
    assert [a.filename.startswith("Entwurf ") for a in message.attachments] == [True]
    assert message.attachments[0].content == PDF
    async with maker() as session:
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert protocol.status == "draft"
        assert (protocol.pdf_storage_key, protocol.sent_at) == (None, None)
        assert protocol.draft_sent_at == now
    entries = [
        e
        for e in await audit_actions(maker, target_id=s.protocol_id)
        if e.action == "protocol_draft_mail"
    ]
    assert [e.data["recipients"] for e in entries] == [1]


async def test_draft_mail_without_a_reader_sends_nothing_and_needs_a_draft(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    s = await seed(maker, status="closed", items=0, protocol="draft")
    final = await seed(maker, status="closed", items=0, protocol="final")
    assert s.protocol_id is not None and final.protocol_id is not None
    typst, queue, client = _Typst(), _Queue(), FakeDocumentClient()
    now = datetime.now(UTC)
    async with maker() as session:
        service = ProtocolService(
            session,
            storage=cast("ObjectStorage", _Storage()),
            printer=echo_printer(client),
            typst=cast("TypstClient", typst),
            mail_queue=queue,
        )
        mailer = DraftMailer(service)
        assert await mailer.send(s.protocol_id, now=now, actor=ADMIN_SUB) == 0
        assert await mailer.last_sent(s.protocol_id) is None
        with pytest.raises(ConflictError):
            await mailer.send(final.protocol_id, now=now, actor=ADMIN_SUB)
        with pytest.raises(ServiceUnavailableError):
            await DraftMailer(
                ProtocolService(
                    session,
                    storage=cast("ObjectStorage", _Storage()),
                    printer=echo_printer(),
                    typst=cast("TypstClient", typst),
                )
            ).send(s.protocol_id, now=now, actor=ADMIN_SUB)
    assert queue.sent == []


async def test_draft_mail_route_answers_503_without_a_render_service(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    s = await seed(maker, status="closed", items=0, protocol="draft")
    final = await seed(maker, status="closed", items=0, protocol="final")
    with TestClient(api) as client:
        resp = client.post(f"/api/protocols/{s.protocol_id}/draft-mail")
        not_draft = client.post(f"/api/protocols/{final.protocol_id}/draft-mail")
        missing = client.post(f"/api/protocols/{uuid.uuid4()}/draft-mail")
        state = client.get(f"/api/meetings/{s.meeting_id}/protocol")
    assert resp.status_code == 503, resp.text
    assert not_draft.status_code == 409, not_draft.text
    assert not_draft.json()["code"] == "protocol_not_draft"
    assert missing.status_code == 404, missing.text
    assert state.json()["status"] == "draft"
    assert state.json()["draftSentAt"] is None


async def test_draft_mail_of_a_live_meeting_is_refused(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 000937): the draft of a live meeting is not complete."""
    s = await seed(maker, status="live", items=0, protocol="draft")
    with TestClient(api) as client:
        resp = client.post(f"/api/protocols/{s.protocol_id}/draft-mail")
    assert resp.status_code == 409, resp.text
    assert resp.json()["code"] == "meeting_live"
    async with maker() as session:
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None and protocol.draft_sent_at is None


async def test_draft_pdf_gives_both_variants_and_stores_nothing(
    maker: async_sessionmaker[AsyncSession],
) -> None:
    """(spec 000950): the draft of a closed meeting reads as a PDF."""
    s = await seed(maker, status="closed", items=1, protocol="draft")
    final = await seed(maker, status="closed", items=0, protocol="final")
    live = await seed(maker, status="live", items=0, protocol="draft")
    assert s.protocol_id is not None and final.protocol_id is not None
    assert live.protocol_id is not None
    typst, client = _Typst(), FakeDocumentClient()
    async with maker() as session:
        mailer = DraftMailer(
            ProtocolService(
                session,
                storage=cast("ObjectStorage", _Storage()),
                printer=echo_printer(client),
                typst=cast("TypstClient", typst),
            )
        )
        internal, name = await mailer.preview(s.protocol_id, public=False)
        public, public_name = await mailer.preview(s.protocol_id, public=True)
        with pytest.raises(ConflictError):
            await mailer.preview(final.protocol_id, public=False)
        with pytest.raises(ConflictError):
            await mailer.preview(live.protocol_id, public=False)
    assert (internal, public) == (PDF, PDF)
    assert [d["data"]["watermark"] for d in client.datasets] == [WATERMARK, WATERMARK]
    assert name.startswith("Entwurf_Protokoll_") and "oeffentlich" not in name
    assert public_name.endswith("_oeffentlich.pdf")
    async with maker() as session:
        protocol = await session.get(Protocol, s.protocol_id)
        assert protocol is not None
        assert (protocol.status, protocol.draft_sent_at) == ("draft", None)
        assert (protocol.pdf_storage_key, protocol.public_pdf_storage_key) == (None, None)
    assert [
        e.action
        for e in await audit_actions(maker, target_id=s.protocol_id)
        if e.action == "protocol_draft_mail"
    ] == []


async def test_draft_pdf_route_needs_a_draft_and_a_render_service(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    s = await seed(maker, status="closed", items=0, protocol="draft")
    final = await seed(maker, status="closed", items=0, protocol="final")
    live = await seed(maker, status="live", items=0, protocol="draft")
    with TestClient(api) as client:
        resp = client.get(f"/api/protocols/{s.protocol_id}/draft-pdf?variant=public")
        running = client.get(f"/api/protocols/{live.protocol_id}/draft-pdf")
        not_draft = client.get(f"/api/protocols/{final.protocol_id}/draft-pdf")
        missing = client.get(f"/api/protocols/{uuid.uuid4()}/draft-pdf")
        bad = client.get(f"/api/protocols/{s.protocol_id}/draft-pdf?variant=other")
    assert resp.status_code == 503, resp.text
    assert (running.status_code, running.json()["code"]) == (409, "meeting_live")
    assert not_draft.status_code == 409, not_draft.text
    assert not_draft.json()["code"] == "protocol_not_draft"
    assert missing.status_code == 404, missing.text
    assert bad.status_code == 422, bad.text


async def test_approval_needs_a_final_protocol_and_another_meeting_of_the_gremium(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    draft = await seed(maker, status="closed", items=0, protocol="draft")
    s = await seed(maker, status="closed", items=0, protocol="final")
    foreign = await seed(maker, status="closed", items=0)
    async with maker() as session:
        nxt = Meeting(
            gremium_id=s.gremium_id, title="Folgesitzung", date=_date(2026, 7, 4), status="closed"
        )
        own = await session.get(Meeting, s.meeting_id)
        assert own is not None and own.date is not None
        before = Meeting(
            gremium_id=s.gremium_id,
            title="Vorher",
            date=own.date - timedelta(days=7),
            status="closed",
        )
        planned = Meeting(
            gremium_id=s.gremium_id, title="Geplant", date=_date(2026, 8, 1), status="planned"
        )
        session.add_all([nxt, before, planned])
        await session.commit()
    url = f"/api/protocols/{s.protocol_id}/approval"
    with TestClient(api) as client:
        for wrong in (before, planned):
            refused = client.put(url, json={"meetingId": str(wrong.id)})
            assert refused.status_code == 422, refused.text
            assert refused.json()["code"] == "invalid_approval_meeting"
        on_draft = client.put(
            f"/api/protocols/{draft.protocol_id}/approval", json={"meetingId": str(nxt.id)}
        )
        own = client.put(url, json={"meetingId": str(s.meeting_id)})
        other_gremium = client.put(url, json={"meetingId": str(foreign.meeting_id)})
        unknown = client.put(url, json={"meetingId": str(uuid.uuid4())})
        no_mark = client.delete(url)
        marked = client.put(url, json={"meetingId": str(nxt.id)})
        read = client.get(f"/api/meetings/{s.meeting_id}/protocol")
        listed = client.get(f"/api/committees/{s.gremium_id}/meetings")
        removed = client.delete(url)
    assert on_draft.status_code == 409, on_draft.text
    assert on_draft.json()["code"] == "protocol_not_final"
    for refused in (own, other_gremium, unknown):
        assert refused.status_code == 422, refused.text
        assert refused.json()["code"] == "invalid_approval_meeting"
    assert no_mark.status_code == 200, no_mark.text
    assert no_mark.json()["approvedAt"] is None
    assert marked.status_code == 200, marked.text
    body = marked.json()
    assert body["approvedAt"] is not None
    assert body["approvedMeetingId"] == str(nxt.id)
    assert (body["approvedMeetingTitle"], body["approvedMeetingDate"]) == (
        "Folgesitzung",
        "2026-07-04",
    )
    assert read.json()["approvedMeetingId"] == str(nxt.id)
    rows = {m["id"]: m for m in listed.json()}
    assert rows[str(s.meeting_id)]["protocolApproved"] is True
    assert rows[str(nxt.id)]["protocolApproved"] is False
    assert removed.status_code == 200, removed.text
    assert removed.json()["approvedMeetingId"] is None
    marks = [
        e.data["approvedMeetingId"]
        for e in await audit_actions(maker, target_id=s.protocol_id)
        if e.action == "protocol_approval"
    ]
    assert marks == [str(nxt.id), None]


async def test_the_delete_of_the_approving_meeting_removes_the_mark(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 000924): a mark names its meeting, so it goes with it."""
    s = await seed(maker, status="closed", items=0, protocol="final")
    async with maker() as session:
        nxt = Meeting(
            gremium_id=s.gremium_id, title="Folgesitzung", date=_date(2027, 1, 9), status="closed"
        )
        session.add(nxt)
        await session.commit()
    url = f"/api/protocols/{s.protocol_id}/approval"
    with TestClient(api) as client:
        assert client.put(url, json={"meetingId": str(nxt.id)}).status_code == 200
        assert client.delete(f"/api/meetings/{nxt.id}").status_code in (200, 204)
        read = client.get(f"/api/meetings/{s.meeting_id}/protocol")
    assert read.json()["approvedAt"] is None
    assert read.json()["approvedMeetingId"] is None


async def test_a_final_protocol_goes_back_to_draft_until_it_is_approved(
    maker: async_sessionmaker[AsyncSession], api: FastAPI
) -> None:
    """(spec 000983): back to draft without a mark, 409 with one."""
    s = await seed(maker, status="closed", items=0, protocol="final")
    marked = await seed(maker, status="closed", items=0, protocol="final")
    async with maker() as session:
        nxt = Meeting(
            gremium_id=marked.gremium_id,
            title="Folgesitzung",
            date=_date(2026, 7, 4),
            status="closed",
        )
        session.add(nxt)
        sent = await session.get(Protocol, s.protocol_id)
        assert sent is not None
        sent.sent_at = datetime(2026, 6, 21, 9, 0, tzinfo=UTC)
        await session.commit()
    with TestClient(api) as client:
        client.put(f"/api/protocols/{marked.protocol_id}/approval", json={"meetingId": str(nxt.id)})
        approved = client.post(f"/api/protocols/{marked.protocol_id}/reopen")
        reopened = client.post(f"/api/protocols/{s.protocol_id}/reopen")
        again = client.post(f"/api/protocols/{s.protocol_id}/reopen")
        text = client.patch(f"/api/meetings/{s.meeting_id}", json={"title": "Korrigierter Titel"})
        gone = client.delete(f"/api/protocols/{s.protocol_id}")
        missing = client.post(f"/api/protocols/{uuid.uuid4()}/reopen")
    assert (approved.status_code, approved.json()["code"]) == (409, "protocol_approved")
    assert reopened.status_code == 200, reopened.text
    assert reopened.json()["status"] == "draft"
    assert (again.status_code, again.json()["code"]) == (409, "protocol_not_final")
    assert text.status_code == 200, text.text
    assert (gone.status_code, gone.json()["code"]) == (409, "protocol_finalized")
    assert missing.status_code == 404, missing.text
    actions = [e.action for e in await audit_actions(maker, target_id=s.protocol_id)]
    assert actions == ["protocol_reopen"]
