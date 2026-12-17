"""The documents of the feature Personal (spec 003612, 003621, 003623, 003624).

The feature has two document types: one for the request of an absence and one for the
month record. An approval and a sign-off only mark their row with ``document_pending``;
``make_pending`` then renders the marked rows. A route calls it after its commit and the
worker calls it again, so a decision stands when the document service does not answer.

Both documents are of the format ``form``. They name the persons and the times that the
platform stored and have no field for a signature by hand. The texts come from the UI
texts in the default language (spec 003633).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any, Final
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.document_store.models import Document, DocumentType
from app.modules.document_store.service import Content, DocumentStore, Element, Revision
from app.modules.site_config.features import Feature, feature_on
from app.modules.staff.access import APPROVE, MANAGE, uses_own
from app.modules.staff.export import COLUMNS, MonthSheet, month_sheet
from app.modules.staff.ledger import APPROVED
from app.modules.staff.models import StaffAbsence, StaffEmployment, StaffMonth
from app.modules.staff.rows import put
from app.modules.staff.service import StaffService
from app.modules.translations.service import TranslationService
from app.shared.errors import AppError

#: The kind of ``from`` of the document of a request and of a month record. They are no
#: link kinds (spec 003627).
REQUEST_FROM: Final = "staff_absence"
MONTH_FROM: Final = "staff_month"
STAFF_FROM: Final = frozenset({REQUEST_FROM, MONTH_FROM})
#: The kinds of the two document types (spec 003623).
REQUEST_TYPE: Final = "staff_request"
MONTH_TYPE: Final = "staff_month"
STAFF_TYPES: Final = (REQUEST_TYPE, MONTH_TYPE)
SIGNED_OFF: Final = "signed_off"
#: The header of a document has one line of at most 40 characters.
_TITLE: Final = 40
#: The most rows that one run renders.
BATCH: Final = 20


def clock(minutes: int) -> str:
    """Return minutes as ``h:mm`` with a sign."""
    sign = "-" if minutes < 0 else ""
    return f"{sign}{abs(minutes) // 60}:{abs(minutes) % 60:02d}"


def moment(value: datetime | None, zone: ZoneInfo) -> str:
    """Return a time as ``2026-06-10 14:05`` in the local zone."""
    return value.astimezone(zone).strftime("%Y-%m-%d %H:%M") if value is not None else ""


def _line(name: str | None, at: str) -> str:
    return ", ".join(part for part in (name or "", at) if part)


@dataclass(frozen=True, slots=True)
class RequestFacts:
    """What the document of a request names."""

    employee: str
    kind: str
    first_day: str
    last_day: str
    halves: Sequence[str]
    sender: str | None
    requested_at: str
    approver: str | None
    decided_at: str


def request_data(
    facts: RequestFacts, texts: Mapping[str, str], title: str | None
) -> dict[str, Any]:
    """``data`` of the document of an approved request (spec 003612)."""

    def text(key: str) -> str:
        return texts.get(f"staff.document.{key}", key)

    rows = [
        ("employee", facts.employee),
        ("kind", facts.kind),
        ("firstDay", facts.first_day),
        ("lastDay", facts.last_day),
        ("halfDays", ", ".join(facts.halves)),
    ]
    people = [
        ("requestedBy", _line(facts.sender or facts.employee, facts.requested_at)),
        ("approvedBy", _line(facts.approver, facts.decided_at)),
    ]
    return {
        "title": (title or text("requestTitle"))[:_TITLE],
        "sections": [
            {
                "kind": "fields",
                "title": text("request"),
                "fields": [{"label": text(k), "value": v} for k, v in rows if v],
            },
            {
                "kind": "fields",
                "title": text("signatures"),
                "fields": [{"label": text(k), "value": v} for k, v in people],
            },
        ],
    }


@dataclass(frozen=True, slots=True)
class MonthFacts:
    """What the month record names besides its days."""

    employee: str
    closed_by: str | None
    closed_at: str
    signed_by: str | None
    signed_at: str
    fixes: Sequence[Mapping[str, str]]


def month_data(
    sheet: MonthSheet, facts: MonthFacts, texts: Mapping[str, str], title: str | None
) -> dict[str, Any]:
    """``data`` of a month record: the days, the sums and two signature lines (spec 003624)."""

    def text(key: str) -> str:
        return texts.get(f"staff.document.{key}", key)

    def head(key: str) -> str:
        return texts.get(f"staff.document.column.{key}", key)

    ist = sum(row.ist for row in sheet.days)
    soll = sum(row.soll for row in sheet.days)
    sums = [
        ("ist", clock(ist)),
        ("soll", clock(soll)),
        ("difference", clock(ist - soll)),
        ("credit", clock(sheet.credit)),
        ("vacationLeft", str(sheet.vacation_left)),
    ]
    people = [
        ("closedBy", _line(facts.closed_by, facts.closed_at)),
        ("signedBy", _line(facts.signed_by, facts.signed_at)),
    ]
    return {
        "title": (title or text("monthTitle"))[:_TITLE],
        "sections": [
            {
                "kind": "fields",
                "title": text("month"),
                "fields": [
                    {"label": text("employee"), "value": facts.employee},
                    {"label": text("month"), "value": f"{sheet.month:02d}/{sheet.year}"},
                ],
            },
            {
                "kind": "table",
                "title": text("days"),
                "columns": [
                    {
                        "key": key,
                        "label": head(key),
                        **({} if key in ("date", "absence") else {"align": "right"}),
                    }
                    for key in COLUMNS
                ],
                "rows": [
                    {
                        "date": row.day.isoformat(),
                        "begin": row.begin,
                        "end": row.end,
                        "break": clock(row.break_minutes) if row.break_minutes else "",
                        "ist": clock(row.ist),
                        "soll": clock(row.soll),
                        "difference": clock(row.ist - row.soll),
                        "absence": row.absence,
                    }
                    for row in sheet.days
                ],
            },
            {
                "kind": "sums",
                "rows": [{"label": text(key), "value": value} for key, value in sums],
            },
            *(
                [
                    {
                        "kind": "fields",
                        "title": text("corrections"),
                        "fields": [
                            {
                                "label": _line(fix.get("by"), fix.get("at", "")),
                                "value": fix.get("reason", ""),
                            }
                            for fix in facts.fixes
                        ],
                    }
                ]
                if facts.fixes
                else []
            ),
            {
                "kind": "fields",
                "title": text("signatures"),
                "fields": [{"label": text(k), "value": v} for k, v in people],
            },
        ],
    }


def system_staff() -> Principal:
    """The reader of a document that the platform makes; no person stands behind it."""
    return Principal(sub="system:staff")


@dataclass(frozen=True, slots=True)
class StaffDocuments:
    """Render the documents of the feature in one session."""

    store: DocumentStore
    timezone: str

    @property
    def session(self) -> AsyncSession:
        """The session of the store."""
        return self.store.session

    @property
    def zone(self) -> ZoneInfo:
        """The local time zone."""
        return ZoneInfo(self.timezone)

    async def _name(self, principal_id: UUID | None) -> str | None:
        row = await self.session.get(PrincipalRow, principal_id) if principal_id else None
        return (row.display_name or row.email) if row is not None else None

    async def _type(self, kind: str) -> DocumentType | None:
        return await self.session.scalar(
            select(DocumentType).where(DocumentType.kind == kind, DocumentType.deleted_at.is_(None))
        )

    def _uri(self, view: str) -> str:
        return f"{self.store.settings.public_base_url.rstrip('/')}/staff?view={view}"

    async def _texts(self) -> dict[str, str]:
        return await TranslationService(self.session).default_texts("staff.")

    async def request(self, absence: StaffAbsence) -> bool:
        """Make the document of an approved request (spec 003612, 003623).

        Returns:
            True when the request has its document, or needs none: the request is no
            longer approved, or the assignment for the request is not set.
        """
        found = await self._type(REQUEST_TYPE)
        if absence.state != APPROVED or found is None or found.key is None:
            put(absence, document_pending=False)
            return True
        employment = await self.session.get(StaffEmployment, absence.employment_id)
        if employment is None:  # pragma: no cover - the absence goes with its employment
            return True
        staff = StaffService(
            self.session, system_staff(), now=datetime.now(UTC), timezone=self.timezone
        )
        ledger = await staff.ledger(employment)
        texts = await self._texts()
        half = texts.get("staff.export.halfDay", "")
        employee = await self._name(employment.principal_id) or ""
        facts = RequestFacts(
            employee=employee,
            kind=ledger.kinds[absence.kind_id].name,
            first_day=absence.first_day.isoformat(),
            last_day=absence.last_day.isoformat(),
            halves=[
                f"{day.isoformat()} ({half})"
                for day, is_half in (
                    (absence.first_day, absence.first_half),
                    (absence.last_day, absence.last_half),
                )
                if is_half
            ],
            sender=await self._name(absence.requested_by),
            requested_at=moment(absence.created_at, self.zone),
            approver=await self._name(absence.decided_by),
            decided_at=moment(absence.decided_at, self.zone),
        )

        async def build(revision: Revision) -> Content:
            return Content("form", request_data(facts, texts, revision.title))

        element = Element(
            kind=REQUEST_FROM,
            id=absence.id,
            type_id=found.id,
            title=f"{employee} {facts.first_day} - {facts.last_day}".strip(),
            correspondent=None,
            uri=self._uri("absences"),
        )
        rendered = await self.store.render_element(element, build, None)
        put(absence, document_id=rendered.document.id, document_pending=False)
        return True

    async def month(self, stored: StaffMonth) -> bool:
        """Make the record of a signed-off month, or its next version (spec 003621, 003624)."""
        found = await self._type(MONTH_TYPE)
        employment = await self.session.get(StaffEmployment, stored.employment_id)
        if stored.state != SIGNED_OFF or found is None or employment is None:
            put(stored, document_pending=False)
            return True
        staff = StaffService(
            self.session, system_staff(), now=datetime.now(UTC), timezone=self.timezone
        )
        ledger = await staff.ledger(employment)
        texts = await self._texts()
        sheet = month_sheet(
            ledger, stored.year, stored.month, zone=self.zone, whole=False, texts=texts
        )
        employee = await self._name(employment.principal_id) or ""
        facts = MonthFacts(
            employee=employee,
            closed_by=await self._name(stored.closed_by),
            closed_at=moment(stored.closed_at, self.zone),
            signed_by=await self._name(stored.signed_by),
            signed_at=moment(stored.signed_at, self.zone),
            fixes=[
                {**fix, "at": moment(datetime.fromisoformat(fix["at"]), self.zone)}
                for fix in stored.fixes
            ],
        )

        async def build(revision: Revision) -> Content:
            return Content("form", month_data(sheet, facts, texts, revision.title))

        element = Element(
            kind=MONTH_FROM,
            id=stored.id,
            type_id=found.id,
            title=f"{employee} {stored.month:02d}/{stored.year}".strip(),
            correspondent=None,
            uri=self._uri("months"),
        )
        rendered = await self.store.render_element(element, build, None)
        put(stored, document_id=rendered.document.id, document_pending=False)
        return True


async def make_pending(documents: StaffDocuments) -> int:
    """Render the marked requests and months, at most ``BATCH`` of each, without a commit.

    While the feature ``documents`` is off, the marks go and nothing renders
    (spec 003623). A row whose render fails keeps its mark for the next run.

    Returns:
        The number of the rows that lost their mark.
    """
    session = documents.session
    absences = (
        await session.scalars(
            select(StaffAbsence).where(StaffAbsence.document_pending.is_(True)).limit(BATCH)
        )
    ).all()
    months = (
        await session.scalars(
            select(StaffMonth).where(StaffMonth.document_pending.is_(True)).limit(BATCH)
        )
    ).all()
    if not await feature_on(session, Feature.DOCUMENTS):
        _ = [put(row, document_pending=False) for row in (*absences, *months)]
        await session.flush()
        return len(absences) + len(months)

    async def one(row: StaffAbsence | StaffMonth) -> bool:
        try:
            async with session.begin_nested():
                return await (
                    documents.request(row)
                    if isinstance(row, StaffAbsence)
                    else documents.month(row)
                )
        except AppError:
            return False

    done = [await one(row) for row in (*absences, *months)]
    await session.flush()
    return sum(done)


async def _employment_of(session: AsyncSession, document: Document) -> StaffEmployment | None:
    """The employment of the request or of the month of a document of the feature."""
    model = StaffAbsence if document.from_kind == REQUEST_FROM else StaffMonth
    return await session.scalar(
        select(StaffEmployment)
        .join(model, model.employment_id == StaffEmployment.id)
        .where(model.id == document.from_id)
    )


def is_staff_document(document: Document) -> bool:
    """Tell whether a document is a document of the feature (spec 003625)."""
    return document.from_kind in STAFF_FROM


async def reads_document(session: AsyncSession, principal: Principal, document: Document) -> bool:
    """Tell whether the caller reads a document of the feature (spec 003304, 003625).

    The employee reads the own document, and a holder of ``org.staff.manage`` or of
    ``org.staff.approve`` reads it as the request or the month (spec 003602). No
    permission of the documents opens it, and nobody reads it while the feature is off.
    """
    if not await feature_on(session, Feature.STAFF):
        return False
    employment = await _employment_of(session, document)
    if employment is None:
        return False
    own = uses_own(principal) and employment.principal_id == principal.account_id
    return own or principal.has(MANAGE) or principal.has(APPROVE)


async def manages_document(session: AsyncSession, principal: Principal, document: Document) -> bool:
    """Tell whether the caller changes a document of the feature (spec 003625).

    Only a holder of ``org.staff.manage`` does, and only for a different person.
    """
    if not principal.has(MANAGE) or not await feature_on(session, Feature.STAFF):
        return False
    employment = await _employment_of(session, document)
    return employment is not None and employment.principal_id != principal.account_id
