"""The feature Personal in the privacy export and in the erasure (spec 003634).

``staff_export`` collects the staff data of a person for the Auskunft workbook: the
employment with its value sets and start values, the time entries, the absences with
their kind and remark, the requests with their decisions, the months, the corrections
and the list of the documents.

``erase_staff`` keeps all of it: the employer must keep the records of the working time
for the time limit of (spec 003628). It ends an open employment, so the worker deletes
the data and then the employment at the time limit. ``staff_kept`` tells what stays.
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass
from datetime import date
from typing import Any
from uuid import UUID

from sqlalchemy import and_, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.document_store.models import (
    Document,
    DocumentVersion,
    format_document_number,
)
from app.modules.staff.models import (
    StaffAbsence,
    StaffAbsenceKind,
    StaffCorrection,
    StaffEmployment,
    StaffMonth,
    StaffStartValue,
    StaffTimeEntry,
    StaffValueSet,
)
from app.modules.staff.rows import put
from app.modules.staff.setup import stored_settings

#: The parts of the export, each a list of rows for one sheet of the workbook.
PARTS: tuple[str, ...] = (
    "employments",
    "value_sets",
    "start_values",
    "entries",
    "absences",
    "months",
    "corrections",
    "documents",
)


@dataclass(frozen=True, slots=True)
class StaffKept:
    """What an erasure keeps of the feature until the time limit.

    Attributes:
        employment_id: The id of the employment.
        last_year: The last year that the platform still keeps.
        deleted_on: The day from which the worker deletes that year and the employment.
        documents: Each document of the feature of the person: its number, its title
            and the count of its versions (spec 003358).
    """

    employment_id: UUID
    last_year: int
    deleted_on: date
    documents: Sequence[Mapping[str, Any]] = ()


async def staff_documents(
    session: AsyncSession, employment_ids: Sequence[UUID]
) -> list[dict[str, Any]]:
    """List the documents of the feature of the employments, the oldest first.

    Returns:
        One row per document with its number, its title and the count of its versions.
    """
    absences = select(StaffAbsence.id).where(StaffAbsence.employment_id.in_(employment_ids))
    months = select(StaffMonth.id).where(StaffMonth.employment_id.in_(employment_ids))
    rows = (
        await session.execute(
            select(Document, func.count(DocumentVersion.id))
            .outerjoin(DocumentVersion, DocumentVersion.document_id == Document.id)
            .where(
                or_(
                    and_(Document.from_kind == "staff_absence", Document.from_id.in_(absences)),
                    and_(Document.from_kind == "staff_month", Document.from_id.in_(months)),
                )
            )
            .group_by(Document.id)
            .order_by(Document.created_at, Document.id)
        )
    ).all()
    return [
        {
            "id": document.id,
            "number": format_document_number(document.number),
            "title": document.title or "",
            "versions": int(versions),
        }
        for document, versions in rows
    ]


async def staff_export(
    session: AsyncSession, principal_ids: Sequence[UUID]
) -> dict[str, list[dict[str, Any]]]:
    """Collect the staff data of the accounts, the oldest first in each part."""
    employments = (
        (
            await session.scalars(
                select(StaffEmployment)
                .where(StaffEmployment.principal_id.in_(principal_ids))
                .order_by(StaffEmployment.starts_on, StaffEmployment.id)
            )
        ).all()
        if principal_ids
        else []
    )
    ids = [row.id for row in employments]
    if not ids:
        return {part: [] for part in PARTS}
    value_sets = (
        await session.scalars(
            select(StaffValueSet)
            .where(StaffValueSet.employment_id.in_(ids))
            .order_by(StaffValueSet.valid_from)
        )
    ).all()
    start_values = (
        await session.scalars(
            select(StaffStartValue)
            .where(StaffStartValue.employment_id.in_(ids))
            .order_by(StaffStartValue.on_date)
        )
    ).all()
    entries = (
        await session.scalars(
            select(StaffTimeEntry)
            .where(StaffTimeEntry.employment_id.in_(ids))
            .order_by(StaffTimeEntry.begins_at, StaffTimeEntry.id)
        )
    ).all()
    absences = (
        await session.execute(
            select(StaffAbsence, StaffAbsenceKind.name)
            .join(StaffAbsenceKind, StaffAbsenceKind.id == StaffAbsence.kind_id)
            .where(StaffAbsence.employment_id.in_(ids))
            .order_by(StaffAbsence.first_day, StaffAbsence.id)
        )
    ).all()
    months = (
        await session.scalars(
            select(StaffMonth)
            .where(StaffMonth.employment_id.in_(ids))
            .order_by(StaffMonth.year, StaffMonth.month)
        )
    ).all()
    corrections = (
        await session.scalars(
            select(StaffCorrection)
            .where(StaffCorrection.employment_id.in_(ids))
            .order_by(StaffCorrection.on_date, StaffCorrection.created_at)
        )
    ).all()
    return {
        "employments": [{"startsOn": row.starts_on, "endsOn": row.ends_on} for row in employments],
        "value_sets": [
            {
                "validFrom": row.valid_from,
                "sollMinutes": list(row.soll_minutes),
                "vacationDays": row.vacation_days,
            }
            for row in value_sets
        ],
        "start_values": [
            {
                "onDate": row.on_date,
                "creditMinutes": row.credit_minutes,
                "vacationDays": row.vacation_days,
            }
            for row in start_values
        ],
        "entries": [
            {
                "day": row.day,
                "beginsAt": row.begins_at,
                "endsAt": row.ends_at,
                "breakMinutes": row.break_minutes,
                "remark": row.remark,
                "autoEnd": row.auto_end,
            }
            for row in entries
        ],
        "absences": [
            {
                "kind": kind,
                "firstDay": row.first_day,
                "lastDay": row.last_day,
                "firstHalf": row.first_half,
                "lastHalf": row.last_half,
                "remark": row.remark,
                "certificate": row.certificate,
                "state": row.state,
                "decidedAt": row.decided_at,
                "reason": row.reason,
                "createdAt": row.created_at,
            }
            for row, kind in absences
        ],
        "months": [
            {
                "year": row.year,
                "month": row.month,
                "state": row.state,
                "closedAt": row.closed_at,
                "signedAt": row.signed_at,
                "reason": row.reason,
            }
            for row in months
        ],
        "corrections": [
            {
                "onDate": row.on_date,
                "creditMinutes": row.credit_minutes,
                "vacationDays": row.vacation_days,
                "reason": row.reason,
                "createdAt": row.created_at,
            }
            for row in corrections
        ],
        "documents": await staff_documents(session, ids),
    }


async def erase_staff(session: AsyncSession, principal_id: UUID, *, today: date) -> None:
    """End the employment of an erased account, without a commit.

    No row of the feature goes: the worker deletes each year at the time limit and the
    ended employment after its last year (spec 003628).
    """
    row = await session.scalar(
        select(StaffEmployment).where(StaffEmployment.principal_id == principal_id)
    )
    if row is not None and (row.ends_on is None or row.ends_on > today):
        put(row, ends_on=max(today, row.starts_on))
        await session.flush()


async def staff_kept(session: AsyncSession, principal_id: UUID) -> StaffKept | None:
    """Tell what an erasure keeps of the feature: the employment and the last kept year.

    Returns:
        None for an account without an employment, or with an employment that is open.
    """
    row = await session.scalar(
        select(StaffEmployment).where(StaffEmployment.principal_id == principal_id)
    )
    if row is None or row.ends_on is None:
        return None
    retention = (await stored_settings(session)).retention_years
    return StaffKept(
        employment_id=row.id,
        last_year=row.ends_on.year,
        deleted_on=date(row.ends_on.year + retention + 1, 1, 1),
        documents=await staff_documents(session, [row.id]),
    )
