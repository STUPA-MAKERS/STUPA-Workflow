"""Hierarchical budgets and cost centers plus fiscal years.

``Budget`` is a tree node with a ``parent_id`` self-FK. The service maintains
``tree_path`` (``VS-800-04``, the place in the tree) and ``path_key``
(``VS-80004``, the key that a person reads). ``FiscalYear``
belongs to a top-level budget (service check). ``BudgetAllocation`` is the
top-down allocation ``Budget x FiscalYear``. Available equals allocated, with
NO roll-up. Consumption rolls up from the approved applications. It is not
persisted, see ``tree_rules.rollup_committed``. The only currency is EUR
(CHECK).
"""

from __future__ import annotations

import uuid
from datetime import date, datetime
from decimal import Decimal

from sqlalchemy import (
    CHAR,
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
)
from sqlalchemy.orm import Mapped, mapped_column

from app.db import Base, CreatedAtMixin, UUIDPkMixin


class Budget(UUIDPkMixin, CreatedAtMixin, Base):
    """Cost-center node. A NULL ``parent_id`` marks the top level.

    Only the top level carries ``gremium_id``. The children inherit it
    logically. ``key`` is the path segment. ``tree_path`` joins the keys from the
    top level down with ``-`` (``VS-800-04``); every search for the nodes below a
    node reads it, because its prefix is the ancestor. ``path_key`` is the key that
    a person reads (``VS-80004``, ``tree_rules.path_key_of``); it does not say where
    a level ends, so no query finds a subtree by it. A row that is written
    without a tree path takes its path key, which is right for a top-level node.
    The self-FK uses ``ON DELETE RESTRICT``, so you
    must delete the children first.
    """

    __tablename__ = "budget"

    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("budget.id", ondelete="RESTRICT"), nullable=True
    )
    gremium_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("gremium.id", ondelete="CASCADE"), nullable=True
    )
    key: Mapped[str] = mapped_column(Text)
    path_key: Mapped[str] = mapped_column(Text)
    tree_path: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="EUR")
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    #: Display color for the pie charts and the tree. NULL selects an auto color.
    color: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Visibility Gremium: its members see this cost center and its subtree as a
    #: root in the budget tab without a global budget.* permission. This is
    #: independent of the top-level ``gremium_id`` classification.
    view_gremium_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("gremium.id", ondelete="SET NULL"), nullable=True
    )
    #: Deciding Gremium: this Gremium decides on spending from this cost center and its
    #: subtree. A node without an own value inherits the value of the nearest ancestor
    #: (``tree_rules.effective_decision_gremium``). A vote state with
    #: ``gremiumSource: "budget"`` takes the effective value of the assigned cost center.
    #: It is independent of ``gremium_id`` (classification) and ``view_gremium_id``
    #: (visibility).
    decision_gremium_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("gremium.id", ondelete="SET NULL"), nullable=True
    )
    #: Fiscal-year cutoff, the day and the month of the period start. Top level
    #: only. The default is Jan 1. A different cutoff renders a fiscal year as
    #: "YYYY/YY". A fiscal year stores only the year. Start and end derive from
    #: this cutoff.
    fiscal_start_month: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    fiscal_start_day: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    #: Plan switch of a top-level node: the rules of the Haushaltsplan apply to its
    #: subtree. A Python default backs up the server default, so a new instance
    #: carries a bool before the flush.
    plan_enabled: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")
    #: Setting of a top-level node: a plan line of its subtree starts with the Vermerk
    #: "deckungsfähig" when it becomes an expense line.
    plan_coverable_default: Mapped[bool] = mapped_column(
        Boolean, default=False, server_default="false"
    )
    #: The own switch "Intern" (spec 003011). A node is Intern when its own switch or the
    #: switch of a node above it is on (``tree_rules.internal_paths``). The form field
    #: ``budget_select`` offers no Intern node (spec 003012).
    internal: Mapped[bool] = mapped_column(Boolean, default=False, server_default="false")

    def __init__(self, **fields: object) -> None:
        """Make a node. Without a tree path it takes its path key."""
        super().__init__(**{"tree_path": fields.get("path_key"), **fields})

    __table_args__ = (
        UniqueConstraint("parent_id", "key", name="uq_budget_parent_key"),
        UniqueConstraint("path_key", name="uq_budget_path_key"),
        UniqueConstraint("tree_path", name="uq_budget_tree_path"),
        CheckConstraint("currency = 'EUR'", name="budget_currency_eur"),
        CheckConstraint("fiscal_start_month BETWEEN 1 AND 12", name="budget_fiscal_start_month"),
        CheckConstraint("fiscal_start_day BETWEEN 1 AND 31", name="budget_fiscal_start_day"),
        Index("ix_budget_parent_id", "parent_id"),
        Index("ix_budget_gremium_id", "gremium_id"),
        Index("ix_budget_decision_gremium_id", "decision_gremium_id"),
    )


class FiscalYear(UUIDPkMixin, CreatedAtMixin, Base):
    """Fiscal year of one top-level budget, identified by ``year``, the start year.

    A fiscal year has no free-text name. Start and end derive from
    ``fiscal_start_month`` and ``fiscal_start_day`` of the top budget
    (``start = cutoff(year)``, ``end = cutoff(year+1) - 1 day``). Both stay
    persisted for the disjointness check and for filtering. The UI shows
    ``YYYY`` for a Jan-1 cutoff and ``YYYY/YY`` for any other cutoff.

    ``closed_at`` set means the year is closed ("abgeschlossen"). A closed year
    is frozen: no booking, transfer, allocation or application assignment that
    touches it can change until a ``budget.structure`` holder reopens it.
    The audit entry ``budget_fiscal_year_close`` records who closed it.
    """

    __tablename__ = "fiscal_year"

    budget_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("budget.id", ondelete="CASCADE"))
    year: Mapped[int] = mapped_column(Integer)
    start_date: Mapped[date] = mapped_column(Date)
    end_date: Mapped[date] = mapped_column(Date)
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    __table_args__ = (
        UniqueConstraint("budget_id", "year", name="uq_fiscal_year_budget_year"),
        CheckConstraint("end_date > start_date", name="fiscal_year_dates"),
        Index("ix_fiscal_year_budget_id", "budget_id"),
    )


class BudgetAllocation(UUIDPkMixin, CreatedAtMixin, Base):
    """Top-down allocation ``Budget x FiscalYear``.

    ``allocated`` is the available sum of the cost center in this fiscal year.
    Service invariant: the sum of ``allocated`` over the direct children must
    not exceed the value of the parent, per fiscal year.
    """

    __tablename__ = "budget_allocation"

    budget_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("budget.id", ondelete="CASCADE"))
    fiscal_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fiscal_year.id", ondelete="CASCADE")
    )
    allocated: Mapped[Decimal] = mapped_column(Numeric(12, 2), server_default="0")

    __table_args__ = (
        UniqueConstraint("budget_id", "fiscal_year_id", name="uq_budget_allocation_budget_fy"),
        Index("ix_budget_allocation_fiscal_year_id", "fiscal_year_id"),
    )


class BudgetExpense(UUIDPkMixin, CreatedAtMixin, Base):
    """Actual expense or income booked against a cost center and a fiscal year.

    ``kind='expense'`` reduces the budget. ``kind='income'`` increases it.
    ``application_id`` is optional and NOT unique, because one application can
    carry several partial expenses. An application-bound expense replaces the
    committed amount of that application pro rata
    (``bound(app) = max(0, amount - sum of bound expenses)``). Such an expense
    inherits cost center and fiscal year from the application (service
    invariant). An income row is always standalone with a null
    ``application_id``. ``fiscal_year_id`` must belong to the top level of the
    node (service check).
    """

    __tablename__ = "budget_expense"

    budget_id: Mapped[uuid.UUID] = mapped_column(ForeignKey("budget.id", ondelete="CASCADE"))
    fiscal_year_id: Mapped[uuid.UUID] = mapped_column(
        ForeignKey("fiscal_year.id", ondelete="CASCADE")
    )
    #: Booked against one application: the expense then replaces the binding of
    #: that application pro rata. A standalone booking uses ``None``.
    #: ``SET NULL`` on application delete keeps the booking as a standalone
    #: expense.
    application_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("application.id", ondelete="SET NULL"), nullable=True
    )
    #: Optional invoice. One invoice can carry N bookings. SET NULL on invoice
    #: delete keeps the booking.
    invoice_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("invoice.id", ondelete="SET NULL"), nullable=True
    )
    #: The Bestellung that this expense paid (F/finance/orders/002878). One Bestellung can
    #: have many bookings. SET NULL keeps the booking when its Bestellung goes with the
    #: Antrag.
    order_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("purchase_order.id", ondelete="SET NULL"), nullable=True
    )
    #: Links the two bookings of a transfer (source expense <-> target income).
    transfer_id: Mapped[uuid.UUID | None] = mapped_column(nullable=True)
    #: 'expense' | 'income'.
    kind: Mapped[str] = mapped_column(Text, server_default="expense")
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="EUR")
    description: Mapped[str] = mapped_column(Text)
    actor: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Business dates for invoice and payment, independent of ``created_at``.
    invoice_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    payment_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    #: Free-text correspondent: from whom for an income, for whom for an expense.
    correspondent: Mapped[str | None] = mapped_column(Text, nullable=True)
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Free-text reference of the receipt or of the invoice.
    reference_number: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Payment method: ueberweisung | bar | lastschrift | karte | paypal.
    payment_method: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Free-text category or tag. It groups bookings beyond the cost center.
    category: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: Sub-booking: points at the parent booking. A child INHERITS the cost
    #: center, the fiscal year and the kind from the parent. The child stores
    #: copies of these column values, so the rollups and the queries still apply.
    #: A child carries only its own amount, description, dates and receipt.
    #: The parent amount is the sum of its children. The budget rollup counts
    #: parents only (parent_expense_id IS NULL). Children are a pure breakdown.
    #: CASCADE: a delete of the parent deletes its children.
    parent_expense_id: Mapped[uuid.UUID | None] = mapped_column(
        ForeignKey("budget_expense.id", ondelete="CASCADE"), nullable=True
    )

    __table_args__ = (
        CheckConstraint("amount > 0", name="budget_expense_amount_positive"),
        CheckConstraint("currency = 'EUR'", name="budget_expense_currency_eur"),
        CheckConstraint("kind IN ('expense', 'income')", name="budget_expense_kind_valid"),
        CheckConstraint(
            "payment_method IS NULL OR payment_method IN "
            "('ueberweisung', 'bar', 'lastschrift', 'karte', 'paypal')",
            name="budget_expense_payment_method_valid",
        ),
        Index("ix_budget_expense_budget_id", "budget_id"),
        Index("ix_budget_expense_fiscal_year_id", "fiscal_year_id"),
        Index("ix_budget_expense_application_id", "application_id"),
        Index("ix_budget_expense_transfer_id", "transfer_id"),
        Index("ix_budget_expense_order_id", "order_id"),
        Index("ix_budget_expense_invoice_date", "invoice_date"),
        Index("ix_budget_expense_invoice_id", "invoice_id"),
        Index("ix_budget_expense_parent_expense_id", "parent_expense_id"),
    )


class Invoice(UUIDPkMixin, CreatedAtMixin, Base):
    """Invoice: a standalone receipt, optionally imported from ZUGFeRD/Factur-X.

    A booking references at most one invoice. One invoice can carry N bookings.
    An invoice is not bound to a cost center or to a Gremium.
    """

    __tablename__ = "invoice"

    number: Mapped[str | None] = mapped_column(Text, nullable=True)
    issue_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    due_date: Mapped[date | None] = mapped_column(Date, nullable=True)
    #: Free-text supplier or issuer, from the ZUGFeRD SellerTradeParty or manual.
    supplier: Mapped[str | None] = mapped_column(Text, nullable=True)
    net_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    tax_amount: Mapped[Decimal | None] = mapped_column(Numeric(12, 2), nullable=True)
    gross_amount: Mapped[Decimal] = mapped_column(Numeric(12, 2))
    currency: Mapped[str] = mapped_column(CHAR(3), server_default="EUR")
    note: Mapped[str | None] = mapped_column(Text, nullable=True)
    #: 'open' | 'paid'.
    status: Mapped[str] = mapped_column(Text, server_default="open")
    #: Original receipt as PDF or XML in the object storage.
    file_object_key: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_name: Mapped[str | None] = mapped_column(Text, nullable=True)
    file_mime: Mapped[str | None] = mapped_column(Text, nullable=True)
    actor: Mapped[str | None] = mapped_column(Text, nullable=True)

    __table_args__ = (
        CheckConstraint("currency = 'EUR'", name="invoice_currency_eur"),
        CheckConstraint("status IN ('open', 'paid')", name="invoice_status_valid"),
        CheckConstraint("gross_amount >= 0", name="invoice_gross_nonneg"),
        Index("ix_invoice_number", "number"),
        Index("ix_invoice_issue_date", "issue_date"),
    )


__all__ = [
    "Budget",
    "BudgetAllocation",
    "BudgetExpense",
    "FiscalYear",
]
