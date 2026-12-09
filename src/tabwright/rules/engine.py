"""Rule engine: binds rulebook YAML to the engine's named checks, applies a methodology profile,
and records researcher overrides.

Precedence (highest first):
1. Mandatory rules (mandatory_methodological, mandatory_data_integrity) and any rule whose
   automation.overridable is false: always run, severity fixed, cannot be overridden or disabled.
   A BLOCKER finding is never overridable, whatever its rule's class.
2. Spec approvals (researcher overrides of named non-mandatory rules), recorded in the audit.
3. Methodology / agency / client profile: may disable or change the severity of configurable
   rules only.
4. Rulebook defaults.

An LLM never reaches this layer except through the spec file, which Python validates first.
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import yaml

from tabwright.io.readers import Dataset
from tabwright.paths import rulebook_dir
from tabwright.rules.checks import REGISTRY, CheckContext
from tabwright.rules.findings import Finding, Severity
from tabwright.spec.models import TabSpec

MANDATORY = {"mandatory_methodological", "mandatory_data_integrity"}
PROFILE_ADJUSTABLE = {"configurable_preference", "client_convention", "recommended_practice"}


class RuleEngineError(ValueError):
    pass


@dataclass(frozen=True)
class Rule:
    id: str
    title: str
    rule_class: str
    severity: Severity
    mode: str
    check: str | None
    overridable: bool
    review_status: str

    @property
    def mandatory(self) -> bool:
        return self.rule_class in MANDATORY or not self.overridable


@dataclass
class RuleProfile:
    id: str = "default"
    version: str = "0"
    disable: list[str] = field(default_factory=list)
    severity: dict[str, Severity] = field(default_factory=dict)


@dataclass
class Evaluation:
    findings: list[Finding]
    checks_run: list[str]
    rules_disabled: list[str]
    overrides_applied: list[dict[str, Any]]
    overrides_refused: list[dict[str, Any]]
    profile: str


def load_rules(root: Path | None = None) -> dict[str, Rule]:
    root = root or rulebook_dir()
    rules: dict[str, Rule] = {}
    for f in sorted((root / "rules").rglob("*.yaml")):
        d = yaml.safe_load(f.read_text(encoding="utf-8"))
        a = d.get("automation") or {}
        rules[d["id"]] = Rule(
            id=d["id"],
            title=d["title"],
            rule_class=d["rule_class"],
            severity=Severity(d["severity"]),
            mode=a.get("mode", ""),
            check=a.get("check"),
            overridable=bool(a.get("overridable", False)),
            review_status=d.get("review_status", ""),
        )
    return rules


def load_rule_profile(name_or_path: str | None, root: Path | None = None) -> RuleProfile:
    if not name_or_path or name_or_path == "default":
        return RuleProfile()
    p = Path(name_or_path)
    if not p.suffix:
        p = (root or rulebook_dir()) / "profiles" / "methodology" / f"{name_or_path}.yaml"
    if not p.is_file():
        raise RuleEngineError(f"Rule profile not found: {p}")
    d = yaml.safe_load(p.read_text(encoding="utf-8")) or {}
    unknown = set(d) - {"id", "version", "description", "disable", "severity"}
    if unknown:
        raise RuleEngineError(f"Unknown rule profile keys {sorted(unknown)} in {p}")
    return RuleProfile(
        id=str(d.get("id", p.stem)),
        version=str(d.get("version", "0")),
        disable=list(d.get("disable") or []),
        severity={k: Severity(v) for k, v in (d.get("severity") or {}).items()},
    )


class RuleEngine:
    def __init__(self, rules: dict[str, Rule] | None = None, profile: RuleProfile | None = None):
        self.rules = rules if rules is not None else load_rules()
        self.profile = profile or RuleProfile()
        self._validate_binding()
        self._validate_profile()

    def _validate_binding(self) -> None:
        for name, (rule_id, _) in REGISTRY.items():
            r = self.rules.get(rule_id)
            if r is None:
                raise RuleEngineError(f"check {name} bound to unknown rule {rule_id}")
            if r.check != name:
                raise RuleEngineError(
                    f"rule {rule_id} names check {r.check!r}, engine has {name!r}"
                )

    def _validate_profile(self) -> None:
        for rid in [*self.profile.disable, *self.profile.severity]:
            r = self.rules.get(rid)
            if r is None:
                raise RuleEngineError(f"profile {self.profile.id}: unknown rule {rid}")
            if r.mandatory or r.rule_class not in PROFILE_ADJUSTABLE:
                raise RuleEngineError(
                    f"profile {self.profile.id}: rule {rid} ({r.rule_class}) cannot be changed "
                    "by a profile"
                )

    def coverage(self) -> dict[str, list[str]]:
        """Which deterministic rules have an executable pre-run check here (others run inside the
        tabulation/QA layers or are not yet implemented)."""
        bound = {rid for rid, _ in REGISTRY.values()}
        det = [r for r in self.rules.values() if r.mode == "python_deterministic"]
        return {
            "prerun_bound": sorted(bound),
            "deterministic_elsewhere_or_pending": sorted(r.id for r in det if r.id not in bound),
        }

    def evaluate(self, spec: TabSpec, ds: Dataset, for_run: bool = True) -> Evaluation:
        ctx = CheckContext(spec=spec, ds=ds, for_run=for_run)
        disabled = set(self.profile.disable)
        approvals = {a.rule_id: a for a in spec.approvals}
        findings: list[Finding] = []
        ran: list[str] = []
        applied: list[dict[str, Any]] = []
        refused: list[dict[str, Any]] = []

        for rid, a in approvals.items():
            r = self.rules.get(rid)
            if r is None or r.mandatory:
                why = "unknown rule" if r is None else "mandatory rule cannot be overridden"
                refused.append({"rule_id": rid, "reason": why, "approved_by": a.approved_by})
                findings.append(
                    Finding(
                        rule_id="CTX-APPR-001",
                        severity=Severity.ERROR,
                        message=f"Override of {rid} refused: {why}",
                        target=f"approvals.{rid}",
                    )
                )

        for name, (rid, fn) in REGISTRY.items():
            rule = self.rules[rid]
            if rid in disabled:
                continue
            ran.append(name)
            for f in fn(ctx):
                f2 = f
                if f.rule_id in self.profile.severity:
                    f2 = f2.model_copy(update={"severity": self.profile.severity[f.rule_id]})
                appr = approvals.get(f.rule_id)
                frule = self.rules.get(f.rule_id, rule)
                if (
                    appr is not None
                    and not frule.mandatory
                    and f2.severity != Severity.BLOCKER  # never overridable: cannot run safely
                    and (not appr.target or appr.target == f.target)
                ):
                    f2 = f2.model_copy(
                        update={
                            "overridden": True,
                            "override_reason": (
                                f"{appr.reason} (approved by {appr.approved_by}, {appr.date})"
                            ),
                        }
                    )
                    applied.append({**appr.model_dump(), "rule_id": f.rule_id, "target": f.target})
                findings.append(f2)
        return Evaluation(
            findings=findings,
            checks_run=ran,
            rules_disabled=sorted(disabled),
            overrides_applied=applied,
            overrides_refused=refused,
            profile=f"{self.profile.id}@{self.profile.version}",
        )
