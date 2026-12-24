# X2 UNPR R1: baseline ranking on legs with no sharp price (research only, NBA)

## PRE-REGISTRATION (committed after the dev/validation run on 2024-26, BEFORE this study loaded any 2026-27 leg)
Script `nba/research_x2_unpr.py`, table `nba_research.x2_unpr_out`. Regular lines, one leg per player a day, availability-adjusted baseline,
official settlement, flat ROI at PP/Betr .5503, Underdog .5358/mult, Sleeper/Fliff 1/mult. `unps` = no sportsbook price at or before the board;
`unp` = stored p_mkt null (identical in 2024-26). `nomkt_day` = no book lists the prop type that day.
2026-27 is NOT blind: earlier studies (depth, verify, newmkt) read related cuts. Holm correction over these 10, one-sided ROI > 0.

| # | app | side | pool | N a day |
|---|---|---|---|---|
| S1 | PrizePicks | LESS | unps | 10 |
| S2 | Underdog | LESS | unps | 10 |
| S3 | Betr | LESS | unps | 10 |
| S4 | Sleeper | LESS | unps | 10 |
| S5 | Fliff | LESS | unps | 10 |
| S6 | PrizePicks | LESS | unps | 5 |
| S7 | Underdog | LESS | unps | 5 |
| S8 | Betr | LESS | unps | 5 |
| S9 | PrizePicks | LESS | nomkt_day | 10 |
| S10 | Betr | MORE | unps | 5 |

Secondary (not in Holm): same-prop, same-day priced vs unpriced; the `all` pool at the same N as the comparator.

---

# RESULTS (added after the single 2026-27 run)

## 0. Verdict
**The hypothesis is not supported.** "Baseline ranking where no sharp price disciplines the line" is not a proven positive-ROI edge in any app across seasons.
- Unpriced-only top 10 LESS: every app x season interval includes zero.
- Ranking only unpriced legs is no better than ranking all legs (2024-26: the same or worse in PP, UD and Betr).
- None of the 10 pre-registered selections passes Holm (smallest one-sided p .0167, needs .005).
- 2026-27 gains come from prop types the apps newly offered and books do not price. On props that existed earlier, unpriced-only is zero or negative.
- What does hold: the baseline ranking beats random legs of the same pool. That is ranking skill, mostly not enough to clear break-even with confidence.

## 1. Definitions
- (a) `unp`: stored `p_mkt` null. (b) `unps`: (a) or the stored price used a row later than the board (`nba_research.x2_strict_price.lost`, other stream; 0 dates missing).
- (c) market level: `never` (*) = prop-season more than 99% unpriced across the apps; `nomkt_day` = no sportsbook row for the prop type that day in the `window` snapshot (live-knowable version: none at or before the board).
- `pri` = stored priced. Books: draftkings, fanduel, betmgm, williamhill_us, betrivers, bovada, betonlineag, fanatics, pinnacle, novig, prophetx.
- Seasons: PP and UD 2024-25 to 2026-27; Betr 2025-26 and 2026-27; Sleeper and Fliff 2026-27 only. 2026-27 is to the latest settled date at run time.
- Cells below: ROI % [95% day-clustered]. r = random-leg control ROI from the same pool.

## 2. Share unpriced, LESS legs (stored / strict, %)
| app | 2024-25 | 2025-26 | 2026-27 | never-priced prop types, % of all 26-27 legs |
|---|---|---|---|---|
| PrizePicks | 32 / 32 | 30 / 30 | 55 / 76 | 39 |
| Underdog | 6.4 / 6.4 | 5.0 / 5.0 | 53 / 61 | 34 |
| Betr | - | 12.5 / 12.5 | 49 / 49 | 45 |
| Sleeper | - | - | 27 / 61 | 18 |
| Fliff | - | - | 11.5 / 11.5 | 0 |

Per prop, `unp/unps/nomkt_day` % (both sides, props with 100+ legs, * = never-priced):
- PP 24-25: points 27/27/0; pts_reb 32/32/0; pra 29/29/0; pts_ast 25/25/0; reb_ast 46/46/0; rebounds 47/47/0; assists 44/44/0; threes 0/0/0; stocks 30/30/0; turnovers 32/32/0; steals 25/25/0; blocks 2/2/0
- PP 25-26: points 16/16/0; pra 12/12/0; pts_reb 18/18/0; pts_ast 16/16/0; rebounds 54/54/0; reb_ast 45/45/0; assists 47/47/0; turnovers 100/100/98*; stocks 86/86/15; threes 7/7/0; steals 82/82/0; blocks 20/20/0
- PP 26-27: points 14/53/0; pra 23/59/0; pts_reb 7/50/0; pts_ast 7/51/0; reb_ast 42/69/0; rebounds 50/73/0; assists 42/68/0; threes 17/55/0; stocks 92/95/0; steals 87/93/0; blocks 78/90/0; fantasy, fga, fgm, fta, ftm, 2pa, 2pm, 3pa, oreb, dreb, turnovers, fouls 100/100/100*
- UD 24-25: points 3, pra 5, pts_ast 8, pts_reb 7, reb_ast 11, rebounds 5, assists 5, threes 3, turnovers 33, stocks 22, steals 6, blocks 2 (both definitions; nomkt 0)
- UD 25-26: points 3, pra 3, pts_reb 1, pts_ast 1, rebounds 4, reb_ast 6, assists 5, threes 4, turnovers 99*, stocks 74 (nomkt 18), steals 30, blocks 14
- UD 26-27: points 14/31; pra 43/54; pts_reb 6/22; pts_ast 7/22; reb_ast 28/35; rebounds 21/39; assists 11/29; threes 33/59; stocks 80/87; steals 93/96; fantasy, pts_q1, reb_q1, pts_h1, 1h pra 100/100/100*
- Betr 25-26: points 1, pts_ast 5, pts_reb 2, pra 1, rebounds 27, reb_ast 17, assists 28, stocks 89 (nomkt 25), threes 10, steals 80, blocks 17, turnovers 100*
- Betr 26-27: points 2, pts_reb 2, pra 4, pts_ast 5, rebounds 15, reb_ast 4, threes 6, assists 14, steals 41, stocks 69, blocks 41; pra_h1, pts_h1, pts_q1, reb_q1, 3pa, 2pa, 2pm, fgm, fta, ftm, fga, fouls, fantasy, turnovers 100*
- Sleeper 26-27: points 2/46, rebounds 2/46, pts_reb 2/47, threes 3/47, pra 4/49, pts_ast 6/50, assists 3/47, reb_ast 6/50, steals 51/75, stocks 87/93, blocks 50/74; fantasy, pts_q1, reb_q1, ast_q1 100*
- Fliff 26-27: main props 2-6; steals 52, blocks 52, stocks 88

### Why a leg is unpriced (% of strict-unpriced legs)
| app, season | prop never offered | alt line (books price another line) | player priced on other props only | one-sided / unusable | player on no book | no rows that day | price only after board |
|---|---|---|---|---|---|---|---|
| PP 24-25 | 0 | 91.7 | 6.1 | 2.1 | | | 0 |
| PP 25-26 | 8.4 | 65.5 | 17.8 | 5.0 | 2.1 | 1.2 | 0 |
| PP 26-27 | 54.1 | 10.9 | 6.6 | 1.3 | 1.8 | | 25.4 |
| UD 24-25 | 0 | 43.5 | 32.9 | 15.4 | 8.2 | | 0 |
| UD 25-26 | 33.8 | 5.2 | 29.0 | 11.9 | 17.4 | 2.7 | 0 |
| UD 26-27 | 54.1 | 1.5 | 20.3 | 2.7 | 7.2 | | 14.2 |
| Betr 25-26 | 11.9 | 35.4 | 38.5 | 5.3 | 2.1 | 6.8 | 0 |
| Betr 26-27 | 92.8 | 3.2 | 2.5 | | | | 0 |
| Sleeper 26-27 | 29.8 | | 10.1 | 3.7 | | | 55.1 |
| Fliff 26-27 | 0 | 6.0 | 67.3 | 24.8 | 1.9 | | 0 |

"Player too minor" (on no book) is a small cause, except Underdog (7-17%).

## 3. Top N by baseline, LESS, per app (all props)

### PrizePicks
| N | pool | 2024-25 | 2025-26 | 2026-27 | all |
|---|---|---|---|---|---|
| 3 | unps | 1.1 [-6.3,8.4] r-4.2 | 1.5 [-6.6,9.8] r-5.8 | 7.9 [-5.8,21.1] r-7.2 | 2.1 [-3.0,7.1] r-5.3 |
| 3 | priced | -7.7 [-14.2,-0.9] | 3.8 [-3.8,11.3] | -2.9 [-14.9,9.5] | -2.1 [-6.7,2.5] |
| 3 | all | -2.5 [-9.8,4.9] | 5.5 [-1.9,13.3] | 11.5 [-1.8,24.9] | 2.7 [-2.3,7.4] |
| 5 | unps | 1.9 [-3.8,7.7] | 1.6 [-4.3,7.8] | 9.4 [-1.4,21.1] | 2.7 [-1.2,6.5] |
| 5 | priced | -6.8 [-11.9,-1.6] | 1.1 [-4.5,6.8] | 0.9 [-9.1,11.2] | -2.4 [-6.1,1.2] |
| 5 | all | 0.5 [-4.6,5.6] | 3.8 [-2.5,9.6] | 6.6 [-4.4,18.1] | 2.7 [-0.9,6.3] |
| 10 | unps | -0.5 [-4.7,3.7] r-4.3 | 1.1 [-2.9,5.3] r-5.8 | 5.9 [-1.6,12.8] r-7.2 | 1.0 [-1.7,3.6] r-5.3 |
| 10 | priced | -2.8 [-6.6,1.2] | 0.4 [-3.6,4.5] | -2.6 [-9.8,4.3] | -1.4 [-4.0,1.3] |
| 10 | all | 0.8 [-3.4,5.0] | 3.0 [-1.2,7.4] | 8.8 [0.7,16.6] | 2.7 [-0.2,5.4] |
| 15 | unps | -0.1 [-3.4,3.2] | -0.9 [-4.0,2.2] | 4.5 [-1.2,9.9] | 0.1 [-1.9,2.3] |
| 15 | priced | -2.1 [-5.2,0.9] | -0.4 [-3.8,3.0] | -3.9 [-10.0,2.2] | -1.6 [-3.7,0.5] |
| 15 | all | 0.5 [-2.7,3.7] | 2.7 [-0.7,6.0] | 5.5 [-0.6,11.1] | 2.1 [-0.1,4.2] |
| 20 | unps | -0.7 [-3.6,2.3] | -0.7 [-3.6,2.0] | 4.7 [-0.3,9.3] | 0.0 [-1.8,1.9] |
| 20 | priced | -2.4 [-4.9,0.2] | -1.3 [-4.2,1.7] | -1.1 [-6.3,4.3] | -1.7 [-3.5,0.1] |
| 20 | all | 0.5 [-2.1,3.3] | 2.0 [-0.9,4.7] | 4.9 [0.1,9.4] | 1.7 [0.0,3.5] |

### Underdog
| N | pool | 2024-25 | 2025-26 | 2026-27 | all |
|---|---|---|---|---|---|
| 3 | unps | 6.2 [-1.1,13.8] r-1.1 | 6.2 [-1.0,13.0] r-0.6 | -11.4 [-22.8,-0.1] r-3.2 | 3.9 [-0.9,9.0] r-1.2 |
| 3 | priced | -0.6 [-7.4,6.1] | 4.7 [-3.0,12.6] | -1.8 [-15.3,11.1] | 1.6 [-3.1,6.3] |
| 3 | all | -0.6 [-7.6,6.5] | 7.0 [-0.7,14.9] | -7.8 [-21.2,5.5] | 1.9 [-3.1,6.5] |
| 5 | unps | 1.6 [-4.0,7.6] | 2.9 [-2.9,8.4] | -6.7 [-16.1,3.0] | 1.0 [-2.8,4.8] |
| 5 | priced | -1.1 [-6.6,4.4] | 4.3 [-1.6,10.1] | -2.6 [-13.8,8.8] | 1.1 [-2.7,4.8] |
| 5 | all | -0.8 [-6.4,4.8] | 5.5 [0.0,11.0] | -3.3 [-12.9,6.3] | 1.7 [-2.0,5.3] |
| 10 | unps | 2.1 [-2.4,6.9] r-2.2 | 2.9 [-1.5,7.5] r0.2 | 2.0 [-5.8,9.9] r-4.2 | 2.4 [-0.4,5.6] r-1.5 |
| 10 | priced | 0.6 [-3.1,4.3] | 4.1 [0.0,8.1] | 0.0 [-8.9,8.9] | 2.1 [-0.4,4.8] |
| 10 | all | 2.0 [-2.0,5.8] | 4.9 [1.0,8.7] | 5.1 [-2.8,12.8] | 3.6 [1.0,6.2] |
| 15 | unps | 0.8 [-3.5,5.2] | 0.6 [-3.5,4.9] | 0.5 [-5.5,6.1] | 0.7 [-1.9,3.4] |
| 15 | priced | -0.5 [-3.8,2.9] | 1.1 [-2.0,4.4] | 1.4 [-6.3,8.9] | 0.4 [-1.7,2.5] |
| 15 | all | 1.2 [-2.0,4.4] | 3.1 [0.1,6.2] | 3.0 [-3.7,9.5] | 2.2 [0.2,4.3] |
| 20 | unps | 1.0 [-3.5,5.5] | 0.3 [-3.8,4.4] | 0.3 [-5.5,5.9] | 0.6 [-2.0,3.3] |
| 20 | priced | -0.3 [-3.1,2.6] | 1.1 [-1.7,4.1] | 1.0 [-5.3,7.3] | 0.5 [-1.4,2.4] |
| 20 | all | 0.4 [-2.4,3.1] | 2.1 [-0.7,4.9] | 3.0 [-3.3,8.8] | 1.4 [-0.5,3.3] |

(Underdog's unpriced pool in 2024-26 often holds fewer than N legs a day.)

### Betr
| N | pool | 2025-26 | 2026-27 | all |
|---|---|---|---|---|
| 3 | unps | 7.4 [-0.6,15.3] | 7.0 [-6.0,19.5] | 7.3 [0.4,13.8] r-4.7 |
| 3 | priced | -0.2 [-8.6,7.8] | 3.8 [-10.9,18.4] | 0.8 [-6.5,8.3] |
| 3 | all | 1.0 [-7.0,9.0] | -0.9 [-14.4,12.5] | 0.6 [-5.9,7.4] |
| 5 | unps | 5.3 [-0.8,11.4] r-4.4 | 6.7 [-3.7,17.0] r-5.3 | 5.6 [0.3,10.7] r-4.6 |
| 5 | priced | 2.6 [-3.8,8.4] | -1.7 [-13.0,9.4] | 1.6 [-3.9,7.3] |
| 5 | all | 4.9 [-1.1,10.5] | 8.1 [-3.5,18.6] | 5.6 [0.6,10.5] |
| 10 | unps | 1.6 [-2.7,5.7] r-4.3 | 3.7 [-3.6,10.6] r-5.3 | 2.1 [-1.6,5.6] r-4.5 |
| 10 | priced | 0.4 [-4.1,4.7] | -2.1 [-10.0,6.5] | -0.2 [-4.0,3.8] |
| 10 | all | 3.4 [-0.8,7.3] | 1.6 [-6.0,8.9] | 3.0 [-0.6,6.6] |
| 15 | unps | -0.3 [-4.1,3.4] | 1.0 [-5.4,7.9] | 0.0 [-3.2,3.3] |
| 15 | all | 1.5 [-2.1,4.9] | -1.2 [-7.6,4.9] | 0.8 [-2.2,3.8] |
| 20 | unps | -0.8 [-4.0,2.6] | 0.3 [-4.5,5.1] | -0.5 [-3.1,2.3] |
| 20 | priced | 2.0 [-0.9,5.0] | -3.2 [-8.3,1.9] | 0.8 [-2.0,3.4] |
| 20 | all | 2.2 [-0.7,4.9] | -0.7 [-5.5,4.3] | 1.5 [-1.0,4.0] |

### Sleeper and Fliff (2026-27 only)
| app, N | unps | priced | all | random (unps pool) |
|---|---|---|---|---|
| Sleeper 3 | 1.8 [-7.7,12.5] | 0.9 [-9.5,11.7] | -1.7 [-12.0,9.0] | -8.9 |
| Sleeper 5 | -0.3 [-8.3,8.0] | -0.7 [-9.8,7.9] | -3.2 [-10.9,4.3] | -8.9 |
| Sleeper 10 | 3.2 [-3.2,9.7] | -2.8 [-8.7,3.0] | -2.6 [-8.5,3.0] | -8.9 |
| Sleeper 15 | -1.2 [-6.3,3.7] | -3.4 [-8.4,1.5] | -5.1 [-10.5,0.0] | -8.9 |
| Sleeper 20 | -0.6 [-4.7,3.5] | -6.3 [-10.5,-2.3] | -4.4 [-8.8,-0.4] | -8.9 |
| Fliff 3 | 5.9 [-4.6,15.3] | 0.0 [-10.6,11.3] | -1.4 [-10.6,8.4] | -3.3 |
| Fliff 5 | 3.5 [-5.8,11.9] | -3.7 [-12.5,5.7] | -4.5 [-12.3,4.0] | -3.3 |
| Fliff 10 | 2.5 [-4.4,9.0] | -0.9 [-7.1,5.4] | -3.4 [-9.7,2.9] | -3.2 |
| Fliff 15 | -0.5 [-7.4,6.2] | 0.3 [-4.9,5.6] | 1.6 [-3.8,6.8] | -3.3 |
| Fliff 20 | 0.8 [-5.0,6.5] | -3.4 [-7.6,0.6] | -1.5 [-6.0,2.7] | -3.4 |

Dev / validation (2024-25 to 2026-01-31 / rest of 2025-26), unps top 10: PP +0.1 / +0.8; UD +3.9 [0.3,7.6] / -1.8 [-8.9,5.3]; Betr +2.0 / +1.3.

### MORE side (unps, 2026-27 | all)
PP N=5 11.4 [1.4,21.1] | 3.0; N=10 5.7 | -1.2; N=20 1.8 | -5.0 [-6.8,-3.0]. UD N=10 -1.2 | -8.0 [-11.2,-5.0]. Betr N=5 8.3 | 2.8; N=10 4.3 | -2.8. Sleeper N=10 -5.4. Fliff N=10 -8.7 [-14.5,-2.9]. The Over side of unpriced legs lost in 2024-26.

### Like for like (only props with 100+ legs in every season of that app), LESS
| app, N | unps 26-27 | all pool 26-27 | unps all seasons | all pool all seasons |
|---|---|---|---|---|
| PP 10 | -0.1 [-6.5,6.5] | -2.3 | 0.3 [-2.2,2.8] | 1.3 |
| PP 20 | -0.7 | -1.2 | -0.7 | 0.9 |
| UD 10 | -2.1 [-10.2,5.2] | -4.5 | 0.0 [-3.3,3.5] | 1.6 |
| UD 20 | -1.4 | 1.4 | -0.4 | 0.6 |
| Betr 10 | -12.1 [-20.4,-3.7] | -2.8 | -1.7 [-5.7,2.2] | 1.5 |
| Betr 20 | -13.5 [-20.0,-7.0] | -4.0 | -3.8 [-6.9,-0.6] | 0.9 |

Props in every season: PP 12 (points, rebounds, assists, 4 combos, threes, steals, blocks, stocks, turnovers); UD 10 in 2026-27 (not blocks, turnovers); Betr the same 12. New in 2026-27: PP shot-volume, oreb/dreb, fouls, fantasy; UD fantasy and first-quarter/half; Betr shot-volume, fouls, fantasy, period.

## 4. Splits inside unps top 10 LESS, all seasons (exploratory, many cuts, no correction)
| split | PrizePicks | Underdog | Betr |
|---|---|---|---|
| steals/blocks/stocks | 12.7 [-1.8,27.3] | 12.3 [2.6,22.3] | 8.5 [-2.3,18.8] |
| rebounds | 6.2 [-0.6,13.2] | 15.8 [0.6,32.6] (n116) | 3.4 |
| turnovers/fouls | 7.5 | 2.3 | 0.4 |
| shot volume | 9.8 [-1.6,21.4] | - | 7.6 |
| assists | 2.0 | -0.9 | -1.8 |
| points | -4.9 | -0.1 | - |
| combos | -2.8 [-6.8,1.1] | -0.8 | -5.2 |
| whole / half line | 0.1 / 3.8 | -4.4 / 3.6 [0.4,7.0] | 2.5 / 1.7 |
| expected min under 20 / 20-28 / 28-32 / 32+ | -0.8 / 3.1 / -2.9 / 2.8 | 0.6 / 3.1 / 3.2 / 2.6 | 0.8 / -2.6 / -3.8 / 13.0 [6.6,19.6] |
| same minutes tiers, all pool | 1.7 / 5.4 / -1.6 / 3.4 | 1.1 / 1.7 / 4.6 / 7.7 | 6.3 / -3.0 / -2.0 / 14.2 |
| why: never offered | 7.8 [0.1,15.4] | 1.4 | 2.8 |
| why: alt line | -0.3 | -3.1 | 2.7 |
| why: other props only | 0.7 | 9.1 [3.5,15.0] | 1.1 |
| why: one-sided | -5.8 | -0.9 | -10.2 |

Sleeper (26-27): combos 18.7 (n50), stl/blk 7.4, period 1.5, fantasy -5.6; never-offered -0.3; price-after-board 4.5.

## 5. Missing price or prop type?
Same prop, same day, top 3 unpriced vs top 3 priced (stored flag), diff = unpriced - priced, ROI points:
| app | 2026-27 | all seasons |
|---|---|---|
| PP | -1.2 [-10.1,7.5] | 1.1 [-1.7,3.9] |
| UD | -7.7 [-18.0,2.9] | 0.2 [-4.9,5.2] |
| Betr | -11.1 [-25.0,2.4] | -3.4 [-8.6,2.0] |
| Sleeper | -3.1 [-11.2,5.6] | same |
| Fliff | -1.2 [-10.2,8.8] | same |

Same days, mixed props, top 10 each: PP unp 4.0 (26-27), 1.8 [-1.2,5.0] (all); UD 2.4, 2.8 [-2.1,7.7]; Betr -9.8, -0.8; Sleeper 1.5; Fliff -0.5. None significant.
Per prop, all seasons (PP): assists +6.0, rebounds +4.3, stocks +5.6, points -0.2, combos -0.6 to +4.2, blocks -4.8, steals -3.5, turnovers -15.0, threes -19.4 (p .04, the only nominal p below .05, against unpriced).

Always-unpriced prop types vs the same players' priced props, top 10 (diff):
| app | 2026-27 | all seasons |
|---|---|---|
| PP | **14.2 [6.9,22.1]** (9.7 vs -4.5) | 3.6 [-1.2,8.5] |
| UD | 3.2 [-7.5,13.8] | 0.8 [-7.2,8.3] |
| Betr | 6.8 [-1.9,15.8] | 0.6 [-5.5,6.8] |
| Sleeper | 6.6 [-2.4,15.8] | same |

Reading: within a prop type, lacking a price adds nothing measurable. PrizePicks' new never-priced prop types did beat the same players' priced props in 2026-27; that is a property of those new markets in one season (in 2025-26 the only such market, turnovers, showed 0.1).

## 6. Price that appears after our board
2024-26 (closing snapshot; after the board, so diagnostic only):
- A later main line existed for 89% (PP 24-25), 67% (PP 25-26), 46% / 17% (UD), 48% (Betr) of unpriced LESS legs; an exact-line close for only 1-11%.
- Mean favourable gap about zero; share favourable by more than 0.25: PP 50/48%, UD 47/32%, Betr 46%. Correlation of baseline score with the gap: PP .11/.15, UD .11/.07, Betr .24, so the ranking only partly rediscovers it (top 20 is about 9 points richer in favourable gaps than the pool).
- Unpriced top 10 split by the later gap: not favourable PP -5.9 / -10.1, UD -6.7 / -5.3, Betr -11.1 (intervals mostly below zero); favourable (stale line) PP 0.3 / 4.9 [0.5,8.7], UD 3.1 / 8.6, Betr 2.2. So much of what the ranking earns on unpriced legs depends on the app line being behind the books.

2026-27 legs priced only after the board (all legs, LESS): later P(under) below .50 vs .50-.55 vs .55+: PP 49.4 / 52.0 / 61.9 (n 21) % hit; Sleeper 47.3 / 52.7 / 60.5; UD 52.0 / 53.2 / -. The later price does predict these legs. ROI is still negative in every large bucket.

Window gap = app line minus book main consensus line, unpriced LESS legs, not ranked (post-hoc SQL, names normalised approximately). Hit % / ROI %:
| app, season | line 1+ above books | 0.5 above | same | below | no book line |
|---|---|---|---|---|---|
| PP 24-25 | 58.5 / 6.3 (n236) | 52.5 / -4.7 | 50.6 / -8.0 | 50.6 / -8.0 | 52.3 / -4.9 |
| PP 25-26 | 57.4 / 4.3 (291) | 53.2 / -3.3 | 52.2 / -5.2 | 49.5 / -10.1 | 52.2 / -5.2 |
| PP 26-27 | 62.3 / 13.2 (61) | 53.6 / -2.6 | 55.4 / 0.7 | 50.3 / -8.7 | 51.5 / -6.4 |
| UD 24-25 | 57.3 / 6.9 (131) | 52.3 / -2.5 | 46.1 / -14.0 | 49.1 / -8.3 | 53.0 / -1.1 |
| UD 25-26 | 59.0 / 10.1 (61) | - | 52.9 / -1.2 | 59.8 / 11.7 (122) | 53.3 / -0.5 |
| Betr 26-27 | 57.1 / 3.8 (77) | 54.0 / -2.0 | 50.0 / -9.1 | 45.0 / -18.2 | 51.7 / -6.1 |

The 2026-27 rows do not filter book rows by timestamp, so some may be after the board.

## 7. Pre-registered selections, 2026-27 (one read)
| # | selection | legs | hit % | ROI % [95%] | one-sided p | random r (p vs r) | all seasons ROI (legs, p) |
|---|---|---|---|---|---|---|---|
| S1 | PP LESS unps 10 | 539 | 58.3 | 5.9 [-1.6,12.8] | .053 | -7.2 (.0001) | 1.0 (4291, .23) |
| S2 | UD LESS unps 10 | 529 | 54.6 | 2.0 [-5.8,9.9] | .31 | -4.2 (.051) | 2.4 (3343, .056) |
| S3 | Betr LESS unps 10 | 487 | 57.1 | 3.7 [-3.6,10.6] | .15 | -5.3 (.009) | 2.1 (2015, .13) |
| S4 | Sleeper LESS unps 10 | 585 | 66.8 | 3.2 [-3.2,9.7] | .15 | -8.9 (.0001) | 26-27 only |
| S5 | Fliff LESS unps 10 | 515 | 66.2 | 2.5 [-4.4,9.0] | .23 | -3.2 (.023) | 26-27 only |
| S6 | PP LESS unps 5 | 269 | 60.2 | 9.4 [-1.4,21.1] | .049 | -7.2 (.0015) | 2.7 (2133, .08) |
| S7 | UD LESS unps 5 | 266 | 50.0 | -6.7 [-16.1,3.0] | .91 | -3.6 | 1.0 (1971) |
| S8 | Betr LESS unps 5 | 235 | 58.7 | 6.7 [-3.7,17.0] | .10 | -5.3 (.010) | 5.6 (1022, .017) |
| S9 | PP LESS nomkt_day 10 | 538 | 60.2 | 9.4 [1.0,18.6] | .017 | -6.7 | 1.5 (2169, .24) |
| S10 | Betr MORE unps 5 | 235 | 59.6 | 8.3 [-3.5,19.9] | .079 | -15.2 | 2.8 (1009) |

Holm over 10: the smallest p (.017) exceeds .005, so **none passes**. Nine of ten point estimates are positive, but the selections overlap heavily and are not independent evidence. The list was chosen quickly from the dev table and the depth study; it follows the hypothesis more than a ranking of dev results. S9's pool is essentially empty in 2024-25.

## 8. Volume and overlap (2026-27, unps top 10 LESS; nothing survived, shown for exposure planning)
| app | legs/day | players/day | games/day | share of legs from 10 most-used players |
|---|---|---|---|---|
| PrizePicks | 10.0 | 10.0 | 5.0 | 18% |
| Underdog | 9.9 | 9.9 | 5.3 | 19% |
| Betr | 10.0 | 10.0 | 5.0 | 21% |
| Sleeper | 10.0 | 10.0 | 5.1 | 20% |
| Fliff | 9.9 | 9.9 | 4.8 | 14% |

All five together: 47.7 legs a day but 28.0 distinct players and 41.8 distinct player-props; 44% of players appear on 2+ apps. Pairwise shared share: player 15-54% (PP-Betr highest), same player-prop-line 0-20% (Sleeper-Fliff highest). A cap must be per player across apps, not per app. 2025-26 top 10 filled: unps PP 10.0, UD 7.4, Betr 9.6; nomkt_day PP 8.1, UD 4.4, Betr 4.3.

## 9. Reproducible live?
Only with the strict definition: decide "unpriced" from book rows stamped at or before the board snapshot. In 2026-27 the stored flag and the strict flag differ a lot (PP 55% vs 76%). `nomkt_day` is live-knowable, but here it was computed from the whole `window` snapshot, so a live at-or-before-board version can include slightly more legs. The close-gap results are not usable live.

## 10. Proposed frozen rules for the forward tracker (paper only; registry NOT edited)
Common: `research_x2_legs_build` window board; regular lines, playable, not alt, player id resolved; score = availability-adjusted baseline probability of the side (`p_adj` as `research_x2_final.build`); ties by name key, prop, line; one leg per player a day; no outcome used to select; did-not-play or push = void, not replaced. Sportsbook rows count only if stamped at or before the leg's board snapshot.
| proposed id | definition | BE | why track |
|---|---|---|---|
| X2UNPR-P1 | PrizePicks Under; only prop types with no row at any of the 11 books for any player that day at or before the board; top 10 | .5503 | best 2026-27 result, not Holm-significant, new markets only |
| X2UNPR-B5 | Betr Under; only legs with no de-vigged two-way price at the exact line at or before the board; top 5 | .5503 | all-season 5.6 [0.3,10.7]; but the all-pool top 5 is also 5.6 |
| X2UNPR-C10 | control: same ranking, all legs, PP and Underdog Under, top 10 each | .5503; .5358/mult | the comparator the unpriced rules must beat (PP one overlaps R13) |
| X2UNPR-G (log field only) | app line minus book main consensus line at board time; flag if 1 or more (LESS) | - | positive on unselected legs, about 1-2% of legs |

Judge P1 and B5 by their difference from C10 on the same days, not by ROI alone. R23-R24 in the registry already follow related unpriced pools.

## 11. Measured, assumed, not verified
Measured: everything in sections 2-8 from `x2_legs`, `x2_settle_legs`, `x2_strict_price`, book snapshots.
Assumed: flat per-leg break-evens (PP/Betr 6^(-1/3), Underdog 6.5^(-1/3)/mult, Sleeper/Fliff 1/mult); backfilled multipliers as stored; per-leg ROI is not slip ROI.
Deviations: after the pre-registered run, one extra SQL read 2026-27 unpriced outcomes by window gap (section 6, exploratory). 2026-27 is not blind.
Not verified: live capture timing of boards vs books; Sleeper fantasy scoring; multiplier accuracy on backfilled legs; the strict table's own construction; X2_DIST_R1, X2_SETTLE_R1, X2_BADDAYS_R1 and X2_RERUN_R1 were not read; correlation between legs of one game in slips.

## 12. Files
`nba/research_x2_unpr.py` (about 27 KB; env STAGE=dev|final); this file; `nba_research.x2_unpr_out` (13,990 rows, 5.8 MB; columns stage, section, data).
