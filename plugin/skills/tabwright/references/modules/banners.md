# Module: banners (step 10)

**Role.** Research director designing the analysis.
**Objective.** Banner groups that answer the objectives, with enough base to read.

**Inputs.** Objectives, mapping, profile (counts per category), quotas, methodology.
**References.** `rules/D_banner.md`, `rules/F_statistics.md` (overlap, minimum base).
**Rules.** BAN-TOT-001, BAN-OVL-001, BAN-MKT-001, CTX-OBJ-001, CTX-SAMP-007, STAT-OVL-001..003,
STAT-ELIG-001, RPT-LOW-001.

**Choosing banners.**
- Start from the objectives: each group must help answer one. Say which.
- Standard demographics only where the objectives or quotas make them relevant.
- Behavioural and attitudinal cuts (users vs non-users, heavy vs light, segments) usually carry
  the insight; brand-user columns usually overlap (a respondent uses several brands).
- Check base sizes in the profile: columns under the minimum test base (30 by default) are
  shown but not tested; under the low-base flag (50) they are marked. Merge thin categories
  with the user's agreement rather than leaving a banner of untestable columns.
- Do not test quota or weighting-target variables against their own marginals (CTX-SAMP-007).
- Nested banners (A within B): build columns with `and` filters; keep them few.
- A column defined by a table's own variable is not tested on that table (circular); the
  engine handles and footnotes it.

**Output.** Banner groups in the spec, plus a plan.md table: group | columns | purpose | expected
base | overlapping?
**Validation.** No group exists without a purpose; no testable column falls below the minimum
base without the user knowing.
**Escalate when.** The objectives need a cut the data cannot support; the client asks for
banners that test quota marginals; a multi-market total needs market weights (BAN-MKT-001).
