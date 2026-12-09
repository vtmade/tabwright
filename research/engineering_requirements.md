# Engineering requirements index

160 numbered, testable requirements came out of Stage 1. Each lives in its specialist file, with source IDs and evidence type. Stage 2 turns them into rulebook entries (`rulebook/rules/**`), which carry the executable checks and test links. The traceability matrix (`rulebook/build/traceability_matrix.csv`) is generated from the rules, not from this file.

| Prefix | Count | File | Area |
|---|---|---|---|
| METH-R | 26 | methodology_landscape.md | sample design, disclosure, methodology modules |
| QDATA-R | 27 | questionnaire_data_review.md | ingestion, missing states, MR sets, routing checks |
| DP-R | 25 | software_benchmarking.md | bases, nets, MR %, test defaults, rounding |
| STAT-R | 26 | statistical_methods_review.md | effective base, tests, intervals, corrections, eligibility |
| REP-R | 30 | reporting_conventions.md | Excel layout, disclosure sheets, determinism |
| PLUG-R | 26 | plugin_architecture.md | packaging, engine launch, permissions, security |

## Overrides of specialist requirements
Where a specialist requirement conflicts with another, the decision in `conflicting_practices.md` wins:
- DP-R11 (unpooled default) → superseded by STAT-R04 (pooled), K1.
- DP C1 (no correction default) → superseded by STAT C9 (BH per row within group), K8.
- DP-R16 (letters restart per group) → superseded by REP-R10 (letters continue), K11.
- DP-R20 rounding "half away from zero" kept for text renderings (REP-R12); Excel shows stored unrounded values with a display format.

## Implementation status (updated as stages complete)
Implemented and tested so far: QDATA-R01 (user_missing=True), DP-R01..R04, R06..R08, R10, R21; METH-R01, R14..R17; STAT-R01 (basic Kish); DATA-EXPR rules. See `PROGRESS.md`.
