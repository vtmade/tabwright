# F. Statistics

Generated from rulebook/rules; do not edit.

## STAT-AUD-001 Every test result stores its inputs and raw and adjusted p
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: Each test result stores p1, p2, W, S, e, overlap S_AB, p0, statistic, distribution, df, raw p, adjusted p and method flags, so any letter can be re-derived at another alpha and checked by the R oracle.
- do: Write a TestRecord per comparison into the Result and JSON export.

## STAT-CHI-001 Weighted chi-square returns unsupported_method
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Chi-square on weighted tables returns unsupported_method (Rao-Scott planned). An unweighted Pearson chi-square may be reported only on unweighted tables.
- do: Refuse on weighted tables; compute Pearson only when unweighted.

## STAT-CI-001 Proportion intervals are Wilson with n or e
- class: configurable_preference; severity: INFO; engine enforces
- principle: Default 95% intervals for proportions are Wilson using n (unweighted) or e (weighted). E7 (0.180748, 0.454300); x = 0 gives lower bound 0; weighted E3 column A (0.358421, 0.504630). Clopper-Pearson is optional (E7 (0.165627, 0.465316)). Wald is never the default (ruling K22).
- do: Compute Wilson; label the method in the footnote. Non-probability samples follow CTX-SAMP-003.

## STAT-DESC-001 Weighted mean, SD and SE use the Kish-corrected formulas
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Weighted mean m = sum(wx)/W; s_w^2 = [sum w(x-m)^2 / W] * e/(e-1); SE^2 = s_w^2 / e; Welch df uses e in place of n. E6 weighted SE = 0.717163.
- do: Compute as stated; e<2 -> SD/SE not defined (shown '-').

## STAT-ELIG-001 Tests are skipped on ineligible cells and marked 'not tested'
- class: configurable_preference; severity: INFO; engine enforces
- principle: A pairwise test is not run (cell marked with the profile's no-test symbol, reason recorded, never shown as 'not significant') when: either base is zero; p0 is 0 or 1; either column's unweighted n is below min_test_base (default 30); or e is below min_test_effective_base (default 30). Thresholds are profile values (ruling K10).
- do: Check eligibility first; record reason code; renderer shows symbol and footer legend.

## STAT-MC-001 Multiple-comparison correction: BH per row within banner group, disclosed
- class: configurable_preference; severity: WARNING; engine enforces
- principle: Corrections offered: none, Bonferroni, Holm, BH. Default BH with family = all pairwise tests in one row within one banner group (ruling K8). Adjusted p are R p.adjust-style monotone values. The correction and family appear in the table footnote and run manifest; `none` is allowed only with the footnote 'no adjustment for multiple comparisons'. E10: rejections 1/1/2 for Bonferroni/Holm/BH and adjusted p match statsmodels multipletests.
- do: Group tests into families; adjust; store raw and adjusted p.

## STAT-MC-002 Nets and duplicate rows are tested outside the correction family
- class: configurable_preference; severity: INFO; engine enforces
- principle: Nets and duplicate rows are tested but kept out of the correction family by default (ruling K9).
- do: Exclude net/duplicate rows from family membership; still letter them using raw or own-family p.
- exceptions: spec setting nets_in_family: true.

## STAT-MEAN-001 Column-mean tests default to Welch t
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Column-mean tests default to Welch's unequal-variance t with Welch-Satterthwaite df (e in place of n when weighted). E6: t = 1.795517, df = 106.890636, p = 0.075397. Pooled t (p = 0.082962) is a disclosed option (ruling K6).
- do: Compute Welch t; store inputs.
- exceptions: means_test: pooled option, disclosed.

## STAT-OVL-001 Overlapping columns use the dependent overlap-adjusted S-form test
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: When two columns share respondents, the default test is z = (pA - pB) / sqrt(p0(1-p0)[S_A/W_A^2 + S_B/W_B^2 - 2 S_AB/(W_A W_B)]). It reduces exactly to the independent test when the overlap is empty and, unweighted, equals Derrick et al.'s z8 with r = 1. If no supported method exists the result is unsupported_method; there is never a silent fall-back to the independent test.
- do: Compute S-form; E4b z = 1.580275 (p = 0.114044); E4c z = 1.117859; Derrick example z8 = -1.937.

## STAT-OVL-002 Overlap handling mode is configurable and disclosed
- class: configurable_preference; severity: WARNING; engine enforces
- principle: `overlap` = dependent (default) | exclude (Q default; E4b z = 1.745579) | independent (E4b z = 1.290289) | quantum_compat (E4c t = 1.146980, df e1+e2-1). A non-default mode prints a warning and is disclosed in footnote and manifest (ruling K4).
- do: Apply mode; WARNING for exclude/independent; disclose.

## STAT-OVL-003 Mean tests between overlapping columns return unsupported_method in v0.1
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Mean tests between overlapping columns use the respondent-level linearisation of the difference, or return unsupported_method until that is implemented and validated. They never use the independent formula silently.
- do: v0.1: return unsupported_method with reason 'overlapping mean test'.

## STAT-PAIR-001 Paired item comparisons never use independent tests
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Comparisons of two items on the same respondents use McNemar or return unsupported_method. They never run as an independent two-sample test. When implemented: E9 chi-square = 5.0 (p = 0.025347), corrected 4.05 (p = 0.044171), exact p = 0.041389.
- do: v0.1: unsupported_method unless McNemar is implemented and E9 passes.

## STAT-PART-001 Subgroup vs Total is tested as subgroup vs complement
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: A column compared with a total that contains it is tested as subgroup vs complement with p0 = p_total; the engine asserts equality with the part-whole S-form. E5: unweighted z = 1.973670, weighted z = 1.575958. An independent test of subgroup vs total (E5 wrong value 1.545149) is never produced (ruling K5).
- do: Compute vs complement; label as 'vs total' in display only.

## STAT-PROP-001 Default column-proportion test: two-sided pooled z, no continuity correction
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Default test is the two-sided pooled z with p0 = (W1 p1 + W2 p2)/(W1 + W2), normal reference distribution and no continuity correction (rulings K1, K2). E2: z = 2.567763, p = 0.010236; z^2 equals uncorrected Pearson chi-square 6.593407.
- do: Compute z and p; store all inputs (STAT-AUD-001).

## STAT-PROP-002 Unpooled and Yates options exist and are disclosed
- class: configurable_preference; severity: INFO; engine enforces
- principle: Options variance=unpooled (E2 z = 2.581989) and yates=true (E2 z = 2.482171, p = 0.013058) exist; the chosen options are recorded in the run manifest and the table footnote. Unpooled is the default only for a CI of a difference.
- do: Apply options; footnote and manifest state them.

## STAT-SCOPE-001 Complex designs and Taylor linearisation return unsupported_method
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: If the spec declares strata, clusters, PSUs or replicate weights, or requests Taylor-linearised/design-based variance, every variance-based statistic returns unsupported_method. Kish is never substituted silently.
- do: Return unsupported_method for tests and intervals; counts and percentages still produced.

## STAT-WGT-001 Kish effective base is computed over each statistic's own base
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Effective base e = (sum w)^2 / sum w^2 is computed over exactly the respondents in the base of the statistic being tested (column x row-variable valid base), not once per file.
- do: Compute e per base; store it in the test record. E1: e = 8.470588, deff = 1.180556.

## STAT-WGT-002 Weighted tests use the effective base, never the weighted count
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: Column-proportion and mean tests on weighted data use each column's Kish effective base in the variance; never the weighted count; weights are never rounded. Unweighted n is allowed only in an explicit, disclosed replication mode (ruling K3).
- do: Variance uses e; E3 pooled z = 2.005443 (p = 0.044916). Weighted-count mode does not exist.
- exceptions: replication mode `unweighted` with disclosure on Method sheet and footnote.

## STAT-WGT-003 Results do not depend on the scale of the weights
- class: mandatory_methodological; severity: ERROR; engine checks after the run; cannot be overridden
- principle: Multiplying all weights by c > 0 leaves every percentage, z, p, e and CI unchanged.
- do: Property test with hypothesis over random weights and c.
