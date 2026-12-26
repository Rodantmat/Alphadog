# X2_SIG8_R1 - signals and gates on the f2.1 candidate pools

Script: `nba/research_x2_sig8.py` (blob 0ac8b365e5a905411afbe6a4c8fa5b09ac113298). Tables: `nba_research.x2_sig8_out` (stage 1), `nba_research.x2_sig8_wf` (stage 2, walk-forward + shuffle for SL/FL/FP). Run through nba-research-run.yml; production untouched.

## Verdict

**No signal, combination, model or gate adds a provable gain over the ranker alone on any pool.** Nothing should be elected as a signal layer. The one candidate to carry to composition is a small Underdog re-rank (add_top8_w1): its pooled gain is positive, but all of it sits in the seasons used to choose it; on 2026-27 it is zero or negative.

## Setup

- Pools (one leg per player, top 10 and 20 a day): UD (Underdog Lower), PP (PrizePicks Lower, half lines), PPW (PrizePicks all lines, includes goblin/demon - information only), BE (Betr), SL (Sleeper), FL (Fliff by f2.1 value), FP (Fliff published A_pub).
- UD/PP/PPW/BE: development to 2026-01-31, validation to 2026-06-30, test 2026-27. SL/FL/FP (one season): development 10-20..11-20, validation 11-21..12-22.
- 160 features; per signal: filter (drop worst of 3 or 5 development buckets: f3, f5) and boost (value + 1x or 3x bucket effect: b1, b3). Survivor = better than base in development and validation, development z >= 1. BH q=.10. Within-day permutation null (150 reps).
- Combination: additive score (bucket effect shrunk n/(n+150), top 3/8/all survivors), walk-forward monthly ridge logistic, transfer (buckets learned on UD+PP), leg and day gates.
- Official settlement (research_x2_settle), slate7 builder and caps (player cap 2, game share .34, one use per leg). Intervals: day-clustered bootstrap 95%. Stakes PP $5, UD $2, Fliff $10, Sleeper $5, Betr $2.

## Ranker alone, top-10 leg ROI % (flat at break-even)

| pool | 24-25 | 25-26 | 26-27 | all | random-leg all |
|---|---|---|---|---|---|
| UD | 3.3 | 5.0 | 9.7 [1,18] | 4.9 [2,8] (hit 55.8%) | -1.4 |
| PP | -1.5 | 0.9 | 2.2 | 0.0 | -5.6 |
| PPW | -0.1 | 3.3 | 2.3 | 1.7 | -4.7 |
| BE | - | 2.0 | 3.6 | 2.3 | -3.5 |
| SL | - | - | -6.2 [-15,3] | (dev -12.7, val 1.0) | -11.2 |
| FL | - | - | -5.5 | (dev -8.3, val -3.0) | -4.4 |
| FP | - | - | 11.7 [1,22] | (dev 10.0, val 12.8) | -2.7 |

## Signal ledger and chance

| pool | signal-forms | pass dev&val: seen / null mean | strong: seen / null mean / p95 | best min(dev,val): seen / null median / p95 | BH: seen / null mean | survivor features | survivors on 26-27: up / down, mean pts |
|---|---|---|---|---|---|---|---|
| UD | 620 | 147 / 119 | 15 / 18 / 29 | .018 / .020 / .076 | 0 / 0 | 12 | 5 / 6, -0.41 |
| PP | 614 | 186 / 197 | 42 / 39 / 57 | .056 / .029 / .072 | 0 / 0 | 32 | 10 / 19, -0.54 |
| PPW | 618 | 144 / 163 | 58 / 72 / 90 | .028 / .027 / .049 | 0 / 0.13 | 42 | 19 / 19, -0.13 |
| BE | 592 | 240 / 236 | 87 / 74 / 98 | .064 / .046 / .078 | 0 / 0.12 | 59 | 32 / 26, +0.12 |
| SL | 590 | 211 / 191 | 179 / 145 / 180 | .137 / .108 / .190 | 289 / 213 | 89 | (one season) |
| FL | 594 | 278 / 265 | 163 / 184 / 222 | .134 / .139 / .250 | 25 / 124 | 88 | (one season) |
| FP | 568 | 83 / 64 | 20 / 9 / 15 | .141 / .141 / .141 (degenerate) | 0 / 0 | 12 | (one season) |

Total 4,196 signal-forms, 454 combined rules (each top 10 and 20), 132 slip jobs, 7 rules x 2 splits x 3 pools walk-forward. No pool's best cell beats the null p95. The SL/FL BH counts are not evidence: their base ranking is worse than chance-like, so almost any perturbation "improves", and the shuffled data does the same. FP's 20 strong forms exceed its null (p95 15), but the walk-forward below does not confirm a gain.

## Signal verdicts per pool

Code: a number = survivor (filter or boost form shown) with its 26-27 change in top-10 ROI, points (UD/PP/PPW/BE). "S" = in-sample survivor in a one-season pool (no holdout). "." = no. No 26-27 change listed here is significant.

Signals that survived in two or more long pools (development / validation / 26-27, points):

| signal | UD | PP | PPW | BE | verdict |
|---|---|---|---|---|---|
| slate size (drop small slates) | 1.8/1.7/1.8 | 1.5/1.5/1.6 | . | 3.0/1.7/0.0 | most consistent; not significant |
| spread / blowout probability | 1.2/0.1/0.3 (f5) | 1.3/2.1/-0.3 | . | 4.5/5.9/1.5 | weak, same sign mostly |
| previous game at altitude | . | 1.0/5.6/-1.1 | 2.8/3.3/2.0 | 2.7/0.9/1.9 | weak |
| games in last 14 days | 3.5/4.0/-8.7 | 1.7/1.4/0.8 | 1.3/1.7/4.2 | survivor | sign differs by pool |
| referee crew points vs league | 4.3/4.0/2.7 | 1.1/2.3/-0.4 | 1.0/0.1/2.2 | survivor | weak |
| time-zone change | . | 1.6/3.1/2.5 | . | 3.6/1.4/1.1 | weak |
| age | . | 1.1/0.8/0.4 | 1.9/3.0/1.7 | . | weak |
| p_win minus base rate | 1.8/2.8/-5.0 | 1.6/2.2/3.0 | . | . | sign differs |

Top survivors by pool (feature:form, best first):
- UD: pw_minus_base f3, fg3a_l10 b1, slate_games f3, crew_homew_vs_lg b1, crew_x_fouls f5, venue_alt_ft f3, usg_trend f5, last2weeks f3, vac_pos f5, vnew b1, blowout_p15 f5, abs_spread f5 (all 12)
- PP: gsr b1, pfd_l10 b1, prop_family b1, crew_x_fta b1, min_trend b3, min_season_mean b1, plus_minus_l10 b1, tz_change b1 (of 32)
- PPW: prev_alt_ft b1, opp_travel_km b3, usg_trend b3, crew_x_fta b1, ooutn b1, age b3, opp_allow_fg3m_l10 b1, qn b1 (of 42)
- BE: blowout_p15 b3, abs_spread b3, crew_pts_vs_lg b1, vreb f3, napps b1, line_is_top b1, g_last14 b3, opp_travel_km f3 (of 59)
- SL (S): first_home, team_four_in_6, opp_rest_days, p_win, vac_pos, implied_tm, big_dog, pf_per36 (of 89)
- FL (S): team_off_rtg_l10, travel_km, combo_prop, opp_allow_pts_l10, pw_minus_base, g_last7, cv_stat, team_pace_l10 (of 88)
- FP (S): weekend, mins_to_tip, tip_hour, crew_pace_vs_lg, late_tv_proxy, team_winpct, early_tip, road_b2b (of 12)

Signals named in the task with nothing robust: back-to-back and rest days (PP weak only), travel distance, home/away, defence vs position (SL/FL only), player foul rate (weak, not UD/PP), national TV (tip-time proxy), day of week (FP weekend only), rookie/veteran, teammates out (count, minutes, usage vacated: scattered, fail on test). Many usage and free-throw forms (fta_l10, pfd_l10, crew_x_fta, usg_trend) change sign on 26-27.

Coverage limits: gsr UD dev 37% / test 9%; defence-vs-position 29% on 26-27; spread and total moves absent on 26-27; PrizePicks line move and market-line gap mostly absent; Pinnacle per-leg price 0%; market probability 13% on UD test; Sleeper book disagreement 12-25%.

## Combined rules (top-10 leg ROI, paired change vs ranker, points)

| pool | rule | dev | val | 26-27 | all |
|---|---|---|---|---|---|
| UD | add_top8_w1 | +3.8 [1.3,6.3] | +4.6 [1.1,8.0] | -1.8 [-5.8,2.3] | +3.3 [1.4,5.1] |
| UD | ridge_surv_100 | +0.8 | +5.1 | +1.7 [-4.7,8.5] | +1.9 [-0.3,4.0] |
| PP | add_top3_w3 | +4.7 | +4.2 [-1.8,10.1] | -7.1 [-15.2,0.8] | - |
| PPW | add_all_w3 | +7.8 | +4.5 [-1.4,10.1] | -3.9 [-10.9,3.1] | - |
| BE | add_top3_w1 | +6.9 [1.6,12.6] | +7.5 [3.9,11.2] | +3.5 [-3.1,10.3] | - |
| FL | add_top8_w3 (in-sample) | +19.9 | +15.1 | - | +17.3 [7.8,27.5] |
| FL | transfer xfer_add_w3 (out of sample) | - | - | - | +2.8 [-3.6,9.3] |
| SL | transfer xfer_add_w3 | - | - | - | +4.5 [-2.1,11.4] |
| FP | transfer xfer_add_w3 | - | - | - | -8.5 [-15.1,-2.2] |

Ridge models add nothing on any pool (PP -0.5 to -0.8, BE about 0, FL/SL 0 to 3, FP 0).

Depth (top-10 / top-20 ROI, 26-27): UD ranker 9.7/5.4, add_top8_w1 8.0/6.2, ridge 11.4/5.5. PP ranker 2.2/5.5, signalled -4.9/0.4. PPW 2.3/2.2, signalled -1.5/0.3. BE 3.6/4.1, signalled 7.2/6.0. Signals do not add depth on UD/PP.

### Walk-forward and shuffle test for the one-season pools (stage 2)

Survivors chosen on past days only; paired change in top-10 leg ROI; p_family corrects over the 7 rules.

| pool | weekly walk-forward base ROI | best rule (change, p, p_family) | static split best (change, p, p_family) |
|---|---|---|---|
| SL | -4.2 | add_all_w1 +6.9 [-2,16], .089, .32 | add_top8_w3 +5.9, .089, .32 |
| FL | -5.2 | add_top8_w3 +9.1 [-6,24], .099, .21 | single1 +8.6 [0,18], .030, .16 |
| FP | 8.8 | single1 +13.4 [-7,34], .45, .45 (77 legs); add_top3_w1 +5.1 | add_top8_w1 +6.4, .079, .38 |

The shuffled signals average +1.5 points on the weekly splits, so the real excess is smaller still. The FL in-sample +17 falls to +0.6 (static) / +9.1 (weekly, not significant). **Nothing passes.**

## Gates (step 6)

Chosen on development. A first automatic choice (largest min(dev,val) gain) picked minimum-value .15 gates with tiny samples (PP 18 legs "81.7%", UD 108, PPW 29): **rejected as artifacts**.
- UD minimum value .06: dev 5.5, val 14.6, 26-27 0.5. UD slate >= 9 games: 3.2 / 1.4 / 4.2 [-6.6,14.7].
- BE drop props with trailing 30-day app ROI below -3%: change +5.4 / +1.4 / +8.3 [-0.9,17.5] (1,130 legs); ROI 7.6 / 3.2 / 12.0. But its slips are negative at 2-3 legs.
- SL minimum value .2: 106 legs, 10.1% (+16.2 [-3,39]); too thin.
- Minimum books, day mean value, day count of positive legs: no gate better in both development and validation at usable size. Consistent with X2_GATES_R1.

## Losers

In the UD/PP/PPW/BE top 10 no signal stably separates losers (standardised differences <= .15). SL/FL/FP losers carry high multipliers, low p_win and lines low against recent form.
Extra minutes (actual minus 10-game average >= 4), share of lost vs won legs: UD 39% / 19% (26-27 38/26), PP 39/19 (41/22), PPW 41/20, BE 41/24, FL 25/18, FP 39/23, SL 30/22. Pre-game markers of those losers: low 10-game minutes, volatile minutes, low blowout-times-minutes, line high against averages and hit rates, rising minutes. These are partly mechanical (the definition uses the 10-game average) and none became a filter that holds.

## Slips (top-10 pools, today's multipliers)

Format: slips/day | ROI [95%] pooled | 24-25 / 25-26 / 26-27 | to Nov 8 / from Nov 9 (26-27) | max DD $ | longest / 2nd losing days | % losing days | drought days | bankroll $.

### Underdog - ranker vs add_top8_w1 (best signalled rule)

| structure | rule | row |
|---|---|---|
| Power 2 | ranker | 2.9 \| 12 [5,19] \| 9/10/27 \| 33/24 \| 68 \| 7/6 \| 46 \| 6 \| 366 |
| Power 2 | signalled | 2.7 \| 19 [12,26] \| 16/20/27 \| 29/26 \| 44 \| 7/6 \| 42 \| 6 \| 249 |
| Flex 3 | ranker | 1.8 \| 4 [-3,12] \| -1/1/26 \| 28/25 \| 61 \| 8/7 \| 50 \| 14 \| 308 |
| Flex 3 | signalled | 1.7 \| 9 [2,16] \| 5/9/17 \| 34/10 \| 38 \| 7/5 \| 46 \| 13 \| 230 |
| Flex 4 | ranker | 1.5 \| 23 [9,38] \| 15/15/76 \| 113/58 \| 59 \| 13/10 \| 61 \| 22 \| 280 |
| Flex 4 | signalled | 1.4 \| 32 [17,48] \| 18/29/77 \| 100/66 \| 40 \| 9/8 \| 56 \| 16 \| 215 |
| Flex 5 | ranker | 1.1 \| 10 [-8,29] \| 1/-1/68 \| -2/98 \| 74 \| 15/12 \| 69 \| 35 \| 327 |
| Flex 5 | signalled | 1.1 \| 30 [8,55] \| 11/33/64 \| 69/62 \| 39 \| 12/9 \| 65 \| 36 \| 237 |
| Flex 6 | ranker | 1.0 \| 32 [-7,74] \| -1/47/67 \| -22/102 \| 67 \| 16/14 \| 79 \| 52 \| 288 |
| Flex 6 | signalled | 1.0 \| 52 [2,113] \| 29/64/64 \| 106/44 \| 32 \| 11/10 \| 75 \| 41 \| 196 |

Season intervals: Power 2 ranker 9 [-2,19] / 10 [0,21] / 27 [7,48]; signalled 16 [7,25] / 20 [9,31] / 27 [8,48]. Flex 3 ranker 26 [4,48] on 26-27, signalled 17 [-4,38]. Flex 4 ranker 15 [-4,33] / 15 [-5,37] / 76 [29,128]; signalled 18 [-2,38] / 29 [6,52] / 77 [24,135]. Flex 5 signalled 11 [-16,42] / 33 [-1,70] / 64 [4,134]. Power 3-6 are not allowed on Underdog. Paired gain (pooled / 26-27): Power 2 +7 [2,13] / 0 [-12,11]; Flex 3 +5 [-1,11] / -8 [-22,5]; Flex 4 +9 [-4,21] / +1. Under paid-era multipliers the signalled pool is lower: pooled Power 2 8.5, Flex 3 8.7, Flex 4 31.9.
Against the owner bar (26-27, >30% to Nov 8 and >45% after): Flex 4 (ranker 113/58, signalled 100/66) and signalled Flex 5 (69/62) clear it as point estimates, not in intervals. The ranker does it without any signal. 2024-26 multipliers are placeholders.

### PrizePicks half lines - ranker vs add_top3_w3

| structure | ranker row | signalled row |
|---|---|---|
| Power 2 | 2.9 \| -9 \| -10/-8/-8 \| -6/-9 \| 681 \| 8/7 \| 48 \| 7 \| 2725 | 2.9 \| -1 [-7,4] \| -1/-1/-1 \| -3/1 \| 301 \| 7/6 \| 45 \| 6 \| 1340 |
| Power 3 | 1.8 \| -6 \| -10/-1/-8 \| 6/-15 \| 447 \| 15/12 \| 71 \| 24 \| 1789 | 1.9 \| 6 [-4,16] \| 9/3/5 \| 2/6 \| 244 \| 13/10 \| 67 \| 22 \| 1280 |
| Power 4 | 1.5 \| -16 [-31,-1] \| -20/-13/-14 \| 58/-46 \| 559 \| 32/24 \| 87 \| 44 \| 2237 | 1.5 \| 0 [-13,15] \| 1/0/1 \| -26/14 \| 326 \| 24/20 \| 84 \| 42 \| 1520 |
| Power 5 | 1.1 \| -8 [-32,19] \| -20/0/7 \| 19/0 \| 456 \| 45/38 \| 94 \| 84 \| 1822 | 1.1 \| -2 [-27,24] \| -10/-14/65 \| 55/70 \| 484 \| 58/35 \| 94 \| 100 \| 1934 |
| Power 6 | 1.0 \| -1 [-48,53] \| -18/6/24 \| 150/-57 \| 378 \| 64/35 \| 97 \| 160 \| 1513 | 1.0 \| -14 [-50,27] \| 5/-40/18 \| 38/6 \| 513 \| 77/47 \| 97 \| 175 \| 2050 |
| Flex 2 | 2.9 \| -14 \| -15/-13/-13 \| -11/-14 \| 899 \| 9/8 \| 57 \| 7 \| 3597 | 2.9 \| -9 \| -9/-9/-10 \| -13/-9 \| 603 \| 8/7 \| 53 \| 6 \| 2410 |
| Flex 3 | 1.8 \| -10 \| -12/-8/-10 \| -4/-13 \| 405 \| 8/6 \| 50 \| 24 \| 1619 | 1.9 \| -5 \| -4/-5/-8 \| -11/-6 \| 246 \| 7/6 \| 46 \| 22 \| 985 |
| Flex 4 | 1.5 \| -6 [-16,4] \| -9/-3/-5 \| 38/-25 \| 261 \| 12/9 \| 67 \| 28 \| 1042 | 1.5 \| 5 [-4,16] \| 6/6/2 \| -19/12 \| 144 \| 11/8 \| 61 \| 23 \| 750 |
| Flex 5 | 1.1 \| 1 [-14,18] \| -5/4/14 \| 26/7 \| 183 \| 12/10 \| 70 \| 33 \| 778 | 1.1 \| 6 [-9,22] \| 0/3/39 \| 37/40 \| 175 \| 12/10 \| 69 \| 33 \| 752 |
| Flex 6 | 1.0 \| 5 [-28,42] \| -8/11/22 \| 122/-42 \| 214 \| 18/12 \| 81 \| 49 \| 858 | 1.0 \| 1 [-26,30] \| 11/-17/27 \| 38/21 \| 267 \| 19/15 \| 80 \| 53 \| 1069 |

Paired gain (pooled): Power 2 +8 [1,14] (26-27 +7 [-10,27]); Power 3 +12 [-1,24] (26-27 +12 [-18,43]); Power 4 +17 [-3,36]; Flex 2 +5 [1,9] (26-27 +3 [-8,15]); Flex 4 +12 [-2,25]. The gain brings losing structures to about break-even; **no PrizePicks rule is electable** (26-27 leg ROI is 7 points worse with signals).

### PrizePicks all lines (information only; goblin/demon mixed in) - ranker vs add_all_w3

| structure | ranker row | signalled row |
|---|---|---|
| Power 2 | 2.9 \| -6 \| -12/-1/-3 \| -4/-3 \| 476 \| 8/6 \| 47 \| 7 \| 1903 | 2.4 \| -3 [-8,3] \| -2/-2/-5 \| -3/-6 \| 275 \| 8/7 \| 47 \| 9 \| 1300 |
| Power 3 | - \| -2 \| -18/11/6 \| 12/4 \| 377 \| 13/11 \| 66 \| 25 \| 1507 | - \| 9 [-2,20] \| 8/14/-4 \| 13/-13 \| 177 \| 10/10 \| 65 \| 20 \| 1060 |
| Power 4 | - \| -11 \| -22/-7/5 \| 5/6 \| 461 \| 23/17 \| 82 \| 38 \| 1844 | - \| -7 \| -9/-6/-7 \| -11/-5 \| 339 \| 24/20 \| 84 \| 47 \| 1380 |
| Power 5 | - \| 0 \| -25/22/11 \| 34/1 \| 311 \| 28/24 \| 90 \| 63 \| 1420 | - \| -4 \| -2/-6/-2 \| -8/0 \| 254 \| 31/22 \| 91 \| 86 \| 1120 |
| Power 6 | - \| 18 \| -30/83/-25 \| -86/11 \| 255 \| 40/34 \| 94 \| 118 \| 1160 | - \| -25 \| -53/-36/60 \| -100/140 \| 283 \| 51/20 \| 97 \| 319 \| 1131 |
| Flex 2 | - \| -11 \| -14/-7/-9 \| -10/-8 \| 687 \| 8/7 \| 54 \| 7 \| 2746 | - \| -9 \| -9/-9/-10 \| -10/-11 \| 478 \| 9/8 \| 51 \| 9 \| 1912 |
| Flex 3 | - \| -8 \| -18/0/-5 \| -5/-5 \| 364 \| 9/6 \| 52 \| 25 \| 1454 | - \| -3 \| -3/1/-11 \| -2/-16 \| 169 \| 8/7 \| 48 \| 20 \| 840 |
| Flex 4 | - \| -6 \| -15/1/1 \| -2/3 \| 255 \| 9/8 \| 60 \| 25 \| 1019 | - \| -1 \| -2/2/-5 \| 1/-7 \| 152 \| 8/7 \| 57 \| 28 \| 730 |
| Flex 5 | - \| 3 \| -13/18/7 \| 11/5 \| 147 \| 12/9 \| 66 \| 35 \| 722 | - \| 9 \| 13/9/0 \| -3/1 \| 86 \| 8/7 \| 63 \| 31 \| 462 |
| Flex 6 | - \| 16 \| -18/58/-10 \| -53/16 \| 146 \| 13/10 \| 75 \| 52 \| 644 | - \| -2 \| -17/-5/41 \| -98/110 \| 133 \| 12/9 \| 75 \| 77 \| 531 |

Paired: Power 2 +3; Power 3 +11 [-2,24] (26-27 -11 [-44,25]); Flex 4 +5.

### Betr - ranker vs add_top3_w1 (seasons 25-26 / 26-27)

| structure | ranker row | signalled row |
|---|---|---|
| Perfect 2 | 2.9 \| -15 [-23,-8] \| -17/-9 \| -15/-7 \| 207 \| 11/9 \| 64 \| 6 \| 966 | 2.1 \| -6 [-14,3] \| -8/0 \| 2/0 \| 85 \| 7/6 \| 53 \| 8 \| 546 |
| Perfect 3 | - \| -2 [-17,14] \| -5/6 \| 3/7 \| 97 \| 13/11 \| 68 \| 16 \| 630 | - \| -10 \| -15/3 \| -3/5 \| 102 \| 15/11 \| 74 \| 33 \| 572 |
| Perfect 4 | - \| -14 \| -27/22 \| -12/33 \| 128 \| 22/17 \| 85 \| 40 \| 712 | - \| 5 [-27,42] \| -5/25 \| 33/22 \| 69 \| 20/15 \| 86 \| 48 \| 436 |
| Perfect 5 | - \| -7 \| -8/-4 \| 54/-26 \| 97 \| 35/22 \| 92 \| 51 \| 640 | - \| 41 [-31,127] \| 33/51 \| 43/53 \| 39 \| 13/10 \| 90 \| 66 \| 264 |
| Perfect 6 | - \| -10 \| -6/-21 \| -79/-2 \| 100 \| 43/20 \| 96 \| 106 \| 520 | - \| 46 [-91,241] \| 65/29 \| -/55 \| 28 \| 14/6 \| 92 \| 110 \| 152 |
| Flex 2 | - \| -20 \| -21/-16 \| -20/-15 \| 245 \| 14/10 \| 68 \| 6 \| 978 | - \| -14 \| -16/-12 \| -13/-11 \| 128 \| 8/7 \| 59 \| 8 \| 564 |
| Flex 3 | - \| -13 \| -15/-6 \| -10/-5 \| 103 \| 9/6 \| 55 \| 16 \| 524 | - \| -13 \| -17/-4 \| -8/-3 \| 77 \| 7/6 \| 49 \| 33 \| 392 |
| Flex 4 | - \| -12 \| -20/12 \| -12/20 \| 89 \| 9/7 \| 61 \| 32 \| 462 | - \| 2 [-18,23] \| -3/11 \| 13/11 \| 41 \| 7/5 \| 55 \| 31 \| 258 |
| Flex 5 | - \| -7 \| -9/-2 \| 28/-13 \| 60 \| 12/8 \| 69 \| 32 \| 368 | - \| 26 [-16,75] \| 17/37 \| 34/38 \| 19 \| 6/4 \| 62 \| 37 \| 128 |
| Flex 6 | - \| -10 \| -9/-11 \| -40/-2 \| 62 \| 11/6 \| 64 \| 43 \| 312 | - \| 28 [-47,130] \| 29/27 \| -/27 \| 10 \| 3/2 \| 51 \| 88 \| 78 |

Paired: Perfect 2 +9 [3,16] (26-27 +10 [-3,23]); Flex 2 +5 [2,10] (26-27 +4 [-3,12]); Flex 4 +13 [-4,32] (26-27 -1); Perfect 3 -8. Longer-leg profits have intervals spanning large losses and leg counts fall; **not electable**.

### Sleeper (26-27 only; no positive signal rule that holds)

Ranker rows, slips/day | ROI [95%] | to Nov 8 / from Nov 9 | DD | losing runs | % losing days | drought | bankroll:
- Max 2: 3.0 | -3 [-27,24] | -26/8 | 163 | 7/5 | 61 | 7 | 2796. Max 3: -1 [-42,55] | -48/22 | 172 | 15/10 | 85 | 18 | 3136. Max 4: -25 [-66,26] | -79/2 | 214 | 26/14 | 95 | 31 | 3609. Max 5: 6 | -99/56 | 177 | 30/4 | 98 | 52 | 2780. Max 6: 150 [-100,543] | -100/269 | 128 | 31/0 | 99 | 60 | 1880. Flex 3: -4 [-26,22] | -26/7 | 86 | 7/5 | 68 | 5 | 1382. Flex 4: -18 | -48/-2 | 123 | 10/6 | 75 | 12 | 2238. Flex 5: -8 | -81/27 | 96 | 12/6 | 81 | 19 | 1585. Flex 6: 115 [-78,397] | -91/212 | 79 | 11/6 | 83 | 20 | 1286.

Best signalled (weekly walk-forward add_top3_w1; days from 11-11), format spd | ROI | DD | losing runs | % losing | drought | bankroll:

| structure | walk-forward base | signalled | paired |
|---|---|---|---|
| Max 2 | 2.7 \| 10 [-26,51] \| 98 \| 6/4 \| 63 \| 6 \| 2175 | 2.7 \| 25 [-19,74] \| 89 \| 5/3 \| 61 \| 5 \| 1387 | +15 [-7,34] |
| Flex 3 | 1.6 \| 8 [-28,48] \| 45 \| 6/4 \| 65 \| 5 \| 934 | 1.6 \| 12 [-31,57] \| 44 \| 5/4 \| 63 \| 5 \| 986 | +4 [-20,30] |
| Max 3 | 1.6 \| 38 [-34,129] \| 91 \| 10/7 \| 85 \| 14 \| 2096 | 1.6 \| 46 [-31,133] \| 92 \| 12/7 \| 83 \| 14.5 \| 2131 | +8 [-25,46] |
| Max 4 | 1.2 \| 28 [-55,129] \| 110 \| 17.5/9 \| 94 \| 24 \| 3040 | 1.2 \| 78 [-38,209] \| 70 \| 11/9.5 \| 90 \| 18 \| 1988 | +50 [-13,123] |

Walk-forward runs cover 2-4 legs and Flex 3; 5-6 legs were not re-run there.

### Fliff (26-27 only; flex payout table not mapped, so no Fliff flex numbers)

By value (FL), ranker: Max 2 2.9 | -6 [-24,15] | -10/-5 | 308 | 7/5 | 64 | 5 | 6244. Max 3 -26, Max 4 -48, Max 5 10, Max 6 -100. In-sample signalled (add_top8_w3) Max 2 39 [14,63], Max 3 76 [29,128], Max 4 102 [24,193] - **do not use: does not survive walk-forward** (static: -2, 13, 20; weekly: 20 [-20,67], 39 [-48,160], 89 [-44,300]; weekly paired +10 [-32,59], +43 [-67,182], +78 [-117,334]).

By published ranking (FP), ranker: Max 2 2.8 | 31 [9,54] | 36/30 | 109 | 4/3 | 42 | 3 | 1252. Max 3 1.8 | 52 [9,96] | 81/47 | 147 | 7/5 | 66 | 8 | 2795. Max 4 1.5 | 85 [17,166] | 56/90 | 160 | 10/6 | 81 | 15 | 3351. Max 5 90 [-34,271]; Max 6 57.
FP walk-forward add_top3_w1: Max 2 2.6 | 48 [16,81] | 68 | 3/2 | 39 | 2 | 916 (base 36 [1,72]; paired +12 [-7,31]); Max 3 81 [15,161] (base 54; +27 [-14,74]); Max 4 177 [8,394] (base 140; +37 [-46,125]). FP weekend filter: Max 2 48 [3,94], +17 [-19,58]. None is a proven gain. **The un-signalled FP ranking is the Fliff candidate**, one season only and no 2025-26 evidence.

## Outside research factors (claimed direction for Unders; as claimed by the sources, not verified)

| factor | claim | source |
|---|---|---|
| first game back after 3-5 missed; after 11-20 | Under (fewer minutes) | goatedbets.com/rest-rust-layoffs-study |
| all-star break hangover | none | same |
| road trips | slow grind only | same |
| last two weeks of season | Over | fourthandvalue.com/research/low-scoring-games-situational-factors.pdf |
| playoffs; 3rd in 4 nights; 2 time zones; tired visitor; low-scoring crew chief | Under | same |
| opening two weeks | Under | same |
| altitude; rest advantage | Over | same |
| eastward travel | scoring up | journals.sagepub.com/doi/10.1177/15270025221100202 |
| elevation, time zone, load on defence | affects defence | tandfonline 10.1080/02640414.2025.2567778 |
| minutes limit | Under; teammate out raises usage | courtsidepreview.pro |
| spread over 8, foul trouble, tight whistle | Under | nbaplayerpropbets.com/articles/minutes-prop-dnp-risk-nba |
| public favours Overs on stars; return from injury | Under | datastreak.com/insights/why-unders-hit-more |
| close game vs blowout | about 6-point Over-rate gap | datastreak blowout study |
| recency-inflated line, national TV, teammate absence | Under | flow94.com/nba-player-prop-unders |
| recency bias, star prominence | Under | statz.ai |
| hot streaks | carry over | propcruncher.com |
| 21+ blowouts | starters lose 3.5-5.9 minutes | goatedbets.com/garbage-time-blowouts-study |
| revenge game, role players | Over | goatedbets.com revenge-games study |
| 20+ margin, 24-30 minute players most exposed | Under | koogaprops.com/blog/nba-blowout-risk-player-props |
| blowout direction depends on role | mixed | thewagertheorem.com |
| defence vs position | small | steezanomics.com |
| leading scorer out; assists most matchup sensitive | mixed | etparlays.com |
| high-foul crews help FT-reliant players | Over | basketballbetstrategi.com |
| Unders = Overs at market prices | no edge | upside.tools |
| contract year | no significant change | tandfonline contract-year study |

## Cannot build (free source)

| signal | why / proxy | free source |
|---|---|---|
| national TV | not stored; tip-time proxy used | cdn.nba.com schedule JSON (broadcasters) |
| contract year | not stored | Spotrac, Basketball-Reference |
| minutes-restriction text | not stored; injury reason proxy | official NBA injury report, beat news |
| open-to-close moves (Betr, Fliff; 26-27 spread/total) | history not stored | none retroactive; snapshot the feeds going forward |
| pre-game referee assignments 2024-26 | box-score crew used instead | official.nba.com daily assignments |
| sharp per-leg price | absent | no free historical source known |

## Caveats

- 2026-27 has been read many times before; it is not a clean test.
- Some other apps' snapshots and market probability may post later than the leg. 2024-26 has no playability evidence; Underdog multipliers there are placeholders; 2024-26 referee crew comes from the box score.
- Stage-1 survivors use validation to select, so validation there is in-sample.
- Spot check: 9 legs (UD, PP, SL, 2026-12-01) checked against raw leg, settlement and game-log rows; full-game statuses agree; period props cannot be checked from full-game logs. Slips were not stored, so **3 whole slips were not re-added by hand**; the builder check is that UD Power 2 base reproduces the published season ROIs (8.5/10.4/26.7 vs 9.3/10.0/27.0).
