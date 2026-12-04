"""The flow action `assignBudgetFromField` really runs.

The validation accepts the action, but the worker filter dropped it before this fix,
so the extras dispatcher never saw it. The action now reaches the dispatcher. A retry
with the same idempotency key changes nothing and writes no second audit entry.
`build_worker_dispatcher` chains the notify, extras and Paperless dispatchers.
"""

from __future__ import annotations

from datetime import date
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4

import pytest

from app.modules.flow import extras_dispatcher as extras_mod
from app.modules.flow.dispatch import (
    WORKER_ACTION_TYPES,
    ChainActionDispatcher,
    build_dispatched_actions,
    build_worker_dispatcher,
)
from app.modules.flow.extras_dispatcher import FlowExtrasActionDispatcher
from app.modules.flow.mail_actions import NotificationActionDispatcher
from app.modules.flow.paperless_actions import PaperlessFilingDispatcher
from app.settings import load_settings


class _Result:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return list(self._items)


class _Session:
    def __init__(self, store: dict[UUID, Any], active_fy: tuple[UUID, ...]) -> None:
        self.store = store
        self.active_fy = [
            SimpleNamespace(id=f, start_date=date.min, end_date=date.max) for f in active_fy
        ]
        self.committed = 0
        self.added: list[Any] = []

    async def get(self, _model: Any, ident: UUID, **_kw: Any) -> Any:
        return self.store.get(ident)

    async def scalars(self, _stmt: Any) -> _Result:
        return _Result(self.active_fy)

    def add(self, row: Any) -> None:
        self.added.append(row)

    async def commit(self) -> None:
        self.committed += 1


def _maker(session: _Session) -> Any:
    class _CM:
        async def __aenter__(self) -> _Session:
            return session

        async def __aexit__(self, *_a: Any) -> bool:
            return False

    return lambda: _CM()


def test_assign_budget_from_field_is_a_worker_action() -> None:
    assert "assignBudgetFromField" in WORKER_ACTION_TYPES
    app_id, event_id = uuid4(), uuid4()
    dispatched = build_dispatched_actions(
        [{"type": "assignBudgetFromField", "field": "ziel"}],
        application_id=app_id,
        transition_id=uuid4(),
        status_event_id=event_id,
    )
    assert [a.type for a in dispatched] == ["assignBudgetFromField"]
    assert dispatched[0].params == {"field": "ziel"}
    assert dispatched[0].idempotency_key == f"{app_id}:{event_id}:0:assignBudgetFromField"


async def test_assign_from_field_runs_once_per_idempotency_key(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Assign once; a retry of the same action finds the cost center set and changes nothing."""
    calls: list[dict[str, Any]] = []

    async def _audit(_session: Any, **kwargs: Any) -> None:
        calls.append(kwargs)

    monkeypatch.setattr(extras_mod, "audit_record", _audit)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id,
        budget_id=None,
        fiscal_year_id=None,
        current_state_id=None,
        data={"ziel": str(node_id)},
    )
    node = SimpleNamespace(id=node_id, parent_id=None, active=True, internal=False)
    session = _Session({app_id: app, node_id: node}, (fy_id,))
    actions = build_dispatched_actions(
        [{"type": "assignBudgetFromField", "field": "ziel"}],
        application_id=app_id,
        transition_id=uuid4(),
        status_event_id=uuid4(),
    )
    dispatcher = FlowExtrasActionDispatcher(_maker(session))

    await dispatcher.dispatch(actions)
    assert app.budget_id == node_id
    assert app.fiscal_year_id == fy_id
    assert session.committed == 1
    assert len(calls) == 1

    await dispatcher.dispatch(actions)
    assert session.committed == 1
    assert len(calls) == 1


async def test_assign_from_field_skips_an_antrag_without_money() -> None:
    """Leave the Antrag without a cost center when its type asks for no money (spec 001033)."""
    app_id, node_id = uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id,
        budget_id=None,
        fiscal_year_id=None,
        current_state_id=None,
        data={"ziel": str(node_id)},
    )
    node = SimpleNamespace(id=node_id, parent_id=None, active=True, internal=False)
    session = _Session({app_id: app, node_id: node}, (uuid4(),))
    session.no_money = {app_id}  # type: ignore[attr-defined]
    actions = build_dispatched_actions(
        [{"type": "assignBudgetFromField", "field": "ziel"}],
        application_id=app_id,
        transition_id=uuid4(),
        status_event_id=uuid4(),
    )
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(actions)
    assert app.budget_id is None
    assert session.committed == 0


def test_build_worker_dispatcher_chains_all_handlers() -> None:
    """Chain every handler; without an arq pool the mails stay pending."""
    settings = load_settings()
    maker: Any = object()
    chain = build_worker_dispatcher(None, maker, settings)
    assert isinstance(chain, ChainActionDispatcher)
    notify, extras, paperless = chain.dispatchers
    assert isinstance(paperless, PaperlessFilingDispatcher)
    assert paperless.pool is None
    assert isinstance(notify, NotificationActionDispatcher)
    assert isinstance(extras, FlowExtrasActionDispatcher)
    assert notify.queue is None
    assert notify.sessionmaker is maker
    assert extras.sessionmaker is maker
    assert notify.settings is settings


def test_build_worker_dispatcher_wraps_the_pool() -> None:
    pool: Any = object()
    chain = build_worker_dispatcher(pool, object())  # type: ignore[arg-type]
    notify, _extras, paperless = chain.dispatchers
    assert paperless.pool is pool  # type: ignore[attr-defined]
    assert notify.queue is not None  # type: ignore[attr-defined]
    assert notify.settings is not None  # type: ignore[attr-defined]
