"""FlowService: a manual move out of the approved states clears the approval (spec 003380).

`_ctx` is the autouse fixture. The module imports it for its side effect. The flow
conftest replaces `clear_decision` with a fake that records its calls on the session.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any
from uuid import uuid4

import pytest

from app.modules.applications.decision import DecisionSwap
from app.modules.applications.models import StatusEvent
from app.modules.flow import service as flow_service
from app.modules.flow.service import FlowService
from tests._support.flow_fakes import fake_session, result
from tests.unit.modules.flow.test_flow_service import _app, _ctx, _principal, _transition

__all__ = ["_ctx"]


@pytest.fixture
def audit_data(monkeypatch: pytest.MonkeyPatch) -> list[dict[str, Any]]:
    seen: list[dict[str, Any]] = []

    class _Audit:
        def __init__(self, _session: Any) -> None:
            pass

        async def record(self, **kw: Any) -> None:
            seen.append(kw["data"])

    monkeypatch.setattr(flow_service, "AuditService", _Audit)
    return seen


def _event(db: Any) -> StatusEvent:
    (event,) = [o for o in db.added if isinstance(o, StatusEvent)]
    return event


def _state(state_id: Any, flow_id: Any, *, approved: bool) -> SimpleNamespace:
    return SimpleNamespace(
        id=state_id,
        key="s",
        flow_version_id=flow_id,
        kind="normal",
        config={},
        is_approved=approved,
        is_terminal=False,
    )


async def test_a_manual_move_into_a_state_without_the_flag_clears(
    audit_data: list[dict[str, Any]],
) -> None:
    flow_id, approved, review, cleared = uuid4(), uuid4(), uuid4(), uuid4()
    app = _app(approved, flow_id)
    transition = _transition(flow_id=flow_id, from_id=approved, to_id=review)
    db = fake_session(result(app), result(transition), result(rowcount=1))
    db.get_results = [_state(review, flow_id, approved=False)]
    db.cleared = []
    db.clear_swap = DecisionSwap(undone_id=cleared, restored_id=None)
    res = await FlowService(db).fire(app.id, transition.id, _principal())
    (call,) = db.cleared
    assert call["app"] is app
    assert call["status_event_id"] == res.status_event_id
    assert call["actor"] == "mgr-1"
    assert _event(db).cleared_decision_id == cleared
    (data,) = audit_data
    assert "decisionUndoneId" not in data


async def test_a_manual_move_without_an_approval_records_no_decision_keys(
    audit_data: list[dict[str, Any]],
) -> None:
    flow_id, draft, review = uuid4(), uuid4(), uuid4()
    app = _app(draft, flow_id)
    transition = _transition(flow_id=flow_id, from_id=draft, to_id=review)
    db = fake_session(result(app), result(transition), result(rowcount=1))
    db.get_results = [_state(review, flow_id, approved=False)]
    db.cleared = []
    await FlowService(db).fire(app.id, transition.id, _principal())
    assert len(db.cleared) == 1
    assert _event(db).cleared_decision_id is None
    (data,) = audit_data
    assert "decisionUndoneId" not in data


async def test_a_move_into_an_approved_state_keeps_the_approval() -> None:
    flow_id, approved, done = uuid4(), uuid4(), uuid4()
    app = _app(approved, flow_id)
    app.amount = None
    transition = _transition(flow_id=flow_id, from_id=approved, to_id=done)
    db = fake_session(result(app), result(transition), result(rowcount=1))
    db.get_results = [_state(done, flow_id, approved=True)]
    db.scalar_results = [False, True]
    db.cleared = []
    await FlowService(db).fire(app.id, transition.id, _principal())
    assert db.cleared == []


async def test_a_vote_branch_keeps_the_approval() -> None:
    flow_id, voting, review = uuid4(), uuid4(), uuid4()
    app = _app(voting, flow_id)
    transition = _transition(flow_id=flow_id, from_id=voting, to_id=review, branch="fail")
    db = fake_session(result(app), result(transition), result(rowcount=1))
    db.get_results = [_state(review, flow_id, approved=False)]
    db.cleared = []
    await FlowService(db).fire(app.id, transition.id, _principal(), manual=False)
    assert db.cleared == []


async def test_a_forced_move_into_a_state_without_the_flag_clears(
    audit_data: list[dict[str, Any]],
) -> None:
    flow_id, cur, target_id, cleared = uuid4(), uuid4(), uuid4(), uuid4()
    app = _app(cur, flow_id)
    db = fake_session(
        result(app),
        result(_state(target_id, flow_id, approved=False)),
        result(rowcount=1),
        result(),
        result(),
        result(),
    )
    db.cleared = []
    db.clear_swap = DecisionSwap(undone_id=cleared, restored_id=None)
    res = await FlowService(db).force_status(app.id, target_id, _principal(), reason="other")
    (call,) = db.cleared
    assert call["status_event_id"] == res.status_event_id
    (data,) = audit_data
    assert data["forced"] is True
    assert _event(db).cleared_decision_id == cleared


async def test_a_forced_approval_keeps_the_approval() -> None:
    flow_id, cur, target_id = uuid4(), uuid4(), uuid4()
    app = _app(cur, flow_id)
    app.amount = None
    db = fake_session(
        result(app),
        result(_state(target_id, flow_id, approved=True)),
        result(rowcount=1),
        result(),
        result(),
        result(),
    )
    db.cleared = []
    await FlowService(db).force_status(app.id, target_id, _principal(), reason="other")
    assert db.cleared == []


async def test_a_revert_brings_back_the_decision_that_the_event_cleared(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """The status event names the cleared decision; its revert makes it valid again."""
    redos: list[DecisionSwap] = []

    async def _redo(_session: Any, _app: Any, swap: DecisionSwap, **_kw: Any) -> DecisionSwap:
        redos.append(swap)
        return DecisionSwap(undone_id=None, restored_id=swap.undone_id)

    monkeypatch.setattr(flow_service, "redo_decision_swap", _redo)
    to_id, from_id, cleared = uuid4(), uuid4(), uuid4()
    app = _app(to_id, uuid4())
    db = fake_session(result(app), result(rowcount=1))
    db.scalar_results = [cleared]
    await FlowService(db).revert_status(
        app.id,
        from_state_id=from_id,
        to_state_id=to_id,
        actor="admin",
        reverted_audit_id=7,
        reverted_status_event_id=uuid4(),
    )
    assert redos == [DecisionSwap(undone_id=cleared, restored_id=None)]
