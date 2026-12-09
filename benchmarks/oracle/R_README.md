# R `survey` oracle

An independent oracle for the weighted point estimates in `benchmarks/synthetic/study_a_weighted_brand/expected.json`. It is written but **has not been run**: R is not installed on the build machine (see PROGRESS.md "Open issues"). Nothing in `expected.json` depends on it. The expected values were already checked two ways in Python (see `benchmarks/README.md`).

## Files

| file | purpose |
|---|---|
| `survey_oracle.R` | Reads study A `data.csv`, drops weight ≤ 0 / missing, builds `svydesign(ids = ~1, weights = ~weight)`, and writes `r_oracle_study_a.csv` |
| `compare_r_oracle.py` | Compares that CSV with `expected.json`. Exact checks fail the run; linearisation SEs, deff and Korn-Graubard CIs are printed for information only |
| `stat_examples.py` | The statistician's worked examples E1–E10 (not mine; read-only) |

## Install (user space, no Homebrew)

Any one of these works:

```bash
# micromamba (no admin rights)
curl -Ls https://micro.mamba.pm/api/micromamba/osx-arm64/latest | tar -xvj bin/micromamba
./bin/micromamba create -y -p ~/.local/r-oracle -c conda-forge r-base=4.4 r-survey
~/.local/r-oracle/bin/Rscript --version

# or the CRAN macOS .pkg installer, then:
Rscript -e 'install.packages("survey", repos = "https://cloud.r-project.org")'
```

Record the R and `survey` versions printed by the script in the run manifest. Results can differ between `survey` versions in SEs, but not in point estimates.

## Run

```bash
cd ~/GitHub/tabwright
Rscript benchmarks/oracle/survey_oracle.R
.venv/bin/python benchmarks/oracle/compare_r_oracle.py
```

## What the oracle checks, and what it cannot

| quantity | R route | compared with expected.json |
|---|---|---|
| weighted % per banner column | `svymean(~ind, subset(update(des, ind = ...), m))` | exact, rel 1e-9 |
| weighted base | `sum(weight[m])` | exact |
| Kish effective base | `sum(w)^2 / sum(w^2)` (computed in R, not by `survey`) | exact |
| weighted mean | `svymean(~Q2, subset(des, m))` | exact |
| STAT-R12 SD and SE | re-coded in R from the formula | exact (a second-language check of the formula code, not an independent method) |
| NPS | `svymean` of a score coded +100 / 0 / −100 | exact |
| linearisation SE | `SE(svymean(...))` | **information only**: STAT-R03/R12 use Kish, not Taylor linearisation, so the SEs are expected to differ |
| `deff(..., "replace")` | design effect vs SRS with replacement | information only. Compare with n/e to see how far the outcome-specific deff is from Kish's weighting-only deff |
| Korn-Graubard CI | `svyciprop(method = "beta")` | information only. tabwright's default is Wilson with e (K22) |

What R cannot check here:
- **Pairwise column tests, overlap S-form, BH letters.** `survey` has no banner column test. You could rebuild them with `svycontrast` on a domain estimate (linearisation, unpooled), but that is a different statistic from the pooled Kish z. Do not use it as a pass/fail oracle for letters. Use it to show how often Kish and linearisation disagree on letters (an audit item, see `../AUDIT.md` concern 2).
- **Base definitions and missing states.** The R script hard-codes the same base rules (blank vs DK vs not asked) as `study_def.json`. It shows the arithmetic is right. It cannot show that the definitions are right.

## Domain estimation note

`subset()` on a `survey.design2` object without calibration drops rows physically. With `ids = ~1` and no strata, the point estimates are unaffected. The linearisation SE uses the domain's own n/(n−1) rather than the full-sample factor, which makes a tiny difference to SEs and none to point estimates. For exact domain SEs use `svyby(~ind, ~col, des, svymean)` on the full design instead.
