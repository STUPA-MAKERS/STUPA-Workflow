"""Pure guard and action evaluator for the flow engine.

A guard decides if a transition can fire. The evaluator is declarative and works from a
whitelist. It never calls `eval`.

The catalog splits into conditions and actor gates. Conditions apply to automatic and
manual transitions: `applicantRoleIs`, `applicantTeamIs`,
`applicationTypeIs` (the application type key), `attachmentPresent` (one attachment or
more), `budgetIs`, `budgetFitsApplication`, `budgetHasDecisionTeam` (the cost center
has an effective deciding Team), `hasField`. `compare` adds a typed
comparison over a promoted or form field. The combinators `and`, `or` and `not` join
conditions.

Actor gates apply to manual transitions only: `roleIs` (a global role),
`isInTeam` (Team membership), `actorIsApplicant` and `isInVoteTeam` (member
of the Team that decides the current vote). `validate_guard(..., allow_actor_ops=False)`
forbids them on automatic transitions.

An action has one whitelisted type: `notify`, `addToNextSession`, `assignBudget`,
`assignBudgetFromField`, `assignBudgetFromApplicantTeam` or
`assignBudgetFromMap`. The engine dispatches the action. This module
only validates it. An unknown operator or action type raises `GuardError` when the flow
version is SAVED, not at runtime. See `validate_guard` and `validate_action`.
"""

from __future__ import annotations

import operator
from collections.abc import Callable, Mapping
from dataclasses import dataclass, field
from datetime import date, datetime
from decimal import Decimal, InvalidOperation
from typing import Any

GUARD_CONDITION_OPERATORS: frozenset[str] = frozenset(
    {
        "applicantRoleIs",
        "applicantTeamIs",
        "applicationTypeIs",
        "attachmentPresent",
        "budgetIs",
        "budgetFitsApplication",
        "hasField",
        "compare",
        "budgetHasDecisionTeam",
    }
)
#: Actor gates; they apply to manual transitions only. ``actorIsApplicant`` holds when
#: the acting principal is the applicant, ``isInVoteTeam`` when the actor is a member
#: of the Team that decides the current vote (``application.vote_team_id``).
GUARD_ACTOR_OPERATORS: frozenset[str] = frozenset(
    {"roleIs", "isInTeam", "actorIsApplicant", "isInVoteTeam"}
)
GUARD_LEAF_OPERATORS: frozenset[str] = GUARD_CONDITION_OPERATORS | GUARD_ACTOR_OPERATORS
GUARD_COMBINATORS: frozenset[str] = frozenset({"and", "or", "not"})
GUARD_OPERATORS: frozenset[str] = GUARD_LEAF_OPERATORS | GUARD_COMBINATORS

#: Comparison operators of the ``compare`` guard for a number (the other types follow).
_NUMERIC_OPS: frozenset[str] = frozenset({"==", "!=", "<", "<=", ">", ">="})
_DATE_OPS: frozenset[str] = _NUMERIC_OPS
_TEXT_OPS: frozenset[str] = frozenset({"==", "!=", "in"})
_BOOL_OPS: frozenset[str] = frozenset({"=="})

#: Leaf operators with a string value (role, Team, budget or field key). The save
#: gate ``validate_guard`` checks the value type of these and of the bool operators,
#: because a list crashes at runtime as unhashable in ``in frozenset``.
_STRING_VALUE_OPERATORS: frozenset[str] = frozenset(
    {
        "roleIs",
        "isInTeam",
        "applicantRoleIs",
        "applicantTeamIs",
        "applicationTypeIs",
        "budgetIs",
        "hasField",
    }
)
_BOOL_VALUE_OPERATORS: frozenset[str] = frozenset(
    {
        "budgetFitsApplication",
        "actorIsApplicant",
        "attachmentPresent",
        "isInVoteTeam",
        "budgetHasDecisionTeam",
    }
)

ACTION_TYPES: frozenset[str] = frozenset(
    {
        "notify",
        "addToNextSession",
        "assignBudget",
        "assignBudgetFromField",
        "assignBudgetFromApplicantTeam",
        "assignBudgetFromMap",
    }
)

#: ``config.teamSource`` of a vote state that takes its Team from the cost center.
TEAM_SOURCE_BUDGET = "budget"

#: Actions that set the cost center of the application.
ASSIGN_BUDGET_ACTION_TYPES: frozenset[str] = frozenset(
    {
        "assignBudget",
        "assignBudgetFromField",
        "assignBudgetFromApplicantTeam",
        "assignBudgetFromMap",
    }
)

#: Required string field per action type. ``notify`` and ``assignBudgetFromMap`` have a
#: separate check. ``assignBudgetFromField`` reads the cost center id from the named field.
_ACTION_REQUIRED_FIELD: dict[str, str] = {
    "assignBudget": "budgetId",
    "assignBudgetFromField": "field",
}

#: Optional string field per action type; when present it is a non-empty string.
#: ``addToNextSession`` without ``teamId`` takes the Team of the vote, and
#: ``assignBudgetFromApplicantTeam`` without ``parentId`` searches the whole tree.
_ACTION_OPTIONAL_FIELD: dict[str, str] = {
    "addToNextSession": "teamId",
    "assignBudgetFromApplicantTeam": "parentId",
}

#: Recipient kinds of ``notify``. ``voteTeam`` is the Team of the current vote
#: (``application.vote_team_id``), ``budgetTeam`` the effective deciding Team
#: of the cost center.
NOTIFY_RECIPIENT_KINDS: frozenset[str] = frozenset(
    {"team", "role", "applicant", "email", "voteTeam", "budgetTeam"}
)
#: Recipient kinds that take no ``ref``.
_NOTIFY_KINDS_WITHOUT_REF: frozenset[str] = frozenset({"applicant", "voteTeam", "budgetTeam"})


class GuardError(Exception):
    """Invalid guard, for example an unknown operator or a wrong structure."""


@dataclass(frozen=True, slots=True)
class GuardContext:
    """Runtime context for `eval_guard`.

    The context is pure input. The evaluator does no I/O.

    Attributes:
        manual: True when an actor triggers the transition by hand. Actor gates apply
            only here. An automatic transition has empty `roles` and
            `actor_teams`.
        actor_is_applicant: True when the actor is the applicant. The applicant is the
            logged-in creator or the holder of the magic link.
        roles: The roles of the actor, which is the triggering principal.
        actor_teams: The Teams where a role of the team gives the actor ``team.view``.
            It serves `isInTeam`.
        actor_member_teams: The Teams of the actor, with each membership. It serves
            `isInVoteTeam`.
        applicant_roles: The roles of the applicant.
        applicant_teams: The Teams of the applicant.
        budget_id: The assigned cost center of the budget tree, as a string.
        budget_fits: True when the amount is at most the remaining sum of the cost
            center.
        application_type_key: The application type key, for example `qsm` or `vsm`. It
            serves `applicationTypeIs`. `None` when the key does not resolve, which
            fails closed.
        has_attachment: True when the application carries at least one attachment that
            is not in quarantine. It serves `attachmentPresent`.
        field_values: The promoted and form field values for `compare` and `hasField`.
        field_types: The type of each field, including the built-in `amount` of type
            `currency`.
        vote_team_id: The Team of the current vote (the snapshot
            `application.vote_team_id`), as a string. It serves `isInVoteTeam`.
        budget_has_decision_team: True when the assigned cost center has an
            effective deciding Team. It serves `budgetHasDecisionTeam`.
        budget_aliases: The stored cost centres that stand for the assigned cost center
            in the fiscal year of the application (spec 003287). It serves `budgetIs`.
            `None` compares the value with `budget_id` alone.
    """

    manual: bool = True
    actor_is_applicant: bool = False
    roles: frozenset[str] = frozenset()
    actor_teams: frozenset[str] = frozenset()
    actor_member_teams: frozenset[str] = frozenset()
    applicant_roles: frozenset[str] = frozenset()
    applicant_teams: frozenset[str] = frozenset()
    budget_id: str | None = None
    budget_fits: bool = False
    application_type_key: str | None = None
    has_attachment: bool = False
    field_values: Mapping[str, Any] = field(default_factory=dict)
    field_types: Mapping[str, str] = field(default_factory=dict)
    vote_team_id: str | None = None
    budget_has_decision_team: bool = False
    budget_aliases: frozenset[str] | None = None


def _to_decimal(value: object) -> Decimal | None:
    if value is None or isinstance(value, bool):
        return None
    try:
        return Decimal(str(value))
    except (InvalidOperation, ValueError, TypeError):
        return None


def _iso_date(value: str) -> date | None:
    """Read the ISO date at the start of ``value``, or ``None`` when there is none."""
    try:
        return date.fromisoformat(value[:10])
    except ValueError:
        return None


def _to_date(value: object) -> date | None:
    match value:
        case datetime():
            return value.date()
        case date():
            return value
        case str():
            return _iso_date(value)
        case _:
            return None


def _to_bool(value: object) -> bool:
    match value:
        case bool():
            return value
        case str():
            return value.strip().lower() in {"true", "1", "yes", "on", "ja"}
        case _:
            return bool(value)


def ops_for_type(value_type: str) -> frozenset[str]:
    """Return the allowed `compare` operators for a value type.

    The frontend mirrors this mapping.
    """
    match value_type:
        case "number" | "currency":
            return _NUMERIC_OPS
        case "date":
            return _DATE_OPS
        case "bool":
            return _BOOL_OPS
        case _:
            return _TEXT_OPS


def _eval_compare(spec: object, ctx: GuardContext) -> bool:
    """Evaluate the `compare` guard over `{field, op, value}` per type.

    The value type comes from `ctx.field_types[field]` and defaults to `text`. A field
    that is missing from `field_values` gives `False`. That fails closed and implies
    `hasField`.

    An operator that the type does not allow also gives False instead of raising. The type
    comes from the PINNED form version, which can differ from the stored flow through form
    drift, and raising would make every transition return a 500.
    """
    if not isinstance(spec, dict):
        raise GuardError("compare requires an object {field, op, value}")
    fld = spec.get("field")
    op = spec.get("op")
    operand = spec.get("value")
    if not isinstance(fld, str) or not fld:
        raise GuardError("compare.field must be a non-empty string")
    if not isinstance(op, str):
        raise GuardError("compare.op must be a string")
    value_type = ctx.field_types.get(fld, "text")
    if op not in ops_for_type(value_type):
        return False
    if fld not in ctx.field_values:
        return False
    left = ctx.field_values.get(fld)
    if left is None or (isinstance(left, str) and left == ""):
        return False
    match value_type:
        case "number" | "currency":
            return _compare_ordered(op, _to_decimal(left), _to_decimal(operand))
        case "date":
            return _compare_ordered(op, _to_date(left), _to_date(operand))
        case "bool":
            return _to_bool(left) == _to_bool(operand)
        case _:
            return _compare_text(op, str(left), operand)


def _compare_ordered(op: str, left: Decimal | date | None, right: Decimal | date | None) -> bool:
    """Apply an ordered operator; a side that did not convert gives False."""
    return left is not None and right is not None and _apply_ordered(op, left, right)


def _compare_text(op: str, left: str, operand: object) -> bool:
    """Compare a text field; an operator without a text meaning gives False."""
    match op:
        case "==":
            return left == str(operand)
        case "!=":
            return left != str(operand)
        case "in":
            return isinstance(operand, list) and left in [str(v) for v in operand]
        case _:
            return False


#: Ordered comparison operators. An unknown operator gives False (fail closed), and
#: ``validate_guard`` rejects it at save time anyway.
_ORDERED_OPS: dict[str, Callable[[Any, Any], bool]] = {
    "==": operator.eq,
    "!=": operator.ne,
    "<": operator.lt,
    "<=": operator.le,
    ">": operator.gt,
    ">=": operator.ge,
}


def _apply_ordered(op: str, left: Decimal | date, right: Decimal | date) -> bool:
    """Apply an ordered operator; an unknown operator gives False."""
    fn = _ORDERED_OPS.get(op)
    return fn(left, right) if fn is not None else False


def _has_field(value: object, ctx: GuardContext) -> bool:
    """Evaluate `hasField`: the field is present and not empty.

    A value of `None`, an empty string or an empty list counts as missing.
    """
    v = ctx.field_values.get(str(value))
    return v is not None and v != "" and v != []


#: Leaf operator to a pure predicate ``(value, ctx) -> bool``. An automatic transition
#: has empty ``roles`` and ``actor_teams``, so the actor gates fail there.
_LEAF_EVALUATORS: dict[str, Callable[[object, GuardContext], bool]] = {
    "roleIs": lambda value, ctx: value in ctx.roles,
    "isInTeam": lambda value, ctx: str(value) in ctx.actor_teams,
    "actorIsApplicant": lambda value, ctx: ctx.actor_is_applicant == bool(value),
    "applicantRoleIs": lambda value, ctx: value in ctx.applicant_roles,
    "applicantTeamIs": lambda value, ctx: str(value) in ctx.applicant_teams,
    "applicationTypeIs": lambda value, ctx: (
        ctx.application_type_key is not None and str(value) == ctx.application_type_key
    ),
    "budgetIs": lambda value, ctx: (
        ctx.budget_id is not None
        and (
            str(value) in ctx.budget_aliases
            if ctx.budget_aliases is not None
            else str(value) == ctx.budget_id
        )
    ),
    "budgetFitsApplication": lambda value, ctx: ctx.budget_fits == bool(value),
    "attachmentPresent": lambda value, ctx: ctx.has_attachment == bool(value),
    "isInVoteTeam": lambda value, ctx: (
        (ctx.vote_team_id is not None and ctx.vote_team_id in ctx.actor_member_teams) == bool(value)
    ),
    "budgetHasDecisionTeam": lambda value, ctx: ctx.budget_has_decision_team == bool(value),
    "hasField": _has_field,
    "compare": _eval_compare,
}


def _eval_leaf(op: str, value: object, ctx: GuardContext) -> bool:
    evaluator = _LEAF_EVALUATORS.get(op)
    if evaluator is None:
        raise GuardError(f"unknown guard operator: {op!r}")  # pragma: no cover
    return evaluator(value, ctx)


def eval_guard(guard: dict[str, Any] | None, ctx: GuardContext) -> bool:
    """Evaluate a guard against `ctx`.

    An empty guard or `None` returns `True` and adds no gate.

    Raises:
        GuardError: The guard uses an unknown operator or a wrong structure.
    """
    if not guard:
        return True
    if len(guard) != 1:
        raise GuardError(f"guard must have exactly one operator, got {list(guard)}")
    op, value = next(iter(guard.items()))
    match op:
        case "and":
            return all(eval_guard(g, ctx) for g in _children(op, value))
        case "or":
            return any(eval_guard(g, ctx) for g in _children(op, value))
        case "not":
            return not eval_guard(_only_child(op, value), ctx)
        case _ if op in GUARD_LEAF_OPERATORS:
            return _eval_leaf(op, value, ctx)
        case _:
            raise GuardError(f"unknown guard operator: {op!r}")


def _children(op: str, value: object) -> list[dict[str, Any]]:
    raw: list[object] = value if isinstance(value, list) else [value]
    invalid = [c for c in raw if not isinstance(c, dict)]
    if invalid:
        raise GuardError(f"'{op}' children must be guard objects, got {invalid[0]!r}")
    return [c for c in raw if isinstance(c, dict)]


def _only_child(op: str, value: object) -> dict[str, Any]:
    """Return the single child guard of ``op``.

    Raises:
        GuardError: ``op`` has no child or more than one.
    """
    children = _children(op, value)
    if len(children) != 1:
        raise GuardError("'not' requires exactly one child guard")
    return children[0]


def guard_requires_applicant(guard: dict[str, Any] | None) -> bool:
    """Report whether the guard tree holds an `actorIsApplicant` gate anywhere.

    The caller allows exactly the transitions that an admin opened to the applicant. A
    magic-link applicant can fire only such a transition.
    """
    if not isinstance(guard, dict) or len(guard) != 1:
        return False
    op, value = next(iter(guard.items()))
    match op:
        case "actorIsApplicant":
            return True
        case _ if op in GUARD_COMBINATORS:
            children = value if isinstance(value, list) else [value]
            return any(guard_requires_applicant(c) for c in children if isinstance(c, dict))
        case _:
            return False


def validate_guard(guard: dict[str, Any] | None, *, allow_actor_ops: bool = True) -> None:
    """Check the guard structure and reject every operator outside the whitelist.

    This is the save gate for a flow version.

    Pass `allow_actor_ops=False` for an automatic transition. That forbids `roleIs` and
    `isInTeam`, because an actor gate without an actor makes no sense.

    Raises:
        GuardError: The guard uses an unknown operator, a forbidden actor gate, a wrong
            structure or a wrong value type.
    """
    if not guard:
        return
    if len(guard) != 1:
        raise GuardError(f"guard must have exactly one operator, got {list(guard)}")
    op, value = next(iter(guard.items()))
    if op in GUARD_COMBINATORS:
        children = _children(op, value)
        if op == "not" and len(children) != 1:
            raise GuardError("'not' requires exactly one child guard")
        if op in {"and", "or"} and not children:
            raise GuardError(f"'{op}' requires at least one child guard")
        for c in children:
            validate_guard(c, allow_actor_ops=allow_actor_ops)
        return
    if op not in GUARD_LEAF_OPERATORS:
        raise GuardError(f"unknown guard operator: {op!r}")
    if op in GUARD_ACTOR_OPERATORS and not allow_actor_ops:
        raise GuardError(f"actor gate {op!r} is only allowed on manual transitions")
    if op in _STRING_VALUE_OPERATORS and (not isinstance(value, str) or not value):
        raise GuardError(f"{op!r} requires a non-empty string value")
    if op in _BOOL_VALUE_OPERATORS and not isinstance(value, bool):
        raise GuardError(f"{op!r} requires a boolean value")
    if op == "compare":
        _validate_compare(value)


def _validate_compare(spec: object) -> None:
    """Check the shape of a `compare` guard.

    This function checks the structure and that `op` is a known comparison operator.
    The value type resolves from the field only at runtime.
    """
    if not isinstance(spec, dict):
        raise GuardError("compare requires an object {field, op, value}")
    fld = spec.get("field")
    op = spec.get("op")
    if not isinstance(fld, str) or not fld:
        raise GuardError("compare.field must be a non-empty string")
    if op not in (_NUMERIC_OPS | _TEXT_OPS):
        raise GuardError(f"unknown compare operator: {op!r}")
    if op == "in" and not isinstance(spec.get("value"), list):
        raise GuardError("compare operator 'in' requires a list value")


def validate_action(action: dict[str, Any]) -> None:
    """Check that `action.type` is whitelisted and that the required fields are present.

    `notify` needs a recipient list with valid kinds.
    `addToNextSession` takes an optional `teamId` (without it, the Team of the
    vote). `assignBudgetFromApplicantTeam` takes an optional `parentId`.
    `assignBudgetFromMap` needs `field` and a non-empty `map` of field value to budget
    id. The flow-graph validator checks the target-state constraints, because it knows
    the transition. The admin service checks that the budget ids exist.

    Raises:
        GuardError: The action type is unknown or a required field is missing.
    """
    if not isinstance(action, dict):
        raise GuardError(f"action must be an object, got {type(action).__name__}")
    action_type = action.get("type")
    if action_type is None:
        raise GuardError("action is missing 'type'")
    if action_type not in ACTION_TYPES:
        raise GuardError(f"unknown action type: {action_type!r}")
    if action_type == "notify":
        _validate_notify_recipients(action.get("recipients"))
        return
    if action_type == "assignBudgetFromMap":
        _validate_budget_map(action)
        return
    optional = _ACTION_OPTIONAL_FIELD.get(action_type)
    if optional is not None:
        if optional in action and (not isinstance(action[optional], str) or not action[optional]):
            raise GuardError(f"{action_type} '{optional}' must be a non-empty string")
        return
    field = _ACTION_REQUIRED_FIELD[action_type]
    if not isinstance(action.get(field), str) or not action[field]:
        raise GuardError(f"{action_type} action requires '{field}'")


def _validate_budget_map(action: dict[str, Any]) -> None:
    """Check the shape of `assignBudgetFromMap`: a field key and a value-to-budget map."""
    fld = action.get("field")
    if not isinstance(fld, str) or not fld:
        raise GuardError("assignBudgetFromMap action requires 'field'")
    mapping = action.get("map")
    if not isinstance(mapping, dict) or not mapping:
        raise GuardError("assignBudgetFromMap action requires a non-empty 'map'")
    for key, value in mapping.items():
        if not key or not isinstance(value, str) or not value:
            raise GuardError(
                "assignBudgetFromMap 'map' needs non-empty field values and budget ids"
            )


def budget_ids_of_action(action: dict[str, Any]) -> list[str]:
    """Return the budget ids that an action references, for the save check.

    `assignBudgetFromMap` references the values of its `map`.
    `assignBudgetFromApplicantTeam` references its optional `parentId`. Every other
    action gives an empty list.
    """
    action_type = action.get("type")
    if action_type == "assignBudgetFromMap" and isinstance(action.get("map"), dict):
        return [str(v) for v in action["map"].values()]
    if action_type == "assignBudgetFromApplicantTeam" and action.get("parentId"):
        return [str(action["parentId"])]
    return []


def stored_budget_ids_of_action(action: dict[str, Any]) -> list[str]:
    """Return the stored cost centres of an action (spec 003287).

    These are the cost centres of `budget_ids_of_action` and the `budgetId` of
    `assignBudget`. `assignBudgetFromField` stores none: the form field holds its value.
    """
    own = action.get("budgetId") if action.get("type") == "assignBudget" else None
    return [*([str(own)] if own else []), *budget_ids_of_action(action)]


def guard_budget_ids(guard: dict[str, Any] | None) -> list[str]:
    """Return the values of each `budgetIs` in a guard tree, in tree order (spec 003287)."""
    if not isinstance(guard, dict) or len(guard) != 1:
        return []
    op, value = next(iter(guard.items()))
    if op in GUARD_COMBINATORS:
        children = value if isinstance(value, list) else [value]
        return [ref for c in children if isinstance(c, dict) for ref in guard_budget_ids(c)]
    return [str(value)] if op == "budgetIs" and value else []


#: The guards that name a role by its id or by the key of a role of the root team.
ROLE_GUARDS = frozenset({"roleIs", "applicantRoleIs"})


def guard_role_refs(guard: dict[str, Any] | None) -> list[str]:
    """Return the value of each `roleIs` and `applicantRoleIs` in a guard tree, in tree order.

    A value is the id of a role or the key of a role of the root team (spec 003707).
    """
    if not isinstance(guard, dict) or len(guard) != 1:
        return []
    op, value = next(iter(guard.items()))
    if op in GUARD_COMBINATORS:
        children = value if isinstance(value, list) else [value]
        return [ref for c in children if isinstance(c, dict) for ref in guard_role_refs(c)]
    return [value] if op in ROLE_GUARDS and isinstance(value, str) and value else []


def _validate_notify_recipients(recipients: object) -> None:
    if not isinstance(recipients, list) or not recipients:
        raise GuardError("notify action requires a non-empty 'recipients' list")
    for r in recipients:
        if not isinstance(r, dict):
            raise GuardError("each notify recipient must be an object")
        kind = r.get("kind")
        if kind not in NOTIFY_RECIPIENT_KINDS:
            raise GuardError(f"unknown notify recipient kind: {kind!r}")
        if kind in {"team", "role", "email"} and not r.get("ref"):
            raise GuardError(f"notify recipient kind {kind!r} requires 'ref'")
        if kind in _NOTIFY_KINDS_WITHOUT_REF and r.get("ref") is not None:
            raise GuardError(f"notify recipient kind {kind!r} must not have 'ref'")
