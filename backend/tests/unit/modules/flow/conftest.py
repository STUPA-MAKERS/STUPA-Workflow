"""Fixtures of the flow unit tests."""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from app.modules.flow import extras_dispatcher as extras_mod

CURRENT_YEAR_ID = uuid4()


class _Years:
    """Stand-in for `BudgetTreeService` in the flow action `assignBudget`.

    The fakes of these tests hold no plan and no fiscal year table, so the stand-in gives
    the years the fake names in `active_fy`, else one year that holds every date. The
    rule itself (`choosable_years`) has its tests on Postgres.
    """

    def __init__(self, session: Any) -> None:
        self._session = session

    async def choosable_years(self, _top: Any) -> list[Any]:
        """Return the fiscal years that the fake session names."""
        fallback = [SimpleNamespace(id=CURRENT_YEAR_ID, start_date=date.min, end_date=date.max)]
        return list(getattr(self._session, "active_fy", fallback))

    async def is_leaf(self, node: Any, fiscal_year_id: Any = None) -> bool:
        """Say the node is a leaf unless the fake session names it in `parents`."""
        return node.id not in getattr(self._session, "parents", ())

    async def takes_cost_centre(self, app: Any) -> bool:
        """Say the Antrag asks for money unless the fake session names it in `no_money`."""
        return app.id not in getattr(self._session, "no_money", ())

    async def current_year(self, _top: Any) -> Any:
        """Return the current fiscal year that the fake session names in `current_year`."""
        return getattr(self._session, "current_year", None)

    async def is_income(self, node: Any, _fiscal_year_id: Any) -> bool:
        """Say the node is income when the fake session names it in `income`."""
        return node.id in getattr(self._session, "income", ())


@pytest.fixture(autouse=True)
def _choosable_years(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let `assignBudget` read the fiscal years from the fake session."""
    monkeypatch.setattr(extras_mod, "BudgetTreeService", _Years)


async def _stored_as_is(self: Any, session: Any, ref: Any) -> Any:
    """Take the stored cost centre as it is: the fakes hold no plan (spec 003287).

    The resolution through the Vorgänger has its tests on Postgres.
    """
    budget_id = extras_mod._parse_budget_uuid("stored cost centre", ref)
    node = await session.get(extras_mod.Budget, budget_id) if budget_id is not None else None
    return node if node is not None else extras_mod.Skip("missing")


@pytest.fixture(autouse=True)
def _stored_cost_centres(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let the stored cost centres of the actions apply as they are, in the year "2026"."""
    monkeypatch.setattr(extras_mod.FlowExtrasActionDispatcher, "_stored_now", _stored_as_is)
    monkeypatch.setattr(extras_mod, "_year_text", lambda _top, _fy: "2026")


async def _clear_from_fake(session: Any, app: Any, **kw: Any) -> Any:
    """Record the clear of an approval on the fake session and return its `clear_swap`.

    The fakes hold no decision rows, so `clear_decision` has its own unit tests.
    """
    calls = getattr(session, "cleared", None)
    if calls is not None:
        calls.append({"app": app, **kw})
    return getattr(session, "clear_swap", None)


@pytest.fixture(autouse=True)
def _clear_decision(monkeypatch: pytest.MonkeyPatch) -> None:
    """Let a move out of the approved states clear through the fake (spec 003380)."""
    from app.modules.flow import service as flow_service

    monkeypatch.setattr(flow_service, "clear_decision", _clear_from_fake)
