# X2 LAYER2 R1: layers and signals on baseline-ranked bands (research only, 2026-12-24)

Script `nba/research_x2_layer2.py` (workflow `nba-research-run.yml`). Search run 51635275203, test run 51636983478.
Tables: `nba_research.x2_layer2_cells` (saved cells), `_main` (layer main effects), `_out` (FDR, thresholds), `_test` (final test).

## 1. Verdict
- **No layered rule is proven.** None of the 15 pre-registered rules has a 95% interval above zero ROI, and none has an uplift interval above its own base selection.
- The 3 FDR survivors in the shortlist all lost in the final test (UD threes disagree_base_mkt -13.7%, UD threes mkt<.50 -23.5%, Fliff threes hr5>=.8 -11.6%).
- Helping layers are barely above chance at raw thresholds. Hurting layers are far above chance (dev + validation only).

## 2. Protocol
- Development 2024-25 (weight 0.5) + 2025-26 to 01-31 (weight 1); validation 02-01 to 06-30; final test 2026-27 (10-20..12-22). Sleeper/Fliff: dev 10-20..11-09, validation 11-10..11-30, test 12-01..12-22.
- Test outcomes were blanked at load in the search. The shortlist was committed before the single test run (commit b45f359). These dates were seen by earlier X2 studies, not by this search.
- HP = `research_x2_final` code with the stored monthly parameters; baseline probability = availability-adjusted x2_base2.
- Pools: PrizePicks and Betr regular lines only (goblin/demon and Betr alternates have no usable multiplier in development); Underdog captured or price-derived multipliers only (default rows out); Sleeper/Fliff captured. One leg per player per day. A layer is applied first, then top N is taken (refill within the day's best 300 legs of the ranking).
- 178 single layers, 190 fixed pairs of 20 a-priori layers, 14 re-weights; 5 apps x U/O/both x ALL + 10 prop families x 3 ranking keys x N 3/5/10/20/40. 250,544 cells tested. Cells are nested and correlated.
- Placebo: outcomes shuffled within day x app x side x family x price bucket, 20 times, same rules.

## 3. Search: passes against chance (rule: dev test, then validation same direction with z >= 1)
| rule | help passed / chance mean (p95) | hurt passed / chance mean (p95) |
|---|---|---|
| dev FDR q .10, all cells | 113 / 21 (49) | 6,792 / 89 (143) |
| dev z >= 2 | 1,321 / 1,130 (1,351) | 12,390 / 2,604 (3,007) |
| dev z >= 2.5 | 657 / 416 (529) | 7,429 / 1,049 (1,251) |
| dev z >= 3 | 310 / 148 (212) | 4,292 / 392 (487) |
| z >= 2.5 and ROI > 0 in dev and val | 154 / 52 (72) | - |

- Help FDR survivors by app (per-cell global BH) / chance: PrizePicks 34 / 2, Underdog 54 / 1, Betr 5 / 0, Sleeper 19 / 12, Fliff 1 / 5. The 113 cells are 54 app x family x layer patterns.
- The permutation rate (21/113 = 19%) is above the nominal 10%.
- Largest dev z with validation support: 6.59, inside the shuffled maxima (4.3 to 6.9, long-shot multipliers widen the null).
- Re-weights: none passed FDR. Small same-sign gains: PrizePicks rw_gap and rw_hp_pb, Underdog rw_hp_pb (about +1 to +2 ROI points).

## 4. Final test (run once)
| # | rule | legs (per day) | hit / break-even | ROI [95%] | base ROI | random players mean, p | same-price p |
|---|---|---|---|---|---|---|---|
| 0 | PP threes U, score top20, gap 0-.25 | 219 (4.2) | 53.9 / 55.0 | -2.1 [-14.3, 10.2] | -12.0 | -12.3, .04 | .02 |
| 1 | PP threes U, score top40, pb>=.55 | 369 (6.3) | 48.5 / 55.0 | -11.9 [-20.9, -3.6] | -10.9 | -11.6, .55 | .56 |
| 2 | PP O, HP top20, gap>.25sd & total fav | 604 (14) | 53.3 / 55.0 | -3.1 [-8.8, 2.8] | -1.7 | -11.9, .007 | .01 |
| 3 | PP both, HP top5, gap>0 | 300 (5) | 57.7 / 55.0 | +4.8 [-4.9, 15.1] | +4.3 | -9.2, .008 | .005 |
| 4 | Betr points O, pb top20, base&mkt agree | 126 (3.1) | 54.8 / 55.0 | -0.5 [-19.1, 15.0] | -10.4 | -12.9, .05 | .06 |
| 5 | Betr combo U, HP top5, spread>=10 | 170 (5) | 52.4 / 55.0 | -4.9 [-19.8, 10.1] | -0.7 | -4.6, .50 | .44 |
| 6 | Betr both, pb top3, spread>=10 | 99 (3) | 56.6 / 55.0 | +2.8 [-13.7, 17.5] | +5.1 | -12.4, .045 | .04 |
| 7 | Betr threes U, HP top40, pb>=.55 | 197 (4.3) | 48.2 / 55.0 | -12.4 [-23.5, -2.0] | -11.2 | -10.4, .69 | .69 |
| 8 | Betr defence both, pb top5, pb>=.55 | 111 (2.7) | 53.2 / 55.0 | -3.4 [-18.5, 11.4] | -8.1 | -22.9, .009 | .02 |
| 9 | UD threes, HP top3, disagree base/mkt | 162 (2.7) | 47.5 / 55.4 | -13.7 [-27.0, -0.3] | -13.1 | -13.1, .54 | .56 |
| 10 | UD threes, pb top3, mkt<.50 | 180 (3) | 42.2 / 55.3 | -23.5 [-36.5, -11.3] | -7.8 | -13.3, .90 | .93 |
| 11 | UD combo, HP top20, mkt>=.58 | 426 (7.7) | 60.6 / 71.6 | -15.3 [-21.9, -8.4] | -11.6 | -14.4, .56 | .90 |
| 12 | Sleeper O, score top5, not b2b & low volatility | 105 (5) | 65.7 / 69.2 | -9.1 [-25.5, 6.6] | -1.6 | -26.1, .07 | .31 |
| 13 | Sleeper U, pb top3, mean10 against the side | 60 (3) | 68.3 / 66.5 | +3.7 [-16.5, 22.6] | -7.6 | -9.6, .13 | .09 |
| 14 | Fliff threes U, HP top10, hr5>=.8 | 185 (8.8) | 57.8 / 65.8 | -11.6 [-22.2, -0.8] | -3.9 | -8.3, .71 | .95 |

Before / after Nov 9 ROI (PP, UD, Betr rules): 0: -4.6 / -0.1; 1: -14.9 / -9.6; 2: -4.9 / -1.4; 3: +7.2 / +3.6; 4: -24.3 / +5.1; 5: -5.5 / -4.6; 6: +3.0 / +2.7; 7: -13.2 / -11.9; 8: +1.4 / -6.5; 9: -22.5 / -9.1; 10: -36.7 / -16.9; 11: -17.3 / -13.7.
The "random players" p-values test the whole selection (mostly the baseline ranking), not the layer. The layer's own effect is ROI minus base ROI; no interval excludes zero on the positive side.

## 5. Best layered rule per app
- PrizePicks: rule 3 (+4.8%, 5 legs/day), but the layer adds only 0.5 points to the unlayered top 5. Use the base.
- Betr: no layer beats the base (rule 6 +2.8% against base +5.1%).
- Underdog: nothing survived.
- Sleeper: rule 13 (+3.7%, 3 legs/day, 60 legs): a weak lead only.
- Fliff: nothing survived.
- Directionally consistent but still losing: PP threes Under gap 0-.25 (+9.9 points over base), Betr points Over agreement (+9.9), Betr defence pb>=.55 (+4.7).

## 6. Layers to avoid (development + validation; NOT re-tested on the final window)
Mean ROI change against the same selection, ALL-family cells, dev / validation points:
- PrizePicks: line harder than other apps (-13 / -14); base below market by 3+ points (-8 / -10); pb<.52 (-7 / -10); gap<0 (-7 / -8); line harder than market line (-7 / -10); market below .50 (-6 / -10); base and market disagree (-7 / -13); opponent allows less / DvP unfavourable (-3 to -4 / -7 to -10).
- Underdog: line harder than market line (-8 / -7); base below market (-7 / -5); pb<.52 and gap<0 (-6 / -4); opponent DvP or allowance unfavourable (-3 / -3 to -5); expected minutes < 20 (-5 / -3).
- Betr: line harder than market line (-15 / -10); line harder than other apps (-12 / -11); base below market, pb<.52, gap<0, median against side (-10 to -13 / -5 to -7); market below .50 (-8 / -7).
- Sleeper / Fliff: no robust hurt layer.
In words: do not take a leg the baseline or the market already dislikes, or a line that is worse than elsewhere.

## 7. Signals with no robust help
Referee crew tendencies, rest / back-to-back / 3-in-4, travel / time zone / altitude, day of week, slate size, season timing, injury vacated minutes, teammate counts, starter/bench, role change, age, position: no broad main effect in development and validation. Isolated cells exist; they are about what chance gives (Sleeper, Fliff) or did not hold.

## 8. Measured, assumed, not verified
Measured: everything above.
Assumed: break-evens from research_x2_pricing (PP power-3, UD standard-3, Betr perfect-3, Sleeper/Fliff 1/multiplier); injury `_w`, lines and cross-app lines available at decision time; 2024-26 referee crews equal the pre-game assignments (box-score crew); app snapshots taken together.
Not verified / not done: line movement and "books moved, app did not" (PP morning move exists for 2026-27 only; x2_sharpmove_legs uses close time and was excluded as not as-of); total/spread movement; PP goblin/demon and Betr alternates; slip correlation; independent replication. Why UD dev results reversed is unknown (UD 2024-25 multipliers are price-derived, which may overstate development ROI).
Another agent was repairing p_mkt for 2026-10-20..11-21 during this study: market-based layers in that window (test for PP/UD/Betr, development and validation for Sleeper/Fliff) may shift slightly.
