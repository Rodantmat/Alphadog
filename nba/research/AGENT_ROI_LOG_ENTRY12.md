# AGENT ROI LOG - ENTRY 12 (round 12, 2026-12-22 PT) - determinism fix, pre-registered tr gate grid, NESTED walk-forward, shuffled-trailing placebo, extended hold-out, other apps, shadow SPEC text

Script: nba/research_roi_r12.py (imports research_roi_r11 = exact builder replica, unchanged; workflow nba-research-run.yml; env APP MODES RUN QUAL NPL ORD). Output table nba_research.x_roi_r12_lines (run, mode, ts, line). Runs: r12qa/qb/qc (DETQ), r12o1..o5 (DETO, one fresh process per input order), r12det (in-process variant study), r12gUD, r12hUD (UD GRID12, NPL 12 then 40, with monthly lines), r12gPP, r12gSLpp, r12gSLown, r12gFLown, r12gFLpp.
Read-only: no builder, production table or other workflow touched. IS = days <= 2026-12-12, HO strict = 12-13..12-21, HO extended = 12-10..12-21 (3 days overlap IS, they were visible when the r11 lead was swept). Data = legs_graded UNION legs_graded_live (void-aware: voided/ungraded legs priced by the real void evaluator), playoffs 04-14..06-30 excluded, 12-17..12-21 come from legs_graded_live (graded 12-17 840 rows; 12-18..21 have 155/19/82/45 voids). Slips at 1u. Nested months exist only Mar, Apr (25/26) and Oct, Nov, Dec (26/27): there are no May-Sep eval days.

## Task 1 - the +/-3 pt noise: cause found, fixed, proven
Cause: the three loader queries (legs_graded, legs_graded_live graded, legs_graded_live voids) have no ORDER BY, and every downstream tie is broken by `pid` only (make_legs rank sorted by (-key, pid); eval11 sort (-key, -hre, pid)). Duplicate rows of one player in one bucket (same prop/side/line_type at different lines, graded in both tables) therefore rank by physical row order of the Postgres heap, which changes between runs. The order moves ranks, the RK cut, the qualification pool and the cap-10 / share-1 slip construction. It also feeds attach_cal8 (iso fit argsort) through the row order. No other non-determinism was found (the placebo `hash()` in r11 mode_gate depends on PYTHONHASHSEED but that code is not in the path used here; r12 uses dict-index ids).
Fix (in r12, builder untouched): canonical total sort of the loaded (raw, lines) pairs on (date, side, prop, line_type, pid, line, mult, hre, hit_rate_d, won, void, roi_floor, score_roi) before make_legs; data fingerprint (md5 of the canonical rows) printed each run.
PROOF, each row a FRESH process (UD, IS ROI %, same cell):
| cell (n) | orig order | permuted 1 | permuted 2 | canonical (5 fresh processes: qa, qb, qc, cperm1, cperm2) |
|---|---|---|---|---|
| UD2 T.535 RK5 o10 builder (n10) | +10.88 (1312 slips) | +9.11 (1319) | +13.98 (1321) | +12.478 x5 (1312), hash of P and S identical |
| UD2 T.535 RK7 o10 builder | +6.03 | +5.06 | +8.22 | +7.808 x5 |
| UD2 T.535 RK7 + tr10>=.6 | +30.41 | +30.98 | +31.85 | +31.375 x5 |
| UD2 T.545 RK3 c5 builder (r9/r11 target +19.7) | +19.70 | +19.40 | +20.10 | +19.774 x5 |
| UD4 T.535 RK7 builder (n6) | +9.83 | +8.98 | +9.88 | +8.559 x5 |
| UD4 T.535 RK7 + tr10>=.6 | +30.42 | +34.76 | +32.98 | +34.498 x5 |
Largest unsorted spread 4.9 pts (UD2 T.535 RK5), slip count itself moves (1312/1319/1321). Canonical: 5 fresh processes bit-identical on 6 cells (P and S array hashes equal) and the data fingerprint df1b80d41293 (313,571 rows; <=12-12 8997092d1c88 / >12-12 a24a5c70c393) equal in all of them; the 3 requested identical reruns = r12qa/qb/qc. The unsorted original order still reproduces the r11 target (+19.70) because that run happened to see that heap order; the canonical value of that cell is +19.774 (+0.07).
Caveat found: rebuilding the state several times inside ONE process (r12det mode) gave canonical +13.28 for UD2 T.535 RK5 in all three canonical rebuilds vs +12.478 in a fresh process, so a module-level cache survives rebuilds somewhere in the r6-r9 chain (not located; not chased). Rule: one state build per process. All numbers below come from one build per fresh process, and the ungated cells inside r12hUD/r12gUD reproduce the fresh-process values (+12.5, +7.8, +19.8). Same-config numbers in r11 move by up to +-3 relative to r12 canonical values (e.g. r11 UD2 T.535 RK7 builder +6.0, r12 +7.8; gate +30.4 vs +31.4).

## Task 2 - pre-registered grid and NESTED walk-forward (UD; r12hUD, 40 placebo sweeps)
Pre-registration (in the script docstring before any run): tr gate thr {.5,.55,.6,.65,.7} x window {5,10,15,20} (min prior appearance-days 3/6/9/12) x T {.53,.535,.54,.545,.55,.555,.56} x RK {3,5,7}; cap o10 (share<=1), key p_hier, as-of side drop S:A:r0, builder pool (regular + lower_payout). 420 gated + 21 ungated cells per structure; UD2 n10, UD4 (4-Flex) n6. Nested rule: for each test month from 2026-03, among cells with >=100 slips on days strictly before the month, choose max profit/(slips+100); evaluate on that month only. N0 = nested over the 21 ungated cells (the builder), N1 = nested over the 420 gated cells (gate parameters chosen too), N2 = gated+ungated (identical to N1 in every month: the selector always preferred a gated cell), N3 = gate fixed at the round-11 lead tr10>=.6 and only (T, RK) chosen nested (partially nested: the .6/10 choice itself came from r11's same-day sweep).
Main effect of the gate (mean over the 21 T/RK cells, IS; du = profit per day at 1u/slip vs the same ungated cell; vol = slips ratio):
| UD2 window | thr .5 | .55 | .6 | .65 | .7 |
|---|---|---|---|---|---|
| tr5 | du +.25 dROI +6.3 pos 17/21 vol .72 | +.35 / +8.4 / 17/21 / .68 | +.34 / +8.4 / 17/21 / .68 | -.68 / -5.7 / 7/21 / .37 | -.70 / -6.6 / 8/21 / .34 |
| tr10 | +.01 / +2.9 / 15/21 / .74 | -.30 / -0.5 / 11/21 / .56 | +.06 / +8.1 / 18/21 / .52 | -.49 / +4.8 / 16/21 / .31 | -.77 / -2.3 / 12/21 / .25 |
| tr15 | -.39 / -1.5 / 11/21 | -.87 / -9.8 / 1/21 | -.41 / +3.1 / 14/21 | -.81 / -3.0 / 12/21 | -1.08 / -14.9 / 3/21 |
| tr20 | -.33 / +0.8 / 10/21 | -1.03 / -16.0 / 1/21 | -.83 / -7.9 / 5/21 | -.86 / +6.9 / 13/21 | -1.06 / -15.0 / 3/21 |
UD4: all windows mostly du < 0 (volume loss) with dROI +1..+4 at tr10 .6/.65 only (11-15 of 21 cells). The effect is real for tr5 (.5-.6) and tr10 (.6), absent for tr15/tr20, and not smooth in the threshold (tr10 .55 is negative): a fragile parameter surface.
NESTED results (IS = <=12-12; 25/26 = Mar-Apr only because nested starts in March):
| UD2 n10 | spd | slips | ROI | defl | 25/26 | 26/27 | HO(12-13..21) | lose | run | dd | dry | vs N0 paired (IS) |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| N0 ungated nested | 7.7 | 707 | +7.3 | -8.7 | +13.7 | -1.3 | -0.8 (42) | 48% | 5 | 51.0u | 34 | - |
| N1 gate chosen nested | 6.9 | 565 | +25.8 | +4.6 | +41.8 | -10.0 | -100 (3) | 46% | 11 | 40.5u | 20 | +18.4 [+0.8,+34.2] P(<=0) .04 |
| N3 tr10>=.6 fixed, T/RK nested | 7.3 | 640 | +39.0 | +21.9 | +46.2 | +28.3 | +64.5 (46) | 34% | 5 | 27.5u | 18 | +31.7 [+14.1,+49.6] P(<=0) .00 |
| fixed production builder T.545 RK3 c5 | 8.0 | 1153 | +19.8 | +8.0 | +22.1 | +9.4 | -5.0 (35) | 41% | 3 | 34.5u | 33 | N1 minus it +6.0 [-18.6,+24.3] |
Monthly ROI (slips): N0 Mar +16.0 (294), Apr +7.7 (110), Oct 0.0 (95), Nov -4.3 (186), Dec +6.0 (64). N1 Mar +38.2 (304), Apr +54.7 (86), Oct -21.0 (62), Nov -4.5 (110), Dec -41.7 (6). N3 Mar +40.0 (275), Apr +62.0 (108), Oct +18.3 (71), Nov +18.3 (145), Dec +72.2 (87). N1 picks tr5>=.5 cells (T.53 RK3) in Apr/Oct/Nov and then a thin tr10>=.65 cell for Dec: when the gate parameters are chosen walk-forward the 26/27 months are NOT positive (-10.0%); the benefit comes from tr10>=.6 specifically, a value that was picked in r11 on these same days. UD4 n6: N0 +8.7 (defl -13.1, 26/27 +10.5, lose 62%, run 9, dd 28.6u) vs N1 +26.8 (defl +6.2, 25/26 +39.4, 26/27 +3.7, HO +57.7 on 18, lose 57%, run 8, dd 18.3u) paired +18.1 [-3.8,+40.5] P(<=0) .09 and vs N3 (+27.3, 26/27 +28.5, HO +117.9 on 13) paired +18.6 [-7.6,+47.4] P(<=0) .12.
PLACEBO (tr5/10/15/20 shuffled within month x bucket, whole grid + nested choice rerun, 40 sweeps):
| statistic | real | placebo mean (sd, max) | real exceeds |
|---|---|---|---|
| UD2 nested du/day gain N1 over N0 | +0.647 | -0.253 (0.266, +0.326) | 100% of 40 |
| UD2 nested gated ROI | +25.8 | +7.5 (17.7, +45.1) | 85% |
| UD2 mean effect of tr10>=.6 over 21 cells | +0.062 | -0.796 (0.278, -0.100) | 100% |
| UD2 lead cell (T.535 RK7 tr10>=.6) effect | +1.740 | -0.470 (0.561, +1.016) | 100% |
| UD4 nested gain over N0 | +0.357 | -0.146 (0.154, +0.184) | 100% |
| UD4 nested gated ROI | +26.8 | +6.8 (17.3, +51.8) | 90% |
| UD4 lead cell effect | +0.522 | -0.301 (0.268, +0.218) | 100% |
Reading: a random veto with the same pass rate loses money per day (volume) and yields ROI +7..+9 on its own, so ROI of a gated nested series alone is not evidence; the gain over the nested builder and the cell-average effect are, and both beat all 40 shuffled sweeps for UD2 and UD4. The trailing signal is not noise. What is NOT established is the parameter choice (see N1 vs N3), and the nested ROI CI vs the builder is wide for UD4.

## Task 3 - extended hold-out 12-10..12-21 (UD, legs_graded UNION legs_graded_live)
| UD2 n10 cell | window | gate slips / days / u / ROI | builder slips / days / u / ROI | paired dROI CI90 |
|---|---|---|---|---|
| T.535 RK7 tr10>=.6 | ext 12-10..21 | 54 / 9 / +34.3 / +63.4 | 90 / 11 / -0.2 / -0.2 | +63.7 [+38.3,+92.7] |
| T.535 RK7 | strict 12-13..21 | 42 / 7 / +28.0 / +66.6 | 74 / 9 / +4.4 / +5.9 | +60.6 [+29.9,+92.9] |
| T.535 RK5 | ext | 36 / 7 / +21.2 / +58.9 | 82 / 11 / -3.4 / -4.1 | +63.0 [+24.6,+98.3] |
| T.545 RK5 | ext | 25 / 6 / +17.2 / +69.0 | 69 / 11 / -2.9 / -4.2 | +73.2 [+31.0,+105.1] |
| T.545 RK3 | ext | 5 / 3 / -0.6 / -11.8 | 41 / 10 / -3.5 / -8.5 | -3.3 [-91.4,+37.0] (n too small) |
| UD4 T.535 RK7 n6 | ext | 16 / 6 / +13.5 / +84.3 | 38 / 10 / -3.0 / -7.8 | +92.1 [-4.5,+159.1] |
| nested N3 (UD2) | ext | - | N0 | +66.3 [+35.6,+103.8] (11d) |
| nested N1 (UD2) | ext | 3 slips | N0 | -95.7 (Dec cell thin: 6 slips in month) |
Honest weight: 42-54 gated slips; a 2-pick Power slip has sd ~2.4u so the plain SE on +66% is ~35 pts; the day-block CI is optimistic. The builder was flat (-0.2..+5.9) in the same days. This is supportive, small, and 3 of the 11 days were also in the sweep.

## Task 4 - what the gate does to slips/day, losing days, drought, drawdown (IS, n10 / n6 unless noted)
| set | spd | ROI (defl) | 25/26 | 26/27 | lose % | longest run | max DD | drought |
|---|---|---|---|---|---|---|---|---|
| UD2 T.535 RK7 builder | 9.7 | +7.8 (-6.5) | +17.9 | -13.2 | 42% | 10 | 133.5u | 41 |
| UD2 T.535 RK7 tr10>=.6 | 8.2 | +31.4 (+15.7) | +32.2 | +28.3 | 37% | 5 | 62.0u | 26 |
| UD2 T.535 RK5 builder | 9.0 | +12.5 (+0.1) | +17.8 | -1.4 | 41% | 5 | 57.8u | 40 |
| UD2 T.535 RK5 tr10>=.6 | 6.7 | +27.0 (+11.4) | +27.0 | +27.1 | 42% | 5 | 47.5u | 34 |
| UD2 T.545 RK5 builder / gate | 8.7 / 5.6 | +15.6 (+2.1) / +21.6 (+4.7) | +19.3 / +23.8 | +4.0 / +7.2 | 44% / 46% | 5 / 4 | 45.2u / 52.0u | 38 / 46 |
| UD2 T.545 RK3 c5 builder / gate | 8.0 / 3.7 | +19.8 (+8.0) / +23.3 (+4.3) | +22.1 / +23.3 | +9.4 / +22.8 | 41% / 47% | 3 / 4 | 34.5u / 41.5u | 33 / 53 |
| UD2 T.535 RK7 n30 builder / gate | 27.8 / 19.1 | +3.1 (-5.0) / +12.9 (+2.3) | +10.1 / +10.1 | -13.6 / +32.4 | 50% / 45% | 5 / 6 | 197u / 122.5u | 41 / 53 |
| UD4 T.535 RK7 n6 builder | 5.4 | +8.6 (-5.0) | +17.0 | -14.6 | 59% | 12 | 71.3u | 72 |
| UD4 T.535 RK7 n6 tr10>=.6 | 3.1 | +34.5 (+14.5) | +35.6 | +28.5 | 52% | 7 | 21.8u | 32 |
The gate removes 15-45% of slips and mostly removes the losing tail of the 26/27 season: on the RK7 cells drawdown halves or better and the longest losing run halves. It does not help the RK3 / T.545 cell (already a tight pool, 3.7 spd, drought 53). Volume cost is the price: a share of the du/day loss at thr>=.65.

## Task 5 - same gate on PP / Sleeper / Fliff pools (r12gPP, r12gSLpp, r12gSLown, r12gFLown, r12gFLpp; grid 4 structures x 441 cells, nested, placebo 8-10 sweeps)
PP (153 eval days, o10): the gate does not help any structure.
| PP n | N0 ungated nested ROI | N1 gated nested ROI | N1 minus N0 | lead cell (T.535 RK7 tr10>=.6) vs same builder |
|---|---|---|---|---|
| PP2P n10 | +0.0 (26/27 -6.9) | -18.3 (26/27 -23.4) | -18.3 [-41.5,+4.6] | -14.1 vs -1.1 (26/27 -33.5 vs +2.2) |
| PP3P n10 | +4.7 | +0.5 | -4.1 [-42.6,+42.7] | -7.4 vs +2.7 |
| PP4F n6 | +5.1 | -1.3 | -6.5 [-34.6,+20.7] | -2.1 vs -0.3 (HO -58 vs -33) |
| PP5F n6 | +7.9 | -10.4 | -18.3 [-52.5,+16.6] | +1.2 vs -2.8 (defl -19.3) |
Placebo: real nested gain is at or below the placebo mean for all four (PP2P 40%, PP3P 50%, PP4F 40%, PP5F 0%). Extended HO paired dROI: PP2P lead -> gate better by +3..+26 on 3 cells but PP4F/PP5F -31..-48. Nothing is deflated-positive; builder itself is ~0% on PP at o10.
Sleeper / Fliff (PM pricing = PP table x native mult, payouts UNCONFIRMED; bet days 4-10 per nested series since boards exist only from 2026-10-20; no 25/26 rows): every comparison rests on 17-65 slips. Examples: SL own PP3P N1 +7.7 (39 slips, 10 days) vs N0 -19.8, placebo mean gain -0.07 vs real +0.195 (8 sweeps, 100%) but HO -18.2 (56); SL own PP2P N1 -28.1 vs N0 -35.6, real gain below placebo mean; SL qual=PP: PP2P gain +2.28 vs placebo +2.39 (12%), PP3P +2.04 vs +2.24 (0%) i.e. the "gain" is the placebo-equal volume artifact of a very negative ungated series; FL own PP2P N1 -16.0 vs N0 -4.7 (paired CI [-18.9,-3.3]), PP3P +6.5 [-3.5,+14.9] placebo equal (50%); FL qual=PP PP2P N1 +15.4 on 36 slips / 4 days vs N0 -3.8, real 100% of 8 placebo but HO -43.7 (73), PP3P N1 +56.0 on 13 slips / 4 days, HO -60.9. Verdict: no usable evidence either way; reject for both until price tables are confirmed and >=60 bet days exist. Betr: no rows; Power 2-4 = PP table, so the PP result (gate hurts) transfers.

## Task 6 - SPEC patch text (text only) for a frozen shadow forward test of the best gate
Best gate = UD, trailing hit-rate gate tr10>=.6 on the builder pool, in two frozen cells: A = UD2 (2-pick Power) T.535 RK7 n10 cap o10 (share<=1), B = UD4 (4-pick Flex) T.535 RK7 n6 cap o10. (UD2 T.535 RK5 is a thinner alternative with the same sign; not frozen.)
-----
SPEC PATCH - SHADOW R12-TR10 (shadow only; no change to any live slip table, builder, or UI)
S1 Definition. For every candidate leg on a game day D, tr10(leg) = mean of won over the last 10 earlier appearance-days (days strictly before D, D itself excluded) of the same player, prop and side, any line or line_type, each day's value = mean(won) of that player/prop/side that day; defined only with >= 6 prior appearance-days, else NaN. Voided legs are not counted. A leg passes the gate iff tr10 >= 0.6 (NaN fails).
S2 Pool. Take the unchanged builder pool (hre rank, monthly as-of qualification n>=60 on won*mm, hier k150 key, as-of side drop S:A:r0, placeable-only, regular + lower_payout lines, T .535, RK 7). Remove legs failing S1 AFTER the as-of side-drop update (so the drop statistics see the ungated pool, as in the research replica). Build slips with the unchanged builder rules: cell A 2-pick Power, cell B 4-pick Flex, <=1 shared player between slips, player cap 10/day, <=2 legs per game, cap n=10 slips for A and n=6 for B, order (-hier key, -hre, pid).
S3 Freeze. The parameters thr .6, window 10, min 6, T .535, RK 7, n 10 / 6, o10 are frozen on 2026-12-23 and may not change during the test. The research script nba/research_roi_r12.py (canonical row order) is the reference implementation; the shadow job must reproduce its value for the same day within 0 slips.
S4 Logging (new table only, e.g. nba_research.x_shadow_tr10_slips; one row per slip per day): game_date, cell (A/B), slip_idx, leg ids, tr10 per leg, ungated-builder twin (same cell, no gate) slip list, and for every day the ungated pool size and gated pool size. Grade with the existing void-aware evaluator at 1u; store profit for gate and twin. Run after the same board snapshot the live builder uses; never write to live_slips / ud_live_slips / ui_*.
S5 Analysis (fixed in advance). Primary: paired day-block bootstrap (block 7) of ROI(gate) minus ROI(twin) on all test days; secondary: gate ROI, losing-day share, longest losing run, max drawdown, slips/day vs twin. Check at 300 gated slips (about 6-8 weeks for cell A at ~5-8/day, cell B takes longer) and at 600; no interim peeking for decisions. Minimum run 5 weeks.
S6 Decision rules (fixed in advance). PROMOTE to a recommendation only if at 300+ gated slips in cell A: gate ROI > 0, paired dROI CI90 lower bound > 0, drawdown not larger than the twin, and no calendar month with ROI below -25% on >= 40 slips. REJECT if gate ROI < twin ROI at 300 slips, or gate ROI < -10%, or placebo (shuffled tr10 within month x bucket, 40 sweeps) is matched or beaten by the real forward gain. Otherwise EXTEND to 600. Cell B is evaluated the same way at its own 150-slip checkpoint, never combined with A for the decision.
S7 Power note. At ~8 slips/day, 2-pick Power per-slip sd ~2.4u: 300 slips give SE ~14 pts on ROI, so only a gate-minus-twin difference of ~+25-30 pts (what the research shows) can be seen; a smaller true effect will end as EXTEND, not PROMOTE.
-----

## Honest verdicts
- Noise: found (no ORDER BY + pid-only tie-breaks on duplicate rows) and removed by canonical ordering; proven bit-identical in 5 fresh processes; unsorted spread up to 4.9 pts. One build per process (residual in-process cache not located).
- tr10>=.6 gate on UD: the signal survives a 40-sweep shuffled-trailing placebo (UD2 gain over nested builder +0.647 du/day vs placebo max +0.326; cell-average effect +0.062 vs -0.796) and is positive in both seasons and the extended hold-out; with T/RK chosen nested and the gate fixed (N3) UD2 is +39.0 (defl +21.9) with every nested month positive. BUT the gate parameters themselves were chosen in r11 on the same days; when thr and window are also chosen nested (N1) the 26/27 months are -10.0% and the Dec choice collapses to 6 slips; tr15/tr20 are negative and thr .55 is negative: fragile parameter surface. Verdict: SHADOW (frozen), not adopt.
- PP / Sleeper / Fliff / Betr: no gain; PP clearly negative; SL/FL sample too small and placebo-equal.
Next 5: (1) run the S1-S7 shadow for UD2/UD4 and review at 300 slips; (2) test tr10 variants that smooth the surface (tr5 + tr10 average, EWMA, per-player-prop-line 'push-aware' hit rate) with a fresh pre-registered grid, thresholds scored on different days than they are evaluated; (3) find the in-process cache that survives state rebuilds in the r6-r9 chain so grids can reuse one process; (4) test gate x UD3F/5F/6F and the n30 volume tier (n30 gate UD2 T.535 RK7 19.1 spd +12.9, 26/27 +32.4) with the same nested protocol; (5) confirm Sleeper/Fliff payout tables and extend their history before rerunning task 5.
