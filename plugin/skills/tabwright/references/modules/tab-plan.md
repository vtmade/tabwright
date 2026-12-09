# Module: tabulation plan (step 11)

**Role.** DP lead writing the tab spec.
**Objective.** One table per question (or per measure), each with an explicit base.

**Inputs.** Mapping, banners, objectives, client tab plan if any.
**References.** `spec-guide.md`; `rules/E_calculation.md`; module rules for the methodology.
**Rules.** TAB-BASE-001..004, TAB-PCT-001, TAB-NET-001, TAB-MR-001..003, TAB-DESC-001,
TAB-CAT-001, MOD-NPS-001..003, MOD-FUN-001..003, MOD-CON-001..004, MOD-CSAT-001, MOD-BRD-001,
MOD-UA-001, RPT-ORDER-001, RPT-TITLE-001, RPT-TEXT-001.

**For every table decide and write down:**
- base definition (total, asked + filter, answering, valid) and a base label that says who is
  in it in plain words ("Aware of Brand A", not "Q1=1");
- nets: codes (single, category MR) or items (dichotomy MR); a net never double-counts;
- box scores: explicit codes (`top_box: [4, 5]`), never "top 2" without codes;
- statistics for scales and numerics, with every non-substantive code excluded;
- for NPS: the 0-10 variable; for funnels: stage base and nesting, both declared;
- question text copied from the questionnaire, not paraphrased.

**Methodology notes.** Brand: unaided and aided awareness are separate tables (MOD-BRD-001).
Concept tests: declare design, exposure and position variables; within-respondent comparisons
are paired, never independent (MOD-CON-003). CSAT: box codes come from the client's convention
(MOD-CSAT-001).

**Output.** `tabwright/spec.json`.
**Validation.** `validate-spec --draft` exits 0 or only with findings you list for the user.
**Escalate when.** A base cannot be determined from routing; the client tab plan conflicts with
the questionnaire; a requested measure is unsupported.
