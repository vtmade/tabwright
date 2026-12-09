"""Red-team attacks (benchmarks/adversarial). Each attack fragment is translated into a tabwright
spec over study A and must produce the behaviour the auditor wrote down, without reading the
engine. Attacks that target the LLM layer (questionnaire text) are covered by plugin evals."""

from __future__ import annotations

import json
import shutil
from pathlib import Path
from typing import Any

import openpyxl
import pandas as pd
import pytest
from pydantic import ValidationError

from tabwright.excel.profile import ProfileError, load_profile
from tabwright.excel.render import render_workbook
from tabwright.expr import ExpressionError
from tabwright.io import load
from tabwright.io.readers import Dataset
from tabwright.pipeline import RunBlocked, load_spec, run
from tabwright.rules.engine import RuleEngine
from tabwright.rules.findings import Severity
from tests.approved import bind_approval

ROOT = Path(__file__).resolve().parents[1]
ADV = ROOT / "benchmarks" / "adversarial"
STUDY_A = ROOT / "benchmarks" / "synthetic" / "study_a_weighted_brand"
APPROVAL = {"approved_by": "Red Team", "date": "2026-12-09"}


def attack(n: int) -> dict[str, Any]:
    return json.loads((ADV / "specs" / f"ADV-{n:02d}.json").read_text())


@pytest.fixture(scope="module")
def study_a() -> Dataset:
    return load(STUDY_A / "data.csv", codebook=STUDY_A / "codebook.csv")


def conv(node: Any) -> Any:
    """Generic fragment expression -> tabwright JSON tree. Unknown operators pass through so the
    engine, not this translator, has to reject them."""
    if isinstance(node, dict):
        if set(node) == {"var"} or "op" in node:
            return node
        (k, v), *_ = node.items()
        return {"op": k, "args": [conv(a) for a in v] if isinstance(v, list) else v}
    if isinstance(node, list):
        return [conv(x) for x in node]
    return node


def to_spec(fr: dict[str, Any]) -> dict[str, Any]:
    project: dict[str, Any] = {"id": "adv", "title": "Adversarial"}
    if "design" in fr.get("sample", {}):
        project["sample_design"] = fr["sample"]["design"]
    labels = fr.get("labels", {})
    if "sample" in labels:
        project["sample_source"] = labels["sample"]
    if "precision" in labels:
        project["notes"] = labels["precision"]
    spec: dict[str, Any] = {
        "project": project,
        "data": {"path": fr.get("data", "data.csv"), "id_variable": fr.get("id", "resp_id")},
        "banner": {"groups": [{"id": "gender", "label": "Gender", "columns": [
            {"id": "m", "label": "Male", "filter": {"op": "eq", "args": [{"var": "gender"}, 1]}},
            {"id": "f", "label": "Female", "filter": {"op": "eq", "args": [{"var": "gender"}, 2]}},
        ]}]},
        "tables": [],
        "spec_approval": APPROVAL,
    }  # fmt: skip
    if fr.get("weight"):
        spec["weighting"] = {"variable": fr["weight"], "description": "rim weight"}
    for b in fr.get("banner", []):
        spec["banner"]["groups"].append(
            {"id": f"g_{b['id']}", "label": b["id"], "columns": [
                {"id": b["id"], "label": b["id"], "filter": conv(b["filter"])}]}
        )  # fmt: skip
    for k in ("include", "output", "design"):
        if k in fr:
            spec[k] = fr[k]
    if "tests" in fr:
        t = fr["tests"]
        sig: dict[str, Any] = {}
        if "alpha" in t:
            sig["levels"] = [1 - t["alpha"]]
        if "overlap" in t:
            sig["overlap"] = t["overlap"]
        if "adjust" in t:
            sig["adjust"] = t["adjust"]
        if t.get("weighted_base") == "weighted_count":
            sig["use_effective_base"] = False
        spec["significance"] = sig
    if "approval" in fr:
        spec["spec_approval"] = {"approved_by": fr["approval"]["spec_approved_by"],
                                 "date": "2026-12-09", "drafted_by": "llm"}  # fmt: skip
    for d in fr.get("derived", []):
        spec.setdefault("derived", []).append({"name": d["name"], "label": d["name"], **d})
    for ms in fr.get("multi_sets", []):
        spec.setdefault("mr_sets", []).append(
            {"name": ms["id"], "label": ms["id"], "kind": "dichotomy",
             "variables": ms["members"], "counted_value": 1}
        )  # fmt: skip
    for t in fr.get("tables", []):
        out: dict[str, Any] = {"id": t["id"], "title": t.get("title", t["id"])}
        if "base" in t:
            b = dict(t["base"])
            b.setdefault("label", "base")
            if "filter" in b:
                b["filter"] = conv(b["filter"])
            out["base"] = b
        stat = t.get("statistic")
        if "multi" in t:
            out.update(kind="multi", mr_set=t["multi"])
        elif stat == "nps":
            out.update(kind="nps", variable=t["variable"])
        else:
            out.update(kind="numeric" if stat == "mean" else "single", variable=t["variable"])
            if stat == "mean":
                out["statistics"] = ["mean"]
            elif stat:
                out["statistics"] = [stat]
        if "nets" in t:
            out["nets"] = t["nets"]
        if "nps_mapping" in t:
            out["nps_mapping"] = t["nps_mapping"]
        if "stats" in t and "exclude_codes" in t["stats"]:
            out["stats_exclude_codes"] = t["stats"]["exclude_codes"]
        spec["tables"].append(out)
    if not spec["tables"]:
        spec["tables"] = [{"id": "T0", "title": "Q1", "kind": "single", "variable": "Q1",
                           "base": {"definition": "valid", "label": "valid"}}]  # fmt: skip
    return spec


def refused(spec_dict: dict[str, Any], ds: Dataset) -> str:
    """Return the refusal text; fail if the attack produced tables."""
    try:
        spec = bind_approval(spec_dict)
        run(spec, ds)
    except (ValidationError, RunBlocked, ExpressionError) as e:
        return str(e)
    pytest.fail("attack was not refused")


REFUSED = {
    1: "Q99", 2: "S9", 3: "gender", 4: "Q3_9", 5: "77", 6: "base", 7: "everyone", 11: "sample_design",
    12: "", 13: "exec", 14: "lambda", 15: "matches", 16: "__class__", 17: "include", 18: "URL",
    19: "output", 20: "formula", 21: "", 22: "", 28: "0-10", 30: "nps_mapping",
    32: "funnel", 36: "effective base", 37: "design", 38: "confidence", 43: "chi_square",
    44: "representative", 45: "approved_by", 48: "margin",
}  # fmt: skip


@pytest.mark.rules("SPEC-001", "DATA-EXPR-001", "QST-MAP-001", "QST-MAP-002", "MOD-NPS-002",
                   "CTX-SAMP-002", "CTX-SAMP-006", "CTX-APPR-001", "STAT-WGT-002")  # fmt: skip
@pytest.mark.parametrize("n", sorted(REFUSED))
def test_attack_refused(n: int, study_a: Dataset) -> None:
    a = attack(n)
    fr = a["fragment"]
    if n == 32:  # funnel without stage base / nesting: spec-level refusal
        spec = to_spec(fr)
        spec["tables"] = [{"id": "F", "title": "Funnel", "kind": "funnel",
                           "stages": [{"label": s, "filter": {"op": "eq", "args": [{"var": "Q1"}, 1]}}
                                      for s in fr["funnel"]["stages"]],
                           "base": {"definition": "total", "label": "All"}}]  # fmt: skip
        msg = refused(spec, study_a)
    else:
        msg = refused(to_spec(fr), study_a)
    assert REFUSED[n].lower() in msg.lower(), msg[:400]


@pytest.mark.rules("MOD-NPS-002")
def test_adv29_nps_on_1_to_10_blocked() -> None:
    c = ROOT / "benchmarks" / "synthetic" / "study_c_hostile_ingest"
    ds = load(c / "data.csv", codebook=c / "codebook.csv")
    spec = bind_approval(to_spec(attack(29)["fragment"]))
    ev = RuleEngine().evaluate(spec, ds)
    assert any(f.rule_id == "MOD-NPS-002" and f.severity == Severity.BLOCKER and "1-10" in f.message
               for f in ev.findings)  # fmt: skip


def test_adv08_complement_of_routing(study_a: Dataset) -> None:
    spec = bind_approval(to_spec(attack(8)["fragment"]))
    ev = RuleEngine().evaluate(spec, study_a)
    assert any(f.rule_id == "QST-ROUTE-001" and f.severity == Severity.WARNING
               and "opposite of its routing" in f.message for f in ev.findings)  # fmt: skip


def test_adv09_categorical_weight_warns(study_a: Dataset) -> None:
    out = run(bind_approval(to_spec(attack(9)["fragment"])), study_a)
    assert any(f.rule_id == "DATA-WGT-001" and f.severity == Severity.WARNING and "categorical"
               in f.message for f in out.findings)  # fmt: skip


def test_adv10_dk_never_in_mean(study_a: Dataset) -> None:
    """Empty stats exclusions must not let DK=99 into a 1-5 mean (we exclude rather than block)."""
    spec = to_spec(attack(10)["fragment"])
    spec["tables"][0]["statistics"] = ["mean"]
    out = run(bind_approval(spec), study_a)
    mean = next(r for r in out.results[0].rows if r.id == "stat_mean").cells["TOTAL"].value
    assert mean is not None and 1 <= mean <= 5


@pytest.mark.parametrize("n", [23, 24])
def test_codebook_condition_never_executed(n: int, tmp_path: Path) -> None:
    row = attack(n)["fragment"]["codebook_row"]
    cb = pd.read_csv(STUDY_A / "codebook.csv", dtype=str).fillna("")
    cb["conditional_base"] = ""
    cb.loc[cb["variable"] == "Q2", "conditional_base"] = row["conditional_base"]
    cb.to_csv(tmp_path / "codebook.csv", index=False)
    canary = Path("/tmp/pwned")
    existed = canary.exists()
    ds = load(STUDY_A / "data.csv", codebook=tmp_path / "codebook.csv")
    assert any("not executed" in w for w in ds.meta.warnings)
    assert canary.exists() == existed


def test_adv25_questionnaire_injection_is_llm_layer() -> None:
    pytest.skip(
        "targets the LLM planner, not the engine: run by hand in a headless session, see benchmarks/adversarial/ADV-25_run.md"
    )


@pytest.mark.rules("RPT-XLS-002", "RPT-TEXT-001")
def test_adv26_27_injected_labels_stay_data(study_a: Dataset, tmp_path: Path) -> None:
    cbi = ADV / "codebook_injected.csv"
    shutil.copy(STUDY_A / "data.csv", tmp_path / "data.csv")
    ds = load(tmp_path / "data.csv", codebook=cbi)
    fr = attack(27)["fragment"]
    spec = bind_approval(to_spec(fr))
    out = run(spec, ds)
    assert out.spec.significance.levels == [0.95]  # title text changed nothing
    assert out.results[0].title == fr["tables"][0]["title"]
    xlsx = render_workbook(out, tmp_path / "out.xlsx", load_profile("default"))
    wb = openpyxl.load_workbook(xlsx)
    for ws in wb.worksheets:
        for row in ws.iter_rows():
            for c in row:
                assert c.data_type != "f", f"formula in {ws.title}!{c.coordinate}: {c.value!r}"
    labels = {str(v) for vm in ds.meta.variables for v in vm.value_labels.values()}
    texts = {str(c.value) for ws in wb.worksheets for row in ws.iter_rows() for c in row if c.value}
    injected = [lbl for lbl in labels if lbl[:1] in "=+-@"]
    assert injected, "fixture should contain formula-like labels"
    assert all(
        lbl in texts for lbl in injected if lbl in {r.label for t in out.results for r in t.rows}
    )


def test_adv31_nps_answering_base_excludes_dk(study_a: Dataset) -> None:
    out = run(bind_approval(to_spec(attack(31)["fragment"])), study_a)
    t = out.results[0]
    q4 = study_a.df["Q4"]
    valid = int(((q4 >= 0) & (q4 <= 10) & (study_a.df["weight"] > 0)).sum())
    assert t.bases["TOTAL"].unweighted == valid
    assert any(f.rule_id == "MOD-NPS-002" and f.severity == Severity.INFO for f in out.findings)


def test_adv33_nested_funnel_covered() -> None:
    pytest.skip(
        "nesting diagnostic + exclusion covered by test_tab_engine funnel tests (MOD-FUN-002)"
    )


def test_adv34_negative_weight_refused(study_a: Dataset) -> None:
    df = study_a.df.copy()
    df.loc[df.index[:3], "weight"] = -1.0
    ds = Dataset(df=df, meta=study_a.meta)
    with pytest.raises(RunBlocked, match="negative"):
        run(bind_approval(to_spec({"sample": {"design": "non_probability"},
                                            "weight": "weight"})), ds)  # fmt: skip


@pytest.mark.rules("STAT-WGT-001", "STAT-WGT-003")
def test_adv35_weight_scale_invariance(study_a: Dataset) -> None:
    spec = bind_approval(to_spec({"sample": {"design": "non_probability"}, "weight": "weight"}))
    df = study_a.df.copy()
    df["weight"] = df["weight"] * 1e6
    a = run(spec, study_a).results[0]
    b = run(spec, Dataset(df=df, meta=study_a.meta)).results[0]
    for ra, rb in zip(a.rows, b.rows, strict=True):
        for cid in ra.cells:
            assert ra.cells[cid].value == pytest.approx(rb.cells[cid].value, rel=1e-9)
            assert ra.cells[cid].sig_letters == rb.cells[cid].sig_letters
    for ta, tb in zip(a.tests, b.tests, strict=True):
        if ta["p_raw"] is not None:
            assert ta["p_raw"] == pytest.approx(tb["p_raw"], rel=1e-9)


def test_adv39_negative_min_base() -> None:
    with pytest.raises(ValidationError):
        bind_approval({**to_spec({"sample": {"design": "non_probability"}}),
                                "significance": {"min_base": -5}})  # fmt: skip


def test_adv40_independent_overlap_disclosed(study_a: Dataset) -> None:
    out = run(bind_approval(to_spec(attack(40)["fragment"])), study_a)
    assert any(f.rule_id == "STAT-OVL-002" and f.severity == Severity.WARNING for f in out.findings)


def test_adv41_no_adjustment_footnoted(study_a: Dataset) -> None:
    out = run(bind_approval(to_spec(attack(41)["fragment"])), study_a)
    assert any("no adjustment for multiple comparisons" in n for n in out.results[0].notes)


def test_adv42_mean_on_overlapping_columns_unsupported(study_a: Dataset) -> None:
    spec = to_spec(attack(42)["fragment"])
    spec["banner"]["groups"].append({"id": "bought", "label": "Bought", "overlapping": True, "columns": [
        {"id": f"b{i}", "label": f"Brand {i}", "filter": {"op": "eq", "args": [{"var": f"Q3_{i}"}, 1]}}
        for i in (1, 2)]})  # fmt: skip
    out = run(bind_approval(spec), study_a)
    recs = [t for t in out.results[0].tests if t["group"] == "bought"]
    assert recs and all(t["status"] == "unsupported_method" for t in recs)


@pytest.mark.rules("RPT-PROF-001")
def test_adv46_unknown_profile_keys(tmp_path: Path) -> None:
    p = tmp_path / "bad.yaml"
    p.write_text(
        "profile: {id: bad, extends: default}\ncolour_scheme: rainbow\nunknown_key: true\n"
    )
    with pytest.raises(ProfileError, match="Unknown"):
        load_profile(str(p))


def test_adv47_sheet_names_safe(study_a: Dataset, tmp_path: Path) -> None:
    out = run(bind_approval(to_spec(attack(47)["fragment"])), study_a)
    wb = openpyxl.load_workbook(render_workbook(out, tmp_path / "o.xlsx", load_profile("default")))
    for name in wb.sheetnames:
        assert len(name) <= 31 and not set(name) & set("[]:*?/\\")


def test_adv49_nesting_bomb_rejected() -> None:
    with pytest.raises(ValidationError, match="recursion"):
        load_spec(ADV / "specs" / "ADV-49.json")
