# Questionnaire and survey data review (QDATA)

Stage 1 research, agent prefix QDATA. Date 2026-12-09. Scope: what tabwright v0.1 needs to ingest `.sav`, CSV and Excel-with-codebook files correctly, profile them against a questionnaire, and build multi-response sets and grids. Sources are in `research/register_parts/QDATA.csv`. Evidence type is shown in brackets after each claim.

## 1. Sources and what they are good for

| ID | Source | Access | Use |
|---|---|---|---|
| QDATA-01 | IBM SPSS MRSETS syntax (v24) | partial | MRSETS keywords, `$` names |
| QDATA-02 | IBM SPSS MRSETS overview (v24) | full | MD vs MC semantics, sets saved in file |
| QDATA-03 | IBM SPSS MISSING VALUES syntax (v25) | partial | declaration syntax |
| QDATA-04 | IBM SPSS MISSING VALUES overview (v23) | full | 3-value limit, 8-byte strings, user vs system missing |
| QDATA-05 | PSPP dev guide, Variable Record | full | binary encoding of missing specs (range + 1 discrete) |
| QDATA-06 | PSPP dev guide, MR Sets Records | full | binary encoding of MR sets (C/D/E types) |
| QDATA-07 | pyreadstat documentation | full | reader options and metadata object |
| QDATA-08 | Local experiment, pyreadstat 1.3.8 | full | what the reader actually returns |
| QDATA-09 | Qualtrics export options | full | blank vs -99 vs 0, split multi-value fields |
| QDATA-10 | Triple-S XML 2.0 (Walr rendering) | full | open interchange types; bitstring/spread MR layouts |
| QDATA-11 | GSS Missing-Data Codes (NORC, 2022) | full | typed missing semantics: inapplicable vs no answer vs DK |
| QDATA-12 | Forsta/Decipher report-settings attributes | metadata (HTTP 403) | not read; snippet only |

Not opened this session (listed as gaps, not cited): Groves et al. *Survey Methodology*, AAPOR Standard Definitions, DDI Codebook/Lifecycle, Confirmit and SurveyMonkey export docs, official Triple-S PDF.

## 2. Findings

### 2.1 SPSS missing values: what the file can hold

- A numeric variable can declare up to three discrete user-missing values, or a range, or a range plus one discrete value. The binary field `n_missing_values` encodes 0-3, -2 (range) or -3 (range + one) [QDATA-04, QDATA-05] (software_practice).
- String variables cannot have ranges, and string missing values are limited to 8 bytes; long strings keep missing values in a separate record [QDATA-04, QDATA-05] (software_practice).
- System-missing is assigned "when no legal value can be produced"; user-missing values are treated like system-missing by default in SPSS procedures [QDATA-04] (software_practice). That default is an SPSS convention, not a statistical rule. Tabwright needs its own written policy.
- User-missing codes carry **no meaning** in the file: 98 might be DK in one study and a valid count in another. The only typed semantics come from value labels and the codebook [QDATA-04, QDATA-11] (expert_judgment).

### 2.2 What pyreadstat 1.3.8 actually returns (local experiment, QDATA-08)

I wrote synthetic `.sav` files with `pyreadstat.write_sav` (value labels, discrete user-missing 98/99, a range -99..-90, a string user-missing 'x', measure levels) and read two upstream pyreadstat test files (`multiple_response/simple_alltypes.sav`, `missing_data/missing_test.sav`). Observations:

1. **`user_missing=False` (the default)**: every user-missing value becomes `NaN`, the same as system-missing, **and `meta.missing_ranges` comes back empty `{}`**. The missing specification itself is lost, not just the values. The docs say the ranges "appear ... when using the option user_missing=True" [QDATA-07] but do not warn that the default silently discards them.
2. **`user_missing=True`**: original codes are kept (98, 99, -99, 'x') and `missing_ranges` is filled as a list of `{'lo','hi'}` dicts per variable. Discrete values appear as `lo == hi`; a range-plus-discrete spec reads as two entries, e.g. `[{'lo':97,'hi':99},{'lo':-99,'hi':-99}]`.
3. **MR sets**: `meta.mr_sets` is returned whether or not `user_missing` is set, e.g.
   `{'mymrset': {'type':'D','is_dichotomy':True,'counted_value':1,'label':'My multiple response set','variable_list':['bool1','bool2','bool3']}, 'categorical_array': {'type':'C','is_dichotomy':False,'counted_value':None,'label':'','variable_list':[...]}}`.
   The set name has its leading `$` stripped. `counted_value` is an int. Category-set members can be string variables. `write_sav` has no MR-set parameter, so test fixtures with MR sets can't be produced with pyreadstat; they need upstream test files or another writer.
4. **Measurement level**: unset measure reads as `'unknown'`. It is not a reliable question type signal.
5. **Strings have no system-missing**: `None`/`NaN` written to a string column read back as `''`. A blank string and a never-answered string can't be told apart.
6. **Value label keys are floats** (`{1.0:'Yes', 98.0:'DK'}`), even for integer codes.
7. **`apply_value_formats=True` without `user_missing=True`** turns user-missing cells into `NaN` before applying labels, so 'DK'/'Refused' labels disappear from the frame.
8. `write_sav` rejects more than 3 discrete missing values with `PyreadstatError`, consistent with QDATA-04/05.
9. `metadataonly=True` returns 0 rows and full metadata (`number_rows` populated), which is useful for a cheap `inspect`.

### 2.3 Multiple-response sets in SPSS

- **Multiple dichotomy (MD)**: one variable per answer option; a respondent is counted for each variable equal to the counted value; "other values" are ignored; members need not be dichotomous [QDATA-02] (software_practice).
- **Multiple category (MC)**: N variables each holding a code (first mention, second mention...). All members must share "the same set of values and value labels and the same missing values" [QDATA-02] (software_practice).
- Set definitions are saved in the `.sav` [QDATA-02]. Binary: record 7 subtype 7, or subtype 19 for MD sets labelled by counted values (type `E`). Members are stored as **lowercase short names**, and some real files contain sets with 0 or 1 member [QDATA-06] (software_practice).
- **The base problem**: SPSS MD logic ignores all non-counted values, so "not selected" (0) and "not shown" (blank) both count the same. Qualtrics exports unseen multi-select cells as blank, and seen-but-unselected cells as 0 only if you turn on an option [QDATA-09]. Decipher has a setting for blanks in unseen checkbox cells (snippet only, unverified, QDATA-12). The respondent base for an MR question therefore has to come from routing or "any member non-missing", not from SPSS set metadata.

### 2.4 Other layouts in open standards

- Triple-S types: single, multiple, quantity, character, logical, date, time. Multiple-response data is either a **bitstring** (character position = code, 1/0) or **spread** (k subfields holding codes, 0 = unused). Blank = missing. Serial must be unique and non-missing; weight must be non-negative and non-missing [QDATA-10] (industry_convention).
- In Triple-S a single-variable code with no `score` is left out of the base for statistics (means), though it is still a valid category for percentages [QDATA-10]. This is the "DK counts in the % base but not in the mean" pattern, and it needs its own control, separate from user-missing.

### 2.5 "Not asked" vs "not answered"

- GSS uses separate typed codes: `.i` inapplicable (not shown because of ballot or routing), `.n` no answer/refused, `.s` skipped on web, `.d` don't know, and others. It names the old single code `.m` as ambiguous because it merged DK, NA and IAP [QDATA-11] (agency_preference).
- Qualtrics: blank by default for both unseen and skipped. -99 for seen-but-unanswered only if the user picks that option [QDATA-09] (software_practice).
- SPSS: one system-missing plus up to 3 untyped user-missing codes [QDATA-04].
- Implication: tabwright can't infer the reason from the file. It needs an explicit internal **missing-state model** and a per-study (or per-vendor-profile) mapping from codes to states, plus routing conditions from the questionnaire so it can check "blank" against "should have been asked" (expert_judgment).

### 2.6 Questionnaire-to-data mapping errors to detect (expert_judgment, built on findings above)

1. Questionnaire variable has no column in the data, or a data column is not in the questionnaire/codebook (other than system and admin fields).
2. Value present in the data but not in the codeframe and not declared missing (out-of-codeframe).
3. Codeframe code never seen in the data (zero-frequency). INFO only, because it is often legitimate.
4. Routing violation: a respondent who fails the filter has a valid answer (ERROR), or one who passes the filter is blank (WARNING, item non-response).
5. Single-coded question with a multi-code layout, or an MR set whose members have different value labels or missing specs (MC homogeneity, QDATA-02).
6. MR dichotomy members holding values other than the counted value, 0 and missing (e.g. 2 = "No" in a 1/2 coding). This is legal in SPSS (QDATA-02) but needs the counted value confirmed.
7. Category MR: the same code repeated across mentions for one respondent.
8. Grid rows with different scale codeframes or scale directions (one item reverse-labelled).
9. Constant-sum rows not summing to the stated total; ranking with a rank used twice or ranks skipped.
10. Suspicious sentinel values (-99, -9, 98, 99, 999, 9999) in numeric variables with no missing spec. These are often undeclared missing codes and wreck means.
11. Duplicate or missing respondent IDs; negative, zero or missing weights [QDATA-10].
12. MR set member names that do not resolve to a data column (short names vs long names, QDATA-06).

## 3. Proposed machine-readable question-type taxonomy

Purpose: the LLM planner fills this in from the questionnaire and codebook. Python validates it against the data, then uses it to build bases, nets and MR sets. Every question gets a `type`, a `layout` (how it sits in the data) and a `missing_map`. Types that v0.1 does not tabulate still get a valid entry so they can be profiled and then refused with `unsupported_method`.

```yaml
# question-type taxonomy v0.1 (proposal). JSON Schema to be generated from pydantic models.
question:
  id: Q5                    # questionnaire ID
  text: "Which of these brands have you heard of?"
  type: multi               # enum, see table below
  layout: dichotomy         # enum per type, see table below
  members: [Q5r1, Q5r2, Q5r3, Q5r98]     # data columns, in display order
  member_labels: {Q5r1: "Brand A", ...}  # dichotomy: option labels
  counted_value: 1          # dichotomy only
  codeframe:                # single/multi(category)/scale/grid
    - {code: 1, label: "Brand A"}
    - {code: 98, label: "None of these", exclusive: true}
  scale:                    # scale types only
    points: 5
    direction: ascending    # ascending = higher code is more positive
    score: {1: 1, 2: 2, 3: 3, 4: 4, 5: 5}    # codes with no score are left out of mean/SD
    top_box: [4, 5]
    bottom_box: [1, 2]
  missing_map:              # code -> state. States are a closed enum.
    "": not_asked           # blank / system-missing
    -99: no_answer
    98: dont_know
    99: refused
  base:
    filter: {in: [{var: S2}, [1, 2]]}      # routing condition, restricted expr tree
    exclude_states: [not_asked]            # from the % base
    stats_exclude_states: [not_asked, dont_know, refused, no_answer]  # from mean/SD
  role: analysis            # analysis | screener | id | weight | status | quota | admin | derived
  source: questionnaire     # questionnaire | sav_metadata | inferred (inferred needs confirmation)
```

| `type` | Meaning | Allowed `layout` | v0.1 tabulation |
|---|---|---|---|
| `single` | one code from a codeframe | `single_column` | yes |
| `binary` | yes/no, true/false | `single_column` | yes (as single) |
| `scale` | ordinal rating, Likert, NPS 0-10 | `single_column` | yes, with top/bottom box, mean, NPS |
| `numeric` | open integer/real (age, spend, count) | `single_column` | yes, mean/median/SD/SE; bands via recode |
| `multi` | any number of options | `dichotomy` (one column per option, counted value), `category` (k mention columns holding codes, SPSS MC / Triple-S spread), `bitstring`, `delimited` (one string column like "1,3,7") | yes for dichotomy and category; bitstring/delimited must be transformed to dichotomy first (logged) |
| `grid_single` | items x one scale, e.g. brand battery rating | `wide` (one column per item, e.g. Q7_1..Q7_n), `long` | yes (wide); long = planned |
| `grid_multi` | items x options, each cell a tick (e.g. Q8r1c2) | `dichotomy_matrix` | yes, each row or column as an MR set |
| `grid_numeric` | items x numeric | `wide` | yes (means per item) |
| `constant_sum` | numeric items that must sum to a total | `wide` + `total` | yes as grid_numeric, plus a sum check |
| `ranking` | rank items | `rank_per_item` (column per item holds a rank), `item_per_rank` (column per rank holds an item code) | profiling and validation only; tabulated as grid_single of ranks; dedicated ranking stats are planned |
| `open_text` | verbatim text | `single_column` | profiling only; coding = `unsupported_method` |
| `coded_open` | open-end already coded to a codeframe | `category` or `dichotomy` | yes, as multi |
| `date`, `time` | date/time | `single_column` | profiling only |
| `brand_funnel` | composite of several questions (awareness, consideration, usage...) | `composite` (references other question IDs) | yes (funnel and conversion ratios) |

Missing states (closed enum): `valid`, `not_asked` (routed out or not shown), `no_answer` (shown, skipped), `dont_know`, `refused`, `not_applicable_option` (e.g. "does not apply" offered as an answer), `blank_string`, `out_of_codeframe` (profiling only, never silently treated as missing), `unknown_missing` (system-missing with no routing info to explain it).

## 4. Engineering requirements

QDATA-R01: The `.sav` reader always calls `pyreadstat.read_sav(..., user_missing=True)`. A test asserts that a fixture with user-missing 98/99 and a -99..-90 range yields the original codes in the frame and a non-empty `missing_ranges`. [QDATA-07, QDATA-08] (software_practice)

QDATA-R02: Ingest turns `missing_ranges` into a typed missing spec per variable (discrete list and/or one range) and rejects or flags specs beyond SPSS limits (more than 3 discrete, or more than a range plus one discrete; string missing values over 8 bytes). [QDATA-04, QDATA-05, QDATA-08] (software_practice)

QDATA-R03: Every cell of every analysis variable gets exactly one missing state from the closed enum (`valid`, `not_asked`, `no_answer`, `dont_know`, `refused`, `not_applicable_option`, `blank_string`, `out_of_codeframe`, `unknown_missing`). The state comes from the study's `missing_map`, never from guessed code meanings. A test asserts the state counts add up to N for each variable. [QDATA-04, QDATA-09, QDATA-11] (expert_judgment)

QDATA-R04: Percentage bases and statistics bases are set separately: `base.exclude_states` controls the % base and `base.stats_exclude_states` controls mean/SD/SE. The defaults are: % base excludes `not_asked` and declared user-missing states unless the spec asks to show them as rows; stats exclude every state except `valid`, and also exclude codes with no `score`. [QDATA-04, QDATA-10] (industry_convention; configurable)

QDATA-R05: Unlabelled numeric values the same as common sentinels (-99, -9, -1 when the variable is otherwise non-negative, 98, 99, 999, 9999) in a variable with no missing spec raise a REVIEW finding during profiling, with counts. They are never recoded automatically. [QDATA-09, QDATA-11] (expert_judgment)

QDATA-R06: MR sets in `meta.mr_sets` are imported as `multi` questions: type `D`/`E` becomes `layout: dichotomy` with `counted_value`, type `C` becomes `layout: category`. The `$` prefix is restored for display. Each member name must resolve to a data column (case-insensitive match against short and long names). Unresolved members or sets with fewer than 2 members give an ERROR. [QDATA-01, QDATA-06, QDATA-08] (software_practice)

QDATA-R07: Category-layout MR sets are checked for homogeneity: every member has the same value labels and the same missing spec. A mismatch gives an ERROR that names the differing members. [QDATA-02] (software_practice)

QDATA-R08: For dichotomy MR sets, the default respondent base is respondents for whom at least one member is in state `valid` (counted value or a declared not-selected value), intersected with the routing filter if there is one. Respondents with all members blank count as `not_asked`, not as "selected none". Rule: SPSS's "count anyone" convention is not used. [QDATA-02, QDATA-09] (expert_judgment; configurable)

QDATA-R09: In dichotomy members, values other than the counted value, the declared not-selected value(s) and missing raise a WARNING with counts, because SPSS silently ignores them. [QDATA-02] (software_practice)

QDATA-R10: In category-layout MR sets, a code repeated across mentions for one respondent is counted once for that respondent and reported as a WARNING with the number of affected respondents. [QDATA-02] (expert_judgment)

QDATA-R11: MR sets and grids may be *suggested* from naming patterns (`Q5r1`, `Q5_1`, `Q7r2c3`, shared variable-label stems). A suggestion carries `source: inferred` and is not used in a table until the spec confirms it. [QDATA-09, QDATA-12] (expert_judgment)

QDATA-R12: Bitstring and delimited multi-response columns are turned into dichotomy columns in a logged transform (before/after counts per option). Tables are never built straight from the packed form. [QDATA-10, QDATA-09] (industry_convention)

QDATA-R13: Profiling reports out-of-codeframe values per variable: values that are neither in the codeframe/value labels nor in the missing spec. `numeric` and `open_text` types are exempt. [QDATA-02, QDATA-10] (expert_judgment)

QDATA-R14: Question type comes from the spec/taxonomy, not from SPSS measurement level. `variable_measure` is kept as a hint only. A spec that marks a variable `scale` while the file says `nominal` gives INFO, not an error. [QDATA-08] (software_practice)

QDATA-R15: Value-label keys are normalised: floats with integral values become ints, and string codes are compared after stripping trailing spaces (SPSS pads strings). A test covers `{1.0:'Yes'}` matching data value `1`. [QDATA-05, QDATA-08] (software_practice)

QDATA-R16: Computation never uses `apply_value_formats=True` frames. Labels are attached only when results are rendered. [QDATA-08] (software_practice)

QDATA-R17: Empty strings in string variables get the state `blank_string`. They are never treated as system-missing silently, because pyreadstat can't tell a never-answered string from a blank one. [QDATA-08] (software_practice)

QDATA-R18: Routing checks: for each question with a `base.filter`, profiling reports (a) respondents outside the filter who have a non-missing answer (ERROR) and (b) respondents inside the filter in state `not_asked`/`unknown_missing` (WARNING, item non-response), with counts and example IDs. [QDATA-09, QDATA-11] (expert_judgment)

QDATA-R19: Grid validation: all rows of `grid_single` share one codeframe and one scale direction. A mismatch gives an ERROR unless the spec marks a row `reversed: true`, and a reversed row is recoded in a logged transform before nets, means or top box. [QDATA-02] (expert_judgment)

QDATA-R20: `constant_sum` rows are checked against the declared total with a configurable tolerance (default 0 for integers). Off-total respondents are reported. `ranking` checks that no rank repeats within a respondent and that ranks are within 1..k. [expert_judgment]

QDATA-R21: The ID variable (`role: id`) must be unique and non-missing (ERROR otherwise). The weight variable (`role: weight`) must be numeric, non-missing and non-negative; zero weights give a WARNING. [QDATA-10] (industry_convention)

QDATA-R22: CSV and Excel inputs need a codebook that gives the same metadata a `.sav` holds: variable labels, value labels, missing codes with states, MR sets and question types. If the codebook is missing, ingest fails with a BLOCKER. Nothing is inferred into tables silently. [QDATA-04, QDATA-09] (expert_judgment)

QDATA-R23: Vendor export conventions live in data-source profiles (e.g. `qualtrics`: blank = `unknown_missing` unless the export used the -99 option, -99 = `no_answer`, 0 in split multi columns = not-selected), not in code. The profile used is written to the run manifest. [QDATA-09, QDATA-12] (software_practice)

QDATA-R24: The `inspect` command reads metadata with `metadataonly=True` first and reports file encoding, row/column counts, MR sets, missing specs and label coverage before any data is loaded. [QDATA-07, QDATA-08] (software_practice)

QDATA-R25: The run manifest records the pyreadstat version and the read options used (`user_missing`, `encoding`, `apply_value_formats`), because reader behaviour differs by option and version. [QDATA-08] (software_practice)

QDATA-R26: Questionnaire-to-data checks (section 2.6, items 1-12) each map to a profiling rule with a fixed severity and a test fixture that triggers it. [QDATA-02, QDATA-06, QDATA-10] (expert_judgment)

QDATA-R27: Types not tabulated in v0.1 (`open_text`, `date`, `time`; ranking-specific stats; `long` grid layout) can be profiled, but any table request returns `unsupported_method`. They are never approximated as `single`. [plan scope] (client_requirement)

## 5. Conflicts

| Topic | Source A | Source B | Recommendation |
|---|---|---|---|
| How "not shown" vs "skipped" is coded | Qualtrics: both blank by default; -99 only if an option is chosen [QDATA-09] | GSS: separate `.i` inapplicable, `.n` no answer, `.s` skipped on web [QDATA-11]; SPSS: one system-missing plus untyped user codes [QDATA-04] | Use the internal state enum (R03) and a per-source profile (R23). Default blank = `unknown_missing` unless routing makes it `not_asked`. Configurable per study. |
| User-missing in the base | SPSS: user-missing treated like system-missing by default [QDATA-04] | Triple-S: unscored codes drop out of the base for statistics only, so they stay in % bases [QDATA-10]; MR reporting often shows DK as a row | Split % base and stats base (R04). Default: DK/refused excluded from stats and kept out of the % base unless shown as rows. Configurable. |
| MR dichotomy base | SPSS MD counts only the counted value and ignores the rest; base handling depends on procedure [QDATA-02] | Qualtrics: unseen = blank, seen-unselected = 0 only if option set [QDATA-09] | Base = any member valid (R08), configurable to "all respondents in filter". |
| MR set member count | A set is meant to combine several variables [QDATA-02]. A search snippet said IBM requires at least 2 for MCGROUP, but the pages I opened did not state a minimum (unverified) | PSPP: files exist with 0- or 1-member sets [QDATA-06] | Accept on read, ERROR if used in a table (R06). |
| Multi-response codes | Triple-S: multiple codes must be positive integers, 0 = unused subfield [QDATA-10] | SPSS MC sets may hold any codes, including 0 or strings [QDATA-02, QDATA-08] | Category layout declares its own `empty_codes` (default: missing states only); 0 is valid unless declared empty. |
| missing_ranges vs missing_user_values | pyreadstat docs mention `missing_user_values` for SAS/Stata [QDATA-07] | For sav only `missing_ranges` is filled [QDATA-08] | Use `missing_ranges` for sav. |

## 6. Gaps

- **Decipher/Forsta**: the report-settings page returned 403. `qXrYcZ` naming, unseen-checkbox defaults (`trackVars`) and Decipher's SPSS missing codes are **unverified**. Confirmit, SurveyMonkey and Alchemer exports were not researched.
- **Methods texts not opened**: Groves et al. (routing and item non-response), AAPOR Standard Definitions (these are about case dispositions, mostly not v0.1), and DDI Codebook missing-value elements. The missing-state model (R03) is expert judgment backed by GSS and Qualtrics practice, not a published standard.
- **pyreadstat edge cases not tested**: E-type MR sets (CATEGORYLABELS=COUNTEDVALUES) and how `is_dichotomy`/`type` report them; string counted values; MR members whose long names differ from short names; long-string (>8 byte) missing values; `.zsav`; non-UTF-8 encodings; very wide files. Each needs a fixture written by real SPSS or PSPP. pyreadstat can't write MR sets.
- **Official Triple-S 2.0 PDF** was not opened; QDATA-10 is a vendor rendering.
- **Piping and randomisation**: not researched in depth. Display-order columns and piped text affect labels, not counts, so they are low priority for v0.1. Logged as a gap.
- **Long (stacked) layouts** for grids and loops: out of v0.1 scope beyond the `long` layout placeholder.
