# SPEC_RANK_R9_SHADOW (round 9, 2026-12-22)

SHADOW TRACKING SPEC (nothing in production is changed; research table `nba_research.x_rank_shadow_slips`, written by a research workflow that reads the final-slips board snapshot, never by the builder):
 S0 builder as live (q=K, r=K, BLD, base sort) - control.
 S1 package: qualification rule R2 = W1k40n12d0.03D2s1 (per cell shrunk per-season values V_s=(S_s+40*prior_s)/(C_s+40) with prior = leave-one-out family mean in the same season; qualify iff weighted V>=T and pooled n>=30; 25/26 present: V_25/26>=T-.03; 26/27 veto n<15 or V>=T-.03; no 25/26 history: n_cur>=12 and V_cur>=T-.03; postseason legs excluded) + fill rav_hand_shr (r6 section 1 spec: hand = stored score_roi, shr = .4*pv+.3+1e-4*K with pv from the qualified cell at min(rank,qb), key = -(rank_hand+rank_shr)+1e-6*K, ties (-hd,pid)); K rank; T .55 RK 4; placeable-only; playoff skip. UD2 x3 and UD4 x3.
 S2 control for the fill alone: S0 + rav_hand_shr (BLD).
 Record per day: leg ids, slip ids, stored hit rates, T/RK, and the day's graded result (pending until player_game_log grading is in); compute paired daily ROI S1-S0 and S1-S2 with void-aware settlement.
 Review gate (earliest after 30 graded live days per set): promote S1 (or S2) to primary only if paired dROI vs S0 >= +2 with P(>0)>=.80, hold-out/forward ROI not below S0, both sets; otherwise drop. Do not promote on the 6 live-gradable days available now.

CONDITIONAL BUILDER CHANGE (only if the owner elects the post-hoc package now; it clears the mechanical gates post-hoc but is not pre-registered and its lower interval bound is +0.4): in qualify() replace the pooled rule by R2 as above (per cell compute per-season shrunk values), keep T .55/RK 4, and in the fill replace the sort by rav_hand_shr using the stored score_roi (r6 section 1). Expected: UD2 +17.4 (+11.9 vs live), UD4 +18.4 (+9.9 vs live); deflate to about +5..+10; incremental to the rav fill alone about +2..+3 (not significant). Required plumbing is unchanged from r6 section 5 (daily legs_graded refresh, grade final_slips, postseason exclusion, per-day pool snapshot).

