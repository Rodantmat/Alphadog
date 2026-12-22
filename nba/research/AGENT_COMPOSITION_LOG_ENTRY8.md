
## 2026-12-22 - entry 8: composition round 8 (PP5 robustness, pair composition, Sleeper/Fliff payout scale, portfolio frontier)
Engine: nba/research_composition8.py (r7 infrastructure copied unchanged + modes pp1 | pp2 | pp3 | pr2 | sl3 | pf4; prints R8| lines). Runs (nba-research-run.yml): pp1 51190048017, pp2 51190053558, pp3 51191889066, pr2 51190059565 / 51191038628, sl3 51190065664 (SM payout) / 51191026566 (FLAT=1), pf4 51190071659 / 51191032502 (FLAT=1 NW=3).
PRE-REGISTRATION (written before the runs): walk-forward as r4-r7 (buckets re-qualified monthly on data before the month, ev key, n>=60 v>=T, 2026-27 veto, test 2026-01-01..12-16, void 3.5%/leg, 1u/slip, playoffs excluded: no game log after 04-12 so no team key, plus explicit 04-13..09-30 skip); PP = regular line type only (goblin/demon excluded); UD = builder universe C (qualify on all legs, rank among placeable legs, world scale 1 x 3 worlds); H1 = 2026-01..06 (25/26 season test half), H2 = 2026-10-20..12-16; 20 random-order placebos; paired day-bootstrap CIs (2000); positive in H1 AND H2 required; no cell chosen after seeing its result except where the text says "selected".
CAVEATS: (1) PP payout tables are the engine's (PPF 3F 3/1, 4F 6/1.5, 5F 10/2/0.4, 6F 25/2/0.4; PPP 2..6 = 3/6/10/20/37.5) and are UNCONFIRMED in-app; PPP[3]=6.0 was not verified against the PP help centre (only affects PP3P). (2) Every PP grid result is in-sample selection over 1120 cells; use the plateau/OLD-prop numbers, not the best cell. (3) Sleeper/Fliff payouts are unconfirmed and have 54 days of data and no 25/26 season, so "positive in both seasons" cannot be tested for them.

### 1. PP5 robustness: why 25/26 +2 vs 26/27 +46 (pp1, pp2, pp3)
Grid (PP regular only, 7 T x 4 RK x 6 sizes/structures x ns 2..6 = 1120 cells; spd>=1.8 cells only): cells positive in BOTH halves / cells: PP3F 0/137, PP3P 48/137, PP4F 28/120, PP4P 2/120, PP5F 30/105 (mean ROI +8.0, H1 +3.3, H2 +19.6), PP5P 24/105 (+9.5, +2.5, +26.6), PP6F 25/93 (+10.3, +0.6, +37.8), PP6P 14/93 (+10.0, -3.7, +50.4). H2 is positive in almost every PP cell (PP5F 108/140 cells, PP6F 102/140): 26/27 is an unusually good regime for PP unders, H1 is near break-even.
PP5F x3 T x RK matrix, ROI (H1/H2):
| T | RK3 | RK4 | RK5 | RK6 |
|---|---|---|---|---|
| .52 | +5 (-4/+24) | +9 (+1/+26) | +9 (-5/+37) | +7 (-9/+38) |
| .53 | +8 (-1/+27) | +6 (0/+18) | +4 (-6/+25) | +9 (-4/+35) |
| .54 | +19 (+15/+27) | +16 (+2/+46) | +15 (-2/+50) | +10 (-5/+39) |
| .55 | +10 (-2/+35) | +26 (+21/+40) | +28 (+22/+41) | +17 (+11/+30) |
| .56 | -2 (0/-8) | +11 (+14/+2) | +7 (+21/-24) | +6 (+11/-5) |
| .57 | +1 (+9/-20) | +19 (+16/+31) | +15 (+19/+3) | +1 (+19/-23) |
| .58 | +23 (+13/+49) | +34 (+21/+74) | +31 (+21/+59) | +7 (+21/-2) |
(.58 has 31-36 slip days: ignore.) Plateau = T .54-.55 (both-halves positive in 6 of 8 cells), NOT monotone: T.56/.57 lose in H2, T.52/.53 lose in H1. PP5P x3 (Power 5 at 20x) has the same ridge (T.54 RK3 +40 (+38/+44), T.55 RK4 +43 (+39/+53), T.55 RK5 +53 (+45/+69)) and is far more volatile.
WHY the split (T.54 RK4 and T.55 RK5, x3):
| item | T.54 RK4 H1 | T.54 RK4 H2 | T.55 RK5 H1 | T.55 RK5 H2 |
|---|---|---|---|---|
| days with slips / pool days | 94/94 | 45/54 | 94/94 | 47/54 |
| slips (spd) | 280 (2.98) | 134 (2.98) | 277 | 136 |
| mean hre of legs | .523 | .526 | .523 | .526 |
| realised leg win | .541 (gap +1.8, SE 1.3) | .579 (+5.3, SE 1.9) | .551 (+2.8) | .574 (+4.8) |
| 5/5 hits obs vs hre-model | 15 vs 11.0 | 13 vs 5.4 | 21 vs 10.8 | 12 vs 5.5 |
| analytic ROI at realised p (no void) | -0.7 | +26.2 | +5.6 | +21.9 |
| realised ROI (no void) | +3.3 | +50.1 | +24.9 | +44.7 |
| share over / under | 2% / 98% | 9% / 91% | 0% / 100% | 10% / 90% |
| top prop families (share of legs) | pts 35, def 26, reb 16 | def 35, oth 16, three 15, pts 13 | pts 31, def 27, reb 19 | def 34, pts 25, oth 19 |
Findings: (a) PP5 Flex breaks even at leg win p = .543; the hre model says .523-.526 (ROI -10..-12%), so ALL of the edge is the realised win rate of the qualified buckets above hre: +1.8..+2.8 pts in H1, +4.8..+5.3 in H2. (b) H2 adds a convexity/luck term: at the realised p the model gives +22..+26, observed +45..+50 (13 five-of-five slips vs 5.4 expected by hre and about 8.7 at realised p; 5/5 slips are 130 of 201 gross units). (c) Composition: the H1 pool is points/rebounds/steals/pts_reb/stocks/turnovers; in H2 the board has new props that did not exist in 25/26 (fantasy_score 4.3k legs, fta, fga, fgm, two_pointers_*, oreb 1.9k, dreb, dunks, personal_fouls) and pool legs include oreb (22 legs, win .91), stocks (.67), fantasy_score, steals (.58-.60). Restricting the pool to props listed >=40 days before 2026-07-01 (pp3): PP5F T.54 RK4 +4.5 (H1 +2.0, H2 +9.9); PP5F T.55 RK5 +21.2 [-2,+45] (H1 +22.0, H2 +19.1); PP5P T.55 RK5 +39.3 [-6,+92] (+45.2, +24.6); PP6F T.55 RK5 +19.8 (+3.7, +71.3); PP4F T.54 RK4 -0.3. So T.54 RK4's 26/27 +46 is mostly new-prop wins; T.55 RK5 survives with comparable (old) props at about half the headline and an H1/H2 split of +22/+19. (d) Day dependence: H2 T.54 RK4 ROI +46 -> +28.0 without the best day, +12.7 without the top 3, -1.5 without the top 5 of 45 days; T.55 RK5 +41.1 -> +29.9 / +10.8 / -3.2; leave-one-week-out stays +22..+58 (H2) and -5..+6 / +11..+28 (H1); months H2 (T.54 RK4): Oct -30 (33 slips), Nov +37 (80), Dec 1-16 +201 (21): the result leans on November-December. (e) Game/player exposure is not the cause: 4.2-4.3 games per slip, 0.74-0.84 same-game pairs per slip, 200-270 distinct players, top-3 players 6-9% of legs. Rank depth: 52% of legs are rank 1, mean hre equal across ranks; RK matters only through the qualification cut (RK3 T.54 +19 (+15/+27) is actually the cleanest H1/H2 Flex cell, 2.95 spd).
Placebos (20 random-order draws from the same qualified pool, H1/H2): T.54 RK4 mean -8.4 sd 10.8 / +9.4 sd 14.1 (obs +2.0 rank 5/20, +46.0 rank 0/20); T.55 RK5 mean -0.6 sd 7.9 / -15.8 sd 15.5 (obs +22.0 and +41.1, both rank 0/20); T.54 RK3 -6.1 / +16.5 (obs +14.8 rank 0/20; +27.1 rank 7/20). Model-simulated outcomes (Bernoulli(hre), 400 draws): P(sim >= obs) H1/H2 = .115/.000 (T.54 RK4), .000/.003 (T.55 RK5), .007/.010 (T.54 RK3): the realised results are not explained by hre-calibrated luck, so the qualified buckets carry a real win-rate edge over the hre estimate (+2..+5 pts); the size of the H2 edge is partly the new-prop effect.
VERDICT 1: PP5 is the only >+10% family and it is real in the sense of a bucket win-rate edge over hre, but the +46 is a 26/27 new-prop plus Nov-Dec effect. Plan on T.55 RK4-5 Flex 5 at +15..+22% (CI roughly -2..+45) with 74% losing days, run 11, 1u-DD 22; T.54 RK4 is not an adoptable cell on its own (H1 +2). Power-5 (20x) on the same buckets: +39 (old props), CI -6..+92, lose 84%, run 11, DD 51u per 1u: shadow only.

### 2. Leg-pair composition (pr2; PP5F T.54 RK4 and T.55 RK5, UD4F T.545 RK3, UD2S x6 T.545 RK5 RL; UD = 3 worlds)
Realised pairwise residual correlation (won - hre, and won - pool mean, over every different-player pair of the qualified pool on a day; day-block bootstrap 90%): PP5F T.54 RK4 all pairs 63.7k: -0.001 [-0.008,+0.006] (vs pool mean -0.004); same-game opp team (5.4k) +0.001; same-game same team (5.2k) -0.017 [-0.042,+0.011]; cross-game (53k) +0.000; over/under pairs -0.006, under/under +0.002, over/over -0.027 (n 1.6k, CI spans 0); same family -0.009 (vs pool mean -0.015 [-0.028,-0.002], the only mild negative), same prop -0.005. T.55 RK5: all -0.004 (pool mean -0.007 [-0.013,0.000]), same family -0.016, O/U -0.022 [-0.039,-0.007]. UD4F: all -0.001, same-game same-team +0.011 [-0.006,+0.033], every type within +-0.012; UD2S x6: all -0.002, no type outside +-0.01. Half-by-half the signs flip (H1 -0.006, H2 +0.007), so the pair outcomes are independent to within +-0.02: the independence in the payout maths is fine and nothing is gained by treating pair types differently (a slightly negative same-family correlation would favour mixing families, +0.01 in EV at most).
Slip-level tests (greedy builder with the rule as hard cap or soft preference; paired dU/day vs the same builder without the rule; base ROI in brackets):
| set | xg_hard (1 leg per game) | sg_pref | xg_pref | team2_hard | sidesame | sidebal | famdiv | famsame | propdiv |
|---|---|---|---|---|---|---|---|---|---|
| PP5F T.54 RK4 (+16.2) | -0.40 [-0.76,-0.05] | -0.31 [-0.61,-0.02] | -0.40 [-0.77,-0.06] | -0.21 [-0.57,+0.14] | -0.28 [-0.51,-0.09] | -0.38 [-0.83,+0.08] | -0.33 [-0.78,+0.14] | -0.41 [-0.82,0.00] | -0.29 [-0.68,+0.11] |
| PP5F T.55 RK5 (+28.3) | -0.39 [-0.77,-0.01] | -0.32 [-0.60,-0.07] | -0.44 [-0.81,-0.10] | -0.47 [-0.89,-0.07] | -0.07 [-0.20,+0.07] | -0.86 [-1.30,-0.43] | -0.69 [-1.18,-0.21] | -0.23 [-0.65,+0.20] | -0.15 [-0.60,+0.29] |
| PP4F T.54 RK4 (+6.0) | -0.03 | +0.01 | -0.03 | -0.26 [-0.46,-0.07] | -0.13 [-0.24,-0.02] | -0.32 [-0.66,-0.01] | -0.08 | -0.27 | -0.25 |
| PP6F T.54 RK4 (+12.9) | -0.28 | -0.10 | -0.10 | +0.28 [-0.51,+1.07] | -0.35 [-0.73,-0.02] | -0.52 | +0.71 [-0.28,+1.66] | -0.43 | +0.06 |
| UD4F x3 T.545 RK3 (+3.2) | -0.03 | -0.05 | -0.03 | -0.04 | -0.01 | -0.18 | +0.10 [-0.09,+0.29] | -0.12 | +0.11 [-0.07,+0.29] |
| UD2S x6 T.545 RK5 RL (+6.9) | +0.03 | -0.15 | +0.01 | +0.03 | +0.01 | -0.85 [-1.34,-0.36] | 0.00 | -0.19 | -0.05 |
(all CIs given only where they matter; PP3F x3 shows the same picture: nothing above +0.09 and CIs span 0.) VERDICT 2: no pair-type rule improves slip ROI. Forcing a balanced over/under mix is clearly harmful (qualified pools are 90-100% unders, so balancing pulls in weak overs: -0.86 u/day for UD2S, -0.86 for PP5F T.55); one-leg-per-game, same-team-allowed, prefer-same-game, prefer-same-side all cost 0.1-0.5 u/day on PP5 (rank order is already the best order). The only positive hint (family diversity: UD4F +0.10, PP6F +0.71, propdiv UD4F +0.11) reverses sign on PP5F T.55 (-0.69) and has CI spanning 0: no change to the builder; keep the existing team cap 1 and share rules.

### 3. Sleeper / Fliff derived sets, payout scale 0.7x..1.1x of the PP table (sl3; only 54 days, 2026-10-20..12-16, one season)
Data fact (important): Sleeper and Fliff legs carry per-leg multipliers (mult 1.0-4.9) that depend on hre (a ladder of lines per player), unlike PP regular. A flat PP-table proxy on ladder legs with hre .8-.9 is meaningless (first run showed +212% on SL 5F, +141% on FL 5F: artefact). Two payout models were therefore run: SM = PP table x product of leg multipliers (UD style), and FLAT = only near-even legs (mm in [.93,1.07]) with the flat PP-table proxy (the conservative one). Qualification: native (own history from 10-20, walk-forward monthly, so the first test month is November) and derived (buckets qualified on PP regular history, legs ranked among the target app's own legs).
Mean ROI over the grid (T .52/.54/.56/.58 x RK 3-6 x ns 2/3/4/6) by payout scale, FLAT proxy / breakeven scale:
| app, method, structure | 0.7 | 0.8 | 0.9 | 1.0 | 1.1 | breakeven |
|---|---|---|---|---|---|---|
| Sleeper native 5F | -47.1 | -39.5 | -32.0 | -24.4 | -16.9 | 1.35 |
| Sleeper derived 5F | -49.4 | -42.2 | -35.0 | -27.7 | -20.5 | 1.42 |
| Sleeper derived 3F / 4F / 6F @1.0 | | | | -15.1 / -24.7 / -40.1 | | 1.18 / 1.34 / 2.40 |
| Fliff native 3F | -37.5 | -28.7 | -19.8 | -10.9 | -2.1 | 1.13 |
| Fliff native 4F | -25.5 | -14.9 | -4.3 | +6.4 | +17.0 | 0.95 |
| Fliff native 5F | -20.7 | -9.4 | +1.9 | +13.2 | +24.6 | 0.89 |
| Fliff native 6F | -8.9 | +4.1 | +17.1 | +30.1 | +43.1 | 0.80 |
| Fliff native 3P / 4P | -28.5 / -17.2 | -18.3 / -5.4 | -8.2 / +6.5 | +2.0 / +18.3 | +12.2 / +30.1 | 0.99 / 0.86 |
| Fliff derived 5F | -29.5 | -19.4 | -9.3 | +0.7 | +10.8 | 1.00 |
| Fliff derived 6F | -10.0 | +2.8 | +15.7 | +28.5 | +41.4 | 0.84 |
SM payout (leg multipliers kept): Sleeper derived 4F/5F/6F +4.1 / +10.8 / +8.6 at 1.0 (breakeven .97/.92/.99), Sleeper native 5F -0.8 (1.01), Fliff derived 5F +53.9 (.70), 6F +93.1 (.69), Fliff native 5F -6.2 (1.14). Fraction of cells with ROI>0: FLAT Sleeper 0-5 of 192-288 at any scale <=1.0, Fliff native 135 of 192 at 1.0 / 79 at 0.9 / 32 at 0.8; SM Sleeper derived 167 of 288 at 1.0, 81 at 0.9.
Best cells are 1-2 slips/day on 20-34 days and are carried by one or two 6/6 hits (e.g. FLAT Fliff native 6F T.56 RK6 x2 +99.6 with 34 days, lose 74%): not usable. VERDICT 3: Sleeper has no composition rule that survives the payout uncertainty (negative everywhere under the flat proxy, positive only if the leg multipliers are also paid); Fliff 4F-6F and 4P on near-even legs are positive at 1.0x with breakeven scales .80-.95 (so a 10-20% payout haircut kills 4F/5F, 6F survives to 0.8) but this is 54 days with a single season; Fliff 3F negative; shadow only, stake <=0.2u, and a confirmation of the real Fliff/Sleeper payout tables is the gating item. Composition that holds: near-even regular lines (mm .93-1.07), 5-6 picks, rank <=5-6, T .52-.58 all similar; no rule about sides/families can be validated on 54 days.

### 4. Portfolio frontier (pf4: components chosen by plateau, days>=110, spd>=1.8; indep builds per component; PP cell family appears once per combo; stakes 0.2/0.3/0.5u per slip, DD in units = 1u DD x stake)
Component pool (positive both halves AND positive 3x3 neighbourhood mean): PP5P x4 T.55 RK5 +48.1 [+7,+96] (H1 +47.2 / H2 +50.1, lose 78, run 11, DD1u 52.8); PP5P x3 +53.2 [+6,+100]; PP5F x4 T.55 RK5 +27.1 [+6,+48] (+24.7/+31.8, lose 62, run 11, DD 24.8); PP5F x3 T.56 RK4 +10.6; PP3P x3 T.56 RK5 +18.1 [-3,+42]; PP3P x2 T.56 RK3 +14.8; PP6F x4 T.55 RK5 +36.8 [-1,+79] but H1 +3.7 / H2 +109 (lopsided: use only as a small add-on); PP4F x3 T.57 RK3 +5.8; UD4F x3 T.545 RK3 +3.2 [-10,+17] (+2.1/+6.9, lose 66, run 16, DD 38); UD4F x2 +3.3; UD2S x6 T.545 RK5 RL +6.9 [-2,+16] (+6.5/+7.5, lose 54, run 7, DD 39); UD2S x3 +2.6; UD2S x4 T.55 -0.6.
Frontier, best combos (ROI 1u-weighted, CI 90% day bootstrap, H1/H2, lose% / longest run / 1u DD -> DD at 0.2/0.3/0.5u):
| k sets | combo | slips/day | ROI [CI] | H1 / H2 | lose% | run | DD u@.2/.3/.5 |
|---|---|---|---|---|---|---|---|
| 1 | UD2S x6 T.545 RK5 | 5.8 | +6.9 [-2,+16] | +6.5 / +7.5 | 54 | 7 | 7.9 / 11.8 / 19.7 |
| 2 | PP5P x3 T.55 RK5 + PP3P x2 T.56 RK3 | 4.8 | +37.4 [+6,+72] | +32.5 / +47.1 | 61 | 8 | 13.3 / 19.9 / 33.2 |
| 2 | PP5P x4 T.55 RK5 + PP3P x2 T.56 RK3 | 5.7 | +36.6 [+5,+69] | +35.8 / +38.3 | 61 | 8 | 11.2 / 16.8 / 28.0 |
| 2 | PP5P x4 + PP5F x4 (T.55 RK5) | 7.7 | +37.6 [+7,+70] | +36.0 / +41.0 | 78 | 11 | 15.4 / 23.1 / 38.5 |
| 3 | PP5P x4 + PP5F x4 + PP3P x2 | 9.4 | +32.9 [+6,+62] | +31.4 / +35.7 | 70 | 11 | 15.1 / 22.6 / 37.7 |
| 4 | PP5P x4 + PP5F x4 + PP3P x2 + UD4F x2 | 11.1 | +28.1 [+5,+53] | +25.8 / +32.9 | 67 | 11 | 15.0 / 22.6 / 37.6 |
| 5 | PP5P x4 + PP5F x3 T.56 + PP3P x2 + PP6F x2 + UD4F x2 | 11.2 | +25.0 [+2,+51] | +20.9 / +34.0 | 64 | 10 | 22.8 / 34.2 / 57.0 |
| 6 | PP5P x3 + PP5F x3 T.56 + PP3P x2 + PP6F x2 + PP4F x3 + UD4F x2 | 12.0 | +21.8 [-1,+46] | +15.7 / +35.9 | 63 | 11 | 30.8 / 46.3 / 77.1 |
Slips/day 4-12 (best ROI per bucket, PP+UD): 4-5/day +37.4 (above); 5-6 +36.6; 6-7 +44.3 [+8,+82] (PP5P x3 + PP6F x4, H1 +22 / H2 +91, DD 18.5/27.8/46.3 at .2/.3/.5); 7-8 +42.8 [+8,+81] (DD 21.9/32.9/54.9); 8-9 +37.2 [+7,+72]; 9-10 +37.0 [+5,+73] (PP5P x3 + PP5F x4 + PP6F x3, H1 +24.8 / H2 +62.1, DD 18.9/28.3/47.2; the +38.9 combos with PP6P have CI -2..+88 and DD 44-109u); 10-12: every best combo contains PP6P x4 (+38..+40 [-2,+87], DD 47-121u at .2-.5u, 1u DD 224-242): not recommended at this volume. Sleeper/Fliff derived 5F x3 (FLAT proxy, 26/27 only) added to PP5P x4: FL5F +44.4 [+7,+88] total (spd 4.2), SL5F negative: not part of the frontier.
LARGEST SET COUNT POSITIVE IN BOTH SEASONS: 6 sets (k6 above: +21.8, H1 +15.7, H2 +35.9, 12 slips/day) (only 1 PP+UD six-set combination falls inside 4-12 slips/day, 845 of 845 four-set and 154 of 154 five-set combinations are positive in both halves), but this is nearly automatic because every component was chosen positive in both halves; the useful boundary is the CI: k4 (+28.1 [+5,+53], 11.1/day) and k5 (+25.0 [+2,+51], 11.2/day) keep a positive 90% lower bound, k6 does not. UD adds volume only (UD4F/UD2S +3..+7%): every combo above +10% is PP5/PP3 driven.
Out-of-sample check of the selection (pick combos on H1 only, score H2): the 30 best-by-H1 combos have mean H1 +30.5 -> H2 +42.4, all 1,706 combos with 4-12 slips/day have H2>0 (mean +36.6), corr(H1,H2) = +0.22: H2 is positive for every PP combination, so the H2 test does not discriminate among them; it only confirms the regime.
Drawdown/stake guide (1u-DD x stake): keep 0.2u for any combo with PP5P, 0.3u for PP5F/PP3P-only sets; at 0.5u every set above breaches 25-40u of drawdown (run 11 days, 61-82% losing days).

### 5. Candidate table (placeable-only UD; PP regular; 1u/slip; void-adjusted; H1 = 2026-01..06, H2 = 2026-27)
| app | structure | slips/day | ROI [90% CI] | H1 / H2 | losing days | longest run | 1u max DD | verdict |
|---|---|---|---|---|---|---|---|---|
| PP | 5F x3 T.55 RK5 | 2.93 | +28.3 [+5,+54] (old props only +21.2 [-2,+45]) | +22.0 / +41.1 (+22.0 / +19.1) | 74% | 11 | 21.9 | ADOPT-SHADOW (plateau T.54-.55), stake <=0.3u |
| PP | 5F x4 T.55 RK5 | 3.87 | +27.1 [+6,+48] | +24.7 / +31.8 | 62% | 11 | 24.8 | ADOPT-SHADOW (4th slip adds volume, same ROI) |
| PP | 5F x3 T.54 RK3 | 2.95 | +18.8 [-2,+40] | +14.8 / +27.1 | 73% | 10 | 22.4 | shadow (best H1/H2 balance, no old/new split needed) |
| PP | 5F x3 T.54 RK4 | 2.98 | +16.2 [-5,+39] (old props +4.5) | +2.0 / +46.0 | 76% | 10 | 43.6 | REJECT as stand-alone (26/27 = new props + Nov-Dec) |
| PP | 5P x3 T.55 RK5 | 2.93 | +53.2 [+5,+102] (old +39.3) | +45.2 / +69.4 | 82% | 11 | 40.6 | shadow only, 0.2u, Power payout unconfirmed |
| PP | 3P x3 T.56 RK5 | 2.95 | +18.1 [-3,+42] | +17.7 / +18.8 | 59% | 7 | 24.7 | shadow (lowest variance PP set) |
| PP | 6F x4 T.55 RK5 | 3.62 | +36.8 [-1,+79] | +3.7 / +109 | 81% | 20 | 106.8 | reject (lopsided) |
| PP | 3F / 4P any T,RK | ~3 | 3F: -4.6 mean, 0 of 137 cells; 4P: 2 of 120 | | | | | reject |
| UD | 4F x3 T.545 RK3 | 2.63 | +3.2 [-10,+17] | +2.1 / +6.9 | 66% | 16 | 38.0 | shadow 0.2u (no change) |
| UD | 2S x6 T.545 RK5 RL | 5.80 | +6.9 [-2,+16] | +6.5 / +7.5 | 54% | 7 | 39.3 | shadow 0.2u (best UD) |
| UD | any legal Flex / Standard | | none reaches +10% | | | | | reject above this |
| Sleeper | 5F x3 derived (FLAT proxy, 44 d) | 2.9 | -17.2 [-41,+11] | n/a / -17.2 | 77% | 12 | 22.6 | reject (SM payout +10.8 only if leg multipliers paid) |
| Fliff | 5F native FLAT, mean over grid | 2-5 | +13.2 (breakeven scale .89); 6F +30.1 (.80) | n/a (54 d) | | | | shadow <=0.2u, payout unconfirmed |
| Betr | none | | | | | | | none |

### 6. Next steps (ordered)
1. Confirm in-app PP Flex-5 (10/2/0.4) and Power-5 (20x) tables and Fliff/Sleeper per-leg multiplier rules; every PP5 ROI above scales with them.
2. Run the PP5 T.55 RK4-5 Flex slips in shadow with the OLD-prop restriction as a second book (prop whitelist = props listed before 2026-07) and compare the two books for 30 flag days: the difference is the new-prop effect.
3. Track leg win rate of the qualified PP buckets against .543 (Flex-5 breakeven) in a rolling 40-day window; stop if it falls below .53 for 3 consecutive windows.
4. Investigate the new 26/27 props (oreb win .91 n 22, stocks .67, fantasy_score) as their own bucket family once 60+ days exist.
5. Repeat the Sleeper/Fliff derived grid after 25/26-style history exists for them (scraped boards for the 2025-26 season would give a second season).
