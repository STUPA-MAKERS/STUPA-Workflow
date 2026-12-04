"""Pure rules of the Haushaltsplan: states, balance, line sums and allocations.

No function here touches the database. The ops class `tree.plans.PlanOps` reads the
rows, asks these functions and writes the result.
"""

from __future__ import annotations

from collections.abc import Iterable, Mapping, Sequence
from decimal import Decimal
from functools import reduce
from typing import Any, Literal, assert_never
from uuid import UUID

from app.modules.budget.tree_rules import _SEP, compose_tree_path, path_key_of

PlanState = Literal["draft", "in_progress", "in_force", "replaced"]
#: The states a person can ask for. The platform sets the other two: `in_progress`
#: with the first passed step, `replaced` when a later version comes into force.
PlanTarget = Literal["draft", "in_force"]
#: The states that a person with `budget.plan.set_state` sets by hand.
ManualState = Literal["draft", "in_progress", "in_force"]
Side = Literal["income", "expense"]

_ZERO = Decimal(0)

#: The largest value of ``Numeric(12, 2)``: a larger Ansatz gives 422, not a 500 from
#: the database.
MAX_AMOUNT = Decimal("9999999999.99")

#: The states before ``in_force``. A plan has at most one version in them.
OPEN_STATES: tuple[str, ...] = ("draft", "in_progress")

#: The largest number of steps of one budget.
MAX_STEPS = 10


def next_step(steps: Sequence[Mapping[str, Any]]) -> int | None:
    """Return the index of the first step that is not passed, or `None`."""
    return next((i for i, step in enumerate(steps) if step.get("passedAt") is None), None)


def can_enter_force(state: str, steps: Sequence[Mapping[str, Any]]) -> bool:
    """Say if a version can come into force.

    A draft comes into force when its budget has no steps: `steps` then holds the
    steps of the budget. A version in progress comes into force after its last step.
    """
    return (state == "draft" and not steps) or (state == "in_progress" and next_step(steps) is None)


def can_return_to_draft(state: str) -> bool:
    """Say if a version can move back to draft: only one that passes its steps."""
    return state == "in_progress"


def step_snapshot(steps: Sequence[tuple[str, UUID | None]]) -> list[dict[str, Any]]:
    """Return the steps of a budget as the record a version keeps, none passed."""
    return [
        {"name": name, "gremiumId": str(gremium_id) if gremium_id else None, "passedAt": None}
        for name, gremium_id in steps
    ]


def with_step_passed(
    steps: Sequence[Mapping[str, Any]], index: int, passed_at: str
) -> list[dict[str, Any]]:
    """Return `steps` with the step at `index` passed at `passed_at`."""
    return [
        {**step, "passedAt": passed_at} if i == index else dict(step)
        for i, step in enumerate(steps)
    ]


def with_step_requested(
    steps: Sequence[Mapping[str, Any]], index: int, requested_at: str
) -> list[dict[str, Any]]:
    """Return `steps` with the decision of the step at `index` asked for at `requested_at`."""
    return [
        {**step, "requestedAt": requested_at} if i == index else dict(step)
        for i, step in enumerate(steps)
    ]


def waiting_gremium(state: str, steps: Sequence[Mapping[str, Any]]) -> str | None:
    """Return the id of the Gremium that a version waits for, or `None`.

    A version waits when it is in progress and the decision of its next step was asked
    for. A meeting of that Gremium then takes the plan as an agenda item.
    """
    index = next_step(steps) if state == "in_progress" else None
    step = steps[index] if index is not None else {}
    return step.get("gremiumId") if step.get("requestedAt") else None


def with_step_vote(
    steps: Sequence[Mapping[str, Any]], index: int, vote_id: str
) -> list[dict[str, Any]]:
    """Return `steps` with the vote of the step at `index`."""
    return [
        {**step, "voteId": vote_id} if i == index else dict(step) for i, step in enumerate(steps)
    ]


def vote_decides_next(steps: Sequence[Mapping[str, Any]], vote_id: str) -> bool:
    """Say if `vote_id` is the vote of the next step that is not passed."""
    index = next_step(steps)
    return index is not None and steps[index].get("voteId") == vote_id


def passed_step_of_vote(steps: Sequence[Mapping[str, Any]], vote_id: str) -> int | None:
    """Return the index of the passed step that `vote_id` decided, or `None`."""
    return next(
        (
            i
            for i, step in enumerate(steps)
            if step.get("voteId") == vote_id and step.get("passedAt") is not None
        ),
        None,
    )


def is_last_passed(steps: Sequence[Mapping[str, Any]], index: int) -> bool:
    """Say if the step at `index` is the last passed step: no step after it passed."""
    return all(step.get("passedAt") is None for step in steps[index + 1 :])


def with_step_reopened(steps: Sequence[Mapping[str, Any]], index: int) -> list[dict[str, Any]]:
    """Return `steps` with the step at `index` open again and without its vote.

    The step keeps `requestedAt`, so it waits for its Gremium again (`waiting_gremium`).
    """
    return [
        {k: v for k, v in step.items() if k != "voteId"} | {"passedAt": None}
        if i == index
        else dict(step)
        for i, step in enumerate(steps)
    ]


#: The step name of an agenda item that reads a draft, without a decision.
READING = "Lesung"


def step_title(budget: str, year: str, number: int, step: str) -> str:
    """Return the title of the agenda item of a step, such as `Haushaltsplan VS 2026: ...`.

    The first version is the Haushaltsplan itself, so only a Nachtrag is named.
    """
    version = "" if number == 0 else f", {version_name(number)}"
    return f"Haushaltsplan {budget} {year}{version}: {step}"


def version_name(number: int) -> str:
    """Name a version for a message: the Haushaltsplan, or the Nachtrag with its number."""
    return "Haushaltsplan" if number == 0 else f"{number}. Nachtrag"


def side_sums(lines: Sequence[tuple[str | None, Decimal]]) -> tuple[Decimal, Decimal]:
    """Sum the Ansätze of `(side, amount)` rows as `(income, expense)`.

    The caller passes the direct children of the top-level cost center. A row
    without a side counts on neither side.
    """
    return (
        sum((amount for side, amount in lines if side == "income"), _ZERO),
        sum((amount for side, amount in lines if side == "expense"), _ZERO),
    )


def is_balanced(lines: Sequence[tuple[str | None, Decimal]]) -> bool:
    """Say if the income Ansätze equal the expense Ansätze."""
    income, expense = side_sums(lines)
    return income == expense


def ancestors_below(
    node_id: UUID, parent_of: Mapping[UUID, UUID | None], top_id: UUID
) -> tuple[UUID, ...]:
    """Return the ancestors of `node_id` below `top_id`, nearest first.

    The top level has no plan line, so the walk stops below it.
    """
    parent = parent_of.get(node_id)
    if parent is None or parent == top_id:
        return ()
    return (parent, *ancestors_below(parent, parent_of, top_id))


def summed_amounts(
    parent_of: Mapping[UUID, UUID | None],
    amounts: Mapping[UUID, Decimal],
) -> dict[UUID, Decimal]:
    """Return the Ansatz of each line when every parent holds the sum of its children.

    `amounts` holds the Ansatz of each cost center with a line. A cost center with a
    child that has a line gets the sum of the Ansätze of those children, on every
    level, so a parent can stand neither above nor below its children. A cost center
    without such a child keeps the Ansatz a person typed.
    """
    below = {
        parent: tuple(n for n, above in parent_of.items() if above == parent and n in amounts)
        for parent in amounts
    }

    def total(node: UUID) -> Decimal:
        children = below[node]
        return sum((total(child) for child in children), _ZERO) if children else amounts[node]

    return {node: total(node) for node in amounts}


def is_plain_draft(versions: Sequence[tuple[int, str]]) -> bool:
    """Say if a plan holds nothing but its first version in draft.

    `versions` holds `(number, state)` of each version. Such a plan has no decision, so
    the plan switch can go off and take it along.
    """
    return len(versions) == 1 and all(
        number == 0 and state == "draft" for number, state in versions
    )


def steps_by_hand(
    steps: Sequence[Mapping[str, Any]], passed: int, now: str
) -> list[dict[str, Any]]:
    """Return `steps` with the first `passed` steps passed and the others open.

    A step that was passed before keeps its time and its vote. A step that this call
    passes gets `now` and the mark `byHand`. A step after them loses its time and its
    vote, because the version waits for it again.
    """
    return [
        (
            dict(step)
            if step.get("passedAt") is not None
            else {**step, "passedAt": now, "byHand": True}
        )
        if i < passed
        else {"name": step["name"], "gremiumId": step.get("gremiumId"), "passedAt": None}
        for i, step in enumerate(steps)
    ]


def manual_passed(state: ManualState, step: int | None, count: int) -> int | None:
    """Return how many steps a state set by hand passes, or `None` for a wrong request.

    `in_progress` names the step that the version waits for, by its place from 0, so
    the steps before it are passed. `draft` passes none and `in_force` all of them, and
    both take no step.
    """
    match state:
        case "draft":
            return 0 if step is None else None
        case "in_force":
            return count if step is None else None
        case "in_progress":
            return step if step is not None and 0 <= step < count else None
        case _:  # pragma: no cover
            assert_never(state)


def first_child_of(
    node_id: UUID, parent_of: Mapping[UUID, UUID | None], with_line: Sequence[UUID]
) -> UUID | None:
    """Return the parent whose first child line `node_id` gets, or `None`.

    A cost center gets the first child line of its parent when the parent has a line
    and neither the cost center nor one of its siblings has one. The parent then stops
    to hold an Ansatz of its own, so the line of the child takes that Ansatz over.
    """
    parent = parent_of.get(node_id)
    taken = any(n in with_line for n, above in parent_of.items() if above == parent)
    return parent if parent is not None and parent in with_line and not taken else None


def allocation_changes(
    current: Mapping[UUID, Decimal], target: Mapping[UUID, Decimal]
) -> dict[UUID, tuple[Decimal, Decimal]]:
    """Return `(before, after)` for each cost center whose allocation the plan changes."""
    return {
        node: (current.get(node, _ZERO), after)
        for node, after in target.items()
        if current.get(node, _ZERO) != after
    }


def titel_of(parent_of: Mapping[UUID, UUID | None], top_id: UUID, node_id: UUID) -> UUID | None:
    """Return the Titel of a node: the direct child of the top-level node at or above it.

    The top-level node and a node of a different tree have no Titel.
    """
    parent = parent_of.get(node_id)
    if node_id == top_id or parent is None:
        return None
    return node_id if parent == top_id else titel_of(parent_of, top_id, parent)


def side_of(
    parent_of: Mapping[UUID, UUID | None],
    top_id: UUID,
    sides: Mapping[UUID, str | None],
    node_id: UUID,
) -> str | None:
    """Return the side of a node in a version, or `None` when its Titel has none.

    `sides` holds the side of the line of each Titel. A node below takes the side of
    the Titel above it.
    """
    titel = titel_of(parent_of, top_id, node_id)
    return sides.get(titel) if titel is not None else None


def sides_of(
    parent_of: Mapping[UUID, UUID | None], top_id: UUID, sides: Mapping[UUID, str | None]
) -> dict[UUID, str | None]:
    """Return the side of each node of a tree in a version (`side_of`)."""
    return {node: side_of(parent_of, top_id, sides, node) for node in parent_of}


def is_below_path(path: str, titel_paths: Iterable[str]) -> bool:
    """Tell if a tree path is one of `titel_paths` or lies below one of them.

    The side of a Kostenstelle is the side of its Titel (spec 000853), so a Kostenstelle is
    income in a version when its path lies at or below the path of an income Titel
    (spec 001030). A path segment is alphanumeric, so the separator ends a prefix exactly.
    """
    return any(path == titel or path.startswith(titel + _SEP) for titel in titel_paths)


def allocations_from_lines(
    nodes: Sequence[tuple[UUID, UUID | None, str | None]],
    amounts: Mapping[UUID, Decimal],
    top_id: UUID,
) -> dict[UUID, Decimal]:
    """Return the allocation of each cost center of a plan that comes into force.

    `nodes` holds `(id, parent_id, side)` of the top-level node and of every node
    below it. An expense node gets its Ansatz. An income node and a node without a
    line get 0, because an allocation is money to spend. The top-level node gets the
    sum of the expense Ansätze of its direct children.
    """
    below = {
        node: (amounts.get(node, _ZERO) if side == "expense" else _ZERO)
        for node, _parent, side in nodes
        if node != top_id
    }
    top_sum = sum(
        (below[node] for node, parent, _side in nodes if parent == top_id),
        _ZERO,
    )
    return {**below, top_id: top_sum}


def with_plan_fields(
    forest: Sequence[dict[str, Any]],
    enabled_of: Mapping[object, bool],
    planned_in: Mapping[object, Sequence[object]],
    coverable_of: Mapping[object, bool] | None = None,
    income_in: Mapping[object, Sequence[object]] | None = None,
) -> list[dict[str, Any]]:
    """Add `plan_enabled`, `plan_coverable_default`, `planned_in` and `income_in`.

    `planned_in` holds, for a top-level node, the fiscal years with a version in
    force, and for a node below it the fiscal years whose version in force has a line
    for the node. `income_in` holds the fiscal years whose version in force puts the
    node on the income side (spec 001030).
    """
    return [
        {
            **node,
            "plan_enabled": enabled_of.get(node["id"], False),
            "plan_coverable_default": (coverable_of or {}).get(node["id"], False),
            "planned_in": tuple(planned_in.get(node["id"], ())),
            "income_in": tuple((income_in or {}).get(node["id"], ())),
            "children": with_plan_fields(
                node["children"], enabled_of, planned_in, coverable_of, income_in
            ),
        }
        for node in forest
    ]


def starts_coverable(default: bool, side: str | None, *, new: bool, to_expense: bool) -> bool:
    """Say if a line gets the Vermerk "deckungsfähig" from the setting of its budget.

    The setting applies at the moment a line becomes an expense line: a new line below
    an expense Titel, or a line of a Titel that gets the side expense. It changes no
    line at any other time, so a person can take the Vermerk off one line.
    """
    return default and side == "expense" and (new or to_expense)


def draft_paths(
    top_id: UUID,
    top_path: str,
    parent_of: Mapping[UUID, UUID | None],
    key_of: Mapping[UUID, str],
    draft_key_of: Mapping[UUID, str | None],
) -> dict[UUID, str]:
    """Return the path key of each cost center below the top level as a draft sets it.

    A cost center takes the key of its draft line when the line names one, else its
    own key. A new key of a parent changes the path key of each cost center below it.
    """

    def path(node: UUID) -> str:
        parent = parent_of[node]
        above = top_path if parent is None or parent == top_id else path(parent)
        return compose_tree_path(above, draft_key_of.get(node) or key_of[node])

    return {node: path_key_of(path(node)) for node in parent_of if node != top_id}


def path_key_clash(draft: Mapping[UUID, str], now: Mapping[UUID, str]) -> bool:
    """Say if a draft gives two cost centers one path key (spec 000878).

    `draft` holds the path key of each cost center as the draft sets it, `now` the
    path key that each has. A path key that another cost center has now counts too,
    because the keys apply one after the other when the version comes into force.
    """
    owner = {path: node for node, path in now.items()}
    return len(set(draft.values())) != len(draft) or any(
        owner.get(path, node) != node for node, path in draft.items()
    )


def key_taken(
    node: UUID,
    key: str,
    parent_of: Mapping[UUID, UUID | None],
    key_of: Mapping[UUID, str],
    draft_key_of: Mapping[UUID, str | None],
) -> bool:
    """Say if a sibling of `node` has `key` now or takes it in the draft.

    Both count, because the keys apply one after the other when the version comes
    into force, and a sibling that still holds the key then blocks the rename.
    """
    siblings = (n for n, parent in parent_of.items() if parent == parent_of[node] and n != node)
    return any(key in (key_of[sibling], draft_key_of.get(sibling)) for sibling in siblings)


def compared_with(lines: Sequence[tuple[UUID, UUID | None]]) -> dict[UUID, UUID | None]:
    """Return the cost center of the year before that each line compares with (spec 001040).

    `lines` holds `(budget_id, predecessor_id)` of the lines of a version. A line with a
    Vorgänger compares with it. A line without one compares with its own cost center,
    unless another line names that cost center as its Vorgänger: a line of the year
    before then compares with that line only, so the sums of the year before count it
    once.
    """
    taken = {predecessor for _, predecessor in lines if predecessor is not None}
    return {
        budget_id: predecessor
        if predecessor is not None
        else (None if budget_id in taken else budget_id)
        for budget_id, predecessor in lines
    }


#: The lines of the plan in force of one fiscal year, as `{cost centre: Vorgänger}`; `None`
#: for a year without a plan in force.
YearLines = Mapping[UUID, UUID | None] | None


def _successor(lines: Mapping[UUID, UUID | None], current: UUID) -> UUID | None:
    """The cost centre of the line that names `current` as its Vorgänger, else `current`.

    Several such lines (a split) give None: the use fails (spec 003287).
    """
    after = [budget for budget, before in lines.items() if before == current]
    if not after:
        return current
    return after[0] if len(after) == 1 else None


def _follow(current: UUID | None, lines: YearLines) -> UUID | None:
    """One year of the walk: keep a cost centre the year holds, else take its successor."""
    if current is None or lines is None or current in lines:
        return current
    return _successor(lines, current)


def resolve_stored(stored: UUID, years: Sequence[YearLines]) -> UUID | None:
    """The cost centre that a stored cost centre stands for in a fiscal year (spec 003287).

    `years` holds the lines of the plans in force of the fiscal years of the budget in
    their order, up to the year of the use, which is the last one. The stored cost centre
    is used when that year has no plan in force or has a line for it. Else the walk follows
    the Vorgänger (spec 001040) year by year from the oldest year: a year with a line for
    the cost centre keeps it, a year with a line that names it as Vorgänger moves to that
    line, and a year with several such lines ends the walk. The cost centre at the end is
    used when the year of the use has a line for it, else the use fails with `None`. The
    check whether it is active is the caller's.
    """
    use = years[-1] if years else None
    if use is None or stored in use:
        return stored
    end: UUID | None = reduce(_follow, years, stored)
    return end if end is not None and end in use else None


def _back(chain: tuple[UUID, ...], lines: YearLines) -> tuple[UUID, ...]:
    """One year of the walk back: add the Vorgänger of the newest cost centre of the chain."""
    before = lines.get(chain[-1]) if lines is not None else None
    return (*chain, before) if before is not None else chain


def stored_aliases(budget: UUID, years: Sequence[YearLines]) -> frozenset[UUID]:
    """The stored cost centres that stand for `budget` in the last year of `years`.

    The candidates are `budget` and its Vorgänger, year by year back (spec 001040). A
    candidate counts when `resolve_stored` leads it to `budget` (spec 003287).
    """
    candidates = reduce(_back, reversed(years), (budget,))
    return frozenset(c for c in candidates if resolve_stored(c, years) == budget)
