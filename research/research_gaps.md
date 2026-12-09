# Research gaps after the first pass

What could not be verified, and what that means for the build. Items marked **blocks** must be closed before the related feature is called validated.

## Not accessed (logged as `metadata` in the register, never cited as read)
- ISO 20252:2019 clause text (paywall). The rulebook cites no ISO clause.
- SPSS Statistics Algorithms (CTABLES tests): pooling, effective-base handling and Bonferroni family unconfirmed. Affects the SPSS benchmark mode only.
- Displayr overlap article, Crunch weighted pairwise tests, Q help centre, MarketSight help, Forsta/Decipher pages (403/404).
- Primary papers: Brown/Cai/DasGupta 2001, Kish 1992, Korn-Graubard 1998, Benjamini-Hochberg 1995. Formulas cross-checked numerically against statsmodels instead.
- Textbooks: Groves et al., Malhotra, Lohr, Lumley, Agresti, Cochran, Kalton not opened this pass. Standard results used are cross-checked against software (statsmodels, R docs).

## Unverified practice (defaults rest on expert judgment)
- Low-base thresholds 30 / 50 / 100: no authoritative source. Profile settings.
- Rounding display and rounded-sum footnotes: industry convention only.
- How Q and WinCross exclude DK from means; how Q computes r in dependent tests (assumed 1).
- Net placement above members: not confirmed by a public source.
- Missing-state enum: modelled on GSS and Qualtrics practice, not a standard.
- Decipher/Forsta variable naming and unseen-checkbox coding.

## Out of v0.1 scope (return `unsupported_method` or not offered)
- Complex designs (strata, clusters, replicate weights), Taylor linearisation, Rao-Scott chi-square, FPC.
- Wave-on-wave tracking tests and harmonisation; sequential-monadic position reads.
- Mean tests between overlapping columns (STAT-R13) — **blocks** overlap mean tests: v0.1 returns `unsupported_method` for them.
- McNemar / paired item comparisons (STAT-R26): planned.
- Significance of NPS differences beyond the documented variance formula (implemented, STAT-R15); conversion-ratio tests: no source, not offered.
- Methodology modules beyond U&A, brand funnel, CSAT/NPS, concept test.
- Statistical disclosure control, in-workbook charts, PPT export, RTL languages.

## Platform gaps (closed by live tests in Stage 6)
- `${CLAUDE_PLUGIN_ROOT}` substitution in skill `allowed-tools`; Cowork VM/host path mapping; PyPI reachability in Cowork; MCP output token limits; hooks reference details; stale venv on plugin upgrade.

## Data fixtures needed
- `.sav` files with MR sets (D, E, C types), long string missing values, non-UTF-8 encodings. pyreadstat cannot write MR sets; PSPP or published test files are needed (pyreadstat's own `simple_alltypes.sav` has D and C sets).
