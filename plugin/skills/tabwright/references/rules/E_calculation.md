# E. Calculation and tabulation

Generated from rulebook/rules; do not edit.

## TAB-BASE-001 Each table declares one explicit base definition
- class: mandatory_methodological; severity: BLOCKER; engine enforces; cannot be overridden
- principle: Each table carries one base definition from {total, asked, answering, valid}; the footnote prints it. A spec without one fails validation. `asked` needs a filter.
- do: Validate presence; compute base per definition; print it in base text and footnote.

## TAB-BASE-002 Base rows: unweighted always, weighted and effective on weighted runs
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Every table reports per column the unweighted base; on weighted runs also the weighted base, each as a labelled row. The Kish effective base is computed and stored; its row is shown when the profile enables it (default off). Order: unweighted then weighted, at the top (ruling K20).
- do: Compute bases in Python; renderer shows rows per profile order.
- exceptions: Effective base row hidden by profile (value still stored).

## TAB-BASE-003 Percentage base and statistics base are set separately
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: The % base and the stats base are separate settings (ruling K18). System-missing never enters a base. % base excludes not_asked and declared user-missing states unless the spec shows them as rows (`base.exclude_states`); stats (mean, SD, SE) exclude every state except valid and codes without a score (`base.stats_exclude_states`). DK/refused are shown as rows unless excluded, and any exclusion is stated in the base description. Base definition `answering` keeps DK as a row; `valid` drops it.
- do: Compute two masks per column; record both n's; footnote states exclusions.

## TAB-BASE-004 Excluded categories leave totals, nets and bases, with a log
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Categories the spec excludes are left out of totals, nets and bases, and the exclusion is logged with before/after counts.
- do: Remove codes from base and net masks; log counts.

## TAB-CAT-001 Empty labelled categories are shown with zero counts
- class: configurable_preference; severity: INFO; engine enforces
- principle: Labelled categories with no respondents are shown with zero counts (rendered '-') by default; a profile option hides them. Values with no codeframe label are flagged in profiling and not silently tabulated.
- do: Emit rows for all labelled codes; renderer shows '-' for zero.
- exceptions: Profile hides empty categories (recorded).

## TAB-DESC-001 Summary statistics use the stats base, shown in their own base row
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Mean, SD, SE (and median) leave out codes flagged exclude_from_stats (default: all declared missing codes plus DK/NA codes flagged by the profile). Summary rows follow the categories; a stats base that differs from the % base is shown in its own row.
- do: Compute with STAT-DESC-001 formulas over the stats base; render 'Base for mean' row when it differs.

## TAB-MR-001 Multi-response tables use respondent base; response base is a separate statistic
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: Multi-response tables use the respondent base by default (% of respondents selecting; columns may sum above 100). Response-based % is a separate, labelled statistic.
- do: Compute respondent %; compute response % only when requested, labelled 'Response %'.

## TAB-MR-002 Dichotomy MR base: any member answered, not 'count anyone'
- class: configurable_preference; severity: ERROR; engine enforces
- principle: For dichotomy MR sets, the default respondent base (answering/valid) is respondents with at least one member in state valid (counted or declared not-selected), intersected with the routing filter. All-blank respondents are not_asked, not 'selected none'. total/asked bases include everyone in the filter with a 'Not answered' row (ruling K19).
- do: Compute base per definition; add 'Not answered' row for total/asked.
- exceptions: base.definition total/asked as configured.

## TAB-MR-003 Duplicate codes in category MR sets count once per respondent
- class: mandatory_methodological; severity: WARNING; engine enforces; cannot be overridden
- principle: In category-layout MR sets, a code repeated across mentions for one respondent counts once and is reported as a WARNING with the number of affected respondents.
- do: De-duplicate per respondent before counting; report.

## TAB-NET-001 Nets count each respondent at most once
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: A net is 'any of' its member codes: each respondent counts at most once. For MR nets, net count <= sum of member counts and >= max member count. Net codes are explicit in the spec.
- do: Compute net from the union mask.

## TAB-PCT-001 Cell values are computed from weighted counts over the declared base
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: A cell's percentage is the weighted count of the category among base respondents divided by the weighted base of that column, stored unrounded. Counts and bases are computed by Python, never by the model.
- do: pct = sum(w * in_cat * in_base) / sum(w * in_base); 0 base -> no percentage (shown '-').
