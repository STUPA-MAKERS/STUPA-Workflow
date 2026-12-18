"""Router tests for the budget tree: endpoint wiring without a DB.

The tests replace the auth principal and `BudgetTreeService` through `dependency_overrides`.
The integration suite covers the real DB paths. This file covers every route and the service
factory hook.
"""

from __future__ import annotations

import uuid
from datetime import UTC, date
from decimal import Decimal
from types import SimpleNamespace
from typing import Any

import pytest
from fastapi.testclient import TestClient

from app.deps import get_current_applicant, get_current_principal
from app.main import create_app
from app.modules.auth.principal import Principal
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_router import ServiceDep, get_budget_tree_service
from app.modules.budget.tree_schemas import (
    AllocationOut,
    AssignBudgetOut,
    BudgetNodeOut,
    BudgetTreeNodeOut,
    ExpenseOut,
    FiscalYearOut,
    InvoiceOut,
    InvoicePage,
    InvoiceSegmentCounts,
    TransferRowOut,
)
from app.settings import load_settings
from app.shared.paging import Page

_BID = uuid.uuid4()
_GID = uuid.uuid4()
_FYID = uuid.uuid4()
_AID = uuid.uuid4()
_EID = uuid.uuid4()
_TID = uuid.uuid4()
_PERMS = (
    "org.finance.budget.configure",
    "org.finance.booking.manage",
    "org.finance.invoice.manage",
    "org.finance.budget.view",
    "org.application.edit",
)


def _expense_out() -> ExpenseOut:
    from datetime import datetime

    return ExpenseOut(
        id=_EID,
        budgetId=_BID,
        pathKey="VS",
        fiscalYearId=_FYID,
        amount=Decimal("42.00"),
        currency="EUR",
        description="Rechnung",
        actor="admin",
        createdAt=datetime(2026, 6, 9, tzinfo=UTC),
    )


def _invoice_out() -> InvoiceOut:
    from datetime import datetime

    return InvoiceOut(
        id=uuid.uuid4(),
        number="R-2026-1",
        grossAmount=Decimal("119.00"),
        currency="EUR",
        status="open",
        createdAt=datetime(2026, 6, 9, tzinfo=UTC),
    )


def _transfer_row() -> TransferRowOut:
    from datetime import datetime

    return TransferRowOut(
        transferId=_TID,
        expenseId=_EID,
        incomeId=uuid.uuid4(),
        fromBudgetId=_BID,
        fromPathKey="VS",
        toBudgetId=uuid.uuid4(),
        toPathKey="VS-800",
        fiscalYearId=_FYID,
        amount=Decimal("42.00"),
        currency="EUR",
        description="Umbuchung",
        createdAt=datetime(2026, 6, 9, tzinfo=UTC),
    )


def _node_out() -> BudgetNodeOut:
    return BudgetNodeOut(
        id=_BID,
        parentId=None,
        teamId=_GID,
        key="VS",
        pathKey="VS",
        name="VS-Mittel",
        currency="EUR",
        active=True,
    )


class _FakeAuditResult:
    def scalar_one_or_none(self) -> None:
        return None


class _FakeAuditSession:
    """Minimal session for the audit hook in the export endpoints. It touches no DB."""

    def __init__(self) -> None:
        self.entries: list[Any] = []
        self.committed = False

    async def execute(self, _stmt: object) -> _FakeAuditResult:
        return _FakeAuditResult()

    def add(self, obj: object) -> None:
        self.entries.append(obj)

    async def flush(self) -> None:
        pass

    async def commit(self) -> None:
        self.committed = True


class _FakeService:
    def __init__(self) -> None:
        self.calls: dict[str, Any] = {}
        self.session = _FakeAuditSession()

    async def get_tree(
        self, *, team_id: Any = None, visible_team_ids: Any = None
    ) -> list[BudgetTreeNodeOut]:
        self.calls["tree"] = team_id
        self.calls["scope"] = visible_team_ids
        return [
            BudgetTreeNodeOut(
                id=_BID,
                parentId=None,
                teamId=_GID,
                key="VS",
                pathKey="VS",
                name="VS-Mittel",
                currency="EUR",
                active=True,
            )
        ]

    async def create_node(self, payload: object) -> BudgetNodeOut:
        self.calls["create"] = payload
        return _node_out()

    async def update_node(self, budget_id: uuid.UUID, payload: object) -> BudgetNodeOut:
        self.calls["update"] = budget_id
        return _node_out()

    async def delete_node(self, budget_id: uuid.UUID) -> None:
        self.calls["delete"] = budget_id

    async def list_fiscal_years(self, budget_id: uuid.UUID) -> list[FiscalYearOut]:
        self.calls["list_fy"] = budget_id
        return [_fy_out()]

    async def create_fiscal_year(self, budget_id: uuid.UUID, payload: object) -> FiscalYearOut:
        self.calls["create_fy"] = budget_id
        return _fy_out()

    async def update_fiscal_year(
        self, budget_id: uuid.UUID, fiscal_year_id: uuid.UUID, payload: object
    ) -> FiscalYearOut:
        self.calls["update_fy"] = (budget_id, fiscal_year_id)
        return _fy_out()

    async def delete_fiscal_year(self, budget_id: uuid.UUID, fiscal_year_id: uuid.UUID) -> None:
        self.calls["delete_fy"] = (budget_id, fiscal_year_id)

    async def set_fiscal_year_closed(
        self, budget_id: uuid.UUID, fiscal_year_id: uuid.UUID, *, closed: bool
    ) -> FiscalYearOut:
        self.calls["close_fy"] = (budget_id, fiscal_year_id, closed)
        return _fy_out()

    async def list_transfers_paged(self, **kwargs: Any) -> Page[TransferRowOut]:
        self.calls["list_transfers_paged"] = kwargs
        return Page(items=[_transfer_row()], total=1, limit=50, offset=0)

    async def update_transfer(self, transfer_id: uuid.UUID, payload: object) -> TransferRowOut:
        self.calls["update_transfer"] = (transfer_id, payload)
        return _transfer_row()

    async def delete_transfer(self, transfer_id: uuid.UUID) -> None:
        self.calls["delete_transfer"] = transfer_id

    async def set_allocation(
        self, budget_id: uuid.UUID, fiscal_year_id: uuid.UUID, payload: object
    ) -> AllocationOut:
        self.calls["alloc"] = (budget_id, fiscal_year_id)
        return AllocationOut(
            budgetId=budget_id, fiscalYearId=fiscal_year_id, allocated=Decimal("500")
        )

    async def assign_budget(self, application_id: uuid.UUID, payload: object) -> AssignBudgetOut:
        self.calls["assign"] = application_id
        return AssignBudgetOut(applicationId=application_id, budgetId=_BID, fiscalYearId=_FYID)

    async def move_fiscal_year(self, application_id: uuid.UUID, payload: object) -> AssignBudgetOut:
        self.calls["move"] = application_id
        return AssignBudgetOut(applicationId=application_id, budgetId=_BID, fiscalYearId=_FYID)

    async def create_expense(
        self, budget_id: uuid.UUID, payload: object, *, actor: str
    ) -> ExpenseOut:
        self.calls["create_expense"] = (budget_id, actor)
        return _expense_out()

    async def list_expenses(
        self, budget_id: uuid.UUID, fiscal_year_id: Any = None
    ) -> list[ExpenseOut]:
        self.calls["list_expenses"] = (budget_id, fiscal_year_id)
        return [_expense_out()]

    async def delete_expense(self, expense_id: uuid.UUID) -> None:
        self.calls["delete_expense"] = expense_id

    async def list_expenses_paged(self, **kwargs: Any) -> Page[ExpenseOut]:
        self.calls["list_expenses_paged"] = kwargs
        return Page(items=[_expense_out()], total=1, limit=50, offset=0)

    async def fiscal_year_label_map(self) -> dict[uuid.UUID, str]:
        self.calls["fy_labels"] = True
        return {_FYID: "2026"}

    async def list_invoices_paged(self, **kwargs: Any) -> InvoicePage:
        self.calls["list_invoices_paged"] = kwargs
        return InvoicePage(
            items=[_invoice_out()],
            total=1,
            limit=50,
            offset=0,
            counts=InvoiceSegmentCounts(all=1, inbox=1, booked=0, paid=0),
        )

    async def create_invoice(self, payload: Any, *, actor: str) -> InvoiceOut:
        self.calls["create_invoice"] = (payload, actor)
        return _invoice_out()


def _fy_out() -> FiscalYearOut:
    return FiscalYearOut(
        id=_FYID,
        budgetId=_BID,
        year=2026,
        display="2026",
        startDate=date(2026, 1, 1),
        endDate=date(2026, 12, 31),
        active=True,
    )


@pytest.fixture
def fake() -> _FakeService:
    return _FakeService()


@pytest.fixture
def client(fake: _FakeService) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="admin", permissions=set(_PERMS)
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    return TestClient(app)


def test_list_tree(client: TestClient, fake: _FakeService) -> None:
    resp = client.get("/api/budgets", params={"teamId": str(_GID)})
    assert resp.status_code == 200
    assert resp.json()[0]["pathKey"] == "VS"
    assert fake.calls["tree"] == _GID


def test_create_node(client: TestClient, fake: _FakeService) -> None:
    resp = client.post("/api/budgets", json={"key": "VS", "name": "VS-Mittel", "teamId": str(_GID)})
    assert resp.status_code == 201
    assert resp.json()["pathKey"] == "VS"
    assert "create" in fake.calls


def test_update_node(client: TestClient, fake: _FakeService) -> None:
    resp = client.patch(f"/api/budgets/{_BID}", json={"name": "Neu"})
    assert resp.status_code == 200
    assert fake.calls["update"] == _BID


def test_delete_node(client: TestClient, fake: _FakeService) -> None:
    resp = client.delete(f"/api/budgets/{_BID}")
    assert resp.status_code == 204
    assert fake.calls["delete"] == _BID


def test_list_fiscal_years(client: TestClient, fake: _FakeService) -> None:
    resp = client.get(f"/api/budgets/{_BID}/fiscal-years")
    assert resp.status_code == 200
    assert resp.json()[0]["year"] == 2026
    assert resp.json()[0]["display"] == "2026"


def test_create_fiscal_year(client: TestClient, fake: _FakeService) -> None:
    resp = client.post(
        f"/api/budgets/{_BID}/fiscal-years",
        json={"year": 2026},
    )
    assert resp.status_code == 201
    assert fake.calls["create_fy"] == _BID


def test_update_fiscal_year(client: TestClient, fake: _FakeService) -> None:
    resp = client.patch(f"/api/budgets/{_BID}/fiscal-years/{_FYID}", json={"active": False})
    assert resp.status_code == 200
    assert fake.calls["update_fy"] == (_BID, _FYID)


def test_set_allocation(client: TestClient, fake: _FakeService) -> None:
    resp = client.put(f"/api/budgets/{_BID}/allocations/{_FYID}", json={"allocated": "500.00"})
    assert resp.status_code == 200
    assert resp.json()["allocated"] == "500"
    assert fake.calls["alloc"] == (_BID, _FYID)


def test_assign_budget(client: TestClient, fake: _FakeService) -> None:
    resp = client.post(f"/api/applications/{_AID}/assign-budget", json={"budgetId": str(_BID)})
    assert resp.status_code == 200
    assert resp.json()["fiscalYearId"] == str(_FYID)
    assert fake.calls["assign"] == _AID


def test_move_fiscal_year(client: TestClient, fake: _FakeService) -> None:
    resp = client.post(
        f"/api/applications/{_AID}/move-fiscal-year", json={"fiscalYearId": str(_FYID)}
    )
    assert resp.status_code == 200
    assert fake.calls["move"] == _AID


def test_create_expense(client: TestClient, fake: _FakeService) -> None:
    resp = client.post(
        f"/api/budgets/{_BID}/expenses",
        json={"amount": "42.00", "description": "Rechnung", "fiscalYearId": str(_FYID)},
    )
    assert resp.status_code == 201
    assert resp.json()["amount"] == "42.00"
    assert fake.calls["create_expense"] == (_BID, "admin")


def test_list_expenses(client: TestClient, fake: _FakeService) -> None:
    resp = client.get(f"/api/budgets/{_BID}/expenses", params={"fiscalYear": str(_FYID)})
    assert resp.status_code == 200
    assert resp.json()[0]["description"] == "Rechnung"
    assert fake.calls["list_expenses"] == (_BID, _FYID)


def test_delete_expense(client: TestClient, fake: _FakeService) -> None:
    resp = client.delete(f"/api/budget-expenses/{_EID}")
    assert resp.status_code == 204
    assert fake.calls["delete_expense"] == _EID


def test_create_expense_forbidden_for_viewer(fake: _FakeService) -> None:
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="v", permissions={"org.finance.budget.view"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    resp = TestClient(app).post(
        f"/api/budgets/{_BID}/expenses", json={"amount": "1.00", "description": "x"}
    )
    assert resp.status_code == 403


def _app_as(fake: _FakeService, perms: set[str]) -> TestClient:
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(sub="x", permissions=perms)
    app.dependency_overrides[get_current_applicant] = lambda: None
    return TestClient(app)


def test_expense_list_readable_by_booker(fake: _FakeService) -> None:
    """Every budget role can read the booking list.

    The roles view, structure and book all get access, not only org.finance.budget.view. Without
    that rule a pure booker would see an empty page.
    """
    assert _app_as(fake, {"org.finance.booking.manage"}).get("/api/expenses").status_code == 200
    assert _app_as(fake, {"org.finance.budget.configure"}).get("/api/expenses").status_code == 200


def test_expense_list_forbidden_without_budget_perm(fake: _FakeService) -> None:
    assert _app_as(fake, {"team.meeting.view"}).get("/api/expenses").status_code == 403


def test_expense_list_id_filter_passthrough(fake: _FakeService) -> None:
    """`id=` carries the exact booking deep link.

    The router passes the deep link to the service as `expense_id`.
    """
    resp = _app_as(fake, {"org.finance.budget.view"}).get("/api/expenses", params={"id": str(_EID)})
    assert resp.status_code == 200
    assert fake.calls["list_expenses_paged"]["expense_id"] == _EID


@pytest.mark.parametrize(
    "path",
    [
        "/api/accounts",
        "/api/accounts/options",
        "/api/statement-lines",
    ],
)
def test_account_and_statement_routes_are_gone(fake: _FakeService, path: str) -> None:
    """The Konten tab and the FinTS match are removed, so the routes are gone.

    Every one answers 404, even for a booker who holds all budget permissions.
    """
    resp = _app_as(
        fake,
        {"org.finance.booking.manage", "org.finance.budget.view", "org.finance.budget.configure"},
    ).get(path)
    assert resp.status_code == 404


def test_invoices_list_readable_by_view(fake: _FakeService) -> None:
    """#invoices: every budget role can read the paged invoice list.

    The query parameters reach the service call with the aliases resolved.
    """
    r = _app_as(fake, {"org.finance.budget.view"}).get(
        "/api/invoices?q=Acme&status=open&grossMin=10&issueFrom=2026-01-01&limit=20"
    )
    assert r.status_code == 200
    body = r.json()
    assert body["total"] == 1
    assert body["items"][0]["number"] == "R-2026-1"
    kwargs = fake.calls["list_invoices_paged"]
    assert kwargs["q"] == "Acme"
    assert kwargs["status"] == "open"
    assert kwargs["limit"] == 20
    assert kwargs["booked"] is None
    assert body["counts"] == {"all": 1, "inbox": 1, "booked": 0, "paid": 0}


@pytest.mark.parametrize(("raw", "expected"), [("true", True), ("false", False)])
def test_invoices_list_passes_the_booked_filter(
    fake: _FakeService, raw: str, expected: bool
) -> None:
    """The segments "Eingang" and "Verbucht" filter on a linked booking."""
    r = _app_as(fake, {"org.finance.budget.view"}).get(f"/api/invoices?status=open&booked={raw}")
    assert r.status_code == 200
    assert fake.calls["list_invoices_paged"]["booked"] is expected


def test_invoices_list_rejects_a_bad_booked_value(fake: _FakeService) -> None:
    r = _app_as(fake, {"org.finance.budget.view"}).get("/api/invoices?booked=maybe")
    assert r.status_code == 422
    assert r.headers["content-type"].startswith("application/problem+json")


def test_invoice_create_requires_invoice_manage(fake: _FakeService) -> None:
    """(spec 003582): the booking right creates no invoice."""
    body = {"grossAmount": "119.00", "number": "R-1"}
    ok = _app_as(fake, {"org.finance.invoice.manage"}).post("/api/invoices", json=body)
    assert ok.status_code == 201
    for perm in ("org.finance.budget.view", "org.finance.booking.manage"):
        assert _app_as(fake, {perm}).post("/api/invoices", json=body).status_code == 403


def test_tree_without_permission_is_team_scoped(
    fake: _FakeService, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Without a budget.* permission the tree returns the Team scope.

    The router passes the member Teams as visible_team_ids. Without a membership the
    tree stays empty.
    """
    import app.modules.teams.held_roles as gr

    async def _members(session, sub, now=None):
        return set()

    monkeypatch.setattr(gr, "team_member_ids", _members)
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(sub="x", permissions=set())
    app.dependency_overrides[get_current_applicant] = lambda: None
    resp = TestClient(app).get("/api/budgets")
    assert resp.status_code == 200
    assert fake.calls["scope"] == set()


def test_tree_full_view_is_unscoped(fake: _FakeService) -> None:
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="x", permissions={"org.finance.budget.view"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    resp = TestClient(app).get("/api/budgets")
    assert resp.status_code == 200
    assert fake.calls["scope"] is None


_XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


def test_budget_export_requires_permission(fake: _FakeService) -> None:
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="x", permissions={"org.finance.budget.view"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    resp = TestClient(app).get("/api/budget/export.xlsx")
    assert resp.status_code == 403


def test_budget_export_xlsx(fake: _FakeService) -> None:
    """The export answers with an xlsx file, a zip container that starts with "PK".

    The router audits the export: it writes an export entry and commits in the same
    transaction.
    """
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    app.dependency_overrides[get_current_principal] = lambda: Principal(
        sub="fin", permissions={"org.finance.export"}
    )
    app.dependency_overrides[get_current_applicant] = lambda: None
    resp = TestClient(app).get("/api/budget/export.xlsx", params={"teamId": str(_GID)})
    assert resp.status_code == 200
    assert resp.headers["content-type"].startswith(_XLSX)
    assert "budget.xlsx" in resp.headers["content-disposition"]
    assert resp.content[:2] == b"PK"
    assert fake.calls["tree"] == _GID
    assert fake.calls["fy_labels"] is True
    (entry,) = fake.session.entries
    assert entry.action == "export"
    assert entry.actor == "fin"
    assert entry.target_id == "budget.xlsx"
    assert fake.session.committed is True


def test_get_budget_tree_service_factory() -> None:
    """``request.app.state.object_storage`` supplies the optional storage."""
    request = SimpleNamespace(app=SimpleNamespace(state=SimpleNamespace(object_storage=None)))
    svc = get_budget_tree_service(
        session=object(),  # type: ignore[arg-type]
        request=request,  # type: ignore[arg-type]
        settings=load_settings(),
        principal=SimpleNamespace(sub="tester"),  # type: ignore[arg-type]
    )
    assert isinstance(svc, BudgetTreeService)
    assert svc.storage is None
    assert svc.actor == "tester"
    assert ServiceDep is not None


def test_delete_fiscal_year(client: TestClient, fake: _FakeService) -> None:
    resp = client.delete(f"/api/budgets/{_BID}/fiscal-years/{_FYID}")
    assert resp.status_code == 204
    assert fake.calls["delete_fy"] == (_BID, _FYID)


def test_delete_fiscal_year_requires_structure(fake: _FakeService) -> None:
    resp = _app_as(fake, {"org.finance.booking.manage"}).delete(
        f"/api/budgets/{_BID}/fiscal-years/{_FYID}"
    )
    assert resp.status_code == 403


def test_delete_fiscal_year_requires_auth(fake: _FakeService) -> None:
    app = create_app()
    app.dependency_overrides[get_budget_tree_service] = lambda: fake
    resp = TestClient(app).delete(f"/api/budgets/{_BID}/fiscal-years/{_FYID}")
    assert resp.status_code == 401


@pytest.mark.parametrize(("action", "closed"), [("close", True), ("reopen", False)])
def test_close_and_reopen_fiscal_year(
    client: TestClient, fake: _FakeService, action: str, closed: bool
) -> None:
    resp = client.post(f"/api/budgets/{_BID}/fiscal-years/{_FYID}/{action}")
    assert resp.status_code == 200
    assert fake.calls["close_fy"] == (_BID, _FYID, closed)


@pytest.mark.parametrize("action", ["close", "reopen"])
def test_close_and_reopen_require_structure(fake: _FakeService, action: str) -> None:
    resp = _app_as(fake, {"org.finance.booking.manage"}).post(
        f"/api/budgets/{_BID}/fiscal-years/{_FYID}/{action}"
    )
    assert resp.status_code == 403
    assert "close_fy" not in fake.calls


def test_list_transfers_passes_filters(client: TestClient, fake: _FakeService) -> None:
    resp = client.get(
        "/api/budget-transfers",
        params={
            "id": str(_TID),
            "budget": str(_BID),
            "fiscalYear": str(_FYID),
            "q": "Umbuchung",
            "amountMin": "1",
            "amountMax": "999",
            "createdFrom": "2026-01-01",
            "createdTo": "2026-12-31",
            "sort": "amount",
            "order": "asc",
            "limit": 20,
            "offset": 5,
        },
    )
    assert resp.status_code == 200
    body = resp.json()
    assert body["total"] == 1
    assert body["items"][0]["fromPathKey"] == "VS"
    kwargs = fake.calls["list_transfers_paged"]
    assert kwargs["transfer_id"] == _TID
    assert kwargs["budget_id"] == _BID
    assert kwargs["fiscal_year_id"] == _FYID
    assert kwargs["q"] == "Umbuchung"
    assert kwargs["sort"] == "amount" and kwargs["order"] == "asc"
    assert kwargs["limit"] == 20 and kwargs["offset"] == 5


def test_list_transfers_requires_book(fake: _FakeService) -> None:
    assert (
        _app_as(fake, {"org.finance.budget.view"}).get("/api/budget-transfers").status_code == 403
    )


def test_update_transfer(client: TestClient, fake: _FakeService) -> None:
    resp = client.patch(
        f"/api/budget-transfers/{_TID}",
        json={"amount": "50.00", "note": "korrigiert", "paymentDate": "2026-06-10"},
    )
    assert resp.status_code == 200
    assert resp.json()["transferId"] == str(_TID)
    assert fake.calls["update_transfer"][0] == _TID


def test_update_transfer_requires_book(fake: _FakeService) -> None:
    resp = _app_as(fake, {"org.finance.budget.configure"}).patch(
        f"/api/budget-transfers/{_TID}", json={"amount": "50.00"}
    )
    assert resp.status_code == 403


def test_update_transfer_empty_body_422(client: TestClient) -> None:
    assert client.patch(f"/api/budget-transfers/{_TID}", json={}).status_code == 422


def test_delete_transfer(client: TestClient, fake: _FakeService) -> None:
    resp = client.delete(f"/api/budget-transfers/{_TID}")
    assert resp.status_code == 204
    assert fake.calls["delete_transfer"] == _TID


def test_delete_transfer_requires_book(fake: _FakeService) -> None:
    resp = _app_as(fake, {"org.finance.budget.view"}).delete(f"/api/budget-transfers/{_TID}")
    assert resp.status_code == 403
