# X2 LEADS R1: four open leads, pre-registered tests (2026-12-23)

Code: nba/research_x2_leads.py (workflow nba-research-run.yml). Outputs: nba_research.x2_leads_results. Research only.

## Pre-registered design (written and pushed before any test-period number was seen)
Common. Legs from nba_research.x2_legs: won not null, playable, line_type <> promo, preseason excluded (season opens 2024-10-22, 2025-10-21,
2026-10-20). Flat single-leg return = won x factor x base - 1 (base: PrizePicks 1.845, Underdog 1.871, Betr 1.843, Sleeper/Fliff 1 with the
decimal price). Day bootstrap 2,000 draws (whole days resampled), 95% interval. Placebo: outcomes shuffled inside day x prop x line_type x
side x multiplier bucket (5% log bins), 500 shuffles for legs, 200 for slips (100 in lead 4); p = share of shuffles with ROI >= real.
Periods: 2425, 2526, 26A (2026-10-20..11-08), 26B (from 11-09). Slips: greedy, best score first, one leg per game, distinct players, each
leg once, priced by research_x2_pricing.slip_payout (conservative).

Lead 1 (PrizePicks goblin/demon, captured quotes only, half-point lines, all 2026-27). No thresholds are chosen.
Rule: play when p_mkt x factor x 1.845 >= 1.00 / 1.03 / 1.05 and n_books >= 2. Also shown split at 11-20/11-21. Sensitivity base 1.732
(2-pick Power, the structure the factor was quoted on).

Lead 2 (Sleeper). Choose on 10-20..11-20, measure 11-21..12-21.
R1 points_q1 Under regular, multiplier >= {any, 1.70, 1.78}. R2 points Over regular, (mean10-line)/sd10 >= {any, 0, 0.5}.
R3 reb_ast Over regular, hr10 >= {any, .5, .6, .7}. R4 regular legs, player's past hit rate on the Sleeper board >= {any, .55, .60, .65}.
R5 regular legs, (past hit rate of that prop x side on Sleeper) - 1/multiplier >= {any, 0, .03, .05}.
Threshold = highest profit/sqrt(n) on the choose period (n >= 50). R1-R3 families come from bands found on the FULL period, so their test is
optimistic; therefore also a clean version: the 5 best prop x side x line_type groups by choose-period z (n >= 100), measured later.
Price rule (no choosing): p_mkt x multiplier >= 1.00 / 1.03 / 1.05, n_books >= 2.

Lead 3 (Betr regular lines). Grid p_mkt >= .55/.57/.60/.62, n_books >= 2/3, side O/U/both, prop family. Choose the cell on one season
(highest profit/sqrt(n), n >= 100), measure on the other, both directions. Primary fixed rule for slips: p_mkt >= .57, n_books >= 2, all
props, both sides. Slips: Perfect 2, 3; Flex 3, 4, 5.

Lead 4 (line gap, app main line vs consensus main line). Consensus = median over books (draftkings, fanduel, betmgm, williamhill_us,
betrivers, bovada, betonlineag, fanatics, pinnacle, novig, prophetx; >= 2 books) of each book's two-sided main line nearest even money, from
the window capture chosen the same way as the app legs. gap = app line - consensus. Over when gap <= -t, Under when gap >= t,
t = 0.5 / 1.0 / 1.5, with and without "consensus price leans the same way". Primary fixed rule: t = 1.0, no lean filter, all props. Choose
(t, lean, family) on the earlier period (2025-26; Sleeper/Fliff 10-20..11-20), n >= 100, measure later. Slip score = gap size then book
probability at the app line.
