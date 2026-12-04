"""Stored cost centres: the cost centre that a setting holds, in the fiscal year of a use.

A setting holds a cost centre that the platform uses later on its own: the Mollie fees and
the payments without an Event, the income of a pretix event, and the cost-centre actions
and the guard `budgetIs` of the Ablauf. Each use resolves the stored cost centre in the
fiscal year of the use through the Vorgänger of the plans in force (spec 003287). The
stored value never changes. The delete of a cost centre that a setting names gives 409
`budget_in_settings`.
"""

from __future__ import annotations

from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date
from typing import Literal
from uuid import UUID

from sqlalchemy import select

from app.modules.budget import plan_rules, tree_rules
from app.modules.budget.plan_models import BudgetPlan, BudgetPlanLine, BudgetPlanVersion
from app.modules.budget.tree.service_base import BudgetTreeServiceBase
from app.modules.budget.tree_models import Budget, FiscalYear
from app.modules.flow.models import FlowVersion, Transition
from app.modules.mollie.models import MollieSettings
from app.modules.pretix.models import PretixEventLink
from app.shared.errors import ConflictError
from app.shared.guards import guard_budget_ids, stored_budget_ids_of_action

#: How a stored cost centre stands in a fiscal year: used as it is, through a successor,
#: not at all, or there is no fiscal year to say it for.
StoredState = Literal["asIs", "successor", "none", "noYear"]


@dataclass(frozen=True, slots=True)
class StoredUse:
    """A stored cost centre in one fiscal year (spec 003287).

    Attributes:
        stored_id: The cost centre that the setting holds.
        fiscal_year: The fiscal year of the use, else None.
        year: The fiscal year as text (`YYYY` or `YYYY/YY`), else None.
        budget: The cost centre that the use takes, else None: the use fails.
    """

    stored_id: UUID
    fiscal_year: FiscalYear | None
    year: str | None
    budget: Budget | None

    @property
    def state(self) -> StoredState:
        """The state of the hint at the setting."""
        if self.fiscal_year is None:
            return "noYear"
        if self.budget is None:
            return "none"
        return "asIs" if self.budget.id == self.stored_id else "successor"


def setting_failure(year: str) -> str:
    """The cause of a failed booking whose stored cost centre does not resolve in `year`."""
    return f"cost_centre_not_in_year:{year}"


class StoredOps(BudgetTreeServiceBase):
    """Resolve stored cost centres and name the settings that hold one."""

    async def _year_lines(self, years: Sequence[FiscalYear]) -> list[plan_rules.YearLines]:
        """The lines of the plan in force of each year, in the order of `years`."""
        rows = (
            await self.session.execute(
                select(
                    BudgetPlan.fiscal_year_id,
                    BudgetPlanLine.budget_id,
                    BudgetPlanLine.predecessor_id,
                )
                .join(BudgetPlanVersion, BudgetPlanVersion.plan_id == BudgetPlan.id)
                .join(BudgetPlanLine, BudgetPlanLine.version_id == BudgetPlanVersion.id)
                .where(
                    BudgetPlan.fiscal_year_id.in_([fy.id for fy in years]),
                    BudgetPlanVersion.state == "in_force",
                )
            )
        ).all()
        in_force = set(
            (
                await self.session.scalars(
                    select(BudgetPlan.fiscal_year_id)
                    .join(BudgetPlanVersion, BudgetPlanVersion.plan_id == BudgetPlan.id)
                    .where(
                        BudgetPlan.fiscal_year_id.in_([fy.id for fy in years]),
                        BudgetPlanVersion.state == "in_force",
                    )
                )
            ).all()
        )
        return [
            {budget: before for year, budget, before in rows if year == fy.id}
            if fy.id in in_force
            else None
            for fy in years
        ]

    async def _years_up_to(self, fy: FiscalYear) -> list[FiscalYear]:
        """The fiscal years of the budget of `fy` up to `fy`, the oldest first."""
        return [y for y in await self._fiscal_years_of(fy.budget_id) if y.year <= fy.year]

    async def _top_of(self, budget_id: UUID) -> Budget | None:
        node = await self.session.get(Budget, budget_id)
        return await self._top_level(node) if node is not None else None

    async def resolve_stored(self, stored_id: UUID, fy: FiscalYear) -> Budget | None:
        """The active cost centre that a stored cost centre stands for in `fy`, else None.

        A fiscal year of another budget, a missing cost centre or an inactive result fails.
        """
        top = await self._top_of(stored_id)
        if top is None or top.id != fy.budget_id:
            return None
        years = await self._years_up_to(fy)
        found = plan_rules.resolve_stored(stored_id, await self._year_lines(years))
        node = await self.session.get(Budget, found) if found is not None else None
        return node if node is not None and node.active else None

    async def stored_aliases(self, budget_id: UUID, fy: FiscalYear) -> frozenset[UUID]:
        """The stored cost centres that stand for `budget_id` in `fy` (spec 003287)."""
        node = await self.session.get(Budget, budget_id)
        if node is None or not node.active:
            return frozenset()
        years = await self._years_up_to(fy)
        return plan_rules.stored_aliases(budget_id, await self._year_lines(years))

    async def year_on(self, top_id: UUID, day: date) -> FiscalYear | None:
        """The fiscal year of a top-level budget that holds `day`, else None."""
        return next(
            (
                fy
                for fy in await self._fiscal_years_of(top_id)
                if fy.start_date <= day <= fy.end_date
            ),
            None,
        )

    async def stored_on(self, stored_id: UUID, day: date) -> StoredUse:
        """A stored cost centre in the fiscal year that holds `day` (spec 003287)."""
        top = await self._top_of(stored_id)
        fy = await self.year_on(top.id, day) if top is not None else None
        if top is None or fy is None:
            return StoredUse(stored_id, None, None, None)
        year = tree_rules.fiscal_year_display(fy.year, top.fiscal_start_month, top.fiscal_start_day)
        return StoredUse(stored_id, fy, year, await self.resolve_stored(stored_id, fy))

    async def stored_now(self, stored_ids: Sequence[UUID]) -> list[StoredUse]:
        """Each stored cost centre in the fiscal year of today: the hint of a setting."""
        today = self._today()
        return [await self.stored_on(stored_id, today) for stored_id in stored_ids]

    async def current_years(self) -> list[tuple[UUID, UUID]]:
        """`(top-level budget, fiscal year)` of each budget with a fiscal year that holds today."""
        today = self._today()
        rows = (
            await self.session.execute(
                select(FiscalYear.budget_id, FiscalYear.id).where(
                    FiscalYear.start_date <= today, FiscalYear.end_date >= today
                )
            )
        ).all()
        return [(top, fy) for top, fy in rows]

    async def settings_naming(self, budget_id: UUID) -> list[dict[str, str]]:
        """The settings that hold `budget_id` as their stored cost centre (spec 003287).

        Each entry has the kind of the setting as `field` and its name as `msg`: the
        name of the pretix event, or the label of the transition of the active Ablauf.
        """
        mollie = await self.session.get(MollieSettings, 1)
        own = (
            [{"field": "mollie.feeBudgetId", "msg": ""}]
            if mollie is not None and mollie.fee_budget_id == budget_id
            else []
        ) + (
            [{"field": "mollie.unassignedBudgetId", "msg": ""}]
            if mollie is not None and mollie.unassigned_budget_id == budget_id
            else []
        )
        links = (
            await self.session.scalars(
                select(PretixEventLink).where(PretixEventLink.income_budget_id == budget_id)
            )
        ).all()
        transitions = (
            await self.session.scalars(
                select(Transition)
                .join(FlowVersion, FlowVersion.id == Transition.flow_version_id)
                .where(FlowVersion.active.is_(True))
                .order_by(Transition.order)
            )
        ).all()
        ref = str(budget_id)
        flows = [
            {"field": "flow.transition", "msg": _label(t.label_i18n)}
            for t in transitions
            if ref in guard_budget_ids(t.guard)
            or any(ref in stored_budget_ids_of_action(a) for a in t.actions or [])
        ]
        events = [
            {"field": "pretix.incomeBudgetId", "msg": link.name or link.slug} for link in links
        ]
        return own + events + flows

    async def _refuse_in_settings(self, budget_id: UUID) -> None:
        """Refuse the delete of a cost centre that a setting holds (spec 003287).

        Raises:
            ConflictError: `budget_in_settings` (409), each setting in `errors`.
        """
        named = await self.settings_naming(budget_id)
        if named:
            raise ConflictError(
                "A setting holds the cost centre; change the setting first.",
                code="budget_in_settings",
                errors=named,
            )


def _label(label: object) -> str:
    """The German label of a transition, else its English one, else ''."""
    texts = label if isinstance(label, dict) else {}
    return str(texts.get("de") or texts.get("en") or "")
