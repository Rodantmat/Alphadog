# AGENT_STRUCTURE_LOG_R13 (structure finder, round 13, AlphaDog NBA, 2026-12-22/23)

Engines: nba/research_structure_r13.py (killed agent's code; full run r13a completed: PLAT, PLB, TIER, DEPTH) and nba/research_structure_r13b.py (this agent: LAD, DEPTH2, APP, RECALC). Runs r13a, r13bL, r13bD, r13bA, r13bRECALC; tables nba_research.x_structure_r13_lines / _cells / _series. Smoke runs r13smoke*, r13bsmoke*.
Window 2026-01-01..12-21, 154 regular days (25/26 = 95 d, 26/27 = 59 d), HO = 12-10..12-21, void-aware, playoffs skipped, monthly as-of qualification (n>=60), deflated = raw - 8 pts, paired CIs = 7-day block bootstrap, placebo = outcome shuffle (3 seeds). Primary reproduced exactly (UDBR+UDHR T.55 P3L2G6: 3.48 spd, +17.5, 25/26 +19.6, 26/27 +13.4, HO +39.8, 56% losing, run 6, drought 21 d, DD 17.5u).
IMPORTANT measurement fix: the old "drought" is calendar days and includes the Apr-Oct off-season, so every set whose high-water was set in spring shows 220-330 d (T.57+ sets: 239-263 d). RECALC/DEPTH2/LAD also report IN-SEASON drought (gaps between bet days capped at 7 d). The owner target "drought < 40 d" is therefore evaluated in-season.

## Task 1 - plateau T .55-.62 (UD B+H = UDBR+UDHR sets, P3L2G6 / P4L3G8): HUMP, NOT A SPIKE; nested walk-forward does not beat T.55 significantly
| T | .55 | .56 | .57 | .58 | .59 | .60 | .61 | .62 |
|---|---|---|---|---|---|---|---|---|
| ROI P3L2G6 | +17.5 | +21.1 | +23.4 | +28.7 | +22.3 | +12.0 | +4.5 | +12.6 |
| ROI P4L3G8 | +18.1 | +24.2 | +28.2 | +25.0 | +16.8 | +8.8 | -0.6 | +10.2 |
| spd P3 / P4 | 3.48/4.78 | 3.21/4.40 | 3.15/4.42 | 3.09/4.13 | 2.86/3.85 | 2.68/3.37 | 1.91/2.17 | 1.48/1.53 |
| 25/26 P4 | +19.1 | +25.5 | +28.1 | +22.3 | +12.9 | +3.0 | -11.2 | +3.5 |
| 26/27 P4 | +16.0 | +21.2 | +28.4 | +48.4 | +48.4 | +48.4 | +27.8 | +28.8 |
| 26/27 bet-days / staked slips (P3) | 59 / 182 | 56 / 161 | 21 / 53 | 16 / 42 | 16 / 42 | 16 / 42 | 15 / 44 | 14 / 26 |
| paired dROI vs .55 P4 [90% CI] | - | +6.2 [-5.3,+18.8] | +10.1 [-8.3,+29.5] | +7.0 [-10.1,+25.0] | -1.2 [-16.2,+14.2] | -9.3 [-25.6,+9.0] | -18.7 | -7.9 |
| placebo (P3, shuffle max) | real +17.5 vs +1.8 | +21.1 vs +4.3 | +23.4 vs +4.4 | +28.7 vs +6.4 | +22.3 vs +8.0 | +12.0 vs +10.5 | +4.5 vs +24.6 NO | +12.6 vs +33.9 NO |
- Shape: ROI rises .55 -> .57/.58, falls from .59/.60; positive in both seasons T.55-.60 (P3) and .55-.59 on P4 (T.60 25/26 +3.0). Mean abs step 6.2 (P3) / 7.1 (P4); T.57 minus mean(.56,.58) = -1.5 / +3.5; T.59 minus mean(.58,.60) = +1.9 / -0.1: no isolated spike. Plateau = T.56-.59 (rule "within 6 pts of neighbours and both seasons >0": .55-.59 P3, .56-.59 P4). Beyond .60 the pool is too thin (<= 2 spd) and placebos reach the real value (.61/.62 NOT separated).
- Single-family plateaus (2P Standard RK4-6 and 4F RK4-6) are flat/humped as well (2P RK5 .55-.59: +17.8 +16.7 +15.3 +23.2 +22.2); 3F is weak (+3..+15) and 5F is spiky (meanAbsStep 15-18) -> 5F/3F excluded from any plateau claim.
- The 26/27 evidence at T>=.57 is thin: 21 / 16 bet days, 53 / 42 slips (T.57 / T.59) vs 59 days / 182 slips at T.55. Oct-Nov 2P RK5 pool averages 1.4 / 0.0 legs/day at T.57 / T.59 (T.55: 12.7 / 9.9) - these sets are inactive on 26/27 thin boards.
- Nested walk-forward (month m chooses T from trailing staked ROI, n>=40, default .55 until then): P3L2G6 nested +11.0 (raw/shrink; picks .55 .56 .56 .57 .58...) / +13.7 (smooth, restricted {.55,.57,.59}), paired vs fixed T.55 -6.5 [-22.4,+9.5] / -3.8 [-19.7,+13.0]; P4L3G8 nested +18.4 (all 4 rules; picks .57 from Feb), paired vs T.55 +0.3 [-12.9,+15.3], vs fixed T.57 -9.8 [-23.0,+1.8]. Post-Feb only (after the warm-up): nested +21.2..+27.7 vs fixed .55 +20.2..+22.1 vs fixed .57 +21.2..+27.7. Nested shuffle placebo max +2.6..+4.2 vs real +11.0..+13.7: separated from noise, but the honest walk-forward gain over T.55 is about 0 to +5 pts with CIs that include 0.
- VERDICT task 1: T.57/T.59 are a plateau (T.56-.59), not a spike; the gain over T.55 (+5..+10 pts raw, +4.7..+10.1 paired) is NOT statistically established (CIs include 0, nested selection reproduces only T.55-level ROI). Treat as SHADOW-strong, decide by forward test.

## Task 2 - tiered composition: core high-T + lower-T fillers (r13a TIER) and the 6-30 slips/day ladder (r13bL LAD)
Weights = multiples of the core unit; "defl" = ROI - 8; drought cal/in-season in days; DD = 1u-core drawdown (weighted units).
### 2a Small tiers (P3L2G6 unless noted; paired vs T.55 primary 1u; none has a CI excluding 0)
| composition | spd | ROI (defl) | 25/26 | 26/27 | HO | losing | run | drought cal/in-season | DD 1u | paired |
|---|---|---|---|---|---|---|---|---|---|---|
| T.55 primary | 3.48 | +17.5 (+9.5) | 19.6 | 13.4 | +39.8 | 56% | 6 | 21/21 | 17.5u | - |
| C59 alone | 2.86 | +22.3 (+14.3) | 17.2 | 55.4 | +60.7 | 44% | 4 | 239/49 | 17.7u | +4.7 [-13.7,+23.2] |
| C57 alone | 3.15 | +23.4 (+15.4) | 22.8 | 26.8 | +33.3 | 49% | 6 | 263/53 | 29.9u | +5.9 [-14.0,+26.6] |
| C59 + F55 w.5 always | 3.78 | +18.5 (+10.5) | 16.7 | 23.8 | +53.9 | 46% | 6 | 41/41 | 19.0u | +1.0 [-11.5,+12.7] |
| C59 + F55 w.5 sparse | 2.99 | +20.4 (+12.4) | 19.0 | 24.1 | +57.9 | 47% | 6 | 49/- | 17.7u | +2.9 [-12.0,+17.3] |
| C59 + F57 w.5 always | 3.22 | +22.0 (+14.0) | 18.4 | 44.7 | +54.4 | 43% | 4 | 239/- | 19.5u | +4.5 [-12.7,+21.8] |
| C57 + F55 w.25 always | 3.66 | +21.6 (+13.6) | 22.0 | 20.3 | +35.0 | 50% | 6 | 258/74 | 31.4u | +4.1 [-12.9,+21.6] |
| C57 + F55 w.25 always P4L3G8 | 5.26 | +26.3 (+18.3) | 27.1 | 22.6 | +44.8 | 55% | 6 | 242/58 | 33.5u | +8.2 [-6.8,+23.9] |
| C57 + F55 w1 always P4L3G8 | 5.26 | +22.6 (+14.6) | 24.6 | 18.4 | +48.0 | 54% | 7 | 219/- | 30.5u | +4.5 [-4.9,+14.5] |
| C57 + F55 w1 empty P4L3G8 | 4.36 | +26.6 (+18.6) | 28.1 | 23.5 | +54.3 | 53% | 6 | 212/46 | 35.2u | +8.5 [-4.7,+23.0] |
Pre-registered picks: rule (a) min drought with ROI>=18, both seasons>0, HO>0 = C59+F55 w.5 always P3L2G6 (3.78 spd, +18.5, drought 41 d, losing 46%, run 6); rule (b) same row; rule (c) max ROI at spd>=3.5: C57+F55 w.25 always P3L2G6 (+21.6, drought 258 cal/74 in-season); P4L3G8 (a): C57+F55 w1 empty (+26.6, 4.36 spd), (b) none, (c) C57+F55 w.25 empty (+27.7). Finding: fillers at T.55 pull every high-T core toward the primary (ROI -2..-6 pts vs the core alone) but cut the long underwater stretch (C59: 49 -> 41 d, losing 44% -> 46%); the target (drought < 40 d AND losing < 55% AND ROI >= +18) is met only by the depth-aware rows of Task 3 and by C59+F55 w.5 at 41 d (borderline).
### 2b Ladder 6-30 slips/day (priority B59,H59,G59,B57,H57,B55,H55 then the R11 wide Under-only sources + new UX* T.48 sources; caps P3L2G6..P16L12G32; TIER = stake weights 1 / .5 / .25 / .1, FLAT = all 1, BASE = R11 flat T.55 ladder)
| target | scheme: k / caps | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | losing | run | drought cal/in-season | DD 1u | DD p95 hc @0.1/0.2/0.3u | paired vs T.55 primary | paired vs BASE same target |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | TIER k5 P5L4G10 | 6.06 | +21.5 (+13.5) | 19.6 | 36.4 | +45.0 (38) | 53% | 10 | 257/47 | 56.1u | 9.6/19.2/28.8 | +4.0 [-15.4,+24.5] | +7.9 [-8.1,+24.6] |
| 6 | BASE (R11) k3 P5L4G10 | 6.56 | +13.6 (+5.6) | 12.8 | 15.0 | +16.4 | 54% | 6 | 36/36 | 31.5u | - | -4.0 [-13.3,+5.4] | - |
| 8 | TIER k6 P8L6G16 | 7.62 | +18.8 (+10.8) | 17.3 | 26.6 | +52.4 (51) | 55% | 6 | 250/66 | 72.0u | 10.9/21.8/32.7 | +1.2 [-14.9,+18.0] | +7.4 [-6.0,+21.2] |
| 10 | TIER k8 P8L6G16 | 10.19 | +17.8 (+9.8) | 17.0 | 21.2 | +44.7 (62) | 54% | 6 | 249/65 | 72.5u | 11.0/22.1/33.1 | +0.3 [-15.1,+16.4] | +9.3 [-3.1,+22.2] |
| 10 | BASE k4 P8L6G16 | 10.13 | +8.5 (+0.5) | 9.2 | 7.1 | +14.4 | 55% | 6 | 56/56 | 47.2u | - | -9.0 | - |
| 12 | TIER k8 P12L10G24 | 11.68 | +19.1 (+11.1) | 18.6 | 20.9 | +43.6 (63) | 54% | 6 | 246/62 | 73.5u | 10.9/21.9/32.8 | +1.5 [-13.7,+17.2] | +10.6 [-1.1,+23.0] |
| 15 | TIER k10 P10L8G20 | 14.36 | +17.7 (+9.7) | 17.9 | 16.9 | +36.4 (75) | 54% | 6 | 246/62 | 73.1u | - | +0.2 [-14.3,+14.8] | +9.0 [-1.2,+19.8] |
| 20 | TIER k12 P16L12G32 | 19.05 | +16.2 (+8.2) | 16.0 | 17.0 | +30.7 (87) | 57% | 6 | 221/58 | 82.0u | 12.6/25.3/37.9 | -1.3 [-15.0,+12.7] | +7.5 [-2.4,+17.6] |
| 25 | TIER k16 P16L12G32 | 25.51 | +15.6 (+7.6) | 15.0 | 17.5 | +30.4 (95) | 54% | 6 | 221/58 | 82.2u | - | -1.9 [-15.1,+11.6] | +8.9 [-0.4,+18.3] |
| 30 | TIER k18 P16L12G32 | 30.24 | +14.6 (+6.6) | 14.5 | 15.0 | +28.0 (99) | 53% | 6 | 221/58 | 83.6u | 13.4/26.7/40.1 | -2.9 [-15.9,+10.3] | +9.3 [+0.3,+18.6] |
| 30 | BASE k13 | 28.62 | +5.3 (-2.7) | 3.3 | 8.8 | +6.9 | 57% | 5 | 82/82 | 119.8u | - | -12.2 [-23.7,-0.9] | - |
| 30 | FLAT k18 | 30.24 | +7.1 (-0.9) | 5.6 | 9.9 | +13.3 | 53% | 6 | 206/73 | 148.9u | - | -10.4 | - |
Reading: (1) putting the high-T sources first and stake-weighting the wide fillers (.5/.25/.1) keeps ROI positive in BOTH seasons at every volume to 30/day and lifts deflated ROI from R11's -2.7..+5.6 to +6.6..+13.5 (paired vs same-volume flat ladder +7..+11 pts, CI mostly incl. 0; only 30/day excludes 0); (2) the gain over the T.55 primary itself is zero beyond 6/day (paired -2.9..+4.0, all CIs include 0): volume costs ROI points but not sign; (3) NO ladder row meets drought < 40 d (in-season 47-66 d) nor run <= 6 at 6/day; DD (1u core) 56-84u, i.e. at 0.1u core stake p95 DD hc 10-13u; profit/day at 1u core: +0.4 (6/d) .. +1.0 (30/d) vs +0.27 primary (paired dProfit/day CI includes 0 except FLAT12/15/20/25 vs primary). Deflated ROI 8 pts is the honest cut; 20-30/day sits at +6.6..+8.2 deflated but on 0.1-weight sources whose stand-alone ROI is ~0 (R11) - treat the >12/day rows as shadow. (4) FLAT rows show the same sign but 6-8 pts lower: stake weighting, not extra sources, is what keeps volume positive.
Verdict: 6/day TIER6 = SHADOW (drought 47 d in-season, run 10, DD 56u); 8-12/day TIER = SHADOW weak; 15-30/day = SHADOW at <=0.05-0.1u only if the owner wants volume (deflated +6.6..+9.7); none beats a depth-aware 3-5/day set on losing runs / drought.

## Task 3 - pool-depth-aware thresholds (r13a DEPTH + r13bD DEPTH2)
Rule (known at build time): highest T in the grid whose own as-of pool (same RK, excl hi) has >= Dmin legs today, else .55. g3 = {.59,.57,.55}, g5 = {.59,...,.55}; D -> infinity converges to fixed .55 (rows g5D30 = primary, check).
| rule | P3L2G6 spd | ROI (defl) | 25/26 | 26/27 | losing | run | drought in-season | DD 1u | paired vs .55 | P4L3G8 spd | ROI (defl) | 25/26 | 26/27 | losing | run | drought | DD 1u | paired vs .55 |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| fixed .55 | 3.48 | +17.5 (+9.5) | 19.6 | 13.4 | 56% | 6 | 21 | 17.5u | - | 4.78 | +18.1 (+10.1) | 19.1 | 16.0 | 56% | 7 | 36 | 19.7u | - |
| fixed .57 | 3.15 | +23.4 | 22.8 | 26.8 | 49% | 6 | 53 | 29.9u | +5.9 [-14.0,+26.6] | 4.42 | +28.2 | 28.1 | 28.4 | 52% | 6 | 46 | 35.2u | +10.1 [-8.3,+29.5] |
| g3 D8 | 3.21 | +22.4 (+14.4) | 26.8 | 14.8 | 48% | 6 | 34 | 21.1u | +4.9 [-6.8,+17.5] | 4.56 | +23.5 (+15.5) | 26.2 | 18.5 | 53% | 7 | 34 | 31.1u | +5.4 [-4.8,+17.1] |
| g3 D16 | 3.38 | +22.5 (+14.5) | 27.4 | 13.4 | 51% | 6 | 65 | 22.5u | +5.0 [-3.9,+15.0] | 4.71 | +24.8 (+16.8) | 29.4 | 16.0 | 52% | 7 | 51 | 28.2u | +6.7 [-1.7,+16.6] P>0 .90 |
| g3 D20 | 3.42 | +20.5 (+12.5) | 24.2 | 13.4 | 54% | 6 | 30 | 16.9u | +2.9 [-2.4,+9.2] | 4.73 | +21.4 (+13.4) | 24.2 | 16.0 | 53% | 7 | 36 | 23.2u | +3.3 [-1.9,+9.6] |
| g5 D14 | 3.29 | +18.6 (+10.6) | 23.6 | 9.6 | 52% | 6 | 51 | 26.9u | +1.0 [-10.1,+12.8] | 4.65 | +23.3 (+15.3) | 29.0 | 12.7 | 53% | 7 | 48 | 31.8u | +5.2 [-3.7,+14.8] |
| g5 D18 | 3.34 | +21.3 (+13.3) | 25.6 | 13.4 | 53% | 6 | 65 | 25.9u | +3.8 [-6.0,+14.4] | 4.69 | +24.0 (+16.0) | 28.2 | 16.0 | 53% | 7 | 51 | 32.4u | +5.9 [-3.0,+16.2] |
| g5 D24 | 3.41 | +18.3 | 20.9 | 13.4 | 52% | 6 | 48 | 17.8u | +0.8 | 4.74 | +18.6 | 20.0 | 16.0 | 55% | 7 | 65 | 32.3u | +0.6 |
- All 36 depth rule x cap rows (r13a adapt6-14 + DEPTH2 incl. the D30 identity row) are positive in both seasons; 34 of 36 have paired dROI >= -0.8 vs fixed .55 (exceptions adapt12 P3 -2.9, g3 D6 P3 -3.3; range -3.3..+6.7), no CI excludes 0; dependence on D is NOT monotone (g5: D14 +1.0/+5.2, D16 +2.5/+5.3, D18 +3.8/+5.9, D20 -0.4/+1.5, D24 +0.8/+0.6) -> the individual D is noise, the sign (>= T.55) is stable. Thin-day ROI (pool < 9 legs, 16 days, all 26/27): T.55 +8.4 (P3) / +16.4 (P4) vs deep-day +18.3 / +18.2: thin days are not worse at T.55, so there is no case for skipping them.
- In-season drought and losing days meeting the owner target (drought < 40 d, losing < 55%, ROI >= +18): g3 D8 P3L2G6 (34 d, 48%, +22.4), g3 D20 P3L2G6 (30 d, 54%, +20.5, DD 16.9u = primary-like), g3 D20 P4L3G8 (36 d, 53%, +21.4), g3 D8 P4L3G8 (34 d, 53%, +23.5, DD 31u). Best paired gain / P(>0): g3 D16 P4L3G8 (+6.7, P .90, but drought 51 d).
- Tiered "adaptive core + F55 filler" (DEPTH2T) is WORSE than the adaptive core alone (ROI +9.8..+19.1, paired -8.3..+1.6; w1 always P3 -2.5..-3.3 with CI excluding 0): reject the combination.
- Verdict task 3: depth-aware g3 D20 (and D8) is the best answer to the owner's drought/frustration target while staying near the primary's risk; evidence = SHADOW-strong, forward-test (SPEC patch UDBD/UDHD).

## Task 4 - frozen forward-test SPEC patch (text only)
File nba/research/SPEC_STRUCTURE_R13_FORWARD.md (same content in /home/claude/w/r13out/): new shadow SPECS UDB59/UDH59 (T.59, P3L2G6), UDB57/UDH57 (T.57, P4L3G8), UDBD/UDHD (g3 depth rule D20, caps P4L3G8, key tdepth), stake 0 until elected; record table nba_research.x_structure_r13_shadow; review gate frozen (30 graded days: promote only if raw ROI >= +10, deflated > 0, paired dROI >= +2 with P>=.80, losing days <= 55%, in-season drought <= 40 d, no day > 35% of profit; drop if ROI < 0 or paired < -3 or run >= 9 or drought > 60 d). The builder was NOT edited.

## Task 5 - per-app structure tables (r13bA; independent sets, T .55/.57/.59, RK5, n 1 and 3; PP-leg history 2026, Betr = PP legs priced with the measured Betr Perfect/Dynamic tables (no Betr graded own-board history exists); Sleeper/Fliff = own graded legs since 2026-10-20, 26/27 only, payout scale x0.9 shown, tables unconfirmed)
PP (mean over T x n; both-seasons-positive cells / cells; losing days; max run):
| shape | mean ROI | 25/26 | 26/27 | both-pos | losing | run | verdict |
|---|---|---|---|---|---|---|---|
| 2P x1 / x3 | -5.8 / -3.2 | -18.3 / -11.4 | +15.2 / +10.4 | 0/3, 0/3 | 65 / 46% | 15 / 10 | reject |
| 3P x1 / x3 | +7.5 / +5.7 | -2.4 / -0.9 | +23.8 / +14.1 | 1/3, 0/3 | 81 / 66% | 22 / 12 | reject |
| 4P x1 / x3 | +7.8 / +9.5 | +2.8 / +6.5 | +13.9 / +10.6 | 0/2, 1/3 | 88 / 79% | 28 / 22 | reject (lottery) |
| 5P x1 / x3 | +13.6 / +12.5 | +11.1 / +20.9 | +14.8 / -9.0 | 1/2, 0/2 | 94 / 89% | 60 / 36 | reject |
| 6P x1 / x3 | +31.7 / +22.8 | +23.6 / +27.9 | +60.8 / +9.1 | 1/2, 1/2 | 96 / 95% | 101 / 42 | reject (lottery) |
| 3F x1 / x3 | -4.8 / -4.5 | -12.2 / -8.8 | +7.5 / +0.9 | 0/3, 0/3 | 42 / 51% | 9 | reject |
| 4F x1 / x3 | +9.1 / +13.1 | +8.1 / +6.4 | +9.7 / +17.7 | 0/2, 2/3 | 57 / 58% | 10 / 9 | shadow <= 0.1u |
| 5F x1 / x3 | +16.4 / +10.2 | +17.5 / +13.3 | +11.2 / +2.1 | 2/2, 2/2 | 67 / 70% | 15 / 20 | shadow <= 0.1u |
| 6F x1 / x3 | +29.1 / +20.3 | +24.6 / +21.9 | +44.4 / +16.5 | 2/2, 2/2 | 80 / 83% | 21 / 25 | lottery, reject (HO -49..-63) |
PP picks (rule: both seasons >0 with a T neighbour): 6Fx1 T.57 +49.9 (HO -62.9, lose 82%, run 21); 6Fx3 T.57 +32.1; 4Fx3 T.59 +26.4 (25/26 +7.8, 26/27 +41.2, n 72, HO -2.4, lose 57%, run 9, DD 14.5u); 5Fx1 T.57 +22.7 (26/27 +0.6); 5Fx3 T.57 +18.4 (24.0 / 3.5, HO +2.0, lose 64%, run 15, DD 23.5u).
Betr (PP legs, Betr tables): 2F/3F/2P negative (-7..-17); 4F..5F ~0 (-2..+4); 6Fx1 mean +13.5 (7.3 / 36.3, 1 of 2 cells both-pos); 7Fx3 +25.5 (39.3 / -9.6) fails 26/27; 6P lotteries 95% losing. No cell passes the selection rule: REJECT, stake 0 (shadow tracking only).
Sleeper native (x0.9 payout): every shape negative, 26/27 -23..-53 (2P -29/-35, 3P -23/-24, 4P -28/-33, 3F -48, 4F -47..-53, 5F -48..-50), losing days 49-94%: REJECT.
Fliff native (PP proxy x0.9): 3Px1 +2.4 mean (T.57 cell +19.4 on n 42, HO +30.7 n 10, DD 4u; T.55/.53 cells negative), 3Px2 -2.8, 2P -9..-12, 4P -5..-13, 3F/4F/5F -31..-39: only the single 3Px1 T.57 cell is positive; n 42, 26/27 only, unconfirmed payout: SHADOW 0.

## Election table (UD ROI 1u/slip; stake = core-unit stake whose p95 100-day DD haircut is ~ 10-17u; drought = calendar / in-season days)
| app | set | slips/day | ROI (deflated) | 25/26 | 26/27 | hold-out (n) | losing days | longest run | drought cal/in-season | max DD 1u | stake | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | T.55 primary B+H P3L2G6 | 3.48 | +17.5 (+9.5) | +19.6 | +13.4 | +39.8 (32) | 56% | 6 | 21/21 | 17.5u | 0.3u | ADOPTED (stays) |
| UD | depth g3 D20 P3L2G6 | 3.42 | +20.5 (+12.5) | +24.2 | +13.4 | +39.8 (32) | 54% | 6 | 30/30 | 16.9u | 0.3u | SHADOW-strong (meets drought < 40, losing < 55) |
| UD | depth g3 D8 P3L2G6 | 3.21 | +22.4 (+14.4) | +26.8 | +14.8 | +53.6 (31) | 48% | 6 | 34/34 | 21.1u | 0.2-0.3u | SHADOW-strong (meets targets, best ROI of the group) |
| UD | depth g3 D20 P4L3G8 | 4.73 | +21.4 (+13.4) | +24.2 | +16.0 | +40.5 (44) | 53% | 7 | 36/36 | 23.2u | 0.2u | SHADOW-strong (meets targets, +1.3 spd) |
| UD | depth g3 D16 P4L3G8 | 4.71 | +24.8 (+16.8) | +29.4 | +16.0 | +40.5 (44) | 52% | 7 | 51/51 | 28.2u | 0.2u | SHADOW (paired +6.7, P .90; drought 51) |
| UD | C59 + F55 w.5 always P3L2G6 | 3.78 | +18.5 (+10.5) | +16.7 | +23.8 | +53.9 (28) | 46% | 6 | 41/41 | 19.0u | 0.2-0.3u | SHADOW (lowest losing days, drought 41) |
| UD | fixed T.59 B+H P3L2G6 | 2.86 | +22.3 (+14.3) | +17.2 | +55.4 (42 slips) | +60.7 (21) | 44% | 4 | 239/49 | 17.7u | 0.2-0.3u | SHADOW (26/27 thin) |
| UD | fixed T.57 B+H P4L3G8 | 4.42 | +28.2 (+20.2) | +28.1 | +28.4 (64 slips) | +42.9 (28) | 52% | 6 | 255/46 | 35.2u | 0.2u | SHADOW-strong / adopt-candidate (26/27 thin; paired +10.1 [-8.3,+29.5]) |
| UD | C57 + F55 w1 empty P4L3G8 | 4.36 | +26.6 (+18.6) | +28.1 | +23.5 | +54.3 (36) | 53% | 6 | 212/46 | 35.2u | 0.2u | SHADOW (26/27 223 staked slips) |
| UD | TIER6 (core + T.55 fill) P5L4G10 | 6.06 | +21.5 (+13.5) | +19.6 | +36.4 | +45.0 (38) | 53% | 10 | 257/47 | 56.1u | 0.1-0.2u | SHADOW weak (run 10) |
| UD | TIER8 / 10 / 12 (P8L6G16 / P12L10G24) | 7.6 / 10.2 / 11.7 | +18.8 / +17.8 / +19.1 (defl +10.8/+9.8/+11.1) | 17.3/17.0/18.6 | 26.6/21.2/20.9 | +52/+45/+44 | 55/54/54% | 6 | 250/249/246 / 66/65/62 | 72-74u | 0.1u | SHADOW weak (paired vs primary +0.3..+1.5; vs R11 flat +7..+11) |
| UD | TIER15 / 20 / 25 / 30 | 14.4 / 19.1 / 25.5 / 30.2 | +17.7 / +16.2 / +15.6 / +14.6 (defl +9.7/+8.2/+7.6/+6.6) | 17.9/16.0/15.0/14.5 | 16.9/17.0/17.5/15.0 | +36/+31/+30/+28 | 54/57/54/53% | 6 | 221-246 / 58-62 | 73-84u | 0.05-0.1u | SHADOW (volume only, no ROI edge over primary; hc DD 0.1u: 13u at 30/day) |
| UD | fixed T.55 flat R11 ladder 10/20/30 | 10.1 / 19.1 / 28.6 | +8.5 / +8.8 / +5.3 | 9.2/5.5/3.3 | 7.1/15.6/8.8 | +14/+10/+7 | 55/59/57% | 6/6/5 | 56/73/82 | 47-120u | 0 | REJECT (deflated ~0) |
| PP | PP5Fx3 T.57 | 1.50 | +18.4 (+10.4) | +24.0 | +3.5 | +2.0 (20) | 64% | 15 | 268/81 | 23.5u | 0.1u | SHADOW (26/27 weak) |
| PP | PP4Fx3 T.57 | 2.24 | +10.2 (+2.2) | +13.2 | +1.3 | -3.7 (27) | 61% | 8 | 267/- | 27.0u | 0.1u | SHADOW weak |
| PP | PP4Fx3 T.59 | 1.33 | +26.4 (+18.4) | +7.8 | +41.2 | -2.4 (21) | 57% | 9 | 321/55 | 14.5u | 0.1u | SHADOW (n 72) |
| PP | 6F lottery / 2P-6P Power / 3F | 1.0-1.9 | +20..+50 (6F) | + | + | -49..-63 | 80-96% | 21-101 | 296/82 | 27u | 0 | REJECT |
| Sleeper | all natives | 1-2 | -23..-53 at x0.9 | n/a | negative | - | 49-94% | 5-47 | - | - | 0 | REJECT (payout table unconfirmed) |
| Fliff | 3Px1 T.57 (single cell) | 1.0 | +19.4 (+11.4) at x0.9 | n/a | +19.4 (n 42) | +30.7 (10) | 45% | 4 | 13/13 | 4.0u | 0 | SHADOW (tracking only; all other shapes negative) |
| Betr | PP legs, Betr tables | 1-3 | -17..+25 by cell, none both-positive with neighbour | | | | | | | | 0 | REJECT |

## Limits
- 26/27 evidence for T>=.57 = 16-21 bet days / 42-64 slips; hold-out 11 days; the .57/.59 grid and the depth grid were visible during selection (multiple-comparison risk: ~18 distinct depth rules, 8 T values); every paired CI against T.55 includes 0 except the explicit negatives (DEPTH2T, FLAT ladders vs primary).
- Calendar drought includes the off-season; the in-season drought uses a 7-day gap cap. Slip-level CIs ignore same-night dependence (day-block CIs used).
- LAD wide sources (U*, UX* T.48) are Under-only hindsight choices (R11); tier weights (1/.5/.25/.1) were fixed before the run and not tuned.
- Sleeper/Fliff payout tables unconfirmed and own-board history is 54 days; Betr = PP legs with the measured Betr tables (no Betr own-board graded history). PP picks are lottery-shaped (losing 57-84%).
- Selection of an adaptive D among ~18 rules is a forking-paths problem; the forward test (frozen SPEC) is the arbiter.

## Next 5 ideas
1. Run the frozen forward test (UDB59/UDH59, UDB57/UDH57, UDBD/UDHD) for 30 graded days; evaluate once.
2. Log first-tip time per slip and the pool depth per day to test depth-aware stake (not threshold) and same-night sequencing.
3. Estimate effective independent bets per day and cap daily exposure by it (day-level dependence drives DD, not slip count).
4. Confirm Sleeper/Fliff multipliers in-app (3 slips each) before any further native test.
5. Replace the hindsight Under-only wide sources by as-of qualified lower-T sources with their own weights to make the 12-30/day rows honest.
