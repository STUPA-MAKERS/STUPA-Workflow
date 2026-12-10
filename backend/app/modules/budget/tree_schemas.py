"""API schemas of the budget tree.

Every model is frozen; `FrozenCamelModel` supplies the camelCase aliases. Money uses
`Decimal` (numeric(12,2)) and a date uses `date`. The server maintains `pathKey`. A
request never accepts it. It appears in out DTOs only.
"""

from __future__ import annotations

import unicodedata
from collections.abc import Mapping, Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AfterValidator, Field, StringConstraints, model_validator

from app.shared.paging import Page
from app.shared.schemas import FrozenCamelModel, FrozenStrictCamelModel

#: Money cap that matches the DB column `numeric(12, 2)`. An input field applies
#: it as `le`, so an oversized amount gives a clean 422 instead of a
#: numeric-overflow 500.
_MAX_AMOUNT = Decimal("9999999999.99")


def visible_text(value: str) -> str:
    """Refuse a text without a visible character.

    A zero-width space is no blank for `strip`, so a name of such characters would
    pass the length check and show as an empty name.
    """
    if all(unicodedata.category(char)[0] in "ZC" for char in value):
        raise ValueError("the text has no visible character")
    return value


#: The name of a cost center, without blanks around it. A name of blanks only is empty.
NodeName = Annotated[
    str,
    StringConstraints(strip_whitespace=True, min_length=1, max_length=200),
    AfterValidator(visible_text),
]

#: The fields of `BudgetNodeUpdate` whose column holds no NULL.
_REQUIRED_NODE_FIELDS = frozenset(
    {
        "key",
        "name",
        "active",
        "fiscalStartMonth",
        "fiscal_start_month",
        "fiscalStartDay",
        "fiscal_start_day",
        "planCoverableDefault",
        "plan_coverable_default",
        "internal",
    }
)


class BudgetNodeCreate(FrozenStrictCamelModel, frozen=True):
    """Create a cost center.

    `parentId=null` means top level, and `gremiumId` is then required.
    `fiscalStartMonth` and `fiscalStartDay` set the fiscal cutoff. They apply at
    the top level only and default to Jan 1.
    """

    key: str = Field(min_length=1, max_length=64)
    name: NodeName
    parent_id: UUID | None = Field(default=None, alias="parentId")
    gremium_id: UUID | None = Field(default=None, alias="gremiumId")
    #: Deciding Gremium of the node and its subtree (flow variant B). Optional.
    decision_gremium_id: UUID | None = Field(default=None, alias="decisionGremiumId")
    #: EUR is the only currency (DB CHECK ``budget_currency_eur``). Another code gives
    #: 422, not a 500 from the CHECK.
    currency: Literal["EUR"] = "EUR"
    active: bool = True
    color: str | None = None
    #: The own switch "Intern" (spec 003011).
    internal: bool = False
    fiscal_start_month: int = Field(default=1, ge=1, le=12, alias="fiscalStartMonth")
    #: 1..28: the cutoff must exist in EVERY month. Days 29 to 31 would raise a
    #: `date(...)` ValueError. The 500 that follows leaves the budget unusable.
    fiscal_start_day: int = Field(default=1, ge=1, le=28, alias="fiscalStartDay")


class BudgetNodeUpdate(FrozenStrictCamelModel, frozen=True):
    """Partially update a cost center.

    The parent stays immutable. A new key makes the path key of the node and of
    each node below it again. A field that the request leaves out stays unchanged.
    `null` clears a Gremium or the color and is refused for the key, the name, the
    active flag and the fiscal start date, because their columns hold no NULL.
    `color=""` clears the color. `fiscalStart*` makes sense at the top level only.
    """

    key: str | None = Field(default=None, min_length=1, max_length=64)
    name: NodeName | None = None
    active: bool | None = None
    color: str | None = None
    #: The own switch "Intern" (spec 003011). It changes no figure, so a plan in force takes it.
    internal: bool | None = None
    #: Visibility Gremium. `None` in the payload clears the assignment.
    view_gremium_id: UUID | None = Field(default=None, alias="viewGremiumId")
    #: Deciding Gremium. `None` in the payload clears it; the node then inherits the
    #: value of the nearest ancestor.
    decision_gremium_id: UUID | None = Field(default=None, alias="decisionGremiumId")
    fiscal_start_month: int | None = Field(default=None, ge=1, le=12, alias="fiscalStartMonth")
    #: 1..28: see `BudgetNodeCreate`. The cutoff must exist in every month.
    fiscal_start_day: int | None = Field(default=None, ge=1, le=28, alias="fiscalStartDay")
    #: A plan line of the budget starts "deckungsfähig" when it becomes an expense line.
    #: It makes sense at the top level only.
    plan_coverable_default: bool | None = Field(default=None, alias="planCoverableDefault")

    @model_validator(mode="before")
    @classmethod
    def _no_null_for_required(cls, data: object) -> object:
        """Refuse `null` for a field whose column holds no NULL."""
        if not isinstance(data, Mapping):
            return data
        nulls = sorted(name for name in _REQUIRED_NODE_FIELDS if data.get(name, 0) is None)
        if nulls:
            raise ValueError(f"{', '.join(nulls)} must not be null")
        return data


class BudgetNodeOut(FrozenCamelModel, frozen=True):
    """Base data of a node."""

    id: UUID
    parent_id: UUID | None = Field(alias="parentId")
    gremium_id: UUID | None = Field(alias="gremiumId")
    key: str
    path_key: str = Field(alias="pathKey")
    name: str
    currency: str
    active: bool
    color: str | None = None
    #: The own switch "Intern" (spec 003011).
    internal: bool = False
    view_gremium_id: UUID | None = Field(default=None, alias="viewGremiumId")
    #: The own deciding Gremium, the effective one (own or nearest ancestor) and the
    #: node that holds the effective value. The UI shows "inherited from ..." when the
    #: source is an ancestor.
    decision_gremium_id: UUID | None = Field(default=None, alias="decisionGremiumId")
    effective_decision_gremium_id: UUID | None = Field(
        default=None, alias="effectiveDecisionGremiumId"
    )
    decision_gremium_source_id: UUID | None = Field(default=None, alias="decisionGremiumSourceId")
    fiscal_start_month: int = Field(default=1, alias="fiscalStartMonth")
    fiscal_start_day: int = Field(default=1, alias="fiscalStartDay")
    #: The plan switch of a top-level node. Read only here: the plan routes change it.
    plan_enabled: bool = Field(default=False, alias="planEnabled")
    #: A plan line of the budget starts "deckungsfähig" when it becomes an expense line.
    plan_coverable_default: bool = Field(default=False, alias="planCoverableDefault")


class AllocationView(FrozenCamelModel, frozen=True):
    """Budget view of a node in ONE fiscal year.

    `committed` is `bound + expended`, the total consumption. It stays for
    backward compatibility. `available = allocated - bound - expended + income`.
    """

    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    allocated: Decimal
    #: Bound: accepted applications, reduced pro rata by the expenses bound to them.
    bound: Decimal = Decimal(0)
    #: Expended: actual expenses, kind='expense'.
    expended: Decimal = Decimal(0)
    #: Income, kind='income'. It raises the available budget.
    income: Decimal = Decimal(0)
    committed: Decimal
    requested: Decimal = Decimal(0)
    available: Decimal
    #: Ist of the income side: income minus Rückzahlungen below an income Titel of
    #: the plan in force (spec 001261). It never counts in `available` (spec 001262).
    income_actual: Decimal = Field(default=Decimal(0), alias="incomeActual")
    #: Ansatz of the line in the plan version in force, `None` without a line (spec 001260).
    planned: Decimal | None = None


class BudgetTreeNodeOut(FrozenCamelModel, frozen=True):
    """Tree node with per-fiscal-year sums and recursive children for `GET /budgets`."""

    id: UUID
    parent_id: UUID | None = Field(alias="parentId")
    gremium_id: UUID | None = Field(alias="gremiumId")
    key: str
    path_key: str = Field(alias="pathKey")
    name: str
    currency: str
    active: bool
    color: str | None = None
    #: The own switch "Intern" (spec 003011).
    internal: bool = False
    view_gremium_id: UUID | None = Field(default=None, alias="viewGremiumId")
    #: The own deciding Gremium, the effective one (own or nearest ancestor) and the
    #: node that holds the effective value. The UI shows "inherited from ..." when the
    #: source is an ancestor.
    decision_gremium_id: UUID | None = Field(default=None, alias="decisionGremiumId")
    effective_decision_gremium_id: UUID | None = Field(
        default=None, alias="effectiveDecisionGremiumId"
    )
    decision_gremium_source_id: UUID | None = Field(default=None, alias="decisionGremiumSourceId")
    fiscal_start_month: int = Field(default=1, alias="fiscalStartMonth")
    fiscal_start_day: int = Field(default=1, alias="fiscalStartDay")
    #: The plan switch of a top-level node. Read only here: the plan routes change it.
    plan_enabled: bool = Field(default=False, alias="planEnabled")
    #: A plan line of the budget starts "deckungsfähig" when it becomes an expense line.
    plan_coverable_default: bool = Field(default=False, alias="planCoverableDefault")
    #: The fiscal years in which the Haushaltsplan counts the node: for a top-level
    #: node the years with a version in force, for a node below it the years whose
    #: version in force has a line for it.
    planned_in: tuple[UUID, ...] = Field(default=(), alias="plannedIn")
    #: The fiscal years whose version in force puts the node on the income side. An
    #: Antrag must not take the node in these years (spec 001030).
    income_in: tuple[UUID, ...] = Field(default=(), alias="incomeIn")
    #: A node above this one is Intern, so this one is Intern too (spec 003011).
    internal_inherited: bool = Field(default=False, alias="internalInherited")
    by_fiscal_year: tuple[AllocationView, ...] = Field(default_factory=tuple, alias="byFiscalYear")
    #: Read-only `Sequence`, because a caller builds a node with a list of children.
    children: Sequence[BudgetTreeNodeOut] = Field(default_factory=tuple)


class FiscalYearCreate(FrozenCamelModel, frozen=True):
    """Create a fiscal year from the year alone.

    The start and the end derive from the budget cutoff.
    """

    year: int = Field(ge=1900, le=2200)
    active: bool = True


class FiscalYearUpdate(FrozenCamelModel, frozen=True):
    """Update the year or the active flag of a fiscal year.

    The service checks again that the fiscal years stay disjoint.
    """

    year: int | None = Field(default=None, ge=1900, le=2200)
    active: bool | None = None


class BudgetYearOut(FrozenCamelModel, frozen=True):
    """A pair of a top-level budget and one of its fiscal years that a booking can take.

    A person chooses the pair before the cost center (spec 000879). `current` marks
    the year that holds the date of today. `past` marks a year that has ended: it takes
    a booking only with a date from `startDate` to `endDate` (spec 000990).
    """

    budget_id: UUID = Field(alias="budgetId")
    budget_name: str = Field(alias="budgetName")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    display: str
    current: bool
    past: bool
    start_date: date = Field(alias="startDate")
    end_date: date = Field(alias="endDate")


class FiscalYearOut(FrozenCamelModel, frozen=True):
    """Fiscal-year base data.

    `display` is `YYYY` for a Jan 1 cutoff, else `YYYY/YY`. `closedAt` set means
    the year is closed and its money data is frozen.
    """

    id: UUID
    budget_id: UUID = Field(alias="budgetId")
    year: int
    display: str
    start_date: date = Field(alias="startDate")
    end_date: date = Field(alias="endDate")
    active: bool
    closed_at: datetime | None = Field(default=None, alias="closedAt")


class FiscalYearCloseCheck(FrozenCamelModel, frozen=True):
    """What the close of a fiscal year names before a person confirms it.

    `openApplications` counts the Anträge of the year that are not in an end state.
    `draftSupplement` says that the plan of the year has a version in force and a
    Nachtrag that is still a draft.
    """

    open_applications: int = Field(alias="openApplications")
    draft_supplement: bool = Field(alias="draftSupplement")


class AllocationSet(FrozenCamelModel, frozen=True):
    """Set the top-down allocation with `PUT .../allocations/{fiscalYearId}`."""

    #: ``le`` keeps the value inside ``Numeric(12, 2)``: a larger one gives 422, not a
    #: 500 from the database.
    #: Two decimal places at most, and the validator gives the amount exactly two and
    #: drops the sign of a negative zero, so the answer and the audit entry hold the
    #: amount that the database holds. A third place gives 422, because the database
    #: would round it and the revert of the entry would then never match.
    allocated: Annotated[
        Decimal,
        Field(ge=0, le=_MAX_AMOUNT, allow_inf_nan=False, decimal_places=2),
        AfterValidator(lambda value: abs(value.quantize(Decimal("0.01")))),
    ]


class AllocationOut(FrozenCamelModel, frozen=True):
    """Result of an allocation."""

    budget_id: UUID = Field(alias="budgetId")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    allocated: Decimal


class AssignBudgetRequest(FrozenCamelModel, frozen=True):
    """Assign an application to a cost center and set the fiscal year.

    `budgetId=null` clears the assignment and sets `fiscalYearId` to null too.
    `fiscalYearId` is optional. A given value must belong to the top budget of
    the cost center. Without a value the service derives the current fiscal
    year (`tree_rules.pick_fiscal_year`). It otherwise demands an explicit
    choice with a 422, as with expenses.
    """

    budget_id: UUID | None = Field(default=None, alias="budgetId")
    fiscal_year_id: UUID | None = Field(default=None, alias="fiscalYearId")


class MoveFiscalYearRequest(FrozenCamelModel, frozen=True):
    """Move an application to another fiscal year (of the top budget)."""

    fiscal_year_id: UUID = Field(alias="fiscalYearId")


class AssignBudgetOut(FrozenCamelModel, frozen=True):
    """Result of a cost center and fiscal year assignment."""

    application_id: UUID = Field(alias="applicationId")
    budget_id: UUID | None = Field(alias="budgetId")
    fiscal_year_id: UUID | None = Field(alias="fiscalYearId")


class BudgetApplicationOut(FrozenCamelModel, frozen=True):
    """Application in a cost center and its subtree, for the budget drilldown list.

    Money uses `Decimal`.
    """

    application_id: UUID = Field(alias="applicationId")
    title: str | None = None
    budget_id: UUID | None = Field(default=None, alias="budgetId")
    path_key: str | None = Field(default=None, alias="pathKey")
    fiscal_year_id: UUID | None = Field(default=None, alias="fiscalYearId")
    amount: Decimal | None = None
    #: The approved amount of the valid decision, None = as requested.
    approved_amount: Decimal | None = Field(default=None, alias="approvedAmount")
    currency: str | None = None
    state_id: UUID | None = Field(default=None, alias="stateId")
    #: Current flow state (i18n label + color) for the status column.
    state_label: Mapping[str, str] | None = Field(default=None, alias="stateLabel")
    state_color: str | None = Field(default=None, alias="stateColor")
    created_at: datetime = Field(alias="createdAt")


ExpenseKind = Literal["expense", "income"]
#: Payment method: bank transfer, cash, direct debit, card, PayPal.
PaymentMethod = Literal["ueberweisung", "bar", "lastschrift", "karte", "paypal"]


class ExpenseCreate(FrozenCamelModel, frozen=True):
    """Book an expense or income against a cost center and a fiscal year.

    `budgetId` is required for a standalone booking. A bound booking inherits
    the cost center from the application, and the server then ignores
    `budgetId` and `fiscalYearId`. `applicationId` binds the booking and
    replaces its binding pro rata. It is allowed for `kind='expense'` only.
    `fiscalYearId` is optional for a standalone expense. Without it the server
    picks the current fiscal year of the top budget (`tree_rules.pick_fiscal_year`).
    An ambiguous or missing year gives a 422. `orderId` names the Bestellung that the
    expense paid. It needs the `applicationId` of that Bestellung, and an income cannot
    name one (F/finance/orders/002878).
    """

    amount: Decimal = Field(gt=0, le=_MAX_AMOUNT, allow_inf_nan=False)
    description: str = Field(min_length=1)
    kind: ExpenseKind = "expense"
    budget_id: UUID | None = Field(default=None, alias="budgetId")
    fiscal_year_id: UUID | None = Field(default=None, alias="fiscalYearId")
    application_id: UUID | None = Field(default=None, alias="applicationId")
    invoice_date: date | None = Field(default=None, alias="invoiceDate")
    payment_date: date | None = Field(default=None, alias="paymentDate")
    correspondent: str | None = Field(default=None)
    note: str | None = Field(default=None)
    reference_number: str | None = Field(default=None, alias="referenceNumber")
    payment_method: PaymentMethod | None = Field(default=None, alias="paymentMethod")
    category: str | None = Field(default=None)
    invoice_id: UUID | None = Field(default=None, alias="invoiceId")
    order_id: UUID | None = Field(default=None, alias="orderId")

    @model_validator(mode="after")
    def _income_not_linkable(self) -> ExpenseCreate:
        if self.kind == "income" and self.application_id is not None:
            raise ValueError("income cannot be linked to an application")
        if self.kind == "income" and self.order_id is not None:
            raise ValueError("income cannot name a Bestellung")
        return self


class SubBookingCreate(FrozenCamelModel, frozen=True):
    """Create a sub-booking by hand.

    The sub-booking inherits the cost center, the fiscal year and the kind from
    the parent. This schema carries the own values only: amount, description and
    metadata.
    """

    amount: Decimal = Field(gt=0, le=_MAX_AMOUNT, allow_inf_nan=False)
    description: str = Field(min_length=1)
    invoice_date: date | None = Field(default=None, alias="invoiceDate")
    payment_date: date | None = Field(default=None, alias="paymentDate")
    correspondent: str | None = Field(default=None)
    note: str | None = Field(default=None)
    reference_number: str | None = Field(default=None, alias="referenceNumber")
    payment_method: PaymentMethod | None = Field(default=None, alias="paymentMethod")
    category: str | None = Field(default=None)


class ExpenseUpdate(FrozenCamelModel, frozen=True):
    """Update a booked expense or income.

    The amount, the description, the cost center and the optional metadata are
    editable. The fiscal year and the application binding stay fixed to keep
    the booking stable. The server writes the set fields only. An explicit
    `null` clears an optional field. `budgetId` is the exception, because the
    FK is required. `orderId` sets or removes the Bestellung that the booking names
    (F/finance/orders/002878), so a booking from the time before the Bestellungen can
    name one.
    """

    amount: Decimal | None = Field(default=None, gt=0, le=_MAX_AMOUNT, allow_inf_nan=False)
    description: str | None = Field(default=None, min_length=1)
    budget_id: UUID | None = Field(default=None, alias="budgetId")
    invoice_date: date | None = Field(default=None, alias="invoiceDate")
    payment_date: date | None = Field(default=None, alias="paymentDate")
    correspondent: str | None = Field(default=None)
    note: str | None = Field(default=None)
    reference_number: str | None = Field(default=None, alias="referenceNumber")
    payment_method: PaymentMethod | None = Field(default=None, alias="paymentMethod")
    category: str | None = Field(default=None)
    invoice_id: UUID | None = Field(default=None, alias="invoiceId")
    order_id: UUID | None = Field(default=None, alias="orderId")

    @model_validator(mode="after")
    def _at_least_one(self) -> ExpenseUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field required")
        return self


class ExpenseOut(FrozenCamelModel, frozen=True):
    """Base data of a booked expense or income."""

    id: UUID
    budget_id: UUID = Field(alias="budgetId")
    path_key: str | None = Field(default=None, alias="pathKey")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    kind: ExpenseKind = "expense"
    amount: Decimal
    currency: str
    description: str
    application_id: UUID | None = Field(default=None, alias="applicationId")
    application_title: str | None = Field(default=None, alias="applicationTitle")
    transfer_id: UUID | None = Field(default=None, alias="transferId")
    #: `actor` is the principal `sub`, the raw identity for the audit log.
    #: `actorName` is the display name the server resolves. Never show the raw
    #: id in the UI.
    actor: str | None = None
    actor_name: str | None = Field(default=None, alias="actorName")
    invoice_date: date | None = Field(default=None, alias="invoiceDate")
    payment_date: date | None = Field(default=None, alias="paymentDate")
    correspondent: str | None = None
    note: str | None = None
    reference_number: str | None = Field(default=None, alias="referenceNumber")
    payment_method: PaymentMethod | None = Field(default=None, alias="paymentMethod")
    category: str | None = None
    invoice_id: UUID | None = Field(default=None, alias="invoiceId")
    invoice_number: str | None = Field(default=None, alias="invoiceNumber")
    #: The file name of the linked invoice, null without an invoice file (spec 003432).
    invoice_file_name: str | None = Field(default=None, alias="invoiceFileName")
    #: The Bestellung that the expense paid, else null.
    order_id: UUID | None = Field(default=None, alias="orderId")
    #: A set `parentExpenseId` means this booking IS a sub-booking. A
    #: `childCount` above 0 means the booking HAS sub-bookings. The UI can
    #: expand them. The `amount` is then the sum of the children and read-only.
    parent_expense_id: UUID | None = Field(default=None, alias="parentExpenseId")
    child_count: int = Field(default=0, alias="childCount")
    created_at: datetime = Field(alias="createdAt")


InvoiceStatus = Literal["open", "paid"]


class InvoiceCreate(FrozenCamelModel, frozen=True):
    """Create an invoice.

    `grossAmount` is required. Every other field is optional.
    """

    number: str | None = None
    issue_date: date | None = Field(default=None, alias="issueDate")
    due_date: date | None = Field(default=None, alias="dueDate")
    supplier: str | None = None
    net_amount: Decimal | None = Field(default=None, alias="netAmount", ge=0, le=_MAX_AMOUNT)
    tax_amount: Decimal | None = Field(default=None, alias="taxAmount", ge=0, le=_MAX_AMOUNT)
    gross_amount: Decimal = Field(alias="grossAmount", ge=0, le=_MAX_AMOUNT)
    note: str | None = None
    status: InvoiceStatus = "open"
    #: Optional receipt from the ZUGFeRD import. The token is a handle to the
    #: original PDF already stored in MinIO. `/invoices/parse` returns it.
    file_token: str | None = Field(default=None, alias="fileToken")
    file_name: str | None = Field(default=None, alias="fileName")
    file_mime: str | None = Field(default=None, alias="fileMime")


class InvoiceParseResult(FrozenCamelModel, frozen=True):
    """Result of `POST /invoices/parse`.

    The result holds the parsed header data and a handle to the stored original
    PDF. The UI pre-fills the entry dialog. On confirm the UI passes
    `fileToken` back to `POST /invoices`.
    """

    number: str | None = None
    issue_date: date | None = Field(default=None, alias="issueDate")
    due_date: date | None = Field(default=None, alias="dueDate")
    supplier: str | None = None
    net_amount: Decimal | None = Field(default=None, alias="netAmount")
    tax_amount: Decimal | None = Field(default=None, alias="taxAmount")
    gross_amount: Decimal = Field(alias="grossAmount")
    currency: str = "EUR"
    file_token: str = Field(alias="fileToken")
    file_name: str = Field(alias="fileName")
    file_mime: str = Field(alias="fileMime")
    #: Possible duplicate: an invoice with the same number already exists. The
    #: UI warns before the confirm but does not block the import.
    duplicate: bool = False


class InvoiceFileResult(FrozenCamelModel, frozen=True):
    """Result of `POST /invoices/file`.

    The result is a handle to the original PDF the server just stored. It also
    covers a receipt that is not ZUGFeRD. The client passes it back to
    `POST /invoices` like `InvoiceParseResult.fileToken`.
    """

    file_token: str = Field(alias="fileToken")
    file_name: str = Field(alias="fileName")
    file_mime: str = Field(alias="fileMime")


class InvoiceUpdate(FrozenCamelModel, frozen=True):
    """Partially update an invoice.

    The server writes the set fields only.
    """

    number: str | None = None
    issue_date: date | None = Field(default=None, alias="issueDate")
    due_date: date | None = Field(default=None, alias="dueDate")
    supplier: str | None = None
    net_amount: Decimal | None = Field(default=None, alias="netAmount", ge=0, le=_MAX_AMOUNT)
    tax_amount: Decimal | None = Field(default=None, alias="taxAmount", ge=0, le=_MAX_AMOUNT)
    gross_amount: Decimal | None = Field(default=None, alias="grossAmount", ge=0, le=_MAX_AMOUNT)
    note: str | None = None
    status: InvoiceStatus | None = None

    @model_validator(mode="after")
    def _at_least_one(self) -> InvoiceUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field required")
        return self


class InvoiceBookingOut(FrozenCamelModel, frozen=True):
    """A booking that references the invoice, as the invoice list shows it."""

    id: UUID
    budget_id: UUID = Field(alias="budgetId")
    path_key: str = Field(alias="pathKey")
    budget_name: str = Field(alias="budgetName")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    kind: ExpenseKind = "expense"
    amount: Decimal
    description: str
    payment_date: date | None = Field(default=None, alias="paymentDate")
    #: Set when the booking is a sub-booking of another booking.
    parent_expense_id: UUID | None = Field(default=None, alias="parentExpenseId")
    created_at: datetime = Field(alias="createdAt")


class InvoiceOut(FrozenCamelModel, frozen=True):
    """Invoice base data plus the file flag and the linked bookings.

    ``linkedBookings`` holds only the bookings on cost centres that the caller may
    see. The same invoice can therefore show fewer bookings to a gremium-scoped
    reader than to a holder of the full budget view.
    """

    id: UUID
    number: str | None = None
    issue_date: date | None = Field(default=None, alias="issueDate")
    due_date: date | None = Field(default=None, alias="dueDate")
    supplier: str | None = None
    net_amount: Decimal | None = Field(default=None, alias="netAmount")
    tax_amount: Decimal | None = Field(default=None, alias="taxAmount")
    gross_amount: Decimal = Field(alias="grossAmount")
    currency: str
    note: str | None = None
    status: InvoiceStatus = "open"
    file_name: str | None = Field(default=None, alias="fileName")
    has_file: bool = Field(default=False, alias="hasFile")
    actor: str | None = None
    created_at: datetime = Field(alias="createdAt")
    linked_bookings: list[InvoiceBookingOut] = Field(default_factory=list, alias="linkedBookings")


class InvoiceSegmentCounts(FrozenCamelModel, frozen=True):
    """The number of invoices in each segment of the invoice list.

    The counts apply every filter of the request except ``status`` and ``booked``,
    so that each segment shows how many hits it holds. ``inbox`` is an open invoice
    without a visible booking ("Eingang"), ``booked`` an open invoice with at least
    one ("Verbucht"). ``inbox + booked + paid`` is ``all``.
    """

    all: int
    inbox: int
    booked: int
    paid: int


class InvoicePage(Page[InvoiceOut], frozen=True):
    """One page of invoices plus the counts of the list segments."""

    counts: InvoiceSegmentCounts


class TransferCreate(FrozenCamelModel, frozen=True):
    """Transfer from one cost center to another in the same fiscal year.

    The service creates an expense on `fromBudgetId` and an income on
    `toBudgetId` with the same amount and fiscal year. A `transferId` links
    both bookings. `paymentDate` goes on both bookings. A past fiscal year needs
    it, and it must lie in that year.
    """

    from_budget_id: UUID = Field(alias="fromBudgetId")
    to_budget_id: UUID = Field(alias="toBudgetId")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    amount: Decimal = Field(gt=0, le=_MAX_AMOUNT, allow_inf_nan=False)
    description: str = Field(min_length=1)
    payment_date: date | None = Field(default=None, alias="paymentDate")

    @model_validator(mode="after")
    def _distinct(self) -> TransferCreate:
        if self.from_budget_id == self.to_budget_id:
            raise ValueError("from and to cost centre must differ")
        return self


class TransferOut(FrozenCamelModel, frozen=True):
    """Result of a transfer with both booking ids."""

    transfer_id: UUID = Field(alias="transferId")
    expense_id: UUID = Field(alias="expenseId")
    income_id: UUID = Field(alias="incomeId")


class TransferUpdate(FrozenCamelModel, frozen=True):
    """Update both legs of a transfer at once.

    `amount`, `description`, `note`, `invoiceDate` and `paymentDate` apply to
    the source expense and to the target income together. The two cost centres
    stay immutable: a different pair is a different transfer. `fromBudgetId`
    and `toBudgetId` are accepted only to repeat the current pair, so a
    round-trip of the read model does not fail. A different value gives 409.
    """

    amount: Decimal | None = Field(default=None, gt=0, le=_MAX_AMOUNT, allow_inf_nan=False)
    description: str | None = Field(default=None, min_length=1)
    note: str | None = Field(default=None)
    invoice_date: date | None = Field(default=None, alias="invoiceDate")
    payment_date: date | None = Field(default=None, alias="paymentDate")
    from_budget_id: UUID | None = Field(default=None, alias="fromBudgetId")
    to_budget_id: UUID | None = Field(default=None, alias="toBudgetId")

    @model_validator(mode="after")
    def _at_least_one(self) -> TransferUpdate:
        if not self.model_fields_set:
            raise ValueError("at least one field required")
        return self


class TransferRowOut(FrozenCamelModel, frozen=True):
    """One transfer as a single row, assembled from its two bookings."""

    transfer_id: UUID = Field(alias="transferId")
    expense_id: UUID = Field(alias="expenseId")
    income_id: UUID = Field(alias="incomeId")
    from_budget_id: UUID = Field(alias="fromBudgetId")
    from_path_key: str | None = Field(default=None, alias="fromPathKey")
    to_budget_id: UUID = Field(alias="toBudgetId")
    to_path_key: str | None = Field(default=None, alias="toPathKey")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")
    amount: Decimal
    currency: str
    description: str
    note: str | None = None
    invoice_date: date | None = Field(default=None, alias="invoiceDate")
    payment_date: date | None = Field(default=None, alias="paymentDate")
    #: `actor` is the principal `sub`. `actorName` is the resolved display name.
    #: Never show the raw id in the UI.
    actor: str | None = None
    actor_name: str | None = Field(default=None, alias="actorName")
    created_at: datetime = Field(alias="createdAt")


BudgetTreeNodeOut.model_rebuild()

__all__ = [
    "TransferCreate",
    "TransferOut",
    "BudgetApplicationOut",
    "AllocationOut",
    "AllocationSet",
    "AllocationView",
    "AssignBudgetOut",
    "AssignBudgetRequest",
    "BudgetNodeCreate",
    "BudgetNodeOut",
    "BudgetNodeUpdate",
    "BudgetTreeNodeOut",
    "ExpenseCreate",
    "ExpenseKind",
    "ExpenseOut",
    "ExpenseUpdate",
    "FiscalYearCreate",
    "FiscalYearOut",
    "FiscalYearUpdate",
    "MoveFiscalYearRequest",
]


class StoredCostCentreOut(FrozenCamelModel, frozen=True):
    """A stored cost centre of a setting in the fiscal year of today (spec 003287).

    `state` is `asIs` when the use takes the stored cost centre, `successor` when it takes
    the cost centre that follows it through the Vorgänger of the plans, `none` when the use
    fails, and `noYear` when no fiscal year of its budget holds today.
    """

    budget_id: UUID = Field(alias="budgetId")
    state: Literal["asIs", "successor", "none", "noYear"]
    fiscal_year_id: UUID | None = Field(default=None, alias="fiscalYearId")
    year: str | None = None
    successor_id: UUID | None = Field(default=None, alias="successorId")
    successor_key: str | None = Field(default=None, alias="successorKey")
    successor_name: str | None = Field(default=None, alias="successorName")


class CurrentYearOut(FrozenCamelModel, frozen=True):
    """The fiscal year of a top-level budget that holds today."""

    budget_id: UUID = Field(alias="budgetId")
    fiscal_year_id: UUID = Field(alias="fiscalYearId")


class StoredCostCentresOut(FrozenCamelModel, frozen=True):
    """The hints of the stored cost centres of a setting (spec 003287).

    `years` names the fiscal year of today of each top-level budget: the picker of a
    setting offers the cost centres of that year (spec 000138).
    """

    years: tuple[CurrentYearOut, ...]
    items: tuple[StoredCostCentreOut, ...]
