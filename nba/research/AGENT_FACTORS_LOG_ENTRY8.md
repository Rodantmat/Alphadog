# AGENT FACTORS LOG - ENTRY 8 (round 8: where the factors are applied, and what is measured)

Engine: nba/research_factors8.py (commit 29ec78c1, committed BEFORE any round-8 result). Tables: nba_research.x_factors_rules_r8, x_factors_flags_r8, x_factors_out (tags f8*). Live builder v3.7 and other workflows untouched.

## PRE-REGISTRATION (written before results)
Context: round 7 = 32 slip rules all KILL; leg-level survivors TI3 (Under, b2b + >=4 games/7d, +3.56pt) and OD3 (Over vs softest-5 defence, +1.38pt) are absorbed by hre*mm inside qualified pools. Round 8 moves the factor to the pool ENTRY BOUNDARY and to other populations, and changes the metric to admission/incremental profit and slips/day.

### Design (fixed)
- Same engine as rounds 2-7 (monthly WF qualification, ev=hre*mm, top-15 universe, UD placeable-only, test window 2026-01..12 = 25/26 Jan-Jun + 26/27 Oct-Dec, both-season rule). Baseline must reproduce (REPRO8 line prints equality with engine baseline).
- Structures: UD4x3 T.545 RK4 (primary), UD2x3, UD4x3RL55, UD2x3RL55; PP5x6 T.54/.55/.56 (primary T.55).
- ADMISSION variants (flag-only admission, ev unchanged, so only the pool changes): ext k = base pool + flagged legs at positions qb+1..qb+k of qualified buckets, k in {1,2,3,5}; lowT d = flagged legs of any (bucket, position) that would qualify at T-d, d in {.01,.02,.03} (the "just below threshold T" legs). 7 variants x structures x flags. ns = structure default and ns=10 (slips/day effect; owner wants 6-30/day); POOLSIZE8 table = ALL-leg extension at ns default/10/30 (no factor), to separate pool-size from factor.
- Placebo = 15 random flag sets, same per-side prevalence in the eligible population, same admission variant. Metric = incremental profit (units) of variant minus baseline, in ROI-points per baseline slip, paired day-bootstrap 90% CI (B=1000); real-minus-placebo-mean day-bootstrap CI.
- Cell PASS: inc>0 in 25/26 AND 26/27, CI low>0, beat>=90% placebos, real-minus-placebo CI low>0, >=100 admitted flagged legs, ROI positive both seasons and ROI >= base ROI - 2.0. Flag verdict PASS: primary structure cell passes AND >=3/4 UD (>=2/3 PP) structures inc>0 both seasons for the same variant. SHADOW: primary inc>0 both seasons, >=nreq structures, mean beat>=80%, >=100 admitted. Else KILL. Multiplicity: 7 variants x ns2 x structures cells per flag; PASS cells reported vs chance (~10%).
- Leg-level screen (MODE=screen): 24 NEW hypotheses (below) + TI3/OD3 references. Residual = won - hre vs stratified control (side, family, rank band, season, line type), day-bootstrap, one-sided p toward the hypothesised sign (all hypotheses = flagged legs OUTPERFORM hre), BH-FDR q=.10 over the 24 new hypotheses only. LEG-PASS: BH-adj <=.10 AND residual>0 in both seasons AND >=100 flagged legs per season. Reported also by zone (pool / edge = positions qb+1..qb+5 / far / unqualified), rank band (hre rank 1-3, 4-8, 9-15), prop group (main vs new props q1/h1/fantasy/double_double/personal_fouls). Pairs also report A-only / B-only residual (synergy check).
- Slip-level boundary tests run for LEG-PASS rules plus TI3 and OD3.
- Limits known up front: Sleeper/Fliff legs exist only 2026-10-20..12-16 (26/27 only), new props (q1/h1/fantasy_score/personal_fouls) exist only in 26/27 => these can only be leg-level, cannot satisfy the both-season rule, never slip-level PASS. Betr has no legs_graded rows.
- As-of check for crew: nba_ref.referee_assignments (pre-game capture, ~6.5h before 23:00 UTC) matches final nba_stats.game_officials crew in 428/434 games (98.6%), so crew features are available at P3. Crew bins (f4.ref_features) = per-referee shrunk prior-games deviation vs trailing league mean (trend removed), terciles of expanding history.

### 24 new hypotheses (all: flagged legs outperform hre)
Referee: CR1 Over pts-family high-FTA crew | CR2 Under pts-family low-FTA | CR3 Over reb/PRA/PR/RA high-pace crew | CR4 Under same low-pace | CR5 Over pts-family crew historically over total | CR6 Under pts-family crew under total | CR7 Over personal_fouls high-PF crew (26/27 only).
Tired (calendar-window): TC1 Under >=150 min in prior 7d | TC2 Under >=70 min in prior 3d | TC3 Over <=100 min in prior 7d & L10>=26 | TC4 Under travelled east (tz<=-1, team-timezone map f2.TZ) on <=2d rest | TC5 Over >=4d rest & L10>=26.
Pairs (max 12): P1 Over softest-5 D x opp b2b | P2 Over soft D x minutes up | P3 Over soft D x usage-out lift>=.30sd | P4 Over minutes up x usage-out | P5 Under b2b x toughest-5 D | P6 Under b2b x minutes down | P7 Under >=4g/7d x toughest-5 D | P8 Under b2b x heavy L10>=30 | P9 Over usage-out x total>=232 | P10 Over soft D x total>=232 | P11 Under pts-family b2b x low-FTA crew | P12 Under toughest-5 D x minutes down.

---------------------------------------------------------------------------------------------------------------------------------------
# RESULTS (2026-12-22/23; run tags f8scr_ud, f8scr_pp, f8scr_sl, f8scr_fl, f8b_ud_<rule>, f8b_pp_<rule>; nba_research.x_factors_out; shadow flags x_factors_flags_r8; verdict rows x_factors_rules_r8)
Baselines reproduced exactly (REPRO8: UD4x3 +11.5, 25/26 +3.8, 26/27 +42.8, 2.7 slips/active day). 24 new hypotheses + TI3/OD3 references; 12 pairs, FDR over 24 (UD 23 testable: CR7 personal_fouls has no UD legs).

## Verdict (short)
- Task 1 (apply where hre is weaker / at the boundary): leg-level effects are real but live almost entirely OUTSIDE the qualified pool (zone split: TI3 UD pool -0.9pt, edge +5.5, unqualified +3.8; TC2 PP pool +1.4, unq +8.4; P5 UD pool +6.1, edge +13.7, far +10.2). Admission at the boundary gives small, mostly non-significant slip gains. 7 variants x 2 ns x 4 UD structures per rule: PASS cells 11 of 336 UD cells (3.3%, below the ~10% chance level), 0 of 252 PP cells. Rule-level: UD P5 meets the pre-registered PASS (ext5 ns10 +3.4 [+0.4,+6.4]; lowT.03 ns10 +3.5 [+0.5,+6.6]) but only at ns=10, fails replication (26/27 UD leg +0.04pt; Fliff -7.75; Sleeper -5.2) and PASS cells are below chance overall -> SHADOW, not adopt. UD TI3 / OD3 / TC2: SHADOW (inc +5.4 / +2.1 / +3.6 on UD4x3 ns10, CIs touch 0 or rmp CI spans 0). PP: all KILL (best +4.3 TI3 lowT.03 ns10, CI [-3.9,+12.6]).
- Task 2 (pool size): extending the pool with ALL legs (no factor) is as good as any factor lift. See POOLSIZE8. At 8-10 slips/day UD2x3RL55 (+8.8, 7.6/14.1) and UD4x3RL55 ext2 (+14.0, 13.2/18.1) stay positive both seasons; at ns=30 (12-26 slips/day) ROI collapses to -3..+4 everywhere (pool exhausted). Factor admission adds <=+5 profit points on top of the all-leg extension and never beats it with significance.
- Task 3 (interactions, FDR q.10): UD pass P5, P8; PP pass P1 (watch P10). P5/P8/P1 show true synergy (pair +4.1/+2.9/+4.2pt vs components -0.3..+1.2pt) but none replicate across apps/seasons (P5 26/27 UD +0.04; P8 26/27 +1.5 CI spans 0; P1 not on Sleeper/Fliff). Slip level: P5 only SHADOW, P8 KILL (5 of 56 cells pass but primary never both seasons), P1 KILL.
- Task 4 (referee crew): crew assignments are valid as-of (pre-game capture matches final crew 428/434). Crew bins: FTA/pace effects KILL on both apps. Only CR5 (Over pts-family, crew historically over the total, r_res high) passes FDR on UD (+1.82pt [+0.67,+3.11], 25/26 +2.14, 26/27 +0.65 CI spans 0); PP +1.20 not significant; slip-level KILL. CR3 (high-pace crew, Over reb) is actually NEGATIVE (-0.83 UD, -1.70 PP). CR6 negative. CR7 (personal_fouls) only 26/27 PP (n=165), p=.12.
- Task 5 (tiredness, calendar-window minutes): TC2 (Under, >=70 min in prior 3 calendar days; ~3% of legs) is the strongest new leg-level effect: UD +4.48 [+1.75,+7.26] (25/26 +4.95, 26/27 +2.50), PP +6.77 [+3.22,+10.51] (+3.46 / +13.20), Sleeper +7.35 [+0.69,+13.67], Fliff +5.70 [-1.32,+11.98] (26/27 only), placebo pctile 99-100. TC3 (Over, fresh) PP +1.27 [+0.49,+2.11] both seasons; UD not significant after FDR (BH-adj .13, KILL). TC1 (150 min/7d) too rare in 26/27 (n=8-12); TC4 (travel east on short rest, team-timezone map f2.TZ) and TC5 (rested Over) KILL (no effect). Slip level: UD TC2 SHADOW (lowT.03 ns10 +3.6 [-0.5,+8.0]); PP TC2/TC3 KILL.
- Derived Sleeper/Fliff (26/27 only, cannot satisfy both-season rule, no slip-level): TI3 +4.97 / +5.86 (Fliff CI [+2.1,+9.0]), TC2 +7.35 / +5.70, OD3 +1.71 / +1.14: same sign as UD/PP; P5/P1/P10 do not replicate. New props (q1/h1/fantasy/dd/pf): TI3 +10.7pt [+6.6,+14.0] (n=214), TC2 PP +13.4 [+4.6,+22.3] (n=161) on those props (26/27 only) -> descriptive, best raw lead but n small and hre weak there.
- Nothing is promoted. No live change. Flags in x_factors_flags_r8 for forward tracking (statuses as listed).

## Per factor / where applied (primary structure UD4x3 / PP5x6T55; inc = incremental profit in ROI-points per baseline slip, paired day-bootstrap 90% CI; variant shown = best by inc)
| app | factor | where | N flagged legs in universe (25/26 / 26/27) leg dRes | variant, ns | inc [CI] | 25/26 | 26/27 | beat placebos | real-minus-plc CI | slips/day (active) | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | TI3 | boundary | 3584/960 +3.56 | ext5, ns10 | +5.4 [+0.5,+10.6] | +4.6 | +0.8 | 93% | [-1.5,+9.0] | 8.0 -> 8.0 | SHADOW |
| UD | OD3 | boundary | 8638/2362 +1.38 | lowT.03, ns10 | +2.1 [-1.6,+6.0] | +1.2 | +0.9 | 100% | [-0.1,+6.5] | ~8 (slips added <=2%) | SHADOW |
| UD | TC2 | boundary | 1505/359 +4.48 | lowT.03, ns10 | +3.6 [-0.5,+8.0] | +2.6 | +0.9 | 93% | [-0.1,+8.1] | ~8 (slips added <=2%) | SHADOW |
| UD | P5 (b2b x toughest-5 D) | boundary | 1316/304 +4.11 | ext5 / lowT.03, ns10 | +3.4 [+0.4,+6.4] / +3.5 [+0.5,+6.6] | +2.2 / +2.8 | +1.2 / +0.7 | 93% | [+0.2,+6.0] / [+0.9,+7.0] | 8.01 -> 8.02 | PASS-by-rule, downgraded SHADOW (below-chance PASS count, no replication) |
| UD | P8 (b2b x heavy) | boundary | 3178/914 +2.88 | lowT.01, ns3 | +0.8 [-3.7,+5.7] | +0.4 | +0.4 | 87% | [-0.9,+7.5] | 2.7 -> 2.7 | KILL |
| UD | CR5 (crew over-total) | boundary | 5676/1505 +1.82 | lowT.03, ns10 | +2.4 [-1.3,+6.3] | +1.1 | +1.3 | 93% | [-0.2,+6.0] | ~8 (slips added <=2%) | KILL |
| PP | TI3 | boundary | 1854/636 | lowT.03, ns10 | +4.3 [-3.9,+12.6] | +3.7 | +0.6 | 100% | [-0.3,+14.1] | n/a | KILL |
| PP | OD3 | boundary | 4502/1358 | ext5, ns6 | -0.1 [-2.0,+2.8] | -0.3 | +0.3 | 80% | [-1.0,+3.2] | | KILL |
| PP | TC2 | boundary | 744/383 +6.77 | ext1, ns6 | +0.5 [-1.5,+3.0] | +1.1 | -0.6 | 80% | [-0.8,+4.0] | | KILL |
| PP | TC3 | boundary | 10217/6843 +1.27 | ext3, ns6 | -0.4 [-2.5,+2.2] | -0.8 | +0.4 | 87% | [-1.2,+2.7] | | KILL |
| PP | P1 | boundary | 817/226 +4.22 | lowT.02, ns10 | +1.0 [-1.3,+4.3] | +1.2 | -0.2 | 93% | [-0.6,+4.7] | | KILL |
| PP | P10 | boundary | 2690/636 +2.22 | lowT.02, ns6 | +1.8 [-0.9,+5.0] | +1.9 | -0.1 | 80% | [-0.2,+4.9] | | KILL |
Full lists: grep VARIANT8 / CELL8 / POOLSIZE8 / LEGSCR8 / LEGZONE8 / LEGBAND8 / SYNERGY8 in x_factors_out for the tags above. Admitted legs at the boundary for the surviving flags do hit well above hre (P5: 88+27 admitted UD4x3 legs hit 69% / 67% vs hre 54% / 61%), but the counts are 40-200 per flag and the placebo-admitted legs also reshuffle ROI by +-3 points, so slip-level gain is within noise except P5.

## POOLSIZE8 (UD, all legs admitted at qb+k, no factor; ROI; 25/26 / 26/27; slips per active day)
| structure | ns | base | ext1 | ext2 | ext3 | ext5 |
|---|---|---|---|---|---|---|
| UD4x3 | 3 | +11.5 (3.8/42.8) 2.7/d | +11.7 (2.9/36.2) 2.8 | +10.1 (-2.0/41.1) 2.9 | +12.6 (0.9/40.6) 2.9 | +12.3 (1.3/38.1) 2.9 |
| UD4x3 | 10 | +3.2 (1.9/15.3) 8.0/d | +12.1 (11.5/15.0) 8.2 | +8.0 (7.7/9.2) 8.5 | +6.6 (5.8/9.2) 8.9 | +0.8 (-2.2/10.3) 8.9 |
| UD4x3 | 30 | -0.2 (-1.3/15.3) 11.7/d | +2.2 (0.5/19.2) 14.3 | +2.0 (1.2/9.7) 16.8 | -0.4 (-1.4/7.0) 18.9 | -2.7 (-4.0/6.3) 20.8 |
| UD2x3 | 10 | +4.5 (2.3/9.9) 9.4/d | +5.6 (4.0/9.1) 9.6 | +7.8 (3.3/17.4) 9.7 | +7.7 (2.8/18.4) 9.8 | +6.8 (3.7/13.2) 9.8 |
| UD2x3 | 30 | -0.1 (0.2/-1.9) 24.1/d | +1.3 (2.0/-1.3) 25.1 | +3.8 (2.0/10.0) 25.8 | +0.3 (-1.5/5.9) 26.1 | +0.4 (-1.9/7.2) 26.6 |
| UD4x3RL55 | 10 | +2.6 (3.5/-8.2) 7.6/d | +8.3 (7.4/14.4) 8.0 | +14.0 (13.2/18.1) 8.4 | +13.3 (14.4/8.5) 8.5 | +15.2 (13.9/20.4) 8.6 |
| UD2x3RL55 | 10 | +8.8 (7.6/14.1) 8.5/d | +11.6 (8.0/22.9) 8.8 | +7.5 (3.8/17.5) 9.1 | +8.0 (3.6/18.8) 9.3 | +7.7 (4.3/15.9) 9.5 |
| UD2x3RL55 | 30 | +1.1 (0.1/10.6) 18.9/d | +0.7 (-1.1/13.9) 21.6 | +1.3 (-0.6/12.6) 22.8 | +2.2 (0.3/11.9) 23.6 | +4.4 (3.1/10.3) 24.5 |
Reading: a pool-size extension at 8-10 slips/day is positive in both seasons on several structures (UD4x3RL55 ext1-ext5 ns10 +8 to +15 both seasons; UD2x3RL55 +8 to +12; UD4x3 ext1 +12.1 both seasons), but ROI is not monotone in k (noise +-5) and ns=30 (12-26 slips/day) degrades to ~0. This is a pool-size effect, not a factor effect. DD at ns10: 55-100u. These all-leg extensions use the same WF qualification, so they are honest, but each is one draw from a noisy family; treat as candidate for the structure agent, not as a factor result.

## Data caveats
Sleeper/Fliff legs 2026-10-20..12-16 only; UD/PP q1/h1/fantasy/personal_fouls only in 26/27; Betr has no legs_graded rows. Pre-reg PASS count: UD 11/336 cells, PP 0/252. Hypotheses tested: 24 (FDR) + 2 known x 7 variants x 2 ns x structures.

## Handoff, next ideas
1. Forward-track x_factors_flags_r8 (UD: TI3, OD3, TC2, P5; PP: TC2, TC3, P1) 60 placeable days; kill if 26/27 residual not >0.
2. New-props leg-level lead (TI3 +10.7pt, TC2 +13.4pt on q1/h1/fantasy/dd/pf): needs 60+ more days before any slip test (hre weak there).
3. Hand POOLSIZE8 result to the structure/composition agents (UD4x3RL55 / UD2x3RL55 ext at 8-10 slips/day).
4. Add exploratory 'any bucket' admission (flagged legs at rank<=RK in UNQUALIFIED buckets): leg effects concentrate in the unq zone and lowT only reaches buckets within .03 of T.
5. Capture pre-game crew assignments + minutes-by-calendar-window into a persistent as-of table for P3.
