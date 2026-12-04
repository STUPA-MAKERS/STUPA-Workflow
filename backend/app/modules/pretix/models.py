"""ORM models of the pretix integration: the connection, the links and the booked orders."""

from __future__ import annotations

import uuid
from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.dialects.postgresql import JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin, UUIDPkMixin
from app.shared.sealed import Sealed

#: The sources of a booking: one payment, or one finished refund of an order (spec 003086).
BOOKING_SOURCES = ("payment", "refund")

#: The states of a booking row: `booked` has its booking, `failed` waits for the next run.
BOOKING_STATES = ("booked", "failed")


class PretixSettings(Base):
    """The connection to one organizer of a pretix instance (single row id=1).

    Attributes:
        base_url: The address of the instance, or NULL without a connection.
        organizer: The short name of the organizer.
        token: The token of a team of the organizer. No read of the API returns it
            (spec 003101).
        show_sales: The switch `Verkaufszahlen zeigen` (spec 003082).
        book_income: The switch `Einnahmen buchen`. The Mollie bookings follow it too
            ((spec 003097), 003103).
        text_income: The field `Text der Einnahme`, else NULL (spec 003243).
        text_refund: The field `Text der Erstattung`, else NULL (spec 003243).
    """

    __tablename__ = "pretix_settings"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, default=1)
    base_url: Mapped[str | None] = mapped_column(Text, nullable=True)
    organizer: Mapped[str | None] = mapped_column(Text, nullable=True)
    token: Mapped[str | None] = mapped_column(Sealed("pretix_settings.token"), nullable=True)
    show_sales: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    book_income: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)
    text_income: Mapped[str | None] = mapped_column(Text, nullable=True)
    text_refund: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (CheckConstraint("id = 1", name="singleton"),)


class PretixEventLink(UUIDPkMixin, CreatedAtMixin, Base):
    """The link of one Event to one pretix event or one date of a series (spec 003083).

    Attributes:
        event_id: The Event. Each Event links at most one pretix event.
        organizer: The organizer of the connection at the moment of the link. While the
            connection names a different organizer, the platform does not read, show or
            book the link (spec 003083).
        slug: The short name of the pretix event. Each pretix event of an organizer
            belongs to at most one Event, or each of its dates to at most one Event.
        name: The name of the pretix event at the moment of the link.
        date_from: The first day of the pretix event.
        subevent_id: The date of the series, else NULL for the whole pretix event. A
            series belongs either as a whole or date by date to Events; `set_link` checks it
            under a lock, because no unique key can.
        subevent_name: The name of the date at the moment of the link, else NULL.
        subevent_date: The first day of the date, else NULL.
        income_budget_id: The field `Einnahmen-Kostenstelle` (spec 003086), else NULL. The
            first run after it is set books every paid order, also the older ones.
        income_read_at: The moment of the newest read that booked every order with the
            current `Einnahmen-Kostenstelle` without a failure, else NULL. While it is NULL and
            the field is set, the worker reads the Event also after the 30 days of
            (spec 003085), so an old Event gets its orders booked once (spec 003086).
        sales: The sums and numbers of 003084 from the newest read that worked, else NULL.
        sales_ok_at: The moment of the newest read that worked.
        refreshed_at: The moment of the newest read by the action `Aktualisieren`.
        created_by: The account that set the link, else NULL.
    """

    __tablename__ = "pretix_event_link"

    event_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("event.id", ondelete="CASCADE"), unique=True
    )
    organizer: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text, server_default="")
    date_from: Mapped[date | None] = mapped_column(Date, nullable=True)
    subevent_id: Mapped[int | None] = mapped_column(Integer, nullable=True)
    subevent_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    subevent_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    income_budget_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("budget.id", ondelete="SET NULL"), nullable=True
    )
    sales: Mapped[dict[str, object] | None] = mapped_column(JSONB, nullable=True)
    sales_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    refreshed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    income_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("principal.id", ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        UniqueConstraint(
            "organizer",
            "slug",
            "subevent_id",
            name="uq_pretix_event_link_organizer_slug_date",
            postgresql_nulls_not_distinct=True,
        ),
    )


class PretixOrderDates(UUIDPkMixin, Base):
    """The weights of the dates of one order of a series (spec 003296).

    The read of a linked date keeps them, so a Mollie payment finds its dates by the code of
    its order (spec 003095). A row holds no personal value (spec 003088).

    Attributes:
        organizer: The organizer of the order.
        slug: The pretix event of the order.
        code: The code of the order.
        weights: A list of `[date id, weight]`, the earliest date first.
    """

    __tablename__ = "pretix_order_dates"

    organizer: Mapped[str] = mapped_column(Text)
    slug: Mapped[str] = mapped_column(Text)
    code: Mapped[str] = mapped_column(Text)
    weights: Mapped[list[list[str | int]]] = mapped_column(JSONB)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        UniqueConstraint("organizer", "slug", "code", name="uq_pretix_order_dates_code"),
    )


class PretixBooking(UUIDPkMixin, CreatedAtMixin, Base):
    """One payment or one refund of an order that the platform booked (spec 003086).

    The unique key keeps one row per payment and refund, so a second run never books twice.
    The row has no foreign key to its link: it stays after an unlink, so a new link of
    the same pretix event books nothing again.

    Attributes:
        slug: The pretix event of the order.
        source: One of `BOOKING_SOURCES`.
        source_key: The code of the order with the id of the payment (`ABC12-P1`) or of
            the refund (`ABC12-1`).
        state: One of `BOOKING_STATES`.
        expense_id: The booking, else NULL. A deleted booking keeps the row.
        error: The short cause of the newest failure, never a text of an exception.
    """

    __tablename__ = "pretix_booking"

    slug: Mapped[str] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    source_key: Mapped[str] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text)
    expense_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("budget_expense.id", ondelete="SET NULL"), nullable=True
    )
    error: Mapped[str | None] = mapped_column(Text, nullable=True)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now()
    )

    __table_args__ = (
        CheckConstraint("source IN ('payment','refund')", name="source"),
        CheckConstraint("state IN ('booked','failed')", name="state"),
        UniqueConstraint("slug", "source", "source_key", name="uq_pretix_booking_source"),
        Index("ix_pretix_booking_failed", "state"),
    )
