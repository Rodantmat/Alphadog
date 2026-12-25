# X2 PPBV R1: independent attack on the PrizePicks and Betr LESS results (2026-12-24, research only)

Code `nba/research_x2_ppbv.py`. Output `nba_research.x2_ppbv_out`, `run='r2'` (`run='r1'` is a failed first run; ignore it).
Own loader, probability code, selection, grouping (C, 300 seeded draws, one leg per player and per game in a slip, each leg once unless stated) and payout. `research_x2_settle` was used only to cross-check payouts: 6,000 random slips per app, 0 mismatches for PrizePicks. For Betr the imported code always applies the reduced table to all-LESS; the standard table was checked on mixed slips (0 mismatches in the smoke test and the same code in the run). Statuses are `x2_settle_legs`.
Periods: a = 2024-25, b = 2025-26, c = 2026-27 (to 12-23). Flat ROI = hit / .5503 - 1. Intervals are 95%, resampled by day.
Rankings: `adj` = base2 plus at-line availability; `core` = base2 alone; `v22` = `x2_baseline_v2` DAY layer (formula_version v2.2, `x2_baseline_v2_rows` layer D with layer D maps; 1 of 400 sampled legs differs from `x2_bv2_price` by more than .001); `hp` = Betr final HP (uses sportsbook prices).
W = whole lines allowed. H = half-point before ranking (the owner's live rule). C = rank, then drop whole lines, no refill.

## 0. Verdict

| App | Real edge | Live-reproducible | Best honest size per leg | Slip structures |
|---|---|---|---|---|
| PrizePicks | Ranking skill is real (top10 beats random board legs, p .002 each season). Profit above break-even is not established | No under the half-point rule | H, adj, top10, three seasons: -0.6% [-3.1, 2.1]. Best other half-point input (v22): +1.7% [-0.7, 4.2] | None reliably positive. Do not stake |
| Betr | Ranking skill is real. Profit is possible but unproven | Unknown (two seasons, payout table unsettled, 2026-27 rests on new markets) | adj W top5: +5.4% [0.1, 10.7] standard table; about +2.4% at the reduced 3-pick break-even. H: +4.0% [-1.1, 9.1] | None with an interval above zero that holds across inputs. Do not stake |

## 1. PASS / FAIL

| # | PrizePicks check | Result | Numbers |
|---|---|---|---|
| 1 | Flat replication | PASS | a +0.8, b +3.0, c +8.6 [0.8, 16.5] (547 graded; claim +8.8, 548) |
| 1 | 5-pick Flex replication (core, top30, legs twice) | PASS within grouping spread | H -7.0 / +9.7 / -5.9 / -2.3 (claim -6.6/+11.5/-1.5/+1.9); W -8.8 / +13.5 / +13.9 / +7.6; C -9.7 / +17.9 / +3.9 / +19.8; T -7.6 / +13.7 / +3.0 / +1.9 (a / b / Feb-Jun 2026 / c) |
| 2 | Holds under every ranking input | FAIL | W top10 all seasons: adj +2.7, core +2.0, v22 +3.4; c alone 8.6 / 2.6 / 8.5. H: -0.6 / -0.1 / +1.7. 5-Flex H c: core -2.3, adj +20.1, v22 +20.2 |
| 3 | Survives on props present in all seasons | FAIL for c | Re-ranked old props only, c: adj -2.3, core -3.4, v22 -4.3 (all seasons +1.3 / +1.2 / +1.8, all intervals include 0). New-only c: +8.9 [0.2, 17.7] / +5.1 / +8.4 [0.5, 16.3] |
| 3 | New-market effect persists | CANNOT TELL | section 3 |
| 4 | Holds on half-point lines | FAIL | H adj top10: a -3.2, b +1.2, c +2.9 [-3.9, 9.6] |
| 4 | No goblin/demon selected | PASS with a limit | 0 non-regular, 0 alt, 0 lines also stored as goblin/demon, 0 lines far above other apps. The 2024-26 backfill has no goblin/demon rows, so labels cannot prove it there |
| 5 | All-LESS pays the standard table | PASS for different-game 2-6 (one adjusted 6-pick); new markets CANNOT TELL | section 4 |
| 6 | Depth and concentration | FAIL under H | H top10 without top-5 players: -4.6 / -0.2 / -0.2. W top10 without them: -1.0 / +1.8 / +5.5 |
| 7 | Timing and price | PASS with limits | No sportsbook price in adj/core/v22 ranking; section 5 |
| 8 | Multiple testing | FAIL | section 7 |

| # | Betr check | Result | Numbers |
|---|---|---|---|
| 1 | Flat replication (hp top5) | PASS | b +4.4, c +9.5 [-1.8, 20.9] (249). MORE top5 (adj) +3.9 / +7.2 |
| 2 | Holds under every input (c, W top5) | FAIL | hp 9.5, adj 7.4, core 0.8, v22 1.9. b: 4.4 / 4.9 / 4.7 / 3.5 |
| 3 | Old props only, c | FAIL | hp -3.0, adj -1.7, core -5.3, v22 -0.9 |
| 3 | New-market effect persists | CANNOT TELL | two months of data |
| 4 | Half-point lines | PARTLY | H top5 all: hp 4.7, adj 4.0, core 4.0, v22 1.0; all intervals include 0 |
| 4 | "Every Betr slip structure lost in 2026-27" | FAIL as a general statement | True of some constructions only; sign flips with input, pool and table (section 6) |
| 5 | Payout table | CANNOT TELL | section 4 |
| 6 | Concentration | PARTLY | adj W top5 without top-5 players b +2.4, c +2.2; v22 c -4.5 |
| 7 | Timing and price | PASS with limits | adj/core/v22 use no price; hp does |
| 8 | Multiple testing | FAIL | section 7 |

## 2. Flat ROI % per leg by season

| App, rule | a | b | c | all [95%] |
|---|---|---|---|---|
| PP adj W top10 | 0.8 | 3.0 | 8.6 | 2.7 [-0.1, 5.3] |
| PP adj H top10 | -3.2 | 1.2 | 2.9 | -0.6 [-3.1, 2.1] |
| PP adj C top10 | -4.1 | 3.6 | 8.5 | 1.1 [-2.3, 4.4] |
| PP core W top10 | -2.5 | 6.3 | 2.6 | 2.0 [-0.7, 4.6] |
| PP core H top10 | -3.6 | 2.9 | 1.8 | -0.1 [-2.7, 2.4] |
| PP v22 W top10 | 2.3 | 3.1 | 8.5 | 3.4 [0.7, 6.0] |
| PP v22 H top10 | -0.7 | 3.4 | 4.4 | 1.7 [-0.7, 4.2] |
| PP adj W top3 / 5 | -2.5 / 0.5 | 5.5 / 3.8 | 10.4 / 6.6 | 2.6 / 2.7 |
| PP adj W top15 / 20 / 30 | 0.5 / 0.5 / 0.0 | 2.7 / 2.0 / 0.9 | 5.9 / 5.0 / 3.3 | 2.2 / 1.7 / 0.8 |
| PP adj H top3 / 5 | -6.8 / -6.9 | 4.3 / 2.3 | 2.5 / -1.9 | -0.8 / -2.3 |
| PP adj H top15 / 20 / 30 | -2.0 / -2.5 / -1.0 | 0.5 / 0.1 / -0.7 | 0.6 / 1.3 / 2.8 | -0.6 / -0.9 / -0.4 |
| Betr hp W top5 | - | 4.4 | 9.5 | 5.6 [-0.1, 11.1] |
| Betr adj W top5 | - | 4.9 | 7.4 | 5.4 [0.1, 10.7] |
| Betr adj H top5 | - | 4.7 | 1.9 | 4.0 [-1.1, 9.1] |
| Betr core W top5 | - | 4.7 | 0.8 | 3.8 [-1.7, 9.1] |
| Betr v22 W top5 | - | 3.5 | 1.9 | 3.2 [-2.2, 8.6] |
| Betr adj W top3 / 10 | - | 1.0 / 3.4 | -0.9 / 1.9 | 0.6 / 3.1 |
| Betr adj W top15 / 20 / 30 | - | 1.5 / 2.2 / 1.2 | -1.2 / -0.5 / 1.4 | 0.8 / 1.5 / 1.3 |

The baseline is far overconfident at the top: in c the selected PrizePicks legs carried a mean predicted P(Under) of 83% (Oct), 75% (Nov), 72% (Dec) against hit rates of 61.5 / 59.6 / 59.0.

## 3. Prop mix and persistence (c)

"New" = prop with 100+ regular Under rows only in 2026-27.

| Month | PP base Under hit, new / old | PP adj top10 ROI, new / old | PP v22 top10 ROI, new / old | New share of adj top10 | PP More-only share, new / old | Betr adj top5 ROI, new / old |
|---|---|---|---|---|---|---|
| Oct | 52.3 / 52.1 | 16.0 / 8.4 | 0.6 / 5.0 | 44% | 16% / 4% | 9.0 / -39.4 (n 24) |
| Nov | 50.9 / 51.6 | 10.6 / 5.6 | 4.0 / 14.3 | 56% | 27% / 3% | 18.2 / -9.1 |
| Dec | 51.9 / 51.6 | 9.9 / 1.0 | 16.0 / 2.7 | 72% | 24% / 2% | 7.6 / 17.6 |

- At pool level new markets are not softer than old ones: the hit rate of all new-market Unders is about the same.
- No clear decay in selected new-market hit rate (monthly samples of 47-141 legs cannot show one). The median line moved from 0.3% to 3.7% below the baseline mean on new PrizePicks markets (old moved from 2.0% above to 3.4% below), and More-only rose: less room for LESS.
- PrizePicks in-selection by prop, c (adj top10, hit %): dreb 65.9 (44), fga 54.5 (101), 3PA 63.6 (44), 2PA 60.0 (40), 2PM 65.2 (23), fta 54.2 (24), pra 47.8 (46), pts_ast 47.4 (38). Small cells.
- Priced / unpriced, separately ranked, adj top10, c: priced -3.3, unpriced +6.4 [-0.5, 13.1]. a and b: unpriced -0.5 / +1.1.

## 4. Line type and payout

- Within the selection, whole lines beat half lines in a (7.5 vs -4.1) but not clearly in b (1.4 vs 3.6) or c (8.9 vs 8.5). Ties and voids: W top10 7.6% of legs, H 3.6%.
- PrizePicks tables used: Power 3/6/10/20/37.5; Flex 2 = 2/0.5, 3 = 3/1, 4 = 6/1.5, 5 = 10/2/0.4, 6 = 25/2/0.4.
- Stored quotes (`nba_market.pp_quote`, 2026-09-21..12-23, all-Under, different games): standard table 2-pick 9/9, 3-pick 127/127, 4-pick 36/36, 5-pick 40/40, 6-pick 34/35 (one 33.5 and 20/2.25/0.4 on 12-10, five lines of 1.5 or less). Same-game all-Under is sometimes reduced, as all-Over is. Under legs on the new markets almost never appear in quotes, so repricing there is untested.
- Betr: October server quotes paid all-LESS at Perfect 2.75/5.5/9/18/31.5 and Flex 1.75/0.5, 2.75/1, 5.5/1.25, 9/1.75/0.25, 18/1.25/1; the 12-24 screen read showed the standard 3/6/10/20/35. Price at placement and settled payout are not verified. An entry needs two different teams (one-per-game slips satisfy it).
- At the reduced 3-pick break-even (.5665): adj W top5 b +1.9, c +4.3; hp b +1.5, c +6.3.

## 5. Capture timing

| Selected legs (adj) | a | b | c |
|---|---|---|---|
| PP top10 captured before the v22 DAY cut-off | 11% | 27% | 0% |
| Betr top5 same | - | 28% | 0% |
| Availability report stamped after the capture | 0% | 0% | under 2% |
| PP top10 still on the close board: same line | 76% | 68% | 89% |
| PP top10 still on the close board: moved down / up | 19% / 5% | 25% / 6% | 9% / 2% |
| PP top10: not on the close board | 11% | 16% | 11% |
| Betr top5: same line at close (timing table) | - | 68% | no close capture |

Ranking only legs captured after the cut-off: PP adj top10 0.6 / 1.0 / 8.3 (all 1.9 [-1.0, 4.7]); PP v22 2.9 / 3.1 / 8.5 (all 3.8 [1.0, 6.5], W); Betr adj top5 b 6.8, c 7.4. So in 2024-26 about 1 in 5 to 1 in 4 of the legs still listed near tip had a lower line by then (a later entry gets less room for LESS).

## 6. Slip ROI % by structure and season

Intervals for the "all" column. 5 and 6-pick cells from top5/top10 pools rest on few slips; read them as noise.

### 6.1 PrizePicks, live rule (adj, H)

| Structure | top10 a | b | c | all [95%] | slips/day | top20 a | b | c | all [95%] | slips/day |
|---|---|---|---|---|---|---|---|---|---|---|
| Power 2 | -17.0 | -5.0 | -5.5 | -10.3 [-15, -5] | 4.6 | -14.9 | -8.5 | -8.4 | -11.3 [-14, -8] | 9.6 |
| Power 3 | -13.1 | 6.5 | 7.4 | -1.8 [-11, 7] | 2.6 | -11.4 | 0.6 | -1.3 | -4.8 [-11, 1] | 5.7 |
| Power 4 | -24.5 | 0.3 | 18.8 | -8.1 [-22, 6] | 1.6 | -21.1 | -5.0 | -0.9 | -11.4 [-20, -3] | 3.9 |
| Power 5 | -29.2 | 2.2 | 4.8 | -11.1 [-33, 13] | 1.1 | -21.4 | -1.4 | 4.5 | -9.1 [-21, 4] | 2.7 |
| Power 6 | -48.8 | -30.6 | 53.3 | -25.7 [-65, 22] | 1.0 | -25.6 | 8.5 | 4.6 | -6.9 [-25, 15] | 2.0 |
| Flex 2 | -19.4 | -11.3 | -11.7 | -14.9 [-18, -12] | 4.6 | -17.6 | -13.6 | -13.3 | -15.3 [-17, -13] | 9.6 |
| Flex 3 | -17.0 | -4.1 | -1.2 | -9.3 [-15, -4] | 2.6 | -15.2 | -8.2 | -7.9 | -11.2 [-15, -8] | 5.7 |
| Flex 4 | -15.2 | 5.2 | 16.6 | -2.3 [-12, 8] | 1.6 | -11.9 | -0.4 | 4.5 | -4.7 [-11, 2] | 3.9 |
| Flex 5 | -12.6 | 7.2 | 11.4 | -0.8 [-15, 15] | 1.1 | -10.8 | 3.4 | 10.0 | -1.7 [-10, 7] | 2.7 |
| Flex 6 | -27.7 | -6.9 | 37.3 | -9.1 [-38, 24] | 1.0 | -16.1 | 9.9 | 10.2 | -1.3 [-15, 15] | 2.0 |

### 6.2 PrizePicks, whole lines allowed (adj, W; not the live rule)

| Structure | top10 a | b | c | all [95%] | top20 a | b | c | all [95%] |
|---|---|---|---|---|---|---|---|---|
| Power 2 | -10.8 | -3.1 | 5.7 | -5.2 [-10, 0] | -9.9 | -4.7 | -1.4 | -6.5 [-10, -3] |
| Power 3 | -6.5 | 9.6 | 25.9 | 4.8 [-5, 15] | -4.3 | 4.4 | 6.4 | 1.0 [-5, 7] |
| Power 4 | -4.3 | 11.4 | 45.6 | 9.3 [-8, 27] | -10.2 | 2.3 | 9.4 | -2.1 [-11, 7] |
| Power 5 | 2.4 | 23.6 | 17.4 | 13.4 [-14, 44] | -12.9 | 11.9 | 6.2 | 0.4 [-14, 16] |
| Power 6 | 14.6 | 57.6 | 63.8 | 40.5 [-28, 121] | -18.2 | 28.1 | -2.3 | 3.4 [-18, 29] |
| Flex 2 | -14.7 | -9.5 | -4.4 | -11.1 [-14, -8] | -13.9 | -10.7 | -8.0 | -11.7 [-14, -10] |
| Flex 3 | -12.4 | -2.4 | 7.2 | -5.4 [-11, 0] | -10.6 | -5.3 | -3.1 | -7.2 [-11, -4] |
| Flex 4 | -3.7 | 8.0 | 27.7 | 5.6 [-6, 17] | -5.8 | 3.1 | 9.5 | 0.2 [-6, 7] |
| Flex 5 | -1.4 | 18.7 | 17.2 | 9.7 [-7, 28] | -5.2 | 10.7 | 11.8 | 4.0 [-6, 14] |
| Flex 6 | 6.2 | 50.1 | 70.2 | 34.7 [-11, 89] | -9.7 | 24.6 | 8.6 | 7.2 [-9, 26] |

Grouping spread (5th-95th percentile of the draws, H top10, all seasons): Power 3 -10..6, Flex 4 -9..5, Flex 5 -15..14, Power 6 -76..32. The one adjusted 6-pick quote (33.5 and 20/2.25/0.4) would lower H top20 6-pick Flex from -1.3 to -8.0.

### 6.3 PrizePicks 5-pick Flex, top30, each leg up to twice, max 3 slips per game

| Input, rule | a | b | Feb-Jun 2026 | c | all [95%] |
|---|---|---|---|---|---|
| core H | -7.0 | 9.7 | -5.9 | -2.3 | 0.7 [-6.8, 9.0] |
| core W | -8.8 | 13.5 | 13.9 | 7.6 | 3.1 [-3.9, 10.2] |
| adj H | -3.6 | -0.5 | -5.4 | 20.1 | 1.2 [-6.3, 9.3] |
| adj W | -5.9 | 6.1 | 0.5 | 11.6 | 1.8 [-6.1, 10.2] |
| v22 H | -2.2 | 13.9 | 10.5 | 20.2 | 8.1 [0.2, 16.2] |
| v22 W | 0.5 | 13.2 | 16.1 | 29.4 | 10.2 [1.9, 19.0] |

v22 H is the one half-point cell here with a lower bound above zero. It was found after looking at 12 cells and its own season a is negative: a lead, not an edge.

### 6.4 Betr, adj W, both tables

| Structure | top5 std b / c / all | top5 reduced b / c / all | top10 std b / c / all | top10 reduced b / c / all |
|---|---|---|---|---|
| Perfect 2 | -1.2 / 7.1 / 0.9 | -8.4 / -0.3 / -6.3 | -4.0 / -5.3 / -4.4 | -11.1 / -12.0 / -11.3 |
| Perfect 3 | 9.5 / 33.4 / 15.4 | 0.5 / 22.3 / 5.9 | 4.4 / 3.1 / 4.1 | -4.2 / -5.4 / -4.5 |
| Perfect 4 | 9.5 / -34.6 / -3.0 | -0.8 / -40.5 / -12.1 | 2.5 / 6.5 / 3.5 | -7.3 / -3.7 / -6.4 |
| Perfect 5 | 33.3 / -100 / 0.0 | 20.0 / -100 / -10.0 | -6.6 / -21.9 / -10.5 | -15.9 / -29.7 / -19.4 |
| Perfect 6 | not formed | not formed | -34.1 / -71.9 / -43.8 | -40.7 / -74.7 / -49.4 |
| Flex 2 | -8.0 / -3.5 / -6.9 | -15.2 / -10.9 / -14.1 | -10.2 / -11.0 / -10.4 | -17.2 / -17.7 / -17.4 |
| Flex 3 | -2.3 / 5.7 / -0.3 | -7.7 / -1.0 / -6.0 | -5.7 / -8.2 / -6.4 | -10.7 / -13.2 / -11.4 |
| Flex 4 | -3.5 / -18.3 / -7.7 | -12.8 / -24.7 / -16.2 | 5.3 / 5.8 / 5.4 | -5.7 / -4.8 / -5.5 |
| Flex 5 | 10.0 / -22.0 / 2.0 | -5.0 / -35.0 / -12.5 | 3.1 / -7.7 / 0.3 | -10.7 / -20.8 / -13.3 |
| Flex 6 | not formed | not formed | -10.7 / -35.8 / -17.2 | -20.2 / -42.6 / -25.9 |

No Betr cell in 6.4 has an interval above zero. With hp top5 (standard): Perfect 2/3/4 c 10.5 / 39.1 / 37.5, b -3.2 / -3.3 / -29.3. With v22 top5: c -9.8 / -4.4 / -10.3.

## 7. Multiple testing

Cells already examined (from the study docs; overlapping, several cover all apps): X2_PROFILE_R1 250,544; X2_APPS3_R1 about 14,800; X2_FINAL_R1 7,554; X2_VERIFY_R1 4,544; X2_BETR_UNDER_R1 about 130; X2_UNDER_R1 46; X2_DEPTH_R1 and X2_PORT_R1 hundreds. This study adds 888 flat cells and about 2,500 slip cells.

| Estimate (all seasons) | ROI % | one-sided p | Sidak 10 | 50 | 200 |
|---|---|---|---|---|---|
| PP adj W top10 (3 seasons) | 2.7 | .027 | .24 | .74 | 1.00 |
| PP v22 W top10 | 3.4 | .005 | .053 | .24 | .66 |
| PP adj H top10 | -0.6 | .66 | 1.00 | 1.00 | 1.00 |
| PP v22 H top10 | 1.7 | .089 | .60 | .99 | 1.00 |
| Betr adj W top5 (2 seasons) | 5.4 | .022 | .20 | .67 | .99 |
| Betr hp W top5 | 5.6 | .021 | .19 | .66 | .99 |

Even counting only 50 cells, nothing is significant.

## 8. Risk at the owner's stakes (all seasons, adj; each leg once; pool = slips x picks; medians over 300 draws)

"lose" = share of active days lost. "streak" = losing days in a row, median / 95th. "DD" = max drawdown, median / 95th.

### PrizePicks, H, $5 (430 / 385 / 350 / 315 / 280 active days for 2 to 6 picks)

| Structure | 3 a day: ROI, profit $, lose, streak, DD $ | 5 a day | 10 a day |
|---|---|---|---|
| Power 2 | -12.1, -678, 45%, 7/11, 705/890 | -10.3, -1010, 56%, 9/12, 1050/1325 | -11.3, -2334, 57%, 10/13, 2393/2740 |
| Power 3 | -1.5, -66, 63%, 11/16, 398/625 | -5.4, -440, 51%, 8/12, 670/1035 | -3.3, -589, 54%, 9/12, 930/1566 |
| Power 4 | -11.9, -409, 80%, 20/30, 568/1050 | -11.4, -776, 67%, 12/20, 1035/1555 | -9.1, -1425, 48%, 7/11, 1733/2756 |
| Power 5 | -13.1, -361, 90%, 36/61, 605/1095 | -5.8, -332, 81%, 21/33, 903/1610 | -4.8, -659, 62%, 11/17, 1548/2636 |
| Power 6 | -4.6, -101, 95%, 55/94, 629/1000 | 1.0, 44, 89%, 33/54, 874/1731 | -6.0, -704, 77%, 17/27, 1745/3218 |
| Flex 2 | -15.9, -895, 57%, 10/14, 899/985 | -14.9, -1464, 62%, 10/13, 1475/1583 | -15.3, -3173, 71%, 13/21, 3186/3328 |
| Flex 3 | -9.2, -399, 52%, 8/11, 475/585 | -11.0, -901, 52%, 8/12, 930/1090 | -10.5, -1879, 59%, 10/12, 1900/2170 |
| Flex 4 | -5.0, -170, 66%, 11/18, 283/463 | -4.7, -321, 61%, 10/14, 523/753 | -3.0, -463, 54%, 9/12, 773/1174 |
| Flex 5 | -3.9, -107, 66%, 11/17, 266/442 | 0.5, 31, 68%, 12/20, 359/605 | 0.8, 103, 61%, 10/16, 595/990 |
| Flex 6 | 1.6, 35, 72%, 13/20, 366/574 | 4.5, 210, 79%, 19/27, 513/967 | -0.5, -63, 77%, 16/27, 937/1734 |

Actual slips per active day at "10 a day" fall to 8.4-9.6. No PrizePicks cell in this table has an interval above zero.

### Betr, W, $2, standard table (210 active days or fewer)

| Structure | 3 a day | 5 a day | 10 a day |
|---|---|---|---|
| Perfect 2 | -0.9, -10, 41%, 5/7, 58/92 | -4.4, -83, 51%, 6/9, 114/176 | -7.2, -292, 53%, 7/9, 318/418 |
| Perfect 3 | 6.4, 53, 59%, 8/12, 72/126 | -0.2, -2, 50%, 7/10, 128/216 | 1.2, 42, 52%, 7/10, 204/334 |
| Perfect 4 | -5.9, -39, 78%, 15/27, 126/218 | -2.7, -35, 63%, 9/14, 170/302 | -1.2, -37, 47%, 6/9, 272/464 |
| Perfect 5 | 5.8, 30, 88%, 23/38, 123/220 | 5.0, 56, 77%, 15/23, 181/342 | 3.0, 79, 58%, 8/13, 334/597 |
| Perfect 6 | -1.3, -5, 94%, 37/65, 150/264 | 20.0, 183, 86%, 23/43, 201/376 | -0.3, -7, 73%, 13/21, 411/756 |
| Flex 2 | -8.0, -87, 51%, 7/12, 92/117 | -10.4, -198, 57%, 7/11, 203/234 | -12.2, -494, 67%, 10/14, 497/541 |
| Flex 3 | -5.1, -43, 49%, 6/10, 62/92 | -9.2, -147, 53%, 8/10, 160/199 | -7.9, -276, 59%, 9/11, 302/359 |
| Flex 4 | -1.2, -8, 63%, 9/14, 63/102 | 0.9, 12, 58%, 7/10, 84/131 | 2.2, 66, 52%, 6/10, 128/199 |
| Flex 5 | 7.2, 38, 63%, 8/13, 52/88 | 8.3, 92, 65%, 9/14, 78/128 | 6.3, 163, 58%, 8/13, 146/235 |
| Flex 6 | 4.3, 18, 68%, 10/15, 68/120 | 19.3, 176, 72%, 14/22, 96/151 | 5.1, 116, 72%, 12/20, 183/328 |

One standard-table cell has an interval above zero (Flex 6 at 5 a day, [2, 38]; it is 7.0 [-9, 24] on the reduced table).

Reduced all-LESS table, ROI % at 3 / 5 / 10 a day: Perfect 2 -8.0/-11.3/-14.1; 3 -2.4/-8.4/-7.1; 4 -14.9/-12.0/-10.7; 5 -4.7/-5.4/-7.2; 6 -11.1/8.0/-10.3. Flex 2 -15.1/-17.4/-19.1; 3 -10.2/-14.0/-12.7; 4 -11.5/-9.8/-8.7; 5 -7.2/-6.4/-8.2; 6 -6.6/7.0/-5.7.

Weeks positive (adj H top10 PP, top5 Betr): PP 33 of 69 (a, b), 6 of 10 (c); Betr 20 of 30 (b), 6 of 9 (c).

## 9. Which to avoid

- Both apps: 2-pick Flex (worst everywhere), 2-pick Power (PrizePicks), 5 and 6-pick Power (streaks of 20-55 losing days, result set by a few slips).
- Betr: any all-LESS structure until the table at placement is confirmed.

## 10. Frozen rules to paper-track (no stake; registry not edited)

| Purpose | Rule | Existing registry id |
|---|---|---|
| PrizePicks live-legal | regular Under, half-point before ranking, adj, one per player, top10 | R32 |
| PrizePicks control (flat only) | whole lines allowed, adj top10 | R48 |
| PrizePicks new-market lead | unpriced prop types, adj top10 | R52 (may stay input_missing) |
| Betr | ranks 1-5 of the adj top10 list | ranks 1-5 of R50 (no separate id) |
| Betr comparison | hp top5 | R15; half-point form R36 |
| Betr MORE | adj top5 Over | R51 |
| Slip layer on R32 and Betr | 3-pick Power and 4-pick Flex, $5 / $2 paper, random grouping seeded md5(rule/date), one leg per player and game, each leg once | none |

Judge on per-leg ROI with day-clustered intervals. Log new and old markets separately, the Betr payout actually shown, and whether the line and the LESS button were still there at entry. Detecting +3% takes about 600 slate days of top10 legs.

## 11. Measured, assumed, not verified

- Measured: all ROI, hit, timing, contamination and risk figures above, from stored boards and official settlement; PrizePicks quote counts.
- Assumed: PrizePicks tables hold for all dates back to 2024; a Flex cut to 2 live legs pays 3x; fewer than 2 live legs refunds; Betr void reduces the size (unconfirmed); entry at the captured line.
- Not verified: Betr table at placement and on settlement; repricing of PrizePicks Unders on new markets; whether LESS was open in 2024-26 backfilled lines; Betr 2026-27 line movement after capture; goblin/demon labels in the 2024-26 backfill; real placed or settled slips.
