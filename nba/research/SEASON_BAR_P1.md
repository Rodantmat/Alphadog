# SEASON BAR P1 - first passing sets (2026-12-23, preliminary)

Bar: 26/27 raw ROI > 30% from opening (10-20) to Nov 8 AND > 45% from Nov 9 (through 12-21). 25/26 is a plus.
Script: nba/research_x_rerun_season.py. Rows: nba_research.x_rerun_bands (phase like 'season_bar%'), counts: nba_research.x_rerun_season_counts.
Status: search generations 1-3 finished; the 25/26 replay is still running.

## 1. Placebo count first

Placebo = outcomes shuffled, same search. Two nulls, 5 shuffles each (mean shown):
- strict: within day, app, line type, side, prop and multiplier bucket. THIS IS THE VALID NULL.
- loose (day, app, line type): invalid where prices differ by leg (it gives a long shot the same hit rate as a short one, so fake profit explodes). Shown because it was requested.

| App | Variants evaluated | Real passes | Strict placebo | Loose placebo | Real / strict |
|---|---|---|---|---|---|
| PrizePicks | 1.25M | 3,905 | 2,990 | 19,843 (invalid) | 1.3x |
| Underdog | 0.60M | 8,035 | 708 | 14,881 (invalid) | 11x |
| Sleeper | 2.52M | 3,506 | 1,970 | 57,629 (invalid) | 1.8x |
| Fliff | 1.29M | 4,562 | 2,569 | 38,184 (invalid) | 1.8x |
| Betr (derived) | 1.20M | 5,593 | 1,412 | 945 | 4.0x |

"Passes" are distinct result sets. Many are near-copies of each other, so the number of independent ideas is far smaller.

## 2. Out-of-sample check (read before using any table below)

Generation 1 only: strategies chosen on opening..Nov 30 (A > 30%, Nov 9-30 > 45%), then measured on Dec 1-21, which played no part in the choice.

| App | Chosen | Still positive in Dec | Pooled Dec ROI | Strict placebo: positive / ROI |
|---|---|---|---|---|
| PrizePicks | 298 | 35.9% | +1.5% | 24.2% / -23.3% |
| Underdog | 584 | 46.4% | -2.7% | 25.1% / -21.7% |
| Sleeper | 542 | 24.2% | -25.3% | 21.7% / -33.1% |
| Fliff | 666 | 26.9% | -27.1% | 28.2% / -24.3% |
| Betr (derived) | 734 | 39.1% | -2.6% | 26.1% / -21.8% |

Reading: PrizePicks, Underdog and Betr selections beat luck out of sample but land near break-even, far below 45%. Sleeper and Fliff are not distinguishable from luck. The very high ROI figures below are selection from millions of tries and should not be expected going forward.

## 3. First passing sets (generation 1; both Nov 9+ halves positive and still positive without the best 3 days)

ROI in percent. A = opening..Nov 8, B = Nov 9+, B1 = Nov 9-30, B2 = Dec 1-21, x3 = season ROI without best 3 days. nb = neighbouring settings that also pass. 25/26 not yet measured.

### PrizePicks (regular lines; payouts confirmed)
| Structure | Selection | Slips/day | Slips A/B | A | B | B1 | B2 | x3 | Losing days % | Max DD (u) | nb |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 5 Power | Under steals, rank lowest multiplier, ranks 1-15, different games, cap 4 | 2.9 | 37/60 | 170 | 205 | 233 | 139 | 63 | 73 | 17 | 13/13 |
| 5 Flex | same selection | 2.9 | 37/60 | 84 | 106 | 106 | 103 | 33 | 67 | 9 | 12/13 |
| 6 Power | Under, baseline HP >= .57, ranks 1-30, cap 4 | 3 | 57/105 | 264 | 132 | 198 | 33 | 23 | 78 | 51 | 14/14 |
| 5 Power | both sides, trailing-10 >= .8, rank lowest multiplier, ranks 1-15 | 1 | 19/35 | 111 | 143 | 186 | 79 | 28 | 81 | 13 | 12/13 |

### Underdog (Flex only above 2 picks; payouts confirmed; flagged lines removed)
| Structure | Selection | Slips/day | Slips A/B | A | B | B1 | B2 | x3 | Losing days % | Max DD (u) | nb |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 Flex | Under standard, ranks 1-200, different games, cap 3 | 3 | 39/78 | 259 | 249 | 310 | 166 | 115 | 51 | 15 | 10/10 |
| 6 Flex | standard, rank final score, ranks 1-15, different games | 9.2 | 122/210 | 190 | 246 | 455 | 41 | 116 | 47 | 28 | 12/12 |
| 5 Flex | standard+higher, rank final hit rate, ranks 1-70, different games | 3 | 39/75 | 139 | 136 | 139 | 130 | 75 | 55 | 12 | 11/12 |
| 6 Flex | Under standard+higher, rank edge, rested >= 2 days, ranks 1-12 | 5.9 | 114/188 | 80 | 163 | 209 | 73 | 36 | 63 | 39 | 14/14 |
| 5 Flex | Under standard+higher, rank trailing-10, ranks 1-20 | 1 | 19/35 | 109 | 89 | 131 | 26 | 45 | 52 | 6 | 13/13 |

### Sleeper (payout model mapped from entries = proxy; published table also priced)
| Structure | Selection | Slips/day | Slips A/B | A | B | B1 | B2 | x3 | Losing days % | Max DD (u) | nb |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 Max | Under stocks, rank (hit rate + trailing-20)/2, cap 3 | 1 | 19/31 | 254 | 152 | 213 | 78 | 19 | 82 | 11 | 9/10 |
| 6 Flex | same selection | 1 | 19/31 | 178 | 124 | 171 | 66 | 25 | 68 | 6 | 7/10 |
| 5 Max | both sides, rank ROI floor, minutes rising, ranks 1-30 | 3 | 55/114 | 232 | 97 | 110 | 81 | 26 | 74 | 48 | 10/15 |

### Fliff (Power = product of multipliers; Flex is a PrizePicks-table proxy)
| Structure | Selection | Slips/day | Slips A/B | A | B | B1 | B2 | x3 | Losing days % | Max DD (u) | nb |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 Power | stocks, rank P2 baseline, ranks 1-45, cap 3 | 1 | 19/31 | 169 | 299 | 373 | 208 | 66 | 82 | 14 | 10/11 |
| 5 Power | Under stocks, rank (hit rate + trailing-20)/2 | 1 | 19/32 | 188 | 125 | 133 | 114 | 45 | 76 | 11 | 10/13 |
| 5 Power | Under points+assists, rank certified score, minutes >= 30 and underdog team | 1 | 17/34 | 124 | 136 | 106 | 178 | 27 | 84 | 17 | 9/15 |

### Betr (derived from PrizePicks regular legs; no own board)
| Structure | Selection | Slips/day | Slips A/B | A | B | B1 | B2 | x3 | Losing days % | Max DD (u) | nb |
|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 Dynamic | Under, trailing-20 >= .6, rank edge, ranks 1-45, different games | 6 | 78/144 | 97 | 112 | 164 | 24 | 33 | 54 | 32 | 12/13 |
| 6 Perfect | same selection | 10 | 130/240 | 94 | 143 | 203 | 44 | 33 | 62 | 60 | 11/13 |
| 6 Perfect | defense props, rank final ROI, ranks 1-30, different games | 14.6 | 183/356 | 106 | 104 | 79 | 145 | 10 | 68 | 104 | 11/11 |

## 4. Caveats
- Hit probability and board ROI histories for 10-20..12-16 were built on 12-16/17 (backfill). Top-ranked legs do not beat their stated probability, so there is no sign of outcome leakage, but it is not a live record.
- Out/Doubtful players removed as of the P3 anchor; voids reduce the slip as the app does.
- Same-team pairs on Underdog and Sleeper priced at 0.90 (approximation).
- A large share of the profit in the 5-6 leg sets comes from few full hits (see losing-day share and x3).
