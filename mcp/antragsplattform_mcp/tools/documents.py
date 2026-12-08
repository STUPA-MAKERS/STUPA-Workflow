"""Document tools: the PDFs of the document service (`/documents`, spec 003299-003313).

A document is a PDF with a number (`D-` and eight characters) and versions. The platform
makes it through the document service from a type, an edition of the type and its `data`,
or a person uploads a PDF. A document has an optional source (`from`): a link kind and the
id of the element, for example an Antrag or a protocol. Each version keeps its PDF; a
restore makes an earlier one current again.

A read needs `document.view` (scope `read`) or the read of the source; the documents of an
Antrag go to each person who reads the Antrag. A write needs `document.manage` (scope
`applications:write`); the mappings need `admin.documents` (scope `admin:write`). Without
the document service every route answers 404 `documents_not_configured`, and while the
switch `documents` is off 404 `feature_disabled`.
"""

from __future__ import annotations

from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from ._common import ToolGroup, api, params
from .meetings import _local_file, download_to

group = ToolGroup()

_DOCUMENT_MAX = 20 * 1024 * 1024


def _source(kind: str | None, element_id: str | None) -> dict[str, str] | None:
    return {"kind": kind, "id": element_id} if kind and element_id else None


@group.tool
async def document_list(
    segment: Literal["all", "unassigned"] = "all", limit: int = 50, offset: int = 0
) -> dict:
    """List the documents that the caller reads, the newest first.

    `segment="unassigned"` lists those without a source. The answer has `items` and
    `total`. Each item has `id`, `number`, `type`, `edition`, `title`, `correspondent`,
    `from` (`kind` and `id`, or null), `variant` (`internal` or `public` for a protocol),
    `current` (the number of the current version), `origin` (`generated` or `uploaded`),
    `signature` (`valid`, `invalid`, `unknown_key` or `absent`), `createdAt`,
    `updatedAt` and `canManage`.
    """
    return await api().get("/documents", params=params(segment=segment, limit=limit, offset=offset))


@group.tool
async def document_get(ref: str) -> dict:
    """Return one document by its id or its number `D-…` (as an item of `document_list`)."""
    return await api().get(f"/documents/{ref}")


@group.tool
async def document_catalog() -> dict:
    """Return the document types of the service with their editions and JSON schemas.

    The answer has `types` (each `type`, `title`, `newest` and `editions` with `version`
    and `schema`) and `fallbackSchema`. Requires `document.manage` or `admin.documents`;
    503 when the service does not answer.
    """
    return await api().get("/documents/catalog")


@group.tool
async def document_create(
    doc_type: str,
    edition: str,
    data: dict[str, Any],
    title: str | None = None,
    correspondent: str | None = None,
    from_kind: str | None = None,
    from_id: str | None = None,
) -> dict:
    """Make a document through the service and store its PDF. Requires `document.manage`.

    `data` must fit the schema of the edition (see `document_catalog`); 422
    `document_data_invalid` otherwise. `from_kind` and `from_id` set the source, a link
    kind and the id of an element that the caller reads. Audited.
    """
    body: dict[str, Any] = {"type": doc_type, "edition": edition, "data": data}
    if title is not None:
        body["title"] = title
    if correspondent is not None:
        body["correspondent"] = correspondent
    source = _source(from_kind, from_id)
    if source is not None:
        body["from"] = source
    return await api().post("/documents", json=body)


@group.tool
async def document_upload(file_path: str) -> dict:
    """Upload a local PDF. Requires `document.manage`.

    The service reads the address of the PDF: a PDF of a known document becomes its new
    version, any other PDF a new document (with its source when the address names an
    element that the caller reads, else unassigned). At most 20 MiB. The answer has
    `document` and `created`.
    """
    name, data, _ = _local_file(file_path, _DOCUMENT_MAX, {".pdf"})
    return await api().post("/documents/upload", files={"file": (name, data, "application/pdf")})


@group.tool
async def document_versions(document_id: str) -> list:
    """List the versions of a document, the newest first.

    Each has `number`, `origin`, `size`, `signature`, `readSource`, `readDate`,
    `createdAt` and `current`.
    """
    return await api().get(f"/documents/{document_id}/versions")


@group.tool
async def document_download(
    document_id: str,
    target_path: str,
    version: int | None = None,
    overwrite: bool = False,
) -> dict:
    """Save the PDF of a document (the current version, or `version`) to a local file.

    `target_path` is a file or an existing directory. Returns `path`, `filename`, `mime`
    and `size`.
    """
    return await download_to(
        "GET",
        f"/documents/{document_id}/pdf",
        target_path,
        overwrite=overwrite,
        fallback=f"{document_id}.pdf",
        query=params(version=version),
    )


@group.tool
async def document_restore_version(document_id: str, number: int) -> dict:
    """Make an earlier version of a document the current one. Requires `document.manage`."""
    return await api().post(f"/documents/{document_id}/versions/{number}/restore")


@group.tool
async def document_update(
    document_id: str,
    title: str | None = None,
    from_kind: str | None = None,
    from_id: str | None = None,
) -> dict:
    """Change the title or the source of a document. Requires `document.manage`.

    A field left null stays as it is. Audited.
    """
    body: dict[str, Any] = {}
    if title is not None:
        body["title"] = title
    source = _source(from_kind, from_id)
    if source is not None:
        body["from"] = source
    return await api().patch(f"/documents/{document_id}", json=body)


@group.tool
async def document_delete(document_id: str) -> dict:
    """Delete a document with all its versions and PDFs. Requires `document.manage`.

    This cannot be undone. Audited.
    """
    await api().delete(f"/documents/{document_id}")
    return {"deleted": True}


@group.tool
async def application_document_list(application_id: str) -> list:
    """List the documents of an Antrag (as items of `document_list`), the newest first.

    Each person who reads the Antrag reads them, the applicant included.
    """
    return await api().get(f"/applications/{application_id}/documents")


@group.tool
async def application_document_download(
    application_id: str, document_id: str, target_path: str, overwrite: bool = False
) -> dict:
    """Save the current PDF of a document of an Antrag to a local file.

    `target_path` is a file or an existing directory. Returns `path`, `filename`, `mime`
    and `size`.
    """
    return await download_to(
        "GET",
        f"/applications/{application_id}/documents/{document_id}/pdf",
        target_path,
        overwrite=overwrite,
        fallback=f"{document_id}.pdf",
    )


@group.tool
async def application_document_prefill(application_id: str, doc_type: str, edition: str) -> dict:
    """Return the `data` of a type and edition that the mappings read from an Antrag.

    The form mapping of the Antragsart wins when it names this type and edition, then the
    mapping of the type; else `data` stays empty. Requires `document.manage`. 422
    `document_type_unknown` for a type or an edition that the catalog does not have.
    """
    return await api().get(
        f"/applications/{application_id}/documents/prefill",
        params={"type": doc_type, "edition": edition},
    )


@group.tool
async def application_document_create(application_id: str, title: str | None = None) -> dict:
    """Make the document of an Antrag from its form mapping, else the fallback document.

    Requires `document.manage`. The document has the Antrag as its source. Audited.
    """
    body: dict[str, Any] = {} if title is None else {"title": title}
    return await api().post(f"/applications/{application_id}/documents", json=body)


@group.tool
async def document_mapping_list() -> list:
    """List the mappings of the document types and of the forms. Requires `admin.documents`.

    Each has `id`, `type`, `edition`, `sourceKind`, `applicationTypeId` (set for the
    mapping of a form), `fields` and `updatedAt`. `fields` maps a path of `data` to a
    JsonLogic rule over the source.
    """
    return await api().get("/admin/documents/mappings")


@group.tool
async def document_mapping_put_type(
    doc_type: str, edition: str, fields: dict[str, Any], source_kind: str = "application"
) -> dict:
    """Store the mapping of a type and edition for one kind of source.

    Requires `admin.documents`. 422 `document_type_unknown` when the catalog does not have
    the type or the edition. Audited.
    """
    return await api().put(
        "/admin/documents/mappings/types",
        json={"type": doc_type, "edition": edition, "sourceKind": source_kind, "fields": fields},
    )


@group.tool
async def document_mapping_put_form(
    application_type_id: str, doc_type: str, edition: str, fields: dict[str, Any]
) -> dict:
    """Store the document type of the form of an Antragsart and its mapping.

    Requires `admin.documents`. 404 `application_type_not_found`, 422
    `document_type_unknown`. Audited.
    """
    return await api().put(
        f"/admin/documents/mappings/forms/{application_type_id}",
        json={"type": doc_type, "edition": edition, "fields": fields},
    )


@group.tool
async def document_mapping_delete(mapping_id: str) -> dict:
    """Delete a mapping. Requires `admin.documents`.

    A form without a mapping uses the fallback document again. Audited.
    """
    await api().delete(f"/admin/documents/mappings/{mapping_id}")
    return {"deleted": True}


def register(mcp: FastMCP) -> None:
    """Register the document tools on the shared FastMCP instance."""
    group.register(mcp)
