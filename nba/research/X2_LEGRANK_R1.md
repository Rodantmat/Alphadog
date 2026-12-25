# X2 LEGRANK R1: ranking models trained directly on the outcome of posted legs (research only, NBA)

## PRE-REGISTRATION (committed after the dev run 51686754933, BEFORE this study loaded any 2026-27 leg)
Script `nba/research_x2_legrank.py` (commit fc139d55). STAGE=dev loads nothing after 2026-06-30. Development = scored months 2024-12 .. 2026-01, validation = 2026-02 .. 06.
**Contamination.** 2026-27 has been read by many earlier studies for other rankers (base, base_v2, market, final HP), and I have read their results and the season totals of
W / L by app and side. It is blind only for the outcome-trained models here.

**What dev + validation say.** No outcome-trained model beats the plain baseline ranking on PrizePicks or Betr, LESS or MORE. On Underdog LESS a few are slightly ahead.
No registered rule has a paired interval above zero over development + validation together; a few cells do in one window only
(PrizePicks LESS `p_gbmo` top 3 in 2024-25, Underdog LESS `p_gbmo` top 15-20 in validation), out of several hundred cells. Expected in 2026-27: no rule beats base after correction.

**Selection rule (written down before choosing):** a (app, side, model, N) enters only if, in BOTH development and validation, its ROI is above zero and above the baseline
ranking's on the same pool. Baseline v2 day ranking (`v2`) also passes on Underdog and PrizePicks LESS, but it is not an outcome-trained model and X2_DEPTH_R1 has already read its
2026-27 result (it did not hold); it is reported as a reference, not registered. Ten rules qualify after dropping near-duplicates (same model, adjacent N); no MORE rule and no PrizePicks or Betr rule deeper than 3 legs qualifies.
Test: one-sided day-bootstrap p for ROI > 0 and for ROI > base at the same N, each Holm-corrected over the ten.

```json PREREG
[{"id":"G1","app":"underdog","side":"u","model":"p_lr","N":20},
{"id":"G2","app":"underdog","side":"u","model":"p_lr","N":5},
{"id":"G3","app":"underdog","side":"u","model":"pm_gbmo","N":20},
{"id":"G4","app":"underdog","side":"u","model":"pm_gbmo","N":30},
{"id":"G5","app":"underdog","side":"u","model":"own:a_gbmo","N":15},
{"id":"G6","app":"underdog","side":"u","model":"own:a_lr","N":20},
{"id":"G7","app":"prizepicks","side":"u","model":"p_gbmo","N":3},
{"id":"G8","app":"prizepicks","side":"u","model":"p_lr","N":3},
{"id":"G9","app":"betr","side":"u","model":"p_lr","N":3},
{"id":"G10","app":"underdog","side":"u","model":"own:a_rank","N":3}]
```

| id | ROI dev / validation % | minus base dev / validation, points |
|---|---|---|
| G1 | +1.9 / +4.5 | +0.3 / +3.1 |
| G2 | +5.6 / +6.3 | +0.3 / +5.5 |
| G3 | +2.6 / +3.1 | +1.0 / +1.7 |
| G4 | +2.3 / +2.3 | +0.0 / +2.1 |
| G5 | +3.2 / +4.3 | +0.9 / +2.1 |
| G6 | +3.0 / +1.8 | +1.4 / +0.4 |
| G7 | +7.2 / +3.6 | +5.2 / +1.4 |
| G8 | +4.3 / +6.9 | +2.3 / +4.6 |
| G9 | +7.6 / +4.2 | +6.5 / +3.3 |
| G10 | +6.7 / +4.3 | +2.2 / +0.7 |

Models: `p_` pooled over apps, `a_` one model per app, `lr` ridge logistic, `gbmo` boosting on top of the recalibrated baseline, `rank` LambdaRank, `pm_` = `gbmo` plus the strict sportsbook price.
2026-27 models are refit at the start of each month on all earlier dates, the same as in development.

---

# RESULTS (single read of 2026-27, run 51689927327, doc commit 6b1477f0, 2026-10-20 .. 12-22)

## Verdict
1. **Nothing beats the plain baseline ranking.** None of the 10 registered rules passes, neither ROI above zero nor better than base (all Holm p >= .085). Nothing is proposed for the forward tracker.
2. **The depth does not extend.** Beyond rank 10 no trained model has a band that is positive in both dev + validation and 2026-27 by more than scatter; in dev + validation its ranks 21-40 lose money on every app.
3. **Training on outcomes with the line as input finds very little signal.** AUC .509-.523 in development and validation. Log loss is WORSE than the recalibrated baseline over
   development + validation (-12e-4 for boosting, -16e-4 for logistic). In 2026-27 boosting is slightly better on Sleeper (+12e-4, se 4) and Fliff (+18e-4, se 4), not on PrizePicks, Underdog or Betr, and top-N does not follow.
4. **What is worth keeping is only the recalibration** (intercept and slope on the baseline probability): it repairs log loss, but does not change the order where all legs pay the same.
5. The trained lists are different legs (12-47% overlap with base top 20 on PrizePicks, Underdog and Betr) of the same or lower quality, still mostly 2-4 hit points above random legs. They are not a filter for bad base legs either (not tested as one).

## Registered rules, 2026-27 (LESS, 60 days; Betr 53)
| id | rule | n | hit % | ROI % [95%] | random legs % | minus base [95%] | Holm: ROI > 0 | Holm: > base |
|---|---|---|---|---|---|---|---|---|
| G1 | Underdog p_lr 20 | 1,118 | 52.8 | -1.6 [-6.8, 3.5] | -3.7 | -4.6 [-10.3, 1.0] | 1.0 | 1.0 |
| G2 | Underdog p_lr 5 | 281 | 49.8 | -7.0 [-18.5, 3.5] | -3.5 | -6.4 [-19.6, 7.2] | 1.0 | 1.0 |
| G3 | Underdog pm_gbmo 20 | 1,127 | 55.5 | +3.5 [-1.9, 8.6] | -3.7 | +0.6 [-5.1, 6.3] | .93 | 1.0 |
| G4 | Underdog pm_gbmo 30 | 1,625 | 54.5 | +1.6 [-3.2, 6.3] | -3.9 | +0.5 [-3.7, 4.8] | 1.0 | 1.0 |
| G5 | Underdog a_gbmo 15 | 848 | 53.1 | -1.3 [-8.3, 5.6] | -3.6 | -4.1 [-10.7, 2.6] | 1.0 | 1.0 |
| G6 | Underdog a_lr 20 | 1,116 | 54.2 | +0.9 [-5.1, 6.4] | -3.7 | -2.0 [-8.8, 4.8] | 1.0 | 1.0 |
| G7 | PrizePicks p_gbmo 3 | 160 | 60.0 | +9.0 [-5.5, 22.7] | -6.5 | -2.5 [-19.5, 14.1] | .97 | 1.0 |
| G8 | PrizePicks p_lr 3 | 156 | 56.4 | +2.5 [-10.9, 15.3] | -6.5 | -9.0 [-24.9, 7.6] | 1.0 | 1.0 |
| G9 | Betr p_lr 3 | 142 | 54.2 | -1.5 [-15.5, 12.4] | -6.2 | -1.2 [-19.8, 17.9] | 1.0 | 1.0 |
| G10 | Underdog a_rank 3 | 174 | 56.9 | +6.2 [-8.9, 20.5] | -3.5 | +18.8 [3.2, 34.6] | 1.0 | .085 |

G10's gap comes from a bad base top 3 (-12.6%), not from a good list. 7 of 10 rules are below base.
Whole grid (exploratory, all models, N, both sides): paired interval above base / below base: dev 0 / 75 of 273, validation 6 / 39 of 294, 2026-27 8 / 87 of 651; mean difference -3.0, -1.8, -2.6 points.

## Method in short
- **Data.** 1 row per date, app, player, prop, line; both sides kept. Regular, non-alternate, playable legs with `x2_settle_legs` status. Two full seasons of PrizePicks and Underdog, Betr from 2025-11-23, plus 2026-27; Sleeper and Fliff exist only in 2026-27.
- **Label.** W = 1, L = 0. Ties, voids (including the early-exit MORE voids of PrizePicks, Betr, Sleeper) and ungraded legs are not trained on; ties and voids keep their rank slot and return the stake.
- **Pool and rank.** Legs with an availability-adjusted baseline probability; the best leg per player, then top N; Sleeper and Fliff classifiers and base ranked by probability / break-even, LambdaRank by raw score. Break-even: PrizePicks and Betr .5503, Underdog .5358 / modifier, Sleeper and Fliff 1 / multiplier.
- **base** = the known ranking (`p_adj`, base2 with availability). **v2** = `x2_baseline_v2_rows` formula **v2.2**, not certified; layer D only when its cut-off is at or before the leg's board time (91 / 66-69 / 100% of legs by season), else layer C; `src=3` rows excluded.
- **Features: 137.** a baseline 13, b line-relative, c board, d the app's own earlier results, e player context (38), f strict sportsbook price (2, only in `pm_`). Spread and total left out (no time stamp in the table). Other apps' lines only if captured no later than 5 s after this board, so Sleeper sees none and PrizePicks sees Sleeper and Underdog.
- **Models.** Ridge logistic, LightGBM classifier (`gbm`), the same on the recalibrated baseline as offset (`gbmo`), LambdaRank per app-day. LESS and MORE separate. Pooled (`p_`) and per app (`a_`). Expanding monthly refits (MORE: two-monthly in dev). Settings fixed, not tuned.
- **Leak check.** Four dates rebuilt with all results of that date and later removed: 594,032 values, 0 different. The baseline and signal tables themselves were not re-audited.

## Model quality, LESS, all apps pooled (AUC / log-loss gain in 1e-4 against a coin flip / against the recalibrated baseline)
| model | dev | validation | 2026-27 |
|---|---|---|---|
| base raw | .516 / -105 / -111 | .511 / -116 / -126 | .539 / -67 / -87 |
| base recalibrated | .512 / +5 / 0 | .511 / +10 / 0 | .539 / +20 / 0 |
| p_lr | .512 / -20 / -25 | .523 / +16 / +6 | .530 / +17 / -4 |
| p_gbm | .514 / -14 / -19 | .517 / +9 / -1 | .537 / +28 / +7 |
| p_gbmo | .515 / -14 / -19 | .522 / +15 / +5 | .537 / +27 / +6 |
| p_rank | .510 / - / - | .509 / - / - | .534 / - / - |
| pm_gbmo (with strict price) | .515 / -20 / -25 | .521 / +13 / +3 | .542 / +32 / +12 |

Per app in 2026-27 (AUC base / p_gbmo / p_rank): PrizePicks .526 / .524 / .524, Underdog .522 / .526 / .526, Betr .518 / .518 / .520, Sleeper .554 / .548 / .546, Fliff .555 / .553 / .544.
MORE is the same picture: 2026-27 AUC base .541, p_gbmo .542, p_lr .535. Per-app models are worse than pooled ones. Calibration: base's top tenth says .685 and hits .522; p_gbmo's says .580 and hits .543 (dev + validation).

## Top N, LESS
Cell: ROI % [95%]; for base also hit and random-leg hit / ROI; for models the difference from base [95%].
| app | N | ranking | dev | validation | 2026-27 |
|---|---|---|---|---|---|
| PrizePicks | 10 | base | +2.6 [-1.1, 6.4]; hit 56.5, random 52.1 / -5.3 | +3.1 [-2.3, 8.9]; hit 56.7, random 52.1 / -5.2 | +8.8 [0.7, 16.6]; hit 59.9, random 51.4 / -6.5 |
| PrizePicks | 10 | p_lr | +1.1 [-2.4, 4.7]; -1.5 [-5.8, 2.6] | +4.3 [-0.6, 9.4]; +1.3 [-4.8, 7.2] | +3.3 [-4.1, 10.8]; -5.4 [-15.6, 4.0] |
| PrizePicks | 10 | p_gbmo | +2.4 [-0.9, 5.7]; -0.3 [-4.8, 4.2] | +3.4 [-2.0, 8.9]; +0.3 [-7.3, 7.4] | +7.1 [0.7, 14.2]; -1.6 [-10.7, 7.1] |
| PrizePicks | 10 | p_rank | +0.5 [-3.2, 4.3]; -2.1 [-7.1, 2.8] | +1.3 [-3.7, 6.4]; -1.7 [-8.0, 4.1] | +6.1 [-0.9, 12.5]; -2.6 [-11.1, 5.3] |
| PrizePicks | 20 | base | +1.4 [-1.1, 3.9]; hit 55.8, random 52.0 / -5.5 | +2.9 [-0.6, 6.6]; hit 56.6, random 52.2 / -5.2 | +4.9 [0.1, 9.4]; hit 57.8, random 51.4 / -6.5 |
| PrizePicks | 20 | p_lr | -0.1 [-2.5, 2.3]; -1.5 [-4.4, 1.3] | +0.7 [-2.8, 4.5]; -2.3 [-6.3, 1.7] | +3.0 [-1.5, 7.7]; -1.9 [-7.7, 4.0] |
| PrizePicks | 20 | p_gbmo | -0.3 [-2.8, 2.2]; -1.7 [-4.5, 1.1] | +3.7 [0.2, 7.0]; +0.8 [-3.4, 4.9] | +5.6 [0.7, 10.5]; +0.6 [-4.5, 5.9] |
| PrizePicks | 20 | p_rank | -0.6 [-3.2, 2.1]; -2.0 [-5.2, 1.2] | +0.4 [-3.7, 4.9]; -2.5 [-6.6, 1.5] | +3.3 [-1.1, 7.5]; -1.6 [-7.0, 3.9] |
| Underdog | 10 | base | +3.8 [0.2, 7.4]; hit 55.6, random 52.2 / -2.6 | +4.3 [-1.1, 9.7]; hit 55.9, random 53.0 / -1.1 | +4.3 [-3.9, 12.2]; hit 56.0, random 51.7 / -3.5 |
| Underdog | 10 | p_lr | +2.2 [-1.4, 5.9]; -1.6 [-5.9, 2.5] | +5.0 [-0.6, 10.0]; +0.7 [-4.7, 6.2] | -3.7 [-11.4, 4.1]; -8.0 [-17.2, 1.5] |
| Underdog | 10 | p_gbmo | +1.9 [-1.6, 5.6]; -1.9 [-6.0, 2.4] | +6.9 [1.5, 12.4]; +2.6 [-2.9, 8.4] | +1.2 [-5.9, 8.4]; -3.1 [-12.3, 6.5] |
| Underdog | 10 | p_rank | +1.8 [-2.1, 5.3]; -2.0 [-6.8, 2.9] | +2.8 [-2.5, 8.2]; -1.5 [-7.0, 4.2] | +1.2 [-6.2, 8.6]; -3.2 [-13.5, 6.7] |
| Underdog | 20 | base | +1.6 [-0.8, 4.2]; hit 54.4, random 52.1 / -2.8 | +1.4 [-2.5, 5.2]; hit 54.3, random 52.8 / -1.5 | +2.9 [-3.3, 9.0]; hit 55.2, random 51.7 / -3.7 |
| Underdog | 20 | p_lr | +1.9 [-0.5, 4.4]; +0.3 [-2.5, 3.0] | +4.5 [0.5, 8.6]; +3.1 [-0.3, 6.6] | -1.6 [-6.8, 3.5]; -4.6 [-10.3, 1.0] |
| Underdog | 20 | p_gbmo | +0.8 [-1.7, 3.4]; -0.9 [-3.6, 1.9] | +5.8 [1.7, 9.7]; +4.4 [0.5, 7.9] | -1.8 [-7.1, 3.3]; -4.7 [-10.4, 0.7] |
| Underdog | 20 | p_rank | +1.0 [-1.6, 3.6]; -0.6 [-3.8, 2.4] | +2.4 [-1.2, 6.1]; +1.0 [-2.4, 4.4] | +1.6 [-3.5, 6.7]; -1.3 [-7.5, 4.9] |
| Betr | 10 | base | +0.1 [-7.5, 7.5]; hit 55.1, random 51.4 / -6.6 | +5.3 [0.6, 10.3]; hit 58.0, random 52.6 / -4.4 | +1.9 [-5.7, 9.2]; hit 56.1, random 51.6 / -6.2 |
| Betr | 10 | p_lr | -3.4 [-9.7, 2.9]; -3.5 [-11.6, 4.6] | +0.7 [-4.7, 5.9]; -4.6 [-10.5, 1.0] | +5.8 [-2.6, 14.1]; +3.9 [-6.7, 14.9] |
| Betr | 10 | p_gbmo | -1.0 [-8.4, 6.5]; -1.1 [-9.5, 7.2] | +1.9 [-4.0, 7.7]; -3.4 [-9.8, 2.7] | +2.6 [-5.1, 10.7]; +0.7 [-9.0, 10.5] |
| Betr | 10 | p_rank | -2.7 [-10.7, 5.5]; -2.8 [-11.9, 6.6] | -0.1 [-5.9, 5.9]; -5.4 [-11.4, 0.2] | +1.4 [-5.9, 8.6]; -0.5 [-8.7, 9.0] |
| Betr | 20 | base | +3.5 [-1.2, 8.2]; hit 56.9, random 51.4 / -6.6 | +1.3 [-2.5, 4.9]; hit 55.8, random 52.5 / -4.6 | -0.4 [-5.3, 4.7]; hit 54.8, random 51.6 / -6.2 |
| Betr | 20 | p_lr | +0.2 [-4.6, 4.7]; -3.3 [-8.4, 1.5] | +1.4 [-2.9, 5.7]; +0.1 [-4.6, 4.6] | +5.4 [-0.2, 11.3]; +5.8 [-0.1, 12.1] |
| Betr | 20 | p_gbmo | +0.2 [-5.0, 6.0]; -3.3 [-8.9, 2.7] | +0.2 [-3.8, 4.3]; -1.2 [-5.7, 3.4] | +1.0 [-4.2, 6.5]; +1.4 [-4.8, 7.5] |
| Betr | 20 | p_rank | +0.5 [-4.9, 6.1]; -3.0 [-8.5, 2.5] | +1.2 [-2.8, 5.2]; -0.2 [-4.1, 3.8] | +0.6 [-4.8, 6.0]; +1.0 [-4.6, 7.0] |
| Sleeper | 10 | base | - | - | -4.4 [-11.2, 2.2]; hit 52.3, random 51.4 / -9.0 |
| Sleeper | 10 | p_lr | - | - | -9.0 [-19.2, 1.3]; -4.6 [-16.1, 7.7] |
| Sleeper | 10 | p_gbmo | - | - | -7.9 [-18.3, 1.4]; -3.5 [-15.2, 7.9] |
| Sleeper | 10 | p_rank | - | - | -2.0 [-8.2, 4.4]; +2.5 [-7.6, 11.9] |
| Sleeper | 20 | base | - | - | -2.6 [-7.3, 1.9]; hit 53.5, random 51.4 / -9.0 |
| Sleeper | 20 | p_lr | - | - | -8.7 [-15.1, -2.0]; -6.0 [-13.3, 1.4] |
| Sleeper | 20 | p_gbmo | - | - | -6.9 [-13.5, -0.8]; -4.3 [-11.5, 2.1] |
| Sleeper | 20 | p_rank | - | - | -1.0 [-5.2, 3.3]; +1.7 [-4.7, 7.7] |
| Fliff | 10 | base | - | - | +3.5 [-2.7, 9.3]; hit 54.3, random 51.3 / -6.8 |
| Fliff | 10 | p_lr | - | - | +0.5 [-10.5, 11.0]; -3.0 [-14.7, 8.7] |
| Fliff | 10 | p_gbmo | - | - | -3.7 [-14.7, 6.4]; -7.2 [-19.2, 3.8] |
| Fliff | 10 | p_rank | - | - | +0.6 [-7.5, 8.5]; -2.9 [-12.2, 6.1] |
| Fliff | 20 | base | - | - | +1.4 [-4.0, 6.5]; hit 53.3, random 51.3 / -6.8 |
| Fliff | 20 | p_lr | - | - | -6.4 [-14.3, 1.1]; -7.8 [-16.1, -0.0] |
| Fliff | 20 | p_gbmo | - | - | -5.4 [-13.3, 1.8]; -6.8 [-15.5, 0.9] |
| Fliff | 20 | p_rank | - | - | -0.2 [-5.3, 4.6]; -1.7 [-8.4, 4.9] |

MORE: no trained list is profitable in both dev and validation at N = 10 or more on any app; base MORE beats them there on PrizePicks and Betr.

## Depth by rank band, LESS, ROI %
| app | period | model | 1-5 | 6-10 | 11-15 | 16-20 | 21-30 | 31-40 | 41-60 |
|---|---|---|---|---|---|---|---|---|---|
| PrizePicks | dev+val | base | 2.9 | 2.6 | 1.3 | 0.4 | -0.4 | -0.5 | 0.2 |
| | | p_gbmo | 5.7 | -0.4 | -1.0 | -1.1 | -4.2 | -4.7 | -1.1 |
| | | p_lr | 3.1 | 0.9 | -1.7 | -2.1 | -2.7 | -3.5 | -4.8 |
| | 2026-27 | base | 6.6 | 10.9 | -1.1 | 3.4 | -0.9 | 8.5 | 0.7 |
| | | p_gbmo | 8.1 | 6.2 | 1.8 | 6.3 | 3.6 | 5.8 | -5.9 |
| Underdog | dev+val | base | 4.1 | 3.8 | -1.0 | -0.9 | 1.9 | -0.6 | 0.2 |
| | | p_gbmo | 3.7 | 3.0 | 0.3 | 1.6 | -1.1 | -3.8 | 0.6 |
| | | p_lr | 5.8 | 0.1 | 4.5 | -0.1 | -0.6 | -1.8 | -1.6 |
| | 2026-27 | base | -0.6 | 9.4 | -0.5 | 3.5 | -3.2 | -3.6 | -0.9 |
| | | p_gbmo | 6.0 | -3.5 | 1.1 | -11.2 | -0.1 | 2.7 | -3.0 |
| Betr | dev+val | base | 4.9 | 1.9 | -2.4 | 4.5 | -0.9 | 1.4 | -2.3 |
| | | p_gbmo | -1.0 | 2.6 | 0.0 | -1.0 | -1.4 | -7.2 | 0.6 |
| | 2026-27 | base | 8.4 | -4.4 | -7.7 | 2.5 | 6.4 | -4.9 | 2.3 |
| | | p_gbmo | 1.4 | 3.8 | 3.6 | -5.0 | 1.0 | 0.8 | -0.9 |

## Which features matter (LESS, `gbmo`, change in pooled AUC when a group is removed)
Coarser refits: about quarterly in dev, one fit before 2026-10 for 2026-27.
| group removed | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| none (AUC) | .5155 | .5169 | .5291 |
| a baseline | -.0019 | -.0021 | -.0036 |
| b line-relative | -.0034 | +.0002 | -.0004 |
| c board | -.0006 | +.0021 | +.0009 |
| d app's own history | -.0003 | +.0009 | -.0016 |
| e player context | -.0037 | -.0043 | +.0038 |

- Only the baseline group helps in every season. Player context takes 62% of the split gain, helps in the first two seasons and hurts in the third. Line-relative features helped in 2024-25 only. **No group carries a gain through all three seasons**, and top-N differences between variants are noise.
- Baseline plus the app's own history is the best small set in 2026-27 (log loss +6e-4 on the recalibrated baseline) but was behind it in 2024-25 (-21e-4) and 2025-26 (-6e-4).

## Stability
- **Season transfer, one fit, AUC base / logistic / boosting / LambdaRank.** 2024-25 to 2025-26: .514 / .517 / .514 / .507. Both seasons to 2026-27: .539 / .523 / .529 / .531. Top 20 LESS against base: 2025-26 -1.6 / -1.0 / -1.5 (PrizePicks), +0.8 / +0.1 / -0.6 (Underdog), -1.9 / -3.0 / -3.1 (Betr); 2026-27 -1.0 / -1.8 / -1.0, -3.6 / -1.4 / +0.3, +3.1 / +2.7 / +2.1.
- **New markets (props an app posted only from 2026-27).** Top 20 LESS ROI, old / new props: PrizePicks base +0.4 / +8.5, p_gbmo +0.4 / +10.2; Betr base -6.1 / +2.5, p_gbmo -1.2 / +1.7, p_lr -0.8 / +8.0; Underdog base +2.1 / +4.3, p_gbmo -5.5 / +1.8. The 2026-27 profit of every ranking, base included, sits in new markets on PrizePicks and Betr. The models had no history of these props, so this is not something they learned.
- **Whole / half lines, top 20 LESS** (dev, validation, 2026-27). PrizePicks base half -0.3 / +3.4 / +5.1, whole +4.6 / +1.6 / +4.7; p_gbmo half -0.2 / +5.6 / +5.3, whole -0.5 / -0.7 / +6.3. No stable difference. Half lines only, re-ranked: base -1.0 / +0.6 / +0.6, p_gbmo -0.8 / +2.6 / +1.5.
- **Priced / unpriced (strict), top 20 LESS.** PrizePicks base -1.1 / +3.3 / -2.4 and +4.9 / +2.4 / +6.5; p_gbmo -1.2 / +6.0 / -4.5 and +1.1 / +1.3 / +6.8. Unpriced legs did better again for base; the models do not change that.
- **Sleeper and Fliff.** Every probability model is worse than base when ranked by probability / break-even: shrinking probabilities toward one half makes long multipliers look good. The recalibrated baseline alone shows the same loss (Sleeper top 20 -8.8 against -2.6). Do not rank these apps by a shrunken probability over break-even.

## Goblin, demon, modifier and alternate lines (never trained on; 5th, 15th, 25th of each month)
MORE, AUC base / p_gbmo: PrizePicks demon .619-.753 / .523-.735 (hit 22-25%), goblin .578-.616 / .526-.587 (hit 67-68%); Betr alternates .773-.783 / .756-.762; Sleeper alternates .830 / .816; Underdog modifier lines .540-.661 / .519-.629.
The leg models are worse than the baseline on all of these. No return was computed (multipliers are partly modelled).

## Seen after the read, not evidence
`pm_gbmo` (boosting with the strict price) LESS is above zero in all three windows on PrizePicks top 10 (+2.6 / +3.3 / +13.9) and Underdog top 10 and 20 (+3.7 / +5.3 / +6.6; +2.6 / +3.1 / +3.5), but level with base in dev and validation and with every paired interval spanning zero. On Betr it is behind base (-6.2, -7.4 points at N = 10 in dev and validation). It is not proposed for tracking.

## Measured, assumed, not verified
- **Measured:** all tables, day-clustered bootstrap (2,000 draws), flat single legs.
- **Assumed:** break-evens above; Underdog 2024-26 modifiers are 1.0 placeholders; injury `_w_tzfix` columns are cut at the slate window, which in 2026-27 falls after the PrizePicks, Underdog and Sleeper boards on about half of the dates, by up to about 6 minutes (a small lookahead that could only help the models); availability uses one median board time per game; a baseline row of another app-day is never used.
- **Not verified:** other hyper-parameters; slips and correlation; baseline v2.2 certification; whether the trained scores work as a veto on base legs; 2026-12-23 (no baseline rows in the pool); spread and total as inputs.
- **Correction of the brief:** X2_MODEL_R1 had already trained a boosting model on leg outcomes, pooled over unique legs with the market price as offset, and found no money value. New here: app-specific line history, board context, no-price models, a ranking loss, and settlement by official rules.
- 2026-27 season totals by app and side were visible to me before the read (also in X2_SETTLE_R1).

## Files and tables
| object | content | size |
|---|---|---|
| `nba/research_x2_legrank.py` | code, STAGE=dev or final | 51 KB |
| `nba_research.x2_legrank_out` | all results by stage and section | 17 MB |
| `nba_research.x2_legrank_scores` | top-30 legs per app, side, day of every scorer: 227,712 dev + 70,762 final rows | 55 MB |

Runs: 51686754933 (dev, 20 min), 51689927327 (final). Two of three allowed runs used.
