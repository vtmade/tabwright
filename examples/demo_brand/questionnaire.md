# Brand Alpha Pulse — questionnaire (online, 8 minutes)

Programming notes: single-response unless stated. Show "Don't know" where listed.

## Screener / profile

**S1. Gender** (single)
1 Male · 2 Female

**S2. Age** (single, banded at programming)
1 18-34 · 2 35-54 · 3 55+

**S3. Region** (single)
1 North · 2 South · 3 East · 4 West

## Brand funnel

**B1. Have you heard of Brand Alpha?** (single) — variable `aware`
1 Yes · 0 No

**B2. Would you consider buying Brand Alpha?** (single) — variable `consider`
ASK IF B1 = 1 (aware). Not asked: coded 0.
1 Yes · 0 No

**B3. Have you bought Brand Alpha in the last 3 months?** (single) — variable `buy`
ASK IF B2 = 1 (would consider). Not asked: coded 0.
1 Yes · 0 No

## Experience

**Q1. How satisfied are you with Brand Alpha overall?** (single, scale)
ASK IF B3 = 1 (bought in last 3 months).
1 Very dissatisfied · 2 Dissatisfied · 3 Neither · 4 Satisfied · 5 Very satisfied · 9 Don't know

**Q2. Which of these brands have you bought in the last 3 months?** (multiple response)
ASK ALL. Variables Q2_alpha, Q2_beta, Q2_gamma, Q2_none (1 = selected, 0 = not selected).
Brand Alpha · Brand Beta · Brand Gamma · None of these (exclusive)

**Q3. How likely are you to recommend Brand Alpha to a friend or colleague?** (0-10 scale)
ASK ALL.
0 Not at all likely … 10 Extremely likely · 99 Don't know

**Q4. About how much do you spend on the category in a typical month?** (numeric, USD)
ASK ALL. -1 = Refused.

## Data notes

- Respondent ID: `resp_id`.
- Weight: `wt`, cell weight to age x gender population estimates (2025 national statistics
  office mid-year estimates).
