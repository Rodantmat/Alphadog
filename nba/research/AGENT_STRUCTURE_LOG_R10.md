# AGENT STRUCTURE LOG R10 (slip structure-finder, round 10, 2026-12-22)
Engine: nba/research_structure_r10.py (imports r9 -> r8 -> r7 -> r6; no production file touched, final_slips_build.py not edited). Tables: nba_research.x_structure_r10_lines / x_structure_r10_cells / x_structure_r10_series (runs r10ele, r10lift, r10sf, r10stk; r10smoke = LIMIT=3 smoke test). Pointers: R9 = AGENT_STRUCTURE_LOG_R9.md, R8 = AGENT_STRUCTURE_LOG_R8.md.
Window Jan 1 - Dec 21 2026 (154 regular days, playoffs 04-14..06-30 skipped; H1 = 25/26 = Jan-Apr13, H2 = 26/27 = Jul 1-Dec 21), 1u/slip unless stated, deflated = raw ROI - 8 pts, boot90 = 7-day block bootstrap.

## What changed vs R9 (and why the numbers are comparable)
1. legs_graded_live (UD 9,796 graded + 301 void legs; PP 5,804 regular graded + 167 void, 2026-12-17..12-21) is UNIONED into the raw legs. Live voided rows (void_reason no_game_row, 3.0% of UD legs) replace the board-void rows for those dates (no double counting). Sanity: live UD lower_payout mean hre .554 / hit .545 vs Nov15-Dec16 .530 / .521, regular .487/.498 vs .497/.496: same population.
2. Qualification is a strict MONTHLY walk-forward snapshot (all days before the month starts). That means every December day (including 12-10..12-21) is qualified on data <= Nov 30: the extension adds only the 5 new evaluation days (12-17..12-21) and does not change any earlier day. Result: R9 numbers reproduce almost exactly (UDBR+UDHR P3L2G6 R9 +18.3 / R10 +18.2; 25/26 +19.3 both; 26/27 +16.2 -> +16.1).
3. NEW daily-refresh variant "D": December qualification snapshot = all graded days before the day itself (what the live builder sees when it unions legs_graded_live). Reported next to the monthly variant "M" (R9-comparable). M and D differ only inside December.
4. Hold-out discipline: sets frozen exactly as chosen in R9 (T, RK, keys, caps). Hold-out = 12-10..12-21 (11 game days: no games 12-11) and the 5 newest days 12-17..12-21. HONEST CAVEAT: R9 selected on data through 12-16, so 12-10..12-16 were selection-visible; only 12-17..12-21 (5 days) is untouched. For new LIFT candidates the selection window was cut at 12-09, so 12-10..12-21 is a true hold-out for them.
5. The hold-out is statistically tiny: UD primary 33-36 slips on 11 days; a day-bootstrap 90% interval for the primary set is [-35, +156] (M) / [-33, +64] (D). It can only reject disasters, not confirm +18%.

## Task 1: extended-history re-run, strict rule (ROI>0 in 25/26 AND 26/27, >=60 slips)
Monthly (M, R9-comparable) / daily-refresh (D) in one row where they differ. spd = slips per bet day. 25/26 | 26/27 | 26/27 to 12-09.
| set | spd | slips | ROI (defl) | 25/26 | 26/27 | strict M / D | read |
| UDBR (2Px2+4Fx1 T.55 sr) | 2.88 | 444 | +15.5 (+7.5) | +13.9 | +18.5 / D +16.4 | PASS / PASS | holds |
| UDHR (rav_hand_shr) | 2.88 | 443 | +21.8 (+13.8) | +23.9 | +18.0 / D +16.4 | PASS / PASS | holds |
| UDBR+UDHR P3L2G6 | 3.50 | 539 | +18.2 (+10.2) | +19.3 | +16.1 / D +13.0 | PASS / PASS | holds (primary) |
| UDBR+UDHR P2L2G5 | 3.45 | 531 | +18.5 (+10.5) | +20.0 | +15.5 / D +12.3 | PASS / PASS | same |
| UDBR+UDHR P4L3G8 | 4.80 | 739 | +19.2 (+11.2) | +19.9 | +18.0 / D +14.7 | PASS / PASS | looser caps = +1.3 slips/day |
| UDBR T.53 / T.57 plateau | 2.97 / 2.79 | 458 / 324 | +7.9 / +25.9 | -6.0 / +23.6 | +30.8 / +41.2 | FAIL / PASS | T.53 cliff (25/26 negative): plateau only above T.55 |
| UDBR+4Fx2 T.54 RK3 | 4.56 | 703 | +16.6 (+8.6) | +16.4 | +17.2 / D +14.7 | PASS / PASS | R9 shadow still passes |
| UDBR+UDHR+4Fx2 P3L2G6 | 4.69 | 722 | +20.1 (+12.1) | +20.2 | +19.8 / D +16.6 | PASS / PASS | R9 shadow still passes |
| UD-threes 2Px2 T.55 | 1.81 | 192 | +17.2 (+9.2) | +15.3 | +21.8 | PASS / PASS | passes but ZERO slips in 12-10..21 (family pool dried up in Dec); +threes P3L2G6 spd 4.0, +19.3 |
| UD-defense 2Px2 T.55 | 1.89 | 229-232 | +13.3 (+5.3) | +4.5 | +37.7 | PASS / PASS | H1 only +4.5, boot90 [-5.5,+33.3]: weak |
| UD-core4 Under 2Px2 | 1.95 | 277 | -3.4 | -5.8 | +1.7 | FAIL / FAIL | reject |
| PP4Fx3 T.55 | 2.91 | 440 | +2.7 | -1.8 | +10.7 | FAIL / FAIL | reject |
| PP4Fx3 T.57 | 2.24 | 318 | +10.2 (+2.2) | +13.2 | +1.3 / D +4.7 | PASS / PASS | thin (26/27 +1..+5), boot90 [-6,+26] |
| PP4Fx3 T.59 | 1.33 | 72 | +26.4 | +7.8 | +41.2 | PASS (pre-12-10 fail) / PASS | 72 slips, not a plateau |
| PP5Fx3 T.55 | 2.73 | 399 | +2.0 | +2.5 | +0.8 / D +11.1 | PASS / PASS | ROI ~0, 77% losing days, DD 80u: reject |
| PP5Fx3 T.57 | 1.50 | 185 | +18.4 (+10.4) | +24.0 | +3.5 / D -2.6 | PASS / FAIL | 26/27 flat; fails under daily refresh |
| PP5Fx3 T.59 | 1.40 | 35 | +46.9 | +109 | +10.0 / D -22.2 | n<60 | too few |
| PP3Px3 T.57 | 2.67 | 398 | +8.8 (+0.8) | +13.8 | -2.4 / D +8.7 | FAIL / PASS | flips with variant: reject |
| PP6Fx3 T.57 (lottery) | 1.21 | 117 | +32.1 (+24.1) | +37.6 | +17.5 | PASS / PASS | 84% losing days, run 21: lottery only |
Answer: UDBR, UDHR and UDBR+UDHR P3L2G6 hold on the extended history in both variants. Of the R9 shadow sets, UD 4Fx2 T.54, UD-threes and UD-defense still pass the strict rule; PP4F T.57 passes thinly (26/27 +1..+5), PP5F T.57 passes only in the monthly variant (-2.6 in 26/27 under daily refresh), PP3P T.57 passes only in the daily variant, PP core4 fails. The strict rule is a minimum, not evidence of edge: no PP set has a boot90 lower bound above 0 anywhere.

## Task 2: frozen hold-out 12-10..12-21 (11 days) and last 5 days (12-17..12-21), with 12-22 live rows
ROI at 1u, slips in brackets. M = monthly snapshot (R9 logic), D = daily refresh (live-like).
| set | HO M | HO D | last5 M | last5 D | day-bootstrap 90% HO (M / D) | winning days (M) |
| UDBR | +45.7 (30) | +20.0 (28) | +15.7 (13) | -0.5 (10) | [-35,+133] / [-32,+75] | 4/11 |
| UDHR | +33.9 (29) | +31.8 (28) | +17.0 (12) | -10.5 (10) | [-40,+114] / [-33,+107] | 4/11 |
| UDBR+UDHR P3L2G6 | +57.3 (33) | +15.6 (36) | +15.7 (13) | -17.1 (12) | [-35,+156] / [-33,+64] | 4/11 (D 5/11) |
| UDBR+4Fx2 | +25.6 (42) | +8.4 (41) | +17.0 (18) | +22.4 (14) | [-41,+97] / [-40,+57] | 4/11 |
| UDBR+UDHR+4Fx2 P3L2G6 | +45.0 (41) | +14.0 (44) | +17.0 (18) | +7.1 (16) | | |
| UD-threes | no slips | no slips | - | - | - | - |
| UD-defense | no slips | +20.9 (3) | - | +20.9 (3) | - | - |
| PP4Fx3 T.57 | -3.7 (27) | +3.2 (31) | -36.4 (11) | -21.4 (14) | [-33,+31] / [-31,+41] | 1/11 (D 3/11) |
| PP5Fx3 T.57 | +2.0 (20) | -19.1 (22) | +20.0 (7) | -13.3 (9) | [-32,+32] / [-34,-3] | 3/10 |
| PP3Px3 T.57 | +12.5 (32) | +27.3 (33) | -40.0 (15) | -20.0 (15) | | |
| PP6Fx3 T.57 | -48.8 (16) | -29.0 (20) | -65.0 (4) | -40.0 (7) | | lottery miss |
| UDBR+UDHR+PP4F P3L2G6 | +29.9 (60) | +13.3 (65) | -8.2 (24) | -12.7 (24) | | |
Day-by-day UD primary (M): 12-10 -3.0u (3 slips), 12-12 +16.6u (4), 12-13 -3.0u (4), 12-14 -1.9u (4), 12-15 +4.2u (2), 12-16 +4.0u (3), 12-17 -2.0u (2), 12-18 -1.0u (3), 12-19 -2.0u (2), 12-20 -2.0u (3), 12-21 +9.0u (3). The whole M hold-out profit comes from two days (12-12, 12-21).
12-22 live rows (nba_score.final_slips, read-only; status pending, not scorable yet): UD UD2_1..UD2_3 (S2) stake 0.30; PP PP5_1..PP5_3 (F5) stake 0.40; no UD4 / threes / PP4 rows. For 12-17..12-21 the live builder wrote UD2 x3 (+UD4 on 12-18, 12-20, 12-21), PP5 x3, and on 12-21 UD4, UD4_1/2, UV1-UV6, FL4/FL5, SL4/SL5, BT4, P2: ALL still pending in final_slips, so live results cannot be placed next to the engine yet. FLAG: live stakes were 1.00u on 12-19..12-21 and 0.50u on 12-18 (UD) / 0.40u (PP), above the 0.3u (UD) and <=0.1u (PP) stake this study supports.
Verdict: no set is falsified by 11 days; the PP 4F/5F/6F sets have the weakest hold-out (each negative in at least one variant: PP4F -3.7 in M, PP5F -19.1 in D, PP6F -29..-49 in both), UD sets are positive in both variants over the 11 days but the interval is +-60 pts wide. The M-vs-D swing (UDBR+UDHR +57 vs +16) shows how much a few December qualification differences move an 11-day sample.

## Task 3: slip-count lift (stage LIFT, 233 evaluable candidates; selection on data <= 12-09 only)
Universe: UD chained after UDBR on the placeable-rank board (3F x1-3 RK4-6 T.52-.58, 5F x1-2 RK5-7, 6F x1 RK6-7, 4F x1-3 RK3-5, 2P x1-3 RK4-6 T.54-.58; per-family 2P x1-2 and 3F x1 for threes/threesU/reboundsU/stealsU/stocksU/blocksU/defenseU/under3/under4 at T.53-.57) = 193 cells; PP regular lines independent (2P/3P/3F/4F/5F/6F x1-3 at T.55/.57/.59) = 54 cells. Exposure caps: chain mode (cap 2 per player/day, <=1 shared player between slips) plus P3L2G6 / P4L3G8 on the combined portfolio.
Selection rule (pre-registered): positive in 25/26 AND 26/27-to-12-09 with >=60 slips before 12-10. 46 of 233 pass. Hold-out check of those 46: only 9 are positive in 12-10..12-21; slip-weighted hold-out ROI of the 46 = -19.7% vs -5.9% for all 233 candidates. Selection did not predict the hold-out (lottery structures 5F/6F dominate the passers, n 7-12 slips in the hold-out, so this is noisy but the sign is against selection).
Structure-group summary (all T/RK cells, ROI full window): UD 3F mean -6.5 (1 of 36 cells pass strict) | UD 5F mean -10.8 (2/18) | UD 6F mean +2.9 (2/4, lottery) | UD 4F mean +4.6 (6/27) | UD 2P marginal mean -3.9 (5/27) | family 2P mean +6.5 (11/46) | family 3F mean +2.0 (4/21) | PP 2P mean -4.7 (0/9) | PP 3P mean +5.3 (2/9) | PP 3F mean -5.4 (0/9) | PP 4F +13.0 (4/9) | PP 5F +23.1 (4/9) | PP 6F +3.0 (5/9).
Best preselected per structure family (selection through 12-09; all PASS strict on the extended window except where marked):
| source | spd | slips (pre) | pre-12-09 ROI | 25/26 | 26/27 to 12-09 | plateau | hold-out 12-10..21 | full ROI (defl) | boot90 | placebo pct (4 seeds) | verdict |
| UD 4Fx2 RK3 T.54 | 1.9 | 247 | +20.7 | +20.1 | +22.4 | 1/2 | -24.8 (12) | +18.5 (+10.5) | [-1.7,+39.7] | 100 (real +18.5 vs p95 +10.2) | SHADOW; lone T.52 cell +8.5, hold-out negative |
| UD 4Fx3 RK3 T.54 | 2.8 | 363 | +19.0 | +20.1 | +14.9 | 1/2 | -29.8 (15) | +17.0 (+9.0) | [+2.4,+32.5] | 100 | SHADOW (same family as 4Fx2) |
| FAM defenseU 3Fx1 T.53 | 1.0 | 84 | +11.8 | +14.4 | +2.9 | 1/1 | -12.8 (2) | +11.2 (+3.2) | [-10,+31] | 100 (vs p95 +4.9) | SHADOW, n 84, 26/27 +2.9 |
| FAM defenseU 2Px1 T.53 | 1.0 | 110 | +10.9 | +6.6 | +24.1 | 1/1 | -8.8 (5) | +10.1 (+2.1) | [-10.5,+31] | 50 | REJECT as evidence (placebo median) |
| FAM under3 3Fx1 T.53 | 1.0 | 115 | +10.6 | +12.3 | +4.0 | 1/1 | -51.9 (4) | +8.5 (+0.5) | [-9,+24] | 75 | REJECT (fails strict extended: 26/27 -4.0) |
| FAM stealsU 2Px1 T.53 | 1.0 | 68 | +9.6 | +6.0 | +15.4 | 1/2 | none | +9.6 (+1.6) | [-12.5,+32] | 50 | REJECT (n 68, placebo 50) |
| UD 5Fx1 RK7 T.52 / 6Fx1 RK7 T.52 | 1.0 | 138 | +36.9 / +49.9 | +23.8 / +52.3 | +65.8 / +44.3 | 0/1 | -47 / -66 (n 9/7) | +31.8 / +44.2 | [-9,+74] / [-21,+119] | - | LOTTERY: 70-83% losing days, hold-out negative |
| PP 3Px1 T.57 | 1.0 | 138 | +15.2 | +19.4 | +6.7 | 0/2 | +90.9 (11) | +20.8 (+12.8) | [-11,+55] | - | SHADOW; isolated T cell (T.55/.59 not positive), 79% losing days |
| PP 5Fx3 T.57 / 4Fx3 T.57 | 1.5 / 2.2 | 165 / 291 | +20.4 / +11.5 | +24.0 / +13.2 | +4.5 / +3.8 | 1/2, 0/2 | +2.0 / -3.7 | +18.4 / +10.2 | [-4,+42] / [-6,+26] | 100 (placebo -33, uninformative: PP placebo is far below zero, the real ROI is mostly the PP Flex payout shape) | SHADOW at <=0.1u |
| PP 6Fx1/3 T.57 | 1.0-1.2 | 90-101 | +45..+59 | +38..+45 | +84..+166 | 1/2 | -63 / -49 | +32..+50 | [-26,+118] | - | LOTTERY 0.05u only |
PP Power 2-3 picks: 2P cells 0/9 strict, mean -4.7; 3Px3 T.57 +8.8 (M) fails 26/27 in M; no robust Power source.
Combination under exposure caps (paired block-bootstrap vs primary UDBR+UDHR P3L2G6 +18.2 ROI, 3.50 spd):
| portfolio | caps | spd | slips | ROI (defl) | 25/26 | 26/27 | delta ROI vs primary [90%] | P(delta>0) | losing days | run | max DD 1u |
| primary UDBR+UDHR | P3L2G6 | 3.50 | 539 | +18.2 (+10.2) | +19.3 | +16.1 | - | - | 56% | 6 | 18.5u |
| + UD 4Fx2 RK3 T.54 | P3L2G6 / P4L3G8 | 3.55 / 5.14 | 546 / 791 | +18.3 (+10.3) / +17.5 (+9.5) | +18.4 / +17.5 | +18.1 / +17.5 | +0.1 [-1.6,+2.2] / -0.7 [-6.5,+5.1] | .48 / .41 | 56% / 58% | 6 / 7 | 18.5 / 21.7u |
| + FAM defenseU 3Fx1 | P3L2G6 / P4L3G8 | 3.64 / 5.08 | 560 / 783 | +18.4 / +18.8 (+10.8) | +20.1 / +19.7 | +15.2 / +17.2 | +0.2 [-1.4,+2.0] / +0.6 [-5.2,+6.6] | .57 / .55 | 56% / 57% | 6 / 7 | 18.4 / 20.7u |
| + FAM defenseU 2Px1 | P3L2G6 / P4L3G8 | 3.68 / 5.16 | 567 / 795 | +17.6 / +19.2 (+11.2) | +18.4 / +19.2 | +16.0 / +19.2 | -0.6 [-2.7,+1.5] / +1.0 [-5.5,+7.6] | .31 / .59 | 55% | 6 / 7 | 18.3 / 28.1u |
| + FAM under3 3Fx1 | P3L2G6 / P4L3G8 | 3.60 / 5.03 | 555 / 774 | +19.0 / +19.7 (+11.7) | +20.7 / +20.6 | +15.5 / +17.9 | +0.7 [-1.1,+2.8] / +1.5 [-4.5,+7.7] | .72 / .64 | 56% | 6 / 7 | 16.9 / 21.2u |
| + FAM stealsU 2Px1 | P3L2G6 / P4L3G8 | 3.60 / 4.99 | 554 / 769 | +16.8 / +18.8 | +17.8 / +19.4 | +14.8 / +17.5 | -1.4 [-3.4,+0.5] / +0.5 [-5.3,+6.5] | .12 / .54 | 56% | 7 | 18.5 / 21.2u |
| + all five picks | P3L2G6 / P4L3G8 | 3.92 / 5.70 | 603 / 878 | +16.9 (+8.9) / +16.1 (+8.1) | +17.9 / +16.7 | +14.9 / +14.7 | -1.3 [-5.2,+2.5] / -2.1 [-9.3,+4.9] | .28 / .30 | 55% / 56% | 7 | 19.4 / 22.9u |
| + PP4Fx3 T.57 | P3L2G6 | 5.03 | 774 | +15.6 (+7.6) | +16.9 | +12.8 | (M) hold-out +29.9 / D +13.3 | | 53% | 7 | 25.4u |
Slips/day answer: evidence-grade ceiling stays ~3.5 UD slips/day (UDBR+UDHR). Loosening caps to P4L3G8 or adding any single extra source lifts the count to ~5.0-5.7 slips/day at the SAME ROI (+16..+20 raw, deflated +8..+12) with paired delta ROI indistinguishable from 0 (CI +-5 pts); the extra slips are more of the same edge or noise, not a new independent source, and they raise p95 DD (hc, 0.3u: 15.4u -> 21.5u). PP adds slips (spd 5.0-5.2) at lower ROI (+15.5, defl +7.5). No structurally different source is positive in both seasons AND survives a clean hold-out; the 6-30 slips/day target is not supported by the data: honest range 3.5 (evidence) to ~5 (same-edge, looser caps, shadow).
Marginal sources REJECTED: UD 3F (36 cells, mean -6.5), UD 5F (mean -10.8; the passers are single-cell lotteries, and two of the pre-12-09 passers already fail on the extended window with 26/27 -17.0 and -0.2), UD marginal 2P, family 2P for rebounds/stocks/threes (no hold-out slips or 26/27 fade), PP Power 2P (mean -4.7) and PP 3F (mean -5.4).

## Sleeper / Fliff 3-4 pick sets (stage SF; own-board history 2026-10-20..12-21 only; 25/26 UNTESTABLE; payouts unconfirmed)
Builder cell T.55 RK5 ROI / slips / hold-out(12-10..21): Sleeper (published support table, own-mult in brackets): 2P x1 +11.1 (+10.0) n54 HO -10.0 | 3P x1 +30.6 (+26.9) n49 HO -100 (n6) | 4P x1 -6.5 (-13.0) n46 HO -100 | 3F x1 0.0 (-1.6) n49 | 4F x1 -16.3 (-20.1) | x2 versions: 2P +11.4, 3P +23.9, 4P +10.7, 3F +1.7, 4F -5.3, hold-out -33..-100. Fliff (PP Flex proxy): 2P x2 +14.3 (HO -33.3) | 3P x2 +23.9 (HO -72.7) | 4P x2 -1.4 | 3F x2 +1.1 | 4F x2 0.0. Grid means: Sleeper 3P +15.6, 4P +16.4 (x1 table), 2P +3.8, 3F -3.8, 4F -1.0; Fliff 3P +15.6, 4P +17.2, 4F +13.6, 3F -5.0. Cell-to-cell spread is -23..+50 at n 45-105 slips and the 3P/4P Max hold-outs are -72..-100: every figure is variance at this n. No both-season test is possible. Verdict: SHADOW (needs the real in-app table; unchanged from R9). The live builder wrote SL4/SL5/FL4/FL5 on 12-21: they are unsupported by this evidence.

## Task 4: pool-depth staking, hre scaler (stage STK, rolling 30 bet-day percentile, 149 -> 154 regular days) and final stake table
Confirmation on extended data (profit difference vs flat stake with the same average stake, units over the window; block bootstrap):
| rule | UDB | UDH | UDBR | UDHR |
| depth >= median ? .5 : .3 | +2.5 (P .72) | +4.4 (.85) | +2.9 (.76) | +2.3 (.71) |
| scaler x[.6,1.5] by mean hre | +7.2 [+0.6,+13.8] P .96 | +8.9 [+3.8,+14.0] P 1.00 | +5.2 [-1.0,+11.5] P .91 | +7.7 [+3.2,+12.3] P 1.00 |
| scaler by depth | -0.3 | +6.8 | +2.0 | +6.7 |
| scaler by mm | -4.6 | -3.2 | -8.6 (P .01) | -3.0 |
| composite | +0.8 | +4.2 | -0.5 | +3.8 |
| inverse depth control | -0.7 | -12.4 (P 0) | -1.5 | -10.4 (P 0) |
The mean-hre scaler stays the only consistently positive scaler (R9 +3.9..+7.4 -> R10 +5.2..+8.9, P>0 .91-1.00, DD p95 at equal average stake 8.3-11.1u vs 9.5-12.2u flat; Spearman(day ROI, mean hre) +.10..+.20, boot90 lower bound >=0 in all four sets). Depth rule is half as strong; do not scale by mm; thin days are not worse (unchanged).
Final stake table (flat stake; 100-day block bootstrap; hc = 8-pt haircut per slip; DD budget = 20u hc p95; evidence cap by tier):
| set | recommended stake | DD p95 raw/hc @ that stake | drought p95 raw/hc | losing-day run p95 | P(100d<0) raw/hc | median 100d raw/hc | basis |
| UDBR | 0.3u (0.4 fits DD only) | 12.3/15.8u | 81/96d | 8 | 7%/24% | +13.5/+6.6u | DD budget |
| UDHR | 0.3u (0.4 fits: 16.4u hc) | 9.5/12.3u | 66/86d | 8 | 2%/11% | +18.7/+11.8u | DD budget, evidence tier A |
| UDBR+UDHR P3L2G6 (PRIMARY) | 0.3u flat, or 0.18-0.45u by mean-hre scaler (avg 0.30u) | 11.6/15.4u | 70/92d | 9 | 3%/16% | +19.3/+10.9u | scaler SHADOW until 30 live graded days |
| UDBR+UDHR P4L3G8 (+all picks) | 0.2u (0.3u hc DD 21.5u exceeds budget) | 10.2/14.3u @0.2 | 68/94d | 9/11 | 3%/17% | +18.4/+9.2u @0.2 | shadow-grade slips |
| UDBR+UDHR+4Fx2 T.54 P3L2G6 | 0.2u | 8.5/11.6u | 63/87d | 8/11 | 2%/11% | +18.4/+11.1u | shadow (selected in-sample) |
| UD-threes 2Px2 | 0.1u | 2.7/3.5u | 79/96d | 9 | 7%/22% | +3.2/+1.7u | shadow, 0 slips in Dec |
| PP4Fx3 T.57 | 0.1u | 4.1/5.2u | 96/100d | 13/16 | 21%/43% | +2.2/+0.5u | shadow: hc expectation ~0 |
| PP5Fx3 T.57 | 0.1u | 3.0/3.7u | 88/97d | 16/18 | 11%/24% | +2.8/+1.6u | shadow, daily-refresh 26/27 negative |
| PP3Px3 T.57 | 0.1u (DD fits 0.2u) | 6.5/8.0u | 98/100d | 13/15 | 27%/48% | +2.4/+0.3u | shadow weak, flips by variant |
| PP6Fx3 T.57 lottery | 0.05-0.1u | 5.0/5.7u | 98/100d | 31 | 19%/26% | +3.7/+2.7u | lottery, run 21 days |
| Sleeper / Fliff / Betr | 0 | - | - | - | - | - | no confirmed payout table / no history |
Drought = days below the high-water mark (p95): UD primary 70 days raw / 92 hc, i.e. expect two to three months without a new equity high even if the edge is real.

## Final owner election table (regular days, M variant = R9-comparable; D in brackets where it moves a verdict)
| app | set | slips/day | ROI raw | deflated | 25/26 | 26/27 | hold-out 12-10..21 M (D) | losing days | longest run | max DD 1u | stake | verdict |
| UD | UDBR+UDHR P3L2G6 | 3.50 | +18.2 | +10.2 | +19.3 | +16.1 (D +13.0) | +57.3 (+15.6), n 33/36 | 56% | 6 | 18.5u | 0.3u (scaler 0.18-0.45 shadow) | ADOPT (primary; evidence tier A) |
| UD | UDBR alone | 2.88 | +15.5 | +7.5 | +13.9 | +18.5 | +45.7 (+20.0) | 51% | 5 | 21.9u | 0.3u | ADOPT (component) |
| UD | UDHR alone | 2.88 | +21.8 | +13.8 | +23.9 | +18.0 | +33.9 (+31.8) | 44% | 5 | 23.3u | 0.3u | ADOPT (component) |
| UD | + P4L3G8 caps (no new source) | 4.80 | +19.2 | +11.2 | +19.9 | +18.0 (D +14.7) | +50.0 (+16.8) | 57% | 7 | 20.7u | 0.2u | SHADOW (same edge, more slips; +1.3/day) |
| UD | + 4Fx2 T.54 RK3 P3L2G6 | 4.69 | +20.1 | +12.1 | +20.2 | +19.8 | +45.0 (+14.0) | 53% | 6 | 19.3u | 0.2u | SHADOW (paired delta +0.1 [-1.6,+2.2], marginal hold-out -24.8) |
| UD | + defense 3F / under3 3F (family) | 3.6-3.7 / 5.0-5.2 | +17.6..+19.7 | +9.6..+11.7 | +18.4..+20.7 | +15.2..+19.2 | +47..+56 (n 34-50) | 55-57% | 6-7 | 17-28u | 0.1-0.2u | SHADOW weak (n 84-115 slips, placebo 50-100%, paired CIs include 0) |
| UD | + threes 2Px2 | 4.01 | +19.3 | +11.3 | +19.8 | +18.4 | same as primary (0 threes slips) | 57% | 7 | 17.7u | 0.1u | SHADOW |
| UD | 3F / 5F / marginal 2P / core4 / defense 2P alone | - | -10..+8 | | | | | | | | 0 | REJECT |
| UD | 5F-6F single slips (T.52 RK7) | 1.0 | +32..+44 | | +24..+52 | +28..+46 | -47..-66 | 70-83% | 12-17 | 22-34u | 0.05u | LOTTERY only |
| PP | PP4Fx3 T.57 | 2.24 | +10.2 | +2.2 | +13.2 | +1.3 (D +4.7) | -3.7 (+3.2) | 61% | 8 | 27.0u | 0.1u | SHADOW (hc EV ~0) |
| PP | PP5Fx3 T.57 | 1.50 | +18.4 | +10.4 | +24.0 | +3.5 (D -2.6) | +2.0 (-19.1) | 64% | 15 | 23.5u | 0.1u | SHADOW (fails strict in D) |
| PP | PP3Px3 T.57 | 2.67 | +8.8 | +0.8 | +13.8 | -2.4 (D +8.7) | +12.5 (+27.3) | 62% | 10 | 51.0u | 0.1u | REJECT/shadow (flips) |
| PP | PP6Fx3 T.57 | 1.21 | +32.1 | +24.1 | +37.6 | +17.5 | -48.8 (-29.0) | 84% | 21 | 27.0u | 0.05u | LOTTERY only |
| PP | PP 2P, 3F, all-family T.55 4F/5F | - | -5..+3 | | | | | | | | 0 | REJECT |
| Sleeper | 2P/3P Max (published table, 26/27 only) | 1-3 | +4..+31 (n 46-105) | | n/a | +4..+31 | -10..-100 | 55-76% | | | 0 | SHADOW (table unconfirmed; hold-out negative) |
| Fliff | 3P/4P Max (PP proxy, 26/27 only) | 1-2 | +14..+24 | | n/a | +14..+24 | -33..-100 | | | | 0 | SHADOW (no table) |
| Betr | any | - | - | | | | | | | | 0 | REJECT (no history) |

## Limits and honest notes
- The engine is a faithful research proxy of builder v3.6 (R9 validated it), not the builder itself; live final_slips from 12-17..12-21 are still pending and could not be compared slip for slip. The D variant is the closest to what the builder sees live.
- Hold-out is 11 days: statistics above are descriptive. R9's election was selected on data through 12-16, so only 12-17..12-21 (5 days) is untouched for it.
- Strict-rule passes are weak evidence for PP: every PP set has boot90 lower bound < 0 and deflated ROI of +0..+10 at 62-84% losing days. PP regular lines remain close to efficient.
- Selection bias gauge: 46 of 233 LIFT candidates passed the rule on data to 12-09; 9 stayed positive in the hold-out (20%), hold-out ROI -19.7 vs -5.9 for the whole grid.
- Production stakes in final_slips (0.5-1.0u on 12-18..12-21) exceed the research stake; recommend the owner reviews them (research only, nothing changed).

## Next 5 ideas
1. Re-run the strict rule and hold-out when 26/27 has >=60 bet days after the new data pipeline (end of January) with a true 30-day forward hold-out frozen today (UDBR+UDHR, 4Fx2 T.54, defense/under3 3F, PP4F T.57).
2. Score the live final_slips rows for 12-17..12-22 slip by slip against the engine's elected slips (leg overlap and ROI) once graded; use the D-variant gap to calibrate how many live slips are not engine-elected (UV1-UV6, UD4_x).
3. Make the mean-hre scaler a logged shadow stake column in final_slips (needs only the day's qualified pool) and compare monthly.
4. Daily-refresh qualification for ALL months (not only December) to measure how much staleness costs; the M vs D December swing (+57 vs +16 on 33-36 slips) suggests the qualification refresh cadence matters more than any set choice.
5. Betr and Sleeper/Fliff: log real in-app multipliers for 3 slips per app so one real payout table can replace the proxy; until then keep stake 0.
