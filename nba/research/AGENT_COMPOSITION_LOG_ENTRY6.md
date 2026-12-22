
## 2026-12-22 (Bogota) - entry 6: composition round 6 (RK depth paired test, PP5 cell map, Prediction/hidden-leg exclusion, volume tiers, cross-app exposure)
Engine: nba/research_composition6.py (MODE r1 RK depth | r2 PP grid + portfolio | r2b fine PP grid + cell-selection check | r3 / r3b / r3c Prediction-hide exclusion | r4 volume tiers + frontier | r5 exposure caps + MC; prints only). Runs (nba-research-run.yml): r1 51169311603, r2 51169319071, r3 51169327473, r4 51169881142 (PP T.55RK5) + 51170805372 (PP T.54RK4), r5 51169346757 (PP T.55RK5) + 51170790245 (PP T.54RK4) + 51170798204 (PP T.545RK4), r2b 51170772851, r3b 51170782247, r3c 51171824421. Same walk-forward as rounds 4-5: buckets re-qualified each month on data BEFORE the month, ev/ev keys, pool = v3.5 (pooled n>=60 v>=T + 2026-27 veto), test 2026-01..12-16, H1 = 2026-01..06, H2 = 2026-07.., 1u per slip, ALL ROI below is VOID-ADJUSTED (3.5%/leg exact expectation) unless "det"; CIs 90% day bootstrap; paired = mean daily-unit difference with day bootstrap. Everything is in-sample in T/RK (cell choice) but out-of-sample in bucket qualification. NEW vs round 5: separate per-app counters (builder-faithful "indep" mode), global player / game / leg caps, ud_line_flags join (player, base_market, line; latest snapshot), hit-rate/hide flags per leg.

### 1. RK depth, UD4x3 paired (pool qualification; "all" = every UD line type as builder v3.5; "reg+lower" = regular + lower_payout only, higher_payout excluded)
| T / RK | all: v-ROI [CI], units, DD, H1/H2 | reg+lower: v-ROI, units, DD, H1/H2 |
|---|---|---|
| T.545 RK2 | -2.6 [-20,+16], -10u, 54, -12/+22 | +8.7, +34u, 39, +4/+21 |
| T.545 RK3 | +17.5 [-1,+37], +73u, 29, +10/+33 | +14.5 [-3,+32], +60u, 23, +5/+35 |
| T.545 RK4 | +7.9 [-9,+27], +34u, 40, +7/+10 | +4.5 [-11,+20], +19u, 36, -1/+15 |
| T.545 RK5 | +3.7 [-13,+21], +16u, 58, -5/+19 | +2.8 [-12,+18], +12u, 58, -7/+22 |
| T.55 RK3 | +6.4 [-13,+26], +25u, 40, +4/+13 | +8.0 [-11,+26], +31u, 23, +9/+6 |
| T.55 RK4 | +6.7 [-11,+25], +27u, 31, +6/+9 | +8.2 [-9,+25], +33u, 22, +9/+5 |
| T.55 RK5 | +3.9 [-12,+22], +17u, 32, +7/-2 | +5.4 [-10,+22], +23u, 25, +9/-3 |
Mean over six T (.535 .54 .545 .55 .555 .56), pool: all RK2 +1.3 / RK3 +12.3 / RK4 +7.6 / RK5 +5.2 / RK6 +2.0 / RK7 +3.7 (cells>0 6 of 6 for RK3-7); reg+lower RK2 +13.8 / RK3 +11.8 / RK4 +4.2 / RK5 +3.0 / RK6 -4.3 / RK7 -3.1. Roll (no veto) the same within 1 pt.
Paired dU/day [90% CI] (pool): 
| pair | T.545+T.55 | 6 T | T.545 only | T.55 only |
|---|---|---|---|---|
| all RK3 - RK4 | +0.125 [-0.07,+0.32] (+49u vs +31u) | +0.127 [-0.02,+0.30] | +0.266 [-0.007,+0.54] | -0.016 [-0.22,+0.18] |
| all RK3 - RK5 | +0.220 [-0.08,+0.55] | +0.187 [-0.06,+0.45] | +0.386 [+0.04,+0.79] | +0.055 [-0.27,+0.42] |
| all RK4 - RK5 | +0.096 [-0.18,+0.40] | +0.060 [-0.11,+0.27] | +0.122 [-0.19,+0.47] | +0.071 [-0.23,+0.41] |
| all RK2 - RK3 | -0.409 [-0.72,-0.12] | -0.304 [-0.55,-0.05] | -0.568 [-0.94,-0.20] | -0.255 [-0.64,+0.11] |
| reg+lower RK3 - RK4 | +0.133 [-0.05,+0.33] | +0.210 [+0.05,+0.38] | +0.280 [+0.03,+0.54] | -0.015 [-0.24,+0.20] |
| reg+lower RK3 - RK5 | +0.191 [-0.13,+0.54] | +0.234 [-0.00,+0.49] | +0.327 [-0.06,+0.74] | +0.055 [-0.29,+0.40] |
| reg+lower RK4 - RK5 | +0.059 [-0.22,+0.36] | +0.024 [-0.15,+0.24] | +0.047 [-0.23,+0.37] | +0.070 [-0.24,+0.44] |
| reg+lower RK2 - RK3 | -0.017 [-0.30,+0.26] | +0.012 [-0.20,+0.21] | -0.180 [-0.52,+0.16] | +0.148 [-0.19,+0.49] |
VERDICT (task 1): rank depth is a smooth, monotone-ish slope RK2 < RK3 > RK4 > RK5 > RK6 on the six-T mean (all lines: +12.3 / +7.6 / +5.2 / +2.0), RK3 beats RK4 by +0.13 u/day on both requested T (CI [-0.07,+0.32], not significant) and by +0.21 [+0.05,+0.38] on the six-T mean for regular+lower_payout only (the single CI that excludes 0). The effect is cell dependent: at T.545 RK3 is +0.27/day better than RK4 (CI touches 0), at T.55 there is no difference (-0.016). RK3 vs RK5 +0.19..0.23 (T.545 alone +0.39 [+0.04,+0.79]); RK4 vs RK5 is a tie (+0.02..0.10, all CIs include 0). RK2 is clearly too shallow on all lines (-0.30 [-0.55,-0.05]) but a tie with RK3 on reg+lower. Honest expectation: RK3 6-T mean +11.8..+12.3 (not +17.5, the T.545 cell) vs RK4 +4..+8. Adopt RK3 as the primary depth (candidate, T.545) and keep RK4 as shadow; do NOT go deeper than 4. Excluding higher_payout lines helps RK2-3 (+13.8 vs +1.3 at RK2) and hurts RK4+ marginally: lower_payout/regular lines carry the edge, higher_payout lines dilute the shallow ranks.

### 2. PP5 cell dependence (walk-forward pool qualification, PP regular only, PP Flex table 5/5 10x, 4/5 2x, 3/5 0.4x; v-ROI, H1/H2 in the note column)
Coarse grid PP5x3 (rows T, cols RK 2..8): T.52 +4.4 +5.0 +9.2 +9.1 +6.6 +4.0 +4.0 | T.53 +19.3 +8.3 +6.2 +4.4 +8.7 +8.8 +8.8 | T.54 +8.1 +18.8 +16.2 +15.2 +9.8 +11.6 +11.6 | T.55 +5.2 +9.7 +26.5 +28.3 +17.0 +20.4 +20.4 | T.56 +2.2 -2.2 +10.6 +7.3 +5.8 +8.2 +8.2 | T.57 +8.6 +0.9 +19.4 +15.3 +1.2 +5.1 +5.1 | T.58 +1.5 +23.4 +34.2 +31.0 +7.2 +4.9 +4.9 (RK7 = RK8: pool saturates at 7 ranks). 48 of 49 cells positive, grid mean +10.8, 16 cells meet "robust" (own>0, H1>0, H2>0 and every one of >=5 neighbours >0). T>=.56 has spd 1.3-2.4 and H2 sign flips (T.56 RK5 H1 +21 / H2 -24): too thin, ignore. Fine grid (T .535-.565 x RK3-7, 35 cells): PP5x3 mean +11.6, median +10.6, 33/35 positive, mean H1 +7.3 / H2 +19.8, spd 2.7; PP5x4 mean +10.6, 33/35 positive, H1 +7.4 / H2 +17.2, spd 3.4. Plateau T.54-.55 x RK4-6 (9 cells): PP5x3 mean +14.9 (min +4.0, max +28.3), H1 +4.2 / H2 +37.2, +61u; PP5x4 mean +16.2 (min +4.9, max +27.7), H1 +8.1 / H2 +33.2, +87u.
Other sizes (coarse grid): PP3x3 negative in 44 of 49 cells (mean -4.2, 0 robust cells): never. PP4x3 mean +6.5 (8 robust). PP6x3 mean +23 but only thin high-T cells carry it (T.55-.58, spd 1.2-1.3), PP6 payout table unconfirmed: not used.
Paired vs UD4x3 (T.545 RK4, +34u): PP5x3 plateau average minus UD4x3 = +0.185 u/day [-0.45,+0.83] (PP5x4 +0.360 [-0.29,+1.08]): not significant. The only significant PP cell is the picked one (T.55 RK5: PP5x3 added to UD4x3 +0.794 [+0.13,+1.50]) = selection. Cell-selection honesty: ranking cells by H1 does not predict H2 (corr(H1,H2) across 35 cells = -0.51 for PP5x3, -0.35 for PP5x4; top-H1 cell T.56 RK5: H1 +21 -> H2 -24; T.55 RK5 +22 -> +41), so no sub-cell of the plateau can be called the best; use the plateau mean (+10..+15), not +28.
UD4x3 (T.545 RK4) + PP5x3 portfolio, 1u per slip, void-adjusted, 149 days:
| PP cell | spd | ROI [CI] | H1 / H2 | lose% / run | DD | units | MC180 P(profit) / med / DD p90 |
|---|---|---|---|---|---|---|---|
| T.55 RK5 (selected, upper bound) | 5.7 | +17.9 [+2,+35] | +14.4 / +24.9 | 59 / 7 | 41 | +151 | 96% / +153 / 74 (r2 run) |
| T.54 RK4 (plateau) | 5.7 | +12.0 [-4,+28] | +4.5 / +27.2 | 64 / 7 | 67 | +101 | 85% / +92 / 104 |
| T.545 RK4 (interior dip) | 5.7 | +8.7 [-6,+25] | +3.1 / +20.0 | 63 / 7 | 77 | +73 | 75% / +57 / 114 |
At builder stakes (UD 0.7u, PP 0.4u) T.55 RK5: +15.1 [-1,+32], +71u, DD 25 (MC180 94% profit, DD p90 42). T.545 RK4 sits BELOW both neighbours T.54 (+16.2) and T.55 (+26.5) for PP5 alone: PP value is lumpy in T (bucket membership flips), which is the residual cell dependence.
VERDICT (task 2): a smooth PP5 region exists (T.54-.55 x RK3-8, plus T.535-.555 x RK3-7 in the fine grid: 33/35 positive) so PP5 is not a single-cell artefact, but its level is +10..+15% (not the +20..+28 of the picked cells), its CI contains 0 in every plateau cell, H1 is only +2..+8 (the edge is concentrated in 2026-27, H2 +20..+40) and the paired gain over UD4x3 alone is not significant. UD4x3+PP5x3 should go live at SMALL stakes (builder stakes UD 0.7 / PP 0.4, PP never above 0.4u, no step-up until 60 more live PP days are tracked), as the second tier, because (a) positive in 33/35 neighbouring cells, (b) the combination raises units and cuts the share of losing days (64% vs 67%), (c) honest expectation +9..+12% void-adjusted at 5.7 slips/day, MC180 P(profit) 75-85%. PP Flex payout map still unconfirmed in-app: keep PP5 at the small stake until that is verified.

### 3. Prediction / hidden-line exclusion (ud_line_flags, join player+base_market+line, latest snapshot; flags exist ONLY from 2026-10-20 = 61 days, legs_graded covers 53 of them to 12-16; the 2025-26 season and 2026-01..10-19 CANNOT be filtered, so every number below is a 53-day window, H2 only, low power)
Leg-level on the flag window (all UD legs rank<=4 per bucket): clean n=7735 win .520 value/leg .508 | prediction (not hidden) n=5521 win .485 hre .509 value/leg .473 | HIDDEN n=666 win .737 hre .689 value/leg .737 (mm ~1.06) | unverified n=160 .441. Flagged share of rank<=4 legs: Oct 935/2967, Nov 4124/8781, Dec 1128/2334 (~35-47%). Hidden legs are ALL also prediction-flagged; hidden lines are not placeable at all and win 74% (they are the near-certain, low-multiplier lines the app hides). In the v3.5 qualified pool (T.545 RK4) 39% of legs are flagged (prediction 398 + hidden 40 of 1032): flagged by prop: rebounds 99/166, reb_ast 80/179, assists 63/86, threes_made 62/117, stocks 54/102, pts_reb 20/21, blocks 5/14; q1/h1 props and steals ~0 (0/101, 0/66, 1/69).
Exclusion (flagged legs dropped AFTER rank slicing, as builder v3.6) on the window, UD4x3, v-ROI [CI]:
| cell | no exclusion | pred+hide excluded | dU/day paired | slips/day |
|---|---|---|---|---|
| T.545 RK4 (v3.5) | +9.8 [-20,+44] | -29.3 [-49,-7] | -0.774 [-1.48,-0.11] | 2.8 -> 2.3 |
| T.545 RK3 | +33.1 | +38.3 [-10,+93] | -0.373 [-1.04,+0.28] | 2.6 -> 1.7 |
| T.55 RK4 | +8.6 | -27.6 | -0.572 [-1.40,+0.15] | 2.4 -> 1.9 |
| T.535 RK4 | +21.3 | -0.1 | -0.624 [-1.40,+0.16] | 2.9 -> 2.4 |
| T.545 RK5 | +19.2 | +2.0 | -0.509 [-1.24,+0.11] | 2.8 -> 2.4 |
| T.54 RK5 | +23.8 | +10.6 | -0.462 [-1.19,+0.21] | 2.9 -> 2.6 |
| 15 cells (T.535-.555 x RK3-5) mean | +19.4, +26u, spd 2.6 | +15.8, +8u, spd 2.1 | -0.355 [-0.82,+0.085] | |
Slips on the window, T.545 RK4: 145 -> 89; days with all 3 slips 42 -> 22; days with >=1 slip 52 -> 39. UD4x4 15-cell mean +20.3 -> +15.5 (du -0.50 [-1.03,+0.02]). UD2x3 Power: 15-cell +10.4 -> +9.4 with prediction+hide excluded (du -0.06 [-0.65,+0.50]); but if Prediction legs are legal in Power (brief: "no Prediction legs in Flex" only) only hidden lines must go: hide-only exclusion gives +1.3 (du -0.27 [-0.53,-0.01]) because the 40 hidden legs in the pool were the best-winning legs (74% at ~1.06x). Cleaning the qualification history of flagged legs as well is worse still (UD4x3 T.545 RK4 -41.3, du -1.01 [-1.78,-0.34]), i.e. the qualified buckets lean on flagged legs.
Legal plan on the window (UD4x3 excluded + UD2x3 hide-excluded + PP5x3 T.54 RK4; PP5 has no flags): v +19.1 [+1,+38], 7.0 slips/day, +72u, DD 29 vs the same plan without exclusion +26.3 [+8,+46], 8.0/day, +113u, DD 22. With UD RK3: +31.6 [+11,+51] (6.6/day) vs +34.5 (7.8/day).
VERDICT (task 3): the research pools were CONTAMINATED by legs that cannot be placed: ~39% of the qualified UD pool is Prediction or hidden, the hidden 4-5% are near-certain legs that inflate every UD number (hidden legs win 74%). Placeable UD4x3 loses 39% of its slips on the window (145 -> 89 at the v3.5 cell; slips per active day 2.8 -> 2.3; days with all 3 slips 42 -> 22) and, on the only 53 days where it can be measured, 4 pts of ROI on the 15-cell mean (+19.4 -> +15.8, not significant) but -39 pts at the v3.5 cell (+9.8 -> -29.3, CI of the difference excludes 0). Expect legal UD Flex at roughly 0..+10% (very wide), not +8..+17 as quoted; the earlier-season numbers cannot be re-run. The builder v3.6 hygiene (drop after rank slicing) is the right behaviour; add RK3 and a one-line tracker for realised placeable UD4 performance. Prediction legs placeable in Power: unverified (owner/ app rule) - if allowed, only hidden lines need excluding for UD2.

### 4. Volume tiers without dilution (PP T.54 RK4 plateau cell; the T.55 RK5 numbers are in brackets as the upper bound). All void-adjusted ROI, paired dU/day vs the previous step
| step | slips/day | ROI [CI] | H1 / H2 | DD | units | dU/day vs previous |
|---|---|---|---|---|---|---|
| UD4x3 (T.545 RK4) | 2.9 | +7.9 [-10,+27] | +7.0 / +9.8 | 40 | +34 | |
| + PP5x3 | 5.7 | +12.0 [-4,+28] (+17.9) | +4.5 / +27.2 | 67 (41) | +101 (+151) | +0.457 [-0.10,+1.06] (+0.794 [+0.17,+1.49]) |
| + PP5x4 (4th PP slip) | 6.7 | +13.5 [-1,+29] (+18.6) | +7.2 / +26.3 | 74 | +132 (+182) | +0.208 [-0.08,+0.53] |
| + UD2x3 Power, player-disjoint | 9.5 | +10.4 [-1,+22] (+14.0) | +2.7 / +25.8 | 86 (41) | +148 (+198) | +0.106 [-0.21,+0.44] |
| + UD3 Flex high-confidence legs | 9.5 | +10.4 (unchanged) | | | | -0.003 (no slips: legs with hre>=.56 are used up by UD4) |
| + PP4 Flex from rank band >=3 x2 | 11.3 | +6.4 [-3,+16] (+11.1) | +1.7 / +15.6 | 129 | +108 | -0.265 [-0.52,+0.01] |
| + UD4 4th slip | 12.2 | +5.8 [-4,+16] (+10.1) | +1.4 / +14.5 | 153 | +105 | -0.017 [-0.33,+0.30] |
| UD4x6 + UD2x6 + PP5x6 | 16.4 | +4.0 [-4,+13] (+4.7) | -0.9 / +15.0 | 175 | +97 | |
| UD4x8 + UD2x8 + PP5x10 | 20.4 | +4.1 [-4,+12] (+5.5) | -0.3 / +15.7 | 182 | +126 | |
Marginal ROI of each tier INSIDE the combined build (alone): UD2x3 Power disjoint +3.6 / +2.9 / +10.0 (three UD cells; T.545RK4 / T.545RK3 / T.55RK4) with dU/day +0.09..+0.30 (CI includes 0); UD2x3 share<=1 vs UD4 +4.8 / -1.2 / +8.9; UD2 deeper ranks (rank>RK, T.535 RK7) -16.0 / -7.6 / -13.5 (significantly negative, du -0.39..-0.46); UD2x6 +1.0 / -1.8 / +1.7; PP4x2 rank band >=3 -5.1 (-15.3 at T.55RK5); PP3x2 rank 1-2 disjoint -5.7 (-11.3); PP3x3 deeper ranks -18.4 / -25.7 (significant); PP4x3 leftover +3.3 (-7.3); second PP5x3 set disjoint -10.4 (+0.4), n=34 days only. UD3 Flex at rare high-confidence legs (hre >= .56..66, share 0 or 1, x1/x2): either no slip is built (the legs are already inside UD4) or the added slips earn -4..+18% on <20 days: no usable volume. Cross-app duplicates avoided (UD and PP never share a player, "xdisj"): costs -0.24 u/day at T.54 PP and -0.5 at T.55; neutral at T.545 (+0.05).
Frontier summary (honest, cell-averaged over PP T.54/.545/.55 RK4-5): ~+12% at 5.7 slips/day, ~+10..+14% at 6.7-9.5, +6..+11% at 11-12, +4..+7% at 16-21 slips/day. ROI >= 25% at any volume >= 5/day does NOT occur on a cell-averaged basis; it exists only on the selected PP cell + RK3 UD (T.545 RK3 + PP5x3 T.55 RK5 +22.8%, 5.7/day; +16.6% at 9.4/day) = selection. 6-30 slips/day at ROI > 0: yes up to ~20/day (+4..+6%), but beyond ~10/day the extra slips are worth +1..+2 units per 100 slips and drawdown doubles; 30/day is outside the supply (UD4 7-8, UD2 8, PP5 ~6-10 slips/day).

### 5. Exposure across apps (builder-faithful "indep" = each set built alone, no cross-set share/cap; ROI void-adjusted; paired dU/day vs indep per-app builds in the du column; PP cell T.54 RK4 | T.545 RK4 | T.55 RK5 shown for set A UD4x3+PP5x3)
Natural exposure of the live design (mean over days of the most-used item): set A max player in 2.8 slips, max game 6.9 legs, max player/prop/side duplicate 2.5; set B (UD4x3+PP5x4+UD2x3) 3.9 / 10.0 / 3.5; set C (x6) 4.7 / 15.6 / 4.3.
| regime, set A | ROI T.54RK4 (du) | ROI T.545RK4 (du) | ROI T.55RK5 (du) | DD range (T.54 / T.545 / T.55) |
|---|---|---|---|---|
| live: independent sets | +12.0 | +8.7 | +17.9 | 67 / 77 / 41 |
| player cap all apps 3 slips | +11.4 (-0.03) | +8.9 (+0.01) | +15.2 (-0.15) | 70 / 82 / 46 |
| player cap all apps 2 slips | +6.5 (-0.31 [-0.62,-0.02]) | +4.0 (-0.27) | +9.9 (-0.46 [-0.87,-0.07]) | 83 / 93 / 60 |
| cross-app disjoint players | +8.0 (-0.24) | +9.8 (+0.05) | +9.2 (-0.51) | 81 / 79 / 65 |
| game cap 8 legs/day | +12.9 (+0.04) | +9.4 (+0.04) | +17.1 (-0.06) | 61 / 73 / 44 |
| game cap 6 legs/day | +12.7 (+0.01) | +11.0 (+0.11) | +16.0 (-0.14) | 61 / 66 / 40 |
| leg (player/prop/side) cap 2 | +7.9 (-0.23) | +6.0 (-0.15) | +11.3 (-0.38) | 81 / 84 / 44 |
| leg cap 1 / game cap 4 | | | +8.5 / +10.0 (du -0.55 / -0.53) | |
Set B (+UD2x3 +PP5x4): player cap 3 is neutral (-0.08 / +0.12 / +0.28 u/day at PP T.55RK5 / T.54RK4 / T.545RK4), player cap 2 / xdisj / game cap <=6 cost -0.5 .. -0.9 u/day at T.55RK5 and -0.0 .. -0.6 at T.54-.545; sets C/D (16-21 slips/day, T.55RK5 cell): player cap 2 or game cap <=8 turns ROI to ~0 (C +2.0 with cap 2, D +1.0, C -0.3 with game cap 6) with DD unchanged or worse.
Monte Carlo (5-day block bootstrap, void-adjusted, 1u/slip, 4000 paths, live independent builds). T.54RK4 | T.545RK4 PP cell:
| set | slips/day | ROI (v) | MC90 P(profit) / med / DD p90 / losing-run p90 / drought p90 | MC180 P(profit) / med / p5 / DD p90 / drought p90 |
|---|---|---|---|---|
| A UD4x3+PP5x3 | 5.7 | +12.0 / +8.7 | 75% / +46 / 77 / 10 / 82 (T.54); 67% / +28 / 82 / 9 / 86 (T.545) | 85% / +92 / -54 / 104 / 147 (T.54); 75% / +57 / -81 / 114 / 163 (T.545); lucky cell 97% / +153 / +21 / 73 / 105 |
| B UD4x3+PP5x4+UD2x3 | 9.5 | +10.1 / +7.5 | 75% / +59 / 106 / 8 / 83 | 83% / +121 / -78 / 140 / 151 (T.54); 73% / +74 / -115 / 155 / 165 (T.545) |
| C UD4x6+PP5x6+UD2x6 | 16.9 | +6.3 / +5.9 | 69% / +56 / 156 / 9 / 85 | 77% / +121 / -137 / 213 / 162 (T.54); 74% / +107 / -146 / 210 / 166 |
| D UD4x8+PP5x10+UD2x8 | 21.6 | +5.4 / +4.7 | 68% / +60 / 172 / 9 / 87 | 75% / +125 / -163 / 238 / 164; 68% / +86 / -200 / 255 / 170 |
Player cap 2 across apps (set A MC180): P(profit) 66% / 55% vs 85% / 75% without cap; xdisj 73% / 80%. 
VERDICT (task 5): cross-app exposure caps do not reduce drawdown without costing more ROI than they save: player cap 2, leg cap, disjoint-by-app and game cap <=4 all cost 0.15-1.0 u/day with CIs excluding 0 on set A/B and leave DD flat or higher (more slips pushed down the ranking). Neutral and slightly useful: player cap 3 slips across all apps and a game cap of 8 legs/day (set A: ROI +/-0.1 pt, DD 61 vs 67 at T.54; 73 vs 77 at T.545; flat at T.55): adopt as insurance caps, not as optimisation. Leave the independent-set design as is; keep share<=1 inside each app.

### Overall handoff table (honest, void-adjusted, 1u per slip unless stated; ROI = cell-averaged where a range is given; "legal" = prediction/hidden UD legs excluded, only measurable on 53 days)
| set | slips/day | ROI | H1 / H2 | losing days | longest losing run | max DD (u) | verdict |
|---|---|---|---|---|---|---|---|
| UD4x3 T.545 RK4 (v3.5/v3.6 primary) | 2.9 (2.3 legal) | +7.9 [-10,+27] (det +9.6); legal window -29 | +7.0 / +9.8 | 67% | 8 | 40 | keep as shadow; do not rely on +17 |
| UD4x3 T.545 RK3 (6-T mean) | 2.9 | +12.3 (reg+lower +11.8); T.545 cell +17.5 | +5.6 / +30.0 (6-T) | 65% | 8 | 29-35 | ADOPT as primary depth (candidate) |
| UD2x3 Power T.54 RK5 own pool, disjoint | 3.0 | +3.6..+10 (marginal inside UD4+UD2); window 15-cell +10.4 unfiltered / +1.3 hide-excluded | -9..-8 / +25..+44 (marginal) | 54% | 11 | 37 | SHADOW only |
| PP5x3 plateau (T.54-.55 RK4-6) | 2.9-3.0 | +14.9 (cells +4..+28) | +4.2 / +37.2 | 70-74% | 10-11 | 22-54 | promote to SMALL stake (0.4u) |
| UD4x3 + PP5x3 (T.54 RK4 PP) | 5.7 | +12.0 [-4,+28] (T.545 +8.7; T.55RK5 +17.9) | +4.5 / +27.2 | 64% | 7 | 67 (41 selected cell) | go live small stakes (UD 0.7 / PP 0.4): MC180 P(profit) 85% |
| UD4x3 + PP5x4 | 6.7 | +13.5 [-1,+29] | +7.2 / +26.3 | 65% | 8 | 74 | optional 4th PP slip (+0.21 u/day, CI includes 0) |
| UD4x3 + PP5x4 + UD2x3 disjoint | 9.5 | +10.1 (+7.5 T.545) | +3.8 / +22.2 | 56-58% | 7 | 88 (103) | volume option; MC180 83% / 73% |
| UD4x6 + PP5x6 + UD2x6 | 16.9 | +6.3 (+5.9) | +2.2 / +14.8 | 56% | 8 | 157 (154) | positive but DD 157u at 1u/slip: not recommended without sub-stakes |
| UD4x8 + PP5x10 + UD2x8 | 21.6 | +5.4 (+4.7) | +1.5 / +13.9 | 54% | 8 | 180 (187) | only at 0.2-0.3u stakes; +25% ROI unreachable |
| SX5 (Sleeper/Fliff proxy), PP3, UD3/UD5 companions, UD2 deeper ranks, PP4 band, extra PP5 sets | | -25..+3 | | | | | REJECT (negative marginal) |
### Next
1. Builder: switch UD4 to RK3 shadow-first (candidate), add the global player cap 3 / game cap 8 insurance, keep UD2 and PP5 as separate sets at small stakes (UD2 0.3u, PP5 0.4u). 2. Track realised placeable UD4 performance (flags known) from now: 53 flag days cannot confirm +10%; needs ~120 more days. 3. Verify whether Prediction legs are placeable in UD Power (changes UD2: +1.3% hidden-only vs +9.4% if both excluded; hide legs win 74%). 4. Confirm PP Flex payout table in-app before PP5 stake goes above 0.4u. 5. Replay-freeze leakage test still open (hidden legs showed that legs_graded can contain unplaceable lines: apply the same placeability test to PP goblin/demon-adjacent lines and Sleeper/Fliff).
