"""The employments, the time entries, the clock and the months.

The rules are (spec 003604, 003605, 003606, 003619, 003620, 003621).

Every method first settles who the caller is (:meth:`StaffService.actor`). A caller
without an employment and without a key of the feature gets 404, as does a read of a row
that the caller must not see (spec 003601, 003602). The absences and the requests are in
``absences.py``, which builds on this service.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime, timedelta
from decimal import Decimal
from typing import Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import exists, func, select
from sqlalchemy.exc import IntegrityError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.auth.models import Principal as PrincipalRow
from app.modules.auth.principal import Principal
from app.modules.notifications.texts.staff import (
    MONTH_CLOSED_KEY,
    MONTH_CORRECTED_KEY,
    MONTH_RETURNED_KEY,
    MONTH_SIGNED_OFF_KEY,
)
from app.modules.staff import rules
from app.modules.staff.access import APPROVE, Actor, not_found, own_decision, uses_own
from app.modules.staff.ledger import APPROVED, REQUESTED, Ledger, load, month_span
from app.modules.staff.mails import StaffMail
from app.modules.staff.models import (
    StaffAbsence,
    StaffCorrection,
    StaffEmployment,
    StaffEntitlement,
    StaffMonth,
    StaffSettings,
    StaffStartValue,
    StaffTimeEntry,
    StaffValueSet,
)
from app.modules.staff.rows import put
from app.modules.staff.schemas import (
    BalancesOut,
    CorrectionIn,
    CorrectionOut,
    DayAbsenceOut,
    DayOut,
    EmploymentCreate,
    EmploymentDetailOut,
    EmploymentOut,
    EmploymentUpdate,
    EntitlementOut,
    EntryIn,
    EntryOut,
    MeOut,
    MonthOut,
    MonthRowOut,
    PersonOut,
    StartValueIn,
    StartValueOut,
    VacationOut,
    ValueSetIn,
    ValueSetOut,
)
from app.modules.staff.setup import stored_settings
from app.modules.teams.holders import permission_holder_ids
from app.shared.errors import ConflictError, FieldError, ForbiddenError, ValidationProblem
from app.shared.search import escape_like

OPEN = "open"
CLOSED = "closed"
SIGNED_OFF = "signed_off"
TARGET = "staff_employment"


def _invalid(field: str, msg: str) -> ValidationProblem:
    return ValidationProblem("Invalid data.", errors=[FieldError(field=field, msg=msg)])


def _reason_needed() -> ValidationProblem:
    return _invalid("reason", "a change of a closed month needs a reason")


def limits_of(settings: StaffSettings) -> rules.Limits:
    """Return the limits of the marks from the settings (spec 003609)."""
    return rules.Limits(
        settings.first_work,
        settings.first_break,
        settings.second_work,
        settings.second_break,
        settings.day_work,
    )


def month_row_out(ledger: Ledger, name: str, year: int, month: int, state: str) -> MonthRowOut:
    """Return one month of an employment with its state and sums, for a list."""
    sums = ledger.days(*month_span(year, month))
    return MonthRowOut(
        employment_id=ledger.row.id,
        name=name,
        year=year,
        month=month,
        state=state,  # type: ignore[arg-type]
        soll=sum(d.soll for d in sums),
        ist=sum(d.ist for d in sums),
        difference=sum(d.difference for d in sums),
    )


@dataclass(frozen=True, slots=True)
class StaffService:
    """The staff data of the caller and, with a key, of the other employees.

    Attributes:
        session: The database session. The service flushes; the router commits.
        principal: The caller.
        now: The current time, aware.
        timezone: The setting ``local_timezone``; it decides the day (spec 003605).
    """

    session: AsyncSession
    principal: Principal
    now: datetime
    timezone: str
    _cache: dict[str, Any] = field(default_factory=dict)
    outbox: list[StaffMail] = field(default_factory=list)

    @property
    def zone(self) -> ZoneInfo:
        """Return the local time zone."""
        return ZoneInfo(self.timezone)

    @property
    def today(self) -> date:
        """Return the current day in the local time zone."""
        return self.now.astimezone(self.zone).date()

    # ------------------------------------------------------------------ who

    async def actor(self) -> Actor:
        """Return the caller with the own employment.

        Raises:
            NotFoundError: The caller has no employment and no key of the feature.
        """
        if "actor" not in self._cache:
            own = (
                await self.session.scalar(
                    select(StaffEmployment).where(
                        StaffEmployment.principal_id == self.principal.account_id
                    )
                )
                if self.principal.account_id is not None and uses_own(self.principal)
                else None
            )
            self._cache["actor"] = Actor(self.principal, own)
        actor: Actor = self._cache["actor"]
        if not actor.inside():
            raise not_found()
        return actor

    async def settings(self) -> StaffSettings:
        """Return the one row of the settings; the first read makes it."""
        if "settings" not in self._cache:
            self._cache["settings"] = await stored_settings(self.session)
        row: StaffSettings = self._cache["settings"]
        return row

    async def ledger(self, employment: StaffEmployment) -> Ledger:
        """Return the sums of an employment."""
        return await load(self.session, employment, limits_of(await self.settings()))

    async def audit(
        self, action: AuditAction, employment: StaffEmployment, op: str, **data: object
    ) -> None:
        """Record a step on an employment in the audit log (spec 003629)."""
        await audit_record(
            self.session,
            actor=self.principal.sub,
            action=action,
            target_type=TARGET,
            target_id=str(employment.id),
            data={"op": op, **data},
        )

    async def _get(self, employment_id: UUID) -> StaffEmployment:
        row = await self.session.get(StaffEmployment, employment_id)
        if row is None:
            raise not_found()
        return row

    async def own_or_managed(self, employment_id: UUID) -> tuple[Actor, StaffEmployment]:
        """Return an employment that the caller owns or manages, else 404."""
        actor = await self.actor()
        row = await self._get(employment_id)
        if not (actor.owns(row) or actor.manages):
            raise not_found()
        return actor, row

    async def managed(self, employment_id: UUID) -> tuple[Actor, StaffEmployment]:
        """Return an employment for a holder of the staff data, else 404."""
        actor = await self.actor()
        if not actor.manages:
            raise not_found()
        return actor, await self._get(employment_id)

    async def has_other_approver(self, employment: StaffEmployment) -> bool:
        """Tell whether an active person besides the employee can decide (spec 003603)."""
        holders = await permission_holder_ids(self.session, APPROVE)
        return bool(holders - {employment.principal_id})

    # ---------------------------------------------------------- employments

    async def _names(self, ids: Sequence[UUID]) -> dict[UUID, tuple[str, bool]]:
        rows = await self.session.execute(
            select(
                PrincipalRow.id, PrincipalRow.display_name, PrincipalRow.email, PrincipalRow.active
            ).where(PrincipalRow.id.in_(ids))
        )
        return {i: (name or email or "", active) for i, name, email, active in rows}

    async def name_of(self, principal_id: UUID | None) -> str | None:
        """Return the display name of an account."""
        if principal_id is None:
            return None
        return (await self._names([principal_id])).get(principal_id, ("", False))[0]

    def _out(self, row: StaffEmployment, names: dict[UUID, tuple[str, bool]]) -> EmploymentOut:
        name, active = names.get(row.principal_id, ("", False))
        return EmploymentOut(
            id=row.id,
            principal_id=row.principal_id,
            name=name,
            active=active,
            starts_on=row.starts_on,
            ends_on=row.ends_on,
        )

    async def me(self) -> MeOut:
        """Say what the caller can use."""
        actor = await self.actor()
        own = actor.employment
        out = self._out(own, await self._names([own.principal_id])) if own else None
        since = (
            await self.session.scalar(
                select(StaffTimeEntry.begins_at).where(
                    StaffTimeEntry.employment_id == own.id, StaffTimeEntry.ends_at.is_(None)
                )
            )
            if own
            else None
        )
        return MeOut(
            employment=out,
            approves=actor.approves,
            manages=actor.manages,
            views=actor.views,
            clocked_in_since=since,
        )

    async def employments(self) -> list[EmploymentOut]:
        """List the employments that the caller chooses from (spec 003643).

        A holder of the staff data gets every employment. An approver who is no such
        holder gets the employments that did not end: the name is part of each request
        and month that the approver reads (spec 003602).
        """
        actor = await self.actor()
        if not (actor.manages or actor.approves):
            raise not_found()
        today = self.today
        rows = [
            row
            for row in (await self.session.scalars(select(StaffEmployment))).all()
            if actor.manages or row.ends_on is None or row.ends_on >= today
        ]
        names = await self._names([r.principal_id for r in rows])
        return sorted((self._out(r, names) for r in rows), key=lambda e: e.name.casefold())

    async def people(self, q: str, limit: int = 10) -> list[PersonOut]:
        """Search the active accounts without an employment by name (spec 003604).

        A holder of the staff data picks the account of a new employment here. The search
        needs two characters and answers the name only, never the e-mail address.
        """
        actor = await self.actor()
        if not actor.manages:
            raise not_found()
        term = q.strip()
        if len(term) < 2:
            return []
        taken = select(StaffEmployment.principal_id)
        rows = (
            await self.session.execute(
                select(PrincipalRow.id, PrincipalRow.display_name)
                .where(
                    PrincipalRow.active.is_(True),
                    PrincipalRow.merged_into.is_(None),
                    PrincipalRow.id.not_in(taken),
                    PrincipalRow.display_name.ilike(f"%{escape_like(term)}%", escape="\\"),
                )
                .order_by(PrincipalRow.display_name, PrincipalRow.id)
                .limit(limit)
            )
        ).all()
        return [PersonOut(id=row.id, name=row.display_name or "") for row in rows]

    async def balances(self, ledger: Ledger, day: date) -> BalancesOut:
        """Return the time credit at the end of ``day`` and the vacation of its year.

        The remaining vacation counts each approved absence of the year, also a later
        one, so it is what the employee can still plan (spec 003616).
        """
        vacation = ledger.vacation(day.year)
        return BalancesOut(
            on_date=day,
            credit_minutes=ledger.credit(day),
            vacation=VacationOut(
                year=day.year,
                carry_over=vacation.carry_over,
                carry_over_left=vacation.carry_over_left,
                entitlement=vacation.entitlement,
                used=vacation.used,
                corrections=vacation.corrections,
                remaining=vacation.remaining,
                proposal=vacation.proposal,
            ),
        )

    async def detail(self, employment_id: UUID) -> EmploymentDetailOut:
        """Return an employment with its value sets, start values and corrections."""
        _, row = await self.own_or_managed(employment_id)
        return await self._detail(row)

    async def _detail(self, row: StaffEmployment) -> EmploymentDetailOut:
        await self.session.flush()
        ledger = await self.ledger(row)
        base = self._out(row, await self._names([row.principal_id]))
        sets = (
            await self.session.scalars(
                select(StaffValueSet)
                .where(StaffValueSet.employment_id == row.id)
                .order_by(StaffValueSet.valid_from)
            )
        ).all()
        return EmploymentDetailOut(
            **base.model_dump(),
            value_sets=[
                ValueSetOut(
                    id=v.id,
                    valid_from=v.valid_from,
                    soll_minutes=list(v.soll_minutes),
                    vacation_days=v.vacation_days,
                )
                for v in sets
            ],
            start_values=[
                StartValueOut(
                    id=s.id,
                    on_date=s.on_date,
                    credit_minutes=s.credit_minutes,
                    vacation_days=s.vacation_days,
                )
                for s in sorted(ledger.starts, key=lambda s: s.on_date)
            ],
            corrections=[
                CorrectionOut(
                    id=c.id,
                    on_date=c.on_date,
                    credit_minutes=c.credit_minutes,
                    vacation_days=c.vacation_days,
                    reason=c.reason,
                )
                for c in sorted(ledger.corrections, key=lambda c: c.on_date)
            ],
            entitlements=[
                EntitlementOut(year=year, days=days, proposal=proposal)
                for year, (days, proposal) in (
                    (year, ledger.entitlement(year))
                    for year in range(
                        row.starts_on.year,
                        min(row.ends_on.year, self.today.year) + 1
                        if row.ends_on
                        else self.today.year + 1,
                    )
                )
            ],
            balances=await self.balances(ledger, self.today),
        )

    async def create_employment(self, body: EmploymentCreate) -> EmploymentDetailOut:
        """Make an employment for an active account (spec 003604).

        Raises:
            ConflictError: The account already has an employment (``staff_employment_exists``).
            ValidationProblem: The account does not exist or is not active.
        """
        actor = await self.actor()
        if not actor.manages:
            raise not_found()
        account = await self.session.get(PrincipalRow, body.principal_id)
        if account is None or not account.active or account.merged_into is not None:
            raise _invalid("principalId", "not an active account")
        taken = await self.session.scalar(
            select(exists().where(StaffEmployment.principal_id == body.principal_id))
        )
        if taken:
            raise ConflictError(
                "This account already has an employment.", code="staff_employment_exists"
            )
        row = StaffEmployment(
            principal_id=body.principal_id, starts_on=body.starts_on, ends_on=body.ends_on
        )
        self.session.add(row)
        await self.session.flush()
        self.session.add(self._value_set(row, body.values))
        await self.audit(AuditAction.STAFF_EMPLOYMENT, row, "create")
        return await self._detail(row)

    @staticmethod
    def _value_set(row: StaffEmployment, body: ValueSetIn) -> StaffValueSet:
        return StaffValueSet(
            employment_id=row.id,
            valid_from=body.valid_from,
            soll_minutes=list(body.soll_minutes),
            vacation_days=body.vacation_days,
        )

    async def update_employment(
        self, employment_id: UUID, body: EmploymentUpdate
    ) -> EmploymentDetailOut:
        """Change the start and the end of an employment."""
        _, row = await self.managed(employment_id)
        put(row, starts_on=body.starts_on, ends_on=body.ends_on)
        await self.audit(AuditAction.STAFF_EMPLOYMENT, row, "update")
        return await self._detail(row)

    async def delete_employment(self, employment_id: UUID) -> None:
        """Delete an employment without data (spec 003604).

        Raises:
            ConflictError: The employment has an entry, an absence or a month
                (``staff_employment_in_use``).
        """
        _, row = await self.managed(employment_id)
        for model in (StaffTimeEntry, StaffAbsence, StaffMonth):
            if await self.session.scalar(select(exists().where(model.employment_id == row.id))):
                raise ConflictError(
                    "The employment has data. End it instead.", code="staff_employment_in_use"
                )
        await self.audit(AuditAction.STAFF_EMPLOYMENT, row, "delete")
        await self.session.delete(row)

    async def put_value_set(self, employment_id: UUID, body: ValueSetIn) -> EmploymentDetailOut:
        """Add a value set, or replace the one with the same date (spec 003604)."""
        _, row = await self.managed(employment_id)
        old = await self.session.scalar(
            select(StaffValueSet).where(
                StaffValueSet.employment_id == row.id, StaffValueSet.valid_from == body.valid_from
            )
        )
        if old is None:
            self.session.add(self._value_set(row, body))
        else:
            put(old, soll_minutes=list(body.soll_minutes), vacation_days=body.vacation_days)
        await self.audit(
            AuditAction.STAFF_EMPLOYMENT, row, "value_set", validFrom=body.valid_from.isoformat()
        )
        return await self._detail(row)

    async def delete_value_set(
        self, employment_id: UUID, value_set_id: UUID
    ) -> EmploymentDetailOut:
        """Delete a value set; the last one stays (409 ``staff_last_value_set``)."""
        _, row = await self.managed(employment_id)
        sets = (
            await self.session.scalars(
                select(StaffValueSet).where(StaffValueSet.employment_id == row.id)
            )
        ).all()
        found = next((v for v in sets if v.id == value_set_id), None)
        if found is None:
            raise not_found()
        if len(sets) == 1:
            raise ConflictError("An employment keeps one value set.", code="staff_last_value_set")
        await self.session.delete(found)
        await self.audit(AuditAction.STAFF_EMPLOYMENT, row, "value_set_delete")
        return await self._detail(row)

    async def put_start_value(self, employment_id: UUID, body: StartValueIn) -> EmploymentDetailOut:
        """Set the start values of a date (spec 003618).

        Raises:
            ConflictError: The date is in a closed or signed-off month (``staff_month_locked``).
        """
        _, row = await self.managed(employment_id)
        if await self.month_state(row, body.on_date.year, body.on_date.month) != OPEN:
            raise self._locked()
        old = await self.session.scalar(
            select(StaffStartValue).where(
                StaffStartValue.employment_id == row.id, StaffStartValue.on_date == body.on_date
            )
        )
        if old is None:
            self.session.add(
                StaffStartValue(
                    employment_id=row.id,
                    on_date=body.on_date,
                    credit_minutes=body.credit_minutes,
                    vacation_days=body.vacation_days,
                )
            )
        else:
            put(old, credit_minutes=body.credit_minutes, vacation_days=body.vacation_days)
        await self.audit(
            AuditAction.STAFF_BALANCE, row, "start_value", onDate=body.on_date.isoformat()
        )
        return await self._detail(row)

    async def delete_start_value(self, employment_id: UUID, start_id: UUID) -> EmploymentDetailOut:
        """Delete start values."""
        _, row = await self.managed(employment_id)
        found = await self.session.get(StaffStartValue, start_id)
        if found is None or found.employment_id != row.id:
            raise not_found()
        await self.session.delete(found)
        await self.audit(AuditAction.STAFF_BALANCE, row, "start_value_delete")
        return await self._detail(row)

    async def add_correction(self, employment_id: UUID, body: CorrectionIn) -> EmploymentDetailOut:
        """Book a correction of a balance of a different person (spec 003616, 003603)."""
        actor, row = await self.managed(employment_id)
        if actor.is_person_of(row):
            raise own_decision()
        self.session.add(
            StaffCorrection(
                employment_id=row.id,
                on_date=body.on_date,
                credit_minutes=body.credit_minutes,
                vacation_days=body.vacation_days,
                reason=body.reason.strip(),
                created_by=actor.account,
            )
        )
        await self.audit(
            AuditAction.STAFF_BALANCE, row, "correction", onDate=body.on_date.isoformat()
        )
        return await self._detail(row)

    async def confirm_entitlement(
        self, employment_id: UUID, year: int, days: Decimal
    ) -> EmploymentDetailOut:
        """Confirm or change the entitlement of a partial year (spec 003617)."""
        _, row = await self.managed(employment_id)
        old = await self.session.scalar(
            select(StaffEntitlement).where(
                StaffEntitlement.employment_id == row.id, StaffEntitlement.year == year
            )
        )
        if old is None:
            self.session.add(StaffEntitlement(employment_id=row.id, year=year, days=days))
        else:
            put(old, days=days)
        await self.audit(AuditAction.STAFF_EMPLOYMENT, row, "entitlement", year=year)
        return await self._detail(row)

    # --------------------------------------------------------------- months

    @staticmethod
    def _locked() -> ConflictError:
        return ConflictError("The month is closed.", code="staff_month_locked")

    async def month_row(self, row: StaffEmployment, year: int, month: int) -> StaffMonth | None:
        """Return the stored row of a month, if there is one."""
        return await self.session.scalar(
            select(StaffMonth).where(
                StaffMonth.employment_id == row.id,
                StaffMonth.year == year,
                StaffMonth.month == month,
            )
        )

    async def month_state(self, row: StaffEmployment, year: int, month: int) -> str:
        """Return the state of a month; a month without a row is open."""
        found = await self.month_row(row, year, month)
        return found.state if found else OPEN

    async def writable(
        self, actor: Actor, row: StaffEmployment, days: Sequence[date], reason: str | None
    ) -> bool:
        """Check a change of entries or absences on ``days`` (spec 003619, 003621).

        Returns:
            True when the change is a correction of a closed or signed-off month.

        Raises:
            ConflictError: The employee changes a closed month (``staff_month_locked``).
            ForbiddenError: The own closed month (``own_staff_decision``).
            ValidationProblem: A correction without a reason.
        """
        months = {(d.year, d.month) for d in days}
        states = [await self.month_state(row, y, m) for y, m in months]
        if all(s == OPEN for s in states):
            return False
        if not actor.manages:
            raise self._locked()
        if actor.is_person_of(row):
            raise own_decision()
        if not reason:
            raise _reason_needed()
        return True

    # -------------------------------------------------------------- entries

    def _day_of(self, moment: datetime) -> date:
        return moment.astimezone(self.zone).date()

    async def _entry(self, entry_id: UUID) -> tuple[Actor, StaffEmployment, StaffTimeEntry]:
        entry = await self.session.get(StaffTimeEntry, entry_id)
        if entry is None:
            raise not_found()
        actor, row = await self.own_or_managed(entry.employment_id)
        return actor, row, entry

    def _check_entry(self, row: StaffEmployment, body: EntryIn) -> date:
        if body.begins_at.tzinfo is None or (body.ends_at and body.ends_at.tzinfo is None):
            raise _invalid("beginsAt", "a time needs a time zone")
        day = self._day_of(body.begins_at)
        if day < row.starts_on or (row.ends_on is not None and day > row.ends_on):
            raise _invalid("beginsAt", "the day is outside the employment")
        if body.ends_at is not None:
            length = body.ends_at - body.begins_at
            if length <= timedelta(0) or length > timedelta(hours=24):
                raise _invalid("endsAt", "the end is after the begin and at most 24 hours later")
            if body.break_minutes * 60 >= length.total_seconds():
                raise _invalid("breakMinutes", "the break is shorter than the entry")
        return day

    async def _overlaps(self, row: StaffEmployment, body: EntryIn, skip: UUID | None) -> bool:
        end = body.ends_at or body.begins_at
        stmt = select(
            exists().where(
                StaffTimeEntry.employment_id == row.id,
                StaffTimeEntry.id != skip if skip else StaffTimeEntry.id.is_not(None),
                StaffTimeEntry.begins_at < end,
                func.coalesce(StaffTimeEntry.ends_at, StaffTimeEntry.begins_at) > body.begins_at,
            )
        )
        return bool(await self.session.scalar(stmt))

    @staticmethod
    def entry_out(entry: StaffTimeEntry) -> EntryOut:
        """Return a time entry for the API."""
        return EntryOut(
            id=entry.id,
            day=entry.day,
            begins_at=entry.begins_at,
            ends_at=entry.ends_at,
            break_minutes=entry.break_minutes,
            remark=entry.remark,
            auto_end=entry.auto_end,
        )

    async def add_entry(self, employment_id: UUID, body: EntryIn) -> EntryOut:
        """Add a time entry (spec 003605)."""
        actor, row = await self.own_or_managed(employment_id)
        day = self._check_entry(row, body)
        if body.ends_at is None:
            raise _invalid("endsAt", "an entry has an end; use the clock for an open entry")
        fix = await self.writable(actor, row, [day], body.reason)
        if await self._overlaps(row, body, None):
            raise _invalid("beginsAt", "the entry overlaps a different entry")
        entry = StaffTimeEntry(
            employment_id=row.id,
            day=day,
            begins_at=body.begins_at,
            ends_at=body.ends_at,
            break_minutes=body.break_minutes,
            remark=body.remark or None,
        )
        self.session.add(entry)
        await self.session.flush()
        await self._entry_audit(row, "create", day, fix, body.reason)
        return self.entry_out(entry)

    async def _entry_audit(
        self, row: StaffEmployment, op: str, day: date, fix: bool, reason: str | None
    ) -> None:
        data: dict[str, object] = {"correction": True, "reason": reason} if fix else {}
        await self.audit(AuditAction.STAFF_ENTRY, row, op, day=day.isoformat(), **data)
        if fix:
            await self.after_correction(row, day, reason)

    def mail(
        self,
        key: str,
        row: StaffEmployment,
        *,
        approvers: bool = False,
        employee: bool = False,
        **context: str,
    ) -> None:
        """Put the mail of a step into the outbox; the router sends it after the commit."""
        self.outbox.append(
            StaffMail(
                key=key,
                employee_id=row.principal_id,
                actor_id=self.principal.account_id,
                to_approvers=approvers,
                to_employee=employee,
                context=context,
            )
        )

    def mail_month(
        self,
        key: str,
        row: StaffEmployment,
        year: int,
        month: int,
        *,
        approvers: bool = False,
        employee: bool = False,
    ) -> None:
        """Put the mail of a step on a month into the outbox."""
        self.mail(key, row, approvers=approvers, employee=employee, month=f"{month:02d}/{year}")

    async def after_correction(self, row: StaffEmployment, day: date, reason: str | None) -> None:
        """Note a correction of a closed month and tell the employee (spec 003621, 003622).

        A signed-off month keeps the correction with its reason, and its record gets a
        new version (spec 003624).
        """
        stored = await self.month_row(row, day.year, day.month)
        if stored is not None and stored.state == SIGNED_OFF:
            fix = {
                "at": self.now.isoformat(),
                "by": await self.name_of(self.principal.account_id) or "",
                "reason": reason or "",
            }
            put(stored, fixes=[*stored.fixes, fix], document_pending=True)
            await self.session.flush()
        self.mail_month(MONTH_CORRECTED_KEY, row, day.year, day.month, employee=True)

    async def update_entry(self, entry_id: UUID, body: EntryIn) -> EntryOut:
        """Change a time entry; an open entry may stay open (spec 003606)."""
        actor, row, entry = await self._entry(entry_id)
        day = self._check_entry(row, body)
        fix = await self.writable(actor, row, [entry.day, day], body.reason)
        if body.ends_at is None and entry.ends_at is not None:
            raise _invalid("endsAt", "an ended entry keeps an end")
        if await self._overlaps(row, body, entry.id):
            raise _invalid("beginsAt", "the entry overlaps a different entry")
        put(
            entry,
            day=day,
            begins_at=body.begins_at,
            ends_at=body.ends_at,
            break_minutes=body.break_minutes,
            remark=body.remark or None,
        )
        await self.session.flush()
        await self._entry_audit(row, "update", day, fix, body.reason)
        return self.entry_out(entry)

    async def delete_entry(self, entry_id: UUID, reason: str | None) -> None:
        """Delete a time entry."""
        actor, row, entry = await self._entry(entry_id)
        fix = await self.writable(actor, row, [entry.day], reason)
        await self.session.delete(entry)
        await self.session.flush()
        await self._entry_audit(row, "delete", entry.day, fix, reason)

    async def clock_in(self) -> EntryOut:
        """Start an open entry at the time of the server (spec 003606).

        Raises:
            ConflictError: An entry is already open (``staff_clocked_in``).
        """
        actor = await self.actor()
        row = actor.employment
        if row is None:
            raise not_found()
        if self.today < row.starts_on or (row.ends_on is not None and self.today > row.ends_on):
            raise _invalid("beginsAt", "the day is outside the employment")
        if await self.month_state(row, self.today.year, self.today.month) != OPEN:
            raise self._locked()
        entry = StaffTimeEntry(employment_id=row.id, day=self.today, begins_at=self.now)
        try:
            async with self.session.begin_nested():
                self.session.add(entry)
                await self.session.flush()
        except IntegrityError as exc:
            raise ConflictError("An entry is already open.", code="staff_clocked_in") from exc
        await self.audit(AuditAction.STAFF_ENTRY, row, "clock_in", day=self.today.isoformat())
        return self.entry_out(entry)

    async def clock_out(self) -> EntryOut:
        """End the open entry at the time of the server.

        Raises:
            ConflictError: No entry is open (``staff_not_clocked_in``).
        """
        actor = await self.actor()
        row = actor.employment
        if row is None:
            raise not_found()
        entry = await self.session.scalar(
            select(StaffTimeEntry).where(
                StaffTimeEntry.employment_id == row.id, StaffTimeEntry.ends_at.is_(None)
            )
        )
        if entry is None:
            raise ConflictError("No entry is open.", code="staff_not_clocked_in")
        put(entry, ends_at=max(self.now, entry.begins_at + timedelta(minutes=1)))
        await self.session.flush()
        await self.audit(AuditAction.STAFF_ENTRY, row, "clock_out", day=entry.day.isoformat())
        return self.entry_out(entry)

    # ----------------------------------------------------------- month view

    async def _reader(self, employment_id: UUID) -> tuple[Actor, StaffEmployment]:
        """Return an employment for its person, an approver or a manager, else 404."""
        actor = await self.actor()
        row = await self._get(employment_id)
        if not (actor.owns(row) or actor.manages or actor.approves):
            raise not_found()
        return actor, row

    def sees_entries(self, actor: Actor, row: StaffEmployment) -> bool:
        """Tell whether the caller reads the single time entries (spec 003602)."""
        return actor.owns(row) or actor.manages

    def sees_kind(self, actor: Actor, row: StaffEmployment, *, needs_decision: bool) -> bool:
        """Tell whether the caller reads the kind of an absence (spec 003602)."""
        return actor.owns(row) or actor.manages or (actor.approves and needs_decision)

    async def month(self, employment_id: UUID, year: int, month: int) -> MonthOut:
        """Return one month of an employment with its days and sums."""
        actor, row = await self._reader(employment_id)
        return await self.month_out(actor, row, year, month)

    async def month_out(
        self, actor: Actor, row: StaffEmployment, year: int, month: int
    ) -> MonthOut:
        """Build the month for a reader."""
        if not 1 <= month <= 12 or not 2000 <= year <= 2200:
            raise not_found()
        first, last = month_span(year, month)
        ledger = await self.ledger(row)
        stored = await self.month_row(row, year, month)
        state = stored.state if stored else OPEN
        with_entries = self.sees_entries(actor, row)
        sums = ledger.days(first, last)
        days = [
            DayOut(
                day=item.day,
                soll=item.soll,
                ist=item.ist,
                difference=item.difference,
                free=item.day in ledger.free,
                free_name=ledger.free_names.get(item.day),
                marks=sorted(item.marks),
                entries=[
                    self.entry_out(e)
                    for e in sorted(ledger.entries, key=lambda e: e.begins_at)
                    if e.day == item.day
                ]
                if with_entries
                else [],
                absences=[
                    DayAbsenceOut(
                        id=a.id,
                        kind=ledger.kinds[a.kind_id].name
                        if self.sees_kind(
                            actor, row, needs_decision=ledger.kinds[a.kind_id].needs_decision
                        )
                        else None,
                        part=ledger.span(a).part(item.day),
                    )
                    for a in ledger.absences
                    if a.state == APPROVED and a.first_day <= item.day <= a.last_day
                ],
            )
            for item in sums
        ]
        waiting = state == CLOSED or any(
            a.state == REQUESTED and a.first_day <= last and a.last_day >= first
            for a in ledger.absences
        )
        return MonthOut(
            employment_id=row.id,
            year=year,
            month=month,
            state=state,  # type: ignore[arg-type]
            closed_by=await self.name_of(stored.closed_by) if stored else None,
            closed_at=stored.closed_at if stored else None,
            signed_by=await self.name_of(stored.signed_by) if stored else None,
            signed_at=stored.signed_at if stored else None,
            reason=stored.reason if stored else None,
            no_approver=waiting and not await self.has_other_approver(row),
            soll=sum(d.soll for d in sums),
            ist=sum(d.ist for d in sums),
            difference=sum(d.difference for d in sums),
            balances=await self.balances(ledger, min(last, max(self.today, first))),
            days=days,
            document_id=stored.document_id if stored else None,
        )

    async def close_month(self, employment_id: UUID, year: int, month: int) -> MonthOut:
        """Close an open month after its last day (spec 003619).

        Raises:
            ConflictError: The month is not over (``staff_month_not_over``), is not open
                (``staff_month_state``) or has an open request (``staff_month_open_request``).
        """
        actor, row = await self.own_or_managed(employment_id)
        first, last = month_span(year, month)
        if last >= self.today:
            raise ConflictError("The month is not over.", code="staff_month_not_over")
        found = await self.month_row(row, year, month)
        if found is not None and found.state != OPEN:
            raise ConflictError("The month is not open.", code="staff_month_state")
        asked = await self.session.scalar(
            select(
                exists().where(
                    StaffAbsence.employment_id == row.id,
                    StaffAbsence.state == REQUESTED,
                    StaffAbsence.first_day <= last,
                    StaffAbsence.last_day >= first,
                )
            )
        )
        if asked:
            raise ConflictError("The month has an open request.", code="staff_month_open_request")
        stored = found or StaffMonth(employment_id=row.id, year=year, month=month, state=CLOSED)
        self.session.add(
            put(
                stored,
                state=CLOSED,
                closed_by=actor.account,
                closed_at=self.now,
                signed_by=None,
                signed_at=None,
                reason=None,
            )
        )
        await self.session.flush()
        await self.audit(AuditAction.STAFF_MONTH, row, "close", year=year, month=month)
        self.mail_month(MONTH_CLOSED_KEY, row, year, month, approvers=True)
        return await self.month_out(actor, row, year, month)

    async def _decide_month(
        self, employment_id: UUID, year: int, month: int
    ) -> tuple[Actor, StaffEmployment, StaffMonth]:
        actor = await self.actor()
        row = await self._get(employment_id)
        if not (actor.approves or actor.manages or actor.owns(row)):
            raise not_found()
        if not actor.approves:
            raise ForbiddenError("Only an approver signs off or returns a month.")
        if actor.is_person_of(row):
            raise own_decision()
        stored = await self.month_row(row, year, month)
        if stored is None or stored.state != CLOSED:
            raise ConflictError("The month is not closed.", code="staff_month_state")
        return actor, row, stored

    async def return_month(
        self, employment_id: UUID, year: int, month: int, reason: str
    ) -> MonthOut:
        """Give a closed month back to the employee with a reason (spec 003620)."""
        actor, row, stored = await self._decide_month(employment_id, year, month)
        put(stored, state=OPEN, reason=reason.strip(), closed_by=None, closed_at=None)
        await self.session.flush()
        await self.audit(AuditAction.STAFF_MONTH, row, "return", year=year, month=month)
        self.mail_month(MONTH_RETURNED_KEY, row, year, month, employee=True)
        return await self.month_out(actor, row, year, month)

    async def sign_off_month(self, employment_id: UUID, year: int, month: int) -> MonthOut:
        """Sign off a closed month and lock it (spec 003620)."""
        actor, row, stored = await self._decide_month(employment_id, year, month)
        put(
            stored,
            state=SIGNED_OFF,
            signed_by=actor.account,
            signed_at=self.now,
            reason=None,
            document_pending=True,
        )
        await self.session.flush()
        await self.audit(AuditAction.STAFF_MONTH, row, "sign_off", year=year, month=month)
        self.mail_month(MONTH_SIGNED_OFF_KEY, row, year, month, employee=True)
        return await self.month_out(actor, row, year, month)

    async def months(self, employment_id: UUID, year: int) -> list[MonthRowOut]:
        """List the months of a year of an employment with their state and sums."""
        _, row = await self._reader(employment_id)
        ledger = await self.ledger(row)
        name = await self.name_of(row.principal_id) or ""
        stored = {
            m.month: m.state
            for m in (
                await self.session.scalars(
                    select(StaffMonth).where(
                        StaffMonth.employment_id == row.id, StaffMonth.year == year
                    )
                )
            ).all()
        }
        spans = ((month, *month_span(year, month)) for month in range(1, 13))
        return [
            month_row_out(ledger, name, year, month, stored.get(month, OPEN))
            for month, first, last in spans
            if last >= row.starts_on
            and (row.ends_on is None or first <= row.ends_on)
            and first <= self.today
        ]
