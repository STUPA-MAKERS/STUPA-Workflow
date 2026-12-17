"""The Mollie connection: the read, the save, the test and the client of the worker.

One row holds the token, the two cost centres and the texts of the bookings. A save writes
an audit entry without the token (spec 003092), refuses a text with an unknown
placeholder (spec 003243), and changes a cost centre only for a holder of
`org.finance.booking.manage` and only to one that exists (spec 003251). No read returns
the token (spec 003101).

No function here commits. The router owns the transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable
from dataclasses import dataclass

from sqlalchemy import select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.mollie.client import MollieClient, MollieError
from app.modules.mollie.models import MollieSettings
from app.modules.mollie.schemas import (
    ConnectionIn,
    ConnectionOut,
    ConnectionTestOut,
    ReadErrorOut,
)
from app.shared.booking_texts import check
from app.shared.errors import ForbiddenError, ValidationProblem

ClientFactory = Callable[[str], MollieClient]

#: Return the name of a cost centre, or None when it does not exist. The budget module
#: sits above this one, so the caller hands the read in.
BudgetName = Callable[[uuid.UUID], Awaitable[str | None]]


async def _no_name(_budget_id: uuid.UUID) -> str | None:
    return None


def default_client(token: str) -> MollieClient:
    """Build the client of a connection."""
    return MollieClient(token=token)


def read_errors(value: str | None) -> tuple[ReadErrorOut, ...]:
    """Split the stored causes `part:cause,…` of the newest read (spec 003094)."""
    pairs = (item.partition(":") for item in (value or "").split(",") if item)
    return tuple(ReadErrorOut(part=part, cause=cause) for part, _sep, cause in pairs)


def connected(row: MollieSettings) -> bool:
    """Tell whether the connection has a token."""
    return bool(row.token)


@dataclass(frozen=True, slots=True)
class ConnectionService:
    """The Mollie connection, bound to one session."""

    session: AsyncSession
    client_factory: ClientFactory = default_client
    budget_name: BudgetName = _no_name

    async def row(self) -> MollieSettings:
        """Return the single row, and create it when it does not exist."""
        await self.session.execute(pg_insert(MollieSettings).values(id=1).on_conflict_do_nothing())
        found = await self.session.scalar(
            select(MollieSettings)
            .where(MollieSettings.id == 1)
            .execution_options(populate_existing=True)
        )
        if found is None:  # pragma: no cover - the insert above made the row
            raise RuntimeError("mollie_settings has no row")
        return found

    async def _name(self, budget_id: uuid.UUID | None) -> str | None:
        return None if budget_id is None else await self.budget_name(budget_id)

    async def _out(self, row: MollieSettings) -> ConnectionOut:
        return ConnectionOut(
            token_set=bool(row.token),
            organization=row.organization,
            fee_budget_id=row.fee_budget_id,
            unassigned_budget_id=row.unassigned_budget_id,
            fee_budget_name=await self._name(row.fee_budget_id),
            unassigned_budget_name=await self._name(row.unassigned_budget_id),
            read_ok_at=row.read_ok_at,
            read_errors=read_errors(row.read_error),
            text_fees=row.text_fees,
            text_unassigned=row.text_unassigned,
            text_refund=row.text_refund,
            text_chargeback=row.text_chargeback,
        )

    async def read(self) -> ConnectionOut:
        """Return the connection without its token."""
        return await self._out(await self.row())

    async def _check_budgets(
        self, data: ConnectionIn, before: MollieSettings, can_book: bool
    ) -> None:
        """Refuse a cost centre change without the booking key, and an unknown one (spec 003251).

        Raises:
            ForbiddenError: A cost centre changes and the caller lacks `org.finance.booking.manage`
            (403
                `budget_book_required`).
            ValidationProblem: A cost centre does not exist (422 `budget_not_found`).
        """
        fields = (
            ("feeBudgetId", data.fee_budget_id, before.fee_budget_id),
            ("unassignedBudgetId", data.unassigned_budget_id, before.unassigned_budget_id),
        )
        changed = [(field, new) for field, new, old in fields if new != old]
        if changed and not can_book:
            raise ForbiddenError(
                "A change of a cost centre needs org.finance.booking.manage.",
                code="budget_book_required",
            )
        for field, new in changed:
            if new is not None and await self.budget_name(new) is None:
                raise ValidationProblem(
                    "The cost centre does not exist.",
                    code="budget_not_found",
                    errors=[{"field": field, "msg": "not found"}],
                )

    async def save(
        self, data: ConnectionIn, *, actor: str, can_book: bool = False
    ) -> ConnectionOut:
        """Save the token, the cost centres and the texts, and write the audit entry.

        ``can_book`` tells that the caller holds `org.finance.booking.manage`, which a change of a
        cost centre needs (spec 003251).

        Raises:
            ForbiddenError: A cost centre changes without `org.finance.booking.manage` (403
                `budget_book_required`).
            ValidationProblem: A text names an unknown placeholder (422
                `template_placeholder_unknown`), or a cost centre does not exist (422
                `budget_not_found`).
        """
        texts = {
            "text_fees": check("textFees", data.text_fees),
            "text_unassigned": check("textUnassigned", data.text_unassigned),
            "text_refund": check("textRefund", data.text_refund),
            "text_chargeback": check("textChargeback", data.text_chargeback),
        }
        before = await self.row()
        await self._check_budgets(data, before, can_book)
        token = None if data.clear_token else (data.token or before.token)
        await self.session.execute(
            update(MollieSettings)
            .where(MollieSettings.id == 1)
            .values(
                token=token,
                organization=before.organization if token == before.token else None,
                fee_budget_id=data.fee_budget_id,
                unassigned_budget_id=data.unassigned_budget_id,
                **texts,
            )
        )
        await audit_record(
            self.session,
            actor=actor,
            action=AuditAction.MOLLIE_CONNECTION,
            target_type="mollie_settings",
            target_id="1",
            data={
                "tokenChanged": token != before.token,
                "feeBudgetId": str(data.fee_budget_id) if data.fee_budget_id else None,
                "unassignedBudgetId": (
                    str(data.unassigned_budget_id) if data.unassigned_budget_id else None
                ),
                "texts": texts,
            },
        )
        return await self._out(await self.row())

    async def client(self) -> MollieClient | None:
        """Return the client of the stored connection, or None without a token."""
        row = await self.row()
        return self.client_factory(row.token) if row.token else None

    async def test(self) -> ConnectionTestOut:
        """Call Mollie with the stored token, keep the name of the organization, tell it."""
        client = await self.client()
        if client is None:
            return ConnectionTestOut(ok=False, error="not_configured")
        try:
            name = await client.organization()
        except MollieError as exc:
            return ConnectionTestOut(ok=False, error=exc.code)
        await self.session.execute(
            update(MollieSettings).where(MollieSettings.id == 1).values(organization=name)
        )
        return ConnectionTestOut(ok=True, name=name)
