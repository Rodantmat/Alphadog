# AGENT ROI LOG - ENTRY 11 (round 11, 2026-12-23) - engine fix, per-app grids 6-30 slips/day, ADDENDUM72 as-of, band-atlas qualifiers/gates, UD lower/higher payout volume

Script: nba/research_roi_r11.py (workflow nba-research-run.yml; env APP MODES QUAL RUN NPL PROCS). Output table nba_research.x_roi_r11_lines (run, mode, ts, line); runs r11rep_UD, r11a72_PP, r11gPP, r11v2SLown/SLpp, r11v2FLown/FLpp, r11lpUD, r11bUD, r11bPP, r11gateUD, r11gatePP.
Read-only: no builder, production table or other workflow touched. IS = days <= 2026-12-12, HO = 12-13..12-21 (9 days, snapshots as of Dec 1). "defl" = lower 5% bound of the IS day-block bootstrap ROI. "dry" = longest drought (bet days under the high-water mark). Slips at 1u, real void evaluator, 2025-26 = Jan-Jun 2026 eval days (WF0 2026-01-01).

## Task 1 - engine fixed (by replacing it) and proved
The r10 standalone engine (research_roi_r10.py MODE T*) is RETIRED: it never matched the builder (UD2 T.545 RK3 n10 +3.3 vs +19.7) and I did not chase its differences one by one (rank key, cell qualification, side drop, calibration all differed). Instead the exact builder replica (research_roi_r9 -> r8 -> r7 -> r6 -> structure_r6: hre rank, monthly strict as-of qualification n>=60 on won*mm, hier k150 key, as-of side drop S:A:r0, real void evaluator, placeable-only for UD, c5/o10 caps) was parameterised by app: only the SQL app filter, line_type='regular', the multiplier and the payout table change; for APP=underdog the loader is the unchanged r9 function.
PROOF (MODE REPRO, UD, same run):
| config | this engine | r9 target |
|---|---|---|
| UD2 T.545 RK3 n10 c5 IS ROI | +19.70 | +19.7 (diff 0.00) |
| 25/26 | +22.13 | +22.1 |
| 26/27 | +9.00 | +9.0 |
| HO | -5.0 (35 slips) | -5.0 (35) |
| slips/day, losing days, run, dd, dry | 8.0, 40%, 3, 34.5u, 33 | 8.0 |
PASS within 1 pt (exact). Re-runs of the same UD2 T.545 RK3 cell in later runs gave +19.7 again; the cell UD2 T.535 RK5 o10 n10 gave +13.7 (r11bUD) and +10.9 (r11gateUD) with identical slip counts: a run-to-run noise floor of about +-3 pts exists (likely tie order in rank by hre or grading rows changing between runs); only paired within-run comparisons are used for decisions.
Pricing per app: PP = PP Power/Flex table, mult flat (mm=1), iid void replaced by REAL voids (board legs with no grade and no game log; 8957 PP void rows). Sleeper/Fliff "regular" rows are LADDERS (mult 1.03-8.3, hit .12-.92 vs break-even .21-.94): pricing them flat at 1.7857 gave absurd +1000..+2100% (first run, discarded, artifact of 6-pick Power on 90% legs). Final: PM price = PP table x native mm (mult/1.7857), qualification statistic won*mm (payouts UNCONFIRMED). Betr: no rows; Betr Power 2-4 (3/6/10) equals the PP Power table, so every PP Power result transfers 1:1; Betr Flex unknown.
Data depth: PP 289,758 legs (42,584 ranked), 153 eval days (2026-01..12-21); Sleeper 183,923 legs and Fliff 107,045 legs exist only from 2026-10-20 (59 eval days, 38-43 bet days to 12-12): they CANNOT satisfy the 25/26 rule; QUAL=pp variants take the qualification snapshots from PP legs (both seasons) and apply them to the app's own board.

## Task 1b - grid 6-30 slips/day, all structures 2-6 Power/Flex (MODE GRID)
Grid per app: structs PP2P-6P, PP3F-6F x 9 (T,RK) cells {.52/5,.53/7,.535/5,.535/7,.545/3,.545/5,.545/7,.54/7,.55/5} x caps {o10 (owner: <=1 shared player), c5 (r9 convention, up to 3 shared)} x as-of side drop {S:A:r0, none} x n {6,8,10,12,15,20,25,30} = 2592 cells per app (324 tasks x 8 n).
| app | cells >0 in both seasons (26/27 only for SL/FL) | best deflated >0 ? | nested pick (<=11-30) -> 12-01..12-21 |
|---|---|---|---|
| PP | 374 / 2592 (all caps) | none: every cell with defl >0 absent; best defl -1.2 | PP6P T.535 RK5 c5 n30 (+28.6% sel.) -> +15.8% on 257 slips |
| Sleeper own | 0 / 2592 | none | PP6P ... -> -46.4% (69) |
| Sleeper qual=PP | 40 / 2592 | none (best +6.5 defl -15.0, HO -27.6) | -32.8% (330) |
| Fliff own | 441 / 2592 (26/27 only) | yes, small n | PP6P T.52 RK5 o10 n6 -> -45.1% (65) |
| Fliff qual=PP | 707 / 2592 (17 bet days) | yes, n tiny | -13.4% (202) |
Best owner-rule (o10, share<=1) PP cell positive in both seasons: PP5F T.54 RK7 as-of drop n30: spd 9.2, ROI +5.7, defl -6.7, 25/26 +5.5, 26/27 +6.0, HO -8.9 (145 slips), lose 62%, run 12, dd 65.5u, dry 62. Best c5 (non-owner share 3) PP cell: PP4F T.545 RK3 as-of n6: spd 5.8, +19.7, defl -1.2, 25/26 +15.3, 26/27 +29.4, HO -8.7 (52), lose 63%, run 7, dd 83u, dry 58 (n10: spd 8.4 +18.8; n30 spd 13.5 +12.1 HO -10.8); 15-22/day: PP3P T.54 RK7 c5 n15 +12.9 (4.4 / 29.8 split, HO -15.6); 23-30/day: PP3P T.54 RK7 n25 +4.9, defl -10.5. Nothing is deflated-positive at any volume for PP; PP Flex 4-6 / Power 3 are positive as-of in both seasons only with the share-3 cap (that cap violates the owner rule and the dd/dry are large).
Fliff (PM pricing, 26/27 only, bet days 38): PP3P T.53 RK7 c5 n6 spd 5.9 +8.9 defl +7.8 HO -16.9 (54), lose 5%, run 1, dd 0.6u - the tiny drawdown is the low-multiplier ladder (hit .9 at mult ~1.1) and 38 days; HO contradicts. No Sleeper set is positive.

## Task 2 - ADDENDUM72 pool method, as-of (MODE ADD72)
Method: bucket (side, prop, rank<=RK by hre), qualifies each month only from rows BEFORE that month when v=avg(won*mm) >= T and (block-2 n>=15 implies block-2 v >= T too) = the two-season rule evaluated as-of; all sides, hre order, cap 2/day, share<=1, regular lines. 105 cells per app (7 structs x 5 T x 3 RK x n {3,6,10,15,20,30}).
| set | in-sample (ADDENDUM72) | as-of (this round) |
|---|---|---|
| PP 5F T.54 RK5 n6 (5.9/day) | +11.5 (25/26 +8.9, 26/27 +21.2) | -7.8 (defl -20.9; 25/26 -13.3, 26/27 +4.5, HO +14.6 on 48; lose 75%, run 11, dd 153u) |
| PP, all 631 cells with >=150 slips | - | 165 positive IS, 38 positive in both seasons, max defl -1.1 |
| Sleeper own / PP-qualified | +13.2 proxy | 0 positive cells (best ROI -9.9 / -1.5) |
| Fliff own | +13.2 proxy | 19 of 356 cells positive (26/27 only): PP3P T.535 RK5 n6 spd 5.9 +10.3, defl +7.0, HO +30.7 (54), lose 21%, run 2, dd 2.7u, dry 3, 38 bet days |
| Fliff PP-qualified | - | PP3P T.54 RK5 n6 +20.5 (defl +7.6), HO -2.0 (54), 45 days |
Verdict: the +11.5% PP Flex5 set is selection (in-sample qualification); as-of it is -7.8%. Sleeper nothing. Fliff PP3P is a one-season PM-priced shadow lead only. (An in-sample re-run of research_pool_slips.py without LTS=regular priced goblin/demon rows as regular and printed +322.9%: invalid, discard; the documented +11.5 stands as the reference.)

## Task 3 - band atlas rank x trailing-form (gl10/tr10 >= .6/.7/.8) inside the fixed engine (MODES BAND, GATE)
Trailing features (as-of strictly earlier): tr10 = prior on-board leg hit rate of the same player/prop/side over the last 10 appearance-days (min 6); gl10 = share of the previous 10 games clearing this line (min 6). Atlas stage-2 tables x_atlas2_* do not exist (stage 2 not finished); x_atlas_bands/x_atlas_strategies are band-level aggregates, so the atlas bands were re-implemented leg-level and as-of: (a) as REPLACEMENT qualifiers (band = (side,prop,line_type, rank<=r, trailing>=thr), n>=40, v>=T, monthly as-of); (b) as a GATE on top of the builder pool.
(a) Replacement, paired vs builder qualification, UD2 T.535 RK5 n10: base control -7.0 [-14.9,-0.4], trail-only gl10 -16.4 [-33.7,+0.1], union gl10 -22.3 [-35.1,-9.8], trail-only tr10 -2.5 [-20.4,+15.4]; UD4 -8.6 / -24.7 / -16.0. PP2P: -5.2..-11.9 (CI contains 0); PP5F tr10 trail +8.3 [-18.7,+36.5]. Placebo (tf shuffled within month x bucket, 12 seeds): UD2 gl10 real beats 8% of shuffles (worse than random), tr10 100% (n10)/83% (n30), PP2P 25-42%. => atlas bands as replacement qualifiers do NOT beat the builder (fewer legs, lost evidence).
(b) Gate on the builder pool (sweep tf {tr10,gl10} x thr {.5,.6,.7,.8}, 4 (T,RK) cells x UD2/UD3F/UD4, max-statistic placebo with 24 shuffled sweeps):
| | real best-of-8 gain over builder (du/day, IS, n10) | placebo mean +- sd | real exceeds |
|---|---|---|---|
| UD pooled over 12 (struct,cfg) | +0.248 | -0.055 +- 0.179 | 96% of 24 |
| UD2 T.535 RK7 | +1.831 | +0.655 +- 0.407 | 100% |
| UD2 T.535 RK5 / T.545 RK5 / T.545 RK3 | +0.636 / +0.307 / -0.127 | +0.185 / -0.034 / -0.504 | 92 / 88 / 88% |
| PP pooled over 12 | +0.475 | +0.553 +- 0.093 | 12% of 16 (nothing) |
gl10 gates are weak (UD2 gl10>=.5 +19.5 defl +5.2 only on T.535 RK5); tr10>=.6 is the stable one: UD2 builder -> tr10>=.6 (n10, o10): T.535 RK5 +10.9 -> +25.4, T.535 RK7 +6.0 -> +30.4 (26/27 -12.6 -> +31.2), T.545 RK5 +13.7 -> +19.9, T.545 RK3 +19.7 -> +24.0, HO +10..+82 on 4-42 slips; thresholds .5/.7/.8 weaker or thinner. Paired CI is wide (UD2 T.535 RK5 gate tr10>=.6 minus builder in r11bUD +11.9 [-6.9,+31.2], P(<=0) .15). Evidence: in-sample sweep (thr, T, RK chosen on the same days), placebo supportive (96%), HO 9 days. Verdict: SHADOW lead for UD2/UD4, not adopt.

## Task 4 - UD lower/higher payout legs as volume (MODE LP)
Builder pool = regular + lower_payout (excl 'hi'). Variants: all three (none), fill (builder pool first, higher_payout extension legs after, same T or .52). Paired vs builder pool, n10, as-of side drop, RK5:
| struct | all (S none) dROI | fill T same | fill T.52 |
|---|---|---|---|
| UD2 T.545 | -3.1 [-7.2,+0.2] | -0.9 [-2.7,+0.5] | -2.3 [-7.6,+2.2] |
| UD2 T.535 | -3.0 [-6.7,-0.1] | -1.5 [-3.0,-0.3] | -0.6 [-3.8,+2.5] |
| UD3F T.545 / .535 | -1.2 / -2.1 | -1.4 / -0.8 | -4.6 [-8.2,-1.5] / -3.3 [-6.3,-0.7] |
| UD4 T.545 / .535 | -0.7 / -3.1 | -0.4 / -3.3 | -7.5 / -5.1 |
| UD5F T.545 | +3.9 [-6.7,+14.3] | +2.5 | -0.7 |
Higher-payout legs add volume only at lower or equal ROI (o10 and c5 identical for 2-pick since share is capped at size-1). Verdict REJECT as a volume source; depth stays the limit (UD2 builder n30: 23.5/day at T.545 RK5 +13.1 defl +4.9 but with share<=1 only 2-8/day in 26/27 per r10).

## Task 5 - best honest sets per app (IS = <=12-12; losing days = bet days <0)
| app | structure | slips/day | ROI IS (defl) | 25/26 | 26/27 | HO (slips) | losing days | longest run | max DD | drought | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | 2P T.545 RK3 n10 c5 builder | 8.0 | +19.7 (+8.0) | +22.1 | +9.0 | -5.0 (35) | 40% | 3 | 34.5u | 33 | shadow (reconfirmed exactly) |
| UD | 2P T.545 RK3 n10 + tr10>=.6 gate | 3.7 | +24.0 (+5.6) | +23.3 | +28.9 | +10.3 (4) | 46% | 4 | 41.5u | 53 | shadow lead (thin) |
| UD | 2P T.535 RK7 n10 o10 + tr10>=.6 | 8.2 | +30.4 (+15.2) | +30.2 | +31.2 | +66.6 (42) | 37% | 5 | 58.5u | 26 | shadow lead (best volume/edge; in-sample sweep) |
| UD | 2P T.535 RK7 n30 o10 + tr10>=.6 | 19.0 | +13.2 (+2.6) | +9.6 | +37.5 | +72.4 (102) | 45% | 6 | 112u | 53 | shadow volume tier |
| UD | 2P T.545 RK5 n30 builder | 23.5 | +13.1 (+4.9) | +14.2 | +7.5 | +15.0 (75) | 49% | 5 | 97u | 33 | shadow volume tier (r8/r10 confirm) |
| UD | 4F T.535 RK7 n6 + tr10>=.6 | 3.1 | +30.4 (+11.4) | +31.1 | +26.4 | +97.5 (13) | 55% | 7 | 21.8u | 32 | shadow add-on |
| UD | 4F T.545 RK5 n6-30 builder | 5.3 | +21.3 (+5.0) | +23.1 | +9.2 | -16.8 (16) | 54% | 4 | 39.3u | 63 | shadow add-on (r10) |
| PP | 5F T.54 RK7 n30 o10 as-of drop | 9.2 | +5.7 (-6.7) | +5.5 | +6.0 | -8.9 (145) | 62% | 12 | 65.5u | 62 | reject (not deflated) |
| PP | 4F T.545 RK3 n6 c5 (share 3) as-of | 5.8 | +19.7 (-1.2) | +15.3 | +29.4 | -8.7 (52) | 63% | 7 | 83u | 58 | reject (breaks owner share rule, defl <0, HO <0) |
| PP | ADDENDUM72 5F T.54 RK5 n6 as-of | 5.9 | -7.8 (-20.9) | -13.3 | +4.5 | +14.6 (48) | 75% | 11 | 153u | 125 | reject (in-sample +11.5 was selection) |
| Sleeper | any (own or PP-qualified) | 5-30 | none >0 own; best qual=PP +6.5 (-15.0) | na | +6.5 | -27.6 (54) | 47% | 4 | 34.8u | 24 | reject |
| Fliff | PP3P T.535 RK5 n6 (ADD72 own) | 5.9 | +10.3 (+7.0) | na | +10.3 | +30.7 (54) | 21% | 2 | 2.7u | 3 | shadow-only, one season (38 days), payout unconfirmed |
| Betr | Power 2-4 = PP table | - | no rows | na | na | na | - | - | - | - | reject (no data; = PP Power results) |
Two-season rule: PP/UD tested on 25/26 + 26/27; Sleeper/Fliff have no 25/26 rows, so no honest set can pass it there. All grid selections are in-sample; deflation = bootstrap lower bound, no extra best-of-N penalty except the placebo sweeps above.

## Honest verdicts
- Engine: fixed by replacing the standalone engine with the parameterised exact replica; UD reproduces exactly (+19.70/+22.13/+9.00/-5.0). Same-config noise between runs +-3 pts.
- PP/Sleeper/Fliff: no set is positive after deflation at 6-30/day under the owner share rule; ADDENDUM72 PP Flex5 +11.5% does not survive as-of (-7.8). Fliff PP3P as-of ADD72 is the only deflated-positive non-UD cell but has 38 bet days and unconfirmed pricing.
- Band atlas as replacement qualifiers: no gain (negative vs builder). tr10>=.6 as a GATE on the UD builder pool beats a same-search placebo (96%, UD2 T.535 RK7 100%) and is positive in both seasons and HO, but thresholds/cells were swept on the same days: shadow only. PP: nothing.
- UD higher-payout volume: rejected. Volume at depth <8 stays 26/27-limited.
Next 5: (1) shadow the UD2/UD4 tr10>=.6 gate for 3 weeks next to the builder (log pool, slips, outcomes) and re-test as-of with a walk-forward choice of thr; (2) tr10 variants (window 5/15/20, min appearances, player-line vs prop-level) with a pre-registered grid and day-bootstrap on the gate effect; (3) confirm Fliff/Sleeper payout tables and ladder pricing, then rerun ADD72/GRID with true prices (flat PP proxy is wrong for ladders); (4) get 25/26 Sleeper/Fliff history (or declare one-season rule) and apply the rule to PP3P Fliff; (5) find the source of the +-3 pt run-to-run noise (tie order / graded rows changing) and fix it before any adoption decision.
