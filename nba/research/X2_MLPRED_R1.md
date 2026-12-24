# X2 MLPRED R1: trained prediction engine for the main stats (research only, 2026-12-24)

Script `nba/research_x2_mlpred.py` through `nba-research-run.yml`. Writes only `nba_research.x2_mlpred_*`. All result tables: `nba_research.x2_mlpred_eval` (`stage`, `section`, `row_no`, `data`).

| stage | run | what |
|---|---|---|
| tune | 51643151399 | hyper-parameters, dates before 2026-10-01 only |
| sample | 51644403789 | 4 blocks, writes nothing |
| full | 51646825776 | 13 blocks, model comparison, storage (against baseline v2.0) |
| bench | 51652668590 | line benchmark and leak audit (against v2.0) |
| curves | 51653399185 | history, recency, retraining, market inputs |
| less | 51655706599 | box scores against **v2.1**, whole vs half-point lines, LESS top N per app |

One further run (51651647076) failed at start because the shared core file had changed. Total runner time 67.9 minutes (limit 70).

## Verdict
1. **Clear gain over the prototype (x2_base2).** 2026-27 hold-out: minutes MAE 4.58 -> 4.41, points 4.55 -> 4.47, PRA 5.92 -> 5.80 (blend). Roughly half of the minutes gain and three quarters of the points and PRA gain come from the injury report (DAY against CORE), not from the model.
2. **No gain over baseline v2.1 by itself.** On 2026-27 the engine alone is level with v2.1 DAY on every stat except turnovers (slightly better).
3. **A 50/50 blend of engine and v2.1 DAY is a little better than v2.1**: CRPS lower with the interval below zero on 6 of 10 stats in 2026-27 (points, assists, turnovers, PRA, PA, fantasy), but the size is 0.1-0.3%. Useful, not important.
4. **The line is still ahead** on points and every combo, in every season. Remaining gap in 2026-27, half-point lines: points +0.06, PR +0.06, PA +0.07, PRA +0.12, fantasy +0.14.
5. **No LESS list is shown to make money.** Top 5/10/20 a day beat random Unders by 4-5 hit points, but none of 81 app x season x N x line-kind cells has a return interval above zero, for any model.

## What was built
- **Training rows:** 95,002 player-games, 2023-24 to 2026-12-23. 160 CORE features, 34 more for DAY. Raw loading, base features and injury statuses are imported from `x2_bv2_core.py`.
- **Models per stat:** (a) minutes GBM, mean of L2 and L1; (b) shrinkage formula = expected minutes x empirical-Bayes rate x opponent factor; (c) Poisson GBM on that formula as offset; (d) direct Poisson GBM; (e) quantile regression forest, 80 trees; (f) non-negative stacking of b-e, weights from earlier blocks only.
- **Distribution:** negative binomial (gamma for fantasy) with a predicted dispersion, then a calibration map; both fitted on earlier out-of-fold rows.
- **Walk-forward:** 13 blocks of 1-3 months, expanding window. The last three blocks are 2026-27.
- **Not built:** NGBoost, LightGBM quantile objective, zero-inflated and skew-normal heads, a full Bayesian model, shot-zone allowance, explicit lineup-continuity features.
- **Blend** = average of the engine's and v2 DAY's ladders and means.

## 1. Box-score accuracy against v2.1 and the prototype (as-of rows only)
2026-27, n = 8,813 player-games. Negative = blend better. Brackets: 95% day bootstrap. MAE is of the median.
| stat | MAE prototype / v2.1 DAY / engine DAY / blend | blend - v2.1, MAE | blend - v2.1, CRPS | engine - v2.1, CRPS |
|---|---|---|---|---|
| minutes | 4.583 / 4.428 / 4.415 / 4.407 | -0.021 [-0.032, -0.011] | - | MAE -0.014 [-0.035, 0.010] |
| points | 4.554 / 4.471 / 4.487 / 4.471 | 0.000 [-0.012, 0.012] | -0.0044 [-0.0083, -0.0005] | +0.0005 [-0.0074, 0.0082] |
| rebounds | 1.820 / 1.810 / 1.811 / 1.808 | -0.002 [-0.008, 0.003] | -0.0002 [-0.0014, 0.0010] | +0.0021 [-0.0003, 0.0047] |
| assists | 1.316 / 1.302 / 1.301 / 1.301 | -0.001 [-0.006, 0.004] | -0.0010 [-0.0020, -0.0002] | -0.0002 [-0.0022, 0.0016] |
| threes | 0.858 / 0.854 / 0.854 / 0.853 | -0.001 [-0.005, 0.003] | -0.0003 [-0.0009, 0.0003] | +0.0004 [-0.0009, 0.0016] |
| turnovers | 0.883 / 0.875 / 0.868 / 0.872 | -0.004 [-0.009, 0.002] | -0.0019 [-0.0025, -0.0013] | -0.0021 [-0.0033, -0.0007] |
| PRA | 5.921 / 5.810 / 5.810 / 5.796 | -0.014 [-0.026, -0.002] | -0.0053 [-0.0110, -0.0005] | +0.0043 [-0.0073, 0.0147] |
| PR | 5.438 / 5.344 / 5.344 / 5.336 | -0.008 [-0.019, 0.003] | -0.0045 [-0.0091, 0.0001] | +0.0033 [-0.0063, 0.0128] |
| PA | 5.018 / 4.909 / 4.916 / 4.905 | -0.004 [-0.014, 0.007] | -0.0048 [-0.0093, -0.0004] | +0.0020 [-0.0074, 0.0113] |
| RA | 2.539 / 2.510 / 2.516 / 2.511 | 0.000 [-0.007, 0.008] | -0.0011 [-0.0030, 0.0005] | +0.0024 [-0.0015, 0.0063] |
| fantasy | 7.570 / 7.423 / 7.422 / 7.413 | -0.010 [-0.027, 0.006] | -0.0068 [-0.0137, -0.0011] | +0.0039 [-0.0103, 0.0153] |

- Development seasons: in 2024-25 the engine is worse than v2.1 on points and combos; in 2025-26 it is slightly better. The blend beats v2.1 on CRPS for all ten stats in both.
- CORE (no injury report): the engine is level with or slightly worse than v2.1 CORE, except turnovers, and minutes in 2026-27 (-0.019).
- **Log score, 2026-27** (stage full, v2.0 rows; prototype / v2 DAY / engine): points 3.013 / 2.995 / 2.995; rebounds 2.150 / 2.139 / 2.142; assists 1.767 / 1.757 / 1.757; PRA 3.352 / 3.327 / 3.329.
- A three-way pool with the forest lowers the points log score by another 0.017, with no change in CRPS or MAE.

### Calibration without lines (engine DAY)
- Ladder slope (1 = honest) 0.98-1.04 on every stat and season. Mean gap between stated and observed P(stat > k): 0.4-1.4 points.
- PIT deciles 8-11% each. The 80% interval covers what it should within 1.2 points.

### Combos
Pricing PRA, PR, PA and RA with their own model beats simulating points, rebounds and assists. 2026-27 PRA CRPS: direct 4.067, correlated simulation 4.094, independent sum 4.120. Residual correlations: points-rebounds .33, points-assists .22, rebounds-assists .27.

### Where minutes are hardest (MAE 2026-27: prototype / v2.0 DAY / engine DAY)
Fresh 25+ minute absence 5.29 / 4.95 / 4.92; role up 5.40 / 5.03 / 5.07; role down 5.86 / 5.40 / 5.40; return from absence 5.33 / 5.04 / 5.03; back-to-back 5.25 / 5.05 / 5.08.

## 2. Against the posted line
PrizePicks first, else Underdog. Descriptive only: this season's lines have been looked at by many studies. On half-point lines each model gives the half point nearest its 50% mark; on whole lines, its median.

### Half-point lines, MAE (line / prototype / v2.1 / engine / blend)
| stat | 2025-26 | 2026-27 | blend - line 2026-27 [95%] | blend closer / line closer |
|---|---|---|---|---|
| points | 4.953 / 5.106 / 5.058 / 5.034 / 5.043 | 4.944 / 5.069 / 5.016 / 4.997 / 5.002 | +0.058 [0.025, 0.094] | 30% / 33% |
| PRA | 6.175 / 6.404 / 6.334 / 6.317 / 6.312 | 6.175 / 6.393 / 6.304 / 6.305 / 6.295 | +0.120 [0.059, 0.177] | 34% / 38% |
| PR | 5.823 / 5.997 / 5.941 / 5.916 / 5.921 | 5.848 / 5.985 / 5.919 / 5.906 / 5.908 | +0.060 [0.008, 0.111] | 34% / 37% |
| PA | 5.493 / 5.689 / 5.638 / 5.620 / 5.618 | 5.555 / 5.720 / 5.646 / 5.636 / 5.625 | +0.070 [0.008, 0.148] | 33% / 36% |
| rebounds | 2.083 / 2.112 / 2.103 / 2.103 / 2.099 | 1.920 / 1.924 / 1.909 / 1.910 / 1.908 | -0.012 [-0.033, 0.010] | 15% / 14% |
| threes | 1.123 / 1.130 / 1.124 / 1.127 / 1.127 | 1.122 / 1.139 / 1.135 / 1.134 / 1.133 | +0.012 [0.003, 0.020] | 5% / 6% |
| turnovers | 1.052 / 1.064 / 1.063 / 1.060 / 1.060 | 1.110 / 1.119 / 1.113 / 1.114 / 1.112 | +0.002 [-0.011, 0.015] | 4% / 4% |
| assists * | 1.641 / 1.688 / 1.682 / 1.679 / 1.681 | 1.641 / 1.613 / 1.605 / 1.600 / 1.604 | -0.037 [-0.055, -0.018] | 15% / 13% |
| RA * | 2.855 / 2.922 / 2.893 / 2.892 / 2.891 | 2.935 / 2.896 / 2.876 / 2.875 / 2.874 | -0.061 [-0.101, -0.020] | 24% / 22% |
| fantasy | - | 8.117 / 8.346 / 8.267 / 8.265 / 8.258 | +0.141 [0.058, 0.217] | 40% / 43% |

**\* Not a real win.** In 2026-27 most Underdog lines carry a skewed payout and are not set at 50%. On PrizePicks lines alone (stage bench, v2.0 blend) the line stays ahead: assists +0.059 [0.035, 0.083], rebounds +0.048 [0.027, 0.070], RA +0.029 [-0.004, 0.065]. The same mix affects the rebounds row and the 2026-27 `information_beyond_line` rows for assists, threes, RA and rebounds.

### Whole-number lines, blend - line
| stat | 2024-25 | 2025-26 | 2026-27 (n) |
|---|---|---|---|
| points | +0.103 [0.057, 0.154] | +0.074 [0.021, 0.124] | +0.086 [-0.018, 0.198] (538) |
| rebounds | +0.033 [0.011, 0.052] | +0.013 [-0.002, 0.031] | +0.048 [0.010, 0.091] (1,435) |
| assists | +0.013 [-0.014, 0.041] | +0.043 [0.018, 0.068] | +0.073 [0.020, 0.129] (727) |
| RA | +0.046 [0.021, 0.068] | +0.039 [0.014, 0.070] | +0.075 [-0.003, 0.165] (1,082) |
| PR | +0.166 [0.110, 0.229] | +0.163 [0.085, 0.237] | +0.212 [0.043, 0.384] (283) |
| PRA | +0.164 [0.106, 0.217] | +0.067 [-0.015, 0.146] | +0.057 [-0.145, 0.238] (244) |
| PA | +0.097 [0.036, 0.159] | +0.119 [-0.014, 0.261] | -0.020 [-0.334, 0.239] (102) |

The model is not better on either kind of line.

### Probability of the Under, regular lines (blend)
| line kind, app, season | n | slope | AUC blend / v2.1 | log loss blend / v2.1 | market AUC / log loss, priced legs |
|---|---|---|---|---|---|
| half, PrizePicks 2025-26 | 78,194 | 0.16 | .516 / .516 | .7025 / .7043 | .517 / .6927 |
| half, PrizePicks 2026-27 | 30,051 | 0.20 | .521 / .520 | .7014 / .7025 | .522 / .6924 |
| whole, PrizePicks 2025-26 | 17,134 | 0.24 | .526 / .524 | .7018 / .7041 | no price |
| whole, PrizePicks 2026-27 | 4,260 | 0.11 | .522 / .519 | .7073 / .7089 | no price |
| half, Underdog 2025-26 | 47,673 | 0.14 | .514 / .514 | .7035 / .7054 | .521 / .6924 |
| half, Betr 2026-27 | 18,053 | 0.08 | .511 / .510 | .7016 / .7028 | .515 / .6927 |
| half, Sleeper 2026-27 | 42,560 | 0.35 | .539 / .537 | .6973 / .6985 | .550 / .6888 |
| half, Fliff 2026-27 | 34,640 | 0.43 | .540 / .538 | .6945 / .6958 | .549 / .6888 |

Honest across the ladder, still far too confident about its gap to the line. A coin flip is .6931, so the raw probability must not be used as a hit rate.

Added to the market price (weights from earlier seasons, stage bench), log loss changes by -0.0003 [-0.0005, 0.0000] on PrizePicks 2026-27 and -0.0001 in 2025-26. Too small to use.

### Subsets
No situation has the blend ahead of the line in both 2025-26 and 2026-27. Closest: spread of 12+ (combos +0.036 then -0.068 [-0.151, 0.024]; points +0.029 then -0.016) and expected minutes 4+ above the last-10 average (combos +0.074 then -0.035). All intervals include zero. Fresh absences are among the worst for us: combos +0.150 and +0.109.

## 3. LESS top N a day, per app
One leg per player, regular lines, ten main props, ranked by P(Under). Flat return = factor x 1.7857 (Sleeper and Fliff: their own multiplier). Voids refund. Break-even hit is .56 at factor 1.
| app, season | N | random hit | v2.1 hit / return | engine hit / return | blend hit / return [95%] |
|---|---|---|---|---|---|
| PrizePicks 2024-25 | 20 | .519 | .555 / -0.8 | .549 / -1.8 | .552 / -1.4 [-4.0, 1.4] |
| PrizePicks 2025-26 | 20 | .520 | .563 / +0.6 | .563 / +0.4 | .565 / +0.9 [-1.7, 3.5] |
| PrizePicks 2026-27 | 20 | .516 | .538 / -3.7 | .554 / -1.0 | .547 / -2.2 [-6.8, 2.5] |
| PrizePicks 2026-27 | 5 | .516 | .535 / -4.1 | .581 / +3.5 | .552 / -1.4 [-12.5, 8.6] |
| Underdog 2024-25 | 20 | .521 | .550 / -1.8 | .540 / -3.4 | .548 / -2.1 [-4.8, 0.7] |
| Underdog 2025-26 | 20 | .523 | .560 / 0.0 | .559 / -0.1 | .561 / +0.2 [-2.3, 2.9] |
| Underdog 2026-27, factor 1 only | 20 | .515 | .532 / -4.9 | .542 / -3.1 | .546 / -2.4 [-8.2, 3.3] |
| Underdog 2026-27, any price | 20 | .528 | .795 / -14.3 | .793 / -14.6 | .793 / -14.6 [-17.5, -11.8] |
| Betr 2025-26 | 20 | .518 | .552 / -1.4 | .564 / +0.7 | .560 / -0.1 [-2.9, 2.9] |
| Betr 2026-27 | 20 | .515 | .538 / -3.9 | .542 / -3.1 | .544 / -2.7 [-8.4, 2.7] |
| Pick6 2025-26 | 20 | .516 | .545 / -2.7 | .540 / -3.5 | .540 / -3.5 [-6.0, -0.8] |
| Sleeper 2026-27 | 20 | .516 | .578 / -8.7 | .598 / -5.7 | .599 / -5.9 [-9.9, -1.3] |
| Fliff 2026-27 | 20 | .517 | .583 / -7.2 | .607 / -3.4 | .608 / -3.9 [-8.4, 0.6] |

- **PrizePicks by line kind, blend top 20** (2024-25 / 2025-26 / 2026-27): half-point only -1.8 / +0.2 / -2.1; whole-number only -2.0 / -3.0 / -4.2.
- Whole-number lists beat random by about 2 hit points, half-point lists by about 4.5. The selection skill is mostly on half-point lines.
- **Engine against v2.1:** the top-20 lists share 76-82% of players. The engine is ahead on PrizePicks in 2026-27 (+2.7 points) and behind in 2024-25 (-1.0); both intervals include zero. A few cells exclude zero in each direction, as expected with this many.
- The market ranking is no better: also no interval above zero.
- X2_UNDER_R1 found +4.3% for PrizePicks Unders in 2026-27 and warned that new thin markets carried it. On the ten main props here there is no profit, which agrees with that warning.
- Legs captured before the injury cut-off would let DAY know later news than the line. All 2026-27 legs were captured after it; in 2025-26 about 70% on PrizePicks. Restricting to those legs (`pool = after_cutoff`) changes no conclusion.

## 4. How much history, how often to retrain (2 months of each season, same test rows)
Loss = squared error for minutes, Poisson deviance otherwise. Positive = worse than using everything.
| training data | minutes 25-26 / 26-27 | points | PRA |
|---|---|---|---|
| this season only | +2.15 / +2.80 (MAE +0.17 / +0.19) | +0.090 / +0.094 | +0.123 / +0.120 |
| past seasons only | +0.14 / +0.11 | +0.0077 / +0.0058 | +0.0149 / +0.0081 |
| this season + 1 past | +0.03 / +0.16 | -0.002 / +0.003 | +0.004 / +0.007 |
| recency half-life 90 days instead of 250 | +0.12 / +0.29 | +0.009 / +0.004 | +0.005 / +0.009 |
| no recency weighting | +0.05 / -0.02 | +0.006 / -0.001 | +0.003 / -0.002 |

- **History:** use all seasons. One past season gets nearly everything; a third adds almost nothing. Recency weighting barely matters between 250 days and none; 90 days is worse.
- **Current season:** its past days reach the prediction mainly through the features (updated daily), not through refitting. A model that never saw this season loses only 0.2-0.4% deviance.
- **Retraining:** daily and weekly are not measurably better than monthly (daily minus monthly, points: -0.005 [-0.029, 0.012] and -0.008 [-0.045, 0.014]). In October alone, daily refits looked better for minutes (loss 28-30 against 30-32), on one or two slates a season. Refit monthly; a weekly refit in the first month is reasonable but unproven.
- **Market inputs** (spread and total) add nothing measurable to any target.

## 5. Leak audit
- Every result dated on or after a sampled date was deleted, features rebuilt, models refitted.
- **Current code (core v2.1):** 2026-02-04, 2026-11-20, 2026-12-01: 1,135 rows, 220,190 values, 0 different, refitted predictions identical. 2025-01-15 was identical under v2.0.
- **The stored projections were built with core v2.0, which had a small defect**: a roster-only player with no game yet took his position from a list that included later games. It changed 434 of 174,600 values on the two 2026-27 dates checked. X2_BASELINE_V2.md puts the reach at no more than 390 rows and 68 players, all 2026-27. I did not rebuild for it.
- 500 stored rows with `asof_universe = false` (2024-26) exist only because the player appeared in the box score. Sections 1-3 leave them out where stage `less` is used; stages full and bench include them.

| features (160 CORE + 34 DAY) | why as-of |
|---|---|
| minutes: decayed means (1, 2, 3, 5, 10, 20 games), last game, spread, trend, starter shares, `mp0` | player's games before the date |
| rest, career games, games since a gap, last gap, games missed, season game, new team, `tgame` | earlier games plus tonight's public schedule |
| `g_prev3/5/7/14`, opponent back-to-back and density, travel km, time zones, home, month, playoffs | schedule |
| age, position | static facts |
| `r_*`, `r5/20/80_*`, `l3_*`, `vr_*`, `comp_*`, `e_*`: per-minute rates, last-3 level, volatility, shooting-regressed rates | player's games before the date, league prior through the day before |
| `of_*`, `op_*`: what the opponent allows, overall and to the position | opponent's games before the date |
| team and opponent net margin, pace, mismatch | team games before the date |
| `v_*`: regular minutes missing in the team's last game | last completed game |
| `tp_*`, `to_*`, `tl_*`: recent error of the plain formula by player, opponent, league (target encoding in time order) | rows dated strictly before the date |
| DAY: own status, vacated minutes / shots / assists / rebounds, returning players, rank in the rotation, shares, opponent's missing minutes | last official report published at or before the slate cut-off |

No line, price, spread or total enters CORE or DAY.

## 6. Storage and adoption
| table (nba_research) | content | size |
|---|---|---|
| x2_mlpred_proj | 96,379 player-days, 2024-10-22..2026-12-23. mean[], phi[] = CORE; abs_mean[], abs_phi[] = DAY; status; abs_q10[] = 11 quantiles x 10 per prop of the three-way pool (engine, v2.0 DAY, forest) | 59 MB |
| x2_mlpred_props | array position, distribution, quantile offset | - |
| x2_mlpred_cal | calibration maps by layer, block, prop and size | 0.5 MB |
| x2_mlpred_eval | all result tables | about 2 MB |

P(over) = 1 - G(F(line)), same arithmetic as x2_base2. Ladders rebuilt from these tables reproduce the benchmark of the full run.

**Cost of retraining:** both layers of the latest block took 154 s on the runner (feature build about 45 s more). Models are about 38 MB as text. A daily prediction from stored monthly models was not built or timed.

**Recommendation**
1. Keep v2.1 as the baseline. Do not replace it with this engine.
2. If the baseline team wants the last 0.1-0.3%, take the 50/50 blend as a candidate for the DAY layer, and turnovers from the engine. It means maintaining a second model for a gain that will not show in hit rates.
3. Further model work on the same box-score and injury inputs looks close to exhausted: two independent designs land on the same accuracy. Closing the gap to the line needs new information (confirmed lineups, later news, tracking or play-by-play data).

## 7. Measured, chosen, not verified
- Hyper-parameters were chosen on 2025-01/02 and 2025-12/2026-01; the three-way pool was fixed after the development sample. **The two-way blend was not pre-registered**: I had seen 2026-27 results for its parts and for the blend before recommending it.
- The tables in `stage = full` compare with v2.0, `stage = less` with v2.1. v2.2 is in preparation and was not tested.
- The first version of the line benchmark had a bug in the forest pool (repeated player rows for two apps). Those sections were deleted from `stage = full`; `bench` and `less` do not use the forest.
- Retraining tests use about every tenth slate (1,295 and 675 player-games), so small effects cannot be ruled out.
- Pushes are left out of hit rates. The Betr payout and the older Underdog factor of 1 are assumptions. No slip-level return was run.
- Not tested: playoffs separately, other props, periods.
