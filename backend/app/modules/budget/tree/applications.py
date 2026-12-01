"""Application to cost-center assignment and subtree application listing."""

from __future__ import annotations

from uuid import UUID

from sqlalchemy import select

from app.modules.applications.models import Application
from app.modules.applications.service.service_base import _title_of
from app.modules.audit.actions import AuditAction
from app.modules.budget.tree.service_base import (
    BudgetTreeServiceBase,
    _applied,
    _subtree_ids,
)
from app.modules.budget.tree_models import Budget
from app.modules.budget.tree_schemas import (
    AssignBudgetOut,
    AssignBudgetRequest,
    BudgetApplicationOut,
    MoveFiscalYearRequest,
)
from app.modules.flow.models import State
from app.modules.flow.vote_gremium import fill_snapshot, in_budget_vote_state
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem


class AssignmentOps(BudgetTreeServiceBase):
    """Assign applications to cost centers and fiscal years, and list them."""

    async def _get_application(
        self, application_id: UUID, *, for_update: bool = False
    ) -> Application:
        """Load the application, or raise 404.

        `for_update` locks the row. The cost-center change uses it, so a concurrent
        state change into a vote state waits (and then finds another cost center).
        """
        base = select(Application).where(Application.id == application_id)
        stmt = base.with_for_update() if for_update else base
        app = (await self.session.execute(stmt)).scalar_one_or_none()
        if app is None:
            raise NotFoundError(f"application {application_id} not found")
        return app

    async def list_applications(
        self, budget_id: UUID, fiscal_year_id: UUID | None = None
    ) -> list[BudgetApplicationOut]:
        """List the applications of this cost center **and of its subtree**.

        The subtree comes from the prefix of the tree path: the node itself (``==``)
        or a descendant (``LIKE path||'-%'``). ``stage`` comes from the
        ``budget_entry``, which is 1:1 per application. An optional fiscal year
        filters the result. The newest application comes first.
        """
        node = await self._get_node(budget_id)
        stmt = (
            select(
                Application,
                Budget.path_key,
                State.label_i18n,
                State.color,
            )
            .join(Budget, Budget.id == Application.budget_id)
            .outerjoin(State, State.id == Application.current_state_id)
            .where(
                Application.budget_id.in_(_subtree_ids(node)),
                *_applied(
                    Application.fiscal_year_id == fiscal_year_id
                    if fiscal_year_id is not None
                    else None
                ),
            )
            .order_by(Application.created_at.desc())
        )
        rows = (await self.session.execute(stmt)).all()
        return [
            BudgetApplicationOut(
                applicationId=app.id,
                title=_title_of(app.data),
                budgetId=app.budget_id,
                pathKey=path_key,
                fiscalYearId=app.fiscal_year_id,
                amount=app.amount,
                approvedAmount=app.approved_amount,
                currency=app.currency,
                stateId=app.current_state_id,
                stateLabel=state_label or None,
                stateColor=state_color,
                createdAt=app.created_at,
            )
            for (app, path_key, state_label, state_color) in rows
        ]

    async def assign_budget(
        self, application_id: UUID, payload: AssignBudgetRequest
    ) -> AssignBudgetOut:
        """Assign an application to a cost center.

        ``budgetId=null`` clears the assignment. ``fiscalYearId`` then becomes
        null as well.

        With a cost center set, ``_resolve_fiscal_year`` picks the fiscal year.
        An explicit ``fiscalYearId`` must belong to the top-level budget. Without
        one, the method takes the single open active fiscal year.

        The cost center cannot change during a running vote, because the deciding
        Gremium of the vote came from this cost center (`application.vote_gremium_id`).
        An Antrag in a closed year can go to a cost center in an open year, because an
        Antrag that is still open when its year closes must have a way out. The
        assignment of such an Antrag cannot be cleared: without a new year the figures
        of the closed year would only shrink.

        Raises:
            ConflictError: `budget_locked_by_vote` (409) while the application sits in
                a vote state whose Gremium comes from the cost center.
                `fiscal_year_closed` (409) when the new fiscal year is closed, or
                when the current year is closed and the assignment is cleared.
            ValidationProblem: The fiscal year is ambiguous or missing. The
                method fails with a 422 instead of leaving ``fiscal_year_id``
                NULL. This mirrors the behavior of bookings.
                `cost_centre_income` (422) for a Kostenstelle that is income in
                the year (spec 001030). `cost_centre_not_leaf` (422) for a node with
                Kostenstellen below it (spec 001031). `application_without_budget` (422)
                for a Kostenstelle on an Antrag of a type without money (spec 001033).
        """
        app = await self._get_application(application_id, for_update=True)
        if await in_budget_vote_state(self.session, app):
            raise ConflictError(
                "The application is in a vote whose Gremium comes from the cost center. "
                "Change the cost center after the vote.",
                code="budget_locked_by_vote",
            )
        if payload.budget_id is None:
            await self._require_open_fiscal_year(app.fiscal_year_id)
        else:
            await self._refuse_without_amount(app)
        node = await self._get_node(payload.budget_id) if payload.budget_id is not None else None
        budget_id = node.id if node is not None else None
        fy_id = (
            await self._resolve_fiscal_year(node, payload.fiscal_year_id)
            if node is not None
            else None
        )
        await self._refuse_income(node, fy_id)
        await self._refuse_not_leaf(node, fy_id)
        app.budget_id = budget_id
        app.fiscal_year_id = fy_id
        await self._audit(
            AuditAction.BUDGET_ASSIGN,
            target_type="application",
            target_id=str(app.id),
            data={
                "budgetId": str(budget_id) if budget_id is not None else None,
                "fiscalYearId": str(fy_id) if fy_id is not None else None,
            },
        )
        await fill_snapshot(self.session, app)
        await self.session.commit()
        return AssignBudgetOut(applicationId=app.id, budgetId=budget_id, fiscalYearId=fy_id)

    async def move_fiscal_year(
        self, application_id: UUID, payload: MoveFiscalYearRequest
    ) -> AssignBudgetOut:
        """Move an application to another fiscal year of its top-level budget.

        The new year must be a year that an assignment can take. The current year
        can be closed: an Antrag that is still open when its year closes must have a
        way into an open year, and the close names these Anträge first.

        Raises:
            ValidationProblem: The application has no budget assignment, or the
                fiscal year belongs to another top-level budget.
            ConflictError: `fiscal_year_closed` (409) when the new fiscal year is
                closed.
            ValidationProblem: `fiscal_year_not_choosable` (422) for a new year that
                is past or whose plan is not in force.
                `cost_centre_income` (422) when the Kostenstelle is income in the
                new year (spec 001030).
        """
        app = await self._get_application(application_id)
        if app.budget_id is None:
            raise ValidationProblem(
                "Application has no budget assignment.",
                errors=[{"field": "budgetId", "msg": "assign a cost-center first"}],
            )
        node = await self._get_node(app.budget_id)
        top = await self._top_level(node)
        fy = await self._get_fiscal_year(payload.fiscal_year_id)
        if fy.budget_id != top.id:
            raise ValidationProblem(
                "Fiscal year does not belong to this application's top-level budget.",
                errors=[{"field": "fiscalYearId", "msg": "wrong top-level budget"}],
            )
        await self._require_choosable(top, fy)
        await self._refuse_income(node, fy.id)
        app.fiscal_year_id = fy.id
        await self._audit(
            AuditAction.BUDGET_MOVE_FISCAL_YEAR,
            target_type="application",
            target_id=str(app.id),
            data={"budgetId": str(app.budget_id), "fiscalYearId": str(fy.id)},
        )
        await self.session.commit()
        return AssignBudgetOut(applicationId=app.id, budgetId=app.budget_id, fiscalYearId=fy.id)
