"""Restricted expression language for filters, bases and derived variables.

Expressions are JSON trees, never code strings. Nothing here calls eval/exec.

Grammar (JSON):
    literal      : number | string | true | false | null
    {"var": "Q1"}                                  column reference
    {"op": "<name>", "args": [expr, ...]}          operator
    {"op": "in", "args": [expr, [lit, ...]]}       membership in a literal list
    {"op": "case", "when": [[cond, value], ...], "else": value}
    {"op": "count", "vars": ["Q5_1", ...], "value": lit}   per-row count of vars equal to value
    {"op": "any", "vars": [...], "value": lit}             any of vars equal to value
    {"op": "all", "vars": [...], "value": lit}             all of vars equal to value

Logic is three-valued (Kleene), using pandas' nullable boolean dtype:
    - a comparison involving a missing value is NA, not False;
    - NOT NA is NA, so ``not (Q1 == 1)`` does not silently include people who skipped Q1;
    - when a filter is applied, NA rows are excluded and counted (see ``to_mask``).

Rule IDs: DATA-EXPR-001 (no executable code in specs), DATA-EXPR-002 (missing-aware logic).
"""

from __future__ import annotations

from collections.abc import Mapping, Sequence
from dataclasses import dataclass, field
from typing import Any, Final

import numpy as np
import pandas as pd

MAX_DEPTH: Final = 32
MAX_NODES: Final = 2000

COMPARE_OPS: Final = frozenset({"eq", "ne", "lt", "le", "gt", "ge"})
LOGIC_OPS: Final = frozenset({"and", "or", "not"})
ARITH_OPS: Final = frozenset({"add", "sub", "mul", "div"})
UNARY_OPS: Final = frozenset({"missing", "answered", "not"})
ROW_OPS: Final = frozenset({"count", "any", "all"})
ALL_OPS: Final = (
    COMPARE_OPS | LOGIC_OPS | ARITH_OPS | UNARY_OPS | ROW_OPS | {"in", "between", "case"}
)

Scalar = int | float | str | bool | None


class ExpressionError(ValueError):
    """Raised when an expression is malformed, unsafe or references unknown variables."""


# --------------------------------------------------------------------------- AST


@dataclass(frozen=True)
class Lit:
    value: Scalar


@dataclass(frozen=True)
class Var:
    name: str


@dataclass(frozen=True)
class Op:
    op: str
    args: tuple[Node, ...] = ()
    values: tuple[Scalar, ...] = ()  # literal list for "in"; target value for row ops
    vars: tuple[str, ...] = ()  # variable list for row ops
    when: tuple[tuple[Node, Node], ...] = ()
    otherwise: Node | None = None


Node = Lit | Var | Op


@dataclass
class _Budget:
    nodes: int = 0
    variables: set[str] = field(default_factory=set)


def _is_scalar(x: object) -> bool:
    return x is None or isinstance(x, (bool, int, float, str))


def parse(obj: Any, known_vars: Sequence[str] | None = None) -> Node:
    """Validate a JSON expression and build an AST.

    Args:
        obj: decoded JSON.
        known_vars: if given, every referenced variable must be in this list.

    Raises:
        ExpressionError on any unknown operator, bad arity, excess size or unknown variable.
    """
    budget = _Budget()
    node = _parse(obj, 0, budget)
    if known_vars is not None:
        unknown = sorted(budget.variables - set(known_vars))
        if unknown:
            raise ExpressionError(f"Unknown variable(s): {', '.join(unknown)}")
    return node


def referenced_vars(node: Node) -> set[str]:
    """All variable names an expression reads."""
    if isinstance(node, Var):
        return {node.name}
    if isinstance(node, Lit):
        return set()
    out: set[str] = set(node.vars)
    for a in node.args:
        out |= referenced_vars(a)
    for c, v in node.when:
        out |= referenced_vars(c) | referenced_vars(v)
    if node.otherwise is not None:
        out |= referenced_vars(node.otherwise)
    return out


def _parse(obj: Any, depth: int, b: _Budget) -> Node:
    if depth > MAX_DEPTH:
        raise ExpressionError(f"Expression nested deeper than {MAX_DEPTH}")
    b.nodes += 1
    if b.nodes > MAX_NODES:
        raise ExpressionError(f"Expression has more than {MAX_NODES} nodes")

    if _is_scalar(obj):
        if isinstance(obj, float) and not np.isfinite(obj):
            raise ExpressionError("Non-finite literal")
        return Lit(obj)
    if not isinstance(obj, Mapping):
        raise ExpressionError(f"Expected literal or object, got {type(obj).__name__}")

    if "var" in obj:
        if set(obj) != {"var"} or not isinstance(obj["var"], str) or not obj["var"]:
            raise ExpressionError(f"Malformed variable reference: {obj!r}")
        b.variables.add(obj["var"])
        return Var(obj["var"])

    op = obj.get("op")
    if not isinstance(op, str) or op not in ALL_OPS:
        raise ExpressionError(f"Unknown or missing operator: {op!r}")

    if op in ROW_OPS:
        _keys(obj, {"op", "vars", "value"})
        names = obj["vars"]
        if not isinstance(names, list) or not names or not all(isinstance(n, str) for n in names):
            raise ExpressionError(f"'{op}' needs a non-empty list of variable names")
        if not _is_scalar(obj["value"]):
            raise ExpressionError(f"'{op}' value must be a literal")
        b.variables.update(names)
        return Op(op, vars=tuple(names), values=(obj["value"],))

    if op == "case":
        _keys(obj, {"op", "when", "else"}, optional={"else"})
        when = obj["when"]
        if not isinstance(when, list) or not when:
            raise ExpressionError("'case' needs a non-empty 'when' list")
        pairs: list[tuple[Node, Node]] = []
        for item in when:
            if not isinstance(item, list) or len(item) != 2:
                raise ExpressionError("Each 'when' item must be [condition, value]")
            pairs.append((_parse(item[0], depth + 1, b), _parse(item[1], depth + 1, b)))
        other = _parse(obj["else"], depth + 1, b) if "else" in obj else None
        return Op(op, when=tuple(pairs), otherwise=other)

    _keys(obj, {"op", "args"})
    args = obj["args"]
    if not isinstance(args, list):
        raise ExpressionError(f"'{op}' args must be a list")

    if op == "in":
        if len(args) != 2 or not isinstance(args[1], list) or not args[1]:
            raise ExpressionError("'in' takes [expr, [literal, ...]]")
        if not all(_is_scalar(v) for v in args[1]):
            raise ExpressionError("'in' list must contain literals only")
        return Op(op, args=(_parse(args[0], depth + 1, b),), values=tuple(args[1]))

    arity = {"between": 3, "not": 1, "missing": 1, "answered": 1}
    if op in COMPARE_OPS or op in {"sub", "div"}:
        want: int | None = 2
    else:
        want = arity.get(op)
    if want is not None and len(args) != want:
        raise ExpressionError(f"'{op}' takes {want} argument(s), got {len(args)}")
    if want is None and len(args) < 2:  # and, or, add, mul
        raise ExpressionError(f"'{op}' takes at least 2 arguments")
    return Op(op, args=tuple(_parse(a, depth + 1, b) for a in args))


def _keys(obj: Mapping[str, Any], allowed: set[str], optional: set[str] | None = None) -> None:
    optional = optional or set()
    extra = set(obj) - allowed
    missing = allowed - optional - set(obj)
    if extra or missing:
        raise ExpressionError(
            f"Operator {obj.get('op')!r}: unexpected keys {sorted(extra)}, "
            f"missing keys {sorted(missing)}"
        )


# --------------------------------------------------------------------- evaluation


def evaluate(node: Node, df: pd.DataFrame) -> pd.Series:
    """Evaluate an expression over every row.

    Boolean results use pandas' nullable 'boolean' dtype, so unknown stays unknown.
    """
    if isinstance(node, Lit):
        return pd.Series([node.value] * len(df), index=df.index, dtype=_lit_dtype(node.value))
    if isinstance(node, Var):
        if node.name not in df.columns:
            raise ExpressionError(f"Unknown variable: {node.name}")
        return df[node.name]
    return _eval_op(node, df)


def _lit_dtype(v: Scalar) -> str:
    if isinstance(v, bool):
        return "boolean"
    if isinstance(v, (int, float)):
        return "Float64"
    if v is None:
        return "Float64"
    return "string"


def _num(s: pd.Series) -> pd.Series:
    if pd.api.types.is_bool_dtype(s):
        return s.astype("Float64")
    if pd.api.types.is_numeric_dtype(s):
        return s.astype("Float64")
    return s


def _bool(s: pd.Series) -> pd.Series:
    if str(s.dtype) == "boolean":
        return s
    if pd.api.types.is_bool_dtype(s):
        return s.astype("boolean")
    raise ExpressionError(f"Expected a true/false expression, got values of type {s.dtype}")


def _eval_op(n: Op, df: pd.DataFrame) -> pd.Series:
    op = n.op
    if op in COMPARE_OPS:
        a, c = (_num(evaluate(x, df)) for x in n.args)
        na = a.isna() | c.isna()
        with np.errstate(invalid="ignore"):
            raw = {
                "eq": lambda: a == c,
                "ne": lambda: a != c,
                "lt": lambda: a < c,
                "le": lambda: a <= c,
                "gt": lambda: a > c,
                "ge": lambda: a >= c,
            }[op]()
        return pd.Series(raw, index=df.index).astype("boolean").mask(na)
    if op == "in":
        a = _num(evaluate(n.args[0], df))
        vals = [
            float(v) if isinstance(v, (int, float)) and not isinstance(v, bool) else v
            for v in n.values
        ]
        return pd.Series(a.isin(vals), index=df.index).astype("boolean").mask(a.isna())
    if op == "between":
        x, lo, hi = (_num(evaluate(a, df)) for a in n.args)
        out = ((x >= lo) & (x <= hi)).astype("boolean")
        return out
    if op == "and":
        res = _bool(evaluate(n.args[0], df))
        for arg in n.args[1:]:
            res = res & _bool(evaluate(arg, df))
        return res
    if op == "or":
        res = _bool(evaluate(n.args[0], df))
        for arg in n.args[1:]:
            res = res | _bool(evaluate(arg, df))
        return res
    if op == "not":
        return ~_bool(evaluate(n.args[0], df))
    if op == "missing":
        return evaluate(n.args[0], df).isna().astype("boolean")
    if op == "answered":
        return evaluate(n.args[0], df).notna().astype("boolean")
    if op in ARITH_OPS:
        parts = [_num(evaluate(a, df)) for a in n.args]
        for p in parts:
            if not pd.api.types.is_numeric_dtype(p):
                raise ExpressionError(f"'{op}' needs numeric arguments")
        res = parts[0]
        for p in parts[1:]:
            if op == "add":
                res = res + p
            elif op == "sub":
                res = res - p
            elif op == "mul":
                res = res * p
            else:
                res = res / p.mask(p == 0)  # division by zero -> missing, never inf
        return res
    if op in ROW_OPS:
        missing_cols = [v for v in n.vars if v not in df.columns]
        if missing_cols:
            raise ExpressionError(f"Unknown variable(s): {', '.join(missing_cols)}")
        block = df[list(n.vars)].apply(_num)
        target = n.values[0]
        hits = block.eq(target)
        answered = block.notna()
        if op == "count":
            return hits.sum(axis=1).astype("Float64")
        if op == "any":
            # nothing answered -> unknown
            return hits.any(axis=1).astype("boolean").mask(~answered.any(axis=1))
        # all
        all_hit = (hits | ~answered).all(axis=1)
        # every answered item matches but some are unanswered -> unknown
        return all_hit.astype("boolean").mask(all_hit & ~answered.all(axis=1))
    if op == "case":
        result = pd.Series(pd.NA, index=df.index, dtype="object")
        decided = pd.Series(False, index=df.index)
        for cond, val in n.when:
            c = _bool(evaluate(cond, df)).fillna(False).astype(bool) & ~decided
            v = evaluate(val, df)
            result[c.to_numpy()] = v[c.to_numpy()]
            decided |= c
        if n.otherwise is not None:
            v = evaluate(n.otherwise, df)
            rest = (~decided).to_numpy()
            result[rest] = v[rest]
        return _settle(result)
    raise ExpressionError(f"Unhandled operator {op}")  # pragma: no cover


def _settle(s: pd.Series) -> pd.Series:
    """Give a 'case' result a proper dtype: numeric if every non-missing value is numeric."""
    vals = s.dropna()
    if len(vals) == 0 or all(
        isinstance(v, (int, float, np.integer, np.floating)) and not isinstance(v, bool)
        for v in vals
    ):
        return pd.to_numeric(s.astype("object").where(s.notna(), np.nan)).astype("Float64")
    return s


@dataclass(frozen=True)
class MaskResult:
    """A filter mask plus how many rows were excluded because the condition was unknown (NA)."""

    mask: pd.Series  # plain bool
    n_true: int
    n_false: int
    n_unknown: int


def to_mask(node: Node, df: pd.DataFrame) -> MaskResult:
    """Evaluate a filter. Unknown (NA) rows are excluded and counted separately for the audit."""
    res = _bool(evaluate(node, df))
    unknown = res.isna()
    mask = res.fillna(False).astype(bool)
    return MaskResult(
        mask=mask,
        n_true=int(mask.sum()),
        n_false=int((~mask & ~unknown).sum()),
        n_unknown=int(unknown.sum()),
    )
