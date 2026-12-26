# X2 UDBLEND7 R1 - attack and replication of the "Underdog blended ranker" side finding

Run 2026-12-26. Script `nba/research_x2_udblend7.py`, Actions run 51922036872 (with the X2_CORR7 defect legs removed; section 10), output `nba_research.x2_udblend7_out`. Data through 2026-12-23. Own loader, selection, pairing and payout code; the latewin7 script is not imported. $2 per slip. ROI % on stake, [95% day bootstrap]. Season order everywhere: 2024-25 / 2025-26 / 2026-27.

## Verdict

**Not a doubling. Treat it as the same candidate with, at most, a small unproven tweak (about +0 to +3 ROI points).** The +14% reproduces (+13.0 here), but it rests on today's 3.5x applied to the past, a favourable pairing and placeholder multipliers. No look-ahead in the blend itself. Nothing to elect.

## 1. What the blended ranker is

- p = logit mean, 50/50, of (a) baseline v2 layer D probability at the app line and (b) the no-vig probability of the same line, averaged over 9 sportsbooks at the `window` snapshot. No sportsbook price: p = baseline.
- Score = p / break-even, break-even = 6.5^(-1/3) / multiplier. Top 10 LESS, one leg per player, split over tip waves, 2-pick slips packed inside a wave.
- Weights are **not fitted** (fixed 0.5). Baseline maps are fitted on months before the date. News cut 15:20 ET.

| Leak check | Result |
|---|---|
| Later board, later price, results, box-score starter flag | Not used in this cell (arm A0) |
| Book price captured after the Underdog line | 2024-26: 0%. 2026-27: 4.1%; blanking them: +9.4 vs +9.5 |
| Underdog line captured before the 15:20 news cut | 9% / 32% / 16% of legs. Dropping those legs: blend +9.5 (unchanged), baseline +3.3 to +0.7 |
| Coverage filter "game must also have a close board" | A forward-looking filter. 2024-26 effect about +1; in 2026-27 it moves -2.1 to +2.9 |
| Multipliers 2024-25 / 2025-26 | 99.4% missing / all 1.0 by default. **Unknown, not 1.0** |

## 2. Replication, then the proper rules

Blend, top 10 LESS, 2-pick.

| Step | Slips/day | All [95%] | by season |
|---|---|---|---|
| Source study | 2.6 | +14.0 [5.6, 23] | +9.9 / +17.9 / +15.8 |
| Mine, study-like (board loader) | 2.6 | +13.0 [4, 22] | +9.9 / +17.9 / +3.2 |
| Mine, study-like (x2_legs loader, its stored p_mkt) | 2.7 | +11.8 [3, 21] | +7.9 / +20.1 / -3.0 |
| + 3x before 2026-02-20 | 2.6 | +2.0 [-6, 10] | -5.0 / +9.1 / +3.2 |
| Strict playability, one daily placement, all games, 3.5x | 4.8 | +9.5 [3, 16] | +8.0 / +14.2 / -2.1 |
| Same, dated 3x / 3.5x | 4.8 | -0.8 [-7, 5] | -6.5 / +5.4 / -2.1 |

2024-25 and 2025-26 match the source to the decimal. Its 2026-27 +15.8 (77 slips) does not reproduce.

The 3x-before-2026-02-20 date is an assumption carried from earlier studies. For a forward decision use 3.5x, but then also use today's multipliers (section 5).

### Pairing (all games, 3.5x; dated in brackets)

| Pairing | Blend all | by season | Baseline all |
|---|---|---|---|
| Rank-adjacent | +9.5 (-0.8) | +8.0 / +14.2 / -2.1 | +3.3 (-6.3) |
| Best with worst | +10.1 (+0.1) | +9.7 / +13.2 / +0.8 | +5.8 (-3.9) |
| Random, mean of 200 [5th, 95th] | +9.2 [6.3, 12.2] (-0.7) | +6.4 / +13.1 / +5.3 | +6.5 [3.5, 9.1] (-3.3) |

"Baseline" is baseline v2 layer D alone, everything else identical. It is not the availability-adjusted ranker of X2_UDV_R1. I did not force one leg per game; same-game opposing pairs take factor 0.963; same-team pairs are not allowed.

## 3. Blend against baseline

| Measure | Blend | Baseline |
|---|---|---|
| Leg hit, top 10 LESS, all | 55.9% [54.5, 57.5] | 55.5% [54.1, 56.9] |
| Leg hit by season | 55.5 / 57.0 / 53.7 | 55.1 / 56.4 / 53.2 |
| Legs chosen only by that ranker, hit | 54.8 / 53.6 / 56.0 | 53.6 / 50.9 / 52.9 |
| Priced by a sportsbook | 72% | 86% |

- Paired day difference, adjacent pairing: +6.2 [1.1, 11.4]; by season +9.0 / +5.5 / -1.5. With pairing averaged out the gap is +2.7 (+2.9 / +2.4 / +2.9). The rest of the +6.2 is pairing luck.
- The leg-level gap is 0.4 hit points (about 0.7% per leg). The swapped legs favour the blend by about 2 hit points on some 1,170 legs a side, which is not significant (my rough estimate).
- On all priced legs the market does improve probability: log loss 0.7050 to 0.6925 (dev), 0.6962 to 0.6880 (2026-27). That improves calibration much more than it improves the top 10.

### Weight fitted on development only

Development = 2024-25 and 2025-26 to 2026-01-31; validation = rest of 2025-26.

| w (book share) | dev slip ROI | dev leg hit | val slip | 2026-27 slip |
|---|---|---|---|---|
| 0 | +3.8 | 55.8 | +3.8 | -0.6 |
| 0.25 | +5.7 | 55.8 | +6.0 | -4.9 |
| 0.5 | +13.4 | 56.1 | +4.5 | -2.1 |
| 0.75 | +11.7 | 56.6 | +7.2 | +1.3 |
| 0.8 (dev best) | +16.7 | 57.2 | +0.0 | -1.8 |
| 1.0 | +12.4 | 56.2 | -0.8 | -4.3 |

Freezing the development best (0.8) gives validation +0.0 and 2026-27 -1.8. The weight is not identifiable from top-10 results.

## 4. Neighbours (rank-adjacent, 3.5x)

| Top N | 5 | 8 | 10 | 12 | 15 | 20 |
|---|---|---|---|---|---|---|
| Blend 2-pick | +7.8 | +11.4 | +9.5 | +8.5 | +9.7 | +7.6 |
| - 2026-27 | -20.5 | -4.9 | -2.1 | -1.8 | -1.5 | -6.0 |
| Baseline 2-pick | +6.0 | +4.9 | +3.3 | +3.1 | +2.9 | +2.8 |
| Blend 3-pick Flex | +2.9 | +4.4 | +1.9 | +2.0 | +1.3 | -0.6 |
| Baseline 3-pick Flex | -2.6 | -2.3 | -3.8 | -3.9 | -4.8 | -4.4 |

| w at top 10 | 0 | .1 | .25 | .4 | .5 | .6 | .75 | .9 | 1 |
|---|---|---|---|---|---|---|---|---|---|
| 2-pick | +3.3 | +4.5 | +4.5 | +8.1 | +9.5 | +8.5 | +9.4 | +7.3 | +7.4 |

MORE is negative (blend -10.6, baseline -8.9 on 2-pick); both sides +4.7 / +2.8. The curve is smooth, so the direction (more book weight helps a little in 2024-26) is plausible. It does not show in 2026-27.

## 5. The price attack

In 2026-27 Underdog prices off the market: median multiplier 1.01 at book p .45, 0.90 at .50, 0.84 at .55, 0.77 at .60. Only 14.6% of main-line rows are exactly 1.0x. In 2024-26 everything is treated as 1.0x.

| 2024-26 multiplier case (2026-27 as stored) | Blend all, 3.5x / dated | Baseline all, 3.5x / dated |
|---|---|---|
| 1.0 (as studied) | +9.5 / -0.8 | +3.3 / -6.3 |
| 3% haircut | +4.0 / -5.6 | -1.8 / -10.8 |
| 2026-27 tilt only (price relative to p = .5) | +5.9 / -4.0 | +2.6 / -7.0 |
| 2026-27 full price curve | -9.6 / -17.7 | -12.3 / -20.2 |

The full curve is a stress case, not a measurement: old lines were nearly all balanced (only 0.6-0.8% more than .04 from even, against 30% now). But nothing proves the old 1.0x.

In 2026-27, keeping only 1.0x lines (the existing candidate's filter): blend +9.2 [-11, 31] on 261 slips, baseline +9.3. **No difference where prices are real.**

## 6. Multiplicity

- Source study Underdog cells: 469; median -14.6, 99th percentile +30.9; 15 cells (3.2%) reach +13.95. Its 95 two-pick cells: median +0.8, max +21.6.
- Permutation (results shuffled within day and side, 500 draws, best cell each time). 36 study-like cells: best-cell median -1.8, 95th +5.6, maximum +13.8. 84 cells: 95th +7.2, maximum +13.8. Observed best +20.9.
- So the ranking beats no-skill selection at these cell counts. That says nothing about blend over baseline, or about the price. The project has read far more Underdog cells than this, and 2026-27 many times.
- Random legs, same slips: -6.4 at 3.5x (-14.9 dated); by season at 3.5x -4.9 / -5.7 / -14.3.
- I read about 300 cells.

## 7. Risk: frozen rule (w .5, top 10 LESS, one daily placement, rank-adjacent, 2-pick)

Drought = days with slips and none paying more than the stake. Bankroll = 95th percentile 170-day drawdown / 0.25.

| Version | Slips/day | All [95%] | by season | Profit $ | Max DD $ | Losing run | Drought | Losing days | Bankroll $ |
|---|---|---|---|---|---|---|---|---|---|
| Legs once, 3.5x | 4.8 | +9.5 [3, 16] | +8.0 / +14.2 / -2.1 | 437 | 101 | 11 | 4 | 54% | 441 |
| Legs twice, 3.5x | 8.9 | +8.5 [2, 15] | +7.9 / +10.6 / +3.0 | 730 | 201 | 9 | 2 | 50% | 777 |
| Once, dated | 4.8 | -0.8 [-7, 5] | -6.5 / +5.4 / -2.1 | -35 | 188 | 11 | 4 | 54% | 743 |
| Twice, dated | 8.9 | -1.6 [-7, 4] | -6.6 / +2.2 / +3.0 | -138 | 381 | 11 | 2 | 55% | 1404 |
| Once, 1.0x only in 26-27, 3.5x | 4.7 | +10.9 [4, 18] | +8.0 / +14.2 / +9.2 | 497 | 101 | 11 | 4 | 53% | 399 |
| Twice, 1.0x only, 3.5x | 8.8 | +9.4 [3, 16] | +7.9 / +10.6 / +10.2 | 797 | 201 | 8 | 3 | 49% | 717 |
| Baseline once, 3.5x | 4.8 | +3.3 [-3, 10] | -1.0 / +8.7 / -0.6 | 152 | 158 | 18 | 4 | 58% | 625 |
| Baseline once, 1.0x only | 4.7 | +4.4 [-2, 11] | -1.0 / +8.7 / +9.3 | 203 | 158 | 18 | 4 | 57% | 559 |

If the old prices were below 1.0x, the 2024-26 figures in this table are too high.

### Flex, same legs (current table, legs once)

| Picks | Blend: slips/day, ROI [95%], by season, max DD, losing run, drought, losing days | Baseline ROI |
|---|---|---|
| 3 | 3.0, +1.9 [-4, 8], -2.9 / +7.4 / -0.3, $114, 8, 5, 53% | -3.8 |
| 4 | 2.0, +10.7 [-1, 23], +8.7 / +12.7 / +10.9, $122, 12, 8, 67% | +3.8 |
| 5 | 2.0, +6.2 [-8, 21], -3.7 / +13.6 / +16.0, $162, 12, 8, 61% | -1.3 |
| 6 | 1.0, +21.7 [-12, 61], -4.3 / +35.9 / +66.4, $149, 20, 20, 79% | +28.6 |

Flex tiers are today's for all seasons (older tables unknown); all intervals include zero. 4-pick depends on the 3-of-4 = 1.4x tier. 3 to 6 picks Standard not built (owner's rule: no Underdog Power above 2 picks).

## 8. Exact definition, if it is to be shadow-tracked (not elected)

Underdog, LESS, main higher/lower lines showing 1.0x at entry, no alternates, no prediction picks, open only. p = 1/(1+exp(-(logit(p_base)+logit(p_book))/2)), p_base = `x2_bv2_price(date,'D',player,prop,line)` conditional on no push, p_book = mean two-way no-vig probability of that exact line over the 9 books at entry; unpriced: p = p_base. Skip a 1.0x line with p_book >= .62 on that side (likely promo). Rank by p, one per player, top 10, one entry after the 15:20 ET injury report, rank-adjacent 2-pick Standard with two teams, $2, each leg once. Record the multiplier shown. Shadow it beside the current candidate on the same days.

## 9. Checks and limits

- `p_over` re-implementation matched `x2_bv2_price` on 150 of 150 random legs.
- Official settlement matched for 93% of board legs (99.7% of x2_legs legs) and agreed with the box score on all matched; unmatched graded from the box score.
- Spot checks against raw rows: 2024-10-24 Wallace PRA U11 (8) won, Braun rebounds U4 (7) lost, paid 0. 2025-11-17 McBride points U13.5 (25) lost, Cunningham did not play, refunded. 2026-12-23 Stewart R+A U5.5 (5) and Hayes U7.5 (7) won, 3.5 x 1.08 = 3.78.
- Not done: the availability-adjusted x2_base2 ranker blended with the book price; one-leg-per-game variant; real old multipliers (not stored).

## 10. X2_CORR7_R1 defect legs removed

All numbers above come from the rerun without them. They do not change this result.

| Filter (no outcome used) | Legs removed, board loader (of 307k) | x2_legs loader (of 287k) |
|---|---|---|
| Line below 0 (the `double_double` defect) | 0 (that market is not among my 8) | 0 |
| p_mkt >= .62 at 1.0x or unknown multiplier (promo stored as regular) | 3 | 4 |

- Headline before and after: +9.5 [3, 16], by season +8.0 / +14.2 / -2.1; no change at one decimal.
- I did not apply corr7's other line filter (more than 1.0 from the consensus line).
- Old Underdog boards storing no modifiers is a real risk to 2024-26 for both rankers; section 5 shows how far it can move them.
- Corr7's nearest cell (2-pick Standard, top 3 slips a day by expected value, +13 [1, 24]; its top 5/10/15 give +1 / -2 / -1 on 2026-27) uses a different ranker and selection. I did not re-run it. Neither study shows a dependable Underdog 2-pick gain on 2026-27 at top 5 to 15.
