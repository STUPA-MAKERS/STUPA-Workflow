"""Pure evaluator for the JsonLogic subset behind form `visibleIf` and `compute`.

The module never calls `eval` or `exec`. It walks a declarative tree of whitelisted
operators. An unknown operator raises `JsonLogicError`. The module never ignores such an
operator, so an error shows at save time and not at runtime.

Expression forms:
- A literal is any value that is not a dict, such as a number, string, bool, `None` or
  list. The evaluator returns it unchanged.
- An operation is a dict with exactly one key. The key is the operator and the value
  holds the arguments.

The whitelist `JSONLOGIC_OPERATORS` derives from the `_EVALUATORS` dispatch table plus
`var`. That keeps a single source of truth. It is the list of `visibleIf` and `compute`
(spec 000285). A document mapping also joins texts with `cat` (spec 003312); its list is
`MAPPING_OPERATORS`, which the caller passes as `operators`.
"""

from __future__ import annotations

import math
import operator
from collections.abc import Callable, Container, Mapping
from functools import reduce

#: Maximum nesting depth of an expression. It protects the evaluator and the validator
#: against a RecursionError on deeply nested input, far above any real expression.
_MAX_DEPTH = 64

#: The result of a path segment that does not resolve.
_MISSING = object()

type _Evaluator = Callable[[list[object]], object]


class JsonLogicError(Exception):
    """Invalid JsonLogic expression (unknown operator, wrong arity, ...)."""


def _as_args(value: object) -> list[object]:
    """Normalize operator arguments to a list (JsonLogic allows a scalar shorthand)."""
    return value if isinstance(value, list) else [value]


def _resolve_var(path: object, ctx: Mapping[str, object]) -> object:
    """Resolve the `var` operator: a dotted path in `ctx`.

    The form `[path, default]` sets the fallback. A path that does not resolve returns
    that fallback, which is `None` when the caller gives none.
    """
    target, default = _var_spec(path)
    if target == "" or target is None:
        return ctx
    if not isinstance(target, str):
        raise JsonLogicError(f"var path must be a string, got {type(target).__name__}")
    root: object = ctx
    resolved = reduce(_step, target.split("."), root)
    return default if resolved is _MISSING else resolved


def _var_spec(path: object) -> tuple[object, object]:
    """Split the argument of `var` into the path and the fallback (`None` without one)."""
    match path:
        case list():
            return (path[0] if path else "", path[1] if len(path) > 1 else None)
        case _:
            return path, None


def _step(current: object, part: str) -> object:
    """Go down one path segment; a segment that does not resolve gives `_MISSING`."""
    match current:
        case dict() if part in current:
            return current[part]
        case list() if part.isdigit() and int(part) < len(current):
            return current[int(part)]
        case _:
            return _MISSING


def _num(value: object) -> float:
    if isinstance(value, bool) or not isinstance(value, (int, float)):
        raise JsonLogicError(f"expected a number, got {value!r}")
    return float(value)


def _arity(op: str, n: int) -> Callable[[_Evaluator], _Evaluator]:
    """Build a decorator that requires exactly `n` operands.

    The wrapped function raises `JsonLogicError` for any other operand count.
    """

    def wrap(fn: _Evaluator) -> _Evaluator:
        def run(args: list[object]) -> object:
            if len(args) != n:
                raise JsonLogicError(f"'{op}' requires exactly {n} operands")
            return fn(args)

        return run

    return wrap


def _compare(op: Callable[[float, float], bool]) -> Callable[[list[object]], bool]:
    """Build a binary comparison over two operands that `_num` coerces to numbers."""

    def run(args: list[object]) -> bool:
        if len(args) != 2:
            raise JsonLogicError("comparison requires exactly 2 operands")
        return op(_num(args[0]), _num(args[1]))

    return run


def _eval_subtract(args: list[object]) -> float:
    if len(args) == 1:
        return -_num(args[0])
    if len(args) == 2:
        return _num(args[0]) - _num(args[1])
    raise JsonLogicError("'-' requires 1 (negate) or 2 operands")


def _eval_divide(args: list[object]) -> float:
    if len(args) != 2:
        raise JsonLogicError("'/' requires exactly 2 operands")
    divisor = _num(args[1])
    if divisor == 0:
        raise JsonLogicError("division by zero")
    return _num(args[0]) / divisor


def _contains(container: Container[object], needle: object) -> bool:
    return needle in container


def _eval_in(args: list[object]) -> bool:
    if len(args) != 2:
        raise JsonLogicError("'in' requires exactly 2 operands")
    needle, haystack = args[0], args[1]
    if isinstance(haystack, (list, str)):
        return _contains(haystack, needle)
    raise JsonLogicError("'in' second operand must be a list or string")


def _eval_add(args: list[object]) -> float:
    if not args:
        raise JsonLogicError("'+' requires at least 1 operand")
    return sum(_num(a) for a in args)


def _eval_multiply(args: list[object]) -> float:
    if not args:
        raise JsonLogicError("'*' requires at least 1 operand")
    return math.prod((_num(a) for a in args), start=1.0)


#: Operator to a pure function over the evaluated arguments. ``var`` is not here, because
#: it resolves a path. ``and`` and ``or`` do not short-circuit: every operand is
#: evaluated first.
_EVALUATORS: dict[str, _Evaluator] = {
    "==": _arity("==", 2)(lambda a: a[0] == a[1]),
    "!=": _arity("!=", 2)(lambda a: a[0] != a[1]),
    ">": _compare(operator.gt),
    ">=": _compare(operator.ge),
    "<": _compare(operator.lt),
    "<=": _compare(operator.le),
    "and": lambda a: all(bool(x) for x in a),
    "or": lambda a: any(bool(x) for x in a),
    "not": _arity("not", 1)(lambda a: not bool(a[0])),
    "+": _eval_add,
    "-": _eval_subtract,
    "*": _eval_multiply,
    "/": _eval_divide,
    "in": _eval_in,
}

#: Operator whitelist of the evaluator and the validator (spec 000285).
JSONLOGIC_OPERATORS: frozenset[str] = frozenset(_EVALUATORS) | {"var"}


def _text(value: object) -> str:
    return "" if value is None else str(value)


#: Operators beyond the form list, each allowed only where its caller passes it.
_EXTRA_EVALUATORS: dict[str, _Evaluator] = {
    "cat": lambda a: "".join(_text(x) for x in a),
}
_ALL_EVALUATORS: dict[str, _Evaluator] = {**_EVALUATORS, **_EXTRA_EVALUATORS}

#: Operator whitelist of a document mapping (spec 003312).
MAPPING_OPERATORS: frozenset[str] = JSONLOGIC_OPERATORS | {"cat"}


def eval_jsonlogic(
    expr: object,
    ctx: Mapping[str, object] | None = None,
    *,
    operators: frozenset[str] = JSONLOGIC_OPERATORS,
    _depth: int = 0,
) -> object:
    """Evaluate `expr` against `ctx`.

    The function is pure. It has no side effect and never calls `eval`.

    Raises:
        JsonLogicError: The expression uses an unknown operator, has a wrong structure,
            or nests deeper than the limit.
    """
    ctx = ctx or {}
    if not isinstance(expr, dict):
        return expr
    if _depth >= _MAX_DEPTH:
        raise JsonLogicError(f"expression nested too deeply (>{_MAX_DEPTH})")
    if len(expr) != 1:
        raise JsonLogicError(f"operation must have exactly one operator, got {list(expr)}")
    op, raw = next(iter(expr.items()))
    if op == "var":
        return _resolve_var(raw, ctx)
    evaluator = _ALL_EVALUATORS.get(op) if op in operators else None
    if evaluator is None:
        raise JsonLogicError(f"unknown operator: {op!r}")
    args = [
        eval_jsonlogic(a, ctx, operators=operators, _depth=_depth + 1) for a in _as_args(raw)
    ]
    return evaluator(args)


def validate_jsonlogic(
    expr: object, *, operators: frozenset[str] = JSONLOGIC_OPERATORS, _depth: int = 0
) -> None:
    """Check that the expression uses only whitelisted operators.

    This is the save-time gate. It stops at the first error.

    Raises:
        JsonLogicError: The expression uses an unknown operator, has a wrong structure,
            or nests deeper than the limit.
    """
    if not isinstance(expr, dict):
        return
    if _depth >= _MAX_DEPTH:
        raise JsonLogicError(f"expression nested too deeply (>{_MAX_DEPTH})")
    if len(expr) != 1:
        raise JsonLogicError(f"operation must have exactly one operator, got {list(expr)}")
    op, raw = next(iter(expr.items()))
    if op not in operators:
        raise JsonLogicError(f"unknown operator: {op!r}")
    if op == "var":
        return
    for arg in _as_args(raw):
        validate_jsonlogic(arg, operators=operators, _depth=_depth + 1)
