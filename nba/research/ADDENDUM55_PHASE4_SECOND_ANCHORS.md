# ADDENDUM 55 - Phase 4: second anchors (2026-12-19, ~13:50 Bogota)

Runs 50524677903 (UD, EQUIV=1, anchor Under.rebounds+Over.reb_ast) and 50524681143 (PP, anchor Under.points+Under.pts_reb). Both hit_rate_est ranking. (Earlier dispatches 50524494320/497272 failed: env pairs must be space-separated, not comma.)
Nothing certified.

## UD (334 days, 3 seasons, 252 comps)
- Best by mean and by t: QUAD Under.rebounds + Over.reb_ast + Over.points + Over.rebounds, Flex 4, mean +55.2%, t 4.78, p_RC 0.020, SPA-like 0.000 (conditional on the anchor).
- It is the SAME four buckets as the first anchor's best quad, so the second anchor confirms the cluster rather than adding independent evidence.
- Walk-forward (rank on older+last, test 2026-27): QUAD top5 +42.4% vs family +46.9% (corr +0.07); TRIPLE top5 +21.2% vs family +15.8% (corr +0.08). Selection adds nothing over the family average; the family itself is positive on 2026-27 (anchor contamination applies, anchor chosen on all data).

## PP (256 days, 506 comps)
- Best by mean: QUAD Under.points+Under.pts_reb+Under.assists+Over.pra P4 +68.1% but p_RC 0.20; best by t TRIPLE t 3.51, SPA-like 0.18.
- Walk-forward: QUAD top5 +11.0% vs family +14.0% (corr -0.11); TRIPLE top5 +25.2% vs +17.9% (corr -0.06). No evidence.

## Read
- UD cluster: Under rebounds / Over points / Over rebounds / Over reb_ast is the only consistent positive family; honest p remains above 0.05 once the anchor search is counted; ranking inside the family does not persist.
- PP: no survivor.
- Pending owner OK: forward shadow-tracking of the UD cluster (pair Standard 2, Flex 3, Flex 4).
