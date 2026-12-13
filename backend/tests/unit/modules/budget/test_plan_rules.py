"""Pure rules of the Haushaltsplan: states, balance, raised parents, allocations."""

from __future__ import annotations

import uuid
from decimal import Decimal

import pytest

from app.modules.budget import plan_rules

D = Decimal
TOP, INC, EXP, EXP_A, EXP_B, EXP_A1 = (uuid.uuid4() for _ in range(6))
PARENT_OF: dict[uuid.UUID, uuid.UUID | None] = {
    TOP: None,
    INC: TOP,
    EXP: TOP,
    EXP_A: EXP,
    EXP_B: EXP,
    EXP_A1: EXP_A,
}


_OPEN = {"name": "Beschluss", "gremiumId": None, "passedAt": None}
_DONE = {"name": "Beschluss", "gremiumId": None, "passedAt": "2026-11-12T10:00:00+00:00"}


def test_next_step() -> None:
    assert plan_rules.next_step([]) is None
    assert plan_rules.next_step([_DONE, _OPEN, _OPEN]) == 1
    assert plan_rules.next_step([_DONE]) is None


@pytest.mark.parametrize(
    ("state", "steps", "allowed"),
    [
        ("draft", [], True),
        ("draft", [_OPEN], False),
        ("in_progress", [_DONE], True),
        ("in_progress", [_DONE, _OPEN], False),
        ("in_force", [], False),
        ("replaced", [_DONE], False),
    ],
)
def test_can_enter_force(state: str, steps: list[dict[str, object]], allowed: bool) -> None:
    """(spec 000792): into force after the last step, or from draft without steps."""
    assert plan_rules.can_enter_force(state, steps) is allowed


def test_can_return_to_draft() -> None:
    """(spec 000792): only a version that passes its steps moves back to draft."""
    assert [plan_rules.can_return_to_draft(s) for s in ("in_progress", "draft", "in_force")] == [
        True,
        False,
        False,
    ]


def test_step_snapshot_and_pass() -> None:
    """A version keeps the steps of its budget and the time of each one.

    Rule: (spec 000824).
    """
    gremium = uuid.uuid4()
    steps = plan_rules.step_snapshot([("Beschluss", gremium), ("Genehmigung", None)])
    assert steps == [
        {"name": "Beschluss", "gremiumId": str(gremium), "passedAt": None},
        {"name": "Genehmigung", "gremiumId": None, "passedAt": None},
    ]
    passed = plan_rules.with_step_passed(steps, 0, "2026-11-12T10:00:00+00:00")
    assert [s["passedAt"] for s in passed] == ["2026-11-12T10:00:00+00:00", None]
    assert steps[0]["passedAt"] is None


def test_step_vote() -> None:
    """A step keeps its vote, and only the vote of the next step decides.

    Rule: (spec 000838).
    """
    steps = plan_rules.step_snapshot([("Beschluss", uuid.uuid4()), ("Genehmigung", None)])
    voted = plan_rules.with_step_vote(steps, 0, "v1")
    assert [s.get("voteId") for s in voted] == ["v1", None]
    assert "voteId" not in steps[0]
    assert plan_rules.vote_decides_next(voted, "v1")
    assert not plan_rules.vote_decides_next(voted, "v2")
    passed = plan_rules.with_step_passed(voted, 0, "2026-11-12T10:00:00+00:00")
    assert passed[0]["voteId"] == "v1"
    assert not plan_rules.vote_decides_next(passed, "v1")
    assert not plan_rules.vote_decides_next([], "v1")


def test_step_request_and_title() -> None:
    """A version waits for the Gremium of its next step after the request.

    Rule: (spec 000838).
    """
    gremium = uuid.uuid4()
    steps = plan_rules.step_snapshot([("Vorberatung", None), ("Beschluss", gremium)])
    assert plan_rules.waiting_gremium("in_progress", steps) is None
    first = plan_rules.with_step_requested(steps, 0, "2026-11-13T10:00:00+00:00")
    assert plan_rules.waiting_gremium("in_progress", first) is None
    assert "requestedAt" not in steps[0]
    passed = plan_rules.with_step_passed(steps, 0, "2026-11-13T10:00:00+00:00")
    asked = plan_rules.with_step_requested(passed, 1, "2026-11-13T11:00:00+00:00")
    assert plan_rules.waiting_gremium("in_progress", passed) is None
    assert plan_rules.waiting_gremium("in_progress", asked) == str(gremium)
    assert plan_rules.waiting_gremium("draft", asked) is None
    assert plan_rules.waiting_gremium("in_force", asked) is None
    done = plan_rules.with_step_passed(asked, 1, "2026-11-13T12:00:00+00:00")
    assert plan_rules.waiting_gremium("in_progress", done) is None
    assert (
        plan_rules.step_title("VS-Mittel", "2026", 0, "Beschluss")
        == "Haushaltsplan VS-Mittel 2026: Beschluss"
    )
    assert (
        plan_rules.step_title("VS-Mittel", "2026", 2, "Beschluss")
        == "Haushaltsplan VS-Mittel 2026, 2. Nachtrag: Beschluss"
    )


def test_version_name() -> None:
    """(spec 000852): the first version is named Haushaltsplan."""
    assert plan_rules.version_name(0) == "Haushaltsplan"
    assert plan_rules.version_name(2) == "2. Nachtrag"


def test_side_sums_and_balance() -> None:
    """(spec 000795): the income Ansätze equal the expense Ansätze."""
    lines = [("income", D(100)), ("expense", D(60)), ("expense", D(40)), (None, D(7))]
    assert plan_rules.side_sums(lines) == (D(100), D(100))
    assert plan_rules.is_balanced(lines)
    assert not plan_rules.is_balanced([("income", D(1))])
    assert plan_rules.is_balanced([])


def test_summed_amounts_give_each_parent_the_sum_of_its_children() -> None:
    """(spec 000794): a parent holds the sum of its children on every level."""
    amounts = {EXP: D(40), EXP_A: D(30), EXP_B: D(10), EXP_A1: D(50)}
    assert plan_rules.summed_amounts(PARENT_OF, amounts) == {
        EXP: D(60),
        EXP_A: D(50),
        EXP_B: D(10),
        EXP_A1: D(50),
    }
    lower = {EXP: D(100), EXP_A: D(80), EXP_B: D(10), EXP_A1: D(5)}
    assert plan_rules.summed_amounts(PARENT_OF, lower)[EXP] == D(15)


def test_summed_amounts_keep_a_cost_centre_without_a_child_line() -> None:
    """A parent whose children have no line keeps the Ansatz a person typed."""
    amounts = {EXP: D(70), EXP_A: D(50)}
    assert plan_rules.summed_amounts(PARENT_OF, amounts) == {EXP: D(50), EXP_A: D(50)}
    assert plan_rules.summed_amounts(PARENT_OF, {EXP_A: D(50)}) == {EXP_A: D(50)}
    assert plan_rules.summed_amounts(PARENT_OF, {}) == {}


def test_allocations_from_lines() -> None:
    """(spec 000797): expense Ansätze become allocations, income and missing lines 0."""
    nodes = [
        (TOP, None, None),
        (INC, TOP, "income"),
        (EXP, TOP, "expense"),
        (EXP_A, EXP, "expense"),
        (EXP_B, EXP, "expense"),
    ]
    amounts = {INC: D(70), EXP: D(70), EXP_A: D(50)}
    assert plan_rules.allocations_from_lines(nodes, amounts, TOP) == {
        INC: D(0),
        EXP: D(70),
        EXP_A: D(50),
        EXP_B: D(0),
        TOP: D(70),
    }


def test_with_plan_fields() -> None:
    """Each node of the forest gets its switch and the years that plan it.

    Rule: (spec 000818).
    """
    forest = [{"id": 1, "children": [{"id": 2, "children": []}]}]
    out = plan_rules.with_plan_fields(forest, {1: True}, {1: ["fy"], 2: ["fy"]})
    assert out == [
        {
            "id": 1,
            "plan_enabled": True,
            "plan_coverable_default": False,
            "planned_in": ("fy",),
            "income_in": (),
            "children": [
                {
                    "id": 2,
                    "plan_enabled": False,
                    "plan_coverable_default": False,
                    "planned_in": ("fy",),
                    "income_in": (),
                    "children": [],
                }
            ],
        }
    ]
    marked = plan_rules.with_plan_fields(forest, {}, {}, {1: True})
    assert marked[0]["plan_coverable_default"] is True
    assert marked[0]["children"][0]["plan_coverable_default"] is False
    income = plan_rules.with_plan_fields(forest, {}, {}, None, {2: ["fy"]})
    assert income[0]["income_in"] == ()
    assert income[0]["children"][0]["income_in"] == ("fy",)


def test_income_nodes_are_the_nodes_below_an_income_titel() -> None:
    """A Kostenstelle is income at or below an income Titel, never beside it.

    Rule: (spec 001030).
    """
    paths = {1: "VS", 2: "VS-1", 3: "VS-1-A", 4: "VS-10", 5: "VS-2", 6: "QS-1"}
    below = {n for n, p in paths.items() if plan_rules.is_below_path(p, ("VS-1",))}
    assert below == {2, 3}
    assert not plan_rules.is_below_path("VS-1", ())


@pytest.mark.parametrize(
    ("default", "side", "new", "to_expense", "starts"),
    [
        (True, "expense", True, False, True),
        (True, "expense", False, True, True),
        (True, "expense", False, False, False),
        (True, "income", True, False, False),
        (True, None, True, False, False),
        (False, "expense", True, True, False),
    ],
)
def test_starts_coverable(
    default: bool, side: str | None, new: bool, to_expense: bool, starts: bool
) -> None:
    """(spec 000874): the setting applies when a line becomes an expense line."""
    assert plan_rules.starts_coverable(default, side, new=new, to_expense=to_expense) is starts


def test_first_child_of() -> None:
    top, parent, a, b = (uuid.uuid4() for _ in range(4))
    parent_of = {top: None, parent: top, a: parent, b: parent}
    assert plan_rules.first_child_of(a, parent_of, [parent]) == parent
    assert plan_rules.first_child_of(a, parent_of, [parent, b]) is None
    assert plan_rules.first_child_of(a, parent_of, [parent, a]) is None
    assert plan_rules.first_child_of(a, parent_of, []) is None
    assert plan_rules.first_child_of(top, parent_of, []) is None


def test_is_plain_draft() -> None:
    """Only a plan with nothing but its first version in draft goes with the switch.

    Rule: (spec 000814).
    """
    assert plan_rules.is_plain_draft([(0, "draft")])
    assert not plan_rules.is_plain_draft([(0, "in_force")])
    assert not plan_rules.is_plain_draft([(0, "in_progress")])
    assert not plan_rules.is_plain_draft([(0, "replaced"), (1, "draft")])
    assert not plan_rules.is_plain_draft([])


def test_the_side_of_a_node_is_the_side_of_its_titel() -> None:
    """(spec 000853): a line below a Titel has the side of the Titel."""
    sides = {INC: "income", EXP: "expense"}
    assert plan_rules.titel_of(PARENT_OF, TOP, EXP_A1) == EXP
    assert plan_rules.titel_of(PARENT_OF, TOP, INC) == INC
    assert plan_rules.titel_of(PARENT_OF, TOP, TOP) is None
    assert plan_rules.titel_of(PARENT_OF, TOP, uuid.uuid4()) is None
    assert plan_rules.side_of(PARENT_OF, TOP, sides, EXP_A1) == "expense"
    assert plan_rules.side_of(PARENT_OF, TOP, sides, TOP) is None
    assert plan_rules.side_of(PARENT_OF, TOP, {INC: "income"}, EXP_B) is None
    assert plan_rules.sides_of(PARENT_OF, TOP, {INC: "income"}) == {
        TOP: None,
        INC: "income",
        EXP: None,
        EXP_A: None,
        EXP_B: None,
        EXP_A1: None,
    }


def test_steps_by_hand() -> None:
    """(spec 000855): the steps before the state are passed, the others open."""
    voted = {**_DONE, "voteId": "v1"}
    waiting = {**_OPEN, "voteId": "v2"}
    out = plan_rules.steps_by_hand([voted, waiting, waiting], 2, "now")
    assert out == [
        voted,
        {**_OPEN, "voteId": "v2", "passedAt": "now", "byHand": True},
        _OPEN,
    ]
    assert plan_rules.steps_by_hand([voted, _DONE], 0, "now") == [_OPEN, _OPEN]
    assert plan_rules.steps_by_hand([], 0, "now") == []


@pytest.mark.parametrize(
    ("state", "step", "count", "passed"),
    [
        ("draft", None, 3, 0),
        ("draft", 0, 3, None),
        ("in_force", None, 3, 3),
        ("in_force", None, 0, 0),
        ("in_force", 2, 3, None),
        ("in_progress", 0, 3, 0),
        ("in_progress", 2, 3, 2),
        ("in_progress", 3, 3, None),
        ("in_progress", None, 3, None),
        ("in_progress", 0, 0, None),
    ],
)
def test_manual_passed(
    state: plan_rules.ManualState, step: int | None, count: int, passed: int | None
) -> None:
    """(spec 000855): a state by hand names a step only for `in_progress`."""
    assert plan_rules.manual_passed(state, step, count) == passed


def test_allocation_changes() -> None:
    """Only an allocation that differs from its Ansatz is a change, with before and after.

    Rule: (spec 000803).
    """
    a, b, c = (uuid.uuid4() for _ in range(3))
    D = Decimal
    assert plan_rules.allocation_changes({a: D(5), b: D(1)}, {a: D(5), b: D(2), c: D(0)}) == {
        b: (D(1), D(2))
    }


def test_draft_paths_follow_the_new_key_of_a_parent() -> None:
    """A new key of a Kostenstelle changes its path key and each path key below it.

    Rule: (spec 000877).
    """
    top, titel, child, other = (uuid.uuid4() for _ in range(4))
    parent_of = {top: None, titel: top, child: titel, other: top}
    key_of = {top: "VS", titel: "8", child: "1", other: "1"}
    assert plan_rules.draft_paths(top, "VS", parent_of, key_of, {}) == {
        titel: "VS-8",
        child: "VS-81",
        other: "VS-1",
    }
    assert plan_rules.draft_paths(top, "VS", parent_of, key_of, {titel: "9", child: None}) == {
        titel: "VS-9",
        child: "VS-91",
        other: "VS-1",
    }


def test_a_key_is_taken_by_a_sibling_now_or_in_the_draft() -> None:
    """A sibling blocks a key that it has or that it takes in the draft.

    Rule: (spec 000877).
    """
    top, a, b, below = (uuid.uuid4() for _ in range(4))
    parent_of = {top: None, a: top, b: top, below: a}
    key_of = {top: "VS", a: "1", b: "2", below: "3"}
    assert plan_rules.key_taken(a, "2", parent_of, key_of, {})
    assert plan_rules.key_taken(a, "5", parent_of, key_of, {b: "5"})
    assert not plan_rules.key_taken(a, "3", parent_of, key_of, {})
    assert not plan_rules.key_taken(a, "1", parent_of, key_of, {a: "9"})


def test_a_draft_must_not_give_two_cost_centres_one_path_key() -> None:
    """A path key counts as taken when another Kostenstelle has it now or in the draft.

    Rule: (spec 000878).
    """
    one, two = uuid.uuid4(), uuid.uuid4()
    now = {one: "VS-81", two: "VS-9"}
    assert not plan_rules.path_key_clash(now, now)
    assert not plan_rules.path_key_clash({one: "VS-82", two: "VS-9"}, now)
    assert plan_rules.path_key_clash({one: "VS-9", two: "VS-91"}, now)
    assert plan_rules.path_key_clash({one: "VS-7", two: "VS-7"}, now)


def test_a_predecessor_takes_its_line_of_the_year_before_from_its_own_cost_center() -> None:
    """A line of the year before compares with one line only.

    Rule: (spec 001040).
    """
    a, b, c = uuid.uuid4(), uuid.uuid4(), uuid.uuid4()
    assert plan_rules.compared_with([(a, None), (b, a), (c, None)]) == {a: None, b: a, c: c}


def test_the_step_of_a_deleted_vote_opens_again() -> None:
    """Rule: (spec 003145)."""
    voted = {**_DONE, "voteId": "v1", "requestedAt": "2026-11-11T10:00:00+00:00"}
    steps = [voted, _OPEN]
    assert plan_rules.passed_step_of_vote(steps, "v1") == 0
    assert plan_rules.passed_step_of_vote(steps, "v2") is None
    assert plan_rules.is_last_passed(steps, 0) is True
    assert plan_rules.is_last_passed([voted, _DONE], 0) is False
    reopened = plan_rules.with_step_reopened(steps, 0)
    assert reopened[0] == {
        "name": "Beschluss",
        "gremiumId": None,
        "passedAt": None,
        "requestedAt": "2026-11-11T10:00:00+00:00",
    }
    assert reopened[1] == _OPEN
