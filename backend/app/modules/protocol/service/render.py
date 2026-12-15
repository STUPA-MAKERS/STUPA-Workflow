"""The render of the internal and the public PDF through the document service.

A finalize renders the two documents of the protocol, ``internal`` and ``public``
(spec 003352). Both renders run in one savepoint: if one fails, neither version stays
and the protocol stays a draft (spec 003357). The draft with a watermark is a view and
no document (spec 003337).
"""

from __future__ import annotations

from collections.abc import Sequence

from sqlalchemy import select

from app.modules.document_store.models import DocumentType
from app.modules.document_store.service import Content, DocumentStore, Element, Revision
from app.modules.files.storage import StorageError
from app.modules.meetings.models import Meeting
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.public import PublicSnapshot, apply_public_snapshot
from app.modules.protocol.service.dataset import DatasetOps
from app.modules.teams.members import meeting_team
from app.shared.errors import ServiceUnavailableError


class RenderOps(DatasetOps):
    """PDF render through the document service and storage as documents."""

    def _document_store(self) -> DocumentStore:
        return DocumentStore(
            self.session, storage=self.storage, printer=self.printer, settings=self._settings()
        )

    async def element(self, protocol: Protocol, variant: str | None) -> Element:
        """The element of a document of the protocol (spec 003303, 003324, 003325)."""
        type_id = await self.session.scalar(
            select(DocumentType.id).where(DocumentType.kind == "protocol")
        )
        meeting = await self.session.get(Meeting, protocol.meeting_id)
        gremium = await meeting_team(self.session, protocol.gremium_id)
        base = self._settings().public_base_url.rstrip("/")
        if type_id is None:  # pragma: no cover - the migration makes the type
            raise ServiceUnavailableError(
                "The protocol has no document type.", code="documents_not_configured"
            )
        return Element(
            kind="protocol",
            id=protocol.id,
            type_id=type_id,
            title=meeting.title if meeting is not None else None,
            correspondent=gremium.name if gremium is not None else None,
            uri=f"{base}/meetings/{protocol.meeting_id}",
            variant=variant,
        )

    def _builder(self, protocol: Protocol, *, public: bool, watermark: str | None = None):  # noqa: ANN202
        async def build(revision: Revision) -> Content:
            data = await self._protocol_data(
                protocol, public=public, watermark=watermark, revision=revision
            )
            return Content("minutes", data)

        return build

    async def _render_both(
        self, protocol: Protocol, *, mail_public: bool, compare: bool = True
    ) -> tuple[tuple[tuple[str, bytes], ...], bytes | None]:
        """Render the internal and the public document and store the public snapshot.

        Each PDF is a version of the document of its variant, which the store keeps
        itself, so the uploads after the commit are empty. Without the storage or the
        service, the finalize goes on without a PDF (demo or contract CI) and still stores
        the public snapshot for the public page.

        Returns:
            The uploads, and the PDF for the mail: the public one when a non-public
            item or a blackout mark exists, else the internal one.
        """
        snapshot = PublicSnapshot()
        if self.storage is None or self.printer is None:
            await self._build_document(protocol, public=True, snapshot=snapshot)
            apply_public_snapshot(protocol, snapshot, None)
            return (), None
        store = self._document_store()
        async with self.session.begin_nested():
            internal = await store.render_element(
                await self.element(protocol, "internal"),
                self._builder(protocol, public=False),
                None,
                compare=compare,
            )
            await self._build_document(protocol, public=True, snapshot=snapshot)
            public = await store.render_element(
                await self.element(protocol, "public"),
                self._builder(protocol, public=True),
                None,
                compare=compare,
            )
        for name, value in (
            ("pdf_storage_key", internal.version.storage_key),
            ("public_pdf_storage_key", public.version.storage_key),
        ):
            setattr(protocol, name, value)
        apply_public_snapshot(protocol, snapshot, public.pdf)
        return (), (public.pdf if mail_public else internal.pdf)

    async def _render_public(self, protocol: Protocol) -> bytes | None:
        """Render the public document of a final protocol (spec 003352), for the backfill."""
        if self.storage is None or self.printer is None:
            return None
        public = await self._document_store().render_element(
            await self.element(protocol, "public"), self._builder(protocol, public=True), None
        )
        protocol.public_pdf_storage_key = public.version.storage_key
        return public.pdf

    async def _render_pdf(
        self, protocol: Protocol, *, public: bool = False, watermark: str | None = None
    ) -> bytes | None:
        """Render the draft with a watermark as a view that is not stored (spec 003337).

        Returns:
            The PDF bytes, or `None` when the storage or the service is off.

        Raises:
            ValidationProblem: The service refused the dataset (422).
            ServiceUnavailableError: The service does not answer (503).
        """
        if self.storage is None or self.printer is None:
            return None
        return await self._document_store().view(
            await self.element(protocol, "public" if public else "internal"),
            self._builder(protocol, public=public, watermark=watermark),
        )

    async def _store(self, uploads: Sequence[tuple[str, bytes]]) -> None:
        """Upload the rendered PDFs to object storage AFTER a successful commit.

        Raises:
            ServiceUnavailableError: The storage failed for a short time (503).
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
