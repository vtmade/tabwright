# Statistical methods review (Stage 1, agent STAT)

Author role: survey-statistician. Date: 2026-12-09. Follows `research/PROTOCOL.md`.
Scope: what tabwright v0.1 validates (column-proportion z-tests, Welch column-mean tests, Kish effective base, overlap-adjusted tests for multi-response banners, part-whole tests, Wilson intervals, Bonferroni/Holm/BH, minimum-base checks). Complex-design variance, Rao-Scott and tracking tests are "planned" and are covered only enough to say where the boundary sits.

## How to read this document

- `[STAT-nn]` points to a row in `research/register_parts/STAT.csv`. Only sources opened in this session are cited as evidence. Sources I could not open are listed with access status `metadata` and are not used as evidence for any formula.
- Each finding is tagged: `statistical_principle` | `industry_convention` | `software_practice` | `agency_preference` | `client_requirement` | `expert_judgment` | `unverified`.
- **Quoted** = formula taken from an opened source. **Derived** = I derived it (algebra shown or stated). **Computed** = number produced in this session by `uv run python` in the project venv (numpy 2.5.5, scipy 1.18.1, statsmodels 0.15.0). The script that produced every number is reproduced in the appendix so each example can become a pytest case.
- Notation: for a column (banner group cell) X, respondents i in X with weight w_i > 0 and row indicator y_i in {0,1}.
  W_X = sum w_i, S_X = sum w_i^2, p_X = sum w_i y_i / W_X, e_X = W_X^2 / S_X (Kish effective base). Unweighted: w_i = 1, so W_X = S_X = e_X = n_X.

---

## 1. Effective base and the design effect due to weighting

**Formula (quoted, [STAT-09], [STAT-20]):**

    e = (sum w_i)^2 / sum w_i^2
    deff_w = n * sum w_i^2 / (sum w_i)^2 = 1 + CV_w^2      (CV with population SD, ddof = 0)
    e = n / deff_w ;  weighting efficiency = e / n

- Kish's approximation assumes "haphazard" weights: weights uncorrelated with the outcome and roughly equal unit variances [STAT-20] (statistical_principle). It ignores clustering and stratification, so it is a weighting-only design effect.
- e is invariant to rescaling the weights (expansion weights give the same e as weights averaging 1) [STAT-08] (statistical_principle).
- Q computes e per cell, because weights differ across subgroups [STAT-08] (software_practice). The same applies to tabwright: e must be computed on the respondents who form the base of the specific test (the column's valid base for that row variable), not once for the whole file.
- Q's default "Weights and significance" is a mix of Taylor series linearization (tables) and Kish [STAT-07], [STAT-08]. Q defines linearization effective size as SRS-with-replacement variance divided by linearization variance [STAT-08] (software_practice).
- R `survey`: the design effect compares to SRS without replacement by default and is wrong if weights were rescaled; `deff="replace"` compares to SRS with replacement [STAT-17] (software_practice).
- SPSS Custom Tables offers an "effective base weight variable" that changes column means and column proportion tests and excludes cases with zero, negative or missing weights [STAT-12] (software_practice). Its algorithm is not documented in the manual I could open (gap).

**When e is not enough** (statistical_principle, [STAT-08], [STAT-17]): clustered or stratified designs, or weights correlated with the outcome, need design-based variance (Taylor linearization with strata/PSUs, or replicate weights). v0.1 must return `unsupported_method` when the spec declares strata, clusters or replicate weights, not fall back to Kish silently.

**Worked example E1 (computed).** w = [0.5, 0.5, 1, 1, 1, 1, 1.5, 1.5, 2, 2], n = 10.
sum w = 12, sum w^2 = 17, e = 144/17 = **8.470588**, deff_w = **1.180556** = 1 + CV^2 (ddof 0), efficiency 84.7%. Multiplying all weights by 7 gives the same e.

---

## 2. Column-proportion tests (independent columns)

### 2.1 Pooled vs unpooled two-sample z

**Pooled (quoted, Q "Independent Samples Z-Test – Comparing Two Proportions" [STAT-04]):**

    z = (g1 - g2) / sqrt( deff * g12 (1 - g12) * (n1 + n2)/(n1 + n2 - 2b) * (1/n1 + 1/n2) )
    g12 = (n1 g1 + n2 g2)/(n1 + n2),  p = 2(1 - Phi(|z|)),  b = 1 if Bessel's correction is on, else 0

With b = 0 and deff = 1 this is the textbook pooled z, and z^2 equals the Pearson chi-square of the 2x2 table without continuity correction (verified in E2).

**Unpooled (statistical_principle):** z = (p1 - p2) / sqrt(p1(1-p1)/n1 + p2(1-p2)/n2). This is the Wald SE of the difference. It suits a confidence interval for the difference. For a test of H0: pi1 = pi2, the pooled SE is the variance under H0.

**What tools do:**
- Q/Displayr: pooled for every proportion test page I opened [STAT-01..04] (software_practice). The Quantum variant multiplies by a small-sample factor (e1+e2)/(e1+e2-1) and refers to t with e1+e2-1 df [STAT-03]. The Survey Reporter variant has no factor and uses t with e1+e2-2 df [STAT-02].
- SPSS Custom Tables: "For each pair of columns, the column proportions are compared using a z test" [STAT-13]. A proportion of 0 or 1 is marked "." and not tested [STAT-13]. Whether it pools is **not stated** in anything I opened (gap). An independent check reproduced one SPSS Bonferroni p with a generic z-test calculator [STAT-14] (practitioner, partial).
- WinCross: not researched (gap).

**Continuity correction** (statistical_principle): Yates z_cc = (|p1-p2| - 0.5(1/n1 + 1/n2)) / SE_pooled. It equals the Yates-corrected chi-square (E2). Derrick et al. note Yates is "often performed" for small samples [STAT-19]. None of the tools I opened apply it by default.

**Worked example E2 (computed).** A: 120/300 = 0.40, B: 90/300 = 0.30.

| variant | z | two-sided p |
|---|---|---|
| pooled | 2.567763 | 0.010236 |
| unpooled | 2.581989 | 0.009823 |
| pooled + Yates | 2.482171 | 0.013058 |

Check: scipy `chi2_contingency(correction=False)` gives chi2 = 6.593407 = z_pooled^2, p = 0.010236. With `correction=True` it gives 6.161172 = z_cc^2.

### 2.2 Weighted data: which base

**Effective-base column test (quoted in Q's Survey Reporter/Quantum forms [STAT-02], [STAT-03]; recommended v0.1 form below):**

    p0 = (W1 p1 + W2 p2) / (W1 + W2)                       (pooled weighted proportion; Q's pi_j = W_j)
    z  = (p1 - p2) / sqrt( p0 (1 - p0) (1/e1 + 1/e2) )     p = 2(1 - Phi(|z|))

- The **weighted count** as n is wrong: significance would depend on the scale of the weights. Q says its tests are built so that "the average weight is not a determinant of the inference" [STAT-08] (statistical_principle).
- The **unweighted n** with weighted proportions ignores the variance inflation from weighting and overstates significance (statistical_principle; shown in E3).
- Kish e is exact for the variance of a weighted mean only under haphazard weights. Taylor linearization (with-replacement, no strata) uses the data and gives an e that differs by row variable [STAT-08] (statistical_principle).

**Linearization variance used as the cross-check (derived; it is the no-strata, no-cluster with-replacement case of the R survey estimator [STAT-17]):**

    v(p_X) = n/(n-1) * sum_{i in X} ( w_i (y_i - p_X) / W_X )^2

**Worked example E3 (computed).** Column A: 200 respondents, 100 with w = 0.6 (50 yes) and 100 with w = 1.4 (40 yes). Column B: 150 respondents, 75 with w = 0.8 (30 yes) and 75 with w = 1.2 (20 yes).

| quantity | A | B |
|---|---|---|
| W | 200 | 150 |
| p (weighted) | 0.430000 | 0.320000 |
| Kish e | 172.413793 | 144.230769 |
| linearization v | 0.00141690 | 0.00148789 |
| e_lin = p(1-p)/v | 172.98 | 146.25 |

p0 = 0.382857.

| test | z | p |
|---|---|---|
| Kish e, pooled (**recommended default**) | 2.005443 | 0.044916 |
| Kish e, unpooled | 2.032070 | 0.042147 |
| linearization, unpooled | 2.040961 | 0.041255 |
| WRONG: unweighted n | 2.095116 | 0.036161 |
| WRONG: weighted count, weights x1000 | 66.25 | ~0 |

---

## 3. Overlapping columns (multi-response banners) and part-whole tests

### 3.1 The covariance

Columns A and B share respondents (e.g. "buys Coke" and "buys Pepsi"). For the same row variable y, a respondent in both columns contributes the same y_i to both proportions, so the estimates are positively correlated.

**Derived (statistical_principle).** Treat respondents as independent with common variance sigma^2 = pi(1-pi) under H0, and take weights as fixed. Then:

    Var(p_A) = sigma^2 S_A / W_A^2
    Cov(p_A, p_B) = sigma^2 S_AB / (W_A W_B),    with S_AB = sum of w_i^2 over the overlap A∩B
    Var(p_A - p_B) = sigma^2 [ S_A/W_A^2 + S_B/W_B^2 - 2 S_AB/(W_A W_B) ]

**Overlap-adjusted proportion test ("S-form", recommended default):**

    p0 = (W_A p_A + W_B p_B) / (W_A + W_B)
    z  = (p_A - p_B) / sqrt( p0 (1 - p0) [ S_A/W_A^2 + S_B/W_B^2 - 2 S_AB/(W_A W_B) ] )
    p  = 2(1 - Phi(|z|))

Unweighted, this reduces to z = (p_A - p_B) / sqrt( p0(1-p0) (1/n_A + 1/n_B - 2 n_AB/(n_A n_B)) ). That is Derrick et al.'s z8 with r = 1 [STAT-19], because the "paired" observations are the same variable. With no overlap (S_AB = 0) it becomes the ordinary pooled test of section 2.2.

**What sources do:**
- Derrick, Dobson-McKittrick, Toher and White (2015) [STAT-19] (peer-reviewed, statistical_principle). They compare tests for partially overlapping samples: paired (n12) plus independent (n1, n2). They recommend z8:
  z8 = (p1 - p2) / sqrt( p(1-p)/(n12+n1) + p(1-p)/(n12+n2) - 2 r1 p(1-p) n12 / ((n12+n1)(n12+n2)) ),
  where p = ((n12+n1) p1 + (n12+n2) p2) / (n1 + n2 + 2 n12) and r1 is the phi coefficient of the paired 2x2 table. It is recommended for intervals because of coverage close to 95%. The authors show it interpolates between the independent z (n12 = 0) and McNemar (n1 = n2 = 0).
- Q Quantum/Survey Reporter dependent tests [STAT-01], [STAT-02] (software_practice), quoted:
  t = (p1 - p2) / sqrt( p12(1-p12) (1/e1 + 1/e2 - r * 2 e_o/(e1 e2)) [ * (e1+e2)/(e1+e2-1) for Quantum ] ),
  where e_o is "the effective sample size that overlaps", r is "Pearson's Product Moment Correlation for the overlapping sample", and the df is e1+e2-1 (Quantum) or e1+e2-2 (Survey Reporter). Unweighted with r = 1, it matches the S-form. Weighted, e_o/(e1 e2) is not equal to S_AB/(W_A W_B) unless weights are constant, so it is an approximation (derived; E4c).
- Q default for its own tests: **exclude the overlap**. "Q ignores any overlapping sample… they test Coke buyers that do not buy Pepsi versus Pepsi buyers that do not buy Coke" [STAT-07] (software_practice). This tests a different estimand (A-only vs B-only) from the one printed in the table (all A vs all B).
- SPSS Custom Tables can include multiple response sets in tests [STAT-12]. The manual does not say how it handles overlap (gap). Cases are weighted by count, not by response [STAT-12].

**Respondent-level linearization (derived; general form recommended for means and as a cross-check):** let d_i = w_i 1[i∈A] (y_i - p_A)/W_A - w_i 1[i∈B] (y_i - p_B)/W_B over all n respondents in the table base. Then

    v = n/(n-1) * sum_i (d_i - mean(d))^2

This is unpooled, needs no special overlap case, and extends directly to means and to part-whole comparisons.

**Worked example E4a: reproducing the paper (computed vs quoted).** Paired table a, b, c, d = 8, 1, 3, 3. Time-1-only 5 yes / 4 no; time-2-only 6 yes / 0 no.
Computed: p1 = 0.5833, p2 = 0.8095, p = 0.6889, r1 = 0.4308, **z8 = -1.9367, p = 0.0528**.
Quoted from [STAT-19] Table 4: z8 = -1.937, p = 0.053. Match.

**Worked example E4b: unweighted banner overlap (computed).** Base 400: A-only 150 (60 yes), B-only 130 (39 yes), both 70 (35 yes), neither 50.
n_A = 220, n_B = 200, n_AB = 70, p_A = 0.431818, p_B = 0.370000, p0 = 0.402381.

| treatment | z | p |
|---|---|---|
| independent (ignores overlap) | 1.290289 | 0.196950 |
| **overlap-adjusted (S-form)** | **1.580275** | **0.114044** |
| exclude overlap (Q default; tests 0.400 vs 0.300) | 1.745579 | 0.080884 |
| linearization (unpooled) | 1.617453 | — |

Ignoring overlap is conservative here, because positive covariance shrinks the variance of the difference.

**Worked example E4c: weighted overlap (computed).** Same respondents. Weights: A-only 1.2, with alternate A-only respondents raised to 1.5; B-only 0.8; both 1.0; neither 1.0.
W_A = 272.5, W_B = 174.0, S_A = 346.75, S_B = 153.2, S_AB = 70.0, e_A = 214.149243, e_B = 197.624021, e_o = 70.0.
p_A = 0.425688, p_B = 0.380460, p0 = 0.408063.

| form | statistic |
|---|---|
| S-form | z = 1.117859 |
| Q Survey Reporter e_o form (r = 1) | 1.148375 |
| Q Quantum form | 1.146980 |
| linearization | 1.136652 |

### 3.2 Part-whole (subgroup vs total)

If A ⊂ T, then S_AB = S_A and the S-form gives Var(p_A - p_T) = sigma^2 [ S_A/W_A^2 + S_T/W_T^2 - 2 S_A/(W_A W_T) ]. Unweighted this is sigma^2 (1/n_A - 1/n_T).

**Derived identity.** p_A - p_T = (1 - f)(p_A - p_C), where C is the complement and f = W_A/W_T. With the common pooled p0 = p_T, the z-statistic for A vs total is identical to the independent z for A vs its complement. The algebra: S_A(1/W_A - 1/W_T)^2 + S_C/W_T^2 = (1-f)^2 (S_A/W_A^2 + S_C/W_C^2). Q's default cell comparison is "the complement of the cell" [STAT-07] (software_practice). Q's subgroup-vs-total mean test also works through the complement and the factor (1 - w_s) [STAT-06].

**Worked example E5 (computed).**
- Unweighted. Total 500: subgroup 120 (54 yes, 0.45), complement 380 (133 yes, 0.35), total 0.374. Part-whole z = **1.973670** = vs-complement z = **1.973670**. The WRONG independent test against the total gives z = 1.545149.
- Weighted. Subgroup: 60 at w 0.7 (30 yes), 60 at w 1.5 (24 yes). Complement: 190 at w 0.9 (70 yes), 190 at w 1.1 (63 yes). Part-whole S-form z = **1.575958** = vs-complement z = **1.575958**.

### 3.3 Paired items on the same respondents (McNemar)

These are two different variables on the same base, e.g. aware of brand X vs aware of brand Y, with b and c the discordant counts (statistical_principle; quoted forms in [STAT-19]):
- z3 = (b - c)/sqrt(b + c)
- continuity-corrected z4 = (|b - c| - 1)/sqrt(b + c)
- exact: binomial(min(b,c); b+c, 0.5)

**E9 (computed)**, b = 15, c = 5, n = 100: chi2 = 5.000000, p = 0.025347. With continuity correction chi2 = 4.05, p = 0.044171. Exact p = 0.041389. Wald z for the paired difference (unpooled) = 2.294157.

v0.1 scope lists no within-respondent item comparisons. Record this as a defined but optional test (see gaps).

---

## 4. Column-mean tests

**Welch t (statistical_principle; computed check against scipy):**

    t  = (m1 - m2) / sqrt(s1^2/n1 + s2^2/n2)
    df = (s1^2/n1 + s2^2/n2)^2 / [ (s1^2/n1)^2/(n1-1) + (s2^2/n2)^2/(n2-1) ]

**Pooled t:** s_p^2 = ((n1-1)s1^2 + (n2-1)s2^2)/(n1+n2-2), with df = n1+n2-2.

**Weighted (recommended v0.1).** Weighted mean m = sum w x / W. Weighted variance s_w^2 = [sum w (x - m)^2 / W] * e/(e - 1). Then SE^2 = s_w^2 / e, and Welch df is computed with e in place of n. (Expert_judgment: this is Q's Kish branch in spirit [STAT-05], [STAT-08]. Q's Quantum means formula, quoted in [STAT-05], uses a different denominator and a rounded df of e1+e2-e_o-2.) For overlapping columns, use the respondent-level linearization in section 3.1 with x_i in place of y_i.

SPSS Custom Tables (quoted, [STAT-12]): for ordinary categorical column variables the variance can be estimated from all categories or only the compared ones. For multiple response column variables it is always based on the compared categories only (software_practice).

**E6 (computed).** m1 = 7.2, s1 = 1.5, n1 = 50; m2 = 6.6, s2 = 2.0, n2 = 60.
- Welch: t = **1.795517**, df = **106.890636**, p = **0.075397**. scipy `ttest_ind_from_stats(equal_var=False)` gives the same.
- Pooled: t = 1.749978, p = 0.082962.

Weighted mini-example: x = [5, 7, 8, 9, 6, 10, 4, 7], w = [0.5, 1.5, 1, 1, 2, 0.5, 1, 0.5].
m = 6.8125, e = 6.4, s_w^2 = 3.291667, SE_Kish = 0.717163, SE_linearization = 0.600525. The two SEs differ at small n, which is why the variance method must be disclosed.

---

## 5. Confidence intervals for proportions

- **Wald** p ± z sqrt(p(1-p)/n) has erratic coverage. Brown, Cai and DasGupta (2001) recommend Wilson or Jeffreys for small n and Agresti-Coull for larger n [STAT-21]. Access status for that paper is **metadata only**: the recommendation is from the search abstract and is not verified from the full text.
- **Wilson** (statistical_principle):
  centre = (p + z^2/(2n)) / (1 + z^2/n); half-width = z/(1 + z^2/n) * sqrt( p(1-p)/n + z^2/(4n^2) )
- **Clopper-Pearson**: [Beta^-1(alpha/2; x, n-x+1), Beta^-1(1-alpha/2; x+1, n-x)].
- **Weighted**: use p_w with n replaced by the effective base e. This is a Kish-approximate Wilson. Korn-Graubard (svyciprop `method="beta"`) uses an effective n "based on the estimated variance of the proportion" [STAT-16] and is planned for complex designs. R's svyciprop also offers logit, likelihood (Rao-Scott scaled chi-square), asin and mean (Wald) [STAT-16].
- **NPS** (derived from the multinomial; statistical_principle): NPS = 100(pP - pD), Var = [pP + pD - (pP - pD)^2]/n, with e replacing n when weighted. For two independent groups, z = (NPS1 - NPS2)/sqrt(V1 + V2).

**E7 (computed)**, x = 12, n = 40:
- Wald (0.157987, 0.442013)
- **Wilson (0.180748, 0.454300)**
- **Clopper-Pearson (0.165627, 0.465316)**

statsmodels `proportion_confint` agrees for Wilson and "beta". Edge case x = 0, n = 40: Wilson (0, 0.087622), Clopper-Pearson upper 0.088097, Wald degenerates to (0, 0).
Weighted Wilson for column A of E3 (p = 0.43, e = 172.413793): (0.358421, 0.504630).

**E8 (computed).** P/Pa/D = 50/30/20: NPS = 30.0, SE = 7.810250 points, 95% CI (14.6922, 45.3078). A second group with 40/35/25 has NPS = 15. The difference gives z = 1.348400, p = 0.177530.

---

## 6. Multiple comparisons in banner testing

- Bonferroni: reject if p ≤ alpha/m. Holm: step-down, p_(i) ≤ alpha/(m-i+1). BH: step-up, find the largest k with p_(k) ≤ (k/m) alpha and reject 1..k.
- R `p.adjust` [STAT-18] (software_practice; statistical claims attributed to the cited literature):
  - Holm is valid under arbitrary dependence, and "There seems no reason to use the unmodified Bonferroni correction because it is dominated by Holm's method."
  - BH controls FDR, the expected proportion of false discoveries among rejections.
  - BY controls FDR under arbitrary dependence.
  - Hochberg and Hommel need independence or non-negative association.
  - The page does not spell out BH's dependence condition (PRDS). Gap; the original paper was not opened.
- SPSS: adjustment options are Bonferroni (FWER) and Benjamini-Hochberg (FDR) [STAT-12]. The CTABLES footnote says Bonferroni is applied "for all pairwise comparisons within a row of each innermost subtable" [STAT-14] (quote via a practitioner page, partial). The SPSS example page confirms Bonferroni adjustment of column-proportion tests [STAT-13].
- Q: the default is the false discovery rate. For column comparisons the family is "the number of columns within the row & column span" [STAT-07], [STAT-11]. Q reports one correction factor k = m/i* for all cells, and Q says its corrected p "differ[s] from the values given in R using p.adjust" while conclusions are unchanged [STAT-10] (software_practice).

**E10 (computed)**, alpha = 0.05, p = [0.001, 0.008, 0.039, 0.041, 0.042, 0.06, 0.074, 0.205], m = 8.

| method | rejections | adjusted p |
|---|---|---|
| none | 5 (p < 0.05) | — |
| Bonferroni | 1 | [0.008, 0.064, 0.312, 0.328, 0.336, 0.48, 0.592, 1] |
| Holm | 1 | [0.008, 0.056, 0.234 x6] |
| BH | 2 (k = 2) | [0.008, 0.032, 0.0672, 0.0672, 0.0672, 0.08, 0.084571, 0.205] |
| Q single-k (k = m/2 = 4) | 2 | [0.004, 0.032, 0.156, ...] |

---

## 7. Eligibility, low bases, and when not to test

- Q's default minimum sample size for testing is 2 [STAT-07] (software_practice). Q assumes equal variance when n < 10 [STAT-07].
- SPSS does not test a column whose proportion is 0 or 1 [STAT-13]. With the pooled SE, the test is undefined only if p0 ∈ {0,1} (derived).
- Industry low-base thresholds (n < 30 "caution", n < 50 or 100 "low base") are **not verified** from any source opened here. They are `industry_convention`/`expert_judgment` and must be profile settings, not hard-coded.
- AAPOR [STAT-15], quoted: the margin of sampling error "only applies to probability-based surveys where participants have a known and non-zero chance of being included". It "does not apply to opt-in online surveys and other non-probability based polls". Design effects from weighting "can substantially increase the margin of sampling error". Subgroups have their own, larger MOSE. Credibility intervals for non-probability samples rest on hard-to-validate assumptions (agency_preference; standards body).
- A census, where the whole population is measured, has no sampling error, so tests would be meaningless (statistical_principle). The finite population correction is outside v0.1 scope.
- Statistical vs practical significance: on large bases trivial differences test significant. Report effect size (percentage-point difference) beside letters (expert_judgment).

---

## 8. Chi-square on weighted tables (planned)

A Pearson chi-square on weighted counts is invalid: it depends on the weight scale and ignores the design effect. Rao-Scott first- or second-order corrections are the standard fix. R's svyciprop "likelihood" method uses a Rao-Scott scaled chi-square [STAT-16]. Primary Rao-Scott sources were not opened. v0.1 returns `unsupported_method` for weighted chi-square (expert_judgment, per plan scope).

---

## Conflicts between sources

| # | Issue | What sources say | Recommended default | Configurable? |
|---|---|---|---|---|
| C1 | Pooled vs unpooled SE | Q: pooled on every proportion page [STAT-01..04]; Derrick z8 pooled [STAT-19]; SPSS not stated [STAT-13]; Wald/unpooled appropriate for CIs of a difference | **Pooled** p0 for tests; unpooled for CI of a difference | Yes: `prop_test.variance = pooled \| unpooled` |
| C2 | Continuity correction | Q, SPSS: none documented by default; Derrick: Yates "often performed" for small samples [STAT-19] | **Off** | Yes: `yates = false` |
| C3 | Reference distribution | Q Quantum: t with e1+e2-1 df; Survey Reporter: t with e1+e2-2 df [STAT-02], [STAT-03]; Q independent z and Derrick: normal [STAT-04], [STAT-19] | **Normal** for proportions; t with Welch df for means | Yes, as compat modes |
| C4 | Base for weighted tests | Q: Taylor linearization by default on tables, Kish otherwise; options include unweighted n [STAT-08]; SPSS: optional effective-base weight variable [STAT-12]; Kish exact only under haphazard weights [STAT-20] | **Kish effective base per test base** (v0.1 scope). Never the weighted count. Unweighted n only in an explicit replication mode with disclosure | Yes: `weighted_base = kish \| linearization_srswr (later) \| unweighted (compat)` |
| C5 | Overlapping columns | Q default: exclude overlap [STAT-07]; Q Quantum/SR: dependent test with e_o and r [STAT-01], [STAT-02]; Derrick: z8 with phi [STAT-19]; independent test ignores covariance | **Dependent S-form** (exact covariance under haphazard weights; equals z8 with r = 1 unweighted) | Yes: `overlap = dependent (default) \| exclude \| independent \| quantum_compat` |
| C6 | Pooled p under overlap | Q and Derrick double-count overlap in p0 [STAT-01], [STAT-19]; union-of-respondents p0 is an alternative | **W-weighted p0 as in Q/Derrick** (keeps a single formula; difference is small) | No (document) |
| C7 | Part-whole | Q tests vs complement by default [STAT-07]; naive independent test vs total is wrong | **Subgroup vs complement**, proven identical to the overlap-adjusted test vs total | Display label only |
| C8 | Means test | Q: t, equal variance assumed when n < 10 [STAT-07]; SPSS: variance from all categories or compared only [STAT-12]; plan: Welch | **Welch** with Kish e for weighted data | Yes: `means_test = welch \| pooled` |
| C9 | Multiple comparisons | SPSS: Bonferroni per row within innermost subtable, BH option [STAT-12], [STAT-14]; Q: FDR per row within span [STAT-07]; R: Holm dominates Bonferroni [STAT-18] | **Recommended: BH within each row of each banner group** (family = all pairwise column tests in that row and group). Agency profiles may set `none` (common practice) but the footnote must say so | Yes: `mc = none \| bonferroni \| holm \| bh`; `mc_family = row_within_group` |
| C10 | Adjusted p reporting | Q: single k = m/i* [STAT-10]; R/statsmodels: monotone step-up adjusted p [STAT-18] | **R-style `p.adjust` values** (decisions identical) | No |
| C11 | Low-base threshold | Q: min n 2 [STAT-07]; SPSS: skips p ∈ {0,1} [STAT-13]; industry 30/50/100 unverified | **Do not test if unweighted n < 30 or e < 30; flag low base at n < 50** (expert_judgment) | Yes, profile values |
| C12 | Tests on non-probability samples | AAPOR: MOSE does not apply [STAT-15]; industry tests opt-in panel data routinely | **Run tests** (they describe sampling variability under an SRS assumption) but require `sample_type` in the spec. For `non_probability`: footnote that tests are indicative and assume SRS, and never output the words "margin of error" | Yes: `sample_type`, disclosure text |
| C13 | CI method | Brown et al.: Wilson/Jeffreys (metadata) [STAT-21]; R svyciprop: KG "beta" for designs [STAT-16] | **Wilson with e** | Yes: `ci = wilson \| clopper_pearson`; KG planned |

---

## Engineering requirements

- **STAT-R01** Effective base is computed as e = (Σw)²/Σw² over exactly the respondents in the base of the statistic being tested (column × row-variable valid base), not once per file. Test: E1 gives e = 8.470588 and deff = 1.180556; scaling weights by 7 leaves e unchanged. [STAT-08, STAT-09, STAT-20] (statistical_principle)
- **STAT-R02** Respondents with weight ≤ 0 or missing are excluded from bases, e and tests, and the exclusion count is logged. [STAT-08, STAT-12] (software_practice)
- **STAT-R03** Column-proportion tests on weighted data use the Kish effective base of each column, never the weighted count. Test: E3 pooled z = 2.005443 (p = 0.044916). The weighted-count mode must not exist outside an explicit replication mode. [STAT-04, STAT-08] (statistical_principle)
- **STAT-R04** The default column-proportion test is the two-sided pooled z with p0 = (W1p1 + W2p2)/(W1+W2) and no continuity correction. Unweighted test: E2 z = 2.567763, p = 0.010236; z² equals the uncorrected Pearson χ² (6.593407). [STAT-04, STAT-19] (statistical_principle)
- **STAT-R05** Options `variance=unpooled` (E2 z = 2.581989) and `yates=true` (E2 z = 2.482171, p = 0.013058) exist and are recorded in the run manifest and table footnote. [STAT-19] (software_practice)
- **STAT-R06** When two banner columns share respondents, the default test is the overlap-adjusted S-form: z = (pA−pB)/sqrt(p0(1−p0)[S_A/W_A² + S_B/W_B² − 2S_AB/(W_A W_B)]). Tests: E4b z = 1.580275 (p = 0.114044); E4c z = 1.117859. [STAT-19, STAT-01] (statistical_principle)
- **STAT-R07** The overlap S-form reduces exactly to the independent test when the overlap is empty. Property test (hypothesis): for disjoint columns, overlap-adjusted z equals independent z to 1e-12. (statistical_principle)
- **STAT-R08** The overlap-adjusted test unweighted equals Derrick et al.'s z8 with r = 1. The general z8 implementation reproduces the published example: z8 = −1.937, p = 0.053 (computed −1.9367, 0.0528). [STAT-19] (statistical_principle)
- **STAT-R09** Overlap handling is configurable: `dependent` (default), `exclude` (Q default; E4b z = 1.745579), `independent` (E4b z = 1.290289), `quantum_compat` (E4c t = 1.146980 with t df e1+e2−1). The chosen mode is disclosed. [STAT-01, STAT-02, STAT-03, STAT-07] (software_practice)
- **STAT-R10** A subgroup-vs-total test is computed as subgroup vs complement with p0 = p_total. The engine asserts equality with the part-whole S-form. Tests: E5 unweighted z = 1.973670; weighted z = 1.575958. An independent test of subgroup vs total is never produced (E5 wrong value 1.545149). [STAT-06, STAT-07] (statistical_principle)
- **STAT-R11** Column-mean tests default to Welch t with Welch–Satterthwaite df. Test: E6 t = 1.795517, df = 106.890636, p = 0.075397. Pooled t (p = 0.082962) is available as an option. (statistical_principle)
- **STAT-R12** Weighted means use m = Σwx/W, s_w² = [Σw(x−m)²/W]·e/(e−1), SE² = s_w²/e, and Welch df with e in place of n. Test: E6 weighted SE_Kish = 0.717163. [STAT-08] (expert_judgment)
- **STAT-R13** Mean tests between overlapping columns use the respondent-level linearization of the difference (section 3.1), or return `unsupported_method` until implemented. They never use the independent formula silently. [STAT-05] (statistical_principle)
- **STAT-R14** Default 95% intervals for proportions are Wilson with n (unweighted) or e (weighted). Tests: E7 (0.180748, 0.454300); x = 0 gives lower bound 0; weighted E3 column A gives (0.358421, 0.504630). Clopper-Pearson is optional (E7 (0.165627, 0.465316)). Wald is not offered as a default. [STAT-21, STAT-16] (statistical_principle)
- **STAT-R15** NPS SE = sqrt([pP + pD − (pP − pD)²]/n), with e when weighted. Test: E8 SE = 7.810250 points; two-group z = 1.348400. (statistical_principle)
- **STAT-R16** Multiple-comparison corrections offered: none, Bonferroni, Holm, BH. The family is declared in the spec (default: all pairwise tests in one row within one banner group). Tests: E10 rejects 1/1/2 for Bonferroni/Holm/BH and adjusted p matches statsmodels `multipletests`. [STAT-12, STAT-18, STAT-07] (statistical_principle)
- **STAT-R17** The correction and family appear in the table footnote and the run manifest. Uncorrected testing (`none`) is allowed only with the footnote "no adjustment for multiple comparisons". [STAT-12, STAT-14] (expert_judgment)
- **STAT-R18** A pairwise test is not run (cell marked with the profile's no-test symbol) when p0 ∈ {0,1}, when either column's unweighted n is below `min_test_base` (default 30), or when e is below `min_test_effective_base` (default 30). Low-base flags are raised at `low_base_warn` (default unweighted 50). All thresholds are profile values. [STAT-07, STAT-13] (industry_convention/expert_judgment)
- **STAT-R19** Significance letters mark the column with the higher value and name the lower one, using one- or two-level alpha (upper case at the stricter level). Alpha must be in (0,1). [STAT-12, STAT-07] (software_practice)
- **STAT-R20** If the spec declares strata, clusters, PSUs or replicate weights, every variance-based statistic returns `unsupported_method` (Taylor linearization with design and replicate weights are planned). Kish is never substituted silently. [STAT-08, STAT-17] (statistical_principle)
- **STAT-R21** Chi-square on weighted tables returns `unsupported_method` (Rao-Scott planned). An unweighted Pearson χ² may be reported only for unweighted tables. [STAT-16] (statistical_principle)
- **STAT-R22** The spec carries `sample_type ∈ {probability, non_probability, census}`. For `non_probability`, outputs never use the phrase "margin of error" and add the disclosure that tests assume simple random sampling and are indicative. For `census`, tests are off by default. [STAT-15] (agency_preference, standards body)
- **STAT-R23** Every test result object stores the inputs (p1, p2, W, S, e, overlap S_AB, p0, statistic, distribution, df, raw p, adjusted p, method flags), so any letter is auditable and can be recomputed by the R oracle. (expert_judgment)
- **STAT-R24** Results do not depend on the scale of the weights. Property test (hypothesis): multiplying all weights by c > 0 leaves every z, p, e and CI unchanged. [STAT-08] (statistical_principle)
- **STAT-R25** Weighting diagnostics report n, Σw, e, deff_w = 1 + CV², efficiency e/n, min/max weight and the weight ratio, overall and per banner column. [STAT-08, STAT-20] (industry_convention)
- **STAT-R26** Paired comparison of two items on the same respondents (McNemar) is implemented or returns `unsupported_method`. It is never run as an independent two-sample test. If implemented: E9 χ² = 5.0 (p = 0.025347), corrected 4.05 (p = 0.044171), exact p = 0.041389. [STAT-19] (statistical_principle)

## Gaps (could not verify)

1. **SPSS CTABLES algorithms.** The Statistics Algorithms PDF was blocked (the HTML page was served instead of the PDF). The Custom Tables manual describes options but not formulas. Unknown: pooled vs unpooled SE, how the effective-base weight enters the test, overlap handling for multiple response sets, and the exact Bonferroni family. The family wording comes from a practitioner page quoting the SPSS footnote [STAT-14].
2. **WinCross.** Not researched in this budget.
3. **How Q computes r** in its dependent tests for column comparisons of the same row variable. Assumed 1 by derivation; not confirmed.
4. **Displayr "Statistical Testing with Overlapping Data"** and **Crunch "Pairwise tests with weighted data"** returned HTTP 403. Search-snippet content only (metadata).
5. **Brown, Cai and DasGupta (2001)**, **Kish (1992)**, **Korn and Graubard (1998)**, **Benjamini and Hochberg (1995)**: not opened (metadata). Formulas used for Wilson, Clopper-Pearson, Kish and BH are standard and were cross-checked numerically against statsmodels and Q wiki, but not against the primary papers.
6. **Low-base thresholds** (30/50/100): no authoritative source opened. The defaults are expert judgment.
7. **Rao-Scott, Taylor linearization with strata/PSUs, replicate weights, finite population correction, wave-on-wave tests**: out of v0.1 scope. Not researched beyond the R survey docs.
8. **BH under dependence.** Banner tests sharing a column are positively dependent. BH is believed valid under PRDS, but this was not verified from a primary source. BY is the conservative alternative.

## Appendix: reproduction

All "computed" numbers come from one script run in the project venv: `cd /Users/vinaythakur/GitHub/tabwright && uv run python /private/tmp/claude-501/s/276187630539/scratchpad/stat_examples.py`. The script is in the session scratchpad (temporary, not in the repo). Its inputs are fully specified in examples E1–E10 above, so each example can be re-coded directly as a pytest case with tolerance 1e-6.
