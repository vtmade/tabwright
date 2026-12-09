# B. Questionnaire intelligence

Generated from rulebook/rules; do not edit.

## QST-CSUM-001 Constant-sum and ranking answers are internally consistent
- class: expert_judgment; severity: WARNING; engine enforces
- principle: constant_sum rows are checked against the declared total (tolerance default 0 for integers); off-total respondents are reported. ranking checks that no rank repeats within a respondent and that ranks are within 1..k.
- do: Report counts and example IDs of violations.

## QST-GRID-001 Grid rows share one codeframe and scale direction
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: All rows of a grid_single share one codeframe and direction. A mismatch is an ERROR unless the row is declared `reversed: true`, in which case it is recoded in a logged transform before nets, means or top-box.
- do: Compare codeframes; apply declared reversals as logged recodes.

## QST-MAP-001 Questionnaire-to-data mapping errors are detected with fixed severities
- class: recommended_practice; severity: ERROR; engine enforces
- principle: Each questionnaire-to-data check (12 items in questionnaire_data_review 2.6) maps to a profiling rule with a fixed severity and a fixture that triggers it. This rule covers the items not owned elsewhere: questionnaire variable with no data column (ERROR); data column not in questionnaire/codebook, excluding declared admin fields (WARNING); codeframe code never observed (INFO).
- do: Emit findings per item; the other items are owned by DATA-CODE-001 (2), QST-ROUTE-001 (4), QST-MR-002 (5), QST-MR-005 (6), TAB-MR-003 (7), QST-GRID-001 (8), QST-CSUM-001 (9), DATA-MISS-003 (10), DATA-ID-001/DATA-WGT-001 (11), QST-MR-001 (12).

## QST-MAP-002 Codes named in the spec exist in the variable's codeframe
- class: expert_judgment; severity: ERROR; engine enforces; cannot be overridden
- principle: Every literal code the spec uses against a nominal variable (banner and base filters, explicit rows, nets, top/bottom boxes) must be a labelled or declared-missing code of that variable. A code that is not in the codeframe is either a typo or an invented category, and it silently produces an empty or wrong column, row or net.
- do: Validation emits one ERROR per (place, variable, code) not in the codeframe, naming all three; the run is refused until the spec is corrected.
- exceptions: ordinal and scale variables with partial labels (checked at run time); variables without value labels (no codeframe to check against)

## QST-MR-001 Multiple-response sets import and resolve to data columns
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: SPSS MR sets are imported as `multi` questions: D/E -> dichotomy with counted_value, C -> category layout; `$` prefix restored for display. Every member must resolve to a data column (case-insensitive, short or long names). Unresolved members, or sets with fewer than 2 members used in a table, give an ERROR.
- do: Accept sets on read; error when a set used in a table has unresolved members or <2 members.
- exceptions: A 0/1-member set is accepted on read if never tabulated.

## QST-MR-002 Category-layout MR sets are homogeneous
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: All members of a category-layout MR set have the same value labels and missing specification; a mismatch is an ERROR naming the members.
- do: Compare label maps and missing specs across members.

## QST-MR-003 Inferred MR sets and grids are suggestions until confirmed
- class: mandatory_data_integrity; severity: ERROR; ask the researcher; cannot be overridden
- principle: MR sets and grids may be suggested from naming patterns (Q5r1, Q5_1, Q7r2c3, shared label stems) with `source: inferred`, but are never used in a table until the spec confirms them.
- do: Suggestions are listed in the profile; a table using an unconfirmed structure fails validation.

## QST-MR-004 Packed multi-response columns are expanded in a logged transform
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: Bitstring and delimited multi-response columns are converted to dichotomy columns in a logged transform with before/after counts per option; tables are never built from the packed form.
- do: Expand, log counts per option, then tabulate the dichotomies.

## QST-MR-005 Unexpected values in dichotomy members are reported
- class: recommended_practice; severity: WARNING; engine enforces
- principle: In dichotomy members, values other than the counted value, the declared not-selected value(s) and missing raise a WARNING with counts.
- do: Count values outside the allowed set per member and report.

## QST-ROUTE-001 Routing is checked against the data
- class: recommended_practice; severity: ERROR; engine enforces
- principle: For each question with a base filter, profiling reports (a) respondents outside the filter with a non-missing answer (ERROR) and (b) respondents inside the filter in state not_asked/unknown_missing (WARNING, item non-response), with counts and example IDs.
- do: Evaluate filter with three-valued logic; cross with answer states.
- exceptions: Respondents whose filter evaluates unknown are counted separately (DATA-EXPR-002).

## QST-SCALE-001 Rating scales declare direction, non-substantive codes and explicit box codes
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: Top-k box nets, mean, median, SD and SE on a rating scale need a declared scale direction and a declared list of non-substantive codes. A value label that matches DK/NA/refused patterns but is not declared blocks the run. Box nets list explicit codes; they are never inferred.
- do: Check declarations; scan labels for /don.?t know|not sure|refused|n\/?a|prefer not/i; block undeclared matches.

## QST-TYPE-001 Question type comes from the spec taxonomy, not SPSS measurement level
- class: recommended_practice; severity: INFO; engine enforces
- principle: The question type (single, multi, grid_single, numeric, ...) is taken from the spec/taxonomy. SPSS `variable_measure` is a hint only; a mismatch gives INFO.
- do: Use spec type; report mismatches with the file measure as INFO.

## QST-TYPE-002 Untabulated question types return unsupported_method
- class: expert_judgment; severity: ERROR; engine enforces; cannot be overridden
- principle: open_text, date, time, ranking-specific statistics and the `long` grid layout can be profiled but any table request returns `unsupported_method`; they are never approximated as single-response.
- do: Return unsupported_method for the table; profiling still works.
