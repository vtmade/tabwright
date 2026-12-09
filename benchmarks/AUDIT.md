# Audit of research/conflicting_practices.md (K1–K24)

Reviewer: QA / red-team role, 2026-12-09. Sources: `research/*.md` and the numbers produced by `benchmarks/synthetic/` (computed independently; no engine code read). Verdicts: **accept**, **accept with conditions**, **challenge** (I think the default is wrong or under-specified enough to cause silent errors).

## Summary verdicts

| K | topic | verdict | one-line reason |
|---|---|---|---|
| K1 | pooled z | accept | Correct test under H0; matches Q and Derrick. Shown CIs of a difference (unpooled) can disagree with the letter near the boundary: footnote it |
| K2 | no continuity correction | accept | — |
| K3 | Kish e per test base | **accept with conditions** | Kish ignores weight–outcome correlation; measured below |
| K4 | dependent S-form for overlap | **accept with conditions** | Overlap must be detected from the data, not from a declaration; degenerate cases need guards |
| K5 | subgroup vs complement | accept | Algebra verified in research E5 |
| K6 | Welch | accept | — |
| K7 | weighted SD × e/(e−1), SE² = s²/e | **challenge (mild)** | Unsourced (expert_judgment); it matches no benchmark tool, so cross-software checks of means will fail by design |
| K8 | BH per row within banner group | **challenge** | Letters depend on banner layout; the family is undefined for untested pairs |
| K9 | nets tested outside the family | **challenge** | Has no effect under per-row families; the intent is unclear |
| K10 | no test if n < 30 or e < 30; low-base flag at n < 50 | **challenge** | Effective-base suppression is never flagged; thresholds unsourced |
| K11 | letters continue across groups | accept with conditions | Must say whether zero-base / untestable columns consume a letter |
| K12 | tests on non-probability samples with disclosure | accept with conditions | See note on wording |
| K13 | representativeness labels | accept | — |
| K14 | funnel: no default | accept | Good: forces a decision |
| K15 | sequential monadic | out of audit scope | — |
| K16 | NPS display | accept | — |
| K17 | blank = unknown_missing unless routing says not_asked | **challenge (risk)** | Missing routing in the spec silently deflates % under `asked`/`total` |
| K18 | separate % and stats bases; `answering` keeps DK | **accept with conditions** | DK sits in the *test* base too, so letters can reflect DK differences |
| K19 | MR base = any member answered | **challenge (risk)** | Vendor exports that blank "seen, selected none" silently inflate MR % |
| K20–K21 | base/net row order | accept | Display only |
| K22 | Wilson with e | accept | — |
| K23–K24 | plugin routing / packaging | out of audit scope | — |

## Detailed concerns

### C1. K8 + K9: the correction family makes letters depend on banner layout (challenge)

The family is "all pairwise tests in one row within one banner group". So:

- A 2-column group (gender) has m = 1, and BH does nothing. A 5-column group (region) has m = 10. The same 4-point difference with the same bases gets a letter in the gender group and loses it in the region group. In study A, every gender and every `bought` family has size 1 (bought_Z is below the minimum base, so only X–Y is tested). Every age family has size 3. 18 decisions in studies A and B flip from significant to not significant because of BH (README coverage map). All 18 are in age or region groups.
- **Adding or removing a column changes letters in other columns.** Splitting "55+" into "55–64" and "65+" raises m from 3 to 6 and can remove an 18-34 vs 35-54 letter. Researchers will see that as a bug.
- **The family for untested pairs is undefined in research.** I used "tested pairs only". If the engine counts not-tested pairs (zero-base, below-minimum) in m, every `p_adj` in the age group changes, because age_4 is zero-base. That gives a silent disagreement with no wrong formula on either side. The rulebook must say which.
- **K9 is vacuous as written.** A net is its own row, so it is always outside every other row's family. Either K9 meant a per-table family (Q's behaviour), or it adds nothing. Decide and write a test that would fail if the wrong reading were implemented.

Recommendation: keep BH, but (a) state "family = tested pairs only" as a rule with a test (study A age group: age_4 never enters m), (b) print the family size in the test record and footnote, (c) consider family = all tested pairs in the table row across groups (Q's "row & column span"). That is less layout-sensitive, and K9 then has meaning.

### C2. K3: Kish e assumes "haphazard" weights; study A shows the size of the error (accept with conditions)

STAT notes that Kish is exact only when weights are uncorrelated with the outcome. In study A the weights depend on age and gender, and so do the outcomes. Per-row linearisation effective sizes, e_lin = p(1−p)/v_lin, on the Total column of A02 range from 789 to 932. Kish gives 851 for every row (−7% to +10%). I re-ran all 248 tested proportion pairs with the respondent-level linearisation (research §3.1, unpooled) plus BH. **2 of 248 letters flip**: A02 c3 age_1–age_3 (Kish p_adj 0.0556 vs linearisation 0.0405) and A05 c4 gender_1–gender_2 (0.0560 vs 0.0489). Both flip in the anti-conservative direction for linearisation, near the boundary.

That is acceptable for v0.1. Conditions:
- The footnote must say "effective base (Kish)", per STAT-R23.
- The weighting diagnostics (STAT-R25) should show deff_w beside n/e, so users can see when Kish is optimistic. (Project decision 2026-12-09: no R; any cross-check must be Python.)
- Trimming or capping is never automatic. Study A's two extreme-weight respondents (14.0 and 9.5, both male, 18–34) cut the male column's e from 508.9 to 412.4 (n = 585). Kish handles that correctly; the engine must not "help".

### C3. K10: effective-base suppression is invisible (challenge)

The test is skipped when e < 30 (good), but the low-base **flag** fires only on unweighted n < 50. A heavily weighted column with n = 120 and e = 25 gets no letters and no flag. The reader sees "no difference" where the truth is "not testable". DP-R15 and REP-R26 require a not-tested marker. Make sure it is per cell and distinct from "not significant". Also add an effective-base low-base flag (e < 50) so suppression is explained.

The thresholds 30/30/50 are expert judgment with no source (STAT gap 6). That is fine as a profile value. But the K10 row reads as if it were a standard, and the footnote must not imply one.

Edge cases the rulebook must pin (all exercised in studies A and B):
- the order of checks (zero base → unweighted → effective → p0 → zero variance), so the `reason` is deterministic;
- p0 ∈ {0,1} vs "both columns 0% or both 100%" (DP-R15). These are identical for pooled p0, but only if p0 is computed before rounding;
- **identical columns** (B: ch_app vs ch_app_dup). The S-form bracket is exactly 0 and z = 0/0. No research requirement covers it. My expected status is `not_tested / zero_variance`. An engine without a guard returns NaN, or ±inf through floating-point noise. That noise is a letter generator: a variance of 1e-17 with a difference of 1e-16 gives z = 30.

### C4. K4: overlap must be measured, not declared (accept with conditions)

The S-form is right, and it reduces to the independent test when S_ab = 0 (STAT-R07). So the safest implementation computes S_ab from the data for **every** pair and never trusts an `overlapping: false` declaration. Banners like "18–34" and "25–44", or "Users of X" and "Heavy users", overlap without being multi-response. My expected values use the measured S_ab throughout. An engine that branches on a declared group type will match on studies A and B but fail on real data. Add a test: declare a disjoint group whose columns overlap, and assert the S-form result.

Also:
- Mean and NPS tests on overlapping columns are `unsupported_method` (research_gaps). So an MR banner shows % letters but no mean letters in the same table. That needs a footnote, or readers will read "no mean difference".
- C6 (W-weighted p0 double-counts the overlap) is accepted by STAT. Note it: the p0 shown in an audit record is not "the % of people in A ∪ B".
- Subset columns (A ⊂ B, e.g. "Any brand" vs "Brand X") are the part-whole case and work with the S-form. Equality (C3) does not.

### C5. K17 / K18 / K19: base semantics have three silent-failure modes (challenge: risk, not formula)

1. **total vs asked.** The brief defines total as "everyone in filter incl. blanks" and asked as "filter", which reads as the same set. I defined total = whole universe (routing ignored) and asked = universe ∩ routing. In A03 and A04 the two differ by 243 respondents, and Q2's T2B is 44.8% vs 56.6%. The rulebook must define these with a worked example, or two careful implementers will differ by 12 points.
2. **Missing routing.** Under K17, a blank is `unknown_missing` unless the spec declares routing. If the planner misses the "ASK IF Q1 = 1-3" instruction, every routed-out respondent counts as an item non-respondent. The `asked` base becomes everyone, and the profiler raises no routing finding because there is no filter. Recommend: REVIEW when an item has more than 10% blanks and no filter.
3. **MR "selected none".** K19's answering base needs a member in state `valid`. Qualtrics exports by default leave "seen, not selected" blank (QDATA-09). In that case respondents who selected nothing drop out of the base, and **every MR % is inflated**. Recommend: a WARNING when no respondent in an MR answering base has all members = not-selected. Also make the data-source profile (QDATA-R23) mandatory for MR sets from CSV.
4. **DK in the test base (K18).** With `answering`, DK stays in the denominator, so a code row's letters partly reflect DK-rate differences between columns. That is defensible (the % shown is the % tested), but it must be a stated rule. Otherwise an implementer will test on the valid base and show % on the answering base.
5. **Zero weights in the unweighted base.** STAT-R02 says they are out of bases. DP-R10 says "weighted results". I excluded them everywhere: study A has unweighted Total 1,195, not 1,200. Pick one, in writing.
6. **Out-of-codeframe in % bases.** Neither QDATA-R13 nor DP-R21 says whether an OOC value is in the `asked`/`total` base. I modelled it only under `valid` (A12) and allowed refusal.

### C6. K7: the weighted variance formula is tabwright's own (mild challenge)

s² = [Σw(x−m)²/W]·e/(e−1) is marked expert_judgment. Q's Quantum formula and WinCross (unweighted SD/√e) differ. The research example E6 shows SE_Kish = 0.717 vs SE_linearisation = 0.601 (19% apart) at n = 8. At realistic n the difference is small. But no external tool will reproduce tabwright's weighted mean SEs or Welch p-values, so the "benchmark against SPSS/Q/WinCross" plan cannot validate weighted mean tests. Only the independent Python re-codings (`benchmarks/synthetic/reference.py`, `crosscheck.py`) check the arithmetic. Recommend: say in the methods sheet that the weighted mean-test variance is tabwright-specific, and add the WinCross variant early as a compat mode so at least one external comparison exists. Guard e ≤ 1 (e/(e−1) undefined or negative). My reference returns `sd = se = null` there.

### C7. K11: which columns get letters (accept with conditions)

REP-R10 says "visible tested columns only". A zero-base column (age_4) is visible but never tested. If it takes no letter, every later letter in the banner shifts (study A: G/H/I become F/G/H). I gave it a letter so letters are a function of the banner spec, not of the data. That keeps them stable wave on wave. Decide and test. Letter shifts caused by data are a classic tracker complaint.

### C8. K12: tests on non-probability samples (accept with conditions)

Running tests with the SRS disclosure matches industry practice and is honest if the text is explicit. Two conditions: the disclosure must sit on the same sheet as the letters, not only on the methods sheet. And METH-R02's string scan must also cover derived phrases ("± 3 points", "accurate to within"), not only "margin of error"/"MOE". See ADV-48.

## Mandatory rules with no executable check yet (from writing these benchmarks)

- Expression size limits (depth, node count, list length): PLUG-R15 has none (ADV-49/50).
- Spec references to codes not in the codeframe (banner, net, filter): no rule (ADV-03, ADV-05).
- A weight variable that is not a weight: passes QDATA-R21 (ADV-09).
- An NPS mapping that does not partition the valid codes (ADV-30), and NPS on an `answering` base (ADV-31).
- Output path traversal (ADV-19).
- Escaping of delimiters around echoed untrusted strings (PLUG-R19), and bidi/zero-width characters in labels and names.
- Profiling must be exhaustive, not fail-fast (study C `global_expectations`). No rule says so. Without it, a file with a duplicate ID hides every other finding.
- The family definition for BH when some pairs are not tested (C1).
- The check order and reason codes for not-tested pairs (C3).
- The zero-variance guard for identical or near-identical columns (C3).

## Ambiguities resolved in the expected values (so the harness knows what was assumed)

| # | ambiguity | resolution in benchmarks |
|---|---|---|
| A1 | weight 0 in the unweighted base | excluded (STAT-R02) |
| A2 | out-of-codeframe in bases | excluded from answering/valid; not allowed under total/asked in my studies; refusal acceptable (A12) |
| A3 | test base when the % base keeps DK | the % base (DK included) |
| A4 | are DK / blank rows tested | no |
| A5 | BH family when pairs are untested; nets | tested pairs only; a net row is its own family |
| A6 | letters for untestable columns | every non-Total column gets a letter, in banner order |
| A7 | overlap detection | measured S_ab for every pair; mean/NPS tests in a declared overlapping group → unsupported_method |
| A8 | MR column membership for partly blank respondents | member = 1 only |
