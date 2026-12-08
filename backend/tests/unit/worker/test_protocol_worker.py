"""Worker task `render_protocol`: success, retry and rollback.

The ctx holds no Redis. The mail queue stays `None` and the worker sends no mail. The
worker also skips the `meeting_state` broadcast. These tests focus on the status
lifecycle `rendering → final` and on the rollback `rendering → draft`.
"""

from __future__ import annotations

from typing import Any
from uuid import uuid4

import pytest
from arq import Retry

from app.modules.meetings.protocol_models import Protocol
from app.settings import load_settings
from app.shared.errors import ServiceUnavailableError, ValidationProblem
from tests._support.pdf_fakes import FakeProtocolRender, FakeSessionmaker, FakeTypst
from tests._support.protocol_fakes import FakeSession, FakeStorage, result
from worker.protocol import render_protocol

PID = uuid4()
MID = uuid4()
GID = uuid4()


def _protocol(status: str = "rendering") -> Protocol:
    proto = Protocol(meeting_id=MID, gremium_id=GID, markdown="# Body", status=status)
    proto.id = PID
    return proto


_DOWN = ServiceUnavailableError("down")
_REFUSED = ValidationProblem("refused", code="document_data_invalid")


def _ctx(
    session: FakeSession, *, typst: FakeTypst, storage: object | None, job_try: int = 1
) -> dict[str, Any]:
    """Build the worker context.

    The context has no "redis" key, so the mail queue stays None and the worker skips the
    broadcast.
    """
    return {
        "settings": load_settings(pdf_max_tries=3, pdf_retry_backoff_seconds=10),
        "typst_client": typst,
        "object_storage": storage,
        "protocol_sessionmaker": FakeSessionmaker(session),  # type: ignore[arg-type]
        "job_try": job_try,
    }


async def test_render_protocol_success_finalizes() -> None:
    """Finalize the protocol after a successful render.

    The execute calls run ``_get``, then ``_assemble_from_agenda`` with no agenda. The
    context has no mail queue, so no mail goes out and the protocol has no ``sent_at``.
    """
    proto = _protocol()
    session = FakeSession(store={}, results=[result(proto), result()])
    ctx = _ctx(session, typst=FakeTypst(), storage=FakeStorage())
    assert await render_protocol(ctx, str(PID)) == "final"
    assert proto.status == "final"
    assert proto.finalized_at is not None
    assert proto.sent_at is None


async def test_a_final_protocol_asks_for_a_paperless_filing_run(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """(spec 002523): only a finalization asks for the run."""
    asked: list[object | None] = []

    async def _request(pool: object | None) -> None:
        asked.append(pool)

    monkeypatch.setattr("worker.protocol.request_filing", _request)
    draft = _protocol()
    broken = FakeSession(store={}, results=[result(draft), result(), result(draft)])
    render = FakeProtocolRender(error=_REFUSED).install(monkeypatch)
    failed = _ctx(broken, typst=FakeTypst(), storage=FakeStorage())
    assert await render_protocol(failed, str(PID)) == "failed"
    assert asked == []
    render.error = None
    session = FakeSession(store={}, results=[result(_protocol()), result()])
    ctx = _ctx(session, typst=FakeTypst(), storage=FakeStorage())
    assert await render_protocol(ctx, str(PID)) == "final"
    assert asked == [None]


async def test_render_protocol_transient_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep the protocol in rendering after a transient error, because a retry follows."""
    proto = _protocol()
    FakeProtocolRender(error=_DOWN).install(monkeypatch)
    session = FakeSession(store={}, results=[result(proto), result()])
    ctx = _ctx(session, typst=FakeTypst(), storage=FakeStorage(), job_try=1)
    with pytest.raises(Retry):
        await render_protocol(ctx, str(PID))
    assert proto.status == "rendering"


async def test_render_protocol_exhausted_reverts_to_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Revert the protocol to draft when the tries are exhausted.

    The execute calls run ``_get`` for finalize, the items of ``attach_plans``, then
    ``_get`` for revert_to_draft. The protocol is ready for a new
    finalize and never stays in rendering.
    """
    proto = _protocol()
    FakeProtocolRender(error=_DOWN).install(monkeypatch)
    session = FakeSession(store={}, results=[result(proto), result(), result(proto)])
    ctx = _ctx(session, typst=FakeTypst(), storage=FakeStorage(), job_try=3)
    assert await render_protocol(ctx, str(PID)) == "dead"
    assert proto.status == "draft"


async def test_render_protocol_permanent_error_reverts_to_draft(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Roll back at once when the service refuses the dataset, because that is permanent."""
    proto = _protocol()
    FakeProtocolRender(error=_REFUSED).install(monkeypatch)
    session = FakeSession(store={}, results=[result(proto), result(), result(proto)])
    ctx = _ctx(session, typst=FakeTypst(), storage=FakeStorage(), job_try=1)
    assert await render_protocol(ctx, str(PID)) == "failed"
    assert proto.status == "draft"


async def test_render_protocol_already_final_is_noop() -> None:
    """Skip the second render for a job that runs twice, because `finalize` is idempotent."""
    proto = _protocol(status="final")
    typst = FakeTypst()
    session = FakeSession(store={}, results=[result(proto)])
    ctx = _ctx(session, typst=typst, storage=FakeStorage())
    assert await render_protocol(ctx, str(PID)) == "final"
    assert typst.calls == []


async def test_backfill_job_reports_and_retries(monkeypatch: pytest.MonkeyPatch) -> None:
    """Retry the backfill job, and report when the last try gives up."""
    from app.modules.protocol.service import BackfillResult, ProtocolService
    from worker.protocol import backfill_public_protocols

    outcome = BackfillResult(done=2)

    async def _backfill(self: ProtocolService, gremium_id: object) -> BackfillResult:
        return outcome

    monkeypatch.setattr(ProtocolService, "backfill_public", _backfill)
    ctx = _ctx(FakeSession(), typst=FakeTypst(), storage=FakeStorage())
    gid = str(uuid4())
    assert await backfill_public_protocols(ctx, gid) == "done=2 transient=0 failed=0"

    outcome = BackfillResult(done=1, transient=1)
    with pytest.raises(Retry):
        await backfill_public_protocols(ctx, gid)
    ctx = _ctx(FakeSession(), typst=FakeTypst(), storage=FakeStorage(), job_try=3)
    assert await backfill_public_protocols(ctx, gid) == "done=1 transient=1 failed=0"


async def test_heal_job_runs_the_backfill_per_gremium(monkeypatch: pytest.MonkeyPatch) -> None:
    """Run the backfill for each gremium; one failing gremium does not stop the loop."""
    from app.modules.protocol.service import BackfillResult, ProtocolService
    from worker.protocol import heal_public_protocols

    g1, g2 = uuid4(), uuid4()
    seen: list[object] = []

    g3 = uuid4()

    async def _backfill(
        self: ProtocolService, gremium_id: object, *, retry_failed: bool = True
    ) -> BackfillResult:
        assert retry_failed is False
        seen.append(gremium_id)
        if gremium_id == g3:
            raise RuntimeError("db hiccup")
        return BackfillResult(done=1) if gremium_id == g1 else BackfillResult(failed=1)

    async def _three(self: ProtocolService) -> list[object]:
        return [g1, g3, g2]

    monkeypatch.setattr(ProtocolService, "gremien_missing_public", _three)
    monkeypatch.setattr(ProtocolService, "backfill_public", _backfill)
    ctx = _ctx(FakeSession(), typst=FakeTypst(), storage=FakeStorage())
    assert await heal_public_protocols(ctx) == "gremien=3 done=1 failed=2"
    assert seen == [g1, g3, g2]

    async def _none(self: ProtocolService) -> list[object]:
        return []

    monkeypatch.setattr(ProtocolService, "gremien_missing_public", _none)
    assert await heal_public_protocols(ctx) == "gremien=0 done=0 failed=0"
