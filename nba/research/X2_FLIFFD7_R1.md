# X2 FLIFFD7 R1 - attacking and extending the Fliff "published" ranking

Research only. Script `nba/research_x2_fliffd7.py` (run 51907523107), aggregates in `nba_research.x2_fliffd7_out`. $10 stake. Intervals are 95%, day-clustered. 2026-27 has been read many times; nothing here is untouched test data. No rank parameter was changed or tuned. About 600 cells are reported, with no multiplicity correction.

## Verdict: ELECT SMALL - top 5 legs a day, 2-pick Max, 2 slips ($20 a day)

It stands on real 2026-27 boards only. The derived history does NOT support it (it is around zero or negative), and it also cannot refute it (it fails to reproduce 2026-27, section 3). If the directive "derive from history and use if positive" is read strictly, the answer is REJECT. Top 10, 3-pick and larger are not elected.

Plan on less than the headline: the frozen first-half/second-half test gives top 5 per leg +9 [-14,34] and 2-pick +29 [-13,78], against +23 and +58 in the walk-forward figures.

## 1. Reproduction

My rank code reproduces `x2_fs_picks` A_pub / fliff: top 10 470 of 470 legs identical, 0 multiplier differences, 0 status differences, mean probability difference 0. No mismatch. (`research_x2_fs.py` was not imported. The base probability HP comes from `research_x2_final` functions and stored monthly parameters; HP itself was not re-derived from scratch.)

| top N | legs | days | hit % | break-even % | per-leg ROI % |
|---|---|---|---|---|---|
| 5 | 227 | 47 | 59.5 | 49.0 | 22.9 [8.7,36.4] |
| 10 | 455 | 47 | 57.4 | 51.1 | 13.1 [2.0,24.0] |

### Inputs and availability
| input | source | available before placement? |
|---|---|---|
| multiplier, line, side | `nba_market.fliff_pickem_board` (public Pick'Em feed, main lines, one capture per slate, median 3.4 h before tip) | yes, it is the board |
| Fliff leg's sportsbook de-vig p_mkt (same line) | sportsbook window snapshot, minutes before the board | yes; missing on 59% of top-10 picks |
| other apps' prices inside HP | strict-price stamp | rule "stamp <= board + 10 min" applied: 5,409 late prices dropped (all November); Fliff HP and picks unchanged |
| availability / minutes | `x2_avail_minutes` cut=2 | by the pipeline's definition ("information at line capture"); not independently re-checked |
| line still offered after the board | - | cannot be checked: only one Fliff capture a day |

### Three slips checked by hand against raw board rows (2-pick, ranks 1+2)
Multipliers and capture times match `fliff_pickem_board` for all six legs.

| date | legs (all Under) | result | product (floored) | P/L |
|---|---|---|---|---|
| 11-17 | Castle stocks 1.5 @1.75 (0, W); Anunoby stocks 1.5 @2.15 (3, L) | lost | 3.76 | -$10 |
| 12-01 | Simons reb+ast 3.5 @2.05 (2, W); Antetokounmpo stocks 2.5 @1.70 (1, W) | won | 3.48 | +$24.80 |
| 12-15 | M. Thomas steals 0.5 @2.45 (0, W); DeRozan rebounds 1.5 @2.20 (4, L) | lost | 5.39 | -$10 |

## 2. Where the profit comes from (top 10, 47 days)

| question | finding |
|---|---|
| Unders effect? | 98% of picks are Unders, but all Unders on the board lose about 6%, all Overs about 12%. Matched random control -7.0%; rule minus control +20.0 [10.1,29.7]. Not a blind Under effect. |
| Multiplier lagging the sportsbook? | No. The sportsbook says the picks are below break-even (-1.8 points top 5, -3.9 top 10). Ranking by sportsbook p x multiplier returns -1.2% [-11,9]. |
| Which part of the model? | Only the full recalibration works: HP x mult 2.5%, baseline p x mult 2.2%, probability alone -2.5%, full rule 13.0% (top 10). This is fragile. |
| A few props? | Steals + blocks + stocks = 58% of picks. All props except points and rebounds are above zero; no single prop's interval excludes zero. |

| slice | share % | hit % / break-even % | ROI % |
|---|---|---|---|
| Under | 98 | 57.4 / 51.2 | 11.8 [1,22] |
| stocks | 22 | 62.1 / 50.8 | 20.2 [-0,39] |
| steals | 23 | 48.1 / 46.5 | 5.0 [-22,33] |
| blocks | 13 | 53.2 / 50.7 | 6.1 [-18,28] |
| threes | 9 | 60.0 / 51.4 | 31.6 [-7,78] |
| pra / pts+reb / pts+ast / reb+ast | 6 each or less | 61-69 / 53-55 | 11 to 30, all span zero |
| mult <1.7 | 18 | 70.2 / 67.0 | 4.3 [-10,19] |
| mult 1.8-1.95 | 25 | 65.8 / 54.2 | 21.1 [5,37] |
| mult 1.95-2.2 | 13 | 58.7 / 48.9 | 19.9 [-5,46] |
| mult >=2.2 | 37 | 43.2 / 39.8 | 11.1 [-12,32] |
| line = sportsbook main line | 35 | 65.7 / 57.1 | 14.6 [-1,30] |
| no sportsbook line | 58 | 51.7 / 46.0 | 14.0 [0,29] |
| minutes <20 / 20-28 / 28-34 / 34+ | 14/36/35/14 | | -1 / 16 / 20 / 4 |
| spread < -6 / -6..0 / 0..6 / >6 (negative = favourite) | 21/25/30/24 | | 17 / 7 / 9 / 20 |
| games that day 1-4 / 5-7 / 8-9 / 10+ | 27/25/17/31 | | 4 / 36 / 4 / 8 (no monotone pattern; do not filter on it) |

### November to December fade: noise, not a pricing change
- Fliff's multiplier is a stable ~0.91 x fair: every week the average leg is worth -8.5% to -9.3% against de-vig, overround 1.0975 to 1.0977.
- Per-leg Dec minus Nov: top 10 -10.3 points [-32.4,+12.0]; top 5 0.0 [-28,29].
- Weeks: top 10 positive in 6 of 8 (10.9, 7.9, 21.3, 26.6, 24.3, -7.9, 13.2, -9.8 last partial week).
- The only fresh day (12-23) gives +6.5% on 10 legs; says nothing.

## 3. DERIVED history (not real Fliff boards)

Pricing function fitted on 76,314 priced 2026-27 Fliff legs: log multiplier on fair probability (cubic), prop, side. R2 0.955, residual sd 0.0213, 5-95% -3.1% to +3.2%; fit on November predicts December with bias -0.0000. The residual does not predict results (coefficient -0.68 [-1.76,0.57]). It was applied to PrizePicks/Underdog main lines (both sides), with three residual treatments: none; iid noise (15 draws); "informed" noise (conditioned on outcome, 15 draws).

| season | noise | top 10 per leg | top 10 2-pick | top 10 3-pick | top 5 2-pick | random top 10 per leg |
|---|---|---|---|---|---|---|
| 2024-25 | none | -4.4 [-9,-0] | -5.6 [-15,3] | -12.0 [-29,6] | 2.5 [-11,17] | -9.5 |
| 2024-25 | iid | -1.8 [-4,1] | -3.3 [-7,1] | -11.2 [-18,-4] | -4.8 [-10,1] | -8.7 |
| 2024-25 | informed | -5.7 [-8,-3] | -12.4 [-17,-8] | -26.6 [-33,-21] | -17.3 [-23,-11] | -8.7 |
| 2025-26 | none | 0.6 [-3,5] | 1.9 [-6,10] | -7.7 [-21,7] | -3.4 [-15,9] | -5.5 |
| 2025-26 | iid | 1.3 [-1,4] | 4.4 [-1,9] | -1.7 [-9,6] | 9.2 [2,16] | -9.1 |
| 2025-26 | informed | -1.8 [-5,1] | -1.9 [-7,4] | -9.9 [-19,-1] | -3.7 [-11,4] | -9.1 |
| 2026-27 | none | -6.0 [-14,2] | -10.6 [-23,2] | -31.1 [-51,-10] | -13.0 [-34,9] | -7.1 |
| 2026-27 | iid | -0.4 [-5,4] | 0.3 [-8,9] | -6.3 [-19,7] | 2.2 [-9,13] | -8.4 |
| 2026-27 | informed | -4.0 [-8,-0] | -6.0 [-13,1] | -17.4 [-28,-6] | -1.7 [-13,9] | -8.4 |

What this can prove: the ranking has some skill over random legs on other boards (about +1 to +10 points per leg on derived boards), and that skill alone does not reliably beat a ~0.91 x fair price.
What it cannot prove: whether Fliff's real multipliers were beatable. The derived 2026-27 gives about -6 to 0 per leg where the real boards give +13. The derived board has different lines and far fewer steals/blocks/stocks, where the real picks sit.
`fliff_sb` (Fliff sportsbook odds, 2026-27 only): top 10 per leg 4.1 [-5,13], 2-pick 9.5 [-8,28]; top 5 per leg 9.3 [-1,20].

## 4. Out of sample inside 2026-27, and the same rule elsewhere

| test | top 5 per leg | top 10 per leg | top 5 2-pick | top 10 2-pick |
|---|---|---|---|---|
| frozen on dates before 11-27, tested after | 9.4 [-14,34] | 4.7 [-11,21] | 29.5 [-13,78] | 17.3 [-13,50] |
| walk-forward, first half | 23.5 [4,42] | 17.5 [4,32] | 60.1 [16,105] | 42.2 [10,77] |
| walk-forward, second half | 22.4 [2,43] | 9.0 [-7,26] | 55.7 [15,97] | 24.8 [-5,56] |
| Nov | 22.9 [7,40] | 17.6 [4,31] | 53.9 [16,95] | 41.8 [12,72] |
| Dec 1-22 | 22.9 [-1,47] | 7.3 [-12,26] | 63.2 [16,111] | 21.5 [-13,57] |

2-pick figures here use every cross-game pair of the day's picks, which removes grouping luck (X2_PLACE7's 35 vs 14 gap between A_pub and A_pub_strict top 10 is that kind of luck).

Same rule, unchanged (per-leg ROI %, top 10; control = random legs):

| app | 2024-25 | 2025-26 | 2026-27 | 2026-27 control |
|---|---|---|---|---|
| Sleeper | - | - | 4.5 [-4,13] | -17.9 |
| Underdog | 1.5 [-3,6] | 5.9 [2,10] | -0.3 [-11,11] | -15.0 |
| PrizePicks (flat power-3 price) | -2.4 [-7,2] | 4.4 [0,8] | -8.2 [-19,2] | -12.8 |
| Betr (flat price) | - | 4.0 [-0,8] | -5.6 [-14,3] | -13.8 |

2-pick top 10 slips: Sleeper 11.3 [-5,28]; Underdog 2.4 / 12.2 [4,21] / 4.4 [-17,27]; PrizePicks -16.4 / 0.1 / -59.9 (2026-27 has very few slips); Betr -9.5 / -23.7. None of these is electable.

## 5. Risk, real Fliff boards, published window (11-02..12-22), Max, $10

Slips are disjoint (one leg in one slip), cross-game, official floor and void rules. "random" = median over 500 groupings; "rank" = pairs in rank order. Drought = consecutive days with no winning slip. Bankroll = 4 x max drawdown (so that drawdown is 25%).

| top, k, grouping | slips/day | ROI % | profit $ | max DD $ | losing-day run | drought | losing days % | bankroll $ (boot 95) |
|---|---|---|---|---|---|---|---|---|
| 5, 2, random | 2.0 | 55.8 [25,86] | 515 | 73 | 4 | 3 | 39 | 291 (594) |
| 5, 2, rank | 2.0 | 59.2 [20,101] | 551 | 86 | 5 | 3 | 34 | 344 (490) |
| 5, 3, random | 1.0 | 77.0 [18,138] | 285 | 99 | 9 | 9 | 77 | 395 (880) |
| 5, 3, rank | 1.0 | 122 [-7,263] | 451 | 137 | 10 | 10 | 76 | 549 (680) |
| 10, 2, random | 4.7 | 34.2 [13,57] | 754 | 115 | 3 | 2 | 40 | 459 (984) |
| 10, 2, rank | 4.7 | 33.3 [5,62] | 730 | 110 | 3 | 2 | 36 | 441 (1086) |
| 10, 3, random | 2.7 | 50.8 [11,97] | 566 | 127 | 4 | 4 | 57 | 507 (1404) |
| 10, 3, rank | 2.6 | 41.9 [-10,93] | 461 | 120 | 5 | 5 | 55 | 480 (1226) |

4 to 6 picks (top 10, rank order) collapse to -7 / -100 / -100 with losing runs of 16 to 28 days; random grouping is positive on average but every interval spans zero except 4-pick. Do not use.

## 6. Wiring, if elected

1. Board: the latest `window` capture of `nba_market.fliff_pickem_board` for today's slate; main lines, both sides, 11 stats; playable legs only (open, not promo or special), tip in the future.
2. Probability p: ridge logistic (lambda 30), refit weekly on all graded Fliff legs from earlier weeks (needs >= 2000). Features: 1, logit HP, logit base - logit HP, logit p_mkt - logit HP (0 if none), has p_mkt, logit q - logit HP, max(0, -logit q - 1), max(0, logit q - 0.4), side=Over, Over x logit q; q = 1/multiplier clipped to .01-.98. Shrink toward HP (coefficient 1 on logit HP, 0 elsewhere). HP = `research_x2_final` design "c" with the current month's parameters; base = baseline p_core.
3. EV = p x multiplier - 1. Sort by EV descending (ties: player, prop, line); one leg per player; take 5.
4. Slips: 2-pick Max, $10: ranks 1+2 and 3+4, skipping forward to the next rank when the two are in the same game; each leg in one slip only.
5. No EV threshold, no prop/side/day filter (none was tested as a rule).
6. Stop rule suggestion (a judgement, not tested): pause at a $150 drawdown, above the bootstrap 95% of $123-149 for 2 slips a day.

Exposure: one leg is in at most one slip, $10.

## Not done, and why
- Line survival and multiplier change between board and submission: one capture a day. Entry limits and account restrictions: not measurable from data.
- No Fliff Pick'Em board before 2026-10-26, so no second real season.
- Only Max was priced; Fliff Flex was not tested here.
- The Fliff same-game void chain as applied in practice is unconfirmed (X2_APP_RULES_OFFICIAL).
- HP, availability and baseline inputs are taken from the existing pipeline, not rebuilt. Online research was not part of this attack.
