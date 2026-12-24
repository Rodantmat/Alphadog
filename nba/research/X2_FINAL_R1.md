# X2 FINAL HP / FINAL SCORE - R1 (research only)

Code: `nba/research_x2_final.py` (blob 61744b37). Run 51626200537 (STAGE=all), results in `nba_research.x2_final_out` (about 8 MB).
Baseline source: `nba_research.x2_base2` (+ `_props`, `_cal`) and `x2_avail_minutes`; set by env BASE_TABLE / BASE_PROPS / BASE_CAL / AVAIL_TABLE. `x2_baseline_v2` did not exist when this ran and is NOT tested.
3,504,861 graded legs had an HP; 3,334,975 form the common evaluation set. Fits are monthly walk-forward (earlier months only).

## 1. Verdict
- Design (c) has the lowest log loss and is calibrated overall. It barely beats the recalibrated market in 2024-25 and 2025-26, and by more in 2026-27.
- On priced legs (a sharp price exists for that line) it adds essentially nothing over the price.
- Its added ranking power is on legs with only a consensus line or no anchor, and on defence props.
- Calibrated on average does not mean calibrated on the legs it picks: legs with score > 0 are over-stated on several app / line types (section 6).

## 2. Designs
- a_core / a_adj: Platt per prop family on the baseline alone (core / availability-adjusted).
- b: market price (or line-anchored market) only, recalibrated. b_r adds a second recalibration.
- c: hierarchical ridge logistic (global, line type x anchor type, then x family), prior = the market alone, lambda 300.
- c_nobase: c without the baseline features (ablation). c_app: c plus per-app intercept and price weight.
- d: LightGBM on top of b. c_r / d_r: with a walk-forward recalibration layer.
- Anchor types: priced (price at this line), ladder (price at another line), consensus (cross-app regular line), none.

| Design | logloss 24-25 | logloss 25-26 | logloss 26-27 | AUC 25-26 | AUC 26-27 | ECE 26-27 | max bucket gap 26-27 |
|---|---|---|---|---|---|---|---|
| a_core | .65305 | .60630 | .61081 | .7153 | .7010 | .0145 | .131 |
| a_adj | .64919 | .60395 | .61004 | .7178 | .7027 | .0119 | .163 |
| b | .64173 | .59549 | .60511 | .7277 | .7072 | - | - |
| b_r | .64167 | .59555 | .60527 | .7276 | .7071 | .0039 | .012 |
| **c** | **.64140** | **.59482** | **.60204** | .7285 | .7124 | .0038 | .020 |
| c_r | .64138 | .59494 | .60220 | .7283 | .7120 | .0040 | .014 |
| c_app | .64140 | .59484 | .60205 | .7284 | .7123 | .0033 | .016 |
| c_nobase | .64186 | .59545 | .60461 | .7277 | .7088 | .0024 | .027 |
| d | .64218 | .59536 | .60312 | .7279 | .7109 | - | - |
| d_r | .64218 | .59544 | .60311 | .7278 | .7107 | .0037 | .019 |

- c gain over b in log loss (day-clustered SE): 24-25 +.00033 (.00013), 25-26 +.00067 (.00011), 26-27 +.00307 (.00018).
- Ablation: of the 26-27 gain, the baseline features carry about .0026 (c .60204 vs c_nobase .60461). In 25-26 about .0006.
- Lambda tried 30 / 300 / 3000 on 2025-07..2026-09: .560567 / .560417 / .560665. The choice is nearly flat.
- Lambda and design choice use data before 2026-10-01 only. c_nobase and c_app were added after I had seen 26-27 results of the first run; neither was chosen.

## 3. Calibration proof (design c, predicted / hit)
| bucket | n 25-26 | pred / hit 25-26 | n 26-27 | pred / hit 26-27 |
|---|---|---|---|---|
| 0-10 | 108,601 | .063 / .064 | 105,431 | .055 / .054 |
| 10-20 | 193,864 | .149 / .145 | 87,908 | .148 / .153 |
| 20-30 | 184,429 | .250 / .249 | 71,904 | .249 / .256 |
| 30-40 | 148,677 | .346 / .342 | 82,643 | .354 / .358 |
| 40-45 | 66,437 | .426 / .423 | 90,156 | .428 / .420 |
| 45-48 | 111,607 | .469 / .468 | 122,700 | .467 / .464 |
| 48-50 | 174,258 | .490 / .489 | 115,984 | .490 / .489 |
| 50-52 | 176,244 | .510 / .511 | 117,855 | .510 / .514 |
| 52-55 | 129,910 | .532 / .532 | 126,445 | .533 / .536 |
| 55-60 | 109,607 | .574 / .572 | 95,245 | .572 / .577 |
| 60-70 | 163,431 | .648 / .643 | 90,893 | .646 / .652 |
| 70-80 | 117,940 | .748 / .744 | 57,128 | .747 / .750 |
| 80-90 | 28,955 | .824 / .816 | 21,472 | .828 / .830 |
| 90+ | 564 | .929 / .911 | 577 | .916 / .896 |

By line type (ECE / max gap), c vs a_adj:

| line type | c 25-26 | c 26-27 | a_adj 26-27 |
|---|---|---|---|
| regular | .002 / .046 | .004 / .011 | .032 / .352 |
| goblin | .003 / .012 | .003 / .023 | .032 / .491 |
| demon | .005 / .008 | .004 / .027 | .017 / .186 |
| higher | - | .017 / .032 | .023 / .145 |
| lower | - | .008 / .058 | .027 / .234 |
| higher_alt | .003 / .026 | .004 / .054 | .026 / .101 |
| lower_alt | .008 / .060 | .016 / .025 | .036 / .098 |

Weakest cells 26-27: UD lower_alt Under ECE .025, UD higher Over .022; PP regular Under/Over have one bucket off by .10 / .07; oreb Under ECE .059 (n 1,083), assists_q1 .044, turnovers Under .042.

## 4. Where ranking power exists (AUC, b -> c, 2026-27)
| line type | priced | ladder | consensus | none |
|---|---|---|---|---|
| regular | .554 -> .554 | .556 -> .554 | .522 -> .563 | - |
| demon | .566 -> .567 | .770 -> .771 | .723 -> .730 | .642 -> .734 |
| goblin | .554 -> .556 | .600 -> .601 | .592 -> .600 | .518 -> .579 |
| higher (UD) | .560 -> .562 | .638 -> .638 | .575 -> .599 | .570 -> .603 |
| lower (UD) | .555 -> .553 | .642 -> .642 | .561 -> .593 | .572 -> .592 |

- 2025-26 consensus / ladder gains are much smaller (regular consensus .529 -> .540).
- Unanchored demons: c_nobase .643, c .734. That gain is the baseline.
- Family (26-27): defence demon .655 -> .753, defence goblin .573 -> .602, "other" goblin .515 -> .557, regular defence .579 -> .636, period .533 -> .567, threes demon .742 -> .750.
- Blind / market-only: regular points, assists, combos, fantasy, rebounds; anything priced.
- By app, regular 26-27: Sleeper .554 -> .568, Fliff .557 -> .570, Fliff SB .555 -> .571, Betr .535 -> .543, PrizePicks .523 -> .534, Underdog .526 -> .532 (within noise).
- Spread retained (sd of HP, 26-27): demon .157 (a_adj .165), goblin .097 (.116), regular .049 (.087). The baseline's extra regular-line spread was over-confidence: a_adj log loss .6955 vs c .6875.

## 5. Final score and ROI matrix
score = HP / break-even - 1, using each leg's own payout break-even (PP power-3, UD standard-3, Sleeper/Fliff 1/multiplier, Betr perfect-3). Flat leg ROI = won / break-even - 1. Matrix: app x line group x prop x side x top 1,2,3,5,7,10,15,20 per day, ranked by HP and by score. Full table: section `matrix` (7,554 cells).

Bands = above break-even AND above shuffled placebo (p95) in both 2025-26 and 2026-27:

| app / group | by HP | by score | also beat same-price placebo (HP / score) |
|---|---|---|---|
| PrizePicks main | 8 of 208 | 8 of 208 | 8 / 8 |
| PrizePicks demon | 4 of 72 | 5 of 72 | 4 / 4 |
| PrizePicks goblin | 0 of 72 | 0 of 72 | 0 / 0 |
| Betr main | 2 of 198 | 2 of 198 | 1 / 1 |
| Underdog main | 0 of 191 | 10 of 191 | 0 / 3 |
| Underdog alt | 0 of 139 | 2 of 139 | 0 / 0 |
| Sleeper, Fliff | not testable (one season) | | |

| band | n 25-26 / 26-27 | legs/day | hit 25-26 / 26-27 | ROI 25-26 / 26-27 |
|---|---|---|---|---|
| PP all-prop Under top20 | 4115 / 1180 | 19.7 / 20 | .560 / .585 | +1.8% / +6.3% |
| PP rebounds Under top7 | 1463 / 413 | 7 / 7 | .572 / .569 | +4.0% / +3.4% |
| PP rebounds Under top5 | 1045 / 295 | 5 / 5 | .566 / .570 | +2.8% / +3.5% |
| PP points Under top5 | 1045 / 295 | 5 / 5 | .553 / .570 | +0.5% / +3.5% |
| PP reb_ast Under top3 | 627 / 177 | 3 / 3 | .553 / .593 | +0.6% / +7.8% |
| PP pts_ast Over top1 | 209 / 59 | 1 / 1 | .593 / .644 | +7.8% / +17.0% |
| PP demon threes Over top3 (HP) | 627 / 177 | 3 / 3 | .477 / .492 | +6.3% / +8.4% |
| PP demon threes Over top5 (HP) | 1045 / 295 | 5 / 5 | .467 / .475 | +3.7% / +5.3% |
| Betr all-prop Under top5 | 885 / 260 | 5 / 5 | .577 / .608 | +4.9% / +10.4% |
| UD all-prop Under top15 (score) | 3133 / 885 | 14.8 / 15 | .556 / .510 | +3.7% / +2.6% |

Read with care: cells are nested and correlated and thousands were searched, so some pass by chance. These are leads, not proven edges. Underdog 2025-26 multipliers are placeholders (1.0), so its 2025-26 ROI is over-stated. PrizePicks demon multipliers are modelled for 2025-26.

## 6. Selected-tail warning (legs with score > 0, design c, predicted / hit / ROI)
| app, line type | season | n | pred / hit | ROI |
|---|---|---|---|---|
| PP regular | 25-26 | 3,697 | .567 / .567 | +3.0% |
| PP regular | 26-27 | 4,696 | .569 / .555 | +0.8% |
| PP demon | 25-26 | 1,803 | .381 / .358 | -2.6% |
| PP demon | 26-27 | 1,003 | .448 / .430 | +0.8% |
| Betr regular | 26-27 | 2,646 | .566 / .563 | +2.3% |
| Sleeper regular | 26-27 | 2,108 | .500 / .466 | -3.2% |
| Fliff regular | 26-27 | 1,811 | .476 / .446 | -2.1% |
| UD regular | 26-27 | 1,434 | .551 / .529 | -1.4% |
| UD higher | 26-27 | 3,059 | .469 / .405 | -9.5% |
| UD higher_alt | 26-27 | 2,856 | .210 / .171 | -8.9% |
| UD lower_alt | 26-27 | 443 | .768 / .700 | -6.1% |

c_app (own price weight per app) does not fix this (UD higher 26-27: .470 / .410, -8.5%). Goblins almost never score above zero.

## 7. Consistency (history mode vs live mode)
| date | legs history / live | matched with HP | max diff HP | max diff score | refit from truncated data |
|---|---|---|---|---|---|
| 2025-01-15 | 4,451 / 4,451 | 4,451 | 0.0 | 0.0 | 1.0e-11 |
| 2026-01-15 | 12,188 / 12,188 | 12,188 | 0.0 | 0.0 | 4.0e-11 |
| 2026-11-15 | 23,715 / 23,715 | 22,790 (rest no HP in both) | 0.0 | 0.0 | 2.4e-11 |

Limit: this proves one code path and no outcome column in live mode. It does not prove the stored inputs were available at snapshot time.

## 8. Recommended final-scoring design
1. HP = design c, lambda 300, refit monthly on earlier months, parameters stored per month (section `params`).
2. score = HP / leg break-even - 1. Rank by score (on Underdog, ranking by HP picks low-payout rungs).
3. Do not treat score > 0 alone as a bet signal on UD higher / alt, Sleeper or Fliff until the tail over-statement is fixed.
4. Needs from the baseline: BASE(game_date, player_id, exp_min, mean real[], phi real[]); BASE_props(prop_id, prop, dist); BASE_cal(prop_id, month, mu_bin, mu_from, g[51]) built walk-forward; availability table (game_date, player_id, cut=2, e_min, x_*); legs with every app's board at the same snapshot.
5. When `x2_baseline_v2` exists: run with BASE_TABLE set to it and compare with this table before adopting. A rerun drops and rewrites `x2_final_out`.

## 9. Measured vs assumed, and not verified
Measured: everything in the tables above.
Assumed: availability "at-line" cut was available before the snapshot; all apps' boards are captured together (the consensus anchor depends on it); `x2_legs` (reconstructed after the fact) matches what was posted.
Data limits (X2_LEGS_CERT): UD placeholder multipliers in 2024-26; PP goblin/demon multipliers modelled or missing in 2024-26; Betr no multipliers; Pick6 constant; Sleeper/Fliff only 2026-27.
Not verified: `x2_baseline_v2`; slip-level payout or leg correlation; independent replication; live timing; X2_PROJ_ERROR.md was not read directly.
