"""Validate the tabwright rulebook.

Usage:
    uv run python rulebook/tools/validate_rules.py           # validate only
    uv run python rulebook/tools/validate_rules.py --build  # writes build/requirement_to_rule.csv

Checks:
- every rulebook/rules/**/*.yaml loads and validates against rulebook/schema/rule.schema.json;
- rule IDs are unique and each file name equals its rule ID; the folder equals the domain;
- every source ID exists in research/source_register.csv and is not metadata-only
  (access_status full or partial);
- every related_rules ID exists;
- mandatory_* rules are not overridable; python_deterministic / post_qa_check rules name a check;
- rules without sources are expert_judgment with review_status needs_review;
- every requirement ID in the research files is implemented by a rule or listed in
  build/unmapped_requirements.md, and every implemented ID exists in the research files.
Prints counts by domain, class and severity. Exit code 1 on any error.
"""

from __future__ import annotations

import csv
import json
import re
import sys
from collections import Counter
from pathlib import Path

import yaml
from jsonschema import Draft202012Validator

ROOT = Path(__file__).resolve().parents[2]
RULES_DIR = ROOT / "rulebook" / "rules"
SCHEMA = ROOT / "rulebook" / "schema" / "rule.schema.json"
REGISTER = ROOT / "research" / "source_register.csv"
BUILD = ROOT / "rulebook" / "build"
UNMAPPED = BUILD / "unmapped_requirements.md"
REQ_FILES = [
    "methodology_landscape.md",
    "questionnaire_data_review.md",
    "software_benchmarking.md",
    "statistical_methods_review.md",
    "reporting_conventions.md",
    "plugin_architecture.md",
]
REQ_LINE = re.compile(r"^\s*(?:-\s*)?\**((?:METH|QDATA|DP|STAT|REP|PLUG)-R\d\d)\**:?")
MANDATORY = {"mandatory_methodological", "mandatory_data_integrity"}
NEEDS_CHECK = {"python_deterministic", "post_qa_check"}


def research_requirements() -> set[str]:
    ids: set[str] = set()
    for f in REQ_FILES:
        for line in (ROOT / "research" / f).read_text(encoding="utf-8").splitlines():
            m = REQ_LINE.match(line)
            if m:
                ids.add(m.group(1))
    return ids


def unmapped_requirements() -> set[str]:
    if not UNMAPPED.exists():
        return set()
    out: set[str] = set()
    for line in UNMAPPED.read_text(encoding="utf-8").splitlines():
        m = re.match(r"^\|\s*((?:METH|QDATA|DP|STAT|REP|PLUG)-R\d\d)\s*\|", line)
        if m:
            out.add(m.group(1))
    return out


def main(argv: list[str]) -> int:
    errors: list[str] = []
    validator = Draft202012Validator(json.loads(SCHEMA.read_text(encoding="utf-8")))
    with REGISTER.open(encoding="utf-8") as fh:
        register = {r["source_id"]: r["access_status"] for r in csv.DictReader(fh)}

    rules: dict[str, dict] = {}
    paths = sorted(RULES_DIR.rglob("*.yaml"))
    for p in paths:
        rel = p.relative_to(ROOT)
        try:
            rule = yaml.safe_load(p.read_text(encoding="utf-8"))
        except yaml.YAMLError as exc:
            errors.append(f"{rel}: YAML error: {exc}")
            continue
        if not isinstance(rule, dict):
            errors.append(f"{rel}: not a mapping")
            continue
        for e in sorted(validator.iter_errors(rule), key=lambda e: list(e.absolute_path)):
            loc = "/".join(str(x) for x in e.absolute_path) or "<root>"
            errors.append(f"{rel}: schema: {loc}: {e.message}")
        rid = rule.get("id", "")
        if p.stem != rid:
            errors.append(f"{rel}: file name {p.stem!r} != id {rid!r}")
        if p.parent.name != rule.get("domain"):
            errors.append(f"{rel}: folder {p.parent.name!r} != domain {rule.get('domain')!r}")
        if rid in rules:
            errors.append(f"{rel}: duplicate id {rid}")
        rules[rid] = rule

    for rid, r in rules.items():
        for s in r.get("sources", []):
            status = register.get(s)
            if status is None:
                errors.append(f"{rid}: source {s} not in source_register.csv")
            elif status not in ("full", "partial"):
                errors.append(
                    f"{rid}: source {s} has access_status {status!r} "
                    "(metadata-only cannot support a rule)"
                )
        for rel_id in r.get("related_rules", []):
            if rel_id not in rules:
                errors.append(f"{rid}: related rule {rel_id} does not exist")
            if rel_id == rid:
                errors.append(f"{rid}: relates to itself")
        auto = r.get("automation", {})
        if r.get("rule_class") in MANDATORY and auto.get("overridable", False):
            errors.append(f"{rid}: mandatory rule must have overridable false")
        if auto.get("mode") in NEEDS_CHECK and not auto.get("check"):
            errors.append(f"{rid}: mode {auto.get('mode')} needs automation.check")
        if not r.get("sources") and (
            r.get("rule_class") != "expert_judgment" or r.get("review_status") != "needs_review"
        ):
            errors.append(f"{rid}: rule without sources must be expert_judgment / needs_review")

    reqs = research_requirements()
    implemented = {q for r in rules.values() for q in r.get("implements", [])}
    unmapped = unmapped_requirements()
    for q in sorted(implemented - reqs):
        errors.append(f"implements unknown requirement {q}")
    for q in sorted(unmapped - reqs):
        errors.append(f"unmapped_requirements.md lists unknown requirement {q}")
    for q in sorted(reqs - implemented - unmapped):
        errors.append(f"requirement {q} neither implemented nor listed as unmapped")
    for q in sorted(implemented & unmapped):
        errors.append(f"requirement {q} is implemented but also listed as unmapped")

    checks = Counter(
        r["automation"]["check"] for r in rules.values() if r.get("automation", {}).get("check")
    )
    for c, n in checks.items():
        if n > 1:
            errors.append(f"check {c} is used by {n} rules (expected one owner)")

    if "--build" in argv:
        BUILD.mkdir(parents=True, exist_ok=True)
        with (BUILD / "requirement_to_rule.csv").open("w", newline="", encoding="utf-8") as fh:
            w = csv.writer(fh, lineterminator="\n")
            w.writerow(["requirement_id", "rule_id"])
            pairs = sorted((q, rid) for rid, r in rules.items() for q in r.get("implements", []))
            w.writerows(pairs)
        print(f"wrote {BUILD / 'requirement_to_rule.csv'} ({len(pairs)} rows)")

    def show(title: str, counter: Counter[str]) -> None:
        print(f"\n{title}")
        for k in sorted(counter):
            print(f"  {k:28s} {counter[k]:4d}")

    print(f"rules: {len(rules)} in {len(paths)} files")
    show("by domain", Counter(r.get("domain", "?") for r in rules.values()))
    show("by class", Counter(r.get("rule_class", "?") for r in rules.values()))
    show("by severity", Counter(r.get("severity", "?") for r in rules.values()))
    show("by review_status", Counter(r.get("review_status", "?") for r in rules.values()))
    print(
        f"\nrequirements: {len(reqs)} in research; {len(implemented & reqs)} implemented; "
        f"{len(unmapped & reqs)} unmapped with reason; checks named: {len(checks)}"
    )
    if errors:
        print(f"\nFAILED: {len(errors)} error(s)")
        for e in errors:
            print(f"  - {e}")
        return 1
    print("\nOK: rulebook valid")
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
