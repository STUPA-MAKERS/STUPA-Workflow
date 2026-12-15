"""Integration (real Postgres, testcontainers): the budget tree end to end.

The tests prove the three critical constraints against a real schema.

* **Path composition** and UNIQUE(parent,key). The tree builds top, then child, then
  `VS-800`.
* **Fiscal-year disjointness**. An overlapping fiscal year gives 422.
* **Top-down allocation**. The sum of the children must stay at or below the
  parent, otherwise 422.
* **Roll-up correctness**. The committed amount of an approved application rolls
  up from the cost center to the root. The roll-up follows the `path_key` prefix.
* A delete with children gives 409.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from datetime import date
from decimal import Decimal

import pytest
from sqlalchemy import Engine
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.application_types.models import ApplicationType
from app.modules.applications.models import Application
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree.service_base import _subtree_ids
from app.modules.budget.tree_models import Budget, Invoice
from app.modules.budget.tree_schemas import (
    AllocationSet,
    AssignBudgetRequest,
    BudgetNodeCreate,
    BudgetNodeUpdate,
    ExpenseCreate,
    FiscalYearCreate,
    InvoiceCreate,
    MoveFiscalYearRequest,
    TransferCreate,
)
from app.modules.flow.models import FlowVersion, State
from app.modules.forms.models import FormVersion
from app.modules.teams.models import Team
from app.shared.errors import ConflictError, ValidationProblem
from tests._support.teams_db import add_meeting_team

pytestmark = pytest.mark.integration


@pytest.fixture
async def session(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[AsyncSession]:
    eng = create_async_engine(migrated[1])
    maker = async_sessionmaker(eng, expire_on_commit=False)
    async with maker() as s:
        yield s
    await eng.dispose()


async def _gremium(session: AsyncSession) -> Team:
    g = await add_meeting_team(session, name="FS Informatik", slug=f"fs-{uuid.uuid4().hex[:8]}")
    await session.commit()
    return g


def _suffix() -> str:
    """Return a unique alphanumeric key suffix.

    The tests do not clear the tables.
    """
    return uuid.uuid4().hex[:6]


async def test_path_composition_and_tree(session: AsyncSession) -> None:
    """Child paths compose from the parent path, and a child inherits the Gremium."""
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top_key = f"VS{_suffix()}"
    top = await svc.create_node(BudgetNodeCreate(key=top_key, name="VS-Mittel", gremiumId=g.id))
    child = await svc.create_node(BudgetNodeCreate(key="800", name="Dezentral", parentId=top.id))
    assert top.path_key == top_key
    assert child.path_key == f"{top_key}-800"
    assert child.gremium_id == g.id

    tree = await svc.get_tree(gremium_id=g.id)
    roots = [n for n in tree if n.id == top.id]
    assert roots and roots[0].children[0].id == child.id


async def test_fiscal_year_unique_year(session: AsyncSession) -> None:
    """A start day of July 1 shifts the fiscal year: display '2026/27', Jul 1 to Jun 30.

    The same year again gives 422, because a year is unique per top budget.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(
        BudgetNodeCreate(
            key=f"HJ{_suffix()}",
            name="Top",
            gremiumId=g.id,
            fiscalStartMonth=7,
            fiscalStartDay=1,
        )
    )
    fy26 = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))
    assert fy26.display == "2026/27"
    assert fy26.start_date == date(2026, 7, 1) and fy26.end_date == date(2027, 6, 30)
    await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2027))
    with pytest.raises(ValidationProblem):
        await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))


async def test_top_down_allocation_constraint(session: AsyncSession) -> None:
    """Child allocations must not exceed the parent allocation.

    600 + 500 = 1100 is above 1000 and gives 422. 600 + 400 = 1000 is at the cap and
    passes. Lowering the parent below the sum of the children gives 422.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"AL{_suffix()}", name="Top", gremiumId=g.id))
    c1 = await svc.create_node(BudgetNodeCreate(key="01", name="K1", parentId=top.id))
    c2 = await svc.create_node(BudgetNodeCreate(key="02", name="K2", parentId=top.id))
    fy = await svc.create_fiscal_year(
        top.id,
        FiscalYearCreate(year=2026),
    )
    await svc.set_allocation(top.id, fy.id, AllocationSet(allocated=Decimal("1000")))
    await svc.set_allocation(c1.id, fy.id, AllocationSet(allocated=Decimal("600")))
    with pytest.raises(ValidationProblem) as above:
        await svc.set_allocation(c2.id, fy.id, AllocationSet(allocated=Decimal("500")))
    assert above.value.code == "children_allocation_exceeds_parent"
    await svc.set_allocation(c2.id, fy.id, AllocationSet(allocated=Decimal("400")))
    with pytest.raises(ValidationProblem) as below:
        await svc.set_allocation(top.id, fy.id, AllocationSet(allocated=Decimal("900")))
    assert below.value.code == "parent_allocation_below_children"


async def test_rename_key_recomputes_descendant_paths(session: AsyncSession) -> None:
    """A rename of mid from 800 to 810 moves the paths of mid and of leaf.

    The key of a sibling gives 409. Rule: (spec 000246).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"RK{_suffix()}", name="Top", gremiumId=g.id))
    mid = await svc.create_node(BudgetNodeCreate(key="800", name="Mid", parentId=top.id))
    leaf = await svc.create_node(BudgetNodeCreate(key="04", name="Leaf", parentId=mid.id))
    assert leaf.path_key == f"{top.path_key}-80004"

    out = await svc.update_node(mid.id, BudgetNodeUpdate(key="810", name="Mid"))
    assert out.path_key == f"{top.path_key}-810"
    leaf_row = await session.get(Budget, leaf.id)
    assert leaf_row is not None and leaf_row.path_key == f"{top.path_key}-81004"
    assert leaf_row.tree_path == f"{top.path_key}-810-04"

    await svc.create_node(BudgetNodeCreate(key="900", name="Sib", parentId=top.id))
    with pytest.raises(ConflictError):
        await svc.update_node(mid.id, BudgetNodeUpdate(key="900"))


async def test_a_path_key_that_another_cost_centre_has_is_refused(session: AsyncSession) -> None:
    """Two Kostenstellen never share a path key, and a subtree is found by the tree.

    `80` with the child `133` and `801` with the child `33` would both be `…-80133`.
    Rule: (spec 000878).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"PK{_suffix()}", name="Top", gremiumId=g.id))
    short = await svc.create_node(BudgetNodeCreate(key="80", name="Kurz", parentId=top.id))
    long = await svc.create_node(BudgetNodeCreate(key="801", name="Lang", parentId=top.id))
    leaf = await svc.create_node(BudgetNodeCreate(key="33", name="Blatt", parentId=long.id))
    assert leaf.path_key == f"{top.path_key}-80133"

    with pytest.raises(ConflictError) as created:
        await svc.create_node(BudgetNodeCreate(key="133", name="Gleich", parentId=short.id))
    assert created.value.code == "budget_path_key_exists"
    kid = await svc.create_node(BudgetNodeCreate(key="5", name="Kind", parentId=short.id))
    other = await svc.create_node(BudgetNodeCreate(key="7", name="Sieben", parentId=top.id))
    await svc.create_node(BudgetNodeCreate(key="0133", name="Tief", parentId=other.id))
    with pytest.raises(ConflictError) as renamed:
        await svc.update_node(other.id, BudgetNodeUpdate(key="8"))
    assert renamed.value.code == "budget_path_key_exists"

    short_row = await session.get(Budget, short.id)
    assert short_row is not None
    below = set((await session.scalars(_subtree_ids(short_row))).all())
    assert below == {short.id, kid.id}


async def test_transfer(session: AsyncSession) -> None:
    """A transfer of 200 from A to B books an expense on A and an income on B.

    Both bookings use the same fiscal year. A delete of one side removes both.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"TR{_suffix()}", name="Top", gremiumId=g.id))
    a = await svc.create_node(BudgetNodeCreate(key="01", name="A", parentId=top.id))
    b = await svc.create_node(BudgetNodeCreate(key="02", name="B", parentId=top.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))

    transfer = await svc.create_transfer(
        TransferCreate(
            fromBudgetId=a.id,
            toBudgetId=b.id,
            fiscalYearId=fy.id,
            amount=Decimal("200"),
            description="Umbuchung",
        ),
        actor="tester",
    )
    page = await svc.list_expenses_paged(budget_id=top.id, fiscal_year_id=fy.id)
    by_transfer = [e for e in page.items if e.transfer_id == transfer.transfer_id]
    assert {e.kind for e in by_transfer} == {"expense", "income"}
    assert all(e.amount == Decimal("200") for e in by_transfer)

    await svc.delete_expense(transfer.expense_id)
    page = await svc.list_expenses_paged(budget_id=top.id, fiscal_year_id=fy.id)
    assert not [e for e in page.items if e.transfer_id == transfer.transfer_id]


async def test_expense_actor_resolved_to_display_name(session: AsyncSession) -> None:
    """The server resolves `actor` (the principal `sub`) to a display name.

    A UUID never reaches the UI: `actorName` carries the display name and `actor` stays the raw
    UUID. An unknown actor, for example a legacy name, gives `actorName is None`.

    The sub is a UUID, the same shape the real IdP sends. The create response resolves
    the name at once, and the list resolves the names as a batch. An unknown actor, a
    legacy name without a principal, stays unresolved.
    """
    from app.modules.auth.models import Principal as PrincipalRow

    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"AC{_suffix()}", name="Top", gremiumId=g.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))

    sub = str(uuid.uuid4())
    session.add(PrincipalRow(sub=sub, display_name="Erika Mustermann", email="e@x.de"))
    await session.commit()

    booked = await svc.book_expense(
        ExpenseCreate(budgetId=top.id, fiscalYearId=fy.id, amount=Decimal("5"), description="x"),
        actor=sub,
    )
    assert booked.actor == sub
    assert booked.actor_name == "Erika Mustermann"

    legacy = await svc.book_expense(
        ExpenseCreate(budgetId=top.id, fiscalYearId=fy.id, amount=Decimal("7"), description="y"),
        actor="legacy-name",
    )
    assert legacy.actor == "legacy-name" and legacy.actor_name is None

    page = await svc.list_expenses_paged(budget_id=top.id, fiscal_year_id=fy.id)
    by_id = {e.id: e for e in page.items}
    assert by_id[booked.id].actor_name == "Erika Mustermann"
    assert by_id[legacy.id].actor_name is None


async def test_committed_rollup(session: AsyncSession) -> None:
    """The committed amount rolls up from leaf to mid to top, 250 at each level.

    An application counts as committed when its flow state is approved (spec 000572).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"RU{_suffix()}", name="Top", gremiumId=g.id))
    mid = await svc.create_node(BudgetNodeCreate(key="800", name="Mid", parentId=top.id))
    leaf = await svc.create_node(BudgetNodeCreate(key="04", name="Leaf", parentId=mid.id))
    fy = await svc.create_fiscal_year(
        top.id,
        FiscalYearCreate(year=2026),
    )

    app_type = ApplicationType(key=f"t-{_suffix()}", name_i18n={}, has_budget=True)
    session.add(app_type)
    await session.flush()
    fv = FormVersion(application_type_id=app_type.id, version=1)
    flv = FlowVersion(version=1)
    session.add_all([fv, flv])
    await session.flush()
    state = State(
        flow_version_id=flv.id, key="approved", label_i18n={}, kind="normal", is_approved=True
    )
    session.add(state)
    await session.flush()
    app = Application(
        type_id=app_type.id,
        form_version_id=fv.id,
        flow_version_id=flv.id,
        current_state_id=state.id,
        budget_id=leaf.id,
        fiscal_year_id=fy.id,
        amount=Decimal("250"),
    )
    session.add(app)
    await session.commit()

    tree = await svc.get_tree(gremium_id=g.id)
    top_node = next(n for n in tree if n.id == top.id)

    def committed(node) -> Decimal:
        return node.by_fiscal_year[0].committed if node.by_fiscal_year else Decimal("0")

    mid_node = top_node.children[0]
    leaf_node = mid_node.children[0]
    assert committed(leaf_node) == Decimal("250")
    assert committed(mid_node) == Decimal("250")
    assert committed(top_node) == Decimal("250")


async def test_delete_with_children_conflicts(session: AsyncSession) -> None:
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"DL{_suffix()}", name="Top", gremiumId=g.id))
    await svc.create_node(BudgetNodeCreate(key="01", name="K", parentId=top.id))
    with pytest.raises(ConflictError):
        await svc.delete_node(top.id)


async def test_delete_leaf_with_allocation_succeeds(session: AsyncSession) -> None:
    """A childless cost center that only carries an allocation is deletable.

    The allocation is a planning figure. A reset of an allocation to 0 keeps the row, so
    a guard on allocation rows would make such a leaf impossible to delete.

    The node has no children, bookings or applications, so it is deleted, and the
    allocation cascades away.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"DA{_suffix()}", name="Top", gremiumId=g.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))
    await svc.set_allocation(top.id, fy.id, AllocationSet(allocated=Decimal("500")))

    await svc.delete_node(top.id)

    assert await session.get(Budget, top.id) is None


async def test_list_expenses_fuzzy_search(session: AsyncSession) -> None:
    """Fuzzy search against a real Postgres: pg_trgm filters and ranks bookings.

    This proves the real trigram path, not the ILIKE fallback. A typo in the query still
    finds the closest description. Other bookings drop out. The rank puts the hit first.

    The typo "Konferenzgebuehr" still hits, through trigram similarity. A unique
    substring gives exactly one booking. No hit gives an empty page. Count and rows
    agree, so infinite scroll does not drift.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"FZ{_suffix()}", name="Top", gremiumId=g.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))
    for desc in ("Konferenzgebühr", "Druckerpapier", "Bahnticket Berlin"):
        await svc.book_expense(
            ExpenseCreate(
                budgetId=top.id,
                fiscalYearId=fy.id,
                amount=Decimal("10"),
                description=desc,
            ),
            actor="tester",
        )

    page = await svc.list_expenses_paged(
        budget_id=top.id, fiscal_year_id=fy.id, q="Konferenzgebuehr"
    )
    assert page.total == 1
    assert page.items[0].description == "Konferenzgebühr"

    only = await svc.list_expenses_paged(budget_id=top.id, fiscal_year_id=fy.id, q="Druckerpapier")
    assert [e.description for e in only.items] == ["Druckerpapier"]

    empty = await svc.list_expenses_paged(budget_id=top.id, fiscal_year_id=fy.id, q="zzzzzznope")
    assert empty.total == 0 and empty.items == []


async def test_list_expenses_exact_id_filter(session: AsyncSession) -> None:
    """The `id` filter returns exactly one booking.

    The exact booking deeplink returns that one booking, even without any other
    filter.

    An unknown UUID gives an empty page, not 404, because the list stays a filter view.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"ID{_suffix()}", name="Top", gremiumId=g.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))
    first = await svc.book_expense(
        ExpenseCreate(
            budgetId=top.id, fiscalYearId=fy.id, amount=Decimal("10"), description="Erste"
        ),
        actor="tester",
    )
    await svc.book_expense(
        ExpenseCreate(
            budgetId=top.id, fiscalYearId=fy.id, amount=Decimal("20"), description="Zweite"
        ),
        actor="tester",
    )

    page = await svc.list_expenses_paged(expense_id=first.id)
    assert page.total == 1
    assert [e.id for e in page.items] == [first.id]

    empty = await svc.list_expenses_paged(expense_id=uuid.uuid4())
    assert empty.total == 0 and empty.items == []


async def test_list_invoices_search_filter_pagination(session: AsyncSession) -> None:
    """Server-side invoice search: fuzzy `q`, filters and offset paging.

    Against a real Postgres this proves the trigram path, so a typo still hits. It also
    proves the status, gross and date predicates that hang on the shared `filters`. The
    count query and the row query use the same predicates, so `total` and the hits do
    not drift. A SQLite stub would take the ILIKE substring fallback with rank 0.0,
    which keeps the same API green.

    The typo "Konferenzgebuehr" still hits the closest invoice, and the fuzzy search
    covers the note. The issue-date range is an ISO string, the format of the frontend
    datepicker. The offset paging keeps the total independent of the window, and pages
    do not overlap.

    The exact-invoice filter serves a deep link, such as a global-search hit, so the
    reader does not have to find the invoice in the whole list again. It combines with
    the other filters rather than overriding them, so a deep link into a filtered list
    cannot silently widen it. No hit gives an empty page, because the count query and
    the row query stay identical.
    """
    svc = BudgetTreeService(session)
    invoices = [
        InvoiceCreate(
            number="R-2026-001",
            supplier="Konferenzgebühr GmbH",
            grossAmount=Decimal("100"),
            status="open",
            issueDate=date(2026, 1, 10),
            dueDate=date(2026, 2, 10),
        ),
        InvoiceCreate(
            number="R-2026-002",
            supplier="Druckerei Müller",
            note="Druckerpapier A4",
            grossAmount=Decimal("250"),
            status="paid",
            issueDate=date(2026, 3, 5),
            dueDate=date(2026, 4, 5),
        ),
        InvoiceCreate(
            number="R-2026-003",
            supplier="Bahn AG",
            grossAmount=Decimal("500"),
            status="open",
            issueDate=date(2026, 6, 1),
            dueDate=date(2026, 7, 1),
        ),
    ]
    for payload in invoices:
        await svc.create_invoice(payload, actor="tester")

    hit = await svc.list_invoices_paged(q="Konferenzgebuehr")
    assert hit.total == 1
    assert hit.items[0].supplier == "Konferenzgebühr GmbH"

    note_hit = await svc.list_invoices_paged(q="Druckerpapier")
    assert [i.number for i in note_hit.items] == ["R-2026-002"]

    open_only = await svc.list_invoices_paged(status="open")
    assert open_only.total == 2
    assert {i.status for i in open_only.items} == {"open"}

    mid = await svc.list_invoices_paged(gross_min=Decimal("200"), gross_max=Decimal("600"))
    assert {i.number for i in mid.items} == {"R-2026-002", "R-2026-003"}

    by_issue = await svc.list_invoices_paged(issue_from="2026-02-01", issue_to="2026-04-01")
    assert [i.number for i in by_issue.items] == ["R-2026-002"]

    by_due = await svc.list_invoices_paged(due_from="2026-06-15")
    assert [i.number for i in by_due.items] == ["R-2026-003"]

    first = await svc.list_invoices_paged(limit=2, offset=0)
    second = await svc.list_invoices_paged(limit=2, offset=2)
    assert first.total == 3 and second.total == 3
    assert len(first.items) == 2 and len(second.items) == 1
    ids = {i.id for i in first.items} | {i.id for i in second.items}
    assert len(ids) == 3

    one = await svc.list_invoices_paged(invoice_id=first.items[0].id)
    assert one.total == 1
    assert one.items[0].id == first.items[0].id

    conflict = await svc.list_invoices_paged(invoice_id=first.items[0].id, q="zzzzzznope")
    assert conflict.total == 0

    empty = await svc.list_invoices_paged(q="zzzzzznope")
    assert empty.total == 0 and empty.items == []


async def test_a_new_booking_takes_only_a_year_that_is_not_past(session: AsyncSession) -> None:
    """A Haushalt without a plan gives each year that is not closed and not past.

    The pairs name the current year, a booking into a past year without a date is
    refused, and a booking without a year takes the current one.
    Rule: (spec 000879).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"BY{_suffix()}", name="Top", gremiumId=g.id))
    this = date.today().year
    past = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this - 1))
    now = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this))
    later = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this + 1))
    closed = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this + 2))
    await svc.set_fiscal_year_closed(top.id, closed.id, closed=True)

    pairs = [p for p in await svc.choosable_pairs(None) if p.budget_id == top.id]
    assert [(p.fiscal_year_id, p.current, p.budget_name) for p in pairs] == [
        (now.id, True, "Top"),
        (later.id, False, "Top"),
    ]
    assert [p for p in await svc.choosable_pairs(set()) if p.budget_id == top.id] == []

    def booking(fiscal_year_id: uuid.UUID | None) -> ExpenseCreate:
        return ExpenseCreate(
            budgetId=top.id, fiscalYearId=fiscal_year_id, amount=Decimal("5"), description="x"
        )

    with pytest.raises(ValidationProblem) as refused:
        await svc.book_expense(booking(past.id), actor="tester")
    assert refused.value.code == "booking_date_outside_year"
    assert (await svc.book_expense(booking(later.id), actor="tester")).fiscal_year_id == later.id
    assert (await svc.book_expense(booking(None), actor="tester")).fiscal_year_id == now.id


async def test_a_past_open_year_takes_a_booking_with_a_date_in_the_year(
    session: AsyncSession,
) -> None:
    """A booking and a transfer go into a past year that is not closed, with a date in it.

    The pairs for a booking list the past year, the pairs for an assignment do not.
    Rule: (spec 000990).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"LB{_suffix()}", name="Top", gremiumId=g.id))
    other = await svc.create_node(BudgetNodeCreate(key="01", name="Child", parentId=top.id))
    sibling = await svc.create_node(BudgetNodeCreate(key="02", name="Sibling", parentId=top.id))
    this = date.today().year
    past = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this - 1))
    now = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this))

    late = [p for p in await svc.choosable_pairs(None, late=True) if p.budget_id == top.id]
    assert [(p.fiscal_year_id, p.past) for p in late] == [(past.id, True), (now.id, False)]
    plain = [p for p in await svc.choosable_pairs(None) if p.budget_id == top.id]
    assert [p.fiscal_year_id for p in plain] == [now.id]

    def booking(on: date | None) -> ExpenseCreate:
        return ExpenseCreate(
            budgetId=other.id,
            fiscalYearId=past.id,
            amount=Decimal("5"),
            description="x",
            paymentDate=on,
        )

    with pytest.raises(ValidationProblem) as outside:
        await svc.book_expense(booking(date(this, 1, 2)), actor="tester")
    assert outside.value.code == "booking_date_outside_year"
    booked = await svc.book_expense(booking(date(this - 1, 12, 30)), actor="tester")
    assert booked.fiscal_year_id == past.id

    def transfer(on: date | None) -> TransferCreate:
        return TransferCreate(
            fromBudgetId=other.id,
            toBudgetId=sibling.id,
            fiscalYearId=past.id,
            amount=Decimal("1"),
            description="t",
            paymentDate=on,
        )

    with pytest.raises(ValidationProblem) as no_date:
        await svc.create_transfer(transfer(None), actor="tester")
    assert no_date.value.code == "booking_date_outside_year"
    assert (await svc.create_transfer(transfer(date(this - 1, 12, 30)), actor="tester")).transfer_id

    await svc.set_fiscal_year_closed(top.id, past.id, closed=True)
    with pytest.raises(ConflictError):
        await svc.book_expense(booking(date(this - 1, 12, 30)), actor="tester")


async def test_the_close_names_open_antraege_and_they_move_to_an_open_year(
    session: AsyncSession,
) -> None:
    """The close check counts the open Anträge of a year, and a closed year lets them go.

    An Antrag in an end state does not count. After the close, the Antrag moves to an
    open year and takes a cost center in an open year, and its assignment cannot be
    cleared. Rule: (spec 000991).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"CC{_suffix()}", name="Top", gremiumId=g.id))
    leaf = await svc.create_node(BudgetNodeCreate(key="01", name="Leaf", parentId=top.id))
    this = date.today().year
    old = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this - 1))
    now = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=this))

    app_type = ApplicationType(key=f"t-{_suffix()}", name_i18n={}, has_budget=True)
    session.add(app_type)
    await session.flush()
    fv = FormVersion(application_type_id=app_type.id, version=1)
    flv = FlowVersion(version=1)
    session.add_all([fv, flv])
    await session.flush()
    running = State(flow_version_id=flv.id, key="review", label_i18n={}, kind="normal")
    done = State(flow_version_id=flv.id, key="done", label_i18n={}, kind="normal", is_terminal=True)
    session.add_all([running, done])
    await session.flush()

    def application(state: State) -> Application:
        return Application(
            type_id=app_type.id,
            form_version_id=fv.id,
            flow_version_id=flv.id,
            current_state_id=state.id,
            budget_id=leaf.id,
            fiscal_year_id=old.id,
            amount=Decimal("10"),
        )

    first, second, finished = application(running), application(running), application(done)
    session.add_all([first, second, finished])
    await session.commit()

    check = await svc.close_check(top.id, old.id)
    assert (check.open_applications, check.draft_supplement) == (2, False)
    assert (await svc.close_check(top.id, now.id)).open_applications == 0

    await svc.set_fiscal_year_closed(top.id, old.id, closed=True)
    moved = await svc.move_fiscal_year(first.id, MoveFiscalYearRequest(fiscalYearId=now.id))
    assert moved.fiscal_year_id == now.id
    assigned = await svc.assign_budget(
        second.id, AssignBudgetRequest(budgetId=leaf.id, fiscalYearId=now.id)
    )
    assert (assigned.budget_id, assigned.fiscal_year_id) == (leaf.id, now.id)
    with pytest.raises(ConflictError) as kept:
        await svc.assign_budget(finished.id, AssignBudgetRequest(budgetId=None))
    assert kept.value.code == "fiscal_year_closed"


async def test_a_year_with_allocations_of_zero_is_deleted(session: AsyncSession) -> None:
    """An allocation blocks the delete of its year until it is set to 0.

    Rule: (spec 000141).
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"DZ{_suffix()}", name="Top", gremiumId=g.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=date.today().year))
    await svc.set_allocation(top.id, fy.id, AllocationSet(allocated=Decimal("100")))
    with pytest.raises(ConflictError) as blocked:
        await svc.delete_fiscal_year(top.id, fy.id)
    assert blocked.value.code == "fiscal_year_has_allocations"
    await svc.set_allocation(top.id, fy.id, AllocationSet(allocated=Decimal("0")))
    await svc.delete_fiscal_year(top.id, fy.id)
    assert [f.id for f in await svc.list_fiscal_years(top.id)] == []


async def test_a_new_stichtag_moves_only_the_years_that_are_not_closed(
    session: AsyncSession,
) -> None:
    """Rule: (spec 000992)."""
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"ST{_suffix()}", name="Top", gremiumId=g.id))
    done = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2024))
    running = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2025))
    await svc.set_fiscal_year_closed(top.id, done.id, closed=True)
    await svc.update_node(top.id, BudgetNodeUpdate(fiscalStartMonth=4, fiscalStartDay=1))
    years = {f.id: (f.start_date, f.end_date) for f in await svc.list_fiscal_years(top.id)}
    assert years[done.id] == (date(2024, 1, 1), date(2024, 12, 31))
    assert years[running.id] == (date(2025, 4, 1), date(2026, 3, 31))


async def test_list_expenses_name_the_invoice_file(session: AsyncSession) -> None:
    """Each listed booking carries the file name of its invoice, else null (spec 003432).

    The test stands last, because the invoice search test counts every invoice.
    """
    svc = BudgetTreeService(session)
    g = await _gremium(session)
    top = await svc.create_node(BudgetNodeCreate(key=f"IF{_suffix()}", name="Top", gremiumId=g.id))
    fy = await svc.create_fiscal_year(top.id, FiscalYearCreate(year=2026))
    with_file = await svc.create_invoice(InvoiceCreate(grossAmount=Decimal("10")), actor="tester")
    without_file = await svc.create_invoice(
        InvoiceCreate(grossAmount=Decimal("20")), actor="tester"
    )
    stored = await session.get(Invoice, with_file.id)
    assert stored is not None
    stored.file_object_key = "invoices/beleg.pdf"
    stored.file_name = "beleg.pdf"
    await session.commit()
    bookings = {
        name: await svc.book_expense(
            ExpenseCreate(
                budgetId=top.id,
                fiscalYearId=fy.id,
                amount=Decimal("5"),
                description=name,
                invoiceId=invoice_id,
            ),
            actor="tester",
        )
        for name, invoice_id in (
            ("Mit Beleg", with_file.id),
            ("Ohne Datei", without_file.id),
            ("Ohne Rechnung", None),
        )
    }

    page = await svc.list_expenses_paged(budget_id=top.id, fiscal_year_id=fy.id)

    names = {e.id: e.invoice_file_name for e in page.items}
    assert names == {
        bookings["Mit Beleg"].id: "beleg.pdf",
        bookings["Ohne Datei"].id: None,
        bookings["Ohne Rechnung"].id: None,
    }
