# I. Methodology modules

Generated from rulebook/rules; do not edit.

## MOD-ADT-001 Ad testing: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Ad testing has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-BRD-001 Unaided and aided awareness are tabulated as distinct measures
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Unaided awareness (coded open-end; first mention and total unaided) and aided awareness (multi-response list) are separate measures; total awareness = unaided OR aided is a net computed from the union. Conventions are not sourced.
- do: Plan tables per measure; total awareness as a union net.

## MOD-CJT-001 Conjoint analysis: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Conjoint analysis has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-CON-001 Concept tests declare design, exposure and position variables
- class: recommended_practice; severity: ERROR; engine enforces
- principle: A concept-test spec declares design (monadic | sequential_monadic | comparative), the concept-exposure variable and, for sequential designs, the position variable. A sequential design without a position variable is an ERROR.
- do: Validate declarations.

## MOD-CON-002 Sequential monadic: all-position, first-position and rotation tables
- class: configurable_preference; severity: WARNING; engine enforces
- principle: For sequential_monadic, produce (a) all-position tables, (b) first-position tables, (c) a concept x position count table with a rotation-balance flag: WARNING if any concept's first-position share deviates from 1/k by more than the tolerance (default 5 points). The profile chooses the headline read (ruling K15).
- do: Generate the three outputs; compute balance.

## MOD-CON-003 Within-respondent concept comparisons never use independent tests
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: Comparisons between concepts measured on the same respondents (sequential monadic all-position reads) never use independent-sample column tests; they use the validated dependent/overlap path or return unsupported_method. The independent z-test is refused for fully overlapping columns.
- do: Route via BAN-OVL-001; refuse independent tests.

## MOD-CON-004 Monadic cells are checked for matching on key variables
- class: expert_judgment; severity: WARNING; engine enforces
- principle: For monadic designs, the profiler compares cells on declared matching variables and warns when compositions differ beyond a configurable threshold.
- do: Compare cell distributions; WARNING above threshold.

## MOD-CSAT-001 CSAT box conventions come from the client profile with explicit codes
- class: client_convention; severity: REVIEW; YOU apply this when planning
- principle: CSAT is reported as top-box and/or top-2-box, bottom-2-box and mean on a declared 5- or 7-point scale. Which boxes are shown is a client/agency profile choice; codes are explicit and scale direction and non-substantive codes are declared (QST-SCALE-001).
- do: Use profile box definitions; REVIEW if none declared for a CSAT table.

## MOD-EMP-001 Employee research: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Employee research has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-FUN-001 Brand funnel must declare stage base and nesting, with no defaults
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: A funnel spec declares `stage_base: total | previous_stage` and `nested: true | false`; there are no defaults. Stage % uses the declared base. The conversion ratio is always weighted count(stage k) / weighted count(stage k-1), with the stage k-1 base printed beside it (ruling K14).
- do: Validate declarations; compute stage % and conversions.

## MOD-FUN-002 Funnel nesting diagnostic is always reported
- class: mandatory_methodological; severity: INFO; engine enforces; cannot be overridden
- principle: For every funnel, report per brand and stage the number of respondents at stage k who are not at stage k-1. If nested: true, those respondents are excluded from stage k and the count is footnoted. If nested: false and the count > 0, an INFO note is shown.
- do: Compute leak counts; apply nesting if declared; footnote.

## MOD-FUN-003 Low-base checks on conversion ratios use the previous-stage base
- class: mandatory_methodological; severity: WARNING; engine enforces; cannot be overridden
- principle: Low-base flags and test eligibility for conversion ratios use the stage k-1 (denominator) base, not the total base.
- do: Apply RPT-LOW-001 / STAT-ELIG-001 thresholds to the k-1 base.

## MOD-MKT-001 Multi-country studies: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Multi-country studies has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-MXD-001 MaxDiff: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: MaxDiff has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-NPS-001 NPS is computed from a 0-10 item with passives in the base
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: NPS = 100 x (sum w over 9-10 - sum w over 0-6) / sum w over valid 0-10. Passives (7-8) stay in the denominator; declared non-substantive codes are excluded. Display is a signed number from -100 to +100, no % sign, decimals configurable (default 0); the NPS base is printed (ruling K16).
- do: Compute in Python; hand-calculated synthetic test.

## MOD-NPS-002 NPS item must have valid codes 0..10 or an explicit mapping
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: The NPS item's valid codes must be exactly 0..10, or the spec gives an explicit nps_mapping. Promoter/passive/detractor nets use Bain cutoffs unless the client profile overrides them; any override is printed in the footnote.
- do: Validate codes; generate nets; footnote overrides.

## MOD-NPS-003 NPS difference test uses the multinomial variance
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: NPS SE = sqrt([pP + pD - (pP - pD)^2] / n), with e when weighted; two-group difference tests use it. E8: SE = 7.810250 points; two-group z = 1.348400.
- do: Compute SE and z; store inputs.

## MOD-PRC-001 Pricing research (Van Westendorp, Gabor-Granger): module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Pricing research (Van Westendorp, Gabor-Granger) has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-SEG-001 Segmentation: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Segmentation has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-SHOP-001 Shopper research: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Shopper research has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-TRK-001 Tracking studies: module not researched
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: Tracking studies has no researched tabulation rules in Rulebook v1 (not researched). Requests in this methodology are flagged for researcher review; any method on the unsupported list returns unsupported_method.
- do: Raise REVIEW 'methodology not researched'; apply only general rules (A-H).

## MOD-UA-001 Usage and attitude studies: declared user filters and MR bases
- class: expert_judgment; severity: REVIEW; YOU apply this when planning
- principle: U&A tables use explicit 'among users of X' filters, usage nets ('any usage', 'weekly+') defined by explicit codes, brand-used lists as MR sets with respondent base (response base labelled separately), attitude batteries as grids with declared top-2/bottom-2 nets and means, and classification banners (user type, heavy/medium/light) defined by expression trees.
- do: Spec planner applies these patterns; engine rules TAB-MR-001, TAB-NET-001, QST-SCALE-001 enforce them.
