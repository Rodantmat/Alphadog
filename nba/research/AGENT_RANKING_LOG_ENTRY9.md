# AGENT_RANKING_LOG - ENTRY 9 (rankings/trailings researcher, round 9)

Date 2026-12-22. Engine `nba/research_rank_r9.py` (on r8 -> r7 -> r6 -> r5 -> r3). Pre-registration (frozen before any R9 number): `nba/research/AGENT_RANKING_LOG_ENTRY9_PREREG.md`. Raw lines: `nba_research.x_rank_lines` tags r9t1..r9t4 (runs), r9a1/r9a2/r9a3/r9a4/r9a1k (aggregation), r9d2/r9d3 (leg-level diagnostics); plateau daily arrays `nba_research.x_rank_r9_pool` (key `R9P|UD|set|q|r|fill|rule[|mask]`). Nothing production was touched. Method identical to r8 (extended history to 12-21, walk-forward, void-aware exact settlement, placeable-only, playoffs skipped, plateau of 9 cells T .54/.55/.56 x RK 3/4/5, 1u/slip, 5-day block bootstrap, White/Hansen reality check per group, hold-out H = 12-10..12-21 ~30 slips/cell = sign gate only). Reproduction check: builder K+BLD base UD2 +5.5 / rav +14.2 and UD4 +8.5 / +15.9 equal the r8 numbers exactly.
Interval note: the point value of dROI is the difference of plateau ROIs; the bracket is the paired 5-day block bootstrap 5th..95th percentile (the 'same-key K rank' column of the T1 table and the PAIR lines quote the bootstrap mean, which can differ from the point difference by 1-2 pts).
Notation: q = key used for the qualification statistics, r = key that ranks legs inside the bucket (eligibility rank<=qb, cap RK, base sort key). K = hd*mm (builder). Kpl3 = K*exp(3(p_lcb-.5)). dROI vs builder-base = paired against the live builder (q=K,r=K,BLD,base); vs builder-rav = same with rav_hand_shr.

## Verdict (headline)
1. NO pre-registered r9 candidate is ADOPT. Mechanical SHADOW labels: T2 (Kpl3 rank + hier fill in the rav family, as-of Over drop), T3 Kt3 with rav, T4 rav3(hand,shr,lcb); none improves on the builder with the rav fill (all paired CIs vs builder-rav include 0, point gains +0..+7), so they are the same information as rav_hand_shr plus noise.
2. T1 (qualify on K, rank by Kpl3): REJECT. In the base fill it is clearly WORSE than the builder (UD2 -9.0 vs +5.5, dROI -14.5 [-27.4,-4.8]; UD4 -8.0 vs +8.5, -16.5 [-30.6,-4.4]) and every placebo ranker is as bad; in the rav fill it is neutral vs builder-rav (UD2 +16.5 vs +14.2, +2.2 [-11.1,+13.0]; UD4 +10.8 vs +15.9, -5.1 [-21.1,+7.7]). The r8 gain of R2+Kpl3 (+29.8/+32.9) came from computing the qualification statistics on Kpl3-ranked legs (stat-matched, selective: 12 vs 30 hold-out slips), not from ranking by Kpl3; qualify-on-K with Kpl3 rank loses -14.4/-18.0 (rav fill) and -16.0/-17.3 (base fill) vs that (paired CI below 0 in both sets).
3. T2: hier:p is not extra information over rav, Kpl3 adds nothing to hier (leg logit: b_hier +0.72 (se .047), b_lcb +0.034 (se .021)); the as-of Over drop is active on 183/183 eval days (Over has been worse from the first eval day) and HURTS in the rank engine (builder base +5.5 -> +1.7 UD2, +8.5 -> +5.8 UD4; rav +14.2 -> +11.3 / +15.9 -> +8.8).
4. T3: per-family x side window choice does NOT beat a single global window out-of-sample (leg-level dcorr -0.0035 [-0.0100,+0.0029]; slip level UD2 base +6.0 [-0.9,+12.8] but rav -1.5, UD4 +0.3 / -3.8; also not better than random windows). No trailing window correlates with won-hd on the K-top-5 legs (all corr in [-0.010,+0.004], CIs span 0): hd already contains the trailing information.
5. T4: new fill sorts do not beat rav_hand_shr (best rav3_hand_shr_lcb +2.0 [-6.9,+11.0] UD2, +0.4 [-9.8,+11.1] UD4); lcb alone and 2-way rank sums with lcb/tsw are worse than rav (-8..-19).
6. POST-HOC (flagged, not pre-registered): re-roling the K-rank rule x fill variants stored by T1 as one 7-candidate family vs the live builder-base, K + R2 (shrunk per-season rule W1k40n12d0.03D2s1) + rav_hand_shr meets the mechanical ADOPT gates (UD2 +17.4: +11.9 [+0.4,+25.2], deflated +5.8, 25/26 +14.3, 26/27 +24.7, hold-out +6.3; UD4 +18.4: +9.9 [+0.4,+19.2], deflated +5.3, +18.5/+18.0, hold-out +5.1). It is a package: against the builder with the same rav fill the rule adds only +2.5 [-6.5,+11.7] / +3.2 [-4.5,+10.6]; the p5 is +0.4 before any deflation of the interval, and the rav fill itself rests on r6 (forward test 6 days) -> classified SHADOW (leading candidate), builder change written below as conditional.

## Task 1: qualify on K (rule), RANK by Kpl3 (plateau ROI; 25/26, 26/27; hold-out H; losing days; longest run; max DD in 1u slips)
| Set | q / r | rule | fill | slips/d | ROI | 25/26 | 26/27 | H | lose | run | DD | dROI vs builder-base | dROI vs same-key K rank |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD2 | K/K (builder) | BLD | base | 2.81 | +5.5 | +8.3 | -1.8 | -25.7 | 52% | 8 | 27.9 | ref | - |
| UD2 | K/K | BLD | rav | 2.81 | +14.2 | +13.2 | +16.9 | -10.6 | 45% | 6 | 19.0 | +8.7 [+0.1,+20.7] | - |
| UD2 | K/Kpl3 | BLD | base | 2.81 | -9.0 | -14.1 | +4.2 | -7.9 | 61% | 9 | 68.5 | -14.5 [-27.4,-4.8] | -16.1 [-27.4,-4.8] |
| UD2 | K/Kpl3 | BLD | rav | 2.81 | +16.5 | +17.9 | +12.7 | +8.0 | 45% | 5 | 21.7 | +10.9 [-1.3,+23.1] | +0.8 [-11.1,+13.0] |
| UD2 | K/Kpl3 | R2 | base | 2.91 | -6.5 | -16.5 | +16.8 | -0.9 | 58% | 12 | 69.2 | -12.0 [-25.0,+1.7] | -17.3 |
| UD2 | K/Kpl3 | R2 | rav | 2.91 | +16.3 | +16.1 | +16.7 | +9.3 | 43% | 6 | 21.7 | +10.8 [-2.3,+23.5] | -2.0 [-12.2,+8.4] |
| UD2 | K/Kpl3 | R1 | rav | 2.98 | +17.8 | +17.1 | +19.2 | +25.2 | 42% | 5 | 22.0 | +12.2 [-2.2,+25.6] | +1.7 |
| UD2 | K/Kpl3 | BLD0 | rav | 2.99 | +23.7 | +17.9 | +36.1 | +24.7 | 40% | 5 | 21.7 | +18.2 [+3.7,+32.3] (BLD0 not owner-conformant) | -1.4 |
| UD2 | Kpl3/Kpl3 (r8 starvation) | BLD | rav | 2.69 | +22.7 | +24.9 | +16.0 | -55.1 | 45% | 6 | 22.2 | +17.2 [+6.6,+29.3] | hold-out 12 slips |
| UD4 | K/K (builder) | BLD | base | 2.40 | +8.5 | +10.5 | -1.5 | -43.9 | 60% | 5 | 30.4 | ref | - |
| UD4 | K/K | BLD | rav | 2.40 | +15.9 | +14.5 | +23.1 | -17.7 | 60% | 7 | 33.1 | +7.4 [-4.2,+18.1] | - |
| UD4 | K/Kpl3 | BLD | base | 2.41 | -8.0 | -9.7 | +0.7 | -2.2 | 64% | 13 | 59.2 | -16.5 [-30.6,-4.4] | -17.7 |
| UD4 | K/Kpl3 | BLD | rav | 2.41 | +10.8 | +11.7 | +6.1 | -12.0 | 62% | 7 | 32.2 | +2.3 [-14.1,+14.9] | -6.3 [-21.1,+7.7] |
| UD4 | K/Kpl3 | R2 | rav | 2.66 | +16.2 | +15.4 | +18.6 | -1.6 | 57% | 7 | 30.1 | +7.7 [-7.8,+19.6] | -3.7 |
| UD4 | Kpl3/Kpl3 (r8 starvation) | BLD | rav | 2.40 | +29.0 | +32.2 | +11.9 | -85.0 | 54% | 7 | 14.6 | +20.5 [+7.7,+32.6] | hold-out 3-12 slips |
Reality check (8 candidates: 4 rules x 2 fills, vs builder-base): UD2 best raw +18.2 (BLD0 rav), bias +5.6; UD4 best raw +7.7, bias +5.2. Placebos (q=K, r = Kpl3 with p_lcb permuted within day x prop x3, random ranker x2): base fill UD2 -12.5/-18.2/-9.1/-15.0/-7.6 vs real -9.0, UD4 -16.8/-25.1/-14.5/-27.6/-20.4 vs real -8.0 (real only mildly above placebos); rav fill UD2 +11.9/+5.8/+9.0/+3.4/+3.0 vs real +16.5, UD4 +1.0/+5.0/+5.8/-1.2/+5.4 vs real +10.8 (real beats all 5 in both sets: the lcb carries some information when it only reorders the fill, none when it re-ranks inside qualification buckets). All 8 pre-registered T1 candidates REJECT (best: UD2 BLD0/rav deflated +12.6 but UD4 p5 -8.9; BLD0 admits props with no 25/26 history).

## Task 2: hier:p x Kpl3 x Over drop (p_hier from hd as-of monthly isotonic + EB residual by family/side/line_type k150 and + line tercile k150)
Leg level (K-top-5 eval legs, 25/26 | 26/27 AUC): hd .5457|.5803, p_hier .5449|.5767, p_lcb .5178|.5570, average(p_hier,p_lcb) .5312|.5687. corr(p_hier,hd) .934, corr(p_hier,p_lcb) .637 (logit corr .46 overall, .69 in 26/27). won ~ logit(p_hier)+logit(p_lcb): b_hier +0.80/+0.60/+0.72 (25/26, 26/27, both; se .066/.073/.047), b_lcb +0.017/+0.086/+0.034 (se .024/.045/.021): p_lcb adds nothing once p_hier is in, and p_hier is a re-calibrated hd (same information). Side split (K-top-5 legs, mean won*mm 25/26 | 26/27): Over .481|.495, Under .525|.544 (Unders do carry the edge at leg level, as ROI r7 found).
Slip level (UD2 | UD4 ROI; q=K, rule BLD; ov0 = no mask, ovA = as-of Over drop; ovS (static Under-only) is identical to ovA because ovA was active 183/183 days):
| r / fill | mask | UD2 ROI (25/26,26/27,H) | dROI vs builder-base | UD4 ROI (25/26,26/27,H) | dROI vs builder-base |
|---|---|---|---|---|---|
| K / base (builder) | ov0 | +5.5 (+8.3,-1.8,-25.7) | ref | +8.5 (+10.5,-1.5,-43.9) | ref |
| K / base | ovA | +1.7 (+2.4,-0.6,-19.8) | -3.9 [-9.9,+2.3] | +5.8 (+8.9,-14.6,-15.5) | -2.7 [-9.1,+3.6] |
| K / rav | ovA | +11.3 (+12.9,+6.8,-18.1) | +5.8 [-4.1,+17.5] | +8.8 (+13.1,-18.7,-3.8) | +0.3 |
| K / fill hp (sort p_hier) | ov0 | +5.4 (+7.1,+0.7,-14.3) | -0.2 | +3.2 (+4.1,-1.1,+2.6) | -5.3 |
| K / fill hpe (p_hier*mm) | ov0 | +10.0 (+11.4,+6.3,-19.1) | +4.5 [-4.2,+12.3] | +13.6 (+15.6,+4.0,-30.5) | +5.1 |
| Khp / base | ov0 | +7.9 (+8.2,+7.2,-12.5) | +2.4 | +11.0 (+16.0,-13.1,-33.7) | +2.5 |
| Khppl3 / base | ov0 | -6.2 (-13.6,+13.4,-8.9) | -11.7 [-25.0,-1.5] | -4.5 | -13.0 |
| Kpl3 / fill hpe | ov0 | +8.0 (+10.5,+1.4,-23.8) | +2.5 | +15.2 (+15.2,+15.5,-40.4) | +6.7 |
| Kpl3 / rav_hand_hpe (hier replaces shr in rav) | ov0 | +11.1 (+12.6,+7.3,-11.2) | +5.6 | +16.8 (+17.0,+16.0,-40.1) | +8.3 |
| Kpl3 / rav_hand_hpe | ovA | +14.4 (+15.3,+11.7,+2.4), 2.73 spd, lose 47%, run 6, DD 16.4 | +8.9 [-0.9,+17.0], deflated +3.4 | +18.3 (+19.1,+13.0,-41.0), 2.12 spd | +9.8 [-2.9,+20.4], deflated +2.6 |
Reality check 22 candidates (vs builder-base): UD2 best raw +8.9 (bias +5.5, deflated +3.4), UD4 best +9.8 (bias +7.2, deflated +2.6); best raw = Kpl3 rank + rav_hand_hpe + ovA, which is within +0.1 [-14.5,+9.9] (UD2) / +2.4 [-10.8,+15.5] (UD4) of the builder with the rav fill.
Paired questions (UD2 | UD4, ov0 unless stated):
- Does the lcb tilt add to the hier rank (Khppl3 minus Khp, base)? -14.9 [-27.5,-2.4] | -16.7 [-32.9,-1.6] (ovA -3.5 | -15.5): no, it hurts.
- Does the Kpl3 rank add to the hier fill (Kpl3/hpe minus K/hpe)? -2.1 [-9.9,+5.6] | +0.7 [-8.4,+10.1] (ovA +2.3 | +3.0): no.
- Hier rank vs lcb rank (Khp minus Kpl3, base): +17.7 [+5.8,+29.5] | +20.2 [+5.8,+35.6] (ovA +5.3 | +13.3): hier is far better as a re-ranker, but only because the Kpl3 re-rank itself is broken (T1); they are not the same ordering (corr .64) and not additive.
- Hier replacing the shr component in rav (Kpl3 rank): vs plain rav with Kpl3 rank -6.1 | +7.1 (ovA +0.1 | +12.9); vs builder-rav (K rank) +0.1 | +2.4 (ovA): nothing beyond the rav family.
- As-of Over drop: builder base -3.7 [-9.9,+2.3] | -2.8 [-9.1,+3.6]; Kpl3 base +10.0 [+4.2,+16.1] | +6.0 (it removes the Over legs that the Kpl3 re-rank mishandles); rav -3.2 | -4.4.
Placebos (ovA): Khppl3 real +2.7 vs permuted-lcb -12.5/-7.4 (UD2), -4.1 vs -14.2/-10.4 (UD4); Kpl3/hpe real +11.4 vs +10.4 (UD2), +16.6 vs +6.9 (UD4). Conclusion: ranking by Kpl3 and hier:p are not additive; hier is a re-calibrated hd (AUC and logit weight equal to hd), lcb is a noisier near-duplicate once hier is in, and the as-of Over drop (Over trails Under by more than 2 pts from the first eval day, so it is always on) does not help once qualification and rav are in place. ROI r7's Over-drop gain (+6.3 -> +16.5) came from a different frame (sr fill, 12 structure cells, no rank-bucket qualification) and does not reproduce in the rank engine.

## Task 3: trailing window per family x side (windows 3/5/10/20/season-weighted; tilt K*exp(3(trail-.5)); qualification on K, rule BLD)
Leg level (K-top-5 eval legs, AUC of the trailing hit rate, 25/26 | 26/27): t3 .505|.540, t5 .504|.558, t10 .510|.573, t20 .521|.575, tsw .526|.578. corr(signal-.5, won-hd): t3 -.005, t5 -.010, t10 -.006, t20 +.001, tsw +.004 (90% CIs all span 0), fam-chosen +.001, glob-chosen +.0045; fam minus glob -.0035 [-.0100,+.0029] P>0 .17; fam minus tsw -.0025 [-.0099,+.0054]; fam minus t10 +.0066 [-.0019,+.0148]. As-of AUC choice over the eval picks long windows: t20 for big3 Over and combo Over, tsw for big3/small/exotic/period Under and small/exotic/period Over, t10 for small Over (45% of its legs) and combo Under, t5 for combo Under (t3 never).
| key | fill | UD2 ROI (25/26,26/27,H) | dROI vs builder-base | UD4 ROI (25/26,26/27,H) | dROI vs builder-base | verdict |
|---|---|---|---|---|---|---|
| Kt3 | rav | +22.8 (+20.8,+27.8,+44.5) lose 42% run 5 DD 23.9 | +17.2 [+5.2,+28.9], defl +8.8 | +18.6 (+16.3,+30.5,+26.3) lose 55% run 8 DD 27.4 | +10.1 [-6.4,+24.2], defl +1.6 | mechanical SHADOW; vs builder-rav +7.0 [-3.7,+17.2] / +2.1; window non-monotone (Kt5 +20.7/+22.3, Kt10 +12.3/+10.3, Kt20 +16.1/+15.4, tsw +12.7/+10.7): noise |
| Kt5 | rav | +20.7 (+22.9,+14.8,-29.5) | +15.2 [+5.4,+26.4] | +22.3 (+23.6,+16.1,-15.8) | +13.8 [+0.4,+24.7], defl +5.3 | REJECT (UD2 hold-out -3.7 vs base) |
| Ktfam (per-family window as-of) | rav | +11.9 (+16.9,-1.0,-14.4) | +6.4 | +9.2 (+12.3,-7.2,-29.5) | +0.7 | REJECT |
| Ktglob (global window as-of) | rav | +13.8 (+17.7,+3.8,-11.6) | +8.3 | +13.5 (+19.4,-16.5,-24.5) | +5.0 | REJECT |
| Ktfam | base | +0.4 | -5.1 | -5.4 | -13.9 | REJECT |
All base-fill trailing tilts are below the builder (UD2 -7.4..+5.2 vs +5.5; UD4 -10.9..+0.2 vs +8.5). Paired fam vs glob window: UD2 base +6.0 [-0.9,+12.8], rav -1.5 [-6.9,+3.9]; UD4 base +0.3, rav -3.8; fam vs random-window placebos +2.5/-2.2 (UD2 base), -3.5/+1.2 (rav): the per-family choice is not better than a random window. Reality check 14 candidates: UD2 best raw +17.2 (bias +8.5), UD4 +13.8 (bias +8.5).
Online (WebSearch/WebFetch): statz.ai prop-streak guide says 5-game windows are weak evidence (a 55% hitter has a five-game run ~5% of the time) and long baselines carry more weight; statsbench page had no content. Consistent with the AUC ordering above (long windows more informative) and with r8's null for per-line trailings.

## Task 4: fill sorts with the lower-bound view (q=K, BLD; rank K | Kpl3; none duplicates r6 rav_sr/hd/k or r7 shv)
| rank | fill | UD2 ROI (25/26,26/27,H) | vs builder-base | vs rav | UD4 ROI | vs builder-base | vs rav |
|---|---|---|---|---|---|---|---|
| K | rav3_hand_shr_lcb | +16.7 (+14.8,+21.5,-6.6), 2.81 spd, lose 50% run 9 DD 28.5 | +11.2 [+1.6,+23.0], defl +4.3 | +2.0 [-6.9,+11.0] | +16.3 (+16.1,+17.5,-14.4), lose 57% | +7.8 [-3.0,+17.7], defl +1.1 | +0.4 |
| K | rav3_hand_shr_tsw | +16.2 (+20.2,+6.0,-21.0) | +10.7 [+0.6,+21.5] | +1.0 | +12.3 | +3.8 | -3.3 |
| K | rav_hand_lcb | -2.6 | -8.1 | -19.0 [-31.1,-7.2] | +8.2 | -0.3 | -8.3 |
| K | rav_hand_tsw | -2.1 | -7.6 | -17.2 | +2.3 | -6.1 | -13.3 |
| K | lcb | +3.4 | -2.1 | -13.5 | +1.3 | -7.1 | -15.4 |
| Kpl3 | rav3_hand_shr_lcb / rav3_hand_shr_tsw / rav_hand_lcb / rav_hand_tsw / lcb | +10.8 / +7.9 / +5.8 / +4.6 / -15.0 | +5.3 / +2.4 / +0.3 / -0.9 / -20.5 | -6.6 / -8.9 / -11.9 / -11.9 / -31.4 | +3.7 / +6.7 / +4.7 / +5.8 / -14.5 | -4.8 .. -23.0 | -2.6 .. -24.1 |
Reality check 10 candidates: UD2 best +11.2 (bias +6.9), UD4 +7.8 (bias +6.7). The 3-way rank sums only reproduce the rav result (the added component is redundant); using lcb or trailing in place of the shr component hurts: the bucket prior (shr) is what carries the rav gain, consistent with r6 section 2.

## Task 5: builder-ready spec
No pre-registered candidate passes the adoption gates, so the shadow tracking spec applies (`nba/research/SPEC_RANK_R9_SHADOW.md`, text below). Builder rule stays: K qualification and rank, BLD, base sort.
SHADOW TRACKING SPEC (nothing in production is changed; research table `nba_research.x_rank_shadow_slips`, written by a research workflow that reads the final-slips board snapshot, never by the builder):
 S0 builder as live (q=K, r=K, BLD, base sort) - control.
 S1 package: qualification rule R2 = W1k40n12d0.03D2s1 (per cell shrunk per-season values V_s=(S_s+40*prior_s)/(C_s+40) with prior = leave-one-out family mean in the same season; qualify iff weighted V>=T and pooled n>=30; 25/26 present: V_25/26>=T-.03; 26/27 veto n<15 or V>=T-.03; no 25/26 history: n_cur>=12 and V_cur>=T-.03; postseason legs excluded) + fill rav_hand_shr (r6 section 1 spec: hand = stored score_roi, shr = .4*pv+.3+1e-4*K with pv from the qualified cell at min(rank,qb), key = -(rank_hand+rank_shr)+1e-6*K, ties (-hd,pid)); K rank; T .55 RK 4; placeable-only; playoff skip. UD2 x3 and UD4 x3.
 S2 control for the fill alone: S0 + rav_hand_shr (BLD).
 Record per day: leg ids, slip ids, stored hit rates, T/RK, and the day's graded result (pending until player_game_log grading is in); compute paired daily ROI S1-S0 and S1-S2 with void-aware settlement.
 Review gate (earliest after 30 graded live days per set): promote S1 (or S2) to primary only if paired dROI vs S0 >= +2 with P(>0)>=.80, hold-out/forward ROI not below S0, both sets; otherwise drop. Do not promote on the 6 live-gradable days available now.
CONDITIONAL BUILDER CHANGE (only if the owner elects the post-hoc package now; it clears the mechanical gates post-hoc but is not pre-registered and its lower interval bound is +0.4): in qualify() replace the pooled rule by R2 as above (per cell compute per-season shrunk values), keep T .55/RK 4, and in the fill replace the sort by rav_hand_shr using the stored score_roi (r6 section 1). Expected: UD2 +17.4 (+11.9 vs live), UD4 +18.4 (+9.9 vs live); deflate to about +5..+10; incremental to the rav fill alone about +2..+3 (not significant). Required plumbing is unchanged from r6 section 5 (daily legs_graded refresh, grade final_slips, postseason exclusion, per-day pool snapshot).

## Verdict table (UD, plateau of 9 cells; PP, Sleeper, Fliff, Betr were not in this round's scope: unchanged from r8)
| app | set | rule | key (q/r) | fill | slips/d | ROI | 25/26 | 26/27 | H | lose | run | DD | verdict |
|---|---|---|---|---|---|---|---|---|---|---|---|---|---|
| UD | UD2 | BLD | K/K | base (builder) | 2.81 | +5.5 | +8.3 | -1.8 | -25.7 | 52% | 8 | 27.9 | control |
| UD | UD2 | BLD | K/K | rav_hand_shr | 2.81 | +14.2 | +13.2 | +16.9 | -10.6 | 45% | 6 | 19.0 | shadow (r6/r7/r8) |
| UD | UD2 | R2 | K/K | rav_hand_shr | 2.90 | +17.4 | +14.3 | +24.7 | +6.3 | 45% | 6 | 18.4 | SHADOW leading (post-hoc package; +11.9 [+0.4,+25.2] vs builder, +2.5 vs rav) |
| UD | UD2 | BLD | K/Kpl3 | base | 2.81 | -9.0 | -14.1 | +4.2 | -7.9 | 61% | 9 | 68.5 | REJECT |
| UD | UD2 | BLD | K/Kpl3 | rav_hand_shr | 2.81 | +16.5 | +17.9 | +12.7 | +8.0 | 45% | 5 | 21.7 | REJECT (+2.2 [-11.1,+13.0] vs builder-rav) |
| UD | UD2 | R2 | K/Kpl3 | rav_hand_shr | 2.91 | +16.3 | +16.1 | +16.7 | +9.3 | 43% | 6 | 21.7 | REJECT (-2.0 vs R2 K rav) |
| UD | UD2 | BLD | K/Kpl3 +hier fill +ovA | rav_hand_hpe | 2.73 | +14.4 | +15.3 | +11.7 | +2.4 | 47% | 6 | 16.4 | mechanical SHADOW; redundant with rav (+0.1 vs rav) |
| UD | UD2 | BLD | K/Kt3 | rav_hand_shr | 2.81 | +22.8 | +20.8 | +27.8 | +44.5 | 42% | 5 | 23.9 | mechanical SHADOW; window noise, +7.0 [-3.7,+17.2] vs rav |
| UD | UD2 | BLD | K/Ktfam (per-family window) | rav_hand_shr | 2.82 | +11.9 | +16.9 | -1.0 | -14.4 | 47% | 5 | 28.2 | REJECT |
| UD | UD2 | BLD | K/K | rav3_hand_shr_lcb | 2.81 | +16.7 | +14.8 | +21.5 | -6.6 | 50% | 9 | 28.5 | mechanical SHADOW; +2.0 vs rav |
| UD | UD4 | BLD | K/K | base (builder) | 2.40 | +8.5 | +10.5 | -1.5 | -43.9 | 60% | 5 | 30.4 | control |
| UD | UD4 | BLD | K/K | rav_hand_shr | 2.40 | +15.9 | +14.5 | +23.1 | -17.7 | 60% | 7 | 33.1 | shadow |
| UD | UD4 | R2 | K/K | rav_hand_shr | 2.65 | +18.4 | +18.5 | +18.0 | +5.1 | 58% | 7 | 26.3 | SHADOW leading (+9.9 [+0.4,+19.2] vs builder, +3.2 vs rav) |
| UD | UD4 | BLD | K/Kpl3 | base | 2.41 | -8.0 | -9.7 | +0.7 | -2.2 | 64% | 13 | 59.2 | REJECT |
| UD | UD4 | BLD | K/Kpl3 | rav_hand_shr | 2.41 | +10.8 | +11.7 | +6.1 | -12.0 | 62% | 7 | 32.2 | REJECT |
| UD | UD4 | BLD | K/Kpl3 +hier +ovA | rav_hand_hpe | 2.12 | +18.3 | +19.1 | +13.0 | -41.0 | 60% | 8 | 23.2 | mechanical SHADOW; +2.4 vs rav, hold-out -41 |
| UD | UD4 | BLD | K/Kt3 | rav_hand_shr | 2.40 | +18.6 | +16.3 | +30.5 | +26.3 | 55% | 8 | 27.4 | mechanical SHADOW label (both sets), but UD4 p5 -6.4; +2.1 vs rav |
| UD | UD4 | BLD | K/Ktfam | rav_hand_shr | 2.40 | +9.2 | +12.3 | -7.2 | -29.5 | 61% | 7 | 35.9 | REJECT |
| UD | UD4 | BLD | K/K | rav3_hand_shr_lcb | 2.40 | +16.3 | +16.1 | +17.5 | -14.4 | 57% | 7 | 26.3 | mechanical SHADOW label; UD4 p5 -3.0; +0.4 vs rav (redundant) |

## Limitations
- Hold-outs are ~30 slips per cell; positive hold-outs for the R2+rav package (+6.3/+5.1) and negative ones for builder-rav (-10.6/-17.7) are sign sanity only.
- T1 uses K qualification statistics at K ranks while eligibility uses Kpl3 ranks: leg rank r under Kpl3 is not the leg at K-rank r the statistics describe. That mismatch is the design asked for (no starvation), and it is exactly what makes the base fill worse; a stat-matched two-key qualification (K-qualified AND Kpl3-qualified by cell, union/intersection) was not tested.
- Trailing/lcb features exist for K-rank<=20 (trailing) and the game-log window (lcb); legs beyond get a neutral signal (approximation shared with r8).
- p_hier uses hd (live hit rate) as the base probability instead of ROI r7's replay-fitted hre; the ROI r7 hier result was in the structure_r6 frame (sr fill, 12 cells), so the two are not numerically comparable.
- Multiplicity: 8 (T1), 22 (T2), 14 (T3), 10 (T4) candidates per group; the post-hoc 7-candidate family (t1k) has bias +6.1/+4.6. The program-level search (r5-r9) is far larger than any single group's deflation.
- The as-of Over drop was inactive-free (dropped from the first eval day), so ovA == static Under-only; it is walk-forward valid (uses legs before 2025-12-01) but cannot be told apart from the static rule.
- PP, Sleeper, Fliff, Betr were not re-run.

## Handoff: next 5 ideas
1. Run the shadow tracking spec (S0/S1/S2) daily and review after 30 graded live days.
2. Stat-matched two-key qualification: cell must pass on K (builder) AND on Kpl3 ranks, keeping the K rank for eligibility; this keeps the information that made q=r=Kpl3 work (selectivity) without starving to 3 slips in the hold-out.
3. Selectivity placebo: reproduce q=r=Kpl3 gains using a size-matched random veto of the same share of cells; if equal, the r8 gain was thinning, not information.
4. Replace the shr component by a rule-specific shrunk cell value computed on the leg's own K-rank (rav_hand_shv was null) with a cell-level Under tilt, since the Under side is the only consistent leg-level edge.
5. Real Sleeper/Fliff/Betr payouts and graded boards for the derived-line rows (r8 task 3).
