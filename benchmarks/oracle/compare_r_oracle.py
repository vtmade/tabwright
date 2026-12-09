"""Compare benchmarks/oracle/r_oracle_study_a.csv (written by survey_oracle.R) with study A expected.json.

    .venv/bin/python benchmarks/oracle/compare_r_oracle.py

Compared exactly (rel 1e-9): unweighted_base, weighted_base, effective_base, pct, mean, nps, sd_kish, se_kish.
Reported only (not pass/fail): se_linearisation*, deff_replace, ci_kg_*.
"""
import csv
import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
E = json.loads((ROOT / "benchmarks/synthetic/study_a_weighted_brand/expected.json").read_text())
T = {t["id"]: t for t in E["tables"]}
src = ROOT / "benchmarks/oracle/r_oracle_study_a.csv"
if not src.exists():
    sys.exit("r_oracle_study_a.csv not found: run Rscript benchmarks/oracle/survey_oracle.R first")

fails = n = 0
info = []
for r in csv.DictReader(src.open()):
    t, col, row, stat, v = r["table"], r["column"], r["row"], r["statistic"], float(r["value"])
    c = T[t]["columns"][col]
    if stat in ("unweighted_base", "weighted_base", "effective_base"):
        exp = c[stat]
    elif stat == "pct":
        exp = c["rows"][row]["pct"]
    elif stat == "mean":
        exp = c["stats"]["mean"]
    elif stat == "sd_kish":
        exp = c["stats"]["sd"]
    elif stat == "se_kish":
        exp = c["stats"]["se"]
    elif stat == "stats_effective_base":
        exp = c["stats"]["effective_base"]
    elif stat == "nps":
        exp = c["nps"]["nps"]
    else:
        info.append((t, col, row, stat, v))
        continue
    n += 1
    if exp is None or not math.isclose(v, exp, rel_tol=1e-9, abs_tol=1e-12):
        fails += 1
        print(f"FAIL {t} {col} {row} {stat}: R={v!r} expected={exp!r}")
print(f"{n} exact comparisons, {fails} failures; {len(info)} informational values (linearisation SE, deff, KG CI)")
sys.exit(1 if fails else 0)
