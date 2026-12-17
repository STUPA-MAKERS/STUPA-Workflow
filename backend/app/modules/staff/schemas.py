"""The request and response bodies of the feature Personal."""

from __future__ import annotations

from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import Field, model_validator

from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

Minutes = Annotated[int, Field(ge=0, le=1440)]
Days = Annotated[Decimal, Field(ge=0, le=366, max_digits=5, decimal_places=1)]
Reason = Annotated[str, Field(min_length=1, max_length=500)]
Remark = Annotated[str, Field(max_length=500)]
EffectName = Literal["vacation", "time_off", "ist_equals_soll", "none"]
MonthState = Literal["open", "closed", "signed_off"]


class ValueSetIn(FrozenStrictCamelModel, frozen=True):
    """A value set of an employment (spec 003604)."""

    valid_from: date = Field(alias="validFrom")
    soll_minutes: Annotated[list[Minutes], Field(min_length=7, max_length=7)] = Field(
        alias="sollMinutes"
    )
    vacation_days: Days = Field(alias="vacationDays")


class ValueSetOut(FrozenCamelModel, frozen=True):
    """A stored value set."""

    id: UUID
    valid_from: date = Field(serialization_alias="validFrom")
    soll_minutes: list[int] = Field(serialization_alias="sollMinutes")
    vacation_days: Decimal = Field(serialization_alias="vacationDays")


class EmploymentCreate(FrozenStrictCamelModel, frozen=True):
    """A new employment with its first value set."""

    principal_id: UUID = Field(alias="principalId")
    starts_on: date = Field(alias="startsOn")
    ends_on: date | None = Field(default=None, alias="endsOn")
    values: ValueSetIn

    @model_validator(mode="after")
    def _span(self) -> EmploymentCreate:
        if self.ends_on is not None and self.ends_on < self.starts_on:
            raise ValueError("the end is before the start")
        return self


class EmploymentUpdate(FrozenStrictCamelModel, frozen=True):
    """The start and the end of an employment."""

    starts_on: date = Field(alias="startsOn")
    ends_on: date | None = Field(default=None, alias="endsOn")

    @model_validator(mode="after")
    def _span(self) -> EmploymentUpdate:
        if self.ends_on is not None and self.ends_on < self.starts_on:
            raise ValueError("the end is before the start")
        return self


class StartValueIn(FrozenStrictCamelModel, frozen=True):
    """Start values of an employment (spec 003618)."""

    on_date: date = Field(alias="onDate")
    credit_minutes: Annotated[int, Field(ge=-600_000, le=600_000)] = Field(alias="creditMinutes")
    vacation_days: Annotated[Decimal, Field(ge=-366, le=366, max_digits=5, decimal_places=1)] = (
        Field(alias="vacationDays")
    )


class StartValueOut(FrozenCamelModel, frozen=True):
    """Stored start values."""

    id: UUID
    on_date: date = Field(serialization_alias="onDate")
    credit_minutes: int = Field(serialization_alias="creditMinutes")
    vacation_days: Decimal = Field(serialization_alias="vacationDays")


class CorrectionIn(FrozenStrictCamelModel, frozen=True):
    """A correction of a balance (spec 003616)."""

    on_date: date = Field(alias="onDate")
    credit_minutes: Annotated[int, Field(ge=-600_000, le=600_000)] = Field(
        default=0, alias="creditMinutes"
    )
    vacation_days: Annotated[Decimal, Field(ge=-366, le=366, max_digits=5, decimal_places=1)] = (
        Field(default=Decimal(0), alias="vacationDays")
    )
    reason: Reason


class CorrectionOut(FrozenCamelModel, frozen=True):
    """A stored correction."""

    id: UUID
    on_date: date = Field(serialization_alias="onDate")
    credit_minutes: int = Field(serialization_alias="creditMinutes")
    vacation_days: Decimal = Field(serialization_alias="vacationDays")
    reason: str


class EntitlementIn(FrozenStrictCamelModel, frozen=True):
    """The confirmed entitlement of a partial year (spec 003617)."""

    days: Days


class VacationOut(FrozenCamelModel, frozen=True):
    """The vacation of one calendar year."""

    year: int
    carry_over: Decimal = Field(serialization_alias="carryOver")
    carry_over_left: Decimal = Field(serialization_alias="carryOverLeft")
    entitlement: Decimal
    used: Decimal
    corrections: Decimal
    remaining: Decimal
    proposal: bool


class BalancesOut(FrozenCamelModel, frozen=True):
    """The balances of an employment at a day."""

    on_date: date = Field(serialization_alias="onDate")
    credit_minutes: int = Field(serialization_alias="creditMinutes")
    vacation: VacationOut


class EmploymentOut(FrozenCamelModel, frozen=True):
    """An employment in a list."""

    id: UUID
    principal_id: UUID = Field(serialization_alias="principalId")
    name: str
    active: bool
    starts_on: date = Field(serialization_alias="startsOn")
    ends_on: date | None = Field(serialization_alias="endsOn")


class EmploymentDetailOut(EmploymentOut, frozen=True):
    """An employment with its value sets, start values and corrections."""

    value_sets: list[ValueSetOut] = Field(serialization_alias="valueSets")
    start_values: list[StartValueOut] = Field(serialization_alias="startValues")
    corrections: list[CorrectionOut]
    balances: BalancesOut


class MeOut(FrozenCamelModel, frozen=True):
    """What the caller can use in the feature."""

    employment: EmploymentOut | None
    approves: bool
    manages: bool
    views: bool
    clocked_in_since: datetime | None = Field(serialization_alias="clockedInSince")


class EntryIn(FrozenStrictCamelModel, frozen=True):
    """A time entry (spec 003605). ``reason`` is for a closed month (spec 003621)."""

    begins_at: datetime = Field(alias="beginsAt")
    ends_at: datetime | None = Field(default=None, alias="endsAt")
    break_minutes: Minutes = Field(default=0, alias="breakMinutes")
    remark: Remark | None = None
    reason: Reason | None = None


class EntryOut(FrozenCamelModel, frozen=True):
    """A stored time entry."""

    id: UUID
    day: date
    begins_at: datetime = Field(serialization_alias="beginsAt")
    ends_at: datetime | None = Field(serialization_alias="endsAt")
    break_minutes: int = Field(serialization_alias="breakMinutes")
    remark: str | None
    auto_end: bool = Field(serialization_alias="autoEnd")


class DayAbsenceOut(FrozenCamelModel, frozen=True):
    """An absence on a day. ``kind`` is None where the reader must not see it."""

    id: UUID
    kind: str | None
    part: Decimal


class DayOut(FrozenCamelModel, frozen=True):
    """One day of a month."""

    day: date
    soll: int
    ist: int
    difference: int
    free: bool
    marks: list[str]
    entries: list[EntryOut]
    absences: list[DayAbsenceOut]


class MonthOut(FrozenCamelModel, frozen=True):
    """One month of an employment (spec 003619)."""

    employment_id: UUID = Field(serialization_alias="employmentId")
    year: int
    month: int
    state: MonthState
    closed_by: str | None = Field(serialization_alias="closedBy")
    closed_at: datetime | None = Field(serialization_alias="closedAt")
    signed_by: str | None = Field(serialization_alias="signedBy")
    signed_at: datetime | None = Field(serialization_alias="signedAt")
    reason: str | None
    no_approver: bool = Field(serialization_alias="noApprover")
    soll: int
    ist: int
    difference: int
    balances: BalancesOut
    days: list[DayOut]
    document_id: UUID | None = Field(serialization_alias="documentId")


class MonthRowOut(FrozenCamelModel, frozen=True):
    """One month in a list."""

    employment_id: UUID = Field(serialization_alias="employmentId")
    name: str
    year: int
    month: int
    state: MonthState
    soll: int
    ist: int
    difference: int


class ReasonIn(FrozenStrictCamelModel, frozen=True):
    """A body with a reason."""

    reason: Reason


class OptionalReasonIn(FrozenStrictCamelModel, frozen=True):
    """A body with an optional reason."""

    reason: Reason | None = None
