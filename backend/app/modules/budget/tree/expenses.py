"""Expense and income bookings: create, update, filtered list and delete."""

from __future__ import annotations

import uuid
from decimal import Decimal
from uuid import UUID

from sqlalchemy import Text as _Text
from sqlalchemy import func, select

from app.modules.applications.models import Application
from app.modules.applications.service.service_base import _title_of
from app.modules.audit.actions import AuditAction
from app.modules.budget.tree.service_base import (
    BudgetTreeServiceBase,
    _applied,
    _json_safe,
    _set_invoice_status,
    _subtree_ids,
)
from app.modules.budget.tree_models import (
    Budget,
    BudgetExpense,
    Invoice,
)
from app.modules.budget.tree_schemas import ExpenseCreate, ExpenseOut, ExpenseUpdate
from app.modules.budget.webhook_fields import emit_booking_created
from app.shared.errors import ConflictError, NotFoundError, ValidationProblem
from app.shared.paging import Page
from app.shared.search import dialect_of, trigram_rank


def _expense_changes(payload: ExpenseUpdate, target: Budget | None) -> dict[str, object]:
    """Map the fields that an expense patch sets to the column values it writes.

    The amount and the description ignore an explicit null, because both columns are
    required. A move to `target` also takes over its currency. Every other set field is
    written as it is, so an explicit null clears it.
    """
    fields = payload.model_fields_set
    optional = (
        "invoice_date",
        "payment_date",
        "correspondent",
        "note",
        "reference_number",
        "payment_method",
        "category",
        "invoice_id",
        "order_id",
    )
    return {
        **({"amount": payload.amount} if "amount" in fields and payload.amount is not None else {}),
        **(
            {"description": payload.description}
            if "description" in fields and payload.description is not None
            else {}
        ),
        **({"budget_id": target.id, "currency": target.currency} if target is not None else {}),
        **{name: getattr(payload, name) for name in optional if name in fields},
    }


class ExpenseOps(BudgetTreeServiceBase):
    """Book, update, list and delete expense and income bookings."""

    async def _actor_names(self, subs: set[str]) -> dict[str, str]:
        """Map every booking actor (principal `sub`) to a display name.

        The actor UUID must never reach the UI. An old actor value that already
        holds a name matches no principal and stays out of the map. The frontend
        then falls back to `actor`.

        A merged account shows the name of the account it was merged into.

        Returns:
            The display name per `sub`. The name falls back to the email, then
            to the `sub` itself.
        """
        from app.modules.auth.identity import refs_by_sub

        refs = await refs_by_sub(self.session, subs)
        return {sub: (ref.name or sub) for sub, ref in refs.items()}

    @staticmethod
    def _expense_out(
        e: BudgetExpense,
        path_key: str | None,
        app_title: str | None = None,
        invoice_number: str | None = None,
        actor_name: str | None = None,
        invoice_file_name: str | None = None,
        child_count: int = 0,
    ) -> ExpenseOut:
        return ExpenseOut(
            id=e.id,
            budgetId=e.budget_id,
            pathKey=path_key,
            fiscalYearId=e.fiscal_year_id,
            kind=e.kind,  # type: ignore[arg-type]
            amount=e.amount,
            currency=e.currency,
            description=e.description,
            applicationId=e.application_id,
            applicationTitle=app_title,
            transferId=e.transfer_id,
            actor=e.actor,
            actorName=actor_name,
            invoiceDate=e.invoice_date,
            paymentDate=e.payment_date,
            correspondent=e.correspondent,
            note=e.note,
            referenceNumber=e.reference_number,
            paymentMethod=e.payment_method,  # type: ignore[arg-type]
            category=e.category,
            invoiceId=e.invoice_id,
            invoiceNumber=invoice_number,
            invoiceFileName=invoice_file_name,
            orderId=e.order_id,
            parentExpenseId=e.parent_expense_id,
            childCount=child_count,
            createdAt=e.created_at,
        )

    async def create_expense(
        self, budget_id: UUID, payload: ExpenseCreate, *, actor: str
    ) -> ExpenseOut:
        """Book against the cost center from the path `/budgets/{id}`.

        Kept for compatibility with the older route.
        """
        return await self.book_expense(
            payload.model_copy(update={"budget_id": budget_id}), actor=actor
        )

    async def book_expense(
        self,
        payload: ExpenseCreate,
        *,
        actor: str,
        commit: bool = True,
    ) -> ExpenseOut:
        """Book an expense or an income.

        A booking with `applicationId` set inherits the cost center and the
        fiscal year from the application. A standalone booking needs `budgetId`.
        The service then resolves the fiscal year itself.

        With ``commit=False`` the caller bundles the booking and its follow-up mutations
        in one transaction.
        """
        if payload.order_id is not None:
            await self._require_order(payload.order_id, payload.application_id)
        node, fy_id, app_title = (
            await self._bound_target(payload.application_id)
            if payload.application_id is not None
            else await self._standalone_target(payload)
        )
        expense = BudgetExpense(
            id=uuid.uuid4(),
            budget_id=node.id,
            fiscal_year_id=fy_id,
            application_id=payload.application_id,
            kind=payload.kind,
            amount=payload.amount,
            currency=node.currency,
            description=payload.description,
            actor=actor,
            invoice_date=payload.invoice_date,
            payment_date=payload.payment_date,
            correspondent=payload.correspondent,
            note=payload.note,
            reference_number=payload.reference_number,
            payment_method=payload.payment_method,
            category=payload.category,
            invoice_id=payload.invoice_id,
            order_id=payload.order_id,
        )
        self.session.add(expense)
        paid_invoice = (
            await self._pay_invoice(payload.invoice_id) if payload.invoice_id is not None else False
        )
        await self._audit(
            AuditAction.BUDGET_EXPENSE_CREATE,
            target_type="budget_expense",
            target_id=str(expense.id),
            data={
                "budgetId": str(node.id),
                "fiscalYearId": str(fy_id),
                "kind": payload.kind,
                "amount": str(payload.amount),
                "applicationId": (str(payload.application_id) if payload.application_id else None),
                **({"orderId": str(payload.order_id)} if payload.order_id else {}),
                **(
                    {"invoiceId": str(payload.invoice_id), "invoicePaid": True}
                    if paid_invoice
                    else {}
                ),
            },
        )
        await emit_booking_created(self.session, expense, node, kind=payload.kind)
        if commit:
            await self.session.commit()
        names = await self._actor_names({expense.actor} if expense.actor else set())
        return self._expense_out(
            expense,
            node.path_key,
            app_title,
            actor_name=names.get(expense.actor or ""),
        )

    async def _bound_target(self, application_id: UUID) -> tuple[Budget, UUID, str | None]:
        """Return the cost center, the fiscal year and the title of a bound booking.

        A bound booking inherits the cost center and the fiscal year from its
        application.

        Raises:
            NotFoundError: The application does not exist.
            ValidationProblem: The application has no cost center or fiscal year.
            ConflictError: `fiscal_year_closed` (409).
        """
        app = await self.session.get(Application, application_id)
        if app is None:
            raise NotFoundError(f"application {application_id} not found")
        if app.budget_id is None or app.fiscal_year_id is None:
            raise ValidationProblem(
                "Application has no budget/fiscal year assigned.",
                errors=[{"field": "applicationId", "msg": "no budget assigned"}],
            )
        node = await self._get_node(app.budget_id)
        await self._require_open_fiscal_year(app.fiscal_year_id)
        return node, app.fiscal_year_id, _title_of(app.data)

    async def _standalone_target(self, payload: ExpenseCreate) -> tuple[Budget, UUID, None]:
        """Return the cost center and the resolved fiscal year of a standalone booking.

        Raises:
            ValidationProblem: `budgetId` is missing, no fiscal year resolves, or the
                year is past and neither the payment date nor the invoice date lies
                in it (422). `cost_centre_not_leaf` (422) for a node with
                Kostenstellen below it (spec 001032).
        """
        if payload.budget_id is None:
            raise ValidationProblem(
                "budgetId is required for a standalone booking.",
                errors=[{"field": "budgetId", "msg": "required"}],
            )
        node = await self._get_node(payload.budget_id)
        year = await self._resolve_fiscal_year(
            node,
            payload.fiscal_year_id,
            late=True,
            on=payload.payment_date or payload.invoice_date,
        )
        await self._refuse_not_leaf(node, year)
        return node, year, None

    async def _require_order(self, order_id: UUID, application_id: UUID | None) -> None:
        """Check the Bestellung that an expense names (F/finance/orders/002878).

        The booking and the Bestellung name the same Antrag, or both name none.

        The function reads the table ``purchase_order`` through the metadata, because the
        module ``orders`` is in a layer above this one and its model cannot be imported
        here.

        Raises:
            NotFoundError: No Bestellung has this id.
            ValidationProblem: The booking does not name the Antrag of the Bestellung
                (``order_application_mismatch``).
        """
        orders = BudgetExpense.metadata.tables["purchase_order"]
        owner = (
            await self.session.execute(
                select(orders.c.application_id).where(orders.c.id == order_id)
            )
        ).first()
        if owner is None:
            raise NotFoundError(f"order {order_id} not found")
        if owner[0] != application_id:
            raise ValidationProblem(
                "The booking must name the Antrag of the Bestellung.",
                code="order_application_mismatch",
                errors=[{"field": "orderId", "msg": "Antrag of the Bestellung differs"}],
            )

    async def _pay_invoice(self, invoice_id: UUID) -> bool:
        """Set the invoice of a new booking to `paid` (spec 001290).

        A booking that is created with an invoice pays that invoice. The return value
        tells if this booking changed the status, so the audit entry can record it and
        a revert of the booking can set the invoice back to `open`. An invoice that is
        already `paid` stays as it is, and the return value is False.

        Raises:
            NotFoundError: The invoice does not exist. The check happens here so
                the request fails with 404 instead of on the foreign key at
                commit time.
        """
        inv = await self.session.get(Invoice, invoice_id)
        if inv is None:
            raise NotFoundError(f"invoice {invoice_id} not found")
        if inv.status == "paid":
            return False
        _set_invoice_status(inv, "paid")
        return True

    async def _require_invoice(self, invoice_id: UUID) -> None:
        """Make sure that the invoice of an edited booking exists.

        The edit of a booking does not change the status of its invoice. Only the
        create of a booking pays its invoice (spec 001290).

        Raises:
            NotFoundError: The invoice does not exist. The check happens here so
                the request fails with 404 instead of on the foreign key at
                commit time.
        """
        if await self.session.get(Invoice, invoice_id) is None:
            raise NotFoundError(f"invoice {invoice_id} not found")

    async def update_expense(self, expense_id: UUID, payload: ExpenseUpdate) -> ExpenseOut:
        """Update a booking.

        The caller can change the amount, the description, the cost center and
        the extra metadata. The fiscal year and the application binding stay
        fixed. The service writes only the fields that the payload
        sets. An explicit `null` clears an optional field.

        A parent amount is never set directly while children exist, because it equals
        the sum of the children. The children are counted only when the payload sets an
        amount, to save one query. A child cannot move to another cost center alone,
        because it inherits the cost center from its parent.

        A move to another cost center needs an existing target (else 404). The fiscal
        year stays fixed and the currency follows the new cost center. ``budgetId`` is a
        required FK, so null does nothing. The kept fiscal year must belong to the
        top-level budget of the target, as in ``book_expense`` and ``move_fiscal_year``
        (422 on a mismatch), because otherwise the moved booking points at a foreign
        fiscal year: an orphan year, or a phantom row with allocated=0 and a negative
        available sum.

        A booking that is one side of a transfer keeps its amount and its cost center
        (409 `transfer_leg_fixed`), because the two sides of a transfer must carry the
        same amount and the pair is fixed. The transfer changes both sides at once.

        The audit entry holds the prior and the new values of the patched fields. The
        revert uses the new values to detect a later edit and answers 409 instead of
        overwriting the changes of another user.

        ``orderId`` sets the Bestellung under the rule of the create
        (F/finance/orders/002878): 404 for an unknown one, 422
        ``order_application_mismatch`` when the Antrag differs, and 422
        ``income_without_order`` for an income.
        """
        expense = await self.session.get(BudgetExpense, expense_id)
        if expense is None:
            raise NotFoundError(f"budget expense {expense_id} not found")
        await self._require_open_fiscal_year(expense.fiscal_year_id)
        fields = payload.model_fields_set
        sets_amount = "amount" in fields and payload.amount is not None
        child_n = (await self._child_counts([expense_id])).get(expense_id, 0) if sets_amount else 0
        if child_n > 0:
            raise ValidationProblem(
                "The amount of a booking with sub-bookings is the sum of its sub-bookings.",
                code="subbooking_parent_amount_readonly",
            )
        if expense.parent_expense_id is not None and "budget_id" in fields:
            raise ValidationProblem(
                "A sub-booking inherits its cost-centre from its parent.",
                code="subbooking_inherited_field",
            )
        if expense.transfer_id is not None and fields & {"amount", "budget_id"}:
            raise ConflictError(
                "This booking is one side of a transfer. Change the transfer instead.",
                code="transfer_leg_fixed",
            )
        before: dict[str, object] = {f: _json_safe(getattr(expense, f)) for f in fields}
        target = (
            await self._get_node(payload.budget_id)
            if "budget_id" in fields and payload.budget_id is not None
            else None
        )
        if target is not None:
            await self._resolve_fiscal_year(target, expense.fiscal_year_id, kept=True)
            await self._refuse_not_leaf(target, expense.fiscal_year_id)
        if "order_id" in fields and payload.order_id is not None:
            if expense.kind == "income":
                raise ValidationProblem(
                    "An income cannot name a Bestellung.",
                    code="income_without_order",
                    errors=[{"field": "orderId", "msg": "income cannot name a Bestellung"}],
                )
            await self._require_order(payload.order_id, expense.application_id)
        for name, value in _expense_changes(payload, target).items():
            setattr(expense, name, value)
        if "invoice_id" in fields and payload.invoice_id is not None:
            await self._require_invoice(payload.invoice_id)
        after: dict[str, object] = {f: _json_safe(getattr(expense, f)) for f in fields}
        await self._audit(
            AuditAction.BUDGET_EXPENSE_UPDATE,
            target_type="budget_expense",
            target_id=str(expense.id),
            data={
                "fields": sorted(fields),
                "amount": str(expense.amount),
                "before": before,
                "after": after,
            },
        )
        if expense.parent_expense_id is not None and "amount" in fields:
            await self.session.flush()
            await self._recompute_parent_amount(expense.parent_expense_id)
        await self.session.commit()
        node = await self._get_node(expense.budget_id)
        app = (
            await self.session.get(Application, expense.application_id)
            if expense.application_id is not None
            else None
        )
        app_title = _title_of(app.data) if app is not None else None
        names = await self._actor_names({expense.actor} if expense.actor else set())
        return self._expense_out(
            expense,
            node.path_key,
            app_title,
            actor_name=names.get(expense.actor or ""),
            child_count=child_n,
        )

    async def list_expenses(
        self, budget_id: UUID, fiscal_year_id: UUID | None = None
    ) -> list[ExpenseOut]:
        """List the bookings of this cost center and of its subtree.

        Kept for compatibility. The fiscal year filter is optional.
        """
        page = await self.list_expenses_paged(
            budget_id=budget_id, fiscal_year_id=fiscal_year_id, limit=10_000, offset=0
        )
        return page.items

    async def list_expenses_paged(
        self,
        *,
        expense_id: UUID | None = None,
        budget_id: UUID | None = None,
        fiscal_year_id: UUID | None = None,
        kind: str | None = None,
        application_id: UUID | None = None,
        q: str | None = None,
        amount_min: Decimal | None = None,
        amount_max: Decimal | None = None,
        created_from: str | None = None,
        created_to: str | None = None,
        sort: str | None = None,
        order: str | None = None,
        limit: int = 50,
        offset: int = 0,
    ) -> Page[ExpenseOut]:
        """List bookings, that is expenses and income, filtered and paginated.

        `budget_id` restricts the result to this cost center and its subtree.

        Only top-level bookings are rows. A sub-booking appears when the user expands
        its parent, so it is no row of its own and no link candidate. ``expense_id`` is
        the deep link to one exact booking.

        The fuzzy search ranks by trigrams over the free-text fields of the booking plus
        the joined texts of application and invoice. Its where clause goes into the
        shared filter list, so the count query and the row query stay identical. The
        count query therefore carries the same joins as the row query, because otherwise
        the where clause over the foreign tables does not resolve, or it cross-joins.
        Without ``q`` the count query adds no join. With a search the most relevant hit
        comes first, and the normal ordering is a deterministic tiebreak.

        The sort column comes from a whitelist, and the default is newest first. Empty
        values of the nullable date columns go last in both directions, where the list
        shows them in their own group (spec 003021). The entry time and the id break ties,
        so the pages do not overlap.
        """
        node = await self._get_node(budget_id) if budget_id is not None else None
        search = (
            trigram_rank(
                q,
                [
                    BudgetExpense.description,
                    BudgetExpense.correspondent,
                    BudgetExpense.reference_number,
                    BudgetExpense.category,
                    BudgetExpense.note,
                    Invoice.number,
                    Invoice.supplier,
                    func.cast(Application.data, _Text),
                ],
                dialect=dialect_of(self.session),
            )
            if q and q.strip()
            else None
        )
        rank_expr = search[1] if search is not None else None
        filters = (
            BudgetExpense.parent_expense_id.is_(None),
            *_applied(
                BudgetExpense.id == expense_id if expense_id is not None else None,
                BudgetExpense.budget_id.in_(_subtree_ids(node)) if node is not None else None,
                (
                    BudgetExpense.fiscal_year_id == fiscal_year_id
                    if fiscal_year_id is not None
                    else None
                ),
                BudgetExpense.kind == kind if kind is not None else None,
                (
                    BudgetExpense.application_id == application_id
                    if application_id is not None
                    else None
                ),
                search[0] if search is not None else None,
                BudgetExpense.amount >= amount_min if amount_min is not None else None,
                BudgetExpense.amount <= amount_max if amount_max is not None else None,
                func.date(BudgetExpense.created_at) >= created_from if created_from else None,
                func.date(BudgetExpense.created_at) <= created_to if created_to else None,
            ),
        )

        sort_map = {
            "amount": BudgetExpense.amount,
            "invoiceDate": BudgetExpense.invoice_date,
            "paymentDate": BudgetExpense.payment_date,
        }
        sort_col = sort_map.get(sort or "", BudgetExpense.created_at)
        direction = sort_col.asc() if order == "asc" else sort_col.desc()
        ordering = direction.nulls_last() if sort in ("invoiceDate", "paymentDate") else direction

        count_base = select(func.count()).select_from(BudgetExpense)
        count_stmt = (
            count_base.outerjoin(
                Application, Application.id == BudgetExpense.application_id
            ).outerjoin(Invoice, Invoice.id == BudgetExpense.invoice_id)
            if rank_expr is not None
            else count_base
        )
        total = await self.session.scalar(count_stmt.where(*filters))
        order_by = (
            (rank_expr.desc(), ordering, BudgetExpense.created_at.desc(), BudgetExpense.id.desc())
            if rank_expr is not None
            else (ordering, BudgetExpense.created_at.desc(), BudgetExpense.id.desc())
        )
        rows = (
            await self.session.execute(
                select(
                    BudgetExpense,
                    Budget.path_key,
                    Application.data,
                    Invoice.number,
                    Invoice.file_name,
                    Invoice.file_object_key,
                )
                .join(Budget, Budget.id == BudgetExpense.budget_id)
                .outerjoin(Application, Application.id == BudgetExpense.application_id)
                .outerjoin(Invoice, Invoice.id == BudgetExpense.invoice_id)
                .where(*filters)
                .order_by(*order_by)
                .limit(limit)
                .offset(offset)
            )
        ).all()
        names = await self._actor_names({row[0].actor for row in rows if row[0].actor})
        child_counts = await self._child_counts([row[0].id for row in rows])
        items = [
            self._expense_out(
                e,
                path_key,
                _title_of(data) if data else None,
                inv_number,
                actor_name=names.get(e.actor or ""),
                child_count=child_counts.get(e.id, 0),
                invoice_file_name=(file_name or "") if file_key is not None else None,
            )
            for (e, path_key, data, inv_number, file_name, file_key) in rows
        ]
        return Page(items=items, total=total or 0, limit=limit, offset=offset)

    async def _child_counts(self, parent_ids: list[UUID]) -> dict[UUID, int]:
        """Count the sub-bookings per parent id with one grouped query."""
        if not parent_ids:
            return {}
        rows = (
            await self.session.execute(
                select(BudgetExpense.parent_expense_id, func.count())
                .where(BudgetExpense.parent_expense_id.in_(parent_ids))
                .group_by(BudgetExpense.parent_expense_id)
            )
        ).all()
        return {pid: n for pid, n in rows if pid is not None}

    async def delete_expense(self, expense_id: UUID) -> None:
        """Delete a booking.

        If the booking belongs to a transfer, delete both paired bookings.
        """
        expense = (
            await self.session.execute(select(BudgetExpense).where(BudgetExpense.id == expense_id))
        ).scalar_one_or_none()
        if expense is None:
            raise NotFoundError(f"budget expense {expense_id} not found")
        await self._require_open_fiscal_year(expense.fiscal_year_id)
        await self._audit(
            AuditAction.BUDGET_EXPENSE_DELETE,
            target_type="budget_expense",
            target_id=str(expense_id),
            data={
                "budgetId": str(expense.budget_id),
                "kind": expense.kind,
                "amount": str(expense.amount),
                "priorActor": expense.actor,
                "transferId": str(expense.transfer_id) if expense.transfer_id else None,
            },
        )
        parent_id = expense.parent_expense_id
        if expense.transfer_id is not None:
            pair = (
                (
                    await self.session.execute(
                        select(BudgetExpense).where(
                            BudgetExpense.transfer_id == expense.transfer_id
                        )
                    )
                )
                .scalars()
                .all()
            )
            for e in pair:
                await self.session.delete(e)
        else:
            await self.session.delete(expense)
        if parent_id is not None:
            await self.session.flush()
            await self._recompute_parent_amount(parent_id)
        await self.session.commit()

    async def _recompute_parent_amount(self, parent_id: UUID) -> None:
        """Set the parent amount to the sum of its sub-bookings.

        If no child is left, the `amount` of the parent stays unchanged. The
        parent becomes a standalone booking again and keeps `amount` > 0.
        """
        total = await self.session.scalar(
            select(func.coalesce(func.sum(BudgetExpense.amount), 0)).where(
                BudgetExpense.parent_expense_id == parent_id
            )
        )
        amount = Decimal(total or 0)
        parent = await self.session.get(BudgetExpense, parent_id) if amount > 0 else None
        if parent is not None:
            parent.amount = amount
