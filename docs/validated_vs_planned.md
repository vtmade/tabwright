# Validated vs planned (v0.1.0)

"Validated" means: a rule, an implementation, tagged tests, and (for numbers) agreement with
independently hand-computed benchmark values. "Planned" items are refused with
`unsupported_method` or a validation error. They are never approximated.

## Validated

**Input**
- SPSS `.sav`/`.zsav`: variable and value labels, user-missing codes, measure levels, MR sets.
- CSV and Excel, only with a codebook (CSV in the extract-crosstabs format).
- Profiling: types, distributions, blanks, declared missing, out-of-codeframe values, duplicate and
  missing IDs, weight checks (zero, negative, extreme, categorical-looking), sentinels, MR set
  defects, codebook/data mismatches, undeclared "Don't know" codes on scales, packed MR detection,
  PII masking. Findings list respondent IDs.

**Specification**
- Pydantic schema with exported JSON Schema; restricted expression language (Kleene logic, no code).
- 128 rules, 21 registered pre-run checks, routing declarations, methodology profiles, recorded
  overrides, approval bound to spec content and data hash.

**Tables**
- Single-response, multi-response (dichotomy and category layouts), numeric, grid summary (top
  box per item), NPS, brand funnel with conversions.
- Bases: total, asked, answering, valid. Nets and subnets as unions. Top/bottom box.
- Weighted and unweighted counts, column %, mean, median, SD, SE, min, max.
- Banner groups with any expression-defined columns, including overlapping MR columns.

**Statistics**
- Kish effective base per base.
- Column proportion z-test (pooled default, unpooled option, optional Yates), overlap-adjusted for
  overlapping columns.
- Welch t (default) and pooled t for means on independent columns.
- NPS difference z-test on independent columns.
- Subgroup vs complement (part-whole) tests.
- Benjamini-Hochberg (default), Holm, Bonferroni, none; one or two confidence levels.
- Eligibility: minimum unweighted and effective base, degenerate proportions, zero variance,
  circular columns; each untested pair carries a reason code.
- Census turns tests off; non-probability samples get a fixed disclosure.

**Output**
- Excel workbook: Contents with links, Method and disclosure sheet, one sheet per table, Notes.
  Bases, markers, letters, footnotes, version stamp, AI-use statement, reporting profiles.
- `results.json`, `manifest.json`, `findings.json`, `flat.csv`; byte-identical reruns.
- Post-run QA: every workbook number reconciled with results; no formulas; raw data unchanged.

**Plugin**
- Claude Code plugin with skill, ten step modules, rulebook extracts, three read-only agents,
  launcher with locked runtime, MCP server. One end-to-end run from raw files to a QA-passed
  workbook in a fresh headless session.

## Implemented but not independently benchmarked

- Wilson confidence intervals (`stats/basic.py`): unit-tested against statsmodels; not shown in
  the workbook.
- Weighted median: unit and property tests (equals the ordinary median when unweighted); not in
  the benchmark studies.
- Two-level lettering (upper case = stricter level): unit-tested; benchmarks use one level.

## Planned (refused in v0.1)

Most refusals happen at schema validation: the spec has no field or table kind for the method, so
a spec asking for it fails with a validation error naming the field. Rule CTX-SCOPE-001 also
describes listing refused elements on the Method sheet; v0.1 refuses the whole spec instead.

| item | what happens now |
|---|---|
| Complex designs: strata, clusters, Taylor linearisation, replicate weights | spec refused |
| Chi-square of any kind, Rao-Scott | spec refused |
| Weight creation or raking | not offered; weights must exist in the data |
| Mean and NPS tests between overlapping columns | pair not tested, reason `overlap_unsupported` |
| Paired tests (McNemar, paired t) | independent tests refused on paired columns |
| Wave-on-wave tracking tests, wave harmonisation | not offered |
| Packed multi-response columns ("1;3;5") | detected, ERROR; must be split first |
| Open-end coding | not offered |
| Conjoint, MaxDiff, TURF, segmentation, pricing (Van Westendorp, Gabor-Granger) | no such table kind; spec refused |
| Row percentages | not offered (column % only) |
| Cowork (session on your computer) | engine path tested by simulation (short PATH, no project folder passed, sandbox paths); not yet run inside the Cowork app |
| Public-dataset benchmark | not built |
