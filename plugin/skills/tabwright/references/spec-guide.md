# Tabulation spec guide (spec_version 0.1)

The spec is JSON. Unknown keys fail validation. `tw schema` prints the full JSON Schema. Paths in
`data` are relative to the spec file. Filters are expression trees (below), never code.

## Skeleton

```json
{
  "spec_version": "0.1",
  "project": {
    "id": "brand_q3", "title": "Brand tracker Q3", "client": "", "wave": "Q3 2026",
    "methodology": "brand_health",
    "sample_design": "non_probability",
    "fieldwork_dates": "2026-07-01 to 2026-07-14",
    "sample_source": "online access panel",
    "quotas": "age x gender x region, interlocked, census 2025"
  },
  "data": {"path": "../data/brand_q3.sav", "codebook": null, "id_variable": "resp_id"},
  "weighting": {"variable": "wt", "description": "rim weight to age, gender, region",
                "targets": "age x gender x region", "targets_source": "2025 census"},
  "universe": {"label": "All respondents", "filter": null},
  "routing": [],
  "derived": [],
  "mr_sets": [],
  "banner": {"groups": []},
  "tables": [],
  "significance": {},
  "reporting_profile": "default",
  "rule_profile": "default",
  "assumptions": ["Q7 'Not applicable' (code 97) treated as missing for the mean"]
}
```

- `sample_design` has no default: probability | non_probability | mixed | census | unknown.
- `weighting.description` is required when a weight is set. Use the words "representative" or
  "margin of error" nowhere unless the rules allow it (CTX-SAMP-002, CTX-SAMP-006).
- Do not write `spec_approval` or `data.sha256` yourself: `tw approve` writes both.

## Expressions (filters, routing, derived variables, funnel stages)

```
{"var": "Q1"}                                   a column
{"op": "eq", "args": [{"var": "Q1"}, 1]}        eq ne lt le gt ge
{"op": "in", "args": [{"var": "Q1"}, [1, 2]]}   list of literal codes
{"op": "between", "args": [{"var": "AGE"}, 18, 34]}
{"op": "and"|"or", "args": [e1, e2, ...]}   {"op": "not", "args": [e]}
{"op": "missing"|"answered", "args": [{"var": "Q2"}]}
{"op": "add"|"sub"|"mul"|"div", "args": [e1, e2]}
{"op": "any"|"all"|"count", "vars": ["Q5_1", "Q5_2"], "value": 1}
{"op": "case", "when": [[cond, value], ...], "else": value}
```

Logic is three-valued: a comparison with a missing value is unknown, and unknown rows are
excluded from a filter (and counted). `not (Q1 = 1)` does not include people who skipped Q1;
write `or` with `missing` if you mean them.

## Routing (who was asked)

```json
{"variables": ["Q2", "Q3"], "asked_if": {"op": "eq", "args": [{"var": "Q1"}, 1]},
 "source": "Q2-Q3: ask if aware of Brand A (Q1=1)"}
```

## Derived variables and multi-response sets

```json
{"name": "age3", "label": "Age (3 groups)", "rationale": "banner",
 "expr": {"op": "case", "when": [
   [{"op": "between", "args": [{"var": "AGE"}, 18, 34]}, 1],
   [{"op": "between", "args": [{"var": "AGE"}, 35, 54]}, 2],
   [{"op": "ge", "args": [{"var": "AGE"}, 55]}, 3]], "else": null},
 "value_labels": {"1": "18-34", "2": "35-54", "3": "55+"}}
```

```json
{"name": "Q5", "label": "Brands bought", "kind": "dichotomy",
 "variables": ["Q5_1", "Q5_2", "Q5_3"], "counted_value": 1,
 "item_labels": {"Q5_1": "Alpha", "Q5_2": "Beta", "Q5_3": "Gamma"}}
```
`kind: "category"` for slot layouts (Q6_1..Q6_5 each holding a code); then `counted_value: null`.

## Banner

```json
{"groups": [
  {"id": "gender", "label": "Gender", "columns": [
    {"id": "male", "label": "Male", "filter": {"op": "eq", "args": [{"var": "GENDER"}, 1]}},
    {"id": "female", "label": "Female", "filter": {"op": "eq", "args": [{"var": "GENDER"}, 2]}}]},
  {"id": "users", "label": "Brand users", "overlapping": true, "columns": [...]}
]}
```
Column ids are unique and never `TOTAL`. Set `overlapping: true` when a respondent can be in
more than one column of the group (multi-response banners); the engine uses overlap-adjusted
tests. Leave it null to let the engine detect it.

## Tables

```json
{"id": "T1", "title": "Q1 Awareness of Brand A", "question_text": "Q1. Have you heard of ...?",
 "kind": "single", "variable": "Q1",
 "base": {"definition": "total", "label": "All respondents"},
 "nets": [{"label": "Aware (net)", "codes": [1, 2], "position": "before"}],
 "notes": []}
```

| kind | needs | notes |
|---|---|---|
| single | `variable` | optional `rows` [{label, codes}], `nets`, `statistics`, `top_box`/`bottom_box`, `exclude_codes` |
| multi | `mr_set` | nets use `items` (dichotomy) or `codes` (category); `percent_base` respondents or responses |
| numeric | `variable` | `statistics`: mean median sd se min max |
| grid | `variables` | several single variables on one scale |
| nps | `variable` | 0-10 scale only; promoters 9-10, detractors 0-6 |
| funnel | `stages` [{label, filter}] | `funnel_stage_base` total or previous_stage and `funnel_nested` true/false: both required |

Base `definition` (required, no default):
- `total`: everyone in the universe. Takes no filter.
- `asked`: everyone routed to the question. Needs a `filter`.
- `answering`: asked and gave any answer, DK included.
- `valid`: answering, without declared-missing or `exclude_codes`.

Means and box scores always leave out declared-missing codes; `stats_exclude_codes` can only
add more. On a scale, every DK/refused/N-A code must be declared missing or excluded, or the
engine blocks the mean (QST-SCALE-001).

## Significance (defaults shown)

```json
{"enabled": true, "levels": [0.95], "proportion_test": "z_pooled", "mean_test": "welch",
 "adjust": "bh", "family": "row", "include_nets_in_family": false, "min_base": 30,
 "low_base_flag": 50, "overlap": "dependent", "continuity_correction": false,
 "compare_within_groups": true, "compare_with_total": false}
```
Two levels give upper/lower case letters (e.g. [0.95, 0.90]). Census designs switch tests off.
Changing `overlap` from `dependent` or `adjust` to `none` is disclosed in the footnotes and must
be listed as an assumption.

## Approvals of rule exceptions

Rules that are not mandatory can be relaxed only by a recorded approval:
```json
"approvals": [{"rule_id": "RPT-LOW-001", "target": "T7",
               "reason": "client accepts n=40 subgroup with a flag", "approved_by": "<name>",
               "date": "2026-12-09"}]
```
Mandatory rules and BLOCKER findings cannot be approved away.
