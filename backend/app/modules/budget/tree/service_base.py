"""Shared base of the `service.BudgetTreeService` ops classes.

It holds the constructor plus the lookup and audit helpers that several concerns
need: nodes, fiscal years, allocations, bookings, transfers and revert. The
decision logic lives in `app.modules.budget.tree_rules`. Errors surface as
problem+json.
"""

from __future__ import annotations

from collections.abc import Sequence
from datetime import date, datetime
from decimal import Decimal
from typing import TYPE_CHECKING, Any
from uuid import UUID
from zoneinfo import ZoneInfo

from sqlalchemy import ColumnElement, Select, or_, select

from app.modules.application_types.service import type_has_budget
from app.modules.applications.models import Application
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.budget import plan_rules, tree_rules
from app.modules.budget.access import viewed_by
from app.modules.budget.plan_models import BudgetPlan, BudgetPlanLine, BudgetPlanVersion
from app.modules.budget.tree_models import Budget, BudgetExpense, FiscalYear, Invoice
from app.modules.budget.tree_rules import _SEP
from app.settings import Settings, get_settings
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem

if TYPE_CHECKING:
    from sqlalchemy.ext.asyncio import AsyncSession

    from app.modules.files.storage import ObjectStorage

_ZERO = Decimal(0)


def _set_invoice_status(inv: Invoice, status: str) -> None:
    """Write the status of an invoice that a booking pays or a revert reopens.

    Specs: (spec 001290, 001291).
    """
    inv.status = status


def _json_safe(value: object) -> object:
    """Make a prior-state value for audit and revert JSON-serializable.

    The function stores money, date and id values as strings. `Decimal`, `date`,
    `datetime` and `UUID` therefore survive in the audit `data` without loss. On
    revert Pydantic coerces the strings back into typed patch fields.

    A ``datetime`` takes the ``date`` branch, because it is a subclass of ``date``.
    """
    match value:
        case Decimal() | UUID():
            return str(value)
        case date():
            return value.isoformat()
        case _:
            return value


def _applied(*clauses: ColumnElement[bool] | None) -> tuple[ColumnElement[bool], ...]:
    """Keep the filter clauses that a request sets, in order.

    `None` stands for a filter that the request leaves out. The test is `is not None`,
    because the truth value of a SQL clause is undefined.
    """
    return tuple(clause for clause in clauses if clause is not None)


def _subtree_ids(node: Budget) -> Select[UUID]:
    """Select the ids of `node` and of every node below it, by the prefix of the tree path."""
    return select(Budget.id).where(
        or_(
            Budget.tree_path == node.tree_path,
            Budget.tree_path.like(node.tree_path + _SEP + "%"),
        )
    )


async def lock_tree(session: AsyncSession, budget_id: UUID | None) -> None:
    """Lock the top-level budget above a cost center, for a write that reads its tree.

    The statement finds the top level by the parent chain, because the parent of a
    cost center never changes and its path key can. The lock is `FOR NO KEY UPDATE`,
    because a new row that points at the budget (a booking, a line) must not wait for
    it. A cost center that does not exist locks no row.
    """
    if budget_id is None:
        return
    up = select(Budget.id, Budget.parent_id).where(Budget.id == budget_id).cte("up", recursive=True)
    chain = up.union_all(select(Budget.id, Budget.parent_id).where(Budget.id == up.c.parent_id))
    top = select(chain.c.id).where(chain.c.parent_id.is_(None)).scalar_subquery()
    await session.execute(
        select(Budget)
        .where(Budget.id == top)
        .with_for_update(of=Budget, key_share=True)
        .execution_options(populate_existing=True)
    )


class BudgetTreeServiceBase:
    """Shared base for cost-center tree operations, bound to one session."""

    def __init__(
        self,
        session: AsyncSession,
        *,
        storage: ObjectStorage | None = None,
        settings: Settings | None = None,
        actor: str | None = None,
    ) -> None:
        """Bind the service to a session.

        Only the invoice import needs ``storage`` and ``settings``. The other budget
        endpoints leave them as None. ``actor`` is the principal ``sub`` for the audit
        trail of the money mutations. The router sets it, and an instance without an
        actor, as in tests, logs ``actor=None``.
        """
        self.session = session
        self.storage = storage
        #: The keys of the PDFs of the documents that a delete removed (spec 003364); the
        #: route drops them after its commit.
        self.dropped_keys: list[str] = []
        self.settings = settings or get_settings()
        self.actor = actor

    async def _audit(
        self,
        action: AuditAction,
        *,
        target_type: str,
        target_id: str,
        data: dict[str, Any] | None = None,
    ) -> None:
        """Write the audit entry inside the running transaction.

        The entry goes in before the mutation commits, so the mutation and the
        audit entry commit atomically. `data` takes id references and amounts
        only. It must carry no PII.
        """
        await audit_record(
            self.session,
            actor=self.actor,
            action=action,
            target_type=target_type,
            target_id=target_id,
            data=data or {},
        )

    async def visible_budget_ids(self, member_gremium_ids: set[UUID]) -> set[UUID]:
        """Return the ids of the cost centres that a gremium-scoped reader may see.

        A node is visible when a member Gremium reads the node itself or an ancestor
        (`access.viewed_by`). This is the set form of `TreeViewOps.can_view_node`: the
        matching root paths open their whole subtree through the prefix of the tree path.
        A holder of the full budget view needs no filter and does not call this.

        A path segment is alphanumeric (`tree_rules.is_valid_key`), so the prefix holds
        no LIKE wildcard.
        """
        if not member_gremium_ids:
            return set()
        root_paths = (
            await self.session.scalars(
                select(Budget.tree_path).where(viewed_by(member_gremium_ids))
            )
        ).all()
        if not root_paths:
            return set()
        scoped = or_(
            *[
                or_(Budget.tree_path == rp, Budget.tree_path.like(f"{rp}{_SEP}%"))
                for rp in root_paths
            ]
        )
        return set((await self.session.scalars(select(Budget.id).where(scoped))).all())

    async def _get_node(self, budget_id: UUID) -> Budget:
        node = (
            await self.session.execute(select(Budget).where(Budget.id == budget_id))
        ).scalar_one_or_none()
        if node is None:
            raise NotFoundError(f"budget {budget_id} not found")
        return node

    async def _get_fiscal_year(self, fiscal_year_id: UUID) -> FiscalYear:
        fy = (
            await self.session.execute(select(FiscalYear).where(FiscalYear.id == fiscal_year_id))
        ).scalar_one_or_none()
        if fy is None:
            raise NotFoundError(f"fiscal year {fiscal_year_id} not found")
        return fy

    @staticmethod
    def _refuse_closed(fy: FiscalYear) -> None:
        """Refuse a money mutation on a closed fiscal year.

        Raises:
            ConflictError: `fiscal_year_closed` (409). The year must be reopened
                first.
        """
        if fy.closed_at is not None:
            raise ConflictError(
                "The fiscal year is closed. Reopen it to change its money data.",
                code="fiscal_year_closed",
            )

    async def _require_open_fiscal_year(self, fiscal_year_id: UUID | None) -> None:
        """Refuse a money mutation when the fiscal year is closed.

        `None` passes: an application without a fiscal year touches no year. A
        missing row passes too, because the foreign keys of bookings and
        applications keep the year in place, so there is nothing to freeze.

        Raises:
            ConflictError: `fiscal_year_closed` (409).
        """
        if fiscal_year_id is None:
            return
        fy = await self.session.get(FiscalYear, fiscal_year_id)
        if fy is not None:
            self._refuse_closed(fy)

    async def _lock_tree(self, budget_id: UUID | None) -> None:
        """Lock the top-level budget above a cost center, before a write in its tree.

        Each write in the tree of a budget takes this lock first: a write of a plan, and
        each write that a plan depends on or that reads what such a write changes (a
        cost center, a key, a side, an allocation, a fiscal year, the steps, the plan
        switch). Two writes on one budget then run one after the other, and the second
        reads what the first left: the statement reads the row of the budget again, so
        its plan switch is the one that the write before left. A caller reads its own
        rows after this lock, never before. The lock comes before the lock of a plan
        row and before the audit entry, so no two writes wait for each other.

        The statement finds the top level by the parent chain, because the parent of a
        cost center never changes and its path key can. The lock is `FOR NO KEY
        UPDATE`, because a new row that points at the budget (a booking, a line) must
        not wait for it. A cost center that does not exist locks no row.
        """
        await lock_tree(self.session, budget_id)

    async def top_level(self, node: Budget) -> Budget:
        """Return the top-level budget of a node."""
        return await self._top_level(node)

    async def _top_level(self, node: Budget) -> Budget:
        """Return the top-level budget of a node.

        It is the first path segment and holds `parent_id IS NULL`.
        """
        top_path = node.tree_path.split(_SEP, 1)[0]
        top = (
            await self.session.execute(
                select(Budget).where(Budget.tree_path == top_path, Budget.parent_id.is_(None))
            )
        ).scalar_one_or_none()
        if top is None:
            raise NotFoundError(f"top-level budget for {node.path_key!r} not found")
        return top

    async def _fiscal_years_of(self, budget_id: UUID) -> list[FiscalYear]:
        return list(
            (
                await self.session.execute(
                    select(FiscalYear)
                    .where(FiscalYear.budget_id == budget_id)
                    .order_by(FiscalYear.year)
                )
            )
            .scalars()
            .all()
        )

    @staticmethod
    def _fiscal_year_bounds(year: int, start_month: int, start_day: int) -> tuple[date, date]:
        """Derive the start and the end date of a fiscal year.

        The schemas already cap `fiscalStartDay` at 1 to 28. This wrapper is the
        defensive path for old rows and for direct service calls.

        Raises:
            ValidationProblem: The start date does not exist. The caller gets
                422 instead of 500.
        """
        try:
            return tree_rules.fiscal_year_bounds(year, start_month, start_day)
        except ValueError as exc:
            raise ValidationProblem(
                "Invalid fiscal year start date.",
                errors=[{"field": "fiscalStartDay", "msg": str(exc)}],
            ) from exc

    async def _plan_for_new_year(self, top: Budget, fy: FiscalYear) -> None:
        """Give a new fiscal year what the plan of its budget needs.

        The plan operations replace this, because the fiscal year operations sit below
        them and cannot call them.
        """

    def _today(self) -> date:
        """Return the date of today in the time zone of the platform."""
        return datetime.now(ZoneInfo(self.settings.local_timezone)).date()

    def today(self) -> date:
        """Return the date of today in the time zone of the platform."""
        return self._today()

    async def _decided_years(self, top: Budget) -> set[UUID] | None:
        """Return the fiscal years of a budget whose plan is in force.

        `None` for a budget without plans, because each of its years can be planned
        without one.
        """
        if not top.plan_enabled:
            return None
        return set(
            (
                await self.session.scalars(
                    select(BudgetPlan.fiscal_year_id)
                    .join(BudgetPlanVersion, BudgetPlanVersion.plan_id == BudgetPlan.id)
                    .join(FiscalYear, FiscalYear.id == BudgetPlan.fiscal_year_id)
                    .where(
                        FiscalYear.budget_id == top.id,
                        BudgetPlanVersion.state == "in_force",
                    )
                )
            ).all()
        )

    def _is_choosable(
        self, fy: FiscalYear, decided: set[UUID] | None, *, late: bool = False
    ) -> bool:
        """Tell if a new booking can take the fiscal year (spec 000879)."""
        return tree_rules.is_choosable_year(
            fy.end_date,
            self._today(),
            closed=fy.closed_at is not None,
            plan_in_force=None if decided is None else fy.id in decided,
            late=late,
        )

    async def choosable_years(self, top: Budget, *, late: bool = False) -> list[FiscalYear]:
        """Return the fiscal years of a budget that a new booking can take (spec 000879).

        A year that is not closed and not past. A budget with a plan gives only the
        years whose plan is in force. `late` adds the past years that are not closed,
        which a booking and a transfer with a date in the year can take (spec 000990).
        """
        decided = await self._decided_years(top)
        return [
            f
            for f in await self._fiscal_years_of(top.id)
            if self._is_choosable(f, decided, late=late)
        ]

    async def current_year(self, top: Budget) -> UUID | None:
        """Return the current year of a budget: the first choosable year that holds today.

        The flow action that assigns a Kostenstelle takes this year (spec 000879), and the
        options of a form field leave out the income Kostenstellen of it (spec 001030).
        """
        today = self._today()
        return next(
            (f.id for f in await self.choosable_years(top) if f.start_date <= today <= f.end_date),
            None,
        )

    async def income_titel_paths(
        self, fiscal_year_ids: Sequence[UUID] | None = None
    ) -> list[tuple[UUID, str]]:
        """Return `(fiscal year, tree path)` of each income Titel of a version in force.

        Only the line of a Titel holds a side (spec 000853), so these paths and the paths
        below them are the income Kostenstellen of the year (spec 001030). `None` reads every
        year.
        """
        stmt = (
            select(BudgetPlan.fiscal_year_id, Budget.tree_path)
            .join(BudgetPlanVersion, BudgetPlanVersion.plan_id == BudgetPlan.id)
            .join(BudgetPlanLine, BudgetPlanLine.version_id == BudgetPlanVersion.id)
            .join(Budget, Budget.id == BudgetPlanLine.budget_id)
            .where(
                BudgetPlanVersion.state == "in_force",
                BudgetPlanLine.side == "income",
                *_applied(
                    BudgetPlan.fiscal_year_id.in_(fiscal_year_ids)
                    if fiscal_year_ids is not None
                    else None
                ),
            )
        )
        return [(fy, path) for fy, path in (await self.session.execute(stmt)).all()]

    async def is_income(self, node: Budget, fiscal_year_id: UUID) -> bool:
        """Tell if a Kostenstelle is income in a fiscal year (spec 001030)."""
        paths = [path for _fy, path in await self.income_titel_paths([fiscal_year_id])]
        return plan_rules.is_below_path(node.tree_path, paths)

    async def _refuse_income(self, node: Budget | None, fiscal_year_id: UUID | None) -> None:
        """Refuse an Antrag on a Kostenstelle that is income in the year (spec 001030).

        A cleared assignment has no node and no year, and passes.

        Raises:
            ValidationProblem: `cost_centre_income` (422).
        """
        if (
            node is not None
            and fiscal_year_id is not None
            and await self.is_income(node, fiscal_year_id)
        ):
            raise ValidationProblem(
                "An Antrag takes only a Kostenstelle on the expense side.",
                code="cost_centre_income",
                errors=[{"field": "budgetId", "msg": "income Kostenstelle in this year"}],
            )

    async def takes_cost_centre(self, app: Application) -> bool:
        """Tell if the Antrag takes a Kostenstelle: its type has `has_budget` (spec 001033)."""
        return await type_has_budget(self.session, app.type_id)

    async def _refuse_without_amount(self, app: Application) -> None:
        """Refuse a Kostenstelle on an Antrag of a type without money (spec 001033).

        A type without `has_budget` asks for no amount, so it has nothing to spend from a
        Kostenstelle. The caller skips a cleared assignment, so an old assignment can go
        away.

        Raises:
            ValidationProblem: `application_without_budget` (422).
        """
        if not await self.takes_cost_centre(app):
            raise ValidationProblem(
                "An Antrag of a type without money takes no Kostenstelle.",
                code="application_without_budget",
                errors=[{"field": "budgetId", "msg": "type without money"}],
            )

    async def is_leaf(self, node: Budget, fiscal_year_id: UUID | None = None) -> bool:
        """Tell if a Kostenstelle has no active Kostenstelle below it in the year (spec 001031).

        In a fiscal year whose plan is in force, only a Kostenstelle below the node that
        the plan holds, or that has a booking or an Antrag in the year, counts. The
        plan of another year can hang Kostenstellen below a Titel that is a leaf in
        this year. Without a year, or in a year without a plan in force, each active
        Kostenstelle below the node counts: no plan in force matches the year, so the
        first condition of the query holds for each of them.
        """
        below = select(Budget.id).where(Budget.parent_id == node.id, Budget.active.is_(True))
        in_force = (
            select(BudgetPlanVersion.id)
            .join(BudgetPlan, BudgetPlan.id == BudgetPlanVersion.plan_id)
            .where(
                BudgetPlan.fiscal_year_id == fiscal_year_id,
                BudgetPlanVersion.state == "in_force",
            )
        )
        planned = in_force.join(
            BudgetPlanLine, BudgetPlanLine.version_id == BudgetPlanVersion.id
        ).where(BudgetPlanLine.budget_id == Budget.id)
        booked = select(BudgetExpense.id).where(
            BudgetExpense.budget_id == Budget.id,
            BudgetExpense.fiscal_year_id == fiscal_year_id,
        )
        requested = select(Application.id).where(
            Application.budget_id == Budget.id,
            Application.fiscal_year_id == fiscal_year_id,
        )
        counted = below.where(
            or_(~in_force.exists(), planned.exists(), booked.exists(), requested.exists())
        )
        return await self.session.scalar(counted.limit(1)) is None

    async def _refuse_not_leaf(
        self, node: Budget | None, fiscal_year_id: UUID | None = None
    ) -> None:
        """Refuse an Antrag or a booking on a node with Kostenstellen below it in the year.

        An Antrag (spec 001031) and a booking (spec 001032) take only a leaf. No node passes.

        Raises:
            ValidationProblem: `cost_centre_not_leaf` (422).
        """
        if node is not None and not await self.is_leaf(node, fiscal_year_id):
            raise ValidationProblem(
                "Choose a Kostenstelle without a Kostenstelle below it.",
                code="cost_centre_not_leaf",
                errors=[{"field": "budgetId", "msg": "has Kostenstellen below it"}],
            )

    async def _require_choosable(
        self, top: Budget, fy: FiscalYear, *, late: bool = False, on: date | None = None
    ) -> None:
        """Refuse a fiscal year that a new booking or assignment cannot take.

        `late` is for a booking and a transfer, which a past year takes when `on`, the
        date of the booking, lies in the year (spec 000990).

        Raises:
            ConflictError: `fiscal_year_closed` (409).
            ValidationProblem: `fiscal_year_not_choosable` (422) for a year that is
                past, or whose plan is not in force in a budget with a plan.
                `booking_date_outside_year` (422) for a past year and a booking
                without a date in the year.
        """
        self._refuse_closed(fy)
        if not self._is_choosable(fy, await self._decided_years(top), late=late):
            raise ValidationProblem(
                "The fiscal year is past or its plan is not in force.",
                code="fiscal_year_not_choosable",
                errors=[{"field": "fiscalYearId", "msg": "past, or no plan in force"}],
            )
        if not tree_rules.late_booking_date_fits(fy.start_date, fy.end_date, self._today(), on):
            raise ValidationProblem(
                "A booking into a past fiscal year needs a date in that year.",
                code="booking_date_outside_year",
                errors=[{"field": "paymentDate", "msg": "must lie in the fiscal year"}],
            )

    async def _resolve_fiscal_year(
        self,
        node: Budget,
        fiscal_year_id: UUID | None,
        *,
        kept: bool = False,
        late: bool = False,
        on: date | None = None,
    ) -> UUID:
        """Resolve the fiscal year of a node operation.

        A booking, a transfer and an assignment all use this. An explicit fiscal
        year must belong to the top-level budget and must be a year that a new
        booking can take (`choosable_years`, spec 000879). `kept` is for a booking
        that moves to another cost center and keeps its year: the year must then
        only be open. `late` and `on` are for a booking and a transfer: an explicit
        past year is taken when `on`, the date of the booking, lies in it (spec
        000990). Without a fiscal year the method takes the current one of the
        top-level budget: the single active year that is not past and that a booking
        can take, or among several the one that contains the local date. The result
        is never `None`.

        Raises:
            ValidationProblem: The fiscal year belongs to another top-level
                budget, is `fiscal_year_not_choosable`, the date is
                `booking_date_outside_year`, or no current fiscal year can be
                derived (422).
            ConflictError: `fiscal_year_closed` (409) for an explicit closed
                fiscal year.
        """
        top = await self._top_level(node)
        if fiscal_year_id is not None:
            fy = await self._get_fiscal_year(fiscal_year_id)
            if fy.budget_id != top.id:
                raise ValidationProblem(
                    "Fiscal year does not belong to this budget's top-level.",
                    errors=[{"field": "fiscalYearId", "msg": "wrong top-level budget"}],
                )
            if kept:
                self._refuse_closed(fy)
            else:
                await self._require_choosable(top, fy, late=late, on=on)
            return fy.id
        candidates = [
            (f.id, f.start_date, f.end_date) for f in await self.choosable_years(top) if f.active
        ]
        picked = tree_rules.pick_fiscal_year(candidates, self._today())
        if picked is None:
            raise ValidationProblem(
                "No current fiscal year — specify fiscalYearId.",
                errors=[{"field": "fiscalYearId", "msg": "ambiguous or missing"}],
            )
        return picked
