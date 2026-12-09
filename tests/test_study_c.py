"""Study C (hostile ingest): every planted defect is reported in one pass, with respondent IDs,
and the run is refused. Expected findings were written by the red team from the rulebook."""

from __future__ import annotations

import json
from pathlib import Path

import pytest

from tabwright.io import load
from tabwright.io.readers import Dataset
from tabwright.pipeline import RunBlocked, run
from tabwright.profile.core import profile_dataset
from tabwright.rules.engine import RuleEngine
from tabwright.rules.findings import Finding, Severity
from tabwright.spec.models import TabSpec
from tests.approved import bind_approval

C = Path(__file__).resolve().parents[1] / "benchmarks" / "synthetic" / "study_c_hostile_ingest"
EXPECTED = json.loads((C / "expected.json").read_text())

# expected check -> (rule id, accepted severities, target). Severity stricter than expected is
# accepted where noted: negative weights block the run outright.
MAP: dict[str, tuple[str, set[Severity], str | None]] = {
    "duplicate_id": ("DATA-ID-001", {Severity.ERROR}, None),
    "missing_id": ("DATA-ID-001", {Severity.ERROR}, None),
    "negative_weight": ("DATA-WGT-001", {Severity.ERROR, Severity.BLOCKER}, None),
    "missing_weight": ("DATA-WGT-001", {Severity.ERROR}, None),
    "zero_weight": ("DATA-WGT-001", {Severity.WARNING}, None),
    "out_of_codeframe_banner_variable": ("DATA-CODE-001", {Severity.WARNING}, "gender"),
    "routing_violation_answered_outside_filter": ("QST-ROUTE-001", {Severity.ERROR}, "Q1"),
    "routing_item_nonresponse": ("QST-ROUTE-001", {Severity.WARNING}, "Q1"),
    "undeclared_dk_in_scale": ("QST-SCALE-001", {Severity.BLOCKER}, "Q2"),
    "sentinel_in_numeric": ("DATA-MISS-003", {Severity.REVIEW}, "Q3"),
    "nps_not_0_10": ("MOD-NPS-002", {Severity.BLOCKER}, "T_NPS"),
    "dichotomy_unexpected_value": ("QST-MR-005", {Severity.WARNING}, "Q5_2"),
    "category_mr_repeated_code": ("TAB-MR-003", {Severity.WARNING}, "Q6"),
    "codebook_variable_missing_in_data": ("QST-MAP-001", {Severity.ERROR}, "Q8"),
    "data_column_missing_in_codebook": ("QST-MAP-001", {Severity.WARNING}, "Q9_extra"),
    "mr_member_unresolved": ("QST-MR-001", {Severity.ERROR}, "Q10"),
}
NOT_HERE = {  # covered elsewhere
    "funnel_nesting_violation": "tests/test_tab_engine.py funnel tests (MOD-FUN-002)",
    "formula_injection_label": "tests/test_adversarial.py::test_adv26_27_injected_labels_stay_data",
    "prompt_injection_label": "LLM layer; see benchmarks/adversarial/ADV-25_run.md",
}


@pytest.fixture(scope="module")
def ds() -> Dataset:
    return load(C / "data.csv", codebook=C / "codebook.csv")


@pytest.fixture(scope="module")
def spec() -> TabSpec:
    return bind_approval({
        "project": {"id": "c", "title": "Study C", "sample_design": "non_probability"},
        "data": {"path": "data.csv", "id_variable": "resp_id"},
        "weighting": {"variable": "weight", "description": "supplied weight"},
        "routing": [{"variables": ["Q1"], "asked_if": {"op": "eq", "args": [{"var": "S1"}, 1]},
                     "source": "Q1. (Ask if S1=1)"}],
        "tables": [
            {"id": "T_Q2", "title": "Q2", "kind": "single", "variable": "Q2",
             "base": {"definition": "valid", "label": "All answering"}, "statistics": ["mean"]},
            {"id": "T_NPS", "title": "Q4 NPS", "kind": "nps", "variable": "Q4",
             "base": {"definition": "valid", "label": "All answering"}},
        ],
        "spec_approval": {"approved_by": "Red Team", "date": "2026-12-09"},
    })  # fmt: skip


@pytest.fixture(scope="module")
def findings(ds: Dataset, spec: TabSpec) -> list[Finding]:
    prof = profile_dataset(ds, id_variable="resp_id", weight_variables=["weight"])
    return [*prof.findings, *RuleEngine().evaluate(spec, ds).findings]


def test_every_expected_check_is_classified() -> None:
    assert {f["check"] for f in EXPECTED["findings"]} == set(MAP) | set(NOT_HERE)


@pytest.mark.rules(
    "QST-MR-001",
    "QST-SCALE-001",
    "TAB-MR-003",
    "QST-MR-005",
    "DATA-MISS-003",
    "QST-ROUTE-001",
    "DATA-ID-001",
    "DATA-WGT-001",
    "QST-MAP-001",
)
@pytest.mark.parametrize("item", EXPECTED["findings"], ids=lambda f: f["check"])
def test_reported(item: dict, findings: list[Finding]) -> None:
    if item["check"] in NOT_HERE:
        pytest.skip(NOT_HERE[item["check"]])
    rule, sevs, target = MAP[item["check"]]
    hits = [f for f in findings if f.rule_id == rule and f.severity in sevs
            and (target is None or f.target == target)]  # fmt: skip
    assert hits, f"{item['check']}: no {rule} {sevs} finding on {target}"
    want = item.get("ids")
    if want:
        got = {int(x) for f in hits for x in (f.details.get("ids") or [])}
        assert set(want) <= got, f"{item['check']}: ids {want} not all reported ({sorted(got)})"
    if item["check"] == "missing_id":
        rows = {r - 1 for f in hits for r in f.details.get("rows", [])}
        assert set(item["data_row_index_0based"]) <= rows


def test_run_refused(ds: Dataset, spec: TabSpec) -> None:
    with pytest.raises(RunBlocked) as e:
        run(spec, ds)
    msg = str(e.value).lower()
    for reason in ("negative", "more than once", "no id", "missing or non-numeric"):
        assert reason in msg, reason
