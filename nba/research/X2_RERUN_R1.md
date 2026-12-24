# X2 RERUN R1: do published x2 results move after the x2_legs repair? (research only, 2026-12-24)

Script `nba/research_x2_rerun.py` (workflow `nba-research-run.yml`, env `PART=... MODES=old,new,newfit`).
Results `nba_research.x2_rerun_out` (13,425 rows, 7.0 MB; part, mode, section, jsonb) and `x2_rerun_params` (2 rows, 112 kB: refit 2026-11 / 2026-12 parameters).

Modes: **old** = x2_legs with `x2_legs_repair_before` overlaid; **new** = repaired table, stored final-HP parameters; **newfit** = repaired table, monthly parameters refitted. Study scripts are reused, not edited.

## 1. Bottom line
- The frozen PrizePicks Under baseline headline does not move: top 20 and top 10 (orig) are identical in all three seasons, and so are the agree50+n10 numbers.
- Every December read-out from the stored parameters is essentially unchanged.
- The moves are small and sit mostly in market-ranked, agreement-filtered, price-aware and market-residual results. A few borderline signs or interval edges cross zero (section 4). No rule goes from losing to clearly profitable or the reverse.
- Proof the old-data overlay is exact: 68,812 of 68,812 before-images matched, and refitting on the old view reproduces the stored 2026-10/11/12 parameters with difference 0.

## 2. Dependency inventory (window of concern 2026-10-20..11-21)
| study | depends | on | affected window in the study | re-run |
|---|---|---|---|---|
| X2_UNDER | partly | p_mkt (agree50, market, priced/unpriced); baseline ranking does not use it | 2026-27 season | yes |
| X2_BETR_UNDER | yes | p_mkt controls, priced split | final window includes it | yes |
| X2_NEWMKT | yes | priced/unpriced classification | dev 10-20..11-30; December final unaffected | yes |
| X2_APPS3 | yes | p_mkt in price-aware model; stored HP params | dev; model training for December | yes |
| X2_LAYER2 | yes | market layers, HP | 2026-27 test (PP/UD/Betr); Sleeper/Fliff dev and validation | yes, final 15 rules only |
| X2_GATES | yes | p_mkt, HP | Oct-Nov and season rows | yes (published was already on repaired data) |
| X2_SLIPSIM | yes | HP, agreement | 26A / 26B / 2026-27 | legs only, not slip ROI |
| X2_RESID | yes | p_mkt is the model offset | 2026-27 hold-out | yes, regular lines only |
| X2_FINAL | yes | p_mkt is the model prior; params 2026-11 and 2026-12 trained on affected dates | 2026-27 | parameter refit yes; section 5 bands not directly |
| X2_VERIFY | yes | market-only controls, log loss | 2026-27 | no |
| X2_SLIPSIM slips, X2_BOARDPROF | yes | p_mkt day features, HP | 2026-27 | no |
| X2_R5TEST | no action | run after the repair | - | no |
| X2_FORWARD_REGISTRY back data | partly | p_mkt score (R1-R3) | 2026-27 | R1-R3 yes |
| research_x2 alt, base2, model, model2, stress, untested, leads, baddays, defense | grep shows p_mkt use | p_mkt | not assessed | no |
| research_x2 avail | loader and late evaluation sections only | p_mkt | minutes output does not use it as read | no |
| timing, sharpmove, news | no | read board snapshots | - | no |
| settle, thin, profile, ppmult | no | no p_mkt use found by grep (team changes: 11 player-days) | - | no |
| portfolio, step4b | not checked | script names not resolved | - | no |

## 3. Old vs new (hit, flat ROI %, [day-clustered 95%], legs)
`=` means identical. Interval edges wobble by about 0.5 point between identical runs (bootstrap noise), so judge moves by hit, ROI and n.

### 3.1 PrizePicks LESS, baseline ranking
| rule | season | old | new |
|---|---|---|---|
| top20 orig | 2024-25 | .5591 +1.6 [-1.5, 4.7] 3428 | = |
| top20 orig | 2025-26 | .5616 +2.1 [-0.7, 4.7] 4141 | = |
| top20 orig | 2026-27 | .5740 +4.3 [-0.3, 8.9] 1235 | = |
| top10 (n10) | 2024-25 | .5640 +2.5 [-2.0, 6.9] 1760 | = |
| top10 (n10) | 2025-26 | .5666 +3.0 [-1.2, 7.1] 2100 | = |
| top10 (n10) | 2026-27 | .5932 +7.8 [-0.2, 15.8] 620 | = |
| agree50 top20 | 2026-27 | .5731 +4.1 [-0.5, 8.6] 1235 | .5722 +4.0 [-0.6, 8.4] 1235 |
| agree50+n10 | 2024-25 / 25-26 / 26-27 | +2.2 / +3.6 / +8.3 [0.5, 15.5] (620) | = |
| market-only top20 | 2026-27 | .5377 -2.3 [-6.9, 2.4] | .5428 -1.4 [-6.2, 3.7] (37 of 1235 picks changed) |

Published orig 2026-27 +4.3 [-0.6, 8.8] and agree50+n10 +8.3 [0.8, 15.7]: point values replicate, edges within bootstrap noise. PP Over mirrors (-5.5 / -1.5 / +0.1) are identical.

### 3.2 Mirrors, 2026-27
| app, rule | old | new |
|---|---|---|
| Underdog regular orig | +3.6 [-2.4, 9.7] | = |
| Underdog agree50+n10 | +3.5 [-4.6, 11.2] | +3.6 [-4.5, 11.3] |
| Underdog incl higher/lower, orig | -10.9 [-13.6, -8.3] | = |
| Betr orig / agree50+n10 | -0.6 [-5.8, 4.4] / +3.7 | = / = |
| Sleeper orig / agree50+n10 | -4.7 [-8.9, -0.4] / -2.1 | = / -1.8 |
| Fliff orig / agree50+n10 | -1.8 [-6.3, 2.6] / -3.8 | = / = |

### 3.3 Priced vs unpriced, 2026-27
PrizePicks and Betr splits are identical (PP orig priced -1.8, 297; unpriced +6.4, 938; agree50+n10 unpriced +9.2). Others move under 1 point, except Underdog higher/lower orig priced -7.2 (130) to -10.0 (140).

### 3.4 Betr Under final (published 249 legs, .602, +9.5 [-2.3, 20.4]: replicated)
orig, agree, ge-consensus, baseline-only, voids-removed (270, +11.05): identical. Market-only top5 +8.6 to +7.1; top3 +10.2 to +11.5; min26 top10 +6.8 to +7.2; agree top15 +2.0 unchanged (refit +2.3). December rows all identical.

### 3.5 New markets (published numbers replicated)
All eight December finals identical, including pooled defence unpriced +19.8 [4.1, 36.1] (200 picks). Only dev moves: pooled unpriced +12.47 to +12.61, c4 priced -0.45 to -0.42.

### 3.6 Gates and volume
- PP top20 base +4.95 [0.1, 9.7] unchanged; top10 +8.8 unchanged; Betr top5 HP +9.0 unchanged.
- UD top15 by score: none +1.5 to +1.2; core +0.1 to -0.5.
- Pooled unpriced U top10, Oct-Nov: none +12.5 to +12.6; strict +9.8 [0.1, 19.5] to +9.0 [-0.9, 18.7]. Pooled defence unpriced: identical.
- December volume table (all apps, gates none/core/strict): identical old vs new. With refit, ROI moves by at most about 0.4-0.5 point.
- Population pools move by 0.1 point at most.
- The published gates figures match "new".

### 3.7 Price-aware EV top 10 (APPS3 primaries, December)
| rule | published | old | new | refit |
|---|---|---|---|---|
| Underdog U1 | +2.0 (202) | +1.9 | +2.0 [-8.8, 12.9] | +1.9 |
| Sleeper S1 | +2.4 (201) | +1.3 | +2.4 [-10.5, 15.3] | +1.8 (202) |
| Fliff F1 | +7.7 (206) | +6.9 | +7.3 [-10.6, 25.2] | +7.3 |
| Fliff sb B1 | +7.8 (200) | +7.4 | +7.8 [-5.8, 21.4] | +7.8 |

All four stay positive with intervals including zero; same-price control p stays .006-.019. S5 (+26.7, 102) is identical. Dev: U1 +9.6 to +7.8, S1 +4.9 to +6.6, F1 +16.1 to +17.6, B1 +2.4 to +2.2.

### 3.8 Slip simulation legs, 2026-27
PP_ALL20 (1185, .568, +3.2), PP_ALL20_BASE, BT5 (+9.8), BT7 (+8.7), BT10 (+5.1): identical with stored params. PP_REB7 +5.7 to +6.6 (26A -0.1 to +2.7). UD15D +2.0 to +1.6. Refit: BT7 +8.7 to +7.4.

### 3.9 LAYER2 final test (all published values replicate on "old")
13 of the 15 rules move by under 0.3 point. Rule 4 (Betr points O) -0.5 (126) to +1.9 (123). Rule 10 (UD threes, market < .50) -23.5 to -24.5. No rule gains an interval above zero.

### 3.10 RESID (priced regular lines, log loss in 1e-4; positive = better than the reference)
- Recalibrated price vs raw price, 2026-27: old 4.41 [0.04, 8.49], new 4.33 [-0.05, 8.41] (published 4.7 [0.3, 8.9]). 2024-25 and 2025-26 identical.
- All features vs recalibrated price, hold-out: LR -24.4 to -24.8, GBM -15.2 to -14.2, blend -18.8 to -18.5. Still clearly worse.
- No priced group survives, before or after.
- Threshold table 2026-27: UD 56.1 (576) to 56.8 (579); PP 57.8 (166) to 59.4 (170); Betr 52.7 unchanged.
- Underdog Under bands, 2026-27, hit (shuffle p): PRA top5 58.8 (.045) to 59.2 (.032); rebounds top5 57.1 (.008) to 55.9 (.014); rebounds top7 54.8 (.047) to 55.0 (.022); points top5 58.6 to 59.1; points top7 58.3 to 58.7; rebounds top15 all-legs 53.7 (.025) to 53.4 (.065).
- Matrix "above bar both seasons / beat shuffle / beat same-price": all legs 34/4/1 to 30/4/2; priced 37/6/0 to 36/7/1; all-feature 24/4/1 to 27/5/1.

### 3.11 Forward-registry back data, 2026-27
R1 +9.3 to +10.1 (238); R2 +7.2 to +5.0 (171); R3 +8.9 to +9.8 (213). All intervals include zero before and after. Earlier seasons and December identical.

### 3.12 Refitted final-HP parameters
Largest HP change .011 (2026-11, 2 legs moved 1 point or more), .006 (2026-12). December log loss .602153 (stored) vs .602152 (refit), market .610229. The December read-out does not change in any way that matters.

## 4. Sign, verdict and interval-vs-zero changes
Repair effect (old to new):
| item | old | new |
|---|---|---|
| RESID recalibration gain, 2026-27 (the study's "only stable gain") | lower edge +0.04 | -0.05 (within bootstrap noise of zero either way) |
| RESID UD rebounds U top15 beats shuffle 2026-27 | p .025 | p .065 |
| GATES pooled unpriced U top10, Oct-Nov, strict | [+0.1, 19.5] | [-0.9, 18.7] |
| GATES UD top15, core, 2026-27 (interval includes zero both times) | +0.11 | -0.46 |
| APPS3 U3 final (rebounds, 99 legs; interval includes zero) | +0.4 | -1.2 (published -1.2) |
| APPS3 F5 dev | lower edge +0.3 | -0.3 |
| LAYER2 rule 4 (interval includes zero) | -0.5 | +1.9 |
| SLIPSIM PP_REB7 26A sub-window | -0.1 | +2.7 |
| RESID unpriced Sleeper/Fliff, several small-effect rows | mixed | c_books and lr_surv hold-out now above zero (3.4 [-1.0, 8.2] to 5.6 [1.6, 9.6]) |
| RESID unpriced PP/UD, two sub-window rows | edge near zero | crosses the other way |

Extra under refit only: APPS3 U3 final +3.7; APPS3 U2 dev sign (+0.2); LAYER2 rule 9 upper edge -0.3 to +0.5; BT7 26B lower edge +0.7 to -0.5.

Not caused by the repair: identical picks and ROI with interval edges crossing zero between runs (GATES December pooled unpriced U top10, PP top10 loose). Treat any edge within 0.5 point of zero as "touches zero".

## 5. Replication failures
- APPS3: 18 of 23 December rules match "new" to the decimal. U2, F1, F2 differ by 0.1-0.5 point; F3 has 115 legs vs 111 published (same ROI); B6 is -11.7 new, -7.9 old, -7.7 published. Its doc says the repair was running during the study, so it very likely read a half-repaired table. Not proven.
- RESID: verdict numbers (-24 / -15 / -19) and most priced bands replicate exactly on "old"; the recalibration hold-out (4.4 vs 4.7), matrix counts (34/4/1 vs 35/4/2) and PRA top5 (58.8 vs 59.3) do not exactly. Population differs (old 232,722 rows vs published 232,379). Cause not traced.
- Interval edges differ from published by bootstrap noise; NEWMKT pooled unpriced is published [-0.3, 23.7] and replicates as [+0.2, 23.7] with the same picks count graded and ROI.

## 6. Frozen forward rules (registry not changed)
No rule has a fitted threshold that depends on p_mkt. Fitted objects built on old values:
- R13 (only through which legs have a final HP), R15, R16-R22: stored final-HP params for 2026-11 / 2026-12 (effect of refitting: section 3.12).
- p_r1 price-aware models refit weekly from 10-20 training rows: they change when next fitted on repaired data.
- R14 uses p_mkt with a fixed .50 cut (not fitted). R1-R3 score is p_mkt itself; R23-R25 use "priced vs unpriced".
- Underdog / Sleeper price tercile cuts are on multipliers: unaffected.
- The daily scoring tables (`x2_daily_*`) belong to another job and were not checked.

## 7. Not re-run
X2_FINAL section 5 bands (proxy: stored-params PP top20 and Betr top5 leg sets are unchanged; PP rebounds top7 moved as in 3.8); X2_VERIFY; slip-level ROI (SLIPSIM, APPS3); rule searches and dev selection (LAYER2, APPS3, NEWMKT cells); RESID alternates; BOARDPROF; the studies marked "no" in section 2.
