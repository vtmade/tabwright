"""Generate the synthetic demo study (deterministic). Run: uv run python examples/demo_brand/make_data.py"""

from pathlib import Path

import numpy as np
import pandas as pd
import pyreadstat

HERE = Path(__file__).parent
rng = np.random.default_rng(20261209)
n = 1200

gender = rng.choice([1, 2], n, p=[0.48, 0.52])
age = rng.choice([1, 2, 3], n, p=[0.30, 0.40, 0.30])
region = rng.choice([1, 2, 3, 4], n, p=[0.35, 0.25, 0.25, 0.15])

aware = (rng.random(n) < 0.55 + 0.1 * (age == 1)).astype(float)
consider = np.where(aware == 1, (rng.random(n) < 0.55).astype(float), 0.0)
consider[rng.choice(n, 6, replace=False)] = 1.0  # a few respondents consider without awareness
buy = np.where(consider == 1, (rng.random(n) < 0.45 + 0.1 * (gender == 2)).astype(float), 0.0)

# Q1 satisfaction 1-5 among buyers, 9 = don't know; routed: blank for non-buyers
sat = rng.choice([1, 2, 3, 4, 5, 9], n, p=[0.05, 0.10, 0.25, 0.35, 0.20, 0.05]).astype(float)
sat[(region == 3) & (sat < 5) & (rng.random(n) < 0.25)] += 1  # region 3 a bit happier
sat = np.where(buy == 1, sat, np.nan)

# Q2 brands used (multi-response, dichotomy 1/0)
b_alpha = (rng.random(n) < 0.50 + 0.10 * (gender == 1)).astype(float)
b_beta = (rng.random(n) < 0.35 + 0.15 * (age == 1)).astype(float)
b_gamma = (rng.random(n) < 0.20).astype(float)
b_none = ((b_alpha + b_beta + b_gamma) == 0).astype(float)

# Q3 recommend 0-10, 99 = don't know
rec = np.clip(np.round(rng.normal(7 + 0.5 * (age == 3), 2.2, n)), 0, 10)
rec[rng.random(n) < 0.04] = 99

# Q4 monthly spend (numeric), -1 = refused
spend = np.round(np.exp(rng.normal(3.5, 0.6, n)), 0)
spend[rng.random(n) < 0.03] = -1

# weight: age x gender cell weights
cell_w = {(1, 1): 1.25, (1, 2): 1.1, (2, 1): 0.95, (2, 2): 0.9, (3, 1): 1.0, (3, 2): 0.92}
weight = np.array([cell_w[(a, g)] for a, g in zip(age, gender, strict=True)])
weight *= rng.uniform(0.85, 1.15, n)

df = pd.DataFrame(
    {
        "resp_id": np.arange(1001, 1001 + n),
        "gender": gender.astype(float),
        "age_band": age.astype(float),
        "region": region.astype(float),
        "aware": aware,
        "consider": consider,
        "buy": buy,
        "Q1_sat": sat,
        "Q2_alpha": b_alpha,
        "Q2_beta": b_beta,
        "Q2_gamma": b_gamma,
        "Q2_none": b_none,
        "Q3_recommend": rec,
        "Q4_spend": spend,
        "wt": np.round(weight, 4),
    }
)
yn = {0: "No", 1: "Yes"}
pyreadstat.write_sav(
    df,
    str(HERE / "demo_brand.sav"),
    file_label="Tabwright demo brand study (synthetic)",
    column_labels={
        "resp_id": "Respondent ID",
        "gender": "Gender",
        "age_band": "Age",
        "region": "Region",
        "aware": "Aware of Brand Alpha",
        "consider": "Would consider Brand Alpha",
        "buy": "Bought Brand Alpha in last 3 months",
        "Q1_sat": "Q1. How satisfied are you with Brand Alpha overall?",
        "Q2_alpha": "Brand Alpha",
        "Q2_beta": "Brand Beta",
        "Q2_gamma": "Brand Gamma",
        "Q2_none": "None of these",
        "Q3_recommend": "Q3. How likely are you to recommend Brand Alpha to a friend? (0-10)",
        "Q4_spend": "Q4. About how much do you spend on the category in a typical month? (USD)",
        "wt": "Weight (age x gender)",
    },
    variable_value_labels={
        "gender": {1: "Male", 2: "Female"},
        "age_band": {1: "18-34", 2: "35-54", 3: "55+"},
        "region": {1: "North", 2: "South", 3: "East", 4: "West"},
        "aware": yn,
        "consider": yn,
        "buy": yn,
        "Q1_sat": {
            1: "Very dissatisfied",
            2: "Dissatisfied",
            3: "Neither",
            4: "Satisfied",
            5: "Very satisfied",
            9: "Don't know",
        },
        "Q2_alpha": yn,
        "Q2_beta": yn,
        "Q2_gamma": yn,
        "Q2_none": yn,
        "Q3_recommend": {0: "0 Not at all likely", 10: "10 Extremely likely", 99: "Don't know"},
        "Q4_spend": {-1: "Refused"},
    },
    missing_ranges={"Q1_sat": [9], "Q3_recommend": [99], "Q4_spend": [-1]},
    variable_measure={"Q1_sat": "ordinal", "Q3_recommend": "ordinal", "Q4_spend": "scale", "wt": "scale"},
)
print("wrote", HERE / "demo_brand.sav", df.shape)
