# X2 SETTLE R1: official-rules settlement layer (2026-12-24)

Code: `nba/research_x2_settle.py`. Rules: `X2_APP_RULES_OFFICIAL.md`. Tables: `nba_research.x2_settle_legs`, `x2_settle_out`, `x2_settle_lines`. `x2_legs` was only read. All ROI is per unit staked, in percent; [a, b] = day-clustered bootstrap 95%.

## 1. What moves and what does not

| Number | Effect of official settlement |
|---|---|
| Every LESS number (flat and all frozen LESS selections) | No change. No published rule alters a LESS grade. |
| PrizePicks / Betr / Sleeper flat MORE ROI | Up 0.76 to 1.38 points (first-half exits become voids). Still about -10 to -15. |
| PrizePicks MORE top 20 (baseline) | Up 0.9 to 1.8 points. 2025-26 goes from -1.45 to +0.38; the interval still spans 0. |
| PrizePicks new-market MORE top 5 | 2026-27 +13.8 to +15.1 (difference interval starts at 0). |
| Underdog, Fliff, Pick6 per-leg grades | No change (Underdog Rescue is a discretionary entry refund, not modelled). |
| PrizePicks LESS slips, 2 picks | Up 0.7 to 3.0 points (official refund replaces the old model's 1.5x single survivor). |
| PrizePicks LESS slips, 3-6 picks | Within 1.3 points; mostly identical. |
| PrizePicks MORE slips | Up materially: 2 to 17 points in several cells. |

## 2. Settlement layer and certification

Columns: `game_date, app, name_key, prop, line, side` (joins 1:1 to `x2_legs`), `status` (W, L, V void, T tie, N not graded), `box_status`, `flags`.
Flag bits: 1 dnp, 2 first-half exit no return, 4 line already cleared at exit, 8 period data missing, 16 changed, 32 game not found, 64 period not played, 128 combo unresolved, 256 app rules not read (Pick6), 512 player also missed the team's next game, 1024 played under 5 minutes.

Checks (all passed):
- Row counts equal `x2_legs` for all 13 app-season cells. Inner join 3,918,895 = distinct keys = rows on both sides.
- `box_status` differs from `x2_legs.won`: 0. Status changed without a rule flag: 0. Changed outside the rule definition: 0. Rule applies but not changed: 0.
- DNP-void legs with period-log activity: 0 of 119,773.

Changed legs (all are MORE, box loss to void). Every other app, side and season: 0.

| App | Side | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|---|
| PrizePicks | MORE | 4,118 | 10,356 | 4,398 |
| Betr | MORE | - | 4,939 | 2,156 |
| Sleeper | MORE | - | - | 1,643 |

Total 27,610. Early-exit MORE legs kept as wins because the line was already cleared: PrizePicks 234 / 439 / 348, Betr 224 / 106, Sleeper 99.

Period coverage (player-games with minutes > 0):

| Season | Played | With period minutes | Unknown | First-half exits | Of which missed next game |
|---|---|---|---|---|---|
| 2024-25 | 28,237 | 28,236 | 2 | 1,103 (3.9%) | 37% |
| 2025-26 | 28,696 | 28,685 | 12 | 1,070 (3.7%) | 39% |
| 2026-27 | 9,955 | 9,954 | 1 | 383 (3.8%) | 37% |

Sources: `nba_stats.player_period_log`, then `x2_raw_player_period`, then repo quarter files. An exit is proven only if there are no Q3/Q4 minutes, the team has Q3 and Q4 data, and box minutes equal Q1+Q2 within 0.1.

### 20 changed legs checked by hand against box score and period log
All 18 distinct player-games show Q1/Q2 minutes only, a team with 4 quarters, period minutes summing to box minutes (within 0.1), and box stat equal to the stored `stat_actual`, below the MORE line.

| # | Date | App | Player | Prop, line | Box stat | Minutes (all in 1H) |
|---|---|---|---|---|---|---|
| 1 | 2026-11-06 | betr | brandonmiller | rebounds 4.5 | 2 | 13.8 |
| 2 | 2026-11-08 | betr | kelelware | points 7.5 | 0 | 9.0 |
| 3 | 2026-11-10 | betr | malikmonk | points 6.5 | 1 | 2.5 |
| 4 | 2026-11-13 | betr | jaxsonhayes | rebounds 6.5 | 5 | 13.5 |
| 5 | 2024-12-01 | prizepicks | bensimmons | rebounds 5.5 | 2 | 11.7 |
| 6 | 2024-12-08 | prizepicks | keldonjohnson | points 11.5 | 8 | 10.8 |
| 7 | 2024-12-13 | prizepicks | chrispaul | reb_ast 13.5 | 7 | 11.0 |
| 8 | 2024-12-13 | prizepicks | joelembiid | pts_ast 33.5 | 17 | 17.5 |
| 9 | 2025-11-03 | prizepicks | rayjdennis | points 10.5 | 3 | 7.8 |
| 10 | 2025-11-11 | prizepicks | joshminott | pts_ast 11.5 | 3 | 8.3 |
| 11 | 2025-11-11 | prizepicks | tjmcconnell | reb_ast 6.5 | 2 | 11.4 |
| 12 | 2025-11-13 | prizepicks | larrynance | reb_ast 8.5 | 1 | 7.1 |
| 13 | 2026-11-01 | prizepicks | guisantos | steals 3.5 | 0 | 8.7 |
| 14 | 2026-11-04 | prizepicks | jalensmith | reb_ast 16.5 | 2 | 7.1 |
| 15 | 2026-11-06 | prizepicks | brandonmiller | points 37.5 | 8 | 13.8 |
| 16 | 2026-11-13 | prizepicks | jaxsonhayes | rebounds 6.5 | 5 | 13.5 |
| 17 | 2026-11-13 | sleeper | alhorford | threes_made 2.5 | 0 | 9.9 |
| 18 | 2026-11-16 | sleeper | bamadebayo | fantasy_points 34.5 | 13.2 | 15.5 |
| 19 | 2026-11-18 | sleeper | alperensengun | triple_double 0.5 | 0 | 14.2 |
| 20 | 2026-11-19 | sleeper | jeramigrant | assists 3.5 | 0 | 5.4 |

## 3. settle_slip and unit tests: 82 of 82 pass

`settle_slip(app, structure, legs_with_status, multipliers)` returns the multiple of stake. It imports `research_x2_pricing` unchanged and adds: tie treated as a removed pick; fewer than 2 live picks or one team left = refund (PrizePicks, Underdog, Sleeper, Betr); Fliff same-game void chain and 2-pick survivor rule; Fliff sportsbook parlay drop / same-game refund. Fliff Flex with 3+ live picks raises NotOffered (table not mapped).

Cases as `id statuses=expected` (W win, L loss, V void, T tie; different teams and games unless noted).
- PrizePicks Power: 1 WW=3, 2 WWW=6, 3 WWWW=10, 4 WWWWW=20, 5 WWWWWW=37.5, 6 WWL=0, 15 WWV=3, 16 WWT=3, 19 WV=1, 21 LVV=1, 24 WWWWWV=20, 25 WWV one team=1
- PrizePicks Flex: 7 WL=0.5, 8 WWW=3, 9 WWL=1, 10 WWWL=1.5, 11 WWWWL=2, 12 WWWLL=0.4, 13 WWWWWW=25, 14 WWWWLL=0.4, 17 WWV=3, 18 WLV=0, 20 LT=1, 22 WWWLV=1.5, 23 WWWWWV=10
- Underdog Standard: 26 WW=3.5, 27 WWW=6.5, 28 WWWW=12, 29 WWWWW=20, 30 WWWWWW=35, 36 WWT=3.5, 39 LV=1, 41 WWV one team=1, 42 WW modifiers 0.871 and 1.0=3.04
- Underdog Flex: 31 WWW=3.25, 32 WWL=1.09, 33 WWWL=1.4, 34 WWWWL=2.5, 35 WWWWLL=0.25, 37 WWV=3.5, 38 WLV=0, 40 WWWV=3.25
- Sleeper Max (1.78 legs): 43 WW=3.16, 44 WWW=5.63, 45 WWWW=10.03, 46 WWWWW=17.86, 47 WWWWWW=31.8, 48 WWV=3.16, 51 LV=1, 54 WWV one team=1
- Sleeper Flex: 49 WWT=3.16, 50 WLV=0, 52 WWL + void=1.02 (equals 3-Flex WWL), 53 WWW + void=3.04 (equals 3-Flex WWW)
- Betr Perfect: 55 WW=3, 56 WWW=6, 57 WWWW=10, 58 WWWWW=20, 59 WWWWWW=35, 65 WWT=3, 66 WV=1
- Betr Flex: 60 WL=0.5, 61 WWL=1, 62 WWWL=1.5, 63 WWWWL=2, 64 WWWWWL=1.5, 67 WWWLV=1.5
- Fliff pick'em: 68 WW (1.75, 1.85)=3.23, 69 WWW (1.8)=5.83, 70 WWWW=10.49, 71 WWWWW=18.89, 72 WWWWWW=34.01, 73 WV=1.75, 74 LV=1, 75 WWV=3.24, 76 WWWV games 1,2,2,2=1, 77 WWWV games 1,2,3,3=3.24, 78 WWLV games 1,2,3,3=3.24, 79 WWVV Flex=1, 80 WWV SuperFlex=1
- Fliff sportsbook: 81 WWV=3.24, 82 WT same game=1

## 4. Re-measurement: old grading vs official

### (a) All regular legs, flat (voids and ties dropped)
LESS is identical old vs official for every app and season.

| App, season (LESS) | n | hit | ROI [95%] |
|---|---|---|---|
| PrizePicks 24-25 | 83,085 | 51.17 | -7.02 [-8.1, -5.9] |
| PrizePicks 25-26 | 101,879 | 51.63 | -6.19 [-7.2, -5.2] |
| PrizePicks 26-27 | 57,453 | 51.71 | -6.03 [-7.7, -4.4] |
| Underdog 24-25 | 62,882 | 51.37 | -4.14 [-5.3, -2.9] |
| Underdog 25-26 | 48,787 | 51.73 | -3.46 [-4.7, -2.2] |
| Underdog 26-27 | 8,937 | 51.98 | -3.00 [-5.9, -0.1] |
| Betr 25-26 | 57,682 | 51.85 | -5.79 [-7.1, -4.4] |
| Betr 26-27 | 33,880 | 51.71 | -6.04 [-7.9, -4.2] |
| Sleeper 26-27 | 57,973 | 51.92 | -8.55 [-9.8, -7.4] |
| Fliff 26-27 | 41,944 | 51.77 | -5.84 [-7.1, -4.6] |
| Fliff sportsbook 26-27 | 57,722 | 54.77 | -5.47 [-6.6, -4.4] |
| Pick6 24-25 / 25-26 | 1,261 / 41,265 | 54.72 / 51.48 | -2.29 [-11.4, 7.2] / -8.07 [-9.5, -6.7] |

| App, season (MORE) | n old / new | hit old / new | ROI old [95%] | ROI official [95%] | difference [95%] |
|---|---|---|---|---|---|
| PrizePicks 24-25 | 83,127 / 81,944 | 48.85 / 49.55 | -11.24 [-12.3, -10.2] | -9.96 [-11.0, -8.9] | 1.28 [1.11, 1.46] |
| PrizePicks 25-26 | 101,927 / 100,357 | 48.39 / 49.15 | -12.07 [-13.1, -11.1] | -10.70 [-11.7, -9.7] | 1.38 [1.22, 1.55] |
| PrizePicks 26-27 | 67,580 / 66,714 | 48.34 / 48.97 | -12.16 [-13.8, -10.6] | -11.02 [-12.7, -9.3] | 1.14 [0.82, 1.48] |
| Betr 25-26 | 65,545 / 64,660 | 47.71 / 48.36 | -13.32 [-14.5, -12.1] | -12.13 [-13.4, -10.9] | 1.19 [0.97, 1.41] |
| Betr 26-27 | 48,234 / 47,804 | 46.54 / 46.96 | -15.43 [-17.1, -13.7] | -14.67 [-16.3, -12.9] | 0.76 [0.52, 1.03] |
| Sleeper 26-27 | 59,828 / 59,237 | 46.96 / 47.42 | -15.01 [-16.2, -13.7] | -14.16 [-15.5, -12.9] | 0.85 [0.63, 1.08] |
| Underdog 24-25 / 25-26 / 26-27 | 62,895 / 49,203 / 9,627 | 48.63 / 48.26 / 47.74 | -9.24 / -9.94 / -10.90 | same | 0 |
| Fliff, Fliff sportsbook 26-27 | 41,944 / 57,722 | 48.23 / 45.23 | -12.32 / -13.56 | same | 0 |
| Pick6 24-25 / 25-26 | 1,281 / 48,982 | 45.28 / 47.86 | -19.15 / -14.54 | same | 0 |

### (b) Frozen selections, flat
LESS rows are unchanged by the official rules. The last column is a sensitivity, not a rule: also voiding any leg of a player with under 5 minutes (PrizePicks' discretionary "very limited activity" wording).

| Selection | Season | n | hit | ROI [95%] (old = official) | under-5-min void |
|---|---|---|---|---|---|
| PP LESS top10 | 24-25 | 1,978 | 55.46 | 0.78 [-3.2, 4.8] | 0.29 |
| | 25-26 | 1,929 | 56.66 | 2.96 [-1.1, 6.9] | 2.60 |
| | 26-27 | 548 | 59.85 | 8.76 [0.7, 16.5] | 8.63 |
| PP LESS top20 | 24-25 | 3,858 | 55.31 | 0.51 [-2.3, 3.3] | 0.01 |
| | 25-26 | 3,827 | 56.13 | 1.99 [-0.9, 5.0] | 1.47 |
| | 26-27 | 1,096 | 57.76 | 4.95 [0.3, 9.3] | 4.67 |
| Betr LESS top5 | 25-26 | 809 | 57.48 | 4.45 [-1.6, 10.5] | 4.25 |
| | 26-27 | 249 | 60.24 | 9.47 [-1.5, 21.1] | 9.47 |
| UD LESS top15 | 24-25 | 2,522 | 53.81 | 0.44 [-3.1, 4.1] | -0.35 |
| | 25-26 | 3,001 | 55.78 | 4.10 [0.9, 7.5] | 3.77 |
| | 26-27 | 835 | 49.70 | 0.65 [-6.2, 7.4] | 0.23 |
| Pooled defense unpriced LESS top10 (R23) | 24-25 | 526 | 54.18 | -1.54 [-9.1, 5.5] | -1.70 |
| | 25-26 | 1,807 | 54.68 | -0.65 [-5.0, 3.7] | -1.03 |
| | 26-27 | 548 | 60.95 | 13.59 [5.3, 21.6] | 13.33 |
| Pooled all-defense LESS top10 | 24-25 | 1,616 | 53.16 | -3.41 [-8.3, 1.4] | -3.51 |
| | 25-26 | 1,947 | 55.98 | 1.73 [-2.3, 5.6] | 1.39 |
| | 26-27 | 552 | 61.59 | 15.09 [7.2, 23.2] | 14.84 |

| MORE selection | Season | n old / new | ROI old [95%] | ROI official [95%] | difference [95%] |
|---|---|---|---|---|---|
| PP new-market MORE top5 (R25) | 26-27 | 265 / 262 | 13.83 [3.9, 23.6] | 15.13 [4.9, 25.3] | 1.30 [0.00, 3.01] |
| PP MORE top20 (extra) | 24-25 | 3,853 / 3,789 | -5.11 [-8.1, -1.9] | -3.51 [-6.5, -0.3] | 1.60 [1.21, 2.03] |
| | 25-26 | 3,839 / 3,769 | -1.45 [-4.1, 1.2] | 0.38 [-2.4, 3.1] | 1.83 [1.44, 2.25] |
| | 26-27 | 1,074 / 1,064 | -0.18 [-5.6, 5.2] | 0.76 [-4.7, 6.2] | 0.94 [0.38, 1.60] |
| Betr MORE top5 (extra) | 25-26 | 819 / 809 | -3.49 [-9.4, 2.6] | -2.29 [-8.2, 3.8] | 1.19 [0.56, 1.94] |
| | 26-27 | 250 / 249 | 5.39 [-6.0, 16.2] | 5.82 [-5.7, 16.6] | 0.42 [0.00, 1.33] |

### (c) PrizePicks top-20 slips
Old = previous grading and pricing; new = official statuses through `settle_slip`; dropped = slips with any void/tie removed. Compositions per structure as in X2_SLIPSIM_R1.

Primary pool (score-ranked, half-point LESS, as slipsim). Cells: old > new [95% of new]; dropped.

| Struct | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| Power 2 | -10.2 > -8.7 [-16.0, -1.5]; -9.4 | -7.8 > -6.7 [-13.3, -0.3]; -7.2 | -5.7 > -5.0 [-14.3, 3.7]; -5.3 |
| Power 3 | -6.9 > -6.8 [-22.0, 8.0]; -3.8 | 1.2 > 1.2 [-12.4, 15.2]; 0.7 | -16.6 > -16.6 [-34.4, 1.5]; -19.3 |
| Power 4 | -14.5 > -14.3 [-36.3, 9.2]; -21.6 | 11.3 > 11.3 [-12.9, 37.5]; 10.9 | -22.6 > -22.6 [-56.4, 15.2]; -22.2 |
| Power 5 | -19.7 > -19.7 [-58.5, 24.9]; -19.4 | 16.5 > 16.5 [-22.9, 59.7]; 18.0 | 21.2 > 21.2 [-50.8, 108.4]; 30.8 |
| Power 6 | -35.2 > -35.2 [-94.5, 49.0]; -46.8 | 20.2 > 20.2 [-51.1, 99.5]; 30.0 | -58.8 > -58.8 [-100, 38.9]; -50.7 |
| Flex 2 | -16.2 > -14.6 [-18.5, -10.7]; -15.8 | -13.8 > -12.7 [-16.2, -9.2]; -13.7 | -12.1 > -11.5 [-16.8, -6.4]; -12.1 |
| Flex 3 | -12.3 > -12.1 [-19.9, -3.9]; -9.8 | -6.7 > -6.7 [-13.6, 1.0]; -8.2 | -11.6 > -11.6 [-20.8, -1.9]; -13.8 |
| Flex 4 | -6.3 > -6.1 [-18.5, 7.6]; -7.0 | 9.5 > 9.5 [-5.0, 24.3]; 12.5 | -6.3 > -6.3 [-24.3, 13.8]; -6.7 |
| Flex 5 | -3.3 > -3.3 [-23.3, 19.7]; -2.4 | 13.2 > 13.2 [-9.0, 35.6]; 17.2 | 19.8 > 19.8 [-15.7, 61.6]; 21.1 |
| Flex 6 | -21.9 > -21.9 [-58.0, 25.2]; -25.1 | 18.5 > 18.5 [-26.3, 71.5]; 23.7 | -12.7 > -12.7 [-50.4, 49.9]; -10.3 |

Official ROI (old in parentheses where different by 0.3 or more) for the other pools. Intervals are in `x2_settle_out`, section `slip`.

| Struct | score, all lines 24-25 / 25-26 / 26-27 | baseline top20 LESS | baseline top20 MORE |
|---|---|---|---|
| P2 | -9.2 (-11.5) / -7.1 (-10.1) / 2.0 (1.2) | -10.9 (-12.3) / -5.3 (-7.4) / -1.4 (-4.0) | -10.4 (-15.7) / -5.0 (-10.6) / -0.5 (-4.6) |
| P3 | -15.8 (-16.5) / 0.4 (0.1) / 12.4 | -6.3 (-6.0) / 3.1 (3.3) / 4.8 (3.5) | -3.5 (-7.7) / 3.9 (-1.2) / 2.6 (0.6) |
| P4 | -16.2 (-15.9) / 11.2 / 20.7 | -1.7 / -3.2 / 71.5 (71.2) | 2.0 (-11.2) / -0.8 (-9.2) / 0.0 (-3.8) |
| P5 | -31.4 / 1.5 / 20.9 | -4.2 / -6.6 / 29.0 | -21.7 (-33.5) / 14.8 (9.6) / -40.5 |
| P6 | -1.3 / 29.2 / -6.6 | 49.1 / -22.9 / 95.0 | 17.1 (8.1) / 9.2 (-7.7) / 14.0 |
| F2 | -13.6 (-15.9) / -11.0 (-14.0) / -6.4 (-7.3) | -14.5 (-15.9) / -10.9 (-13.0) / -7.9 (-10.6) | -14.5 (-19.0) / -11.1 (-16.0) / -9.1 (-13.0) |
| F3 | -14.7 (-15.5) / -6.9 (-7.2) / 0.0 | -12.3 (-12.0) / -6.3 (-6.0) / -4.8 (-6.1) | -14.0 (-17.2) / -6.4 (-10.2) / -6.8 (-8.4) |
| F4 | -11.4 (-11.1) / 5.0 / 19.4 | -1.6 / 0.1 / 35.2 | -2.0 (-7.9) / -4.5 (-9.3) / 0.3 (-2.7) |
| F5 | -10.5 / 6.1 / 24.4 | -0.9 / 3.9 / 13.2 | -10.5 (-18.1) / 5.9 (0.3) / 6.0 (4.1) |
| F6 | 1.9 / 22.1 / 10.8 | 34.6 / -7.7 / 81.3 | 14.0 (7.7) / 12.7 (2.9) / 16.6 (16.0) |

4- to 6-pick cells have very wide intervals; the large 2026-27 values are not evidence of anything by themselves.

## 5. Whole-number vs half-point lines

Plain answer: in this data the whole-line "advantage" is **not** a general hit-rate advantage and **not** a line-setting bias. It depends on dropping ties, and official slip settlement removes part of it.

### All regular legs (W / L / T rates; ROI with ties dropped; ties as loss; slip value)
Slip value = exact expected return of independent legs with these rates through `settle_slip` (different teams). Whole lines exist only on PrizePicks, Betr and Underdog (Underdog almost only 2024-25). Sleeper, Fliff, Pick6 are all half lines (their rows are in 4a).

| App side season | Line | n | W / L / T | hit ex-tie | ROI drop | tie=loss | Power2 | Power3 |
|---|---|---|---|---|---|---|---|---|
| PP LESS 24-25 | half | 60,489 | 51.0/49.0/0 | 51.0 | -7.2 | -7.2 | -21.8 | -20.2 |
| | whole | 24,815 | 46.9/44.2/8.9 | 51.5 | -6.4 | -14.8 | -17.0 | -18.2 |
| PP LESS 25-26 | half | 84,550 | 51.7/48.3/0 | 51.7 | -6.1 | -6.1 | -19.9 | -17.2 |
| | whole | 19,522 | 45.6/43.1/11.2 | 51.4 | -6.6 | -17.1 | -16.3 | -18.4 |
| PP LESS 26-27 | half | 47,172 | 51.8/48.2/0 | 51.8 | -5.9 | -5.9 | -19.5 | -16.6 |
| | whole | 11,841 | 44.6/42.3/13.1 | 51.3 | -6.8 | -19.0 | -15.9 | -18.8 |
| PP MORE 24-25 | half / whole | 59,673 / 24,490 | 49.7/50.3/0 ; 44.8/46.2/9.1 | 49.7 / 49.2 | -9.7 / -10.6 | -9.7 / -18.7 | -26.0 / -22.6 | -26.5 / -27.5 |
| PP MORE 25-26 | half / whole | 83,300 / 19,250 | 49.1/50.9/0 ; 43.7/44.9/11.4 | 49.1 / 49.4 | -10.8 / -10.3 | -10.8 / -20.5 | -27.7 / -21.1 | -29.0 / -26.6 |
| PP MORE 26-27 | half / whole | 50,719 / 18,432 | 48.8/51.2/0 ; 42.9/44.0/13.1 | 48.8 / 49.4 | -11.3 / -10.2 | -11.3 / -22.0 | -28.4 / -20.2 | -30.1 / -26.1 |
| Betr LESS 25-26 | half / whole | 54,715 / 3,395 | 51.8/48.2/0 ; 45.6/41.8/12.6 | 51.8 / 52.2 | -5.8 / -5.2 | -5.8 / -17.1 | -19.4 / -14.0 | -16.5 / -15.2 |
| Betr LESS 26-27 | half / whole | 29,566 / 5,027 | 51.8/48.2/0 ; 44.0/41.9/14.1 | 51.8 / 51.2 | -5.9 / -6.9 | -5.9 / -20.1 | -19.6 / -15.7 | -16.7 / -18.9 |
| Betr MORE 25-26 | half / whole | 61,654 / 3,433 | 48.4/51.6/0 ; 42.2/45.3/12.4 | 48.4 / 48.2 | -12.1 / -12.3 | -12.1 / -23.3 | -29.8 / -23.2 | -32.1 / -30.6 |
| Betr MORE 26-27 | half / whole | 41,914 / 6,859 | 46.6/53.4/0 ; 42.3/43.6/14.1 | 46.6 / 49.2 | -15.3 / -10.5 | -15.3 / -23.1 | -34.7 / -20.1 | -39.1 / -26.5 |
| UD LESS 24-25 | half / whole | 61,345 / 1,621 | 51.4/48.6/0 ; 48.4/46.5/5.2 | 51.4 / 51.0 | -4.1 / -4.8 | -4.1 / -9.7 | - | - |
| UD LESS 25-26 / 26-27 | whole n | 194 / 0 | - | 51.5 whole vs 51.7 half (25-26) | - | - | - | - |

### Line setting
Same props, weighted by whole-line counts. A whole line L wins outright like a LESS at L-0.5, and wins-or-ties like a LESS at L+0.5.

| App season (LESS) | whole: win only | whole: ex-tie | whole: win+tie | half lines, same props |
|---|---|---|---|---|
| PP 24-25 | 46.9 | 51.5 | 55.8 | 51.2 |
| PP 25-26 | 45.6 | 51.4 | 56.9 | 51.7 |
| PP 26-27 | 44.6 | 51.3 | 57.6 | 51.9 |
| Betr 25-26 | 45.0 | 52.0 | 58.4 | 52.2 |
| Betr 26-27 | 44.0 | 51.2 | 58.1 | 51.8 |

Whole lines sit at the middle of the outcome distribution, not half a point above a fair x.5 line. Against the median of the other apps' lines, PrizePicks whole lines are above / below in 48/43% (24-25), 35/31% (25-26), 44/34% (26-27) of matched cases, mean gap +0.03 / +0.02 / +0.06: nearly two-sided. By prop the whole-minus-half ex-tie difference has both signs (rows in `x2_settle_lines`, section `lines_prop`).

### Frozen selections split by line type (whole legs inside the unchanged selection vs half legs)
P2/P3 = slip value as above (PrizePicks/Betr drop-a-size; Underdog with its mean modifier). Ties as void is "ROI drop".

| Selection season | Line | n | W/L/T | ROI drop [95%] | tie=loss | P2 | P3 |
|---|---|---|---|---|---|---|---|
| PP top10 24-25 | half | 1,145 | 52.8/47.2/0 | -4.1 [-9.1, 1.1] | -4.1 | -16.5 | -11.9 |
| | whole | 923 | 53.4/36.8/9.8 | 7.5 [1.3, 13.7] | -2.9 | 4.1 | 19.1 |
| PP top10 25-26 | half | 1,386 | 57.0/43.0/0 | 3.6 [-1.4, 8.3] | 3.6 | -2.5 | 11.1 |
| | whole | 614 | 49.3/39.1/11.6 | 1.4 [-6.6, 9.5] | -10.3 | -5.2 | 1.2 |
| PP top10 26-27 | half | 344 | 59.6/40.4/0 | 8.3 [0.0, 16.9] | 8.3 | 6.5 | 27.0 |
| | whole | 236 | 52.1/34.3/13.6 | 9.6 [-4.1, 23.9] | -5.3 | 6.8 | 23.1 |
| PP top20 24-25 | half | 2,358 | 54.0/46.0/0 | -1.8 [-5.6, 1.9] | -1.8 | -12.4 | -5.4 |
| | whole | 1,676 | 51.3/38.2/10.5 | 4.2 [-0.2, 8.9] | -6.8 | -1.1 | 9.0 |
| PP top20 25-26 | half | 2,779 | 56.2/43.8/0 | 2.1 [-1.2, 5.3] | 2.1 | -5.2 | 6.5 |
| | whole | 1,186 | 49.4/39.0/11.6 | 1.6 [-4.1, 7.4] | -10.2 | -4.8 | 1.7 |
| PP top20 26-27 | half | 721 | 57.8/42.2/0 | 5.1 [-0.1, 10.3] | 5.1 | 0.4 | 16.1 |
| | whole | 444 | 48.6/35.8/15.5 | 4.7 [-4.4, 13.3] | -11.6 | -0.3 | 8.7 |
| Betr top5 25-26 | half / whole | 547 / 303 | 59.0/41.0/0 ; 46.9/39.6/13.5 | 7.3 / -1.5 | 7.3 / -14.8 | 4.6 / -8.9 | 23.5 / -6.5 |
| Betr top5 26-27 | half / whole | 198 / 59 | 61.1/38.9/0 ; 49.2/37.3/13.6 | 11.0 / 3.3 | 11.0 / -10.7 | 12.0 / -2.2 | 36.9 / 5.8 |
| UD top15 24-25 | half / whole | 2,467 / 56 | 53.8/46.2/0 ; 51.8/46.4/1.8 | 0.5 / -1.6 | 0.5 / -3.4 | 1.4 / -2.6 | 1.5 / -4.6 |
| UD top15 25-26 | half / whole | 2,972 / 29 | 56.0/44.0/0 ; 37.9/62.1/0 | 4.4 / -29.2 | 4.4 / -29.2 | 9.6 / -49.6 | 13.9 / -64.5 |
| UD top15 26-27 | half only | 835 | 49.7/50.3/0 | 0.6 | 0.6 | 4.7 | 6.4 |
| R23 26-27 | half / whole | 413 / 168 | 59.6/40.4/0 ; 52.4/28.0/19.6 | 12.0 / 18.4 | 12.0 / -4.8 | 6.4 / 17.7 | 26.8 / 44.8 |
| All-defense 26-27 | half / whole | 420 / 163 | 60.5/39.5/0 ; 52.8/28.2/19.0 | 14.1 / 18.4 | 14.1 / -4.1 | 9.7 / 17.9 | 32.7 / 45.2 |
| R25 new-market MORE 26-27 | half / whole | 116 / 172 | 62.9/37.1/0 ; 54.1/30.8/15.1 | 14.4 / 15.7 | 14.4 / -1.7 | 18.8 / 15.7 | 49.5 / 40.8 |
| PP MORE top20 24-25 | half / whole | 2,529 / 1,412 | 52.9/47.1/0 ; 47.8/41.4/10.8 | -3.9 / -2.7 | -3.9 / -13.1 | -16.2 / -11.1 | -11.3 / -9.1 |
| PP MORE top20 25-26 | half / whole | 2,826 / 1,072 | 55.1/44.9/0 ; 49.0/39.0/12.0 | 0.1 / 1.2 | 0.1 / -11.0 | -8.9 / -5.4 | 0.3 / 0.4 |
| PP MORE top20 26-27 | half / whole | 600 / 556 | 54.7/45.2/0.2 ; 47.1/36.5/16.4 | -0.5 / 2.4 | -0.7 / -14.4 | -10.0 / -3.3 | -1.5 / 2.6 |

R23 is half only in 2024-25 and 2025-26 (one whole leg).

### Half-point-only refill (the owner's live PrizePicks rule): the same selection, choosing from half lines only

| Selection | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| PP LESS top10 flat ROI (all lines > half only) | 0.8 > -3.2 | 3.0 > 1.2 | 8.8 > 1.5 |
| PP LESS top20 flat ROI | 0.5 > -2.5 | 2.0 > 0.1 | 4.9 > 0.6 |
| PP LESS top20 Power 3 slip value, half only | -7.4 | 0.3 | 1.7 |
| R25 new-market MORE top5 flat ROI | - | - | 15.1 > -4.1 |
| Betr LESS top5 flat ROI | - | 4.4 > 4.0 | 9.5 > 7.1 |
| R23 / all-defense LESS top10 flat ROI, 26-27 | - | - | 13.6 > 12.8 ; 15.1 > 11.7 |

Composed slips (not the independence formula), official ROI:

| Pool | Power 3: 24-25 / 25-26 / 26-27 | Flex 5 |
|---|---|---|
| baseline top20, all lines | -6.3 / 3.1 / 4.8 | -0.9 / 3.9 / 13.2 |
| baseline top20, half-only refill | -9.9 / 2.4 / -4.8 | -9.2 / 8.9 / -1.9 |
| score top20, all lines | -15.8 / 0.4 / 12.4 | -10.5 / 6.1 / 24.4 |
| score top20, half only | -6.8 / 1.2 / -16.6 | -3.3 / 13.2 / 19.8 |
| score top20, whole only | 4.4 / 5.7 / -10.9 | -4.8 / 13.6 / -1.0 |

No pool is consistently ahead across seasons at slip level.

### Reading it
1. Across all legs, whole and half lines hit the same once ties are removed. Counting ties as losses makes whole lines look far worse; dropping them makes them look equal. Neither is the slip truth.
2. Inside the PrizePicks top-20, ranked whole legs hit ex-tie 57.3 / 55.9 / 57.6 against 54.0 / 56.2 / 57.8 for ranked half legs. Only 2024-25 favours whole lines.
3. Under official settlement a tie steps the slip down to a tier with a worse per-leg break-even, so a whole leg is worth less than a half leg with the same ex-tie rate. In 2026-27: flat 4.7 vs 5.1, but Power 3 value 8.7 vs 16.1.
4. The half-only refill loses most of the PrizePicks top-10/20 edge (agreeing with X2_VERIFY_R2). The implied replacement legs hit only about 51-53% ex-tie, whereas the half legs already selected are as good as the whole ones. So the loss is from losing 30-40% of the ranked picks and going deeper down the list, not from whole lines being softer.
5. The baseline ranking does prefer whole lines: PrizePicks top-20 whole share 41 / 30 / 38% against 29 / 19 / 20% of eligible legs (Betr 11 / 29% against 6 / 15%). In 2025-26 the preference holds within each of points, rebounds, assists, reb_ast, pts_ast, pra and pts_reb. The ranking uses P(under | no tie), which ignores tie probability, and whole lines have no market price at the exact line (0% priced, vs 93 / 82 / 39% of top-20 half legs). Why the model's tail favours them (predicted 66.6 / 67.9 / 72.9 vs 65.2 / 67.1 / 71.7) was not established.

## 6. Assumptions
- First-half exit = no Q3/Q4 minutes, any reason. The PrizePicks 2023-24 text says any reason; Betr's Revive is injury only, and Sleeper's page is titled injury insurance, so voids are probably overstated there. Flag 512 (also missed next game) marks 58-64% of early-exit legs in the large PrizePicks / Betr 2025-26 cells and can be used as an injury proxy.
- Line cleared at exit = box-score win (the player never returns, so no period stat is needed). Overtime games are not classed as exits.
- Where period data are missing the box grade stands (flag 8; almost none).
- Current rules are applied to all seasons. Older PrizePicks, Underdog, Sleeper, Betr and Fliff texts were largely not retrieved.
- PrizePicks discretionary DNP is not applied (sensitivity only, under 5 minutes).
- Betr Revive is valued as a cash void, although it pays play-through cash. Underdog Rescue is not modelled.
- Betr 2-pick with one tie is refunded here. Betr's House Rules say it can pay on the other pick, and its own pages conflict.
- Fliff same-game void chain is a slip rule in `settle_slip`; per-leg statuses in the table do not carry it.
- Pick6 rules were not read; box grades kept.
- Betr slip values in section 5 use the normal payout table, not the lower all-LESS table seen in X2_BETR_CERT.

## 7. Not verified
- No settled app entry was checked against these rules.
- Selections and slip pools were rebuilt with the research modules; they were not reconciled row for row with the forward registry outputs or the published X2_SLIPSIM_R1 figures.
- The section 5 slip values assume independent legs; correlation is only in the composed-slip tables.
- The 20 hand checks cover early-exit voids (the only kind of change), not a sample of unchanged legs.

## 8. Files, tables, runs
| Object | Size |
|---|---|
| `nba/research_x2_settle.py` (modes: all, build, measure, lines, test) | 54 KB |
| `nba/research/X2_SETTLE_R1.md` | this file |
| `nba_research.x2_settle_legs` (3,918,895 rows) | 318 MB including 27 MB index |
| `nba_research.x2_settle_out` | 248 kB |
| `nba_research.x2_settle_lines` | 224 kB |

The first full run built and certified the table and then stopped in measurement on a column/attribute name clash. The same kind of clash (`raw.lt`) would have left section 4a empty. Both were fixed before the `measure` and `lines` runs that produced the numbers above.
