# X2 PLACE7 R1: placement-time pricing

Script `nba/research_x2_place7.py` (STAGE=place and STAGE=hist, research runs 51895002613 and 51895004747). All cells: `nba_research.x2_place7_out`. Production untouched.

## Answers
1. The later price is real information at placement, not lookahead: on every day the pipeline (P3) finished after the sportsbook stamp, and no selected leg used a price stamped after P3 finished. **But on playable legs it adds nothing that can be shown.** Differences against the strict price are small beside the intervals and go both ways (no paired interval computed).
2. **The +8.1% PrizePicks "latest price" figure should be dropped.** It comes from legs outside the playable pool (side not proven offered, or whole lines). Reconciliation below.
3. No replicated edge in waiting for the closing line.
4. No new candidate comes out of placement timing. No price-aware top-N slip structure (any app, side, top N) has a 95% lower bound above zero at D=10.
5. The Fliff published ranking (X2_FS_R1) survives the availability check. It exists only in 2026-27.

## Reconciliation of the +8.1% (PrizePicks regular lines, top 20 a day, 10-20 to 12-23, hit %)
| pool | strict price | latest price |
|---|---|---|
| all regular lines (as in F2CHK) | 56.87 | 59.44 |
| playable half-point legs | 57.03 | 56.91 |

Latest-price top 20 by class (hit %, strict to latest): playable half U 61.1 to 60.7 (n 244/351); playable half O 48.7 to 49.0; side not proven offered U 57.2 to 58.9, O 51.9 to 63.8; whole line U 55.7 to 57.4, O 53.7 to 65.7. The gain sits in the last two classes.

## Timeline, 2026-27 (minutes, p10 / p50 / p90; from 11-22, single live Odds API pull)
| app | book stamp - board | P3 finish - board | close snapshot - board |
|---|---|---|---|
| PrizePicks | 1.0 / 2.2 / 5.5 | 12 / 22 / 54 | 4 / 138 / 146 |
| Underdog | 1.0 / 2.2 / 5.6 | 12 / 22 / 54 | 4 / 138 / 146 |
| Sleeper | 2.4 / 4.7 / 8.8 | 13 / 25 / 56 | 6 / 140 / 149 |
| Fliff Pick'Em | -20.5 / -8.1 / -3.8 | 5 / 12 / 31 | -6 / 127 / 133 (sportsbook close) |
| Betr | -18.5 / -8.3 / -3.4 | 4 / 11 / 36 | no close |

Board median is about 21:20 UTC. P3 finish to first tip: median 133 min, but the p10 is about 0 (on some days there is no time left to place). Up to 11-21 the Odds API rows were backfilled (not held live), so the from-11-22 numbers are the honest live test.

Price stamp gap, share of legs within 2 / 5 / 10 / 20 min: PrizePicks 39/91/99/99%, Underdog 34/88/98/98%, Sleeper 3/62/98/98%, Betr and Fliff 97% at 0. Legs whose own price exists only after the board: PrizePicks 46%, Sleeper 36%, Underdog 11%, Betr and Fliff about 0.

## Was the line still there?
**The +5 to +60 minute question cannot be answered.** No app snapshot exists at those offsets: git holds no later capture for PrizePicks, Underdog or Sleeper, and one day for Betr (84 min later: same 86.0%, moved 3.5%, gone 10.5%). The only later point is the close (tip - 25 min, median 2.3 h after the board). It bounds what can happen at a placement 10-20 min after the board.

State at close, all playable legs:
| app | same | moved | gone | moves that got easier for the side | main move size |
|---|---|---|---|---|---|
| PrizePicks | 88.1% | 6.6% | 5.3% | 50% | 1.0 (about 2/3), 0.5 |
| Underdog | 90.5% | 6.7% | 2.8% | 50% | 1.0 (about 3/4), 0.5 |
| Sleeper | 91.2% | 5.0% | 3.8% | 53% | 1.0 |
| Fliff (sportsbook proxy) | 87.8% | 8.4% | 3.8% | 50% | 1.0 |

Selected legs vanish more than average. PrizePicks top 10 LESS picks chosen only by the latest price: 66% same, 15% moved, 19% gone. Picks chosen only by the strict price: 77 / 14 / 9. So part of what the newer price promotes is already being pulled or moved by the app.

## Decomposition of the latest-price effect (top 10, flat ROI %, line held / close line)
| app, side | only latest picks | only strict picks | picked by both |
|---|---|---|---|
| PrizePicks LESS | 6.7 / 7.0 | 3.0 / 4.7 | 1.4 / -2.7 |
| PrizePicks both | -2.3 / -2.1 | 4.2 / 5.6 | 2.2 / -2.1 |
| Underdog LESS | -1.0 / 2.3 | 7.6 / 8.0 | 11.1 / 10.5 |
| Underdog both | -3.4 / -2.8 | 0.1 / -1.5 | -6.8 / -7.9 |
| Sleeper LESS | -2.4 / -0.9 | -8.9 / -5.8 | -5.5 / -5.9 |
| Sleeper both | -3.3 / -3.6 | -5.3 / -0.9 | -6.8 / -10.0 |
| Fliff LESS (line held only) | -8.2 | -17.4 | -3.8 |

(a) information available at placement: all of it, with no demonstrated value on playable legs. (b) app line already moved or gone: see shares above. (c) true lookahead relative to placement: none found.

## Flat per leg, ROI % [95% day bootstrap]
strict = D0. D10 = latest price stamped no later than board + 10 min, line held. D20 equals D10 in almost every cell; D2 and D5 are mostly within about 4 points (Sleeper MORE up to 8). D20 stands in for "latest" (1-3% of legs have a larger gap and keep the strict price). close = D10 settled at the close line, gone legs dropped with no replacement. Months = Oct/Nov/Dec at D10.
| app side top | strict | D10 line held | close | 11-22 on: strict / D10 | months |
|---|---|---|---|---|---|
| PP LESS 5 | 4.0 | 5.5 [-4,15] | 2.3 [-9,14] | 5.9 / 10.3 | -6/8/9 |
| PP LESS 10 | 1.8 | 2.8 [-4,10] | -0.2 [-8,8] | 1.2 / -0.4 | 0/5/1 |
| PP LESS 20 | 4.7 | 3.8 [-1,8] | 0.1 [-5,6] | 6.6 / 3.6 | -3/7/3 |
| PP MORE 5 | -2.3 | -5.4 [-16,6] | -8.5 [-19,3] | -4.5 / -10.5 | 8/-2/-18 |
| PP MORE 10 | 0.8 | 0.2 [-7,7] | -2.5 [-10,4] | -2.0 / 1.0 | 7/-3/0 |
| PP MORE 20 | -1.8 | -1.2 [-7,4] | -3.8 [-10,2] | 0.7 / 3.6 | -7/-3/5 |
| PP both 5 | 1.0 | -1.4 [-11,8] | -4.9 [-16,6] | 0.1 / 2.1 | -24/10/-4 |
| PP both 10 | 2.8 | 1.0 [-5,8] | -2.1 [-9,5] | 1.6 / -6.5 | 7/5/-7 |
| PP both 20 | 3.9 | 3.7 [-1,8] | 0.0 [-5,5] | 2.0 / 1.1 | 3/7/0 |
| UD LESS 5 | 11.3 | 13.8 [4,24] | 14.5 [5,25] | 0.8 / 9.8 | 10/14/15 |
| UD LESS 10 | 10.3 | 8.3 [0,16] | 8.6 [1,17] | 2.1 / 3.0 | 11/7/8 |
| UD LESS 20 | 5.8 | 2.4 [-3,7] | 1.8 [-4,7] | -2.8 / -2.5 | 2/5/0 |
| UD MORE 5 | -23.1 | -25.7 [-41,-8] | -28.2 [-44,-10] | -12.4 / -17.2 | -47/-8/-36 |
| UD MORE 10 | -21.8 | -23.5 [-33,-13] | -25.2 [-35,-14] | -17.1 / -19.8 | -41/-9/-32 |
| UD MORE 20 | -16.0 | -17.6 [-24,-11] | -18.2 [-24,-11] | -12.1 / -13.1 | -26/-12/-20 |
| UD both 5 | -1.4 | -9.3 [-24,5] | -10.1 [-25,5] | -2.3 / -6.6 | -16/-6/-10 |
| UD both 10 | -5.1 | -5.9 [-16,5] | -6.6 [-17,4] | -0.6 / -1.3 | -15/-2/-6 |
| UD both 20 | -1.9 | -7.2 [-14,0] | -7.7 [-15,-1] | -2.0 / -6.9 | -12/-2/-11 |
| Sleeper LESS 5 | -2.8 | -2.1 [-17,12] | -1.9 [-16,12] | 3.4 / -1.2 | -16/6/-4 |
| Sleeper LESS 10 | -7.0 | -4.2 [-13,5] | -3.8 [-13,6] | -3.7 / -1.9 | -3/-6/-3 |
| Sleeper LESS 20 | -5.3 | -1.5 [-8,5] | -1.5 [-9,5] | -6.2 / 0.6 | -2/-3/1 |
| Sleeper MORE 5 | -4.0 | 0.9 [-15,17] | -0.2 [-16,16] | 2.5 / 14.0 | -6/-3/10 |
| Sleeper MORE 10 | -6.3 | -6.2 [-17,4] | -7.4 [-18,3] | 1.2 / 4.6 | -23/-7/4 |
| Sleeper MORE 20 | -11.7 | -14.5 [-22,-7] | -15.4 [-24,-8] | -3.3 / -8.7 | -25/-12/-11 |
| Sleeper both 5 | -1.1 | -1.9 [-17,13] | -5.5 [-21,10] | 1.1 / 1.9 | -6/-1/-1 |
| Sleeper both 10 | -6.2 | -5.3 [-15,5] | -7.4 [-18,3] | -0.5 / -1.4 | -12/-2/-5 |
| Sleeper both 20 | -6.2 | -3.8 [-12,5] | -4.3 [-12,4] | -2.3 / 4.2 | -13/-6/5 |
| Betr LESS 5 | 3.9 | 1.8 [-8,12] | n/a | 6.0 / 1.9 | -6/1/4 |
| Betr LESS 10 | 4.0 | 4.0 [-3,11] | n/a | 1.0 / 1.0 | -7/7/2 |
| Betr LESS 20 | 4.4 | 4.2 [0,9] | n/a | 3.1 / 2.7 | -10/8/2 |
| Betr MORE 5 | 14.4 | 14.4 [5,24] | n/a | 14.8 / 14.8 | 16/14/14 |
| Betr MORE 10 | 3.6 | 3.6 [-3,10] | n/a | 2.7 / 2.7 | 5/4/3 |
| Betr MORE 20 | -0.1 | 0.1 [-5,6] | n/a | 2.0 / 2.4 | 12/-4/3 |
| Betr both 5 | 6.1 | 3.9 [-6,14] | n/a | 6.0 / 1.9 | -6/6/4 |
| Betr both 10 | 4.6 | 4.3 [-3,11] | n/a | 0.7 / 0.0 | -4/8/1 |
| Betr both 20 | 6.5 | 6.2 [1,11] | n/a | 5.8 / 5.3 | -6/9/6 |
| Fliff LESS 5 (close = same-line only) | 0.5 | -4.2 [-19,10] | 0.0 | -3.6 / -8.2 | 13/0/-14 |
| Fliff LESS 10 | -6.6 | -4.7 [-15,5] | -1.8 | -7.5 / -8.1 | 6/0/-14 |
| Fliff LESS 20 | -4.3 | -1.4 [-8,6] | 0.6 | -3.8 / -1.6 | 0/2/-7 |
| Fliff MORE 5 | -6.1 | -7.0 [-24,10] | -10.6 | 3.2 / 6.7 | -27/-13/7 |
| Fliff MORE 10 | -13.1 | -12.5 [-23,-1] | -14.2 | -9.6 / -7.5 | -33/-13/-6 |
| Fliff MORE 20 | -12.0 | -12.4 [-19,-5] | -12.3 | -13.9 / -13.3 | -23/-8/-15 |
| Fliff both 5 | -3.3 | -10.5 [-26,5] | -7.6 | -4.7 / -8.2 | -21/0/-21 |
| Fliff both 10 | -8.8 | -6.9 [-17,3] | -5.7 | -9.1 / -7.1 | -10/0/-15 |
| Fliff both 20 | -4.3 | -3.4 [-11,4] | -3.0 | -1.7 / -1.5 | -11/2/-8 |

Random-leg control (top 10 volume, per leg, LESS / both): PP -6.2 / -9.2; UD -4.3 / -11.5; Sleeper -8.2 / -20.4; Fliff -5.9 / -9.3; Betr -6.7 / -10.1.

## Slips (price-aware top N, D=10)
Cell: line-held ROI % [CI] / close-line ROI %; max drawdown $ / longest losing-day run / drought days / % losing days (line held). Stakes PP $5, UD $2, Fliff $10, Sleeper $5, Betr $2. Fliff close-line figures are omitted (invalid, see limits). Top 5, MORE and strict (D0) rows are in the table.

### PrizePicks
| selection | power2 | power3 | power4 | flex2 | flex3 | flex4 |
|---|---|---|---|---|---|---|
| LESS 10 | -3 [-17,10] / -8; 148/6/2/52 | -5 [-33,24] / -16; 153/7/7/57 | -10 [-51,36] / -49; 171/12/12/79 | -11 [-18,-4] / -14; 170/6/2/62 | -13 [-27,1] / -18; 121/7/7/56 | -10 [-33,16] / -25; 88/6/2/69 |
| LESS 20 | -4 [-14,6] / -7; 221/6/0/54 | 1 [-19,22] / -5; 193/5/3/52 | -10 [-41,23] / -22; 309/5/5/61 | -11 [-16,-5] / -14; 327/11/0/66 | -9 [-19,1] / -12; 174/8/3/59 | -8 [-24,9] / -15; 164/8/1/62 |
| both 10 | -10 [-23,4] / -15; 159/5/2/56 | -3 [-33,29] / -13; 168/7/7/59 | -33 [-69,9] / -41; 221/17/17/84 | -13 [-21,-6] / -17; 198/6/2/67 | -13 [-27,2] / -17; 139/7/7/56 | -18 [-39,5] / -22; 119/12/2/74 |
| both 20 | -7 [-16,2] / -7; 209/8/1/52 | 6 [-15,27] / -3; 134/5/3/48 | -5 [-33,22] / -7; 233/5/5/52 | -11 [-17,-6] / -13; 342/8/1/64 | -10 [-19,0] / -14; 194/4/3/54 | -7 [-23,7] / -13; 163/5/1/57 |

### Underdog (no Power above 2 picks)
| selection | standard2 | flex3 | flex4 |
|---|---|---|---|
| LESS 10 | 12 [-8,33] / 14; 92/8/5/54 | 15 [-4,33] / 13; 18/6/2/44 | 16 [-19,57] / 24; 36/10/4/66 |
| LESS 20 | 4 [-8,16] / 4; 94/5/1/44 | 3 [-9,15] / -1; 66/8/0/48 | 8 [-15,33] / 9; 89/11/1/61 |
| both 10 | -17 [-36,4] / -19; 122/12/3/69 | -24 [-45,-1] / -20; 102/8/3/69 | -31 [-64,6] / -11; 123/14/8/80 |
| both 20 | -13 [-27,2] / -11; 188/10/2/61 | -16 [-31,1] / -14; 134/10/2/70 | -20 [-42,5] / -7; 174/10/3/75 |

LESS top 5: standard2 19 [-11,51] / 24, dd 36, ls 10, months 5/47/-11; flex4 28 [-27,93] / 32, months -53/47/50.

### Sleeper (Max)
| selection | max2 | max3 | max4 |
|---|---|---|---|
| LESS 10 | -9 [-29,11] / -12; 232/8/4/56 | -26 [-59,14] / -20; 258/14/14/77 | -35 [-81,26] / -27; 216/17/17/90 |
| LESS 20 | -7 [-22,8] / -9; 328/6/2/52 | -25 [-47,-1] / -10; 510/7/7/64 | -25 [-57,8] / -27; 409/8/8/70 |
| both 10 | -1 [-24,24] / -16; 203/6/4/54 | -29 [-66,18] / -43; 376/22/22/84 | -55 [-99,2] / -64; 334/27/27/95 |
| both 20 | -4 [-21,14] / -11; 385/12/2/66 | -19 [-48,14] / -28; 554/11/7/70 | -57 [-86,-20] / -43; 932/15/15/89 |

### Fliff (Max, price-aware top N, line held)
| selection | max2 | max3 | max4 |
|---|---|---|---|
| LESS 10 | 5 [-21,31]; 248/8/5/49 | -20 [-78,49]; 340/12/18/83 | -97 [-100,-90]; 350/21/27/96 |
| LESS 20 | 4 [-16,24]; 439/7/2/55 | -4 [-47,50]; 339/7/7/68 | -25 [-93,80]; 387/11/11/85 |
| both 10 | -7 [-32,21]; 376/4/4/55 | -34 [-81,30]; 337/12/12/85 | -78 [-97,-46]; 273/12/15/89 |
| both 20 | 0 [-16,17]; 416/7/1/53 | 24 [-20,72]; 344/6/6/62 | -75 [-93,-52]; 582/14/21/88 |

### Betr (line held; no close snapshot)
| selection | perfect2 | perfect3 | perfect4 | flex2 | flex3 | flex4 |
|---|---|---|---|---|---|---|
| LESS 10 | -11; 63/6/2/59 | -17; 69/6/4/61 | -11; 66/17/17/78 | -17; 91/7/2/69 | -11; 38/4/4/63 | -6; 41/14/3/69 |
| LESS 20 | -11; 124/6/0/61 | -15; 95/7/4/69 | -5; 65/6/6/52 | -17; 178/13/0/81 | -13; 82/6/4/69 | -6; 42/6/1/57 |
| both 10 | -14; 79/7/3/63 | -22; 75/4/4/65 | -11; 66/17/17/76 | -17; 93/7/3/70 | -11; 38/4/4/63 | -3; 40/9/3/65 |
| both 20 | -10; 114/4/1/56 | -12; 87/6/2/63 | 7; 64/4/4/46 | -15; 160/13/1/80 | -11; 69/6/2/61 | 4; 31/5/1/50 |

Betr MORE top 5: perfect3 13 [-39,70], flex4 24 [-18,69], about 54 slips each, one month of three negative.

### All five apps together (top 10 per app, 2-pick, D=10)
| side | line held: ROI [CI], max dd $, lose run, drought, % lose days | close line: same |
|---|---|---|
| LESS | -0.8 [-12,13], 351, 4, 0, 56% | 6.3 [-10,24], 317, 6, 1, 52% |
| MORE | -14.1 [-28,2], 1085, 15, 1, 69% | -10.2 [-26,8], 862, 8, 1, 61% |
| both | -7.6 [-21,8], 675, 4, 1, 59% | -3.2 [-20,15], 520, 4, 2, 57% |

Stake about $106 a day (line held). These are this experiment's selections, not an elected portfolio. The close-line column includes Fliff legs with the multiplier error described below, so treat it as optimistic.

## Fliff and Sleeper published rankings (x2_fs_picks) under availability
| ranking | flat: line held / same line at close only | max2 (line held) | max2 dd $ / lose run / drought / lose days |
|---|---|---|---|
| Fliff A_pub top 5 | 22.9 [9,36] / 27.6 [12,42] | 62 [19,108], 86 slips | 86 / 5 / 3 / 38% |
| Fliff A_pub_strict top 5 | 25.1 [11,39] / 30.2 [14,47] | 37 [-6,79] | 96 / 3 / 3 / 47% |
| Fliff A_pub top 10 | 13.1 [2,24] / 15.6 [3,28] | 35 [6,65], 206 slips | 110 / 3 / 2 / 36% |
| Fliff A_pub_strict top 10 | 13.0 [1,25] / 16.6 [3,30] | 14 [-12,42] | 129 / 4 / 2 / 47% |
| Sleeper A_pub top 10 | 4.7 [-3,13] / 4.7 [-4,14] | 9 [-9,29] | 81 / 7 / 2 / 51% |
| Sleeper A_pub_strict top 10 | 3.5 [-5,11] / 2.4 [-7,12] | -3 [-19,13] | 111 / 8 / 2 / 57% |

Fliff 3-pick top 10: A_pub 102 [14,201] (74 slips, dd $90, lose run 5); A_pub_strict 26 [-41,107]. Per leg the two variants are the same (13%), so the 2/3-pick gap between them is slip-grouping noise. Plan on the per-leg figure. About 84-86% of Fliff picks were still at the same line at the sportsbook close. Fliff top 10 months: Nov 18%, Dec 7%.

## Waiting: board time against the close
2024-26 have sportsbook prices at both points. 2026-27 has no closing sportsbook price: its close rows test the later app line against the board-time book price. Legs where the de-vigged fair probability beats the app break-even, app line still offered, one per player:
| app, season | time, threshold | legs/day | hit % | ROI % [CI] |
|---|---|---|---|---|
| UD 24-25 | window, 2 pts | 0.28 | 60.0 | 12.0 [-15,40] |
| UD 24-25 | close, 2 pts | 0.68 | 65.3 | 21.8 [8,37] |
| UD 25-26 | window, 2 pts | 0.18 | 63.2 | 17.9 [-14,44] |
| UD 25-26 | close, 2 pts | 0.67 | 53.5 | -0.1 [-15,15] |
| UD 26-27 | window / close, 2 pts | 0.21 / 1.15 | 69.2 / 51.4 | 30.5 [-10,75] / 4.4 [-19,30] |
| UD 24-25, 25-26 | close, 3 pts | 0.33, 0.32 | 62.9, 53.7 | 17.3 [-4,38], 0.3 [-19,21] |
| PP 24-25 | close, 2 pts | 0.05 | 60.0 | 9.0 [-45,64] |
| PP 25-26 | close, 2 / 3 / 5 pts | 0.15 / 0.08 / 0.04 | 54.8 / 52.9 / 75.0 | -0.4 / -3.8 / 36.3, all include 0 |
| PP 26-27 | close, 2 / 3 / 5 pts | 0.66 / 0.33 / 0.20 | 52.5 / 50.0 / 58.3 | -4.6 / -9.1 / 6.0 |
| Sleeper 26-27 | close, 2 / 3 / 5 pts | 0.84 / 0.66 / 0.20 | 47.1 / 52.5 / 41.7 | -8.2 / 2.6 / -18.0 |
| Betr 25-26 | close, 2 pts | 0.07 | 58.3 | 6.0 [-39,49] |

Waiting does not pay: the one clear cell (Underdog 2024-25 close) is flat in 2025-26 and weak in 2026-27, and volume is under 1.2 legs a day, too few for slips on most days.

How fast apps follow: when the book fair moved 3+ points between window and close, the app line was unchanged / moved / gone: PrizePicks 27/47/26% (24-25), 24/59/17% (25-26); Underdog 22/30/48%, 18/41/41%; Betr 23/58/19% (25-26). Underdog tends to pull the line, PrizePicks and Betr to move it. Sleeper and Fliff cannot be measured this way (no two-time book prices).

## 2024-25 and 2025-26 timing evidence
Window (median about 149 min before tip) and close (about 34 min) app and book snapshots. No price there is stamped after a board, so strict = latest on every leg and question 1 cannot be replicated in those seasons. Only the waiting and speed tests above can.

## Operational sequence
No change is needed to "capture" a later-price edge, because none was found. The current P3 order (scrape boards, archive as window, `capture_odds_props.py`, score, picks) already uses the newest price. At placement: confirm each leg still shows the same line and side; if not, skip it and take the next ranked leg (the new line was not shown to be worth taking).

Odds API cost (read from the script, not run): 21 markets x 1 region = 21 credits per game, event list free; about 150 credits on a 7-game day, already being spent. A second pull at placement would add the same again and needs its own snapshot label (same label overwrites). Not recommended.

## Variants and checks
About 2,100 non-empty cells: flat 675 + 450 (from 11-22), slips 756, published rankings 108, decomposition 135, waiting 96, combined 12. No multiplicity correction. 2026-27 has been read many times. Cells such as Betr MORE top 5 and Underdog LESS top 5 (+14% per leg) should be read as likely selection luck: the neighbouring top-N values are much weaker, and Underdog LESS drops to 10 [-4,25] from 11-22.

Spot check: 3 slips (8 legs: PP power3 12-10, UD standard2 12-15, Sleeper max3 11-12) match raw `nba_market.board_snapshots` lines, multipliers and close states, and outcomes match `x2_legs.stat_actual`. All three lost. The stats were not re-checked against a box score source. One nuance: a PrizePicks leg counts as "same" if its number is listed at close even on the alternate market.

## Limits
- No app snapshot between the board and tip - 25: availability at +5 to +60 min is unmeasured. Logging the boards at placement time would be needed to measure it.
- Betr has no close snapshot. Fliff's close is the sportsbook, not Pick'Em (the same line is found in the sportsbook at window for 97.6% of legs).
- **Fliff "close line" results are invalid**: moved legs were settled at the new line with the old multiplier. They are omitted from the single-app tables. Fliff "same line only" figures use hindsight (conditioning on what the line did later).
- Close-line results drop gone legs and do not replace them with the next ranked leg.
- 2026-27 covers 10-20 to the latest graded day only.
