# NBA CALIBRATION PROGRAM — V2 (TRUE CONTINUATION of NBA_CALIBRATION_PROGRAM_2026-12-01.md; the two files are ONE document)

## 9. P5 — full two seasons (run 46861793080, 2026-12-02)
Setup: script nba/research_calib_proto5.py = P4 design (one hierarchical hinge map on STATIONARY baseline_hp + board-line features d, d*z, line-type level;
hierarchy global -> side -> family x side -> prop x side -> prop x side x line type; K=3000/1500/600/300/150; NO caps), monthly walk-forward,
train = ALL prior months (2025-26 carries the whole 2024-25 season), truth = nba_score.cal_truth (complete 2024-10..2026-11).
Test set: 5,078,928 unique board legs, 12 props, 2024-11 .. 2026-06, strictly out-of-sample (each month predicted from earlier months only).

| metric | raw baseline_hp | P5 single map |
|---|---|---|
| log-loss | .57115 | .53759 |
| Brier | .19425 | .18162 |

(The current stacked chain scored .55439 vs P4 .54744 on the 2024-10..2025-02 slice; P5 on the full range is .53759.)
Warm-season months: 2026-01 .5577 -> .5304 | 2026-02 .5660 -> .5316 | 2026-03 .5569 -> .5265 | 2026-04 .5690 -> .5267 | 2026-05 .5737 -> .5324 | 2026-06 .5610 -> .5361 (raw -> calibrated).

Reliability by stated probability (all 5.08M legs):
| bin | raw stated | raw real | raw gap | cal stated | cal real | cal gap |
|---|---|---|---|---|---|---|
| .5-.6 | .5515 | .5414 | -1.0 pts | .5451 | .5472 | +0.2 |
| .6-.65 | .6251 | .5979 | -2.7 | .6245 | .6249 | +0.0 |
| .65-.7 | .6748 | .6370 | -3.8 | .6757 | .6750 | -0.1 |
| .7-.8 | .7508 | .7036 | -4.7 | .7499 | .7494 | -0.1 |
| .8+ | .8715 | .8034 | -6.8 | .8571 | .8570 | -0.0 |

Bet population (stated >= .65), gap real - stated, raw -> calibrated (pts):
assists O -3.9 -> +0.0 | assists U -8.0 -> -0.5 | blocks U -8.3 -> -0.8 | points O -3.7 -> -0.0 | points U -7.7 -> +0.7 | pra O -4.3 -> -0.4 | pra U -7.4 -> -0.1 |
pts_ast O -3.9 -> -0.1 | pts_ast U -7.6 -> +0.2 | pts_reb O -3.4 -> -0.3 | pts_reb U -6.8 -> +0.2 | reb_ast O -3.9 -> +0.0 | reb_ast U -9.0 -> -0.2 |
rebounds O -3.2 -> -0.6 | rebounds U -7.1 -> +0.3 | threes O -1.0 -> -0.5 | threes U -3.6 -> +0.5 |
RARE props (thin cells): steals O -9.0 -> -2.5 | steals U -10.6 -> -1.6 | stocks O -5.9 -> +2.0. (blocks O, turnovers, stocks U fall under the 300-leg display floor.)

Findings
- One map on the stationary baseline works over two full seasons including the warm 2025-26 months: every month improves, every bin is within +-0.2 pts, every volume/combo prop-side within ~1 pt.
- Honest residual: rare props (steals, stocks, blocks O, turnovers) remain 1.5-2.5 pts off in the top bin -> thin cells. NOT fixed with caps: next lever is granularity/pooling (family-level line-type pooling, per-app and per-minutes-tier features, finer K for rare family) — test every K value.

## 10. Next steps (running order)
1. Granularity round on the same walk-forward: ladder centre c, role/minutes tier, var_band, app, phase; K sweep (every value between and beyond); pooling for rare line types.
2. Daily refit (not monthly) + per-cell determinism test (same date rerun = identical numbers) + as-of leak test (no label with game_date >= target date in any fit).
3. Scrutiny battery: smooth ECE, per-cell z, per-app/prop/tier ROI + hit-rate, simulations.
4. Scoped recompute plan (calibration -> final_hp -> confidence refit -> confidence/score/edge/tier -> board_scored -> board_roi), shadow, validate, swap.

## 11. P6 granularity round 1 (run 46902003403, same 5,078,928 out-of-sample legs; script nba/research_calib_proto6.py loads once, runs named configs)
Workflow lesson: env values may only contain [A-Za-z0-9_.,:+-] (no ';' '/'), so configs are named inside the script (CP_RUNS=name,name).
| config | chain (levels after global) | K (global,...) | log-loss cal | Brier cal |
|---|---|---|---|---|
| P5 base | side > fam,side > prop,side > prop,side,line-type | 3000,1500,600,300,150 | .53759 | .18162 |
| kx2 | same | 6000,3000,1200,600,300 | .53759 | .18162 |
| kh | same | 1500,750,300,150,75 | .54844 (worse) | .18261 |
| famlt | side > fam,side > fam,side,lt > prop,side,lt | 3000,1500,600,300,150 | .53770 | .18168 |
| roleonly | ... > prop,side > prop,side,role | 3000,1500,600,300,150 | .53793 | .18174 |
| role | ... > prop,side,role > prop,side,role,lt | 3000,1500,600,300,200,100 | .54111 (worse) | .18209 |
| rolevar | ... role > role,var > role,var,lt | 3000,1500,600,300,200,100,60 | .53992 (worse) | .18222 |
Findings: (1) halving every K hurts a lot (.5484): thin cells overfit; doubling K changes nothing (.53759) -> P5's K sits on the flat part, direction of risk is too LITTLE shrinkage, never too much. (2) Adding role_tier / var_band as cell levels does NOT help log-loss (role .5411, rolevar .5399, roleonly .5379 vs .5376): player role is already priced inside baseline_hp, extra cells only add variance (worst in thin late months, e.g. 2026-06 .5449 vs .5361). (3) Pooling line type by family first (famlt) is equal on log-loss and moves rare props: steals O -1.7 pts (was -2.5), steals U -1.4 (was -1.6), stocks O +1.3 (was +2.0), blocks U -0.7, but stocks U -5.4 / turnovers U -7.5 / blocks O -3.1 stay thin (n_top 241-316 legs).
Next: deeper-level K sweep (role with high K 1200/600), kx4, rare-family pooling with a SHARED rare map (fewer, fatter cells), app and minutes-tier as features inside the map (shifts, not cells), then daily refit.
