"""arq task of the scan import from Paperless (spec 003460, 003462, 003463).

``import_paperless_scans`` runs each minute. A run happens only while the import is on
and due: its last run started `Abstand (Minuten)` ago (spec 003462). Without the document
service or while the feature `paperless` or `documents` is off it does nothing.

A run reads the documents of Paperless that carry the tag `Tag zu übernehmen` and neither
`Tag übernommen` nor `Tag abgelehnt`, newest first, at most `Dokumente je Lauf`
(spec 003463). Each document goes the path of an upload (spec 003307) in its own
transaction, as the system (spec 003471). The platform records each read document before
it marks it in Paperless (spec 003464, 003467), so a crash never imports a document twice.

An outage of Paperless, of the document service or of the scanner counts an attempt and
marks nothing; the fifth attempt refuses the document (spec 003465). A run stops at once
when the account cannot write the marks (spec 003466) or the object storage fails. Only one
run is active at a time: the run holds a transaction-scoped advisory lock in a session of
its own.
"""

from __future__ import annotations

import logging
import uuid
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, datetime, timedelta
from typing import Any, Literal

from sqlalchemy import select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.db import get_sessionmaker
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.document_store.service import (
    DocumentStore,
    NotRecognizedError,
    Printer,
    Source,
    file_sha256,
)
from app.modules.files import scanner
from app.modules.files.storage import ObjectStorage
from app.modules.paperless.client import PaperlessClient, PaperlessError
from app.modules.paperless.connection import ConnectionService, default_client, import_on
from app.modules.paperless.links import LINK_KIND, DocumentLinks, document_ref
from app.modules.paperless.models import PaperlessImport, PaperlessSettings
from app.modules.site_config.features import Feature
from app.modules.todos.link_store import link_between
from app.modules.todos.models import Link
from app.settings import Settings
from app.shared.errors import ServiceUnavailableError, UnsupportedMediaTypeError, ValidationProblem
from worker.features import job_feature_on

logger = logging.getLogger("worker.paperless_import")

#: The attempts after which an outage refuses a document (spec 003465).
MAX_ATTEMPTS = 5
#: The actor of the audit entries of the import (spec 003471).
SYSTEM_ACTOR = "system"
#: The error of a run whose account cannot write the marks (spec 003466).
NO_WRITE_RIGHT = "paperless_no_write_right"
#: The error of a run that cannot read Paperless.
PAPERLESS_UNAVAILABLE = "paperless_unavailable"
#: The error of a run that cannot store a file.
STORAGE_UNAVAILABLE = "storage_unavailable"
#: The note of a file with malware (spec 003472).
MALWARE = "malware_found"
#: The note of a file over `DOCUMENT_MAX_BYTES`.
TOO_LARGE = "document_too_large"

Cause = Literal["paperless", "document_service", "scanner"]
Result = Literal["accepted", "refused", "pending"]
ClientFactory = Callable[[str, str, tuple[str, ...]], PaperlessClient]


class StopRunError(Exception):
    """The run must stop at once; ``code`` is the error of the run."""

    def __init__(self, code: str) -> None:
        """Keep the code."""
        super().__init__(code)
        self.code = code


class OutageError(Exception):
    """A service did not answer; ``cause`` names it (spec 003465)."""

    def __init__(self, cause: Cause) -> None:
        """Keep the cause."""
        super().__init__(cause)
        self.cause: Cause = cause


@dataclass(frozen=True, slots=True)
class Outcome:
    """The result of a run: the counts and the code of its error."""

    accepted: int = 0
    refused: int = 0
    error: str | None = None


@dataclass(frozen=True, slots=True)
class Tags:
    """The ids of the three tags of the import (spec 003461)."""

    inbox: int
    done: int
    refused: int


@dataclass(frozen=True, slots=True)
class Taken:
    """The result of one document: ``accepted`` or ``refused`` with its note."""

    result: Literal["accepted", "refused"]
    document_id: uuid.UUID | None = None
    note: str | None = None


@dataclass(frozen=True, slots=True)
class Started:
    """What a due run needs: the client, the tags, the batch and the account of the links."""

    client: PaperlessClient
    tags: Tags
    batch: int
    actor: uuid.UUID | None


def due(row: PaperlessSettings, now: datetime) -> bool:
    """Tell whether a run is due: the last run started `Abstand (Minuten)` ago (spec 003462)."""
    started = row.import_started_at
    return started is None or now - started >= timedelta(minutes=row.import_interval)


def note_of(error: ValidationProblem) -> str:
    """The note of a refusal: the code, and the case of an unmatched upload (spec 003464)."""
    code = error.code or "document_not_recognized"
    return f"{code}: {error.case}" if isinstance(error, NotRecognizedError) else code


def outage_of(error: ServiceUnavailableError) -> OutageError:
    """The outage of a failed upload step; a failed object storage stops the run."""
    if error.code == STORAGE_UNAVAILABLE:
        raise StopRunError(STORAGE_UNAVAILABLE) from error
    return OutageError("document_service")


async def _stored(session: AsyncSession, ref: uuid.UUID) -> bool:
    """Store the Paperless document of a link; False when Paperless does not answer."""
    try:
        return await DocumentLinks(session).store(ref)
    except PaperlessError:
        return False


def taken_of(result: str, note: str | None) -> Taken:
    """The result of a stored record."""
    return Taken("accepted") if result == "accepted" else Taken("refused", note=note)


@dataclass(frozen=True, slots=True)
class ImportRun:
    """One run of the scan import on its sessions, its storage and its printer."""

    maker: async_sessionmaker[AsyncSession]
    settings: Settings
    storage: ObjectStorage | None
    printer: Printer | None
    now: datetime
    client_factory: ClientFactory = field(default=default_client)

    async def run(self) -> Outcome | None:
        """Run the import when it is on and due; None when no run happened."""
        async with self.maker() as lock:
            got = await lock.scalar(
                text("SELECT pg_try_advisory_xact_lock(hashtext('paperless_import'))")
            )
            return await self._locked() if got else None

    async def _start(self) -> Started | None:
        async with self.maker() as session:
            connection = ConnectionService(session, self.settings, self.client_factory)
            row = await connection.row()
            client = await connection.client() if import_on(row) and due(row, self.now) else None
            if client is not None:
                await session.execute(
                    update(PaperlessSettings)
                    .where(PaperlessSettings.id == 1)
                    .values(import_started_at=self.now)
                )
            await session.commit()
        if client is None:
            return None
        tags = Tags(
            row.import_tag_inbox or 0, row.import_tag_done or 0, row.import_tag_refused or 0
        )
        return Started(client, tags, row.import_batch, row.import_actor)

    async def _locked(self) -> Outcome | None:
        started = await self._start()
        if started is None:
            return None
        outcome = await self._stopping(started)
        async with self.maker() as session:
            await session.execute(
                update(PaperlessSettings)
                .where(PaperlessSettings.id == 1)
                .values(
                    import_accepted=outcome.accepted,
                    import_refused=outcome.refused,
                    import_error=outcome.error,
                )
            )
            await session.commit()
        logger.info(
            "paperless import run",
            extra={
                "accepted": outcome.accepted,
                "refused": outcome.refused,
                "error": outcome.error,
            },
        )
        return outcome

    async def _stopping(self, started: Started) -> Outcome:
        try:
            return await self._documents(started)
        except StopRunError as stop:
            return Outcome(error=stop.code)

    async def _documents(self, started: Started) -> Outcome:
        client = started.client
        try:
            writes = await client.can_write()
        except PaperlessError as exc:
            return Outcome(
                error=NO_WRITE_RIGHT if exc.code == "unauthorized" else PAPERLESS_UNAVAILABLE
            )
        if not writes:
            return Outcome(error=NO_WRITE_RIGHT)
        await self._mark_again(started)
        async with self.maker() as session:
            done = set(
                (
                    await session.scalars(
                        select(PaperlessImport.paperless_id).where(
                            PaperlessImport.result != "pending"
                        )
                    )
                ).all()
            )
        tags = started.tags
        try:
            ids = await client.inbox(tags.inbox, [tags.done, tags.refused], done, started.batch)
        except PaperlessError:
            return Outcome(error=PAPERLESS_UNAVAILABLE)
        results = [await self._one(started, paperless_id) for paperless_id in ids]
        return Outcome(accepted=results.count("accepted"), refused=results.count("refused"))

    async def _mark_again(self, started: Started) -> None:
        """Add the marks that a stopped run did not add (spec 003464, 003467)."""
        async with self.maker() as session:
            rows = (
                await session.scalars(
                    select(PaperlessImport)
                    .where(PaperlessImport.marked.is_(False), PaperlessImport.result != "pending")
                    .limit(started.batch)
                )
            ).all()
            found = [(row.paperless_id, taken_of(row.result, row.code)) for row in rows]
        for paperless_id, taken in found:
            await self._mark(started, paperless_id, taken)

    async def _attempt(self, started: Started, paperless_id: int) -> Taken | None:
        try:
            return await self._take(started, paperless_id)
        except OutageError as outage:
            return await self._outage(paperless_id, outage.cause)

    async def _one(self, started: Started, paperless_id: int) -> Result:
        taken = await self._attempt(started, paperless_id)
        if taken is None:
            return "pending"
        await self._mark(started, paperless_id, taken)
        return taken.result

    async def _download(self, client: PaperlessClient, paperless_id: int) -> bytes | Taken:
        try:
            return await client.original(paperless_id, self.settings.document_max_bytes)
        except PaperlessError as exc:
            if exc.code == "too_large":
                return Taken("refused", note=TOO_LARGE)
            raise OutageError("paperless") from exc

    async def _take(self, started: Started, paperless_id: int) -> Taken:
        data = await self._download(started.client, paperless_id)
        async with self.maker() as session:
            store = DocumentStore(
                session, storage=self.storage, printer=self.printer, settings=self.settings
            )
            taken = (
                data if isinstance(data, Taken) else await self._match(store, data, paperless_id)
            )
            if taken.result == "accepted":
                await self._link(session, taken.document_id, paperless_id, started.actor)
            await self._record(session, paperless_id, taken)
            await session.commit()
        return taken

    async def _match(self, store: DocumentStore, data: bytes, paperless_id: int) -> Taken:
        same = await store.same_file(file_sha256(data))
        if same is not None:
            return Taken("accepted", document_id=same.document_id)
        return await self._upload(store, data, paperless_id)

    async def _upload(self, store: DocumentStore, data: bytes, paperless_id: int) -> Taken:
        try:
            await scanner.scan_or_raise(data, self.settings)
        except UnsupportedMediaTypeError:
            return Taken("refused", note=MALWARE)
        except ServiceUnavailableError as exc:
            raise OutageError("scanner") from exc
        try:
            async with store.session.begin_nested():
                document, _ = await store.take(
                    [data], None, source=Source(paperless_id=paperless_id)
                )
        except ValidationProblem as exc:
            return Taken("refused", note=note_of(exc))
        except ServiceUnavailableError as exc:
            raise outage_of(exc) from exc
        return Taken("accepted", document_id=document.id)

    async def _link(
        self,
        session: AsyncSession,
        document_id: uuid.UUID | None,
        paperless_id: int,
        actor: uuid.UUID | None,
    ) -> None:
        """Link the document to the Paperless document (spec 003469)."""
        if document_id is None or actor is None:
            return
        ref = document_ref(paperless_id)
        stored = await _stored(session, ref)
        ends = (("document", document_id), (LINK_KIND, ref))
        if stored and await link_between(session, *ends) is None:
            session.add(Link.between(*ends, actor))

    async def _record(self, session: AsyncSession, paperless_id: int, taken: Taken) -> None:
        values: dict[str, Any] = {
            "result": taken.result,
            "code": taken.note,
            "document_id": taken.document_id,
            "marked": False,
            "processed_at": self.now,
        }
        await session.execute(
            pg_insert(PaperlessImport)
            .values(paperless_id=paperless_id, attempts=0, **values)
            .on_conflict_do_update(index_elements=[PaperlessImport.paperless_id], set_=values)
        )
        await audit_record(
            session,
            actor=SYSTEM_ACTOR,
            action=AuditAction.PAPERLESS_IMPORTED,
            target_type="document" if taken.document_id else "paperless_document",
            target_id=str(taken.document_id or paperless_id),
            data={"paperlessId": paperless_id, "result": taken.result, "note": taken.note},
        )

    async def _outage(self, paperless_id: int, cause: Cause) -> Taken | None:
        """Count a failed attempt; the fifth refuses the document (spec 003465)."""
        async with self.maker() as session:
            found = await session.get(PaperlessImport, paperless_id, with_for_update=True)
            attempts = (found.attempts if found is not None else 0) + 1
            taken = Taken("refused", note=f"import_failed: {cause}")
            if attempts >= MAX_ATTEMPTS:
                await self._record(session, paperless_id, taken)
            else:
                await session.execute(
                    pg_insert(PaperlessImport)
                    .values(
                        paperless_id=paperless_id,
                        result="pending",
                        attempts=attempts,
                        processed_at=self.now,
                    )
                    .on_conflict_do_update(
                        index_elements=[PaperlessImport.paperless_id],
                        set_={"attempts": attempts, "processed_at": self.now},
                    )
                )
            await session.commit()
        return taken if attempts >= MAX_ATTEMPTS else None

    async def _mark(self, started: Started, paperless_id: int, taken: Taken) -> None:
        """Add the tag of the result and the note of a refusal (spec 003464)."""
        client, tags = started.client, started.tags
        try:
            if taken.result == "refused":
                await client.add_tag(paperless_id, tags.refused)
                if taken.note:
                    await client.add_note(paperless_id, taken.note)
            else:
                await client.add_tag(paperless_id, tags.done)
        except PaperlessError as exc:
            if exc.code == "unauthorized":
                raise StopRunError(NO_WRITE_RIGHT) from exc
            return
        async with self.maker() as session:
            await session.execute(
                update(PaperlessImport)
                .where(PaperlessImport.paperless_id == paperless_id)
                .values(marked=True)
            )
            await session.commit()


def _sessionmaker(ctx: dict[str, Any]) -> async_sessionmaker[AsyncSession]:
    """Return the DB sessionmaker (tests inject one via ``ctx['import_sessionmaker']``)."""
    maker = ctx.get("import_sessionmaker")
    return maker if maker is not None else get_sessionmaker()


async def import_paperless_scans(ctx: dict[str, Any], now: datetime | None = None) -> int:
    """Run the scan import when it is due; return the number of processed documents."""
    printer = ctx.get("document_printer")
    maker = _sessionmaker(ctx)
    if printer is None or not (
        await job_feature_on(maker, Feature.PAPERLESS)
        and await job_feature_on(maker, Feature.DOCUMENTS)
    ):
        return 0
    run = ImportRun(
        maker, ctx["settings"], ctx.get("object_storage"), printer, now or datetime.now(UTC)
    )
    outcome = await run.run()
    return outcome.accepted + outcome.refused if outcome is not None else 0
