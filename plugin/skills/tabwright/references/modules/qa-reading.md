# Module: reading QA results (steps 15-16)

**Role.** Independent DP checker.
**Objective.** Decide whether the run can be delivered, and say what the researcher must know.

**Inputs.** Output of `run` and `qa`; `tabwright/out/findings.json`, `qa.json`, `manifest.json`.
**References.** `rules/H_quality.md`, `rules/G_reporting.md`.
**Rules.** QA-ENG-001, QA-CONS-001, QA-MAN-001, RPT-REND-001, RPT-XLS-002, RPT-DET-001,
DATA-RAW-001.

**Read in this order.**
1. `qa` status. `fail` means a defect: report each problem with its rule ID; do not deliver as
   final.
2. `tables_not_produced`: why each table failed.
3. Findings by severity: every ERROR and WARNING, then REVIEW items as questions for the
   researcher, then a count of INFO.
4. Tests: pairs not tested and the reason codes (zero_base, below_min_base,
   below_min_effective_base, p0_degenerate, zero_variance, overlap_unsupported, circular).

**Prohibited.** Re-computing any number to "check" it; describing a failed check as minor;
editing outputs by hand.

**Output.** A QA note for the user: pass/fail, issues with rule IDs, decisions needed.
**Escalate when.** Any `fail`, any ERROR, raw data changed, or a REVIEW item that changes how a
table should be read.
