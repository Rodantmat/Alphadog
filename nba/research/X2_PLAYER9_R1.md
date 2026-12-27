# X2 PLAYER9 R1 - where the model is right: player, team, role, context, predictability, projection error

Script nba/research_x2_player9.py (run 52053848461, NNULL=30). Output table nba_research.x2_player9_out (6,245 rows, 4 MB; sections job, cell, slip).
Verdict: NOTHING ELECTED. No current set changes.

## Method
- 479 scores per candidate leg, all strictly before the slate date (leakage test: flipping all outcomes/logs/projections from a date on changed 0 of 479 scores for that date).
- Uses: all-leg and ranker-pick history (player, player x side / stat / stat x side / family x side, team, team x side / family, opponent x side; residual vs p_win, hit, line error; all / 60d / 180d / previous seasons; shrink k 10, 60); projection bias/spread and minutes error; predictability (CV 10/20/40, within 1 and 2.5 of line, skew, hit rate vs line, median gap, minutes CV, team rotation stability); 35 archetype/context/calendar bins and 20 pairs.
- Operations: standalone (among top 80 of the base ranker), re-rank (two weights), tie-break, drop worst 20/50%, top 20% only, and reverse directions for raw features. Top 5/10/20 per day.
- Pools: 22 app x side x ranker (Underdog value, p_win, p_mkt; PrizePicks half-point and Betr p_win, p_mkt; Sleeper and Fliff value, p_win) plus the elected pools UV, F2, F3, S1, ANH, PPH, BE with official settlement, every structure of the app.
- Periods: long pools dev 2024-07 to 2026-01-31 (Betr from 2025-10), validation 2026-02 to 06, test 2026-10-01 on. Sleeper, Fliff, F2, F3, S1, ANH have one season: dev to 11-15, validation 11-16 to 12-01, test from 12-02.
- Null: scores shuffled within day x side x prop family, 30 times. Intervals: day bootstrap, 2,000.

## Overall
- 281,290 variants. Beat base on dev and validation: 55,179 (shuffled: 51,051 on average). Also on test: 24,521 (shuffled 22,955).
- Of the dev+val passers, mean test uplift -0.011 and 44% are positive on test.
- Variant chosen on dev per pool (28): mean leg ROI uplift dev +0.171, val -0.023, test -0.026; 11 of 28 positive on test.
- 4 of 28 pools beat the shuffled maximum on min(dev, val) with p<0.05 (unU:val, unU:pw, unU:mkt, beU:mkt). Test uplift of those picks: -0.072, +0.118, +0.006, -0.022.

## Ledger
Numbers are leg ROI uplift over the base ranker, dev / validation / test, with 95% intervals. "Passers" = beat base on dev and val, then test.
Best cell = chosen without looking at test (highest validation lower bound within the group, or the pool named).

| angle | data used | variants | best result (dev / val / test) | shuffle null / passers | verdict |
|---|---|---|---|---|---|
| Player (x side, stat, stat x side, family) past hit/residual/line error | x2_legs, settle, p_win | 65,352 | unU value ranker top 10, all:PS:res:prev:k60 top20: +0.059 [-0.010,0.125] / +0.020 [-0.052,0.094] / -0.134 [-0.238,-0.027] | 13,100 passed, 43% positive on test, mean -0.019 | NO GAIN |
| Player history of ranker picks only | daily top10 by p_win and value | 31,780 | beU:pw pick:PPr:hit:prev:k60 rr+1: +0.069 [0.00,0.14] / +0.045 [0.00,0.09] / -0.008 [-0.06,0.05] | 48% positive, mean -0.002 | NO GAIN |
| Team and opponent history (all legs) | same | 52,416 | unU:mkt all:TS:lz:prev:k10 top20: +0.156 [0.07,0.25] / +0.095 [-0.01,0.20] / -0.007 [-0.13,0.12]; unU:pw all:TS:res:prev:k10 top20: +0.087 / +0.070 / +0.118 [0.023,0.210] | 44% positive, mean -0.011 | NO GAIN (see candidate) |
| Team and opponent history (picks only) | picks | 26,208 | unU value ranker pick:T:res:prev:k10 top20: +0.070 / +0.001 / -0.372 [-0.558,-0.187] | 49% positive, mean -0.005 | NO GAIN |
| Projection bias and spread per player and player x stat | x2_baseline_v2_rows D vs game log | 18,096 | unO:val proj:bias:60:k5 f20: +0.029 [0.00,0.06] / +0.024 [-0.02,0.06] / +0.037 [0.00,0.07]; test ROI -0.185 (still a losing side) | 44% positive, mean -0.014 | NO GAIN |
| Minutes-projection error | exp_min vs actual | 9,126 | F2 minerr:bias:60:k5 rr+.25: +0.097 [0.02,0.18] / +0.049 [0.01,0.10] / -0.045 [-0.14,0.04] | 44% positive, mean -0.010 | NO GAIN |
| Stat predictability (CV, near line, skew, hit rate vs line, median gap, minutes CV, rotation stability) | game logs | 18,252 | PPH pred:cv40 top20: +0.107 [0.04,0.17] / +0.126 [0.02,0.23] / -0.058 [-0.21,0.10] | 44% positive, mean -0.011 | NO GAIN |
| Archetypes, context, calendar (minutes level and volatility, usage, starter, age, experience, position, 3PT share, fouls, role change, trend, traded, returning, restriction tag, b2b, 3-in-4, rest edge, altitude, travel, time zones, home, spread, total, blowout, pace, DvP, slate size, weekday, month, phase, tanking, elite, tip hour, 20 pairs) | x2_signals_player/game | 60,060 | prO:pw cell:total top20: +0.048 [-0.02,0.12] / +0.100 [-0.03,0.23] / +0.073 [-0.11,0.26]; per-pool dev-chosen cell test mean -0.021, 9 of 28 positive | 43% positive, mean -0.009 | NO GAIN |
| Named filters on elected sets: low CV (d50), high skew (f50), low near-line (d50), good player history (f20), good pick history (f20) | slips | 5 per set | no filter beats base in all three periods on a majority of the structures of any set; lowcv and lownear hurt UV, F2 and ANH on test | n/a | NO GAIN |
| Dev-chosen overlays on UV, F2, S1, ANH, PPH, BE slips | slips, all structures | up to 8 per set | best: PPH pick:T:res:prev:k10 and pickgood, 4 of 10 structures up in all periods, average dev uplift below 0 | n/a | NO GAIN |
| F3 (Fliff favourites) overlays | 2026-27 only | 0 | dev period has under 200 legs for scoring | n/a | NOT TESTABLE: missing data (more days) |
| National TV | - | 0 | - | - | NOT TESTABLE: missing data (broadcast field not stored) |
| Referee crew | covered by X2_SIG8_R1 | 0 | not re-run | - | NO GAIN (prior) |
| Official minutes restriction | only injury-reason tag | in archetypes | tag cell: unU:pw +0.057 / +0.008 / -0.009 | - | NOT TESTABLE as stated: no restriction flag |

## Candidate that failed: Underdog Under, keep top 20% by team x side residual of previous seasons (N=5)
| base ranker | dev uplift | val | test | test leg ROI |
|---|---|---|---|---|
| p_win | +0.087 [-0.004,0.180] | +0.070 [-0.054,0.189] | +0.118 [0.023,0.210] | +0.034 [-0.054,0.114], 271 legs |
| p_win x mult | +0.089 | +0.070 | -0.072 [-0.196,0.045] | +0.050 |
| p_mkt (line-error form) | +0.156 | +0.095 | -0.007 | -0.059 |

Test sign flips with the ranker. On the UV slip pool the team x side line-error overlay lowers 2026-27 ROI (average -0.37 across structures). Not elected.

## Elected sets as rebuilt here (base, no overlay; ROI % [95%]; today's table)
| set | 24-25 | 25-26 | 26-27 | to Nov 8 | from Nov 9 | slips/day | max DD $ | losing runs | losing days | drought | bankroll $ |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UV 2-pick | +8.5 | +9.7 | +28.5 [7,52] | +35.1 | +25.3 | 3.0 | 30 | 5/3 | 44% | 4 | 263 |
| UV flex4 | +27.8 | +34.9 | +64.5 [-5,148] | +103.8 | +46.1 | 1.5 | 13 | 4/4 | 62% | 5 | 141 |
| F2 max2 | - | - | +28.0 [5,53] | +31.2 | +27.4 | 2.8 | 117 | 4/3 | 43% | 3 | 1328 |
| F3 max2 | - | - | +25.4 [3,46] | +28.8 | +24.3 | 1.7 | 31 | 3/3 | 35% | 4 | 228 |
| S1 max2 | - | - | +4.9 [-13,25] | +17.0 | +1.4 | 2.9 | 94 | 4/4 | 52% | 4 | 1759 |

UV flex4 and F3 match X2_SLATE8 (+64.5, +25.4). Full rows for every structure and overlay are in x2_player9_out section slip.

## Checks and notes
- Spot check 2026-12-19, six top UV legs against game logs: Claxton PRA 11 under 20.5 W, Kessler Q1 rebounds 2 under 2.5 W, White fantasy 40.2 over 33.15 so Under L, all consistent; the Q1 and 1H legs are graded L by the settlement table.
- Player-stat predictability features are blank for quarter and half props (no per-quarter logs used).
- The first run was too slow (slate8 pool query under nested loops). Its own DB backend was terminated (run 52049119678 failed with that error) and hash joins were set for the loaders; same rows.
