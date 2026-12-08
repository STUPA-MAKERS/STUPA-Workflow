"""Routes of the documents.

The rules: (spec 003299, 003300, 003301, 003302, 003303, 003304, 003305, 003306, 003307,
003308, 003309, 003313).

- ``GET /.well-known/document-key`` answers the public key without a login (spec 003301).
- ``GET /documents`` lists the documents that the caller reads (spec 003304, 003313);
  ``segment=unassigned`` lists those without a source (spec 003308).
- ``GET /documents/catalog`` reads the catalog of the service (spec 003305) for
  ``document.manage`` and ``admin.documents``.
- ``POST /documents`` makes a document through the service (spec 003306).
- ``POST /documents/upload`` takes a PDF (spec 003307, 003308).
- ``GET /documents/{ref}`` reads one document by its id or its number ``D-…``.
- ``GET /documents/{id}/versions`` and ``GET /documents/{id}/pdf?version=`` read the
  versions (spec 003309); ``POST /documents/{id}/versions/{n}/restore`` restores one.
- ``PATCH /documents/{id}`` changes the title or the source; ``DELETE /documents/{id}``
  deletes the document.
- ``GET /applications/{id}/documents`` and ``GET /applications/{id}/documents/{doc}/pdf``
  serve the documents of an Antrag to each person who reads the Antrag, the applicant
  included (spec 003304).
- ``GET /applications/{id}/documents/prefill?type=&edition=`` answers the ``data`` that the
  mappings read from the Antrag (spec 003312); ``POST /applications/{id}/documents`` makes
  the document of the Antrag from its form mapping or the fallback document (spec 003311). Both
  need ``document.manage``.

Every write needs ``document.manage``. A document that the caller does not read answers
404, as one that does not exist. Without the service, the key and its name every route
answers 404 ``documents_not_configured`` (spec 003299); while the switch ``documents`` is
off, 404 ``feature_disabled`` (spec 003300).
"""

from __future__ import annotations

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy import select

from app.deps import DbSession, SettingsDep, require_any_permission, require_principal
from app.modules.applications.access import Access, require_app_view
from app.modules.applications.models import Application
from app.modules.applications.service import ApplicationsService
from app.modules.auth.principal import Principal
from app.modules.document_pages.reading import DOCUMENT_MANAGE, DocumentReader, source_of_uri
from app.modules.document_pages.schemas import (
    ApplicationDocumentCreate,
    CatalogEditionOut,
    CatalogOut,
    CatalogTypeOut,
    DocumentCreate,
    DocumentOut,
    DocumentsOut,
    DocumentUpdate,
    PrefillOut,
    PublicKeyOut,
    Segment,
    SourceRef,
    UploadOut,
    VersionOut,
)
from app.modules.document_store.client import build_document_client
from app.modules.document_store.mapping import MappingStore, fill, values_of
from app.modules.document_store.models import Document, DocumentVersion, format_document_number
from app.modules.document_store.recommended import build, form_json, form_of
from app.modules.document_store.service import DocumentStore, NewDocument, not_found
from app.modules.document_store.signing import ALGORITHM, public_key
from app.modules.documents.application_markdown import ApplicationDoc
from app.modules.documents.dataset import application_data, application_view
from app.modules.documents.service import ApplicationPdfService
from app.modules.files.body import read_capped
from app.modules.files.storage import ObjectStorage
from app.modules.todos.models import LINK_KINDS
from app.modules.todos.service import TodoService
from app.settings import Settings
from app.shared.errors import ForbiddenError, NotFoundError, ProblemDetail, ValidationProblem
from app.shared.preview import file_response

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def require_configured(settings: SettingsDep) -> Settings:
    """Answer 404 ``documents_not_configured`` without the service and the key (spec 003299)."""
    if not settings.documents_configured:
        raise NotFoundError("Documents are not configured.", code="documents_not_configured")
    return settings


Configured = Annotated[Settings, Depends(require_configured)]
Member = Annotated[Principal, Depends(require_principal())]
Manager = Annotated[Principal, Depends(require_principal(DOCUMENT_MANAGE))]
CatalogReader = Annotated[
    Principal, Depends(require_any_permission(DOCUMENT_MANAGE, "admin.documents"))
]

router = APIRouter(prefix="/documents", tags=["documents"])
application_router = APIRouter(tags=["documents"])
well_known_router = APIRouter(tags=["documents"])


def get_store(request: Request, session: DbSession, settings: Configured) -> DocumentStore:
    """Wire the store: the object storage of the app state and the configured client."""
    storage: ObjectStorage | None = getattr(request.app.state, "object_storage", None)
    return DocumentStore(
        session,
        storage=storage,
        client=build_document_client(settings),
        settings=settings,
        link_kinds=LINK_KINDS,
    )


def get_reader(session: DbSession) -> DocumentReader:
    """The read rule on the link resolver of the to-dos."""
    return DocumentReader(session, TodoService(session))


StoreDep = Annotated[DocumentStore, Depends(get_store)]
ReaderDep = Annotated[DocumentReader, Depends(get_reader)]


def _source(document: Document) -> SourceRef | None:
    if document.from_kind is None or document.from_id is None:
        return None
    return SourceRef.model_validate({"kind": document.from_kind, "id": document.from_id})


def _out(document: Document, version: DocumentVersion, principal: Principal | None) -> DocumentOut:
    return DocumentOut.model_validate(
        {
            "id": document.id,
            "number": format_document_number(document.number),
            "type": document.doc_type,
            "edition": document.edition,
            "title": document.title,
            "correspondent": document.correspondent,
            "from": _source(document),
            "variant": document.variant,
            "current": document.current,
            "origin": version.origin,
            "signature": version.signature,
            "createdAt": document.created_at,
            "updatedAt": document.updated_at,
            "canManage": principal is not None and principal.has(DOCUMENT_MANAGE),
        }
    )


async def _fresh(store: DocumentStore, document: Document, principal: Principal) -> DocumentOut:
    """The answer of a write: the row as the commit left it."""
    await store.session.refresh(document)
    return _out(document, await store.version(document), principal)


def _version_out(version: DocumentVersion, current: int) -> VersionOut:
    return VersionOut.model_validate(
        {
            "number": version.number,
            "origin": version.origin,
            "size": version.size,
            "signature": version.signature,
            "readSource": version.read_source,
            "readDate": version.read_date,
            "createdAt": version.created_at,
            "current": version.number == current,
        }
    )


async def _readable(store: StoreDep, reader: ReaderDep, ref: str, principal: Principal) -> Document:
    """The document of an id or a number that the caller reads, else 404."""
    as_id = _as_uuid(ref)
    document = (
        await store.session.get(Document, as_id)
        if as_id
        else await store.by_number(ref.removeprefix("D-").removeprefix("d-").upper())
    )
    if document is None or not await reader.readable(document, principal):
        raise not_found()
    return document


def _as_uuid(text: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(text)
    except ValueError:
        return None


async def _checked_source(
    source: SourceRef | None, reader: DocumentReader, principal: Principal
) -> tuple[str, uuid.UUID] | None:
    """The source of a write, which the caller must read (spec 003303)."""
    if source is None:
        return None
    ref = (source.kind, source.id)
    if not await reader.source_readable(ref, principal):
        raise ValidationProblem(
            "The source element is not readable.",
            code="document_source_not_found",
            errors=[{"field": "from", "msg": "document_source_not_found"}],
        )
    return ref


def _pdf_name(document: Document, version: int) -> str:
    return f"{format_document_number(document.number)}_v{version}.pdf"


@well_known_router.get(
    "/.well-known/document-key", response_model=PublicKeyOut, responses=_errors(404)
)
async def document_key(settings: Configured) -> PublicKeyOut:
    """The public key of the documents and its name (spec 003301)."""
    return PublicKeyOut.model_validate(
        {
            "name": settings.document_signing_key_name,
            "algorithm": ALGORITHM,
            "key": public_key(settings),
        }
    )


@router.get("", response_model=DocumentsOut, responses=_errors(401, 404))
async def list_documents(
    store: StoreDep,
    reader: ReaderDep,
    principal: Member,
    segment: Segment = "all",
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
    q: Annotated[str, Query(max_length=200)] = "",
) -> DocumentsOut:
    """The documents that the caller reads, the newest first (spec 003313, 003320)."""
    docs, total = await reader.page(
        principal,
        unassigned=segment == "unassigned",
        source=None,
        limit=limit,
        offset=offset,
        query=q,
    )
    return DocumentsOut(
        items=tuple([_out(doc, await store.version(doc), principal) for doc in docs]),
        total=total,
    )


@router.get("/catalog", response_model=CatalogOut, responses=_errors(401, 403, 404, 503))
async def read_catalog(store: StoreDep, principal: CatalogReader) -> CatalogOut:
    """The document types of the service with their schemas (spec 003305)."""
    catalog = await store.catalog()
    return CatalogOut(
        types=tuple(
            CatalogTypeOut.model_validate(
                {
                    "type": t.type,
                    "title": t.title,
                    "newest": t.newest,
                    "editions": tuple(
                        CatalogEditionOut.model_validate(
                            {
                                "version": e.version,
                                "schema": e.json_schema,
                                "form": form_json(form_of(e.recommended)),
                            }
                        )
                        for e in t.editions
                    ),
                }
            )
            for t in catalog.types
        ),
        fallbackSchema=catalog.fallback.json_schema if catalog.fallback else None,
    )


async def _data_of(store: DocumentStore, payload: DocumentCreate) -> dict[str, Any]:
    """The ``data`` of a new document: given, or built from the values of its slots.

    Raises:
        ValidationProblem: ``document_data_invalid`` without both, or for values of a type
            without a recommended content (spec 003313).
    """
    if payload.values is None:
        if payload.data is None:
            raise _data_missing()
        return payload.data
    edition = (await store.catalog()).edition(payload.doc_type, payload.edition)
    form = form_of(edition.recommended if edition else None)
    if form is None:
        raise _data_missing()
    return build(form, payload.values)


def _data_missing() -> ValidationProblem:
    return ValidationProblem(
        "The document has no data.",
        code="document_data_invalid",
        errors=[{"field": "data", "msg": "document_data_invalid"}],
    )


@router.post(
    "",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 422, 503),
)
async def make_document(
    payload: DocumentCreate, store: StoreDep, reader: ReaderDep, principal: Manager
) -> DocumentOut:
    """Make a document through the service and store its PDF (spec 003306)."""
    source = await _checked_source(payload.source, reader, principal)
    document = await store.make(
        NewDocument(
            doc_type=payload.doc_type,
            edition=payload.edition,
            data=await _data_of(store, payload),
            title=payload.title,
            correspondent=payload.correspondent,
            source=source,
        ),
        await reader.actor(principal),
    )
    await store.session.commit()
    return await _fresh(store, document, principal)


@router.post(
    "/upload",
    response_model=UploadOut,
    responses=_errors(401, 403, 404, 413, 422, 503),
)
async def upload_document(
    store: StoreDep,
    reader: ReaderDep,
    principal: Manager,
    file: Annotated[UploadFile, File()],
) -> UploadOut:
    """Take a PDF: replace its document or make a new one (spec 003307, 003308)."""
    pdf = await read_capped(file, store.settings.document_max_bytes)

    async def resolve(uri: str) -> tuple[str, uuid.UUID] | None:
        found = source_of_uri(uri, store.settings)
        return found if found and await reader.source_readable(found, principal) else None

    document, created = await store.take(pdf, await reader.actor(principal), resolve)
    await store.session.commit()
    return UploadOut(document=await _fresh(store, document, principal), created=created)


@router.get("/{ref}", response_model=DocumentOut, responses=_errors(401, 404))
async def read_document(
    ref: str, store: StoreDep, reader: ReaderDep, principal: Member
) -> DocumentOut:
    """One document by its id or its number (spec 003313)."""
    document = await _readable(store, reader, ref, principal)
    return _out(document, await store.version(document), principal)


@router.get("/{document_id}/versions", response_model=list[VersionOut], responses=_errors(401, 404))
async def list_versions(
    document_id: uuid.UUID, store: StoreDep, reader: ReaderDep, principal: Member
) -> list[VersionOut]:
    """The versions of a document, the newest first (spec 003309)."""
    document = await _readable(store, reader, str(document_id), principal)
    return [_version_out(v, document.current) for v in await store.versions(document)]


@router.get(
    "/{document_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}, **_errors(401, 404, 503)},
)
async def download_pdf(
    document_id: uuid.UUID,
    store: StoreDep,
    reader: ReaderDep,
    principal: Member,
    version: Annotated[int | None, Query(ge=1)] = None,
    inline: bool = False,
) -> Response:
    """The PDF of the current version or of an earlier one (spec 003309)."""
    document = await _readable(store, reader, str(document_id), principal)
    found = await store.version(document, version)
    return file_response(
        await store.pdf(found),
        name=_pdf_name(document, found.number),
        mime="application/pdf",
        inline=inline,
    )


@router.post(
    "/{document_id}/versions/{number}/restore",
    response_model=DocumentOut,
    responses=_errors(401, 403, 404),
)
async def restore_version(
    document_id: uuid.UUID, number: int, store: StoreDep, reader: ReaderDep, principal: Manager
) -> DocumentOut:
    """Make an earlier version the current one again (spec 003309)."""
    document = await _readable(store, reader, str(document_id), principal)
    await store.restore(document, number, await reader.actor(principal))
    await store.session.commit()
    return await _fresh(store, document, principal)


@router.patch("/{document_id}", response_model=DocumentOut, responses=_errors(401, 403, 404, 422))
async def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdate,
    store: StoreDep,
    reader: ReaderDep,
    principal: Manager,
) -> DocumentOut:
    """Change the title or the source of a document (spec 003302, 003308)."""
    document = await _readable(store, reader, str(document_id), principal)
    source = await _checked_source(payload.source, reader, principal)
    await store.update(
        document, title=payload.title, source=source, actor=await reader.actor(principal)
    )
    await store.session.commit()
    return await _fresh(store, document, principal)


@router.delete(
    "/{document_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_errors(401, 403, 404)
)
async def delete_document(
    document_id: uuid.UUID, store: StoreDep, reader: ReaderDep, principal: Manager
) -> Response:
    """Delete a document and its PDFs (spec 003304)."""
    document = await _readable(store, reader, str(document_id), principal)
    keys = await store.delete(document, await reader.actor(principal))
    await store.session.commit()
    await store.drop_files(keys)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


ApplicationRead = Annotated[Access, Depends(require_app_view)]


async def _of_application(store: DocumentStore, application_id: uuid.UUID) -> list[Document]:
    rows = await store.session.scalars(
        select(Document)
        .where(Document.from_kind == "application", Document.from_id == application_id)
        .order_by(Document.created_at.desc())
    )
    return list(rows.all())


@application_router.get(
    "/applications/{application_id}/documents",
    response_model=list[DocumentOut],
    responses=_errors(401, 403, 404),
)
async def application_documents(
    application_id: uuid.UUID, store: StoreDep, access: ApplicationRead
) -> list[DocumentOut]:
    """The documents of an Antrag for each person who reads it (spec 003304)."""
    principal = access.principal
    return [
        _out(doc, await store.version(doc), principal)
        for doc in await _of_application(store, application_id)
    ]


@application_router.get(
    "/applications/{application_id}/documents/{document_id}/pdf",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}, **_errors(401, 403, 404, 503)},
)
async def application_document_pdf(
    application_id: uuid.UUID,
    document_id: uuid.UUID,
    store: StoreDep,
    access: ApplicationRead,
    inline: bool = False,
) -> Response:
    """The current PDF of a document of an Antrag (spec 003304)."""
    document = await store.session.get(Document, document_id)
    if document is None or (document.from_kind, document.from_id) != (
        "application",
        application_id,
    ):
        raise not_found()
    found = await store.version(document)
    return file_response(
        await store.pdf(found),
        name=_pdf_name(document, found.number),
        mime="application/pdf",
        inline=inline,
    )


def get_application_pdfs(
    request: Request, session: DbSession, settings: Configured
) -> ApplicationPdfService:
    """The builder of the view of an Antrag; it renders nothing here."""
    storage: ObjectStorage | None = getattr(request.app.state, "object_storage", None)
    return ApplicationPdfService(session, storage=storage, printer=None, settings=settings)


ApplicationPdfs = Annotated[ApplicationPdfService, Depends(get_application_pdfs)]


def _manager_of(access: Access) -> Principal:
    """The caller of an Antrag route that writes documents; 403 without ``document.manage``."""
    principal = access.principal
    if principal is None or not principal.has(DOCUMENT_MANAGE):
        raise ForbiddenError("The right document.manage is missing.")
    return principal


async def _reader_doc(pdfs: ApplicationPdfService, access: Access) -> ApplicationDoc:
    return await pdfs.reader_doc(ApplicationsService(pdfs.session), access)


@application_router.get(
    "/applications/{application_id}/documents/prefill",
    response_model=PrefillOut,
    responses=_errors(401, 403, 404, 422, 503),
)
async def prefill_application_document(
    store: StoreDep,
    pdfs: ApplicationPdfs,
    access: ApplicationRead,
    doc_type: Annotated[str, Query(alias="type", min_length=1, max_length=40)],
    edition: Annotated[str, Query(min_length=1, max_length=20)],
) -> PrefillOut:
    """The ``data`` of a type that the mappings read from an Antrag (spec 003312, 003313).

    The form mapping of the Antragsart wins when it names this type and edition, then the
    mapping of the type; else ``data`` stays empty.
    """
    _manager_of(access)
    if not (await store.catalog()).has(doc_type, edition):
        raise ValidationProblem(
            "The catalog has no such document type or edition.",
            code="document_type_unknown",
            errors=[{"field": "type", "msg": "document_type_unknown"}],
        )
    doc = await _reader_doc(pdfs, access)
    mappings = MappingStore(store.session)
    application = await store.session.get(Application, access.application_id)
    form = await mappings.of_form(application.type_id) if application else None
    chosen = (
        form
        if form is not None and (form.doc_type, form.edition) == (doc_type, edition)
        else await mappings.of_type(doc_type, edition, "application")
    )
    edition_of = (await store.catalog()).edition(doc_type, edition)
    form = form_of(edition_of.recommended if edition_of else None)
    view = application_view(doc)
    values = values_of(chosen.fields, view, form) if chosen is not None and form else {}
    data = fill(chosen.fields, view, form) if chosen is not None else {}
    return PrefillOut.model_validate(
        {"type": doc_type, "edition": edition, "values": values, "data": data}
    )


@application_router.post(
    "/applications/{application_id}/documents",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 422, 503),
)
async def make_application_document(
    payload: ApplicationDocumentCreate,
    store: StoreDep,
    reader: ReaderDep,
    pdfs: ApplicationPdfs,
    access: ApplicationRead,
) -> DocumentOut:
    """Make the document of an Antrag from its form mapping or the fallback (spec 003311)."""
    principal = _manager_of(access)
    application = await store.session.get(Application, access.application_id)
    if application is None:  # pragma: no cover - the gate found it
        raise not_found()
    filled = application_data(
        await _reader_doc(pdfs, access),
        await MappingStore(store.session).of_form(application.type_id),
        await store.catalog(),
    )
    document = await store.make(
        NewDocument(
            doc_type=filled.doc_type,
            edition=filled.edition,
            data=filled.data,
            title=payload.title,
            source=("application", application.id),
        ),
        await reader.actor(principal),
    )
    await store.session.commit()
    return await _fresh(store, document, principal)
