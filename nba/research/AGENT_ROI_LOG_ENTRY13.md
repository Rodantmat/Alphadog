# AGENT ROI LOG - ENTRY 13 (round 13, 2026-12-22 PT) - why tr10>=.6 works on UD, stable region, other apps, gate x UDBR/UDHR primary

Scripts: nba/research_roi_r13.py (imports research_roi_r12 = canonical-order builder replica; features tr3..tr30, trc7..28 calendar, trE EWMA, trb10/20 both sides pooled and oriented, trl10 same-line-distance, trs exact-line, trav = (tr5+tr10)/2, gl5..20 game-log, mvh5 line move, mr minutes ratio, rest; modes MECH, VAR, SMOOTH) and nba/research_roi_r13c.py (structure-r10 chain engine, UDBR + UDHR, P3L2G6). Output table nba_research.x_roi_r13_lines. Runs: r13uA (UD MECH+SMOOTH+VAR), r13pA (PP MECH+SMOOTH), r13sP / r13fP (Sleeper / Fliff, trailing built from PP rows, qualification from PP), r13c (UDBR/UDHR). Read-only; one state build per process; all features strictly earlier days; tr10 equals the r12 tr10 bit for bit (max abs diff 0 on 56,114 UD legs). Same nested rule as r12 (>=100 slips before the month, max profit/(slips+100)); IS = days <= 12-12, ext HO = 12-10..12-21. Placebo = feature shuffled within month x bucket, whole procedure rerun (UD 12 sweeps, PP/SL/FL 8, UDBR 20).
Not done: Betr (no rows in legs_graded; Power 2-4 = PP table, so the PP result transfers). Sleeper/Fliff have 5 bet days per nested series (boards from 2026-10-20).

## Task 1 - mechanism (UD pool T.535 RK7, 7,868 non-void legs; residual = won - calibrated p_hier)
| cut | n | won | resid vs p_hier |
|---|---|---|---|
| pool overall | 7868 | .527 | -.002 |
| tr10>=.6 pass | 2668 | .539 | +.0106 +-.0096 |
| tr10<.6 fail | 4107 | .515 | -.0082 +-.0078 |
| pass, Under | 1911 | .555 | +.016 +-.011 |
| pass, Over | 757 | .499 | -.003 +-.018 |
| pass H1 (25/26) / H2 (26/27) | 2092 / 576 | .533 / .564 | +.006 / +.029 |
| fail H1 / H2 | 3248 / 859 | .515 / .518 | -.007 / -.015 |
| gl10>=.6 (game-log form vs CURRENT line) pass / fail | 3475 / 3585 | .524 / .526 | -.005 / +.004 |

Findings (all as-of):
1. The signal is persistence of the leg's own OUTCOME against the posted line, not recent stat form: gl10 (share of last 10 games that would have beaten the current line) carries nothing (resid -.005 pass vs +.004 fail; OLS slope -0.02, t -0.6), while tr10 (same side outcomes on past lines) is +.039 (t +1.1). corr(tr10, gl10) is only +.53. The two features tell different things: tr10 = how the book's line for this player/prop has been behaving, gl10 = raw stats.
2. Both sides pooled works as well as the same side: trb10>=.6 pass resid +.0128 (H2 +.033), N3 UD2 +42.7 (defl +26.3) vs tr10 +44.7. So it is a player/prop-level line-bias persistence (UD lags a player's role/usage change), not a side effect.
3. Same-line-distance (trl10, trs) is equal or slightly sharper per leg (+.009/+.008 pass, -.014/-.012 fail) but cuts coverage to 54-65%, so slips collapse (UD2 N3 2.8 spd) and December is empty (HO 3-5 slips); not usable as a gate, it is a confirmation.
4. Calendar windows (trc7..28) fail: trc28 effect is negative at every threshold (0/6 cells positive, N1 +7.5, 26/27 -36.1). Coverage is the problem (trc14 pass n 1978 of 7868) and the days-based windows mix the Oct-Dec gaps; number-of-appearances windows are right.
5. Mechanism regimes: the pass-minus-fail gap is concentrated in low-minutes legs (m5 <= 26.6: pass .554 / resid +.022 vs fail .498 / -.027) and long rest (>2 days: pass .559 / +.030 vs fail .499 / -.025), absent for high minutes (m5 > 32: .529 vs .523) and short rest. So it fires where the player's role is volatile: the line has not caught up with a minutes/role regime and recent outcomes proxy for the regime. Line move vs last 5 lines is NOT the channel: against-the-bettor move 2x2 inside pass is +.015 (n 996) vs with +.008 (n 1672), within noise.
6. Why 15/20 and thr .55 fail: tr15/tr20 average over regimes that have already rotated (only 27% pass at tr20, coverage 72%, 26/27 pass n only 267) and the bins are not monotone: tr10 bin [.60,.75) resid +.0145 but [.75,1.01) -.004 and [.30,.45) -.016 (n 1799, the real losers). The informative content is "not in the cold bin plus not in the unconfirmed .45-.6 band"; thr .55 puts the weak [.55,.6) legs back into the pool, which is why it is negative. n per leg-level residual SE is ~.01, so these leg tables are suggestive only (t about 1.1 for slope).
7. PP, same table (pool T.535 RK7, 9,888 legs): tr10 slope -.010 (t -0.3), pass/fail resid no different; the UD effect does not exist there (PP lines are re-set tighter and the PP pool is 22% Over, UD 32%). Universe-wide (all rk<=7) tr10 bins are flat on both apps.
Verdict on mechanism: PARTIAL. Evidence supports "line-level outcome persistence concentrated in unstable-minutes players on UD"; it does NOT prove the cause (the UD line-adjustment process is not observed), and the per-leg t-stat is ~1.1, so the profit result rests on the slip-level selection, not on a strong leg-level edge.

## Task 1b - mechanistic variants, nested + placebo (UD; gate thresholds .5/.55/.6/.65 x 6 cells T{.535,.545} x RK{3,5,7}; UD2 n10, UD4 n6)
Effect = mean over 6 cells of gated minus same ungated cell, IS, du = profit/day at 1u. N1 = nested choice over (cell, threshold) with the feature fixed; N3 = threshold fixed .6, cell chosen nested. Placebo = nested du/day gain of N1 over N0 vs shuffled-feature sweeps.
| UD2 feature | thr .6 effect du / dROI / pos cells | N1 ROI (defl) | 26/27 | extHO ROI (n) | N1 gain du/day real vs placebo mean (max) | N3 ROI (defl), 26/27, extHO |
|---|---|---|---|---|---|---|
| N0 ungated nested | - | +14.9 (+0.1) | -1.3 | -0.8 (42) | - | - |
| tr10 (r12 gate) | +.234 / +11.4 / 6 of 6 | +37.3 (+13.7) | +29.4 | -100 (3) | +.647 vs -.620 (-.284), 100% | +44.7 (+28.3), +29.1, +62.1 (45) |
| tr5 | +.447 / +10.1 / 6 of 6 | +18.4 (-0.8) | -14.3 | +22.9 (10) | -.028 vs -.547 | +23.2 (+4.4), -2.4 |
| trav = (tr5+tr10)/2 | +.132 / +10.6 / 6 of 6 | +35.2 (+14.1) | +11.0 | +57.2 (46) | +.944 vs -.557 (+.185), 100% | +36.9 (+18.3), +22.0, +66.5 (43) |
| trE EWMA | -.057 / +11.5 / 6 of 6 | +32.2 (+11.7) | +31.3 | +72.1 (33) | +.446 vs -.627 (+.164), 100% | +33.7 (+12.1), +31.4, +62.1 (28) |
| trb10 (both sides) | +.185 / +10.4 / 6 of 6 | +34.1 (+10.3) | +16.3 | -100 (3) | +.540 vs -.658 (-.311), 100% | +42.7 (+26.3), +24.7, +57.5 (45) |
| trx = (tr10+gl10)/2 | -.697 / -4.0 / 2 of 6 | +34.9 (+9.7) | +23.4 | +36.0 (7) | +.488 vs -.584 (+.109), 100% | +25.2 (+5.5) |
| trl10 same-line | -.294 / +10.4 / 6 of 6 | +43.3 (+14.4) | -0.3 | -100 (4) | -.271 vs -.531 | +50.9 (+22.5), +15.6, -100 (4) |
| trs exact line | -.290 / +7.4 / 5 of 6 | +39.8 (+16.7) | -2.7 | -35.4 (9) | -.122 vs -.449 | +45.7 (+15.2), +8.4 |
| trc14 / trc28 | -.52 / -1.08 | +35.3 / +7.5 | +47.0 / -36.1 | na | -.377 / -.401 | n3 +34.9 / +28.6 (slips 198 / 215) |
| gl10 / gl20 (stats vs current line) | -.264 / -.184 | - | - | - | -.244 / -.349 (placebo-level) | - |
| trb20 | -.940 | +21.2 (+0.8) | -8.3 | +29.1 (8) | -.229 vs -.549 | +27.3 (+7.5), +6.5 |
UD4 (n6): N0 +13.6 (defl -5.8, 26/27 +18.6); N3 tr10>=.6 +23.5 (+4.4), 26/27 +28.5, HO +110.1 (14); N3 trav>=.6 +49.1 (+25.8), 26/27 +41.3, HO +83.6 (14), paired vs N0 +35.5 [+6.6,+61.9] P(<=0) .02; N3 trb10 +24.4; N3 trE +20.9 on 98 slips. Placebo UD4 nested gain: tr10 +.579 vs -.330 (100%), trav +.542 vs -.251 (100%), trb10 +.576 vs -.325 (100%), trE -.262 (50%).
Reading: the family that works is "last 5-10 appearance-day outcomes of the SAME player/prop, either side": tr10, trb10, trav, trE. Everything stats-based (gl), calendar-based (trc) or same-line (trl/trs) fails or is too thin. trav and trE are better than tr10 under full nesting: N1 over (cell, thr) is +35.2 / +32.2 with 26/27 +11.0 / +31.3 and a positive extended HO (57 / 72), where tr10 N1 collapses in December (3 slips). trE has the smoothest threshold surface of the family but its N3 value (.6) is not its optimum. All numbers are IN-SAMPLE for the choice of feature family (the families were chosen after seeing r11/r12), only (cell, thr) are nested.

## Task 2 - stable region (SMOOTH: tr3,5,7,10,12,15,20,30 x thr .45 .50 .525 .55 .575 .60 .625 .65 .675 .70, 6 cells; the grid is coarse because tr5/tr10 take a few discrete values, so neighbouring thr columns repeat)
Surface du/day vs same ungated cell, UD2, IS (H1 25/26 | H2 26/27 shown only where signs differ):
| window | .45 | .50 | .525 | .55 | .575 | .60 | .625 | .65 | .675 | .70 |
|---|---|---|---|---|---|---|---|---|---|---|
| tr3 | -.16 | -.16 | -.09 | -.09 | -.12 | -.12 | -.10 | -.10 | -.61 | -.62 |
| tr5 | +.31 | +.29 | +.42 | +.45 | +.45 | +.45 | -.69 | -.70 | -.66 | -.65 |
| tr7 | +.05 | +.04 | -.08 | -.07 | -.14 | -.19 | -.15 | -.04 | -.23 | -.21 |
| tr10 | +.06 | +.07 | -.16 | -.19 | +.23 | +.23 | -.28 | -.46 | -.86 | -.85 |
| tr12 | -.09 | -.12 | -.43 | -.39 | -.10 | -.67 | -.81 | -1.05 | -1.04 | -1.06 |
| tr15 | -.65 | -.34 | -.44 | -.83 | -.50 | -.32 | -.82 | -.86 | -1.24 | -1.26 |
| tr20 | -.66 | -.39 | -.69 | -1.14 | -1.13 | -.95 | -.97 | -.97 | -1.15 | -1.19 |
| tr30 | -1.35 | -1.30 | -1.29 | -1.30 | -1.15 | -1.04 | -.98 | -1.08 | -1.09 | -1.13 |
Every season-2 (26/27) column is positive for tr5-tr30 at thr >= .5 (H2 +.1..+.8), while 25/26 is the negative half for the long windows: the gate's value is a 26/27-regime property, and the long windows lose volume in 25/26 for nothing.
Stable region (du > 0 in IS, 25/26 and 26/27): UD2 only 5 of 80 grid points: tr5 >= .525/.55/.575/.60 and tr10 >= .50. tr10>=.6 itself is NOT in it (its H1 is -.18). Neighbours of tr10>=.6: only 1 of 8 positive, mean -.263 vs centre +.234. UD4: 0 of 80 points. Roughness vs placebo: UD2 0.236 vs placebo 0.185 (sd .029) i.e. the real surface is rougher than noise; share of cells with du>0 15% vs placebo 4% (max 14%); surface max +.447 vs placebo max-of-surface +.568 max (real exceeds 83% of sweeps). Honest answer: the region is NOT smooth in (window x threshold), the tr10>=.6 point is a spike, and the broader stable ridge is thr .5-.6 at short windows (tr5, tr10). The surface is smoother in FEATURE space (tr10, trb10, trav, trE all positive at .6) than in the (window, thr) plane.
Nested with gate parameters selected walk-forward (UD2 n10):
| selection | ROI (defl) | 25/26 (Mar-Apr) | 26/27 | extHO | lose / run / dd / dry | paired vs N0 IS |
|---|---|---|---|---|---|---|
| N0 ungated | +14.9 (+0.1) | +26.5 | -1.3 | -0.8 (42) | 42% / 5 / 51.0u / 34 | - |
| N1 raw (window x thr x cell) | +27.2 (+8.9) | +32.5 | +10.9 | -100 (3) | 42% / 5 / 30.0u / 17 | +12.3 [-5.7,+29.4] |
| N1 regularised toward .6/10 (lam .01) | +27.6 (+9.2) | +31.9 | +13.4 | -100 (3) | 42% / 5 / 30.0u / 16 | +12.7 [-5.0,+29.5] |
| N1 regularised (lam .03) | +27.6 (+11.2) | +32.3 | +19.3 | -100 (3) | 37% / 3 / 30.0u / 16 | +12.7 [-4.3,+28.0] |
| N1 neighbour-smoothed score | +13.7 (-5.0) | +23.9 | -7.9 | -24.2 (7) | 49% / 7 / 32.5u / 22 | -1.2 [-16.3,+12.5] |
| N3 fixed tr10>=.6 | +44.7 (+28.3) | +54.9 | +29.1 | +62.1 (45) | 30% / 3 / 22.5u / 16 | +29.8 [+11.4,+47.2] |
Placebo gain of the raw/regularised nested gate over N0: +.237 / +.233 du/day vs placebo mean -.565 / -.601 (max -.201 / -.216), real exceeds 100% of 12 (UD2); UD4 +.193 vs -.266 (100%), UD4 regularised -.070 vs -.273 (100%).
Verdict: regularising toward .6/10 changes almost nothing (the selector already chose tr5>=.45/.6 then tr10>=.625 in 2026-11/12); the nested gain is real versus placebo (100% of sweeps) but statistically weak versus the real builder (CI includes 0) and the December choice still ends with 3 hold-out slips. The +44.7 (N3) is an upper bound that uses the .6/10 value found on the same days; the honest nested number is +27..+28 (defl +9..+11), 26/27 +11..+19. UD4: N1 +25.0 (defl +3.9, 26/27 +26.0, HO +41.1 on 17), regularised lam .03 +26.7 (defl +9.2, 26/27 +28.5, HO +110.1 on 14, dd 13.2u), paired +13.1 [-9.6,+35.4].

## Task 3 - Sleeper / Fliff (trailing rebuilt from PP rows, qualification snapshots from PP legs, PM pricing = PP table x native mult, payouts UNCONFIRMED); Betr n/a
| structure | N0 ungated | N1 gated | N3 tr10>=.6 | extHO paired | placebo gain real vs mean | note |
|---|---|---|---|---|---|---|
| SL PP2P n10 | -37.8 (324 slips, 33d, dd 129.8u) | -39.5 (294) | -15.7 (36 slips, 5d) | N1 +1.1 [-26,+26]; N3 -22.6 | +.123 vs +1.130 (12%) | gate = volume artifact |
| SL PP3P n10 | -35.8 (309) | +1.1 (15 slips, 5d) | -43.1 (17) | N1 -24.0; N3 -45.2 | +2.218 vs +2.034 (62%) | thin, placebo-equal |
| SL PP4F n6 | -10.9 (20) | -36.0 (17) | -57.5 (14) | -9.8 / -1.4 | -.079 vs -.006 | thin |
| SL PP5F n6 | -42.1 (12) | -13.1 (16) | n/a | +21.8 [+2.5,+45.5] / +58.5 | +.059 vs +.029 (62%) | 9 days, 12-16 slips |
| FL PP2P n10 | -3.6 (44 slips, 5d) | +23.8 (40) | +21.3 (40) | +10.5 [-45.7,+70.3] / +15.2 | +.222 vs -.081 (100%) | 5 bet days, HO -32 / -24 (67 / 65) |
| FL PP3P n10 | +2.2 (38) | +21.6 (33) | n/a | +19.6 / +40.4 | +.126 vs +.005 (75%) | 5 days |
| FL PP4F / PP5F | n/a | n/a | n/a | - | - | no qualified slips (<100 slips before first month) |
Main effect tables show tr10>=.55-.65 du positive on SL/FL (e.g. SL PP4F .65 +57% dROI, 6/6 cells) but at vol .08-.35 of the ungated slips; these are 5-33 bet days and 12-67 slips per series. No 25/26 rows exist (boards start 2026-10-20). Verdict: INSUFFICIENT (not evidence for or against); reject until >= 60 bet days and confirmed price tables. The ungated Sleeper builder itself is -36..-42% on the PP-table proxy.

## Task 3b - PrizePicks (153 days; same grid, plus smooth surface)
| PP | N0 ungated | N1 raw | N1 regularised | N3 tr10>=.6 | N1 minus N0 IS | stable region (du>0 in IS and both seasons) |
|---|---|---|---|---|---|---|
| PP2P n10 | +10.5 (defl -4.7, 26/27 +12.1) | +1.2 (-19.3) | +1.2 | -16.1 | -9.3 [-33.2,+14.0] | 0 of 80 |
| PP3P n10 | -0.2 | +14.1 (defl -11.3, 213 slips, HO -47.8) | +13.4 | -7.5 | +14.3 [-18.9,+46.7] | 0 of 80 |
| PP4F n6 | +14.7 (defl -2.4) | -13.6 | -13.6 | +0.9 | -28.4 [-47.2,-9.2] P(<=0) .99 | 0 of 80 |
| PP5F n6 | +17.7 (defl -9.9) | -14.0 (26/27 -47.6) | -8.3 | -7.2 | -31.7 [-67.1,+1.8] | 0 of 80 |
PP mechanism: tr10 slope -.010 (t -0.3), no pass/fail gap; neighbours of tr10>=.6 positive in 1-3 of 8; extended hold-out paired is mixed (PP5F N1 -79 [-145,-23]; smoothed variants +63..+93 on 10 days are one noisy window, not a rule). The gate does not work on PP at any window or threshold; PP stays negative (confirms r12).

## Task 4 - gate x builder PRIMARY (UDBR sr + UDHR rav_hand_shr, each 2Px2 T.55 RK5 + 4Fx1 RK3, caps P3L2G6; strict monthly WFA; gate applied to each set's pool after qualification; 154 regular days to 12-21)
Reproduction of the primary: 3.50 spd, 539 slips, +18.2 (defl +10.2), 25/26 +19.3, 26/27 +16.1, HO +57.3 (33), lose 56%, run 6, dd 18.5u, drought 21d = r10/r11 numbers.
| set (gate on both sets unless noted) | spd | slips | ROI | defl | 25/26 | 26/27 | HO 12-10..21 (n) | lose % | run | dd u | drought | paired vs primary IS |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| primary UDBR+UDHR P3L2G6 | 3.50 | 539 | +18.2 | +10.2 | +19.3 | +16.1 | +57.3 (33) | 56* | 6 | 18.5 | 21 | - |
| tr10>=.6 | 2.97 | 419 | +13.7 | +5.7 | +11.2 | +20.4 | +47.7 (21) | 48** | 4 | 38.0 | 56 | -4.6 [-20.9,+11.6] |
| tr10>=.55 | 3.05 | 442 | +7.0 | -1.0 | +2.3 | +18.9 | +62.5 (24) | - | 5 | 41.3 | 56 | -11.2 |
| tr10>=.65 | 2.58 | 328 | +5.9 | -2.1 | -1.3 | +28.7 | +61.6 (19) | - | 5 | 38.9 | 95 | -12.3 |
| tr5>=.6 | 3.13 | 457 | +7.0 | -1.0 | +11.4 | -3.8 | -5.3 (26) | - | 5 | 28.9 | 56 | -11.2 |
| trav>=.6 | 2.96 | 421 | +3.1 | -4.9 | +0.4 | +10.3 | +42.7 (22) | - | 6 | 41.0 | 56 | -15.1 |
| trb10>=.6 | 2.96 | 421 | +13.7 | +5.7 | +11.2 | +20.3 | +40.7 (22) | - | 6 | 39.5 | 56 | -4.5 |
| trc14>=.6 | 2.78 | 375 | -3.9 | -11.9 | -7.2 | +5.4 | +0.5 | - | 6 | 31.1 | 135 | -22.1 [-37,-7] |
| tr15>=.6 / tr20>=.6 | 2.85 / 2.56 | 379 / 328 | +14.6 / +5.6 | +6.6 / -2.4 | +9.0 / -5.2 | +33.8 / +42.3 | +39.7 / +85.0 | - | 9 / 8 | 43.0 / 48.5 | 72 / 94 | -3.6 / -12.6 |
| tr10>=.6 on 2P sets only | 3.89 | 568 | +18.1 | +10.1 | +22.1 | +7.6 | +61.3 (30) | 53 | 7 | 32.3 | 57 | -0.1 [-13.5,+12.8] |
| tr10>=.6 on 4F sets only | 3.70 | 570 | +19.2 | +11.2 | +13.3 | +34.1 | +59.6 (27) | 51 | 6 | 16.8 | 19 | +1.0 [-11.8,+14.8] |
| T.53 + tr10>=.6 | 3.27 | 504 | +23.1 | +15.1 | +12.7 | +44.3 | +30.3 (34) | - | 6 | 19.5 | 29 | +4.9 [-13.2,+22.5] |
| T.57 + tr10>=.6 | 2.58 | 266 | +19.5 | +11.5 | +17.9 | +27.3 | +64.7 (17) | - | 4 | 23.5 | 73 | +1.3 [-20.3,+22.9] |
| T.53 ungated / T.57 ungated | 3.90 / 3.20 | 601 / 371 | +12.0 / +23.3 | +4.0 / +15.3 | +3.1 / +23.5 | +28.0 / +21.9 | +13.4 / +33.3 | - | 5 / 6 | 58.6 / 29.9 | 92 / 40 | -6.2 / +5.1 |
(* losing-day shares from r10/r11: primary 56%; the r13c table prints run/dd/drought only for the rows I list; ** tr10>=.6: 48%.) Betting days: primary 154, tr10>=.6 141.
Findings: (1) The gate does NOT improve the primary: -4.6 ROI [-20.9,+11.6], du/day -.27, drawdown doubles (18.5u -> 38.0u at 1u), drought 21 -> 56 days, longest losing run 6 -> 4, losing days 56% -> 48% of the fewer days. The primary's own T.55 RK5/RK3 qualification plus UD sr/rav fill already selects the legs the gate selects (r12 gains were on the weaker T.535 RK7 pool, where the gate removes legs the T.55 cell never had). (2) On either family alone the gate is neutral (2P-only -0.1, 4F-only +1.0). (3) Gate on top of T.53: +23.1 (defl +15.1, 26/27 +44.3) with dd 19.5u, drought 29d, i.e. the gate lets the primary run one threshold looser and still hold; but paired vs the primary only +4.9 [-13.2,+22.5] and the T.53 cell has a known cliff in 25/26 (+12.7 here, -6.0 ungated), so this is a SHADOW idea, not adopt. (4) Placebo on the primary: tr10>=.6 real ROI +13.7 / du -.266 vs placebo ROI mean +10.7 (max +39.9) / du -.349 (max +.426), real exceeds 60%; tr5 40%; trav 20%: the gate on the primary is placebo-level. (5) December: the gated primary has 21 hold-out slips (+47.7) vs 33 (+57.3): day detail 12-12 +1.08u vs +16.56u, 12-21 +1.50u vs +9.04u; the two days that carry the primary profit lose their best slips to the gate.

## Task 5 - By app (best candidates, IS = to 12-12 unless marked; slips/day at 1u, nested unless marked)
| app | structure | slips/day | ROI | defl | 25/26 | 26/27 | ext HO | losing days % | longest run | max DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | UD2 n10 N3 tr10>=.6 (T/RK nested; .6/10 chosen on the same days = upper bound) | 7.4 | +44.7 | +28.3 | +54.9 (Mar-Apr) | +29.1 | +62.1 (45) | 30 | 3 | 22.5u | SHADOW (frozen r12 spec) |
| UD | UD2 n10 N1 over (cell, thr) with trE | 6.2 | +32.2 | +11.7 | +32.6 | +31.3 | +72.1 (33) | 39 | 3 | 25.0u | SHADOW-candidate (new, needs frozen forward test) |
| UD | UD2 n10 N1 over (cell, thr) with trav | 7.9 | +35.2 | +14.1 | +52.9 | +11.0 | +57.2 (46) | 36 | 5 | 37.5u | SHADOW-candidate |
| UD | UD2 n10 N1 window x thr x cell, regularised .6/10 | 6.4 | +27.6 | +9.2 | +31.9 | +13.4 | -100 (3) | 42 | 5 | 30.0u | shadow only (honest nested) |
| UD | UD4 n6 N3 trav>=.6 | 2.6 | +49.1 | +25.8 | +53.0 | +41.3 | +83.6 (14) | 52 | 5 | 10.2u | SHADOW (paired +35.5 [+6.6,+61.9]) |
| UD | UD4 n6 N1 regularised lam .03 | 3.2 | +26.7 | +9.2 | +26.0 | +28.5 | +110.1 (14) | 51 | 5 | 13.2u | shadow |
| UD | PRIMARY UDBR+UDHR P3L2G6 + tr10>=.6 | 2.97 | +13.7 | +5.7 | +11.2 | +20.4 | +47.7 (21) | 48 | 4 | 38.0u | REJECT (below primary) |
| UD | PRIMARY ungated (reference) | 3.50 | +18.2 | +10.2 | +19.3 | +16.1 | +57.3 (33) | 56 | 6 | 18.5u | adopt (unchanged) |
| UD | T.53 + tr10>=.6 on the primary | 3.27 | +23.1 | +15.1 | +12.7 | +44.3 | +30.3 (34) | - | 6 | 19.5u | shadow |
| PP | PP2P/3P/4F/5F nested gated | 2.6-4.3 | -14..+14 | -35..-11 | - | - | mixed | 47-68 | 4-15 | 28-47u | REJECT |
| Sleeper | PP-proxy PM, tr from PP | 3-9 | -39..+1 | na | - | -39..+1 | - | 40-80 | 1-7 | 4-118u | INSUFFICIENT / reject |
| Fliff | PP2P/3P | 6.6-8.0 | +21..+24 (40 / 33 slips, 5d) | na | - | same | -29..-32 (67 / 76) | 20 | 1 | 0.8-6.0u | INSUFFICIENT / reject |
| Betr | none (no rows) | - | - | - | - | - | - | - | - | - | n/a, PP result transfers (reject) |

## Honest verdicts
- Mechanism: the tr10 gate captures persistence of player/prop outcomes against UD's lines (both sides pooled works equally; game-log form against the current line does not), concentrated in low-minutes and long-rest legs and in Unders. Per-leg t about 1.1: the profit comes from slip-level selection. Not proven causal.
- Why 15/20 and .55 fail: dilution across rotated regimes and re-admission of the weak .55-.6 band; the signal needs the "not cold, confirmed" 5-10 appearance window; PP has no such residual.
- Stable region: not smooth in (window x thr). UD2 positive in all of IS/25-26/26-27 only at tr5 .525-.60 and tr10 .50; tr10>=.6 is a spike; UD4 has none. Regularised nested selection reaches +27.6 (defl +9.2..+11.2), N3 +44.7 is an upper bound. The feature family (tr10, trb10, trav, trE) is smoother than the parameter surface: trE/trav hold better in December under full nesting.
- Primary: the gate does not add to UDBR/UDHR P3L2G6 (-4.6; drawdown and drought worse; placebo-level). The gate is a lever for the looser T.535-T.53 pools, not for the T.55 primary.
- PP/SL/FL/Betr: no usable gain; PP clearly negative, SL/FL insufficient.
- Known limits: UD feature families picked after r11/r12 (in-sample), thr grid coarse because tr5/tr10 take few values, single 11-day hold-out, 12 placebo sweeps (UD) / 8 (others), Sleeper/Fliff only 5 bet days per nested series.

## Next 5
1. Freeze a shadow for UD2 T.535 cells with gate = trE>=.6 and trav>=.6 beside the r12 tr10 spec (same SPEC S1-S7 text, features computed as-of).
2. Test trE/trav/trb10 with a pre-registered grid where thresholds are scored on disjoint days (2-fold by month), because tr5/tr10 values are discrete.
3. T.53-.535 primary with the gate: confirm the 25/26 cliff is gone with more 25/26 data (only Mar-Apr nested exist).
4. Minutes-regime interaction (m5 low / rest > 2) as a pre-registered gate component, to check whether the mechanism holds as a filter.
5. Re-run Sleeper/Fliff after >= 60 bet days with confirmed payout tables; Betr after it has graded rows.
