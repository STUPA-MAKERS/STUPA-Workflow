"""The approved absences for the Kalender (spec 003626).

The Kalender shows an absence only as absent: the name of the employee and the span,
never the kind or the remark. A holder of ``org.staff.absence.view``, of
``org.staff.approve`` or of ``org.staff.manage`` reads the absences of each employee,
an employee reads the own ones, and each other person reads none.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.staff.access import APPROVE, MANAGE, VIEW, uses_own
from app.modules.staff.ledger import APPROVED
from app.modules.staff.models import StaffAbsence, StaffEmployment


@dataclass(frozen=True, slots=True)
class Absent:
    """One approved absence as the Kalender shows it.

    Attributes:
        id: The id of the absence.
        name: The name of the employee.
        first_day: The first day.
        last_day: The last day.
        mine: The absence is the own one.
    """

    id: UUID
    name: str
    first_day: date
    last_day: date
    mine: bool


async def absences_between(
    session: AsyncSession, principal: Principal, *, start: date, end: date, only_mine: bool
) -> list[Absent]:
    """Return the approved absences with a day in the span that the caller reads."""
    wide = any(principal.has(key) for key in (VIEW, APPROVE, MANAGE)) and not only_mine
    own = principal.account_id if uses_own(principal) else None
    if not wide and own is None:
        return []
    scope = () if wide else (StaffEmployment.principal_id == own,)
    rows = (
        await session.execute(
            select(StaffAbsence, StaffEmployment.principal_id, PrincipalRow)
            .join(StaffEmployment, StaffEmployment.id == StaffAbsence.employment_id)
            .join(PrincipalRow, PrincipalRow.id == StaffEmployment.principal_id)
            .where(
                StaffAbsence.state == APPROVED,
                StaffAbsence.first_day <= end,
                StaffAbsence.last_day >= start,
                *scope,
            )
            .order_by(StaffAbsence.first_day, StaffAbsence.id)
        )
    ).all()
    return [
        Absent(
            id=absence.id,
            name=person.display_name or person.email or "",
            first_day=absence.first_day,
            last_day=absence.last_day,
            mine=own is not None and account == own,
        )
        for absence, account, person in rows
    ]
