from typing import Any

import numpy as np
import pandas as pd
import pytest
from hypothesis import given, settings
from hypothesis import strategies as st

from tabwright.io import Dataset, DatasetMeta, VariableMeta
from tabwright.pipeline import run as run_pipeline
from tabwright.rules.findings import Severity
from tabwright.tab.engine import TOTAL, TabulationError, prepare, tabulate
from tabwright.tab.results import TableResult
from tests.approved import bind_approval

from .conftest import eq, spec_dict


def run(ds: Dataset, table: dict[str, Any], **over: Any) -> TableResult:
    spec = bind_approval(spec_dict([table], **over))
    ctx = prepare(ds, spec)
    return tabulate(ctx, spec.tables[0])


def q1(definition: str, **extra: Any) -> dict[str, Any]:
    return {
        "id": "Q1",
        "title": "Q1",
        "kind": "single",
        "variable": "Q1",
        "base": {"definition": definition, "label": definition},
        **extra,
    }


def vals(t: TableResult, col: str = TOTAL) -> dict[str, float | None]:
    return {r.label: r.cells[col].value for r in t.rows}


@pytest.mark.rules("TAB-BASE-001", "TAB-BASE-003")
def test_single_total_base(tiny: Dataset) -> None:
    t = run(tiny, q1("total"))
    assert t.bases[TOTAL].unweighted == 10
    v = vals(t)
    assert v["Yes"] == pytest.approx(30) and v["No"] == pytest.approx(30)
    assert v["Maybe"] == pytest.approx(10) and v["Don't know"] == pytest.approx(20)
    assert v["Not answered"] == pytest.approx(10)


@pytest.mark.rules("TAB-BASE-001", "TAB-BASE-003")
def test_single_answering_and_valid(tiny: Dataset) -> None:
    t = run(tiny, q1("answering"))
    assert t.bases[TOTAL].unweighted == 9
    assert vals(t)["Yes"] == pytest.approx(100 * 3 / 9)
    assert "Not answered" not in vals(t)

    t = run(tiny, q1("valid"))
    assert t.bases[TOTAL].unweighted == 7
    assert "Don't know" not in vals(t)
    assert vals(t)["Yes"] == pytest.approx(100 * 3 / 7)
    assert vals(t, "M")["Yes"] == pytest.approx(100 * 2 / 3)
    assert vals(t, "F")["No"] == pytest.approx(50)
    assert t.bases["M"].unweighted == 3 and t.bases["F"].unweighted == 4
    total = sum(r.cells[TOTAL].value or 0 for r in t.rows if r.row_type == "response")
    assert total == pytest.approx(100)


@pytest.mark.rules("TAB-BASE-002")
def test_weighted_and_effective_base(tiny: Dataset) -> None:
    t = run(tiny, q1("valid"), weighting={"variable": "w", "description": "test weight"})
    b = t.bases[TOTAL]
    assert (b.unweighted, b.weighted) == (7, pytest.approx(7.5))
    assert b.effective == pytest.approx(7.5**2 / 9.25)
    assert vals(t)["Yes"] == pytest.approx(100 * 4 / 7.5)
    assert t.rows[0].cells[TOTAL].count_unweighted == 3


@pytest.mark.rules("TAB-BASE-004")
def test_exclude_codes_and_nets(tiny: Dataset) -> None:
    t = run(
        tiny,
        q1("valid", exclude_codes=[3], nets=[{"label": "Yes or Maybe", "codes": [1, 3]}]),
    )
    assert t.bases[TOTAL].unweighted == 6  # Maybe respondent removed from base
    v = vals(t)
    assert "Maybe" not in v
    assert v["Yes or Maybe"] == pytest.approx(50)  # only code 1 left in base


def test_net_placement_and_indent(tiny: Dataset) -> None:
    t = run(tiny, q1("valid", nets=[{"label": "Yes/No", "codes": [1, 2]}]))
    assert [r.label for r in t.rows] == ["Yes/No", "Yes", "No", "Maybe"]
    assert [r.indent for r in t.rows] == [0, 1, 1, 0]
    assert vals(t)["Yes/No"] == pytest.approx(600 / 7)


def test_explicit_rows_must_cover_base(tiny: Dataset) -> None:
    t = run(tiny, q1("valid", rows=[{"label": "Yes", "codes": [1]}, {"label": "No", "codes": [2]}]))
    assert any(f.rule_id == "DATA-CODE-001" and f.severity == Severity.ERROR for f in t.findings)


@pytest.mark.rules("TAB-MR-001", "TAB-NET-001")
def test_multi_dichotomy(tiny: Dataset) -> None:
    t = run(
        tiny,
        {
            "id": "Q2",
            "title": "Brands",
            "kind": "multi",
            "mr_set": "brands",
            "base": {"definition": "answering", "label": "Answering"},
            "nets": [{"label": "X or Y", "items": ["M1", "M2"]}],
        },
    )
    assert t.bases[TOTAL].unweighted == 8
    v = vals(t)
    assert v["Brand X"] == pytest.approx(50)
    assert v["Brand Y"] == pytest.approx(37.5)
    assert v["Brand Z"] == pytest.approx(12.5)
    assert v["X or Y"] == pytest.approx(62.5)
    net = next(r for r in t.rows if r.row_type == "net").cells[TOTAL].count_unweighted
    assert net is not None and 4 <= net <= 7


def test_multi_total_base_has_not_answered(tiny: Dataset) -> None:
    t = run(
        tiny,
        {
            "id": "Q2",
            "title": "Brands",
            "kind": "multi",
            "mr_set": "brands",
            "base": {"definition": "total", "label": "All"},
        },
    )
    assert vals(t)["Not answered"] == pytest.approx(20)
    assert vals(t)["Brand X"] == pytest.approx(40)


def test_multi_response_base(tiny: Dataset) -> None:
    t = run(
        tiny,
        {
            "id": "Q2",
            "title": "Brands",
            "kind": "multi",
            "mr_set": "brands",
            "percent_base": "responses",
            "base": {"definition": "answering", "label": "Answering"},
        },
    )
    v = vals(t)  # 4 + 3 + 1 = 8 mentions
    assert v["Brand X"] == pytest.approx(50) and v["Brand Z"] == pytest.approx(12.5)
    assert sum(x or 0 for x in v.values()) == pytest.approx(100)


@pytest.mark.rules("MOD-NPS-001", "MOD-NPS-002")
def test_nps(tiny: Dataset) -> None:
    t = run(
        tiny,
        {
            "id": "R",
            "title": "NPS",
            "kind": "nps",
            "variable": "R",
            "base": {"definition": "valid", "label": "Valid"},
        },
    )
    v = vals(t)
    assert t.bases[TOTAL].unweighted == 8
    assert v["Promoters (9-10)"] == pytest.approx(37.5)
    assert v["Passives (7-8)"] == pytest.approx(25)
    assert v["Detractors (0-6)"] == pytest.approx(37.5)
    assert v["Net Promoter Score"] == pytest.approx(0)


def test_nps_rejects_off_scale(tiny: Dataset) -> None:
    with pytest.raises(TabulationError, match="0-10"):
        run(
            tiny,
            {
                "id": "Q1",
                "title": "bad",
                "kind": "nps",
                "variable": "w",
                "base": {"definition": "valid", "label": "v"},
            },
        )


@pytest.mark.rules("MOD-FUN-001", "MOD-FUN-002")
def test_funnel_conversion_and_leak(tiny: Dataset) -> None:
    t = run(
        tiny,
        {
            "id": "F",
            "title": "Funnel",
            "kind": "funnel",
            "stages": [
                {"label": "Aware", "filter": eq("A", 1)},
                {"label": "Consider", "filter": eq("C", 1)},
            ],
            "funnel_stage_base": "total",
            "funnel_nested": True,
            "base": {"definition": "total", "label": "All"},
        },
    )
    v = vals(t)
    # nested: rid 9 considers without awareness, so counts only at Aware: Consider = 4/10
    assert v["Aware"] == pytest.approx(70) and v["Consider"] == pytest.approx(40)
    assert v["Conversion: Aware → Consider"] == pytest.approx(400 / 7)
    (f,) = t.findings
    assert f.rule_id == "MOD-FUN-002" and f.severity == Severity.INFO and f.details["count"] == 1
    assert any("counted only at earlier stages" in n for n in t.notes)


def test_funnel_not_nested_keeps_raw_stages(tiny: Dataset) -> None:
    t = run(
        tiny,
        {
            "id": "F",
            "title": "Funnel",
            "kind": "funnel",
            "stages": [
                {"label": "Aware", "filter": eq("A", 1)},
                {"label": "Consider", "filter": eq("C", 1)},
            ],
            "funnel_stage_base": "total",
            "funnel_nested": False,
            "base": {"definition": "total", "label": "All"},
        },
    )
    assert vals(t)["Consider"] == pytest.approx(50)
    assert t.findings[0].details == {"stage": 2, "count": 1, "nested": False}


def test_derived_variable_does_not_touch_raw(tiny: Dataset) -> None:
    before = tiny.df.copy()
    spec = bind_approval(
        spec_dict(
            [q1("valid", variable="yes_flag")],
            derived=[
                {
                    "name": "yes_flag",
                    "label": "Said yes",
                    "expr": {"op": "case", "when": [[eq("Q1", 1), 1]], "else": 0},
                    "value_labels": {"1": "Yes", "0": "No"},
                }
            ],
        )
    )
    ctx = prepare(tiny, spec)
    t = tabulate(ctx, spec.tables[0])
    assert vals(t)["Yes"] == pytest.approx(30)  # case gives 0 to blanks/DK: 3 of 10
    pd.testing.assert_frame_equal(tiny.df, before)
    assert ctx.transform_log[0]["op"] == "derive"


# ----------------------------------------------------------------- properties


def _ds(codes: list[float | None], groups: list[int], weights: list[float]) -> Dataset:
    df = pd.DataFrame({"rid": range(len(codes)), "g": groups, "Q1": codes, "w": weights})
    meta = DatasetMeta(
        source_path="mem",
        source_format="csv",
        codebook_path="in-memory metadata",
        sha256="0",
        n_rows=len(df),
        n_cols=4,
        variables=(
            VariableMeta(name="rid"),
            VariableMeta(name="g"),
            VariableMeta(name="Q1", value_labels={1.0: "a", 2.0: "b", 3.0: "c"}),
            VariableMeta(name="w"),
        ),
    )
    return Dataset(df=df.astype({"Q1": float}), meta=meta)


rows_st = st.lists(
    st.tuples(st.sampled_from([1.0, 2.0, 3.0, None]), st.sampled_from([1, 2]), st.floats(0.1, 5)),
    min_size=1,
    max_size=60,
)


@settings(max_examples=60, deadline=None)
@given(rows_st)
def test_valid_single_columns_sum_to_100(data: list[tuple[float | None, int, float]]) -> None:
    ds = _ds([d[0] for d in data], [d[1] for d in data], [d[2] for d in data])
    t = run(ds, q1("valid"), weighting={"variable": "w", "description": "w"})
    for c in t.columns:
        if t.bases[c.id].unweighted:
            s = sum(r.cells[c.id].value or 0 for r in t.rows)
            assert s == pytest.approx(100)


@settings(max_examples=60, deadline=None)
@given(rows_st)
def test_unit_weights_equal_unweighted(data: list[tuple[float | None, int, float]]) -> None:
    ds = _ds([d[0] for d in data], [d[1] for d in data], [1.0] * len(data))
    a = run(ds, q1("total"), weighting={"variable": "w", "description": "w"})
    b = run(ds, q1("total"))
    for ra, rb in zip(a.rows, b.rows, strict=True):
        for cid in ra.cells:
            assert ra.cells[cid].value == pytest.approx(rb.cells[cid].value, nan_ok=True)


@settings(max_examples=40, deadline=None)
@given(rows_st, st.randoms())
def test_row_order_invariance(data: list[tuple[float | None, int, float]], rnd: Any) -> None:
    shuffled = list(data)
    rnd.shuffle(shuffled)
    kw = {"weighting": {"variable": "w", "description": "w"}}
    a = run(_ds(*map(list, zip(*data, strict=True))), q1("answering"), **kw)  # type: ignore[arg-type]
    b = run(_ds(*map(list, zip(*shuffled, strict=True))), q1("answering"), **kw)  # type: ignore[arg-type]
    for ra, rb in zip(a.rows, b.rows, strict=True):
        for cid in ra.cells:
            x, y = ra.cells[cid].value, rb.cells[cid].value
            assert (x is None and y is None) or np.isclose(x, y)  # type: ignore[arg-type]


def test_numeric_valid_base_excludes_declared_missing(tiny) -> None:  # type: ignore[no-untyped-def]
    """Valid base on a numeric table drops user-missing codes; answering base keeps them."""
    ds = tiny
    var = "R"
    vm = ds.meta.var(var)
    assert vm.missing_values, "fixture must declare a missing code on R"
    miss = set(vm.missing_values)
    vals = ds.df[var]
    n_valid = int((vals.notna() & ~vals.isin(miss)).sum())
    n_answer = int(vals.notna().sum())
    assert n_valid < n_answer
    out = {}
    for d in ("valid", "answering"):
        tbl = {
            "id": "N",
            "title": "R",
            "kind": "numeric",
            "variable": var,
            "base": {"definition": d, "label": d},
        }
        s = spec_dict([tbl], spec_approval={"approved_by": "Tester", "date": "2026-12-09"})
        out[d] = run_pipeline(bind_approval(s), ds).results[0].bases["TOTAL"].unweighted
    assert out == {"valid": n_valid, "answering": n_answer}
