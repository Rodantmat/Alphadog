# AGENT_STRUCTURE_LOG_R14 (structure agent, round 14, AlphaDog NBA, 2026-12-22/23)

Engine: nba/research_structure_r14.py (imports r13b -> r13 -> r12 ... r6; same evaluator, qualification, caps, voids, deflation). Runs (workflow nba-research-run.yml): r14a (ASOF), r14o + r14o2 (PORT), r14t (TIP), r14s (SEQ), r14p (APP); smoke runs r14smoke*. Tables nba_research.x_structure_r14_lines / _cells / _series. Nothing in production, the builder, or other workflows was touched (patch text only, see SPEC_STRUCTURE_R14_BOOK.md).
Window 2026-01-01..12-21: 154 regular days (25/26 = 95 d, 26/27 = 59 d), hold-out HO = 12-10..12-21, void-aware, playoffs skipped, monthly as-of qualification (n>=60), deflated = raw - 8 pts, paired CIs = 7-day block bootstrap vs the T.55 primary (reproduced exactly again: 3.48 spd, +17.5, 25/26 +19.6, 26/27 +13.4, HO +39.8 (32), lose 56%, run 6, drought 21 d, DD 17.5u). Drought column = IN-SEASON days (7-day gap cap); "cal" values (210-260 d) are the Apr-Oct off-season artefact. DD = max drawdown at 1u core stake; stake weights are multiples of the core unit; "staked/day" = weighted units/day at a 1u core. Every number is IN-SAMPLE unless marked; selection among many rows is a forking-paths risk (see Limits).

## Task 1 - as-of replacement of the hindsight Under-only wide sources
Pre-registered (lines table): U = R11 Under-only (hindsight), M = mixed sides (Over+Under, regular+lower, bucket qualification as-of), AO50/AO53 = mixed + an as-of SIDE veto (a side is allowed in month m only if its pooled trailing value mean(won*mm), rank<=RK, before m, n>=60, is >= .50 / .53).
### 1a Source-alone rows (same shapes as R11 wide sources; 1u/slip, UD pricing; Over-leg share in brackets)
| shape | U ROI (25/26, 26/27) | M ROI (25/26, 26/27) | M Over share | AO50 |
|---|---|---|---|---|
| s4 4Fx3 RK4 T.54 sr | -1.4 (-2.3, +1.0) | +10.1 (-1.3, +34.6) | 7% | = U |
| s2 2Px4 RK5 T.54 sr | -2.6 (-5.9, +3.3) | +0.2 (-6.8, +11.6) | 6% | = U |
| h4 4Fx3 RK4 T.54 hand | +8.3 (+10.5, +2.3) | +12.3 (+21.1, -6.6) | 18% | = U |
| h2 2Px4 RK5 T.54 hand | +15.1 (+13.4, +18.0) | +14.3 (+17.6, +8.9) | 13% | = U |
| L4 4Fx4 RK6 T.52 | +11.0 (-2.9, +38.9) | +16.7 (+1.2, +43.7) | 7% | = U |
| L2 2Px6 RK6 T.52 | +1.6 (-7.5, +16.6) | +8.8 (-5.1, +31.3) | 7% | = U |
| W4 4Fx6 RK7 T.52 | +1.7 (-4.9, +14.2) | +9.3 (-2.5, +30.2) | 7% | = U |
| W2 2Px10 RK7 T.52 | -0.0 (-3.1, +5.2) | +5.6 (-0.7, +16.1) | 7% | = U |
| WW4 4Fx8 RK7 T.50 | -2.1 (-5.0, +3.3) | +4.2 (-5.9, +21.4) | 9% | = U |
| WW2 2Px14 RK7 T.50 | +0.0 (-1.3, +2.3) | +6.9 (-0.3, +18.9) | 9% | = U |
- AO50 is IDENTICAL to U on every shape (Over legs 0%): in every month the pooled trailing Over value is below .50, so the Under-only choice is reproduced by an as-of rule with no hindsight; the side choice itself was NOT a hindsight artefact. AO53 qualifies nothing (pooled Under value is also < .53): the usable band of the pooled-side rule is a narrow [.50,.53) -> a blunt rule, keep thr .50 only.
- M (bucket-level as-of, both sides, 6-18% Over legs) is >= U on 9 of 10 shapes in ROI (mean +5.7 pts) and positive in 26/27 on 9 of 10; but the widest sources are weak alone (W2 +5.6, WW2 +6.9, deflated < 0): volume beyond ~12/day buys no stand-alone edge.
### 1b Ladders 6..30 slips/day (priority core B59,H59,G59,B57,H57,B55,H55 then wide: s4,s2,h4,h2 weight .25; L4,L2,W4,W2,WW4,WW2 weight .1; core 1, T.55 fillers .5; caps P3L2G6..P16L12G32; same target rule as R13)
| target | scheme | k / caps | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | run | drought in-season | DD 1u | paired vs T.55 primary | staked/day mean/p95/max |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 6 | U = AO50 = M (core only) | k5 P5L4G10 | 6.06 | +21.5 (+13.5) | 19.6 | 36.4 | +45.0 (38) | 53% | 10 | 47 | 56.1u | +4.0 [-15.4,+24.5] | 6.1/8.0/9.0 |
| 8 | U = AO50 = M | k6 P8L6G16 | 7.62 | +18.8 (+10.8) | 17.3 | 26.6 | +52.4 (51) | 55% | 6 | 66 | 72.0u | +1.2 [-14.9,+18.0] | 6.5/11.0/12.0 |
| 10 | U / AO50 | k8 P8L6G16 | 10.19 | +17.8 (+9.8) | 17.0 | 21.2 | +44.7 (62) | 54% | 6 | 65 | 72.5u | +0.3 [-15.1,+16.4] | 7.4/11.5/12.5 |
| 10 | M | k8 P8L6G16 | 10.31 | +18.4 (+10.4) | 16.8 | 24.5 | +45.9 (62) | 54% | 6 | 57 | 72.2u | +0.9 [-14.4,+16.8] | 7.5/11.6/12.5 |
| 12 | U / AO50 | k8 P12L10G24 | 11.68 | +19.1 (+11.1) | 18.6 | 20.9 | +43.6 (63) | 54% | 6 | 62 | 73.5u | +1.5 [-13.7,+17.2] | 7.9/12.9/14.8 |
| 12 | M | k8 P10L8G20 | 11.51 | +19.9 (+11.9) | 18.8 | 24.5 | +46.4 (63) | 53% | 6 | 41 | 75.4u | +2.4 [-12.9,+18.2] | 7.9/12.8/14.0 |
| 15 | U / AO50 | k10 P10L8G20 | 14.36 | +17.7 (+9.7) | 17.9 | 16.9 | +36.4 (75) | 54% | 6 | 62 | 73.1u | +0.2 [-14.3,+14.8] | 8.6/13.3/14.8 |
| 15 | M | k10 P10L8G20 | 14.65 | +18.2 (+10.2) | 18.3 | 17.7 | +39.5 (74) | 56% | 6 | 41 | 78.2u | +0.7 [-14.0,+15.6] | 8.7/13.1/14.5 |
| 20 | U / AO50 | k12 P16L12G32 | 20.94 | +16.3 (+8.3) | 15.8 | 18.2 | +31.6 (86) | 56% | 6 | 58 | 80.4u | -1.2 [-15.0,+12.9] | 9.8/15.0/16.7 |
| 20 | M | k12 P12L10G24 | 19.31 | +16.9 (+8.9) | 16.6 | 17.9 | +37.0 (82) | 55% | 6 | 58 | 81.5u | -0.6 [-14.9,+14.0] | 9.6/14.4/15.7 |
| 25 | U / AO50 | k13 P16L12G32 | 23.98 | +15.9 (+7.9) | 15.4 | 17.7 | +31.4 (91) | 55% | 6 | 58 | 80.5u | -1.6 [-15.4,+12.4] | 10.1/15.3/17.0 |
| 25 | M | k13 P16L12G32 | 24.65 | +17.0 (+9.0) | 16.3 | 18.9 | +35.1 (88) | 56% | 6 | 58 | 83.4u | -0.6 [-14.6,+13.8] | 10.3/15.1/16.5 |
| 30 | U / AO50 | k15 P16L12G32 | 29.02 | +14.7 (+6.7) | 14.6 | 15.3 | +28.7 (95) | 56% | 6 | 58 | 83.5u | -2.8 [-16.1,+10.9] | 10.6/15.8/17.4 |
| 30 | M | k15 P16L12G32 | 29.93 | +16.1 (+8.1) | 15.6 | 17.7 | +33.8 (92) | 56% | 6 | 58 | 85.8u | -1.4 [-15.2,+12.6] | 10.8/15.5/17.0 |
| 20 | FLAT (all weights 1), AO50 | k12 P16L12G32 | 20.94 | +11.6 (+3.6) | 9.2 | 17.2 | +17.9 (211) | 53% | 6 | 58 | 119.5u | -6.0 [-18.1,+6.1] | 20.9/27/29 |
| 30 | FLAT, AO50 | k15 P16L12G32 | 29.02 | +7.1 (-0.9) | 5.3 | 10.3 | +12.9 (302) | 56% | 6 | 104 | 156.4u | -10.4 [-22.3,+1.7] | 29/36/41 |
- Reproduction check: the U ladder equals the R13 TIER ladder at 6-15/day (+21.5, +18.8, +17.8, +19.1, +17.7 with identical k/caps); at 20-30/day R14 drops the R13 side sources X4F2/FAMth/FAMdf and the choice of k/caps shifts (R13 20/25/30: +16.2/+15.6/+14.6; R14 U: +16.3/+15.9/+14.7). The hindsight Under-only ladders are therefore replaced, with no loss, by (i) the as-of pooled-side veto (identical) or (ii) the mixed-side M ladder (as-of at bucket level; deflated ROI +0.5..+1.4 pts higher at 10-30/day and in-season drought 41 d instead of 62 d at 12-15/day; paired differences vs U are small, no CI excludes 0).
- Stake weighting, not extra sources, keeps volume positive: FLAT (all weights 1) loses 4-8 pts versus TIER (paired -6.0/-10.4 vs primary; 30/day FLAT deflated -0.9).
- VERDICT task 1: use M (mixed-side, as-of) for the 10-30/day wide tier; keep the Under-only AO50 as an equivalent as-of alternative (drop the word "hindsight" for the side choice); wide sources beyond 12/day have ~0 stand-alone edge (deflated +6.7..+9.0 at 20-30/day is carried by the weighted core) -> SHADOW.

## Task 2 - multi-strategy UD book with exposure caps (r14o / r14o2)
Sources and weights (fixed before the run): BD,HD = depth-aware primary (g3 D20: T .59/.57/.55, key sr / rav_hand_shr) w1; B57,H57 = T.57 chain w1; F4 = 4F add-on (4Fx2 T.57 RK5 sr) w.5, F4b (4Fx2 T.55 RK5 hand) w.5; B55,H55 = T.55 fillers w.5; volume tier (AO50 as-of, = Under-only) VM4,VM2,VH4,VH2 (T.54) w.25, VW4,VW2 (T.52), VX4,VX2 (T.50) w.1. Joint caps: player/leg/game with team ceil(.6G), identical leg sets deduped, higher priority never displaced (cap_select).
### 2a Book ladder (paired vs T.55 primary; all rows both seasons positive)
| book | caps | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | run | drought in-season | DD 1u | paired vs primary | staked/day mean/p95/max | p95 DD hc @0.1/0.2/0.3u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| T.55 primary (ref) | P3L2G6 | 3.48 | +17.5 (+9.5) | 19.6 | 13.4 | +39.8 (32) | 56% | 6 | 21 | 17.5u | - | 3.5/-/- | 5.1/10.1/15.2 |
| P1 depth only | P4L3G8 | 4.73 | +21.4 (+13.4) | 24.2 | 16.0 | +40.5 (44) | 53% | 7 | 36 | 23.2u | +3.8 [-4.5,+12.9] P.76 | 4.7/6.0/6.0 | 5.7/11.4/17.1 |
| P2 depth + T.57 | P4L3G8 | 5.06 | +22.0 (+14.0) | 25.4 | 15.5 | +45.4 (48) | 54% | 7 | 48 | 28.7u | +4.5 [-5.0,+14.7] | 5.1/7.0/8.0 | - |
| P2 depth + T.57 | P6L5G12 | 6.74 | +20.4 (+12.4) | 21.9 | 17.1 | +46.8 (67) | 51% | 6 | 46 | 31.7u | +2.9 [-8.8,+15.3] | 6.7/9.0/11.0 | - |
| P3 + 4F add-on | P4L3G8 | 5.19 | +22.2 (+14.2) | 26.2 | 14.5 | +42.5 (49) | 54% | 7 | 36 | 28.5u | +4.7 [-5.1,+15.2] | 5.1/7.0/8.0 | - |
| P3 + 4F add-on | P6L5G12 | 7.81 | +21.9 (+13.9) | 23.8 | 17.8 | +45.3 (72) | 51% | 6 | 44 | 30.9u | +4.4 [-7.9,+17.0] | 7.3/9.7/11.0 | 8.2/16.4/24.5 |
| P4 + T.55 fill | P6L5G12 | 7.95 | +21.8 (+13.8) | 23.5 | 17.8 | +45.3 (72) | 53% | 6 | 37 | 30.7u | +4.2 [-7.9,+16.8] | 7.4/9.7/11.0 | 8.2/16.3/24.5 |
| P4 + T.55 fill | P8L6G16 | 8.88 | +21.5 (+13.5) | 22.5 | 19.2 | +44.9 (77) | 55% | 6 | 44 | 40.1u | +4.0 [-8.0,+16.7] | 7.9/10.5/12.5 | - |
| P4 + T.55 fill | P12L10G24 | 10.36 | +21.8 (+13.8) | 22.6 | 19.6 | +46.7 (78) | 55% | 6 | 44 | 46.4u | +4.2 [-8.4,+17.4] | 8.7/12.0/14.0 | 10.2/20.3/30.5 |
| P5 + volume | P4L3G8 | 11.76 | +17.7 (+9.7) | 21.9 | 9.9 | +28.4 (63) | 55% | 7 | 36 | 30.3u | +0.2 [-9.1,+10.0] | 6.1/7.6/8.8 | - |
| P5 + volume | P6L5G12 | 17.41 | +18.1 (+10.1) | 20.4 | 13.6 | +30.1 (93) | 53% | 5 | 32 | 32.5u | +0.6 [-10.6,+12.3] | 8.7/11.0/13.0 | 8.6/17.3/25.9 |
| P5 + volume | P8L6G16 | 20.69 | +17.1 (+9.1) | 18.8 | 13.6 | +31.2 (102) | 54% | 6 | 46 | 44.0u | -0.4 [-11.9,+11.7] | 9.6/12.6/14.4 | - |
| P5 + volume | P12L10G24 | 28.64 | +16.5 (+8.5) | 17.7 | 14.0 | +27.5 (117) | 55% | 6 | 46 | 56.9u | -1.0 [-12.5,+11.1] | 11.5/15.0/16.6 | 11.9/23.8/35.7 |
| P5 + volume | P16L12G32 | 34.54 | +15.4 (+7.4) | 16.3 | 13.3 | +27.1 (124) | 55% | 6 | 46 | 61.3u | -2.2 [-13.5,+9.7] | 12.3/16.1/17.3 | 13.1/26.2/39.2 |
Component alone (own caps P8L6G16, own weights): depth BD+HD +19.9 (defl +11.9, drought 36); T.57 B+H +25.4 (+17.4, drought 45); 4F add-on +23.0 (+15.0, lose 65%, n small); T.55 fill +17.1 (+9.1, drought 18, DD 13u); volume AO +1.3 (-6.7, drought 119).
Daily PnL correlation of the components: depth~T.55 fill +0.95, depth~T.57 +0.68, depth~4F +0.71, depth~volume +0.65, T.57~4F +0.78, T.57~volume +0.40, 4F~volume +0.48 -> the "low-correlation" combination hoped for does NOT exist inside UD: all components are the same day-level bet (same boards, same buckets); only the volume tier and T.57 are partly different (+0.40..+0.65).
### 2b Effective-independent-bets (N_eff) budget cap
N_eff(day) = sum over games of m_g/(1+.15(m_g-1)), m_g = distinct legs of that game among the day's candidate slips (game-structure count: mean 7.6 for P4, 13.7-15.8 for P5). Budget = kappa x N_eff stake units; slips admitted in priority order until the budget is used (volume tier is cut first). Empirical check (r14o2 PORTEFF, P5 P12L10G24): day-PnL variance 119.0u^2 vs 25.3u^2 expected from independent slips -> design effect 4.7; weighted slips/day 16.0 -> about 3.4 effective independent bets per day, i.e. a day is ~3-4 independent bets whatever the slip count. (The first run r14o printed 1.1 with a wrong formula (double weight); r14o2 is the corrected value.)
| book | caps | kappa | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | run | drought in-season | DD 1u | paired vs primary | staked/day mean/p95/max | p95 DD hc @0.1/0.2/0.3u |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| P4 + fill | P6L5G12 | .5 | 3.65 | +25.3 (+17.3) | 24.6 | 27.0 | +71.2 (31) | 51% | 5 | 21 | 16.2u | +7.8 [+0.9,+15.1] P.97 | 3.5/5.0/5.5 | 3.8/7.7/11.5 |
| P4 + fill | P6L5G12 | .6 | 4.40 | +23.0 (+15.0) | 23.7 | 21.4 | +61.6 (39) | 51% | 5 | 18 | 19.4u | +5.4 [-1.7,+13.3] P.89 | 4.2/6.0/7.0 | - |
| P4 + fill | P6L5G12 | .75 | 5.68 | +22.3 (+14.3) | 22.5 | 21.9 | +40.7 (51) | 51% | 6 | 48 | 28.5u | +4.8 [-5.0,+15.0] | 5.4/7.5/7.5 | - |
| P4 + fill | P6L5G12 | 1.0 | 7.27 | +23.0 (+15.0) | 23.9 | 21.2 | +42.1 (65) | 53% | 5 | 44 | 26.7u | +5.5 [-6.0,+17.4] | 6.8/9.0/10.5 | - |
| P4 + fill | P8L6G16 | .5 | 3.93 | +22.3 (+14.3) | 21.1 | 25.1 | +62.4 (35) | 51% | 5 | 30 | 17.5u | +4.8 [-1.6,+11.9] P.88 | 3.7/5.0/5.5 | - |
| P4 + fill | P8L6G16 | .75 | 6.08 | +21.8 (+13.8) | 21.7 | 21.9 | +36.6 (56) | 49% | 5 | 48 | 28.0u | +4.3 [-5.4,+14.5] | 5.8/7.7/8.5 | - |
| P5 + volume | P6L5G12 | .4 | 7.68 | +20.5 (+12.5) | 22.2 | 17.7 | +40.7 (65) | 51% | 6 | 18 | 17.3u | +3.0 [-5.0,+11.6] P.71 | 5.4/7.3/9.7 | 4.9/9.8/14.7 |
| P5 + volume | P6L5G12 | .5 | 10.68 | +18.1 (+10.1) | 20.1 | 14.6 | +40.0 (80) | 52% | 5 | 32 | 27.8u | +0.6 [-9.1,+10.7] | 6.7/9.1/10.7 | - |
| P5 + volume | P6L5G12 | .6 | 13.90 | +18.6 (+10.6) | 21.3 | 13.7 | +31.8 (88) | 53% | 5 | 31 | 27.3u | +1.1 [-9.8,+12.6] | 7.6/9.8/12.3 | - |
| P5 + volume | P6L5G12 | .75 | 16.22 | +19.5 (+11.5) | 21.5 | 15.5 | +30.2 (92) | 51% | 5 | 32 | 29.4u | +1.9 [-9.6,+13.9] | 8.4/10.7/13.0 | - |
| P5 + volume | P12L10G24 | .4 | 8.42 | +21.8 (+13.8) | 23.8 | 18.5 | +47.6 (71) | 52% | 6 | 19 | 21.2u | +4.3 [-4.6,+13.8] P.78 | 6.0/8.0/10.4 | - |
| P5 + volume | P12L10G24 | .5 | 12.06 | +19.0 (+11.0) | 20.0 | 17.3 | +46.7 (89) | 55% | 6 | 44 | 28.8u | +1.5 [-8.5,+11.9] | 7.5/10.1/12.9 | - |
| P5 + volume | P12L10G24 | .6 | 16.56 | +18.9 (+10.9) | 20.1 | 16.7 | +32.2 (105) | 54% | 5 | 34 | 34.0u | +1.3 [-9.4,+12.8] | 8.9/11.9/14.6 | 9.7/19.4/29.0 (raw 6.7/13.4/20.0) |
| P5 + volume | P12L10G24 | .75 | 22.94 | +19.3 (+11.3) | 21.0 | 15.8 | +28.2 (114) | 55% | 7 | 46 | 51.6u | +1.7 [-10.5,+14.4] | 10.4/13.5/15.2 | - |
| P5 + volume | P12L10G24 | 1.0-3.0 | 27.9-28.6 | +16.9..+16.5 | | | | 55% | 6 | 46 | 57u | -0.6..-1.0 | 11.4-11.5/15/16.6 | - |
- A kappa <= 1.0 budget barely binds a 28-slip book (N_eff ~15), but kappa .4-.6 does: it keeps the HIGH-priority slips and drops the volume tier first. P5 P12L10G24: kappa .4 cuts in-season drought 46 -> 19 d and DD 57u -> 21u (kappa .5-.6: 44/34 d, 29/34u); P5 P6L5G12: kappa .4 gives drought 18 d, DD 17.3u and p95 DD hc at 0.1u 4.9u (uncapped 8.6u); the price is slips/day (28.6 -> 8.4 and 17.4 -> 7.7). The best low-frustration rows (kappa .4-.5) hit the owner target (drought < 40 d, losing < 55%, ROI >= +18, run <= 6) at 3.7-8.4 slips/day. kappa is tuned on 5 values x 4 books on the same days: treat as SHADOW (paired +7.8 [+0.9,+15.1] is the only CI excluding 0 and it is the max of ~20 comparisons).
- Reading for the owner's 6-30/day: 6-8/day with drought < 40 d is achievable (P5 P6L5G12 kappa .4: 7.68 spd, drought 18 d, DD 17.3u, deflated +12.5; P5 P12L10G24 kappa .4: 8.42 spd, +21.8, drought 19 d). 12-17/day costs ~3 pts of ROI and ~12-15 more drought days; 28-35/day = deflated +7.4..+8.5, drought 46 d, DD 57-61u (0.1u stake: p95 12-13u): volume only.
- VERDICT task 2: UD book = P4 (depth + T.57 + 4F add-on + T.55 fill) with kappa budget .5-.75 for 3.7-6/day; P5 + as-of volume tier with kappa .4-.6 for 8-17/day; uncapped P5 for 20-35/day only as a 0.05-0.1u volume book. All SHADOW until the forward test (SPEC).

## Task 3 - first-tip / pool-depth logging and same-night sequencing (r14t, r14s)
- Tip join works: 780/780 slips of the depth+T.57 P4L3G8 book have every leg tip resolved from nba_market.board_snapshots (min commence_time per game, joined by game date + NBA team id via matchup abbreviation); 5831 (date, team) keys, 1362 games Jan-Dec 2026.
- Timing facts (154 bet days): first tip of the day mean 18.1 h ET (p10 14.3, p90 19.7); first slip first tip to last slip last tip = 3.3 h mean (p90 6.0 h); earliest-settling slip's last leg tips 1.7 h after the first tip; a slip spans first-leg to last-leg tip 2.0 h mean (p90 4.0 h); 41% of slips have all legs in one game window (<= 1 h).
- Pool depth per regular day (B chain, 2P RK5): T.59 mean 5.8 legs (81% of days < 10), T.57 mean 10.6 (47% < 10), T.55 mean 25.5 (12% < 10, p10 8, p90 39).
- Depth-aware STAKE test (multipliers fixed before the run; depth bucket = T.55 pool depth):
| set | <10 | 10-19 | 20-29 | >=30 | stake rule B (.5/1/1/1) | stake rule C (.5/1/1.5/1.5) |
|---|---|---|---|---|---|---|
| T.55 primary P3L2G6 | 19 d, ROI -6.8 | 34 d, +15.3 | 31 d, +45.8 | 70 d, +11.4 | +18.7 vs +17.5, paired +1.2 [-1.7,+4.8] | +19.5, +1.9 [-2.1,+6.2], DD 26.2u vs 17.5u |
| depth primary P4L3G8 | 19 d, +0.1 | 34 d, +15.5 | 31 d, +26.1 | 70 d, +25.9 | +22.4 vs +21.4, +1.0 [-1.7,+4.2] | +23.3, +2.0 [-1.8,+6.2], DD 34.8u vs 23.2u |
| T.57 P4L3G8 | 1 d, -100 | 15 d, -14.9 | 30 d, +25.2 | 70 d, +35.6 | +28.7 vs +28.2, +0.5 [0.0,+1.5] | +29.9, +1.8 [+0.2,+4.2] P.97, DD 52.9u vs 35.2u |
  Thin days (<10 legs) are the weakest bucket for every set (ROI -6.8 T.55 primary, +0.1 depth primary; T.57 has almost no thin days: 1 day) and deep days the strongest, but the gain from a stake rule is +1..+2 ROI pts with CIs including 0 (only T.57 rule C excludes 0) and drawdown rises 30-50%: depth is a weak STAKE signal, a clear THRESHOLD signal (R13). SHADOW the half-stake on thin days (rule B, no DD cost); do not adopt the 1.5x on deep days.
- Same-night sequencing (r14s, feasibility-first): rule "skip slip j if the slips already settled (last leg tip + 2.5 h) before j's first leg tip (minus 5 min) all lost" can only act where some slip has settled before another slip must be entered. Result: 1 of 780 slips (0.1%) is holdable in that sense (first tips of the whole book fall in a ~3 h window, and the earliest slip settles 2.5 h+ after the first tip), so the rule skipped 0-1 slips; placebo z = 0. The earlier descriptive split (r14t TIPD: early-settling half vs late half, late ROI -10.9% after an all-lost early half vs +76.9% otherwise, +0.379 correlation) is NOT actionable: all slips must be placed before the first tip and the correlation (+0.379) is BELOW the random-halves placebo (+0.456, z -2.0), i.e. there is no extra same-night dependence beyond the common day factor. VERDICT: same-night sequencing = REJECT for the UD book (infeasible); a feasible variant needs a separate late-games-only wave (slips whose legs all tip after the first wave settles) - not enough late games on 154 days to test (see next ideas).
- LOGGING SPEC (research-only, written once per day by a research job after the P3 board, never by the builder): table nba_research.x_slip_timing_log(game_date date, set_name text, slip_id text, app text, board_built_at timestamptz, built_at timestamptz, first_tip_utc timestamptz, last_tip_utc timestamptz, mins_build_to_first_tip int, legs jsonb /* pid, prop, side, line, team_id, event_id, tip_utc */, t_used numeric, pool_depth_59 int, pool_depth_57 int, pool_depth_55 int, depth_bucket text, n_eff_day numeric, stake_core numeric, kappa numeric, placed_at timestamptz null, result text, net_units numeric, graded_at timestamptz) and nba_research.x_day_depth_log(game_date date primary key, n_games int, first_tip_utc, last_tip_utc, injury_report_at timestamptz, board_built_at timestamptz, depth rows per set (B/H) and T, late_scratch_legs int, slips_built int, slips_placed int). Rules: first snapshot wins; tip join = nba_market.board_snapshots commence_time by (game_date, home/away team) with the 30-team abbreviation map used in r14 (all 780 slips resolved); depth = candidate legs of the first set of each chain at T .59/.57/.55 after hygiene removal; log mins_build_to_first_tip (P3 deadline vs first tip) to size the recheck window; placed_at is optional (owner-entered) and is the only field that can reveal real placement lag.

## Task 4 - per-app books (r14p; shadow stake 0 everywhere; evidence only)
Books use the same caps/weights (core 1, others .5). Break-even scale = payout multiplier on the winning payout at which raw ROI crosses 0 (deflated break-even = raw ROI +8).
| app | book (sources) | caps | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | lose | run | drought in-season | DD 1u | break-even / deflated BE scale | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| PP (confirmed Flex/Power tables) | PP4F T.59 w1 + PP4F T.57 + PP5F T.57 + PP5F T.59 (w.5) | P3L2G6 | 2.46 | +12.6 (+4.6) | 13.2 | 11.3 | -7.1 (24) | 60% | 8 | 67 | 20.1u | .89 / .96 | SHADOW <= 0.1u |
| PP | same | P4L3G8 | 3.29 | +10.6 (+2.6) | 11.1 | 9.6 | -7.5 (30) | 61% | 10 | 81 | 27.5u | .90 / .98 | SHADOW weak |
| PP | same | P6L5G12 | 4.00 | +15.3 (+7.3) | 16.0 | 13.7 | -8.6 (40) | 63% | 8 | 67 | 30.0u | .87 / .94 | SHADOW <= 0.1u (HO negative; max 4 slips/day) |
| Betr (same PP legs, measured Betr tables) | same slips | P3L2G6 | 2.46 | +3.0 (-5.0) | 1.0 | 6.9 | -10.2 (24) | 65% | 10 | 150 | 25.1u | .97 / 1.05 | REJECT live; shadow 0 |
| Betr | same | P6L5G12 | 4.00 | +4.7 (-3.3) | 2.5 | 9.7 | -10.8 (40) | 69% | 14 | 150 | 36.2u | .96 / 1.03 | REJECT; shadow 0 |
| Sleeper (own graded legs 10-20..12-21; support-page table x own mult, x0.9) | SL3P T.57 w1 + SL2P T.57 + SL4F T.57 (w.5) | P3L2G6 | 2.00 | -23.8 (-31.8) | n/a | -23.8 | -5.8 (15) | 52% | 5 | 50 | 17.1u | 1.19 / 1.29 | REJECT; shadow 0 (needs payout +19-29% above the unconfirmed table) |
| Sleeper | same | P4L3G8 | 2.98 | -30.6 (-38.6) | n/a | -30.6 | -15.5 (20) | 52% | 5 | 50 | 26.7u | not reached by x1.3 | REJECT |
| Fliff (own graded legs, PP proxy x own mult, x0.9) | FL3P T.57 x1 w1 + FL3P T.55 x2 + FL4P T.57 (w.5) | P3L2G6 | 3.45 | +4.7 (-3.3) | n/a | +4.7 | +15.7 (23) | 51% | 4 | 42 | 6.7u | .86 / .93 | SHADOW 0 (closest to live; needs confirmation) |
| Fliff | same | P4L3G8 | 3.77 | +3.2 (-4.8) | n/a | +3.2 | +15.4 (25) | 51% | 4 | 49 | 7.2u | .87 / .94 | SHADOW 0 |
Payout-scale sweeps (ROI at x0.7/.8/.9/1.0/1.1/1.2/1.3): PP P6L5G12 -19.3 / -7.8 / +3.8 / +15.3 / +26.8 / +38.4 / +49.9; Betr P6L5G12 -26.7 / -16.2 / -5.8 / +4.7 / +15.2 / +25.6 / +36.1; Sleeper P3L2G6 -40.2 / -32.0 / -23.8 / -15.6 / -7.4 / +0.8 / +9.0; Fliff P3L2G6 -18.3 / -6.8 / +4.7 / +16.1 / +27.6 / +39.1 / +50.6 (every +0.1 of scale = +10.4..+11.5 ROI pts).
- Capacity (the owner's 6-30/day cannot be met outside UD): PP books saturate at 4.0 slips/day (4 sets, thin RK5 pool, P6L5G12), Fliff at 3.8, Sleeper 3, Betr 4 (PP legs). UD is the only app with an honest 6-30/day ladder.
- WHAT UNCONFIRMED TABLES NEED TO BECOME LIVE (per app, all must hold; the owner's rule: any doubt or mismatch = not mapped):
  1. Sleeper: build 3 slips per structure in the Sleeper app/web (All-In 2/3/4/5/6 picks and Classic 2:2-6:6 incl. partial tiers) and compare displayed payout with the model table on the same legs; the model must reproduce the app within 1% on all 15 slips (own per-leg multipliers included, since winnings scale by the product of leg ratios); required for live: payouts at or above the +19% (break-even) / +29% (deflated) levels of the support-page table - currently the measured ratio makes every shape negative (-23..-53), so confirmation can only move it to live if the real table is materially richer than the support page.
  2. Fliff: confirm the pick'em Flex/Power table (3P/4P Power, 3F/4F/5F Flex) and the per-leg multiplier product rule; the book is positive at >= x0.86 of the PP proxy (deflated >= x0.93); require 3 slips per shape, displayed vs predicted within 1%, and 40+ own-board graded days for 26/27 (today 59 board days, 47 bet days, n 162 slips).
  3. Betr: only PP legs priced with the measured Perfect/Dynamic tables exist (no own graded history): break-even x0.97-0.99, deflated x1.03-1.07 -> the measured table is ~at break-even, so Betr stays shadow-0 until own-board graded legs (>= 60 days) AND the full multiplier map (Perfect/Dynamic, 2..7 picks, all-LESS discount, boosts) are mapped in-app.
  4. All apps: store the predicted payout under each unconfirmed table and the displayed payout once mapped in x_structure_r14_shadow (SPEC) so confirmation is a join, not a rerun.

## Task 5 - owner election table (UD ROI at 1u/slip; stake = core unit; p95 DD hc from the 100-day MC with the 8-pt haircut; slips/day, ROI, seasons, losing days, runs, drought and DD as above)
| # | app | structure | slips/day | ROI (defl) | 25/26 | 26/27 | HO (n) | losing | longest run | drought in-season | max DD 1u | stake / p95 DD hc | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| 1 | UD | T.55 primary B+H P3L2G6 (live) | 3.48 | +17.5 (+9.5) | 19.6 | 13.4 | +39.8 (32) | 56% | 6 | 21 | 17.5u | 0.3u / 15.2u | ADOPTED (stays) |
| 2 | UD | P4 book kappa .5 (depth + T.57 + 4F + T.55 fill, P6L5G12) | 3.65 | +25.3 (+17.3) | 24.6 | 27.0 | +71.2 (31) | 51% | 5 | 21 | 16.2u | 0.3u / 11.5u | SHADOW-strong (paired +7.8 [+0.9,+15.1]; kappa tuned) |
| 3 | UD | P1 depth-aware only g3 D20 P4L3G8 | 4.73 | +21.4 (+13.4) | 24.2 | 16.0 | +40.5 (44) | 53% | 7 | 36 | 23.2u | 0.2-0.3u / 11.4-17.1u | SHADOW-strong (meets targets) |
| 4 | UD | P3 depth + T.57 + 4F, P6L5G12 | 7.81 | +21.9 (+13.9) | 23.8 | 17.8 | +45.3 (72) | 51% | 6 | 44 | 30.9u | 0.2u / 16.4u | SHADOW (drought 44 d) |
| 5 | UD | P5 + as-of volume tier, P6L5G12, kappa .4 | 7.68 | +20.5 (+12.5) | 22.2 | 17.7 | +40.7 (65) | 51% | 6 | 18 | 17.3u | 0.2u / 9.8u | SHADOW-strong (8/day, drought < 20 d) |
| 6 | UD | P5 P12L10G24 kappa .4 | 8.42 | +21.8 (+13.8) | 23.8 | 18.5 | +47.6 (71) | 52% | 6 | 19 | 21.2u | 0.2u / not run | SHADOW |
| 7 | UD | P5 P6L5G12 kappa .75 | 16.2 | +19.5 (+11.5) | 21.5 | 15.5 | +30.2 (92) | 51% | 5 | 32 | 29.4u | 0.1u / not run (uncapped P6L5G12: 8.6u) | SHADOW (12-17/day) |
| 8 | UD | P5 P12L10G24 kappa .6 | 16.6 | +18.9 (+10.9) | 20.1 | 16.7 | +32.2 (105) | 54% | 5 | 34 | 34.0u | 0.1u / 9.7u | SHADOW |
| 9 | UD | P5 P12L10G24 uncapped (volume) | 28.6 | +16.5 (+8.5) | 17.7 | 14.0 | +27.5 (117) | 55% | 6 | 46 | 56.9u | 0.05-0.1u / 11.9u@0.1 | SHADOW volume only |
| 10 | UD | M ladder 10 / 12 / 15 / 20 / 25 / 30 (R14 ASOF, weights 1/.5/.25/.1) | 10.3 / 11.5 / 14.7 / 19.3 / 24.7 / 29.9 | +18.4 / +19.9 / +18.2 / +16.9 / +17.0 / +16.1 | 16.8 / 18.8 / 18.3 / 16.6 / 16.3 / 15.6 | 24.5 / 24.5 / 17.7 / 17.9 / 18.9 / 17.7 | +45.9 / +46.4 / +39.5 / +37.0 / +35.1 / +33.8 | 54-56% | 6 | 57 / 41 / 41 / 58 / 58 / 58 | 72-86u | 0.05-0.1u | SHADOW (as-of replacement of the hindsight ladder) |
| 11 | PP | PP4F/5F T.59/.57 book P6L5G12 | 4.00 | +15.3 (+7.3) | 16.0 | 13.7 | -8.6 (40) | 63% | 8 | 67 | 30.0u | 0.1u | SHADOW <= 0.1u |
| 12 | Fliff | native 3P/4P book P3L2G6 x0.9 | 3.45 | +4.7 (-3.3) | n/a | +4.7 | +15.7 (23) | 51% | 4 | 42 | 6.7u | 0 | SHADOW 0 (confirm table) |
| 13 | Sleeper | native book | 2-3 | -24..-31 | n/a | -24..-31 | -6..-16 | 52% | 5 | 50 | 17-27u | 0 | REJECT (shadow 0) |
| 14 | Betr | PP legs, Betr tables | 2.5-4.0 | +3..+5 (-5..-3) | +1..+3 | +7..+10 | -10..-11 | 65-69% | 10-14 | 150 | 25-36u | 0 | REJECT (shadow 0) |
| 15 | UD | same-night sequencing / late-wave hold rule | - | - | - | - | - | - | - | - | - | - | REJECT (1/780 slips holdable) |
| 16 | UD | depth-aware stake: half stake when T.55 pool < 10 legs | same slips | +1.2 pts vs uniform (CI incl. 0) | | | | | | | no DD change | - | SHADOW (rule B only); reject 1.5x deep |
Decisions the owner holds, with the numbers above: (a) whether to run rows 2/3/5 as the three shadow candidates beside the live primary (row 2 = highest evidence of low drought at primary-like volume; row 5 = the answer to "6-10/day with drought < 20 d"; row 3 = the simplest); (b) the kappa budget (0.4-0.75 of N_eff; lower = fewer slips, lower DD/drought; 1.0 = no cap); (c) whether the 12-30/day volume books run at all (deflated +7.4..+11.5, DD hc at 0.1u 8.6-13.1u, no edge over the primary beyond sign) and at what stake (0.05-0.1u); (d) PP 0.1u shadow vs none; (e) Fliff/Sleeper/Betr in-app payout mapping (3 slips per structure).

## Limits
- All books share the same days: 26/27 has 59 days (HO 12 days); the T.57/.59 and depth grids, the kappa grid (5 values x 4 books) and the book weights were visible during selection; every paired CI vs the T.55 primary includes 0 except P4 kappa .5 (+7.8 [+0.9,+15.1], max of ~20 comparisons) and the T.57 rule-C stake test.
- N_eff here is a game-count proxy (rho .15) plus an empirical design effect (4.7 -> 3.4 independent bets/day); neither is a proof of independence. Slip-level CIs ignore day dependence (day blocks used for paired CIs).
- Volume tier sources have ~0 stand-alone edge (+1.3 raw): the 15-35/day rows live on the weighted core; stake weights (1/.5/.25/.1) were fixed before the run, not tuned.
- Sleeper/Fliff tables unconfirmed (own-board history 54-59 days); Betr = PP legs priced with measured Betr tables; PP books are lottery-shaped (losing 60-63%, HO negative).
- Tip join and sequencing test use board commence_time; settle time assumed last tip + 2.5 h.

## Next 5 ideas
1. Run the frozen forward test (SPEC_STRUCTURE_R14_BOOK.md) for 30 graded days: shadow books P4-k.5, P5-k.4, P1 depth, depth+T.57 and the M ladder, plus the x_slip_timing_log.
2. Late-wave test: build slips whose legs ALL tip after the first wave settles (West-coast games) and test same-night information on a feasible subset; needs more late-game days.
3. Stake the day, not the slip: fit the daily budget to the empirical effective independent bets (3.4/day) instead of N_eff proxies; test kappa as a function of pool depth.
4. PP / Fliff volume: widen the PP and Fliff pools (lower T, RK6-7, 3F) to reach 6+/day honestly; confirm Fliff and Sleeper multipliers in-app (3 slips each).
5. Rebuild the M volume tier with per-source as-of weights (trailing 60-day ROI shrink) instead of fixed 1/.5/.25/.1.
