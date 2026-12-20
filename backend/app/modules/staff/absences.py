"""The absences and the requests (spec 003610, 003611, 003612, 003613, 003614, 003615).

An absence of a kind with a decision starts as a request and books only after its
approval. An absence of a kind without a decision is entered by a holder of the staff
data and books at once. This service builds on :class:`StaffService`, which settles who
the caller is.
"""

from __future__ import annotations

from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from uuid import UUID

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.notifications.texts.staff import (
    ABSENCE_CHANGED_KEY,
    REQUEST_APPROVED_KEY,
    REQUEST_MADE_KEY,
    REQUEST_REJECTED_KEY,
    REQUEST_WITHDRAWN_KEY,
)
from app.modules.staff import rules
from app.modules.staff.access import Actor, not_found, own_decision
from app.modules.staff.ledger import APPROVED, REQUESTED, Ledger
from app.modules.staff.models import StaffAbsence, StaffAbsenceKind, StaffEmployment, StaffMonth
from app.modules.staff.rows import put
from app.modules.staff.schemas import (
    AbsenceIn,
    AbsenceOut,
    AbsentOut,
    ApprovalsOut,
    KindOut,
    PreviewOut,
)
from app.modules.staff.service import CLOSED, OPEN, StaffService, month_row_out
from app.modules.staff.setup import kind_order
from app.shared.errors import ConflictError, FieldError, ForbiddenError, ValidationProblem

REJECTED = "rejected"
WITHDRAWN = "withdrawn"
CANCELLED = "cancelled"


def _invalid(field: str, msg: str) -> ValidationProblem:
    return ValidationProblem("Invalid data.", errors=[FieldError(field=field, msg=msg)])


def _closed() -> ConflictError:
    return ConflictError("The request is no longer open.", code="staff_request_closed")


def _forbidden() -> ForbiddenError:
    return ForbiddenError("The action needs a permission of the feature.")


@dataclass(frozen=True, slots=True)
class AbsenceService:
    """The absences of the caller and, with a key, of the other employees.

    Attributes:
        staff: The staff service, which holds the session and the caller.
    """

    staff: StaffService

    @property
    def session(self) -> AsyncSession:
        """Return the database session of the staff service."""
        return self.staff.session

    # ---------------------------------------------------------------- kinds

    async def _kinds(self) -> dict[UUID, StaffAbsenceKind]:
        rows = (await self.session.scalars(select(StaffAbsenceKind))).all()
        return {k.id: k for k in rows}

    async def kinds(self) -> list[KindOut]:
        """List the active kinds that the caller can use (spec 003610)."""
        actor = await self.staff.actor()
        rows = sorted((await self._kinds()).values(), key=kind_order)
        return [
            KindOut.model_validate(k, from_attributes=True)
            for k in rows
            if k.active
            and (actor.manages or (k.needs_decision and (actor.employment or actor.approves)))
        ]

    async def _kind(self, kind_id: UUID) -> StaffAbsenceKind:
        kind = await self.session.get(StaffAbsenceKind, kind_id)
        if kind is None or not kind.active:
            raise _invalid("kindId", "the kind does not exist or is switched off")
        return kind

    # ----------------------------------------------------------------- rules

    @staticmethod
    def _span(body: AbsenceIn, kind: StaffAbsenceKind, *, certificate: bool) -> rules.Span:
        return rules.Span(
            body.first_day,
            body.last_day,
            body.first_half,
            body.last_half,
            rules.Effect(kind.effect),
            certificate,
        )

    @staticmethod
    def _check_span(row: StaffEmployment, body: AbsenceIn) -> None:
        if body.first_day < row.starts_on:
            raise _invalid("firstDay", "the day is before the start of the employment")
        if row.ends_on is not None and body.last_day > row.ends_on:
            raise _invalid("lastDay", "the day is after the end of the employment")
        if body.first_day == body.last_day and body.first_half and body.last_half:
            raise _invalid("lastHalf", "one day has one mark for a half day")

    @staticmethod
    def _check_overlap(ledger: Ledger, span: rules.Span, skip: UUID | None) -> None:
        """Refuse a second absence on a day, except a certificate over a vacation (spec 003615)."""
        for other in ledger.absences:
            if other.id == skip or other.state not in (REQUESTED, APPROVED):
                continue
            if other.last_day < span.first_day or other.first_day > span.last_day:
                continue
            effect = rules.Effect(ledger.kinds[other.kind_id].effect)
            returns = (
                span.effect is rules.Effect.IST_EQUALS_SOLL
                and span.certificate
                and other.state == APPROVED
                and effect is rules.Effect.VACATION
            )
            if not returns:
                raise ConflictError(
                    "The absence overlaps an absence of the employee.",
                    code="staff_absence_overlap",
                )

    @staticmethod
    def _after(
        ledger: Ledger, span: rules.Span, today: date, skip: UUID | None
    ) -> tuple[Decimal | None, int | None]:
        """Return the remaining vacation or the time credit after a request (spec 003614).

        The other open requests of the employee count as booked.
        """
        spans = (*(ledger.span(a) for a in ledger.open_days(span.effect, skip)), span)
        if span.effect is rules.Effect.VACATION:
            year = span.last_day.year
            asked = sum(
                (
                    rules.work_days(one, ledger.employment, ledger.free)
                    for one in spans
                    if one.first_day.year <= year
                ),
                Decimal(0),
            )
            return ledger.vacation(year).remaining - asked, None
        if span.effect is rules.Effect.TIME_OFF:
            asked_minutes = sum(
                rules.time_off_minutes(one, ledger.employment, ledger.free) for one in spans
            )
            return None, ledger.credit(today) - asked_minutes
        return None, None

    async def preview(self, employment_id: UUID, body: AbsenceIn) -> PreviewOut:
        """Return the work days and the balance after a request, before its send."""
        _, row = await self.staff.own_or_managed(employment_id)
        kind = await self._kind(body.kind_id)
        self._check_span(row, body)
        ledger = await self.staff.ledger(row)
        span = self._span(body, kind, certificate=body.certificate)
        vacation, credit = self._after(ledger, span, self.staff.today, None)
        return PreviewOut(
            work_days=rules.work_days(span, ledger.employment, ledger.free),
            effect=kind.effect,  # type: ignore[arg-type]
            vacation_after=vacation,
            credit_after=credit,
            over_balance=(vacation is not None and vacation < 0)
            or (credit is not None and credit < 0),
        )

    # ------------------------------------------------------------------ read

    async def _load(self, absence_id: UUID) -> tuple[Actor, StaffEmployment, StaffAbsence]:
        """Return an absence for its person, an approver or a manager, else 404."""
        actor = await self.staff.actor()
        absence = await self.session.get(StaffAbsence, absence_id)
        if absence is None:
            raise not_found()
        row = await self.session.get(StaffEmployment, absence.employment_id)
        if row is None or not (actor.owns(row) or actor.manages or actor.approves):
            raise not_found()
        return actor, row, absence

    async def _out(
        self, actor: Actor, row: StaffEmployment, absence: StaffAbsence, ledger: Ledger
    ) -> AbsenceOut:
        kind = ledger.kinds[absence.kind_id]
        decision = kind.needs_decision
        sees_kind = self.staff.sees_kind(actor, row, needs_decision=decision)
        # The remark of a kind without a decision shows only to a manager (spec 003615).
        sees_text = actor.manages or (decision and (actor.owns(row) or actor.approves))
        span = ledger.span(absence)
        vacation, credit = (
            self._after(ledger, span, self.staff.today, absence.id)
            if absence.state == REQUESTED
            else (None, None)
        )
        over = (vacation is not None and vacation < 0) or (credit is not None and credit < 0)
        booked = [ledger.span(a) for a in ledger.absences if a.state == APPROVED]
        returned = sum(
            (
                span.part(day)
                for day in rules.days_of(span.first_day, span.last_day)
                if absence.state == APPROVED
                and span.effect is rules.Effect.VACATION
                and rules.soll_of(ledger.employment, day, ledger.free) > 0
                and rules.vacation_returned(day, booked)
            ),
            Decimal(0),
        )
        return AbsenceOut(
            id=absence.id,
            employment_id=row.id,
            name=await self.staff.name_of(row.principal_id) or "",
            kind_id=kind.id if sees_kind else None,
            kind=kind.name if sees_kind else None,
            first_day=absence.first_day,
            last_day=absence.last_day,
            first_half=absence.first_half,
            last_half=absence.last_half,
            remark=absence.remark if sees_text else None,
            certificate=absence.certificate if sees_kind and not decision else None,
            state=absence.state,  # type: ignore[arg-type]
            work_days=rules.work_days(span, ledger.employment, ledger.free),
            returned_days=returned,
            over_balance=over,
            no_approver=absence.state == REQUESTED and not await self.staff.has_other_approver(row),
            decided_by=await self.staff.name_of(absence.decided_by),
            decided_at=absence.decided_at,
            reason=absence.reason if sees_text else None,
            sender=await self.staff.name_of(absence.requested_by)
            if absence.requested_by != row.principal_id
            else None,
            document_id=absence.document_id,
            vacation_after=vacation,
            credit_after=credit,
        )

    async def _one(self, actor: Actor, row: StaffEmployment, absence: StaffAbsence) -> AbsenceOut:
        await self.session.flush()
        return await self._out(actor, row, absence, await self.staff.ledger(row))

    async def get(self, absence_id: UUID) -> AbsenceOut:
        """Return one absence or request."""
        return await self._one(*await self._load(absence_id))

    async def of_year(self, employment_id: UUID, year: int) -> list[AbsenceOut]:
        """List the absences and requests of an employment that touch ``year``.

        An approver who is not the person and not a manager gets the requests and the
        approved absences only (spec 003602).
        """
        actor = await self.staff.actor()
        row = await self.session.get(StaffEmployment, employment_id)
        if row is None or not (actor.owns(row) or actor.manages or actor.approves):
            raise not_found()
        ledger = await self.staff.ledger(row)
        whole = actor.owns(row) or actor.manages
        found = sorted(
            (
                a
                for a in ledger.absences
                if a.first_day.year <= year <= a.last_day.year
                and (whole or a.state in (REQUESTED, APPROVED))
            ),
            key=lambda a: (a.first_day, a.created_at),
        )
        return [await self._out(actor, row, a, ledger) for a in found]

    async def absent(self, first: date, last: date) -> list[AbsentOut]:
        """List who is absent from ``first`` to ``last``: name and span only (spec 003602)."""
        actor = await self.staff.actor()
        if not (actor.views or actor.approves or actor.manages):
            raise not_found()
        rows = (
            await self.session.execute(
                select(StaffAbsence, StaffEmployment)
                .join(StaffEmployment, StaffEmployment.id == StaffAbsence.employment_id)
                .where(
                    StaffAbsence.state == APPROVED,
                    StaffAbsence.first_day <= last,
                    StaffAbsence.last_day >= first,
                )
                .order_by(StaffAbsence.first_day, StaffAbsence.id)
            )
        ).all()
        return [
            AbsentOut(
                employment_id=row.id,
                name=await self.staff.name_of(row.principal_id) or "",
                first_day=absence.first_day,
                last_day=absence.last_day,
                first_half=absence.first_half,
                last_half=absence.last_half,
            )
            for absence, row in rows
        ]

    async def approvals(self) -> ApprovalsOut:
        """List what waits for a decision: open requests and closed months of the others.

        An approver decides on them; a holder of the staff data reads them (spec 003644).
        """
        actor = await self.staff.actor()
        if not (actor.approves or actor.manages):
            raise not_found()
        asked = [
            (absence, row)
            for absence, row in (
                await self.session.execute(
                    select(StaffAbsence, StaffEmployment)
                    .join(StaffEmployment, StaffEmployment.id == StaffAbsence.employment_id)
                    .where(StaffAbsence.state == REQUESTED)
                    .order_by(StaffAbsence.created_at)
                )
            ).all()
            if not (actor.is_person_of(row) or absence.requested_by == actor.account)
        ]
        closed = [
            (month, row)
            for month, row in (
                await self.session.execute(
                    select(StaffMonth, StaffEmployment)
                    .join(StaffEmployment, StaffEmployment.id == StaffMonth.employment_id)
                    .where(StaffMonth.state == CLOSED)
                    .order_by(StaffMonth.year, StaffMonth.month)
                )
            ).all()
            if not actor.is_person_of(row)
        ]
        employments = {row.id: row for _, row in (*asked, *closed)}
        ledgers = {key: await self.staff.ledger(row) for key, row in employments.items()}
        return ApprovalsOut(
            requests=[
                await self._out(actor, row, absence, ledgers[row.id]) for absence, row in asked
            ],
            months=[
                month_row_out(
                    ledgers[row.id],
                    await self.staff.name_of(row.principal_id) or "",
                    month.year,
                    month.month,
                    CLOSED,
                )
                for month, row in closed
            ],
        )

    # ----------------------------------------------------------------- write

    def _mail(
        self, key: str, row: StaffEmployment, absence: StaffAbsence, *, approvers: bool
    ) -> None:
        """Put the mail of a step on an absence into the outbox (spec 003622)."""
        self.staff.mail(
            key,
            row,
            approvers=approvers,
            employee=True,
            firstDay=absence.first_day.strftime("%d.%m.%Y"),
            lastDay=absence.last_day.strftime("%d.%m.%Y"),
        )

    async def _audit(
        self, row: StaffEmployment, op: str, absence: StaffAbsence, **data: object
    ) -> None:
        """Record a step without the kind and without the remark (spec 003627, 003629)."""
        await self.staff.audit(
            AuditAction.STAFF_ABSENCE,
            row,
            op,
            absence=str(absence.id),
            first_day=absence.first_day.isoformat(),
            last_day=absence.last_day.isoformat(),
            **data,
        )

    async def _all_open(self, row: StaffEmployment, absence: StaffAbsence) -> bool:
        months = {(d.year, d.month) for d in rules.days_of(absence.first_day, absence.last_day)}
        return all([await self.staff.month_state(row, y, m) == OPEN for y, m in months])

    async def create(self, employment_id: UUID, body: AbsenceIn) -> AbsenceOut:
        """Send a request or enter an absence, by the kind (spec 003612, 003615).

        A kind with a decision makes an open request: by the employee, or by a holder of
        the staff data for a different employee. A kind without a decision is entered by
        a holder of the staff data and books at once.

        Raises:
            ForbiddenError: An employee enters a kind without a decision.
            ConflictError: The span overlaps (``staff_absence_overlap``) or a month of
                the span is closed (``staff_month_locked``).
        """
        actor, row = await self.staff.own_or_managed(employment_id)
        kind = await self._kind(body.kind_id)
        if not kind.needs_decision and not actor.manages:
            raise _forbidden()
        self._check_span(row, body)
        certificate = body.certificate and not kind.needs_decision
        span = self._span(body, kind, certificate=certificate)
        days = rules.days_of(body.first_day, body.last_day)
        fix = await self.staff.writable(actor, row, days, body.reason)
        self._check_overlap(await self.staff.ledger(row), span, None)
        absence = StaffAbsence(
            employment_id=row.id,
            kind_id=kind.id,
            first_day=body.first_day,
            last_day=body.last_day,
            first_half=body.first_half,
            last_half=body.last_half,
            remark=body.remark or None,
            certificate=certificate,
            state=REQUESTED if kind.needs_decision else APPROVED,
            requested_by=actor.account,
            reason=body.reason if fix else None,
        )
        self.session.add(absence)
        await self.session.flush()
        await self._audit(row, "request" if kind.needs_decision else "enter", absence)
        self._mail(
            REQUEST_MADE_KEY if kind.needs_decision else ABSENCE_CHANGED_KEY,
            row,
            absence,
            approvers=kind.needs_decision,
        )
        if fix:
            await self.staff.after_correction(row, body.first_day, body.reason)
        return await self._one(actor, row, absence)

    async def _entered(self, absence_id: UUID) -> tuple[Actor, StaffEmployment, StaffAbsence]:
        """Return a booked absence of a kind without a decision for a manager."""
        actor, row, absence = await self._load(absence_id)
        if not actor.manages:
            raise _forbidden()
        kind = await self.session.get(StaffAbsenceKind, absence.kind_id)
        if kind is None or kind.needs_decision or absence.state != APPROVED:
            raise ConflictError(
                "Only an entered absence can be changed.", code="staff_absence_not_entered"
            )
        return actor, row, absence

    async def update(self, absence_id: UUID, body: AbsenceIn) -> AbsenceOut:
        """Change an entered absence (spec 003615)."""
        actor, row, absence = await self._entered(absence_id)
        kind = await self._kind(body.kind_id)
        if kind.needs_decision:
            raise _invalid("kindId", "the kind needs a decision")
        self._check_span(row, body)
        days = [
            *rules.days_of(absence.first_day, absence.last_day),
            *rules.days_of(body.first_day, body.last_day),
        ]
        fix = await self.staff.writable(actor, row, days, body.reason)
        span = self._span(body, kind, certificate=body.certificate)
        self._check_overlap(await self.staff.ledger(row), span, absence.id)
        put(
            absence,
            kind_id=kind.id,
            first_day=body.first_day,
            last_day=body.last_day,
            first_half=body.first_half,
            last_half=body.last_half,
            remark=body.remark or None,
            certificate=body.certificate,
            reason=body.reason if fix else absence.reason,
        )
        await self._audit(row, "update", absence)
        self._mail(ABSENCE_CHANGED_KEY, row, absence, approvers=False)
        if fix:
            await self.staff.after_correction(row, body.first_day, body.reason)
        return await self._one(actor, row, absence)

    async def delete(self, absence_id: UUID, reason: str | None) -> None:
        """Delete an entered absence (spec 003615)."""
        actor, row, absence = await self._entered(absence_id)
        days = rules.days_of(absence.first_day, absence.last_day)
        fix = await self.staff.writable(actor, row, days, reason)
        await self._audit(row, "delete", absence, **({"reason": reason} if fix else {}))
        self._mail(ABSENCE_CHANGED_KEY, row, absence, approvers=False)
        await self.session.delete(absence)
        await self.session.flush()
        if fix:
            await self.staff.after_correction(row, absence.first_day, reason)

    async def _open(self, absence_id: UUID) -> tuple[Actor, StaffEmployment, StaffAbsence]:
        actor, row, absence = await self._load(absence_id)
        if absence.state != REQUESTED:
            raise _closed()
        return actor, row, absence

    async def _decide(
        self, absence_id: UUID, state: str, reason: str | None
    ) -> tuple[Actor, StaffEmployment, StaffAbsence]:
        actor, row, absence = await self._load(absence_id)
        if not actor.approves:
            raise _forbidden()
        if actor.is_person_of(row) or absence.requested_by == actor.account:
            raise own_decision()
        if absence.state != REQUESTED:
            raise _closed()
        put(
            absence,
            state=state,
            decided_by=actor.account,
            decided_at=self.staff.now,
            reason=reason,
        )
        return actor, row, absence

    async def approve(self, absence_id: UUID) -> AbsenceOut:
        """Approve a request: the absence books (spec 003612).

        Raises:
            ForbiddenError: The own request, or a request that the caller sent
                (``own_staff_decision``).
            ConflictError: The request is no longer open, or a month of it is closed.
        """
        actor, row, absence = await self._decide(absence_id, APPROVED, None)
        if not await self._all_open(row, absence):
            raise ConflictError("The month is closed.", code="staff_month_locked")
        put(absence, document_pending=True)
        await self._audit(row, "approve", absence)
        self._mail(REQUEST_APPROVED_KEY, row, absence, approvers=False)
        return await self._one(actor, row, absence)

    async def reject(self, absence_id: UUID, reason: str) -> AbsenceOut:
        """Reject a request with a reason (spec 003612)."""
        if not reason.strip():
            raise _invalid("reason", "a rejection needs a reason")
        actor, row, absence = await self._decide(absence_id, REJECTED, reason.strip())
        await self._audit(row, "reject", absence)
        self._mail(REQUEST_REJECTED_KEY, row, absence, approvers=False)
        return await self._one(actor, row, absence)

    async def withdraw(self, absence_id: UUID) -> AbsenceOut:
        """Withdraw an open request: the employee or its sender (spec 003612)."""
        actor, row, absence = await self._open(absence_id)
        sender = actor.manages and absence.requested_by == actor.account
        if not (actor.owns(row) or sender):
            raise _forbidden()
        put(absence, state=WITHDRAWN)
        await self._audit(row, "withdraw", absence)
        self._mail(REQUEST_WITHDRAWN_KEY, row, absence, approvers=True)
        return await self._one(actor, row, absence)

    async def cancel(self, absence_id: UUID, reason: str | None) -> AbsenceOut:
        """Cancel an approved absence; the absence stays in the history (spec 003613).

        Raises:
            ForbiddenError: The employee cancels from the first day on, or cancels a
                kind without a decision.
            ConflictError: The absence is not approved, or the employee cancels in a
                closed month.
        """
        actor, row, absence = await self._load(absence_id)
        if absence.state != APPROVED:
            raise ConflictError("The absence is not approved.", code="staff_absence_not_approved")
        kind = await self.session.get(StaffAbsenceKind, absence.kind_id)
        own = (
            actor.owns(row)
            and kind is not None
            and kind.needs_decision
            and self.staff.today < absence.first_day
        )
        if not (actor.manages or own):
            raise _forbidden()
        days = rules.days_of(absence.first_day, absence.last_day)
        fix = await self.staff.writable(actor, row, days, reason)
        put(absence, state=CANCELLED, reason=reason)
        await self._audit(row, "cancel", absence, **({"reason": reason} if fix else {}))
        self._mail(ABSENCE_CHANGED_KEY, row, absence, approvers=False)
        if fix:
            await self.staff.after_correction(row, absence.first_day, reason)
        return await self._one(actor, row, absence)
