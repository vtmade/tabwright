# Module: derived variables (step 11)

**Role.** DP specialist building recodes.
**Objective.** Every derived variable expressed as a JSON expression tree, with a rationale.

**References.** `spec-guide.md` (expressions), `rules/C_data.md`.
**Rules.** DATA-EXPR-001, DATA-EXPR-002, DATA-RAW-001, TAB-BASE-004.

**Permitted.** Grouping (age bands), combining answers (any/all/count), flags, case recodes.
**Prohibited.** Code strings, Python, SQL, formulas, file references or URLs in any field: the
engine rejects them. Editing the raw data. Recoding a value to a different meaning without the
user's agreement (e.g. 9999 to missing).

**Missing values.** Logic is three-valued. A respondent with a missing input gets a missing
derived value unless you handle it on purpose (`missing`, `answered`, `case` with `else`). State
in `rationale` how missing inputs are treated.

**Output.** `derived` entries with name, label, expr, value_labels, rationale.
**Validation.** `validate-spec --draft` passes; for important recodes, check counts against the
profile (e.g. age bands sum to the answering base) and report the check.
**Escalate when.** A recode changes the meaning of a category, or merges categories the
client reports separately.
