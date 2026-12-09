# Software benchmarking: how tabulation tools build tables and test them

Agent: DP (dp-tabulation-expert). Date of access: 2026-12-09. Source IDs refer to `research/register_parts/DP.csv`.

## What was read, and how far to trust it

| Status | Sources |
|---|---|
| full | DP-01 SPSS Custom Tables 31 manual (text extracted from the PDF and read in the relevant sections), DP-02 SPSS MR summary statistics, DP-03 Q Statistical Assumptions, DP-04 Q multiple comparison corrections, DP-05 Q column comparisons statistics, DP-06 Q Pick Any, DP-07 WinCross "selects Z-test", DP-09 PSPP CTABLES effective weight, DP-10 UNICOM Reporter effective base, DP-11 Crunch hypothesis-test feature note (2019) |
| partial | DP-08 WinCross Statistical Reference 2022 (selected sections of 127 pages; formulas partly garbled in text extraction) |
| metadata only (not read) | DP-12, DP-13 Crunch help centre (HTTP 403), DP-14 Q help centre (403), DP-15 MarketSight help (404), DP-16 Survey Reporter formula page (connection refused) |

Consequence: SPSS, Q and WinCross are documented from primary pages. **Crunch is thin and MarketSight is essentially undocumented here**; any cell below marked "unverified" must not be used as a benchmark expectation without a second check. Forsta/Confirmit Reportal was not reached (gap).

All findings are `software_practice` unless marked otherwise. A behaviour shared by several tools is an industry convention, not a statistical requirement.

## 1. Bases

- **SPSS** offers three percentage bases (DP-01, p7-8):
  - *Simple*: cases in the table; system-missing always out; user-missing out by default (in only if the user shows those categories).
  - *Total N %*: adds system- and user-missing back in, so % may sum below 100.
  - *Valid N %*: removes user-missing even when they are shown.
  - Categories the user manually excludes are never in any base or total.
  - Empty labelled categories are shown by default; values found in data without labels are shown by default.
- **Q** reports `Base n`, `Column n`, `Effective n`/`Effective Base n` as separate statistics; Column n is unweighted (DP-05).
- **UNICOM Reporter** can print `effectivebase()` on an axis as its own row, derived from the preceding base (DP-10).
- **Crunch**: a help snippet says effective N cannot be shown as a summary row (DP-12, unverified).

Takeaway for tabwright: "base" is not one number. A table needs at least: unweighted base, weighted base, effective base (when weighted), and a stated base definition (total / asked / answering / valid). SPSS's split between Total N and Valid N is the clearest documented model of "asked" vs "answering".

## 2. Nets and subtotals

- SPSS subtotals and computed categories exist; excluded categories never enter totals. In significance tests, a subtotal replaces its categories only if "Use subtotals in place of subtotaled categories" is set or the subtotaled categories are hidden (DP-01, p17).
- Q excludes NETs and duplicate cells from the p-value set used to compute the FDR cutoff, then applies the cutoff to them (DP-04). So nets are tested but do not inflate the correction family.
- Nets of a multi-response set ("any of") were not explicitly documented in any source read. Q notes that `% Responses` de-duplicates merged categories (DP-05), which implies that a NET of MR items counts a respondent once. This is an `industry_convention` that tabwright should enforce explicitly (see DP-R07).

## 3. Multi-response percentages

- SPSS names the options explicitly (DP-02, DP-01): Responses % (responses base), Responses % (Base: Count), Count % (Base: Responses). The manual says MR percentages "can have percentages based on cases, responses, or counts"; which one the default Column N % uses was not confirmed in the text read. Duplicate responses (same code in two variables of a category set) are not counted by default.
- SPSS: confidence intervals and standard errors are not available for MR sets (DP-01, p7).
- Q Pick Any: from Q 4.7.4, cases with no data in a compact MR set are treated as missing (DP-06).

## 4. Means with excluded codes (don't know)

- SPSS: a code is left out of means only by defining it user-missing; user-missing values are excluded from summaries by default. For tables with several scale variables, the user picks variable-by-variable (default "maximize use of available data") or listwise deletion (DP-01, p15).
- Q and WinCross: the pages read do not document how a DK code is excluded from means (gap).

## 5. Significance test defaults

| Behaviour | IBM SPSS Custom Tables | Q / Displayr | WinCross | Crunch | MarketSight | UNICOM / Survey Reporter |
|---|---|---|---|---|---|---|
| **Bases shown** | Count, Valid N, Total N, Adjusted (effective) N statistics on request; three % bases (simple, Total N, Valid N) [DP-01] | Base n, Column n (unweighted), Effective n [DP-05] | Weighted and effective sample size defined [DP-08]; display defaults not read | Effective N not available as summary row (unverified) [DP-12] | unverified | `effectivebase()` row on request [DP-10] |
| **Missing / excluded codes in base** | User-missing out by default; system-missing always out; excluded categories out of totals [DP-01] | not verified | not verified | not verified | unverified | not verified |
| **Nets** | Subtotals; tested in place of categories only if option set or categories hidden [DP-01] | NETs tested but left out of FDR family [DP-04] | not verified | MR "any of" built by choosing selected categories (unverified) | unverified | not verified |
| **Multi-response %** | Case-, response- or count-based % available as named statistics; duplicates not counted by default [DP-01, DP-02] | % and % Responses (de-duplicated) [DP-05] | MR banners recognised as overlapping [DP-07] | MR = selected/not-selected subvariables (unverified) | unverified | not verified |
| **Means with DK excluded** | Via user-missing definition (excluded by default) [DP-01] | not verified | not verified | not verified | unverified | not verified |
| **Proportion test** | Pairwise z-test [DP-01] | "Non-parametric tests for categorical data", unnamed [DP-03] | Unpooled z by default; pooled optional [DP-08] | Column t-test in tab books (2019) [DP-11] | unverified | z-test (formula page not read) |
| **Mean test** | Pairwise t; variance from all categories or compared categories only (MR: compared only) [DP-01] | t-test with Bessel correction; equal variance assumed only if n<10 [DP-03] | Unequal variances (Welch-type) by default [DP-08] | not verified | unverified | not verified |
| **Default alpha / levels** | User set; two levels allowed, capitals = smaller alpha [DP-01]; default value not stated in text read | 0.05 overall; letters lowercase p≤0.05, uppercase p≤0.001 [DP-03] | Two-tailed; up to two confidence levels from 60-99%; uppercase = higher level [DP-08] | 0.05 [DP-11] | unverified | 5% (search snippet only) |
| **Multiple comparisons** | Bonferroni or Benjamini-Hochberg; Bonferroni applied within each set of pairwise tests in the manual examples [DP-01] | FDR by default, for both column and cell comparisons [DP-03, DP-04] | None documented; overlap safeguard instead [DP-07] | not verified | unverified | not verified |
| **Overlap (MR banners)** | Option to include MR sets in tests; no overlap formula documented [DP-01] | "Default" ignores overlap; Quantum and Survey Reporter presets use dependent tests [DP-03] | Dependent overlap test chosen automatically; not significant if overlap factor <5% [DP-07, DP-08] | Overlap term in MR test (unverified) [DP-12, DP-13] | unverified | dependent tests (as reported by Q) [DP-03] |
| **Part vs total** | not verified | "Complement of the cell" for cell comparisons [DP-03] | Part-whole tests; not significant if part/whole <5% or >95% [DP-07] | not verified | unverified | not verified |
| **Minimum base for testing** | Hide small counts option (≥2) is display only [DP-01] | 2 [DP-03] | 0% cells excluded from tests [DP-07] | not verified | unverified | Test skipped if base ≤0 (snippet) [DP-16] |
| **Weighting in tests** | Weight Cases: non-integer weights **rounded at cell level** for tests, CIs and SEs. Separate effective-base weight variable (not rounded) for tests [DP-01, DP-09] | "Automatic" = Taylor linearisation + Kish; options for Kish, fixed deff, unweighted n [DP-03] | Kish effective n; SE = **unweighted** SD / √e [DP-08] | Effective N (unverified) [DP-12]; older article: weighted p with unweighted n [DP-13] | Effective base formula defined (unverified) [DP-15] | Effective base **on by default** [DP-10] |
| **Zero / negative weights** | Excluded from all results [DP-01, DP-09] | not verified | not verified | not verified | unverified | not verified |
| **Rounding** | Integer rounding of frequency weights (above); display rounding not verified | not verified | Critical values from stored table, or Hastings approximation for custom levels [DP-08] | not verified | unverified | not verified |

## 6. Rounding, numbering and common DP errors

No source read documents display-rounding rules, how rounded percentages are made to sum, or table numbering conventions. The usual practice (round each cell on its own, do not force columns to 100, and footnote it) is `industry_convention`/`expert_judgment` here, not verified from documentation.

The one documented rounding behaviour matters a lot: SPSS rounds non-integer Weight Cases weights to integers at the cell level for tests (DP-01). A benchmark that compares tabwright with SPSS significance output on weighted data will disagree unless SPSS used the effective-base weight variable. Treat SPSS weighted-test output as an oracle only in that mode.

Common errors that the tool documentation points to:
- testing on weighted counts as if they were a simple random sample (DP-08, DP-10);
- treating overlapping MR banner columns as independent (DP-07, DP-03);
- testing a part against a total that contains it as if independent (DP-07);
- counting a respondent twice in a NET of MR items (DP-05);
- mixing user-missing into percentage bases without saying so (DP-01).

## 7. Conflicts (become configurable settings)

| # | Topic | What tools do | Recommended tabwright default | Configurable? |
|---|---|---|---|---|
| C1 | Multiple comparison correction | Q: FDR (BH) by default; SPSS: Bonferroni in examples, BH available; WinCross: none, uses overlap safeguards | **None by default with an explicit disclosure**, BH/Holm/Bonferroni selectable. Defaulting to Q-style FDR would make output disagree with most agency tab specs (`agency_preference`). Final call belongs to STAT. | yes |
| C2 | Correction family | Q: all non-NET, non-duplicate cells in the table (or within row/span); SPSS: each set of pairwise tests | Per row (one set of pairwise column tests), recorded in the manifest | yes |
| C3 | Mean test variance | WinCross: unequal variances (Welch); Q: t-test, equal variance assumed only when n<10; SPSS: pooled across all or compared categories | Welch (as the v0.1 scope says) | yes, pooled as option |
| C4 | Proportion z-test SE | WinCross: unpooled default; SPSS/Survey Reporter: not confirmed | Unpooled default; pooled selectable | yes |
| C5 | Weighting in tests | WinCross/UNICOM: Kish effective base; Q: Taylor + Kish ("Automatic"); SPSS Weight Cases: rounded weighted counts | Kish effective base (Taylor is out of v0.1 scope → `unsupported_method`) | yes: effective / unweighted only; never weighted n |
| C6 | Weighted SD in t-test | WinCross: unweighted SD / √e; others: weighted SD | Weighted SD with effective n; WinCross variant as an option for benchmarking. Needs STAT sign-off. | yes |
| C7 | Overlap in MR banners | WinCross: dependent test chosen automatically; Q default ignores overlap; SPSS: no overlap formula documented | Overlap-adjusted test whenever columns share respondents (v0.1 scope) | Allow "ignore overlap" only with a warning |
| C8 | Letters | Q: lowercase 0.05 / uppercase 0.001; WinCross and SPSS: uppercase = stricter of two user levels; Crunch: one level 0.05 | One level (95%), uppercase letters; optional second level, uppercase = stricter | yes (profile) |
| C9 | Minimum base for testing | Q: n≥2; WinCross: 0% cells excluded; agencies commonly 30/50 | Do not test when the unweighted base is below the profile minimum (default 30, needs METH/STAT confirmation); always skip zero bases | yes |
| C10 | Nets in sig tests | SPSS: only if option set or categories hidden; Q: tested, outside the FDR family | Test nets; leave them out of the correction family | yes |

## 8. Gaps

- MarketSight: no defaults verified (help page 404). Forsta/Confirmit Reportal: not reached.
- Crunch: only a 2019 feature note read; the weighted-test and MR-overlap articles are behind 403. Its two articles appear to conflict on unweighted vs effective n.
- SPSS: the default alpha value and default p-value adjustment state were not visible in the text read; the separate SPSS "algorithms" document for CTABLES tests was not found or read. The effective-base weight is an adjustment-weight variable, and the manual does not state a Kish formula.
- Display rounding, rounded-% sums, table numbering and "base: all asked" footnote wording: not documented in any source read.
- How Q and WinCross exclude DK codes from means: not verified.
- NPS significance: only WinCross documented (Wilks multinomial variance, DP-08). Brand funnel conversion-ratio tests: no source.
- Nested and interlocked banner lettering: SPSS letters within each subtable and Q recycles letters per span; how overlap applies across nests was not verified.

## 9. Engineering requirements

- **DP-R01**: Every table reports, per column, the unweighted base; on weighted runs it also reports the weighted base and the Kish effective base, each as a labelled row. [DP-01, DP-05, DP-10] (software_practice)
- **DP-R02**: Each table carries one explicit base definition from {total, asked/eligible, answering, valid}, and the footnote prints it. A spec without one fails validation. [DP-01] (industry_convention)
- **DP-R03**: System-missing values never enter a base. Declared missing codes (e.g. DK/refused) are left out of the percentage base by default. Including them is a recorded spec option that changes the footnote, modelled on SPSS Simple / Total N / Valid N. [DP-01] (software_practice)
- **DP-R04**: Categories the spec excludes are left out of totals, nets and bases, and the exclusion is logged with before/after counts. [DP-01] (software_practice)
- **DP-R05**: Means, SD and SE leave out codes flagged `exclude_from_stats` (default: all declared missing codes plus any DK/NA codes the profile flags). The mean's base row shows the reduced n. Test: a DK code 99 never changes the mean. [DP-01] (software_practice)
- **DP-R06**: Multi-response tables use the respondent base by default (% of respondents selecting; columns may sum above 100). Response-based % is a separate, labelled statistic. A test checks both against hand-computed values. [DP-01, DP-02] (software_practice)
- **DP-R07**: A net over multi-response items counts each respondent at most once ("any of"). Property test: net count ≤ sum of item counts and ≥ max item count. [DP-05] (statistical_principle: set union)
- **DP-R08**: Duplicate codes inside a category-layout MR set count once per respondent by default. [DP-01] (software_practice)
- **DP-R09**: In significance tests on weighted data, the variance uses the Kish effective base e = (Σw)²/Σw² per column, never the weighted base. The engine never rounds weights. [DP-08, DP-10, DP-01] (statistical_principle / software_practice)
- **DP-R10**: Respondents with zero, negative or missing weights are dropped from all weighted results, and the count is reported in profiling; negative weights raise an ERROR. [DP-01, DP-09] (software_practice)
- **DP-R11**: By default, column-proportion tests use the unpooled two-sample z-test; pooled is a configurable alternative. [DP-08] (software_practice)
- **DP-R12**: By default, column-mean tests use Welch's unequal-variance t-test with Satterthwaite df. [DP-08] (software_practice; also in v0.1 scope)
- **DP-R13**: When two banner columns share respondents (MR banners, or overlapping definitions such as 18-34 vs 18-24), the engine uses an overlap-adjusted (dependent) test. If no supported method exists, it returns `unsupported_method` and never silently falls back to an independent test. [DP-07, DP-08, DP-03] (statistical_principle)
- **DP-R14**: A column compared with a total that contains it is tested with a part-whole (part vs complement) method, not as two independent samples. [DP-07, DP-03] (statistical_principle)
- **DP-R15**: The engine skips the test, shows a "not tested" marker and records the reason (not "not significant") when: either base is zero; either unweighted base is below the profile minimum; or both proportions are 0% or both are 100%. [DP-07, DP-03, DP-16] (software_practice)
- **DP-R16**: Significance letters: each column in a banner group gets a letter. The letter of the lower column is shown in the higher column. Letters restart per banner group (span). Up to two levels, with the stricter level in uppercase. The levels come from the profile, and the footnote prints them. [DP-01, DP-03, DP-08] (industry_convention)
- **DP-R17**: The multiple-comparison correction (none / Bonferroni / Holm / BH) and its family (per row, the default, or per table) are spec settings, printed in the method disclosure and the run manifest. [DP-01, DP-03, DP-04] (software_practice)
- **DP-R18**: Nets and duplicate rows are tested but kept out of the correction family by default. [DP-04, DP-01] (software_practice)
- **DP-R19**: Each tested statistic stores its p-value (raw and adjusted) in the Result object, so letters can be reproduced at any alpha without re-running. [DP-04, DP-01] (expert_judgment)
- **DP-R20**: Displayed percentages are rounded per cell with round-half-even disabled (half away from zero), to the profile's decimals. Columns are never forced to sum to 100. Single-response columns that do not sum to 100 after rounding get the standard footnote. [none verified] (industry_convention, unverified)
- **DP-R21**: Empty labelled categories are shown with zero counts by default, and a profile option hides them. Values in the data with no codeframe label are flagged in profiling and not silently tabulated. [DP-01] (software_practice)
- **DP-R22**: The NPS difference test uses the multinomial variance (p_prom + p_det − (p_prom − p_det)²)/n, with effective n on weighted data. [DP-08] (statistical_principle)
- **DP-R23**: Benchmarks against SPSS weighted test output are valid only if SPSS ran with an effective-base weight variable, because Weight Cases rounds weights for tests. The benchmark harness records which SPSS mode produced each oracle. [DP-01, DP-09] (software_practice)
- **DP-R24**: Low-base flags: cells whose unweighted base is below the profile threshold carry a visible flag in Excel and a footnote. The threshold is a profile setting, not a hard-coded constant. [DP-03, DP-01] (agency_preference)
- **DP-R25**: Taylor-linearised or design-based variance (as in Q's "Automatic" weighting option) returns `unsupported_method` in v0.1. [DP-03] (scope decision)
