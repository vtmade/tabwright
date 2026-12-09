"""The engine's named checks and emitted rule IDs must exist in the rulebook."""

import pathlib
import re

import yaml

from tabwright.rules.checks import REGISTRY

ROOT = pathlib.Path(__file__).resolve().parents[1]
RULES = {
    (d := yaml.safe_load(f.read_text()))["id"]: d for f in (ROOT / "rulebook/rules").rglob("*.yaml")
}
ID = re.compile(r'"((?:[A-Z]{2,6}-)?[A-Z0-9]{2,8}-[0-9]{3})"')


def test_registry_checks_match_rulebook() -> None:
    for name, (rule_id, _) in REGISTRY.items():
        assert rule_id in RULES, f"check {name} points at unknown rule {rule_id}"
        assert RULES[rule_id]["automation"].get("check") == name, (
            f"rule {rule_id} names check {RULES[rule_id]['automation'].get('check')!r}, "
            f"engine registers {name!r}"
        )


def test_every_rule_id_in_source_exists() -> None:
    unknown = set()
    for f in (ROOT / "src").rglob("*.py"):
        for m in ID.findall(f.read_text()):
            if m not in RULES:
                unknown.add((f.name, m))
    assert not unknown, sorted(unknown)


def test_no_requirement_ids_left_in_source() -> None:
    req = re.compile(r"\b(?:METH|QDATA|DP|STAT|REP|PLUG)-R[0-9]{2}\b")
    hits = [(f.name, m) for f in (ROOT / "src").rglob("*.py") for m in req.findall(f.read_text())]
    assert not hits, hits
