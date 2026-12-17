"""The tables of the feature Personal (spec 003604, 003605, 003610, 003611, 003619, 003628).

One employment belongs to one account. Its value sets, start values, time entries,
absences, months and corrections hang on it and go with it. The absence kinds, the free
days and the one row of the settings belong to the installation, not to a person.
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    Boolean,
    CheckConstraint,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    UniqueConstraint,
    text,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, TimestampMixin, UUIDPkMixin

_PRINCIPAL = "principal.id"
_EMPLOYMENT = "staff_employment.id"
_REASON = "reason IS NULL OR length(btrim(reason)) BETWEEN 1 AND 500"


class StaffEmployment(UUIDPkMixin, TimestampMixin, Base):
    """The employment of one account (spec 003604). An account has at most one."""

    __tablename__ = "staff_employment"

    principal_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey(_PRINCIPAL, ondelete="RESTRICT"), unique=True
    )
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date | None] = mapped_column(Date, nullable=True)

    __table_args__ = (CheckConstraint("ends_on IS NULL OR ends_on >= starts_on", name="span"),)


class StaffValueSet(UUIDPkMixin, TimestampMixin, Base):
    """The SOLL per weekday and the vacation days from a date (spec 003604).

    Attributes:
        soll_minutes: Seven values, Monday to Sunday.
    """

    __tablename__ = "staff_value_set"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    valid_from: Mapped[date] = mapped_column(Date)
    soll_minutes: Mapped[list[int]] = mapped_column(ARRAY(Integer))
    vacation_days: Mapped[Decimal] = mapped_column(Numeric(5, 1))

    __table_args__ = (
        UniqueConstraint("employment_id", "valid_from", name="uq_staff_value_set_from"),
        CheckConstraint("cardinality(soll_minutes) = 7", name="week"),
        CheckConstraint("0 <= ALL(soll_minutes) AND 1440 >= ALL(soll_minutes)", name="soll"),
        CheckConstraint("vacation_days >= 0", name="vacation"),
    )


class StaffEntitlement(UUIDPkMixin, TimestampMixin, Base):
    """The confirmed entitlement of one partial calendar year (spec 003617)."""

    __tablename__ = "staff_entitlement"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    year: Mapped[int] = mapped_column(SmallInteger)
    days: Mapped[Decimal] = mapped_column(Numeric(5, 1))

    __table_args__ = (
        UniqueConstraint("employment_id", "year", name="uq_staff_entitlement_year"),
        CheckConstraint("days >= 0", name="days"),
    )


class StaffStartValue(UUIDPkMixin, TimestampMixin, Base):
    """The balances of an employment at a date (spec 003618)."""

    __tablename__ = "staff_start_value"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    on_date: Mapped[date] = mapped_column(Date)
    credit_minutes: Mapped[int] = mapped_column(Integer)
    vacation_days: Mapped[Decimal] = mapped_column(Numeric(5, 1))

    __table_args__ = (
        UniqueConstraint("employment_id", "on_date", name="uq_staff_start_value_date"),
    )


class StaffTimeEntry(UUIDPkMixin, TimestampMixin, Base):
    """One time entry (spec 003605, 003606).

    Attributes:
        day: The day of the begin in the time zone of the platform.
        ends_at: NULL while the employee is clocked in.
        auto_end: The worker ended the entry at 23:59 (spec 003606).
    """

    __tablename__ = "staff_time_entry"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    day: Mapped[date] = mapped_column(Date)
    begins_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    break_minutes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    auto_end: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    __table_args__ = (
        CheckConstraint(
            "ends_at IS NULL OR "
            "(ends_at > begins_at AND ends_at <= begins_at + interval '24 hours')",
            name="span",
        ),
        CheckConstraint("break_minutes >= 0", name="break"),
        CheckConstraint("remark IS NULL OR length(remark) <= 500", name="remark"),
        Index("ix_staff_time_entry_day", "employment_id", "day"),
        Index(
            "uq_staff_time_entry_open",
            "employment_id",
            unique=True,
            postgresql_where=text("ends_at IS NULL"),
        ),
    )


class StaffAbsenceKind(UUIDPkMixin, TimestampMixin, Base):
    """One kind of absence with its effect (spec 003610). No code names a kind."""

    __tablename__ = "staff_absence_kind"

    name: Mapped[str] = mapped_column(Text)
    effect: Mapped[str] = mapped_column(Text)
    needs_decision: Mapped[bool] = mapped_column(Boolean)
    active: Mapped[bool] = mapped_column(Boolean, default=True, server_default=text("true"))

    __table_args__ = (
        CheckConstraint("length(btrim(name)) BETWEEN 1 AND 100", name="name"),
        CheckConstraint(
            "effect IN ('vacation', 'time_off', 'ist_equals_soll', 'none')", name="effect"
        ),
    )


class StaffAbsence(UUIDPkMixin, TimestampMixin, Base):
    """One absence or request (spec 003611, 003612, 003615).

    Attributes:
        state: ``requested``, ``approved``, ``rejected``, ``withdrawn`` or ``cancelled``.
            Only ``approved`` books.
        certificate: A certificate exists (spec 003615). No diagnosis is stored.
        reason: The reason of a rejection or of a correction.
    """

    __tablename__ = "staff_absence"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    kind_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("staff_absence_kind.id", ondelete="RESTRICT")
    )
    first_day: Mapped[date] = mapped_column(Date)
    last_day: Mapped[date] = mapped_column(Date)
    first_half: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    last_half: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    remark: Mapped[str | None] = mapped_column(Text, nullable=True)
    certificate: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    state: Mapped[str] = mapped_column(Text)
    requested_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(_PRINCIPAL, ondelete="SET NULL"), nullable=True
    )
    decided_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(_PRINCIPAL, ondelete="SET NULL"), nullable=True
    )
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document.id", ondelete="SET NULL"), nullable=True
    )
    document_pending: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )

    __table_args__ = (
        CheckConstraint("last_day >= first_day", name="span"),
        CheckConstraint("remark IS NULL OR length(remark) <= 500", name="remark"),
        CheckConstraint(_REASON, name="reason"),
        CheckConstraint(
            "state IN ('requested', 'approved', 'rejected', 'withdrawn', 'cancelled')",
            name="state",
        ),
        Index("ix_staff_absence_span", "employment_id", "first_day", "last_day"),
        Index("ix_staff_absence_state", "state"),
    )


class StaffMonth(UUIDPkMixin, TimestampMixin, Base):
    """The state of one month of an employment (spec 003619, 003620).

    A month without a row is ``open``. ``fixes`` lists the corrections of the signed-off
    month, each with its time, the name of its person and its reason (spec 003621).
    """

    __tablename__ = "staff_month"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    year: Mapped[int] = mapped_column(SmallInteger)
    month: Mapped[int] = mapped_column(SmallInteger)
    state: Mapped[str] = mapped_column(Text)
    closed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(_PRINCIPAL, ondelete="SET NULL"), nullable=True
    )
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    signed_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(_PRINCIPAL, ondelete="SET NULL"), nullable=True
    )
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    reason: Mapped[str | None] = mapped_column(Text, nullable=True)
    document_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("document.id", ondelete="SET NULL"), nullable=True
    )
    document_pending: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default=text("false")
    )
    fixes: Mapped[list[dict[str, str]]] = mapped_column(
        JSONB, default=list, server_default=text("'[]'::jsonb")
    )

    __table_args__ = (
        UniqueConstraint("employment_id", "year", "month", name="uq_staff_month"),
        CheckConstraint("month BETWEEN 1 AND 12", name="month"),
        CheckConstraint("state IN ('open', 'closed', 'signed_off')", name="state"),
        CheckConstraint(_REASON, name="reason"),
    )


class StaffCorrection(UUIDPkMixin, TimestampMixin, Base):
    """A correction of a balance with its reason (spec 003616)."""

    __tablename__ = "staff_correction"

    employment_id: Mapped[uuid.UUID] = mapped_column(ForeignKey(_EMPLOYMENT, ondelete="CASCADE"))
    on_date: Mapped[date] = mapped_column(Date)
    credit_minutes: Mapped[int] = mapped_column(Integer, default=0, server_default="0")
    vacation_days: Mapped[Decimal] = mapped_column(Numeric(5, 1), default=0, server_default="0")
    reason: Mapped[str] = mapped_column(Text)
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey(_PRINCIPAL, ondelete="SET NULL"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("length(btrim(reason)) BETWEEN 1 AND 500", name="reason"),
        Index("ix_staff_correction_date", "employment_id", "on_date"),
    )


class StaffFreeDay(UUIDPkMixin, TimestampMixin, Base):
    """One entry of the list of free days (spec 003608).

    Attributes:
        removed: A person deleted this date of the preset. The row stays so the preset
            does not add the date again; it lowers no SOLL.
    """

    __tablename__ = "staff_free_day"

    on_date: Mapped[date] = mapped_column(Date, unique=True)
    name: Mapped[str] = mapped_column(Text)
    half: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))
    removed: Mapped[bool] = mapped_column(Boolean, default=False, server_default=text("false"))

    __table_args__ = (CheckConstraint("length(name) <= 100", name="name"),)


class StaffSettings(Base):
    """The one row of the settings of the feature (spec 003636).

    Attributes:
        region: The code of the region whose public holidays fill the list, or NULL.
        hints: The optional text of each mark, by its case (spec 003609).
        preset_years: The years that the preset already filled (spec 003608).
    """

    __tablename__ = "staff_settings"

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, default=1)
    region: Mapped[str | None] = mapped_column(Text, nullable=True)
    first_work: Mapped[int] = mapped_column(Integer, default=360, server_default="360")
    first_break: Mapped[int] = mapped_column(Integer, default=30, server_default="30")
    second_work: Mapped[int] = mapped_column(Integer, default=540, server_default="540")
    second_break: Mapped[int] = mapped_column(Integer, default=45, server_default="45")
    day_work: Mapped[int] = mapped_column(Integer, default=600, server_default="600")
    retention_years: Mapped[int] = mapped_column(SmallInteger, default=2, server_default="2")
    hints: Mapped[dict[str, str]] = mapped_column(
        JSONB, default=dict, server_default=text("'{}'::jsonb")
    )
    preset_years: Mapped[list[int]] = mapped_column(
        ARRAY(Integer), default=list, server_default=text("'{}'::integer[]")
    )

    __table_args__ = (
        CheckConstraint("id = 1", name="one_row"),
        CheckConstraint("retention_years >= 1", name="retention"),
    )
