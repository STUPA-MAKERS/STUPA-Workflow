"""Routes of the documents.

The rules: (spec 003299, 003300, 003301, 003302, 003303, 003304, 003307, 003309, 003313, 003320,
003324, 003325, 003326, 003330, 003331, 003332, 003333, 003334, 003343, 003345, 003356, 003359,
003365, 003366, 003367, 003382, 003383).

- ``GET /.well-known/document-key`` answers the public key without a login (spec 003301).
- ``GET /documents`` lists the documents that the caller reads (spec 003313, 003320).
- ``GET /documents/forms`` lists the active document forms for the tab (spec 003343).
- ``POST /documents`` makes a document from a document form (spec 003343).
- ``POST /documents/forms/{id}/print`` prints a document form for filling by hand (spec 003365).
- ``POST /documents/upload`` takes a PDF or 1 to 20 images (spec 003307, 003366, 003382).
- ``GET /documents/{id}``, ``/versions`` and ``/pdf?version=`` read a document.
- ``POST /documents/{id}/versions/{n}/restore`` makes an earlier version current.
- ``PATCH /documents/{id}`` changes the title; ``DELETE /documents/{id}`` deletes a
  document without an element (spec 003359).
- ``DELETE /privacy/documents/{id}`` deletes the document of an anonymized Antrag for
  ``org.privacy.erase`` (spec 003367).

No route makes a document with ``from`` (spec 003335). A document that the caller does
not read answers 404. A route that makes a PDF answers 503 ``documents_not_configured``
without the service; a read of a stored PDF works without it (spec 003356).
"""

from __future__ import annotations

import io
import uuid
import zipfile
from datetime import UTC, datetime
from typing import Annotated, Any
from zoneinfo import ZoneInfo

from fastapi import APIRouter, Body, Depends, File, Query, Request, Response, UploadFile, status
from sqlalchemy import select

from app.deps import DbSession, SettingsDep, require_principal
from app.modules.applications.models import Applicant
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.document_pages.chosen import link_chosen, resolve_chosen
from app.modules.document_pages.reading import DocumentReader, reads_all
from app.modules.document_pages.schemas import (
    CheckHitOut,
    CheckOut,
    DocumentCreate,
    DocumentOut,
    DocumentsDownload,
    DocumentsOut,
    DocumentUpdate,
    FieldOut,
    FormOut,
    PrintForHand,
    PublicKeyOut,
    ScanFieldOut,
    Segment,
    SourceRef,
    UploadOut,
    VersionOut,
)
from app.modules.document_pages.types import DocumentTypes
from app.modules.document_store.forms import data_labels, label_of, labels, read_content
from app.modules.document_store.models import Document, DocumentType, DocumentVersion
from app.modules.document_store.models import format_document_number as number_of
from app.modules.document_store.scans import MAX_IMAGES
from app.modules.document_store.service import (
    DocumentStore,
    FileCheck,
    Revision,
    build_printer,
    field_key,
    not_found,
    own_key,
)
from app.modules.document_store.signing import ALGORITHM, public_key
from app.modules.files.body import read_capped
from app.modules.files.storage import ObjectStorage
from app.modules.paperless.client import document_url, link_address
from app.modules.paperless.models import PaperlessSettings
from app.modules.staff.documents import is_staff_document
from app.modules.todos.links import DOCUMENT_MANAGE
from app.modules.todos.service import TodoService
from app.shared.errors import (
    ConflictError,
    ForbiddenError,
    NotFoundError,
    PayloadTooLargeError,
    ProblemDetail,
)
from app.shared.filenames import content_disposition
from app.shared.preview import file_response

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


Member = Annotated[Principal, Depends(require_principal())]
Manager = Annotated[Principal, Depends(require_principal(DOCUMENT_MANAGE))]
PrivacyManager = Annotated[Principal, Depends(require_principal("org.privacy.erase"))]

router = APIRouter(prefix="/documents", tags=["documents"])
privacy_router = APIRouter(prefix="/privacy/documents", tags=["documents"])
well_known_router = APIRouter(tags=["documents"])


def get_store(request: Request, session: DbSession, settings: SettingsDep) -> DocumentStore:
    """Wire the store: the object storage of the app state and the configured printer."""
    storage: ObjectStorage | None = getattr(request.app.state, "object_storage", None)
    return DocumentStore(
        session, storage=storage, printer=build_printer(settings), settings=settings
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


async def _type_title(store: DocumentStore, document: Document) -> str | None:
    """The title that the type of the document has now (spec 003420)."""
    if document.type_id is None:
        return None
    return await store.session.scalar(
        select(DocumentType.title).where(DocumentType.id == document.type_id)
    )


def _signer(store: DocumentStore, version: DocumentVersion) -> dict[str, object]:
    """The stored key of a version and whether it is the key of the platform (spec 003475)."""
    key = version.signer_key
    return {"signerKey": key, "signerOwn": key is not None and key == own_key(store.settings)}


async def _out(
    store: DocumentStore, reader: DocumentReader, document: Document, principal: Principal
) -> DocumentOut:
    version = await store.version(document)
    ref = (
        (document.from_kind, document.from_id)
        if document.from_kind is not None and document.from_id is not None
        else None
    )
    hit = (await reader.links.resolve([ref], principal, grants=False)).get(ref) if ref else None
    source_title = hit.title if hit is not None and hit.accessible else None
    created: datetime = document.created_at
    zone = ZoneInfo(store.settings.local_timezone)
    manager = await reader.manages(document, principal)
    return DocumentOut.model_validate(
        {
            "id": document.id,
            "number": number_of(document.number),
            "format": document.format,
            "type": document.doc_type,
            "typeTitle": await _type_title(store, document),
            "edition": document.edition,
            "title": document.title,
            "correspondent": document.correspondent,
            "from": _source(document),
            "fromTitle": source_title,
            "variant": document.variant,
            "current": document.current,
            "origin": version.origin,
            "signature": version.signature,
            **_signer(store, version),
            "date": version.read_date or created.astimezone(zone).date(),
            "createdAt": document.created_at,
            "updatedAt": document.updated_at,
            "canManage": manager,
            "canDelete": manager and (document.from_kind is None or is_staff_document(document)),
        }
    )


async def _fresh(
    store: DocumentStore, reader: DocumentReader, document: Document, principal: Principal
) -> DocumentOut:
    """The answer of a write: the row as the commit left it."""
    await store.session.refresh(document)
    return await _out(store, reader, document, principal)


def _fields(version: DocumentVersion, known: dict[str, str]) -> tuple[FieldOut, ...]:
    """The text and choice fields of an upload that have a value, with their label.

    A signature field is left out: the platform cannot check a signature (spec 003332).
    """
    return tuple(
        FieldOut.model_validate(
            {
                "label": label_of(path, known) or path,
                "kind": raw.get("kind"),
                "value": raw.get("value"),
            }
        )
        for raw in version.fields or []
        if raw.get("kind") != "signature" and raw.get("value") not in (None, "", [])
        for path in (str(raw.get("path") or ""),)
    )


def _scan_fields(version: DocumentVersion, known: dict[str, str]) -> tuple[ScanFieldOut, ...]:
    """The fields of a scan that show handwriting, with their label (spec 003388).

    A signature field is in the list too; ``ink`` is not.
    """
    return tuple(
        ScanFieldOut.model_validate(
            {
                "index": index,
                "label": label_of(path, known) or path,
                "kind": raw.get("kind"),
                "page": raw.get("page"),
                "value": raw.get("value"),
                "image": bool(raw.get("image")),
            }
        )
        for index, raw in enumerate(version.scan_fields or [])
        if raw.get("filled") is True
        for path in (str(raw.get("path") or ""),)
    )


async def _versions(store: DocumentStore, document: Document) -> list[VersionOut]:
    versions = await store.versions(document)
    stored = next((v.dataset for v in versions if v.dataset), None)
    names = dict(
        (
            await store.session.execute(
                select(PrincipalRow.id, PrincipalRow.display_name).where(
                    PrincipalRow.id.in_({v.created_by for v in versions if v.created_by})
                )
            )
        )
        .tuples()
        .all()
    )
    revisions = {v.revision_id: await store.revision(v.revision_id) for v in versions}
    connection = await store.session.get(PaperlessSettings, 1)
    paperless = (
        link_address(connection.base_url, connection.public_url) if connection is not None else None
    )

    def known(revision: Revision | None) -> dict[str, str]:
        if stored:
            return data_labels(stored)
        if revision and revision.kind == "form":
            return labels(read_content(revision.content))
        return {}

    return [
        VersionOut.model_validate(
            {
                "number": version.number,
                "origin": version.origin,
                "size": version.size,
                "signature": version.signature,
                **_signer(store, version),
                "edition": revision.edition if revision is not None else None,
                "readSource": version.read_source,
                "readDate": version.read_date,
                "fields": _fields(version, known(revision)),
                "printedVersion": version.printed_version,
                "pages": version.pages or [],
                "scanState": version.scan_state,
                "scanFields": _scan_fields(version, known(revision)),
                "createdBy": names.get(version.created_by) if version.created_by else None,
                "createdAt": version.created_at,
                "current": version.number == document.current,
                "paperlessId": version.paperless_id,
                "paperlessUrl": (
                    document_url(paperless, version.paperless_id)
                    if paperless and version.paperless_id
                    else None
                ),
            }
        )
        for version in versions
        for revision in (revisions[version.revision_id],)
    ]


async def _readable(
    store: DocumentStore, reader: DocumentReader, document_id: uuid.UUID, principal: Principal
) -> Document:
    """The document that the caller reads, else 404 (spec 003304)."""
    document = await store.session.get(Document, document_id)
    if document is None or not await reader.readable(document, principal):
        raise not_found()
    return document


async def _managed(
    store: DocumentStore, reader: DocumentReader, document_id: uuid.UUID, principal: Principal
) -> Document:
    """The document that the caller changes (spec 003309, 003625).

    A document of the feature Personal follows the rule of the feature: 404 without its
    read and 403 without ``org.staff.manage`` for a different person. Each other
    document needs ``org.document.manage`` (403), then the read (404).
    """
    found = await store.session.get(Document, document_id)
    staff = found is not None and is_staff_document(found)
    if not staff and not principal.has(DOCUMENT_MANAGE):
        raise ForbiddenError("Missing permission.")
    document = await _readable(store, reader, document_id, principal)
    if staff and not await reader.manages(document, principal):
        raise ForbiddenError("Missing permission.")
    return document


def _pdf_name(document: Document, version: int) -> str:
    return f"{number_of(document.number)}_v{version}.pdf"


def _pdf(content: bytes, name: str, *, inline: bool) -> Response:
    return file_response(content, name=name, mime="application/pdf", inline=inline)


@well_known_router.get(
    "/.well-known/document-key", response_model=PublicKeyOut, responses=_errors(404)
)
async def document_key(settings: SettingsDep) -> PublicKeyOut:
    """The public key of the documents and its name (spec 003301)."""
    if not settings.documents_configured:
        raise NotFoundError("Documents are not configured.", code="documents_not_configured")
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
    docs, total = await reader.page(principal, segment=segment, limit=limit, offset=offset, query=q)
    return DocumentsOut(
        items=tuple([await _out(store, reader, doc, principal) for doc in docs]), total=total
    )


def form_out(row: DocumentType, revision: int) -> FormOut:
    """The wire form of a document form."""
    return FormOut.model_validate(
        {
            "id": row.id,
            "key": row.key or "",
            "edition": row.edition or "",
            "title": row.title or "",
            "content": read_content(row.content or {}),
            "active": row.active,
            "revision": revision,
            "updatedAt": row.updated_at,
        }
    )


@router.get("/forms", response_model=list[FormOut], responses=_errors(401, 403, 404))
async def list_active_forms(session: DbSession, principal: Manager) -> list[FormOut]:
    """The active document forms that the tab offers (spec 003338, 003343)."""
    rows = await DocumentTypes(session).forms()
    return [form_out(row, 0) for row in rows if row.active]


@router.post(
    "",
    response_model=DocumentOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 422, 503),
)
async def make_document(
    payload: DocumentCreate, store: StoreDep, reader: ReaderDep, principal: Manager
) -> DocumentOut:
    """Make a document from an active document form (spec 003343, 003344).

    The document links each chosen element (spec 003427, 003428).
    """
    today = datetime.now(UTC).astimezone(ZoneInfo(store.settings.local_timezone)).date()
    form = await store.form_content(payload.form_id)
    chosen = await resolve_chosen(
        reader, form, payload.values, principal, store.settings.public_base_url
    )
    made = await store.make_form(
        payload.form_id, payload.values, await reader.actor(principal), today, chosen
    )
    await link_chosen(reader, made.document.id, chosen, principal)
    await store.session.commit()
    return await _fresh(store, reader, made.document, principal)


@router.post(
    "/forms/{form_id}/print",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}, **_errors(401, 403, 404, 422, 503)},
)
async def print_form_for_hand(
    form_id: uuid.UUID,
    store: StoreDep,
    principal: Manager,
    payload: Annotated[PrintForHand | None, Body()] = None,
) -> Response:
    """Print an active document form with the typed values; nothing is stored (spec 003365)."""
    found = await store.session.get(DocumentType, form_id)
    pdf = await store.print_for_hand(form_id, payload.values if payload else {})
    return _pdf(pdf, f"{(found.key if found else None) or 'form'}.pdf", inline=False)


@router.post("/upload", response_model=UploadOut, responses=_errors(401, 403, 413, 415, 422, 503))
async def upload_document(
    store: StoreDep,
    reader: ReaderDep,
    principal: Manager,
    file: Annotated[list[UploadFile], File()],
) -> UploadOut:
    """Take a PDF or images: a version of its document or a new document (spec 003307).

    The files of one upload have at most ``DOCUMENT_MAX_BYTES`` together (spec 003382).
    """
    cap = store.settings.document_max_bytes
    files = [await read_capped(part, cap) for part in file[: MAX_IMAGES + 1]]
    if sum(len(data) for data in files) > cap:
        raise PayloadTooLargeError("The upload is too large.")
    document, created = await store.take(files, await reader.actor(principal))
    await store.session.commit()
    return UploadOut(document=await _fresh(store, reader, document, principal), created=created)


async def _hit(
    reader: DocumentReader,
    document: Document | None,
    principal: Principal,
    version: int | None = None,
) -> CheckHitOut | None:
    """A found document; its facts only for a reader of it (spec 003476)."""
    if document is None:
        return None
    if not await reader.readable(document, principal):
        return CheckHitOut(id=None, number=None, title=None)
    return CheckHitOut(
        id=document.id, number=number_of(document.number), title=document.title, version=version
    )


async def _check_out(
    store: DocumentStore, reader: DocumentReader, found: FileCheck, principal: Principal
) -> CheckOut:
    answer = found.answer
    signer = answer.signer
    same = (
        await store.session.get(Document, found.same.document_id)
        if found.same is not None
        else None
    )
    revision = found.revision
    return CheckOut.model_validate(
        {
            "signature": answer.signature,
            "signer": (
                {
                    "name": signer.name,
                    "key": signer.key if answer.signature != "unknown_key" else None,
                    "own": signer.key is not None and signer.key == own_key(store.settings),
                }
                if signer is not None and answer.signature != "absent"
                else None
            ),
            "sameFile": await _hit(
                reader, same, principal, found.same.number if found.same is not None else None
            ),
            "document": await _hit(reader, found.document, principal),
            "type": (
                {"key": revision.key, "title": revision.title, "edition": revision.edition}
                if revision is not None
                else None
            ),
            "possible": found.refusal is None,
            "refusal": found.refusal,
        }
    )


@router.post("/check", response_model=CheckOut, responses=_errors(401, 403, 413, 415, 422, 503))
async def check_file(
    store: StoreDep,
    reader: ReaderDep,
    principal: Member,
    file: Annotated[list[UploadFile], File()],
) -> CheckOut:
    """Check the files of an upload; nothing is stored (spec 003476).

    Each signed-in person may check a file; a hit names its document only for a reader.
    """
    cap = store.settings.document_max_bytes
    files = [await read_capped(part, cap) for part in file[: MAX_IMAGES + 1]]
    if sum(len(data) for data in files) > cap:
        raise PayloadTooLargeError("The upload is too large.")
    return await _check_out(store, reader, await store.check(files), principal)


@router.post(
    "/download",
    response_class=Response,
    responses={200: {"content": {"application/zip": {}}}, **_errors(401, 404, 422, 503)},
)
async def download_documents(
    payload: DocumentsDownload, store: StoreDep, reader: ReaderDep, principal: Member
) -> Response:
    """The current PDFs of several documents as one ZIP file (spec 003402).

    One document that the caller cannot read makes the whole answer 404.
    """
    documents = [
        await _readable(store, reader, document_id, principal)
        for document_id in dict.fromkeys(payload.ids)
    ]
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w", zipfile.ZIP_STORED) as archive:
        for document in documents:
            found = await store.version(document, None)
            archive.writestr(_pdf_name(document, found.number), await store.pdf(found))
    return Response(
        buffer.getvalue(),
        media_type="application/zip",
        headers={"Content-Disposition": content_disposition("attachment", "Dokumente.zip")},
    )


@router.get("/{document_id}", response_model=DocumentOut, responses=_errors(401, 404))
async def read_document(
    document_id: uuid.UUID, store: StoreDep, reader: ReaderDep, principal: Member
) -> DocumentOut:
    """One document (spec 003345)."""
    document = await _readable(store, reader, document_id, principal)
    return await _out(store, reader, document, principal)


@router.get("/{document_id}/versions", response_model=list[VersionOut], responses=_errors(401, 404))
async def list_versions(
    document_id: uuid.UUID, store: StoreDep, reader: ReaderDep, principal: Member
) -> list[VersionOut]:
    """The versions of a document, the newest first (spec 003309, 003345)."""
    document = await _readable(store, reader, document_id, principal)
    return await _versions(store, document)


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
    document = await _readable(store, reader, document_id, principal)
    found = await store.version(document, version)
    return _pdf(await store.pdf(found), _pdf_name(document, found.number), inline=inline)


@router.get(
    "/{document_id}/versions/{number}/fields/{index}/image",
    response_class=Response,
    responses={200: {"content": {"image/png": {}}}, **_errors(401, 404, 503)},
)
async def field_image(
    document_id: uuid.UUID,
    number: int,
    index: int,
    store: StoreDep,
    reader: ReaderDep,
    principal: Member,
) -> Response:
    """The image of a field of a scan that shows handwriting (spec 003388)."""
    document = await _readable(store, reader, document_id, principal)
    found = await store.version(document, number)
    fields = found.scan_fields or []
    if not 0 <= index < len(fields) or not fields[index].get("image"):
        raise NotFoundError("Image not found.", code="document_field_image_not_found")
    content = await store.file(field_key(document.id, number, index))
    return file_response(
        content,
        name=f"{number_of(document.number)}_v{number}_{index}.png",
        mime="image/png",
        inline=True,
    )


@router.post(
    "/{document_id}/versions/{number}/restore",
    response_model=DocumentOut,
    responses=_errors(401, 403, 404),
)
async def restore_version(
    document_id: uuid.UUID, number: int, store: StoreDep, reader: ReaderDep, principal: Member
) -> DocumentOut:
    """Make an earlier version the current one again (spec 003309, 003625)."""
    document = await _managed(store, reader, document_id, principal)
    await store.restore(document, number, await reader.actor(principal))
    await store.session.commit()
    return await _fresh(store, reader, document, principal)


@router.patch("/{document_id}", response_model=DocumentOut, responses=_errors(401, 403, 404, 422))
async def update_document(
    document_id: uuid.UUID,
    payload: DocumentUpdate,
    store: StoreDep,
    reader: ReaderDep,
    principal: Member,
) -> DocumentOut:
    """Change the title of a document; ``from`` and the correspondent stay (spec 003303)."""
    document = await _managed(store, reader, document_id, principal)
    await store.rename(document, payload.title, await reader.actor(principal))
    await store.session.commit()
    return await _fresh(store, reader, document, principal)


@router.delete(
    "/{document_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_errors(401, 403, 404, 409)
)
async def delete_document(
    document_id: uuid.UUID, store: StoreDep, reader: ReaderDep, principal: Member
) -> Response:
    """Delete a document without an element, or a document of the feature Personal.

    The rules: (spec 003359, 003625).
    """
    document = await _managed(store, reader, document_id, principal)
    actor = await reader.actor(principal)
    keys = await (
        store.remove(document, actor)
        if is_staff_document(document)
        else store.delete(document, actor)
    )
    await store.session.commit()
    await store.drop_files(keys)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@privacy_router.delete(
    "/{document_id}", status_code=status.HTTP_204_NO_CONTENT, responses=_errors(401, 403, 404, 409)
)
async def delete_erased_document(
    document_id: uuid.UUID, store: StoreDep, reader: ReaderDep, principal: PrivacyManager
) -> Response:
    """Delete the document of an anonymized Antrag from the erasure list (spec 003367)."""
    document = await store.get(document_id)
    anonymized = (
        await store.session.scalar(
            select(Applicant.anonymized_at).where(Applicant.application_id == document.from_id)
        )
        if document.from_kind == "application"
        else None
    )
    if anonymized is None:
        raise ConflictError(
            "The document of an element is a record of its element.", code="document_of_element"
        )
    keys = await store.remove(document, await reader.actor(principal))
    await store.session.commit()
    await store.drop_files(keys)
    return Response(status_code=status.HTTP_204_NO_CONTENT)


__all__ = ["privacy_router", "reads_all", "router", "well_known_router"]
