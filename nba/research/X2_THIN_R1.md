# X2 THIN R1: projection and distribution for thin, derived and period markets (research only, 2026-12-24)

Script `nba/research_x2_thin.py` (imports `research_x2_base2.py`, unchanged). Workflow `nba-research-run.yml`.
Runs: sample 51641417875 (STAGE=sample, writes nothing), full 51644636546 (STAGE=all, 1,065 s). Every number below is from the full run.

## Verdict
- On box-score outcomes the x2_base2 baseline is already close to honest on these stats. At lines near the median and one step away, slopes are mostly 0.9-1.1, and where it says 70%+ it hits what it says (dev 78.4% stated / 78.4% hit; hold 78.5 / 78.9).
- So the "predicted 75%, hit 60%" problem is NOT a distribution fault. It appears only against posted lines: the line knows things the box history does not, and ranking by disagreement with it selects the model's errors. Better projections did not change it (appendix).
- The real gain is small. Period props: MAE +0.1 to -0.8% (dev), -0.2 to -0.7% (hold), log score better on most. Full-game shot volume: -0.0 to -0.6%. Rebounds, steals, personal fouls: nothing.
- Fantasy score: the joint simulation improves the log score, but probabilities AT LINES are not better (slightly worse in dev). Not adopted.

## What was compared
- base = stored `x2_base2` mean/phi with its monthly calibration maps (refit monthly).
- new = this script. Models refit twice a season (October, January), so it is handicapped against base, not helped.
- Rows: every stored player-day that was played (conditional on playing). dev = 2024-25 + 2025-26 (53,074), hold = 2026-27 to 12-22 (9,083). 2023-24 is warm-up.
- Choice of mean variant and distribution per stat used dev only, so dev figures are optimistic. Hold is clean for the per-stat choice, with two caveats: the fantasy candidate list was widened after I saw the sample run (dev and hold printed), and the adoption rule was written after seeing the full run (it uses dev only).
- Adoption rule (`x2_thin_props.adopt`): dev log-score interval entirely below 0; fantasy excluded because of the line calibration. Of the adopted, oreb, stl and blk show NO gain in hold.
- Intervals: day-block bootstrap, 1,000 draws, new minus base.

## Components (mean: % change in Poisson deviance against a GBM with base features on the SAME folds; negative = better)
| component | dev | hold | verdict |
|---|---|---|---|
| (a) opponent/own missed shots, ORB/DRB tendencies, team share, teammate board competition | oreb -0.00 to -0.02, dreb +0.01 to -0.04 | oreb -0.03 to -0.06, dreb +0.04 to -0.09 | no useful gain |
| (b) opponent turnover / rim profile, foul rate, teammate competition (steals, blocks) | within 0.04 | within 0.07 | no useful gain |
| (b) zero-inflated NB | same as plain NB fitted by rate level | same | zero inflation adds nothing for stl/blk/oreb; the count dispersion already covers zeros |
| (c) usage share and teammate shot competition (fga, fgm, fg2a, fg2m) | -0.05 to -0.09 | -0.26 to -0.36 | keep |
| (c) all component blocks together (shot volume) | -0.08 to -0.13 | -0.11 to -0.41 | keep |
| (c) makes = attempts x shrunk percentage, then corrected | fg3m -0.37, fg2m -0.10, ftm -0.10, fgm -0.05 | fg3m -0.20, fg2m -1.32, fgm -0.76, ftm +0.03 | keep for fg3m, fg2m, ftm (inside a 50/50 average with base) |
| (c) compound-binomial variance for makes | worse than direct | worse | drop |
| (d) Gaussian copula vs independent components | log score better | better | copula needed; pure simulation still loses to base gamma on 2024-25; blend + recalibration wins on log score only |
| (e) player period share of minutes/production, quarter minutes pattern, blowout proxy from team net margin | -0.47% vs stored (mean of 24) | -0.42% | keep: the main gain |
| (e) full-game mean x player share only | +0.14% | +0.11% | drop |
| (e) PIT recalibration on period distributions | about 0.018 log-score points better | 0.004-0.021 better | keep where picked |
| (f) minutes mixture (9 nodes) instead of NB dispersion GBM | about 0.005 better on periods, 0.0002 on stl/blk | 0.0004-0.006 better | keep: cheap, small |
| (g) half-lives {3..160}, shrinkage {10..1200} | only fg3a moves (HL 10, K 10; formula dev -0.67%) | - | the old grid was already enough for 40 of 41 |

No market line or spread is used; blowout dependence comes from the as-of team net-margin difference.

## Picks by stat
| stat | mean | distribution | adopt |
|---|---|---|---|
| oreb | avg_best_stored | nb_gbm | yes |
| dreb | avg_best_stored | nb_gbm | no |
| stl | base2_stored | minutes_mix | yes |
| blk | gbm+lineup | minutes_mix | yes |
| fga | gbm+all | nb_gbm+pit | no |
| fgm | avg_best_stored | nb_gbm+pit | no |
| fg2a | gbm+all | nb_gbm+pit | no |
| fg2m | avg_best_stored | minutes_mix | yes |
| fg3a | gbm+all | nb_gbm | yes |
| fg3m | avg_best_stored | minutes_mix | yes |
| fta | avg_best_stored | zinb_level+pit | no |
| ftm | avg_best_stored | zinb_level+pit | no |
| pf | avg_best_stored | minutes_mix+pit | no |
| reb | avg | nb_gbm | no |
| fantasy | sum of parts | avg_sim_base2+pit | no |
| pts_q1 | gbm_period+base_feats | zinb_level+pit | no |
| reb_q1 | gbm_period_feats | minutes_mix | yes |
| ast_q1 | gbm_period_feats | minutes_mix | yes |
| fg3m_q1 | gbm_period_feats | minutes_mix | yes |
| pts_q2 | gbm_period_feats | zinb_level+pit | no |
| reb_q2 | gbm_period_feats | minutes_mix | yes |
| ast_q2 | gbm_period_feats | minutes_mix | yes |
| fg3m_q2 | gbm_period_feats | minutes_mix | yes |
| pts_q3 | gbm_period+base_feats | zinb_level+pit | no |
| reb_q3 | gbm_period_feats | minutes_mix | yes |
| ast_q3 | gbm_period+base_feats | minutes_mix | yes |
| fg3m_q3 | gbm_period_feats | minutes_mix | yes |
| pts_q4 | gbm_period+base_feats | zinb_level+pit | no |
| reb_q4 | gbm_period_feats | minutes_mix+pit | yes |
| ast_q4 | gbm_period_feats | minutes_mix+pit | yes |
| fg3m_q4 | gbm_period+base_feats | zinb_level | yes |
| pts_h1 | gbm_period_feats | zinb_level+pit | yes |
| reb_h1 | gbm_period_feats | minutes_mix | yes |
| ast_h1 | gbm_period_feats | minutes_mix | yes |
| fg3m_h1 | gbm_period_feats | minutes_mix | yes |
| pts_h2 | avg_best_stored | zinb_level+pit | yes |
| reb_h2 | gbm_period_feats | minutes_mix+pit | yes |
| ast_h2 | gbm_period_feats | nb_gbm | yes |
| fg3m_h2 | gbm_period_feats | minutes_mix | yes |

Mean names: `base2_stored` = keep base2 mean; `gbm+X` = base GBM features plus block X; `avg_best_stored` = 0.5 new + 0.5 base2; `gbm_period_feats` / `+base_feats` = period model; `formula` not picked anywhere.

## Scorecard, dev (2024-25 + 2025-26)
| stat | n | MAE base / new | MAE diff 95% | bias base / new | log score base / new | diff 95% | CRPS % | adopt |
|---|---|---|---|---|---|---|---|---|
| oreb | 53074 | 0.8716 / 0.8716 | [-0.0002, 0.0001] | +0.004 / +0.004 | 1.2894 / 1.2888 | [-0.0009, -0.0002] | -0.03 | yes |
| dreb | 53074 | 1.5766 / 1.5763 | [-0.0005, 0.0001] | +0.026 / +0.026 | 1.9819 / 1.9815 | [-0.0007, 0.0001] | -0.01 | no |
| stl | 53074 | 0.7359 / 0.7359 | [0.0000, 0.0000] | +0.002 / +0.002 | 1.1598 / 1.1589 | [-0.0014, -0.0005] | -0.05 | yes |
| blk | 53074 | 0.5296 / 0.5288 | [-0.0010, -0.0005] | +0.005 / +0.002 | 0.8258 / 0.8248 | [-0.0014, -0.0005] | -0.10 | yes |
| fga | 53074 | 2.8190 / 2.8177 | [-0.0033, 0.0008] | +0.034 / +0.061 | 2.6177 / 2.6189 | [0.0003, 0.0023] | -0.01 | no |
| fgm | 53074 | 1.7924 / 1.7924 | [-0.0006, 0.0004] | +0.017 / +0.017 | 2.1223 / 2.1233 | [0.0005, 0.0015] | +0.02 | no |
| fg2a | 53074 | 2.0249 / 2.0231 | [-0.0034, -0.0003] | +0.019 / +0.035 | 2.2259 / 2.2265 | [-0.0003, 0.0014] | +0.04 | no |
| fg2m | 53074 | 1.4106 / 1.4082 | [-0.0034, -0.0015] | +0.013 / +0.012 | 1.8274 / 1.8262 | [-0.0021, -0.0004] | -0.15 | yes |
| fg3a | 53074 | 1.5343 / 1.5292 | [-0.0066, -0.0036] | +0.034 / +0.015 | 1.8971 / 1.8944 | [-0.0034, -0.0019] | -0.26 | yes |
| fg3m | 53074 | 0.9140 / 0.9137 | [-0.0008, 0.0001] | +0.009 / +0.014 | 1.3377 / 1.3352 | [-0.0031, -0.0018] | -0.20 | yes |
| fta | 53074 | 1.6408 / 1.6387 | [-0.0026, -0.0017] | +0.002 / -0.011 | 1.7068 / 1.7111 | [0.0030, 0.0059] | +0.03 | no |
| ftm | 53074 | 1.3580 / 1.3548 | [-0.0039, -0.0027] | +0.004 / +0.001 | 1.5580 / 1.5574 | [-0.0014, 0.0003] | -0.09 | no |
| pf | 53074 | 1.0665 / 1.0664 | [-0.0004, 0.0001] | -0.012 / -0.015 | 1.6166 / 1.6176 | [0.0002, 0.0019] | -0.01 | no |
| reb | 53074 | 1.9197 / 1.9198 | [-0.0002, 0.0003] | +0.031 / +0.031 | 2.1870 / 2.1866 | [-0.0007, 0.0001] | -0.02 | no |
| fantasy | 53074 | 7.7969 / 7.7958 | [-0.0017, -0.0004] | +0.106 / +0.096 | 3.6593 / 3.6388 | [-0.0234, -0.0175] | +0.06 | no |
| pts_q1 | 53074 | 2.0088 / 2.0050 | [-0.0055, -0.0020] | -0.006 / -0.000 | 1.9080 / 1.9073 | [-0.0024, 0.0015] | -0.10 | no |
| reb_q1 | 53074 | 0.8488 / 0.8464 | [-0.0033, -0.0015] | +0.006 / +0.007 | 1.2899 / 1.2870 | [-0.0038, -0.0020] | -0.33 | yes |
| ast_q1 | 53074 | 0.6282 / 0.6234 | [-0.0056, -0.0041] | -0.001 / +0.001 | 0.9883 / 0.9844 | [-0.0048, -0.0030] | -0.54 | yes |
| fg3m_q1 | 53074 | 0.4309 / 0.4300 | [-0.0012, -0.0006] | +0.000 / +0.001 | 0.6858 / 0.6834 | [-0.0029, -0.0018] | -0.33 | yes |
| pts_q2 | 53074 | 2.1106 / 2.1028 | [-0.0095, -0.0061] | +0.007 / +0.004 | 1.9455 / 1.9478 | [0.0008, 0.0040] | -0.21 | no |
| reb_q2 | 53074 | 0.8784 / 0.8754 | [-0.0036, -0.0025] | +0.005 / -0.000 | 1.3202 / 1.3174 | [-0.0035, -0.0021] | -0.29 | yes |
| ast_q2 | 53074 | 0.6376 / 0.6344 | [-0.0038, -0.0026] | +0.005 / +0.006 | 0.9907 / 0.9876 | [-0.0038, -0.0024] | -0.37 | yes |
| fg3m_q2 | 53074 | 0.4268 / 0.4273 | [0.0001, 0.0008] | +0.003 / +0.006 | 0.6682 / 0.6660 | [-0.0028, -0.0016] | -0.30 | yes |
| pts_q3 | 53074 | 2.1063 / 2.0997 | [-0.0086, -0.0047] | -0.002 / -0.001 | 1.9224 / 1.9214 | [-0.0025, 0.0008] | -0.21 | no |
| reb_q3 | 53074 | 0.8559 / 0.8547 | [-0.0019, -0.0007] | +0.005 / +0.008 | 1.2838 / 1.2819 | [-0.0025, -0.0012] | -0.29 | yes |
| ast_q3 | 53074 | 0.6286 / 0.6251 | [-0.0042, -0.0028] | -0.000 / +0.002 | 0.9747 / 0.9717 | [-0.0038, -0.0023] | -0.41 | yes |
| fg3m_q3 | 53074 | 0.4227 / 0.4220 | [-0.0011, -0.0003] | +0.002 / +0.005 | 0.6667 / 0.6636 | [-0.0037, -0.0025] | -0.36 | yes |
| pts_q4 | 53074 | 2.3315 / 2.3306 | [-0.0027, 0.0010] | +0.013 / +0.034 | 1.9167 / 1.9219 | [0.0031, 0.0076] | -0.09 | no |
| reb_q4 | 53074 | 0.9356 / 0.9342 | [-0.0020, -0.0007] | +0.008 / +0.011 | 1.3283 / 1.3275 | [-0.0016, -0.0000] | -0.23 | yes |
| ast_q4 | 53074 | 0.6376 / 0.6332 | [-0.0050, -0.0037] | +0.002 / -0.002 | 0.9643 / 0.9616 | [-0.0034, -0.0020] | -0.39 | yes |
| fg3m_q4 | 53074 | 0.4148 / 0.4143 | [-0.0009, -0.0001] | +0.002 / +0.002 | 0.6424 / 0.6405 | [-0.0024, -0.0012] | -0.24 | yes |
| pts_h1 | 53074 | 2.9719 / 2.9614 | [-0.0132, -0.0079] | +0.005 / +0.004 | 2.4788 / 2.4631 | [-0.0173, -0.0141] | -0.24 | yes |
| reb_h1 | 53074 | 1.2514 / 1.2489 | [-0.0033, -0.0017] | +0.013 / +0.010 | 1.7188 / 1.7164 | [-0.0031, -0.0017] | -0.25 | yes |
| ast_h1 | 53074 | 0.9133 / 0.9098 | [-0.0045, -0.0025] | +0.004 / +0.007 | 1.3619 / 1.3586 | [-0.0043, -0.0025] | -0.39 | yes |
| fg3m_h1 | 53074 | 0.6174 / 0.6158 | [-0.0021, -0.0012] | +0.003 / +0.006 | 0.9800 / 0.9774 | [-0.0034, -0.0020] | -0.29 | yes |
| pts_h2 | 53074 | 3.2868 / 3.2816 | [-0.0070, -0.0035] | +0.024 / +0.036 | 2.5436 / 2.5304 | [-0.0150, -0.0116] | -0.12 | yes |
| reb_h2 | 53074 | 1.3209 / 1.3186 | [-0.0034, -0.0013] | +0.012 / +0.022 | 1.7585 / 1.7562 | [-0.0032, -0.0015] | -0.24 | yes |
| ast_h2 | 53074 | 0.9294 / 0.9256 | [-0.0047, -0.0029] | +0.004 / -0.000 | 1.3611 / 1.3589 | [-0.0030, -0.0014] | -0.28 | yes |
| fg3m_h2 | 53074 | 0.6282 / 0.6261 | [-0.0027, -0.0015] | +0.006 / +0.008 | 0.9684 / 0.9654 | [-0.0036, -0.0023] | -0.33 | yes |

## Scorecard, hold-out (2026-27)
| stat | n | MAE base / new | MAE diff 95% | bias base / new | log score base / new | diff 95% | CRPS % | adopt |
|---|---|---|---|---|---|---|---|---|
| oreb | 9083 | 0.8807 / 0.8806 | [-0.0002, 0.0002] | -0.012 / -0.012 | 1.3095 / 1.3095 | [-0.0007, 0.0006] | +0.02 | yes |
| dreb | 9083 | 1.5026 / 1.5019 | [-0.0011, -0.0004] | +0.072 / +0.069 | 1.9285 / 1.9283 | [-0.0011, 0.0007] | -0.01 | no |
| stl | 9083 | 0.7172 / 0.7172 | [0.0000, 0.0000] | +0.017 / +0.017 | 1.1324 / 1.1330 | [-0.0003, 0.0015] | +0.03 | yes |
| blk | 9083 | 0.5147 / 0.5148 | [-0.0003, 0.0005] | +0.007 / +0.008 | 0.8104 / 0.8110 | [0.0000, 0.0010] | +0.06 | yes |
| fga | 9083 | 2.6975 / 2.6920 | [-0.0074, -0.0033] | +0.131 / +0.127 | 2.5730 / 2.5721 | [-0.0016, -0.0001] | -0.06 | no |
| fgm | 9083 | 1.7510 / 1.7501 | [-0.0020, -0.0000] | +0.122 / +0.119 | 2.0820 / 2.0814 | [-0.0011, -0.0001] | -0.05 | no |
| fg2a | 9083 | 1.9417 / 1.9327 | [-0.0121, -0.0061] | +0.120 / +0.100 | 2.1726 / 2.1708 | [-0.0031, -0.0005] | -0.18 | no |
| fg2m | 9083 | 1.3730 / 1.3650 | [-0.0103, -0.0057] | +0.096 / +0.089 | 1.7829 / 1.7801 | [-0.0045, -0.0012] | -0.44 | yes |
| fg3a | 9083 | 1.5000 / 1.4956 | [-0.0083, -0.0010] | +0.012 / +0.001 | 1.8823 / 1.8807 | [-0.0034, 0.0002] | -0.25 | yes |
| fg3m | 9083 | 0.9031 / 0.9015 | [-0.0024, -0.0008] | +0.007 / +0.008 | 1.3276 / 1.3253 | [-0.0037, -0.0009] | -0.20 | yes |
| fta | 9083 | 1.6771 / 1.6757 | [-0.0021, -0.0006] | +0.075 / +0.071 | 1.7306 / 1.7306 | [-0.0019, 0.0020] | +0.06 | no |
| ftm | 9083 | 1.3872 / 1.3857 | [-0.0034, 0.0007] | +0.076 / +0.073 | 1.5793 / 1.5790 | [-0.0023, 0.0018] | -0.03 | no |
| pf | 9083 | 1.1033 / 1.1032 | [-0.0003, 0.0001] | -0.008 / -0.008 | 1.6551 / 1.6550 | [-0.0016, 0.0015] | +0.01 | no |
| reb | 9083 | 1.8465 / 1.8464 | [-0.0006, 0.0004] | +0.062 / +0.059 | 2.1482 / 2.1486 | [-0.0005, 0.0013] | +0.02 | no |
| fantasy | 9083 | 7.5694 / 7.5698 | [-0.0008, 0.0016] | +0.437 / +0.435 | 3.6292 / 3.5983 | [-0.0406, -0.0222] | +0.00 | no |
| pts_q1 | 9083 | 1.9506 / 1.9473 | [-0.0079, 0.0014] | +0.103 / +0.098 | 1.8687 / 1.8645 | [-0.0075, -0.0010] | -0.02 | no |
| reb_q1 | 9083 | 0.8361 / 0.8328 | [-0.0050, -0.0016] | +0.018 / +0.017 | 1.2649 / 1.2624 | [-0.0040, -0.0010] | -0.41 | yes |
| ast_q1 | 9083 | 0.6286 / 0.6256 | [-0.0043, -0.0016] | +0.012 / +0.014 | 0.9781 / 0.9748 | [-0.0049, -0.0015] | -0.42 | yes |
| fg3m_q1 | 9083 | 0.4293 / 0.4268 | [-0.0034, -0.0018] | +0.011 / +0.009 | 0.6745 / 0.6717 | [-0.0042, -0.0015] | -0.34 | yes |
| pts_q2 | 9083 | 2.0815 / 2.0738 | [-0.0113, -0.0036] | +0.073 / +0.048 | 1.9078 / 1.9070 | [-0.0036, 0.0023] | -0.07 | no |
| reb_q2 | 9083 | 0.8570 / 0.8542 | [-0.0045, -0.0012] | +0.003 / +0.006 | 1.2916 / 1.2888 | [-0.0043, -0.0013] | -0.31 | yes |
| ast_q2 | 9083 | 0.6220 / 0.6194 | [-0.0039, -0.0012] | +0.015 / +0.013 | 0.9684 / 0.9654 | [-0.0045, -0.0015] | -0.41 | yes |
| fg3m_q2 | 9083 | 0.4207 / 0.4197 | [-0.0019, -0.0002] | -0.000 / -0.002 | 0.6628 / 0.6610 | [-0.0033, -0.0002] | -0.19 | yes |
| pts_q3 | 9083 | 2.0907 / 2.0811 | [-0.0143, -0.0043] | +0.084 / +0.058 | 1.8863 / 1.8788 | [-0.0106, -0.0046] | -0.22 | no |
| reb_q3 | 9083 | 0.8330 / 0.8297 | [-0.0050, -0.0016] | +0.020 / +0.017 | 1.2552 / 1.2528 | [-0.0040, -0.0008] | -0.33 | yes |
| ast_q3 | 9083 | 0.6172 / 0.6131 | [-0.0055, -0.0027] | +0.009 / +0.009 | 0.9638 / 0.9599 | [-0.0055, -0.0024] | -0.50 | yes |
| fg3m_q3 | 9083 | 0.4164 / 0.4146 | [-0.0023, -0.0011] | -0.001 / -0.003 | 0.6586 / 0.6567 | [-0.0033, -0.0007] | -0.24 | yes |
| pts_q4 | 9083 | 2.2763 / 2.2720 | [-0.0081, -0.0006] | +0.019 / +0.001 | 1.8816 / 1.8852 | [0.0005, 0.0069] | +0.05 | no |
| reb_q4 | 9083 | 0.9138 / 0.9112 | [-0.0043, -0.0007] | +0.007 / -0.002 | 1.3048 / 1.3041 | [-0.0025, 0.0013] | -0.16 | yes |
| ast_q4 | 9083 | 0.6286 / 0.6265 | [-0.0032, -0.0010] | +0.006 / +0.004 | 0.9438 / 0.9418 | [-0.0036, -0.0005] | -0.26 | yes |
| fg3m_q4 | 9083 | 0.4095 / 0.4075 | [-0.0026, -0.0013] | -0.001 / -0.002 | 0.6352 / 0.6335 | [-0.0029, -0.0004] | -0.32 | yes |
| pts_h1 | 9083 | 2.9396 / 2.9257 | [-0.0211, -0.0061] | +0.195 / +0.149 | 2.4437 / 2.4282 | [-0.0197, -0.0114] | -0.10 | yes |
| reb_h1 | 9083 | 1.2155 / 1.2121 | [-0.0055, -0.0014] | +0.026 / +0.025 | 1.6883 / 1.6864 | [-0.0034, -0.0005] | -0.24 | yes |
| ast_h1 | 9083 | 0.9093 / 0.9059 | [-0.0051, -0.0015] | +0.027 / +0.027 | 1.3465 / 1.3426 | [-0.0052, -0.0025] | -0.43 | yes |
| fg3m_h1 | 9083 | 0.6146 / 0.6115 | [-0.0043, -0.0019] | +0.012 / +0.008 | 0.9723 / 0.9695 | [-0.0045, -0.0013] | -0.26 | yes |
| pts_h2 | 9083 | 3.2067 / 3.1963 | [-0.0147, -0.0064] | +0.115 / +0.089 | 2.5045 / 2.4928 | [-0.0156, -0.0082] | -0.11 | yes |
| reb_h2 | 9083 | 1.2835 / 1.2791 | [-0.0067, -0.0019] | +0.028 / +0.018 | 1.7269 / 1.7237 | [-0.0048, -0.0015] | -0.26 | yes |
| ast_h2 | 9083 | 0.9114 / 0.9063 | [-0.0066, -0.0039] | +0.021 / +0.013 | 1.3383 / 1.3347 | [-0.0049, -0.0025] | -0.44 | yes |
| fg3m_h2 | 9083 | 0.6144 / 0.6114 | [-0.0044, -0.0017] | -0.003 / -0.006 | 0.9562 / 0.9539 | [-0.0040, -0.0005] | -0.31 | yes |

By season and minutes tier (<20, 20-28, 28+), with median-forecast MAE and PIT deviation: `x2_thin_eval`, section `scorecard_full`.

## Calibration slope of P(under) at common lines (base / new; 1.0 = honest)
Lines are floor(base mean)+0.5 and one step either side (fantasy step 3). Slopes on low counts and tails are noisy. Tails (+-2 steps), Brier and stated-vs-hit: section `line_calibration_full`.
| stat | dev med-step | dev med | dev med+step | hold med-step | hold med | hold med+step |
|---|---|---|---|---|---|---|
| oreb | 1.00 / 1.00 | 1.01 / 0.98 | 1.00 / 0.98 | 1.04 / 1.05 | 0.90 / 0.88 | 0.96 / 0.93 |
| dreb | 1.02 / 0.97 | 1.03 / 1.04 | 0.96 / 1.01 | 1.01 / 0.99 | 1.02 / 1.03 | 1.04 / 1.04 |
| stl | 0.89 / 0.93 | 0.98 / 0.99 | 0.95 / 0.99 | 1.13 / 1.18 | 1.04 / 1.04 | 1.03 / 1.00 |
| blk | 0.82 / 0.84 | 1.02 / 1.03 | 1.01 / 1.03 | 1.06 / 0.97 | 0.99 / 0.99 | 1.00 / 1.00 |
| fga | 0.91 / 0.86 | 0.88 / 0.86 | 0.93 / 0.91 | 1.04 / 1.04 | 1.01 / 1.00 | 1.07 / 1.05 |
| fgm | 0.98 / 0.91 | 1.01 / 0.99 | 0.96 / 0.92 | 1.04 / 1.05 | 1.01 / 1.03 | 1.10 / 1.12 |
| fg2a | 0.93 / 0.88 | 0.97 / 0.91 | 0.99 / 0.94 | 1.26 / 1.29 | 1.01 / 1.03 | 1.06 / 1.07 |
| fg2m | 1.01 / 1.00 | 1.03 / 1.07 | 0.97 / 1.03 | 1.07 / 1.15 | 0.98 / 1.11 | 1.02 / 1.10 |
| fg3a | 1.03 / 1.01 | 1.06 / 1.13 | 0.98 / 0.98 | 0.99 / 1.00 | 1.14 / 1.13 | 1.02 / 0.97 |
| fg3m | 0.94 / 0.99 | 1.02 / 1.04 | 0.99 / 1.06 | 0.98 / 0.97 | 0.99 / 0.97 | 0.93 / 0.96 |
| fta | 1.08 / 1.17 | 1.27 / 1.06 | 0.92 / 0.82 | 1.21 / 1.19 | 1.08 / 0.98 | 0.80 / 0.76 |
| ftm | 1.00 / 1.06 | 1.17 / 1.06 | 0.95 / 0.88 | 0.88 / 0.95 | 0.99 / 0.97 | 0.82 / 0.81 |
| pf | 0.99 / 0.98 | 0.95 / 0.98 | 0.97 / 1.00 | 0.98 / 0.97 | 0.90 / 0.90 | 1.00 / 0.99 |
| reb | 1.04 / 1.01 | 1.01 / 1.04 | 0.98 / 1.00 | 1.11 / 1.08 | 0.97 / 0.96 | 1.03 / 1.02 |
| fantasy | 0.87 / 0.64 | 0.92 / 0.85 | 0.92 / 0.85 | 1.48 / 1.39 | 1.07 / 1.09 | 1.13 / 1.14 |
| pts_q1 | 1.11 / 0.99 | 1.11 / 0.94 | 0.94 / 0.77 | 1.15 / 1.01 | 1.09 / 0.93 | 0.90 / 0.78 |
| reb_q1 | 1.01 / 1.01 | 1.03 / 1.03 | 0.97 / 1.00 | 1.16 / 1.14 | 1.05 / 1.03 | 1.05 / 1.07 |
| ast_q1 | 0.99 / 1.01 | 1.02 / 0.98 | 0.97 / 0.99 | 0.84 / 0.87 | 1.02 / 1.02 | 0.91 / 0.92 |
| fg3m_q1 | 0.46 / 1.26 | 1.05 / 1.06 | 0.98 / 1.01 | - | 1.00 / 0.98 | 0.92 / 0.99 |
| pts_q2 | 1.26 / 1.14 | 1.03 / 0.92 | 1.00 / 0.89 | 1.50 / 1.28 | 1.09 / 1.00 | 0.99 / 0.92 |
| reb_q2 | 1.05 / 0.98 | 1.02 / 1.03 | 0.96 / 1.01 | 0.97 / 0.90 | 0.96 / 0.95 | 0.94 / 0.95 |
| ast_q2 | 1.06 / 1.02 | 1.04 / 1.00 | 1.01 / 1.01 | 0.82 / 0.92 | 1.05 / 1.05 | 0.98 / 1.05 |
| fg3m_q2 | - | 1.02 / 1.02 | 1.02 / 1.07 | - | 1.04 / 1.03 | 0.99 / 1.05 |
| pts_q3 | 1.09 / 1.02 | 1.09 / 0.96 | 0.92 / 0.80 | 1.16 / 1.07 | 1.06 / 0.96 | 0.96 / 0.85 |
| reb_q3 | 0.99 / 1.02 | 1.02 / 1.04 | 0.95 / 0.99 | 1.07 / 1.04 | 1.02 / 1.01 | 1.04 / 1.05 |
| ast_q3 | 1.04 / 1.03 | 0.98 / 0.96 | 0.97 / 1.00 | 1.23 / 1.18 | 1.01 / 1.00 | 1.03 / 1.01 |
| fg3m_q3 | 0.63 / 0.62 | 1.02 / 1.01 | 0.98 / 1.02 | - | 1.07 / 1.06 | 1.01 / 1.07 |
| pts_q4 | 1.27 / 1.08 | 0.94 / 0.75 | 0.97 / 0.86 | 1.59 / 1.38 | 1.09 / 0.94 | 1.22 / 1.10 |
| reb_q4 | 1.10 / 1.03 | 0.94 / 0.97 | 0.95 / 0.98 | 1.23 / 1.42 | 1.11 / 1.04 | 1.04 / 0.99 |
| ast_q4 | 0.79 / 0.82 | 1.01 / 0.98 | 1.00 / 0.97 | 1.17 / 1.04 | 1.05 / 1.06 | 1.11 / 1.13 |
| fg3m_q4 | - | 0.99 / 1.01 | 1.02 / 1.03 | - | 1.07 / 1.02 | 1.09 / 1.14 |
| pts_h1 | 1.03 / 0.89 | 1.01 / 0.90 | 1.02 / 0.92 | 1.10 / 0.81 | 0.94 / 0.79 | 0.99 / 0.92 |
| reb_h1 | 1.01 / 1.01 | 1.05 / 1.09 | 1.00 / 1.06 | 0.94 / 0.91 | 0.97 / 1.03 | 1.02 / 1.05 |
| ast_h1 | 1.02 / 1.03 | 1.03 / 0.99 | 0.99 / 0.95 | 0.98 / 1.07 | 1.13 / 1.11 | 0.94 / 0.97 |
| fg3m_h1 | 0.92 / 0.98 | 1.03 / 1.04 | 0.99 / 1.06 | 1.17 / 1.14 | 0.99 / 0.97 | 0.99 / 1.04 |
| pts_h2 | 0.85 / 0.85 | 0.94 / 0.88 | 0.96 / 0.96 | 0.95 / 1.22 | 1.08 / 1.28 | 1.20 / 1.31 |
| reb_h2 | 0.96 / 0.96 | 0.92 / 0.94 | 0.96 / 0.99 | 1.06 / 1.01 | 1.02 / 1.03 | 1.04 / 1.01 |
| ast_h2 | 1.04 / 1.00 | 1.00 / 0.99 | 0.98 / 0.92 | 1.13 / 1.06 | 1.00 / 1.03 | 1.06 / 1.07 |
| fg3m_h2 | 0.89 / 0.93 | 1.03 / 1.01 | 1.02 / 1.03 | 0.77 / 0.86 | 1.02 / 1.01 | 1.15 / 1.10 |

## Formulas (for merging into the one code path)
Inputs are only games dated strictly before the slate; `mp` = base2 expected minutes; `rs`, `of`, `ofp`, `R` = base2 shrunk rate, opponent factors and recency rates.
1. Full-game mean: `mu0 = mp * rs * (of+ofp)/2`; `mu = mu0 * exp(GBM)`, Poisson, offset log(mu0), 150 trees, 10 leaves, lr .03, sample weight 0.5^(age_days/500). Features: base2 rate-GBM features with half-lives {3,5,10,20,40,80,160}, plus blocks:
   - team (`team_features`): team sums decayed with half-life 12 games (x0.35 at a new season), shrunk with 4 games of the pre-2023-12 league mean, for own and opponent, "for" and "against".
   - player (`player_features`): ratios of decayed sums (half-lives 15 and 60 games, x0.5 at a new season) with fixed shrink constants: share of available rebounds, share of team FGA/FTA, stl per opp possession, blk per opp 2PA, fouls drawn and committed per 36, 3PA rate, FT rate, 2P/3P/FT%.
   - lineup (`competition`): sum over the other as-of candidates of the same team-game of mp * rate, and the player's fraction.
   - makes: `comp = mu_attempts * pct`; second GBM with offset log(comp).
2. Period mean: `share = (decayed stat_period + K*league share)/(decayed stat_full + K)`, half-life 60, K = 100 pts, 50 reb, 40 ast, 20 fg3m; `mu1 = full-game mean * share`; `mu = mu1 * exp(GBM)` with offset log(mu1). Feature list: `X1` (and `X2`) in the script. h2 = full game minus first half, overtime included.
3. Distribution (CDF on integers):
   - `nb_gbm`: NB with r = mu/(phi-1), p = 1/phi; phi from a gamma GBM on (y-mu)^2/mu.
   - `minutes_mix`: average over 9 nodes q_j of NB(mu*q_j, phi). q_j = quantiles (j+.5)/9 of actual/expected minutes in earlier months, scaled to mean 1, by `min_cell` = 3*bin(mp: 12,18,24,30) + bin(min_sd: 4, 6.5). phi by 6 mu-cells, maximum likelihood.
   - `zinb_level`: `P(Y<=k) = pi + (1-pi) NB(k; mu/(1-pi), phi)`, (phi, pi) by 6 mu-cells.
   - `+pit`: `F' = G(F)`, G = 51-point map by mu quartile/decile bin, earlier months only (same as base2).
   - P(over L) = (1 - F'(floor L)) / (1 - F'(floor L) + F'(below L)) (push removed).
4. Fantasy (kept for reference, not adopted): 2,000 copula draws of pts, reb, ast, stl, blk, tov; score = pts + 1.2 reb + 1.5 ast + 3 stl + 3 blk - tov; 50/50 with the base gamma, then PIT.

## Storage (89 MB total)
| table | content |
|---|---|
| x2_thin_proj | game_date, player_id, game_id, asof_universe, exp_min, min_cell, mean[39], phi[39], pi[39]; 89,344 rows, 2024-10-22..2026-12-22 |
| x2_thin_props | prop_id (array index is prop_id+1), prop, dist, method, base2_prop_id, grid_k, adopt |
| x2_thin_cal | prop_id, month, mu_bin, mu_from, n, g[51] |
| x2_thin_params | minute_nodes by month and cell (prop_id -1); fantasy correlation matrices |
| x2_thin_fantasy | calibrated fantasy CDF per player-day (k = P(score < k+.5)) |
| x2_thin_eval | every result table as JSON (section, row_no, data) |

Merge into baseline v2 as a version bump: take only props with `adopt`, port `player_features`, `team_features`, `competition`, the period GBM and the mixture / ZINB CDFs into `x2_bv2_core.py`. v2 does not yet read these tables; the fitted GBMs are not saved. My comparison is against the x2_base2 prototype, not against x2_baseline_v2, so re-run the same scorecard after porting.

## Leak audit
Truncation test (features rebuilt with every game on or after the date removed; 2025-03-05, 2026-01-15, 2026-12-04): team and player blocks, 63,963 values, 0 different. base2's own features were tested the same way in X2_BASE2_R1 (550,346 values, 0 different).

| feature group | why as-of |
|---|---|
| minutes, rates, opponent factors, context | base2 (see its audit) |
| team blocks, player ratios, period shares | last state strictly before the date; league prior from games before 2023-12-01 only |
| lineup competition | predicted minutes x as-of rate of as-of candidates; no actual participation |
| expected minutes, mixture nodes, dispersion, calibration maps, copula correlation | fitted on earlier folds or months only |
| blowout proxy | team net margin before the date; no spread |
| position | static fact from x2_signals_player |

Not strictly clean: half-lives and shrinkage are tuned on games before 2025-10-01, which includes dev season 2024-25 (as in base2). The fixed shrink constants in `player_features` were set by hand, not tuned. `asof_universe = false` rows take the team from the box score. The competition block and period GBM matrices were not separately truncation-tested.

## APPENDIX - NOT A TEST (these lines have already been studied)
Regular lines, PrizePicks and Underdog, markets in this study, side the model picks, by decile of stated confidence (predicted -> actual):

| app | model | decile 1 | 5 | 8 | 9 | 10 |
|---|---|---|---|---|---|---|
| PrizePicks | base | 50.5 -> 49.7 | 54.8 -> 51.9 | 59.8 -> 55.2 | 62.8 -> 55.3 | 70.7 -> 54.5 |
| PrizePicks | new | 50.5 -> 49.3 | 54.8 -> 52.6 | 59.7 -> 55.0 | 62.7 -> 55.7 | 70.5 -> 54.4 |
| Underdog | base | 50.6 -> 49.9 | 56.1 -> 54.0 | 62.5 -> 58.1 | 66.0 -> 62.2 | 75.0 -> 67.7 |
| Underdog | new | 50.6 -> 50.4 | 56.1 -> 53.1 | 62.2 -> 58.6 | 65.7 -> 60.9 | 74.7 -> 68.6 |

Underdog hit rates include skewed-payout lines and say nothing about profit. No fix for the top of the ranking was achieved here; shrinking toward the line would need the line as an input, which this study excludes.

## Not verified
- Fantasy scale for Betr and Fliff (repo docs confirm 1/1.2/1.5/3/3/-1 for PrizePicks, Underdog, Sleeper only).
- How each app grades overtime, and a player who skips a quarter.
- The stored tables were spot-checked (one player-day), not recomputed independently.
