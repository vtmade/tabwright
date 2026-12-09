"""Study A: weighted brand tracker (n = 1,200 rows). Deterministic: seed 20261209.

Run from repo root:
    .venv/bin/python benchmarks/synthetic/study_a_weighted_brand/gen.py
    .venv/bin/python benchmarks/synthetic/build_expected.py benchmarks/synthetic/study_a_weighted_brand

Writes data.csv, codebook.csv, study_def.json. build_expected.py turns them into expected.json.
Nasty features: DK code 99 + blanks; routing filter; 4 base definitions; MR set with partial and
all-blank respondents; weight 0 (x5), extreme weights (14.0, 9.5, 0.03, 0.03); zero-base banner
column (age code 4 exists in codeframe, nobody has it); below-min overlapping MR column (Brand Z buyers);
all-missing variable (Q6); out-of-codeframe value 7 in Q7; declared-missing 999 in numeric Q5.
"""
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SEED = 20261209
N = 1200
rng = np.random.default_rng(SEED)


def draw(probs: dict, k=1):
    keys = list(probs)
    p = np.array([probs[x] for x in keys], float)
    p = p / p.sum()
    return keys[rng.choice(len(keys), p=p)]


rows = []
for i in range(N):
    rid = 1001 + i
    gender = draw({1: 0.48, 2: 0.52})
    age = draw({1: 0.30, 2: 0.38, 3: 0.32})
    w = {1: 1.35, 2: 0.95, 3: 0.80}[age] * {1: 1.08, 2: 0.93}[gender] * float(np.exp(rng.normal(0, 0.30)))
    w = round(w, 4)
    # Q1 brand preference, DK 99, blank None
    q1p = {1: 0.40, 2: 0.25, 3: 0.14, 4: 0.10, 99: 0.08, None: 0.03} if gender == 1 else \
          {1: 0.29, 2: 0.33, 3: 0.16, 4: 0.12, 99: 0.07, None: 0.03}
    if age == 1:
        q1p = dict(q1p)
        q1p[1] -= 0.07
        q1p[3] += 0.07
    q1 = draw(q1p)
    # Q2 satisfaction 1-5 asked if Q1 in {1,2,3}
    if q1 in (1, 2, 3):
        q2p = {1: 0.06, 2: 0.10, 3: 0.22, 4: 0.33, 5: 0.22, 99: 0.04, None: 0.03}
        if age == 3:
            q2p = {1: 0.04, 2: 0.07, 3: 0.18, 4: 0.33, 5: 0.32, 99: 0.03, None: 0.03}
        q2 = draw(q2p)
    else:
        q2 = None
    # Q3 MR dichotomy bought X, Y, Z, Other
    r = rng.random()
    if r < 0.04:
        q3 = [None, None, None, None]  # all blank
    else:
        px = 0.75 if q1 == 1 else 0.38
        py = 0.70 if q1 == 2 else 0.30 - (0.08 if gender == 1 else 0)
        pz = 0.02
        po = 0.20
        q3 = [int(rng.random() < px), int(rng.random() < py), int(rng.random() < pz), int(rng.random() < po)]
        if r < 0.06:  # partial blank: one member blank
            q3[int(rng.integers(0, 4))] = None
    # Q4 NPS 0-10, DK 99
    if rng.random() < 0.02:
        q4 = None
    elif rng.random() < 0.03:
        q4 = 99
    else:
        base = 7.6 if gender == 2 else 6.9
        q4 = int(np.clip(np.round(rng.normal(base, 2.1)), 0, 10))
    # Q5 numeric spend, 999 prefer not to say
    u = rng.random()
    if u < 0.04:
        q5 = None
    elif u < 0.07:
        q5 = 999
    else:
        q5 = round(float(rng.gamma(2.2, {1: 22.0, 2: 30.0, 3: 26.0}[age])), 2)
    # Q6 all missing
    q6 = None
    # Q7 out-of-codeframe
    u = rng.random()
    q7 = None if u < 0.01 else (7 if u < 0.025 else draw({1: 0.5, 2: 0.3, 3: 0.2}))
    rows.append(dict(resp_id=rid, weight=w, gender=gender, age_band=age, Q1=q1, Q2=q2,
                     Q3_1=q3[0], Q3_2=q3[1], Q3_3=q3[2], Q3_4=q3[3], Q4=q4, Q5=q5, Q6=q6, Q7=q7))

# weight pathologies at fixed, seeded positions
pos = rng.choice(N, size=9, replace=False)
zero_ids = []
for k in pos[:5]:
    rows[k]["weight"] = 0.0
    zero_ids.append(rows[k]["resp_id"])
rows[pos[5]]["weight"] = 14.0
rows[pos[6]]["weight"] = 9.5
rows[pos[7]]["weight"] = 0.03
rows[pos[8]]["weight"] = 0.03
extreme_ids = [rows[k]["resp_id"] for k in pos[5:9]]

cols = list(rows[0].keys())
with open(HERE / "data.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow(cols)
    for r in rows:
        wr.writerow(["" if r[c] is None else (f"{r[c]:.4f}" if c == "weight" else (f"{r[c]:.2f}" if c == "Q5" else r[c])) for c in cols])

codebook = [
    # variable,label,question_type,value_codes,multi_response_group,missing_codes
    ("resp_id", "Respondent ID", "id", "", "", ""),
    ("weight", "Final weight (rim, age x gender)", "weight", "", "", ""),
    ("gender", "Gender", "single", "1=Male;2=Female", "", ""),
    ("age_band", "Age band", "single", "1=18-34;2=35-54;3=55+;4=Under 18", "", ""),
    ("Q1", "Q1. Which brand do you prefer?", "single", "1=Brand X;2=Brand Y;3=Brand Z;4=Other brand", "", "99=dont_know"),
    ("Q2", "Q2. (Ask if Q1=1-3) How satisfied are you with your preferred brand?", "scale",
     "1=Very dissatisfied;2=Dissatisfied;3=Neither;4=Satisfied;5=Very satisfied", "", "99=dont_know"),
    ("Q3_1", "Q3. Brands bought in last 3 months: Brand X", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_2", "Q3. Brands bought in last 3 months: Brand Y", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_3", "Q3. Brands bought in last 3 months: Brand Z", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_4", "Q3. Brands bought in last 3 months: Other brand", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q4", "Q4. How likely are you to recommend Brand X to a friend? (0-10)", "scale",
     ";".join(f"{k}={k}" for k in range(11)).replace("0=0", "0=0 Not at all likely", 1).replace("10=10", "10=10 Extremely likely"),
     "", "99=dont_know"),
    ("Q5", "Q5. Monthly spend on the category (USD)", "numeric", "", "", "999=refused"),
    ("Q6", "Q6. Would you join the loyalty scheme? (never fielded)", "single", "1=Yes;2=No", "", ""),
    ("Q7", "Q7. How often do you buy?", "single", "1=Weekly;2=Monthly;3=Less often", "", ""),
]
with open(HERE / "codebook.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow(["variable", "label", "question_type", "value_codes", "multi_response_group", "missing_codes"])
    wr.writerows(codebook)

# ------------------------------------------------------------------ study definition
F_Q2 = {"var": "Q1", "in": [1, 2, 3]}
q1_rows = [
    {"id": "net_xyz", "label": "NET: Brand X, Y or Z", "codes": [1, 2, 3], "tested": True, "is_net": True},
    {"id": "c1", "label": "Brand X", "codes": [1], "tested": True},
    {"id": "c2", "label": "Brand Y", "codes": [2], "tested": True},
    {"id": "c3", "label": "Brand Z", "codes": [3], "tested": True},
    {"id": "c4", "label": "Other brand", "codes": [4], "tested": True},
]
dk = {"id": "c99", "label": "Don't know", "codes": [99], "tested": False}
blank = {"id": "blank", "label": "Not answered / not asked", "special": "blank_or_not_asked", "tested": False}
q2_rows = [
    {"id": "net_t2b", "label": "NET: Satisfied (4-5)", "codes": [4, 5], "tested": True, "is_net": True},
] + [{"id": f"c{k}", "label": l, "codes": [k], "tested": True} for k, l in
     [(1, "Very dissatisfied"), (2, "Dissatisfied"), (3, "Neither"), (4, "Satisfied"), (5, "Very satisfied")]]
q3_rows = [
    {"id": "net_xyz", "label": "NET: Any of Brand X, Y, Z", "members": ["Q3_1", "Q3_2", "Q3_3"], "tested": True, "is_net": True},
    {"id": "m1", "label": "Brand X", "members": ["Q3_1"], "tested": True},
    {"id": "m2", "label": "Brand Y", "members": ["Q3_2"], "tested": True},
    {"id": "m3", "label": "Brand Z", "members": ["Q3_3"], "tested": True},
    {"id": "m4", "label": "Other brand", "members": ["Q3_4"], "tested": True},
]
nps_rows = [
    {"id": "promoters", "label": "Promoters (9-10)", "codes": [9, 10], "tested": True, "is_net": True},
    {"id": "passives", "label": "Passives (7-8)", "codes": [7, 8], "tested": True, "is_net": True},
    {"id": "detractors", "label": "Detractors (0-6)", "codes": [0, 1, 2, 3, 4, 5, 6], "tested": True, "is_net": True},
]
tables = [
    {"id": "A01", "title": "Q1 preferred brand, base answering (DK kept as a row)", "kind": "single", "variable": "Q1",
     "base_definition": "answering", "filter": None, "rows": q1_rows + [dk]},
    {"id": "A02", "title": "Q1 preferred brand, base valid (DK dropped)", "kind": "single", "variable": "Q1",
     "base_definition": "valid", "filter": None, "rows": q1_rows},
    {"id": "A03", "title": "Q2 satisfaction, base total (everyone, incl. not asked and blanks)", "kind": "scale", "variable": "Q2",
     "base_definition": "total", "filter": F_Q2, "rows": q2_rows + [dk, blank], "stats": True, "stats_codes": [1, 2, 3, 4, 5]},
    {"id": "A04", "title": "Q2 satisfaction, base asked (Q1=1-3, incl. blanks)", "kind": "scale", "variable": "Q2",
     "base_definition": "asked", "filter": F_Q2, "rows": q2_rows + [dk, blank], "stats": True, "stats_codes": [1, 2, 3, 4, 5]},
    {"id": "A05", "title": "Q2 satisfaction, base answering (asked, non-blank, DK kept)", "kind": "scale", "variable": "Q2",
     "base_definition": "answering", "filter": F_Q2, "rows": q2_rows + [dk], "stats": True, "stats_codes": [1, 2, 3, 4, 5]},
    {"id": "A06", "title": "Q2 satisfaction, base valid (asked, DK and blanks dropped)", "kind": "scale", "variable": "Q2",
     "base_definition": "valid", "filter": F_Q2, "rows": q2_rows, "stats": True, "stats_codes": [1, 2, 3, 4, 5]},
    {"id": "A07", "title": "Q3 brands bought (MR), base answering = any member non-blank", "kind": "multi",
     "members": ["Q3_1", "Q3_2", "Q3_3", "Q3_4"], "counted_value": 1, "base_definition": "answering", "filter": None,
     "rows": q3_rows},
    {"id": "A08", "title": "Q3 brands bought (MR), base total with Not answered row", "kind": "multi",
     "members": ["Q3_1", "Q3_2", "Q3_3", "Q3_4"], "counted_value": 1, "base_definition": "total", "filter": None,
     "rows": q3_rows + [{"id": "blank", "label": "Not answered (all members blank)", "special": "blank_or_not_asked", "tested": False}]},
    {"id": "A09", "title": "Q4 NPS (0-10), DK 99 excluded", "kind": "nps", "variable": "Q4", "base_definition": "valid",
     "filter": None, "rows": nps_rows},
    {"id": "A10", "title": "Q5 monthly spend (numeric), 999 refused excluded", "kind": "numeric", "variable": "Q5",
     "base_definition": "valid", "filter": None, "rows": [], "stats": True},
    {"id": "A11", "title": "Q6 all-missing variable", "kind": "single", "variable": "Q6", "base_definition": "valid",
     "filter": None, "rows": [{"id": "c1", "label": "Yes", "codes": [1], "tested": True},
                              {"id": "c2", "label": "No", "codes": [2], "tested": True}]},
    {"id": "A12", "title": "Q7 purchase frequency with out-of-codeframe value 7, base valid", "kind": "single", "variable": "Q7",
     "base_definition": "valid", "filter": None,
     "rows": [{"id": f"c{k}", "label": l, "codes": [k], "tested": True} for k, l in [(1, "Weekly"), (2, "Monthly"), (3, "Less often")]],
     "acceptable_alternatives": "Engine may instead refuse A12 with an ERROR naming Q7/value 7 (QDATA-R13, DP-R21 'not silently tabulated'). "
                                "FAIL if value 7 enters any base or row without an out_of_codeframe finding."},
]

banner = {
    "columns": [
        {"id": "TOTAL", "label": "Total", "group": "total", "definition": {"all": True}},
        {"id": "gender_1", "label": "Male", "group": "gender", "definition": {"var": "gender", "eq": 1}},
        {"id": "gender_2", "label": "Female", "group": "gender", "definition": {"var": "gender", "eq": 2}},
        {"id": "age_1", "label": "18-34", "group": "age", "definition": {"var": "age_band", "eq": 1}},
        {"id": "age_2", "label": "35-54", "group": "age", "definition": {"var": "age_band", "eq": 2}},
        {"id": "age_3", "label": "55+", "group": "age", "definition": {"var": "age_band", "eq": 3}},
        {"id": "age_4", "label": "Under 18 (zero base)", "group": "age", "definition": {"var": "age_band", "eq": 4}},
        {"id": "bought_X", "label": "Bought Brand X", "group": "bought", "definition": {"var": "Q3_1", "eq": 1}},
        {"id": "bought_Y", "label": "Bought Brand Y", "group": "bought", "definition": {"var": "Q3_2", "eq": 1}},
        {"id": "bought_Z", "label": "Bought Brand Z (below min base)", "group": "bought", "definition": {"var": "Q3_3", "eq": 1}},
    ],
    "groups": [
        {"id": "gender", "overlapping": False, "columns": ["gender_1", "gender_2"]},
        {"id": "age", "overlapping": False, "columns": ["age_1", "age_2", "age_3", "age_4"]},
        {"id": "bought", "overlapping": True, "columns": ["bought_X", "bought_Y", "bought_Z"]},
    ],
}

# profiling expectations: counts known by construction, recounted here from the written rows
ooc_ids = [r["resp_id"] for r in rows if r["Q7"] == 7]
mr_partial = [r["resp_id"] for r in rows if 0 < sum(r[f"Q3_{k}"] is None for k in range(1, 5)) < 4]
mr_allblank = [r["resp_id"] for r in rows if all(r[f"Q3_{k}"] is None for k in range(1, 5))]
q2_item_nr = [r["resp_id"] for r in rows if r["Q1"] in (1, 2, 3) and r["Q2"] is None and r["weight"] > 0]
profiling = [
    {"check": "zero_weight", "severity": "WARNING", "variable": "weight", "count": len(zero_ids), "ids": sorted(zero_ids),
     "rule": "QDATA-R21, STAT-R02, DP-R10", "expected_effect": "excluded from every base (unweighted, weighted, effective), every table and every test; exclusion count logged"},
    {"check": "extreme_weights", "severity": "INFO", "variable": "weight", "ids": sorted(extreme_ids),
     "values": [14.0, 9.5, 0.03, 0.03], "rule": "STAT-R25", "expected_effect": "weighting diagnostics report min/max/ratio; values are kept, not trimmed"},
    {"check": "all_missing_variable", "severity": "WARNING", "variable": "Q6", "count": N, "rule": "QDATA-R03/R26 (2.6 item 3-like)",
     "expected_effect": "table A11 has zero bases everywhere; no percentages (null); every test not_tested/zero_base"},
    {"check": "out_of_codeframe", "severity": "WARNING", "variable": "Q7", "value": 7, "count": len(ooc_ids), "ids": ooc_ids,
     "rule": "QDATA-R13, DP-R21"},
    {"check": "zero_frequency_code", "severity": "INFO", "variable": "age_band", "value": 4, "rule": "QDATA 2.6 item 3",
     "expected_effect": "banner column age_4 shown with zero base; all its tests not_tested/zero_base"},
    {"check": "mr_partial_blank", "severity": "INFO", "variable": "Q3", "count": len(mr_partial),
     "expected_effect": "respondents with some members blank are in the answering base; blank member = not selected"},
    {"check": "mr_all_blank", "severity": "INFO", "variable": "Q3", "count": len(mr_allblank),
     "expected_effect": "all-blank respondents are outside the answering base (QDATA-R08) and form the Not answered row under total"},
    {"check": "routing_item_nonresponse", "severity": "WARNING", "variable": "Q2", "count": len(q2_item_nr),
     "rule": "QDATA-R18(b)", "note": "count is among positive-weight respondents"},
]

conventions = {
    "alpha": 0.05, "levels": [0.95], "proportion_test": "pooled", "continuity_correction": False,
    "weighted_base_for_tests": "kish_effective_base_of_each_cell_base", "overlap": "dependent_s_form",
    "mean_test": "welch", "mean_variance": "STAT-R12 weighted s2 * e/(e-1)", "adjust": "bh", "family": "row_within_banner_group",
    "family_members": "only pairs actually tested in that row x group (not_tested pairs excluded from m)",
    "nets_in_family": "a net row is its own row, so its family is its own pairs (K9 has no effect under per-row families)",
    "min_test_base_unweighted": 30, "min_test_base_effective": 30, "significance_rule": "p_adj <= 0.05",
    "weights": "rows with weight <= 0 or missing are excluded from every base, including the unweighted base (STAT-R02)",
    "letters": "assigned in banner order to every non-Total column (zero-base columns included), continuing across groups",
    "test_base": "the table's percentage base within each column (DK row inside an 'answering' base is in the test base)",
    "dk_and_blank_rows_tested": False,
    "overlapping_group_mean_and_nps_tests": "unsupported_method (research_gaps: STAT-R13 blocks)",
    "out_of_codeframe": "excluded from answering and valid bases, never a row",
}

study = {
    "study_id": "A_weighted_brand", "description": __doc__.strip().splitlines()[0],
    "weight_var": "weight", "id_var": "resp_id", "sample_design": "non_probability",
    "conventions": conventions, "banner": banner, "tables": tables, "profiling_expectations": profiling,
}
(HERE / "study_def.json").write_text(json.dumps(study, indent=1) + "\n")
print("wrote", HERE)
