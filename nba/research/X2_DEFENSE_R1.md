# X2 DEFENSE R1: one family test of "low-count defense props picked by recent hit rate" (2026-12-23)

Research only. Code `nba/research_x2_defense.py` (run 51340422691). Full output: `nba_research.x2_defense_out` (section, ord, line), leg cells: `nba_research.x2_defense_legfacts`. No simulated pulls. ROI is per 1 unit staked per slip, conservative pricing.

## Verdict
**The family is not supported.** The same frozen rule (top 6 by hr10, 2-pick) loses on all five apps over all data, and no app reaches the owner's bar (26A > 30%, from Nov 9 > 45%) in any neighbourhood cell.

| app | verdict | 2026-27 to Nov 8 (bar > 30%) | from Nov 9 (bar > 45%) | all data |
|---|---|---|---|---|
| PrizePicks | not supported | -3.4 | -37.0 | -21.4 [-29.6, -14.0], 969 slips |
| Underdog | not supported | -22.3 | -12.2 | -25.7 [-34.9, -15.9], 592 |
| Sleeper | not supported as stated; a small edge (below about +4%) is not excluded | -22.8 | -4.6 | -10.4 [-26.6, +4.3], 146 (2026-27 only) |
| Fliff | undetermined, point estimate negative | -11.0 | -3.5 | -5.4 [-24.5, +12.9], 131 (2026-27 only) |
| Betr | not supported | -50.8 | -31.9 | -29.8 [-40.1, -18.6], 471 |

## Rules fixed before the run
Universe: steals, blocks, stocks; `won` not null; playable; no promo or PrizePicks 'alternate'; regular season; priced (PrizePicks goblin/demon at `mult_model`; Betr regular lines only). Gate: 10+ games logged strictly before the date (since 2023-10). Rank: hr10, then hr_season, then higher price, then name. Both sides. One leg per game, top 6, chunks of 2. Underdog scaled to the payout table in force on the date. Periods: 26A = to Nov 8, 26B = Nov 9-30, 26C = December.

Not blind: the Sleeper and Fliff 2026-27 results were known before the run (the pattern was found there). Script was fixed twice after crashes (game-log id format `nba_<id>`); no rule changed.

## 1. Leg level (all graded defense legs, flat ROI)

| app | Over: n / hit / ROI [95%] | Under: n / hit / ROI [95%] |
|---|---|---|
| PrizePicks | 43,532 / 33.6 / -35.0 [-37.1, -32.5] | 11,145 / 51.9 / -7.5 [-9.1, -5.7] |
| Underdog | 16,955 / 35.6 / -25.0 [-27.4, -22.5] | 8,213 / 59.0 / -10.9 [-13.1, -8.7] |
| Sleeper | 6,108 / 48.6 / -16.7 [-19.4, -14.1] | 6,108 / 51.4 / -8.3 [-10.8, -5.8] |
| Fliff | 5,544 / 47.8 / -15.6 [-18.5, -12.7] | 5,544 / 52.2 / -4.1 [-7.0, -1.3] |
| Betr (assumed 1.79) | 8,936 / 45.2 / -19.2 [-21.4, -17.1] | 3,381 / 51.9 / -7.3 [-10.6, -4.2] |

Under is the better side everywhere, and it still loses everywhere.

Regular-line cells that matter (app, season, prop, side, line: n / hit / price / ROI):
- Fliff 26-27 steals U1.5: 1,048 / 66.3 / 1.53 / -0.1 [-4.4, +3.7]; blocks U1.5: 339 / 64.9 / 1.60 / +1.0 [-7.9, +9.0]; stocks U2.5: 320 / 59.7 / 1.69 / -0.9.
- Sleeper 26-27 steals U1.5: 1,170 / 65.3 / 1.50 / -3.5 [-7.5, +0.3]; blocks U1.5: 379 / 64.4 / 1.57 / -1.7.
- PrizePicks steals U0.5: 24-25 -10.1, 25-26 -2.7 [-6.9, +1.5], 26-27 -9.2. Stocks U1.5: -9.2, -5.7, -5.4.
- Underdog steals U (all lines): 24-25 -12.1 (n 258), 25-26 -1.5 (n 281), 26-27 -11.6 (n 3,887, mostly alternates).
- Contrast props: Underdog turnovers U +4.2 [-3.6, +12.2] in 24-25, -5.6 in 25-26. Offensive rebounds (PrizePicks 26-27) negative both sides.
- **No regular-line cell with n >= 300 has a 95% interval above zero.** Overs on long lines are the worst (Sleeper steals O1.5 -24.8, blocks O1.5 -27.7).

Books: coverage is thin on 0.5 lines (steals often 70-98% unpriced on PrizePicks/Underdog/Betr; Sleeper/Fliff about 25-70% unpriced by line). Where priced, the books' devigged probability sits well under the app's break-even (for example Sleeper steals U 55.0 hit, p_mkt 51.9, break-even 58.6).

## 2. Selection by recent hit rate (leg level, K = 2..12, one row per player per day)
ROI at K=6, hr10 (mirror = lowest hit rate):

| app | 2425 | 2526 | 26A | from Nov 9 | all | mirror, all |
|---|---|---|---|---|---|---|
| PrizePicks | -4.7 | -7.4 | -3.7 | -16.1 | -7.0 | -25.2 |
| Underdog | -13.2 | -10.1 | -16.8 | -7.8 | -11.4 | -11.5 |
| Sleeper | - | - | -1.6 | -2.8 | -2.4 | -29.0 |
| Fliff | - | - | -1.4 | +0.9 | +0.3 | -25.8 |
| Betr | - | -12.3 | -25.6 | -22.6 | -15.4 | -20.8 |

- Across all K and both ranks, positive cells appear only on Sleeper and Fliff (and tiny PrizePicks 26A K=2): best Sleeper hr20 K=2 +8.0 (118 legs, placebo p .01), Fliff hr20 K=4 +7.1 (212 legs, p .015). None has an interval clearly above zero.
- High hit rate does better than low hit rate on PrizePicks, Sleeper, Fliff, Betr, not on Underdog. It does better than the shuffled placebo in several cells (mainly hr20 and Nov 9 onward). Beating a shuffle is not the same as beating the price.

## 3. Pre-registered slips (top 6 hr10, 2-pick)

| app | period | slips (per day) | ROI [95%] | placebo p | random-leg mean (p) | losing days | streak | max DD (u) | drought (days) | ex best 3 days |
|---|---|---|---|---|---|---|---|---|---|---|
| PrizePicks | 2425 | 396 (2.4) | -16.7 [-29, -4] | .20 | -24.8 (.12) | 66/157 (42%) | 9 | 67 | 116 | -21.1 |
| | 2526 | 427 (2.7) | -24.1 [-37, -12] | .67 | -25.2 (.43) | 81/160 (51%) | 7 | 115 | 160 | -28.4 |
| | 26A | 47 (2.5) | -3.4 [-29, +22] | .005 | -63.0 (.02) | 9/19 (47%) | 4 | 7.7 | 8 | -18.6 |
| | 26B | 56 (2.7) | -33.5 [-50, -17] | .38 | -65.6 (.06) | 18/21 (86%) | 10 | 19 | 21 | -43.4 |
| | 26C | 43 (2.3) | -41.5 [-62, -21] | .47 | -70.9 (.07) | 15/19 (79%) | 11 | 20 | 18 | -58.6 |
| Underdog | 2425 | 210 (1.5) | -25.7 [-42, -9] | .20 | -24.8 (.57) | 77/123 (63%) | 9 | 60 | 105 | -32.0 |
| | 2526 | 236 (1.5) | -32.0 [-48, -14] | .30 | -20.9 (.90) | 92/138 (67%) | 7 | 81 | 137 | -39.9 |
| | 26A | 47 (2.5) | -22.3 [-39, -6] | .66 | -27.3 (.36) | 13/19 (68%) | 5 | 11 | 16 | -33.9 |
| | 26B | 56 (2.7) | -13.9 [-27, -1] | .13 | -32.2 (.23) | 14/21 (67%) | 5 | 7.8 | 21 | -22.1 |
| | 26C | 43 (2.3) | -9.9 [-30, +12] | .24 | -42.0 (.12) | 11/19 (58%) | 3 | 6.4 | 17 | -25.9 |
| Sleeper | 26A | 47 (2.5) | -22.8 [-52, +9] | .84 | -23.2 (.47) | 13/19 (68%) | 7 | 14 | 16 | -42.0 |
| | 26B | 56 (2.7) | +12.5 [-13, +35] | .02 | -24.3 (.04) | 8/21 (38%) | 2 | 5.1 | 13 | -1.0 |
| | 26C | 43 (2.3) | -26.8 [-50, -6] | .52 | -21.4 (.58) | 15/19 (79%) | 9 | 12 | 19 | -45.7 |
| Fliff | 26A | 33 (2.5) | -11.0 [-50, +30] | .71 | -17.3 (.40) | 9/13 (69%) | 6 | 9.7 | 12 | -47.2 |
| | 26B | 56 (2.7) | +19.1 [-11, +46] | .04 | -20.3 (.05) | 6/21 (29%) | 2 | 5.0 | 6 | +4.4 |
| | 26C | 42 (2.2) | -33.7 [-58, -13] | .88 | -18.2 (.74) | 15/19 (79%) | 6 | 14 | 19 | -49.3 |
| Betr | 2526 | 350 (2.7) | -27.5 [-41, -15] | .26 | -34.9 (.15) | 79/130 (61%) | 9 | 96 | 130 | -31.5 |
| | 26A | 30 (2.5) | -50.8 [-82, -18] | .67 | -39.9 (.73) | 8/12 (67%) | 4 | 16 | 11 | -75.0 |
| | 26B | 51 (2.4) | -29.4 [-58, 0] | .16 | -46.7 (.13) | 10/21 (48%) | 3 | 15 | 21 | -46.7 |
| | 26C | 40 (2.2) | -35.0 [-70, +5] | .53 | -44.5 (.32) | 10/18 (56%) | 4 | 18 | 14 | -58.6 |

Central pricing: Sleeper identical; Betr -28.0 overall. PrizePicks 2026-27 picks are almost all goblin-type Overs at modelled factors (break-even about 85%); regular-lines-only gives 26A -17.0 and from Nov 9 -21.2.

Sensitivities (all data): no games gate, regular lines only, and DNP legs left in the pool (voided) change no sign. A current-season 10-game gate leaves 1 slip in 26A, so it cannot test that window.

### Neighbourhood (rank hr10/hr20 x K 4..12 x all/regular lines; 20 cells per structure): plateau or peak?

| app | structures | cells positive in every period | pattern |
|---|---|---|---|
| PrizePicks | power 2/3, flex 3/4 (80) | 0% | negative everywhere |
| Underdog | std 2/3, flex 3/4 (80) | 0% | negative everywhere (December about half positive) |
| Sleeper | max 2/3, flex 3/4 (80) | 20% (flex4 50%) | 26B 88% positive, 26A 28%, December 42% |
| Fliff | max 2/3 (40) | 10% | 26B 100% positive, 26A 35%, December 35% |
| Betr | perfect 2/3, dynamic 3/4 (80) | 0% | negative everywhere |

Sleeper/Fliff are a one-window effect (Nov 9-30), not a plateau over time. Cells meeting the owner's bar: 0 on every app.

### Why this differs from the earlier positive runs
The stored figures were read from `x2_slips_strategies`, not re-run: Sleeper hr10 top 6 chunk +8.6% without pulls (its 26A +31 and 26B +12 include simulated pulls); Fliff hr20 top 6 chunk +18.9% without pulls. Under this rule: Sleeper -10.4%, Fliff hr20 K=6 +3.8%. The cut at rank 6 is decided by ties: on the median day **7 legs are tied at the 6th leg's hr10 (0.8)**. Neither the games gate, line type nor DNP handling explains the gap, so the tie-break and engine details are the likely cause (not isolated further). A result that moves about 19 points with the tie-break is not a stable edge.

## 4. Pooled cross-app test (pre-registered top-6 legs)

| sample | legs | excess hit rate over break-even (pts) | lift over same-day all-defense legs (pts) | slips / ROI |
|---|---|---|---|---|
| all | 4,871 | -7.3 [-8.9, -5.8] | +1.1 [-0.4, +2.6] | 2,309 / -22.6 [-28.3, -16.8] |
| 2425 | 1,312 | -7.2 [-10.2, -4.4] | +0.5 [-2.5, +3.4] | 606 / -19.8 |
| 2526 | 2,140 | -7.7 [-10.4, -5.0] | +0.7 [-1.9, +3.3] | 1,013 / -27.1 |
| 26A | 416 | -7.0 [-12.9, -1.2] | +1.5 [-4.1, +7.0] | 204 / -20.4 |
| 26B | 570 | -3.3 [-8.2, +1.5] | +5.7 [+0.7, +10.4] | 275 / -8.7 |
| 26C | 433 | -11.4 [-16.1, -7.6] | -1.9 [-6.3, +2.1] | 211 / -29.3 |

Leave one app out (all data, excess / slip ROI): without PP -7.4 / -23.5; without UD -7.1 / -21.5; without Sleeper -7.6 / -23.4; without Fliff -7.6 / -23.6; without Betr -6.7 / -20.8. No app carries the result.

Per app excess (all data): PP -7.2, UD -7.8, Sleeper -3.0 [-8.4, +1.9], Fliff -1.8 [-7.5, +3.7], Betr -9.8.

### Overlap: the apps are not independent
| pair | same player-day | same exact leg | corr of daily leg excess |
|---|---|---|---|
| Sleeper / Fliff | 93% | 93% | 0.95 |
| PrizePicks / Betr | 37% | 32% | 0.22 |
| UD / Sleeper, UD / Fliff | 16-17% | 9% | 0.39-0.40 |
| other pairs | 14-17% | 4-12% | -0.01 to 0.20 |

Sleeper and Fliff are one observation, not two. In 2026-27, 1,419 selected legs are 1,047 distinct player-day-prop-sides; by mean correlation the five apps are worth about 3 (2.6 over all data).

## 5. Mechanism
- **Books already price the streak.** Priced selected legs pooled: hit 51.2%, devigged p_mkt 51.1%, break-even 58.8%. Recent hit rate adds nothing over the market there.
- Sleeper/Fliff priced selected legs hit about 70% against p_mkt 61% (about 115 legs, the same legs on both apps). That is the whole visible "edge", and its interval includes zero.
- Unders are less bad than Overs (excess -3.7 vs -11.0 pooled). Sleeper +3.7 and Fliff +5.6 on Unders, intervals include zero; PrizePicks -4.6, Underdog -5.0, Betr -5.7.
- Not a low-minute-player effect: Unders on players under 20 minutes are only 7% of selected legs, and all under-20-minute legs are the worst bucket (-9.9). Minutes, starter status and opponent pace show no positive bucket.
- Unpriced legs are not better pooled (-7.1 vs -7.6 priced).

## 6. Availability (selected legs still listed in the 'close' snapshot)
| app | same line | same line and price | minutes to tip: at selection / at close |
|---|---|---|---|
| PrizePicks | 84% (24-25), 78% (25-26), 94% (26-27) | same | 149-221 / 34 (history); not measurable on live rows |
| Underdog | 80%, 69%, 94% | 26-27: 53% | 149-219 / 34 (history), about 110 (26-27) |
| Sleeper | 90% | 42% | about 220 / not recorded |
| Fliff (sportsbook close as proxy) | 90% | 90% | 210 / 82 |
| Betr | 76% (25-26); no 26-27 close snapshot | - | 184 / 34 |

## 7. Additional slips needed to confirm an edge (95% one-sided, 80% power, independent slips; day clustering makes these optimistic)
| app | for +5% | for +10% |
|---|---|---|
| PrizePicks (969 all / 146 in 26-27) | 5,066 total | 1,293 total |
| Underdog (592 / 146) | 6,365 | 1,633 |
| Sleeper (146) | 2,511 more (about 6 seasons at 2.5/day) | 516 more (about 210 slate days) |
| Fliff (131) | 2,779 more | 597 more |
| Betr (471 / 121) | 5,066 | 1,293 |

## Not covered
- The earlier rank-banded steals-Unders leads (PrizePicks bands, Underdog +15% to +18% per leg on n about 120) use different selection rules and were not re-run. Flat leg ROI for those sides above is negative.
- Betr has no leg prices; its figures assume the standard table. PrizePicks goblin/demon factors are modelled (biased slightly low).
- p_mkt's known Bovada defect affects rebounds/assists only, not these props.
