# SEASON BAR, PART 4: independent check of Part 3 (2026-12-23, research only)

## Underdog (Part 3) - verdict: all three sets FAILED
**Part 3 Underdog 2-pick sets (Top EV 2P, Wheel 2P, All Over 2P rich board): FAILED. Do not use them.**
The board rows they select are priced wrongly: discounted "lower_payout" lines carry the standard multiplier (1.7857) instead of the real discounted one.

Stronger proof (8,487 such legs, 26/27): 0.0% exist in the decision-window snapshot (0.0% morning, 27.6% close). Every other Underdog leg class matches the window price 99.8-99.9% of the time.

### Underdog re-run (run='p3v', own code, player cap 2)
ROI in percent; (n) = slips. A = 10-20..11-08, B = 11-09..12-21, B1 = 11-09..11-30, B2 = 12-01..12-21. ex-3 = 26/27 ROI without the best 3 days. p = placebo share, A / B.

| Set | Inputs | A (n) | B (n) | B1 / B2 | 25/26 | ex-3 | placebo p | Verdict |
|---|---|---|---|---|---|---|---|---|
| Top EV 2P | as stored (reproduction) | 27.9 (57) | 65.3 (120) | 78.0 / 51.2 | 1.1 | 42.7 | .048/.048 | - |
| Top EV 2P | default-priced lower legs dropped | -52.1 | -17.8 (105) | -25.8 / -5.9 | 1.1 | -40.2 | 1.0/1.0 | |
| Top EV 2P | decision-window board and price | 3.3 (57) | 4.6 (105) | 1.5 / 9.3 | 1.1 | -10.1 | .38/.43 | FAILED |
| Wheel 2P | as stored (reproduction) | 49.3 (109) | 76.0 (225) | 103.4 / 43.6 | 3.2 | 58.7 | .048/.048 | - |
| Wheel 2P | default-priced lower legs dropped | -35.1 | -8.7 (199) | -8.9 / -8.4 | 3.2 | -25.0 | 1.0/.76 | |
| Wheel 2P | decision-window board and price | -3.8 (106) | -4.9 (198) | -21.3 / 19.4 | 3.2 | -14.7 | .52/.91 | FAILED |
| All Over 2P rich board | as stored (reproduction) | 83.4 (42) | 80.1 (69) | 82.1 / 71.0 | 11.1 | 66.5 | - | - |
| All Over 2P rich board | default-priced lower legs dropped | -43.1 | -17.2 (72) | -21.0 / -2.5 | 11.1 | -48.9 | - | |
| All Over 2P rich board | decision-window board and price | -14.1 (39) | -37.9 (78) | -51.0 / -8.3 | 11.1 | -52.9 | - | FAILED |

Regular lines only: Top EV -43.0 / 17.3 (25/26 4.6), Wheel -19.6 / 18.1 (-5.7), All Over -7.6 / 15.4 (-10.3). None meets the bar.

Neighbour settings (stake count, skip, threshold, wheel size, calibration off), number that pass A>30 and B>45:

| Set | as stored | lower dropped | window board and price |
|---|---|---|---|
| Top EV 2P | 4 of 7 | 0 of 7 | 0 of 7 |
| Wheel 2P | 6 of 9 | 0 of 9 | 0 of 9 |
| All Over 2P rich board | 5 of 7 | 0 of 7 | 0 of 7 |

On corrected inputs the best B of any neighbour is +21.5 (Top EV), +18.6 (Wheel) and +9.8 (All Over). Drawdown and runs on the lower-dropped Top EV 2P: max drawdown 52, longest losing run 19, losing days 40 of 54.

Other checks. Stored hit_rate_d matches a recomputation from as-of roi_coef on 100% of A legs, 94.8% of B and 100% of 25/26 (0% on the 12-17..12-21 rows built by live code). hit_rate_est differs from it because layer F is applied on top. Correlation of the estimate with tonight's minutes surprise on regular legs is negative (A -0.11, B -0.19), so no sign that it knows the outcome. The failure is the price, not the estimate. Pre-tip days (12-17..12-21) are too few to decide anything on their own.

## Evidence (read-only SQL on nba_research.legs_graded / legs_graded_live / nba_market.board_snapshots)
Underdog lower_payout legs priced at exactly the standard multiplier (a discounted line cannot pay the standard price):

| rows | share of lower_payout legs at 1.786 |
|---|---|
| 26/27 opening to Nov 8 (rebuilt) | 7.9% |
| 26/27 Nov 9 to Dec 9 (rebuilt) | 25.8% |
| 26/27 Dec 10-16 (rebuilt) | 17.3% |
| 26/27 Dec 17-21 (captured before tip) | 0.1% |

Where the 26/27 "high EV" legs (estimate x multiplier >= 1) come from, and their flat return:

| period | mispriced lower legs: count, ROI | all other legs: count, ROI |
|---|---|---|
| opening to Nov 8 | 114, +45.7% | 162, -23.3% |
| Nov 9 to Dec 16 | 2,082, +28.2% | 537, -8.5% |
| 25/26 (no such rows) | 0 | 4,375, -8.9% |

Raw snapshot examples, 2026-11-18 (stored 1.786 in every case): Santi Aldama points Under 11.5 raw modifier 0.62; Ryan Conwell points Under 17.5 raw modifier 0.51; Steven Adams points Under 7.5 raw modifier 0.64. These lines appear only in the close snapshot (about 18:40 ET), not in the decision-window snapshot.

## What else this touches
Any 26/27 Underdog result built on board_roi or legs_graded before 2026-12-17 that ranks by estimate x multiplier uses the same rows. That includes earlier Underdog candidates, not only Part 3. They need to be re-graded with the mispriced rows removed.

## PrizePicks (Parts 1 and 2): none CONFIRMED
Script nba/research_x_deep_ideas_ppv.py (own code, legs from board_roi, graded from game logs). Log: nba_research.x_deep_ideas_log run='ppv'. 1u per slip, every leg a different team, no two slips share 2+ players, player in at most 2 slips. 30 shuffles. PrizePicks payouts for goblin/demon are unconfirmed (see below).

Inputs. Part 2 sets use game logs and graded history strictly before the date (walk-forward by month) plus the board line and multiplier. They do NOT use hit_rate_est. The line list comes from the rebuilt board, so the test that counts is "window only": the leg must be in the decision-window snapshot.

Window only, cap 2 (ROI %, slips in brackets):
| set | A | B | Nov 9-30 | Dec 1-21 | 25/26 | 26/27 without best 3 days | placebo p A / B | shuffled mean B | losing days / betting days, longest run, max DD (u) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| hit vs line, same home/away, 6 Power | 45 (34) | 222 (47) | 109 | 700 (9) | -80 | 1 | .32 / .26 | +144 | 27/33, 8, 19 | FAILED |
| same, 6 Flex | 21 (34) | 168 (47) | 87 | 510 (9) | -49 | 12 | .32 / .23 | +100 | 24/33, 6, 11 | FAILED |
| hit vs line last 10, Over, 5 Power | 133 (23) | 141 (92) | 117 | 213 (23) | +70 | 51 (25/26: -80) | .19 / .29 | +116 | 14/26, 4, 22 | FAILED (luck) |
| player+prop+side trailing, 4 Power | 50 (23) | 76 (97) | 63 | 118 (24) | no slips | 16 | .26 / .32 | +61 | 12/25, 3, 18 | FAILED |
| position vs opponent, Over, 5 Power | 133 (23) | 173 (93) | 146 | 278 (19) | -20 | 74 | .13 / .16 | +127 | 11/23, 4, 15 | FAILED |

- Shuffled outcomes on the same slips give +61% to +144% in B. The observed ROI is inside luck for every set.
- "Hit vs line last 10, 5 Power" passes the raw bar with positive 25/26, but A turns negative at 1 slip a day (-100) and at 4 legs (-17), and 25/26 without its best 3 days is -80. Not confirmed.
- Real pre-tip days (Dec 17-21, board captured before tip, as-stored run): -100% (15 slips), -55% (6 Flex, 15), -100% (4), -60% (25), -100% (2). All negative.
- As-stored reproduction, cap 2: 25/26 is +9 (glha 6P), -40 (last 10), -57 (trailing), -59 (position). Part 2 reports 25/26 of +1 to +137; only the first stays positive here. My history uses PrizePicks legs only, so it is not bit-exact.

Part 1 PrizePicks rows:
| set | window only A / B | verdict and reason |
|---|---|---|
| Under steals 5 Power (cap 2) | -36 / 8 | FAILED. Also ranks by hit_rate_d, which is from the rebuilt board |
| Under steals 5 Flex | -17 / 3 | FAILED, same |
| trailing-10 >= .8, 5 Power | -100 / 82 (16/33) | FAILED. As stored -38 / -39; equal prices make the rank order arbitrary |
| Under, baseline HP >= .57, 6 Power | not run | NOT CONFIRMED: baseline HP comes from the 12-16 rebuild |

## Price-defect check by app
- PrizePicks: snapshots carry no multiplier at all, so every goblin/demon multiplier is modelled and cannot be verified. 2.5-3.5% of 26/27 goblin/demon legs carry a default or contradictory value (dropped). Only about 67% of 26/27 regular legs on the rebuilt board (73% in 25/26) are in the decision-window snapshot, so board_roi is not the board as offered.
- Fliff: no default-price defect. Stored price equals the window price on 100% of matched legs (week of Nov 16; 84% matched).
- Sleeper: no defect. Stored price equals the window price on 100% of matched legs; 85-95% of legs are in the window.
- Betr: derived from PrizePicks regular legs at a flat price. No per-leg price defect, but there is no own board for 25/26 and payouts are unconfirmed.
- Part 1 Fliff and Betr sets: NOT VERIFIED (not reproduced). They rank by baseline / certified score / edge / final ROI, all rebuilt on 12-16/17, so they cannot be CONFIRMED on pre-tip inputs.

## Own ideas and day profiles (run='di1'): nothing CONFIRMED

226 ideas, 46,104 cells over five apps, 20 shuffles. Inputs are rebuilt legs_graded / board_roi rows, so these are NOT pre-tip inputs and no set here can be confirmed. Underdog rows also contain the default-priced lower legs and are unusable. PrizePicks goblin/demon multipliers are modelled.

Cells passing A>30 and B>45, real against shuffled:

| App | Cells | Real passes | Shuffled mean / max | Reading |
|---|---|---|---|---|
| PrizePicks | 24,408 | 380 | 320 / 620 | inside luck |
| Underdog | 6,780 | 318 | 95 / 179 | contaminated by the price defect |
| Sleeper | 6,780 | 15 | 163 / 258 | below luck |
| Fliff | 6,102 | 58 | 472 / 754 | below luck |
| Betr | 2,034 | 1 | 0.5 / 2 | luck |

Walk-forward, idea picked each week from past data only (ROI percent):

| App | A | B | B1 / B2 | 25/26 | B ex-3 | losing days | shuffled B mean / max |
|---|---|---|---|---|---|---|---|
| PrizePicks | -46.1 | 45.0 | 25.7 / 86.7 | -2.5 | 8.2 | 58% | 134 / 236 |
| Underdog (contaminated) | -1.6 | 122.9 | 185.0 / 69.6 | -0.5 | 76.8 | 44% | 248 / 524 |
| Sleeper | -40.7 | -17.7 | -28.7 / -9.0 | 22.5 | -54.8 | 82% | 331 / 750 |
| Fliff | 41.3 | 10.6 | 18.5 / -2.2 | 8.9 | -15.1 | 47% | 96 / 317 |
| Betr | -100.0 | 36.8 | 62.5 / -100.0 | -16.2 | -100.0 | 83% | -10 / 140 |

Day profiles (13 groupings per app, unmatched days fall back to the global pick): 2 of 65 pass A>30 and B>45. PrizePicks by_blow (A 33.2, B 53.0, B1 -3.3, 25/26 -1.1, ex-3 -4.8) FAILED on luck. Underdog by_vac (A 416.6, B 78.0) is contaminated. Day profiles add nothing over the global pick.
