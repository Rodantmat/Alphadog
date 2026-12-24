# X2 projection error: why the baseline does not predict main lines (research only, 2026-12-23)

Script `nba/research_x2_projerr.py` (workflow `nba-research-run.yml`, env `STAGE=sample|all`; sample run 51500980474 = 2026-01-05..18, then full run).
All tables are stored in `nba_research.x2_projerr_out` (`run='all'`, ordered by `ord`; `section` names the table). Only that table was written.

## Method
- Legs: `nba_research.x2_legs`, PrizePicks + Underdog, pre-tip, 2024-10 to 2026-12-21. One row per player/prop/day at the main line (PrizePicks preferred): 254,986 rows with a baseline projection.
- Baseline projection B = line where the `final_hp.baseline_hp` Over ladder crosses 0.5 (82% of rows); otherwise the nearest rung inverted with the player's sd20.
- `anchor` is a projection-based rung centre, not the market line (equals the line on 24% of rows; mean gap 1.60 vs 0.83 to B).
- Raw projection = `baseline_history.proj_min * rate36 / 36` (base props; invalid for threes_made, dropped).
- Box-score stat recomputed from logs equals `x2_legs.stat_actual` on 100% of rows.

## 1. MAE against the actual stat
| prop | n | line | baseline | final | season mean | last-10 mean | B minus line, 95% CI | baseline closer than line | baseline bias | line bias |
|---|---|---|---|---|---|---|---|---|---|---|
| pra | 36306 | 6.239 | 6.741 | 6.245 | 6.715 | 6.672 | +0.470..+0.544 | 44.1% | -1.06 | -0.04 |
| points | 35982 | 5.000 | 5.285 | 5.010 | 5.285 | 5.290 | +0.264..+0.307 | 45.2% | -0.89 | -0.24 |
| pts_reb | 34966 | 5.858 | 6.262 | 5.860 | 6.245 | 6.220 | +0.376..+0.436 | 44.6% | -1.05 | -0.09 |
| pts_ast | 32199 | 5.502 | 5.920 | 5.510 | 5.881 | 5.859 | +0.386..+0.449 | 44.4% | -0.95 | -0.14 |
| reb_ast | 24328 | 2.876 | 3.046 | 2.878 | 3.022 | 3.031 | +0.151..+0.189 | 45.6% | -0.58 | -0.06 |
| rebounds | 23289 | 2.147 | 2.263 | 2.152 | 2.241 | 2.257 | +0.102..+0.130 | 46.1% | -0.47 | -0.07 |
| assists | 14042 | 1.788 | 1.885 | 1.795 | 1.875 | 1.892 | +0.083..+0.110 | 45.6% | -0.37 | -0.13 |
| threes_made | 6361 | 1.170 | 1.187 | 1.155 | 1.169 | 1.187 | 0.000..+0.033 | 49.7% | -0.28 | -0.11 |
| turnovers | 5181 | 1.072 | 1.105 | 1.060 | 1.088 | 1.092 | +0.021..+0.046 | 49.3% | -0.28 | -0.10 |
| stocks | 4798 | 1.101 | 1.130 | 1.096 | 1.117 | 1.135 | +0.015..+0.044 | 50.3% | -0.37 | -0.12 |
| steals | 4264 | 0.787 | 0.780 | 0.780 | 0.796 | 0.799 | -0.015..0.000 | 51.6% | -0.29 | -0.17 |
| fantasy_score | 3229 | 8.102 | 8.658 | 8.259 | 8.419 | 8.481 | +0.41..+0.69 | 44.4% | -1.99 | +0.14 |
| blocks | 2363 | 0.807 | 0.810 | 0.795 | 0.811 | 0.827 | -0.010..+0.019 | 51.5% | -0.39 | -0.19 |

Bias = predicted minus actual. The baseline is no more accurate than a season or last-10 mean, and is worse than the line on every high-volume prop in all three seasons. The final projection sits on the line (mean |F-line| 0.32 vs |B-line| 1.67).

## Side pick from baseline-vs-line disagreement
| size (sd units) | n | hit |
|---|---|---|
| 0-0.1 | 53027 | 50.1% |
| 0.1-0.25 | 71885 | 50.7% |
| 0.25-0.5 | 74363 | 51.4% |
| 0.5-0.75 | 31443 | 52.1% |
| 0.75+ | 18457 | 52.5% (2024-25 50.6, 2025-26 52.6, 2026-27 55.2) |

By stat units: 0-0.5 50.6%, 0.5-1 51.0%, 1-2 51.2%, 2-3 51.6%, 3+ 51.4%. Over leans hit 48.9-51.0%, Under leans 51.0-53.3%. Main-line Over rate is about 48-49%, so the baseline's pick is not better than always taking Under. Season pick hit: baseline 50.7/51.3/51.3, final 51.1/51.6/51.8, market-implied median 51.6/51.4/51.4.

## 2. Causes, ranked by measured size
1. **Minutes.** Baseline `proj_min` MAE 4.74 vs last-5 mean 4.59 and last-10 mean 4.63 (38,874 player-days). The line moves with tonight's minutes change (corr 0.33), the baseline much less (0.13). When the line is 0.5+ sd above B, players play 3.2 min more than projected; 0.5+ sd below, 3.6 min fewer. Hindsight oracle (actual minutes): baseline MAE 3.028 -> 2.660, line 2.861 -> 2.649, so the baseline-line gap nearly closes (0.167 -> 0.011). Minutes surprise explains 24% of baseline error variance (17% of line error). Surprise |6+ min| is 27% of rows and 38% of large misses (lift 1.68); up 6+: 14% of rows, 23% of large misses, pick hit 41.5%.
2. **Teammate absences not carried.** 50+ vacated minutes (37% of rows): B-line -0.24 sd vs -0.07 otherwise; top-quintile vacated usage -0.32 vs -0.09. Actual-line is flat (+0.05 vs +0.03): the line already priced it.
3. **Median set too low.** B-actual -0.9 points / -1.1 PRA while the raw mean projection is only -0.09 on points. Mean baseline P(over) is 0.43-0.46 vs a 0.48 hit rate; about two thirds of leans are Under.
4. **Overconfidence.** Main-line calibration slope of baseline_hp 0.02-0.10 (1.0 = honest), AUC 0.50-0.51, logloss about 0.74 vs 0.693 for a coin. On alternate lines slope 0.1-0.6, AUC 0.52-0.68.
5. **Role changes lag.** min5-min10 >= 4 (4% of rows): B-line -0.41 sd vs -0.12. Started but usually bench (hindsight): -0.54 sd.
6. Little or no effect: back-to-back (small, real in OLS), blowout spread, opponent defense, pace, rest, early season, return from absence, own questionable tag (share of large misses within 1 point of prevalence).

OLS on (actual-line)/sd with every pre-game factor: R2 0.002 (0.003 with market price skew). Little of anything here predicts beyond the line.

## 3. Calibration and blend (main lines)
| predictor (priced, both sides) | 2024-25 slope / AUC / logloss | 2025-26 | 2026-27 |
|---|---|---|---|
| baseline_hp | 0.03 / 0.505 / 0.739 | 0.06 / 0.512 / 0.735 | 0.03 / 0.502 / 0.741 |
| final_hp | 0.08 / 0.509 / 0.698 | 0.32 / 0.510 / 0.693 | 0.05 / 0.499 / 0.694 |
| p_mkt | 1.07 / 0.519 / 0.693 | 0.93 / 0.518 / 0.693 | 1.10 / 0.522 / 0.692 |

Walk-forward blend `a + w_base*logit(baseline) + w_mkt*logit(market)` (172,675 out-of-sample rows):
| group | w_base (se) | w_mkt | logloss change vs market only, 95% CI |
|---|---|---|---|
| ALL | 0.031 (0.012) | 0.96 | -0.00007..+0.00005 |
| points | 0.014 (0.017) | 1.23 | +0.00001..+0.00018 |
| pra | 0.040 (0.016) | 1.33 | -0.00016..+0.00011 |
| pts_reb | 0.019 (0.018) | 1.21 | +0.00009..+0.00037 |
| pts_ast | 0.021 (0.018) | 0.85 | -0.00003..+0.00019 |
| reb_ast | 0.059 (0.025) | 0.53 | -0.00033..+0.00032 |
| rebounds | 0.045 (0.027) | 1.06 | -0.00035..+0.00030 |
| assists | 0.005 (0.033) | 0.58 | +0.00005..+0.00034 |
| threes_made | 0.053 (0.046) | 0.24 | -0.0004..+0.0005 |
| blocks | 0.253 (0.082) | 1.03 | -0.0061..+0.0004 (final: -0.0046..-0.0004) |

The baseline carries essentially no information beyond the market on main lines. Blocks is the only hint (small sample; one of about 40 tests). Situational cuts (role change, single book, big disagreement) show at most -0.0005 logloss with intervals touching zero: noise-level. The market itself is barely better than a coin (0.692-0.693).

## 4. Leak / staleness
- 2026-12-17..22: `board_scored.baseline_hp` (pre-game) differs from the next-day `final_hp.baseline_hp` on 11-57% of legs. Pre-game is baseline_history + `availability_delta` (day-of report), which is not written back.
- On 8,578 graded main lines the pre-game baseline is better (logloss 0.7503 vs rebuilt 0.7543): no sign of leakage; the stored history is staler than live for the baseline.
- `final_hp` is identical pre-game and after (~100%): `score_board_legs.py` step 4b takes final_hp's stored number for exact legs, so the day-of availability adjustment does not reach the final number on those legs.

## Data coverage
- Whole-number lines (30% of PrizePicks regular legs in 2024-25) have 0% rows in `final_hp`; they are priced in `final_hp_derived` (not analysed here, except through the ladder median).
- Half-line regular coverage: 98-99% in 2024-26; 2026-27 PrizePicks 91%, Underdog 69% (13,396 of 19,296).

## Not verified
- Whether rating/recipe constants (`classification_ladder_v12`, LL0 monthly coefficients, calibration offsets) were fitted on the games they score. The recipe label says two-season certified, so some in-sample advantage is likely.
- Why 2026-27 Underdog coverage is 69%.
- Causes are associations; "POST" factors and the minutes oracle use post-game data and are ceilings, not achievable gains.
