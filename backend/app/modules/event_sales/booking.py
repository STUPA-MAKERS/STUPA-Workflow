"""The automatic bookings of pretix and Mollie, each in its own savepoint.

A booking names `Pretix` or `Mollie` as its author: the actor of the booking and of its
audit entry ((spec 003086), (spec 003097), 003103, 003242). A
booking of an Event links the Event (spec 003033), and the link names
the person who linked the pretix event, else the creator of the Event, because a link
needs an account. A booking that the platform cannot make, for example in a closed fiscal
year, rolls back its savepoint and gives the problem code as its cause; the caller keeps
it for the admin page and tries again at the next run.

The cost centre of an entry is a stored cost centre: the booking goes into the fiscal year
of its budget that holds the day of the payment, and takes the cost centre that the stored
one stands for in that year (spec 003287). A closed year, a day that no year holds and a
stored cost centre without a successor in the year are causes too.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from decimal import Decimal
from typing import Literal

from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree.stored import setting_failure
from app.modules.budget.tree_schemas import ExpenseCreate, SubBookingCreate
from app.modules.todos.models import Link
from app.shared.errors import AppError

Author = Literal["Pretix", "Mollie"]
Kind = Literal["income", "expense"]

#: The cause of a booking of an Event whose link and Event name no account.
NO_ACTOR = "no_actor"
#: The cause of a booking whose values the budget refuses, for example a sum too large.
INVALID = "invalid"
#: The cause of a booking whose day of payment no fiscal year of the budget holds.
NO_YEAR = "fiscal_year_missing"
#: The cause of a booking into a closed fiscal year.
CLOSED = "fiscal_year_closed"
#: The currency of the budget: an amount in another currency is not booked (spec 003241).
CURRENCY = "EUR"


@dataclass(frozen=True, slots=True)
class Part:
    """One sub-booking of a booking: its amount, its text and the Event it links."""

    amount: Decimal
    text: str
    event: tuple[uuid.UUID, uuid.UUID] | None


@dataclass(frozen=True, slots=True)
class Entry:
    """One booking that a run asks for.

    Attributes:
        author: `Pretix` or `Mollie`.
        kind: `income` or `expense`.
        budget_id: The stored cost centre (spec 003287).
        amount: The sum, above zero. A booking with parts gets the sum of its parts.
        on: The day of the payment.
        text: The description.
        reference: The code of the order or the id of Mollie.
        event: The Event and the account of the link, else None.
        parts: The sub-bookings, each with its own Event (spec 003097).
    """

    author: Author
    kind: Kind
    budget_id: uuid.UUID
    amount: Decimal
    on: date | None
    text: str
    reference: str
    event: tuple[uuid.UUID, uuid.UUID] | None = None
    parts: Sequence[Part] = ()


def _link(expense_id: uuid.UUID, event: tuple[uuid.UUID, uuid.UUID]) -> Link:
    event_id, actor = event
    return Link.between(("event", event_id), ("expense", expense_id), actor)


async def _target(service: BudgetTreeService, entry: Entry) -> tuple[uuid.UUID, uuid.UUID] | str:
    """The cost centre and the fiscal year of a booking, or the cause of its failure."""
    use = await service.stored_on(entry.budget_id, entry.on or service.today())
    year = use.fiscal_year
    if year is None:
        return NO_YEAR
    if year.closed_at is not None:
        return CLOSED
    if use.budget is None:
        return setting_failure(use.year or "")
    return use.budget.id, year.id


async def _make(
    service: BudgetTreeService, entry: Entry, target: tuple[uuid.UUID, uuid.UUID]
) -> uuid.UUID:
    session = service.session
    budget_id, fiscal_year_id = target
    booked = await service.book_expense(
        ExpenseCreate(
            amount=entry.amount,
            description=entry.text,
            kind=entry.kind,
            budgetId=budget_id,
            fiscalYearId=fiscal_year_id,
            paymentDate=entry.on,
            referenceNumber=entry.reference,
        ),
        actor=entry.author,
        commit=False,
    )
    children = [
        await service.create_sub_booking(
            booked.id,
            SubBookingCreate(
                amount=part.amount,
                description=part.text,
                paymentDate=entry.on,
                referenceNumber=entry.reference,
            ),
            actor=entry.author,
            commit=False,
        )
        for part in entry.parts
    ]
    links = ([_link(booked.id, entry.event)] if entry.event is not None else []) + [
        _link(child.id, part.event)
        for child, part in zip(children, entry.parts, strict=True)
        if part.event is not None
    ]
    session.add_all(links)
    await session.flush()
    return booked.id


async def book(session: AsyncSession, entry: Entry) -> uuid.UUID | str:
    """Make one booking in a savepoint; return its id, or the cause of its failure."""
    service = BudgetTreeService(session, actor=entry.author)
    try:
        target = await _target(service, entry)
        if isinstance(target, str):
            return target
        async with session.begin_nested():
            return await _make(service, entry, target)
    except AppError as exc:
        return exc.code
    except ValueError:
        return INVALID
