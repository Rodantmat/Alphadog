# X2 F2CHK R1: independent check of final scoring v2 (f2.1)

Script `nba/research_x2_f2chk.py` (imports nothing of the scoring code), research run 51711797954. Aggregates: `nba_research.x2_f2chk_out` (2,404 rows, 0.9 MB). Nothing else was modified.

## Verdicts
| check | result | key numbers |
|---|---|---|
| 1 sign and direction | PASS | p_base = baseline SQL function for the leg's side (400 legs, max 4e-8; reversed would be up to .99). Baseline pull given the market positive in all 26 app x season x side cells (.045 to .095). Hit rate rises across p_win deciles; small non-monotone steps, 1 step beyond 2 SE (Pick6 2024-25). Score = monotone map (0 decreasing steps) |
| 2 leakage | PASS with one FAIL item | stored training n = legs labelled before the month, 21/21 exact. 0 strict-price violations on 3.76M legs. FAIL item: baseline injury cut is AFTER the leg's board for 9-11% of 2024-25 and 28-33% of 2025-26 legs (median 29-39 min later); 0% in 2026-27 |
| 3 coverage and keys | keys PASS, playability FAIL | 3,756,211 legs = 3,756,211 rows, 0 duplicates, 0 orphans, 0 without a settlement row. x2_play_v is not respected |
| 4 scorecard | PASS | builder's log loss, slopes and top-N reproduced; differences only bootstrap noise |
| 5 owner matrix | PASS (reproduced), evidence weak | 9 of 152 cells clear 55.03% in three seasons, all LESS; shuffle null mean 0.44, p95 3 |
| 6 daily = history | PASS | 2026-12-23: 48,045 = 48,045, max diff 0. Own re-implementation of the formula (P and N anchors): max diff 6e-8 |
| 7 replace the baseline ranking | NO on every app | see below |

## Sum of the two sides
p_win is conditional on no tie, so LESS + MORE should be 1. Mean .996 to 1.014, mean absolute gap .0003 to .015, max .065. p_base pairs sum to 1 exactly.

## Hit rate by p_win decile (main lines, %, low to high)
| app, season, side | n | deciles 1..10 |
|---|---|---|
| PrizePicks 24-25 LESS | 83,085 | 47.6 49.0 50.2 50.3 51.0 51.2 51.9 53.1 53.4 54.0 |
| PrizePicks 25-26 LESS | 101,879 | 47.8 49.7 50.5 50.7 51.5 52.4 52.9 52.6 53.7 54.6 |
| PrizePicks 26-27 LESS | 54,910 | 47.9 48.5 49.1 49.9 51.0 51.7 53.3 55.0 54.1 56.2 |
| PrizePicks 24-25 MORE | 81,944 | 46.5 47.4 48.1 49.2 48.1 49.8 51.1 50.4 51.6 53.4 |
| PrizePicks 25-26 MORE | 100,357 | 46.0 46.9 47.8 48.0 49.1 49.0 50.1 50.5 51.0 52.9 |
| PrizePicks 26-27 MORE | 61,099 | 43.8 46.2 46.2 46.8 48.6 49.5 51.0 51.6 52.4 53.3 |
| Underdog 24-25 LESS | 62,918 | 48.6 49.0 50.5 50.6 50.5 51.9 52.1 52.9 53.7 53.8 |
| Underdog 25-26 LESS | 48,787 | 48.9 50.2 49.4 50.2 51.4 52.5 52.4 53.2 54.0 55.2 |
| Underdog 26-27 LESS | 54,609 | 39.8 46.1 50.1 48.9 52.7 54.3 55.1 57.5 64.5 78.3 |
| Underdog 26-27 MORE | 64,867 | 8.0 27.5 37.9 43.1 45.5 47.6 50.0 51.2 53.5 60.3 |
| Betr 25-26 LESS | 57,682 | 49.9 50.4 49.9 50.2 50.8 53.9 52.7 52.2 53.6 55.1 |
| Betr 26-27 LESS | 33,880 | 47.2 48.8 51.2 49.9 52.4 51.6 53.5 54.0 52.5 56.1 |
| Sleeper 26-27 LESS | 57,972 | 41.5 46.5 49.6 49.7 50.4 51.6 54.4 53.6 58.5 63.3 |
| Fliff 26-27 LESS | 41,944 | 40.1 46.1 48.9 50.6 50.7 52.6 52.9 54.8 56.5 64.4 |
| Fliff sb 26-27 LESS | 57,718 | 41.3 46.5 49.7 49.4 51.4 52.4 54.8 56.5 60.1 85.5 |
All other cells (MORE sides, Pick6) are in the result table, section `decile`.

## Log loss / calibration slope, main lines, legs with a baseline (coin .6931)
| app, season | n | final | baseline |
|---|---|---|---|
| PrizePicks 24-25 | 164,781 | .6923 / 1.01 | .7054 / .15 |
| PrizePicks 25-26 | 201,993 | .6919 / 1.01 | .7037 / .20 |
| PrizePicks 26-27 | 115,930 | .6915 / .98 | .7022 / .25 |
| Underdog 24-25 | 125,691 | .6931 / .48 | .7242 / .07 |
| Underdog 25-26 | 97,850 | .6920 / .99 | .7209 / .09 |
| Underdog 26-27 | 119,431 | .6469 / 1.01 | .6526 / .82 |
| Betr 25-26 | 122,342 | .6925 / .69 | .7184 / .10 |
| Betr 26-27 | 81,666 | .6898 / 1.12 | .6976 / .34 |
| Sleeper 26-27 | 117,136 | .6804 / 1.12 | .6866 / .60 |
| Fliff 26-27 | 83,868 | .6850 / 1.20 | .6901 / .59 |
| Fliff sb 26-27 | 115,368 | .6535 / 1.09 | .6595 / .77 |
| Pick6 25-26 | 90,181 | .6919 / .87 | .7028 / .21 |
Final minus baseline: interval below zero on every app and split. Final minus sportsbook on priced legs, 2026-27: -.0006 to -.0010 (PrizePicks -.00098 [-.0017, -.0003]; Betr -.0008 [-.0017, +.0001]). Where prices are absent or weak the final is barely better than 50/50 on PrizePicks, Underdog, Betr in 2024-26.

## Top 20 a day, one leg per player, main lines: hit % / ROI %
Splits: dev 2024-12..2026-01, val 2026-02..06, test 2026-10-01..12-23.
| app | split | baseline | final | latest | final - baseline, hit / ROI [95%] |
|---|---|---|---|---|---|
| PrizePicks | dev | 55.5 / 0.9 | 55.2 / 0.2 | = | -0.3 [-2.0, 1.2] / -0.6 [-3.6, 2.3] |
| PrizePicks | val | 57.4 / 4.4 | 57.7 / 4.8 | = | 0.3 [-2.1, 2.6] / 0.5 [-3.9, 4.7] |
| PrizePicks | test | 58.9 / 7.0 | 57.1 / 3.7 | 59.5 / 8.1 | -1.8 [-4.9, 1.5] / -3.3 [-8.9, 2.7] |
| Underdog | dev | 54.2 / 1.2 | 54.2 / 1.2 | = | 0.0 [-1.5, 1.5] / 0.0 [-2.8, 2.8] |
| Underdog | val | 55.1 / 2.9 | 55.4 / 3.5 | = | 0.3 [-1.9, 2.4] / 0.6 [-3.5, 4.6] |
| Underdog | test | 82.2 / -12.4 | 84.8 / -11.0 | 84.8 / -11.1 | 2.6 [1.0, 4.1] / 1.4 [-0.5, 3.2] |
| Betr | dev | 57.6 / 4.8 | 55.9 / 1.6 | = | -1.7 [-5.3, 2.0] / -3.1 [-9.6, 3.6] |
| Betr | val | 54.4 / -1.2 | 55.3 / 0.5 | = | 1.0 [-1.3, 3.3] / 1.8 [-2.3, 5.9] |
| Betr | test | 56.5 / 2.7 | 58.8 / 6.9 | 58.7 / 6.6 | 2.3 [-0.4, 5.0] / 4.2 [-0.8, 9.1] |
| Sleeper | test | 67.4 / -6.5 | 70.3 / -7.2 | 70.5 / -7.3 | 2.9 [0.6, 5.3] / -0.7 [-4.0, 2.7] |
| Fliff | test | 65.6 / -2.1 | 69.0 / -2.2 | 69.0 / -2.4 | 3.4 [0.1, 6.9] / -0.1 [-5.3, 5.1] |
| Fliff sb | test | 97.0 / -1.1 | 97.4 / -0.8 | 97.2 / -1.0 | 0.3 [-0.1, 0.8] / 0.3 [-0.2, 1.0] |
| Pick6 | dev | 56.0 / 0.0 | 53.9 / -3.7 | = | -2.1 [-5.0, 0.9] / -3.7 [-8.9, 1.5] |
| Pick6 | val | 53.2 / -4.9 | 55.0 / -1.8 | = | 1.7 [-0.6, 4.1] / 3.1 [-1.0, 7.4] |

## 2026-27 top 5 and top 10: final (baseline), ROI %
| app | top 5 | top 10 | final - baseline ROI, top 5 [95%] |
|---|---|---|---|
| PrizePicks | -5.3 (12.4) | -0.3 (6.3) | -17.6 [-31.3, -3.2] |
| Underdog | -10.7 (-8.3) | -11.5 (-10.7) | -2.5 [-6.0, 0.9] |
| Betr | 8.3 (8.9) | 4.5 (2.9) | -0.6 [-10.6, 10.0] |
| Sleeper | -6.3 (-8.2) | -6.8 (-5.7) | 1.9 [-3.9, 8.0] |
| Fliff | -3.2 (-2.6) | -0.9 (-1.6) | -0.7 [-8.9, 7.8] |

## 2026-27 top 20 by side, hit % / ROI %
| app | LESS base | LESS final | LESS latest | MORE base | MORE final | MORE latest |
|---|---|---|---|---|---|---|
| PrizePicks | 57.9/5.1 | 56.7/3.0 | 57.9/5.2 | 56.4/2.4 | 54.3/-1.4 | 57.5/4.6 |
| Underdog | 82.9/-11.4 | 85.7/-9.8 | 85.6/-10.0 | 65.7/-12.9 | 65.9/-14.6 | 67.1/-13.6 |
| Betr | 55.9/1.7 | 57.7/4.8 | 57.6/4.6 | 54.8/-0.3 | 54.6/-0.7 | 54.8/-0.3 |
| Sleeper | 67.4/-6.4 | 70.5/-5.9 | 70.7/-5.9 | 62.4/-7.2 | 62.7/-10.5 | 64.7/-8.6 |
| Fliff | 65.6/-1.5 | 68.8/-1.2 | 68.7/-1.3 | 61.3/-7.7 | 62.6/-8.1 | 63.3/-7.7 |

## Playability (not respected)
The scores cover x2_legs `playable AND line_type<>'promo'`; that flag only removes Underdog hidden rungs. 2026-27 legs by x2_play_v (P open / S special / U unknown / N closed):
| app | P | S | U | N |
|---|---|---|---|---|
| PrizePicks | 14,532 | 451,526 (of which adjusted-odds standard 93,924) | 26,261 | 123 |
| Underdog | 41,004 | 115,937 (prediction 85,810) | 0 | 298 |
| Betr | 84,835 | 161,368 | 10,980 | 357 |
| Sleeper | 122,344 | 100,005 | 0 | 0 |
Goblins, demons, alternates and prediction legs are IN. Unscored legs have neither baseline nor market (combo props, first basket, first to score).
Top 20 on open legs only, 2026-27, hit/ROI, final vs baseline: PrizePicks 53.9/-2.1 vs 54.9/-0.2 (latest 55.2/+0.3); Underdog 66.4/-5.7 vs 63.9/-5.4; Betr 58.7/+6.6 vs 56.5/+2.7; Sleeper and Fliff unchanged.

## The latest-price advantage on PrizePicks
- 2024-26: latest = strict on every leg (no price stamped after a board), so it cannot be tested on dev or val.
- 2026-27: 84,632 of 492,442 PrizePicks legs have their own price only after the board; p_win differs by > .001 on 40%.
- Latest minus strict, top 20: hit +2.4 [0.5, 4.6], ROI +4.4 [0.8, 8.4]; top 5 ROI +10.7 [0.7, 19.9].
- Latest minus BASELINE, top 20: ROI +1.1 [-4.2, 6.3]; on open legs only +0.5 point of ROI.
- It is lookahead relative to the board. It is not a future outcome, but it is usable only if the PrizePicks line is still posted at the same number after the books' later capture. That was not checked. Do not quote +8.1% as achievable.

## Owner matrix, PrizePicks regular lines (seasons 24-25 / 25-26 / 26-27, hit %)
| cell | n | hit |
|---|---|---|
| all props LESS top 3 | 470/556/157 | 56.6/56.3/56.7 |
| all props LESS top 5 | 790/927/262 | 56.1/57.5/56.5 |
| all props LESS top 7 | 1115/1298/361 | 56.2/56.9/57.3 |
| all props LESS top 10 | 1602/1872/523 | 55.6/56.8/56.6 |
| all props LESS top 20 | 3153/3785/1064 | 55.6/55.9/56.7 |
| points LESS top 3 | 493/594/172 | 57.0/56.1/57.0 |
| rebounds LESS top 3 | 458/540/149 | 57.2/55.7/62.4 |
| PRA LESS top 7 | 1159/1408/419 | 55.4/56.7/56.1 |
| stocks LESS top 3 | 343/590/175 | 55.7/55.9/60.6 |
| all props LESS ranks 21-40 (fails) | 2564/3390/1034 | 53.8/54.5/54.7 |
324 cells possible, 152 with n >= 25 in all three seasons, 9 pass (5 are nested "all props" bands). No MORE cell passes. Null: outcomes shuffled within prop, side and day (500 draws; none reached 9). The builder's 13 of 208 used more bands; its five rows reproduce exactly. Cautions: LESS base rate is 53.5 / 54.0 / 55.3, margins are thin, 2024-26 side availability is unverified, and only 8% of 2026-27 LESS top-20 rows are proven open.

## Should it replace the baseline ranking
| app | verdict |
|---|---|
| PrizePicks | No. No gain dev/val; 2026-27 top 5 worse with interval below zero |
| Underdog | No. Hit gain only in 2026-27, ROI interval includes 0, ROI stays -11% |
| Betr | No, not shown. 2026-27 ROI +4.2 [-0.8, 9.1], dev negative. Candidate for forward tracking |
| Sleeper, Fliff, Fliff sportsbook | No. Hit up (Sleeper, Fliff), ROI not |
| Pick6 | No |
Use p_win as the probability and EV input: it is clearly better calibrated than the baseline everywhere.

## Measured, assumed, not verified
- Measured: everything in the tables above.
- Assumed: break-even per leg as stored; x2_strict_price and x2_settle_legs correct (strict price spot-checked against raw book rows on 8 dates: every matched strict-priced leg had a quote at or before the board).
- By code reading only: line-history correction uses earlier dates' lines (stored row counts are consistent with that); features read no outcome.
- Not verified: L and C anchor legs re-computed independently (ladder inversion); a refit from raw features; the baseline's own fitting and calibration maps; whether PrizePicks lines were still available after later captures; the builder's probability-band claim; live pre-tip behaviour (the stored 12-23 daily rows are replays, pre_tip false).
- Minor: the dispersion default (config) uses all of 2024-25; the models table has no fit-window columns (n was used); in 2026-11-15, 645 legs lost their strict price although some book quoted the line before the board (conservative, not leakage).
