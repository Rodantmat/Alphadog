# AGENT STRUCTURE LOG R11 (slip structure-finder, round 11, 2026-12-22)
Engine: nba/research_structure_r11.py (imports r10 -> r9 -> r8 -> r7 -> r6; no production file touched). Tables: nba_research.x_structure_r11_lines / _cells / _series. Runs: r11vol (STG11=VOL: tasks 1,2,4), r11ppx (PPX: task 3 PP), r11slf (SLF: task 3 Sleeper/Fliff); r11smoke* = LIMIT smoke tests.
Window Jan 1 - Dec 21 2026, 154 regular days (H1 = 25/26 = 95 days, H2 = 26/27 = 59 days), playoffs skipped, monthly as-of qualification (variant M, R10-comparable; the D daily-refresh variant was NOT re-run), void-aware exact evaluator, placeable-rank universe, 1u/slip, deflated = raw - 8 pts, hold-out 12-10..12-21 (11 days, selection-visible for the adopted sets), legs_graded_live unioned.
Primary reproduces R10 within noise: UDBR+UDHR P3L2G6 spd 3.48 / +17.5 / 25/26 +19.6 / 26/27 +13.4 (R10 3.50 / +18.2 / +19.3 / +16.1); difference = identical-leg-set dedupe + team cap added to the cap function.

## PRE-REGISTRATION (frozen before any run)
Sources in fixed priority order: UDBR, UDHR (adopted), U4sr (Under-only 4Fx3 T.54 RK4 sr), U2sr (Under-only 2Px4 T.54 RK5 sr), U4h, U2h (same with key rav_hand_shr), X4F2 (R10 shadow 4Fx2 T.54 RK3), U4L (Under 4Fx4 T.52 RK6), U2L (Under 2Px6 T.52 RK6), FAMth (threes 2Px2), FAMdf (defenseU 3Fx1 T.53), UW4/UW2 (Under T.52 RK7, 4Fx6 / 2Px10), UWW4/UWW2 (Under T.50 RK7, 4Fx8 / 2Px14). U* = regular+lower_payout Under legs only (Under-only is a HINDSIGHT choice from ROI r7; controls = mixed-side M2sr/M4sr with the same T/RK/key, plus an as-of Over veto: Over-containing slips dropped on day t when Over-containing slips of days < t have n>=40 and ROI<0).
Cap ladder (player/leg-reuse/game, team cap = ceil(.6*game cap), identical leg-sets deduped, builder priority then sequence): P3L2G6, P4L3G8, P5L4G10, P6L5G12, P8L6G16, P10L8G20. Target pick = first (k sources ascending, caps ascending) cell with spd >= .95*target. Placebo = outcome shuffle of the full pipeline (3 seeds). Paired CIs = 7-day block bootstrap vs primary.

## TASK 1: honest volume ladder (UD only; each row = UDBR+UDHR plus the listed priority sources)
DD = block-bootstrap p95 of 100-day max drawdown at stake per slip, raw/hc(8-pt haircut). Drought = observed longest stretch below equity high-water (days).
| target | k (last source added) / caps | spd | slips | ROI (defl) | 25/26 | 26/27 | HO 12-10..21 (n) | losing days | longest run | drought | DD 1u | DD p95 @0.1/0.2/0.3u raw/hc | boot90 | paired dROI vs primary |
| 3.5 (primary) | UDBR+UDHR P3L2G6 | 3.48 | 536 | +17.5 (+9.5) | +19.6 | +13.4 | +39.8 (32) | 56% | 6 | 21d | 17.5u | R10: 0.3u 11.6/15.4 | [+4.8,+30.4] | - |
| 5 | 2 / P4L3G8 | 4.78 | 736 | +18.1 (+10.1) | +19.1 | +16.0 | +40.5 (44) | 56% | 7 | 36d | 19.7u | 4.2/6.0 - 8.4/11.9 - 12.7/17.9 | [+7.1,+29.7] | +0.5 [-5.6,+6.9] |
| 6 | 3 (+U4sr) / P5L4G10 | 6.56 | 1011 | +13.6 (+5.6) | +12.8 | +15.0 | +16.4 (68) | 54% | 6 | 36d | 31.5u | 5.2/7.7 - 10.5/15.5 - 15.7/23.2 | [+4.5,+22.8] | -4.0 [-13.3,+5.4] |
| 8 | 3 (+U4sr) / P8L6G16 | 7.88 | 1214 | +11.4 (+3.4) | +11.4 | +11.3 | +17.5 (74) | 54% | 6 | 37d | 34.6u | 6.1/9.2 - 12.2/18.5 - 18.2/27.7 | [+3.4,+20.0] | -6.2 [-15.7,+3.3] |
| 10 | 4 (+U2sr) / P8L6G16 | 10.13 | 1560 | +8.5 (+0.5) | +9.2 | +7.1 | +14.4 (110) | 55% | 6 | 56d | 47.2u | 7.9/12.9 - 15.8/25.9 - 23.7/38.8 | [+1.1,+16.1] | -9.0 [-19.4,+1.3] |
| 12 | 5 (+U4h) / P10L8G20 | 12.43 | 1914 | +8.4 (+0.4) | +9.5 | +6.1 | +8.1 (129) | 57% | 6 | 48d | 48.8u | 9.5/15.6 - 19.1/31.3 - 28.6/46.9 | [+1.0,+16.2] | -9.1 [-19.5,+1.2] |
| 15 | 8 (+U4L) / P10L8G20 | 15.19 | 2339 | +9.0 (+1.0) | +6.7 | +13.3 | +3.3 (171) | 60% | 6 | 53d | 58.1u | 10.5/17.9 - 21.0/35.8 - 31.5/53.7 | [+1.8,+16.3] | -8.5 [-19.7,+2.4] |
| 20 | 13 (+UW2) / P10L8G20 | 20.82 | 3207 | +4.6 (-3.4) | +4.4 | +4.9 | +2.5 (236) | 55% | 5 | 61d | 77.0u | 14.6/26.4 - 29.1/52.9 - 43.7/79.3 | [-1.1,+10.7] | -13.0 [-24.3,-1.8] |
Full grid (15 sources x 6 caps): ROI is positive in BOTH seasons in every cell up to 24.2 spd (UDBR..UWW2, P10L8G20: +3.5, 25/26 +3.8, 26/27 +3.0), but the deflated ROI falls to <= +1 at 12+ spd and < 0 at 20+; at P3L2G6 26/27 falls to +2.5 / +2.3 / +0.7 when UW2/UWW4/UWW2 (T.50-.52 wide Under sources) are added. No cell is raw-non-positive; the honest break point is the 8-pt haircut: >= 10 spd leaves deflated ROI ~0 and 100-day P(loss) 8% raw / 46% hc at 0.1u.
Sources alone (no caps, own chain; ROI 25/26 / 26/27): UDBR +15.5 (+13.9/+18.5), UDHR +21.8 (+23.9/+18.0), U2h +15.1 (+13.4/+18.0, HO -4.0), U4L +11.0 (-2.9/+38.9), FAMth +16.0 (+15.3/+19.2, n 163, no Dec slips), M4sr +10.1 (-1.3/+34.6), X4F2 +8.1 (-0.7/+26.4), U4h +8.3, UW4 +1.7, U2L +1.6, FAMdf +4.1, M2sr +0.2, UW2 0.0, UWW2 0.0, U2sr -2.6, U4sr -1.4, UWW4 -2.1. Every wide source is a zero-ROI diluter: volume above ~5/day is bought at roughly zero marginal edge.
Verdict task 1: 5/day (same two sources, looser caps) is the only step that keeps ROI; 6-8/day costs 4-6 ROI pts and 2x the DD for +dProfit/day +0.28u that is not significant; 10+/day has deflated ROI ~0 and DD 47-77u at 1u. The 6-30 target is not supported for ROI; at 0.1u per slip and 8/day the cost is DD p95 hc 9.2u, drought p95 98d.

## TASK 2: Under-only UD2/UD4 added to UDBR/UDHR (Under-only from ROI r7 = hindsight choice)
Mixed-side controls: 1291 slips, 167 contain an Over; Over-containing slips ROI +26.7 vs +-5.3 for Under-only-legs slips (the Overs in the mixed pool were the winners in-window: the ROI r7 "Overs lose" does not transfer to these as-of qualified pools); as-of Over veto dropped 34 slips and LOWERED ROI (+11.4 -> +10.1 at P3L2G6).
| composition (caps) | spd | ROI (defl) | 25/26 | 26/27 | HO (n) | losing | run | drought | DD 1u | paired vs UDBR+UDHR same caps | both seasons |
| +U2sr+U4sr Under-only (P3L2G6) | 4.36 | +12.4 (+4.4) | +13.6 | +10.2 | +18.7 (53) | 56% | 7 | 20d | 18.4u | -5.1 [-10.9,+0.3] P>0 .06 | yes |
| +U2sr+U4sr+U2h+U4h (P3L2G6) | 4.81 | +11.9 (+3.9) | +14.3 | +7.6 | +6.5 (60) | 53% | 7 | 20d | 19.4u | -5.6 [-12.3,+0.9] | yes |
| +M2sr+M4sr mixed sides (P3L2G6) | 4.33 | +11.4 (+3.4) | +11.8 | +10.7 | +32.1 (46) | 58% | 7 | 38d | 19.8u | -6.1 [-11.9,-0.5] | yes |
| +M2sr+M4sr as-of Over veto (P3L2G6) | 4.32 | +10.1 (+2.1) | +11.8 | +7.2 | +32.1 (46) | 58% | 7 | 38d | 19.8u | -7.4 [-12.8,-2.1] | yes |
| +U4sr only (P3L2G6) | 3.71 | +17.3 (+9.3) | +19.8 | +12.6 | +20.9 (41) | 55% | 6 | 20d | 17.5u | -0.2 [-3.5,+3.0] | yes |
| +U2sr only (P3L2G6) | 4.28 | +11.8 (+3.8) | +12.3 | +10.8 | +19.9 (53) | 58% | 7 | 23d | 18.9u | -5.8 [-10.7,-1.0] | yes |
| +U2sr+U4sr (P4L3G8) | 6.26 | +11.1 (+3.1) | +12.0 | +9.7 | +18.4 (73) | 53% | 7 | 48d | 23.8u | -6.9 [-11.8,-2.3] | yes |
| Under-only alone U2sr+U4sr (P3L2G6 / P4L3G8) | 3.44 / 4.82 | -0.5 / -2.0 | -2.8 / -6.8 | +3.4 / +6.7 | -8.7 / -8.9 | 62% / 53% | 12 / 7 | 313d / 348d | 40.1u / 63.1u | -18.1 / -20.1 (CI excl. 0) | NO |
Placebo (outcome shuffle, 3 seeds): U2sr real -2.6 vs shuffle mean +3.1 (max +4.1): below placebo; U4sr real -1.4 vs mean +0.8 (max +7.5): inside; UDBR real +15.5 vs shuffle max -0.2: separated. Verdict task 2: an Under-only UD2/UD4 composition raises honest slips/day from 3.5 to 4.4-6.3 while staying positive in both seasons, but every Under-only addition has a negative paired delta vs the primary (-0.2 to -7.8, only +U4sr is neutral), the Under-only sources alone are ~0 and not above placebo, and Overs in the as-of qualified pool carried the profit in-window. REJECT as an edge; SHADOW only as a way to buy spd (+U4sr P3L2G6 3.71 spd at the same +17.3 is the one neutral addition; +0.2 spd, not worth a new source).

## TASK 3a: PP Power/Flex 2-6 picks, Under-only, regular standard lines only (216 cells: 9 shapes x n1-3 x T.53-.59 x Under-only vs both sides)
Under-only per shape (cells with >=60 slips): 2P mean -9.8 (both-seasons-positive 0/12) | 3P -2.4 (1/12) | 4P -3.5 (0/9) | 5P +8.7 (0/9; H1 +1.4 / H2 +8.0, n5-20 slips per hold-out) | 6P +4.4 (0/9, H2 -47.5) | 3F -8.9 (0/12) | 4F +3.6 (1/9) | 5F +10.8 (3/9; best cell 5Fx1 T.57 +17.6 but 26/27 -58.7) | 6F +7.8 (1/9, H2 -26.3).
Strict rule (positive 25/26 and 26/27-to-12-09, >=60 pre slips, T plateau): 11 of 216 pass, ALL of them 5F/6F lottery cells (mostly both-sides); 2 of 11 are positive in the 12-10..21 hold-out, mean hold-out ROI -20.6. Under-only versions that pass: PPU 6Fx1 T.55 +4.5 (defl -3.5, HO -77.8) and T.53 +4.3 (HO -46.7) - nothing above placebo (PP placebo sits at -30; uninformative). Builder-like cell (T.57 x3): see x_structure_r11_cells stage PPX. Verdict: Under-only does NOT rescue PP: no Power or Flex shape is positive in both seasons with a hold-out; REJECT all; the existing PP5Fx3 T.57 / PP4Fx3 T.57 stay SHADOW at <= 0.1u (R10).

## TASK 3b: Sleeper / Fliff Under-only derived sets, payout scale 0.7-1.1 (own-board days >= 2026-10-20 ONLY: 26/27 only, 25/26 untestable; Sleeper table = support page, LOW confidence; Fliff = PP Flex proxy; ROI linear in win payout)
Cell means over T.53/.55/.57 x RK3/5 (4 cells per row incl. 2 duplicates of RK) at x1 / x2 slips: ROI at scale x0.7 / 0.8 / 0.9 / 1.0 / 1.1 (Under-only vs both sides, Sleeper table):
| set | slips | Under-only .7/.8/.9/1.0/1.1 | both sides .7/.8/.9/1.0/1.1 |
| Sleeper 2Px1 | 50 | -28/-19/-11/-2/+7 | -24/-15/-6/+4/+13 |
| Sleeper 3Px1 | 44 | -13/0/+12/+24/+37 | -19/-7/+4/+16/+27 |
| Sleeper 4Px1 | 39 | -13/-1/+12/+24/+37 | -19/-7/+5/+16/+28 |
| Sleeper 3Fx1 | 44 | -30/-20/-10/-1/+9 | -32/-23/-13/-4/+6 |
| Sleeper 4Fx1 | 39 | -28/-18/-8/+2/+13 | -31/-21/-11/-1/+9 |
| Sleeper 5Fx1 | 33 | -42/-34/-26/-17/-9 | -25/-15/-4/+7/+17 |
| Fliff 3Px1 | 44 | -13/0/+12/+24/+37 | -19/-7/+4/+16/+27 |
| Fliff 4Px1 | 39 | -5/+9/+22/+36/+49 | -18/-6/+6/+17/+29 |
| Fliff 4Fx1 | 39 | -14/-2/+10/+22/+35 | -21/-9/+2/+14/+25 |
| Fliff 4Fx2 | 63 | -18/-6/+6/+18/+29 | -25/-15/-4/+7/+17 |
| Fliff 3Px2 / 4Px2 | 80 / 63 | -14/-1/+11/+23/+35 ; -13/0/+12/+25/+37 | -19/-7/+5/+16/+28 ; -26/-16/-5/+5/+16 |
Break-even payout scale (builder T.55 RK5 x1 cell, Under-only): Sleeper 2P 0.96, 3P 0.69, 4P 0.84, 3F 0.96, 4F 1.07, 5F 1.23; Fliff 2P 0.96, 3P 0.69, 4P 0.81, 3F 0.96, 4F 0.91, 5F 1.03. Hold-outs 12-10..21 of the Under-only builder cells: -57 / -100 / -100 / -80 / -62 / -100 (n 4-7 slips each). Under-only is better than both-sides in the 3P/4P cells (+5..+8 ROI pts, same direction in every scale), but n is 33-96 slips, one season, 3P/4P Power are 73-89% losing-day lottery shapes, and the scale threshold (0.8-0.9 for 3P/4P) is within what the unconfirmed tables can be wrong by. Verdict: SHADOW, stake 0, no change vs R10; the data cannot satisfy the both-seasons rule.

## TASK 4: sequencing
Daily-slip-budget, best-first (priority) vs worst-first vs random (30 orders), stake 1u:
- Primary (3.5/day): best-first is NOT better than random (N<=3: best +13.7 vs random +17.0, best beats 7% of random orders; N<=4 +15.7 vs +17.3); order carries no information inside UDBR+UDHR (both sets are equal quality); cap N<=2 +17.8 vs random +18.8, DD 17.5u vs 15.0u. REJECT best-first for the primary.
- Wide ladder (priority = source quality): LAD8 cap N<=4/day best-first +18.4 (25/26 +16.2, 26/27 +22.2), DD 24.9u vs 34.6u uncapped, beats 97% of random orders, best minus worst +15.0 [-2.0,+31.3]; N<=6 +16.7 DD 25.0u (97%); LAD12 N<=4 +19.3 DD 24.9u (100%), N<=6 +17.4 DD 25.0u (100%). This is just "take the primary sources first and drop the diluters": it reproduces the primary (+17..+19, DD 25u at 4-6 slips/day) rather than adding volume; i.e. a daily bankroll cap with best-first order converts the 8-12/day ladder back to ~4-6/day at the primary's ROI.
Early stop after L losses/day (slips placed in priority order, results assumed known before the next slip):
| set | stop after | spd | ROI | dROI vs no-stop [90%] | DD change | shuffled-outcome placebo dROI |
| primary | 1 / 2 / 3 / 4 | 1.68 / 2.66 / 3.27 / 3.45 | +56.6 / +29.4 / +18.6 / +17.7 | +39.1 [+25.5,+52.0] / +11.9 [+5.0,+18.5] / +1.1 [-1.7,+3.8] / +0.2 | -6.5 / -4.0 / -1.1 / +1.5u | +0.1 / -0.9 / +0.4 / +0.1 |
| LAD8 | 2 / 3 / 4 | 3.49 / 4.75 / 5.77 | +44.5 / +31.3 / +24.6 | +33.1 / +19.9 / +13.2 | -21.1 / -16.6 / -13.4u | -2.0 / -3.9 / +1.4 |
| LAD12 | 2 / 3 / 4 | 3.80 / 5.35 / 6.70 | +56.1 / +39.8 / +32.4 | +47.7 / +31.4 / +24.0 | -35.3 / -30.5 / -27.6u | -2.5 / -1.0 / -1.2 |
The apparent gain is entirely same-night serial dependence: P(next slip profitable | previous profitable) = .59 vs .26 after a loss (primary), .51 vs .29 (LAD8), .48 vs .28 (LAD12); with outcomes shuffled across days the gain is 0 (+0.1..-3.9). It is NOT usable as stated: all slips of one slate lock within the same ~3.5 hours, so a loss is not known before the next slip must be placed, except for slips whose first leg tips after earlier games finish; the history has no tip times (tip_ts exists only in x_online_* for recent days), so a feasible version (late-slate slips conditioned on early-slate results) was not testable. Treat the figures as an upper bound, not a rule; DO NOT adopt; test only when tip times are logged per slip. Takeaway that IS usable: the day-level dependence means slips are far less independent than the slip count suggests (effective bets ~ days, not slips), which is why DD scales with volume (DD 1u: 17.5u at 3.5/day, 35u at 8, 49u at 12, 77u at 21).

## FINAL OWNER ELECTION TABLE (variant M; ROI 1u/slip; HO = 12-10..21)
| app | set | slips/day | ROI raw (defl) | 25/26 | 26/27 | HO (n) | losing days | run | drought | DD 1u / p95 @stake raw-hc | stake | verdict |
| UD | UDBR+UDHR P3L2G6 | 3.48 | +17.5 (+9.5) | +19.6 | +13.4 | +39.8 (32) | 56% | 6 | 21d obs (p95 70d) | 17.5u / 0.3u 11.6-15.4 | 0.3u | ADOPT (primary) |
| UD | same two sources, P4L3G8 caps | 4.78 | +18.1 (+10.1) | +19.1 | +16.0 | +40.5 (44) | 56% | 7 | 36d (p95 63d) | 19.7u / 0.2u 8.4-11.9 | 0.2u | SHADOW (same edge, +1.3 spd) |
| UD | + U4sr, P5L4G10 (6/day) | 6.56 | +13.6 (+5.6) | +12.8 | +15.0 | +16.4 (68) | 54% | 6 | 36d (p95 68d) | 31.5u / 0.2u 10.5-15.5 | 0.1-0.2u | SHADOW weak (paired -4.0, CI incl. 0) |
| UD | 8/day ladder (+U4sr, P8L6G16) | 7.88 | +11.4 (+3.4) | +11.4 | +11.3 | +17.5 (74) | 54% | 6 | 37d (p95 70d) | 34.6u / 0.1u 6.1-9.2 | 0.1u | SHADOW weak (deflated +3) |
| UD | 10 / 12 / 15 /day ladders | 10.1 / 12.4 / 15.2 | +8.5 / +8.4 / +9.0 (defl +0.5/+0.4/+1.0) | +9.2/+9.5/+6.7 | +7.1/+6.1/+13.3 | +14.4/+8.1/+3.3 | 55/57/60% | 6 | 48-56d | 47-58u / 0.1u 7.9-12.9 (10), 9.5-15.6 (12), 10.5-17.9 (15) | 0.05-0.1u | REJECT as edge (deflated ~0; P(100d<0) hc 43-47%) |
| UD | 20/day ladder (to 24.2 spd all 15 sources) | 20.8 | +4.6 (-3.4) | +4.4 | +4.9 | +2.5 | 55% | 5 | 61d | 77u / 0.1u 14.6-26.4 | 0 | REJECT |
| UD | Under-only UD2/UD4 (U2sr, U4sr) added | 4.36 | +12.4 (+4.4) | +13.6 | +10.2 | +18.7 | 56% | 7 | 20d | 18.4u | 0 | REJECT (paired -5.1; sources alone ~0, below placebo) |
| UD | Under-only +U4sr only | 3.71 | +17.3 (+9.3) | +19.8 | +12.6 | +20.9 | 55% | 6 | 20d | 17.5u | 0.3u | SHADOW (neutral, +0.2 spd) |
| UD | best-first daily cap / early-stop | - | cap: = primary; stop: +39..+56 (infeasible) | | | | | | | | - | REJECT cap on primary; early stop not placeable same night |
| PP | Under-only 2P-6P, 3F-6F (regular lines) | 1.6-1.9 | -9.8..+10.8 cell means | all fail both-seasons rule or lottery | | HO mean -20.6 (selected) | 80-89% (5F/6F) | up to 25 | 300d+ | | 0 | REJECT (R10 PP4F/5F T.57 stay SHADOW 0.1u) |
| Sleeper | Under-only 3P/4P Max x1 (table) | 0.9-1.0 | +19..+24 @x1.0; break-even scale 0.69-0.84; 0 at x0.8-0.9 | n/a | +19..+24 | -100 (n 4-5) | 73-86% | | | | 0 | SHADOW (26/27 only, table unconfirmed) |
| Fliff | Under-only 4P/4F/3P (PP proxy) | 0.8-1.0 | +10..+36 @x1.0; negative at x0.7 | n/a | +10..+36 | -62..-100 | 63-86% | | | | 0 | SHADOW |
| Betr | any | - | no history | | | | | | | | 0 | REJECT |

## Limits
- Under-only, caps and ladder sources were pre-registered but the Under-only idea comes from ROI r7 (hindsight); all adopted sets are selection-visible on the 12-10..21 hold-out; the hold-out has 11 days.
- Day-level dependence (same-night) makes slip-level CIs too narrow; the paired CIs use 7-day blocks of days, which is the correct unit.
- The D daily-refresh variant and the mean-hre stake scaler were not re-run in R11 (R10 numbers stand: D lowers 26/27 by ~3 pts).
- Sleeper/Fliff: own-board history 54 days, payout tables unconfirmed; PP-Flex proxy for Fliff.
- Ladder grid has no cell with a non-positive raw season; the break point is the deflated (8-pt) ROI at ~10+/day.
## Next 5 ideas
1. Log first-tip time per slip leg (all apps) to make the same-night early-stop / late-slate sequencing testable on real timing.
2. Re-test the 5-6/day cell (P4L3G8 / +U4sr P5L4G10) on a frozen 30-day forward hold-out in late January.
3. Estimate the effective number of independent bets per day (same-night dependence) and cap daily exposure by it instead of slip counts.
4. Mixed-side hindsight check: the Over-containing as-of qualified slips (+26.7) vs Under-only (-5.3): test Over legs by prop/line type as an as-of source rather than dropping Overs.
5. Real in-app Sleeper/Fliff multiplier logging for 3 slips each to replace the proxy tables before any Under-only 3P/4P stake.
