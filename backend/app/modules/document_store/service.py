"""Make, take, replace, restore and delete documents.

The rules: (spec 003302, 003303, 003306, 003307, 003308, 003309, 003314).

The service writes the dataset with the own address of the document as ``uri``, signs
``data`` and lets the document service render the PDF (spec 003306). An upload goes to
the read of the service; a ``uri`` of a document of the platform adds a version to that
document (spec 003307), anything else becomes a new document (spec 003308). Each PDF is
a version and stays (spec 003309). Each change writes an audit entry without ``data``
(spec 003314). The read rule of a document lives in the module ``document_pages``,
because it needs the read rule of the source element.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import KW_ONLY, dataclass
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record
from app.modules.document_store.catalog import CATALOG_CACHE, service_unavailable
from app.modules.document_store.client import (
    Catalog,
    CatalogType,
    DatasetRejected,
    DocumentServiceClient,
    DocumentServiceError,
    ReadAnswer,
    build_document_client,
)
from app.modules.document_store.models import Document, DocumentVersion, format_document_number
from app.modules.document_store.signing import sign_data
from app.modules.files.storage import ObjectStorage, StorageError
from app.settings import Settings
from app.shared.errors import NotFoundError, ServiceUnavailableError, ValidationProblem

#: The path of a document on the platform; its number follows (spec 003306).
DOCUMENT_PATH = "/documents/"
_PDF = "application/pdf"

#: A source element: its kind and its id (spec 003303).
type SourceRef = tuple[str, uuid.UUID]
#: Find the element of an address of the platform, else None (spec 003308).
type ResolveUri = Callable[[str], Awaitable[SourceRef | None]]


def storage_key(document_id: uuid.UUID, number: int) -> str:
    """The key of a version in the object storage."""
    return f"documents/{document_id}/{number}.pdf"


def _pointer_field(path: str) -> str:
    """Turn the JSON pointer of a service error into the dotted field of a form."""
    return ".".join(part for part in path.removeprefix("/data").split("/") if part) or "data"


def not_found() -> NotFoundError:
    """The answer for a document that does not exist or that the caller does not read."""
    return NotFoundError("Document not found.", code="document_not_found")


@dataclass(frozen=True, slots=True)
class NewDocument:
    """The values of a document to make (spec 003306).

    Without a type and an edition it is the fallback document of the catalog.
    """

    doc_type: str | None
    edition: str | None
    data: dict[str, Any]
    title: str | None = None
    correspondent: str | None = None
    source: SourceRef | None = None
    variant: str | None = None


@dataclass(frozen=True, slots=True)
class Print:
    """A dataset to print: no type and no edition is the fallback document (spec 003306)."""

    uri: str
    doc_type: str | None
    edition: str | None
    data: dict[str, Any]
    correspondent: str | None = None


@dataclass(frozen=True, slots=True)
class Printed:
    """The signed dataset and the PDF that the service made of it."""

    dataset: dict[str, Any]
    pdf: bytes


@dataclass(frozen=True, slots=True)
class Printer:
    """Sign a dataset and let the document service make its PDF (spec 003306, 003315).

    It stores nothing; `DocumentStore` stores the PDF of a document.
    """

    client: DocumentServiceClient
    settings: Settings

    async def print(self, job: Print) -> Printed:
        """Make the PDF of a dataset.

        Raises:
            ValidationProblem: ``document_data_invalid`` with the errors of the service.
            ServiceUnavailableError: ``documents_service_unavailable``.
        """
        typed = {"type": job.doc_type, "version": job.edition} if job.doc_type else {}
        dataset = {
            "uri": job.uri,
            **typed,
            "correspondent": job.correspondent,
            "data": job.data,
            "signature": sign_data(job.data, self.settings),
        }
        try:
            return Printed(dataset, await self.client.render(dataset))
        except DatasetRejected as exc:
            raise ValidationProblem(
                "The data does not match the schema of the document type.",
                code="document_data_invalid",
                errors=[{"field": _pointer_field(e.path), "msg": e.message} for e in exc.errors],
            ) from exc
        except DocumentServiceError as exc:
            raise service_unavailable() from exc


@dataclass(frozen=True, slots=True)
class DocumentStore:
    """The writes of the documents for one request or job.

    It holds the session, the object storage, the client, the settings and the link kinds.
    """

    session: AsyncSession
    _: KW_ONLY
    storage: ObjectStorage | None
    client: DocumentServiceClient | None
    settings: Settings
    link_kinds: tuple[str, ...] = ()

    def _client(self) -> DocumentServiceClient:
        if self.client is None:
            raise NotFoundError("Documents are not configured.", code="documents_not_configured")
        return self.client

    def _storage(self) -> ObjectStorage:
        if self.storage is None:
            raise ServiceUnavailableError("No object storage.", code="storage_unavailable")
        return self.storage

    async def catalog(self) -> Catalog:
        """The catalog of the document types (spec 003305)."""
        return await CATALOG_CACHE.get(self._client())

    def uri_of(self, document: Document) -> str:
        """The address of the document on the platform (spec 003306)."""
        base = self.settings.public_base_url.rstrip("/")
        return f"{base}{DOCUMENT_PATH}{format_document_number(document.number)}"

    def number_of(self, uri: str | None) -> str | None:
        """The eight characters of a document number in an address of the platform."""
        prefix = f"{self.settings.public_base_url.rstrip('/')}{DOCUMENT_PATH}D-"
        if not uri or not uri.startswith(prefix):
            return None
        return uri.removeprefix(prefix).split("/", 1)[0].split("?", 1)[0] or None

    async def get(self, document_id: uuid.UUID) -> Document:
        """The document with the id, else 404."""
        document = await self.session.get(Document, document_id)
        if document is None:
            raise not_found()
        return document

    async def by_number(self, number: str) -> Document | None:
        """The document with the number (without ``D-``), else None."""
        return (
            await self.session.scalars(select(Document).where(Document.number == number))
        ).first()

    async def versions(self, document: Document) -> list[DocumentVersion]:
        """The versions of a document, the newest first."""
        rows = await self.session.scalars(
            select(DocumentVersion)
            .where(DocumentVersion.document_id == document.id)
            .order_by(DocumentVersion.number.desc())
        )
        return list(rows.all())

    async def version(self, document: Document, number: int | None = None) -> DocumentVersion:
        """The version ``number`` of a document, the current one without a number."""
        wanted = document.current if number is None else number
        found = (
            await self.session.scalars(
                select(DocumentVersion).where(
                    DocumentVersion.document_id == document.id,
                    DocumentVersion.number == wanted,
                )
            )
        ).first()
        if found is None:
            raise NotFoundError("Version not found.", code="document_version_not_found")
        return found

    async def pdf(self, version: DocumentVersion) -> bytes:
        """The bytes of the PDF of a version."""
        try:
            return await self._storage().get(version.storage_key)
        except StorageError as exc:
            raise ServiceUnavailableError(
                "The PDF is not readable.", code="storage_unavailable"
            ) from exc

    async def make(self, new: NewDocument, actor: uuid.UUID | None) -> Document:
        """Make a document and its first version through the service (spec 003306).

        Raises:
            ValidationProblem: ``document_type_unknown``, or the errors of the service.
        """
        document, _ = await self.make_pdf(new, actor)
        return document

    async def make_pdf(
        self, new: NewDocument, actor: uuid.UUID | None
    ) -> tuple[Document, bytes]:
        """Make a document as `make` does, and return the PDF of its first version too.

        Raises:
            ValidationProblem: ``document_type_unknown``, or the errors of the service.
        """
        catalog = await self.catalog()
        found = catalog.find(new.doc_type) if new.doc_type else None
        known = (
            catalog.has(new.doc_type, new.edition or "")
            if new.doc_type
            else catalog.fallback is not None and new.edition is None
        )
        if not known:
            raise ValidationProblem(
                "The catalog has no such document type or edition.",
                code="document_type_unknown",
                errors=[{"field": "type", "msg": "document_type_unknown"}],
            )
        fallback_title = new.data.get("title")
        document = Document(
            doc_type=new.doc_type,
            edition=new.edition,
            title=new.title
            or (found.title if found else None)
            or (fallback_title if isinstance(fallback_title, str) else None),
            correspondent=new.correspondent,
            from_kind=new.source[0] if new.source else None,
            from_id=new.source[1] if new.source else None,
            variant=new.variant,
            current=1,
            created_by=actor,
        )
        self.session.add(document)
        await self.session.flush()
        _, pdf = await self._render(document, new.data, actor, number=1)
        await link_source(self.session, document, actor, self.link_kinds)
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_CREATE,
            target_type="document",
            target_id=str(document.id),
            data={
                "number": format_document_number(document.number),
                "type": document.doc_type,
                "edition": document.edition,
                "from": _source_data(document),
            },
        )
        return document, pdf

    async def render_again(
        self, document: Document, data: dict[str, Any], actor: uuid.UUID | None
    ) -> tuple[DocumentVersion, bytes]:
        """Render a document again and add the PDF as its current version (spec 003315).

        Returns:
            The new version and its PDF.
        """
        number = await self._next_number(document)
        version, pdf = await self._render(document, data, actor, number=number)
        document.current = number
        await self._replaced(document, version, actor)
        return version, pdf

    async def _render(
        self, document: Document, data: dict[str, Any], actor: uuid.UUID | None, *, number: int
    ) -> tuple[DocumentVersion, bytes]:
        printed = await Printer(self._client(), self.settings).print(
            Print(
                uri=self.uri_of(document),
                doc_type=document.doc_type,
                edition=document.edition,
                correspondent=document.correspondent,
                data=data,
            )
        )
        version = await self._store(
            document,
            printed.pdf,
            number=number,
            origin="generated",
            dataset=printed.dataset,
            signature="valid",
            actor=actor,
        )
        return version, printed.pdf

    async def _store(
        self,
        document: Document,
        pdf: bytes,
        *,
        number: int,
        origin: str,
        dataset: dict[str, Any] | None,
        signature: str,
        actor: uuid.UUID | None,
        read: ReadAnswer | None = None,
    ) -> DocumentVersion:
        key = storage_key(document.id, number)
        try:
            await self._storage().put(key, pdf, _PDF)
        except StorageError as exc:
            raise ServiceUnavailableError(
                "The PDF is not storable.", code="storage_unavailable"
            ) from exc
        version = DocumentVersion(
            document_id=document.id,
            number=number,
            origin=origin,
            storage_key=key,
            size=len(pdf),
            dataset=dataset,
            read_source=read.source if read else None,
            signature=signature,
            read_date=read.read_date if read else None,
            created_by=actor,
        )
        self.session.add(version)
        await self.session.flush()
        return version

    async def _next_number(self, document: Document) -> int:
        await self.session.refresh(document, with_for_update=True)
        last = await self.session.scalar(
            select(func.max(DocumentVersion.number)).where(
                DocumentVersion.document_id == document.id
            )
        )
        return (last or 0) + 1

    async def take(
        self, pdf: bytes, actor: uuid.UUID | None, resolve: ResolveUri
    ) -> tuple[Document, bool]:
        """Read an upload and add it to its document or make a new one (spec 003307, 003308).

        Returns:
            The document and whether the upload made it new.
        """
        try:
            answer = await self._client().read(pdf)
        except DocumentServiceError as exc:
            if exc.status is not None and 400 <= exc.status < 500:
                raise ValidationProblem(
                    "The file is not a PDF that the document service reads.",
                    code="document_unreadable",
                ) from exc
            raise service_unavailable() from exc
        number = self.number_of(answer.uri)
        document = await self.by_number(number) if number else None
        if document is not None:
            await self._take_version(document, pdf, answer, actor)
            return document, False
        return await self._take_new(pdf, answer, actor, resolve), True

    async def _take_version(
        self, document: Document, pdf: bytes, answer: ReadAnswer, actor: uuid.UUID | None
    ) -> None:
        version = await self._store(
            document,
            pdf,
            number=await self._next_number(document),
            origin="uploaded",
            dataset=answer.dataset,
            signature=answer.signature,
            actor=actor,
            read=answer,
        )
        document.current = version.number
        await self._replaced(document, version, actor)

    async def _known_type(self, doc_type: str | None) -> CatalogType | None:
        """The catalog entry of a read type; None when unknown or without the service."""
        if not doc_type:
            return None
        try:
            return (await self.catalog()).find(doc_type)
        except ServiceUnavailableError:
            return None

    async def _take_new(
        self, pdf: bytes, answer: ReadAnswer, actor: uuid.UUID | None, resolve: ResolveUri
    ) -> Document:
        source = await resolve(answer.uri) if answer.uri else None
        found = await self._known_type(answer.type)
        document = Document(
            doc_type=answer.type,
            edition=answer.version,
            title=answer.title or (found.title if found else None),
            correspondent=answer.correspondent,
            from_kind=source[0] if source else None,
            from_id=source[1] if source else None,
            current=1,
            created_by=actor,
        )
        self.session.add(document)
        await self.session.flush()
        await self._store(
            document,
            pdf,
            number=1,
            origin="uploaded",
            dataset=answer.dataset,
            signature=answer.signature,
            actor=actor,
            read=answer,
        )
        await link_source(self.session, document, actor, self.link_kinds)
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_UPLOAD,
            target_type="document",
            target_id=str(document.id),
            data={
                "number": format_document_number(document.number),
                "source": answer.source,
                "signature": answer.signature,
                "from": _source_data(document),
            },
        )
        return document

    async def _replaced(
        self, document: Document, version: DocumentVersion, actor: uuid.UUID | None
    ) -> None:
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_REPLACE,
            target_type="document",
            target_id=str(document.id),
            data={
                "number": format_document_number(document.number),
                "version": version.number,
                "origin": version.origin,
                "signature": version.signature,
            },
        )

    async def restore(self, document: Document, number: int, actor: uuid.UUID | None) -> None:
        """Make an earlier version the current one again (spec 003309)."""
        version = await self.version(document, number)
        old, document.current = document.current, version.number
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_RESTORE,
            target_type="document",
            target_id=str(document.id),
            data={"number": format_document_number(document.number), "old": old, "new": number},
        )

    async def update(
        self,
        document: Document,
        *,
        title: str | None,
        source: SourceRef | None,
        actor: uuid.UUID | None,
    ) -> None:
        """Change the title and the source of a document (spec 003302, 003308)."""
        old = {"title": document.title, "from": _source_data(document)}
        kind, target = source or (None, None)
        for name, value in (("title", title), ("from_kind", kind), ("from_id", target)):
            setattr(document, name, value)
        await link_source(self.session, document, actor, self.link_kinds)
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_UPDATE,
            target_type="document",
            target_id=str(document.id),
            data={"old": old, "new": {"title": title, "from": _source_data(document)}},
        )

    async def delete(self, document: Document, actor: uuid.UUID | None) -> list[str]:
        """Delete a document; return the storage keys to remove after the commit."""
        keys = [v.storage_key for v in await self.versions(document)]
        await record(
            self.session,
            actor=str(actor) if actor else None,
            action=AuditAction.DOCUMENT_DELETE,
            target_type="document",
            target_id=str(document.id),
            data={"number": format_document_number(document.number), "type": document.doc_type},
        )
        await self.session.delete(document)
        await self.session.flush()
        return keys

    async def drop_files(self, keys: list[str]) -> None:
        """Remove the PDFs of a deleted document; a failure leaves an orphan, never an error."""
        if self.storage is None:
            return
        for key in keys:
            try:
                await self.storage.remove(key)
            except StorageError:
                continue


def _end_key(kind: str, end_id: uuid.UUID) -> tuple[bytes, bytes]:
    """The order of the ends of a link: by kind (byte order), then by id (spec 001401)."""
    return kind.encode(), end_id.bytes


async def link_source(
    session: AsyncSession, document: Document, actor: uuid.UUID | None, link_kinds: tuple[str, ...]
) -> None:
    """Link a document to its source element, once (spec 003303).

    The table ``link`` belongs to the module ``todos``, which sits above this module; the
    write goes through the table of the metadata. A source of a kind that is no link kind
    and a write without an account make no link.
    """
    creator = actor or document.created_by
    if document.from_kind not in link_kinds or document.from_id is None or creator is None:
        return
    ends = sorted(
        [("document", document.id), (document.from_kind, document.from_id)],
        key=lambda end: _end_key(*end),
    )
    (a_kind, a_id), (b_kind, b_id) = ends
    await session.execute(
        insert(Base.metadata.tables["link"])
        .values(
            id=uuid.uuid4(), a_kind=a_kind, a_id=a_id, b_kind=b_kind, b_id=b_id, created_by=creator
        )
        .on_conflict_do_nothing()
    )


def _source_data(document: Document) -> dict[str, str] | None:
    if document.from_kind is None or document.from_id is None:
        return None
    return {"kind": document.from_kind, "id": str(document.from_id)}


def build_printer(settings: Settings) -> Printer | None:
    """Return the printer of the configured document service, else None (spec 003299)."""
    client = build_document_client(settings)
    return Printer(client, settings) if client is not None else None
