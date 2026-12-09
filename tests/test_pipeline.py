import numpy as np
import pandas as pd
import pytest

from tabwright.io import Dataset, DatasetMeta, VariableMeta
from tabwright.pipeline import RunBlocked, run
from tabwright.spec.models import TabSpec
from tabwright.stats.basic import adjust_pvalues
from tabwright.stats.sigtest import proportion_test
from tests.approved import bind_approval

from .conftest import eq

APPROVAL = {"approved_by": "Test Researcher", "date": "2026-12-09"}


def big() -> Dataset:
    rng = np.random.default_rng(7)
    n = 900
    region = rng.integers(1, 4, n)  # 3 regions
    p = np.select([region == 1, region == 2], [0.30, 0.45], 0.38)
    q = np.where(rng.random(n) < p, 1.0, 2.0)
    score = np.clip(np.round(rng.normal(6 + region * 0.4, 2)), 0, 10)
    w = rng.choice([0.6, 1.0, 1.7], n)
    df = pd.DataFrame({"rid": range(n), "region": region, "Q": q, "S": score, "w": w})
    meta = DatasetMeta(
        source_path="mem", source_format="csv", sha256="x", n_rows=n, n_cols=5,
        codebook_path="in-memory metadata",
        variables=(
            VariableMeta(name="rid"), VariableMeta(name="region"),
            VariableMeta(name="Q", value_labels={1.0: "Yes", 2.0: "No"}),
            VariableMeta(name="S"), VariableMeta(name="w"),
        ),
    )  # fmt: skip
    return Dataset(df=df, meta=meta)


def spec(**over):  # type: ignore[no-untyped-def]
    s = {
        "project": {"id": "big", "title": "Big", "sample_design": "probability"},
        "data": {"path": "mem", "id_variable": "rid"},
        "weighting": {"variable": "w", "description": "design weight"},
        "banner": {"groups": [{"id": "reg", "label": "Region", "columns": [
            {"id": f"R{i}", "label": f"Region {i}", "filter": eq("region", i)} for i in (1, 2, 3)
        ]}]},
        "tables": [
            {"id": "T1", "title": "Q", "kind": "single", "variable": "Q",
             "base": {"definition": "valid", "label": "All"}},
            {"id": "T2", "title": "Score", "kind": "numeric", "variable": "S",
             "base": {"definition": "valid", "label": "All"}},
        ],
        "spec_approval": APPROVAL,
    }  # fmt: skip
    s.update(over)
    return bind_approval(s)


@pytest.mark.rules("STAT-MC-001", "RPT-LET-001")
def test_letters_match_direct_tests_with_bh() -> None:
    ds = big()
    out = run(spec(), ds)
    t1 = out.results[0]
    yes = next(r for r in t1.rows if r.label == "Yes")
    df, w = ds.df, ds.df["w"].to_numpy()
    y = (df["Q"] == 1).to_numpy()
    cols = {c: (df["region"] == i).to_numpy() for i, c in ((1, "R1"), (2, "R2"), (3, "R3"))}
    pairs = [("R1", "R2"), ("R1", "R3"), ("R2", "R3")]
    raw = [proportion_test(y, w, cols[a], cols[b]) for a, b in pairs]
    adj = adjust_pvalues([r.pvalue for r in raw], "bh")
    letter = {"R1": "A", "R2": "B", "R3": "C"}
    expect: dict[str, set[str]] = {c: set() for c in cols}
    for (a, b), r, q in zip(pairs, raw, adj, strict=True):
        if q < 0.05:
            hi, lo = (a, b) if r.estimate_a > r.estimate_b else (b, a)
            expect[hi].add(letter[lo])
    for c in cols:
        assert set(yes.cells[c].sig_letters) == expect[c]
        assert yes.cells[c].tested
    assert any(expect.values())  # the data is built so at least one difference shows
    assert yes.cells["R1"].pvalues_adjusted["R2"] == pytest.approx(adj[0])


def test_numeric_table_gets_stats_and_mean_letters() -> None:
    out = run(spec(), big())
    t2 = out.results[1]
    labels = [r.label for r in t2.rows]
    assert labels[:4] == ["Mean", "Median", "Standard deviation", "Standard error"]
    mean = t2.rows[0]
    assert "A" in mean.cells["R3"].sig_letters  # region 3 scores ~0.8 higher than region 1


def test_unapproved_spec_blocked() -> None:
    s = spec(spec_approval=None)
    with pytest.raises(RunBlocked, match="approver"):
        run(s, big())


def test_unknown_variable_blocked() -> None:
    bad = spec().model_dump()
    bad["tables"][0]["variable"] = "NOPE"
    with pytest.raises(RunBlocked, match="NOPE"):
        run(bind_approval(bad), big())


def test_census_switches_tests_off() -> None:
    s = spec(project={"id": "big", "title": "Big", "sample_design": "census"})
    out = run(s, big())
    assert all(not c.sig_letters for r in out.results[0].rows for c in r.cells.values())
    assert any(f.rule_id == "CTX-SAMP-004" for f in out.findings)


def test_results_deterministic() -> None:
    a = run(spec(), big()).results_json()
    b = run(spec(), big()).results_json()
    assert a == b


def test_banner_defined_by_table_variable_not_tested() -> None:
    """A table of Q against a banner built from Q is circular: no letters, reason recorded."""
    s = spec().model_dump()
    s["spec_approval"] = APPROVAL  # editing an approved spec needs a new approval
    s["banner"]["groups"].append(
        {"id": "qgrp", "label": "Q", "columns": [
            {"id": "qy", "label": "Yes", "filter": eq("Q", 1)},
            {"id": "qn", "label": "No", "filter": eq("Q", 2)},
        ]}
    )  # fmt: skip
    out = run(bind_approval(s), big())
    yes = next(r for r in out.results[0].rows if r.label == "Yes")
    assert yes.cells["qy"].sig_letters == "" and not yes.cells["qy"].tested
    assert "column defined" in yes.cells["qy"].not_tested_reason
    # the numeric table on S is unaffected by the Q group
    mean = out.results[1].rows[0]
    assert mean.cells["qy"].tested


@pytest.mark.rules("CTX-APPR-001")
def test_spec_edited_after_approval_blocked() -> None:
    d = spec().model_dump(mode="json")
    d["tables"][0]["base"]["filter"] = eq("region", 1)  # a material change after approval
    with pytest.raises(RunBlocked, match="changed after it was approved"):
        run(TabSpec.model_validate(d), big())


@pytest.mark.rules("CTX-APPR-001")
def test_unbound_approval_blocked() -> None:
    d = spec().model_dump(mode="json")
    d["spec_approval"].pop("spec_sha256")
    with pytest.raises(RunBlocked, match="not bound"):
        run(TabSpec.model_validate(d), big())
