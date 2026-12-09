# D. Banners and cross-tabulation

Generated from rulebook/rules; do not edit.

## BAN-MKT-001 A combined multi-market total needs a declared market weighting
- class: expert_judgment; severity: ERROR; engine enforces
- principle: A combined total across countries or markets requires `market_weighting: population_proportional | equal | custom`. Without it the combined total column is not produced (ERROR).
- do: Refuse the combined column without the declaration; print the rule used in the footnote.

## BAN-OVL-001 Banner column overlap is measured from the data, not assumed
- class: mandatory_methodological; severity: ERROR; engine enforces; cannot be overridden
- principle: For every pair of columns to be tested, the engine computes the overlap (respondents in both) from the column masks and routes the test: disjoint -> independent formula; overlapping -> dependent overlap-adjusted test (STAT-OVL-001); column contains the other or is Total -> part-whole (STAT-PART-001).
- do: Compute S_AB (sum of squared weights in the overlap) per pair and store it in the test record.

## BAN-TOT-001 Every banner starts with a Total column
- class: recommended_practice; severity: INFO; engine enforces
- principle: Every banner includes a Total column first unless a profile disables it explicitly (recorded in the manifest). A banner with more points than the per-page limit (default 20) gives an INFO about splitting.
- do: Insert Total first; record any disablement; INFO when columns exceed the limit.
- exceptions: Profile disables Total with a recorded reason.
