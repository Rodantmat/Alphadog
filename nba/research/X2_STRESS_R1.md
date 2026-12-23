# X2 stress test R1: the two hints from the slip search (2026-12-23)

Code: `nba/research_x2_stress.py` (imports engine, engine_ext, phase3, pricing; edits none). Results: `nba_research.x2_stress_cells` (grid), `nba_research.x2_stress_out` (sections meta, replicate, legs, legs_base, family, family_slips, grid_placebo, rule, avail, avail_slips).

## Verdicts

| family | verdict |
|---|---|
| Underdog Unders ranked by edge | **Not supported** as a slip candidate. Leg selection beats the same-day universe, but its margin over break-even is about 1 point and does not hold out of sample at the slip level |
| Sleeper edge (all props) | **Not supported.** The +82% was produced by the simulated random leg pull; without it -7% |
| Sleeper hr20 on defense props, 2-3 pick Max | **Undetermined.** Small positive lead. About 640 slips needed to detect +10%, 2,550 to detect +5% (about 220 and 880 playing days at 2.9 slips/day) |

Nothing is ready to wire. No rule meets the owner bar in both 2026-27 windows.

## 1. Definitions (as the driver computes them)

- Underdog leg decimal = modifier x sqrt(3.5). edge = p_mkt - 1/decimal. p_mkt = mean two-way multiplicative devig over sportsbooks quoting both sides of the exact line. With modifier 1.0 (all default 2024-26 rows) edge order equals p_mkt order.
- Sleeper edge = p_mkt - 1/multiplier. hr20 = the player's hit rate against the line over the last 20 games.
- Legs without p_mkt cannot be ranked by edge and drop out. Priced share: Underdog 2024-26 about 94%; 2026-27 Unders 55-59%, Overs 43-45%. Sleeper Unders 65-77%, Overs 34-45%.
- The driver family `edge|unders` is **not regular-line only**: it holds all usable Unders, including lower and higher payout lines. Both universes are reported here (`driver`, `regular`). In 2026-27 `regular` means modifier within 0.005 of 1.0, a small subset.
- Pool = top K legs per day. Underdog: one leg per game, one per team, at least 2 teams, each leg used once. Sleeper: at least 2 teams.
- Unplayable legs in the frame: 0 (both apps).
- Windows: 2425, 2526, 26A = 2026-27 to Nov 8, 26B = from Nov 9. Sleeper: SEL = 10-20..11-20, TEST = 11-21..12-21.

Replication: the Underdog flex6 hint reproduces exactly (315 slips, +35.3%; 2425 +35.8, 2526 +42.4, 26A +1.4, 26B +18.6). **Without the simulated pull and substitution it is +29.4% with 26A -35.6% and 26B -13.0%**: both positive 2026-27 figures came from the simulation. Not reproduced: `edge|assists k6 flex5` (driver 142 slips +35%; here 131 slips -0.7%), cause not determined. The Sleeper replication used a different test window from the driver (55 slips at k16 max5 against 132), so the driver's stored no-pull figure is quoted.

## 2. Price realism (Underdog)

| table | before 2026-02-20 | from 2026-02-20 | from 2026-07-30 |
|---|---|---|---|
| Standard 2 / 3 / 4 / 5 | 3 / 6 / 10 / 20 | 3.5 / 6.5 / 10 / 20 | 3.5 / 6.5 / 12 / 20 |
| Flex 3 | 3 / 1 | 3.25 / 1.09 | 3.25 / 1.09 |
| Flex 4 | 6 / 1.5 | 6 / 1.5 | 7.2 / 1.4 |
| Flex 5, 6 | 10/2.5, 25/2.6/0.25 | unchanged | unchanged |

Sources: help.underdogfantasy.com article 10361407, Underdog posts on X (status 2024891791212720461 and 2082858776411963757), oddsshopper review of 2024-10-10, footballguys 2024/2025, repo `research_leg_values.py` (UD_OLD). The old 6-pick Standard multiplier was **not determinable**; 35x assumed. The date of the Flex 4 change to 7.2/1.4 is **assumed** to be 2026-07-30 (current values confirmed on app quotes of 2026-12-23). "era_hc" below = table in force plus 1.7% haircut; "today" = current table, no haircut.

Sleeper: conservative pricing unless stated. Central changes the 2-pick lead by under 1 point; the edge grid mean moves from -24.9% to -21.0%. Sleeper Flex is unconfirmed.

## 3. Neighbourhood maps

### 3.1 Underdog, driver universe, Unders, all props, era_hc, K 4..30

| structure | cells | share ROI>0 | mean ROI | 2425 | 2526 | 26A | 26B | 2425 and 2526 both >0 |
|---|---|---|---|---|---|---|---|---|
| Std 2 | 54 | 0% | -11% | -14 | -11 | +21 | -15 | 0% |
| Std 3 | 54 | 6% | -6% | -9 | -2 | +27 | -24 | 0% |
| Std 4 | 54 | 13% | -11% | -11 | 0 | -58 | -41 | 11% |
| Std 5 | 52 | 63% | +14% | +12 | +27 | -27 | -19 | 56% |
| Std 6 | 50 | 80% | +32% | +53 | +38 | -68 | +2 | 50% |
| Flex 3 | 54 | 0% | -13% | -14 | -13 | -9 | -17 | 0% |
| Flex 4 | 54 | 7% | -8% | -8 | -4 | -20 | -28 | 11% |
| Flex 5 | 52 | 58% | +4% | +2 | +11 | -13 | -16 | 38% |
| Flex 6 | 50 | 100% | +29% | +38 | +37 | -12 | -11 | 72% |

No cell of any structure reaches the bar (26A > 30% and 26B > 45%). Overs mirror: 0 positive cells in every structure (means -17% to -56%).

By K (chunk / wheel, flex6 mean ROI): 4-7 +163/+163, 8-11 +34/+33, 12-15 +24/+15, 16-19 +20/+14, 20-24 +18/+9, 25-30 +8/+7. 2-pick is negative in every K band (-8% to -15%).

By prop (flex6 / std2 mean ROI): points -13/-14, rebounds -20/-9, assists -12/-17, threes -6/-13, combos +5/-14 (2425 -35%), defense -53/-9, other +156/-13 (14 slips, noise). No prop family is a plateau.

At **today's** table (counterfactual for the past): driver std2 48% positive, mean 0.0%, 26B -15%; regular std2 98% positive, mean +3.8%, 26B -5%; flex6 100% positive in both (+39%, +43%), driver 26A -12%, 26B -11%.

Placebo (share of cells positive, 20 strict shuffles): Unders real 35.2% vs shuffle mean 3.3%, max 21.7% (p = .048, the floor). Overs 0% vs 0.3%.

Reading: the positive area is confined to 5-6 picks in 2024-26. With independent legs, the observed leg hit rates imply about -1% (k16, 53.9%) to +4% (k30, 54.4%) for 6-Flex after the haircut, far less than the +14% to +38% realised. The remainder is variance or same-day clustering of Unders (the latter not tested).

### 3.2 Sleeper, conservative

| family (side all unless stated) | cells | share >0 | mean ROI | share >0 SEL | share >0 TEST |
|---|---|---|---|---|---|
| edge, all props | 474 | 7% | -25% | 1% | 71% |
| edge, Over / Under | 474 / 474 | 8% / 0% | -29% / -33% | 3% / 0% | 43% / 23% |
| edge, by prop | 474 each | 0-24% | -67% to -4% | 0-31% | 0-18% |
| hr20, all props | 474 | 0% | -34% | 0% | 0% |
| hr20, defense | 474 | 37% | -3% | 41% | 31% |
| hr20, defense, central | 474 | 47% | +4% | 50% | 44% |
| hr20, defense, Over / Under | 474 / 474 | 11% / 18% | -23% / -9% | 18% / 23% | 11% / 19% |

hr20 defense by K (share of cells positive, mean ROI): 4-7 100% +27%, 8-11 92-100% +15 to +21%, 12-15 about 60% +2%, 16-19 6% -9%, 20+ 0% -14 to -25%. It is a block at small K, not a peak, but it needs both sides together: each side alone is mostly negative.

Placebo: edge all 6.5% vs 3.2% (p .29), Under 0.2% vs 7.2% (p .86), Over 7.8% vs 0.2% (p .048, still only 8% of cells positive). hr20 all props: at or below shuffle. The placebo was not run on the hr20 defense grid.

## 4. Leg level (flat, day-block bootstrap; excess = hit rate minus break-even, points)

### 4.1 Underdog top-16 Unders by edge

| cut | driver n / hit / excess [95%] | regular n / hit / excess [95%] |
|---|---|---|
| 2425 | 3300 / 54.2 / +0.7 [-1.3, 3.0] | 3300 / 54.3 / +0.9 [-1.2, 3.1] |
| 2526 | 3257 / 54.3 / +0.7 [-1.1, 2.6] | 3256 / 55.1 / +1.6 [-0.2, 3.5] |
| 26A | 297 / 51.5 / +1.8 [-1.3, 4.7] | 282 / 59.6 / +6.1 [2.0, 12.5] |
| 26B | 599 / 50.8 / -1.2 [-4.2, 1.6] | 483 / 55.7 / +2.2 [-2.0, 7.2] |
| all | 7453 / 53.9 / +0.6 [-0.7, 1.9], ROI +1.2% | 7321 / 55.0 / +1.5 [0.2, 2.9], ROI +2.8% |

Unfiltered base (all Unders): driver -3.8 points (ROI -6.7%), regular -2.0 (-3.7%). Base Overs: -6.7 and -5.0. Top-16 Overs: driver -2.5, regular -2.9.

Driver top-16 Unders, all periods:

| prop | n | excess [95%] | line | n | excess [95%] |
|---|---|---|---|---|---|
| points | 1412 | -0.6 [-3.2, 2.0] | <2 | 571 | -2.7 [-7.2, 1.6] |
| rebounds | 771 | +3.4 [0.1, 6.7] | 2-5 | 984 | +1.4 [-1.8, 4.5] |
| assists | 480 | +0.7 [-4.4, 5.2] | 5-10 | 1439 | +2.7 [0.2, 5.3] |
| threes | 397 | -0.1 [-5.8, 5.4] | 10-20 | 2353 | -0.8 [-2.8, 1.4] |
| PRA | 1441 | +1.7 [-0.8, 4.2] | 20-30 | 1559 | +1.0 [-1.7, 3.5] |
| pts+ast / pts+reb / reb+ast | 916 / 870 / 840 | +1.1 / +0.6 / -0.9 (all cross 0) | 30+ | 547 | +2.4 [-1.2, 5.9] |

| p_mkt | n | excess | books | n | excess | line type | n | excess |
|---|---|---|---|---|---|---|---|---|
| <.48 | 253 | -3.8 [-9.7, 3.5] | 1 | 1208 | -0.2 [-3.7, 3.1] | regular | 6304 | +1.3 [-0.2, 2.7] |
| .48-.52 | 1613 | +0.4 [-2.1, 2.5] | 2 | 1217 | +1.2 [-1.4, 4.0] | higher payout | 841 | -3.5 [-6.6, -0.6] |
| .52-.55 | 5064 | +0.8 [-0.8, 2.3] | 3-4 | 2425 | +0.9 [-1.3, 3.1] | lower payout | 308 | -1.3 [-8.3, 5.6] |
| .55-.58 | 299 | +0.7 [-5.0, 6.8] | 5+ | 2603 | +0.5 [-1.3, 2.2] | | | |

Break-even per leg: 2-pick Standard 53.45%, 6-Flex 53.82%. These cuts are many and uncorrected; treat single cells as descriptive.

### 4.2 Sleeper top-16 / top-6, all sides

| rank | window | top-16 excess [95%] | top-6 excess [95%] |
|---|---|---|---|
| edge | SEL | -8.4 [-11.3, -5.5] | -7.1 [-11.0, -1.1] |
| edge | TEST | +0.2 [-3.3, 4.8] | +6.1 [-1.9, 14.3] |
| edge | all | -4.3 [-8.1, 0.2] | -0.7 [-6.5, 7.2] |
| hr20 defense | SEL | -0.8 [-3.7, 2.9] | +4.3 [-1.9, 10.2] |
| hr20 defense | TEST | -1.2 [-2.5, 0.1] | +5.4 [-0.5, 11.3] |
| hr20 defense | all | -1.0 [-2.8, 1.2] | +4.8 [0.4, 9.5] |

hr20 defense top-6 Over alone -0.9, Under alone -0.6: the combined-side +4.8 is not present in either side, a fragility signal.

## 5. Family-level tests (no cell picking)

Excess of top-K, averaged over K = 4..30, day-clustered. Columns: vs break-even [95%]; hit rate minus p_mkt (t).

| family | 2425 | 2526 | 26A | 26B | all |
|---|---|---|---|---|---|
| UD driver Under | +1.0 [-1.2, 3.1]; +1.5 (1.6) | +0.7 [-1.3, 2.7]; +1.3 (1.4) | +2.8 [-3.8, 5.4]; +2.6 (0.8) | -1.1 [-4.7, 1.7]; +1.1 (0.5) | **+0.8 [-0.5, 2.0]**; +1.4 (2.35) |
| UD regular Under | +1.1 | +1.6 | +3.9 [-0.2, 6.7] | +1.0 [-4.9, 7.9] | **+1.4 [0.1, 2.6]**; +2.2 (3.6) |
| UD driver / regular Over | -2.2 | -2.2 | -5.7 | -3.9 | -2.4 [-3.5, -1.4] / -2.8 [-3.9, -1.8] |

UD driver Under against the same-day universe: +3.8 points of excess (t 7.2), +1.7 points of hit rate (t 3.3). The selection effect is real; its level above break-even is small.

| Sleeper family | SEL | TEST | all |
|---|---|---|---|
| edge, both sides | -8.0 [-9.7, -5.5] | +0.2 [-4.0, 5.9] | -4.1 [-7.6, 0.3] |
| edge Under | -7.1 | -1.7 | -4.5 [-7.3, -0.9] |
| hr20 defense, both | +0.3 [-3.4, 5.0] | -1.0 [-2.5, 0.5] | -0.3 [-2.5, 2.2]; vs same-day +6.2 (t 4.7) |
| hr20 defense Under / Over | -1.3 / -3.2 | -1.4 / -8.1 | -1.4 / -5.5 |

Family-pooled Underdog slips (every Under cell, all props, chunk, era_hc; 300,641 slips): 2425 -11.0% [-22, 3], 2526 -1.7% [-16, 14], 26A +11.9% [-48, 63], 26B -17.9% [-38, 7], all **-6.4% [-15, 4]**. Regular-only: -4.6% [-13, 4]. Overs: -25.7%.

## 6. Frozen rules, out of sample

Underdog rules chosen on 2425 and 2526 only (score = worse of the two, median-smoothed over K-2..K+2). Sleeper rules chosen on SEL only. Post-hoc rows were picked by the driver on all data, so their holdout is not untouched. No simulated pull. 500 placebo shuffles, 500 random-leg runs from the same universe.

| rule | window | slips | ROI [95%] | placebo p | random mean (p) | losing days | streak | max DD (u) | drought | slips/day | without best 3 / 5 days |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD frozen: driver, all props, k22 chunk flex6 | 2425 | 230 | +11.8 (selection) | | | | | | | | |
| | 2526 | 247 | +29.3 (selection) | | | | | | | | |
| | 26A | 27 | +48 [-39, 130] | .23 | -38 (.048) | 9/13 | 4 | 7.2 | 8 | 2.1 | -68 / -81 |
| | 26B | 49 | **-31** [-71, 20] | .62 | (.15) | 19/23 | 8 | 19.1 | 38 | 2.1 | -81 / -92 |
| | all | 553 | +18 [-15, 55] | .016 | | | 16 | 83.7 | 252 | 2.06 | -1 / -10 |
| UD frozen small: driver, rebounds, k26 wheel std3 | 26A | 171 | -7 [-77, 30] | .33 | (.07) | 11/17 | 3 | 26 | 5 | 9.0 | 5 days: -79 |
| | 26B | 376 | -6 [-41, 31] | .06 | (.024) | 21/36 | 7 | 94.5 | 20 | 9.0 | |
| | all | 3464 | -0.4 [-9, 8] | | | | | 242 | | 9.0 | |
| UD post-hoc hint: k16 chunk flex6 | 26A | 19 | -36 [-39, -34] | .43 | (.36) | 8/12 | 3 | 8.9 | | 1.4 | |
| | 26B | 32 | -13 [-94, 92] | .56 | (.09) | 17/21 | 8 | 9.2 | | 1.4 | |
| | all | 352 | +25 [-21, 76] | .014 | -35 | 181/247 | 11 | 58.7 | 255 | 1.43 | +6 / -6 |
| Sleeper frozen: edge combos k13 chunk max6 | TEST | 53 | **-100** (SEL was +202) | | | | | | | | |
| Sleeper frozen small: hr20 defense k6 wheel max3 | SEL | 60 | +24 [-9, 60] | | | | | | | | |
| | TEST | 56 | +7 [-29, 32] | .040 | -33 (.066) | 13/28 | 3 | 7.4 | 24 | 2.0 | -13 / -28 |
| Sleeper post-hoc: edge k16 chunk max5 | TEST | 82 | +29 [-81, 144] (SEL -82, 26A -100) | | | | | | | | |
| | all | 174 | -30 [-82, 56] | | | | 30 | 114 | | | |
| Sleeper post-hoc: hr20 defense k6 chunk max2 | SEL | 90 | +10 [-11, 37] | | | | | | | | |
| | TEST | 82 | +11 [-4, 27] | .010 | -23 (.014) | 13/28 | 2 | 3.6 | 17 | 2.9 | -0.4 / -9 |
| | all | 172 | +11 [-4, 27] | .004 | -23 | | 4 | 5.5 | | 2.9 | +4 / +1 |

Underdog frozen rule over 26A+26B (76 slips, flat stake): about -2.5%. Post-hoc hint over the same 51 slips: about -21%, and its top 5% of slips supply 318% of total profit (all other slips net negative). Mirror Overs of that hint: -31% [-56, -1].

The low placebo p-values with negative or small ROI mean "better than the same legs with shuffled results", not "profitable".

Sample needed (one-sided 5%, 80% power, day-clustered): UD frozen flex6 43,446 slips for +5%, 10,861 for +10% (about 21,000 and 5,300 playing days); post-hoc flex6 38,275 / 9,568; std3 rebounds 26,462 / 6,615; Sleeper frozen max3 5,789 / 1,447; Sleeper 2-pick lead 2,546 / 636.

## 7. Availability at the close snapshot

Legs are taken from the window snapshot (median about 150 min before tip in 2024-26, about 220 in 2026-27; none within 15 min). Late-capture share: Underdog about 7-8% (16-19% in 2425), Sleeper 2%. The close snapshot is a median 34 min before tip in 2024-26 and 80-140 min in 2026-27; for Sleeper minutes to tip are not recorded.

| set | same line (incl. changed pay) | moved with side | moved against | prop or player gone | excess: still there vs gone (pts) | moved against |
|---|---|---|---|---|---|---|
| UD top-16 Under | 68% | 17% | 4% | 11% | +0.8 vs +0.2 | -5.1 |
| UD top-16 Over | 72% | 16% | 2% | 10% | -3.4 vs -0.3 | -8.6 |
| Sleeper edge top-16 | 86% | 3% | 6% | 5% | -3.9 vs -7.2 | -7.3 |
| Sleeper hr20 defense top-16 | 88% | 6% | 0.1% | 6% | -1.2 vs +1.2 | too few |

Slip level: 91% of UD frozen flex6 slips had at least one leg gone or moved by close (48% in 26A, 71% in 26B), so a backtest price is only obtainable near the window time. Sleeper 2-pick lead: all legs still on close 70% of slips, +14.6%; a leg gone 30%, +0.7%.

## 8. The one lead, stated for paper tracking only (not for wiring)

Sleeper. Pool: playable, non-promo steals/blocks/stocks legs, Over and Under, at the window snapshot. Rank: hr20. K = 6 per day. Structure: 2-pick Max, chunk composition, at least 2 teams, flat 1u, about 2.9 slips/day. Leg gone before entry: the backtest has no tested replacement rule without the simulated pull, so drop the slip. Re-test at about 640 new slips. Caveats: the rule, the rank and the prop family were all chosen after seeing these dates; family-level leg excess is -0.3 points; one-sided versions fail.

## 9. Limits

- Underdog 2024-26 default rows are graded at modifier 1.0, an assumption inherited from the leg build.
- Old-era 6-pick Standard multiplier assumed.
- 20 shuffles for grid placebos (p floor .048).
- Sleeper history is 9 weeks.
- Same-day correlation of Under outcomes was not tested.
