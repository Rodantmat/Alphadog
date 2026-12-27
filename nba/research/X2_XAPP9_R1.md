# X2 XAPP9 R1 - cross-app disagreement (lines and prices) as a predictor

Research only, paper, NBA. Script: nba/research_x2_xapp9.py (stage default; STAGE=b). Tables: nba_research.x2_xapp9_out (batch 1), nba_research.x2_xapp9_b (batch 2).

## Verdict (batch 1)
NO GAIN. No rule passes selection -> validation -> 2026-27 with an interval that excludes zero, and none clearly beats the existing ranker. A better line helps and a worse line hurts, but the edge does not clear break-even.
Batch 2 (veto and price gap, below) does not change this.

## Batch 2: disagreement as a veto on the rankers, price gap at equal lines
134 veto x app tests (drop legs with a worse line, keep only strictly best, keep or drop by price against each app at the same line). Change = veto ROI minus no-veto ROI, mean over 24 cells (value and p_win rankers x top 2/5/10/20 x sides). Null: the same number of legs removed at random per day and side, 60 draws. Table nba_research.x2_xapp9_b.
- Null p <= .05: 10 of 134 (about 7 expected by chance); 8 of them raise ROI in selection, 5 in both selection and validation.
- Among vetoes keeping >=15% of legs, only 3 gain over 0.3 point in selection and stay positive in validation: PrizePicks all lines keep only legs equal to the median (+0.4 / +0.7 points, p .13); Sleeper price not below Fliff (+1.3 / +1.6, p .33); Sleeper drop legs better than books by >=1 (+0.8 / +0.5, p .05, removes 3%).
- Largest robust relative gain: Sleeper keeps only legs paying at least the Fliff sportsbook price (+5.7 / +5.7 points, p < .02, keeps 7%). Top-10 flat ROI stays negative (-3 to -5%), so it is not playable.
- PrizePicks keep-only-equal-to-median, top10 both sides: 2026-27 +6.8 [1.8, 11.6] but validation -2.9 [-7, 2]. Not adopted.
- Published Fliff set, keep only legs not worse than median: first half -7.6 points (dropped legs +47.7%), second half +4.9 [0.4, 8.8]. Sign flips.
- Slips (value top10, veto against no veto, every structure): differences swing from about -70 to +50 ROI points with no sign that holds across seasons.

## Exhaustion ledger
| angle | data | variants | best result, 95% | shuffle null | verdict |
|---|---|---|---|---|---|
| Line gap v median of apps | 3 seasons | thresholds .5-3, z, relative, by prop group, sides | see best-rule table; validation <= +0.5 | fails validation | NO GAIN |
| Line gap v sportsbook consensus | 3 seasons | same | UD v books >=1 +4.2 [0.2,8.1] 25-26, -6.4 26-27 | not repeated | NO GAIN |
| Line gap v each single app, sharpest reference | 3 seasons | 6 references x thresholds, MAE | UD weakest line 26-27 | UD v Betr p .01, fails validation | NO GAIN |
| Lowest-line Over / highest-line Under | 3 seasons | strictly best, agree counts | legs lose against almost every reference | - | NO GAIN |
| Price gap at equal lines | 26-27 mostly | devig anchor, price ratio per app, veto | Sleeper relative +5.7, still negative | p < .02 | NO GAIN (playable) |
| Apps agreeing, app alone | 3 seasons | counts 0-3 | PP >=3 apps Flex-6 +128/+35, validation flat ROI negative | dev p .007 | NO GAIN |
| Gap as filter or tie-break on rankers | 3 seasons | 15 rank keys, 134 vetoes | about +0.3 to +1.8 points, not separable from 0 | 10/134 at p<=.05 | NO GAIN |
| Stale line (others moved, app did not) | window/close | closed: X2_TIMING_R1, X2_SHARPMOVE_R1 | negative or interval includes 0 | - | NO GAIN; finer history NOT TESTABLE (no intraday snapshots per app) |
| Line shopping of current sets | 3 seasons | better line, better price | +0.1 to +2.1 flat ROI points per set | mechanical | SMALL GAIN, leg level only; not a new set |
| Middles | 3 seasons | gap .5, 1-1.5, 2+ | -2.3 [-6,2] | - | NO GAIN |
| Structures 2-6, both payout styles | 3 seasons | every app's structures, random controls | noise around the rankers | - | NO GAIN |

## Already closed before this run (not rerun)
- X2_TIMING_R1: median-of-other-apps gap 0.5/1/1.5 carries information but does not pay the vig; stale-line rules (morning) negative on PrizePicks and Sleeper; window->close sharp move about +2 to +3 on Underdog, interval includes zero.
- X2_UNTESTED_R1 family 9 (softest line across apps): -3.7 [-8.5, 1.5].
- X2_R6TEST_R1 T3, X2_ONLINE7_R1 T1/T4, X2_SHARPMOVE_R1: same direction.

## Data and method
Main non-alternate lines, settled, playable; sportsbook consensus = median main line across books (window snapshot, >=3 books). Windows: selection = 2024-10..2026-01-31, validation = 2026-02..06, test = 2026-27 (to 2026-12-22). Sleeper and Fliff have one season: selection = to 2026-11-20, validation = after. About 900 variants per app x side. Shuffle null: outcomes permuted within day x side x prop group, 300 permutations. Intervals: day-clustered bootstrap, 95%.

## Sharpest reference (line accuracy)
- 2024-25, 2025-26: PrizePicks, Underdog, Betr, books almost equal (closer-to-result shares within about 5 points).
- 2026-27: Underdog main lines are the weakest. Books closer than Underdog 54% v 39% (MAE 4.23 v 4.68); PrizePicks closer 55% v 43%; Fliff closer 53% v 37%. PrizePicks, Fliff and books are about equal to each other.
- Single legs with a favourable gap still lose against almost every reference (typically -1 to -10% per leg). Only Underdog against books by >=1, 2025-26: +4.2 [0.2, 8.1]; 2026-27 -6.4 [-15, 1].
- Lines worse than the reference lose -8 to -18%.

## Best selected rule per app (flat per-leg ROI %; selection / validation / 2026-27)
| app | best on selection | shuffle p | validation | 2026-27 |
|---|---|---|---|---|
| PrizePicks (half lines) | >=3 other apps carry it, top10 by value, both sides | .007 | -1.9 [-8,4] | +3.1 [-4,10] |
| PrizePicks (all lines) | same | .01 | -0.8 [-7,5] | -2.1 [-10,5] |
| Underdog Under | >=1.0 better than Betr | .01 | -0.2 [-9,9] | -2.6 [-15,10] |
| Betr | >=1 better than median and books | .027 | +0.5 [-10,11] | -2.0 [-16,14] |
| Fliff | 915 variants | 1.0 | - | none beats the null |
| Sleeper | 904 variants | 1.0 | - | none beats the null |

Betr flat figures use break-even .5425. The repo convention is .5503 mixed and .5666 all-Less, so Betr Under flat ROI is overstated by up to 4.4 points. Betr slip results use the reduced all-Less table.

The count of rules positive in all windows is far above the shuffle mean on PrizePicks, Underdog and Betr. That count includes the p_win rankers, so it is not evidence for the gap; the paired comparison below is.

## Gap added to the existing ranker (mean ROI-point change over 12 cells: sides x top 2/5/10/20)
| app | best add-on | 2024-25 | 2025-26 | 2026-27 | selection | validation | cells up in both |
|---|---|---|---|---|---|---|---|
| PrizePicks | value x (1+.1 z gap) | +0.7 | +0.3 | +1.8 | +0.6 | +0.2 | 6/12 |
| Underdog | value x (1+.1 z book gap) | +0.7 | +0.8 | -0.3 | +0.8 | +0.5 | 6/12 |
| Betr | p_win + .02 x book gap | - | +1.3 | -0.7 | +1.2 | +1.4 | 6/12 |
| Sleeper, Fliff | any | - | - | about 0 | mixed | mixed | 1-3/12 |
Ranking by the gap alone is 2 to 10 points worse than p_win.

## Middles (opposite sides on two apps, gap between lines)
| gap | pair flat ROI 24-25 | 25-26 | 26-27 | both win 26-27 |
|---|---|---|---|---|
| 0.5 | -4.7 | -4.2 | -6.4 | 0.1% |
| 1-1.5 | -3.0 | -2.8 | -5.7 | 6.9% |
| 2+ | -2.9 (20 pairs) | -6.8 (23) | -2.3 [-6,2] (720) | 9.7% |
Leg correlation is -0.80 to -1.00. No positive middle.

## Line shopping for current sets (leg level; proxies of the sets)
| set | better line, share of legs | same line better price, share | set flat ROI 2026-27, before -> moved |
|---|---|---|---|
| Underdog Under top10 | 0.8% | 10.8% | +9.4 -> +10.2 |
| PrizePicks Under top10 | 0.3% | 21.7% | +1.3 -> +1.8 |
| Betr Under top10 | 0.6% | 6.8% | +4.7 -> +4.8 |
| Sleeper published top10 | 1.9% | 42.8% | +4.5 -> +6.6 |
| Fliff published top10 | 4.3% (moved legs worse, -12 pts) | 15.5% | +12.7 -> +13.2 |
Price moves compare per-leg break-evens of different payout tables. They help only if the whole slip is rebuilt on the other app; one leg cannot be moved inside a slip.

## Slips: the positive cells (current tables; stakes PrizePicks $5, Underdog $2)
| rule | structure | season | ROI % [95%] | slips | profit $ | max DD $ | longest / 2nd losing run (days) | losing days | drought (days) | bankroll $ |
|---|---|---|---|---|---|---|---|---|---|---|
| PP >=3 apps, both sides | Flex-5 | 25-26 | +23 [-11,63] | 92 | 106 | 92 | 12 / 9.5 | 69% | 27 | 608 |
| | | 26-27 | +38 [-23,112] | 31 | 60 | 34 | 7 / 5 | 70% | 14 | 520 |
| | Flex-6 | 25-26 | +128 [10,268] | 59 | 378 | 88 | 13.5 / 7 | 76% | 31 | 588 |
| | | 26-27 | +35 [-52,140] | 22 | 39 | 42 | 8 / 3.5 | 76% | 22 | 628 |
| UD Under value x book gap top2 | 2-pick | 24-25 | +13 [-13,39] | 143 | 37 | 24 | 7 / 5 | 62% | 12 | 192 |
| | | 25-26 | +3 [-21,27] | 153 | 10 | 28 | 6 / 6 | 65% | 11 | 240 |
| | | 26-27 | +34 [-24,91] | 45 | 31 | 14 | 7 / 5 | 60% | 8 | 133 |
| control: UD Under value top10 | 2-pick | 24-25 | +8 [-2,19] | 476 | 81 | 52 | 6.5 / 5 | 47% | 6.5 | 380 |
| | | 25-26 | +12 [1,23] | 487 | 118 | 50 | 6.5 / 5 | 46% | 6 | 344 |
| | | 26-27 | +26 [6,46] | 159 | 81 | 26 | 4 / 3 | 44% | 3.5 | 255 |
| control: UD Under value top10 | Flex-4 | 24-25 | +9 [-12,29] | 151 | 26 | 36 | 6.5 / 6 | 57% | 14.5 | 305 |
| | | 25-26 | +3 [-16,24] | 157 | 11 | 54 | 9 / 6.5 | 60% | 19 | 333 |
| | | 26-27 | +59 [17,104] | 53 | 62 | 22 | 6 / 5 | 52% | 7.5 | 224 |
About 1 slip a day per rule (UD top10 2-pick about 2.6). Underdog 2024-25 and 2025-26 paid the old 3x on 2-pick: as paid, the gap rule is -2 and -4 (control -6 and +4). The PP Flex-6 result comes after choosing among about 900 variants, and the rule's validation flat ROI is negative.

## Adds to current sets or overlaps?
- PrizePicks >=3 apps: 18% already in the PP Under top10; the rest +2.5% flat [-2,7].
- Underdog >=1 better than Betr: 22-28% already in UV; the rest +2.6 to +3.3 [-4,9].
- Sleeper/Fliff gap rules: 0-32% inside the published sets; the rest -2 to +5, intervals include zero.
- Nothing adds a set.

## Checks
p_mkt two sides sum to 1.0 (537,646 pairs). 117 defect rows dropped. 3 legs spot-checked against raw x2_legs rows (dysondaniels steals 12-20, rjbarrett fantasy 12-22, devinbooker 1H points 12-12): line, multiplier, stat and result match. Slips were not hand-checked one by one (shared builder and settlement). Underdog has two non-alternate lines on 2.6% of player-props (lower and higher payout).

## Not testable or not done
- "App unchanged while others moved in the last N hours": only window/close snapshots (book morning snapshots missing in 2026-27); X2_TIMING_R1 covers what exists.
- Underdog price anchor on 2024-25 and 2025: two-sided non-1x prices almost absent.
- Slip splits to Nov 8 / from Nov 9: not produced (the walk-forward split used here is Nov 20).
