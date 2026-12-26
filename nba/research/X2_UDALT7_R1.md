# X2 UDALT7 R1 - attack on MULT7 Candidate 1 (Underdog alt-Under, Standard 2-pick, $2)

Script `nba/research_x2_udalt7.py` (run 51917971308 = first version; a later version adds the data-defect filter and a date filter on the overlap set). Pool table `nba_research.x2_udalt7_pool` (leg level, 13 MB, built by joining x2_legs, x2_settle_legs, x2_final2_scores and x2_strict_price on date, player, prop, line, side), selected legs `x2_udalt7_sel`. Day-clustered bootstrap 95%. 2026-27 has been read many times.

## Verdict: REJECT for election at the owner's bar
- 2026-27 reproduces: 229 slips, +35.8% [6, 66]. But from Nov 9 it is +30.5% [-1, 63], under the >45% bar (to Nov 8: +45.9% [-12, 115]).
- The history is not a test of the same thing: its legs are all alternate rungs, mostly market-anchored f2.1, no 1Q/1H or steals. Only 43 of 126,415 history legs are main lines, so the main-line form (the only one with quoted payouts) has no back data.
- Against the best of the 4,378-rule search (Underdog part, 1,124 rules) +35.8% is unremarkable.
- Real part: in 2026-27 the ranking beats matched random legs clearly. If it is run anyway, run it small; my judgement (not a computed figure) is that the true ROI is nearer +5 to +15% than +35%.

## Data defects (coordinator / X2_CORR7_R1)
Removed: line < 0 (2 legs in this pool) and regular lines off consensus by > 1.0 or single with p_mkt >= .62 (18). None is in the frozen selection: all headline numbers are unchanged. Consensus here = median line (the pool has no book count). Permutation p-values move slightly.
Stricter reading (drop ANY single line with p_mkt >= .62, alternates too, 9,239 legs): 2024-25 +8.7, **2025-26 -4.1** (dev -39.7, val +16.7), 2026-27 +35.8. So "positive in 2025-26" depends on those legs.
"2024-26 boards store no modifiers": main lines there show no modifier (true). The history selection is alternate rungs; 2024-25 multipliers are price-derived except 2 legs, 2025-26 are captured.

## Frozen rule by season and month (filtered)
| period | slips | per day | ROI [95%] | max DD $ | losing run | drought | losing days |
|---|---|---|---|---|---|---|---|
| 2024-25 (price-derived m) | 387 | 2.7 | +8.5 [-8, 25] | 45.9 | 6 | 38 | 56% |
| 2025-26 | 90 (57 days) | 1.6 | +7.1 [-25, 40] | 34.8 | 8 | 40 | 60% |
| dev (to 2026-01-31) | 420 | 2.5 | +5.2 [-11, 21] | 68.4 | 8 | 40 | 59% |
| 2025-26 to Jan 31 | 33 | 1.4 | -33.4 [-73, 5] | 34.8 | 8 | 40 | 74% |
| validation (rest of 2025-26) | 57 | 1.7 | +30.5 [-14, 74] | 14.0 | 5 | 7 | 50% |
| 2026-27 | 229 | 4.1 | +35.8 [6, 66] | 27.5 | 4 | 4 | 45% |

Months (slips / ROI [95%] / DD $): 24-10 7/-51 [-100,105]/7; 24-11 59/+15 [-38,66]/16; 24-12 31/+23 [-45,107]/22; 25-01 63/+9 [-30,45]/18; 25-02 77/+18 [-16,51]/14; 25-03 101/+5 [-25,37]/27; 25-04 48/-16 [-56,27]/23; 25-06 1 slip; 25-10 11/-46 [-100,-1]/12; 25-11 3/-100/6; 25-12 9/-49 [-90,22]/12; 26-01 10/+14 [-72,103]/8; 26-02 11/+24 [-54,129]/6; 26-03 22/+74 [-5,145]/6; 26-04 24/-6 [-69,52]/14; 26-10 49/+28 [-32,103]/11; 26-11 123/+44 [5,88]/24; 26-12 57/+24 [-30,84]/19.

Bankroll for a 25% worst drawdown (4 x DD): observed $27.5 -> $110; 2026-27 day bootstrap 99% $69 -> $276; 600-slip season at zero edge, 95% drawdown $164 -> $660; at +10% edge $107 -> $430.
Concentration: 207 players, top 10 legs (Booker); up to 6 legs from one game and 5 from one team on a day (the rule has no cap).

## 1. Playability and payout
- Board: 459 of 477 selected 2026-27 legs found at the captured snapshot with the identical multiplier (18 not matched by name/key). 111 sit under `_alternate` market keys. Other side offered for all graded legs. `side_status=1`, not prediction market.
- Last pre-tip snapshot (459 found): 299 same, 110 lower, 50 higher, mean ratio .986. Taking the close would cost roughly 3 points of slip ROI (arithmetic estimate).
- Stored quotes: all 26 priced fantasy+fantasy 2-picks (25 with a multiplier other than 1) equal 3.5*m1*m2 within .01. Prediction-market picks do not follow it.
- Quoted in a priced 2-pick, Lower: Steals, 3-Pointers, Blocks+Steals, Blocks, 1Q Rebounds.
- **Unproven:** 1Q Points and 1H Points Lower in a 2-pick (only seen in 3+ picks); alternate rungs (every quoted leg is `balanced`); same-game pairs (none quoted; 24 of 229 slips); multipliers above 1.17 in a 2-pick on these leg types (quoted range overall .61 to 5.5); dollar limits per player and per entry (the rules name them, no amounts stored).
- Settlement per stored rules: DNP void, tie void, a 2-pick with a void is refunded; 1Q/1H not voided if he plays later; early exit Lower graded on final stats. 17 void legs, settled that way.

## 2. Probability
- f2.1 p_win exists for steals, threes, 1Q/1H (2 nulls in 17,104 alt-Under candidates). Daily job (`x2_daily_final.py` calls final2): the 10 selected legs of 12-23 are there with the same p_win (max diff .00005) and still pass. Those rows are a replay (pre_tip false): weak evidence of daily behaviour.
- Anchor of the 477 selected legs: none 283, other app's line 170, another line 16, own price 8. History is mostly price-anchored.
- Logit of outcome on f2.1 and price: 2024-25 weights 1.00 / .04, 2025-26 .98 / .02, 2026-27 .46 / .48 (se .07/.06). In 2026-27 the multiplier carries as much information as the model; log loss .628 model vs .627 scaled multiplier alone.
- Not a blind low-count-Under effect: all 17,104 alt-Unders hit 57.6% vs 62.0% break-even (ROI -7.2%; steals -5.8, 1Q/1H -5.3, threes -9.9; every multiplier bucket negative).
- v <= 0 loses 6 to 12%, 0-.03 -1.5, .03-.06 +6.6, .06-.10 +14.1, > .10 +9.9.
- Calibration on v > .03: 1Q/1H +11%, steals +7, threes +23, blocks/stocks +8, other +2. m <= .7: model 85.7 vs hit 72.7 (overconfident, ROI -9); m .7-.85: 74.9 vs 67.6.
- Matched random (same day, family, multiplier bucket, 300 draws): slip ROI 5/50/95% = -27 / -6 / +14; none reaches +35.8.

## 3. Selection bias (500 shuffles each, 1,124 Underdog rules, filtered data, local run)
19 rules survive the search's screen; the candidate is 3rd of the 12 with computable slips; 1 of the 19 has a lower CI above 0.

| null | survivors (real 19) | p(best survivor >= +35.8) | p(best of ALL eligible >= +35.8) |
|---|---|---|---|
| outcomes shuffled within day (as asked) | 18.2 | .96 | 1.00 |
| within day x multiplier bucket | 0.2 | .004 | .87 |
| vigged price-implied outcomes | 0.3 | .016 | .83 |
| zero-margin price-implied | 41.9 | .77 | .99 |

The day-only shuffle is degenerate (it breaks the price-outcome link, best rules reach thousands of %). The unfiltered runner run gave .96 / .008 / .018 / .73.
- Pick the best rule on past 2026-27 weeks only: -4.8% [-60, 59] (53 slips); also requiring positive history: +6.7% [-32, 49] (91).
- Walk-forward threshold and top-N by week (always chose .05-.06, 15): from week 2 +43.8 [-4, 97] vs frozen same weeks +33.9; week 3 +39.3 vs 37.4; week 4 +17.9 vs 30.5. Drought 15.

## 4. Neighbours (2026-27; ROI, slips)
- Threshold 0 .. .06: +31.6 (281), +30.4, +32.7, +35.8 (229), +40.4, +49.6, +52.8 (97). History at the same thresholds: 2024-25 +12.6 / +15.9 / +15.5 / +8.5 / .06 -15.3; 2025-26 -2.2 / +7.5 / +7.2 / +7.1 / .06 +4.4.
- Top 5/8/10/15/20: +42.2, +40.6, +35.8, +39.2, +33.2.
- Drop steals +30.6; drop 1Q/1H +30.7 (drought 17); drop threes +23.0 [-8, 56] (DD $57); drop blocks/stocks +28.1. Only steals +8.0 [-35, 54]; only 1Q/1H +42.5 [7, 80]; only threes+other +14.5 [-22, 55].
- m < 1 +5.8 [-15, 26]; m > 1 +38.8; m <= 1.25 +17.4 [-6, 41]; m > 1.25 +65.5 [-15, 154].
- Main lines only +25.0 [-1, 51]; alternate rungs only +22.8 [-34, 89].
- Different games +35.2 [5, 67]; one leg per game +21.5 [-10, 55]; random pairing (400 draws) 5/50/95% = +17/+30/+43, median DD $35.
- Without best 1/3/5/8 days: +27.2, +18.1, +11.2, +0.8. Without best 3/5/10 slips: +24.1, +18.7, +8.8.
- Before / from Nov 20: +47.9 / +21.4.

Other structures, same legs (2026-27 / 2024-25 / 2025-26): Flex3 +30/+1/+7; Flex4 +115/-2/+14; Flex5 +118/+3/+54 (10 slips); Flex6 +566/-39/+332 (5 slips). Std 3+ is not allowed or not placeable. Not elected from this.

## 5. Overlap with the regular Underdog top-10 LESS (2026-27)
103 same player-days, only 2 the same prop. Daily profit correlation .12.
| set | slips | ROI [95%] | DD $ | losing run | drought | losing days |
|---|---|---|---|---|---|---|
| regular alone | 295 | +2.4 [-17, 22] | 66.0 | 12 | 4 | 62% |
| both, no cap | 524 | +17.0 [-1, 35] | 82.5 | 7 | 3 | 44% |
| cap 1, regular priority | 501 | +15.8 [-2, 34] | 72.9 | 7 | 3 | 38% |
| cap 1, alt priority | 461 | +24.3 [6, 43] | 77.5 | 7 | 2 | 44% |

## 7. If it is run small anyway (does not meet the bar)
Underdog open board option, fantasy pick (not Prediction), Lower, main line only, m != 1; f2.1 p_win - .5345/m > .03; one leg per player (cap 1 across the regular set too); top 10 by value; 2-pick Standard $2 paired in rank order, different games. Variant chosen after seeing 2026-27: 210 slips, 3.8/day, +27.7% [2, 53], DD $35.2, losing run 4, drought 4, 47% losing days; months +27/+30/+23; to Nov 8 +37.8, from Nov 9 +23.0; no history.
Slip screen must verify live: (a) the displayed multiplier, recompute v with it and drop/refill if v <= .03; (b) quoted payout = 3.5*m1*m2 (+-.01, rounded down), otherwise refuse; (c) do not place 1Q/1H Points until a 2-pick quote confirms it; (d) no Prediction pick in the slip; (e) any stake limit message.

Variants: the 1,124-rule search plus about 80 neighbour, structure, subset and walk-forward variants. Spot check: the first 3 slips match raw x2_legs / x2_settle_legs rows.
