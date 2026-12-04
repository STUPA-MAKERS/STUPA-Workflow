"""The read of the pretix sales and the bookings of the paid orders.

`sync_link` reads the orders of one linked pretix event once, stores the sales while the
part `Verkaufszahlen zeigen` is on ((spec 003084), 003085) and books each
new payment and refund while the part `Einnahmen buchen` is on and the Event has its
field `Einnahmen-Kostenstelle` (spec 003086). A failed read keeps the last sales and their time.
Without a part that is on, the run calls pretix not at all (spec 003082). Only the links of
the organizer of the connection count (spec 003083), only an event in euro is booked
(spec 003241), and the texts come from the admin templates (spec 003243). A link to a date
of a series reads only the orders with a position of the date, its quotas and its shares,
and keeps the weights of the dates of each order for the Mollie payments ((spec 003296),
003095).

No function here commits. The worker and the router own the transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import Sequence
from datetime import date, datetime, timedelta

from sqlalchemy import and_, func, or_, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_sales.booking import CURRENCY, NO_ACTOR, Entry, book
from app.modules.event_sales.outcome import Failure, Outcome, joined
from app.modules.events.models import Event
from app.modules.pretix.client import Order, PretixClient, PretixError
from app.modules.pretix.connection import part_on
from app.modules.pretix.models import (
    PretixBooking,
    PretixEventLink,
    PretixOrderDates,
    PretixSettings,
)
from app.modules.pretix.rules import Candidate, Rank, base_key, candidates, sales_of
from app.modules.pretix.shares import weights_json, weights_of
from app.modules.statuses.service import in_phase
from app.shared.booking_texts import Values, render

#: The days after its end during which the worker still reads an Event (spec 003085).
AFTER_END_DAYS = 30


async def current_links(session: AsyncSession, organizer: str | None) -> Sequence[PretixEventLink]:
    """Return the links of the organizer of the connection (spec 003083)."""
    return (
        await session.scalars(select(PretixEventLink).where(PretixEventLink.organizer == organizer))
    ).all()


async def active_links(
    session: AsyncSession, organizer: str | None, today: date
) -> Sequence[PretixEventLink]:
    """Return the links of the organizer whose Event is open or ended at most 30 days ago.

    A link whose field `Einnahmen-Kostenstelle` has no complete read yet counts too, so the
    orders of an old Event are booked once (spec 003086).
    """
    last_day = func.coalesce(Event.ends_on, Event.starts_on)
    return (
        await session.scalars(
            select(PretixEventLink)
            .join(Event, Event.id == PretixEventLink.event_id)
            .where(
                PretixEventLink.organizer == organizer,
                or_(
                    in_phase(Event.status, "event", "open"),
                    last_day >= today - timedelta(days=AFTER_END_DAYS),
                    and_(
                        PretixEventLink.income_budget_id.is_not(None),
                        PretixEventLink.income_read_at.is_(None),
                    ),
                ),
            )
            .order_by(PretixEventLink.created_at)
        )
    ).all()


async def link_actor(session: AsyncSession, link: PretixEventLink) -> uuid.UUID | None:
    """The account of the links of a booking: who linked the pretix event, else the creator."""
    if link.created_by is not None:
        return link.created_by
    return await session.scalar(select(Event.created_by).where(Event.id == link.event_id))


async def _done(session: AsyncSession, slug: str) -> frozenset[tuple[str, str]]:
    """The keys of the booked payments and refunds of a pretix event."""
    rows = await session.execute(
        select(PretixBooking.source, PretixBooking.source_key).where(
            PretixBooking.slug == slug, PretixBooking.state == "booked"
        )
    )
    return frozenset((source, key) for source, key in rows.all())


def _is_done(done: frozenset[tuple[str, str]], item: Candidate) -> bool:
    """Tell whether the payment or refund is booked, also under the other kind of link.

    A share of a date is booked when the whole payment is, and the whole payment when a
    share of any date is, so a change between the whole series and its dates books nothing
    twice (spec 003086).
    """
    if (item.source, item.key) in done:
        return True
    base = base_key(item.key)
    if base != item.key:
        return (item.source, base) in done
    return any(source == item.source and base_key(key) == base for source, key in done)


async def _record(
    session: AsyncSession, slug: str, candidate: Candidate, result: uuid.UUID | str
) -> None:
    booked = isinstance(result, uuid.UUID)
    values = {
        "state": "booked" if booked else "failed",
        "expense_id": result if booked else None,
        "error": None if booked else result,
    }
    await session.execute(
        pg_insert(PretixBooking)
        .values(
            id=uuid.uuid4(), slug=slug, source=candidate.source, source_key=candidate.key, **values
        )
        .on_conflict_do_update(constraint="uq_pretix_booking_source", set_=values)
    )


def _entry(
    link: PretixEventLink,
    candidate: Candidate,
    actor: uuid.UUID,
    budget: uuid.UUID,
    row: PretixSettings,
) -> Entry:
    template = row.text_refund if candidate.source == "refund" else row.text_income
    values = Values(
        reference=candidate.code,
        code=candidate.code,
        id=candidate.key,
        event=link.subevent_name or link.name or link.slug,
    )
    return Entry(
        author="Pretix",
        kind=candidate.kind,
        budget_id=budget,
        amount=candidate.amount,
        on=candidate.on,
        text=render(template, values),
        reference=candidate.code,
        event=(link.event_id, actor),
    )


async def _result(
    session: AsyncSession,
    link: PretixEventLink,
    candidate: Candidate,
    actor: uuid.UUID | None,
    booking: tuple[uuid.UUID, PretixSettings, bool],
) -> uuid.UUID | str:
    budget, row, euro = booking
    if not euro:
        return "currency"
    if actor is None:
        return NO_ACTOR
    return await book(session, _entry(link, candidate, actor, budget, row))


async def _book_one(
    session: AsyncSession,
    link: PretixEventLink,
    candidate: Candidate,
    actor: uuid.UUID | None,
    booking: tuple[uuid.UUID, PretixSettings, bool],
) -> Outcome:
    result = await _result(session, link, candidate, actor, booking)
    await _record(session, link.slug, candidate, result)
    if isinstance(result, uuid.UUID):
        return Outcome(booked=1)
    return Outcome(failures=(Failure("pretix", candidate.source, candidate.key, result),))


async def _book(
    session: AsyncSession,
    link: PretixEventLink,
    wanted: Sequence[Candidate],
    row: PretixSettings,
    euro: bool,
) -> Outcome:
    budget = link.income_budget_id
    if budget is None:
        return Outcome()
    done = await _done(session, link.slug)
    open_ones = [item for item in wanted if not _is_done(done, item)]
    if not open_ones:
        return Outcome()
    actor = await link_actor(session, link)
    booking = (budget, row, euro)
    return joined([await _book_one(session, link, item, actor, booking) for item in open_ones])


async def _rank(client: PretixClient, link: PretixEventLink) -> Rank | None:
    """The place of each date of the series, the earliest first, for a link to a date."""
    if link.subevent_id is None:
        return None
    dates = await client.subevents(link.slug)
    return {item.id: place for place, item in enumerate(reversed(dates))}


async def _keep_dates(
    session: AsyncSession, link: PretixEventLink, orders: Sequence[Order], rank: Rank | None
) -> None:
    """Keep the weights of the dates of each order of a linked date (spec 003296)."""
    if link.subevent_id is None:
        return
    for order in orders:
        weights = weights_json(weights_of(order.positions, rank))
        await session.execute(
            pg_insert(PretixOrderDates)
            .values(
                id=uuid.uuid4(),
                organizer=link.organizer,
                slug=link.slug,
                code=order.code,
                weights=weights,
            )
            .on_conflict_do_update(
                constraint="uq_pretix_order_dates_code", set_={"weights": weights}
            )
        )


async def sync_link(
    session: AsyncSession,
    client: PretixClient,
    row: PretixSettings,
    link: PretixEventLink,
    now: datetime,
) -> Outcome:
    """Read the orders of one linked pretix event or date; store its sales, book its orders."""
    show = part_on(row, "sales")
    income = part_on(row, "income") and link.income_budget_id is not None
    if not show and not income:
        return Outcome()
    date = link.subevent_id
    try:
        orders = await client.orders(link.slug, date)
        rank = await _rank(client, link)
        currency = (await client.event(link.slug)).currency if income else None
        sales = (
            sales_of(
                await client.products(link.slug),
                await client.quotas(link.slug, date),
                orders,
                date,
                rank,
            )
            if show
            else None
        )
    except PretixError as exc:
        return Outcome(failures=(Failure("pretix", "read", link.slug, exc.code),))
    await _keep_dates(session, link, orders, rank)
    if sales is not None:
        await session.execute(
            update(PretixEventLink)
            .where(PretixEventLink.id == link.id)
            .values(sales=sales, sales_ok_at=now)
        )
    if not income:
        return Outcome()
    outcome = await _book(session, link, candidates(orders, date, rank), row, currency == CURRENCY)
    if not outcome.failures:
        await session.execute(
            update(PretixEventLink).where(PretixEventLink.id == link.id).values(income_read_at=now)
        )
    return outcome


async def sync_links(
    session: AsyncSession,
    client: PretixClient,
    row: PretixSettings,
    links: Sequence[PretixEventLink],
    now: datetime,
) -> Outcome:
    """Run `sync_link` for each link, one after the other."""
    return joined([await sync_link(session, client, row, link, now) for link in links])


async def failed_bookings(session: AsyncSession) -> Sequence[PretixBooking]:
    """Return the bookings of orders that failed, the newest first (spec 003086)."""
    return (
        await session.scalars(
            select(PretixBooking)
            .where(PretixBooking.state == "failed")
            .order_by(PretixBooking.updated_at.desc())
            .limit(200)
        )
    ).all()
