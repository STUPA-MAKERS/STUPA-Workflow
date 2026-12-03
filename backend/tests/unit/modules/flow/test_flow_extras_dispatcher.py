"""Tests for `FlowExtrasActionDispatcher` — addToNextSession and assignBudget.

The suite covers the branches without a DB. It uses an in-memory session fake
(`get`, `scalar`, `scalars` and `commit`) plus a sessionmaker wrapper. The tests patch
`AgendaService`.
"""

from __future__ import annotations

from datetime import UTC, date, datetime
from types import SimpleNamespace
from typing import Any
from uuid import UUID, uuid4
from zoneinfo import ZoneInfo

import pytest

from app.modules.flow import extras_dispatcher as extras_mod
from app.modules.flow.dispatch import DispatchedAction
from app.modules.flow.extras_dispatcher import FlowExtrasActionDispatcher
from app.settings import get_settings
from app.shared.errors import ConflictError, NotFoundError


class _Result:
    def __init__(self, items: list[Any]) -> None:
        self._items = items

    def all(self) -> list[Any]:
        return list(self._items)


class _Session:
    """Fake for `AsyncSession`.

    `get` reads from an id store. `scalar` and `scalars` return fixed values.
    """

    def __init__(
        self,
        *,
        meeting: Any = None,
        store: dict[UUID, Any] | None = None,
        active_fy: tuple[Any, ...] = (),
        raise_on_get: bool = False,
    ) -> None:
        self.meeting = meeting
        self.store = store or {}
        self.active_fy = [f if isinstance(f, SimpleNamespace) else _open_fy(f) for f in active_fy]
        self.raise_on_get = raise_on_get
        self.committed = 0
        self.added: list[Any] = []

    async def scalar(self, _stmt: Any) -> Any:
        return self.meeting

    async def get(self, _model: Any, ident: UUID, **_kw: Any) -> Any:
        if self.raise_on_get:
            raise RuntimeError("boom")
        return self.store.get(ident)

    async def scalars(self, _stmt: Any) -> _Result:
        return _Result(self.active_fy)

    def add(self, row: Any) -> None:
        self.added.append(row)

    async def commit(self) -> None:
        self.committed += 1


def _open_fy(fid: UUID, year: int | None = None) -> SimpleNamespace:
    """Build an open fiscal year row for the fake session, of this year by default."""
    y = year or datetime.now(ZoneInfo(get_settings().local_timezone)).year
    return SimpleNamespace(id=fid, start_date=date(y, 1, 1), end_date=date(y, 12, 31))


def _stub_audit(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    """Patch the audit hook to record the calls, without a real `AuditService`."""
    calls: list[dict[str, Any]] = []

    async def _fake(_session: Any, **kwargs: Any) -> Any:
        calls.append(kwargs)
        return None

    monkeypatch.setattr(extras_mod, "audit_record", _fake)
    return calls


def _maker(session: _Session) -> Any:
    class _CM:
        async def __aenter__(self) -> _Session:
            return session

        async def __aexit__(self, *_a: Any) -> bool:
            return False

    return lambda: _CM()


def _action(
    action_type: str, *, application_id: UUID | None = None, **params: Any
) -> DispatchedAction:
    return DispatchedAction(
        type=action_type,
        application_id=application_id or uuid4(),
        transition_id=uuid4(),
        status_event_id=uuid4(),
        idempotency_key="app:evt:0:" + action_type,
        params=params,
    )


async def test_dispatch_ignores_other_action_types() -> None:
    session = _Session()
    await FlowExtrasActionDispatcher(_maker(session)).dispatch([_action("notify", group="gremium")])
    assert session.committed == 0


async def test_dispatch_swallows_action_errors() -> None:
    """Log the error of a failing action and do not raise."""
    session = _Session(raise_on_get=True)
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(uuid4()), application_id=uuid4())]
    )
    assert session.committed == 0


async def test_add_to_next_session_without_gremium_id_skipped() -> None:
    session = _Session()
    await FlowExtrasActionDispatcher(_maker(session)).dispatch([_action("addToNextSession")])
    assert session.committed == 0


async def test_add_to_next_session_invalid_gremium_id_skipped() -> None:
    session = _Session()
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("addToNextSession", gremiumId="not-a-uuid")]
    )
    assert session.committed == 0


async def test_add_to_next_session_no_upcoming_meeting_skipped() -> None:
    session = _Session(meeting=None)
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("addToNextSession", gremiumId=str(uuid4()))]
    )
    assert session.committed == 0


async def test_add_to_next_session_adds_to_agenda(monkeypatch: pytest.MonkeyPatch) -> None:
    calls: list[tuple[UUID, UUID]] = []

    class _FakeAgenda:
        def __init__(self, _session: Any) -> None: ...

        async def add(self, meeting_id: UUID, *, application_id: UUID) -> None:
            calls.append((meeting_id, application_id))

    monkeypatch.setattr(extras_mod, "AgendaService", _FakeAgenda)
    meeting = SimpleNamespace(id=uuid4())
    action = _action("addToNextSession", gremiumId=str(uuid4()))
    await FlowExtrasActionDispatcher(_maker(_Session(meeting=meeting))).dispatch([action])
    assert calls == [(meeting.id, action.application_id)]


async def test_add_to_next_session_agenda_conflict_is_logged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Log a ConflictError of the agenda and do not raise."""

    class _FakeAgenda:
        def __init__(self, _session: Any) -> None: ...

        async def add(self, _meeting_id: UUID, *, application_id: UUID) -> None:
            raise ConflictError("already on agenda")

    monkeypatch.setattr(extras_mod, "AgendaService", _FakeAgenda)
    session = _Session(meeting=SimpleNamespace(id=uuid4()))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("addToNextSession", gremiumId=str(uuid4()))]
    )


async def test_add_to_next_session_agenda_not_found_is_logged(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    class _FakeAgenda:
        def __init__(self, _session: Any) -> None: ...

        async def add(self, _meeting_id: UUID, *, application_id: UUID) -> None:
            raise NotFoundError("meeting gone")

    monkeypatch.setattr(extras_mod, "AgendaService", _FakeAgenda)
    session = _Session(meeting=SimpleNamespace(id=uuid4()))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("addToNextSession", gremiumId=str(uuid4()))]
    )


async def test_assign_budget_without_budget_id_skipped() -> None:
    session = _Session()
    await FlowExtrasActionDispatcher(_maker(session)).dispatch([_action("assignBudget")])
    assert session.committed == 0


async def test_assign_budget_invalid_budget_id_skipped() -> None:
    session = _Session()
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId="nope")]
    )
    assert session.committed == 0


async def test_assign_budget_missing_app_or_node_skipped() -> None:
    """Skip without a commit when the application or the node is missing."""
    session = _Session(store={})
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(uuid4()), application_id=uuid4())]
    )
    assert session.committed == 0


async def test_assign_budget_sets_single_active_fiscal_year(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Set the single active fiscal year of the top-level node."""
    _stub_audit(monkeypatch)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(fy_id,))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id == node_id
    assert app.fiscal_year_id == fy_id
    assert session.committed == 1


async def test_assign_budget_skips_an_income_cost_centre(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Leave the Antrag as it is when the cost center is income in the current year.

    Rule: (spec 001030).
    """
    calls = _stub_audit(monkeypatch)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(fy_id,))
    session.income = {node_id}  # type: ignore[attr-defined]
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id is None
    assert app.fiscal_year_id is None
    assert calls == []


async def test_assign_budget_skips_an_antrag_without_money(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Leave the Antrag without a cost center when its type asks for no money.

    Rule: (spec 001033).
    """
    calls = _stub_audit(monkeypatch)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(fy_id,))
    session.no_money = {app_id}  # type: ignore[attr-defined]
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id is None
    assert app.fiscal_year_id is None
    assert calls == []
    assert session.committed == 0


async def test_assign_budget_skips_a_cost_centre_with_children(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Leave the Antrag as it is when the cost center has cost centers below it.

    Rule: (spec 001031).
    """
    calls = _stub_audit(monkeypatch)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(fy_id,))
    session.parents = {node_id}  # type: ignore[attr-defined]
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id is None
    assert calls == []


async def test_assign_budget_picks_current_of_several_fiscal_years(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Of several active open fiscal years, set the one that contains today."""
    _stub_audit(monkeypatch)
    app_id, node_id, old_id, cur_id = uuid4(), uuid4(), uuid4(), uuid4()
    this_year = datetime.now(ZoneInfo(get_settings().local_timezone)).year
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(
        store={app_id: app, node_id: node},
        active_fy=(_open_fy(old_id, this_year - 1), _open_fy(cur_id, this_year)),
    )
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.fiscal_year_id == cur_id


async def test_assign_budget_without_a_current_fiscal_year_is_skipped(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """A budget without a current year that a booking can take keeps the application."""
    calls = _stub_audit(monkeypatch)
    app_id, node_id = uuid4(), uuid4()
    this_year = datetime.now(ZoneInfo(get_settings().local_timezone)).year
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(
        store={app_id: app, node_id: node}, active_fy=(_open_fy(uuid4(), this_year + 1),)
    )
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id is None
    assert app.fiscal_year_id is None
    assert calls == []
    assert [n.reason for n in session.added] == ["no_current_year"]


async def test_assign_budget_writes_audit_entry(monkeypatch: pytest.MonkeyPatch) -> None:
    """A money mutation from a flow action must write a BUDGET_ASSIGN audit entry.

    House rule: the append-only audit trail records every budget mutation.
    """
    from app.modules.audit.actions import AuditAction

    calls = _stub_audit(monkeypatch)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(fy_id,))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert len(calls) == 1
    rec = calls[0]
    assert rec["action"] == AuditAction.BUDGET_ASSIGN
    assert rec["actor"] == extras_mod._FLOW_ACTOR
    assert rec["target_type"] == "application"
    assert rec["target_id"] == str(app_id)
    assert rec["data"]["budgetId"] == str(node_id)
    assert rec["data"]["fiscalYearId"] == str(fy_id)
    assert rec["data"]["source"] == "flow"
    assert session.committed == 1


async def test_assign_budget_node_missing_no_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip without a commit when the node is missing."""
    _stub_audit(monkeypatch)
    app_id, node_id = uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None)
    session = _Session(store={app_id: app})
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id is None
    assert [n.reason for n in session.added] == ["missing"]


async def test_assign_budget_skips_application_in_closed_fiscal_year(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Skip an application in a closed fiscal year, which is frozen.

    The manual route answers 409 in this case.
    """
    calls = _stub_audit(monkeypatch)
    app_id, node_id, fy_id, old_budget = uuid4(), uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id, budget_id=old_budget, fiscal_year_id=fy_id, current_state_id=None
    )
    node = SimpleNamespace(id=node_id, parent_id=None)
    closed = SimpleNamespace(id=fy_id, closed_at=datetime(2026, 3, 1, tzinfo=UTC))
    session = _Session(store={app_id: app, node_id: node, fy_id: closed})
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id == old_budget and app.fiscal_year_id == fy_id
    assert calls == []
    assert [n.reason for n in session.added] == ["closed_year"]


@pytest.mark.parametrize("stored", [True, False])
async def test_assign_budget_moves_application_out_of_open_fiscal_year(
    monkeypatch: pytest.MonkeyPatch, stored: bool
) -> None:
    """Assign when the current year is open or gone."""
    _stub_audit(monkeypatch)
    app_id, node_id, fy_id, new_fy = uuid4(), uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(id=app_id, budget_id=uuid4(), fiscal_year_id=fy_id, current_state_id=None)
    node = SimpleNamespace(id=node_id, parent_id=None)
    store: dict[UUID, Any] = {app_id: app, node_id: node}
    if stored:
        store[fy_id] = SimpleNamespace(id=fy_id, closed_at=None)
    session = _Session(store=store, active_fy=(new_fy,))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudget", budgetId=str(node_id), application_id=app_id)]
    )
    assert app.budget_id == node_id and app.fiscal_year_id == new_fy
    assert session.committed == 1


async def test_assign_from_field_without_field_skipped() -> None:
    session = _Session()
    await FlowExtrasActionDispatcher(_maker(session)).dispatch([_action("assignBudgetFromField")])
    assert session.committed == 0


async def test_assign_from_field_app_missing_skipped() -> None:
    session = _Session(store={})
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudgetFromField", field="ziel", application_id=uuid4())]
    )
    assert session.committed == 0


async def test_assign_from_field_value_absent_or_invalid_skipped() -> None:
    """Skip a missing field, non-dict data and a value that is no UUID."""
    app_id = uuid4()
    for data in ({}, "not-a-dict", {"ziel": "garbage"}):
        app = SimpleNamespace(
            id=app_id, budget_id=None, fiscal_year_id=None, current_state_id=None, data=data
        )
        session = _Session(store={app_id: app})
        await FlowExtrasActionDispatcher(_maker(session)).dispatch(
            [_action("assignBudgetFromField", field="ziel", application_id=app_id)]
        )
        assert session.committed == 0
        assert app.budget_id is None


async def test_assign_from_field_assigns_from_data(monkeypatch: pytest.MonkeyPatch) -> None:
    calls = _stub_audit(monkeypatch)
    app_id, node_id, fy_id = uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id,
        budget_id=None,
        fiscal_year_id=None,
        current_state_id=None,
        data={"ziel": str(node_id)},
    )
    node = SimpleNamespace(id=node_id, parent_id=None, active=True, internal=False)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(fy_id,))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudgetFromField", field="ziel", application_id=app_id)]
    )
    assert app.budget_id == node_id
    assert app.fiscal_year_id == fy_id
    assert session.committed == 1
    assert calls[0]["data"]["source"] == "flow:field"


async def test_assign_from_field_node_missing_no_commit(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip without a commit when the node of a valid UUID is missing."""
    _stub_audit(monkeypatch)
    app_id, node_id = uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id,
        budget_id=None,
        fiscal_year_id=None,
        current_state_id=None,
        data={"ziel": str(node_id)},
    )
    session = _Session(store={app_id: app})
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudgetFromField", field="ziel", application_id=app_id)]
    )
    assert app.budget_id is None
    assert session.committed == 0


async def test_assign_from_field_inactive_node_skipped(monkeypatch: pytest.MonkeyPatch) -> None:
    """Skip an inactive cost center (fail closed).

    The form offers only active cost centers, but an applicant can store the id of a closed
    one through the API.
    """
    calls = _stub_audit(monkeypatch)
    app_id, node_id = uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id,
        budget_id=None,
        fiscal_year_id=None,
        current_state_id=None,
        data={"ziel": str(node_id)},
    )
    node = SimpleNamespace(id=node_id, parent_id=None, active=False)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(uuid4(),))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudgetFromField", field="ziel", application_id=app_id)]
    )
    assert app.budget_id is None
    assert app.fiscal_year_id is None
    assert session.committed == 0
    assert calls == []


async def test_assign_budget_from_field_skips_an_internal_cost_centre(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Skip a cost center whose own switch or whose parent's switch is Intern (spec 003012)."""
    calls = _stub_audit(monkeypatch)
    app_id, top_id, node_id = uuid4(), uuid4(), uuid4()
    top = SimpleNamespace(id=top_id, parent_id=None, active=True, internal=True)
    node = SimpleNamespace(id=node_id, parent_id=top_id, active=True, internal=False)
    for answer in (node_id, top_id):
        app = SimpleNamespace(
            id=app_id,
            budget_id=None,
            fiscal_year_id=None,
            current_state_id=None,
            data={"ziel": str(answer)},
        )
        session = _Session(store={app_id: app, top_id: top, node_id: node}, active_fy=(uuid4(),))
        await FlowExtrasActionDispatcher(_maker(session)).dispatch(
            [_action("assignBudgetFromField", field="ziel", application_id=app_id)]
        )
        assert app.budget_id is None
        assert session.committed == 0
    assert calls == []


async def test_assign_from_field_keeps_existing_budget(monkeypatch: pytest.MonkeyPatch) -> None:
    """Keep a cost center that staff already set."""
    calls = _stub_audit(monkeypatch)
    app_id, node_id, staff_id, fy_id = uuid4(), uuid4(), uuid4(), uuid4()
    app = SimpleNamespace(
        id=app_id, budget_id=staff_id, fiscal_year_id=fy_id, data={"ziel": str(node_id)}
    )
    node = SimpleNamespace(id=node_id, parent_id=None, active=True, internal=False)
    session = _Session(store={app_id: app, node_id: node}, active_fy=(uuid4(),))
    await FlowExtrasActionDispatcher(_maker(session)).dispatch(
        [_action("assignBudgetFromField", field="ziel", application_id=app_id)]
    )
    assert app.budget_id == staff_id
    assert app.fiscal_year_id == fy_id
    assert session.committed == 0
    assert calls == []


async def test_top_level_walks_parent_chain() -> None:
    root = SimpleNamespace(id=uuid4(), parent_id=None)
    mid = SimpleNamespace(id=uuid4(), parent_id=root.id)
    leaf = SimpleNamespace(id=uuid4(), parent_id=mid.id)
    session = _Session(store={root.id: root, mid.id: mid, leaf.id: leaf})
    top = await FlowExtrasActionDispatcher._top_level(session, leaf)  # pyright: ignore[reportArgumentType]
    assert top is root


async def test_top_level_breaks_on_missing_parent() -> None:
    """Stop the walk at a missing parent."""
    node = SimpleNamespace(id=uuid4(), parent_id=uuid4())
    session = _Session(store={node.id: node})
    top = await FlowExtrasActionDispatcher._top_level(session, node)  # pyright: ignore[reportArgumentType]
    assert top is node


async def test_top_level_stops_on_cycle() -> None:
    """Stop the walk at a cycle a → b → a."""
    a = SimpleNamespace(id=uuid4())
    b = SimpleNamespace(id=uuid4())
    a.parent_id = b.id
    b.parent_id = a.id
    session = _Session(store={a.id: a, b.id: b})
    top = await FlowExtrasActionDispatcher._top_level(session, a)  # pyright: ignore[reportArgumentType]
    assert top is b
