"""Build the file of one filing with the data of its document.

A filing of a protocol, an Antrag, a plan version or a document without an element files
a stored version of a document, never a PDF that renders only for Paperless
(spec 003375). The job of an element without a document makes the document first, as the
action of the element does, and binds itself to its version. An attachment gives its
stored file. Each file carries the title, the date of its event, the document type, the
correspondent, the name of its Gremium, the number of its document and the address of its
element or its document in the platform (spec 002519).
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date, datetime
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.models import Application
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_models import Budget
from app.modules.document_pages.elements import ElementRenderer
from app.modules.document_store.models import Document, DocumentVersion, format_document_number
from app.modules.document_store.service import DocumentStore, Printer
from app.modules.documents.router import application_pdf_filename
from app.modules.files.models import Attachment
from app.modules.files.storage import ObjectStorage, StorageError
from app.modules.gremien.models import Gremium
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.paperless import filings
from app.modules.paperless.models import PaperlessFiling
from app.modules.paperless_filing.sources import application_title
from app.modules.protocol.filename import protocol_pdf_filename
from app.modules.protocol.public import meeting_day
from app.settings import Settings
from app.shared.errors import AppError, NotFoundError
from app.shared.filenames import title_token

PDF = "application/pdf"

#: The document type in Paperless of each kind of element (spec 002519).
ELEMENT_TYPES: dict[str, str] = {
    "protocol": "Protokoll",
    "protocol_public": "Protokoll",
    "application": "Antrag",
    "attachment": "Antrag",
    "plan": "Haushaltsplan",
}

#: The element and the variant of the document of each kind of filing.
_DOCUMENT_OF: dict[str, tuple[str, str | None]] = {
    "protocol": ("protocol", "internal"),
    "protocol_public": ("protocol", "public"),
    "application": ("application", None),
    "plan": ("plan_version", None),
}


class BuildError(Exception):
    """The file of a filing could not be built.

    ``code`` is the short cause. ``final`` tells that a new try cannot repair it: the
    element or its file is gone, or the render service refuses the document.
    """

    def __init__(self, code: str, *, final: bool) -> None:
        """Keep the cause code and whether the failure is final."""
        super().__init__(code)
        self.code: str = code
        self.final: bool = final


class NothingToFile(Exception):
    """The version of an element job already has a job of its own (spec 002520)."""


@dataclass(frozen=True, slots=True)
class Prepared:
    """One file with the data of its document."""

    filename: str
    content: bytes
    mime: str
    title: str
    created: date
    document_type: str
    gremium: str | None
    link: str
    correspondent: str | None = None
    number: str | None = None


@dataclass(frozen=True, slots=True)
class _Element:
    """The data of the element of a filed version."""

    filename: str
    title: str
    gremium_id: UUID | None
    path: str


@dataclass(frozen=True, slots=True)
class FileBuilder:
    """Build the files of the filings, bound to one session of the worker."""

    session: AsyncSession
    storage: ObjectStorage | None
    settings: Settings
    printer: Printer | None = None

    def _day(self, moment: datetime) -> date:
        """The local day of an event."""
        return moment.astimezone(ZoneInfo(self.settings.local_timezone)).date()

    def _link(self, path: str) -> str:
        return f"{self.settings.public_base_url.rstrip('/')}{path}"

    async def _gremium(self, gremium_id: UUID | None) -> str | None:
        if gremium_id is None:
            return None
        return await self.session.scalar(select(Gremium.name).where(Gremium.id == gremium_id))

    async def _stored(self, key: str | None) -> bytes:
        """Read one object of the storage.

        Raises:
            BuildError: The object has no key (final) or the storage fails.
        """
        if key is None:
            raise BuildError("source_missing", final=True)
        if self.storage is None:
            raise BuildError("storage", final=False)
        try:
            return await self.storage.get(key)
        except StorageError as exc:
            raise BuildError("storage", final=False) from exc

    async def build(self, filing: PaperlessFiling) -> Prepared:
        """Build the file of a filing.

        Raises:
            BuildError: The element or its file is gone, or the file does not build.
            NothingToFile: The version of an element job has a job of its own.
        """
        if filing.kind == "attachment":
            return await self._attachment(filing)
        document, version = await self._version(filing)
        element = await self._element(filing, document)
        revision = (
            await DocumentStore(
                self.session, storage=self.storage, printer=self.printer, settings=self.settings
            ).revision(version.revision_id)
            if filing.kind == "document"
            else None
        )
        return Prepared(
            filename=element.filename,
            content=await self._stored(version.storage_key),
            mime=PDF,
            title=element.title,
            created=self._day(filing.source_at),
            document_type=(
                ELEMENT_TYPES.get(filing.kind)
                or (revision.title if revision is not None else None)
                or document.doc_type
                or "-"
            ),
            gremium=await self._gremium(element.gremium_id),
            link=self._link(element.path),
            correspondent=document.correspondent,
            number=format_document_number(document.number),
        )

    async def number(self, filing: PaperlessFiling) -> str | None:
        """The number of the document of a filed version, else None (spec 002519)."""
        if filing.version_id is None:
            return None
        number = await self.session.scalar(
            select(Document.number)
            .join(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(DocumentVersion.id == filing.version_id)
        )
        return format_document_number(number) if number is not None else None

    # ---- the version -----------------------------------------------------------------

    async def _version(self, filing: PaperlessFiling) -> tuple[Document, DocumentVersion]:
        """The document and the version that the filing files.

        Raises:
            BuildError: The version is gone (final) or the document does not render.
            NothingToFile: The version of an element job has a job of its own.
        """
        version_id = filing.version_id or await self._make(filing)
        version = await self.session.get(DocumentVersion, version_id)
        document = (
            await self.session.get(Document, version.document_id) if version is not None else None
        )
        if version is None or document is None:
            raise BuildError("source_missing", final=True)
        return document, version

    def _element_record(self, filing: PaperlessFiling) -> UUID:
        """The record that holds the document of an element job."""
        return filing.source_id if filing.kind == "plan" else filing.element_id

    async def _archive(self, kind: str, element_id: UUID, variant: str | None) -> UUID | None:
        """The current version of the document of an element, else None."""
        return await self.session.scalar(
            select(DocumentVersion.id)
            .join(Document, Document.id == DocumentVersion.document_id)
            .where(
                Document.from_kind == kind,
                Document.from_id == element_id,
                func.coalesce(Document.variant, "") == (variant or ""),
                DocumentVersion.number == Document.current,
            )
        )

    async def _render(self, kind: str, element_id: UUID, variant: str | None) -> UUID | None:
        """Render the document of an element that has none; return its current version."""
        if self.printer is None:
            raise BuildError("render", final=False)
        renderer = ElementRenderer(self.session, self.storage, self.printer, self.settings)
        try:
            found = await renderer.render(kind, element_id)
        except NotFoundError as exc:
            raise BuildError("source_missing", final=True) from exc
        except AppError as exc:
            raise BuildError("render", final=exc.status < 500) from exc
        return await self._archive(kind, element_id, variant) if found else None

    async def _make(self, filing: PaperlessFiling) -> UUID:
        """Make the document of an element job and bind the job to its version.

        The document renders only when the element has none, as its action does, with a
        version without a person (spec 003375).

        Raises:
            BuildError: The element is gone (final) or the document does not render.
            NothingToFile: The version has a job of its own.
        """
        kind, variant = _DOCUMENT_OF.get(filing.kind, ("", None))
        element_id = self._element_record(filing)
        version_id = (
            (await self._archive(kind, element_id, variant))
            or (await self._render(kind, element_id, variant))
            if kind
            else None
        )
        if version_id is None:
            raise BuildError("source_missing", final=True)
        if await filings.version_has_other_job(self.session, version_id, filing.id):
            await filings.drop_filing(self.session, filing.id)
            raise NothingToFile
        await filings.bind_version(self.session, filing.id, version_id)
        return version_id

    # ---- the element -----------------------------------------------------------------

    async def _element(self, filing: PaperlessFiling, document: Document) -> _Element:
        """The file name, the title, the Gremium and the address of the filed version.

        Raises:
            BuildError: The element is gone (final).
        """
        match filing.kind:
            case "protocol" | "protocol_public":
                return await self._protocol(filing, public=filing.kind == "protocol_public")
            case "application":
                return await self._application(filing, document)
            case "plan":
                return await self._plan(document)
            case _:
                title = document.title or format_document_number(document.number)
                stem = title_token(title) or format_document_number(document.number)
                return _Element(
                    filename=f"{stem}.pdf",
                    title=title,
                    gremium_id=None,
                    path=f"/documents/{document.id}",
                )

    async def _protocol(self, filing: PaperlessFiling, *, public: bool) -> _Element:
        """A final protocol. A protocol that is no longer final gives no file."""
        protocol = await self.session.get(Protocol, filing.element_id)
        if protocol is None or protocol.status != "final":
            raise BuildError("source_missing", final=True)
        meeting = await self.session.get(Meeting, protocol.meeting_id)
        if meeting is None:
            raise BuildError("source_missing", final=True)
        return _Element(
            filename=protocol_pdf_filename(meeting.title, meeting_day(meeting), public=public),
            title=f"{meeting.title} (öffentlich)" if public else meeting.title,
            gremium_id=protocol.gremium_id,
            path=f"/meetings/{meeting.id}",
        )

    async def _application(self, filing: PaperlessFiling, document: Document) -> _Element:
        app = await self.session.get(Application, filing.element_id)
        if app is None:
            raise BuildError("source_missing", final=True)
        title = document.title or application_title(app.data)
        return _Element(
            filename=application_pdf_filename(title, self._day(app.created_at)),
            title=title,
            gremium_id=app.gremium_id,
            path=f"/applications/{app.id}",
        )

    async def _plan(self, document: Document) -> _Element:
        if document.from_id is None:
            raise BuildError("source_missing", final=True)
        service = BudgetTreeService(self.session, storage=self.storage, settings=self.settings)
        try:
            plan = await service.plan_of_version(document.from_id)
        except NotFoundError as exc:
            raise BuildError("source_missing", final=True) from exc
        gremium_id = await self.session.scalar(
            select(Budget.gremium_id).where(Budget.id == plan.budget_id)
        )
        title = document.title or "-"
        return _Element(
            filename=f"{title_token(title) or 'Haushaltsplan'}.pdf",
            title=title,
            gremium_id=gremium_id,
            path=f"/budget/plan?budget={plan.budget_id}&fy={plan.fiscal_year_id}",
        )

    async def _attachment(self, filing: PaperlessFiling) -> Prepared:
        """One attachment of an Antrag, only with a clean virus scan."""
        attachment = await self.session.get(Attachment, filing.source_id)
        app = await self.session.get(Application, filing.element_id)
        if (
            attachment is None
            or app is None
            or attachment.application_id != app.id
            or not attachment.scanned
            or attachment.scan_result != "clean"
        ):
            raise BuildError("source_missing", final=True)
        return Prepared(
            filename=attachment.filename,
            content=await self._stored(attachment.storage_key),
            mime=attachment.mime,
            title=f"{application_title(app.data)} – {attachment.filename}",
            created=self._day(filing.source_at),
            document_type="Antrag",
            gremium=await self._gremium(app.gremium_id),
            link=self._link(f"/applications/{app.id}"),
        )
