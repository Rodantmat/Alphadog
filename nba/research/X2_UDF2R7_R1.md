# X2 UDF2R7 R1: Underdog 2-pick ranked by the final score f2.1, three seasons

2026-12-26. Script: nba/research_x2_udf2r7.py (nba-research-run.yml, script=research_x2_udf2r7.py, run 51947944102). Output table: nba_research.x2_udf2r7_out.

## Verdict: SHADOW ONLY. f2.1 does not replace the baseline rank for the Underdog candidate.

| Question | Answer |
|---|---|
| Are +9.2 and +27.0 reproducible? | Yes (both exact with the stated seeds and ranks) |
| Same pool, three seasons (1.0x legs): f2.1 minus baseline | +11.4 / 0.0 / -0.3 points (24-25 / 25-26 / 26-27). Not reliable |
| Where does the +27.0 come from? | Multiplier main lines (0.89x, 1.12x and so on), which exist only in 2026-27. Untestable on earlier seasons |
| Is f2.1 value over all main lines positive in three seasons? | Yes at today's 3.5x (9.3 / 10.0 / 27.0); as paid -5.4 / 1.3 / 27.0 |
| ROI bar (>30% to Nov 8, >45% after) | Missed: 29.4 and 25.9 |

2026-27 has been read many times before. This run adds 109 cells (62 two-pick cells enter the shuffle test) and 6 SQL proxy rows.

ROI is in percent, [95%] is a day-clustered bootstrap. Unless stated: Lower, top 10, 2-pick Standard, legs once, 34% game cap, seeded random pairs averaged over 200 seeds, today's 3.5x table.

## 1. Reproduction, 2026-27

| Construction | Capped | No game cap |
|---|---|---|
| Wired U1 (stored PORT2 ranks, slate7 seeds) | 9.2 [-3,22] | 11.1 [-3,27] |
| Wired U1 ranked on my own p_adj from raw rows | 6.2 [-8,22] | 8.8 [-7,26] |
| f2.1 value, all main lines, slate7 seeds | 26.3 [7,48] | 21.4 [3,40] |
| f2.1 value, all main lines, my 200 seeds | 27.0 [7,49] | 22.0 |
| slate7 as published | 27.0 | 23.2 |

- My p_adj equals the stored one (max difference 0.0 on 16,676 matched rows; top-10 overlap 98%). The 9.2 to 6.2 gap is that my pool drops ungradable (status N) legs, mostly 1H points+rebounds+assists, which wired U1 keeps as voids. That is sample noise.
- slate7-seed f2.1 gap (26.3 vs 27.0): probably slate7 rounding p_win to 4 decimals (inferred, not tested).

### What differs between the two pools and rankers

| Item | Wired U1 | f2.1 version |
|---|---|---|
| Lines | regular (1.0x) main lines | regular + lower_payout + higher_payout non-alternate main lines |
| Ranker | p_adj | p_win x multiplier (value) |
| Lower legs per day, raw | about 95 | plus about 88 lower_payout and 51 higher_payout |
| Payment | 3.5 | 3.5 x m1 x m2 from the stored quotes |
| Legs with p_adj / p_win | all ranked legs have p_adj | 94.6% have p_adj, about 100% p_win |

- Of 600 f2.1 top-10 legs: 350 have m>1, 145 m<1, 105 m=1. 495 are not in the 1.0x pool. Only 2 lack p_adj, so missing p_adj is not the driver. 76 legs are shared with the baseline top 10.
- Markets, f2.1: steals 116, 1Q points 115, 1Q rebounds 101, 1H points 58, threes 47. Baseline: PRA 150, fantasy 123, 1Q points 90.
- 2026-27 f2.1 legs by multiplier (hit %, flat per-leg ROI): m<1 64.2 / +3.3; m=1 47.5 / -11.1; m>1 55.7 / +18.5.
- Excluded: 1,008 rows with line <= 0 (all double-double) and 85,827 unplayable 2026-27 rows. The DEFECT7 discounted-line rule is PrizePicks only; no Underdog rule beyond special=0 was applied.

## 2. Is f2.1 walk-forward?

Yes in its parameters. The month-M fit uses only legs before M (training n is cumulative: 0 in 2024-10, 22,959 in 2024-11, ... 3,113,898 in 2026-12). F2CHK checked 21/21 counts and a truncation refit (difference 0). No rebuild was needed.

Not clean in other ways:
- The form, ridge 300 and line-history specification were chosen on 2024-12 to 2026-06, so 2024-26 is not pristine for design.
- The baseline injury cut is after the leg's board for 9-11% of 2024-25 and 28-33% of 2025-26 legs (F2CHK); it reaches f2.1 through p_base.
- The dispersion default uses all of 2024-25.
- 2024-26 multipliers are assumed 1.0 (not stored) and there is no playability evidence for those seasons.
- 2024-26 have no multiplier main lines (lower/higher_payout rows are alternates, a dozen or so exceptions on one day). "All main lines" is 1.0x only there.

## 3. Three seasons, top 10

| Ranker / pool | 24-25 | 25-26 | 26-27 | Pooled | As paid (24-25 / 25-26 / pooled) |
|---|---|---|---|---|---|
| f2.1 value, all main lines | 9.3 [-1,19] | 10.0 [-1,20] | 27.0 [7,49] | 12.1 [5,19] | -5.4 / 1.3 / 2.1 |
| same, rank-adjacent pairs | 19.5 [5,34] | 10.4 [-5,26] | 17.7 [-9,46] | 15.3 [6,25] | 3.4 / 1.9 / 4.8 |
| f2.1 p_win, all (today's play_rank order) | 9.2 | 10.0 | -3.7 [-14,7] | 7.8 | -5.4 / 1.3 / -2.3 |
| f2.1 p_win, 1.0x | 9.5 [0,20] | 10.0 [-1,20] | 5.6 [-8,20] | 9.2 [3,16] | -5.2 / 1.3 / -0.9 |
| baseline p_adj, 1.0x (the candidate) | -1.9 [-11,7] | 10.1 [-1,21] | 5.9 [-8,21] | 4.3 [-2,11] | -14.8 / 1.2 / -5.0 |
| baseline p_adj, all main lines | -1.9 | 10.1 | -12.2 [-24,0] | 1.7 | |
| baseline p_adj x m, all | -1.8 | 10.1 | 0.9 [-17,21] | 3.6 | |
| pre-adjustment baseline x m, all | 4.1 | 11.3 | 6.9 | 7.6 | |
| f2.1 probability edge (p_win - break-even) | 9.3 | 10.0 | 25.4 [6,47] | 11.9 | |
| f2.1 latest price, value, all (reference) | 9.3 | 10.0 | 18.4 [0,39] | 10.9 | |
| random legs, all main lines | -5.8 [-9,-3] | -5.3 | -7.0 [-10,-4] | -5.7 | -18.2 / -12.7 / -14.3 |
| random legs, 1.0x | -5.7 | -5.3 | -3.6 | -5.2 | |

f2.1 value, all: development 11.5 [3,20], validation 3.3 [-11,21]; 2026-27 to Nov 8 29.4 [-5,66], from Nov 9 25.9 [2,50].

### Paired day-level difference, f2.1 minus baseline (ROI points)

| Comparison | 24-25 | 25-26 | 26-27 | Pooled |
|---|---|---|---|---|
| f2.1 p_win 1.0x minus p_adj 1.0x (only like-for-like test) | 11.4 [-1,23] | 0.0 [-13,13] | -0.3 [-15,15] | 4.9 [-3,12] |
| f2.1 value all minus p_adj 1.0x (the replacement question) | 11.1 | -0.1 | 21.2 [-2,45] | 7.8 [0,16] |
| f2.1 value all minus p_adj all | 11.1 [-1,22] | -0.1 [-12,13] | 39.3 [20,59] | 10.4 [2,18] |
| f2.1 value all minus p_adj x m all | | | 25.7 [7,45] | 8.5 [1,16] |

Validation window, value all minus p_adj all: -6.9. Rank-adjacent, value all minus p_adj 1.0x: 21.0 / -2.3 / 23.2 / 11.3.

### Per leg, top 10 (hit % / flat ROI %)

| Pool | 24-25 | 25-26 | 26-27 |
|---|---|---|---|
| f2.1 1.0x | 55.4 / 3.7 | 56.2 / 5.1 | 55.2 / 3.3 |
| p_adj 1.0x | 54.6 / 2.2 | 56.2 / 5.1 | 55.8 / 4.3 |
| f2.1 value all | 55.2 / 3.3 | 56.1 / 5.0 | 56.3 / 9.7 |

### Proxy: does value ranking over multiplier legs add anything before 2026-27?

Alternate ladders carry captured or price-derived multipliers in earlier seasons. This is a direct SQL query, not part of the script: x2_legs join x2_settle_legs and x2_final2_scores (app=1, Lower), playable not false, line>0, mult>0, line types regular/lower_payout/higher_payout, ungradable dropped, best p_win x m per player, top 10 a day, flat per-leg ROI. "Main only" drops is_alt.

| Pool | 2024-25 hit / ROI | 2025-26 hit / ROI |
|---|---|---|
| alternates included | 55.0 / 6.25 | 56.6 / 4.72 |
| alternates included, m 0.9-1.3 | 55.6 / 6.51 | not kept (ROI 3.61) |
| main only | 55.2 / 3.35 | 56.1 / 5.04 |

About +2.9 points per leg in one season and -0.3 in the other. These are alternate lines, not the 2026-27 multiplier main lines, so this is not a test of the +27.

## 4. Neighbours and controls

### Top N (slips/day for f2.1 value all: 1.8 / 2.6 / 2.9 / 3.6 / 4.7 / 6.7)

| Ranker, season | 5 | 8 | 10 | 12 | 15 | 20 |
|---|---|---|---|---|---|---|
| f2.1 value all 24-25 | 6.6 | 8.8 | 9.3 | 5.3 | 4.8 | 3.5 |
| f2.1 value all 25-26 | 10.9 | 10.4 | 10.0 | 8.9 | 8.5 | 10.2 |
| f2.1 value all 26-27 | 23.3 | 25.0 | 27.0 | 26.2 | 21.8 | 11.8 |
| f2.1 value all pooled | 10.8 | 11.7 | 12.1 | 9.8 | 8.9 | 7.6 |
| p_adj 1.0x 24-25 | -2.6 | -5.1 | -1.9 | 0.7 | 1.0 | 0.9 |
| p_adj 1.0x 25-26 | 14.1 | 9.1 | 10.1 | 8.0 | 6.4 | 4.7 |
| p_adj 1.0x 26-27 | 9.5 | 8.1 | 5.9 | 11.3 | 5.3 | 9.3 |
| p_adj x m all 26-27 | -17.1 | -4.4 | 0.9 | 8.9 | 3.8 | 5.6 |
| f2.1 p_win all 26-27 | -11.6 | -10.7 | -3.7 | -4.0 | -7.0 | -6.3 |

Random legs, every N: -2.4 to -9.

### Other variants (24-25 / 25-26 / 26-27 / pooled)

| Variant | f2.1 value all | f2.1 p_win 1.0x | p_adj 1.0x |
|---|---|---|---|
| no game cap | 7.3 / 7.9 / 22.0 / 9.6 | 7.7 / 8.4 / 4.1 / - | 0.0 / 10.4 / 8.5 / - |
| legs used twice | 5.9 / 10.0 / 26.2 / 10.7 | 6.1 / 10.0 / 8.1 / 8.1 | -0.1 / 9.9 / 14.5 / 6.3 |
| 3-pick Flex | -0.1 / 1.8 / 24.2 / 4.3 | 0.4 / 2.8 / 1.4 / 1.6 | -5.4 / -1.0 / 0.3 / -2.6 |
| Higher (MORE) side | -2.1 / -3.5 / -40.3 / -7.9 | -2.2 / -3.6 / -8.6 / -3.7 | -8.2 / -6.3 / 1.8 / -6.0 |

- Random: 3-pick Flex -14.4 / -10.3 / -17.4; Higher 2-pick -16.7 / -17.5 / -25.8.
- Warning: high-multiplier Higher legs hit 34.2% against a 41.5% break-even. f2.1 is badly overconfident there. The Lower-side gain should not be assumed to be calibrated either.

## 5. Multiplicity (500 within-day outcome shuffles, 2026-27, f2.1 value all)

| Null | Null mean | Observed | p | Family-wise p (62 two-pick cells) |
|---|---|---|---|---|
| shuffle within day | +11.9 | 26.3 | 0.07 | 0.55 |
| shuffle within day x multiplier band | -5.9 (95th pct 7.3) | 25.9-26.3 | 0.000 | 0.04 |

The day-only shuffle is biased for a multiplier pool (it moves outcomes across prices), so the price-band null is the right one. Rank-adjacent cell under it: 18.1, p 0.028, family-wise 0.22. Family-wise p for f2.1 1.0x: 24-25 0.06, 25-26 0.05, pooled 0.01; p_adj 1.0x pooled 0.09-0.23.

## 6. Risk, frozen rule: f2.1 value, all main lines, top 10, $2 (average over random pairings)

| Season | Slips/day | ROI [95%] | Profit $ | Max DD $ | Bootstrap DD95 $ | Losing-day runs 1st/2nd | Losing days % | Drought days excl/incl one-game days | Worst day $ | Bankroll $ |
|---|---|---|---|---|---|---|---|---|---|---|
| Legs once | | | | | | | | | | |
| 24-25 | 2.92 | 9.3 [-1,19] | 100 | 56 | 100 | 6/5 | 46 | 5/21 | -10 | 400 |
| 25-26 | 2.87 | 10.0 [-1,20] | 108 | 60 | 102 | 7/5 | 47 | 6/17 | -10 | 408 |
| 26-27 | 3.00 | 27.0 [7,49] | 97 | 28 | 61 | 4/3 | 44 | 3/14 | -9 | 245 |
| 26-27 to Nov 8 | 3.05 | 29.4 [-5,66] | 34 | 17 | 52 | 3/2 | 42 | 2/14 | -9 | 209 |
| 26-27 from Nov 9 | 2.98 | 25.9 [2,50] | 63 | 26 | 76 | 4/2 | 44 | 3/3 | -8 | 304 |
| Pooled | 2.91 | 12.1 [5,19] | 305 | 68 | 87 | 7/6 | 46 | 6/31 | -10 | 348 |
| Legs twice | | | | | | | | | | |
| 24-25 | 4.80 | 5.9 [-5,17] | 104 | 88 | 172 | 6/5 | 47 | 4/21 | -19 | 688 |
| 25-26 | 4.77 | 10.0 | 181 | 98 | 155 | 7/5 | 48 | 5/17 | -20 | 620 |
| 26-27 | 5.12 | 26.2 [6,49] | 161 | 40 | 84 | 5/3 | 43 | 3/14 | -18 | 337 |
| 26-27 to Nov 8 | 5.05 | 24.4 [-12,64] | 47 | 26 | 76 | 3/2 | 43 | 2/14 | -15 | 306 |
| 26-27 from Nov 9 | 5.15 | 27.0 [2,53] | 114 | 39 | 96 | 5/3 | 44 | 2/2 | -16 | 386 |
| Pooled | 4.83 | 10.7 [3,19] | 447 | 108 | 144 | 7/6 | 47 | 5/31 | -20 | 576 |

- Bankroll = max(DD, DD95) / 0.25.
- As paid, once: 24-25 -5.4% ($-58, DD 90, DD95 172, bankroll 688); 25-26 1.3% ($14, DD 89, bankroll 556); pooled 2.1% [-4,9] ($53, DD 132, bankroll 529).
- As paid, twice: 24-25 -8.2% (DD 172, bankroll 1184); 25-26 1.5% (bankroll 884); pooled 1.0% (DD 253, bankroll 1010).
- Rank-adjacent, once: ROI 19.5 / 10.4 / 17.7 / 15.3; max DD 41 / 105 / 26 / 105; losing runs 5/4, 7/6, 3/3, 7/6.

Baseline candidate for comparison (p_adj 1.0x, legs once, today's table):

| Season | ROI | Max DD $ | Losing-day runs | Losing days % | Drought | Bankroll $ |
|---|---|---|---|---|---|---|
| 24-25 | -1.9 | 86 | 7/5 | 49 | 6 | 600 |
| 25-26 | 10.1 | 56 | 6/5 | 47 | 6 | 416 |
| 26-27 | 5.9 | 31 | 5/4 | 48 | 4 | 480 |
| Pooled | 4.3 | 97 | 8/6 | 48 | 7 | 460 |

## 7. Shadow wiring definition

Source: nba_research.x2_daily_final2.

1. game_date = D, app='underdog', side='U', pre_tip, line > 0.
2. play_ok (side_status 1, special 0, not prediction market, not alternate, snapshot before tip).
3. Drop ungradable markets (1H combos, such as 1h_pts_+_rebs_+_asts).
4. Order by p_win x mult DESC, then name_key, prop, line. Do NOT use play_rank: it orders by p_win alone, which made -3.7 in 2026-27.
5. One leg per player, top 10.
6. 2-pick Standard, $2. Seeded random pairs (seed = md5(rule, date)), different games and teams, each leg once.
7. Per game at most max(1, floor(0.34 x slips)) on days with 3+ games; take ranks 11-20 only when the cap blocks.
8. Store the live multiplier and require the quoted payout to equal 3.5 x m1 x m2.
9. Fail loudly if play_ok is NULL.

**Blocking problem found.** On 2026-12-25, the only live pre-tip slate in x2_daily_final2 (663 Lower rows, snapshot 16:35, tip 17:00), side_status, special, prediction_market and play_ok were all NULL, so play_rank had 0 rows. x2_legs for that date has side_status now (663 open). Anything wired on play_ok would have produced nothing that day. Check when the playability step runs. Not changed (production is read-only).

On the 12-23 replay (not pre-tip), this definition and the research construction share 9 of the 10 legs.

## 8. Spot checks against raw x2_legs and x2_settle_legs (all pass)

| Date | Leg 1 (actual, result) | Leg 2 (actual, result) | Net $ |
|---|---|---|---|
| 2024-12-04 | Harden points U25, 1.0x (5, W) | Okongwu rebounds U6.5, 1.0x (6, W) | +5.00 |
| 2025-12-01 | Kevin Porter points U13.5 (30, L) | Mobley blocks U1.5 (2, L) | -2.00 |
| 2026-12-01 | Zubac 1Q rebounds U2.5, 1.12x (4, L) | Antetokounmpo 1H points U15.5, 0.89x (14, W) | -2.00 |

The script also checks its vectorised payouts against the settlement function on every slip.

## 9. Not done or not provable

- The multiplier main-line effect cannot be tested before 2026-27.
- No playability evidence in 2024-26; 2024-26 assume 1.0x.
- Whether Underdog accepts, or limits, 2-picks made mostly of 1Q, 1H and steals legs at these multipliers is unproven.
- No rebuild of f2.1 without the design choices made on 2024-26, or with an earlier injury cut.

## 10. What would change the verdict (testable on stored data)

A score ranked over multiplier main lines needs its own calibration check by multiplier band and side. The Higher side already fails it. The existing 2026-27 rows allow that now; they do not give a second season.
