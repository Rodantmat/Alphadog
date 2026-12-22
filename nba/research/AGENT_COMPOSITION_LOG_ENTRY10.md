## 2026-12-22 - entry 10: composition round 10 (PP payout-table truth, UD composition by pool depth, Sleeper/Fliff scale grid, correlation + decorrelated composition)
Engine: nba/research_composition10.py (r9 infrastructure; history extended to 2026-12-21 for PP, UD, Sleeper, Fliff through legs_graded_live; modes ud | sf | corr). Output lines in nba_research.x_comp10_lines (runs f_ud, f_corr, f1_sf = FLAT payout, f0_sf = SM payout).
PRE-REGISTRATION (before the runs): void 3.5%/leg exact expectation, playoffs 04-13..09-30 skipped, 1u/slip, walk-forward qualification (pool() r4-r9), UD = placeable universe, 3 flag worlds (scale 1), PP regular only; nested depth rule: per test month (>=40 prior bet days in 2026: Mar, Apr, Oct, Nov, Dec) choose the composition per pool-depth group on days strictly before the month, abstain if prior ROI <= 0, placebo = random composition per (month, group); paired day-bootstrap CIs (90%); Sleeper/Fliff: scales .7-1.1, random-order placebo (3 draws) in the same qualified pool, early/late halves.

### 1. PrizePicks payout-table truth (verdict: engine table CONFIRMED, nothing flips)
Evidence (own data, decisive): nba_market.pp_quote (PP's own quote endpoint, status 200, 2026-09-21..12-21) for UNADJUSTED quotes (power_adj=false): 3-pick Power 6.0 / Flex3 3.0 + 1.0 in 4,847 quotes (to 12-13); 4-pick Power 10 / Flex4 6.0 + 1.5 in 4,820; 5-pick 20 / 10,2,0.4 in 5,200; 6-pick 37.5 / 25,2,0.4 in 4,200; 2-pick 3.0 / 2.0,0.5. nba_score.live_slip_quotes (quotes on OUR built slips): base table in 143/153 3-pick, 47/56 4-pick, 54/58 5-pick, 89/90 6-pick slips. The "old" table (Power3 5x, Flex3 2.25/1.25, Flex4 5/1.5) never appears as a base table: it appears only as PP's per-combination ADJUSTED payouts (power_adj/flex_adj=true; pick-difficulty dependent: Flex3 top 3.0-5.0 adjusted, 2.25 in 454 of 30,790 3-pick quotes, Flex4 5.0 only as an adjusted/higher-risk quote). Official help centre (prizepicks.com/help-center/payouts and help-center-articles-predict/payouts, "Last updated December 10, 2026") = engine table; intercom 9047668 (undated, "updated over 3 weeks ago") and CBS (page dated 2026-12-22) print the older numbers = stale copy. Certainty: >99% for base tables 3P 6x, F3 3/1, F4 6/1.5 (and 2/4/5/6 Power, F5, F6 agree everywhere).
New caveat found: payouts are ADJUSTED per slip on some combos. On our built slips adjusted share = 6.5% (3-pick: 10 of 153), 16% (4-pick: 9/56), 7% (5-pick: 4/58), 1% (6-pick: 1/90); all 9 adjusted 4-pick and 3 of 4 adjusted 5-pick quotes fall on 2026-10-20..24 (launch week); the 3-pick ones span 10-22..11-18. Adjusted 3-pick Power was still 6.0 in all 10; Flex3 second tier 0.75 (below 1.0) in those 10; 4-pick Power 10-15 (mean 12.6), Flex4 top 5-9; 5-pick Power 18.5-21; 6-pick one at 33.5. So adjustments cut and raise payouts, mean-neutral to slightly positive on 4-picks; the engine's flat table is the right base. Which sets flip: none (PP3P and PP4F stay at their r9 ROI under the confirmed table: PP3P T.56 RK5 x3 +15.6 in-sample / nested +8.3; PP4F +4.9). Residual risk: a live quote check (pp_quote on the exact slip) before placing, already available in live_slip_quotes.

### 2. UD composition by pool depth (placeable universe, 3 worlds, to 12-21; ud run)
Pool depth (distinct qualified players/day): T.545 RK3 mean 18.8 (H1 25.3, H2 8.3), T.545 RK5 26.8 (H1 35.1, H2 13.5), T.55 RK5 22.0 (28.7 / 11.2), T.54 RK4 27.5 (35.4 / 14.6). Share of days by depth (RK3): <=6 15%, 7-8 8%, 9-11 10%, 12-17 7%, 18+ 60%; in 26/27 depth is 8-13, so the owner's 7-8 legs/day is the regime.
Capacity: max slips/day by depth under the share rule (<=1 shared player between slips; verified: 0 slip pairs share >=2 players in all built sets, max shared 1) | with fully disjoint slips in brackets (T.545 RK3):
| depth | 2S | 3F | 4F | 5F | 6F |
|---|---|---|---|---|---|
| <=6 | 3.8 (2.0) | 1.9 (1.1) | 0.7 (0.7) | 0.35 (0.35) | 0.1 |
| 7-8 | 6.8 (3.7) | 4.1 (2.0) | 1.8 (1.6) | 1.0 (1.0) | 0.75 |
| 9-11 | 9.2 (4.7) | 5.3 (2.9) | 3.1 (1.9) | 1.4 (1.2) | 0.9 |
| 12-17 | 13 (7.0) | 8.3 (4.3) | 5.7 (3.2) | 3.6 (2.2) | 2.2 |
| 18+ | 14 (12.3) | 9 (7.9) | 7 (5.9) | 5.0 (4.4) | 3.8 |
So at depth 7-8, 2S x6 is the largest structure that still fills (6.8 available), 4F x2 does not fill (1.8), 5F/6F max 1.
Composition ROI (all days, 3-world mean; H1/H2; lose %, run, DD 1u): 2S6 RK5 +4.4 [-5,+14] (+7.3/-0.5, 53, 7, 42.3); 2S8 RK5 +5.1 [-3,+13] (+5.7/+4.1, 53, 8, 37.2); 2S6 RK3 +4.9 [-4,+14] (+3.8/+7.1, 55, 7, 32.7); 4F2+2S3 RK3 +5.1 [-5,+16] (+4.6/+6.0, 60, 6, 36.8); 4F1+2S4 RK3 +5.5 [-5,+16] (+3.0/+10.4); 4F3 RK3 +1.9; 3F anything -3..-5 (CI below 0 in paired vs 2S6: -0.28..-0.41 u/day, e.g. 3F3 -0.41 [-0.73,-0.09]); 5F/6F -7..-31 (6F1 RK5 -31.4 [-52,-10]). Paired vs 2S6 (units/day): 2S8 +0.13 [-0.11,+0.37] (RK5), +0.16 [-0.05,+0.38] (T.55 RK5), +0.08 [-0.14,+0.32] (T.54 RK4); 4F2+2S3 -0.07..+0.12 (all CIs span 0); 4F3 -0.23..+0.05 (spans 0).
By-depth group ROI is noise: groups have 6-25 days (RK5: <=6: 10 days, 7-8: 6 days, 9-11: 9 days); the same composition swings +33 to -52 between groups (4F2 RK5: <=6 -45, 7-8 +34, 9-11 -52). Only robust depth fact: depth <=6 loses for every 2S composition (-4.6 RK3, -22 RK5; 10-23 days).
Nested composition-by-depth policy (prior-only choice, 101 test days, 20 compositions, 5 groups): T.545 RK3 +1.7 [-14,+17] (best) / +0.6 (plateau), H1 -2.3 / H2 +17.9, placebo P .33/.46; T.545 RK5 +1.6 [-11,+15] (H1 -4.5, H2 +16.5, 57 days, lose 54, run 10, DD 20.2), P(placebo>=nested) .14/.12; T.55 RK5 +2.2/+4.1 (P .18/.10); T.54 RK4 -2.0. Reference on the same test days: all-composition mean -2.7/-8.1/-4.7/-11.4, fixed 2S6 +3.6/+1.1/-1.1/+0.2. Nested policy beats the all-composition mean by 5-6 points (consistently above the placebo mean) but is not distinguishable from fixed 2S6 (+1.6 vs +1.1): VERDICT: composition by depth adds nothing over fixed 2S x6 (or 2S x8); use depth only as a cap: build min(6, floor(0.9 x capacity)) 2S slips; skip UD on depth <=6 days (negative in every 2S cell) unless the day is the only UD slate.
As-of rule proposed (no new parameters): after qualification count distinct placeable players n; n<=6: no UD; 7-8: 2S x5-6 (+4F x1 only if n>=9); 9-11: 2S x6 (+ 4F2+2S3 acceptable); >=12: 2S x6-8 (2S8 +0.1 u/day, not significant). Slips/day vs depth: 3.8 / 6.5 / 8-9 / 12+ available.

### 3. Sleeper / Fliff derived sets with the payout-scale grid (sf runs; 59 days 10-20..12-21; native = own history, derived = PP-qualified buckets; FLAT = near-even legs + flat PP table (conservative), SM = PP table x leg multipliers)
Cells positive at scale 0.9 (real / random-order placebo mean) and in both halves at 0.9: FLAT sleeper native 18/7.0 (both halves 4/0.0), sleeper derived 0/0, fliff native 46/15.0 (3/5.0), fliff derived 74/127 (18/36). SM sleeper native 2/2, sleeper derived 83/41 (19/32), fliff native 47/69, fliff derived 143/170 (122/107). Reading: Fliff derived has NO ranking value (placebo positive in more cells; SM real +17.8 vs placebo +30.2 mean ROI@0.9: the ladder multipliers, not the legs, carry it); Sleeper native FLAT and Fliff native FLAT show real-vs-placebo separation; Sleeper derived SM shows ROI contrast (-6.0 vs -28.0) but only if Sleeper pays leg multipliers (unconfirmed).
Sets that survive (ROI>0 at 0.9 AND 0.8, positive in both halves at 0.9, >=20 days, spd >= 1.6):
| set | payout model | days | spd | ROI @0.8 / 0.9 / 1.0 | early / late @0.9 | lose | run | DD @0.9 (1u) | placebo @0.9 | breakeven scale |
|---|---|---|---|---|---|---|---|---|---|---|
| Sleeper native 6F T.56 RK5 x2 | FLAT | 36 | 1.64 | +18.5 / +33.3 / +48.1 | +16 / +45 | 75 | 8 | 19.4 | -33.5 | .675 |
| Sleeper native 6F T.56 RK5 x4 | FLAT | 36 | 1.81 | +10.5 / +24.3 / +38.1 | +16 / +29 | 78 | 8 | 23.2 | -40.3 | .724 |
| Fliff derived 6F T.52 RK3 x2 | FLAT | 48 | 1.98 | +5.3 / +18.5 / +31.6 | +18 / +19 | 71 | 10 | 20.4 | -2.6 | .760 |
| Fliff derived 6F T.52 RK3 x6 | FLAT | 48 | 5.23 | +6.1 / +19.4 / +32.6 | +14 / +27 | 77 | 9 | 27.0 | -9.5 | .754 |
| Fliff native 6F T.58 RK5 x4 | FLAT | 37 | 3.14 | +11.1 / +25.0 / +38.9 | +13 / +36 | 84 | 8 | 31.2 | +19.2 (placebo equal: reject) | .720 |
| Sleeper derived 5F T.54 RK3 x2 | SM | 49 | 1.98 | +23.8 / +39.3 / +54.8 | +43 / +35 | 69 | 9 | 14.4 | -14.3 | .646 |
| Sleeper derived 6F T.54 RK5 x6 | SM | 49 | 4.90 | +27.8 / +43.8 / +59.8 | +44 / +43 | 80 | 9 | 33.0 | -23.2 | .626 |
(SM rows hold only if Sleeper pays the leg multipliers like UD; Fliff derived SM/6F x1 rows with +190 ROI are placebo-equal artefacts and excluded.) Structure means @0.9: FLAT Fliff derived 6F +6.1 (50% of cells >0), 3P 0.0, all Sleeper FLAT -24..-52; SM Fliff derived 5F/6F +40/+74 but placebo higher. Multiplicity: 288-372 cells per app x method, 4 sets here are largely the same slips at different ns: the effective survivors are Sleeper native 6F (36 days), Fliff derived 6F (48 days) and Sleeper derived SM 5F (49 days). One season, 36-49 days, 2 big 6/6 hits can carry a cell: SHADOW only.

### 4. Correlation, leg order and decorrelated composition (corr run, to 12-21)
Realised residual correlation by pair type (z = (won-hre)/sqrt(hre(1-hre)), pairs of different players in the qualified pool, day-bootstrap 90%), PP regular T.55 RK5: all -0.004 [-0.011,+0.005], same-game same team -0.007 [-0.037,+0.028], same-game opp -0.005, cross-game -0.003, UU 0.000, OO -0.016 [-0.067,+0.041], UO -0.015 [-0.032,+0.002], same family -0.009, same prop -0.014 [-0.039,+0.012]; T.54 RK4 all +0.003, same-game opp +0.017 [-0.012,+0.044]; T.56 RK5 all -0.009, OO -0.071 [-0.17,+0.06] (n small); wide pool T.52 RK6 all +0.001. UD placeable T.545 RK3: all -0.002 [-0.010,+0.008], same-game same team +0.016 [-0.023,+0.055], regular-lower mix -0.015 [-0.029,-0.001] (only CI excluding 0), lower-lower +0.024 [-0.035,+0.096]; T.545 RK5: all -0.004, cross-game -0.006 [-0.012,0.000], same prop -0.017 [-0.033,0.000]; T.55 RK5: same-game opp +0.029 [-0.003,+0.059], same prop -0.021 [-0.039,-0.001]. Every pair type is within +-0.03 with CIs spanning 0 (three borderline CIs out of ~75 tests = chance). Slip-level variance inflation (realised resid^2 / sum hre(1-hre)): PP5F 1.09, PP3P 1.07, PP5P 1.09, PP4F 1.04, UD4F 1.03, UD2S 1.01, UD 4F+2S 0.98: slips behave as independent legs.
Leg order inside a slip is payout-invariant (Flex/Power pay on hit count; UD multipliers commute; voids reprice the remaining legs), so only ALLOCATION across slips matters. Disjoint stack / round-robin / snake allocation (no shared players, no team cap), PP5F T.55 RK5 x3: ROI +7.6 / +8.7 / +12.6 (paired vs stack rr +0.03 [-0.38,+0.44], snake +0.15 [-0.32,+0.60] u/day) -> allocation order does not matter; but note that disjoint slips lose the PP5F edge: builder base (share <=1, cap 2) +26.5 vs share=0 +1.6 (paired -0.69 u/day [-1.13,-0.29]); PP5P +48.2 vs -10.5 (-1.63 [-2.50,-0.72]); PP3P +15.6 vs +5.9; PP4F +9.4 vs +3.0. So the PP +26% depends on reusing the same top legs across slips (shared exposure), i.e. a concentrated bet on a handful of legs/day, NOT 3 independent bets: lower-quality evidence than the ROI suggests.
Decorrelated composition at equal ROI (daily SD of profit, DD, 1u; stake multiplier to equal base expected profit; paired dU/day vs base):
| set | variant | ROI | daily sd | DD1u | lose/run | paired dU/day vs base |
|---|---|---|---|---|---|---|
| UD2S .545/5 x6 | base | +4.4 | 4.01 | 42.3 | 53 / 7 | 0 |
| | disjoint (share 0) | +4.5 | 2.83 | 23.7 | 54 / 5 | -0.01 [-0.37,+0.34] |
| | 1 leg per game | +4.9 | 3.85 | 33.9 | 53 / 7 | +0.02 [-0.13,+0.18] |
| | xg + disjoint | +5.1 | 2.64 | 20.3 | 54 / 7 | +0.02 [-0.33,+0.37] |
| UD4F .545/3 x3 | base | +1.9 | 2.67 | 33.2 | 65 / 16 | 0 |
| | prop diversity | +7.4 | 2.87 | 23.0 | 65 / 10 | +0.14 [-0.07,+0.33] |
| | family diversity | +5.0 | 2.81 | 25.5 | 63 / 8 | +0.08 [-0.13,+0.27] |
| | disjoint | +2.5 | 2.32 | 26.0 | 64 / 13 | +0.01 [-0.18,+0.20] |
| UD4F2+2S3 .545/5 | family diversity | +4.8 vs +3.9 | 3.44 vs 3.62 | 29.0 vs 42.9 | 53 / 5 | +0.04 [-0.24,+0.32] |
| PP5F .55/5 x3 | base | +26.5 | 5.02 | 21.9 | 73 / 11 | 0 |
| | prop diversity | +22.0 | 4.49 | 30.5 | 71 / 13 | -0.12 [-0.56,+0.33] |
| | 1 leg per game | +16.5 | 4.70 | 55.1 | 74 / 22 | -0.35 [-0.72,+0.01] |
| | disjoint | +1.6 | 3.56 | 53.4 | 78 / 19 | -0.69 [-1.13,-0.29] |
| PP3P .56/5 x3 | base | +15.6 | 4.61 | 24.7 | 59 / 7 | 0 |
| | 1 leg per game | +15.4 | 4.64 | 26.6 | 60 / 7 | -0.02 [-0.29,+0.25] |
| | family diversity | +13.1 | 4.04 | 24.0 | 55 / 6 | -0.07 [-0.50,+0.34] |
| PP5P .55/5 x3 | every decorrelation | -10..+36 | 6.8-9.4 | 97-141 | 83-88 / 17-39 | -0.35..-1.63 (CIs below 0 for disjoint, xg, famdiv, team2) |
| PP4F .55/5 x3 | 1 leg per game | +9.1 | 3.50 | 31.5 | 59 / 13 | -0.04 [-0.28,+0.21] |
Reading: for UD, composing disjoint slips (or one leg per game) cuts daily SD 30-34% and 1u DD 40-50% (42 -> 20-24 for 2S x6; 33 -> 23-26 for 4F x3) at unchanged ROI (paired CI spans 0; mechanically, shared players inside several 2-pick slips are one bet counted several times, so the variance cut is structural, not luck); depth cost is 0.3 fewer slips/day (5.5 vs 5.85). For PP, decorrelation costs ROI because the qualified top legs are scarce: no variant improves ROI, only PP3P/PP4F one-leg-per-game keeps ROI at equal DD. Mix classes (slip-level, base builds): UD2S slips with 1 Over leg ROI -43.3 [-70,-14] (50 slips) vs 0 overs +4.5: keep Overs out (qualified pool is ~95% Unders); UD4F with 1 Over -28.0; families (1 vs 2 vs 3) and lower_payout count show ROI differences with CIs spanning 0 (UD2S lower=0 +2.7, lower=1 -0.5, lower=2 +4.8; PP5F same-game pairs 0/1/2 +16.8/+42.7/+9.8: non-monotone = noise). Tier mix (regular only vs regular+lower_payout, UD): 2S6 +1.3 -> +5.8 (RL minus R +0.27 u/day [-0.15,+0.69]; days 147 -> 154), 4F3 +3.7 -> +6.5 (+0.08 [-0.20,+0.36]): keeping lower_payout legs in the pool is at least neutral and recovers 7 bet days; no tier-mix rule.

### 5. Verdict table (UD placeable, PP regular; 1u/slip, void-adjusted; H1 = 25/26 months Jan-Apr/Mar-Apr tests, H2 = Oct-Dec 26/27; nested = prior-only selection on test months; "fixed" = composition has no free parameter chosen per day)
| set | nested ROI | in-sample ROI [90% CI] | 25/26 | 26/27 | holdout | losing days | run | DD 1u | stake | verdict |
|---|---|---|---|---|---|---|---|---|---|---|
| UD 2S x6 T.545 RK5 RL (share<=1) | +1.6 [-11,+15] depth-policy (57 d); fixed | +4.4 [-5,+14] | +7.3 | -0.5 | n/c | 53% | 7 | 42.3 | 0.1u | SHADOW |
| UD 2S x8 T.545 RK5 RL | fixed | +5.1 [-3,+13] | +5.7 | +4.1 | n/c | 53% | 8 | 37.2 | 0.1u | SHADOW (best H1/H2 balance, cap by depth) |
| UD 2S x6 T.545 RK3 RL | +1.7 [-14,+17] policy | +4.9 [-4,+14] | +3.8 | +7.1 | n/c | 55% | 7 | 32.7 | 0.1-0.2u | SHADOW |
| UD 4F2+2S3 T.545 RK3 | fixed | +5.1 [-5,+16] | +4.6 | +6.0 | n/c | 60% | 6 | 36.8 | 0.1u | SHADOW (lowest run) |
| UD 2S x6 xg+disjoint T.545 RK5 | fixed | +5.1 | n/c | n/c | n/c | 54% | 7 | 20.3 | 0.2u | ADOPT-SHADOW as the low-DD UD book (same ROI, half the DD) |
| UD 4F x3 T.545 RK3 prop-diverse | fixed | +7.4 (base +1.9 [-12,+17]) | n/c | n/c | n/c | 65% | 10 | 23.0 | 0.1u | SHADOW (CI +-20; base 4F x3 reject) |
| UD 3F any | | -3..-5 | | | | 61-66% | 7-14 | 23-48 | 0 | REJECT |
| UD 5F / 6F any | | -7..-31 | | | | 65-82% | 8-25 | 37-68 | 0 | REJECT |
| UD depth <= 6 days | | -5..-22 (10-23 days) | | | | | | | 0 | SKIP |
| PP 5F T.55 RK5 x3 | -4.5 [-24,+15] (r9) | +26.5 [+4,+51] | +22.0 | +34.7 | +49.5 (n28; old props -40.7) | 73% | 11 | 21.9 | 0.1u | SHADOW (edge needs shared legs: disjoint +1.6) |
| PP 3P T.56 RK5 x3 | +8.3 [-13,+29] (r9) | +15.6 [-4,+37] | +17.7 | +12.1 | -5.9 (n32) | 59% | 7 | 24.7 | 0.1u | SHADOW (payout table confirmed, no flip) |
| PP 5P T.55 RK5 x3 | +23.1 / -9.0 free (r9) | +48.2 [+4,+97] | +45.2 | +53.7 | +42.8 (n28) | 82% | 11 | 40.6 | 0.05u | SHADOW/lottery |
| PP 4F T.57 RK3 x3 | +4.9 (r9) | +4.9 | +1.0 | +15.4 | +53.2 (n20) | 63% | 7 | 26.0 | 0.05u | REJECT-shadow |
| Sleeper native 6F T.56 RK5 x2 (FLAT) | n/a (36 d) | +48.1 @1.0 / +33.3 @0.9 | n/a | +33 (one season) | n/a | 75% | 8 | 19.4 | <=0.1u | SHADOW (placebo -34) |
| Fliff derived 6F T.52 RK3 x2 (FLAT) | n/a (48 d) | +31.6 @1.0 / +18.5 @0.9 | n/a | +18.5 | n/a | 71% | 10 | 20.4 | <=0.1u | SHADOW (placebo -3) |
| Sleeper derived 5F T.54 RK3 x2 (SM) | n/a (49 d) | +54.8 @1.0 / +39.3 @0.9 | n/a | +39 | n/a | 69% | 9 | 14.4 | <=0.05u | SHADOW only if Sleeper pays leg multipliers |
| Fliff native 6F T.58 RK5 x4; Fliff derived SM 5F/6F | | positive but placebo equal/higher | | | | 84% | 8-15 | 27-31 | 0 | REJECT |
| Sleeper FLAT derived, Sleeper native 3-5F, any Betr | | -20..-50 | | | | | | | 0 | REJECT |
(n/c = not computed in round 10; the last two PP hold-out numbers are from round 9.)

### 6. Limits and next 5
(1) UD H1 uses simulated flags (scale-1 worlds) before 2026-10-20; UD depth halves from 154 days: by-depth group stats have 6-25 days, hence no per-depth rule. (2) UD ROI CIs are +-9 around +4..+5: nothing UD is distinguishable from 0; the useful, significant things are structure (3F/5F/6F lose, Overs lose) and variance (disjoint). (3) Sleeper/Fliff: 36-59 days, one season, payouts unconfirmed. (4) PP edge concentration: a handful of legs per day carry +26%. (5) No UD hold-out computed for 12-10..12-21.
Next 5: (a) hold-out (12-10..12-21) for UD 2S x6/x8 disjoint and 4F2+2S3, scored forward; (b) PP: re-test "PP5F with disjoint slips but a wider pool (T.54 RK6)" to see if edge survives without leg reuse, and a leg-concentration cap (max shared player count per day vs ROI); (c) build UD live book as 2S disjoint (share 0) with xg, depth cap min(6, 0.9 x capacity); (d) confirm Sleeper/Fliff payouts in-app via the same pp_quote-style quote capture used for PP (gate for section 3); (e) bootstrap CI on daily-SD ratio disjoint vs base to put an interval on the DD cut.
