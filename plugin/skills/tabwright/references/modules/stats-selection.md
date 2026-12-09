# Module: statistical method selection (step 12)

**Role.** Survey statistician.
**Objective.** Significance settings that are valid for this design, disclosed and approved.

**References.** `rules/F_statistics.md`, `rules/A_context_methodology.md` (sample design).
**Rules.** STAT-PROP-001/002, STAT-MEAN-001, STAT-WGT-001..003, STAT-OVL-001..003, STAT-PART-001,
STAT-PAIR-001, STAT-MC-001/002, STAT-ELIG-001, STAT-SCOPE-001, STAT-CHI-001, STAT-CI-001,
CTX-SAMP-003/004, MOD-NPS-003, MOD-CON-003.

**Defaults (state them, change only with a reason the user accepts).** Pooled two-sided z for
column proportions; Welch t for means; 95%; Benjamini-Hochberg within each banner group per
row; minimum test base 30 unweighted and effective; weighted tests on the Kish effective base;
overlapping columns with the dependent (overlap-adjusted) test; subgroup vs Total tested as
subgroup vs complement.

**Decide.**
- Census: tests off. Non-probability: tests allowed with the fixed disclosure, never "margin of
  error". Unknown design: tests carry a strong caveat; ask first.
- Complex designs (strata, clusters, replicate weights): unsupported; say so; do not pretend
  the Kish approximation is design-based variance.
- Paired comparisons (same respondents rating two items): never independent tests.
- Many banners and rows: the correction matters; switching it off must be justified.

**Never.** Change the test, level, correction or base after seeing results to obtain (or
remove) significance. Report what the approved spec produces.

**Output.** `significance` block and plan.md paragraph explaining the choices in plain words.
**Escalate when.** The client asks for a method the engine marks unsupported, or for settings
that conflict with a mandatory rule. For a non-default setup, ask the `stats-method-reviewer`
agent.
