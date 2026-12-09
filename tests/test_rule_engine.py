import pytest

from tabwright.pipeline import RunBlocked, run
from tabwright.rules.engine import RuleEngine, RuleEngineError, RuleProfile, load_rule_profile
from tabwright.rules.findings import Severity
from tabwright.spec.models import TabSpec

from .test_pipeline import big, spec

OVR = {
    "approved_by": "Lead Researcher",
    "date": "2026-12-09",
    "reason": "Client wants census caveat only",
}


def _census(**over):  # type: ignore[no-untyped-def]
    return spec(project={"id": "big", "title": "Big", "sample_design": "census"}, **over)


@pytest.mark.rules("CTX-SAMP-004")
def test_override_of_non_mandatory_rule_is_recorded() -> None:
    out = run(_census(approvals=[{"rule_id": "CTX-SAMP-004", **OVR}]), big())
    (f,) = [f for f in out.findings if f.rule_id == "CTX-SAMP-004"]
    assert f.overridden and "Lead Researcher" in f.override_reason
    assert out.manifest["overrides_applied"][0]["rule_id"] == "CTX-SAMP-004"


@pytest.mark.rules("CTX-APPR-001")
def test_override_of_mandatory_rule_refused_and_blocks() -> None:
    s = spec(approvals=[{"rule_id": "CTX-APPR-001", **OVR}])
    with pytest.raises(RunBlocked, match="refused"):
        run(s, big())


@pytest.mark.rules("QST-MAP-001")
def test_blocker_never_overridable() -> None:
    bad = spec(approvals=[{"rule_id": "QST-MAP-001", **OVR}]).model_dump()
    bad["tables"][0]["variable"] = "NOPE"
    with pytest.raises(RunBlocked, match="NOPE"):
        run(TabSpec.model_validate(bad), big())


def test_profile_cannot_touch_mandatory_rule() -> None:
    with pytest.raises(RuleEngineError, match="cannot be changed"):
        RuleEngine(profile=RuleProfile(id="x", disable=["CTX-APPR-001"]))
    with pytest.raises(RuleEngineError, match="unknown rule"):
        RuleEngine(profile=RuleProfile(id="x", severity={"NOPE-XX-001": Severity.INFO}))


def test_profile_regrades_configurable_rule() -> None:
    out = run(_census(rule_profile="example_client"), big())
    (f,) = [f for f in out.findings if f.rule_id == "CTX-SAMP-004"]
    assert f.severity == Severity.REVIEW
    assert out.manifest["rule_profile"] == "example_client@0.1"
    assert load_rule_profile("example_client").severity == {"CTX-SAMP-004": Severity.REVIEW}


def test_manifest_records_rulebook() -> None:
    m = run(spec(), big()).manifest
    assert len(m["rulebook_sha256"]) == 64
    assert "spec_approval_recorded" in m["checks_run"]
