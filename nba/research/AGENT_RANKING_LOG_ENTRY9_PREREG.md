# AGENT_RANKING_LOG - ENTRY 9 PRE-REGISTRATION (frozen 2026-12-22, before any R9 number was produced)

Engine nba/research_rank_r9.py (on research_rank_r8 -> r7 -> r6 -> r5 -> r3). Data/method identical to r8: x_rank_r8_legs (legs_graded UNION legs_graded_live, non-playoff, graded), eval 2025-12-01..2026-12-21, walk-forward (all statistics from days strictly before the eval day),
void-aware exact settlement (3.5%/leg), placeable-only (UD flagged legs removed before ranking), postseason days skipped and postseason legs out of statistics, plateau = 9 cells (T .54/.55/.56 x RK 3/4/5), regular+lower_payout, 1u per slip,
paired 5-day block bootstrap (3000), White/Hansen reality check per (group, set) over the candidates marked "cand", hold-out H = 12-10..12-21, fresh F = 12-17..12-21 (post-hoc slices, no refit; sign gate only).
Reference ("builder") = qualification K, rank K, rule BLD, fill base; second reference "builder-rav" = same with rav_hand_shr. All paired numbers are reported against both.
DECISION RULE (same as r8): ADOPT iff for BOTH UD2 and UD4 (same label): paired dROI vs builder-base 5th pct > 0, deflated dROI > +1, hold-out dROI >= 0, 25/26 ROI > 0, 26/27 ROI > 0.
SHADOW iff both sets dROI >= +2, P(dROI>0) >= .80, both seasons > 0, hold-out dROI >= -3. Else REJECT. If something is ADOPT, the exact builder change is written; otherwise a shadow tracking spec.

## T1 qualify on K (rule), RANK (eligibility rank<=qb, cap RK, fill key) by Kpl3 = K*exp(3*(p_lcb-.5))
Candidates (fills base and rav_hand_shr each, 8): q=K r=Kpl3 with rule BLD | R2 (W1k40n12d0.03D2s1) | R1 (W0k40n12d0.03D2s1) | BLD0.
Comparators (not in RC): K/K under BLD, R2, R1, BLD0; q=Kpl3 r=Kpl3 BLD (r8 starvation case); r8 stored R2+Kpl3 (q=r=Kpl3). Placebos (rule BLD, q=K): r = Kpl3 with p_lcb permuted within day x prop (3 seeds), random ranker (2 seeds).
## T2 hier:p x Kpl3 x Over drop (fills as named; mask ov0 none | ovA as-of Over drop | ovS static Under-only = HINDSIGHT, flagged)
p_hier = as-of monthly isotonic(hd) by family x side + EB residual by (fam,side,line_type) k150 + by (fam,side,line_type,line tercile) k150 (ROI r7 hier, hd instead of replay hre). ovA: Over legs removed on day d iff over K-top-5 placeable legs strictly before d: n_over>=300, n_under>=300 and V_over < V_under - .02 (V = mean won*mm).
Candidates (each x ov0/ovA/ovS = 18, plus Kpl3 base/rav x ovA/ovS = 4): q=K with r=K fill=hp (p_hier) | r=K fill=hpe (p_hier*mm) | r=Khp (p_hier*mm) base | r=Kpl3 fill=hpe | r=Khppl3 (p_hier*mm*exp(3(p_lcb-.5))) base | r=Kpl3 fill=rav_hand_hpe (rank-sum of hand and p_hier*mm).
Comparators: K/K builder under ovA/ovS, Kpl3 base/rav ov0. Placebos (ovA): Khppl3 with permuted p_lcb (2 seeds), Kpl3pl1 with hpe fill. Questions answered by paired lines: lcb tilt on top of hier; Kpl3 rank on top of hier fill; hier rank vs lcb rank; leg-level logit(p_hier)+logit(p_lcb) regression, AUCs.
## T3 trailing window per prop family x side
Windows t3 t5 t10 t20 tsw (1/.25/.25/.1) = hit rate of THIS line, side-flipped, strictly earlier games. Key Kw = K*exp(3*(trail_w - .5)) (neutral .5 if missing; legs with K-rank>20 neutral). Selection criterion AUC of trail_w for won over K-top-5 legs before the month, per (family x side) cell n>=200 else global.
Candidates (x base/rav_hand_shr, q=K, rule BLD, 14): Kt3 Kt5 Kt10 Kt20 Ktsw | Ktglob (as-of single global window) | Ktfam (as-of per-family x side window). Placebos: random window per cell-month (2 seeds). Comparator: Kpl3. Leg-level: corr(signal-.5, won-hd) on K-top-5 eval legs, paired block bootstrap fam-chosen vs glob-chosen vs fixed.
## T4 fill sorts with the lower-bound view (rank K and Kpl3; q=K; rule BLD)
Fills (10 candidates): lcb (sort by p_lcb) | rav_hand_lcb (rank-sum hand, p_lcb) | rav3_hand_shr_lcb (rank-sum hand, shr, p_lcb) | rav_hand_tsw (hand, tsw trailing) | rav3_hand_shr_tsw. Not duplicates of r6 (rav_sr/hd/k) or r7 (shv).
## Rule for the report
Any statement about "best" is the best of the frozen lists; raw and deflated numbers both reported. Post-hoc variants are labelled.
