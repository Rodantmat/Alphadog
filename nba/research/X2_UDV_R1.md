# X2 Underdog verification (independent), R1

Run: workflow `nba-research-run.yml` id 51686641529, script `nba/research_x2_udv.py` (own loader, selection, grouping, settlement), DRAWS=300, RSEEDS=100. Output: `nba_research.x2_udv_out` (1026 rows). Data through 2026-12-23. Seasons: 2024-25, 2025-26, 2026-27 (to date). ROI % on stake, $2 per slip, 95% day-resampled intervals in brackets. Flat break-even used for per-leg ROI: 53.58%. My settlement matched `research_x2_pricing.slip_payout` on 4000 random different-game slips (0 mismatches).

## Verdict
There is real ranking skill (far above random legs). The payable edge after the price is small and is not proven. Best honest size: about +2% per leg (plausible 0 to +4%), top 10 legs a day only; about +3 to +6% on 2-pick Standard. Nothing beyond the top 10. Flex results depend on one payout tier and on grouping: not recommended.

## Checks
| # | Weak point | Result | Numbers |
|---|---|---|---|
| 1a | 2026-27 selected legs shaded? | PASS for the frozen rule; FAIL if any multiplier is allowed | Rule keeps only 1.0x lines. Ranking all main lines by probability picks shaded legs 98-99% of the time (mean 0.56-0.59x), ROI -9.5% (top 10), -10.9% (top 20) |
| 1b | 2024-26 multiplier 1.0 assumption | CANNOT TELL (not stored) | Top 10, all seasons: as stored +3.7; 1.7% haircut +2.2 [-0.4, 4.8]; 3% +1.0; 2026-27 shading copied back -13.6 (not credible, see below) |
| 2 | Line types | PASS (regular pool); Prediction in Flex CANNOT TELL | Regular with or without alternates is the same result; modified lines and ladders lose in 2026-27 |
| 3 | Payout table | PASS against app reads; FAIL as "what was paid then" | 2-pick was 3x before 2026-02-20 (date assumed by the earlier study): top 10 -7.4% over three seasons |
| 4 | Same game | PASS 2-pick; FAIL Flex robustness | 2-pick top 10: 6.8 free, 6.4 one-per-game, 4.5 with flat 0.855 factor. 4-Flex top 20: +2.9 one-per-game, -4.4 free |
| 5 | Grouping luck | PASS 2-pick top 10; FAIL Flex | 5th-95th of 300 groupings, all seasons: 2-pick top 10 3.3 to 9.6; 4-Flex top 10 -0.1 to 18.8; 5-Flex top 10 -11 to 21 |
| 6 | Depth and concentration | FAIL beyond top 10 | Ranks 11-20: -1.3 / -0.9 / +0.6 |
| 7 | Ranking input | Beats random PASS; "positive all three seasons" FAIL as a robust statement | Plain ranking top 10 is 0.0 in 2024-25, morning-only -0.5 |
| 8 | Price timing | PASS with caveat | Baseline uses no market line; injury report after the leg snapshot on 0.2% of legs; the availability step takes the median snapshot across apps |
| 9 | Multiple testing | FAIL | Top 10 one-sided p 0.0038, but 0.17 after 50 trials, 0.54 after 200; earlier studies ran hundreds of Underdog variants and many more cells |

Reproduction of published slip figures (their legs, my grouping): 2-pick top 20 +1.9 / +6.5 / +4.5 (published +1.7 / +6.6 / +5.1); 4-Flex +2.9 / +14.2 / +10.3 (published +2.7 / +14.9 / +12.3). Flat top 10 +2.0 / +4.9 / +6.0 (published +2.0 / +4.9 / +5.1). The arithmetic holds. The two published sets use different rankings (flat: availability-adjusted; slips: plain).

## Per leg by ranking (season 24-25 / 25-26 / 26-27 / all)
| Ranking | Top 10 | Top 20 |
|---|---|---|
| Availability-adjusted | +2.0 / +4.9 / +6.0 / +3.7 [1.1, 6.4] | +0.4 / +2.1 / +3.3 / +1.5 [-0.5, 3.4] |
| Plain baseline | -0.0 / +5.6 / +3.8 / +2.9 [0.2, 5.6] | +1.0 / +3.2 / +4.7 / +2.4 [0.4, 4.5] |
| Morning availability only | -0.5 / +6.0 / +3.6 / +2.8 [0.2, 5.5] | +0.1 / +2.7 / +0.5 / +1.3 [-0.6, 3.2] |
| x2_baseline_v2 day layer (v2.2) | +2.4 / +5.9 / +0.7 / +3.7 [1.0, 6.3] | +2.3 / +2.9 / +0.5 / +2.4 [0.5, 4.3] |
| Random legs (mean) | -2.4 / -3.0 / -4.1 / -2.8 | -2.6 / -3.2 / -4.5 / -3.1 |

## Slips by structure and season (availability-adjusted ranking, one leg per game, legs used once)
| Structure | Pool | 2024-25 | 2025-26 | 2026-27 | All | Slips/day |
|---|---|---|---|---|---|---|
| 2 Standard 3.5x | top 10 | +0.7 [-7.0, 8.7] | +10.3 [1.6, 19.3] | +12.1 [-2.3, 27.5] | +6.4 [0.9, 12.0] | 4.6 |
| 2 Standard 3.5x | top 20 | +0.3 [-5.0, 5.6] | +4.3 [-1.3, 10.2] | +6.5 [-3.9, 17.2] | +2.9 [-0.8, 6.6] | 9.6 |
| 2 Standard at 3x era table | top 10 | -12.6 | -4.2 | -1.2 | -7.4 | 4.6 |
| 3 Flex 3.25/1.09 | top 10 | -4.0 | +4.0 | +9.4 | +1.4 [-4.9, 7.5] | 2.6 |
| 3 Flex | top 20 | -5.2 | -2.9 | +1.1 | -3.3 [-7.4, 0.6] | 5.7 |
| 4 Flex, 3-of-4 = 1.5x | top 10 / 20 | -0.4 / +2.2 | +17.7 / +5.9 | +25.6 / +12.8 | +11.2 / +5.3 | 1.6 / 3.9 |
| 4 Flex, 3-of-4 = 1.4x | top 10 / 20 | -2.9 / -0.3 | +15.3 / +3.5 | +23.6 / +10.7 | +8.8 [-2.9, 21.1] / +2.9 [-4.0, 9.8] | 1.6 / 3.9 |
| 4 Flex, 3-of-4 = 1.2x | top 10 / 20 | -7.8 / -5.4 | +10.6 / -1.4 | +19.6 / +6.4 | +4.1 / -2.0 | 1.6 / 3.9 |
| 4 Flex, help-page 6x and 1.5x | top 10 / 20 | -8.3 / -6.4 | +7.7 / -2.8 | +16.1 / +4.3 | +2.1 / -3.3 | 1.6 / 3.9 |
| 5 Flex 10/2.5 | top 10 | -7.3 | +19.2 | +0.3 | +4.9 [-12.5, 23.8] | 1.1 |
| 5 Flex | top 20 | -7.7 | -6.5 | +8.0 | -4.8 [-13.8, 4.3] | 2.7 |

Portfolio 'opt30', Underdog part only (2-pick top 20, legs up to 3 times): free +0.9 / +3.9 / +7.0, all +3.0; one per game +0.1 / +4.0 / +6.4, all +2.7. The Betr 5-pick half was not replicated.

Random legs in the same slips (mean over 100 seeds, all seasons): 2-pick -5.7 (best seed -0.5), 4-Flex -11.8 (best -3.5).

## Multiplier sensitivity (top 20, one per game; haircut applies to 2024-26 only)
| Case | 2 Std 24-25 / 25-26 / 26-27 / all | 4-Flex 1.4x | 4-Flex 1.2x (all) |
|---|---|---|---|
| Stored 1.0 | +0.3 / +4.3 / +6.5 / +2.9 | -0.3 / +3.5 / +10.7 / +2.9 | -2.0 |
| Haircut 1.7% | -2.9 / +1.0 / +6.5 / +0.1 | -6.3 / -2.7 / +10.7 / -2.3 | -7.0 |
| Haircut 3% | -5.3 / -1.5 / +6.5 / -2.0 | -10.5 / -7.0 / +10.7 / -6.0 | -10.4 |
| 2026-27 shading copied back | -28.3 / -24.2 / +6.5 / -21.8 | -47.9 / -44.5 / +10.7 / -38.0 | -41.0 |

Why the last row is not credible: had the old "regular" rows included 2026-27-style shaded lines, ranking by probability would have selected them and the top legs would have hit about 83-87%; they hit 54-57%. Old regular rows also have balanced sportsbook markets (0.9% more than 0.04 from even, 5.4% in 2026-27). Small shading (the haircut rows) cannot be excluded. Of 2026-27 selected legs, by close 10% had dropped below 1.0x and 22% had moved line, so the multiplier at entry must be recorded.

## Line types (per leg, top 10, 24-25 / 25-26 / 26-27)
| Pool | ROI |
|---|---|
| Regular, no alternates (published) | +2.0 / +4.9 / +6.0 |
| Regular incl. alternates | +2.0 / +5.1 / +5.6 |
| Lower-payout main lines | n/a / n/a / -10.5 |
| Higher-payout main lines | n/a / n/a / -4.4 |
| Alternate ladders, ranked by probability | -1.3 / -4.7 / -7.5 |
| Everything, ranked by probability x multiplier | +3.2 / +3.0 / -2.0 |
| 2026-27 without prediction_market-flagged legs | +7.3 (n 400, [-2.2, 16.8]) |
| 2026-27 only the flagged legs | +2.0 (n 139, [-13.1, 16.6]) |

About 25% of selected 2026-27 legs carry `prediction_market`. Whether that flag is the app's "Prediction" leg (not allowed in Flex) is not established; my Flex slips did not exclude them, and history has no flag.

## Payout table used
Read in the app 2026-12-23 about 01:40-02:05 Bogota (evening of Dec 22 PT), all-1.0x legs, different games (`X2_APP_QUOTES_READ_2026-12-23.md`): 2-pick 3.5x; 3 Std 6.5x, 3 Flex 3.25/1.09; 4 Std 12x, 4 Flex 7.2/1.4; 5 Std 20x, 5 Flex 10/2.5 (third tier not shown); 6 Std 35x, 6 Flex 25/2.6/0.25. All match `X2_PRICING_CERT.md` v2. The help page lists 4-pick Flex as 6x in its void list (conflict). The 1.2x cut is a third-party claim dated before the app read that showed 1.4x. `final_slips_build.py` still pays 1.5x. Differences from published rules in my settlement: same-game factors are v2 estimates (opposing Standard x0.963, same-team pair in a larger slip Flex x0.90, one reading session); voids step down a size per help text, never checked on a settled slip.

## Depth and concentration (per leg, availability-adjusted)
| Top N | 2024-25 | 2025-26 | 2026-27 | All |
|---|---|---|---|---|
| 3 | -0.6 | +7.0 | -9.0 | +1.8 [-3.0, 6.6] |
| 5 | -0.8 | +5.5 | -2.9 | +1.8 [-1.9, 5.4] |
| 10 | +2.0 | +4.9 | +6.0 | +3.7 [1.1, 6.4] |
| 15 | +1.2 | +3.1 | +2.7 | +2.2 [0.0, 4.4] |
| 20 | +0.4 | +2.1 | +3.3 | +1.5 [-0.5, 3.4] |
| 30 | +0.5 | +1.9 | +0.8 | +1.1 [-0.5, 2.8] |

| Top 10 cut (all seasons) | ROI (legs) |
|---|---|
| Without top 5 players | +2.7 [0.1, 5.4]; by season +0.2 / +3.2 / +2.3 |
| Without best 5 days (per season) | +2.9 [0.4, 5.4]; by season +0.5 / +3.3 / +0.1 |
| Without late captures | +4.0 [1.4, 6.6] |
| Half-point / whole (2024-25 only) | +3.8 (4560) / -3.3 (56) |
| Priced by a sportsbook / unpriced | +2.5 (3865) / +9.8 (751) |
| Points / rebounds / assists / threes / combos / periods / other | +0.5 (626) / -3.3 (280) / +8.5 (246) / +35.7 (77) / +1.9 (2984) / +14.9 (117) / +18.8 (286) |

Much of the edge sits in unpriced and minor-market legs. Those are the hardest to confirm were 1.0x in 2024-26.

By month (top 10): 24-10..25-06: +4.1, -4.0, +3.5, -1.9, -7.5, +7.6, +0.6, +7.4, +22.6. 25-10..26-06: -11.0, +19.4, +2.7, +1.3, +10.2, -5.1, +2.8, +13.3, -2.9. 26-10..26-12: +5.5, +8.6, +2.5.

## Risk at $2 per slip (all three seasons, one per game, today's table)
S = target slips a day, u = times each leg is reused, N = legs a day. Streak and drawdown are median / 95th percentile over groupings.

| Structure | S | u | N | Slips/day | ROI % [95%] | Profit $ | Losing days | Losing streak | Max drawdown $ |
|---|---|---|---|---|---|---|---|---|---|
| 2 Standard | 5 | 1 | 10 | 4.6 | 6.4 [0.9, 12.0] | 258 | 53% | 10.0 / 14.0 | 99 / 149 |
| 2 Standard | 5 | 2 | 5 | 4.3 | 5.0 [-2.7, 12.9] | 187 | 56% | 10.0 / 12.0 | 153 / 202 |
| 2 Standard | 5 | 3 | 4 | 4.7 | 3.2 [-5.1, 12.1] | 128 | 54% | 9.0 / 11.0 | 168 / 207 |
| 2 Standard | 10 | 1 | 20 | 9.6 | 2.9 [-0.8, 6.6] | 239 | 46% | 7.0 / 10.0 | 130 / 195 |
| 2 Standard | 10 | 2 | 10 | 9.3 | 6.3 [0.7, 11.9] | 506 | 47% | 9.0 / 13.0 | 175 / 244 |
| 2 Standard | 10 | 3 | 7 | 9.3 | 3.1 [-3.1, 9.5] | 251 | 50% | 10.0 / 14.0 | 296 / 375 |
| 2 Standard | 15 | 1 | 30 | 14.5 | 2.2 [-0.9, 5.2] | 275 | 46% | 7.0 / 11.0 | 152 / 223 |
| 2 Standard | 15 | 2 | 15 | 14.3 | 4.2 [-0.2, 8.6] | 519 | 50% | 7.0 / 12.0 | 176 / 234 |
| 2 Standard | 15 | 3 | 10 | 14.0 | 6.2 [0.7, 11.7] | 752 | 51% | 10.0 / 14.0 | 253 / 333 |
| 2 Standard | 20 | 1 | 40 | 18.8 | 1.5 [-1.2, 4.1] | 238 | 50% | 8.0 / 11.0 | 217 / 318 |
| 2 Standard | 20 | 2 | 20 | 19.4 | 2.8 [-0.9, 6.5] | 465 | 49% | 8.0 / 15.0 | 227 / 305 |
| 2 Standard | 20 | 3 | 14 | 19.4 | 4.7 [0.2, 9.2] | 790 | 48% | 7.0 / 10.0 | 225 / 301 |
| 3 Flex | 5 | 1 | 15 | 4.2 | -1.8 [-6.5, 2.9] | -59 | 52% | 8.0 / 12.0 | 113 / 180 |
| 3 Flex | 5 | 2 | 8 | 4.2 | -2.4 [-9.2, 4.5] | -76 | 55% | 11.0 / 14.0 | 190 / 245 |
| 3 Flex | 5 | 3 | 5 | 3.6 | 1.6 [-7.4, 10.9] | 38 | 53% | 10.0 / 13.0 | 120 / 148 |
| 3 Flex | 10 | 1 | 30 | 9.3 | -4.3 [-7.5, -1.0] | -308 | 58% | 9.5 / 16.0 | 340 / 450 |
| 3 Flex | 10 | 2 | 15 | 8.7 | -1.8 [-6.6, 2.9] | -121 | 57% | 9.0 / 13.05 | 204 / 291 |
| 3 Flex | 10 | 3 | 10 | 8.2 | 1.1 [-5.2, 7.2] | 70 | 56% | 10.0 / 16.0 | 223 / 286 |
| 3 Flex | 15 | 1 | 45 | 14.1 | -5.6 [-8.3, -2.9] | -608 | 57% | 10.0 / 14.0 | 643 / 795 |
| 3 Flex | 15 | 2 | 23 | 14.1 | -2.4 [-6.1, 1.4] | -259 | 54% | 9.0 / 16.0 | 370 / 491 |
| 3 Flex | 15 | 3 | 15 | 13.2 | -1.8 [-6.5, 3.0] | -182 | 55% | 9.0 / 13.0 | 288 / 408 |
| 3 Flex | 20 | 1 | 60 | 18.4 | -5.5 [-7.8, -3.2] | -784 | 61% | 11.0 / 14.0 | 811 / 967 |
| 3 Flex | 20 | 2 | 30 | 18.9 | -4.3 [-7.5, -1.0] | -623 | 57% | 10.0 / 16.0 | 670 / 826 |
| 3 Flex | 20 | 3 | 20 | 18.3 | -3.3 [-7.3, 0.6] | -475 | 56% | 10.0 / 16.0 | 582 / 733 |
| 4 Flex | 5 | 1 | 20 | 3.9 | 2.9 [-4.0, 9.8] | 80 | 64% | 11.0 / 16.0 | 107 / 183 |
| 4 Flex | 5 | 2 | 10 | 3.4 | 8.5 [-3.0, 20.6] | 198 | 65% | 13.0 / 18.0 | 131 / 193 |
| 4 Flex | 5 | 3 | 7 | 3.6 | 1.6 [-13.0, 17.6] | 31 | 68% | 14.0 / 20.0 | 180 / 229 |
| 4 Flex | 10 | 1 | 40 | 8.9 | 0.0 [-4.8, 4.9] | 1 | 55% | 9.0 / 13.0 | 212 / 326 |
| 4 Flex | 10 | 2 | 20 | 8.2 | 2.5 [-4.4, 9.5] | 146 | 57% | 9.0 / 14.0 | 183 / 278 |
| 4 Flex | 10 | 3 | 14 | 8.1 | 6.0 [-3.3, 15.3] | 339 | 59% | 10.0 / 13.05 | 194 / 270 |
| 4 Flex | 15 | 1 | 60 | 13.8 | -1.1 [-4.9, 2.8] | -109 | 56% | 9.0 / 13.0 | 267 / 498 |
| 4 Flex | 15 | 2 | 30 | 13.2 | 1.8 [-3.8, 7.6] | 164 | 55% | 9.0 / 14.0 | 238 / 362 |
| 4 Flex | 15 | 3 | 20 | 12.5 | 2.9 [-4.0, 9.9] | 257 | 56% | 9.0 / 14.0 | 251 / 345 |
| 4 Flex | 20 | 1 | 80 | 17.8 | -2.9 [-6.1, 0.5] | -366 | 57% | 9.0 / 14.0 | 486 / 754 |
| 4 Flex | 20 | 2 | 40 | 18.4 | 0.1 [-4.7, 5.1] | 17 | 56% | 9.0 / 12.0 | 369 / 546 |
| 4 Flex | 20 | 3 | 27 | 17.9 | 3.3 [-2.9, 9.6] | 418 | 56% | 9.0 / 12.0 | 264 / 371 |
| 5 Flex | 5 | 1 | 25 | 3.7 | -2.3 [-10.8, 6.3] | -54 | 69% | 12.0 / 17.05 | 159 / 293 |
| 5 Flex | 5 | 2 | 13 | 3.4 | -1.6 [-15.0, 13.1] | -31 | 69% | 12.0 / 17.05 | 188 / 271 |
| 5 Flex | 5 | 3 | 9 | 3.5 | -3.8 [-22.0, 16.5] | -60 | 73% | 17.0 / 25.0 | 235 / 317 |
| 5 Flex | 10 | 1 | 50 | 8.6 | -6.3 [-11.6, -0.8] | -346 | 61% | 10.0 / 15.0 | 416 / 666 |
| 5 Flex | 10 | 2 | 25 | 7.7 | -2.4 [-10.8, 6.2] | -116 | 63% | 10.0 / 15.0 | 266 / 466 |
| 5 Flex | 10 | 3 | 17 | 7.2 | -4.1 [-15.1, 7.3] | -181 | 67% | 13.0 / 17.05 | 325 / 440 |
| 5 Flex | 15 | 1 | 75 | 13.4 | -7.9 [-12.0, -3.4] | -675 | 61% | 10.0 / 15.0 | 726 / 1064 |
| 5 Flex | 15 | 2 | 38 | 12.9 | -6.1 [-12.5, 0.3] | -503 | 61% | 10.0 / 15.0 | 606 / 889 |
| 5 Flex | 15 | 3 | 25 | 11.8 | -2.2 [-10.7, 6.5] | -166 | 62% | 9.0 / 14.0 | 369 / 615 |
| 5 Flex | 20 | 1 | 100 | 16.8 | -10.1 [-13.5, -6.4] | -1075 | 63% | 11.0 / 16.0 | 1135 / 1443 |
| 5 Flex | 20 | 2 | 50 | 17.8 | -6.3 [-11.6, -0.8] | -720 | 61% | 10.0 / 15.0 | 814 / 1193 |
| 5 Flex | 20 | 3 | 34 | 17.3 | -5.5 [-12.4, 1.6] | -598 | 61% | 9.0 / 13.0 | 708 / 1072 |

4-Flex at 1.2x with the same groupings: from +3.8 (5 slips, u2) down to -7.7 (20 slips, u1).

How many a day: about 5 two-pick slips (top 10, each leg once). Up to 10 by using each leg twice (+6.3 [0.7, 11.9], 9.3 slips) adds volume and drawdown, not edge. Going wider dilutes (20 slips from 40 legs: +1.5 [-1.2, 4.1]).

## Combined estimate and multiple testing
| Flat LESS | Fixed-effect ROI [95%] | Bootstrap 95% | One-sided p | Season heterogeneity p | Sidak 10 / 50 / 200 / 1000 |
|---|---|---|---|---|---|
| Top 10 (4616 legs, 484 days) | +3.60 [0.95, 6.24] | [1.06, 6.36] | 0.0038 | 0.50 | 0.04 / 0.17 / 0.54 / 0.98 |
| Top 20 (9009 legs) | +1.44 [-0.48, 3.35] | [-0.46, 3.39] | 0.071 | 0.59 | 0.52 / 0.97 / 1.00 / 1.00 |

Underdog cells examined earlier include: x2_ud_caps_out 480 variants, x2_ud_shadow_out 23, x2_slips_strategies 7,909, x2_stress_cells 27,312, x2_bands 120,000 (rows counted by app). Trials are correlated, so Sidak overstates the penalty; even so the top-10 result does not clearly survive.

## Proposed rules to paper-track (registry not edited)
1. Underdog, LESS only, main higher/lower lines showing 1.0x at entry. No alternates, ladders, boosted or discounted lines, no "Prediction" picks. Record the multiplier shown.
2. Rank by availability-adjusted baseline probability (x2_base2 + availability); one leg per player; top 10 a day; one entry time each day, after the injury report; record it.
3. 2-pick Standard, $2, two teams, one leg per game, each leg once, random pairing with a logged seed (about 5 slips a day).
4. Shadow only, no stake: the same legs used twice; 4-Flex with the tier shown that day; plain-baseline and baseline_v2 rankings.
5. If the line no longer shows 1.0x, drop the leg and take rank 11 and so on.
6. Judge on per-leg ROI with day-clustered intervals. To detect +3% with 80% power (one-sided 5%) takes about 600 slate days at this volume, so one season of paper cannot confirm it.

`X2_UD_CANDIDATE.md` already holds a different rule (ud_mixU_std2_k10_v1); it was not changed.

## Measured and assumed
Measured: leg outcomes and settlement; app-read base payouts (one evening); 2026-27 multipliers.
Assumed: 2024-26 regular legs paid 1.0x; past seasons graded on today's table unless stated; same-game factors; void and one-team refund rules; 3x-era change date.

## Not verified
No settled real Underdog entry was checked. The x2_base2 walk-forward was not re-audited. The Betr half of opt30. Meaning of `prediction_market`. `X2_APP_RULES_OFFICIAL.md` and `X2_SLIPSIM_R1.md` were not read. Haircut sensitivity was run for the top 20 only.
