# G. Reporting

Generated from rulebook/rules; do not edit.

## RPT-ACC-001 Colour is optional and never the only marker
- class: recommended_practice; severity: INFO; engine enforces
- principle: Colour highlighting is optional and off by default; it is never the only carrier of meaning (letters, markers and legends carry it).
- do: Any colour cue duplicates a letter or marker.

## RPT-CELL-001 Table cells hold only engine values and declared labels
- class: mandatory_methodological; severity: BLOCKER; engine checks after the run; cannot be overridden
- principle: Table cells contain only engine-computed values and spec-declared labels. LLM-written commentary, if exported, goes to a separate sheet titled as interpretation and is never written into table ranges.
- do: Post-run scan: any text in a table range must be a declared label, base text, footnote or marker.

## RPT-DET-001 Identical inputs give a byte-identical workbook
- class: expert_judgment; severity: ERROR; engine checks after the run; cannot be overridden
- principle: Identical inputs and manifest produce a byte-identical .xlsx; document created date comes from the manifest, never the wall clock.
- do: Fix timestamps and ordering; rerun comparison in QA.

## RPT-FOOT-001 Footers are generated from the methods recorded in the Result
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Each table footer is generated from the Result's recorded methods: base and weight, filter, MR note, rounding note, significance method (test, levels, correction and family, effective base, overlap mode), columns tested, legends and notes.
- do: Template footers from Result fields only.

## RPT-LET-001 Significance letters: column letters continue across groups; higher column names the lower
- class: configurable_preference; severity: INFO; engine enforces
- principle: Each tested column gets a letter; letters continue across banner groups (AA after Z) and only visible tested columns get letters. The higher column shows the letter of the lower column it beats. One level by default (95%, uppercase); with two levels, uppercase marks the stricter level. Alpha must be in (0,1). The footer explains the scheme (ruling K11).
- do: Assign letters; derive marks from adjusted p and alpha; render in a separate row.

## RPT-LOW-001 Low bases carry a visible marker and legend
- class: configurable_preference; severity: WARNING; engine enforces
- principle: Columns whose unweighted (or effective) base is below profile thresholds carry a marker in the base row and a footer legend. Default flag below unweighted 50; thresholds are profile settings, never hard-coded (ruling K10).
- do: Mark base cells; add legend; colour never the only marker.

## RPT-METH-001 Method sheet carries the full disclosure; missing fields are never invented
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: The Method sheet always holds: sample design and source/supplier; fieldwork dates; unweighted completes; quota variables (or 'no quotas'); weighting method, variables and target sources, or 'Data are unweighted'; data-quality exclusions with counts; test type, confidence level and correction; effective-base use; low-base thresholds; plus project, population, coverage, mode/languages, weighting diagnostics, precision statement, data processing summary, limitations, not-tabulated list and version stamp. A missing core disclosure field (the first list) is an ERROR unless set to `not_disclosed` with a reason (REVIEW); any other missing Method field is a REVIEW. Nothing is invented.
- do: Fill from spec/manifest/Results; generate test descriptions from Results.

## RPT-METH-002 AI-use statement is generated automatically
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: The Method sheet carries an AI-use statement: an LLM assisted in drafting the tabulation spec, every number was computed by deterministic code, and the spec was approved by the named human from the manifest.
- do: Generate from manifest fields.

## RPT-MR-001 MR tables say 'Multiple answers allowed' and show a sum-of-% row
- class: configurable_preference; severity: INFO; engine enforces
- principle: Multi-response tables print 'Multiple answers allowed' and, by default, a sum-of-percentages row so readers see that columns exceed 100.
- do: Render note and sum row.
- exceptions: Profile turns sum row off.

## RPT-NAV-001 Contents sheet indexes every table with working links
- class: recommended_practice; severity: ERROR; engine checks after the run
- principle: The Contents sheet lists table number, question id, title, base, unweighted/weighted base, filter and a hyperlink to each table; every link resolves; each table links back to Contents.
- do: Build index from Results; internal hyperlinks; back link on each table.

## RPT-NET-001 Nets are visually distinct, above members by default
- class: client_convention; severity: INFO; engine enforces
- principle: Nets are visually distinct ('NET: ' prefix, bold) and placed above their members by default, with members indented by cell indent; position is configurable (ruling K21).
- do: Render per profile.

## RPT-NUM-001 Rounding: stored unrounded, text rounded half away from zero, never forced to 100
- class: configurable_preference; severity: INFO; engine enforces
- principle: Percentages are stored unrounded in Excel and shown with a display format. Text renderings round half away from zero per cell (0.125 -> 13%, 0.005 -> 1% at 0 dp) to the profile's decimals. Columns are never forced to sum to 100; single-response columns that do not sum to 100 after rounding get the standard rounding footnote.
- do: Excel: unrounded + format. Text: Decimal ROUND_HALF_UP. Footnote when rounded sum != 100.

## RPT-ORDER-001 Tables appear in spec order with stable numbers
- class: recommended_practice; severity: WARNING; engine enforces
- principle: Tables are output in spec order (default questionnaire order) with stable table numbers that do not change between reruns of the same spec.
- do: Number from the spec; never re-sort by content.

## RPT-PROF-001 Reporting profiles are schema-validated
- class: expert_judgment; severity: ERROR; engine enforces; cannot be overridden
- principle: Reporting profiles are validated against a schema; unknown keys are an ERROR; `extends` deep-merges parent keys.
- do: Resolve extends chain, deep-merge, validate.

## RPT-REND-001 The renderer does no arithmetic on survey values
- class: expert_judgment; severity: BLOCKER; engine enforces; cannot be overridden
- principle: The renderer reads only Result objects plus a reporting profile. It performs no arithmetic on survey values; changing the reporting profile never changes a stored number, base or significance flag.
- do: Render from Results; property test: two profiles -> identical numeric content.

## RPT-SDC-001 Optional small-cell suppression keeps bases visible
- class: expert_judgment; severity: INFO; engine enforces
- principle: When suppress_threshold > 0, percentages and letters in cells whose base is below it are replaced by the suppression symbol; bases stay; the footer states the rule. Default 0 (off).
- do: Suppress at render; record suppressed cell count.

## RPT-SHEET-001 Sheet names are valid, unique and deterministic
- class: expert_judgment; severity: ERROR; engine enforces; cannot be overridden
- principle: Sheet names are unique, at most 31 characters, contain none of []:*?/\ and are derived deterministically from the spec.
- do: Generate names; on collision append a deterministic suffix; validate.

## RPT-TEXT-001 Question text and labels are copied byte-for-byte from metadata
- class: mandatory_data_integrity; severity: ERROR; engine enforces; cannot be overridden
- principle: Question text and value labels are copied byte-for-byte from metadata; any edited label is recorded with its original in the Notes sheet and manifest.
- do: Render metadata strings; overrides logged with original.

## RPT-TITLE-001 Every table shows question text and a base description
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Title block order: table number, question id, title, verbatim question text (or a declared paraphrase flagged as such), base description in words (who was asked plus filter), filter, and weight name or 'Unweighted'. Each Result has non-empty question_text and base_label and the rendered sheet contains them.
- do: Render in the stated order.

## RPT-VER-001 Version stamp on Contents, Method and every table
- class: expert_judgment; severity: ERROR; engine enforces; cannot be overridden
- principle: A version stamp (tabwright version, rulebook version, profile, run id, spec sha256) appears on Contents, Method and under every table.
- do: Render stamp from manifest.

## RPT-WGT-001 Weighted runs include a Weighting sheet and diagnostics
- class: recommended_practice; severity: WARNING; engine enforces
- principle: When data are weighted, a Weighting sheet compares weighted and unweighted profiles and the Method sheet prints weight min, max, mean, SD and Kish efficiency.
- do: Render sheet from diagnostics Results.

## RPT-XLS-001 Numbers are written as Excel numbers; markers in separate cells
- class: expert_judgment; severity: ERROR; engine checks after the run; cannot be overridden
- principle: Counts, percentages, bases and statistics are written as Excel numbers (percentages stored unrounded with a display format); letters and markers go in separate cells.
- do: Write numbers with formats such as 0%;-0%;"-".

## RPT-XLS-002 Text cells are written as strings: no formula injection
- class: expert_judgment; severity: BLOCKER; engine checks after the run; cannot be overridden
- principle: All text cells are written as strings; a label beginning with =, +, -, @, tab or CR appears verbatim, and no cell contains a formula the engine did not create.
- do: Use explicit string writes; disable string-to-formula conversion; only engine-created hyperlinks are formulas.
