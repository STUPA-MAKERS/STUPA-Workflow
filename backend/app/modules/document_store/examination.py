"""The examination of a scan: the fields that show handwriting (spec 003384, 003385).

A worker job sends the PDF of a version of a scan and the dataset of its printed copy to
``POST /documents/scan`` (rule 000073 of STUPA-MAKERS/templates). The dataset comes from:

* the PDF of the version ``v`` of the document, if the printed copy names ``d`` and ``v``;
* the PDF of the newest generated version with the revision ``r``, if it names only ``d``;
* the empty print of the revision ``r``, if it names no ``d``. Such a scan made its
  document, so its version is the first one of a document made by an upload.

The job stores each field without its image and puts the image of each filled field
beside the PDF of the version. It changes no document, no PDF and no dataset.
"""

from __future__ import annotations

import base64
import binascii
import json
from dataclasses import dataclass
from typing import Any

from sqlalchemy import select

from app.modules.document_store.client import DocumentServiceError, ScanAnswer, ScanField
from app.modules.document_store.models import Document, DocumentVersion
from app.modules.document_store.service import DocumentStore, field_key
from app.modules.files.storage import StorageError
from app.shared.errors import AppError

#: The most failed tries before the state ``failed`` (spec 003384).
MAX_TRIES = 5
#: The largest scan and dataset of one request (rule 000032 of STUPA-MAKERS/templates).
MAX_REQUEST_BYTES = 64 * 1024 * 1024
#: The statuses of a refusal that a new try does not change (spec 003384).
REFUSED = frozenset({400, 413, 422})
_PNG = "image/png"


class Unreadable(Exception):
    """The platform cannot examine the scan: the state ``unreadable``."""


class Retry(Exception):
    """The examination failed and can work in a new try."""


@dataclass(frozen=True, slots=True)
class Examined:
    """The fields of a scan without their images and the images to store."""

    fields: list[dict[str, Any]]
    images: dict[int, bytes]


def _image(raw: str | None) -> bytes | None:
    if raw is None:
        return None
    try:
        return base64.b64decode(raw, validate=True)
    except (binascii.Error, ValueError):
        return None


def _row(field: ScanField, has_image: bool) -> dict[str, Any]:
    return {
        "path": field.path,
        "kind": field.kind,
        "page": field.page,
        "state": field.state,
        "filled": field.filled,
        "value": field.value,
        "ink": field.ink,
        "image": has_image,
    }


def examined(answer: ScanAnswer) -> Examined:
    """The fields of a good answer and the images of the filled fields (spec 003385).

    Raises:
        Unreadable: No image of the scan shows a page of the document.
    """
    if not any(page.page is not None for page in answer.pages):
        raise Unreadable
    images = {
        index: data
        for index, field in enumerate(answer.fields)
        if field.filled is True
        for data in (_image(field.image),)
        if data is not None
    }
    return Examined(
        [_row(field, index in images) for index, field in enumerate(answer.fields)], images
    )


def _service_error(exc: DocumentServiceError) -> Exception:
    return Unreadable() if exc.status in REFUSED else Retry()


@dataclass(frozen=True, slots=True)
class ScanExaminer:
    """The examination of the scans for one job run."""

    store: DocumentStore

    async def pending(self, limit: int) -> list[DocumentVersion]:
        """The versions of scans that wait for their examination, the oldest first."""
        rows = await self.store.session.scalars(
            select(DocumentVersion)
            .where(DocumentVersion.scan_state == "pending")
            .order_by(DocumentVersion.created_at, DocumentVersion.id)
            .limit(limit)
        )
        return list(rows.all())

    async def _read_dataset(self, version: DocumentVersion) -> dict[str, Any]:
        try:
            answer = await self.store.required_printer().client.read(await self.store.pdf(version))
        except DocumentServiceError as exc:
            raise _service_error(exc) from exc
        if answer.dataset is None:
            raise Unreadable
        return answer.dataset

    async def _generated(self, version: DocumentVersion) -> DocumentVersion | None:
        document = await self.store.session.get(Document, version.document_id)
        if document is None:
            return None
        versions = await self.store.versions(document)
        if version.printed_version is not None:
            return next((v for v in versions if v.number == version.printed_version), None)
        return next(
            (
                v
                for v in versions
                if v.origin == "generated"
                and v.revision_id == version.revision_id
                and v.number < version.number
            ),
            None,
        )

    async def dataset(self, version: DocumentVersion) -> dict[str, Any]:
        """The dataset of the printed copy of a scan (spec 003384).

        Raises:
            Unreadable: The platform has no dataset for the printed copy.
            Retry: The document service failed.
        """
        if version.origin == "uploaded" and version.number == 1:
            revision = await self.store.revision(version.revision_id)
            if revision is None or revision.kind != "form":
                raise Unreadable
            return self.store.empty_dataset(revision)
        source = await self._generated(version)
        if source is None:
            raise Unreadable
        return await self._read_dataset(source)

    async def _answer(self, version: DocumentVersion) -> ScanAnswer:
        dataset = await self.dataset(version)
        pdf = await self.store.pdf(version)
        if len(pdf) + len(json.dumps(dataset).encode()) > MAX_REQUEST_BYTES:
            raise Unreadable
        try:
            return await self.store.required_printer().client.scan(pdf, dataset)
        except DocumentServiceError as exc:
            raise _service_error(exc) from exc

    async def _store(self, version: DocumentVersion, found: Examined) -> None:
        storage = self.store.required_storage()
        try:
            for index, data in found.images.items():
                await storage.put(field_key(version.document_id, version.number, index), data, _PNG)
        except StorageError as exc:
            raise Retry from exc

    async def examine(self, version: DocumentVersion) -> str:
        """Examine one scan and set its state; return the new state (spec 003384)."""
        try:
            found = examined(await self._answer(version))
            await self._store(version, found)
        except Unreadable:
            return _finish(version, "unreadable", None)
        except (Retry, AppError):
            return _fail(version)
        return _finish(version, "done", found.fields)


def _apply(version: DocumentVersion, values: dict[str, Any]) -> None:
    for name, value in values.items():
        setattr(version, name, value)


def _finish(version: DocumentVersion, state: str, fields: list[dict[str, Any]] | None) -> str:
    _apply(version, {"scan_state": state, "scan_fields": fields})
    return state


def _fail(version: DocumentVersion) -> str:
    tries = (version.scan_tries or 0) + 1
    state = "failed" if tries >= MAX_TRIES else "pending"
    _apply(version, {"scan_tries": tries, "scan_state": state})
    return state
