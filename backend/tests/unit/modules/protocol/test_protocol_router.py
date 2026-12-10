"""Router tests for the protocol endpoints.

The tests cover the endpoint wiring and the RBAC gate (protocol.write). The service is
a fake.
"""

from __future__ import annotations

from collections.abc import Iterator
from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import UUID, uuid4

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.db import get_session
from app.deps import Principal, get_current_principal
from app.main import create_app
from app.modules.notifications.queue import ArqMailQueue
from app.modules.protocol.router import _mail_queue, get_protocol_service
from app.modules.protocol.schemas import ProtocolOut
from app.settings import get_settings
from app.shared.errors import ConflictError

MEETING_ID = uuid4()
PROTOCOL_ID = uuid4()
VOTE_ID = uuid4()


class _FakeSession:
    async def commit(self) -> None: ...

    async def rollback(self) -> None: ...


class _FakePool:
    """arq pool fake that records the enqueue_job calls."""

    def __init__(self) -> None:
        self.jobs: list[tuple[str, str]] = []

    async def enqueue_job(self, name: str, *args: str, **_kw: object) -> object:
        self.jobs.append((name, args[0]))
        return object()


class _FakeService:
    def __init__(self, *, status: str = "draft") -> None:
        self.calls: list[str] = []
        self.status = status
        self.session = _FakeSession()
        #: The router delegates the per-Gremium authorization to MeetingService, so this
        #: fake is a no-op. test_protocol_service covers the real authz paths.
        self.authz: list[str] = []

    async def authorize_write_meeting(self, meeting_id: UUID, principal: object) -> None:
        self.authz.append(f"write_meeting:{meeting_id}")

    async def authorize_write(self, protocol_id: UUID, principal: object) -> None:
        self.authz.append(f"write:{protocol_id}")

    async def authorize_finalize(self, protocol_id: UUID, principal: object) -> None:
        self.authz.append(f"finalize:{protocol_id}")

    async def authorize_read(self, protocol_id: UUID, principal: object) -> None:
        self.authz.append(f"read:{protocol_id}")

    async def authorize_read_meeting(self, meeting_id: UUID, principal: object) -> None:
        self.authz.append(f"read_meeting:{meeting_id}")

    def _out(self, *, status: str = "draft", markdown: str = "# md") -> ProtocolOut:
        return ProtocolOut(
            id=PROTOCOL_ID,
            meetingId=MEETING_ID,
            markdown=markdown,
            status=status,  # type: ignore[arg-type]
            pdfUrl="https://minio.local/p" if status == "final" else None,
            sentAt=datetime(2026, 6, 12, tzinfo=UTC) if status == "final" else None,
        )

    async def get_or_create(self, meeting_id: UUID, *, author: str | None = None) -> ProtocolOut:
        self.calls.append(f"get_or_create:{meeting_id}:{author}")
        return self._out()

    async def get_by_meeting(self, meeting_id: UUID) -> ProtocolOut:
        self.calls.append(f"get_by_meeting:{meeting_id}")
        return self._out(status=self.status)

    async def update_markdown(self, protocol_id: UUID, markdown: str) -> ProtocolOut:
        self.calls.append(f"update:{protocol_id}")
        return self._out(markdown=markdown)

    async def embed_votes(self, protocol_id: UUID, vote_ids: list[UUID]) -> ProtocolOut:
        self.calls.append(f"embed:{protocol_id}:{len(vote_ids)}")
        return self._out()

    async def start_finalize(
        self, protocol_id: UUID, *, actor: str, public_withheld: bool | None = None
    ) -> ProtocolOut:
        self.calls.append(f"start_finalize:{protocol_id}")
        self.withheld_at_finalize = public_withheld
        if self.status in ("rendering", "final"):
            raise ConflictError("not a draft", code="protocol_not_draft")
        self.status = "rendering"
        return self._out(status="rendering")

    async def finalize(self, protocol_id: UUID, *, now: datetime) -> ProtocolOut:
        self.calls.append(f"finalize:{protocol_id}")
        self.status = "final"
        return self._out(status="final")

    async def send(
        self, protocol_id: UUID, *, now: datetime, actor: str
    ) -> tuple[int, ProtocolOut]:
        self.calls.append(f"send:{protocol_id}:{actor}")
        return 3, self._out(status="final")

    async def set_public_withheld(
        self, protocol_id: UUID, withheld: bool, *, actor: str
    ) -> ProtocolOut:
        self.calls.append(f"withheld:{protocol_id}:{withheld}:{actor}")
        return self._out(status=self.status)

    async def get_pdf_bytes(self, protocol_id: UUID) -> bytes:
        return b"%PDF intern"

    async def get_public_pdf_bytes(self, protocol_id: UUID) -> bytes:
        return b"%PDF public"

    async def pdf_filename(self, protocol_id: UUID, *, public: bool = False) -> str:
        suffix = "_oeffentlich" if public else ""
        return f"Protokoll_Sitzung_Ökonomie_2026-11-05{suffix}.pdf"

    async def revert_to_draft(self, protocol_id: UUID) -> None:
        self.calls.append(f"revert:{protocol_id}")
        self.status = "draft"

    async def delete_protocol(self, protocol_id: UUID, *, actor: str) -> None:
        from app.shared.errors import ConflictError

        self.calls.append(f"delete:{protocol_id}:{actor}")
        if self.status != "draft":
            raise ConflictError("Protocol is finalized and read-only.")


@pytest.fixture
def fake_service() -> _FakeService:
    return _FakeService()


@pytest.fixture
def app(fake_service: _FakeService) -> FastAPI:
    application = create_app()
    application.dependency_overrides[get_protocol_service] = lambda: fake_service

    def _session() -> Iterator[_FakeSession]:
        yield _FakeSession()

    application.dependency_overrides[get_session] = _session
    return application


@pytest.fixture
def client(app: FastAPI) -> TestClient:
    return TestClient(app)


def _writer(app: FastAPI, *perms: str) -> None:
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="p", permissions=set(perms)
    )


def test_create_protocol_requires_auth_401(client: TestClient) -> None:
    assert client.post(f"/api/meetings/{MEETING_ID}/protocol").status_code == 401


def test_create_protocol_authz_delegated_to_service(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The router gates authentication only.

    It delegates the per-Gremium permission to the service. The call of the
    authz hook proves the delegation.

    The writer is logged in only, without a global permission.
    """
    _writer(app)
    r = client.post(f"/api/meetings/{MEETING_ID}/protocol")
    assert r.status_code == 200
    assert fake_service.authz == [f"write_meeting:{MEETING_ID}"]


def test_patch_protocol_requires_auth_401(client: TestClient) -> None:
    assert client.patch(f"/api/protocols/{PROTOCOL_ID}", json={"markdown": "x"}).status_code == 401


def test_votes_requires_auth_401(client: TestClient) -> None:
    body = {"voteIds": [str(VOTE_ID)]}
    assert client.post(f"/api/protocols/{PROTOCOL_ID}/votes", json=body).status_code == 401


def test_finalize_requires_auth_401(client: TestClient) -> None:
    assert client.post(f"/api/protocols/{PROTOCOL_ID}/finalize").status_code == 401


def test_create_or_load_protocol(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _writer(app)
    r = client.post(f"/api/meetings/{MEETING_ID}/protocol")
    assert r.status_code == 200
    assert r.json()["meetingId"] == str(MEETING_ID)
    assert fake_service.calls == [f"get_or_create:{MEETING_ID}:p"]


def test_get_protocol_read_only(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Reload and poll path: GET reads and creates no protocol."""
    _writer(app)
    fake_service.status = "rendering"
    r = client.get(f"/api/meetings/{MEETING_ID}/protocol")
    assert r.status_code == 200
    assert r.json()["status"] == "rendering"
    assert fake_service.calls == [f"get_by_meeting:{MEETING_ID}"]


def test_get_protocol_requires_auth_401(client: TestClient) -> None:
    assert client.get(f"/api/meetings/{MEETING_ID}/protocol").status_code == 401


def test_update_protocol(app: FastAPI, client: TestClient, fake_service: _FakeService) -> None:
    _writer(app)
    r = client.patch(f"/api/protocols/{PROTOCOL_ID}", json={"markdown": "# Neu"})
    assert r.status_code == 200
    assert r.json()["markdown"] == "# Neu"
    assert fake_service.calls == [f"update:{PROTOCOL_ID}"]


def test_update_protocol_rejects_empty_body_422(app: FastAPI, client: TestClient) -> None:
    _writer(app)
    assert client.patch(f"/api/protocols/{PROTOCOL_ID}", json={}).status_code == 422


def test_update_protocol_rejects_oversized_markdown_422(app: FastAPI, client: TestClient) -> None:
    """The API caps the Markdown at 512 kB and answers 422 in any deployment.

    A body just under the limit stays valid, and the service answers 200.
    """
    _writer(app)
    oversized = "x" * (512_000 + 1)
    r = client.patch(f"/api/protocols/{PROTOCOL_ID}", json={"markdown": oversized})
    assert r.status_code == 422
    ok = client.patch(f"/api/protocols/{PROTOCOL_ID}", json={"markdown": "x" * 512_000})
    assert ok.status_code == 200


def test_embed_votes(app: FastAPI, client: TestClient, fake_service: _FakeService) -> None:
    _writer(app)
    body = {"voteIds": [str(VOTE_ID), str(uuid4())]}
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/votes", json=body)
    assert r.status_code == 200
    assert fake_service.calls == [f"embed:{PROTOCOL_ID}:2"]


def test_embed_votes_rejects_empty_list_422(app: FastAPI, client: TestClient) -> None:
    _writer(app)
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/votes", json={"voteIds": []})
    assert r.status_code == 422


def test_finalize_protocol_sync_fallback_without_pool(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """Without Redis (no `arq_pool`) finalize renders synchronously, as it did before."""
    _writer(app)
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/finalize")
    assert r.status_code == 200
    body = r.json()
    assert body["status"] == "final"
    assert body["pdfUrl"] == "https://minio.local/p"
    assert body["sentAt"] is not None
    assert fake_service.calls == [
        f"start_finalize:{PROTOCOL_ID}",
        f"finalize:{PROTOCOL_ID}",
    ]


def test_finalize_protocol_enqueues_with_pool(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """With Redis: return `rendering` and enqueue the `render_protocol` job.

    The router runs no sync render.
    """
    _writer(app)
    pool = _FakePool()
    app.state.arq_pool = pool
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/finalize")
    assert r.status_code == 200
    assert r.json()["status"] == "rendering"
    assert pool.jobs == [("render_protocol", str(PROTOCOL_ID))]
    assert fake_service.calls == [f"start_finalize:{PROTOCOL_ID}"]


def test_finalize_protocol_refused_while_rendering(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """A second finalize during the render gives 409 and does not enqueue again."""
    _writer(app)
    fake_service.status = "rendering"
    pool = _FakePool()
    app.state.arq_pool = pool
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/finalize")
    assert r.status_code == 409
    assert r.json()["code"] == "protocol_not_draft"
    assert pool.jobs == []
    assert fake_service.calls == [f"start_finalize:{PROTOCOL_ID}"]


def test_send_protocol_mails_behind_the_finalize_gate(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """(spec 003019): the send needs ``protocol.finalize`` and commits."""
    _writer(app)
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/send")
    assert r.status_code == 200, r.text
    assert r.json()["recipients"] == 3
    assert r.json()["protocol"]["status"] == "final"
    assert fake_service.authz == [f"finalize:{PROTOCOL_ID}"]
    assert fake_service.calls == [f"send:{PROTOCOL_ID}:p"]


def test_get_protocol_service_wires_state_infra() -> None:
    """The storage and the mail queue come from the app state, not a copy."""
    request = SimpleNamespace(
        app=SimpleNamespace(state=SimpleNamespace(object_storage="STORE", arq_pool=object()))
    )
    service = get_protocol_service(_FakeSession(), request, get_settings())  # type: ignore[arg-type]
    assert service.storage == "STORE"
    assert isinstance(service.mail_queue, ArqMailQueue)
    assert service.printer is None or service.printer.client is not None


def test_mail_queue_none_without_pool() -> None:
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(arq_pool=None)))
    assert _mail_queue(request) is None  # type: ignore[arg-type]


def test_delete_protocol_requires_auth_401(client: TestClient) -> None:
    assert client.delete(f"/api/protocols/{PROTOCOL_ID}").status_code == 401


def test_delete_draft_protocol_204(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    """The delete gate is the write scope of the PATCH, not the finalize scope."""
    _writer(app)
    r = client.delete(f"/api/protocols/{PROTOCOL_ID}")
    assert r.status_code == 204
    assert fake_service.authz == [f"write:{PROTOCOL_ID}"]
    assert fake_service.calls == [f"delete:{PROTOCOL_ID}:p"]


def test_delete_protocol_without_finalize_permission_still_works(
    app: FastAPI, client: TestClient
) -> None:
    """Discarding a draft needs no `protocol.finalize`.

    That permission gates publishing. The same caller can already empty the body
    through the PATCH, so a stricter gate here would protect nothing.

    The writer is authenticated only. The service holds the per-Gremium check.
    """
    _writer(app)
    assert client.delete(f"/api/protocols/{PROTOCOL_ID}").status_code == 204


def test_delete_final_protocol_409(app: FastAPI, client: TestClient) -> None:
    app.dependency_overrides[get_protocol_service] = lambda: _FakeService(status="final")
    _writer(app)
    r = client.delete(f"/api/protocols/{PROTOCOL_ID}")
    assert r.status_code == 409
    assert r.headers["content-type"].startswith("application/problem+json")


def test_patch_withheld_needs_finalize_right(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _writer(app)
    fake_service.status = "final"
    r = client.patch(f"/api/protocols/{PROTOCOL_ID}", json={"publicWithheld": True})
    assert r.status_code == 200
    assert fake_service.authz == [f"finalize:{PROTOCOL_ID}"]
    assert fake_service.calls == [f"withheld:{PROTOCOL_ID}:True:p"]


def test_patch_markdown_and_withheld_together(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _writer(app)
    r = client.patch(
        f"/api/protocols/{PROTOCOL_ID}", json={"markdown": "x", "publicWithheld": False}
    )
    assert r.status_code == 200
    assert fake_service.authz == [f"finalize:{PROTOCOL_ID}", f"write:{PROTOCOL_ID}"]
    assert fake_service.calls == [f"update:{PROTOCOL_ID}", f"withheld:{PROTOCOL_ID}:False:p"]


def test_patch_without_fields_is_422(app: FastAPI, client: TestClient) -> None:
    _writer(app)
    assert client.patch(f"/api/protocols/{PROTOCOL_ID}", json={}).status_code == 422


def test_finalize_passes_the_withhold_option(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _writer(app)
    r = client.post(f"/api/protocols/{PROTOCOL_ID}/finalize", json={"publicWithheld": True})
    assert r.status_code == 200
    assert fake_service.withheld_at_finalize is True


def test_finalize_without_option_keeps_the_stored_value(
    app: FastAPI, client: TestClient, fake_service: _FakeService
) -> None:
    _writer(app)
    assert client.post(f"/api/protocols/{PROTOCOL_ID}/finalize").status_code == 200
    assert fake_service.withheld_at_finalize is None
    fake_service.status = "draft"
    assert client.post(f"/api/protocols/{PROTOCOL_ID}/finalize", json={}).status_code == 200
    assert fake_service.withheld_at_finalize is None


async def test_schedule_public_backfill_survives_an_enqueue_error() -> None:
    from app.modules.protocol.router import schedule_public_backfill

    class _Down:
        async def enqueue_job(self, *_a: object, **_kw: object) -> object:
            raise ConnectionError("redis down")

    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(arq_pool=_Down())))
    await schedule_public_backfill(request, object(), get_settings(), uuid4())  # type: ignore[arg-type]


async def test_schedule_public_backfill_enqueues_with_a_pool() -> None:
    from app.modules.protocol.router import schedule_public_backfill

    pool = _FakePool()
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(arq_pool=pool)))
    gid = uuid4()
    await schedule_public_backfill(request, object(), get_settings(), gid)  # type: ignore[arg-type]
    assert pool.jobs == [("backfill_public_protocols", str(gid))]


async def test_schedule_public_backfill_runs_inline_without_a_pool(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """An inline backfill error only logs, because the gremium save already succeeded."""
    from app.modules.protocol import router as router_mod

    seen: list[UUID] = []

    async def _ok(self: object, gremium_id: UUID) -> None:
        seen.append(gremium_id)

    async def _boom(self: object, gremium_id: UUID) -> None:
        raise RuntimeError("render down")

    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace()))
    gid = uuid4()
    monkeypatch.setattr(router_mod.ProtocolService, "backfill_public", _ok)
    await router_mod.schedule_public_backfill(request, object(), get_settings(), gid)  # type: ignore[arg-type]
    assert seen == [gid]
    monkeypatch.setattr(router_mod.ProtocolService, "backfill_public", _boom)
    await router_mod.schedule_public_backfill(request, object(), get_settings(), gid)  # type: ignore[arg-type]


def test_pdf_streams_are_named_after_the_meeting(app: FastAPI, client: TestClient) -> None:
    """Both PDF streams name the file after the meeting, with an ASCII fallback."""
    _writer(app)
    r = client.get(f"/api/protocols/{PROTOCOL_ID}/pdf")
    assert r.status_code == 200
    assert r.content == b"%PDF intern"
    assert r.headers["content-disposition"] == (
        'inline; filename="Protokoll_Sitzung_Okonomie_2026-11-05.pdf"; '
        "filename*=UTF-8''Protokoll_Sitzung_%C3%96konomie_2026-11-05.pdf"
    )
    r = client.get(f"/api/protocols/{PROTOCOL_ID}/pdf/public")
    assert r.status_code == 200
    assert r.content == b"%PDF public"
    assert (
        "Protokoll_Sitzung_Okonomie_2026-11-05_oeffentlich.pdf"
        in (r.headers["content-disposition"])
    )
