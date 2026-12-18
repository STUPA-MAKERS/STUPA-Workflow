"""Render the document of an element without a request (spec 003335, 003362).

The rerender job (spec 003362) makes the document of an element as its action does:
the Antrag as a reader who sees each field, the two documents of a protocol and the
document of a plan version. Such a version names no
person (spec 003309). An element that does not exist renders nothing.
"""

from __future__ import annotations

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from zoneinfo import ZoneInfo

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.applications.access import Access
from app.modules.applications.service import ApplicationsService
from app.modules.auth.principal import Principal
from app.modules.budget.plan_document import plan_version_pdf
from app.modules.document_store.models import Document
from app.modules.document_store.service import DocumentStore, Printer
from app.modules.documents.service import ApplicationPdfService
from app.modules.files.storage import ObjectStorage
from app.modules.meetings.protocol_models import Protocol
from app.modules.protocol.service import ProtocolService
from app.modules.staff.documents import REQUEST_FROM, StaffDocuments
from app.modules.staff.models import StaffAbsence, StaffMonth
from app.settings import Settings
from app.shared.errors import NotFoundError
from app.shared.permissions import PERMISSION_CATALOGUE


def system_reader() -> Principal:
    """The reader of a document that the platform makes: it reads each field.

    No person stands behind this principal. The document of an element holds its whole
    content (spec 003304), so the reader hides no field. It holds each permission of the
    catalogue as a root role does, so a team permission acts in every team (spec 003538).
    """
    return Principal(sub="system:documents", roles=["admin"], permissions=set(PERMISSION_CATALOGUE))


@dataclass(frozen=True, slots=True)
class ElementRenderer:
    """Render the documents of elements in one session of the worker."""

    session: AsyncSession
    storage: ObjectStorage | None
    printer: Printer | None
    settings: Settings

    def _store(self) -> DocumentStore:
        return DocumentStore(
            self.session, storage=self.storage, printer=self.printer, settings=self.settings
        )

    def _today(self) -> datetime:
        return datetime.now(UTC).astimezone(ZoneInfo(self.settings.local_timezone))

    async def application(self, application_id: uuid.UUID, *, compare: bool = True) -> bool:
        """Render the document of an Antrag; False when the Antrag does not exist."""
        store = self._store()
        pdfs = ApplicationPdfService(
            store.session, storage=self.storage, printer=self.printer, settings=self.settings
        )
        access = Access(application_id=application_id, principal=system_reader(), applicant=None)
        try:
            doc = await pdfs.reader_doc(ApplicationsService(store.session), access)
        except NotFoundError:
            return False
        await store.render_element(
            await pdfs.element(doc, application_id), pdfs.builder(doc), None, compare=compare
        )
        return True

    async def protocol(self, protocol_id: uuid.UUID, *, compare: bool = True) -> bool:
        """Render both documents of a final protocol; False when it is no final protocol.

        The render changes no state of the protocol and sends no mail (spec 003362).
        """
        store = self._store()
        protocol = await store.session.get(Protocol, protocol_id)
        if protocol is None or protocol.status != "final":
            return False
        service = ProtocolService(
            store.session, storage=self.storage, printer=self.printer, settings=self.settings
        )
        await service._render_both(protocol, mail_public=False, compare=compare)
        return True

    async def plan_version(self, version_id: uuid.UUID, *, compare: bool = True) -> bool:
        """Render the document of a plan version; False when the version does not exist."""
        try:
            await plan_version_pdf(
                self._store(), version_id, None, today=self._today().date(), compare=compare
            )
        except NotFoundError:
            return False
        return True

    async def staff(self, kind: str, element_id: uuid.UUID) -> bool:
        """Render a document of the feature Personal again; False when its row is gone."""
        documents = StaffDocuments(self._store(), self.settings.local_timezone)
        if kind == REQUEST_FROM:
            absence = await self.session.get(StaffAbsence, element_id)
            return absence is not None and await documents.request(absence)
        month = await self.session.get(StaffMonth, element_id)
        return month is not None and await documents.month(month)

    async def render(self, kind: str, element_id: uuid.UUID, *, compare: bool = True) -> bool:
        """Render the documents of an element of a kind; False when it does not exist."""
        match kind:
            case "application":
                return await self.application(element_id, compare=compare)
            case "protocol":
                return await self.protocol(element_id, compare=compare)
            case "plan_version":
                return await self.plan_version(element_id, compare=compare)
            case "staff_absence" | "staff_month":
                return await self.staff(kind, element_id)
            case _:
                return False


async def marked(session: AsyncSession, limit: int) -> list[tuple[str, uuid.UUID]]:
    """The elements of the documents with the mark ``rerender``, at most ``limit``."""
    rows = await session.execute(
        select(Document.from_kind, Document.from_id)
        .where(Document.rerender.is_(True), Document.from_kind.is_not(None))
        .distinct()
        .limit(limit)
    )
    return [(kind, element_id) for kind, element_id in rows.tuples() if kind and element_id]


async def unmark(session: AsyncSession, kind: str, element_id: uuid.UUID) -> None:
    """Remove the mark of the documents of an element that does not exist (spec 003362)."""
    await session.execute(
        update(Document)
        .where(Document.from_kind == kind, Document.from_id == element_id)
        .values(rerender=False)
    )
