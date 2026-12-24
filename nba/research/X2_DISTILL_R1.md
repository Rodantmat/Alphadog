# X2 DISTILL R1: what the posted line knows that baseline v2 does not (research only, 2026-12-24)

Script `nba/research_x2_distill.py` (workflow `nba-research-run.yml`). Tables `nba_research.x2_distill_out` (results, JSON by section), `x2_distill_pred`.
Ran on baseline **v2.1** (the table had been rebuilt from v2.0 before the run; v2.x is not certified).

## PRE-REGISTRATION (written after the STAGE=dev run, BEFORE this study reads any 2026-27 game)
STAGE=dev loads nothing dated 2026-07-01 or later. Development = 2024-25 (scored from 2024-12) + 2025-26 to 2026-01-31. Validation = rest of 2025-26.
Other studies have read 2026-27 before; it is untouched by this study, not pristine.

**Frozen.** `mu_new = mu + a x predicted gap`, walk-forward monthly LightGBM, 150 rounds, a chosen on development log loss: **a = 0.75 for all four**.
| name | target | inputs | use |
|---|---|---|---|
| ownY | actual - baseline (no line anywhere) | own data only | candidate for baseline v2.x |
| own | line - baseline | own data only | task item (i); uses past lines as training target |
| hist | line - baseline | own data + earlier lines, gaps and results of the same player | candidate for the final-score layer |
| full | line - baseline | hist + spread/total + injury changes after the cut-off (to board time and to tip - 5 min) | upper bound |

**Decision rules.** (1) A model is supported if on 2026-27 main props the day-clustered 95% interval of its log-loss AND CRPS change against the baseline is
below zero. (2) A change to the frozen Under rankings needs a top-10 / top-20 hit-rate change whose interval excludes zero in favour. **On development and
validation no model meets (2)**, so the expected recommendation is: do not re-rank selections with these corrections.
**Expected on 2026-27:** main log loss -0.0025 (ownY), -0.0046 (hist); posted-line calibration slope stays under 0.35; no top-N gain.

## Method
- One line per player-prop-day: PrizePicks regular line; else the median of the other apps' regular lines (underdog, betr, sleeper, fliff, pick6), snapped
  to a quoted line (ties broken in that order). Apps rarely disagree: RMS deviation 0.03-0.05 sd against a gap RMS of about 0.24 sd.
- gap = line - baseline day-layer median. Own features are as-of the baseline cut-off.
- Groups: level, form, minutes, role, return, teammates, on/off, trade/age, opponent, schedule, blowout (team strength, no book numbers), season, foul, rotation.

## Development / validation results
**Gap variance explained (main props, R2 around the mean gap; in brackets share of mean squared gap).**
| model | 2024-25 | 2025-26 dev | 2025-26 val |
|---|---|---|---|
| own | 26.7 (32.1) | 24.7 (31.7) | 27.5 (36.1) |
| hist | 38.5 (43.0) | 39.6 (45.2) | 41.5 (48.4) |
| full | 41.0 (45.3) | 41.0 (46.5) | 42.8 (49.5) |
| ownY (not trained on the line) | -11.2 | 0.8 | -1.5 |

Market inputs added in steps (validation R2, 120-round ablation models): own 25.4; + spread and total 25.1 (nothing); + line history 40.6 (+15.5);
+ later injury news 41.3 (+0.6).

**Own-data groups (validation).** SHAP = share of the own model's mean |SHAP|. Alone = R2 added on top of the level group. Drop = R2 lost when removed.
| group | SHAP own % | SHAP ownY % | alone | drop |
|---|---|---|---|---|
| recent form vs baseline | 23.7 | 11.5 | 8.2 | 4.0 |
| teammates out / questionable | 18.3 | 19.2 | 7.6 | 4.1 |
| minutes trend | 12.1 | 16.3 | 6.8 | 2.5 |
| starter / role | 8.6 | 5.9 | 2.6 | 1.1 |
| level (prop, baseline size) | 8.2 | 5.3 | (5.6 by itself) | - |
| blowout, team strength | 7.6 | 13.9 | 0.5 | 0.9 |
| opponent | 3.8 | 4.2 | 0.3 | 0.6 |
| season phase | 3.5 | 2.9 | 0.8 | 0.7 |
| trade / age | 3.1 | 7.0 | <0 | 0.0 |
| rotation stability | 3.1 | 2.4 | 0.9 | 0.3 |
| on/off splits | 2.9 | 3.3 | 2.7 | 1.3 |
| schedule, travel, home | 2.7 | 3.8 | <0 | 0.6 |
| return from absence | 2.0 | 3.1 | 0.0 | 1.0 |
| foul history | 0.5 | 1.2 | <0 | 0.5 |

**Box-score accuracy and posted-line probability, main props pooled** (log loss and slope at the posted line on the actual result).
| period | model | n | MAE | CRPS | log loss | slope | AUC |
|---|---|---|---|---|---|---|---|
| 2024-25 | base / ownY / hist / line | 72,249 | 4.800 / 4.793 / 4.764 / 4.718 | 3.373 / 3.370 / 3.350 / 3.313 | .7044 / .7036 / .6997 / .6931 | .16 / .18 / .18 / - | .517 / .520 / .516 / .498 |
| 25-26 dev | base / ownY / hist / line | 57,815 | 4.572 / 4.557 / 4.535 / 4.494 | 3.232 / 3.221 / 3.204 / 3.170 | .7042 / .7020 / .6992 / .6932 | .17 / .21 / .20 / - | .520 / .521 / .520 / .491 |
| 25-26 val | base / ownY / hist / line | 44,594 | 4.531 / 4.512 / 4.497 / 4.457 | 3.194 / 3.180 / 3.168 / 3.139 | .7035 / .7009 / .6989 / .6932 | .16 / .21 / .19 / - | .517 / .521 / .515 / .496 |

`line` = the same distribution centred on the line (probability about .5 by construction, so its slope means nothing). Thin props (stl, blk, stocks, tov)
do not improve reliably.

**Top Under legs, validation, hit % (base / ownY / own / hist).**
| app | top 10 | top 20 |
|---|---|---|
| PrizePicks | 58.5 / 57.8 / 56.8 / 55.4 | 56.9 / 56.9 / 56.6 / 55.8 |
| Betr | 57.5 / 57.3 / 58.0 / 56.2 | 55.4 / 55.7 / 56.3 / 55.1 |
| Underdog | 56.6 / 57.5 / 57.8 / 55.7 | 54.9 / 55.0 / 54.6 / 54.4 |

PrizePicks top 10 with hist is -3.1 points against base [-5.4, -0.6].

## 2026-27 (single read)
Not yet run at the time of this commit.
