# A. Research context and methodology

Generated from rulebook/rules; do not edit.

## CTX-APPR-001 A named human approves the spec before run
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: `run` refuses a spec whose hash has no approval record (approver name, user-turn reference, spec hash). Material changes derived from documents (filters, bases, weights, exclusions, nets) invalidate the approval.
- do: Compute spec hash; compare with the approval record; block if missing or mismatched. Approver name goes to the AI-use statement.
- exceptions: Spec authored by a human with origin=`human` still records the approver; no block if present.

## CTX-OBJ-001 Tables and banner groups trace to study objectives
- class: recommended_practice; severity: REVIEW; engine enforces
- principle: The spec may declare objectives[] with IDs; tables and banner groups reference them. QA reports objectives without a linked table (REVIEW) and banner groups without an objective (INFO).
- do: Cross-reference IDs; unknown objective IDs are a spec ERROR; coverage gaps reported.
- exceptions: Specs without objectives (rule inactive).

## CTX-OBJ-002 Test families declared exploratory or confirmatory
- class: recommended_practice; severity: INFO; engine enforces
- principle: Each test family is `exploratory` (default) or `confirmatory`. Confirmatory comparisons are listed in the spec, and the spec hash in the manifest must predate the run output. Exploratory tables carry the footnote 'exploratory: multiple comparisons, see correction'.
- do: Default all families exploratory; confirmatory families tested only on the listed comparisons; footnotes set accordingly.

## CTX-SAMP-001 Sample design must be declared, with no default
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: The spec carries `sample.design` in {probability, non_probability, mixed, census, unknown}. There is no default; a missing value blocks the run.
- do: Validation fails when `sample.design` is absent or outside the enum. The value is written to the run manifest and Method sheet. `unknown` is accepted but treated as non-probability for all wording rules.

## CTX-SAMP-002 No margin-of-error wording for non-probability samples
- class: mandatory_methodological; severity: ERROR; engine checks after the run; cannot be overridden
- principle: When sample.design is not `probability`, no rendered output contains 'margin of error', 'margin of sampling error' or 'MOE'; the non-probability precision statement is printed instead.
- do: Renderers never emit MOE wording for non-probability designs. A post-run scan of every text cell, footnote and message checks the banned strings (case-insensitive, word-bounded). A client override must be recorded in the manifest and is reported.
- exceptions: Recorded client override (manifest `overrides`), which itself is printed on the Method sheet.

## CTX-SAMP-003 Significance tests on non-probability samples carry a fixed disclosure
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Tests on non-probability (or mixed/unknown) samples run by default, but the Method sheet states that tests assume simple random sampling and indicate differences beyond SRS chance variation, not population sampling error; every footnote that shows letters points to it. Profile switch `nonprob_tests: suppress` removes letters and intervals and prints 'measures of precision are not provided'.
- do: run_with_disclosure (default): tests run, disclosure text on Method sheet, footnote reference on every tested table. suppress: no letters, no intervals, AAPOR statement printed.
- exceptions: Probability samples.; Census (see CTX-SAMP-004).

## CTX-SAMP-004 Census data: significance tests off by default
- class: recommended_practice; severity: WARNING; engine enforces
- principle: When sample.design is `census`, significance tests and intervals are off unless the spec explicitly turns them on with a reason.
- do: Tests disabled; footnote states the data are a census. If the spec forces tests, a WARNING is raised and the reason printed.
- exceptions: Spec sets tests.enabled=true with `reason` (e.g. treating the census as a draw from a process).

## CTX-SAMP-005 Non-probability studies report participation rate, not response rate
- class: recommended_practice; severity: WARNING; engine enforces
- principle: For sample.design other than probability, disclosure uses 'participation rate'; a spec field `response_rate` raises a WARNING and is relabelled in output.
- do: Validation warns on `response_rate` for non-probability designs; renderer prints 'Participation rate'.

## CTX-SAMP-006 Representativeness labels need disclosed quota or weighting parameters
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Labels such as 'nationally representative' or 'Nat Rep' appear only when the spec supplies the quota and/or weighting target parameters and their source.
- do: Validation scans spec labels for representativeness patterns; without targets+source it raises ERROR and the label is not rendered.

## CTX-SAMP-007 Quota and weighting-target variables: tests of their marginals need review
- class: recommended_practice; severity: REVIEW; engine enforces
- principle: Variables declared as quota or weighting targets are flagged in metadata. A significance test of such a variable's marginal distribution against total raises REVIEW, because its distribution is fixed by design. Using it as a banner is fine.
- do: Flag the variable; raise REVIEW on tables whose row variable is a target and where tests are on.
- exceptions: Banner use of the variable.

## CTX-SCOPE-001 Out-of-scope methods return unsupported_method, never an approximation
- class: expert_judgment; severity: ERROR; engine enforces; cannot be overridden
- principle: Requests for wave-on-wave tests, Van Westendorp or Gabor-Granger, segmentation creation, conjoint or MaxDiff return status `unsupported_method` naming the method. Nothing is approximated.
- do: Validation marks the element unsupported; run produces no numbers for it and lists it on the Method sheet under 'not tabulated'.

## SPEC-001 Spec must be schema-valid before anything runs
- class: expert_judgment; severity: BLOCKER; engine enforces; cannot be overridden
- principle: A tabulation spec that does not validate against the spec schema (unknown keys, wrong types, missing required fields) is rejected; nothing is profiled into tables or computed from it.
- do: Validate the spec with the pydantic models in strict mode (extra keys forbidden). Return all errors with spec paths. Any error blocks the run.
