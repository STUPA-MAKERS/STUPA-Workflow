"""Flow variant B in the pure guard evaluator: the new guards, actions and recipients."""

from __future__ import annotations

from typing import Any

import pytest

from app.shared.guards import (
    GUARD_ACTOR_OPERATORS,
    GuardContext,
    GuardError,
    budget_ids_of_action,
    eval_guard,
    validate_action,
    validate_guard,
)


def test_is_in_vote_team_needs_a_member_of_the_snapshot() -> None:
    """Require a member of the snapshot.

    Without a vote Team nobody is a member, so the guard fails closed.
    """
    member = GuardContext(vote_team_id="g-1", actor_member_teams=frozenset({"g-1"}))
    other = GuardContext(vote_team_id="g-1", actor_member_teams=frozenset({"g-2"}))
    no_vote = GuardContext(vote_team_id=None, actor_member_teams=frozenset({"g-1"}))
    assert eval_guard({"isInVoteTeam": True}, member) is True
    assert eval_guard({"isInVoteTeam": True}, other) is False
    assert eval_guard({"isInVoteTeam": True}, no_vote) is False
    assert eval_guard({"isInVoteTeam": False}, other) is True


def test_is_in_vote_team_is_an_actor_gate() -> None:
    assert "isInVoteTeam" in GUARD_ACTOR_OPERATORS
    validate_guard({"isInVoteTeam": True})
    with pytest.raises(GuardError, match="manual"):
        validate_guard({"isInVoteTeam": True}, allow_actor_ops=False)
    with pytest.raises(GuardError, match="boolean"):
        validate_guard({"isInVoteTeam": "g-1"})


def test_budget_has_decision_team_is_a_condition() -> None:
    yes = GuardContext(budget_has_decision_team=True)
    no = GuardContext()
    assert eval_guard({"budgetHasDecisionTeam": True}, yes) is True
    assert eval_guard({"budgetHasDecisionTeam": True}, no) is False
    assert eval_guard({"budgetHasDecisionTeam": False}, no) is True
    validate_guard({"budgetHasDecisionTeam": False}, allow_actor_ops=False)
    with pytest.raises(GuardError, match="boolean"):
        validate_guard({"budgetHasDecisionTeam": "yes"})


def test_add_to_next_session_team_is_optional() -> None:
    validate_action({"type": "addToNextSession"})
    validate_action({"type": "addToNextSession", "teamId": "g-1"})
    with pytest.raises(GuardError, match="non-empty"):
        validate_action({"type": "addToNextSession", "teamId": ""})
    with pytest.raises(GuardError, match="non-empty"):
        validate_action({"type": "addToNextSession", "teamId": 3})


def test_assign_from_applicant_team_parent_is_optional() -> None:
    validate_action({"type": "assignBudgetFromApplicantTeam"})
    validate_action({"type": "assignBudgetFromApplicantTeam", "parentId": "b-1"})
    with pytest.raises(GuardError, match="parentId"):
        validate_action({"type": "assignBudgetFromApplicantTeam", "parentId": ""})


@pytest.mark.parametrize(
    ("action", "match"),
    [
        ({"type": "assignBudgetFromMap", "map": {"a": "b-1"}}, "field"),
        ({"type": "assignBudgetFromMap", "field": "", "map": {"a": "b-1"}}, "field"),
        ({"type": "assignBudgetFromMap", "field": "f"}, "map"),
        ({"type": "assignBudgetFromMap", "field": "f", "map": {}}, "map"),
        ({"type": "assignBudgetFromMap", "field": "f", "map": ["b-1"]}, "map"),
        ({"type": "assignBudgetFromMap", "field": "f", "map": {"": "b-1"}}, "map"),
        ({"type": "assignBudgetFromMap", "field": "f", "map": {"a": ""}}, "map"),
        ({"type": "assignBudgetFromMap", "field": "f", "map": {"a": 1}}, "map"),
    ],
)
def test_assign_from_map_shape(action: dict[str, Any], match: str) -> None:
    with pytest.raises(GuardError, match=match):
        validate_action(action)


def test_assign_from_map_valid() -> None:
    validate_action({"type": "assignBudgetFromMap", "field": "f", "map": {"a": "b-1"}})


def test_new_recipient_kinds_take_no_ref() -> None:
    validate_action(
        {"type": "notify", "recipients": [{"kind": "voteTeam"}, {"kind": "budgetTeam"}]}
    )
    for kind in ("voteTeam", "budgetTeam", "applicant"):
        with pytest.raises(GuardError, match="must not have 'ref'"):
            validate_action({"type": "notify", "recipients": [{"kind": kind, "ref": "x"}]})


def test_budget_ids_of_action() -> None:
    assert budget_ids_of_action(
        {"type": "assignBudgetFromMap", "field": "f", "map": {"a": "b-1", "c": "b-2"}}
    ) == ["b-1", "b-2"]
    assert budget_ids_of_action({"type": "assignBudgetFromMap", "map": "nope"}) == []
    assert budget_ids_of_action({"type": "assignBudgetFromApplicantTeam", "parentId": "b-3"}) == [
        "b-3"
    ]
    assert budget_ids_of_action({"type": "assignBudgetFromApplicantTeam"}) == []
    assert budget_ids_of_action({"type": "assignBudget", "budgetId": "b-4"}) == []
