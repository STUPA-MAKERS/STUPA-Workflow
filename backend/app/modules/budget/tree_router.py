"""Budget-tree API router with principal-only and fail-closed RBAC.

Permission scope:

1. A tree read needs ``org.finance.budget.view`` or the team scope.
2. A structure change (node, fiscal year, allocation) needs
   ``org.finance.budget.configure``.
3. A booking or a transfer moves money and needs ``org.finance.booking.manage``.
4. A write of an invoice needs ``org.finance.invoice.manage``; ``org.finance.booking.manage``
   gives none (spec 003582).
5. A file export needs ``org.finance.export`` (F/finance/budget/003016).
6. Assign-budget and move-fiscal-year need ``org.application.edit``.

A constraint violation gives 422. The checked constraints are children <=
parent and fiscal-year disjointness. A delete of a node that still has children
or allocations gives 409. A money mutation on a closed fiscal year gives 409
``fiscal_year_closed``.
"""

from __future__ import annotations

from collections.abc import Sequence
from decimal import Decimal
from typing import Annotated, Any, Literal
from uuid import UUID

from fastapi import APIRouter, Depends, File, Query, Request, Response, UploadFile, status

from app.deps import (
    DbSession,
    Principal,
    SettingsDep,
    require_any_permission,
    require_principal,
)
from app.modules.audit.actions import AuditAction
from app.modules.audit.service import record as audit_record
from app.modules.budget.access import (
    BUDGET_READ_PERMISSIONS,
    EXPORT_PERMISSION,
    INVOICE_WRITE_PERMISSIONS,
    has_budget_read,
)
from app.modules.budget.invoice_import import (
    NotZugferdError,
    UnsupportedInvoiceCurrencyError,
)
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree.stored import StoredUse
from app.modules.budget.tree_schemas import (
    AllocationOut,
    AllocationSet,
    AssignBudgetOut,
    AssignBudgetRequest,
    BudgetApplicationOut,
    BudgetNodeCreate,
    BudgetNodeOut,
    BudgetNodeUpdate,
    BudgetTreeNodeOut,
    BudgetYearOut,
    CurrentYearOut,
    ExpenseCreate,
    ExpenseKind,
    ExpenseOut,
    ExpenseUpdate,
    FiscalYearCloseCheck,
    FiscalYearCreate,
    FiscalYearOut,
    FiscalYearUpdate,
    InvoiceCreate,
    InvoiceFileResult,
    InvoiceOut,
    InvoicePage,
    InvoiceParseResult,
    InvoiceStatus,
    InvoiceUpdate,
    MoveFiscalYearRequest,
    StoredCostCentreOut,
    StoredCostCentresOut,
    SubBookingCreate,
    TransferCreate,
    TransferOut,
    TransferRowOut,
    TransferUpdate,
)
from app.shared.antiabuse import body_cap
from app.shared.errors import ForbiddenError, ProblemDetail, ValidationProblem
from app.shared.paging import Page
from app.shared.preview import file_response

router = APIRouter(tags=["budget"])

#: Body cap on Content-Length for a receipt upload, applied before FastAPI
#: buffers the body. It adds defense in depth next to the nginx cap and the
#: in-app size check.
_enforce_invoice_body = body_cap("attachment_max_bytes")

_PROBLEM: dict[str, Any] = {"model": ProblemDetail}


def _errors(*codes: int) -> dict[int | str, dict[str, Any]]:
    return dict.fromkeys(codes, _PROBLEM)


def get_budget_tree_service(
    session: DbSession,
    request: Request,
    settings: SettingsDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> BudgetTreeService:
    """Build the budget tree service for an authenticated principal.

    The invoice import and the export logo of a plan PDF use the storage. ``actor`` is
    the principal ``sub`` for the audit trail of the money mutations.
    """
    storage = getattr(request.app.state, "object_storage", None)
    return BudgetTreeService(session, storage=storage, settings=settings, actor=principal.sub)


ServiceDep = Annotated[BudgetTreeService, Depends(get_budget_tree_service)]


#: Global full view of the budget tab: `access.BUDGET_READ_PERMISSIONS`. Each of them
#: shows ALL nodes. Without one of them the team scope (view_team_id) applies.
_has_full_view = has_budget_read


async def _view_team_ids(service: BudgetTreeService, sub: str) -> set[UUID]:
    from app.modules.teams.held_roles import team_view_ids

    return await team_view_ids(service.session, sub)


async def _require_node_view(
    service: BudgetTreeService, principal: Principal, budget_id: UUID
) -> None:
    """Require the full view, or a node in a subtree of a Team of the principal.

    The Teams are those where a role of the team gives the principal ``team.view``
    (``team_view_ids``, spec 003708).

    Raises:
        ForbiddenError: The principal has neither the full view nor the team
            scope on this node.
    """
    if _has_full_view(principal):
        return
    member = await _view_team_ids(service, principal.sub)
    if not await service.can_view_node(budget_id, member):
        raise ForbiddenError("no access to this cost centre")


async def _booking_scope(service: BudgetTreeService, principal: Principal) -> set[UUID] | None:
    """Return the team scope for linked bookings, or ``None`` for the full view."""
    if _has_full_view(principal):
        return None
    return await _view_team_ids(service, principal.sub)


@router.get(
    "/budgets",
    response_model=list[BudgetTreeNodeOut],
    responses=_errors(401, 403),
)
async def list_budget_tree(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
    team_id: Annotated[UUID | None, Query(alias="teamId")] = None,
) -> list[BudgetTreeNodeOut]:
    """Cost-center tree with allocated, committed and available per fiscal year.

    Each node also carries its ``pathKey``. ``org.finance.budget.view``,
    ``org.finance.budget.configure`` or ``org.finance.booking.manage`` give the full view. Without
    one of them the team scope applies. The response then holds only the subtrees
    whose ``viewTeamId`` matches a member Team, and it returns them as
    roots. A principal with neither gets an empty list.
    """
    if _has_full_view(principal):
        return await service.get_tree(team_id=team_id)
    member = await _view_team_ids(service, principal.sub)
    return await service.get_tree(team_id=team_id, visible_team_ids=member)


def _find_subtree(roots: Sequence[BudgetTreeNodeOut], node_id: UUID) -> BudgetTreeNodeOut | None:
    """Return the node with `node_id` from the forest, depth first, or None."""
    hits = (node if node.id == node_id else _find_subtree(node.children, node_id) for node in roots)
    return next((hit for hit in hits if hit is not None), None)


@router.get(
    "/budget/export.xlsx",
    responses=_errors(401, 403),
)
async def export_budget_xlsx(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal(EXPORT_PERMISSION))],
    team_id: Annotated[UUID | None, Query(alias="teamId")] = None,
    node_id: Annotated[UUID | None, Query(alias="node")] = None,
    fiscal_year_id: Annotated[UUID | None, Query(alias="fiscalYear")] = None,
) -> Response:
    """Export the budget tree as ``.xlsx``, filtered like the dashboard.

    ``team``, ``node`` and ``fiscalYear`` mirror the active dashboard
    filters. ``node`` selects a subtree and exports that node and its subtree
    only.
    """
    from app.shared.xlsx import XLSX_MEDIA_TYPE, build_budget_workbook

    tree = await service.get_tree(team_id=team_id)
    sub = _find_subtree(tree, node_id) if node_id is not None else None
    roots = tree if node_id is None else ([sub] if sub is not None else [])
    labels = await service.fiscal_year_label_map()
    data = build_budget_workbook(roots, fiscal_year_labels=labels, fiscal_year_id=fiscal_year_id)
    await audit_record(
        service.session,
        actor=principal.sub,
        action=AuditAction.EXPORT,
        target_type="export",
        target_id="budget.xlsx",
        data={
            "team_id": str(team_id) if team_id else None,
            "node_id": str(node_id) if node_id else None,
            "fiscal_year_id": str(fiscal_year_id) if fiscal_year_id else None,
        },
    )
    await service.session.commit()
    return Response(
        content=data,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="budget.xlsx"'},
    )


@router.post(
    "/budgets",
    response_model=BudgetNodeOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def create_budget_node(payload: BudgetNodeCreate, service: ServiceDep) -> BudgetNodeOut:
    """Create a cost center: a top level with ``teamId``, a child with ``parentId``."""
    return await service.create_node(payload)


@router.patch(
    "/budgets/{budget_id}",
    response_model=BudgetNodeOut,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(400, 401, 403, 404, 422),
)
async def update_budget_node(
    budget_id: UUID, payload: BudgetNodeUpdate, service: ServiceDep
) -> BudgetNodeOut:
    """Update a cost center: the name or the active flag."""
    return await service.update_node(budget_id, payload)


@router.delete(
    "/budgets/{budget_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(401, 403, 404, 409),
)
async def delete_budget_node(budget_id: UUID, service: ServiceDep) -> None:
    """Delete a cost center. A node with children or allocations gives 409."""
    await service.delete_node(budget_id)


def _stored_out(use: StoredUse) -> StoredCostCentreOut:
    """The hint of one stored cost centre; the successor only when the use takes one."""
    successor = use.budget if use.state == "successor" else None
    return StoredCostCentreOut(
        budgetId=use.stored_id,
        state=use.state,
        fiscalYearId=use.fiscal_year.id if use.fiscal_year else None,
        year=use.year,
        successorId=successor.id if successor else None,
        successorKey=successor.path_key if successor else None,
        successorName=successor.name if successor else None,
    )


@router.get(
    "/stored-cost-centres",
    response_model=StoredCostCentresOut,
    dependencies=[
        Depends(require_any_permission(*BUDGET_READ_PERMISSIONS, "org.admin.flow.manage"))
    ],
    responses=_errors(401, 403),
)
async def stored_cost_centres(
    service: ServiceDep,
    ids: Annotated[list[UUID], Query(alias="id", max_length=200)] = [],  # noqa: B006
) -> StoredCostCentresOut:
    """The hint of each stored cost centre of a setting in the fiscal year of today.

    The settings are the Mollie cost centres, the income cost centre of an Event and the
    cost centres of the Ablauf (spec 003287). `years` names the fiscal year of today of each
    top-level budget for the picker of a setting.
    """
    uses = await service.stored_now(ids)
    return StoredCostCentresOut(
        years=tuple(
            CurrentYearOut(budgetId=top, fiscalYearId=fy)
            for top, fy in await service.current_years()
        ),
        items=tuple(_stored_out(use) for use in uses),
    )


@router.get(
    "/budgets/{budget_id}/applications",
    response_model=list[BudgetApplicationOut],
    responses=_errors(401, 403, 404),
)
async def list_budget_applications(
    budget_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
    fiscal_year_id: Annotated[UUID | None, Query(alias="fiscalYear")] = None,
) -> list[BudgetApplicationOut]:
    """List the applications of this cost center and of its subtree.

    The ``fiscalYear`` filter is optional. The caller needs the full view or the
    team scope on the node.
    """
    await _require_node_view(service, principal, budget_id)
    return await service.list_applications(budget_id, fiscal_year_id)


@router.get(
    "/budgets/{budget_id}/expenses",
    response_model=list[ExpenseOut],
    responses=_errors(401, 403, 404),
)
async def list_budget_expenses(
    budget_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
    fiscal_year_id: Annotated[UUID | None, Query(alias="fiscalYear")] = None,
) -> list[ExpenseOut]:
    """List the standalone expenses of this cost center and of its subtree.

    The ``fiscalYear`` filter is optional. The caller needs the full view or the
    team scope on the node.
    """
    await _require_node_view(service, principal, budget_id)
    return await service.list_expenses(budget_id, fiscal_year_id)


@router.post(
    "/budgets/{budget_id}/expenses",
    response_model=ExpenseOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def create_budget_expense(
    budget_id: UUID,
    payload: ExpenseCreate,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.booking.manage"))],
) -> ExpenseOut:
    """Book an expense without an application against a cost center and fiscal year."""
    return await service.create_expense(budget_id, payload, actor=principal.sub)


@router.delete(
    "/budget-expenses/{expense_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_principal("org.finance.booking.manage"))],
    responses=_errors(401, 403, 404, 409),
)
async def delete_budget_expense(expense_id: UUID, service: ServiceDep) -> None:
    """Delete a booked expense or income."""
    await service.delete_expense(expense_id)


@router.get(
    "/budget-expenses/{expense_id}/sub-bookings",
    response_model=list[ExpenseOut],
    dependencies=[Depends(require_any_permission(*BUDGET_READ_PERMISSIONS))],
    responses=_errors(401, 403, 404),
)
async def list_sub_bookings(expense_id: UUID, service: ServiceDep) -> list[ExpenseOut]:
    """List the sub-bookings of a booking, for the expand row in the bookings tab."""
    return await service.list_sub_expenses(expense_id)


@router.post(
    "/budget-expenses/{expense_id}/sub-bookings",
    response_model=ExpenseOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(401, 403, 404, 409, 422),
)
async def create_sub_booking(
    expense_id: UUID,
    payload: SubBookingCreate,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.booking.manage"))],
) -> ExpenseOut:
    """Create a sub-booking by hand.

    The sub-booking inherits the cost center, the fiscal year and the kind from
    the parent booking.
    """
    return await service.create_sub_booking(expense_id, payload, actor=principal.sub)


@router.post(
    "/expenses",
    response_model=ExpenseOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def book_expense(
    payload: ExpenseCreate,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.booking.manage"))],
) -> ExpenseOut:
    """Book an expense or an income.

    A standalone booking uses ``budgetId``. A booking with ``applicationId``
    binds to an application. It inherits cost center and fiscal year from that
    application and replaces its binding.
    """
    return await service.book_expense(payload, actor=principal.sub)


@router.get(
    "/expenses",
    response_model=Page[ExpenseOut],
    dependencies=[Depends(require_any_permission(*BUDGET_READ_PERMISSIONS))],
    responses=_errors(401, 403, 404),
)
async def list_expenses(
    service: ServiceDep,
    expense_id: Annotated[UUID | None, Query(alias="id")] = None,
    budget_id: Annotated[UUID | None, Query(alias="budget")] = None,
    fiscal_year_id: Annotated[UUID | None, Query(alias="fiscalYear")] = None,
    kind: Annotated[ExpenseKind | None, Query()] = None,
    application_id: Annotated[UUID | None, Query(alias="applicationId")] = None,
    q: Annotated[str | None, Query()] = None,
    amount_min: Annotated[Decimal | None, Query(alias="amountMin", ge=0)] = None,
    amount_max: Annotated[Decimal | None, Query(alias="amountMax", ge=0)] = None,
    created_from: Annotated[str | None, Query(alias="createdFrom")] = None,
    created_to: Annotated[str | None, Query(alias="createdTo")] = None,
    sort: Annotated[
        Literal["createdAt", "amount", "invoiceDate", "paymentDate"] | None, Query()
    ] = None,
    order: Annotated[Literal["asc", "desc"] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[ExpenseOut]:
    """List bookings, filtered and sorted, with offset paging.

    ``id`` selects the exact booking for the deep link.
    ``budget`` includes the subtree. ``kind`` is ``expense`` or ``income``.
    ``q`` searches the descriptions. ``amountMin`` and ``amountMax`` bound the
    amount. ``sort`` and ``order`` set the column sort.

    Every budget role reads the bookings: view, structure and book. ``sort`` passes
    through unchanged, because it is already Literal-validated and the service knows all
    four columns.
    """
    return await service.list_expenses_paged(
        expense_id=expense_id,
        budget_id=budget_id,
        fiscal_year_id=fiscal_year_id,
        kind=kind,
        application_id=application_id,
        q=q,
        amount_min=amount_min,
        amount_max=amount_max,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.get(
    "/expenses/export.xlsx",
    responses=_errors(401, 403),
)
async def export_expenses_xlsx(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal(EXPORT_PERMISSION))],
    budget_id: Annotated[UUID | None, Query(alias="budget")] = None,
    fiscal_year_id: Annotated[UUID | None, Query(alias="fiscalYear")] = None,
    kind: Annotated[ExpenseKind | None, Query()] = None,
    q: Annotated[str | None, Query()] = None,
    amount_min: Annotated[Decimal | None, Query(alias="amountMin", ge=0)] = None,
    amount_max: Annotated[Decimal | None, Query(alias="amountMax", ge=0)] = None,
    created_from: Annotated[str | None, Query(alias="createdFrom")] = None,
    created_to: Annotated[str | None, Query(alias="createdTo")] = None,
    ids: Annotated[list[UUID] | None, Query()] = None,
) -> Response:
    """Export the filtered bookings as ``.xlsx``, with the same content as the list.

    The optional ``ids`` restricts the export to the selected
    bookings. The route narrows the filtered page to those IDs, so the
    selection stays a subset of the current filter.
    """
    from app.shared.xlsx import XLSX_MEDIA_TYPE, build_expenses_workbook

    page = await service.list_expenses_paged(
        budget_id=budget_id,
        fiscal_year_id=fiscal_year_id,
        kind=kind,
        q=q,
        amount_min=amount_min,
        amount_max=amount_max,
        created_from=created_from,
        created_to=created_to,
        limit=10_000,
        offset=0,
    )
    wanted = frozenset(ids or ())
    items = [e for e in page.items if e.id in wanted] if ids else page.items
    data = build_expenses_workbook(items)
    await audit_record(
        service.session,
        actor=principal.sub,
        action=AuditAction.EXPORT,
        target_type="export",
        target_id="buchungen.xlsx",
        data={"rows": len(items)},
    )
    await service.session.commit()
    return Response(
        content=data,
        media_type=XLSX_MEDIA_TYPE,
        headers={"Content-Disposition": 'attachment; filename="buchungen.xlsx"'},
    )


@router.patch(
    "/budget-expenses/{expense_id}",
    response_model=ExpenseOut,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def update_budget_expense(
    expense_id: UUID,
    payload: ExpenseUpdate,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.booking.manage"))],
) -> ExpenseOut:
    """Update the amount or the description of a booking."""
    return await service.update_expense(expense_id, payload)


@router.post(
    "/budget-transfers",
    response_model=TransferOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def create_transfer(
    payload: TransferCreate,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.booking.manage"))],
) -> TransferOut:
    """Transfer from one cost center to another.

    The transfer books an expense and an income in the same fiscal year.
    """
    return await service.create_transfer(payload, actor=principal.sub)


@router.get(
    "/budget-transfers",
    response_model=Page[TransferRowOut],
    dependencies=[Depends(require_principal("org.finance.booking.manage"))],
    responses=_errors(401, 403, 404),
)
async def list_transfers(
    service: ServiceDep,
    transfer_id: Annotated[UUID | None, Query(alias="id")] = None,
    budget_id: Annotated[UUID | None, Query(alias="budget")] = None,
    fiscal_year_id: Annotated[UUID | None, Query(alias="fiscalYear")] = None,
    q: Annotated[str | None, Query()] = None,
    amount_min: Annotated[Decimal | None, Query(alias="amountMin", ge=0)] = None,
    amount_max: Annotated[Decimal | None, Query(alias="amountMax", ge=0)] = None,
    created_from: Annotated[str | None, Query(alias="createdFrom")] = None,
    created_to: Annotated[str | None, Query(alias="createdTo")] = None,
    sort: Annotated[
        Literal["createdAt", "amount", "invoiceDate", "paymentDate"] | None, Query()
    ] = None,
    order: Annotated[Literal["asc", "desc"] | None, Query()] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> Page[TransferRowOut]:
    """List transfers as single rows, filtered and sorted, with offset paging.

    The filters mirror ``GET /expenses``. ``id`` selects the exact transfer for
    a deep link. ``budget`` matches EITHER cost centre and includes the
    subtree. ``q`` searches the description and the note.
    """
    return await service.list_transfers_paged(
        transfer_id=transfer_id,
        budget_id=budget_id,
        fiscal_year_id=fiscal_year_id,
        q=q,
        amount_min=amount_min,
        amount_max=amount_max,
        created_from=created_from,
        created_to=created_to,
        sort=sort,
        order=order,
        limit=limit,
        offset=offset,
    )


@router.patch(
    "/budget-transfers/{transfer_id}",
    response_model=TransferRowOut,
    dependencies=[Depends(require_principal("org.finance.booking.manage"))],
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def update_transfer(
    transfer_id: UUID, payload: TransferUpdate, service: ServiceDep
) -> TransferRowOut:
    """Patch both legs of a transfer at once.

    The amount, the description, the note and the two business dates apply to
    the source expense and to the target income together. The two cost centres
    are immutable: a request that names a different pair answers 409, because a
    different pair is a new transfer.
    """
    return await service.update_transfer(transfer_id, payload)


@router.delete(
    "/budget-transfers/{transfer_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_principal("org.finance.booking.manage"))],
    responses=_errors(401, 403, 404, 409),
)
async def delete_transfer(transfer_id: UUID, service: ServiceDep) -> None:
    """Delete a transfer, that is both of its bookings.

    ``DELETE /budget-expenses/{id}`` on either leg removes the pair too and
    stays supported.
    """
    await service.delete_transfer(transfer_id)


#: A write of an invoice needs ``org.finance.invoice.manage`` (spec 003582).
_INVOICE_WRITE = Depends(require_any_permission(*INVOICE_WRITE_PERMISSIONS))
#: Every budget role may read an invoice.
_INVOICE_READ = Depends(require_any_permission(*BUDGET_READ_PERMISSIONS))


@router.get(
    "/invoices",
    response_model=InvoicePage,
    dependencies=[_INVOICE_READ],
    responses=_errors(401, 403),
)
async def list_invoices(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
    invoice_id: Annotated[UUID | None, Query(alias="id")] = None,
    q: Annotated[str | None, Query()] = None,
    status: Annotated[InvoiceStatus | None, Query()] = None,
    booked: Annotated[bool | None, Query()] = None,
    gross_min: Annotated[Decimal | None, Query(alias="grossMin", ge=0)] = None,
    gross_max: Annotated[Decimal | None, Query(alias="grossMax", ge=0)] = None,
    issue_from: Annotated[str | None, Query(alias="issueFrom")] = None,
    issue_to: Annotated[str | None, Query(alias="issueTo")] = None,
    due_from: Annotated[str | None, Query(alias="dueFrom")] = None,
    due_to: Annotated[str | None, Query(alias="dueTo")] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> InvoicePage:
    """List invoices with fuzzy search, filters and offset paging.

    ``id`` selects the exact invoice for the deep link.
    The newest issue date comes first. ``q`` searches number, supplier and note.
    ``status`` is ``open`` or ``paid``. ``grossMin`` and ``grossMax`` bound the
    gross amount. ``issueFrom``/``issueTo`` and ``dueFrom``/``dueTo`` bound the
    dates. ``linkedBookings`` holds only the bookings on visible cost centres.
    ``booked`` keeps the invoices with or without a visible booking. ``counts``
    holds the size of the list segments (all, inbox, booked, paid) under the
    other filters.
    """
    return await service.list_invoices_paged(
        invoice_id=invoice_id,
        q=q,
        status=status,
        booked=booked,
        gross_min=gross_min,
        gross_max=gross_max,
        issue_from=issue_from,
        issue_to=issue_to,
        due_from=due_from,
        due_to=due_to,
        visible_team_ids=await _booking_scope(service, principal),
        limit=limit,
        offset=offset,
    )


@router.get(
    "/invoices/{invoice_id}",
    response_model=InvoiceOut,
    dependencies=[_INVOICE_READ],
    responses=_errors(401, 403, 404),
)
async def get_invoice(
    invoice_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> InvoiceOut:
    """Read one invoice with the bookings on visible cost centres."""
    return await service.get_invoice(
        invoice_id, visible_team_ids=await _booking_scope(service, principal)
    )


@router.post(
    "/invoices",
    response_model=InvoiceOut,
    status_code=status.HTTP_201_CREATED,
    responses=_errors(400, 401, 403, 422),
)
async def create_invoice(
    payload: InvoiceCreate,
    service: ServiceDep,
    principal: Annotated[Principal, _INVOICE_WRITE],
) -> InvoiceOut:
    """Create an invoice, optionally with the receipt of a ZUGFeRD import."""
    return await service.create_invoice(payload, actor=principal.sub)


@router.patch(
    "/invoices/{invoice_id}",
    response_model=InvoiceOut,
    dependencies=[_INVOICE_WRITE],
    responses=_errors(400, 401, 403, 404, 422),
)
async def update_invoice(
    invoice_id: UUID, payload: InvoiceUpdate, service: ServiceDep
) -> InvoiceOut:
    """Update the fields of an invoice that the payload sets."""
    return await service.update_invoice(invoice_id, payload)


@router.delete(
    "/invoices/{invoice_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[_INVOICE_WRITE],
    responses=_errors(401, 403, 404),
)
async def delete_invoice(invoice_id: UUID, service: ServiceDep) -> None:
    """Delete an invoice. Its bookings stay, without the invoice link."""
    await service.delete_invoice(invoice_id)


@router.post(
    "/invoices/parse",
    response_model=InvoiceParseResult,
    dependencies=[Depends(_enforce_invoice_body)],
    responses=_errors(401, 403, 413, 415, 422, 503),
)
async def parse_invoice(
    service: ServiceDep,
    principal: Annotated[Principal, _INVOICE_WRITE],
    file: Annotated[UploadFile, File()],
) -> InvoiceParseResult:
    """Parse a ZUGFeRD/Factur-X PDF into fields plus a file handle for the dialog.

    A PDF without valid Factur-X data yields 422 ``invoice_not_zugferd``. The
    UI then offers manual entry. A currency other than EUR yields 422
    ``invoice_currency_unsupported``.

    The route needs the write permission, because the import stores the original PDF.
    """
    data = await file.read()
    try:
        return await service.parse_invoice_file(data, filename=file.filename)
    except UnsupportedInvoiceCurrencyError as exc:
        raise ValidationProblem(
            f"Only EUR invoices are supported (got {exc.currency}).",
            code="invoice_currency_unsupported",
        ) from exc
    except NotZugferdError as exc:
        raise ValidationProblem(
            "No embedded ZUGFeRD/Factur-X data found.",
            code="invoice_not_zugferd",
        ) from exc


@router.post(
    "/invoices/file",
    response_model=InvoiceFileResult,
    dependencies=[Depends(_enforce_invoice_body)],
    responses=_errors(401, 403, 413, 415, 503),
)
async def upload_invoice_file(
    service: ServiceDep,
    principal: Annotated[Principal, _INVOICE_WRITE],
    file: Annotated[UploadFile, File()],
) -> InvoiceFileResult:
    """Store a receipt PDF without ZUGFeRD parsing.

    The route returns a file handle for the entry dialog, so that a manually
    entered invoice also carries a receipt.

    The route needs the write permission, because it stores the original PDF, also for a
    receipt without ZUGFeRD data.
    """
    data = await file.read()
    return await service.store_invoice_file(data, filename=file.filename)


@router.get(
    "/invoices/{invoice_id}/file",
    dependencies=[_INVOICE_READ],
    responses=_errors(401, 403, 404, 503),
    response_class=Response,
)
async def get_invoice_file(
    invoice_id: UUID,
    service: ServiceDep,
    inline: Annotated[bool, Query()] = False,
) -> Response:
    """Stream the original receipt from the server.

    MinIO is internal, so the route serves no presigned URL. Hardening: the
    route does NOT trust the client-supplied ``file_mime`` on the serve path.
    The upload already enforces ``application/pdf``. Therefore the route forces
    the media type to ``application/pdf`` and adds ``Content-Disposition:
    attachment``. An HTML polyglot stored as a PDF then cannot render in the
    app origin. ``?inline=true`` gives the sandboxed preview of the file viewer
    (spec 001083): the ``sandbox`` CSP gives the file an opaque origin.
    """
    data, _mime, name = await service.invoice_file_bytes(invoice_id)
    return file_response(data, name=name, mime="application/pdf", inline=inline)


@router.get(
    "/budget-years",
    response_model=list[BudgetYearOut],
    responses=_errors(401, 403),
)
async def list_budget_years(
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
    late: Annotated[bool, Query()] = False,
) -> list[BudgetYearOut]:
    """List the pairs of a budget and a fiscal year that a new booking can take.

    A form asks for the pair before the cost center. A year is in the list when it is
    not closed and not past, and in a budget with a plan only when its plan is in
    force. `late` adds the past years that are not closed: the form of a booking and
    of a transfer asks for them, the assignment of an Antrag does not. The full view
    gives every budget. Without it the list holds the budgets with a cost center that
    a Team of the principal reads.
    """
    if _has_full_view(principal):
        return await service.choosable_pairs(None, late=late)
    return await service.choosable_pairs(await _view_team_ids(service, principal.sub), late=late)


@router.get(
    "/budgets/{budget_id}/fiscal-years",
    response_model=list[FiscalYearOut],
    responses=_errors(401, 403, 404, 422),
)
async def list_fiscal_years(
    budget_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal())],
) -> list[FiscalYearOut]:
    """List the fiscal years of the top-level budget above this node.

    Any node is allowed. A node below the top level resolves to its top-level
    ancestor, because a scoped root is often a sub cost center. The caller
    needs the full view or the team scope on the node.
    """
    await _require_node_view(service, principal, budget_id)
    return await service.list_fiscal_years(budget_id)


@router.post(
    "/budgets/{budget_id}/fiscal-years",
    response_model=FiscalYearOut,
    status_code=status.HTTP_201_CREATED,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(400, 401, 403, 404, 422),
)
async def create_fiscal_year(
    budget_id: UUID, payload: FiscalYearCreate, service: ServiceDep
) -> FiscalYearOut:
    """Create a fiscal year.

    Each year exists at most once per top budget. A duplicate year gives 422.
    """
    return await service.create_fiscal_year(budget_id, payload)


@router.patch(
    "/budgets/{budget_id}/fiscal-years/{fiscal_year_id}",
    response_model=FiscalYearOut,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def update_fiscal_year(
    budget_id: UUID,
    fiscal_year_id: UUID,
    payload: FiscalYearUpdate,
    service: ServiceDep,
) -> FiscalYearOut:
    """Update a fiscal year. The route checks the disjointness again."""
    return await service.update_fiscal_year(budget_id, fiscal_year_id, payload)


@router.get(
    "/budgets/{budget_id}/fiscal-years/{fiscal_year_id}/close-check",
    response_model=FiscalYearCloseCheck,
    responses=_errors(401, 403, 404, 422),
)
async def check_fiscal_year_close(
    budget_id: UUID,
    fiscal_year_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.budget.configure"))],
) -> FiscalYearCloseCheck:
    """Say what the close of a fiscal year leaves open.

    The answer names the Anträge of the year that are not in an end state and a
    Nachtrag of the plan in draft. The dialog of the close shows both.
    """
    return await service.close_check(budget_id, fiscal_year_id)


@router.post(
    "/budgets/{budget_id}/fiscal-years/{fiscal_year_id}/close",
    response_model=FiscalYearOut,
    responses=_errors(401, 403, 404, 422),
)
async def close_fiscal_year(
    budget_id: UUID,
    fiscal_year_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.budget.configure"))],
) -> FiscalYearOut:
    """Close a fiscal year ("abschließen").

    The year is then frozen: bookings, transfers, allocations and application
    assignments on it answer 409 `fiscal_year_closed`. A closed year stays
    closed on a second call.
    """
    return await service.set_fiscal_year_closed(budget_id, fiscal_year_id, closed=True)


@router.post(
    "/budgets/{budget_id}/fiscal-years/{fiscal_year_id}/reopen",
    response_model=FiscalYearOut,
    responses=_errors(401, 403, 404, 422),
)
async def reopen_fiscal_year(
    budget_id: UUID,
    fiscal_year_id: UUID,
    service: ServiceDep,
    principal: Annotated[Principal, Depends(require_principal("org.finance.budget.configure"))],
) -> FiscalYearOut:
    """Reopen a closed fiscal year. Its money data can change again."""
    return await service.set_fiscal_year_closed(budget_id, fiscal_year_id, closed=False)


@router.delete(
    "/budgets/{budget_id}/fiscal-years/{fiscal_year_id}",
    status_code=status.HTTP_204_NO_CONTENT,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(401, 403, 404, 409, 422),
)
async def delete_fiscal_year(budget_id: UUID, fiscal_year_id: UUID, service: ServiceDep) -> None:
    """Delete a fiscal year of a top-level budget.

    A fiscal year that still carries bookings, allocations or assigned
    applications answers 409. Those rows must go first, because the delete
    would otherwise drop or orphan money data.
    """
    await service.delete_fiscal_year(budget_id, fiscal_year_id)


@router.put(
    "/budgets/{budget_id}/allocations/{fiscal_year_id}",
    response_model=AllocationOut,
    dependencies=[Depends(require_principal("org.finance.budget.configure"))],
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def set_allocation(
    budget_id: UUID,
    fiscal_year_id: UUID,
    payload: AllocationSet,
    service: ServiceDep,
) -> AllocationOut:
    """Set the top-down allocation. A children sum above the parent gives 422."""
    return await service.set_allocation(budget_id, fiscal_year_id, payload)


@router.post(
    "/applications/{application_id}/assign-budget",
    response_model=AssignBudgetOut,
    dependencies=[Depends(require_principal("org.application.edit"))],
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def assign_budget(
    application_id: UUID, payload: AssignBudgetRequest, service: ServiceDep
) -> AssignBudgetOut:
    """Assign an application to a cost center and set the fiscal year.

    ``budgetId=null`` clears the assignment.
    """
    return await service.assign_budget(application_id, payload)


@router.post(
    "/applications/{application_id}/move-fiscal-year",
    response_model=AssignBudgetOut,
    dependencies=[Depends(require_principal("org.application.edit"))],
    responses=_errors(400, 401, 403, 404, 409, 422),
)
async def move_fiscal_year(
    application_id: UUID, payload: MoveFiscalYearRequest, service: ServiceDep
) -> AssignBudgetOut:
    """Move an application to another fiscal year.

    The route checks that the fiscal year stays consistent with the top budget.
    """
    return await service.move_fiscal_year(application_id, payload)
