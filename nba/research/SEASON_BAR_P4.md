# SEASON BAR, PART 4: independent check of Part 3 (2026-12-23, research only)

## Interim verdict (reproduction with corrected prices still running)
**Part 3 Underdog 2-pick sets (Top EV 2P, Wheel 2P, All Over 2P rich board): FAILED. Do not use them.**
The board rows they select are priced wrongly: discounted "lower_payout" lines carry the standard multiplier (1.7857) instead of the real discounted one.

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
