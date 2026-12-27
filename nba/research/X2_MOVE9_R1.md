# X2 MOVE9 R1 - movement and news (round 9)

Scripts: nba/research_x2_move9.py (default = ranker grid; ELECTED=1 = elected sets). Tables: nba_research.x2_move9_out, nba_research.x2_move9_elected.
The section "firstpost" in both tables is INVALID (a missing open was counted as an Over win). Do not quote it; the first-post numbers below were recomputed in SQL.

## Result
No ADOPT. Nothing in movement or news passes the shuffle null over the whole grid, the walk-forward, and the slip level together.

## History held in the DB
- nba_market.board_snapshots: 2024-25 and 2025-26 have window and close only (no morning), so morning-to-build movement of apps and books is NOT TESTABLE there. 2026-27 has morning, window, close, routine for PrizePicks, Underdog, Sleeper (about 63 days). Only Fliff has sportsbook morning odds in 2026-27.
- nba_market.pp_board_row and ud_line_flags: intraday, 2026-27 only. Coverage of graded legs: PrizePicks 72%, Underdog 57%, Sleeper 79%, Betr and Fliff 0. Median pulls per day 6, 5, 2.
- nba_market.game_lines_snapshots: morning and window 2024-25 and 2025-26; 2026-27 (10-20..12-26) morning only.
- Injury reports and availability tables: three seasons. Timestamped confirmed lineups: none found.
- Backfill: historical 2024-26 morning prop odds would need paid Odds API historical credits (not free). Timestamped lineups cannot be rebuilt from stored data. Window game lines for 2026-27 can be captured going forward.

## Method
- Windows: conditions with 3-season history choose on dev (2024-25 + 2025-26 to 01-31), confirm on val (rest of 2025-26), then read 2026-27. 2026-only conditions: h1 (to 11-24) / h2 (from 11-25).
- Grid: 137 conditions x keep/drop x rankers p_win, p_win x multiplier / break-even, p_mkt x app x side (Under, Over, Both). Top 10 per day, one leg per player. 7,967 cells. 1,047 standalone movement cells.
- Null: 200 shuffles of the condition within app-day-side. Intervals: day-clustered bootstrap.
- Leg ROI uses break-even .5503 PrizePicks, .5425 Betr, .5345/multiplier Underdog, 1/multiplier Sleeper and Fliff.

## Grid level
- Best worst-window gain over plain: observed 17.6 points; shuffles 95th percentile 22.7 (p .39). Best minimum ROI: p .18. Count of cells with a gain in both windows: 1,253 observed, 1,319 typical from noise (p .93).
- By app (p of the best cell): PrizePicks .26, Underdog .34, Sleeper .015, Betr .14, Fliff .61. The one Sleeper cell fails at slip level (below). Five apps tried.
- Walk-forward, top 20 cells per app chosen on the first window: confirm-window ROI negative for every app. Mean confirm gain: PrizePicks dev>val -0.4 / h1>h2 -9.4, Sleeper -4.1, Fliff -0.5, Betr -2.0 / +0.8, Underdog +0.1 / +7.4 (ROI still -10.7).

## Ledger
ROI is per leg, percent, [95%]. "cells" = variants. fw = chance the shuffle produces this gain anywhere in that app.

| angle | data used | variants | best result per window | null | verdict |
|---|---|---|---|---|---|
| Own app line move first capture to build (follow/fade) | snapshots 2026-27 | 400 | PP both, p_win, drop unmoved: h1 +8.3 [0.5,15.7], h2 +6.9 [-3.4,16.9] | fw .78 | NO GAIN |
| Own app price move | snapshots 2026-27 | 137 | UD both, keep price moved against: h1 +1.6 [-6.8,10.0], h2 +0.9 [-16.4,16.3] | fw 1.0 | NO GAIN |
| Intraday moves: direction, count, steam, reversal, recent 3h | pp_board_row, ud_line_flags, routine 2026-27 | 1,087 | PP U p_win, drop unmoved: h1 +7.6 [-3.0,18.0], h2 +8.2 [-3.3,19.6] | fw .66 | NO GAIN |
| Line age, time since change, reposted | same | 124 | PP both, p_win, drop old and still: h1 +8.3 [0.5,15.7], h2 +6.9 [-3.4,16.9] | fw .78 (min .36) | NO GAIN |
| First post softness (all legs, no selection) | PP intraday, 62 days | 1 recompute | Under first -6.2 vs build -5.7 (n 29,093); Over -12.2 vs -12.7 (n 29,397). No interval computed | - | NO GAIN (first is better only if the later move is known) |
| Book moved, app still (stale app); Fliff book move | Fliff morning 2026-27 | 497 | Betr O p_win, drop book moved 3+: h1 +5.9 [-3.7,15.2], h2 +4.3 [-4.8,14.2] | fw 1.0 (min .14) | NO GAIN (also closed in X2_SHARPMOVE_R1) |
| Other apps moved (cross-app) | snapshots 2026-27 | 386 | PP U p_mkt, other apps against 5%+: h1 +5.8, h2 +5.5 (point only) | fw 1.0 | NO GAIN |
| Teammates' / same player's other lines moved | snapshots 2026-27 | 186 | PP U p_mkt, keep teammates toward: h1 +11.8 [-9.7,32.3], h2 +11.1 [-3.7,29.8] | fw .26 | NO GAIN (thin) |
| Game-to-game line history | 2024-27 | 1,634 | Betr both, drop line much easier than L5: dev +5.5 [-1.6,12.4], val +6.6 [1.8,11.5], 26-27 +7.6 [-0.6,15.4] | fw 1.0 | NO GAIN |
| News after morning (teammates out / back) | availability 2024-27 | 411 | SL U value, keep "10+ absent minutes returned since morning": h1 +5.2 [-6.5,17.1], h2 +12.9 [-5.2,31.9] | fw .015 (grid .39) | NO GAIN (slips fail) |
| News lag: news arrived, line not moved | 2024-27 | 561 | Betr U p_mkt, line cut without news: dev +5.3 [-12.5,22.9], val +6.2 [-1.8,14.0], 26-27 +7.9 [-7.1,23.3] | fw 1.0 | NO GAIN (also X2_NEWS_R1: 0 of 368) |
| Absence level (vacated minutes) | 2024-27 | 312 | SL both p_mkt, 70+ vacated: h1 +4.1 [-4.5,13.4], h2 +12.4 [0.0,23.9] | fw .96 | NO GAIN |
| Opponent news | 2024-27 | 312 | UD U p_mkt, drop opponent out since morning: dev +4.5, val +4.7, 26-27 +3.0 (point only) | fw 1.0 | NO GAIN |
| Usage redistribution (absent usage share, position, matched stat) | 2024-27 | 991 | Betr both p_win, drop high points usage: dev +5.9, val +4.7, 26-27 +6.6 (point only) | fw 1.0 (min .79) | NO GAIN |
| Questionable tags, late scratches | 2024-27 | 390 | Betr both p_win, drop own questionable: dev +5.3, val +4.9, 26-27 +7.6 (point only; Under side 26-27 +7.3 [0.7,13.4]) | fw 1.0 | NO GAIN |
| Minutes projection change, restriction, return | 2024-27 | 329 | Fliff both value, minutes down 3+: h1 +3.3 [-12.0,17.4], h2 +2.7 [-15.7,21.3] | fw .99 | NO GAIN |
| Spread / total moved | signals 2024-26 | 210 | Betr both p_win, team favoured 1+ more: dev +7.1 [-1.2,15.3], val +5.0 [-2.8,12.5] | fw 1.0 | NO GAIN; 2026-27 NOT TESTABLE (window game lines missing 2026-10-20..12-26) |
| Movement-only standalone selectors (follow, fade, book, apps, history, minutes, usage) | as above | 1,047 | Positive in every window over all legs: PP U "line went up 2+ intraday": h1 +4.0 [-12.0,21.7] (n 152), h2 +15.0 [-4.2,33.3] (n 139); Betr U "L5 easier 3+": dev +1.6 [-7.9,11.9], val +0.9 [-6.0,7.7], 26-27 +1.2 [-8.3,11.3]. Ranked follow/fade selectors negative | isolated | NO GAIN |
| Elected sets with every condition: keep, drop, tie-break to front | x2_port2_legs, x2_fs_picks, x2_online7_pp pools | 4,310 (13 sets) | see below | walk-forward | NO GAIN |
| Starters confirmed vs not | none | 0 | - | - | NOT TESTABLE: timestamped confirmed lineups, all seasons |
| App / book morning-to-build moves 2024-26 | none | 0 | - | - | NOT TESTABLE: board_snapshots morning 2024-10..2026-06 |
| Placement time, late build windows | closed | 0 | X2_PLACE7_R1, X2_LATEWIN7_R1, X2_LATE_R1, X2_TIMING_R1: nothing elected | - | NO GAIN (cited) |

Also closed earlier and not rerun: X2_AVAIL_R1, X2_SIG8_R1, X2_UNTESTED_R1, X2_R6TEST_R1 (line-move prediction), X2_R5TEST_R1 (return from absence).

## Elected sets
Sets as defined in research_x2_slate7.defs (U1/U2 = Underdog 2-pick, F1/F2 = Fliff top-5/top-10, F3 = Fliff favourites, S1 = Sleeper 2-pick, P1-P5 = PrizePicks, B1 = Betr 4F). Each set is replayed alone, so baselines differ from the full slate. UV Flex-4 is not in that list (only covered through the Underdog value pool, flex-4).
Share of set legs that found a feature row: 89-100%, except P3/P4 (61-68%; whole lines carry no features).

Persistence over all 4,310 set-variants:
- Chance of a gain in h2: 31.5% overall, 33.7% for variants that gained in h1.
- Chance of a gain in val: 31.5% overall, 29.0% for variants that gained in dev.
A gain in one window says next to nothing about the next.

Best variant of the first window, read on the next (gain in ROI points; top10 = mean of the ten best):

| set | dev>val pick / top10 | h1>h2 pick / top10 |
|---|---|---|
| U1 | -2 / +3 | +201 on 2 slips / -0 |
| U2 | - | -1 / +22 |
| F1 | - | +54 on 3 slips / -13 |
| F2 | - | +92 on 3 slips / -10 |
| F3 | - | +5 / -3 |
| S1 | - | -31 / -3 |
| P1 | -65 / -13 | -51 / -57 |
| P2 | -64 / -5 | +39 / +5 |
| P3 | -64 / -7 | -28 / -30 |
| P4 | -67 / +0 | +57 / +34 |
| P5a | - | -29 / -53 |
| P5b | - | -55 / -75 |
| B1 | +40 / -3 | -23 / +9 |

In-sample leaders (picked from several hundred per set BECAUSE every window improved; not evidence): U1 tie-break "exactly one intraday move first" 2-pick +23.4% [7,40] vs plain +9.0 [-4,22]; F1 drop "other apps moved toward 5%+" +87 [46,130] vs +66; F2 same +45 [19,73] vs +30; S1 tie-break "opponent 25+ absent minutes first" +25 [4,45] vs +8; P5b drop "2+ intraday moves" +51 [9,98] vs +42. Watch only.

## Anything positive: risk rows (none adopted)
Columns: slips/day, ROI [95%], max drawdown $, losing days in a row, winless-day drought. Stakes PP $5, UD $2, Fliff $10, Sleeper $5.

Underdog Under, value ranker, drop "exactly one intraday line move" (filter only acts in 2026-27; 2024-26 rows equal the plain ones):

| structure | period | slips/day | ROI | max DD | run | drought |
|---|---|---|---|---|---|---|
| 2-pick paid | 2024-25 | 2.59 | -6.1 [-15,3] | 86 | 6.5 | 6.5 |
| 2-pick paid | 2025-26 | 2.56 | +3.4 [-7,13] | 69 | 6.5 | 6 |
| 2-pick paid | to 11-08 | 2.26 | +34.9 [-2,73] | 14 | 3 | 3 |
| 2-pick paid | from 11-09 | 2.40 | +30.7 [2,61] | 26 | 5 | 5 |
| 2-pick paid, plain | to 11-08 / from 11-09 | 2.3 | +35.9 / +21.8 | 14 / 26 | 2.5 / 4 | 2.5 / 4 |
| 4-Flex | 2024-25 | 1.05 | +8.6 [-12,29] | 36 | 6.5 | 14.5 |
| 4-Flex | 2025-26 | 1.05 | +3.4 [-16,24] | 54 | 9 | 19 |
| 4-Flex | to 11-08 | 1.07 | +71.0 [15,134] | 8 | 3 | 4 |
| 4-Flex | from 11-09 | 1.15 | +76.4 [11,152] | 21 | 5 | 7 |
| 4-Flex, plain | to 11-08 / from 11-09 | 1.1 | +84.3 / +47.0 | 8 / 22 | 3 / 6 | 3 / 7.5 |

Leg-level difference against plain: +1.2 to +1.5 points, intervals include 0, fw 1.0.

PrizePicks Under, p_mkt ranker, keep "teammates' lines moved toward": 2-pick Power 1.05/day, +25.7 [-12,67], DD 26, run 4, drought 10 (21 slips); 3-Power +140 [20,266] on 10 slips. Too few slips to use.

Sleeper Under value ranker, keep "10+ absent minutes returned": 2-pick Max 1.19/day, -7.6 [-41,29], DD 37, run 4, drought 16.5 (19 slips). The leg effect does not reach slips.

How these add to current sets: they do not. No change to UV 2-pick, UV Flex-4, Fliff top-10 / favourites, PrizePicks anchor or Sleeper S1.

## Checks and deviations
- Independent SQL rebuild of the Underdog Under value pool matched the script exactly (h1 339 legs +16.87%, h2 260 legs +1.46%).
- Settlement status against stat_actual, 12-19..12-21, Underdog, PrizePicks, Sleeper: 0 mismatches on 19,804 won/lost legs. Slips were not hand-checked one by one.
- Script pushes: 4 before this document (round-7 limit is 3); one pair was 8 minutes apart (limit 10).
- A PrizePicks goblin/demon ladder-shape query (outside this family) timed out and is not reported.
