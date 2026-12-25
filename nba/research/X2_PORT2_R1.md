# X2 PORT2 R1: portfolios from top-of-ranking pools only

Script nba/research_x2_port2.py. Tables nba_research.x2_port2_legs / _out / _prereg. Workflow runs 51694029398 (development, data to 2026-01-31) and 51696522709 (final). Portfolio list committed in 5a80089e before validation and 2026-27 were read.

Notation: ROI in percent with a day-clustered 95% interval. Profit and drawdown in dollars at the owner's stakes. "Slips/day" counts days on which the portfolio bets. ROI and profit are averages over 300 random groupings. Seasons: 24-25; val = 2026-02-01 to end of 2025-26; 26-27; all = three seasons pooled (includes development data).

## 1. Answer
- No configuration is confirmed out of sample. No pre-registered portfolio built on PrizePicks, Underdog and Betr has an interval above zero in validation or in 2026-27.
- Pooled over three seasons, only Underdog Standard 2 from the top 10 excludes zero: +6.0 [0.6, 11.6] at 4.6 slips/day (P02), +5.9 [0.6, 11.5] at 8.9 with each leg twice (P08), +6.0 [0.6, 11.6] at 13.9 with each leg three times. This pool includes development data, 2024-25 alone is flat (+0.5), and it is one of many structures looked at. Underdog historical lines are all assumed to pay 1.0x.
- 25-30 slips a day is not reachable inside the top 10 of three apps (ceiling about 14). Diluting to rank 20-30 gets there with about +1% ROI, interval roughly -4 to +5.
- The largest slip count with a pooled interval above zero is 13.9/day (Underdog only, legs used three times). It is the same about 9.5 legs a day bet three times: no extra evidence, 2.4x the drawdown of 4.6/day. No combined-app frontier row excludes zero.

## 2. Leg pools: hit rate % (standard error), top 10
| pool | legs/day (all) | 24-25 | dev | val | 26-27 | all |
|---|---|---|---|---|---|---|
| PrizePicks half only | 6.0 | 52.8 (1.5) | 54.2 (1.2) | 57.1 (2.0) | 59.6 (2.5) | 55.6 (0.9) |
| PrizePicks whole allowed | 9.2 | 55.5 (1.1) | 55.8 (0.9) | 56.7 (1.6) | 59.9 (2.3) | 56.5 (0.7) |
| Underdog | 9.5 | 54.6 (1.0) | 55.2 (0.9) | 55.9 (1.5) | 56.3 (2.3) | 55.5 (0.7) |
| Betr LESS | 9.4 | - | 55.1 (2.2) | 58.0 (1.4) | 55.9 (2.1) | 56.7 (1.0) |
| Betr MORE | 9.3 | - | 55.2 (1.9) | 53.9 (1.6) | 58.1 (1.8) | 55.2 (1.0) |
| Fliff EV (mean 2.14x) | 9.6 | - | - | - | 55.2 (2.5) | - |
| Sleeper EV (mean 1.81x) | 9.6 | - | - | - | 57.5 (2.3) | - |

Pool size (all, top 5 / 10 / 15 / 20 / 30): PPH 54.8/55.6/55.7/55.5/55.3; UD 54.5/55.5/54.8/54.4/54.2; BE 58.1/56.7/55.5/55.9/55.7; BEM 57.5/55.2/54.4/53.6/52.9.

## 3. Structures by app, top 10, each leg once
Cells: all [interval] / val / 26-27.

PrizePicks (half-point, no refill)
| picks | Power | Flex |
|---|---|---|
| 2 | -7.3 [-14,-1] / -3.0 / +5.2 | -13.0 [-17,-9] / -9.8 / -5.1 |
| 3 | +3.6 [-10,18] / +13.5 / +26.8 | -5.6 [-14,3] / +0.2 / +11.6 |
| 4 | +8.0 [-16,33] / +4.5 / +28.5 | +6.6 [-9,23] / +2.7 / +25.1 |
| 5 | +55.7 [-14,128] / +9.4 / +70.4 | +35.2 [-3,74] / +10.5 / +64.4 |
| 6 | -67.7 [-100,-3] / -100 / +66.1 | -39.9 [-75,17] / -80.2 / +111.5 |

5 and 6 picks need that many different games: about 1 slip per betting day, and P01 (Flex 5) bets on only 117 of 434 days.

PrizePicks whole lines allowed (labelled alternative), all: Power 2..6 -5.2, +5.1, +9.1, +10.9, +32.2; Flex 2..6 -11.0, -5.3, +5.9, +8.9, +30.1. No interval is wholly above zero.

Underdog
| structure | all | val | 26-27 |
|---|---|---|---|
| Standard 2 | +6.0 [1,12] | +7.5 [-3,19] | +8.7 [-6,25] |
| Flex 3 | +0.8 [-5,7] | +0.3 | +5.5 |
| Flex 4 (3of4 = 1.4x) | +8.1 [-3,21] | +0.6 | +18.1 |
| Flex 4 (1.2x / 1.5x), val and 26-27 | - | -4.2 / +3.0 | +14.2 / +20.1 |
| Flex 5 | +4.4 [-13,24] | -3.3 | -2.1 |
| Flex 6 | -2.7 [-33,34] | +17.5 | -7.3 |

Betr LESS, reduced table (standard table in brackets), all / val / 26-27
| picks | Perfect | Flex |
|---|---|---|
| 2 | -11.5 / -9.8 (-2.7) / -13.3 (-6.8) | -17.5 / -16.2 (-9.0) / -18.4 (-11.8) |
| 3 | -6.5 / -4.6 (+3.9) / -9.6 (-1.5) | -11.9 / -8.8 (-3.8) / -14.6 (-9.8) |
| 4 | -10.0 / -8.8 (+0.9) / -12.7 (-3.4) | -6.6 / -4.0 (+7.1) / -8.3 (+2.3) |
| 5 | -27.7 / -16.8 / -59.5 | -16.8 / -9.5 (+4.5) / -34.6 |
| 6 | -51.0 / +10.1 / -73.6 | -26.4 / +10.7 / -39.0 |

No Betr LESS structure has an interval above zero under either table. Betr MORE (top 10) is negative pooled in every structure except Flex 5 (+1.7 [-19,23]); top 5 Perfect 3 +6.4 [-16,30].

Fliff and Sleeper (26-27 only, UNPROVEN add-on)
| picks | Fliff top 10 | Sleeper top 10 (Max) |
|---|---|---|
| 2 | +33.8 [11,57], 4.7/day | +10.0 [-5,26], 4.6/day |
| 3 | +52.3 [8,102] | +17.6 [-9,46] |
| 4 | +55.9 [-8,131] | +28.1 [-18,82] |
| 5 | +26.9 [-67,163] | -13.7 [-69,55] |
| 6 | +19.1 [-99,190] | -17.4 [-87,77] |

Fliff top 5 two-pick: +60.3 [30,93] at 1.9/day. These rest on one ranking probability, are partly in-sample (Oct-Nov), and earlier work put the honest Fliff figure near +8% (-15..+35).

Pool size, pooled ROI (top 5 / 7 / 10 / 12 / 15): UD Std 2 +5.2 / +3.3 / +6.0 / +5.1 / +4.4 (intervals above zero for 10, 12, 15 only); PPH Flex 4 +38.6 / +21.3 / +6.6 / +2.2 / +2.7 (all include zero); BE Perfect 3 +8.9 / +0.6 / -6.5 / -11.5 / -8.5.

## 4. Pre-registered portfolios (random pairing)
| id | portfolio | slips/day | profit all | ROI all | ROI val | ROI 26-27 | maxDD $ (stakes) | losing days % | longest streak | longest drought (days) |
|---|---|---|---|---|---|---|---|---|---|---|
| P01 | PrizePicks Flex 5 | 1.0 | 207 | +35.2 [-3,74] | +10.5 [-46,91] | +64 [-18,161] | 59 (12) | 67 | 9 | 39 |
| P02 | Underdog Std 2 | 4.6 | 241 | +6.0 [0.6,11.6] | +7.5 [-3,19] | +8.7 [-6,25] | 102 (51) | 53 | 10 | 154 |
| P03 | Betr Perfect 3 | 2.6 | -61 | -6.5 [-17,5] | -4.6 [-20,12] | -9.6 [-29,11] | 116 (58) | 64 | 10 | 137 |
| P04 | 3 apps, player once | 4.5 | 233 | +5.6 [-0.5,12.0] | +1.8 [-10,16] | +12.4 [-4,29] | 132 (62) | 55 | 10 | 152 |
| P05 | 3 apps, player twice | 5.8 | 357 | +6.6 [-0.3,14.2] | +4.3 [-9,19] | +8.3 [-7,24] | 164 (77) | 53 | 10 | 134 |
| P06 | legs twice | 9.0 | 446 | +5.4 [-0.7,11.6] | +1.4 [-11,15] | +12.7 [-3,29] | 227 (107) | 52 | 10 | 139 |
| P07 | legs 3x, player 3 | 13.7 | 694 | +5.5 [-0.5,11.9] | +1.8 [-11,16] | +12.4 [-3,28] | 329 (155) | 54 | 10 | 136 |
| P08 | Underdog legs twice | 8.9 | 455 | +5.9 [0.6,11.5] | +7.0 [-4,19] | +9.0 [-5,25] | 171 (86) | 48 | 9 | 148 |
| P09 | PP Flex 4 + UD Std 2, twice | 8.6 | 512 | +5.8 [-0.3,12.2] | +5.5 [-7,19] | +12.4 [-4,29] | 220 (93) | 53 | 10 | 154 |
| P10 | 4-pick Flex, 3 apps, twice | 4.3 | 143 | +3.7 [-6,14] | -4.5 [-23,16] | +17.9 [-5,41] | 198 (75) | 61 | 11 | 157 |
| P11 | + Fliff, Sleeper (unproven) | 6.6 (12.6 in 26-27) | 1126 | +13.7 [5.8,21.9] | +4.3 [-9,19] | +22.8 [8,37] | 179 (63) | 52 | 10 | 124 |
| P12 | diluted to rank 30 | 27.3 | 86 | +0.3 [-2.9,3.7] | -4.5 [-10.0,1.3] | +2.2 [-6,11] | 476 (203) | 53 | 8 | 209 |

P11's pooled figure exists because of Fliff in 26-27; before 26-27 it equals P05.

Profit by season (24-25 / 2025-26 / 26-27): P02 9/184/48; P04 43/108/81; P05 89/196/71; P07 100/347/247; P08 16/342/96; P12 -112/110/88.

Exposure, all days (legs/players/games a day; max slips on a player / legs on a game): P02 9.2/9.2/4.8, 1/3.3. P04 10.5/10.5/5.1, 1/3.5. P05 13.5/10.8/5.2, 1.5/4.4. P07 15.6/11.9/5.2, 3/10.6. P08 9.9/9.9/4.8, 2/6.5. P11 15.0/11.9/5.3, 1.6/4.7. P12 50.6/35.2/6.7, 2/17.3.

Spread over groupings (5th-95th percentile ROI, all): P02 3.3..9.1; P04 1.2..9.7; P07 3.7..7.5; P08 4.0..8.0; P12 -1.3..2.2.

Pairing methods (all / val / 26-27). Snake: P02 +5.2/+9.5/+8.9, P04 +3.7/-2.3/+16.9, P07 +7.4/+2.2/+16.5. Max-distance: P02 +6.8/+7.4/+7.4, P04 +6.5/+2.7/+11.5, P07 +6.0/+3.1/+12.6. No method wins consistently; differences are inside the noise. Some alternative-method pooled intervals just clear zero (e.g. max-distance P04 [0.2,13.0]); random was the primary method.

Labelled alternatives, pooled: Betr standard table lifts P04-P07 to +6.7..+8.1 with lower bounds 0.6..1.0 (val and 26-27 still include zero). PrizePicks whole lines: P04 +6.3 [-0.1,13.0], P07 +5.9 [-0.6,12.7].

Per app inside P07 (all / val / 26-27): PrizePicks Flex 5 +27.0/+1.2/+79.9; Underdog Std 2 +5.4/+5.8/+12.8; Betr Perfect 3 -6.7/-5.6/-7.6. None excludes zero pooled.

## 5. Exposure controls (2-3 pick family, pooled)
- Player cap across apps is what binds: cap 1 gives 4.6 slips/day, ROI +4.6, drawdown $219; cap 2 gives 9.3, +4.2, $361; cap 3 with legs 3x gives 13.9, +4.6, $482. These dollars include this family's own structures and stakes.
- Capping slips per game at 5 or 8 cuts volume and drawdown in proportion and leaves ROI unchanged within noise.
- 59% of top-10 player-days are on two or more of PrizePicks (whole list), Underdog, Betr (47% in 26-27), about 14 distinct players a day (17.6 in 26-27).

## 6. Frontier (rule fixed in code before reading: first (leg uses, player cap) reaching 0.9 x target on development days; separate from the 12 pre-registered)
Each cell: slips/day, ROI [interval], maxDD $, losing days %. Three seasons pooled, "dev-best per app" family (PP Flex 5, UD Std 2, BE Perfect 3).

| target | top 10 only | to rank 20 | to rank 30 | top 10 + Fliff/Sleeper, 26-27 only, unproven |
|---|---|---|---|---|
| 5 | 4.7, +7.0 [-0.3,15.0], 139, 55 | 5.0, +1.2 [-4.2,6.5], 238, 58 | 5.0, +1.3 [-3.7,6.4], 281, 60 | 4.9, +19.5 [5,35], 104, 53 |
| 8 | 7.8, +5.3 [-1.2,12.3], 200, 54 | 7.9, +0.9 [-3.6,5.4], 252, 56 | 8.0, +1.4 [-3.1,5.9], 304, 58 | 7.4, +18.0 [3,33], 126, 48 |
| 10 | 9.3, +6.2 [-0.7,13.6], 242, 53 | 9.8, +0.7 [-4.0,5.3], 304, 55 | 9.9, +1.3 [-3.0,5.5], 310, 56 | 9.3, +20.8 [7,35], 126, 45 |
| 12 | 11.7, +5.4 [-1.0,12.2], 288, 54 | 11.1, +0.6 [-4.0,5.1], 314, 55 | 11.8, +1.3 [-2.7,5.3], 311, 56 | 10.8, +21.2 [7,35], 131, 43 |
| 15 | 13.4*, +5.3 [-0.7,11.8], 319, 54 | 14.9, +0.9 [-3.9,5.5], 399, 57 | 14.7, +0.8 [-3.3,4.9], 398, 56 | 14.0, +19.5 [5,34], 159, 43 |
| 20 | 13.7*, +5.5 [-0.5,11.9], 329, 54 | 19.5, +0.9 [-4.0,5.5], 478, 57 | 19.9, +0.8 [-3.4,5.0], 515, 57 | 18.3, +21.3 [7,36], 189, 41 |
| 25 | 13.7* (ceiling) | 24.5, +1.0 [-3.8,5.4], 545, 57 | 24.4, +1.2 [-2.9,5.2], 518, 56 | 22.9, +19.7 [5,34], 242, 41 |
| 30 | 13.7* (ceiling) | 26.7*, +0.8 [-3.8,5.1], 558, 56 | 29.3, +0.6 [-3.5,4.8], 654, 56 | 25.7*, +19.7 [5,35], 287, 43 |

*target not reached.

Underdog only, Standard 2, pooled: top 10 gives +5.9..+6.0 with lower bound +0.55..+0.65 at 4.6, 7.9, 9.9, 11.8, 13.9 slips/day (drawdown $102 to $248); 15 and above is capped at 13.9. Rank 20: about +2.6 [-1.0,6.2] up to 28.5/day. Rank 30: about +2.3 [-0.8,5.4] up to 28.8/day.

Other families at 25-30 (pooled): 2-3 pick rank 20 -0.5..-0.4 (drawdown $894-1000), rank 30 +0.4..+0.6 ($743); 4-pick Flex rank 20/30 -1.4..-0.7.

Cost of 25-30: ROI falls from about +5.5 to about +1 or below, drawdown in dollars rises 1.6x to 3x, and daily stake roughly doubles (about $57-77 against $29 at 13.7), so expected profit per day is lower, not higher.

## 7. Kelly check (pooled top-10 hit rate, legs independent within a slip, one slip at a time)
f = full-Kelly stake as % of bankroll; low = f at hit rate minus 1.96 se. Structures not listed have negative model EV (f = 0).

| app | structure | model EV % | f % | quarter f % | low f % |
|---|---|---|---|---|---|
| PrizePicks | Power 3 / 5 / 6 | 3.2 / 6.5 / 11.0 | 0.65 / 0.34 / 0.30 | 0.16 / 0.08 / 0.08 | 0 |
| PrizePicks | Flex 4 / 5 / 6 | 3.2 / 9.3 / 13.7 | 1.10 / 2.13 / 0.93 | 0.27 / 0.53 / 0.23 | 0 |
| Underdog | Std 2 | 7.8 | 3.14 | 0.78 | 0.97 |
| Underdog | Flex 3 / 4 / 5 / 6 | 0.4 / 11.0 / 5.5 / 16.8 | 0.33 / 2.92 / 1.08 / 1.18 | 0.08 / 0.73 / 0.27 / 0.30 | 0 / 0.62 / 0 / 0.18 |
| Betr | Perfect 3 / 5 / 6, Flex 5 / 6 | 0.1 / 5.2 / 4.3 / 0.2 / 7.7 | 0.02 / 0.31 / 0.14 / 0.06 / 0.86 | 0.01 / 0.08 / 0.04 / 0.01 / 0.22 | 0 |
| Fliff (unproven) | Max 2 / 3 / 4 | 40 / 65 / 96 | 11.1 / 7.4 / 4.8 | 2.8 / 1.9 / 1.2 | 4.5 / 2.9 / 1.7 |
| Sleeper (unproven) | Max 2 / 3 / 4 | 8.8 / 13.5 / 18.4 | 3.8 / 2.7 / 1.9 | 1.0 / 0.7 / 0.5 | 0 |

Model EV differs from realised ROI (ties, voids, same-day dependence, correlation). Same-day slips share players and games, so f values must not be added up.

Bankroll so that the 95th-percentile drawdown of a 170-day season stays under 25% of it (owner's stakes; resampled days):
| portfolio | measured edge | zero edge | edge at lower 95% | chance of a losing season (measured / zero) |
|---|---|---|---|---|
| P02 | $496 | $737 | $709 | 13% / 50% |
| P04 | $668 | $914 | $939 | 21% / 52% |
| P07 | $1528 | $2239 | $2307 | 16% / 51% |
| P08 | $840 | $1299 | $1249 | 12% / 51% |
| P09 | $1114 | $1646 | $1680 | 16% / 50% |
| P11 (unproven) | $1043 | $2059 | $1536 | 4% / 51% |
| P12 | $2788 | $2889 | $3912 | 47% / 50% |

## 8. Measured, assumed, not verified
Measured: outcomes, hit rates, overlap, settlement on real results (vectorised settlement matched the reference functions on 1950 sampled slips).
Assumed: Underdog historical multipliers 1.0; published payout tables apply unchanged; every ranked line was available at the ranked number and could be entered as many times as used; no limits; Fliff/Sleeper prices as stored.
Not verified: no real app entry; line availability, limits, same-player or repeat-entry rules in the apps; live price drift; the documents X2_UDV, X2_UNPR, X2_SETTLE, X2_BADDAYS, X2_STRICT, X2_VERIFY_R2, the official app rules and the pricing/Betr certificates were not re-read for this study.
Out-of-sample caveat: earlier studies had already looked at 2025-26 and 2026-27 with these leg rankings, so validation holds only for the portfolio choice. Sleeper's strict filter has no book price after 11-21.

## 9. Files and tables
nba/research_x2_port2.py; this file; nba_research.x2_port2_legs (54,720 rows, 6.4 MB), x2_port2_out (stages dev and final; 3.2 MB), x2_port2_prereg (1 row, 16 kB). Full grids (pool sizes, leg uses 2-3, exposure grid, all frontier families) are in x2_port2_out, stage = 'final'.
