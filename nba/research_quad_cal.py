"""Study (2026-12-08): smooth-parametric post-hoc recalibration for residual miscalibrated cells.
Motivation (CalArena 2026 benchmark, arXiv 2605.30188): quadratic / Platt-on-logits / beta calibration beat binning on Brier/log-loss.
For each (prop, side): walk-forward by month m: fit on ALL legs strictly before m the logistic model y ~ a + b*z + c*z^2 (z = logit of the stored final_hp)
with a ridge pull toward identity (a=0,b=1,c=0) of strength LAM (in units of Fisher information per parameter), apply to month m.
Variants: QUAD (a,b,c), PLATT (a,b), SHIFT (a only). Output PQ|prop|side|variant|LAM=..|24-25=..|25-26=..|26-27=..|ALLNEG/mixed (log-loss delta x1e-4, negative = better).
Env: PQ_PROPS (comma list), PQ_LAMS (default 100,1000,5000), PQ_SRC (default final_hp_v2).\"\"\"
