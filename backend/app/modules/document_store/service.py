"""Render, take, restore and delete documents.

The rules: (spec 003302, 003303, 003306, 003307, 003309, 003314, 003327, 003328, 003329,
003330-003337, 003343, 003359, 003364-003367, 003373).

`Printer` writes and signs a dataset and lets the document service render it (spec 003306).
`DocumentStore` keeps the documents and their versions: the document of an element gets a
new version at each action of its element unless the content is equal (spec 003333, 003336);
a document form makes a new document; an upload is matched by ``metadata`` of its symbol
(spec 003307, 003330, 003366). The read rule of a document lives in ``document_pages``.
"""

from __future__ import annotations

import hashlib
import uuid
from collections.abc import Awaitable, Callable, Mapping
from dataclasses import KW_ONLY, dataclass, field, replace
from datetime import date
from typing import Any, Literal

from sqlalchemy import delete, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.db import Base
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record
from app.modules.document_store.client import (
    DatasetRejected,
    DocumentServiceClient,
    DocumentServiceError,
    ReadAnswer,
    ReadSigner,
    build_document_client,
)
from app.modules.document_store.dataset import (
    content_hash,
    decode_uuid,
    fitted_correspondent,
    metadata,
    printed_version,
)
from app.modules.document_store.forms import FormContent, build_data, check_typed, read_content
from app.modules.document_store.models import (
    Document,
    DocumentType,
    DocumentVersion,
    format_document_number,
)
from app.modules.document_store.scans import (
    MAX_IMAGES,
    MAX_SCAN_PAGES,
    READ_PAGES,
    ScanError,
    ScanPage,
    absent_pages,
    images_to_pdf,
    order_pages,
    page_count,
    part,
    reorder,
    sniff,
)
from app.modules.document_store.signing import public_key, sign_data
from app.modules.files.scanner import scan_or_raise
from app.modules.files.storage import ObjectStorage, StorageError
from app.settings import Settings
from app.shared.errors import (
    ConflictError,
    NotFoundError,
    ServiceUnavailableError,
    ValidationProblem,
)
from app.shared.numbers import draw_number

#: The path of the documents on the platform (spec 003306, 003365).
DOCUMENT_PATH = "/documents"
_PDF = "application/pdf"
_ENTITY = "document_type"


def storage_key(document_id: uuid.UUID, number: int) -> str:
    """The key of a version in the object storage."""
    return f"documents/{document_id}/{number}.pdf"


def field_key(document_id: uuid.UUID, number: int, index: int) -> str:
    """The key of the image of a field of a scan, beside the PDF of its version (spec 003388)."""
    return f"documents/{document_id}/{number}/fields/{index}.png"


def version_keys(version: DocumentVersion) -> list[str]:
    """The keys of a version: its PDF and the images of the fields of its scan."""
    return [
        version.storage_key,
        *(
            field_key(version.document_id, version.number, index)
            for index, field in enumerate(version.scan_fields or [])
            if field.get("image")
        ),
    ]


def _pointer_field(path: str) -> str:
    """Turn the JSON pointer of a service error into the dotted field of a form."""
    return ".".join(part for part in path.removeprefix("/data").split("/") if part) or "data"


@dataclass(frozen=True, slots=True)
class ChosenElements:
    """The chosen elements of the typed values of a document form (spec 003427).

    Attributes:
        shown: The text and the address of each element, by the place of its row.
        refs: The kind and the id of each element, by the dotted path of its value.
    """

    shown: Mapping[tuple[int, int], tuple[str, str]] = field(default_factory=dict)
    refs: dict[str, dict[str, str]] = field(default_factory=dict)


def _check(form: FormContent, typed: dict[str, Any], *, required: bool) -> None:
    """Refuse typed values that fail a check (spec 003422, 003423, 003424)."""
    errors = check_typed(form, typed, required=required)
    if errors:
        raise ValidationProblem(
            "A typed value is not valid.", code="document_data_invalid", errors=errors
        )


def not_found() -> NotFoundError:
    """The answer for a document that does not exist or that the caller does not read."""
    return NotFoundError("Document not found.", code="document_not_found")


def not_configured() -> ServiceUnavailableError:
    """The answer of a PDF action without the document service (spec 003356)."""
    return ServiceUnavailableError("Documents are not configured.", code="documents_not_configured")


def service_unavailable() -> ServiceUnavailableError:
    """The answer while the document service does not answer (spec 003327)."""
    return ServiceUnavailableError(
        "The document service does not answer.", code="documents_service_unavailable"
    )


#: The cases of an upload that the platform cannot match (spec 003330, 003464).
NotRecognizedCase = Literal[
    "no_file",
    "no_source",
    "no_name",
    "no_type",
    "no_revision",
    "no_document",
    "wrong_document",
    "no_form",
]


class NotRecognizedError(ValidationProblem):
    """422 ``document_not_recognized`` with the case of spec 003330 in ``case``.

    The answer of the API names no case; the scan import writes it into its note
    (spec 003464).
    """

    def __init__(self, case: NotRecognizedCase) -> None:
        """Build the error of one case."""
        super().__init__(
            "The upload is no printed copy of a document of the platform.",
            code="document_not_recognized",
        )
        self.case: NotRecognizedCase = case


def _not_recognized(case: NotRecognizedCase) -> NotRecognizedError:
    return NotRecognizedError(case)


def _one_pdf(files: list[bytes]) -> bytes:
    """The PDF of an upload: one PDF, or one PDF made from 1 to 20 images (spec 003382)."""
    kinds = [sniff(data) for data in files]
    if kinds == ["pdf"]:
        return files[0]
    if not 1 <= len(files) <= MAX_IMAGES or not all(k in {"png", "jpeg"} for k in kinds):
        raise _not_recognized("no_file")
    try:
        return images_to_pdf(files)
    except ScanError as exc:
        raise _not_recognized("no_file") from exc


def own_key(settings: Settings) -> str | None:
    """The public key of the platform in Base64, else None (spec 003475)."""
    return public_key(settings) if settings.document_signing_key else None


def own_signer(settings: Settings) -> ReadSigner | None:
    """The key of the platform as the signer of its versions, else None (spec 003474)."""
    key = own_key(settings)
    if key is None:
        return None
    return ReadSigner(name=settings.document_signing_key_name or "", key=key)


def _signer(signer: ReadSigner | None) -> dict[str, str | None]:
    """The columns of the signer of a version; both NULL without a key (spec 003474)."""
    if signer is None or signer.key is None:
        return {"signer_key": None, "signer_name": None}
    return {"signer_key": signer.key, "signer_name": signer.name}


@dataclass(frozen=True, slots=True)
class Source:
    """The Paperless document of a scan of the import (spec 003469)."""

    paperless_id: int


def file_sha256(data: bytes) -> str:
    """The SHA-256 of a file in hex (spec 003468)."""
    return hashlib.sha256(data).hexdigest()


@dataclass(frozen=True, slots=True)
class Upload:
    """The PDF of an upload in the sequence of its pages and the facts of its read.

    ``sha256`` is the hash of the PDF before the sort of its pages (spec 003468).
    ``source`` names the Paperless document of a scan of the import.
    """

    pdf: bytes
    answer: ReadAnswer
    pages: list[dict[str, Any]] | None
    numbered: bool = False
    sha256: str | None = None
    source: Source | None = None

    @property
    def origin(self) -> str:
        """``paperless`` for a scan of the import, else ``uploaded`` (spec 003470)."""
        return "paperless" if self.source is not None else "uploaded"


@dataclass(frozen=True, slots=True)
class FileCheck:
    """What the platform knows about a file without storing it (spec 003476).

    Attributes:
        answer: The read of the PDF.
        same: The newest version with the same SHA-256, else None.
        document: The document whose UUID is ``d``, else None.
        revision: The revision of ``t`` and ``r``, else None.
        refusal: The code of the refusal that an upload would give, else None.
    """

    answer: ReadAnswer
    same: DocumentVersion | None
    document: Document | None
    revision: Revision | None
    refusal: str | None


@dataclass(frozen=True, slots=True)
class Revision:
    """One revision of a document type (spec 003369, 003371).

    Attributes:
        type_id: The Type UUID.
        revision_id: The Revision UUID: the id of the config revision.
        kind: The kind of the type.
        key: The ID, else None.
        edition: The edition, else None.
        title: The title, else None.
        content: The sections and the signature fields of a form or of the protocol.
    """

    type_id: uuid.UUID
    revision_id: uuid.UUID
    kind: str
    key: str | None
    edition: str | None
    title: str | None
    content: dict[str, Any]


def _revision_of(row: Any) -> Revision:  # noqa: ANN401 - a row of config_revision
    snapshot = row.snapshot or {}
    return Revision(
        type_id=uuid.UUID(row.entity_id),
        revision_id=row.id,
        kind=str(snapshot.get("kind", "")),
        key=snapshot.get("key"),
        edition=snapshot.get("edition"),
        title=snapshot.get("title"),
        content=snapshot.get("content") or {},
    )


@dataclass(frozen=True, slots=True)
class Content:
    """The content of a dataset that a builder makes: its format and its ``data``."""

    format: str
    data: dict[str, Any]


#: A builder of the content of an element for a revision of its type.
type Build = Callable[[Revision], Awaitable[Content]]


@dataclass(frozen=True, slots=True)
class Element:
    """The element of a document (spec 003303, 003324, 003325, 003336).

    Attributes:
        kind: The link kind of the element.
        id: The id of the element.
        type_id: The document type of the element (spec 003368).
        title: The name of the element as a list shows it (spec 003324).
        correspondent: The name of the Gremium of the element, else None (spec 003325).
        uri: The address of the element on the platform (spec 003337).
        variant: The variant of the document, else None (spec 003336).
    """

    kind: str
    id: uuid.UUID
    type_id: uuid.UUID
    title: str | None
    correspondent: str | None
    uri: str
    variant: str | None = None


@dataclass(frozen=True, slots=True)
class Rendered:
    """The result of an action on an element: the document, its current version, the PDF."""

    document: Document
    version: DocumentVersion
    pdf: bytes


@dataclass(frozen=True, slots=True)
class Printer:
    """Write, sign and render a dataset (spec 003306, 003328, 003329). It stores nothing."""

    client: DocumentServiceClient
    settings: Settings

    def dataset(
        self,
        *,
        uri: str,
        revision: Revision,
        correspondent: str | None,
        content: Content,
        document_id: uuid.UUID | None,
        version: int | None = None,
    ) -> dict[str, Any]:
        """The signed dataset of a PDF (spec 003306).

        ``type`` and ``version`` are the ID and the edition of the revision, and both are
        absent for a revision without an ID. The correspondent is shortened to fit the
        symbol (spec 003329).
        """
        typed = {"type": revision.key, "version": revision.edition or ""} if revision.key else {}
        unsigned: dict[str, Any] = {
            "format": content.format,
            "uri": uri,
            **typed,
            "correspondent": correspondent,
            "metadata": metadata(revision.type_id, revision.revision_id, document_id, version),
            "data": content.data,
        }
        return unsigned | {
            "correspondent": fitted_correspondent(unsigned),
            "signature": sign_data(content.data, self.settings),
        }

    async def print(self, dataset: dict[str, Any]) -> bytes:
        """Render a dataset into a PDF.

        Raises:
            ValidationProblem: ``document_data_invalid`` with the errors of the service.
            ServiceUnavailableError: ``documents_service_unavailable``.
        """
        try:
            return await self.client.render(dataset)
        except DatasetRejected as exc:
            raise ValidationProblem(
                "The service refused the data of the document.",
                code="document_data_invalid",
                errors=[{"field": _pointer_field(e.path), "msg": e.message} for e in exc.errors],
            ) from exc
        except DocumentServiceError as exc:
            raise service_unavailable() from exc


def build_printer(settings: Settings) -> Printer | None:
    """The printer of the configured document service, else None (spec 003299)."""
    client = build_document_client(settings)
    return Printer(client, settings) if client is not None else None


def _set(document: Document, values: dict[str, Any]) -> None:
    for name, value in values.items():
        setattr(document, name, value)


def _typed(revision: Revision | None) -> dict[str, str | None]:
    """The ID and the edition that a document takes from the revision of its version."""
    return {"doc_type": revision.key, "edition": revision.edition} if revision else {}


def _actor(actor: uuid.UUID | None) -> str | None:
    return str(actor) if actor else None


async def actor_of(session: AsyncSession, sub: str) -> uuid.UUID | None:
    """The id of the principal row of an OIDC ``sub``: the person of a version, or None."""
    table = Base.metadata.tables["principal"]
    found = await session.scalar(select(table.c.id).where(table.c.sub == sub))
    return found if isinstance(found, uuid.UUID) else None


@dataclass(frozen=True, slots=True)
class DocumentStore:
    """The documents for one request or job: the session, the storage and the printer."""

    session: AsyncSession
    _: KW_ONLY
    storage: ObjectStorage | None
    printer: Printer | None
    settings: Settings

    # ---- reads -------------------------------------------------------------------------

    def _printer(self) -> Printer:
        if self.printer is None:
            raise not_configured()
        return self.printer

    def _storage(self) -> ObjectStorage:
        if self.storage is None:
            raise ServiceUnavailableError("No object storage.", code="storage_unavailable")
        return self.storage

    def required_printer(self) -> Printer:
        """The printer, else 503 ``documents_not_configured``."""
        return self._printer()

    def required_storage(self) -> ObjectStorage:
        """The object storage, else 503 ``storage_unavailable``."""
        return self._storage()

    def uri_of(self, document_id: uuid.UUID | None) -> str:
        """The address of a document, or of the documents without an id (spec 003306)."""
        base = f"{self.settings.public_base_url.rstrip('/')}{DOCUMENT_PATH}"
        return f"{base}/{document_id}" if document_id is not None else base

    async def get(self, document_id: uuid.UUID) -> Document:
        """The document with the id, else 404."""
        document = await self.session.get(Document, document_id)
        if document is None:
            raise not_found()
        return document

    async def of_element(self, kind: str, element_id: uuid.UUID) -> list[Document]:
        """The documents with ``from`` = the element (spec 003303)."""
        rows = await self.session.scalars(
            select(Document)
            .where(Document.from_kind == kind, Document.from_id == element_id)
            .order_by(Document.variant.nulls_first())
        )
        return list(rows.all())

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
        found = await self.session.scalar(
            select(DocumentVersion).where(
                DocumentVersion.document_id == document.id, DocumentVersion.number == wanted
            )
        )
        if found is None:
            raise NotFoundError("Version not found.", code="document_version_not_found")
        return found

    async def pdf(self, version: DocumentVersion) -> bytes:
        """The bytes of the PDF of a version; this needs no document service (spec 003356)."""
        try:
            return await self._storage().get(version.storage_key)
        except StorageError as exc:
            raise ServiceUnavailableError(
                "The PDF is not readable.", code="storage_unavailable"
            ) from exc

    async def file(self, key: str) -> bytes:
        """The bytes of a stored object of a document, e.g. the image of a field."""
        try:
            return await self._storage().get(key)
        except StorageError as exc:
            raise ServiceUnavailableError(
                "The file is not readable.", code="storage_unavailable"
            ) from exc

    async def revision(self, revision_id: uuid.UUID | None) -> Revision | None:
        """The revision with the Revision UUID, of any type, also of a deleted one."""
        if revision_id is None:
            return None
        table = Base.metadata.tables["config_revision"]
        row = (
            await self.session.execute(
                select(table).where(table.c.id == revision_id, table.c.entity_type == _ENTITY)
            )
        ).first()
        return _revision_of(row) if row is not None else None

    async def newest_revision(self, type_id: uuid.UUID) -> Revision:
        """The newest revision of a type that is not deleted (spec 003373).

        Raises:
            NotFoundError: ``document_type_not_found`` for a deleted or unknown type.
        """
        found = await self.session.get(DocumentType, type_id)
        revision = (
            await self.revision(found.revision_id)
            if found is not None and found.deleted_at is None
            else None
        )
        if revision is None:
            raise NotFoundError("Document type not found.", code="document_type_not_found")
        return revision

    # ---- the document of an element ----------------------------------------------------

    async def _element_document(self, element: Element, revision: Revision) -> Document:
        """The document of the element and its variant, made once and locked (spec 003336)."""
        await self.session.execute(
            insert(Document)
            .values(
                id=uuid.uuid4(),
                number=draw_number(),
                format="form",
                type_id=element.type_id,
                title=element.title,
                correspondent=element.correspondent,
                from_kind=element.kind,
                from_id=element.id,
                variant=element.variant,
                doc_type=revision.key,
                edition=revision.edition,
                current=1,
            )
            .on_conflict_do_nothing()
        )
        document = await self.session.scalar(
            select(Document)
            .where(
                Document.from_kind == element.kind,
                Document.from_id == element.id,
                func.coalesce(Document.variant, "") == (element.variant or ""),
            )
            .with_for_update()
            .execution_options(populate_existing=True)
        )
        if document is None:  # pragma: no cover - the insert or a parallel insert made it
            raise not_found()
        return document

    async def _newest_generated(self, document: Document) -> DocumentVersion | None:
        return await self.session.scalar(
            select(DocumentVersion)
            .where(
                DocumentVersion.document_id == document.id,
                DocumentVersion.origin == "generated",
            )
            .order_by(DocumentVersion.number.desc())
            .limit(1)
        )

    async def render_element(
        self,
        element: Element,
        build: Build,
        actor: uuid.UUID | None,
        *,
        compare: bool = True,
    ) -> Rendered:
        """Render the document of an element and make the PDF its current version.

        The document of the element and its variant is made once (spec 003336). With
        ``compare``, a content with the hash of the newest generated version adds no version
        and answers the current one (spec 003333); the rerender job does not compare
        (spec 003362). A failed render stores nothing, and a new document goes away with its
        savepoint (spec 003327).
        """
        printer = self._printer()
        revision = await self.newest_revision(element.type_id)
        content = await build(revision)
        async with self.session.begin_nested():
            document = await self._element_document(element, revision)
            dataset = printer.dataset(
                uri=self.uri_of(document.id),
                revision=revision,
                correspondent=element.correspondent,
                content=content,
                document_id=document.id,
                version=await self._next_number(document),
            )
            digest = content_hash(dataset)
            newest = await self._newest_generated(document) if compare else None
            if newest is not None and newest.content_hash == digest:
                current = await self.version(document)
                return Rendered(document, current, await self.pdf(current))
            pdf = await printer.print(dataset)
            _set(
                document,
                {
                    "format": content.format,
                    "title": element.title,
                    "correspondent": element.correspondent,
                },
            )
            version = await self._add_version(
                document,
                pdf,
                origin="generated",
                revision=revision,
                actor=actor,
                content_hash=digest,
            )
            _set(document, {"rerender": False})
        await self._audit_version(document, version, actor)
        return Rendered(document, version, pdf)

    async def view(self, element: Element, build: Build) -> bytes:
        """Render a PDF of an element that is no document (spec 003337).

        ``uri`` is the address of the element and ``metadata`` has no ``d``. Nothing is
        stored.
        """
        printer = self._printer()
        revision = await self.newest_revision(element.type_id)
        dataset = printer.dataset(
            uri=element.uri,
            revision=revision,
            correspondent=element.correspondent,
            content=await build(revision),
            document_id=None,
        )
        return await printer.print(dataset)

    # ---- document forms -----------------------------------------------------------------

    async def _active_form(self, type_id: uuid.UUID) -> Revision:
        found = await self.session.get(DocumentType, type_id)
        usable = found is not None and found.kind == "form" and found.deleted_at is None
        if not usable or found is None or not found.active:
            raise NotFoundError("Document form not found.", code="document_form_not_found")
        return await self.newest_revision(type_id)

    async def form_content(self, type_id: uuid.UUID) -> FormContent:
        """The definition of the newest revision of an active document form."""
        return read_content((await self._active_form(type_id)).content)

    async def make_form(
        self,
        type_id: uuid.UUID,
        typed: dict[str, Any],
        actor: uuid.UUID | None,
        today: date,
        elements: ChosenElements | None = None,
    ) -> Rendered:
        """Make a document from an active document form (spec 003343, 003344).

        The document has no ``from`` and no correspondent (spec 003325). The typed values
        must pass the checks of spec 003422, 003423 and 003424. Its version stores ``data``
        (spec 003334) and the chosen elements (spec 003427).
        """
        printer = self._printer()
        revision = await self._active_form(type_id)
        title = revision.title or revision.key or ""
        form = read_content(revision.content)
        _check(form, typed, required=True)
        chosen = elements or ChosenElements()
        content = Content("form", build_data(form, title, typed, today, chosen.shown))
        async with self.session.begin_nested():
            document = Document(
                number=draw_number(),
                format="form",
                type_id=type_id,
                doc_type=revision.key,
                edition=revision.edition,
                title=title,
                correspondent=None,
                current=1,
                created_by=actor,
            )
            self.session.add(document)
            await self.session.flush()
            dataset = printer.dataset(
                uri=self.uri_of(document.id),
                revision=revision,
                correspondent=None,
                content=content,
                document_id=document.id,
                version=1,
            )
            pdf = await printer.print(dataset)
            version = await self._add_version(
                document,
                pdf,
                origin="generated",
                revision=revision,
                actor=actor,
                content_hash=content_hash(dataset),
                data=content.data,
                elements=chosen.refs or None,
            )
        await record(
            self.session,
            actor=_actor(actor),
            action=AuditAction.DOCUMENT_CREATE,
            target_type="document",
            target_id=str(document.id),
            data={"number": format_document_number(document.number), "type": revision.key},
        )
        return Rendered(document, version, pdf)

    def empty_dataset(
        self,
        revision: Revision,
        typed: dict[str, Any] | None = None,
        elements: ChosenElements | None = None,
    ) -> dict[str, Any]:
        """The dataset of a print of a revision for filling by hand (spec 003365).

        Without ``typed`` it is the empty print. A value that is not typed stays empty, and
        the dataset has no ``date`` and no ``d``.
        """
        title = revision.title or revision.key or ""
        return self._printer().dataset(
            uri=self.uri_of(None),
            revision=revision,
            correspondent=None,
            content=Content(
                "form",
                build_data(
                    read_content(revision.content),
                    title,
                    typed,
                    None,
                    elements.shown if elements is not None else None,
                ),
            ),
            document_id=None,
        )

    async def print_for_hand(
        self,
        type_id: uuid.UUID,
        typed: dict[str, Any],
        elements: ChosenElements | None = None,
    ) -> bytes:
        """Print an active document form with the typed values; nothing is stored (spec 003365).

        The typed values pass the checks without the required rows (spec 003424).
        """
        revision = await self._active_form(type_id)
        _check(read_content(revision.content), typed, required=False)
        return await self._printer().print(self.empty_dataset(revision, typed, elements))

    # ---- versions ------------------------------------------------------------------------

    async def _next_number(self, document: Document) -> int:
        """The number of the next version of a locked document (spec 003309, 003328)."""
        last = await self.session.scalar(
            select(func.max(DocumentVersion.number)).where(
                DocumentVersion.document_id == document.id
            )
        )
        return (last or 0) + 1

    async def _add_version(
        self,
        document: Document,
        pdf: bytes,
        *,
        origin: str,
        revision: Revision | None,
        actor: uuid.UUID | None,
        content_hash: str | None = None,
        data: dict[str, Any] | None = None,
        read: Upload | None = None,
        elements: dict[str, dict[str, str]] | None = None,
    ) -> DocumentVersion:
        """Store a PDF as the newest version and make it the current one (spec 003309)."""
        number = await self._next_number(document)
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
            revision_id=revision.revision_id if revision else None,
            content_hash=content_hash,
            dataset=data,
            elements=elements,
            fields=[f.model_dump() for f in read.answer.fields] if read is not None else None,
            read_source=read.answer.source if read is not None else None,
            signature=read.answer.signature if read is not None else "signed",
            read_date=read.answer.read_date if read is not None else None,
            printed_version=(
                printed_version(read.answer.metadata or {}) if read is not None else None
            ),
            pages=read.pages if read is not None else None,
            scan_state="pending" if read is not None and read.answer.source == "markers" else None,
            file_sha256=read.sha256 if read is not None else file_sha256(pdf),
            paperless_id=(
                read.source.paperless_id if read is not None and read.source is not None else None
            ),
            created_by=actor,
            **_signer(read.answer.signer if read is not None else own_signer(self.settings)),
        )
        self.session.add(version)
        _set(document, {"current": number, **_typed(revision)})
        await self.session.flush()
        await self._mirror(document, version)
        return version

    async def _mirror(self, document: Document, version: DocumentVersion) -> None:
        """Keep the key of the current version of a protocol document on the protocol.

        Each place that serves the PDF of a final protocol serves the current version of
        its document (spec 003352). The table ``protocol`` belongs to a module above this
        one, so the write goes through the table of the metadata.
        """
        if document.from_kind != "protocol" or document.variant not in {"internal", "public"}:
            return
        table = Base.metadata.tables["protocol"]
        values: dict[str, object] = (
            {"pdf_storage_key": version.storage_key}
            if document.variant == "internal"
            else {"public_pdf_storage_key": version.storage_key, "public_pdf_size": version.size}
        )
        await self.session.execute(
            update(table).where(table.c.id == document.from_id).values(**values)
        )

    async def _audit_version(
        self, document: Document, version: DocumentVersion, actor: uuid.UUID | None
    ) -> None:
        await record(
            self.session,
            actor=_actor(actor),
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

    # ---- uploads ---------------------------------------------------------------------------

    async def _read(self, pdf: bytes) -> ReadAnswer:
        try:
            return await self._printer().client.read(pdf)
        except DocumentServiceError as exc:
            if exc.status is not None and 400 <= exc.status < 500:
                raise _not_recognized("no_file") from exc
            raise service_unavailable() from exc

    async def _pages(self, pdf: bytes, answer: ReadAnswer) -> list[ScanPage]:
        """The pages of each part of 20 pages of a scan (spec 003383)."""
        try:
            count = page_count(pdf)
        except ScanError as exc:
            raise _not_recognized("no_file") from exc
        if count > MAX_SCAN_PAGES:
            raise ValidationProblem(
                "The scan has more than 100 pages.", code="document_scan_too_long"
            )
        rest = [
            (start, await self._read(part(pdf, start, min(start + READ_PAGES, count))))
            for start in range(READ_PAGES, count, READ_PAGES)
        ]
        return [
            ScanPage(page.number + start, page.aligned, page.symbol)
            for start, read in [(0, answer), *rest]
            for page in read.pages
        ]

    async def _one_copy(self, pdf: bytes, answer: ReadAnswer) -> Upload:
        """Check that a scan shows one printed copy and sort its pages (spec 003383)."""
        if answer.source != "markers" or not answer.pages:
            return Upload(pdf, answer, None)
        ordered = order_pages(await self._pages(pdf, answer))
        if ordered.foreign:
            raise ValidationProblem(
                "The upload shows more than one printed copy.",
                code="document_scan_mixed",
                errors=[
                    {"field": f"pages.{position}", "msg": "another printed copy"}
                    for position in ordered.foreign
                ],
            )
        keep = list(ordered.sequence) == sorted(ordered.sequence)
        return Upload(
            pdf if keep else reorder(pdf, ordered.sequence),
            answer,
            list(ordered.pages),
            ordered.numbered,
        )

    async def _printed_pdf(self, found: dict[str, Any], revision: Revision) -> bytes:
        """The PDF from which a printed copy with page numbers was made (spec 003389)."""
        if "d" not in found:
            if revision.kind != "form":
                raise _not_recognized("no_form")
            return await self._printer().print(self.empty_dataset(revision))
        version = await self.session.scalar(
            select(DocumentVersion).where(
                DocumentVersion.document_id == decode_uuid(found.get("d")),
                DocumentVersion.number == printed_version(found),
            )
        )
        if version is None:
            raise _not_recognized("wrong_document")
        return await self.pdf(version)

    async def _printed_pages(self, found: dict[str, Any], revision: Revision) -> int | None:
        """The page count of the PDF of a printed copy, else None (spec 003389).

        With ``d`` and ``v`` it is the PDF of that version, without ``d`` the empty print of
        the revision. A copy with ``d`` and without ``v`` is older than the check.
        """
        if "d" in found and printed_version(found) is None:
            return None
        pdf = await self._printed_pdf(found, revision)
        try:
            return page_count(pdf)
        except ScanError as exc:
            raise service_unavailable() from exc

    async def _complete(self, upload: Upload, found: dict[str, Any], revision: Revision) -> None:
        """Refuse a scan that does not show each page of its printed copy (spec 003389)."""
        if upload.pages is None or not upload.numbered:
            return
        count = await self._printed_pages(found, revision)
        absent = absent_pages(upload.pages, count) if count is not None else ()
        if absent:
            raise ValidationProblem(
                "The scan does not show each page of its printed copy.",
                code="document_scan_incomplete",
                errors=[{"field": f"pages.{number}", "msg": "absent page"} for number in absent],
            )

    async def take(
        self,
        files: list[bytes],
        actor: uuid.UUID | None,
        *,
        source: Source | None = None,
    ) -> tuple[Document, bool]:
        """Scan, read and match an upload (spec 003307, 003330, 003366, 003382, 003383, 003389).

        ``source`` names the Paperless document of a scan of the import: the version then
        has the origin ``paperless`` and the number of the document, and the import has
        scanned the file before (spec 003463, 003469, 003470).

        Returns:
            The document and whether the upload made it new.

        Raises:
            ValidationProblem: ``document_not_recognized`` (a `NotRecognizedError`),
                ``document_signature_invalid``, ``document_scan_mixed``,
                ``document_scan_too_long`` or ``document_scan_incomplete``.
        """
        self._printer()
        if source is None:
            for data in files:
                await scan_or_raise(data, self.settings)
        pdf = _one_pdf(files)
        if source is None:
            same = await self.same_file(file_sha256(pdf))
            if same is not None:
                document = await self.session.get(Document, same.document_id)
                if document is not None:
                    return document, False
        upload = replace(
            await self._one_copy(pdf, await self._read(pdf)),
            sha256=file_sha256(pdf),
            source=source,
        )
        found, revision = await self._identify(upload)
        if "d" in found:
            return await self._take_version(found.get("d"), upload, revision, actor), False
        return await self._take_new(upload, revision, actor), True

    async def _identify(self, upload: Upload) -> tuple[dict[str, Any], Revision]:
        """The metadata and the revision of an upload, else the refusal (spec 003307, 003330)."""
        answer = upload.answer
        found = answer.metadata or {}
        if answer.source == "none":
            raise _not_recognized("no_source")
        type_id, revision_id = decode_uuid(found.get("t")), decode_uuid(found.get("r"))
        if type_id is None or revision_id is None:
            raise _not_recognized("no_name")
        revision = await self.revision(revision_id)
        if revision is None or revision.type_id != type_id:
            known = await self.session.get(DocumentType, type_id)
            raise _not_recognized("no_revision" if known is not None else "no_type")
        if answer.signature == "invalid":
            raise ValidationProblem(
                "The content of the PDF changed after its signature.",
                code="document_signature_invalid",
            )
        await self._complete(upload, found, revision)
        return found, revision

    async def check(self, files: list[bytes]) -> FileCheck:
        """Read the files of an upload and store nothing (spec 003476).

        The scan of the bytes and the read run as for an upload. The refusal that the upload
        would give is in ``refusal``; the same file and the document of ``d`` are found
        without a lock.

        Raises:
            ValidationProblem: ``document_not_recognized`` when the files make no PDF.
            ServiceUnavailableError: The document service or the scanner is not reachable.
        """
        self._printer()
        for data in files:
            await scan_or_raise(data, self.settings)
        pdf = _one_pdf(files)
        sha256 = file_sha256(pdf)
        answer = await self._read(pdf)
        same = await self.same_file(sha256)
        meta = answer.metadata or {}
        document_id = decode_uuid(meta.get("d"))
        document = await self.session.get(Document, document_id) if document_id else None
        revision = await self._check_revision(meta)
        refusal = None if same is not None else await self._refusal(pdf, answer, sha256)
        return FileCheck(answer, same, document, revision, refusal)

    async def _check_revision(self, meta: Mapping[str, object]) -> Revision | None:
        """The revision of ``r`` when it belongs to the type of ``t``, else None (spec 003476)."""
        revision_id = decode_uuid(meta.get("r"))
        revision = await self.revision(revision_id) if revision_id else None
        return (
            revision
            if revision is not None and revision.type_id == decode_uuid(meta.get("t"))
            else None
        )

    async def _refusal(self, pdf: bytes, answer: ReadAnswer, sha256: str) -> str | None:
        """The code of the refusal that an upload of the PDF would give, else None (spec 003476)."""
        try:
            upload = replace(await self._one_copy(pdf, answer), sha256=sha256)
            found, matched = await self._identify(upload)
            if "d" in found:
                await self._target(found.get("d"), matched, lock=False)
            elif matched.kind != "form":
                raise _not_recognized("no_form")
        except ValidationProblem as exc:
            return exc.code
        return None

    async def _target(self, raw: object, revision: Revision, *, lock: bool) -> Document:
        """The document of ``d`` that has a version of the revision (spec 003307)."""
        document_id = decode_uuid(raw)
        document = (
            await self.session.get(Document, document_id, with_for_update=lock)
            if document_id is not None
            else None
        )
        if document is None:
            raise _not_recognized("no_document")
        known = await self.session.scalar(
            select(func.count())
            .select_from(DocumentVersion)
            .where(
                DocumentVersion.document_id == document.id,
                DocumentVersion.revision_id == revision.revision_id,
            )
        )
        if not known:
            raise _not_recognized("wrong_document")
        return document

    async def same_file(self, sha256: str) -> DocumentVersion | None:
        """The newest version whose file has this SHA-256, else None (spec 003468)."""
        return await self.session.scalar(
            select(DocumentVersion)
            .where(DocumentVersion.file_sha256 == sha256)
            .order_by(DocumentVersion.created_at.desc())
            .limit(1)
        )

    async def _take_version(
        self,
        raw: object,
        upload: Upload,
        revision: Revision,
        actor: uuid.UUID | None,
    ) -> Document:
        document = await self._target(raw, revision, lock=True)
        version = await self._add_version(
            document, upload.pdf, origin=upload.origin, revision=revision, actor=actor, read=upload
        )
        await self._audit_version(document, version, actor)
        return document

    async def _take_new(
        self, upload: Upload, revision: Revision, actor: uuid.UUID | None
    ) -> Document:
        if revision.kind != "form":
            raise _not_recognized("no_form")
        document = Document(
            number=draw_number(),
            format="form",
            type_id=revision.type_id,
            doc_type=revision.key,
            edition=revision.edition,
            title=revision.title or revision.key,
            correspondent=None,
            current=1,
            created_by=actor,
        )
        self.session.add(document)
        await self.session.flush()
        await self._add_version(
            document, upload.pdf, origin=upload.origin, revision=revision, actor=actor, read=upload
        )
        await record(
            self.session,
            actor=_actor(actor),
            action=AuditAction.DOCUMENT_UPLOAD,
            target_type="document",
            target_id=str(document.id),
            data={
                "number": format_document_number(document.number),
                "source": upload.answer.source,
                "signature": upload.answer.signature,
            },
        )
        return document

    # ---- changes ---------------------------------------------------------------------------

    async def restore(self, document: Document, number: int, actor: uuid.UUID | None) -> None:
        """Make an earlier version the current one; no version is new (spec 003309, 003373)."""
        version = await self.version(document, number)
        old = document.current
        revision = await self.revision(version.revision_id)
        _set(document, {"current": version.number, **_typed(revision)})
        await self._mirror(document, version)
        await record(
            self.session,
            actor=_actor(actor),
            action=AuditAction.DOCUMENT_RESTORE,
            target_type="document",
            target_id=str(document.id),
            data={"number": format_document_number(document.number), "old": old, "new": number},
        )

    async def rename(self, document: Document, title: str, actor: uuid.UUID | None) -> None:
        """Change the title of a document (spec 003324, 003326)."""
        old, document.title = document.title, title
        await record(
            self.session,
            actor=_actor(actor),
            action=AuditAction.DOCUMENT_UPDATE,
            target_type="document",
            target_id=str(document.id),
            data={"old": {"title": old}, "new": {"title": title}},
        )

    async def delete(self, document: Document, actor: uuid.UUID | None) -> list[str]:
        """Delete a document without an element (spec 003359).

        Raises:
            ConflictError: ``document_of_element`` for a document with ``from``.
        """
        if document.from_kind is not None:
            raise ConflictError(
                "The document of an element is a record of its element.",
                code="document_of_element",
            )
        return await self.remove(document, actor)

    async def remove(self, document: Document, actor: uuid.UUID | None) -> list[str]:
        """Delete a document, its versions and its links; return the keys to drop.

        The caller decides the right: `delete` for a document form (spec 003359), the
        erasure list (spec 003367) and the delete of the element (spec 003364).
        """
        keys = [key for v in await self.versions(document) for key in version_keys(v)]
        link = Base.metadata.tables["link"]
        await self.session.execute(
            delete(link).where(
                or_(
                    (link.c.a_kind == "document") & (link.c.a_id == document.id),
                    (link.c.b_kind == "document") & (link.c.b_id == document.id),
                )
            )
        )
        await record(
            self.session,
            actor=_actor(actor),
            action=AuditAction.DOCUMENT_DELETE,
            target_type="document",
            target_id=str(document.id),
            data={"number": format_document_number(document.number), "type": document.doc_type},
        )
        await self.session.delete(document)
        await self.session.flush()
        return keys

    async def remove_of_element(
        self, kind: str, element_id: uuid.UUID, actor: uuid.UUID | None
    ) -> list[str]:
        """Delete each document of an element with the element (spec 003364)."""
        return [
            key
            for document in await self.of_element(kind, element_id)
            for key in await self.remove(document, actor)
        ]

    async def drop_files(self, keys: list[str]) -> None:
        """Remove the PDFs of deleted documents; a failure leaves an orphan, never an error."""
        if self.storage is None:
            return
        for key in keys:
            try:
                await self.storage.remove(key)
            except StorageError:
                continue


async def remove_element_documents(
    session: AsyncSession, kind: str, element_ids: list[uuid.UUID], actor: uuid.UUID | None
) -> list[str]:
    """Delete each document of the elements in the transaction of their delete (spec 003364).

    It needs no document service and no storage; the caller drops the returned keys with
    `drop_keys` after the commit.
    """
    store = DocumentStore(session, storage=None, printer=None, settings=None)  # pyright: ignore[reportArgumentType]
    return [
        key
        for element_id in element_ids
        for key in await store.remove_of_element(kind, element_id, actor)
    ]


async def drop_keys(storage: ObjectStorage | None, keys: list[str]) -> None:
    """Remove stored PDFs after a commit; a failure leaves an orphan, never an error."""
    if storage is None:
        return
    for key in keys:
        try:
            await storage.remove(key)
        except StorageError:
            continue
