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


class PersonOut(FrozenCamelModel, frozen=True):
    """An account by id and name, for the pick of a new employment."""

    id: UUID
    name: str


class EntitlementOut(FrozenCamelModel, frozen=True):
    """The entitlement of one calendar year; a proposal waits for a manager (spec 003617)."""

    year: int
    days: Decimal
    proposal: bool


class EmploymentDetailOut(EmploymentOut, frozen=True):
    """An employment with its value sets, start values, corrections and entitlements."""

    value_sets: list[ValueSetOut] = Field(serialization_alias="valueSets")
    start_values: list[StartValueOut] = Field(serialization_alias="startValues")
    corrections: list[CorrectionOut]
    entitlements: list[EntitlementOut]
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
    free_name: str | None = Field(serialization_alias="freeName")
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


class KindOut(FrozenCamelModel, frozen=True):
    """An absence kind (spec 003610)."""

    id: UUID
    name: str
    effect: EffectName
    needs_decision: bool = Field(serialization_alias="needsDecision")
    active: bool


class AbsenceIn(FrozenStrictCamelModel, frozen=True):
    """An absence or a request (spec 003611). ``reason`` is for a closed month."""

    kind_id: UUID = Field(alias="kindId")
    first_day: date = Field(alias="firstDay")
    last_day: date = Field(alias="lastDay")
    first_half: bool = Field(default=False, alias="firstHalf")
    last_half: bool = Field(default=False, alias="lastHalf")
    remark: Remark | None = None
    certificate: bool = False
    reason: Reason | None = None

    @model_validator(mode="after")
    def _span(self) -> AbsenceIn:
        if self.last_day < self.first_day:
            raise ValueError("the last day is before the first day")
        if (self.last_day - self.first_day).days > 366:
            raise ValueError("the span is longer than a year")
        return self


class PreviewOut(FrozenCamelModel, frozen=True):
    """What a request does before its send (spec 003612, 003614)."""

    work_days: Decimal = Field(serialization_alias="workDays")
    effect: EffectName
    vacation_after: Decimal | None = Field(serialization_alias="vacationAfter")
    credit_after: int | None = Field(serialization_alias="creditAfter")
    over_balance: bool = Field(serialization_alias="overBalance")


class AbsenceOut(FrozenCamelModel, frozen=True):
    """An absence or a request. A field the reader must not see is None."""

    id: UUID
    employment_id: UUID = Field(serialization_alias="employmentId")
    name: str
    kind_id: UUID | None = Field(serialization_alias="kindId")
    kind: str | None
    first_day: date = Field(serialization_alias="firstDay")
    last_day: date = Field(serialization_alias="lastDay")
    first_half: bool = Field(serialization_alias="firstHalf")
    last_half: bool = Field(serialization_alias="lastHalf")
    remark: str | None
    certificate: bool | None
    state: Literal["requested", "approved", "rejected", "withdrawn", "cancelled"]
    work_days: Decimal = Field(serialization_alias="workDays")
    returned_days: Decimal = Field(serialization_alias="returnedDays")
    over_balance: bool = Field(serialization_alias="overBalance")
    no_approver: bool = Field(serialization_alias="noApprover")
    decided_by: str | None = Field(serialization_alias="decidedBy")
    decided_at: datetime | None = Field(serialization_alias="decidedAt")
    reason: str | None
    sender: str | None
    document_id: UUID | None = Field(serialization_alias="documentId")
    vacation_after: Decimal | None = Field(serialization_alias="vacationAfter")
    credit_after: int | None = Field(serialization_alias="creditAfter")


class ApprovalsOut(FrozenCamelModel, frozen=True):
    """What waits for an approver (spec 003632)."""

    requests: list[AbsenceOut]
    months: list[MonthRowOut]


class AbsentOut(FrozenCamelModel, frozen=True):
    """Who is absent when: the name and the span, never the kind (spec 003602)."""

    employment_id: UUID = Field(serialization_alias="employmentId")
    name: str
    first_day: date = Field(serialization_alias="firstDay")
    last_day: date = Field(serialization_alias="lastDay")
    first_half: bool = Field(serialization_alias="firstHalf")
    last_half: bool = Field(serialization_alias="lastHalf")


HintCase = Literal[
    "missing_break", "long_day", "auto_end", "no_approver", "over_balance", "proposal"
]
LimitMinutes = Annotated[int, Field(ge=0, le=1440)]


class SettingsIn(FrozenStrictCamelModel, frozen=True):
    """The settings of the feature (spec 003636)."""

    region: Annotated[str, Field(max_length=10)] | None = None
    first_work: LimitMinutes = Field(alias="firstWork")
    first_break: LimitMinutes = Field(alias="firstBreak")
    second_work: LimitMinutes = Field(alias="secondWork")
    second_break: LimitMinutes = Field(alias="secondBreak")
    day_work: LimitMinutes = Field(alias="dayWork")
    retention_years: Annotated[int, Field(ge=1, le=99)] = Field(alias="retentionYears")
    hints: dict[HintCase, Annotated[str, Field(max_length=500)]] = Field(default_factory=dict)


class SettingsOut(FrozenCamelModel, frozen=True):
    """The stored settings and the regions of the preset."""

    region: str | None
    regions: list[str]
    first_work: int = Field(serialization_alias="firstWork")
    first_break: int = Field(serialization_alias="firstBreak")
    second_work: int = Field(serialization_alias="secondWork")
    second_break: int = Field(serialization_alias="secondBreak")
    day_work: int = Field(serialization_alias="dayWork")
    retention_years: int = Field(serialization_alias="retentionYears")
    hints: dict[str, str]


class HintsOut(FrozenCamelModel, frozen=True):
    """The optional text of each mark, for the page of the feature (spec 003609)."""

    hints: dict[str, str]


class KindIn(FrozenStrictCamelModel, frozen=True):
    """An absence kind (spec 003610)."""

    name: Annotated[str, Field(min_length=1, max_length=100)]
    effect: EffectName
    needs_decision: bool = Field(alias="needsDecision")
    active: bool = True


class FreeDayIn(FrozenStrictCamelModel, frozen=True):
    """An entry of the list of free days (spec 003608)."""

    on_date: date = Field(alias="date")
    name: Annotated[str, Field(max_length=100)] = ""
    half: bool = False


class FreeDayOut(FrozenCamelModel, frozen=True):
    """A stored free day."""

    id: UUID
    on_date: date = Field(serialization_alias="date")
    name: str
    half: bool
