# Methodology landscape (METH)

Author role: Methodology Director (Stage 1). Date: 2026-12-09.
Scope: what tabwright v0.1 needs from quantitative MR methodology. Sources are in `research/register_parts/METH.csv` (METH-01 to METH-12). Every finding below is tagged with its evidence type. "Convention" means common practice, not a statistical requirement.

Access summary: 11 sources opened and read (`full`); 1 logged as `metadata` only (ISO 20252:2019, paywalled, iso.org returned 403). Groves et al. *Survey Methodology* and Malhotra *Marketing Research* were not opened this session and are not cited.

---

## 1. From study objectives to an analysis plan to a tab spec

**How agencies work (expert_judgment, corroborated in part by METH-07, METH-11).** The usual chain is:

1. **Brief and objectives**: business questions ("Which concept should we launch?", "Where does our brand leak in the funnel?").
2. **Analysis plan**: for each objective, the measures (questions), the key subgroups, the comparisons that matter and the decision rule (action standard, norm, "significantly ahead of"). It is written before fieldwork in good practice, but often after it in practice.
3. **Banner plan**: the column groups (Total, then demographics, classification questions, key behaviour/attitude groups), each with a precise filter definition and expected base size. METH-07: the banner holds "the subgroups for data analysis"; a common banner usually has up to about 20 banner points (industry_convention).
4. **Tab spec / stub spec**: per question: table title (question text or paraphrase), base and filter in words, which rows (codes, nets such as top-2/bottom-2, summary statistics mean/median/SD/SE), percentage direction (column % by default; row % optional), sorting, suppression, and which tests (METH-07, industry_convention).
5. **DP run → checking → delivery**.

No standards body publishes a banner-plan or tab-spec template. ISO 20252 covers the research lifecycle including reporting (METH-12, scope only, clause text not seen). Everything about the *format* of a tab spec is practitioner convention, so tabwright's spec schema is a design choice. It is not a standard to comply with.

**What the codes do require** (industry_convention, binding on members):
- Findings must be "clearly and adequately supported by data" and kept distinct from interpretation and recommendations (ESOMAR 2025 Art 7(d), METH-05; MRS Rules 60-61, METH-06).
- Clients get enough technical information (method, data sources, quality controls, analysis used, limitations) to judge validity (ESOMAR Art 7(c); MRS Rules 57-59).
- Calling a sample "Nat Rep"/"City Rep" requires reporting the sampling characteristics and parameters used (MRS Rules 58-59 comments, METH-06).
- If AI is used in analysis or reporting, the client must be told, along with the extent of human oversight (ESOMAR Art 7(e), Art 9(b); AAPOR III.A.12, METH-04). **This applies directly to tabwright, where an LLM drafts the spec.**

**Exploratory vs confirmatory.** A banner run is largely *exploratory*: every column against every other, on every question. Hundreds of tests at 95% guarantee false positives. Confirmatory work names a small set of comparisons tied to objectives before seeing the data (e.g., "Concept A vs B on purchase intent top-2-box"). The multiplicity problem itself is a statistical_principle. Labelling tables as exploratory and pre-declaring confirmatory families is expert_judgment; the codes require only that conclusions be supported by data. The STAT agent owns the correction methods (Bonferroni, Holm, BH are in v0.1 scope). This document covers only how the *plan* declares which tests are which.

## 2. Probability vs non-probability samples and what "significance" means

Most commercial MR today runs on opt-in online panels with quotas: non-probability samples.

- AAPOR 2010 (METH-02): avoid non-probability online panels "when one of the research objectives is to accurately estimate population values"; avoid claims of "representativeness"; but panels can be fit for use when precise population estimates are not the aim (industry_convention).
- AAPOR 2013 (METH-01): more nuanced. Inference from *any* sample relies on model assumptions, and those assumptions must be stated. Transparency carries "a higher burden" for non-probability samples. The standard margin of error is unsuitable, but "treating estimates as though they had no error at all is not a reasonable option". Precision measures should use terms distinct from probability-sample terms. Write "participation rate", not "response rate".
- AAPOR 2012 statement (METH-03): "impossible to develop statistically valid margins of sampling error from nonprobability surveys"; model-based (credibility) intervals hold only if the model holds (statistical_principle).
- AAPOR Code III.A.8 (METH-04): for non-probability samples, report precision only with a full model description, validated assumptions and calculation method. Otherwise state that the sample was non-probability and precision measures are not provided.
- MR practice (METH-07, METH-11): banner tables routinely carry automated significance letters regardless of sample type (industry_convention).

**Reading for tabwright.** A column-proportion z-test on opt-in data is arithmetically well defined, but its p-value is valid only under a simple-random-sampling model that the design does not support. It works as a *screening indicator of differences larger than chance variation would produce under SRS*. It does not license a population inference. The engine can compute it but must say what it is: no "margin of error" wording, a mandatory disclosure, and the sample type recorded in the spec. Weighting (Kish effective base) addresses variance inflation from weights only, not selection bias.

## 3. Quotas and representativeness

- Quotas control the achieved composition on a few variables. They do not make a sample a probability sample (statistical_principle; consistent with METH-01, METH-02).
- AAPOR III.A.5 requires disclosure of any quotas, and III.A.9 requires disclosure of weighting variables and parameter sources, or a statement that data are unweighted (METH-04).
- MRS: a "Nat Rep" label needs the parameters behind it (METH-06).
- Consequence for tables (statistical_principle): a variable used as a hard quota or weighting target has a distribution fixed by design. Testing its marginal distribution against the total, or reading it as a finding, is meaningless. Using it as a banner is fine.

## 4. Methodology modules (v0.1)

### 4.1 Usage & attitude (U&A)
No specific source opened; expert_judgment. Tabulation needs: penetration/usage frequency (single-response with nets, e.g., "any usage", "weekly+"), brands used (multi-response sets, both dichotomy and category layouts, with "total mentions" vs "total respondents" bases), attitude batteries as grids with top-2/bottom-2 nets and means, and classification banners (user type, heavy/medium/light). Main base traps: "among users of X" filters and multi-response percentages summing over 100%.

### 4.2 Brand health tracking and the brand funnel
- Funnel stages (e.g., aided awareness → consideration → regular usage) are per-brand measures. In Qualtrics' implementation each stage % uses **total respondents**, and the **conversion ratio = stage count / count at the immediately preceding stage** (METH-10, software_practice).
- Stages are **not automatically nested**: a respondent can report a higher stage without the lower one, and a higher stage can exceed a lower one. Nesting has to be enforced by questionnaire routing or by a filter (METH-10). Practitioner definitions vary (nested "among aware" vs total-base). Only one source was opened on this, so it is a conflict to configure, not a settled rule.
- Unaided vs aided awareness: not covered by the opened source (gap). Practice is to report unaided as a coded open-end/first-mention and aided as a multi-response list.
- Tracking (wave-on-wave tests, harmonisation) is declared *planned* in v0.1 → `unsupported_method`.

### 4.3 CSAT / NPS
- NPS (METH-08, industry_convention, owner's definition): 0-10 likelihood-to-recommend; promoters 9-10, passives 7-8, detractors 0-6; NPS = %promoters − %detractors. Passives stay in the base. Bain says nothing on missing/DK handling, display format or significance testing (gap → STAT for variance of a difference of two multinomial shares).
- CSAT: usually a 5- or 7-point scale reported as top-2-box (and/or top-box), bottom-2-box and mean (METH-07 for nets and summary stats; the specific box conventions are industry_convention, agency/client-specific). Scale direction and non-substantive codes (DK/NA) must be declared. Inferring them from labels is error-prone (expert_judgment).

### 4.4 Concept testing: monadic vs sequential monadic
- **Monadic**: each respondent sees one concept. Concepts are compared across *independent* cells, which suits norms/action standards (METH-09). Cells should be matched on key demographics (expert_judgment).
- **Sequential monadic**: each respondent rates 2-4 concepts in rotated order. Comparisons between concepts are **within-respondent (dependent)**. First-position halo and carry-over make position checks and a "first-position" (pseudo-monadic) read standard practice (METH-09, agency_preference).
- Statistical consequence (statistical_principle): independent-sample column tests (two-proportion z, Welch t) are the wrong test for a within-respondent concept comparison, because the samples fully overlap. The v0.1 overlap-adjusted test path or a paired test is needed; if neither is validated, return `unsupported_method`. Hand this to STAT.
- Cell-size heuristics (100-150 monadic, 75-100 per concept sequential) are vendor rules of thumb (METH-09), not requirements. In tabwright they map to configurable low-base thresholds.

### 4.5 Other methodologies: "what tabulation needs" notes only (all gaps)
| Methodology | What tabulation needs | v0.1 status |
|---|---|---|
| Ad testing | Exposed vs control cells (independent), recall/persuasion measures, norms comparison, possibly pre/post | Tables OK as monadic cells; norms database out of scope |
| Shopper | Purchase-occasion level data (one respondent, many trips) → unit of analysis ≠ respondent; weighting by occasions | Gap: needs level/loop data model |
| Employee | Small units, anonymity thresholds (minimum n reporting suppression), org hierarchy banners | Partly covered by minimum-base suppression; hierarchy roll-ups gap |
| Segmentation | Segment variable delivered from external model; tabulate profiles by segment | Tabulation of a supplied segment variable OK; creating segments `unsupported_method` |
| Multi-country | Per-country tables; a combined total needs an explicit country weighting rule (population-proportional vs equal weight per country); translation-consistent codeframes | Requires declared rule; harmonisation planned |
| Tracking | Wave variable, wave-on-wave tests, trend tables, questionnaire/codeframe change control | Wave tests and harmonisation `unsupported_method` |
| Pricing | Van Westendorp curves, Gabor-Granger demand curves | `unsupported_method` |

## 5. Engineering requirements

Evidence type in parentheses. The rule engine severities (BLOCKER/ERROR/WARNING/REVIEW/INFO) are proposed defaults for Stage 2.

- **METH-R01**: The tabulation spec has a required `sample.design` field with enumerated values `probability | non_probability | mixed | census | unknown`. With no value, validation fails (BLOCKER). There is no default. [METH-01, METH-04] (industry_convention)
- **METH-R02**: When `sample.design` ≠ `probability`, no output (Excel, JSON, CLI text) contains the strings "margin of error", "margin of sampling error" or "MOE". A test scans all rendered text for these strings. [METH-01, METH-03, METH-04] (statistical_principle)
- **METH-R03**: When `sample.design` ≠ `probability` and any significance test is run, the methods sheet carries a fixed disclosure: the sample was selected by a non-probability method, tests assume simple random sampling and indicate differences beyond SRS chance variation, and they are not measures of population sampling error. Every table footnote that shows sig letters references it. [METH-01, METH-03, METH-04] (industry_convention)
- **METH-R04**: A profile switch `nonprob_tests: run_with_disclosure | suppress` exists, default `run_with_disclosure`. With `suppress`, no sig letters or intervals are produced and the AAPOR III.A.8 statement "measures of precision are not provided" is printed. [METH-03, METH-04, METH-07, METH-11] (agency_preference; see Conflict C1)
- **METH-R05**: The Excel methods/disclosure sheet always contains: sample design and source/supplier; fieldwork dates; unweighted completes; quota variables (or "no quotas"); weighting method, variables and target-parameter sources, or the literal statement "Data are unweighted"; data-quality exclusions with counts; test type, confidence level and multiplicity correction; effective-base usage; low-base thresholds. A missing input is an ERROR, unless it is explicitly set to `not_disclosed` with a reason, which gives a REVIEW. [METH-04, METH-05, METH-06] (industry_convention)
- **METH-R06**: Every table shows the question text (or a declared paraphrase flagged as such) and a base description in words (who was asked plus the filter), with the unweighted base, and also the weighted base when weights apply. A test checks that each Result object has non-empty `question_text` and `base_label` and that the rendered sheet contains them. [METH-04, METH-06, METH-07] (industry_convention)
- **METH-R07**: The spec allows `objectives[]` with IDs, and each table and banner group may reference objective IDs. QA reports objectives with no linked table (REVIEW) and banner groups with no objective (INFO). [METH-05 Art 7(a)] (expert_judgment)
- **METH-R08**: Each test family is declared `exploratory` (default) or `confirmatory`. Confirmatory comparisons are listed explicitly in the spec, and the spec hash in the run manifest predates the run output. Tables from exploratory families carry the footnote "exploratory: multiple comparisons, see correction" and use the profile's correction setting. [METH-05 Art 7(d)] (statistical_principle for multiplicity; expert_judgment for the mechanism)
- **METH-R09**: Table cells contain only engine-computed values and spec-declared labels. LLM-written commentary, if exported at all, goes to a separate sheet titled as interpretation and is never written into table ranges. A test asserts that no table range cell holds free text outside declared labels. [METH-05 Art 7(d), METH-06 Rule 60] (industry_convention)
- **METH-R10**: The methods sheet carries an AI-use statement: an LLM assisted in drafting the tabulation spec, every number was computed by deterministic code, and the spec was approved by a named human (from the manifest's `spec_approved_by`). The run blocks if `spec_approved_by` is empty and the spec origin is `llm`. [METH-04 III.A.12, METH-05 Art 7(e), Art 9(b)] (industry_convention)
- **METH-R11**: Labels such as "nationally representative" or "Nat Rep" appear in output only when the spec supplies the quota and/or weighting target parameters and their source. Otherwise validation raises an ERROR. [METH-02, METH-06 Rules 58-59] (industry_convention)
- **METH-R12**: When `sample.design` ≠ `probability`, the disclosure fields use "participation rate", never "response rate". A spec field named `response_rate` on a non-probability study raises a WARNING and is renamed in output. [METH-01] (industry_convention)
- **METH-R13**: Variables declared as quota or weighting targets are flagged in metadata. A significance test requested on such a variable's marginal distribution versus total raises a REVIEW: its distribution is fixed by design. Using the variable as a banner is allowed. [METH-01, METH-04] (statistical_principle)
- **METH-R14**: NPS is computed from a declared 0-10 item as 100 × (Σw·[9-10] − Σw·[0-6]) / Σw·[0-10 valid]. Passives stay in the denominator; declared non-substantive codes are excluded from it. The result displays as a number from −100 to +100 without a % sign, with decimals configurable (default 0). The NPS base is printed. A synthetic test checks the value against a hand calculation. [METH-08] (industry_convention)
- **METH-R15**: The NPS item must have valid codes exactly 0..10, or an explicit `nps_mapping` in the spec. Otherwise BLOCKER. Promoter/passive/detractor nets are generated with Bain cutoffs unless the client profile overrides them, and any override is printed in the footnote. [METH-08] (industry_convention)
- **METH-R16**: A brand funnel spec must declare `stage_base: total | previous_stage` and `nested: true | false`, with no defaults (BLOCKER if missing). Stage % uses the declared base. The conversion ratio is always weighted count(stage k) / weighted count(stage k−1), and the stage k−1 base is printed beside it. [METH-10] (software_practice)
- **METH-R17**: For every funnel, the engine reports a nesting diagnostic: for each brand and stage, the number of respondents at stage k who are not at stage k−1. If `nested: true`, those respondents are excluded from stage k and the count is footnoted. If `nested: false` and the count is > 0, an INFO note is shown. [METH-10] (software_practice)
- **METH-R18**: Low-base checks on conversion ratios use the stage k−1 (denominator) base, not the total base. [METH-10] (statistical_principle)
- **METH-R19**: A concept-test spec declares `design: monadic | sequential_monadic | comparative`, the concept-exposure variable and, for sequential designs, the position variable. A sequential design without a position variable is an ERROR. [METH-09] (agency_preference)
- **METH-R20**: For `sequential_monadic`, the engine produces (a) all-position concept tables, (b) first-position tables (respondents who saw the concept first), and (c) a concept × position count table with a rotation-balance flag. The flag is a WARNING if any concept's first-position share deviates from 1/k by more than a configurable tolerance (default ±5 points). [METH-09] (agency_preference)
- **METH-R21**: Comparisons between concepts measured on the same respondents (sequential monadic all-position reads) never use independent-sample column tests. They go to the validated dependent/overlap-adjusted path, or else return `unsupported_method`. A test asserts that the independent z-test is refused for fully-overlapping columns. [METH-09] (statistical_principle; hand-off to STAT)
- **METH-R22**: For `monadic` designs, the profiler compares cells on the declared matching variables and raises a WARNING when cell compositions differ beyond a configurable threshold. [METH-09] (expert_judgment)
- **METH-R23**: Rating-scale summaries (top-k box nets, mean, median, SD, SE) require a declared scale direction and a declared list of non-substantive codes. If a value label matches DK/NA/refused patterns and is not declared, BLOCKER. Box nets are defined by explicit codes, never inferred. [METH-07] (expert_judgment)
- **METH-R24**: Every banner includes a Total column first, unless a profile disables it explicitly (recorded in the manifest). A banner with more than a configurable number of points per page (default 20) gives an INFO about splitting across pages. [METH-07, METH-11] (industry_convention)
- **METH-R25**: A combined total across countries or markets requires a declared `market_weighting: population_proportional | equal | custom`. Without it, the combined total column is not produced (ERROR). [expert_judgment; gap]
- **METH-R26**: Requests for wave-on-wave tests, Van Westendorp/Gabor-Granger, segmentation creation, conjoint or MaxDiff return `unsupported_method` with the method name, and no approximation. [plan scope] (expert_judgment)

## 6. Conflicts

**C1. Significance testing on non-probability samples.**
- AAPOR (METH-01, METH-03, METH-04): no valid margin of sampling error from opt-in samples. Report precision only with a disclosed, validated model, or state that none is provided.
- MR practice (METH-07, METH-11): banner sig letters are routine on panel data.
- Condition: the two can be reconciled if tests are framed as SRS-based screening, not population inference.
- Recommended default: `run_with_disclosure` (METH-R03/R04), with MOE wording banned (R02).
- Configurable: yes (`suppress` for AAPOR-strict/public-release profiles).

**C2. Representativeness of opt-in panels.**
- AAPOR 2010 (METH-02): avoid panels when estimating population values; avoid "representative" claims.
- AAPOR 2013 (METH-01) and ESOMAR Art 7 (METH-05): fit for purpose with transparency about limitations.
- MRS (METH-06): "Nat Rep" allowed if the parameters are disclosed.
- Recommended default: allow representativeness labels only with disclosed parameters (R11). Not configurable below that floor.

**C3. Brand funnel base and nesting.**
- Qualtrics (METH-10): stages on the total base, conversion on the previous stage, no forced nesting.
- Other practitioners (seen only in search snippets, not opened, so unverified) report "among aware" nested stages.
- Recommended default: none. The spec must declare both (R16), and the nesting diagnostic is always shown (R17).

**C4. Sequential monadic: all-position vs first-position read.**
- METH-09 recommends position analysis and flags first-position halo. Agencies differ on whether the headline read is first-position or all-position.
- Recommended default: produce both (R20), with the client profile choosing which is the headline sheet.

**C5. ESOMAR article numbering.**
- The 2016 edition (Art 7 Transparency, Art 8 Publishing) differs from the 2025 edition (Art 7 Fit for Purpose, Art 8 Transparency, Art 9 Publishing Findings).
- Rulebook citations should use the 2025 numbering and record the edition.

**C6. NPS display.**
- Bain (METH-08) does not say whether NPS is shown as a number or a percentage.
- Recommended default: signed number, no % sign, 0 decimals. Configurable in the reporting profile.

## 7. Gaps

- **ISO 20252:2019 clause text** (data processing, analysis, reporting, access panels): not accessed (403/paywall); metadata only. The plan should not cite specific ISO clauses until verified.
- **Groves et al., Malhotra**: not opened. Textbook backing for total survey error framing and the agency analysis-plan workflow is unverified this session.
- **ESOMAR guidance notes** (e.g., on online sample quality, *Questions to help buyers of online samples*): not opened.
- **No authoritative banner-plan or tab-spec standard** exists in the sources found. Spec format is a design decision.
- **U&A module**: no source opened; requirements are expert judgment.
- **NPS significance testing / variance**, and **sig tests of conversion ratios**: not covered by opened sources. Hand off to STAT.
- **Unaided vs aided awareness** tabulation conventions (first mention, total unaided): not sourced.
- **CSAT box conventions** (top-box vs top-2-box per scale length): agency/client-specific, no standard found.
- **Concept-test cell-size and position-effect thresholds**: vendor rules of thumb only (METH-09).
- **Out-of-scope methodologies** (ad testing, shopper, employee, segmentation, multi-country harmonisation, tracking, pricing): only "what tabulation needs" notes in §4.5. Each needs its own research pass before implementation.
- **AAPOR Code page**: it states a June 2026 revision of Section III; read via a fetched summary of the web page, not the full code PDF. Item wording should be re-verified before quoting in the rulebook.
