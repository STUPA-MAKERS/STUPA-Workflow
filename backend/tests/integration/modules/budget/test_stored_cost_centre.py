"""Integration (real Postgres): a stored cost centre in the fiscal year of a use (spec 003287).

The Haushalt has the fiscal years A (last year), B (this year) and C (next year). A has no
plan in force. The plan of B has the line `S1` with the Vorgänger `S`, the plan of C the
line `S2` with the Vorgänger `S1`. `Y` has no line in B and no successor.
"""

from __future__ import annotations

import uuid
from collections.abc import AsyncIterator
from dataclasses import dataclass
from datetime import UTC, date, datetime
from decimal import Decimal

import pytest
from sqlalchemy import Engine, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker, create_async_engine

from app.modules.application_types.models import ApplicationType
from app.modules.applications.models import Application, ApplicationBudgetSkip
from app.modules.applications.schemas import ApplicationCreate
from app.modules.applications.service import ApplicationsService
from app.modules.budget.plan_models import BudgetPlan, BudgetPlanLine, BudgetPlanVersion
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_models import Budget, BudgetExpense, FiscalYear
from app.modules.budget.tree_schemas import BudgetNodeCreate, FiscalYearCreate
from app.modules.event_sales.booking import CLOSED, NO_YEAR, Entry, book
from app.modules.flow.dispatch import DispatchedAction
from app.modules.flow.extras_dispatcher import FlowExtrasActionDispatcher
from app.modules.flow.models import Transition
from app.modules.mollie.models import MollieSettings
from app.shared.errors import ConflictError
from tests._support.guest_apps import seed_guest_flow

pytestmark = pytest.mark.integration

Maker = async_sessionmaker[AsyncSession]

B = date.today().year
A, C = B - 1, B + 1


@pytest.fixture
async def maker(migrated: tuple[str, str], engine: Engine) -> AsyncIterator[Maker]:
    eng = create_async_engine(migrated[1])
    yield async_sessionmaker(eng, expire_on_commit=False)
    await eng.dispose()


@dataclass(frozen=True, slots=True)
class Tree:
    top: uuid.UUID
    s: uuid.UUID
    s1: uuid.UUID
    s2: uuid.UUID
    y: uuid.UUID
    years: dict[int, uuid.UUID]


async def _plan(
    session: AsyncSession, fy: uuid.UUID, lines: dict[uuid.UUID, uuid.UUID | None]
) -> None:
    plan = BudgetPlan(fiscal_year_id=fy)
    session.add(plan)
    await session.flush()
    version = BudgetPlanVersion(plan_id=plan.id, number=1, state="in_force")
    session.add(version)
    await session.flush()
    session.add_all(
        [
            BudgetPlanLine(version_id=version.id, budget_id=budget, predecessor_id=before)
            for budget, before in lines.items()
        ]
    )


async def _tree(maker: Maker) -> Tree:
    async with maker() as session:
        svc = BudgetTreeService(session, actor="tester")
        top = await svc.create_node(
            BudgetNodeCreate(key=f"H{uuid.uuid4().hex[:6]}", name="Haushalt")
        )
        nodes = {
            name: await svc.create_node(BudgetNodeCreate(key=key, name=name, parentId=top.id))
            for key, name in (("1", "S"), ("2", "S1"), ("3", "S2"), ("4", "Y"))
        }
        years = {
            year: (await svc.create_fiscal_year(top.id, FiscalYearCreate(year=year))).id
            for year in (A, B, C)
        }
        s, s1, s2 = nodes["S"].id, nodes["S1"].id, nodes["S2"].id
        await _plan(session, years[B], {s1: s})
        await _plan(session, years[C], {s2: s1})
        await session.commit()
        return Tree(top.id, s, s1, s2, nodes["Y"].id, years)


async def _resolved(maker: Maker, stored: uuid.UUID, year: uuid.UUID) -> uuid.UUID | None:
    async with maker() as session:
        fy = await session.get(FiscalYear, year)
        assert fy is not None
        found = await BudgetTreeService(session).resolve_stored(stored, fy)
        return found.id if found is not None else None


async def test_resolution_follows_the_vorgaenger(maker: Maker) -> None:
    """As is without a plan or with a line, one and two steps forward, else nothing."""
    t = await _tree(maker)
    assert await _resolved(maker, t.s, t.years[A]) == t.s
    assert await _resolved(maker, t.y, t.years[A]) == t.y
    assert await _resolved(maker, t.s, t.years[B]) == t.s1
    assert await _resolved(maker, t.s1, t.years[B]) == t.s1
    assert await _resolved(maker, t.s1, t.years[C]) == t.s2
    assert await _resolved(maker, t.s, t.years[C]) == t.s2
    assert await _resolved(maker, t.y, t.years[B]) is None


async def test_resolution_fails_on_an_inactive_successor(maker: Maker) -> None:
    t = await _tree(maker)
    async with maker() as session:
        await session.execute(update(Budget).where(Budget.id == t.s2).values(active=False))
        await session.commit()
    assert await _resolved(maker, t.s, t.years[C]) is None


async def test_resolution_fails_in_the_year_of_another_haushalt(maker: Maker) -> None:
    t = await _tree(maker)
    other = await _tree(maker)
    assert await _resolved(maker, t.s, other.years[A]) is None


async def test_stored_on_gives_the_state_and_the_year(maker: Maker) -> None:
    t = await _tree(maker)
    async with maker() as session:
        svc = BudgetTreeService(session)
        same = await svc.stored_on(t.s, date(A, 6, 1))
        moved = await svc.stored_on(t.s, date(C, 6, 1))
        gone = await svc.stored_on(t.y, date(B, 6, 1))
        none = await svc.stored_on(t.s, date(C + 4, 6, 1))
        assert (same.state, same.year) == ("asIs", str(A))
        assert (moved.state, moved.year) == ("successor", str(C))
        assert moved.budget is not None and moved.budget.id == t.s2
        assert (gone.state, gone.year) == ("none", str(B))
        assert none.state == "noYear"
        missing = await svc.stored_on(uuid.uuid4(), date(B, 6, 1))
        assert missing.state == "noYear"


async def test_aliases_name_each_stored_cost_centre_of_a_node(maker: Maker) -> None:
    t = await _tree(maker)
    async with maker() as session:
        svc = BudgetTreeService(session)
        fy = await session.get(FiscalYear, t.years[C])
        assert fy is not None
        assert await svc.stored_aliases(t.s2, fy) == {t.s, t.s1, t.s2}
        assert await svc.stored_aliases(t.y, fy) == frozenset()
        first = await session.get(FiscalYear, t.years[A])
        assert first is not None
        assert await svc.stored_aliases(t.y, first) == {t.y}
        assert await svc.stored_aliases(uuid.uuid4(), fy) == frozenset()


def _entry(budget: uuid.UUID, on: date) -> Entry:
    return Entry(
        author="Mollie",
        kind="expense",
        budget_id=budget,
        amount=Decimal("1.50"),
        on=on,
        text="Gebühr",
        reference=f"tr_{uuid.uuid4().hex[:8]}",
    )


async def test_booking_goes_into_the_year_of_the_payment(maker: Maker) -> None:
    """The successor in the year of the payment day, not in the year of today."""
    t = await _tree(maker)
    async with maker() as session:
        booked = await book(session, _entry(t.s, date(C, 3, 1)))
        await session.commit()
    assert isinstance(booked, uuid.UUID)
    async with maker() as session:
        expense = await session.get(BudgetExpense, booked)
        assert expense is not None
        assert (expense.budget_id, expense.fiscal_year_id) == (t.s2, t.years[C])


async def test_booking_fails_with_a_cause(maker: Maker) -> None:
    """A closed year, a day that no year holds and a cost centre without a successor."""
    t = await _tree(maker)
    async with maker() as session:
        await session.execute(
            update(FiscalYear)
            .where(FiscalYear.id == t.years[A])
            .values(closed_at=datetime.now(UTC))
        )
        await session.commit()
    async with maker() as session:
        assert await book(session, _entry(t.s, date(A, 3, 1))) == CLOSED
        assert await book(session, _entry(t.s, date(C + 4, 3, 1))) == NO_YEAR
        assert await book(session, _entry(t.y, date(B, 3, 1))) == (f"cost_centre_not_in_year:{B}")
        await session.commit()
    async with maker() as session:
        assert (await session.scalars(select(BudgetExpense.id))).all() == []


async def test_delete_of_a_cost_centre_in_a_setting_is_refused(maker: Maker) -> None:
    t = await _tree(maker)
    seed = await seed_guest_flow(maker)
    async with maker() as session:
        session.add(MollieSettings(id=1, fee_budget_id=t.y))
        await session.execute(
            update(Transition)
            .where(Transition.id == seed.transition_id)
            .values(
                guard={"budgetIs": str(t.y)},
                actions=[{"type": "assignBudget", "budgetId": str(t.y)}],
            )
        )
        await session.commit()
    async with maker() as session:
        with pytest.raises(ConflictError) as caught:
            await BudgetTreeService(session, actor="tester").delete_node(t.y)
    assert caught.value.code == "budget_in_settings"
    assert [(e.field, e.msg) for e in caught.value.errors or ()] == [
        ("mollie.feeBudgetId", ""),
        ("flow.transition", "Sperren"),
    ]


async def _application(maker: Maker) -> uuid.UUID:
    seed = await seed_guest_flow(maker)
    async with maker() as session:
        await session.execute(
            update(ApplicationType)
            .where(ApplicationType.id == seed.type_id)
            .values(has_budget=True)
        )
        await session.commit()
        app, _ = await ApplicationsService(session).create(
            ApplicationCreate.model_validate(
                {
                    "typeId": str(seed.type_id),
                    "data": {"title": "Antrag"},
                    "applicantEmail": "a@example.org",
                    "lang": "de",
                }
            )
        )
        return app.id


def _action(app_id: uuid.UUID, budget: uuid.UUID) -> DispatchedAction:
    return DispatchedAction(
        type="assignBudget",
        application_id=app_id,
        transition_id=None,
        status_event_id=uuid.uuid4(),
        idempotency_key=f"k:{uuid.uuid4().hex}",
        params={"budgetId": str(budget)},
    )


async def test_failed_action_writes_a_verlauf_entry(maker: Maker) -> None:
    """`assignBudget` with a cost centre that the year of today does not hold."""
    t = await _tree(maker)
    app_id = await _application(maker)
    await FlowExtrasActionDispatcher(maker).dispatch([_action(app_id, t.y)])
    async with maker() as session:
        app = await session.get(Application, app_id)
        assert app is not None and app.budget_id is None
        skips = (await session.scalars(select(ApplicationBudgetSkip))).all()
        assert [(s.action, s.reason, s.year) for s in skips] == [
            ("assignBudget", "not_in_year", str(B))
        ]
        timeline = await ApplicationsService(session).timeline(app_id)
        shown = [e.budget_skipped for e in timeline if e.kind == "budgetSkipped"]
        assert [(s.reason, s.year) for s in shown if s is not None] == [("not_in_year", str(B))]
        applicant = await ApplicationsService(session).timeline(app_id, applicant_view=True)
        assert all(e.kind != "budgetSkipped" for e in applicant)


async def test_action_assigns_the_successor(maker: Maker) -> None:
    t = await _tree(maker)
    app_id = await _application(maker)
    await FlowExtrasActionDispatcher(maker).dispatch([_action(app_id, t.s)])
    async with maker() as session:
        app = await session.get(Application, app_id)
        assert app is not None
        assert (app.budget_id, app.fiscal_year_id) == (t.s1, t.years[B])
        assert (await session.scalars(select(ApplicationBudgetSkip))).all() == []


async def test_the_guard_holds_for_the_inactive_cost_centre_of_the_application(
    maker: Maker,
) -> None:
    """(spec 003287): `budgetIs` names the cost centre of the Antrag itself, active or not."""
    from app.modules.flow.context import _budget_aliases

    t = await _tree(maker)
    app_id = await _application(maker)
    async with maker() as session:
        await session.execute(
            update(Application)
            .where(Application.id == app_id)
            .values(budget_id=t.y, fiscal_year_id=t.years[B])
        )
        await session.execute(update(Budget).where(Budget.id == t.y).values(active=False))
        await session.commit()
        app = await session.get(Application, app_id)
        assert app is not None
        assert await _budget_aliases(session, app) == {str(t.y)}
