"""Flow variant B in the budget module: the deciding Team of a cost center.

`tree_rules.resolve_decision_team` is the pure rule (own value, else the nearest
ancestor, else none). `budget.decision` loads the ancestor chain, the node CRUD
validates and exposes the field, and the assignment refuses a change of the cost
center while a vote takes its Team from it.
"""

from __future__ import annotations

import uuid
from types import SimpleNamespace
from typing import Any

import pytest

from app.modules.budget import decision, tree_rules
from app.modules.budget.tree.service import BudgetTreeService
from app.modules.budget.tree_schemas import (
    AssignBudgetRequest,
    BudgetNodeCreate,
    BudgetNodeUpdate,
)
from app.modules.flow.models import State
from app.shared.errors import ConflictError, ValidationProblem
from tests.unit.modules.budget.test_tree_service_cov import _budget, fake_session, result


def test_resolve_own_value_wins() -> None:
    parent_of = {"top": None, "mid": "top", "leaf": "mid"}
    own_of = {"top": "g-top", "mid": "g-mid", "leaf": None}
    assert tree_rules.resolve_decision_team("mid", parent_of, own_of) == ("g-mid", "mid")


def test_resolve_inherits_the_nearest_ancestor() -> None:
    parent_of = {"top": None, "mid": "top", "leaf": "mid"}
    own_of = {"top": "g-top", "mid": None, "leaf": None}
    assert tree_rules.resolve_decision_team("leaf", parent_of, own_of) == ("g-top", "top")


def test_resolve_none() -> None:
    """An unknown node ends the walk at once."""
    parent_of = {"top": None, "leaf": "top"}
    assert tree_rules.resolve_decision_team("leaf", parent_of, {}) == (None, None)
    assert tree_rules.resolve_decision_team("x", parent_of, {}) == (None, None)


def test_resolve_survives_a_cycle() -> None:
    parent_of = {"a": "b", "b": "a"}
    assert tree_rules.resolve_decision_team("a", parent_of, {}) == (None, None)


def _node(nid: str, parent: str | None, path: str, decision_team: object = None) -> tuple[Any, ...]:
    return (
        nid,
        parent,
        None,
        path.split("-")[-1],
        path,
        "N",
        "EUR",
        True,
        None,
        1,
        1,
        None,
        decision_team,
    )


def test_build_forest_exposes_the_effective_team() -> None:
    g = uuid.uuid4()
    forest = tree_rules.build_forest(
        [_node("top", None, "VS"), _node("mid", "top", "VS-8", g), _node("leaf", "mid", "VS-8-1")],
        [],
        [],
    )
    top = forest[0]
    mid = top["children"][0]
    leaf = mid["children"][0]
    assert (top["decision_team_id"], top["effective_decision_team_id"]) == (None, None)
    assert (mid["effective_decision_team_id"], mid["decision_team_source_id"]) == (g, "mid")
    assert leaf["decision_team_id"] is None
    assert (leaf["effective_decision_team_id"], leaf["decision_team_source_id"]) == (
        g,
        "mid",
    )


async def test_decision_team_of_loads_the_ancestors() -> None:
    top, mid, leaf = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    g = uuid.uuid4()
    sess = fake_session(
        result("VS-8-1"), result((top, None, None), (mid, top, g), (leaf, mid, None))
    )
    assert await decision.decision_team_of(sess, leaf) == (g, mid)
    assert (
        await decision.effective_decision_team(
            fake_session(result("VS"), result((top, None, g))), top
        )
        == g
    )


async def test_decision_team_of_unknown_node() -> None:
    assert await decision.decision_team_of(fake_session(result()), uuid.uuid4()) == (
        None,
        None,
    )
    assert await decision.effective_decision_team(fake_session(), None) is None


async def test_create_node_with_a_decision_team() -> None:
    """A node gets its decision Team.

    The fake session serves the sibling check (none), the check of the path key (free)
    and the Team lookup.
    """
    g = uuid.uuid4()
    sess = fake_session(result(), result(), result(g))
    out = await BudgetTreeService(sess).create_node(
        BudgetNodeCreate(key="VS", name="VS", decisionTeamId=g)
    )
    assert out.decision_team_id == g
    assert (out.effective_decision_team_id, out.decision_team_source_id) == (g, out.id)
    assert out.model_dump(by_alias=True)["decisionTeamSourceId"] == out.id, "(spec 003703)"


async def test_create_node_refuses_an_unknown_team() -> None:
    sess = fake_session(result(), result(), result())
    with pytest.raises(ValidationProblem) as err:
        await BudgetTreeService(sess).create_node(
            BudgetNodeCreate(key="VS", name="VS", decisionTeamId=uuid.uuid4())
        )
    assert err.value.code == "decision_team_invalid"


async def test_create_child_inherits_in_the_response() -> None:
    """A child shows the inherited decision Team in the response.

    The fake session serves the parent, the sibling check, the check of the path key,
    then the ancestors of the parent.
    """
    g = uuid.uuid4()
    parent = _budget(path_key="VS", key="VS")
    sess = fake_session(
        result(parent), result(), result(), result("VS"), result((parent.id, None, g))
    )
    out = await BudgetTreeService(sess).create_node(
        BudgetNodeCreate(key="8", name="Ressort", parentId=parent.id)
    )
    assert out.decision_team_id is None
    assert (out.effective_decision_team_id, out.decision_team_source_id) == (
        g,
        parent.id,
    )


async def test_update_node_sets_and_clears_the_team() -> None:
    """An update sets the decision Team, and null clears it.

    A cleared top-level node has no effective value. The fake session serves the node
    and the Team lookup.
    """
    g = uuid.uuid4()
    node = _budget(path_key="VS", key="VS")
    sess = fake_session(result(node), result(g))
    out = await BudgetTreeService(sess).update_node(node.id, BudgetNodeUpdate(decisionTeamId=g))
    assert node.decision_team_id == g
    assert out.effective_decision_team_id == g
    sess = fake_session(result(node))
    out = await BudgetTreeService(sess).update_node(node.id, BudgetNodeUpdate(decisionTeamId=None))
    assert node.decision_team_id is None
    assert (out.effective_decision_team_id, out.decision_team_source_id) == (None, None)


def _app_in(state_id: uuid.UUID | None) -> Any:
    return SimpleNamespace(
        id=uuid.uuid4(),
        current_state_id=state_id,
        budget_id=None,
        fiscal_year_id=None,
        vote_team_id=uuid.uuid4(),
    )


async def test_assign_budget_refused_in_a_budget_vote_state() -> None:
    """The assignment is refused while the vote Team comes from the cost center.

    The State lookup goes through ``get``.
    """
    state = State(kind="vote", config={"teamSource": "budget"})
    app = _app_in(uuid.uuid4())
    sess = fake_session(result(app))
    sess._gets = [state]
    with pytest.raises(ConflictError) as err:
        await BudgetTreeService(sess).assign_budget(app.id, AssignBudgetRequest(budgetId=None))
    assert err.value.code == "budget_locked_by_vote"


async def test_assign_budget_allowed_in_a_fixed_vote_state() -> None:
    state = State(kind="vote", config={"teamId": str(uuid.uuid4())})
    app = _app_in(uuid.uuid4())
    sess = fake_session(result(app))
    sess._gets = [state]
    out = await BudgetTreeService(sess).assign_budget(app.id, AssignBudgetRequest(budgetId=None))
    assert out.budget_id is None
