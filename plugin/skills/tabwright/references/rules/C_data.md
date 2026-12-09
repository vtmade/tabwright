# C. Data intelligence

Generated from rulebook/rules; do not edit.

## DATA-CB-001 CSV and Excel inputs need a codebook
- class: mandatory_data_integrity; severity: BLOCKER; engine enforces; cannot be overridden
- principle: CSV and Excel inputs require a codebook giving the metadata a .sav holds: variable labels, value labels, missing codes with states, MR sets and question types. Without it, ingest fails. Nothing is inferred into tables silently.
- do: Refuse to tabulate a flat file without a codebook; profiling may still run in inspect mode.

## DATA-CODE-001 Values outside the codeframe are flagged and not silently tabulated
- class: mandatory_data_integrity; severity: WARNING; engine enforces; cannot be overridden
- principle: Profiling reports values that are neither in the codeframe/value labels nor in the missing spec. numeric and open_text types are exempt. Such values are never silently tabulated as categories.
- do: List out-of-codeframe values with counts; give them state out_of_codeframe.
- exceptions: numeric and open_text variables

## DATA-CODE-002 Value-label keys are normalised before matching
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: Integral floats become ints and string codes are compared after stripping trailing spaces (SPSS pads strings), so {1.0: 'Yes'} matches data value 1.
- do: Normalise keys and values with one function used everywhere.

## DATA-CODE-003 Computation runs on codes; labels are attached only at render
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: Computation never uses label-formatted frames (apply_value_formats=True). Labels are attached only when results are rendered.
- do: Reader loads codes; the renderer maps codes to labels.

## DATA-EXPR-001 No executable code in specs: filters are JSON expression trees
- class: expert_judgment; severity: BLOCKER; engine enforces; cannot be overridden
- principle: Filters, bases and derived variables are closed JSON expression trees. The engine rejects any spec containing code-like constructs: code strings, unknown node types, file includes or URLs. No eval/exec exists anywhere.
- do: Parse against the closed grammar with depth and node limits; unknown variables and node types are validation errors.

## DATA-EXPR-002 Filter logic is three-valued; unknown rows are excluded and counted
- class: mandatory_data_integrity; severity: REVIEW; engine enforces; cannot be overridden
- principle: Comparisons involving missing values are unknown, not false; NOT unknown is unknown. When a filter is applied, unknown rows are excluded and their count is reported (universe: REVIEW; banner column: INFO).
- do: Evaluate with Kleene logic; return mask plus true/false/unknown counts; log them.
- exceptions: Explicit `missing`/`answered` operators let a spec choose how to treat missing.

## DATA-ID-001 Respondent IDs are unique and complete
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: The ID variable (role: id) is unique and never missing.
- do: Report duplicate IDs and missing IDs with counts and examples.

## DATA-INSP-001 Inspect reads metadata before data
- class: recommended_practice; severity: INFO; engine enforces
- principle: The inspect command reads metadata first (metadataonly) and reports encoding, row/column counts, MR sets, missing specs and label coverage before any data is loaded.
- do: Metadata-only read; summary report.

## DATA-MISS-001 Declared missing codes are kept as codes on load
- class: mandatory_data_integrity; severity: BLOCKER; engine enforces; cannot be overridden
- principle: The .sav reader always uses user_missing=True so declared missing codes (e.g. 98/99, -99..-90) stay as codes, and turns missing_ranges into a typed missing spec per variable (discrete list and/or one range). Specs beyond SPSS limits (more than 3 discrete, or a range plus more than one discrete; string missing over 8 bytes) are flagged.
- do: Load with user_missing=True; build typed missing spec; flag out-of-limit specs as WARNING.

## DATA-MISS-002 Every cell gets exactly one missing state from a closed enum
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: Every cell of every analysis variable gets one state from {valid, not_asked, no_answer, dont_know, refused, not_applicable_option, blank_string, out_of_codeframe, unknown_missing}, taken from the study's missing_map, never guessed from code meanings. Empty strings get blank_string, never silent system-missing. Blank means unknown_missing unless routing makes it not_asked (ruling K17).
- do: Assign states; per variable, state counts must sum to N.

## DATA-MISS-003 Undeclared sentinel values are flagged, never recoded
- class: recommended_practice; severity: REVIEW; engine enforces
- principle: Unlabelled numeric values equal to common sentinels (-99, -9, -1 when the variable is otherwise non-negative, 98, 99, 999, 9999) in a variable with no missing spec raise REVIEW with counts. They are never recoded automatically.
- do: Count sentinel occurrences; report; leave data untouched.

## DATA-RAW-001 Raw data files are never modified
- class: expert_judgment; severity: BLOCKER; engine enforces; cannot be overridden
- principle: Raw input files are opened read-only and never written, renamed or overwritten. All changes happen in memory or in derived outputs, with a log.
- do: Open files read-only; hash before load and after the run; outputs written only to the project output folder.

## DATA-SRC-001 Vendor export conventions live in data-source profiles
- class: configurable_preference; severity: INFO; engine enforces
- principle: Vendor conventions (e.g. qualtrics: blank = unknown_missing unless the -99 option was used; -99 = no_answer; 0 in split multi columns = not selected) live in data-source profiles, not code. The profile used is written to the run manifest.
- do: Apply the declared profile to the missing_map; record its id and version.
- exceptions: Default profile `generic` when the source is unknown, which maps blanks to unknown_missing.

## DATA-TYPE-001 Empty variables are reported
- class: expert_judgment; severity: INFO; engine enforces
- principle: A variable with no non-blank value for any respondent is reported in profiling.
- do: Emit INFO per empty variable; a table on an empty variable carries a note.

## DATA-WGT-001 Weights must be valid; invalid weights are excluded and counted
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: The weight variable is numeric. Negative weights are an ERROR. Respondents with zero or missing weights are excluded from all weighted results (bases, effective base, tests) and counted in profiling; zero weights give a WARNING. Weights are never rounded.
- do: Validate; drop w<=0 or missing from weighted results; log exclusion counts.

## DATA-WGT-002 Weighting diagnostics are reported overall and per banner column
- class: recommended_practice; severity: INFO; engine enforces
- principle: Weighting diagnostics report n, sum of weights, Kish effective base e, deff_w = 1 + CV^2, efficiency e/n, min/max weight and max/min ratio, overall and per banner column.
- do: Compute diagnostics with python only; write to profile output and the Weighting sheet.
