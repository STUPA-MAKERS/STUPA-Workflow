"""The read gate of the budget lists: invoices, bookings and the full tree view.

Each of ``org.finance.budget.view``, ``org.finance.budget.configure`` and
``org.finance.booking.manage`` reads every
invoice, every booking (``GET /api/invoices``, ``GET /api/expenses``) and every node
of the tree. Without one of them only the team scope applies (`viewed_by`), and
that scope covers the tree, not the invoice and booking lists.

The team scope opens the subtree of a node for the Team in its
``view_team_id``, and a top-level node with a plan for each Team that decides
its plan in a step (spec 000890).

The global search and the to-do links ask this gate too, so a hit or a link never
shows more than the lists show.
"""

from __future__ import annotations

from typing import TYPE_CHECKING

from sqlalchemy import ColumnElement, and_, exists, or_

from app.modules.budget.plan_models import BudgetPlanStep
from app.modules.budget.tree_models import Budget

if TYPE_CHECKING:
    from collections.abc import Collection
    from uuid import UUID

    from app.modules.auth.principal import Principal

#: The permissions that read the invoice and booking lists (the full view).
BUDGET_READ_PERMISSIONS: tuple[str, ...] = (
    "org.finance.budget.view",
    "org.finance.budget.configure",
    "org.finance.booking.manage",
)
#: The permissions of which one writes an invoice (F/finance/invoices/003015). The second
#: is the booking right, so that a role that books keeps the invoices.
INVOICE_WRITE_PERMISSIONS: tuple[str, ...] = (
    "org.finance.invoice.manage",
    "org.finance.booking.manage",
)
#: The permission of every file export of the finance pages: the Haushalt, the bookings
#: and the Bestellungen (F/finance/budget/003016).
EXPORT_PERMISSION = "org.finance.export"


def has_budget_read(principal: Principal) -> bool:
    """Tell if ``principal`` reads the invoice and booking lists (scope-capped ``has``)."""
    return any(principal.has(p) for p in BUDGET_READ_PERMISSIONS)


def viewed_by(team_ids: Collection[UUID]) -> ColumnElement[bool]:
    """Return the filter for the nodes whose subtree one of the Teams reads.

    A node matches with one of the Teams in its ``view_team_id``. A top-level node
    with a plan matches too when one of the Teams decides its plan in a step, because
    the members of such a Team read the whole Haushalt (spec 000890).
    """
    return or_(
        Budget.view_team_id.in_(team_ids),
        and_(
            Budget.parent_id.is_(None),
            Budget.plan_enabled.is_(True),
            exists().where(
                BudgetPlanStep.budget_id == Budget.id,
                BudgetPlanStep.team_id.in_(team_ids),
            ),
        ),
    )
