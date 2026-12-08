"""The render of the internal and the public PDF through the document service."""

from __future__ import annotations

from collections.abc import Sequence
from typing import Any

from sqlalchemy import select

from app.modules.document_store.models import Document, DocumentVersion
from app.modules.document_store.service import DocumentStore, NewDocument, Print
from app.modules.files.storage import StorageError
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.dataset import PROTOCOL_EDITION, PROTOCOL_TYPE
from app.modules.protocol.public import PublicSnapshot, apply_public_snapshot
from app.modules.protocol.service.dataset import DatasetOps
from app.shared.errors import ServiceUnavailableError


class RenderOps(DatasetOps):
    """PDF render through the document service and storage as documents."""

    async def _render_both(
        self, protocol: Protocol, *, mail_public: bool
    ) -> tuple[tuple[tuple[str, bytes], ...], bytes | None]:
        """Render the internal and the public PDF and store the public snapshot.

        Each PDF is a version of the document of its variant (spec 003315), which the
        render stores itself, so the uploads after the commit are empty.

        Returns:
            The uploads, and the PDF for the mail: the public one when a non-public
            item or a blackout mark exists, else the internal one.
        """
        internal_pdf = await self._render_pdf(protocol, public=False)
        snapshot = PublicSnapshot()
        await self._build_document(protocol, public=True, snapshot=snapshot)
        public_pdf = await self._render_pdf(protocol, public=True)
        apply_public_snapshot(protocol, snapshot, public_pdf)
        return (), (public_pdf if mail_public else internal_pdf)

    async def _render_internal(
        self, protocol: Protocol
    ) -> tuple[tuple[tuple[str, bytes], ...], bytes | None]:
        """Render the internal PDF only, which the mail then carries."""
        return (), await self._render_pdf(protocol)

    async def _render_pdf(
        self,
        protocol: Protocol,
        *,
        public: bool = False,
        watermark: str | None = None,
    ) -> bytes | None:
        """Render one variant through the document service and return the PDF bytes.

        The dataset is of type VS-GRE-PRO-01 (spec 003315). `watermark` puts a text across
        every page (the draft that goes to the members, spec 000925); such a render is no
        document and sets no key column. Every other render adds a version to the
        document of the protocol and its variant, ``internal`` or ``public``, and makes
        that document on the first render. The key column of the variant then names the
        stored PDF of that version.

        Storage and the service are the on/off switch: without them, finalize continues
        without a PDF (demo or contract CI).

        Returns:
            The PDF bytes, or `None` when storage or the service is off.

        Raises:
            ValidationProblem: The service refused the dataset (422).
            ServiceUnavailableError: The service does not answer (503). The draft survives.
        """
        if self.storage is None or self.printer is None:
            return None
        data = await self._protocol_data(protocol, public=public, watermark=watermark)
        if watermark:
            base = self._settings().public_base_url.rstrip("/")
            printed = await self.printer.print(
                Print(
                    uri=f"{base}/meetings/{protocol.meeting_id}",
                    doc_type=PROTOCOL_TYPE,
                    edition=PROTOCOL_EDITION,
                    data=data,
                )
            )
            return printed.pdf
        store = DocumentStore(
            self.session,
            storage=self.storage,
            client=self.printer.client,
            settings=self.printer.settings,
            link_kinds=("protocol",),
        )
        variant = "public" if public else "internal"
        found = await self.session.scalar(
            select(Document).where(
                Document.from_kind == "protocol",
                Document.from_id == protocol.id,
                Document.variant == variant,
            )
        )
        version, pdf = (
            await store.render_again(found, data, None)
            if found is not None
            else await self._first_version(store, protocol, data, variant)
        )
        if public:
            protocol.public_pdf_storage_key = version.storage_key
        else:
            protocol.pdf_storage_key = version.storage_key
        return pdf

    async def _first_version(
        self, store: DocumentStore, protocol: Protocol, data: dict[str, Any], variant: str
    ) -> tuple[DocumentVersion, bytes]:
        """Make the document of a variant and return its first version and PDF."""
        document, pdf = await store.make_pdf(
            NewDocument(
                doc_type=PROTOCOL_TYPE,
                edition=PROTOCOL_EDITION,
                data=data,
                source=("protocol", protocol.id),
                variant=variant,
            ),
            None,
        )
        return await store.version(document), pdf

    async def _store(self, uploads: Sequence[tuple[str, bytes]]) -> None:
        """Upload the rendered PDFs to object storage AFTER a successful commit.

        The MinIO object appears only now, so a failed commit leaves no orphaned
        object. With storage off, `uploads` is empty because `_render_pdf` returned
        `None`.

        The 503 message does not name the storage path.

        Raises:
            ServiceUnavailableError: The storage failed for a short time (503). The
                protocol is already committed as `final`. A repeated `finalize` is a
                no-op through the `status=='final'` idempotency.
        """
        if self.storage is None:
            return
        try:
            for key, pdf in uploads:
                await self.storage.put(key, pdf, "application/pdf")
        except StorageError as exc:
            raise ServiceUnavailableError("Protocol rendering temporarily unavailable.") from exc

    async def _stored_pdf(self, key: str) -> bytes | None:
        """Read a stored PDF to learn its size, or `None` without storage or on an error."""
        if self.storage is None:
            return None
        try:
            return await self.storage.get(key)
        except StorageError:
            return None
