# X2 LEADS9 R1: decisive test of the round-9 leads

Research only, NBA. No bets placed, nothing changed in live systems. Script `nba/research_x2_leads9.py`; results for L1-L7 in `nba_research.x2_leads9_out` (lead, section, data).

## Verdict

**No lead is ADOPTED.** PAPER-TRACK below means only that the pre-registered sign rule is met. Every family-wise p is far from .05, so none of these is evidence of a real edge after counting what was searched.

Rule (fixed before running): ADOPT needs walk-forward interval above 0 AND paired difference vs current set above 0 (interval) AND family p < .05 AND a plateau. PAPER-TRACK needs walk-forward ROI > 0 and paired difference > 0. Otherwise DROP.

All ROI in percent, 2026-27, day-clustered 95% intervals. "Paired" is walk-forward minus current set on the same days. 2026-27 has been read many times by earlier rounds and these leads were picked on it, so even the walk-forward numbers are optimistic.

| Lead | Reproduced? (mine vs current) | Walk-forward ROI | Paired diff | Family p | Plateau | Verdict |
|---|---|---|---|---|---|---|
| L1 Sleeper Lower blend | yes, 29.4 vs 7.1 | 23.9 [0.2, 47.9] | +16.7 [-11.0, 41.7] | .88 | no | PAPER-TRACK |
| L2 Fliff top10 catch-and-shoot | partly, 52.3 (reported 57) vs 28.0 | 43.0 [13.1, 74.1] | +15.0 [-5.7, 34.9] | 1.0 | yes | PAPER-TRACK |
| L3 PP 3-Power Cut boost | yes, 49.3 vs 30.8 | 33.2 [-9.6, 79.0] | +2.4 [-27.9, 33.3] | 1.0 | no | PAPER-TRACK (difference is about zero) |
| L4 Fliff favourites narrow half | yes, 41.4 (as-of width cut: 34.0) vs 25.4 | 25.3 [2.6, 47.4] | -0.1 [-9.3, 9.8] | 1.0 | yes | DROP |
| L5a UV 2-pick demote rest-out teammate | yes, 35.1 vs 27.5 | 26.3 [5.0, 49.1] | -1.3 [-10.8, 8.5] | 1.0 | yes | DROP |
| L5b UV 2-pick reorder by games played | NOT RUN (stored: 30.3 [9, 52]) | not run | not run | not run | not run | DROP (untested walk-forward) |
| L6 Core, cap 50% | yes, 35.6 vs 27.5 | 33.4 [15.8, 51.8] | +5.9 [-3.6, 15.7] | .48 | yes | PAPER-TRACK |
| L6 Core+, cap 50% | yes, 32.8 vs 27.0 | 31.8 [17.3, 47.2] | +4.9 [-2.6, 12.8] | .69 | yes | PAPER-TRACK |
| L6 Preferred, cap 50% | yes, 33.1 vs 28.7 | 31.2 [18.5, 44.7] | +2.5 [-4.4, 9.5] | .78 | yes | PAPER-TRACK |
| L7 Betr back-to-back star, LESS | leg numbers yes; slips 6.0 vs -1.7 | 4.1 [-13.0, 20.6] | +5.8 [0.8, 11.5] | 1.0 | yes | PAPER-TRACK |
| L7 Betr back-to-back star, both sides | slips 3.5 vs -2.8 | 2.9 [-14.3, 19.8] | +5.7 [-0.4, 12.3] | 1.0 | yes | PAPER-TRACK |
| L7 Betr opp star questionable, both | slips 1.2 vs -2.8 | 2.2 [-14.0, 18.6] | +4.9 [-3.6, 13.0] | 1.0 | yes | PAPER-TRACK |
| L7 Betr opp star questionable, LESS | slips 3.7 vs -1.7 | -1.0 [-17.2, 15.7] | +0.7 [-8.6, 9.6] | 1.0 | no | DROP |
| L8 UD Unders, team previous-season Under record | leg level yes (stored); 2026-27 slips -9.0 vs 27.5 | 7.4 [-13.4, 28.6] | -20.1 [-40.2, -1.4] | 1.0 | no | DROP |

## Risk rows for PAPER-TRACK leads

Stakes: PrizePicks $5, Underdog $2, Fliff $10, Sleeper $5, Betr $2. Order in each cell: current set / published rule / walk-forward. "Losing runs" = the two losing-day run figures reported by the settlement code (l1/l2).

| Lead | Slips per day | ROI [95%] walk-forward (current) | Max drawdown $ | Losing runs | Losing days % | Drought days | Bankroll $ | Profit $ | Days |
|---|---|---|---|---|---|---|---|---|---|
| L1 | 2.87 / 2.94 / 2.89 | 23.9 [0.2, 47.9] (7.2 [-11.9, 26.2]) | 91 / 59 / 71 | 5.5/4, 4/3, 4/3 | 49 / 45 / 45 | 4 / 3.5 / 4 | 1241 / 636 / 789 | 54 / 229 / 183 | 53 |
| L2 | 2.79 / 2.81 / 2.77 | 43.0 [13.0, 74.1] (28.0 [4.9, 53.3]) | 117 / 88 / 95 | 4/3 all | 43 / 38 / 40 | 3 / 3 / 3 | 1328 / 758 / 964 | 366 / 690 / 558 | 47 |
| L3 | 1.83 / 1.85 / 1.87 | 33.2 [-8.8, 78.2] (30.8 [-4.5, 71.4]) | 90 / 64 / 81 | 7/5, 6/4, 7/4.5 | 65 / 60 / 65 | 8 / 7 / 9 | 1001 / 680 / 1061 | 152 / 246 / 164 | 54 |
| L6 Core | 5.13 / 7.10 / 7.28 | 33.4 [15.4, 51.8] (27.5 [7.2, 48.6]) | 117 / 117 / 117 | 4/3, 3/3, 3/3 | 43 / 39 / 39 | 2 / 1 / 2 | 1129 / 924 / 935 | 457 / 823 / 815 | 60 |
| L6 Core+ | 7.30 / 9.31 / 9.23 | 31.8 [17.3, 47.2] (27.0) | 117 / 98 / 99 | 4/3, 3/3, 3/3 | 41 / 38 / 37 | 2 / 1 / 2 | 987 / 728 / 714 | 646 / 1009 / 981 | 60 |
| L6 Preferred | 10.2 / 12.2 / 12.7 | 31.2 [18.4, 44.7] (28.7 [13.8, 44.6]) | 100 / 95 / 94 | 3/3, 3/2, 3/2 | 39 / 35 / 33 | 1 / 1 / 1 | 788 / 694 / 719 | 938 / 1303 / 1293 | 60 |
| L7 b2b LESS | 2.76 / 2.73 / 2.80 | 4.1 [-13.0, 20.6] (-1.7) | 36 / 31 / 30 | 4/3, 3/3, 4/3 | 44 / 39 / 43 | 4 / 3 / 3.5 | 728 / 488 / 560 | -5 / 18 / 13 | 55 |
| L7 b2b both | 2.76 / 2.73 / 2.80 | 2.9 [-14.3, 19.8] (-2.8) | 35 / 31 / 28 | not listed | 46 / 41 / 44 | not listed | 600 / 512 / 576 | -8 / 11 / 9 | 55 |
| L7 q-star both | 2.76 / 2.40 / 2.76 | 2.2 [-14.0, 18.6] (-2.8) | 35 / 27 / 36 | not listed | 46 / 45 / 46 | not listed | 600 / 520 / 592 | -8 / 3 / 7 | 55 |

How they would add to the current sets, if paper-tracked: L1, L2, L3 and L7 are alternative rankings of one existing set (log both, stake neither extra). L6 adds about 2 more slips a day per portfolio from the same legs, so it adds exposure to the same games rather than independent bets.

## Per lead

- **L1.** Halves of the walk-forward: 7.0 [-19, 34] then 40.1 [3, 78]; to Nov 8 19.0, from Nov 9 25.4. Grid is not flat (only 45% of parameter points beat current, median -1.9), so the published weight and floor look like a spike. Same rule on other apps: Fliff Unders -17.0, Underdog Unders -17.2, Sleeper both sides +13.5. A random feature did as well in 1.7% of draws. One season only; no 2024-26 test possible.
- **L2.** Base reproduces exactly; the boost gives 52.3 here against 57.2 stored in `x2_match9_set`. The code logic is the same, so later data changes are the likely cause (not proven). Walk-forward halves 45.2 / 40.9; to Nov 8 31.2 [-41, 112], from Nov 9 44.8. All 11 boost sizes beat base. Against that, the best t of 2,332 variants tried in the source family is what chance gives (observed 1.22, shuffled-max median 2.20). Not testable on 2024-26.
- **L3.** Walk-forward keeps almost none of the published gain (+18.5 published, +2.4 walk-forward). Halves 15.4 / 53.6. Placebo sets: about zero.
- **L4.** The gain depends on a width cut that used days up to 11-23. With an expanding cut it is 34.0; walk-forward equals the current set. Width data covers 58% of legs.
- **L5a.** Published paired +7.6 [-1.1, 16.9] turns into -1.3 walk-forward. Second half 6.1 against 48.1 in the first. No development or validation slip test is possible (elected pools exist only for 2026-27).
- **L5b.** Not run: the three-season pool load hit the 900 s statement timeout on the shared database (run 52066071853, group `gp`). Stored source figures: 2026-27 30.3 [9, 52]; difference vs base dev +2.7, validation -0.8, test +3.5, all intervals span 0; as paid 2024-25 -3.3, 2025-26 2.2. It could not have been ADOPTED on that evidence.
- **L6.** More slips and more profit, but the ROI gain is not shown: development difference -1.9 to -2.9 points, validation +0.8 to -0.4. Cap 40 and 45 give identical slips, as do 50 and 55 (slip counts are whole numbers).
- **L7.** Leg-level published numbers are confirmed in `x2_match9_out` (opp star questionable test ROI +10.1 [2.3, 17.6], 520 legs; back-to-back star +8.4 [1.0, 15.8]); source family p .38. As slips the edge is small and ROI intervals span 0. Development / validation slip ROI: b2b LESS -1.4 / -10.4; b2b both -5.8 / -10.1; q-star both 6.4 / -7.7; q-star LESS 12.4 / -6.1. Structures: flex 2 negative, flex 3 -4 to +9, 3 to 6 pick positive in 2026-27 but very wide and mostly negative on validation. The lower all-LESS Betr table from BETRTAB8 was NOT applied; the standard table was used.
- **L8.** The source leg result is confirmed in `x2_player9_out` (top-5 legs, p_win rank: development ROI +13.1, validation +13.1, test +3.4 [-5.4, 11.4] on 271 legs; uplift +8.7, +7.0, +11.8). The same score in another stored rank cell has test uplift -7.2. In 2026-27 the kept teams are BKN, DAL, GSW, MIL, ORL, PHI; top-5 legs return +3.7% against -9.3% for the unfiltered pool, but 2-pick slips return -9.0 [-24.7, 8.0] against 27.5 for the current UV 2-pick. Against the unfiltered p_win pool (-4.2) the difference is -4.9 [-19.6, 11.2]. None of 32 grid points beats the current set; 77% of 100 random 6-team sets did as well or better. Flex 3 and 4 are negative, flex 5 has only 5 days, flex 6 none. When the walk-forward may also pick the current set, it picks it on every day after warm-up. Computed outside the workflow (SQL aggregates, then `research_x2_slate7` locally), because the run never reached this group; the local replay script is not in the repo, and L8 results are in this file only, not in `x2_leads9_out`. The family null has 64 variants against about 52,000 tried in the source.

## Method and limits

- Walk-forward: the first 10 playing days use the current set; after that the grid value with the best cumulative ROI on earlier 2026-27 days is played. The grid can include the current set only where noted.
- Family p: shuffle of the feature within day, maximum t over the variants of the family, computed on a fast approximate slip model (not the full settlement code). Where the source tried more variants than could be rebuilt, p is too kind to the lead, not too harsh.
- Plateau: at least 70% of grid points beat current AND the immediate neighbours are positive with mean at least half the published difference.
- Spot check: 3 slips (2026-10-21 win, 2026-10-24 loss, 2026-10-28 win) checked against raw rows in `x2_settle_legs` and `x2_legs`; all 6 leg results match, legs are playable, and payouts match 3.5 x the two leg multipliers (the third rounded down to 2.17). These are from the UV 2-pick current pool and the L8 pool, not from the other leads.
