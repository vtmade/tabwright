# Method statement (tabwright 0.1.0)

What the engine computes and how. Formulas are those in `src/tabwright/stats/` and
`src/tabwright/tab/`; the evidence for each choice is in `research/statistical_methods_review.md`
and the settled conflicts in `research/conflicting_practices.md` (K1-K24). Rule IDs refer to
`rulebook/rules/`.

Notation: column X, respondents i in X with weight w_i > 0, row indicator y_i in {0, 1}.
W = sum w_i, S = sum w_i², p = sum w_i y_i / W.

## 1. Bases

Every table declares one base (TAB-BASE-001), with no default:

| base | who |
|---|---|
| total | everyone in the universe; takes no filter |
| asked | the universe, filtered to those routed to the question (filter required) |
| answering | asked and gave any answer, "Don't know" included |
| valid | answering, without declared-missing codes and `exclude_codes` |

- Respondents with weight 0, a missing weight, or excluded by a filter evaluating to "unknown" are
  outside every base and counted in the log (DATA-WGT-001, DATA-EXPR-002). A negative weight
  stops the run.
- Filters use three-valued logic: a comparison with a missing value is unknown, never false, so
  `not (Q1 = 1)` does not quietly include people who skipped Q1.
- Values outside the codeframe leave answering and valid bases, and appear as an "Out of
  codeframe" row on total and asked bases (DATA-CODE-001).
- Means and box scores always exclude declared-missing codes (TAB-BASE-003); on rating scales,
  undeclared "Don't know"-type codes block the statistic (QST-SCALE-001).

## 2. Cells

- Percentage: 100 · sum(w · in_category · in_base) / sum(w · in_base); a zero base gives no
  percentage (shown "-") (TAB-PCT-001).
- Nets count each respondent once: union of member masks, never a sum of percentages (TAB-NET-001).
- Multi-response: respondent base by default; a dichotomy set's base is respondents who answered
  any member; repeated codes in a category set count once per respondent (TAB-MR-001..003).
- NPS: % promoters (9-10) minus % detractors (0-6) on valid 0-10 answers; any other coding
  blocks (MOD-NPS-001/002).
- Funnel: each stage as % of the table base or of the previous stage (declared); if declared
  nested, a respondent counts at a stage only if all earlier stages are met, and the number who
  break nesting is reported (MOD-FUN-001/002). Conversion k = respondents at stages k-1 and k /
  respondents at stage k-1; its low-base flag uses the stage k-1 base (MOD-FUN-003).
- Weighted mean m = sum w x / W; variance s² = [sum w (x - m)² / W] · e / (e - 1); standard error
  s / √e (STAT-DESC-001). Unweighted data give the usual formulas.

## 3. Effective base

Kish: e = W² / S, computed on each statistic's own base (each column, each row base)
(STAT-WGT-001). Design effect from weighting n/e. Every weighted test uses e, never the weighted
count (STAT-WGT-002). Results do not change when all weights are multiplied by a constant
(STAT-WGT-003, tested).

Limitation: e is an approximation that assumes weights unrelated to the outcome. It is not
design-based variance; stratified or clustered designs are unsupported (STAT-SCOPE-001).

## 4. Column tests

Pairs of columns within a banner group (and across groups only if configured); two-sided.

**Proportions (STAT-PROP-001).** Pooled z:

    p0 = (W_a p_a + W_b p_b) / (W_a + W_b)
    k  = S_a / W_a² + S_b / W_b² − 2 S_ab / (W_a W_b)      (= 1/e_a + 1/e_b without overlap)
    z  = (p_a − p_b) / √(p0 (1 − p0) k)

S_ab is the sum of squared weights of respondents in both columns. With overlapping columns
(e.g. users of brand A and of brand B) this is the dependent, overlap-adjusted form
(STAT-OVL-001); with no overlap it is the textbook pooled z on effective bases. Options:
unpooled variance, Yates correction (STAT-PROP-002); overlap modes "exclude" and "independent"
are disclosed (STAT-OVL-002), and "independent" is refused when columns are largely the same
respondents (STAT-PAIR-001) or in concept tests (MOD-CON-003).

**Subgroup vs Total** is tested as subgroup vs its complement, never against a total that
contains it (STAT-PART-001).

**Means (STAT-MEAN-001).** Welch t on weighted means with e_a, e_b; Welch-Satterthwaite degrees of
freedom with e − 1. Pooled t is an option. Overlapping columns: unsupported in v0.1, reported as
not tested (STAT-OVL-003).

**NPS (MOD-NPS-003).** z on the NPS difference with the multinomial variance
10⁴ · (p_P + p_D − (p_P − p_D)²) / e per column. Overlapping columns: unsupported.

**Not tested**, with a recorded reason code (STAT-ELIG-001): zero base; unweighted base below the
minimum (30); effective base below the minimum (30); proportion 0% or 100% in both columns;
zero variance; overlap unsupported for the statistic; circular (the column is defined by the
row's own variable). Rows for "Don't know" and other non-substantive codes are shown but not
tested.

**Multiple comparisons (STAT-MC-001).** Default Benjamini-Hochberg over the pairs tested in each
row within each banner group; Holm, Bonferroni or none are options and are footnoted. Nets and
duplicate rows are outside the family (STAT-MC-002).

**Letters (RPT-LET-001).** Columns are lettered A, B, C... continuing across groups. A letter in a
cell means that column is significantly higher than the lettered column. With two levels, upper
case marks the stricter level.

**Every test record** stores its inputs (n, W, S, e, p or mean and variance), the statistic,
degrees of freedom, raw and adjusted p (STAT-AUD-001), so any letter can be recomputed.

## 5. Low bases

Two settings, both on the unweighted base:

- Workbook column markers (reporting profile): `*` below 100, `**` below 30, with a legend under
  the table. These follow a common agency convention, not a statistical source.
- Per-cell flag (spec `significance.low_base_flag`, default 50): applied to each cell's own base,
  so funnel conversions and grid items with a smaller base are flagged too. In the workbook these
  show as a "Low base for this row" line giving `* n=…` under the row.

Tests are never run below `min_base` (30) on the unweighted or the effective base.

## 6. Sample design

`sample_design` has no default (CTX-SAMP-001). Census: tests off. Non-probability: tests run with
a fixed disclosure that they assume simple random sampling and are indicative; margin-of-error
wording is refused (CTX-SAMP-002/003). "Representative" requires disclosed quota or weighting
parameters and their source (CTX-SAMP-006).

## 7. What the engine does not do

Complex-design variance (Taylor linearisation, replicate weights), Rao-Scott or any weighted
chi-square, weight creation or raking, wave-on-wave tests, open-end coding, conjoint, MaxDiff,
segmentation, pricing models, packed multi-response expansion. These are refused, never
approximated (CTX-SCOPE-001, STAT-SCOPE-001, STAT-CHI-001, QST-MR-004).

## 8. Reproducibility and audit

The manifest records engine and package versions, the data file's SHA-256, the spec hash and the
approved content hash, the rulebook hash, the approver, checks run, overrides, findings and
assumptions (QA-MAN-001). The same inputs give byte-identical `results.json` and workbook
(RPT-DET-001). `tabwright qa` reads the workbook back and requires every number in it to be a
value of that table's results (RPT-REND-001, QA-ENG-001).
