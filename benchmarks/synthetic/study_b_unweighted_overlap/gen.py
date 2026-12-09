"""Study B: unweighted channel study (n = 600 rows), built to stress overlapping banners and test eligibility.

Run from repo root:
    .venv/bin/python benchmarks/synthetic/study_b_unweighted_overlap/gen.py
    .venv/bin/python benchmarks/synthetic/build_expected.py benchmarks/synthetic/study_b_unweighted_overlap

Nasty features: 5-column region group (10 pairs per row -> real BH families; Central below min base);
heavily overlapping MR banner (Online / Store / App, ~50% overlap); two banner columns with identical
membership (App and "Mobile app", same definition) -> zero variance of the difference; a rare MR
column (Kiosk) below min base; a code nobody chooses (p0 = 0 for every pair); a near-100% row;
numeric Welch tests unweighted (cross-checkable against scipy.stats.ttest_ind(equal_var=False)).
"""
import csv
import json
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
SEED = 7031
N = 600
rng = np.random.default_rng(SEED)


def draw(probs):
    keys = list(probs)
    p = np.array([probs[k] for k in keys], float)
    return keys[rng.choice(len(keys), p=p / p.sum())]


rows = []
for i in range(N):
    region = draw({1: 0.27, 2: 0.25, 3: 0.23, 4: 0.21, 5: 0.04})
    online = int(rng.random() < 0.62)
    store = int(rng.random() < (0.35 if online else 0.85))
    app = int(rng.random() < (0.55 if online else 0.15))
    kiosk = int(rng.random() < 0.04)
    # Q1 main channel satisfaction driver (single, code 5 never chosen), DK 99
    q1p = {1: 0.30, 2: 0.25, 3: 0.20, 4: 0.18, 5: 0.0, 99: 0.05, None: 0.02}
    if region == 1:
        q1p = {1: 0.50, 2: 0.17, 3: 0.12, 4: 0.14, 5: 0.0, 99: 0.05, None: 0.02}
    if app:
        q1p = dict(q1p)
        q1p[3] += 0.12
    q1 = draw({k: v for k, v in q1p.items() if v > 0})
    # Q2 yes/no "would use again", near 100% for app users
    q2 = draw({1: 0.985 if app else 0.86, 2: 0.015 if app else 0.12, None: 0.0 if app else 0.02})
    # Q3 MR features used (5 items, item 5 never selected)
    q3 = [int(rng.random() < (0.55 if online else 0.25)), int(rng.random() < 0.40),
          int(rng.random() < (0.50 if app else 0.10)), int(rng.random() < 0.20), 0]
    # Q4 numeric score 0-100
    mu = {1: 62, 2: 58, 3: 66, 4: 60, 5: 70}[region] + (4 if app else 0)
    q4 = None if rng.random() < 0.03 else int(np.clip(round(rng.normal(mu, 15)), 0, 100))
    rows.append(dict(resp_id=5001 + i, region=region, ch_online=online, ch_store=store, ch_app=app, ch_kiosk=kiosk,
                     Q1=q1, Q2=q2, Q3_1=q3[0], Q3_2=q3[1], Q3_3=q3[2], Q3_4=q3[3], Q3_5=q3[4], Q4=q4))

cols = list(rows[0])
with open(HERE / "data.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow(cols)
    for r in rows:
        wr.writerow(["" if r[c] is None else r[c] for c in cols])

yn = "0=No;1=Yes"
codebook = [
    ("resp_id", "Respondent ID", "id", "", "", ""),
    ("region", "Region", "single", "1=North;2=South;3=East;4=West;5=Central", "", ""),
    ("ch_online", "Channel used: Online", "multi", yn, "CH", ""),
    ("ch_store", "Channel used: Store", "multi", yn, "CH", ""),
    ("ch_app", "Channel used: App", "multi", yn, "CH", ""),
    ("ch_kiosk", "Channel used: Kiosk", "multi", yn, "CH", ""),
    ("Q1", "Q1. Main reason for choosing the channel", "single", "1=Price;2=Range;3=Convenience;4=Service;5=Loyalty points", "", "99=dont_know"),
    ("Q2", "Q2. Would you use this channel again?", "single", "1=Yes;2=No", "", ""),
    ("Q3_1", "Q3. Features used: Search", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_2", "Q3. Features used: Reviews", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_3", "Q3. Features used: Wishlist", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_4", "Q3. Features used: Chat", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q3_5", "Q3. Features used: AR try-on", "multi", "0=Not selected;1=Selected", "Q3", ""),
    ("Q4", "Q4. Overall score (0-100)", "numeric", "", "", ""),
]
with open(HERE / "codebook.csv", "w", newline="", encoding="utf-8") as f:
    wr = csv.writer(f, lineterminator="\n")
    wr.writerow(["variable", "label", "question_type", "value_codes", "multi_response_group", "missing_codes"])
    wr.writerows(codebook)

q1_rows = [{"id": "net_value", "label": "NET: Price or Range", "codes": [1, 2], "tested": True, "is_net": True}] + \
          [{"id": f"c{k}", "label": l, "codes": [k], "tested": True} for k, l in
           [(1, "Price"), (2, "Range"), (3, "Convenience"), (4, "Service"), (5, "Loyalty points (never chosen)")]]
tables = [
    {"id": "B01", "title": "Q1 main reason, base valid (DK and blank dropped)", "kind": "single", "variable": "Q1",
     "base_definition": "valid", "filter": None, "rows": q1_rows},
    {"id": "B02", "title": "Q2 use again, base answering", "kind": "single", "variable": "Q2", "base_definition": "answering",
     "filter": None, "rows": [{"id": "c1", "label": "Yes", "codes": [1], "tested": True},
                              {"id": "c2", "label": "No", "codes": [2], "tested": True}]},
    {"id": "B03", "title": "Q3 features used (MR), base answering, net any of Search/Reviews/Wishlist", "kind": "multi",
     "members": ["Q3_1", "Q3_2", "Q3_3", "Q3_4", "Q3_5"], "counted_value": 1, "base_definition": "answering", "filter": None,
     "rows": [{"id": "net_core", "label": "NET: Search, Reviews or Wishlist", "members": ["Q3_1", "Q3_2", "Q3_3"], "tested": True, "is_net": True}]
     + [{"id": f"m{k}", "label": l, "members": [f"Q3_{k}"], "tested": True} for k, l in
        [(1, "Search"), (2, "Reviews"), (3, "Wishlist"), (4, "Chat"), (5, "AR try-on (never selected)")]]},
    {"id": "B04", "title": "Q4 overall score (numeric), unweighted Welch tests", "kind": "numeric", "variable": "Q4",
     "base_definition": "valid", "filter": None, "rows": [], "stats": True},
]
banner = {
    "columns": [{"id": "TOTAL", "label": "Total", "group": "total", "definition": {"all": True}}]
    + [{"id": f"region_{k}", "label": l, "group": "region", "definition": {"var": "region", "eq": k}}
       for k, l in [(1, "North"), (2, "South"), (3, "East"), (4, "West"), (5, "Central (below min base)")]]
    + [{"id": "ch_online", "label": "Online", "group": "channel", "definition": {"var": "ch_online", "eq": 1}},
       {"id": "ch_store", "label": "Store", "group": "channel", "definition": {"var": "ch_store", "eq": 1}},
       {"id": "ch_app", "label": "App", "group": "channel", "definition": {"var": "ch_app", "eq": 1}},
       {"id": "ch_app_dup", "label": "Mobile app (same definition as App)", "group": "channel", "definition": {"var": "ch_app", "eq": 1}},
       {"id": "ch_kiosk", "label": "Kiosk (below min base)", "group": "channel", "definition": {"var": "ch_kiosk", "eq": 1}}],
    "groups": [
        {"id": "region", "overlapping": False, "columns": [f"region_{k}" for k in range(1, 6)]},
        {"id": "channel", "overlapping": True, "columns": ["ch_online", "ch_store", "ch_app", "ch_app_dup", "ch_kiosk"]},
    ],
}
profiling = [
    {"check": "zero_frequency_code", "severity": "INFO", "variable": "Q1", "value": 5},
    {"check": "zero_frequency_code", "severity": "INFO", "variable": "Q3_5", "value": 1},
    {"check": "duplicate_banner_definition", "severity": "WARNING", "columns": ["ch_app", "ch_app_dup"],
     "note": "Not a research requirement; recommended. Two banner columns with identical membership; their pairwise test must be not_tested (zero_variance), never z = 0/0 or NaN."},
    {"check": "item_nonresponse", "severity": "INFO", "variable": "Q4", "count": sum(r["Q4"] is None for r in rows)},
]
conventions = json.loads((HERE.parent / "study_a_weighted_brand" / "study_def.json").read_text())["conventions"]
conventions = dict(conventions, weights="unweighted study: w = 1 for every row; weighted_base = unweighted_base = effective_base")
study = {"study_id": "B_unweighted_overlap", "description": __doc__.strip().splitlines()[0], "weight_var": None,
         "id_var": "resp_id", "sample_design": "non_probability", "conventions": conventions, "banner": banner,
         "tables": tables, "profiling_expectations": profiling}
(HERE / "study_def.json").write_text(json.dumps(study, indent=1) + "\n")
print("wrote", HERE)
