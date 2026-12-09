"""Generate the rulebook extracts the plugin skill loads on demand:
plugin/skills/tabwright/references/rules/<domain>.md, one file per rulebook domain.

Generated, never hand-edited, so the skill cannot drift from the rulebook. Run after any rule
change: uv run python scripts/build_skill_references.py
"""

from __future__ import annotations

from pathlib import Path

import yaml

ROOT = Path(__file__).resolve().parents[1]
RULES = ROOT / "rulebook" / "rules"
OUT = ROOT / "plugin" / "skills" / "tabwright" / "references" / "rules"

TITLES = {
    "A_context_methodology": "A. Research context and methodology",
    "B_questionnaire": "B. Questionnaire intelligence",
    "C_data": "C. Data intelligence",
    "D_banner": "D. Banners and cross-tabulation",
    "E_calculation": "E. Calculation and tabulation",
    "F_statistics": "F. Statistics",
    "G_reporting": "G. Reporting",
    "H_quality": "H. Quality assurance",
    "I_methodology_module": "I. Methodology modules",
}
WHO = {
    "python_deterministic": "engine enforces",
    "post_qa_check": "engine checks after the run",
    "llm_guidance": "YOU apply this when planning",
    "researcher_approval": "ask the researcher",
}


def one_line(s: object) -> str:
    return " ".join(str(s or "").split())


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for old in OUT.glob("*.md"):
        old.unlink()
    index = ["# Rulebook extracts (generated)", "",
             "Read only the domain you need. The engine enforces every rule marked 'engine'; "
             "rules marked YOU are planning guidance the engine cannot check.", ""]  # fmt: skip
    for d in sorted(p for p in RULES.iterdir() if p.is_dir()):
        rules = [yaml.safe_load(f.read_text()) for f in sorted(d.glob("*.yaml"))]
        lines = [f"# {TITLES.get(d.name, d.name)}", "",
                 "Generated from rulebook/rules; do not edit.", ""]  # fmt: skip
        for r in rules:
            auto = r.get("automation") or {}
            lines += [
                f"## {r['id']} {one_line(r['title'])}",
                f"- class: {r['rule_class']}; severity: {r['severity']}; "
                f"{WHO.get(auto.get('mode', ''), auto.get('mode', ''))}"
                f"{'; cannot be overridden' if auto.get('overridable') is False else ''}",
                f"- principle: {one_line(r['principle'])}",
                f"- do: {one_line(r['expected_behavior'])}",
            ]
            if r.get("exceptions"):
                lines.append(f"- exceptions: {one_line('; '.join(map(str, r['exceptions'])))}")
            lines.append("")
        (OUT / f"{d.name}.md").write_text("\n".join(lines), encoding="utf-8")
        guided = [r["id"] for r in rules if (r.get("automation") or {}).get("mode")
                  in ("llm_guidance", "researcher_approval")]  # fmt: skip
        index.append(f"- `rules/{d.name}.md`: {TITLES.get(d.name, d.name)} ({len(rules)} rules"
                     f"{'; planning rules: ' + ', '.join(guided) if guided else ''})")  # fmt: skip
    (OUT / "INDEX.md").write_text("\n".join(index) + "\n", encoding="utf-8")
    print(f"wrote {len(list(OUT.glob('*.md')))} files to {OUT}")


if __name__ == "__main__":
    main()
