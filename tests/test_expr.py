import numpy as np
import pandas as pd
import pytest
from hypothesis import given
from hypothesis import strategies as st

from tabwright.expr import ExpressionError, evaluate, parse, referenced_vars, to_mask


@pytest.fixture
def df() -> pd.DataFrame:
    return pd.DataFrame(
        {
            "Q1": [1, 2, np.nan, 1, 3],
            "Q2": [5, 4, 3, np.nan, 1],
            "M1": [1, 0, np.nan, 1, 0],
            "M2": [0, 0, np.nan, 1, 1],
            "name": ["a", "b", None, "a", "c"],
        }
    )


def ev(expr: object, df: pd.DataFrame) -> list[object]:
    return [None if pd.isna(v) else v for v in evaluate(parse(expr, list(df.columns)), df)]


@pytest.mark.rules("DATA-EXPR-002")
def test_comparison_with_missing_is_unknown(df: pd.DataFrame) -> None:
    assert ev({"op": "eq", "args": [{"var": "Q1"}, 1]}, df) == [True, False, None, True, False]


@pytest.mark.rules("DATA-EXPR-002")
def test_not_does_not_include_skippers(df: pd.DataFrame) -> None:
    m = to_mask(parse({"op": "not", "args": [{"op": "eq", "args": [{"var": "Q1"}, 1]}]}), df)
    assert m.mask.tolist() == [False, True, False, False, True]
    assert (m.n_true, m.n_false, m.n_unknown) == (2, 2, 1)


def test_kleene_or_true_wins_over_unknown(df: pd.DataFrame) -> None:
    expr = {
        "op": "or",
        "args": [
            {"op": "eq", "args": [{"var": "Q1"}, 1]},
            {"op": "ge", "args": [{"var": "Q2"}, 3]},
        ],
    }
    assert ev(expr, df) == [True, True, True, True, False]


def test_in_and_between(df: pd.DataFrame) -> None:
    assert ev({"op": "in", "args": [{"var": "Q1"}, [1, 3]]}, df) == [True, False, None, True, True]
    assert ev({"op": "between", "args": [{"var": "Q2"}, 2, 4]}, df) == [
        False,
        True,
        True,
        None,
        False,
    ]


def test_row_ops(df: pd.DataFrame) -> None:
    assert ev({"op": "count", "vars": ["M1", "M2"], "value": 1}, df) == [1, 0, 0, 2, 1]
    assert ev({"op": "any", "vars": ["M1", "M2"], "value": 1}, df) == [
        True,
        False,
        None,
        True,
        True,
    ]
    assert ev({"op": "all", "vars": ["M1", "M2"], "value": 1}, df) == [
        False,
        False,
        None,
        True,
        False,
    ]


def test_case_derives_numeric(df: pd.DataFrame) -> None:
    expr = {
        "op": "case",
        "when": [
            [{"op": "ge", "args": [{"var": "Q2"}, 4]}, 1],
            [{"op": "le", "args": [{"var": "Q2"}, 2]}, 3],
        ],
        "else": 2,
    }
    s = evaluate(parse(expr), df)
    assert str(s.dtype) == "Float64"
    assert [None if pd.isna(v) else v for v in s] == [1, 1, 2, 2, 3]


def test_division_by_zero_is_missing() -> None:
    d = pd.DataFrame({"a": [1.0, 2.0], "b": [0.0, 4.0]})
    assert ev({"op": "div", "args": [{"var": "a"}, {"var": "b"}]}, d) == [None, 0.5]


def test_string_equality(df: pd.DataFrame) -> None:
    assert ev({"op": "eq", "args": [{"var": "name"}, "a"]}, df) == [True, False, None, True, False]


@pytest.mark.rules("DATA-EXPR-001")
@pytest.mark.parametrize(
    "bad",
    [
        "__import__('os')",  # strings are literals, never code -> but a bare literal is not a filter
        {"op": "exec", "args": ["x"]},
        {"op": "eq", "args": [{"var": "Q1"}]},
        {"var": "Q1", "extra": 1},
        {"op": "in", "args": [{"var": "Q1"}, [{"var": "Q2"}]]},
        {"op": "eq", "args": [{"var": "Q1"}, float("inf")]},
        [1, 2],
    ],
)
def test_rejects_malformed_or_unsafe(bad: object, df: pd.DataFrame) -> None:
    with pytest.raises(ExpressionError):
        node = parse(bad, list(df.columns))
        to_mask(node, df)  # a bare string literal parses but is not a boolean filter


@pytest.mark.rules("DATA-EXPR-001")
def test_unknown_variable_rejected() -> None:
    with pytest.raises(ExpressionError, match="Unknown variable"):
        parse({"op": "eq", "args": [{"var": "Q99"}, 1]}, ["Q1"])


def test_depth_limit() -> None:
    e: object = {"var": "Q1"}
    for _ in range(40):
        e = {"op": "not", "args": [e]}
    with pytest.raises(ExpressionError, match="deeper"):
        parse(e)


def test_referenced_vars() -> None:
    e = {
        "op": "and",
        "args": [
            {"op": "eq", "args": [{"var": "A"}, 1]},
            {"op": "any", "vars": ["B", "C"], "value": 1},
        ],
    }
    assert referenced_vars(parse(e)) == {"A", "B", "C"}


@given(st.lists(st.one_of(st.none(), st.integers(1, 5)), min_size=1, max_size=50))
def test_mask_partitions_rows(values: list[int | None]) -> None:
    d = pd.DataFrame({"x": pd.Series(values, dtype="Float64")})
    m = to_mask(parse({"op": "not", "args": [{"op": "le", "args": [{"var": "x"}, 2]}]}), d)
    assert m.n_true + m.n_false + m.n_unknown == len(values)
    assert m.n_unknown == sum(v is None for v in values)
