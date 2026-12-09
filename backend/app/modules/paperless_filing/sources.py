"""Find the files that the platform must file in Paperless.

Four parts file documents: the final protocols (spec 002516), the Anträge in an end state
of the flow (spec 003110, 002535), the versions of a Haushaltsplan in force
(spec 002518) and the documents without an element (spec 003374). An end state is a
state with `is_terminal`, so an approved state on the way does not file a copy.

A job files a version of a document (spec 003375): the current version. A version job
names the version as its source. When an element that must be filed has no document yet,
an element job names the element; the job makes the document as the action does when it
builds its file (`FileBuilder`).

`new_filings` finds the files of the events since the switch of their part went on.
`backfill_filings` finds the elements and documents from before that have no filed
document (spec 002530). Both give only files without a job, and the unique key of the
record stops a second job when two runs race. A version that a job names is never filed
again (spec 002520), also a version that the migration bound to an old filing
(spec 003378).

A part whose switch is off gives no file (spec 002512).
"""

from __future__ import annotations

from datetime import datetime
from typing import Literal
from uuid import UUID

from sqlalchemy import ColumnElement, Select, and_, exists, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy.orm import InstrumentedAttribute

from app.modules.applications.models import Application, StatusEvent
from app.modules.budget.plan_models import BudgetPlanVersion
from app.modules.document_store.models import Document, DocumentVersion
from app.modules.files.models import Attachment
from app.modules.flow.models import State
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.paperless.connection import Part, part_since
from app.modules.paperless.filings import NewFiling
from app.modules.paperless.models import PaperlessFiling, PaperlessSettings
from app.modules.paperless.schemas import FilingKind

#: The most files of one kind that one scan opens jobs for. The next run takes the rest.
SCAN_LIMIT = 50

#: The placeholder title of a plan job; the job sets the title of the plan when it files.
PLAN_TITLE = "Haushaltsplan"

Variant = Literal["internal", "public"]


def application_title(data: object) -> str:
    """The title of an Antrag from its answers, or "Antrag" without one."""
    title = data.get("title") if isinstance(data, dict) else None
    return title.strip() if isinstance(title, str) and title.strip() else "Antrag"


def _has_job(kind: str, source_id: InstrumentedAttribute[UUID]) -> ColumnElement[bool]:
    """A job of this kind exists for the source record."""
    return exists().where(PaperlessFiling.kind == kind, PaperlessFiling.source_id == source_id)


def _has_event_job(
    kind: str, element_id: InstrumentedAttribute[UUID], source_at: ColumnElement[datetime]
) -> ColumnElement[bool]:
    """A job of this kind exists for the element at this event."""
    return exists().where(
        PaperlessFiling.kind == kind,
        PaperlessFiling.element_id == element_id,
        PaperlessFiling.source_at == source_at,
    )


def _has_element_job(kind: str, element_id: InstrumentedAttribute[UUID]) -> ColumnElement[bool]:
    """A job of this kind exists for the element, from any event."""
    return exists().where(PaperlessFiling.kind == kind, PaperlessFiling.element_id == element_id)


def _version_has_job() -> ColumnElement[bool]:
    """A job names the version, also an old filing that the migration bound to it."""
    return exists().where(PaperlessFiling.version_id == DocumentVersion.id)


def _archive_versions[*T](query: Select[*T]) -> Select[*T]:
    """Join the current version of each document that has no job."""
    return query.join(
        DocumentVersion,
        and_(
            DocumentVersion.document_id == Document.id,
            DocumentVersion.number == Document.current,
        ),
    ).where(~_version_has_job())


def _no_document(kind: str, element_id: InstrumentedAttribute[UUID]) -> ColumnElement[bool]:
    """The element has no document."""
    return ~exists().where(Document.from_kind == kind, Document.from_id == element_id)


def _no_variant(protocol_id: InstrumentedAttribute[UUID], variant: Variant) -> ColumnElement[bool]:
    """The protocol has no document of the variant."""
    return ~exists().where(
        Document.from_kind == "protocol",
        Document.from_id == protocol_id,
        Document.variant == variant,
    )


def _since(
    since: datetime | None, *moments: ColumnElement[datetime] | InstrumentedAttribute[datetime]
) -> tuple[ColumnElement[bool], ...]:
    """A filter for an event at or after ``since``; no filter without it."""
    return () if since is None else (or_(*(moment >= since for moment in moments)),)


def _protocol_title(title: str, *, public: bool) -> str:
    return f"{title} (öffentlich)" if public else title


async def _protocols(
    session: AsyncSession, since: datetime | None, *, variant: Variant, actor: str | None
) -> list[NewFiling]:
    """The jobs of the internal or the public document of the final protocols.

    A new version of a final protocol is filed too (spec 002521). In the backfill
    (``since`` None) a protocol with any job is left out.
    """
    public = variant == "public"
    kind: FilingKind = "protocol_public" if public else "protocol"
    finalized = func.coalesce(Protocol.finalized_at, Protocol.created_at)
    own = _since(since, finalized, DocumentVersion.created_at)
    fresh = () if since is not None else (~_has_element_job(kind, Protocol.id),)
    versions = await session.execute(
        _archive_versions(
            select(DocumentVersion.id, DocumentVersion.created_at, Protocol.id, Meeting.title)
            .select_from(Document)
            .join(Protocol, Protocol.id == Document.from_id)
            .join(Meeting, Meeting.id == Protocol.meeting_id)
        )
        .where(
            Document.from_kind == "protocol",
            Document.variant == variant,
            Protocol.status == "final",
            *own,
            *fresh,
        )
        .order_by(DocumentVersion.created_at, DocumentVersion.id)
        .limit(SCAN_LIMIT)
    )
    without = await session.execute(
        select(Protocol.id, finalized, Meeting.title)
        .join(Meeting, Meeting.id == Protocol.meeting_id)
        .where(
            Protocol.status == "final",
            _no_variant(Protocol.id, variant),
            *_since(since, finalized),
            ~(
                _has_event_job(kind, Protocol.id, finalized)
                if since is not None
                else _has_element_job(kind, Protocol.id)
            ),
        )
        .order_by(finalized, Protocol.id)
        .limit(SCAN_LIMIT)
    )
    return [
        *(
            NewFiling(
                kind=kind,
                element_id=protocol_id,
                source_id=version_id,
                source_at=at,
                title=_protocol_title(title, public=public),
                version_id=version_id,
                actor=actor,
            )
            for version_id, at, protocol_id, title in versions.tuples()
        ),
        *(
            NewFiling(
                kind=kind,
                element_id=protocol_id,
                source_id=protocol_id,
                source_at=at,
                title=_protocol_title(title, public=public),
                actor=actor,
            )
            for protocol_id, at, title in without.tuples()
        ),
    ]


def _end_entry() -> ColumnElement[datetime]:
    """The newest change of the Antrag into its current state, an end state."""
    return (
        select(func.max(StatusEvent.at))
        .where(
            StatusEvent.application_id == Application.id,
            StatusEvent.to_state_id == Application.current_state_id,
        )
        .correlate(Application)
        .scalar_subquery()
    )


def _end_actor() -> ColumnElement[str | None]:
    """The person who moved the Antrag into its current state, an end state (spec 002531)."""
    return (
        select(StatusEvent.actor)
        .where(
            StatusEvent.application_id == Application.id,
            StatusEvent.to_state_id == Application.current_state_id,
        )
        .order_by(StatusEvent.at.desc(), StatusEvent.id.desc())
        .limit(1)
        .correlate(Application)
        .scalar_subquery()
    )


async def _applications(
    session: AsyncSession, since: datetime | None, actor: str | None
) -> list[NewFiling]:
    """The jobs of the documents of the Anträge in an end state (spec 003110).

    The job of an Antrag without a document makes it (spec 003375). An old filing of the
    same change into the end state has the same moment, so the Antrag is not filed again.
    """
    entry = _end_entry()
    fresh = () if since is not None else (~_has_element_job("application", Application.id),)
    versions = await session.execute(
        _archive_versions(
            select(
                DocumentVersion.id,
                DocumentVersion.created_at,
                Application.id,
                Application.data,
                _end_actor(),
            )
            .select_from(Document)
            .join(Application, Application.id == Document.from_id)
            .join(State, State.id == Application.current_state_id)
        )
        .where(
            Document.from_kind == "application",
            State.is_terminal.is_(True),
            *_since(since, entry, DocumentVersion.created_at),
            *fresh,
        )
        .order_by(DocumentVersion.created_at, DocumentVersion.id)
        .limit(SCAN_LIMIT)
    )
    without = await session.execute(
        select(Application.id, entry, Application.data, _end_actor())
        .join(State, State.id == Application.current_state_id)
        .where(
            State.is_terminal.is_(True),
            entry.is_not(None),
            _no_document("application", Application.id),
            *_since(since, entry),
            ~(
                _has_event_job("application", Application.id, entry)
                if since is not None
                else _has_element_job("application", Application.id)
            ),
        )
        .order_by(entry, Application.id)
        .limit(SCAN_LIMIT)
    )
    return [
        *(
            NewFiling(
                kind="application",
                element_id=application_id,
                source_id=version_id,
                source_at=at,
                title=application_title(data),
                application_id=application_id,
                version_id=version_id,
                actor=actor or mover,
            )
            for version_id, at, application_id, data, mover in versions.tuples()
        ),
        *(
            NewFiling(
                kind="application",
                element_id=application_id,
                source_id=application_id,
                source_at=at,
                title=application_title(data),
                application_id=application_id,
                actor=actor or mover,
            )
            for application_id, at, data, mover in without.tuples()
            if at is not None
        ),
    ]


async def _attachments(
    session: AsyncSession, since: datetime | None, actor: str | None
) -> list[NewFiling]:
    """The clean attachments of the Anträge in an end state that have no job.

    An attachment without a clean virus scan is left out (spec 002535).
    """
    entry = _end_entry()
    rows = await session.execute(
        select(
            Attachment.id,
            Attachment.filename,
            Application.id,
            Application.data,
            entry,
            _end_actor(),
        )
        .join(Application, Application.id == Attachment.application_id)
        .join(State, State.id == Application.current_state_id)
        .where(
            State.is_terminal.is_(True),
            entry.is_not(None),
            *_since(since, entry),
            Attachment.scanned.is_(True),
            Attachment.scan_result == "clean",
            Attachment.storage_key.is_not(None),
            ~_has_job("attachment", Attachment.id),
        )
        .order_by(entry, Attachment.created_at, Attachment.id)
        .limit(SCAN_LIMIT)
    )
    return [
        NewFiling(
            kind="attachment",
            element_id=application_id,
            source_id=attachment_id,
            source_at=at,
            title=f"{application_title(data)} – {filename}",
            application_id=application_id,
            actor=actor or mover,
        )
        for attachment_id, filename, application_id, data, at, mover in rows.tuples()
        if at is not None
    ]


async def _plans(
    session: AsyncSession, since: datetime | None, actor: str | None
) -> list[NewFiling]:
    """The jobs of the documents of the plan versions in force (spec 002518).

    The element of the job is the plan, so its page links to the document. The job of a
    version without a document makes it.
    """
    in_force = func.coalesce(BudgetPlanVersion.in_force_at, BudgetPlanVersion.created_at)
    fresh = () if since is not None else (~_has_element_job("plan", BudgetPlanVersion.plan_id),)
    versions = await session.execute(
        _archive_versions(
            select(DocumentVersion.id, DocumentVersion.created_at, BudgetPlanVersion.plan_id)
            .select_from(Document)
            .join(BudgetPlanVersion, BudgetPlanVersion.id == Document.from_id)
        )
        .where(
            Document.from_kind == "plan_version",
            BudgetPlanVersion.state == "in_force",
            *_since(since, in_force, DocumentVersion.created_at),
            *fresh,
        )
        .order_by(DocumentVersion.created_at, DocumentVersion.id)
        .limit(SCAN_LIMIT)
    )
    without = await session.execute(
        select(BudgetPlanVersion.id, BudgetPlanVersion.plan_id, in_force)
        .where(
            BudgetPlanVersion.state == "in_force",
            _no_document("plan_version", BudgetPlanVersion.id),
            *_since(since, in_force),
            ~_has_job("plan", BudgetPlanVersion.id),
        )
        .order_by(in_force, BudgetPlanVersion.id)
        .limit(SCAN_LIMIT)
    )
    return [
        *(
            NewFiling(
                kind="plan",
                element_id=plan_id,
                source_id=version_id,
                source_at=at,
                title=PLAN_TITLE,
                version_id=version_id,
                actor=actor,
            )
            for version_id, at, plan_id in versions.tuples()
        ),
        *(
            NewFiling(
                kind="plan",
                element_id=plan_id,
                source_id=plan_version_id,
                source_at=at,
                title=PLAN_TITLE,
                actor=actor,
            )
            for plan_version_id, plan_id, at in without.tuples()
        ),
    ]


async def _documents(
    session: AsyncSession, since: datetime | None, actor: str | None
) -> list[NewFiling]:
    """The jobs of the versions of the documents without an element (spec 003374).

    In the backfill a document with any job is left out (spec 002530).
    """
    fresh = () if since is not None else (~_has_element_job("document", Document.id),)
    rows = await session.execute(
        _archive_versions(
            select(
                DocumentVersion.id, DocumentVersion.created_at, Document.id, Document.title
            ).select_from(Document)
        )
        .where(
            Document.from_kind.is_(None),
            *_since(since, DocumentVersion.created_at),
            *fresh,
        )
        .order_by(DocumentVersion.created_at, DocumentVersion.id)
        .limit(SCAN_LIMIT)
    )
    return [
        NewFiling(
            kind="document",
            element_id=document_id,
            source_id=version_id,
            source_at=at,
            title=title or "-",
            version_id=version_id,
            actor=actor,
        )
        for version_id, at, document_id, title in rows.tuples()
    ]


def open_kinds(settings: PaperlessSettings) -> tuple[str, ...]:
    """The kinds of filing whose part is on. A job of another kind waits."""
    return (
        *(("protocol", "protocol_public") if part_since(settings, "protocols") else ()),
        *(("application", "attachment") if part_since(settings, "applications") else ()),
        *(("plan",) if part_since(settings, "plans") else ()),
        *(("document",) if part_since(settings, "documents") else ()),
    )


async def _scan(
    session: AsyncSession,
    settings: PaperlessSettings,
    *,
    backfill: bool,
    actor: str | None,
) -> list[NewFiling]:
    """The files of each part whose switch is on."""

    def since(part: Part) -> datetime | None:
        return None if backfill else part_since(settings, part)

    def on(part: Part) -> bool:
        return part_since(settings, part) is not None

    return [
        *(
            await _protocols(session, since("protocols"), variant="internal", actor=actor)
            if on("protocols")
            else []
        ),
        *(
            await _protocols(session, since("protocols"), variant="public", actor=actor)
            if on("protocols")
            else []
        ),
        *(await _applications(session, since("applications"), actor) if on("applications") else []),
        *(await _attachments(session, since("applications"), actor) if on("applications") else []),
        *(await _plans(session, since("plans"), actor) if on("plans") else []),
        *(await _documents(session, since("documents"), actor) if on("documents") else []),
    ]


async def new_filings(session: AsyncSession, settings: PaperlessSettings) -> list[NewFiling]:
    """The files of the events since the switch of each part went on."""
    return await _scan(session, settings, backfill=False, actor=None)


async def backfill_filings(
    session: AsyncSession, settings: PaperlessSettings, actor: str
) -> list[NewFiling]:
    """The files of the elements and documents that have no job, for each part that is on."""
    return await _scan(session, settings, backfill=True, actor=actor)
