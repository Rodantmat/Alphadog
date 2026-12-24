# X2 BAD DAYS R1 - day-level risk and alternative strategies

Script: nba/research_x2_baddays.py. Tables: nba_research.x2_baddays_legs, x2_baddays_out. Research only.

## PRE-REGISTRATION (committed before any 2026-27 policy result was computed by this study)

Development = 2024-25 and 2025-26 through 2026-01-31. Validation = rest of 2025-26. 2026-27 is run once.
2026-27 base results of most selections were already seen by earlier studies; the policies below were not.
The defensive-stat selection (DEF10) was developed partly on 2026-27 October-December, so its 2026-27 numbers are not out of sample.

What development and validation showed before this commit:
- bad days match an independent-day null (share of loss in worst 10% of days, streaks, drawdown, autocorrelation, runs);
- the day-quality score has no skill (leave-one-month-out r below 0; no feature survives multiple-testing correction);
- no policy improved flat or slip results consistently across development and validation.
The expectation for 2026-27 is therefore that NONE of the policies beats the plain policy.

Policies (ids as in the script), each against the unconditioned baseline of the same selection:
1. skip20 - no bets when the day score is at or below its development 20th percentile
2. scale - stake x0.5 / x1 / x1.5 by development terciles of the day score
3. tau02 - every pool leg with model p at least break-even + 2 points, instead of fixed top-N
4. switch - weak day flex 5 (Betr flex 3), strong day power 2, else baseline structure
5. capg2 - at most 2 selected legs per game
6. capt1 - at most 1 selected leg per team
7. hedge - last leg of each Under slip replaced by an Over from another game (PP20, PP10, BETR5)
8. stop1 - skip the next board day after 1 losing day
9. stop2 - skip the next board day after 2 losing days
10. noHiTot - no bets when 60% or more of the slate's games have high market totals

Pass rule: a policy survives only if its paired 95% interval (day bootstrap; week blocks for stop rules) excludes zero
in its favour on 2026-27 AND its development point estimate was not negative. There are 10 policies x 5 selections,
so one or two chance "passes" are expected.

Risk-spreading design stated in advance (not one of the 10; 2026-27 figures are descriptive):
no skip, scale or stop rules; steady daily exposure; spread over apps rather than the "best app of the day";
one leg per player per day and one leg per game per slip.
