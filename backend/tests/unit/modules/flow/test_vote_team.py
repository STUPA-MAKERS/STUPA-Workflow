"""Flow variant B: the snapshot of the vote Team and the fail-closed rule.

`app.modules.flow.vote_team` resolves the Team of a vote state (fixed or from the
cost center). `FlowService` stores it with every state change, hides and refuses a
transition into a vote state without a Team, and fills the agenda Team of an
`addToNextSession` without `teamId`. The suite runs without a DB.
"""

from __future__ import annotations

from types import SimpleNamespace
from typing import Any, cast
from uuid import UUID, uuid4

import pytest

from app.modules.auth.principal import Principal
from app.modules.flow import context as flow_context
from app.modules.flow import service as flow_service
from app.modules.flow import vote_team as vg
from app.modules.flow.service import FlowService
from app.shared.errors import ConflictError
from app.shared.guards import GuardContext
from tests._support.flow_fakes import fake_session, result

BUDGET = {"teamSource": "budget"}


def _state(kind: str = "vote", config: Any = None, state_id: UUID | None = None) -> Any:
    return SimpleNamespace(
        id=state_id or uuid4(),
        kind=kind,
        config=config if config is not None else {},
        flow_version_id=None,
        is_approved=False,
        is_initial=False,
        is_terminal=False,
    )


@pytest.fixture
def effective(monkeypatch: pytest.MonkeyPatch) -> dict[str, UUID | None]:
    """Patch the cost-center lookup: `value` is the effective deciding Team."""
    box: dict[str, UUID | None] = {"value": None}

    async def _eff(_session: object, budget_id: UUID | None) -> UUID | None:
        return box["value"] if budget_id is not None else None

    monkeypatch.setattr(vg, "effective_decision_team", _eff)
    return box


@pytest.fixture(autouse=True)
def _ctx(monkeypatch: pytest.MonkeyPatch) -> None:
    async def _bc(*_a: object, manual: bool, **_k: object) -> GuardContext:
        return GuardContext(manual=manual)

    monkeypatch.setattr(flow_context, "build_context", _bc)


def test_team_from_budget() -> None:
    assert vg.team_from_budget(_state(config=BUDGET)) is True
    assert vg.team_from_budget(_state(config={"teamId": "x"})) is False
    assert vg.team_from_budget(_state(kind="normal", config=BUDGET)) is False
    assert vg.team_from_budget(_state(config=None)) is False
    junk = cast(Any, SimpleNamespace(kind="vote", config="junk"))
    assert vg.team_from_budget(junk) is False
    assert vg.team_from_budget(None) is False


def test_fixed_team_ref() -> None:
    gid = uuid4()
    assert vg.fixed_team_ref(_state(config={"teamId": str(gid)})) == gid
    assert vg.fixed_team_ref(_state(config={"teamId": "nope"})) is None
    assert vg.fixed_team_ref(_state(config={"teamId": ""})) is None
    assert vg.fixed_team_ref(_state(config={})) is None


async def test_resolve_vote_team(effective: dict[str, UUID | None]) -> None:
    """Resolve the vote Team; a fixed Team counts only when it exists."""
    gid, budget = uuid4(), uuid4()
    db = fake_session()
    assert await vg.resolve_vote_team(db, None, budget) is None
    assert await vg.resolve_vote_team(db, _state(kind="normal"), budget) is None
    effective["value"] = gid
    assert await vg.resolve_vote_team(db, _state(config=BUDGET), budget) == gid
    assert await vg.resolve_vote_team(db, _state(config=BUDGET), None) is None
    assert await vg.resolve_vote_team(db, _state(config={"teamId": "x"}), None) is None
    db.scalar_results = [gid]
    assert await vg.resolve_vote_team(db, _state(config={"teamId": str(gid)}), None) == gid
    assert await vg.resolve_vote_team(db, _state(config={"teamId": str(gid)}), None) is None


async def test_snapshot_for_entry(effective: dict[str, UUID | None]) -> None:
    """Snapshot on entry; a fixed Team that does not exist gives None."""
    db = fake_session()
    with pytest.raises(ConflictError) as err:
        await vg.snapshot_for_entry(db, _state(config=BUDGET), uuid4())
    assert err.value.code == vg.NO_VOTE_TEAM
    assert await vg.snapshot_for_entry(db, _state(config={"teamId": "x"}), None) is None
    assert await vg.snapshot_for_entry(db, _state(kind="normal"), None) is None
    effective["value"] = gid = uuid4()
    assert await vg.snapshot_for_entry(db, _state(config=BUDGET), uuid4()) == gid


async def test_in_budget_vote_state() -> None:
    """Report a budget vote; without a snapshot the cost center stays open for a repair."""
    db = fake_session()

    def _a(state: object, snap: object) -> Any:
        return cast(Any, SimpleNamespace(current_state_id=state, vote_team_id=snap))

    assert await vg.in_budget_vote_state(db, _a(None, uuid4())) is False
    assert await vg.in_budget_vote_state(db, _a(uuid4(), None)) is False
    db.get_results = [_state(config=BUDGET)]
    assert await vg.in_budget_vote_state(db, _a(uuid4(), uuid4())) is True
    db.get_results = [_state(config={"teamId": "x"})]
    assert await vg.in_budget_vote_state(db, _a(uuid4(), uuid4())) is False


async def test_fill_snapshot(effective: dict[str, UUID | None]) -> None:
    """Fill a missing snapshot and keep an existing one."""
    effective["value"] = gid = uuid4()
    db = fake_session()
    app = cast(Any, SimpleNamespace(current_state_id=None, vote_team_id=None, budget_id=uuid4()))
    await vg.fill_snapshot(db, app)
    assert app.vote_team_id is None
    app.current_state_id = uuid4()
    db.get_results = [_state(kind="normal")]
    await vg.fill_snapshot(db, app)
    assert app.vote_team_id is None
    db.get_results = [_state(config=BUDGET)]
    await vg.fill_snapshot(db, app)
    assert app.vote_team_id == gid
    await vg.fill_snapshot(db, app)
    assert app.vote_team_id == gid


def _principal() -> Principal:
    return Principal(sub="mgr", roles=["chair"], permissions={"org.application.status.change"})


def _app(state_id: object, *, budget_id: UUID | None = None) -> Any:
    return SimpleNamespace(
        id=uuid4(),
        current_state_id=state_id,
        flow_version_id=uuid4(),
        type_id=uuid4(),
        form_version_id=uuid4(),
        data={},
        budget_id=budget_id,
        vote_team_id=None,
        replaces_id=None,
    )


def _t(app: Any, to_id: UUID, *, actions: list[Any] | None = None, automatic: bool = False) -> Any:
    return SimpleNamespace(
        id=uuid4(),
        flow_version_id=app.flow_version_id,
        from_state_id=app.current_state_id,
        to_state_id=to_id,
        label_i18n={},
        color=None,
        guard=None,
        actions=actions or [],
        automatic=automatic,
        branch=None,
        requires_action=True,
        offer_on_order_status=None,
    )


def test_agenda_action_helpers() -> None:
    assert flow_service._agenda_action(None) is None
    assert flow_service._agenda_action([{"type": "notify"}]) is None
    assert flow_service.agenda_team_id([{"type": "addToNextSession"}]) is None


async def test_available_hides_a_budget_vote_without_team(
    effective: dict[str, UUID | None],
) -> None:
    """Hide a budget vote without a Team.

    With a deciding Team the transition shows, with that Team as agenda Team.
    """
    app = _app(uuid4(), budget_id=uuid4())
    gvote = _state(config=BUDGET)
    normal = _state(kind="normal")
    to_vote = _t(app, gvote.id, actions=[{"type": "addToNextSession"}])
    to_normal = _t(app, normal.id)
    db = fake_session(result(app), result(to_vote, to_normal))
    db.get_results = [gvote, normal]
    out = await FlowService(db).available_transitions(app.id, _principal())
    assert [t.id for t in out] == [to_normal.id]

    effective["value"] = gid = uuid4()
    db = fake_session(result(app), result(to_vote, to_normal))
    db.get_results = [gvote, normal]
    out = await FlowService(db).available_transitions(app.id, _principal())
    by_id = {t.id: t for t in out}
    assert (by_id[to_vote.id].adds_to_agenda, by_id[to_vote.id].agenda_team_id) == (True, gid)
    assert by_id[to_normal.id].adds_to_agenda is False


async def test_agenda_team_explicit_and_fixed() -> None:
    app = _app(uuid4())
    explicit, fixed_id = uuid4(), uuid4()
    fixed = _state(config={"teamId": str(fixed_id)})
    t_explicit = _t(app, fixed.id, actions=[{"type": "addToNextSession", "teamId": str(explicit)}])
    t_fallback = _t(app, fixed.id, actions=[{"type": "addToNextSession"}])
    db = fake_session()
    svc = FlowService(db)
    assert await svc._agenda_team(t_explicit, fixed, None) == explicit
    db.scalar_results = [fixed_id]
    assert await svc._agenda_team(t_fallback, fixed, None) == fixed_id
    assert await svc._agenda_team(t_fallback, None, None) is None


async def test_fire_into_a_budget_vote_without_team_409(
    effective: dict[str, UUID | None],
) -> None:
    app = _app(uuid4())
    gvote = _state(config=BUDGET)
    t = _t(app, gvote.id)
    db = fake_session(result(app), result(t))
    db.get_results = [gvote]
    with pytest.raises(ConflictError) as err:
        await FlowService(db).fire(app.id, t.id, _principal())
    assert err.value.code == "no_vote_team"
    assert db.committed == 0


async def test_fire_stores_the_snapshot(effective: dict[str, UUID | None]) -> None:
    effective["value"] = gid = uuid4()
    app = _app(uuid4(), budget_id=uuid4())
    gvote = _state(config=BUDGET)
    t = _t(app, gvote.id)
    db = fake_session(result(app), result(t), result(rowcount=1))
    db.get_results = [gvote]
    await FlowService(db).fire(app.id, t.id, _principal())
    update = db.statements[2]
    assert update.compile().params["vote_team_id"] == gid


async def test_auto_advance_skips_a_budget_vote_without_team(
    effective: dict[str, UUID | None],
) -> None:
    app = _app(uuid4())
    current = _state(kind="normal")
    gvote, normal = _state(config=BUDGET), _state(kind="normal")
    skipped = _t(app, gvote.id, automatic=True)
    manual = _t(app, normal.id)
    db = fake_session(result(app), result(current), result(manual, skipped))
    db.get_results = [gvote]
    assert await FlowService(db).auto_advance(app.id, _principal()) is None


async def test_force_status_into_a_budget_vote_without_team_409(
    effective: dict[str, UUID | None],
) -> None:
    app = _app(uuid4())
    target = _state(config=BUDGET)
    target.flow_version_id = app.flow_version_id
    db = fake_session(result(app), result(target))
    with pytest.raises(ConflictError) as err:
        await FlowService(db).force_status(
            app.id, target.id, _principal(), reason="other", note="x"
        )
    assert err.value.code == "no_vote_team"


async def test_revert_into_a_budget_vote_without_team_409(
    effective: dict[str, UUID | None],
) -> None:
    to_id = uuid4()
    app = _app(to_id)
    restored = _state(config=BUDGET)
    db = fake_session(result(app))
    db.get_results = [restored]
    with pytest.raises(ConflictError) as err:
        await FlowService(db).revert_status(
            app.id,
            from_state_id=restored.id,
            to_state_id=to_id,
            actor="a",
            reverted_audit_id=1,
        )
    assert err.value.code == "no_vote_team"


async def test_check_agenda_meeting_uses_the_vote_team(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    """Check the meeting against the vote Team; without one the agenda is refused."""
    import app.modules.meetings.rules as livevote_service
    from app.shared.errors import ValidationProblem

    class _Meetings:
        def __init__(self, _s: object) -> None: ...

        async def assert_can_read(self, *_a: object) -> None: ...

    monkeypatch.setattr(livevote_service, "MeetingRules", _Meetings)
    gid = uuid4()
    app = _app(uuid4())
    gvote = _state(config=BUDGET)
    t = _t(app, gvote.id, actions=[{"type": "addToNextSession"}])
    meeting = SimpleNamespace(status="planned", team_id=gid)
    db = fake_session(result(gvote))
    db.get_results = [meeting]
    await FlowService(db)._check_agenda_meeting(t, uuid4(), _principal(), vote_team=gid)
    with pytest.raises(ValidationProblem):
        await FlowService(fake_session())._check_agenda_meeting(t, uuid4(), _principal())


async def test_entry_snapshot_keeps_it_on_a_move_inside_the_vote_state(
    effective: dict[str, UUID | None],
) -> None:
    """Keep the snapshot inside the vote state; a move from another state resolves again."""
    effective["value"] = uuid4()
    app = _app(uuid4(), budget_id=uuid4())
    app.vote_team_id = kept = uuid4()
    gvote = _state(config=BUDGET, state_id=app.current_state_id)
    svc = FlowService(fake_session())
    assert await svc._entry_snapshot(app, gvote.id, gvote) == kept
    assert await svc._entry_snapshot(app, uuid4(), gvote) == effective["value"]


def test_budget_unchanged_pins_the_cost_center() -> None:
    app = _app(uuid4())
    assert FlowService._budget_unchanged(app, _state(kind="normal")) == []
    (clause,) = FlowService._budget_unchanged(app, _state(config=BUDGET))
    assert "IS NULL" in str(clause)
    app.budget_id = uuid4()
    (clause,) = FlowService._budget_unchanged(app, _state(config=BUDGET))
    assert "budget_id =" in str(clause)


def test_the_team_source_has_the_stored_name_of_the_migration() -> None:
    """(spec 003703): the stored key is `teamSource`, as the migration and the editor write it."""
    assert vg.team_from_budget(_state(config={"teamSource": "budget"})) is True
    assert vg.team_from_budget(_state(config={"teamsource": "budget"})) is False
