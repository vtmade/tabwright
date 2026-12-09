# Literature review: first research pass (2026-12-09)

## Scope and method
A focused pass aimed at what tabwright v0.1 needs (see the plan's scope section). Six specialist agents (methodology, questionnaire/data, DP/tabulation, statistics, reporting, plugin/security) each searched, opened and read sources, logged them in `register_parts/<AGENT>.csv`, and wrote a synthesis ending in testable requirements. The orchestrator merged the registers into `source_register.csv` and settled conflicts in `conflicting_practices.md`.

Access was recorded truthfully. A source the agent could not open is logged as `metadata` and is not used as evidence.

## What was read

| Tier | Full | Partial | Metadata only | Total |
|---|---|---|---|---|
| 1 Standards and peer-reviewed | 10 | 2 | 5 | 17 |
| 2 Textbooks | 0 | 1 | 0 | 1 |
| 3 Software documentation | 36 | 18 | 10 | 64 |
| 4 Practitioner | 8 | 4 | 0 | 12 |
| **All** | **54** | **25** | **15** | **94** |

79 sources were actually read (full or partial). The mandate's target was 50-100 substantive sources; the plan's focused pass targeted 30-40.

**Weak spot: textbooks.** No Tier 2 textbook (Lohr, Lumley, Kish, Cochran, Agresti, Groves, Malhotra) was legally accessible in full during this pass. The statistical formulas used are standard results; instead of citing books not read, each was checked numerically against statsmodels/scipy and, for the overlap test, against a peer-reviewed paper with a published worked example (Derrick et al. 2015, STAT-19, reproduced to 3 dp). A later pass should add library access to the textbooks or the R `survey` source code as a second oracle.

## Main findings by area

### Methodology and standards (METH, REP)
- AAPOR: opt-in samples have no valid margin of sampling error; precision may be reported only with a disclosed model, otherwise say none is provided (METH-01, -03, STAT-15).
- ESOMAR 2025, MRS 2023, BPC, AAPOR III.A and ESOMAR/WAPOR 2026 together define what a data-table deliverable must disclose: exact wording and codes, weighted and unweighted bases, weighting variables' distributions, sample type, dates, AI use, exclusions (METH-04..06, REP-01..04).
- No published standard exists for banner plans or tab specs; the spec format is a design decision (METH gap).
- Methodology modules: NPS per Bain (promoters 9-10, detractors 0-6, passives in base); funnel bases and nesting differ between practitioners, so they must be declared.

### Questionnaire and data (QDATA)
- SPSS user-missing codes vanish under pyreadstat's default read; `user_missing=True` keeps codes and definitions (verified locally).
- MR sets come from `meta.mr_sets` (D/E dichotomy, C category); pyreadstat cannot write them.
- Blank cells mean different things by source (not shown, skipped, unknown); a closed missing-state model plus per-source profiles is needed.

### Data processing and tabulation tools (DP)
- SPSS Custom Tables, Q, WinCross and UNICOM documentation: bases (total/valid), DK exclusion from statistics, multi-response respondent vs response bases, nets as set unions, effective base in weighted tests.
- Tools differ on test defaults (pooled/unpooled, correction, overlap, minimum base), hence configurable settings with recorded defaults.

### Statistics (STAT)
- Kish effective base per test base; pooled two-sample z; overlap-adjusted S-form (equal to Derrick z8 with r=1 when unweighted; reduces to the independent test with no overlap); part-whole = subgroup vs complement; Welch t with effective n; Wilson intervals; NPS variance; BH within row and banner group.
- Ten worked examples (E1-E10) with expected values; script at `benchmarks/oracle/stat_examples.py`.

### Plugin and security (PLUG)
- Plugin files are copied to a cache on install: the engine must be bundled (wheel + lock + launcher). Cowork reaches host Python only through MCP.
- Uploaded documents are untrusted; skills get narrow tool permissions; Excel text written as strings (formula injection).

## Where to read more
- `methodology_landscape.md`, `questionnaire_data_review.md`, `software_benchmarking.md`, `statistical_methods_review.md`, `reporting_conventions.md`, `plugin_architecture.md`
- `conflicting_practices.md` (decisions), `research_gaps.md`, `engineering_requirements.md` (requirement index)
