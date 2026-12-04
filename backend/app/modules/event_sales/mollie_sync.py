"""The read of the Mollie money data and its bookings.

`read_mollie` reads the new payments, refunds, chargebacks, settlements and the fee of
each payment (spec 003094). Mollie lists the newest first, so a read
stops at the first page whose rows the platform already holds in a final state. Each part
reads on its own: a failed part keeps its stored data, stops no other part and names its
cause on the connection.

`book_mollie` books, while the switch `Einnahmen buchen` is on (spec 003082): each paid out
settlement with its fees on the field `Gebühren-Kostenstelle`, one sub-booking per Event
that has a payment in it plus one for the rest, and the sum always equals the costs of the
settlement (spec 003097); and each paid payment whose metadata names no pretix organizer and
event, its refunds and its chargebacks on the field `Kostenstelle für Zahlungen ohne
Veranstaltung` (spec 003103). A payment of a pretix shop is never booked here, because
pretix books its order (spec 003086): one that no Event of the organizer of the connection
links waits with the cause `pretix_event_unlinked` on the admin page and is left out of
the result of a run (spec 003104). A chargeback of a payment of an Event is
no booking here either, because pretix records it as an external refund of the order
(spec 003242). A payment belongs to an Event only by its pretix metadata (spec 003095): to
the Event of the whole pretix event, or with the share of each date (spec 003296) to the
Events of the dates of its order, which the pretix read keeps.
Only an amount in euro becomes a booking (spec 003241). The texts come from the admin
templates (spec 003243).

No function here commits. The worker and the router own the transaction.
"""

from __future__ import annotations

import uuid
from collections.abc import Awaitable, Callable, Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import datetime
from decimal import Decimal
from typing import Literal

from sqlalchemy import delete, select, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.event_sales.booking import CURRENCY, NO_ACTOR, Entry, Part, book
from app.modules.event_sales.outcome import Failure, Outcome, joined
from app.modules.event_sales.pretix_sync import current_links, link_actor
from app.modules.mollie.client import (
    Fee,
    Known,
    MollieClient,
    MollieError,
    Move,
    Payment,
    Settlement,
)
from app.modules.mollie.models import (
    MollieBooking,
    MollieMove,
    MolliePayment,
    MollieSettings,
    MollieSettlement,
)
from app.modules.pretix.connection import part_on
from app.modules.pretix.models import PretixEventLink, PretixOrderDates, PretixSettings
from app.modules.pretix.shares import Weights, split, weights_from
from app.shared.booking_texts import Values, render

#: The payment statuses that never change again.
FINAL_PAYMENT = ("failed", "canceled", "expired")
#: The status of a refund that Mollie finished.
REFUNDED = "refunded"
#: The statuses of a refund that never change again.
FINAL_REFUND = ("refunded", "failed", "canceled")
#: The cause of a payment of the organizer whose pretix event no Event links (spec 003103).
UNLINKED = "pretix_event_unlinked"
#: The cause of a settlement whose Event fees are more than its costs (spec 003097).
FEES_EXCEED = "fees_exceed_costs"

#: The parts of a read (spec 003094).
ReadPart = Literal["payments", "refunds", "chargebacks", "settlements", "fees"]
#: The status of a settlement that Mollie paid out.
PAID_OUT = "paidout"
#: The parts a settlement booking needs in full: its payments and their fees (spec 003097).
FEE_PARTS: frozenset[str] = frozenset({"payments", "settlements", "fees"})

type Row = Mapping[str, object]


def _ids(rows: Iterable[Row]) -> frozenset[str]:
    return frozenset(value for row in rows if isinstance(value := row.get("id"), str))


async def _final_payments(session: AsyncSession) -> frozenset[str]:
    """The payments that a read need not read again.

    A payment of a pretix shop without a kept order code is read again once, so it gets the
    code of its order (spec 003095); a payment whose metadata has no code keeps `""`.
    """
    rows = await session.scalars(
        select(MolliePayment.id).where(
            (MolliePayment.settlement_id.is_not(None)) | MolliePayment.status.in_(FINAL_PAYMENT),
            MolliePayment.organizer.is_(None) | MolliePayment.order_code.is_not(None),
        )
    )
    return frozenset(rows.all())


async def _final_moves(session: AsyncSession) -> frozenset[str]:
    rows = await session.scalars(
        select(MollieMove.id).where(
            MollieMove.settlement_id.is_not(None)
            | ((MollieMove.kind == "refund") & MollieMove.status.in_(FINAL_REFUND))
        )
    )
    return frozenset(rows.all())


async def _final_settlements(session: AsyncSession) -> frozenset[str]:
    rows = await session.scalars(
        select(MollieSettlement.id).where(MollieSettlement.status == PAID_OUT)
    )
    return frozenset(rows.all())


async def _fee_known(session: AsyncSession) -> frozenset[str]:
    rows = await session.scalars(select(MolliePayment.id).where(MolliePayment.fee.is_not(None)))
    return frozenset(rows.all())


def _transactions_known(known: frozenset[str]) -> Known:
    def check(rows: tuple[Row, ...]) -> bool:
        payment_ids = [
            context.get("paymentId")
            for row in rows
            if row.get("type") == "payment" and isinstance(context := row.get("context"), dict)
        ]
        return all(isinstance(pid, str) and pid in known for pid in payment_ids)

    return check


async def _store_payments(session: AsyncSession, payments: Sequence[Payment]) -> None:
    for payment in payments:
        values = {
            "amount": payment.amount,
            "currency": payment.currency,
            "status": payment.status,
            "created": payment.created_at,
            "paid_at": payment.paid_at,
            "settlement_id": payment.settlement_id,
            "organizer": payment.organizer,
            "event_slug": payment.event,
            "order_code": (payment.order or "") if payment.organizer else None,
        }
        await session.execute(
            pg_insert(MolliePayment)
            .values(id=payment.id, **values)
            .on_conflict_do_update(index_elements=[MolliePayment.id], set_=values)
        )


async def _store_moves(session: AsyncSession, moves: Sequence[Move]) -> None:
    for move in moves:
        values = {
            "kind": move.kind,
            "payment_id": move.payment_id,
            "amount": move.amount,
            "currency": move.currency,
            "status": move.status,
            "at": move.at,
            "settlement_id": move.settlement_id,
        }
        await session.execute(
            pg_insert(MollieMove)
            .values(id=move.id, **values)
            .on_conflict_do_update(index_elements=[MollieMove.id], set_=values)
        )


async def _store_settlements(session: AsyncSession, settlements: Sequence[Settlement]) -> None:
    for item in settlements:
        values = {
            "reference": item.reference,
            "status": item.status,
            "settled_at": item.settled_at,
            "amount": item.amount,
            "currency": item.currency,
            "fees": item.fees,
        }
        await session.execute(
            pg_insert(MollieSettlement)
            .values(id=item.id, **values)
            .on_conflict_do_update(index_elements=[MollieSettlement.id], set_=values)
        )


async def _store_fees(session: AsyncSession, fees: Sequence[Fee]) -> None:
    for fee in fees:
        await session.execute(
            update(MolliePayment).where(MolliePayment.id == fee.payment_id).values(fee=fee.fee)
        )


async def _mark_read(session: AsyncSession, **values: object) -> None:
    """Keep the moment or the cause of the newest read on the connection (spec 003094)."""
    await session.execute(update(MollieSettings).where(MollieSettings.id == 1).values(**values))


async def _part[T](
    part: ReadPart,
    read: Callable[[], Awaitable[T]],
    store: Callable[[T], Awaitable[None]],
) -> Failure | None:
    """Read and store one part; return its failure, and keep the stored data on a failure."""
    try:
        found = await read()
    except MollieError as exc:
        return Failure("mollie", "read", part, exc.code)
    await store(found)
    return None


async def read_mollie(session: AsyncSession, client: MollieClient, now: datetime) -> Outcome:
    """Read the new money data of Mollie part by part and store it (spec 003094)."""
    final_payments = await _final_payments(session)
    final_moves = await _final_moves(session)
    final_settlements = await _final_settlements(session)
    fee_known = await _fee_known(session)

    async def store_fees(fees: Sequence[Fee]) -> None:
        await session.flush()
        await _store_fees(session, fees)

    failures = [
        found
        for found in (
            await _part(
                "payments",
                lambda: client.payments(lambda rows: _ids(rows) <= final_payments),
                lambda rows: _store_payments(session, rows),
            ),
            await _part(
                "refunds",
                lambda: client.refunds(lambda rows: _ids(rows) <= final_moves),
                lambda rows: _store_moves(session, rows),
            ),
            await _part(
                "chargebacks",
                lambda: client.chargebacks(lambda rows: _ids(rows) <= final_moves),
                lambda rows: _store_moves(session, rows),
            ),
            await _part(
                "settlements",
                lambda: client.settlements(lambda rows: _ids(rows) <= final_settlements),
                lambda rows: _store_settlements(session, rows),
            ),
            await _part("fees", lambda: client.fees(_transactions_known(fee_known)), store_fees),
        )
        if found is not None
    ]
    causes = ",".join(f"{item.key}:{item.cause}" for item in failures)
    await _mark_read(
        session, **({"read_error": causes} if failures else {"read_ok_at": now, "read_error": None})
    )
    return Outcome(failures=tuple(failures))


@dataclass(frozen=True, slots=True)
class Links:
    """The links of the Events to the pretix events of the connection, by slug.

    Attributes:
        organizer: The organizer of the connection.
        by_slug: The links of each pretix event: one for the whole event, or one per date.
        dates: The weights of the dates of each kept order, by slug and code (spec 003296).
    """

    organizer: str | None
    by_slug: Mapping[str, Sequence[PretixEventLink]]
    dates: Mapping[tuple[str, str], Weights] = field(default_factory=dict[tuple[str, str], Weights])

    def shares(
        self, payment: MolliePayment, amount: Decimal
    ) -> tuple[tuple[PretixEventLink, Decimal], ...]:
        """Return each Event link of a payment with its share of the amount (spec 003095).

        The link of the whole pretix event takes the whole amount. The links of the dates
        take the shares of the dates of the order; a date without a link takes nothing.
        """
        if not self.mine(payment.organizer) or payment.event_slug is None:
            return ()
        rows = self.by_slug.get(payment.event_slug, ())
        whole = next((row for row in rows if row.subevent_id is None), None)
        if whole is not None:
            return ((whole, amount),)
        weights = self.dates.get((payment.event_slug, payment.order_code or ""))
        if not weights:
            return ()
        split_up = split(amount, weights)
        return tuple(
            (row, split_up[row.subevent_id])
            for row in rows
            if row.subevent_id is not None and row.subevent_id in split_up
        )

    def belongs(self, payment: MolliePayment) -> bool:
        """Tell whether a payment belongs to at least one Event (spec 003095)."""
        if not self.mine(payment.organizer) or payment.event_slug is None:
            return False
        rows = self.by_slug.get(payment.event_slug, ())
        if any(row.subevent_id is None for row in rows):
            return True
        weights = dict(self.dates.get((payment.event_slug, payment.order_code or ""), ()))
        return any(weights.get(row.subevent_id or 0, Decimal(0)) > 0 for row in rows)

    def mine(self, organizer: str | None) -> bool:
        """Tell whether the metadata names the organizer of the connection (spec 003103)."""
        return self.organizer is not None and organizer == self.organizer


async def links_of(session: AsyncSession, pretix: PretixSettings) -> Links:
    """Read the links of the Events to the pretix events of the connection and the dates."""
    rows = await current_links(session, pretix.organizer)
    by_slug: dict[str, list[PretixEventLink]] = {}
    for row in rows:
        by_slug.setdefault(row.slug, []).append(row)
    dated = {row.slug for row in rows if row.subevent_id is not None}
    kept = (
        (
            await session.scalars(
                select(PretixOrderDates).where(
                    PretixOrderDates.organizer == pretix.organizer,
                    PretixOrderDates.slug.in_(dated),
                )
            )
        ).all()
        if dated
        else ()
    )
    return Links(
        organizer=pretix.organizer,
        by_slug=by_slug,
        dates={(item.slug, item.code): weights_from(item.weights) for item in kept},
    )


@dataclass(frozen=True, slots=True)
class Texts:
    """The admin templates of the Mollie bookings (spec 003243)."""

    fees: str | None
    unassigned: str | None
    refund: str | None
    chargeback: str | None

    @staticmethod
    def of(row: MollieSettings) -> Texts:
        """Read the templates of the connection."""
        return Texts(row.text_fees, row.text_unassigned, row.text_refund, row.text_chargeback)


async def _booked(session: AsyncSession, source: str) -> frozenset[str]:
    rows = await session.scalars(
        select(MollieBooking.source_id).where(
            MollieBooking.source == source, MollieBooking.state == "booked"
        )
    )
    return frozenset(rows.all())


async def _record(
    session: AsyncSession, source: str, source_id: str, result: uuid.UUID | str
) -> Outcome:
    booked = isinstance(result, uuid.UUID)
    values = {
        "state": "booked" if booked else "failed",
        "expense_id": result if booked else None,
        "error": None if booked else result,
    }
    await session.execute(
        pg_insert(MollieBooking)
        .values(id=uuid.uuid4(), source=source, source_id=source_id, **values)
        .on_conflict_do_update(constraint="uq_mollie_booking_source", set_=values)
    )
    if isinstance(result, uuid.UUID):
        return Outcome(booked=1)
    return Outcome(failures=(Failure("mollie", source, source_id, result),))


async def _forget_failures(session: AsyncSession, source: str, ids: Iterable[str]) -> None:
    """Drop the failures of sources that this rule no longer books."""
    keys = tuple(ids)
    if keys:
        await session.execute(
            delete(MollieBooking).where(
                MollieBooking.source == source,
                MollieBooking.state == "failed",
                MollieBooking.source_id.in_(keys),
            )
        )


async def _book_or_fail(
    session: AsyncSession, source: str, source_id: str, currency: str, entry: Entry
) -> Outcome:
    """Book an entry in euro only (spec 003241); record the result."""
    result = await book(session, entry) if currency == CURRENCY else "currency"
    return await _record(session, source, source_id, result)


def from_pretix(payment: MolliePayment) -> bool:
    """Tell whether the metadata of a payment names a pretix organizer and event (spec 003103)."""
    return bool(payment.organizer and payment.event_slug)


async def _book_unassigned(
    session: AsyncSession, budget: uuid.UUID, links: Links, texts: Texts
) -> Outcome:
    payments = (
        await session.scalars(select(MolliePayment).where(MolliePayment.paid_at.is_not(None)))
    ).all()
    linked = [item.id for item in payments if links.belongs(item)]
    await _forget_failures(session, "payment", linked)
    unlinked = [item for item in payments if from_pretix(item) and not links.belongs(item)]
    loose = {item.id: item for item in payments if not from_pretix(item)}
    done_payments = await _booked(session, "payment")
    for item in unlinked:
        if item.id not in done_payments and item.amount > 0:
            await _record(session, "payment", item.id, UNLINKED)
    paid = [
        await _book_or_fail(
            session,
            "payment",
            item.id,
            item.currency,
            Entry(
                author="Mollie",
                kind="income",
                budget_id=budget,
                amount=item.amount,
                on=item.paid_at.date() if item.paid_at else None,
                text=render(texts.unassigned, Values(reference=item.id, id=item.id)),
                reference=item.id,
            ),
        )
        for item in loose.values()
        if item.id not in done_payments and item.amount > 0
    ]
    moves = (
        await session.scalars(select(MollieMove).where(MollieMove.payment_id.in_(tuple(loose))))
    ).all()
    done_moves = {
        "refund": await _booked(session, "refund"),
        "chargeback": await _booked(session, "chargeback"),
    }
    back = [
        await _book_or_fail(
            session,
            move.kind,
            move.id,
            move.currency,
            Entry(
                author="Mollie",
                kind="expense",
                budget_id=budget,
                amount=move.amount,
                on=move.at.date() if move.at else None,
                text=render(
                    texts.refund if move.kind == "refund" else texts.chargeback,
                    Values(reference=move.id, id=move.id),
                ),
                reference=move.id,
            ),
        )
        for move in moves
        if move.id not in done_moves[move.kind]
        and move.amount > 0
        and (move.kind == "chargeback" or move.status == REFUNDED)
    ]
    return joined(paid + back)


async def _parts(
    session: AsyncSession, settlement: MollieSettlement, links: Links, texts: Texts
) -> tuple[Part, ...] | str:
    """The sub-bookings of a settlement: the fees of each Event and the rest (spec 003097).

    The parts always add up to the costs of the settlement. When the fees of the Events
    are more than the costs, the settlement gets the cause `fees_exceed_costs`.
    """
    payments = (
        await session.scalars(
            select(MolliePayment).where(MolliePayment.settlement_id == settlement.id)
        )
    ).all()
    pairs = [
        (link, share)
        for item in payments
        if item.fee
        for link, share in links.shares(item, item.fee)
        if share
    ]
    event_links = {link.event_id: link for link, _fee in pairs}
    shares = {
        event_id: (
            link,
            sum((fee for other, fee in pairs if other.event_id == event_id), Decimal(0)),
        )
        for event_id, link in event_links.items()
    }
    if not shares:
        return ()
    rest = settlement.fees - sum((fee for _link, fee in shares.values()), Decimal(0))
    if rest < 0:
        return FEES_EXCEED
    actors = {
        event_id: await link_actor(session, link) for event_id, (link, _fee) in shares.items()
    }
    if any(actor is None for actor in actors.values()):
        return NO_ACTOR
    reference = settlement.reference
    events = tuple(
        Part(
            amount=fee,
            text=render(
                texts.fees,
                Values(reference=reference, event=link.subevent_name or link.name or link.slug),
            ),
            event=(event_id, actor),
        )
        for event_id, (link, fee) in shares.items()
        if (actor := actors[event_id]) is not None
    )
    other = (
        (Part(amount=rest, text=render(texts.fees, Values(reference=reference)), event=None),)
        if rest > 0
        else ()
    )
    return events + other


async def _book_settlement(
    session: AsyncSession,
    settlement: MollieSettlement,
    budget: uuid.UUID,
    links: Links,
    texts: Texts,
) -> Outcome:
    parts = await _parts(session, settlement, links, texts)
    if isinstance(parts, str):
        return await _record(session, "settlement", settlement.id, parts)
    return await _book_or_fail(
        session,
        "settlement",
        settlement.id,
        settlement.currency,
        Entry(
            author="Mollie",
            kind="expense",
            budget_id=budget,
            amount=settlement.fees,
            on=settlement.settled_at.date() if settlement.settled_at else None,
            text=render(texts.fees, Values(reference=settlement.reference)),
            reference=settlement.reference,
            parts=parts,
        ),
    )


async def _fees_pending(session: AsyncSession) -> frozenset[str]:
    """The settlements with a payment whose fee is not read yet (spec 003097)."""
    rows = await session.scalars(
        select(MolliePayment.settlement_id)
        .where(MolliePayment.settlement_id.is_not(None), MolliePayment.fee.is_(None))
        .distinct()
    )
    return frozenset(str(item) for item in rows.all() if item is not None)


async def _book_fees(
    session: AsyncSession, budget: uuid.UUID, links: Links, texts: Texts
) -> Outcome:
    """Book each paid out settlement whose fees are all read.

    A settlement with a payment whose fee is still unknown waits for a later run, so its
    split between the Events is right once it is booked (spec 003097).
    """
    done = await _booked(session, "settlement") | await _fees_pending(session)
    settlements = (
        await session.scalars(
            select(MollieSettlement).where(
                MollieSettlement.status == PAID_OUT, MollieSettlement.fees > 0
            )
        )
    ).all()
    return joined(
        [
            await _book_settlement(session, item, budget, links, texts)
            for item in settlements
            if item.id not in done
        ]
    )


async def book_mollie(
    session: AsyncSession,
    row: MollieSettings,
    pretix: PretixSettings,
    read: Outcome | None = None,
) -> Outcome:
    """Book the settlements and the payments without an Event (spec 003097, 003103).

    A chargeback of a payment of an Event is no booking here: pretix records it as an
    external refund of the order, and the pretix bookings take it (spec 003242).

    `read` is the outcome of the read of this run. When its payments, settlements or fees
    part failed, no settlement is booked in this run: its fees may be incomplete, and a
    booked settlement is never booked again (spec 003097).
    """
    if not part_on(pretix, "income"):
        return Outcome()
    links = await links_of(session, pretix)
    texts = Texts.of(row)
    complete = read is None or not any(
        item.source == "read" and item.key in FEE_PARTS for item in read.failures
    )
    fees = (
        await _book_fees(session, row.fee_budget_id, links, texts)
        if row.fee_budget_id is not None and complete
        else Outcome()
    )
    loose = (
        await _book_unassigned(session, row.unassigned_budget_id, links, texts)
        if row.unassigned_budget_id is not None
        else Outcome()
    )
    return fees + loose


async def failed_bookings(session: AsyncSession) -> Sequence[MollieBooking]:
    """Return the Mollie bookings that failed, the newest first (spec 003097)."""
    return (
        await session.scalars(
            select(MollieBooking)
            .where(MollieBooking.state == "failed")
            .order_by(MollieBooking.updated_at.desc())
            .limit(200)
        )
    ).all()
