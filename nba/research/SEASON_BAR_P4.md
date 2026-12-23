# SEASON BAR, PART 4: independent check of Part 3 (2026-12-23, research only)

## Underdog (Part 3) - verdict (full re-run with corrected prices to be appended)
**Part 3 Underdog 2-pick sets (Top EV 2P, Wheel 2P, All Over 2P rich board): FAILED. Do not use them.**
The board rows they select are priced wrongly: discounted "lower_payout" lines carry the standard multiplier (1.7857) instead of the real discounted one.

Stronger proof (8,487 such legs, 26/27): 0.0% exist in the decision-window snapshot (0.0% morning, 27.6% close). Every other Underdog leg class matches the window price 99.8-99.9% of the time.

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
