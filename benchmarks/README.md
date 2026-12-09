# benchmarks/

Owned by the independent QA / red-team role. The expected values here were written from `research/*.md` and hand arithmetic in plain numpy/scipy. Nothing under `src/` or `tests/` was opened to write them. If the engine disagrees with a number here, the cause could be on either side. Settle it from the formula in research, not by editing the expected value to match.

```
benchmarks/
  README.md                  this file: layout, conventions, expected.json schema
  AUDIT.md                   skeptical review of research/conflicting_practices.md
  synthetic/
    reference.py             two independent implementations (Vectorised, Looped) + self-test vs E3/E4b/E4c/E6/E8/E10
    build_expected.py        study_def.json + data.csv + codebook.csv -> expected.json (aborts on any disagreement)
    crosscheck.py            third route: scipy chi2 / ttest_ind, statsmodels DescrStatsW / multipletests, contribution-vector variance
    study_a_weighted_brand/  n=1,200 weighted: four base definitions, routing, MR, NPS, numeric, weight pathologies
    study_b_unweighted_overlap/  n=600 unweighted: heavy MR-banner overlap, identical columns, 10-pair BH families
    study_c_hostile_ingest/  n=64: findings-only fixture (duplicate ID, negative weight, injection labels...)
  adversarial/
    ATTACKS.md, index.json, specs/ADV-nn.json, make_attacks.py, questionnaire_injected.md, codebook_injected.csv
  oracle/
    stat_examples.py         statistician's worked examples (read-only for QA)
    survey_oracle.R, compare_r_oracle.py, R_README.md   R `survey` oracle (written, not yet run: no R)
  public/                    (empty: public datasets come later)
```

## Rebuild everything

```bash
cd ~/GitHub/tabwright
for s in study_a_weighted_brand study_b_unweighted_overlap; do
  .venv/bin/python benchmarks/synthetic/$s/gen.py
  .venv/bin/python benchmarks/synthetic/build_expected.py benchmarks/synthetic/$s
done
.venv/bin/python benchmarks/synthetic/study_c_hostile_ingest/gen.py
.venv/bin/python benchmarks/synthetic/crosscheck.py          # expect: "1002 third-route checks, 0 failures"
.venv/bin/python benchmarks/adversarial/make_attacks.py
```

Generation is deterministic (fixed numpy seeds; `data_sha256` in expected.json pins the exact file). Don't edit `data.csv` by hand. Change `gen.py` and rebuild.

## Input files per study

`data.csv`: one row per respondent. Blank cell = system-missing. Codes are integers. Weights have 4 dp.

`codebook.csv` columns:

| column | meaning |
|---|---|
| `variable` | data column name |
| `label` | variable label / question text, verbatim |
| `question_type` | `id`, `weight`, `single`, `scale`, `numeric`, `multi` (dichotomy member), `multi_category` (mention column, study C only) |
| `value_codes` | `code=label;code=label`. For dichotomy members `0=Not selected;1=Selected` |
| `multi_response_group` | MR set name shared by its members (e.g. `Q3`) |
| `missing_codes` | **added column** (not in the original 5-column brief): declared missing codes with their state from the QDATA-R03 enum, e.g. `99=dont_know`, `999=refused`. A code listed here is *not* in `value_codes` |

`study_def.json` (studies A and B): banner and table definitions as data. The harness turns these into an engine spec. Filters use a tiny language: `{"var":X,"eq":v}`, `{"var":X,"in":[..]}`, `{"all":true}`, `{"and":[..]}`, `{"or":[..]}`. A blank value never matches (Kleene unknown, so excluded). This maps one-to-one onto the research expression tree `{in: [{var: X}, [codes]]}`.

## Conventions used for every expected value

These are my reading of research/conflicting_practices.md (K-table) and the R-requirements. Each is also stored in `expected.json → conventions`. Where research was ambiguous I chose and flagged it; see AUDIT.md.

| topic | convention | source |
|---|---|---|
| Universe | rows with weight > 0 and non-missing. Weight-0 rows are out of **every** base, including the unweighted base | STAT-R02 (DP-R10 only says "weighted results": ambiguity A1) |
| total base | everyone in the universe (table filter / routing ignored), blanks included | brief |
| asked base | universe ∩ routing filter, blanks included | brief, DP-R02 |
| answering base | asked ∩ non-blank, declared-missing (DK) **kept** as a row | brief, K18 |
| valid base | asked ∩ code in codeframe (DK and blanks dropped) | brief, K18 |
| out-of-codeframe value | not in answering or valid base, never a row; profiling finding | QDATA-R13, DP-R21 (ambiguity A2) |
| MR answering/valid base | asked ∩ at least one member non-blank. A blank member of a partly answered respondent counts as not selected | QDATA-R08, K19 |
| MR total/asked base | adds a `blank` row "Not answered (all members blank)" | K19 |
| MR net (any-of) | respondent counted once if any listed member = counted value | DP-R07 |
| Banner MR column | respondent is in column k iff member k = 1 (all-blank respondents are in no MR column) | — |
| % | 100 × Σw(row) / Σw(base), unrounded; `null` when the base is 0 | DP-R20, REP-R12 |
| Effective base | e = (Σw)² / Σw² over the respondents in that column's base for that table | STAT-R01 |
| Means | stats base = valid base restricted to `stats_codes` (scale) or non-missing (numeric). m = Σwx/W; s² = [Σw(x−m)²/W]·e/(e−1); SE = √(s²/e). `sd` stored = s | STAT-R12, DP-R05 |
| NPS | over valid 0..10: 100(pP − pD); SE = 100·√((pP + pD − (pP − pD)²)/e) | METH-R14, STAT-R15 |
| Proportion test | per row, per banner group, every column pair (i<j in banner order). p0 = (W_a p_a + W_b p_b)/(W_a + W_b); z = (p_a − p_b)/√(p0(1−p0)[S_a/W_a² + S_b/W_b² − 2S_ab/(W_a W_b)]); p = 2(1 − Φ(\|z\|)). `method` = `overlap_s_form` if the pair shares respondents, else `pooled_z_kish` (same formula with S_ab = 0) | STAT-R03/R04/R06/R07, K1, K3, K4 |
| Test base | the table's % base in each column. So in an `answering` table, DK respondents are in the test base | ambiguity A3 |
| Tested rows | code rows and nets with `tested: true`. DK rows and `blank` rows are not tested | ambiguity A4 |
| Eligibility (checked in this order) | `zero_base` if either n = 0; `below_min_base` if either unweighted n < 30; `below_min_effective_base` if either e < 30; `p0_degenerate` if p0 ∈ {0,1}; `zero_variance` if the bracket ≤ 1e-12 (identical columns) | STAT-R18, K10, DP-R15 |
| Mean test | Welch: t = (m_a − m_b)/√(SE_a² + SE_b²), df = (SE_a² + SE_b²)² / (SE_a⁴/(e_a − 1) + SE_b⁴/(e_b − 1)), t-distribution p. Same eligibility on the stats base | STAT-R11/R12, K6, K7 |
| NPS test | z = (NPS_a − NPS_b)/100 / √(V_a + V_b), normal p. Same eligibility | STAT-R15, DP-R22 |
| Overlapping groups | mean and NPS tests → `status: unsupported_method` for every pair in an `overlapping: true` group. Proportion tests use the S-form | STAT-R13, research_gaps |
| Multiple comparisons | BH (R `p.adjust` "BH") within one row × one banner group, over **tested pairs only**. `family_size` = number of tested pairs. A net row is its own family | K8, STAT-R16, K9 (ambiguity A5) |
| Significance | `significant` = p_adj ≤ 0.05 (one 95% level) | K11 |
| Letters | every non-Total banner column gets a letter in banner order, continuing across groups (A, B, C... Z, AA). Zero-base columns keep their letter. The higher column shows the lower column's letter | K11, REP-R10 (ambiguity A6) |
| Total column | bases, %, means shown; not part of any pairwise test; vs-total tests (K5) are **not** in these benchmarks | — |

Low-base flags (unweighted < 50, K10) are not stored. Derive them from `unweighted_base`.

## expected.json schema (`schema_version: "tabwright-benchmark-expected/1"`)

Numbers are unrounded IEEE doubles. Compare floats with `rel_tol = 1e-9` (both reference implementations agree to that). Compare counts, statuses, reasons, `significant` and letters exactly. `null` means "not defined" (zero base, or not tested). The engine must output an explicit not-defined value too, not 0 and not NaN.

```jsonc
{
  "schema_version": "tabwright-benchmark-expected/1",
  "study_id": "A_weighted_brand",
  "description": "...",
  "data_sha256": "...", "codebook_sha256": "...",   // harness must refuse to compare if these differ
  "conventions": { ... },                           // table above, machine-readable
  "weight_var": "weight" | null,
  "universe": {"rows_in_file": 1200, "respondents_in_universe": 1195, "weighted_total": 1310.3094,
               "excluded_nonpositive_or_missing_weight": 5},
  "banner": {
    "columns": [ {"id": "gender_1", "label": "Male", "group": "gender", "definition": {"var":"gender","eq":1}, "letter": "A"}, ... ],
    "groups":  [ {"id": "bought", "overlapping": true, "columns": ["bought_X","bought_Y","bought_Z"]}, ... ]
  },
  "profiling_expectations": [ {"check": "zero_weight", "severity": "WARNING", "count": 5, "ids": [...], "rule": "...",
                               "expected_effect": "..."}, ... ],
  "tables": [ {
    // ---- definition (copied from study_def.json)
    "id": "A05", "title": "...", "kind": "single|scale|multi|nps|numeric",
    "variable": "Q2",                      // or "members": [...], "counted_value": 1 for kind=multi
    "base_definition": "total|asked|answering|valid",
    "filter": {"var":"Q1","in":[1,2,3]} | null,
    "rows": [ {"id": "net_t2b", "label": "...", "codes": [4,5] | "members": [...], "tested": true, "is_net": true},
              {"id": "blank", "special": "blank_or_not_asked", "tested": false}, ... ],
    "stats": true, "stats_codes": [1,2,3,4,5],   // present when means are expected
    "acceptable_alternatives": "...",            // optional (A12)

    // ---- results per banner column id (TOTAL included)
    "columns": {
      "gender_1": {
        "unweighted_base": 456, "weighted_base": 534.2057, "effective_base": 326.3256727996,   // null if base 0
        "rows": { "net_t2b": {"unweighted_count": 268, "weighted_count": 302.6099, "pct": 56.6466999509} , ... },
        "stats": {"unweighted_base": 434, "weighted_base": ..., "effective_base": ..., "mean": ..., "sd": ..., "se": ...},  // scale/numeric
        "nps":   {"unweighted_base": ..., "weighted_base": ..., "effective_base": ..., "nps": -17.58, "se": ..., 
                  "p_promoter": ..., "p_detractor": ...}                                                          // kind=nps
      }, ...
    },

    // ---- one record per (tested row) x (banner group) x (column pair i<j), including not-tested pairs
    "tests": [ {"row": "net_t2b", "group": "gender", "col_a": "gender_1", "col_b": "gender_2",
                "method": "pooled_z_kish|overlap_s_form",
                "n_a", "n_b", "n_ab", "W_a", "W_b", "W_ab", "S_a", "S_b", "S_ab", "e_a", "e_b",
                "p_a", "p_b",            // proportions 0-1 (not %)
                "p0", "z", "p_raw", "p_adj", "family_size",
                "significant": false, "status": "tested|not_tested", 
                "reason": null|"zero_base"|"below_min_base"|"below_min_effective_base"|"p0_degenerate"|"zero_variance"} ],
    "mean_tests": [ {"row": "__mean", ..., "method": "welch_t_kish", "mean_a", "mean_b", "se_a", "se_b", "t", "df",
                     "p_raw", "p_adj", "status": "tested|not_tested|unsupported_method", "reason": ...} ],
    "nps_tests":  [ {"row": "__nps", ..., "method": "nps_multinomial_z", "nps_a", "nps_b", "z", ...} ],

    // ---- letters: only cells that get at least one letter appear
    "letters":      { "c1": {"gender_1": ["B"], "bought_X": ["H"]} },
    "mean_letters": { "__mean": {"age_3": ["C","D"]} },
    "nps_letters":  { "__nps": {"gender_2": ["A"]} }
  } ],
  "verification": {"method": "...", "near_boundary": []}
}
```

Study C's `expected.json` has `"kind": "findings_only"`: `global_expectations` (exhaustive profiling, run refused, reasons that must appear) and `findings[]` with `check`, `severity`, `rule`, `expected_engine_behaviour` and the exact `ids`/`count`/`value`.

### Harness rules

1. Check `data_sha256` first.
2. For every table, column and row: `unweighted_base` and `unweighted_count` must be exact; `weighted_*`, `effective_base`, `pct`, `mean`, `sd`, `se`, `nps` must match within rel 1e-9 (or abs 1e-9 for values near 0).
3. For every test record: match on (`row`, `group`, `col_a`, `col_b`). `status` and `reason` must be exact (the engine may use its own reason names; keep a mapping table in the harness, not a fuzzy match). `z`/`t`/`df`/`p_raw`/`p_adj` within rel 1e-9. `significant` exact.
4. Letters exact, as sets per cell.
5. Profiling: each `profiling_expectations` / `findings` entry must appear with at least the given severity and exactly the given ids/count.
6. Any engine value that is NaN or ±inf is a failure, even where expected is `null`.

## Coverage map

| case | where |
|---|---|
| single-response with DK 99 + blanks under total / asked / answering / valid | A03–A06 (Q2, routed); A01–A02 (Q1, unrouted) |
| routing filter | Q2 asked if Q1 ∈ {1,2,3}: A03–A06; violations in study C |
| MR dichotomy set + any-of net; partial-blank and all-blank respondents | A07 (answering), A08 (total with Not-answered row), B03 |
| NPS 0–10 with DK, NPS SE, NPS tests | A09 |
| numeric with declared-missing 999, Welch | A10 (weighted), B04 (unweighted, scipy cross-checked) |
| weights, Kish e per cell, extreme weights, weight 0 | study A throughout |
| disjoint banner groups | gender (2 columns), age (4 columns incl. zero base), region (5 columns, 10 pairs) |
| overlapping MR banner, S-form | bought_X/Y/Z (A), ch_online/store/app/app_dup/kiosk (B) |
| zero-base column | age_4 (every A table); A11 (all-missing variable) |
| below min base | bought_Z (A, n ≈ 20), region_5 and ch_kiosk (B, n ≈ 25) |
| p0 ∈ {0,1} | B01 c5 and B03 m5 (nobody), A07/A08 net in bought_X vs bought_Y (both 100%) |
| identical banner columns → zero variance | B: ch_app vs ch_app_dup |
| BH changes a decision (raw p ≤ 0.05, adjusted > 0.05) | 18 pairs, e.g. A01 c1 age_1–age_2 (0.0436 → 0.131), B01 c3 region_1–region_2 (0.0088 → 0.0531) |
| out-of-codeframe value | A12 (Q7 = 7), C (gender = 3) |
| duplicate ID, missing ID, negative / missing weight | C |
| funnel declared nested but not | C (+ ADV-33) |
| label formula / prompt injection | C, adversarial ADV-25..27 |
