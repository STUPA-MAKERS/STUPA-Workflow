"""Scoped tree view with the allocated, committed, requested and expended roll-up."""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from decimal import Decimal
from itertools import groupby
from typing import Any, Literal
from uuid import UUID

from sqlalchemy import func, select

from app.modules.applications.models import Application
from app.modules.budget import plan_rules, tree_rules
from app.modules.budget.access import viewed_by
from app.modules.budget.plan_models import BudgetPlan, BudgetPlanLine, BudgetPlanVersion
from app.modules.budget.tree.service_base import _ZERO, BudgetTreeServiceBase
from app.modules.budget.tree_models import Budget, BudgetAllocation, BudgetExpense, FiscalYear
from app.modules.budget.tree_rules import _SEP
from app.modules.budget.tree_schemas import BudgetTreeNodeOut
from app.modules.flow.models import State


def _natural_path_key(path_key: str) -> tuple[Any, ...]:
    """Build the sort key for a natural path order.

    A numeric segment sorts as a number, so `VSM-10` comes after `VSM-9`. Every
    other segment sorts as a string. The tuple comparison stays type-pure: a
    numeric `(0, int)` segment and a string `(1, str)` segment already differ at
    position 0. A prefix path, that is a parent, sorts before its extensions.
    """
    return tuple((0, int(s)) if s.isdigit() else (1, s) for s in path_key.split("-"))


def _spent_per_app(expense_rows: Sequence[Sequence[Any]]) -> dict[object, Decimal]:
    """Sum the top-level expenses that are bound to an application, per application.

    Income does not reduce the binding of an application, so only expenses count.
    """
    spent = sorted(
        (
            (app_id, amount or _ZERO)
            for _path, _fy, amount, kind, app_id in expense_rows
            if kind == "expense" and app_id is not None
        ),
        key=lambda pair: str(pair[0]),
    )
    return {
        app_id: sum((amount for _, amount in group), _ZERO)
        for app_id, group in groupby(spent, key=lambda pair: pair[0])
    }


def _share(
    app_row: Sequence[Any],
    spent_per_app: dict[object, Decimal],
) -> tuple[Literal["bound", "denied", "requested"], object, str, Decimal]:
    """Classify an application and compute the share it still binds or requests.

    The flags of its flow state classify it (spec 000572). A bound application binds
    its approved amount, a requested one its requested amount, and both are reduced by
    the expenses already booked on it, so an expense never counts twice.
    """
    app_id, path, fy, amount, committed, approved, denied = app_row
    bucket: Literal["bound", "denied", "requested"] = (
        "bound" if approved else ("denied" if denied else "requested")
    )
    base = committed if bucket == "bound" else amount
    return bucket, fy, path, (base or _ZERO) - spent_per_app.get(app_id, _ZERO)


def _positive_rows(
    shares: Sequence[tuple[str, object, str, Decimal]], bucket: str
) -> list[tuple[object, str, Decimal | None]]:
    """Return the `(fy, path, amount)` rows of one bucket whose share is still positive."""
    return [(fy, path, rest) for kind, fy, path, rest in shares if kind == bucket and rest > _ZERO]


class TreeViewOps(BudgetTreeServiceBase):
    """Build the scoped cost-center tree and answer node visibility."""

    async def can_view_node(self, budget_id: UUID, member_gremium_ids: set[UUID]) -> bool:
        """Tell if a member of a Gremium can see the node.

        The result is true when one of the Gremien of the member reads the node itself
        or an ancestor (`access.viewed_by`).
        """
        if not member_gremium_ids:
            return False
        node = await self._get_node(budget_id)
        segments = node.tree_path.split(_SEP)
        prefixes = [_SEP.join(segments[: i + 1]) for i in range(len(segments))]
        hit = await self.session.scalar(
            select(Budget.id)
            .where(Budget.tree_path.in_(prefixes), viewed_by(member_gremium_ids))
            .limit(1)
        )
        return hit is not None

    async def _income_in(self, nodes: Sequence[Budget]) -> Mapping[object, Sequence[object]]:
        """Return the fiscal years in which each node is income (spec 001030)."""
        titel = await self.income_titel_paths()
        years: dict[object, Sequence[object]] = {
            n.id: [fy for fy, path in titel if plan_rules.is_below_path(n.tree_path, (path,))]
            for n in nodes
        }
        return years

    async def _planned_in(self) -> Mapping[object, Sequence[object]]:
        """Return the fiscal years in which the Haushaltsplan counts each cost center.

        A top-level node has the years with a version in force. A node below it has
        the years whose version in force holds a line for it.
        """
        in_force = (
            select(BudgetPlanVersion.id, BudgetPlan.fiscal_year_id)
            .join(BudgetPlan, BudgetPlan.id == BudgetPlanVersion.plan_id)
            .where(BudgetPlanVersion.state == "in_force")
            .subquery()
        )
        tops = (
            await self.session.execute(
                select(FiscalYear.budget_id, in_force.c.fiscal_year_id).join(
                    in_force, in_force.c.fiscal_year_id == FiscalYear.id
                )
            )
        ).all()
        lines = (
            await self.session.execute(
                select(BudgetPlanLine.budget_id, in_force.c.fiscal_year_id).join(
                    in_force, in_force.c.id == BudgetPlanLine.version_id
                )
            )
        ).all()
        pairs = [(row[0], row[1]) for row in (*tops, *lines)]
        return {
            node: [year for other, year in pairs if other == node]
            for node in dict.fromkeys(node for node, _year in pairs)
        }

    async def _planned_amounts(self) -> Mapping[tuple[object, object], Decimal]:
        """Return the Ansatz of each line of a version in force by `(node, fiscal year)`.

        An income line keeps its allocation at 0 (spec 000797), so the Ansatz of an income
        Kostenstelle is only on its line (spec 001260).
        """
        rows = (
            await self.session.execute(
                select(BudgetPlanLine.budget_id, BudgetPlan.fiscal_year_id, BudgetPlanLine.amount)
                .join(BudgetPlanVersion, BudgetPlanVersion.id == BudgetPlanLine.version_id)
                .join(BudgetPlan, BudgetPlan.id == BudgetPlanVersion.plan_id)
                .where(BudgetPlanVersion.state == "in_force")
            )
        ).all()
        return {(node, fy): amount for node, fy, amount in rows}

    async def get_tree(
        self,
        *,
        gremium_id: UUID | None = None,
        visible_gremium_ids: set[UUID] | None = None,
    ) -> list[BudgetTreeNodeOut]:
        """Build the cost-center tree with the sums per fiscal year.

        Every node carries allocated, committed, requested and available. An
        application counts as committed when its current flow state is approved
        (spec 000572). It then binds the approved amount of its decision, else the
        requested amount. It counts as requested when its state is neither approved nor
        denied. A denied application drops out.

        The nodes sort in natural order, so VSM-10 comes after VSM-9. Parents still come
        before children, so ``build_forest`` inherits the sibling order.

        A booking holds the real consumption (expended) or the income. An expense bound
        to an application carries ``application_id`` and replaces that share of the
        committed amount. Sub-bookings do not count, because the parent amount is
        already their sum. Only expenses reduce the binding of an application, income
        does not. A requested (in-flight) application is reduced by its booked expenses
        too, so an expense never counts twice.

        Without a global ``budget.*`` permission only the assigned subtrees become
        roots: those that one of the Gremien of the member reads (`access.viewed_by`).
        """
        nodes = sorted(
            (await self.session.execute(select(Budget))).scalars().all(),
            key=lambda b: _natural_path_key(b.tree_path),
        )
        allocs = (await self.session.execute(select(BudgetAllocation))).scalars().all()
        app_rows = (
            await self.session.execute(
                select(
                    Application.id,
                    Budget.tree_path,
                    Application.fiscal_year_id,
                    Application.amount,
                    func.coalesce(Application.approved_amount, Application.amount),
                    State.is_approved,
                    State.is_denied,
                )
                .join(Application, Application.budget_id == Budget.id)
                .join(State, State.id == Application.current_state_id)
                .where(
                    Application.amount.is_not(None),
                    Application.fiscal_year_id.is_not(None),
                )
            )
        ).all()

        expense_rows = (
            await self.session.execute(
                select(
                    Budget.tree_path,
                    BudgetExpense.fiscal_year_id,
                    BudgetExpense.amount,
                    BudgetExpense.kind,
                    BudgetExpense.application_id,
                )
                .join(Budget, Budget.id == BudgetExpense.budget_id)
                .where(BudgetExpense.parent_expense_id.is_(None))
            )
        ).all()

        spent_per_app = _spent_per_app(expense_rows)
        shares = tuple(_share(row, spent_per_app) for row in app_rows)
        bound_rows = _positive_rows(shares, "bound")
        requested_rows = _positive_rows(shares, "requested")

        titel = await self.income_titel_paths()

        def income_side(fy: object, path: str) -> bool:
            return any(
                fy == t_fy and plan_rules.is_below_path(path, (t_path,)) for t_fy, t_path in titel
            )

        sides = [(row, income_side(row[1], row[0])) for row in expense_rows]
        expended_rows = [
            (fy, path, amount)
            for (path, fy, amount, kind, _app), on_income in sides
            if kind == "expense" and not on_income
        ]
        income_rows = [
            (fy, path, amount)
            for (path, fy, amount, kind, _app), on_income in sides
            if kind == "income" and not on_income
        ]
        income_actual_rows = [
            (fy, path, amount if kind == "income" else -amount)
            for (path, fy, amount, kind, _app), on_income in sides
            if on_income
        ]

        node_tuples = [
            (
                n.id,
                n.parent_id,
                n.gremium_id,
                n.key,
                n.tree_path,
                n.name,
                n.currency,
                n.active,
                n.color,
                n.fiscal_start_month,
                n.fiscal_start_day,
                n.view_gremium_id,
                n.decision_gremium_id,
            )
            for n in nodes
        ]
        alloc_tuples = [(a.budget_id, a.fiscal_year_id, a.allocated) for a in allocs]
        plain = tree_rules.build_forest(
            node_tuples,
            alloc_tuples,
            bound_rows,
            requested_rows,
            expended_rows,
            income_rows,
            gremium_id=gremium_id,
            income_actual_rows=income_actual_rows,
            planned=await self._planned_amounts(),
        )
        forest = plan_rules.with_plan_fields(
            tree_rules.with_internal(plain, {n.id: bool(n.internal) for n in nodes}),
            {n.id: bool(n.plan_enabled) for n in nodes},
            await self._planned_in(),
            {n.id: bool(n.plan_coverable_default) for n in nodes},
            await self._income_in(nodes),
        )
        scoped = (
            forest
            if visible_gremium_ids is None
            else tree_rules.scope_forest(
                forest,
                set(
                    await self.session.scalars(
                        select(Budget.id).where(viewed_by(visible_gremium_ids))
                    )
                ),
            )
        )
        return [BudgetTreeNodeOut.model_validate(d) for d in scoped]
