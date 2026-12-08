"""arq worker task: finalize a protocol asynchronously, so `finalize` never blocks.

`render_protocol` builds the `ProtocolService` from the `ctx` dependencies (the document
service, typst for the plan Anlagen, MinIO and the mail queue). It runs the render after
the router set the protocol to `rendering` and enqueued the job. A transient error (an
outage of a service, storage) raises `arq.Retry` with a linear backoff up to `pdf_max_tries`. A permanent error resets
the protocol to `draft`. The protocol is then finalizable again and never stays stuck in
`rendering`. The finalization sends no mail: the send is an action of its own
(spec 003019). After a success and after a rollback the task broadcasts `meeting_state` on
`meeting:{id}`, so live followers see the status change.
"""

from __future__ import annotations

import logging
from datetime import UTC, datetime
from typing import Any, cast
from uuid import UUID

from arq import Retry
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import get_sessionmaker
from app.modules.document_store.service import build_printer
from app.modules.files.storage import build_object_storage
from app.modules.livevote.broker import RedisBroker
from app.modules.livevote.events import MeetingStateEvent
from app.modules.livevote.service import meeting_channel
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.notifications.queue import ArqMailQueue, MailQueue
from app.modules.paperless.queue import request_filing
from app.modules.pdf.typst_client import build_typst_client
from app.modules.protocol.service import ProtocolService
from app.modules.site_config.features import Feature
from app.settings import Settings, load_settings
from app.shared.errors import ServiceUnavailableError
from worker.features import job_feature_on

logger = logging.getLogger("app.protocol")


def _sessionmaker(ctx: dict[str, Any]) -> async_sessionmaker[AsyncSession]:
    """Return the DB sessionmaker (tests inject one via `ctx['protocol_sessionmaker']`)."""
    maker = ctx.get("protocol_sessionmaker")
    return maker if maker is not None else get_sessionmaker()


def _mail_queue(ctx: dict[str, Any]) -> MailQueue | None:
    """Return the mail queue over the same Redis pool that arq uses in the worker."""
    redis = ctx.get("redis")
    return ArqMailQueue(redis) if redis is not None else None


def _service(ctx: dict[str, Any], session: AsyncSession) -> ProtocolService:
    return ProtocolService(
        session,
        storage=ctx.get("object_storage"),
        typst=ctx.get("typst_client"),
        printer=ctx.get("document_printer"),
        mail_queue=_mail_queue(ctx),
        settings=ctx.get("settings"),
    )


async def _revert_to_draft(ctx: dict[str, Any], protocol_id: UUID) -> None:
    """Set the protocol from `rendering` back to `draft`.

    The function opens a fresh session, because the job session already rolled back.
    """
    maker = _sessionmaker(ctx)
    async with maker() as session:
        await ProtocolService(session).revert_to_draft(protocol_id)


async def _broadcast_meeting_state(ctx: dict[str, Any], protocol_id: UUID) -> None:
    """Publish the `meeting_state` event of the meeting, so the frontend sees the status.

    The call is best effort. A broadcast error must not fail a render or a rollback that
    already completed.

    The status is a text column; the service constrains it to the allowed literals, so the
    cast is safe.
    """
    redis = ctx.get("redis")
    if redis is None:
        return
    maker = _sessionmaker(ctx)
    async with maker() as session:
        meeting = (
            await session.execute(
                select(Meeting)
                .join(Protocol, Protocol.meeting_id == Meeting.id)
                .where(Protocol.id == protocol_id)
            )
        ).scalar_one_or_none()
    if meeting is None:
        return
    event = MeetingStateEvent(
        activeApplicationId=meeting.active_application_id,
        status=cast("Any", meeting.status),
    )
    try:
        await RedisBroker(redis).publish(meeting_channel(meeting.id), event.dump())
    except Exception as exc:
        logger.warning(
            "meeting_state broadcast failed (protocol=%s): %s", protocol_id, exc
        )


async def render_protocol(ctx: dict[str, Any], protocol_id: str) -> str:
    """Finalize a protocol in the `rendering` status: render and store the PDF.

    A transient error retries up to `pdf_max_tries`. A permanent error rolls the protocol
    back to `draft`.

    Returns:
        `"final"` after the render, `"dead"` after the last failed try, or `"failed"` after
        a permanent error.

    Any other error is permanent (for example a malformed formula).
    """
    settings: Settings = ctx["settings"]
    pid = UUID(protocol_id)
    try:
        maker = _sessionmaker(ctx)
        async with maker() as session:
            await _service(ctx, session).finalize(pid, now=datetime.now(UTC))
    except ServiceUnavailableError as exc:
        job_try = int(ctx.get("job_try", 1))
        if job_try < settings.pdf_max_tries:
            defer = settings.pdf_retry_backoff_seconds * job_try
            logger.warning(
                "protocol render failed (try=%s, retry in %ss, protocol=%s): %s",
                job_try,
                defer,
                protocol_id,
                exc,
            )
            raise Retry(defer=defer) from exc
        logger.error(
            "protocol render failed permanently after %s tries (protocol=%s): %s",
            job_try,
            protocol_id,
            exc,
        )
        await _revert_to_draft(ctx, pid)
        await _broadcast_meeting_state(ctx, pid)
        return "dead"
    except Exception as exc:
        logger.error(
            "protocol render failed permanently (protocol=%s): %s", protocol_id, exc
        )
        await _revert_to_draft(ctx, pid)
        await _broadcast_meeting_state(ctx, pid)
        return "failed"
    await _broadcast_meeting_state(ctx, pid)
    await request_filing(ctx.get("redis"))
    return "final"


async def backfill_public_protocols(ctx: dict[str, Any], gremium_id: str) -> str:
    """Build the missing public versions of the final protocols of a gremium.

    The admin router enqueues the job when a gremium switches `protocols_public` on.
    A protocol that hit a transient error (typst 5xx, transport, storage) makes the
    job retry with a linear backoff up to `pdf_max_tries`. A permanent error of one
    protocol does not retry: that protocol stays hidden.

    Returns:
        A short summary: `"done=<n> transient=<n> failed=<n>"`.
    """
    settings: Settings = ctx["settings"]
    maker = _sessionmaker(ctx)
    async with maker() as session:
        result = await _service(ctx, session).backfill_public(UUID(gremium_id))
    summary = f"done={result.done} transient={result.transient} failed={result.failed}"
    if result.transient:
        job_try = int(ctx.get("job_try", 1))
        if job_try < settings.pdf_max_tries:
            defer = settings.pdf_retry_backoff_seconds * job_try
            logger.warning(
                "public backfill incomplete (try=%s, retry in %ss, gremium=%s): %s",
                job_try,
                defer,
                gremium_id,
                summary,
            )
            raise Retry(defer=defer)
        logger.error(
            "public backfill gave up after %s tries (gremium=%s): %s",
            job_try,
            gremium_id,
            summary,
        )
    return summary


async def heal_public_protocols(ctx: dict[str, Any]) -> str:
    """Build the missing public versions of all public gremien (hourly cron).

    A backfill job can fail (Redis down at enqueue time, a render error that ran out
    of tries) or race with a finalize. This job finds every public gremium with a
    final, not held back protocol without its public version and runs the backfill
    for it. Errors of one gremium only log.

    Returns:
        A short summary: `"gremien=<n> done=<n> failed=<n>"`, or `"off"` while
        `Sitzungen` is off.
    """
    maker = _sessionmaker(ctx)
    if not await job_feature_on(maker, Feature.MEETINGS):
        return "off"
    async with maker() as session:
        gremien = await _service(ctx, session).gremien_missing_public()
    outcomes = [await _heal_one(ctx, maker, gremium_id) for gremium_id in gremien]
    done = sum(d for d, _ in outcomes)
    failed = sum(f for _, f in outcomes)
    if failed:
        logger.warning("public heal left %s protocols without a public version", failed)
    return f"gremien={len(gremien)} done={done} failed={failed}"


async def _heal_one(
    ctx: dict[str, Any], maker: async_sessionmaker[AsyncSession], gremium_id: UUID
) -> tuple[int, int]:
    """Run the backfill of one gremium in its own session.

    Returns:
        The count of built and of failed public versions. An error of the gremium counts
        as one failure and only logs, so the other gremien still heal.
    """
    try:
        async with maker() as session:
            result = await _service(ctx, session).backfill_public(
                gremium_id, retry_failed=False
            )
    except Exception:
        logger.exception("public heal failed (gremium=%s)", gremium_id)
        return (0, 1)
    return (result.done, result.transient + result.failed)


async def on_startup(ctx: dict[str, Any]) -> None:
    """Build the render dependencies once per worker.

    Protocols render through the document service and store into the object storage;
    the typst client renders the plan Anlagen. All three are built here.
    """
    settings = load_settings()
    ctx.update(
        settings=settings,
        typst_client=build_typst_client(settings),
        document_printer=build_printer(settings),
        object_storage=build_object_storage(settings),
    )
