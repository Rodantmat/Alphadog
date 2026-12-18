# Addendum 5 (2026-12-18 ~11:20 Bogota) - Phase 2 layering grid (research_stack_check.py STACKSET=laygrid)
Grid: 12 core props x Over/Under x 5 trailing first stages (tr10, tr40, shr30, streak, trAll) x depth 10/40/160 x final rank hit_rate_est|score_roi x top1/top2, regular lines, flat leg price. Weights 1.0/0.25/0.25/0.1. Runs: PP 50333754071 (still running at write time), UD 50333762760, SL 50333769707, FL 50333775243. 1440 stacks per app: multiple-comparison inflation is real; placebo and walk-forward are still required before any band counts.

## UD (regular, flat 1.79 - UD per-pick modifiers not applied): 367 positive-weighted rows, 35 positive in >=3 blocks with n>=150
Clusters: Under points 18, Under rebounds 15, Over points 1, Under reb_ast 1.
- Under points tr10 top10->hit_rate_est top1: weighted +10.2%, n263 (cur_post +28/28d, cur_pre +5/17, last +2/211, older +2/7)
- Under rebounds streak|shr30 top40/160->hit_rate_est top1: weighted +10.0%, n261 (cur_post +23/29, cur_pre +23/16, last +2/210, older -11/6)
Read: the edge is concentrated in the current season on ~30 days; last season is only +1-2%. Lead, not certified.

## Sleeper: only cur_post/cur_pre exist (no 3-block test). Best Under stocks tr40 top10->score_roi top1 +14.1% (n48, cur_post +20/31, cur_pre -31/17): thin and unstable.
## Fliff: only 2 blocks. Under steals trAll top40->score_roi top1 +12.9% (n48, +11/31, +29/17), Under blocks tr40 top160->score_roi top1 +12.8% (n48): thin.
## Open: PP grid; placebo on top bands; Betr derived with betr_quote pricing; Sleeper/Fliff derived from PP/UD with their own multipliers; UD modifier pricing.
