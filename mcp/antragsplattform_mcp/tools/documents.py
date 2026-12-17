"""Document tools: the PDFs of the document service (`/documents`).

A document is a PDF with a number (`D-` and eight characters) and versions. A document of
an element (`from`: an Antrag, a protocol or a plan version) comes only from the action of
that element, for example `download_application_pdf`. The tab Dokumente makes a document
only from a document form, which has no `from`. An upload becomes a version of the
document that its symbol names, or a new document. Each version keeps its PDF; a restore
makes an earlier one current again.

A read needs `org.document.view` or `org.document.manage` (scope `read`), or the read of the
element. A write needs `org.document.manage` (scope `applications:write`); the document forms
and the assignments need `org.admin.doc_template.manage` (scope `admin:write`). A route that makes a
PDF answers 503 `documents_not_configured` without the document service; while the switch
`documents` is off every route answers 404 `feature_disabled`.
"""

from __future__ import annotations

from typing import Any, Literal

from mcp.server.fastmcp import FastMCP

from ._common import ToolGroup, api, params
from .meetings import _local_file, download_to

group = ToolGroup()

_DOCUMENT_MAX = 20 * 1024 * 1024
_UPLOAD_TYPES = {".pdf", ".png", ".jpg", ".jpeg"}


@group.tool
async def document_list(
    segment: Literal["all", "forms", "elements"] = "all",
    query: str = "",
    limit: int = 50,
    offset: int = 0,
) -> dict:
    """List the documents that the caller reads, the newest first.

    `segment="forms"` lists the documents without `from`, `"elements"` those of an
    element. `query` searches the number, the title, the type and the correspondent. The
    answer has `items` and `total`. Each item has `id`, `number`, `format`, `type`,
    `typeTitle` (the title that the type has now), `edition`, `title`, `correspondent`,
    `from` (`kind` and `id`, or null), `fromTitle`,
    `variant` (`internal` or `public` for a protocol), `current`, `origin`, `signature`
    (`signed`, `valid`, `invalid`, `unknown_key` or `absent`), `date`, `canManage` and
    `canDelete`.
    """
    return await api().get(
        "/documents", params=params(segment=segment, q=query, limit=limit, offset=offset)
    )


@group.tool
async def document_get(document_id: str) -> dict:
    """Return one document by its id, as an item of `document_list`."""
    return await api().get(f"/documents/{document_id}")


@group.tool
async def document_form_list() -> list:
    """List the active document forms that a document can be made from.

    Each has `id`, `key`, `edition`, `title` and `content` (`sections` and
    `signatures`). Requires `org.document.manage`.
    """
    return await api().get("/documents/forms")


@group.tool
async def document_create(form_id: str, values: dict[str, Any] | None = None) -> dict:
    """Make a document from an active document form. Requires `org.document.manage`.

    `values` follows the sections of the form: `{"sections": [{"values": [...]} or
    {"rows": [[...]]}, ...], "signatures": [...]}`, one entry per section in its order.
    The document has no `from` and no correspondent. A 422 names the `path` of each wrong
    value. Audited.
    """
    return await api().post("/documents", json={"formId": form_id, "values": values or {}})


@group.tool
async def document_form_print(
    form_id: str,
    target_path: str,
    values: dict | None = None,
    overwrite: bool = False,
) -> dict:
    """Save an active document form, printed for filling by hand, to a local file.

    `values` holds the typed values in the shape of `document_create`; a value that is not
    given stays empty for the hand. Nothing is stored. A scan of the filled printed copy
    becomes a new document on upload. Requires `org.document.manage`.
    """
    return await download_to(
        "POST",
        f"/documents/forms/{form_id}/print",
        target_path,
        overwrite=overwrite,
        fallback="form.pdf",
        json={"values": values or {}},
    )


@group.tool
async def document_upload(file_path: str, more_paths: list[str] | None = None) -> dict:
    """Upload a local PDF, or 1 to 20 PNG or JPEG images of one printed copy.

    Requires `org.document.manage`. Give the first file in `file_path` and the other images in
    `more_paths`, in the sequence of the pages. The platform makes one PDF from images. A
    PDF whose symbol names a document becomes its new version; a scan of an empty form
    becomes a new document; another file is refused with 422 (`document_not_recognized`,
    `document_scan_mixed` for more than one printed copy, `document_scan_too_long` for more
    than 100 pages). A file with the bytes of a version adds no version and names its
    document. The files are scanned for viruses. At most 20 MiB together. The answer has
    `document` and `created`.
    """
    files = [
        _local_file(path, _DOCUMENT_MAX, _UPLOAD_TYPES) for path in [file_path, *(more_paths or [])]
    ]
    return await api().post(
        "/documents/upload", files=[("file", (name, data, mime)) for name, data, mime in files]
    )


@group.tool
async def document_check(file_path: str, more_paths: list[str] | None = None) -> dict:
    """Check a local PDF, or 1 to 20 PNG or JPEG images, without storing anything.

    Give the files as for `document_upload`. The answer tells what the platform knows about
    the file: `signature` (`valid`, `invalid`, `unknown_key`, `absent`), `signer` (`name`,
    the Base64 `key` or null, `own` for the key of this platform), `sameFile` (the document
    and the `version` with the same bytes), `document` (the document of the printed copy),
    `type` (`key`, `title`, `edition`), `possible` and `refusal` (the code that an upload
    would get). `id`, `number` and `title` of a hit are null without the read right.
    """
    files = [
        _local_file(path, _DOCUMENT_MAX, _UPLOAD_TYPES) for path in [file_path, *(more_paths or [])]
    ]
    return await api().post(
        "/documents/check", files=[("file", (name, data, mime)) for name, data, mime in files]
    )


@group.tool
async def document_versions(document_id: str) -> list:
    """List the versions of a document, the newest first.

    Each has `number`, `origin`, `size`, `signature`, `edition`, `readSource`,
    `readDate`, `fields` (`label`, `kind`, `value`), `printedVersion` (the version that the
    printed copy of an upload shows), `pages` (`page`, `aligned` for each page of a scan),
    `signerKey` (the Base64 key that signed the dataset, or null), `signerOwn`,
    `scanState` (`pending`, `done`, `failed`, `unreadable` or null), `scanFields` (the
    fields of a scan with handwriting: `index`, `label`, `kind`, `page`, `value`, `image`),
    `createdBy`, `createdAt`, and `current`.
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
async def document_field_image(
    document_id: str,
    number: int,
    index: int,
    target_path: str,
    overwrite: bool = False,
) -> dict:
    """Save the image of a field with handwriting of a scan to a local PNG file.

    `number` is the version and `index` the `index` of the field in `scanFields`.
    `target_path` is a file or an existing directory. Returns `path`, `filename`, `mime`
    and `size`.
    """
    return await download_to(
        "GET",
        f"/documents/{document_id}/versions/{number}/fields/{index}/image",
        target_path,
        overwrite=overwrite,
        fallback=f"{document_id}_v{number}_{index}.png",
    )


@group.tool
async def document_restore_version(document_id: str, number: int) -> dict:
    """Make an earlier version of a document the current one. Requires `org.document.manage`."""
    return await api().post(f"/documents/{document_id}/versions/{number}/restore")


@group.tool
async def document_rename(document_id: str, title: str) -> dict:
    """Change the title of a document. Requires `org.document.manage`. Audited."""
    return await api().patch(f"/documents/{document_id}", json={"title": title})


@group.tool
async def document_delete(document_id: str) -> dict:
    """Delete a document without `from`, with all its versions and PDFs.

    Requires `org.document.manage`. A document of an element answers 409. This cannot be
    undone. Audited.
    """
    await api().delete(f"/documents/{document_id}")
    return {"deleted": True}


@group.tool
async def document_admin_form_list() -> list:
    """List all document forms, also the inactive ones. Requires `org.admin.doc_template.manage`."""
    return await api().get("/admin/documents/forms")


@group.tool
async def document_admin_form_get(form_id: str) -> dict:
    """One document form with its sections and signature fields. Requires
    `org.admin.doc_template.manage`."""
    return await api().get(f"/admin/documents/forms/{form_id}")


@group.tool
async def document_admin_form_create(
    key: str, edition: str, title: str, content: dict[str, Any] | None = None
) -> dict:
    """Make a document form. Requires `org.admin.doc_template.manage`.

    `content` has `sections` (each `kind` `fields`, `table`, `sums` or `text`) and
    `signatures`. A new form is inactive. Audited as a config revision.
    """
    body = {"key": key, "edition": edition, "title": title, "content": content or {}}
    return await api().post("/admin/documents/forms", json=body)


@group.tool
async def document_admin_form_save(
    form_id: str, key: str, edition: str, title: str, content: dict[str, Any]
) -> dict:
    """Save a document form; only a change makes a new revision. Requires
    `org.admin.doc_template.manage`."""
    body = {"key": key, "edition": edition, "title": title, "content": content}
    return await api().put(f"/admin/documents/forms/{form_id}", json=body)


@group.tool
async def document_admin_form_active(form_id: str, active: bool) -> dict:
    """Switch a document form on or off for the tab Dokumente. Requires
    `org.admin.doc_template.manage`."""
    return await api().put(f"/admin/documents/forms/{form_id}/active", json={"active": active})


@group.tool
async def document_admin_form_delete(form_id: str) -> dict:
    """Delete a document form; its documents stay. Requires `org.admin.doc_template.manage`."""
    await api().delete(f"/admin/documents/forms/{form_id}")
    return {"deleted": True}


@group.tool
async def document_assignment_list() -> list:
    """List the document types of the Antragsarten, of the protocol and of the plan.

    Each has `typeId`, `kind`, `applicationTypeId`, `name`, `key`, `edition`, `title`,
    `protocol` (the first page and the signatures of a protocol) and `revision`. Requires
    `org.admin.doc_template.manage`.
    """
    return await api().get("/admin/documents/assignments")


@group.tool
async def document_assignment_save(
    type_id: str,
    key: str | None = None,
    edition: str | None = None,
    title: str | None = None,
    protocol: dict[str, Any] | None = None,
) -> dict:
    """Save an assignment: `key`, `edition` and `title` together, or none to remove it.

    `protocol` is only for the type of the protocol. Requires `org.admin.doc_template.manage`. Only
    a change makes a new revision.
    """
    body = params(key=key, edition=edition, title=title, protocol=protocol)
    return await api().put(f"/admin/documents/assignments/{type_id}", json=body)


def register(mcp: FastMCP) -> None:
    """Register the document tools on the shared FastMCP instance."""
    group.register(mcp)
