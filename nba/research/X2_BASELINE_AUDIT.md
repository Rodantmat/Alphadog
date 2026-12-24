# X2 BASELINE AUDIT (read-only, 2026-12-23)

Scope: coverage, code path, flattening steps, skill. "M" = measured here, "I" = inferred from code, "NV" = not verified.

## 0. Headline
- The baseline is NOT mainly missing players. `nba_score.baseline_history` covers 95-98% of players who played (M). `final_hp` is the thin one (65-70% of players, 80-83% of minutes) because it is board-scoped (M).
- Past days of `baseline_history` are pruned to posted rungs, so history is no longer board-agnostic (M + code). Day-of it is full (2026-12-23: ~380 players, points 16-29 lines each) (M).
- Stage-1 cell replacement erases most player-level information in the probability (M). The later LL0 layer adds back a per-player tilt.
- On PrizePicks regular lines NO number tested has skill: baseline, final, L5 avg, L15 avg, L15 hit rate all correlate ~0.00 with the result (M). Un-flattening alone will not create skill at the standard line.

## 1. Coverage
12 sampled dates per season (11 for 2026-27), players with min>0 (M):

| season | played | final_hp players | final_hp minutes | baseline_history players | baseline_history minutes |
|---|---|---|---|---|---|
| 2024-25 | 2047 | 65.3% | 80.2% | 96.7% | 98.5% |
| 2025-26 | 2247 | 70.3% | 83.3% | 97.6% | 98.3% |
| 2026-27 | 2080 | 66.8% | 81.2% | 95.4% | 97.4% |

By minutes, 9 sampled dates, % of players present in final_hp (baseline_history):

| minutes | 2024-25 | 2025-26 | 2026-27 |
|---|---|---|---|
| 30+ | 92 (100) | 97 (99) | 98 (100) |
| 24-30 | 89 (100) | 90 (98) | 94 (100) |
| 15-24 | 55 (97) | 72 (98) | 59 (97) |
| 8-15 | 28 (95) | 40 (97) | 35 (96) |
| <8 | 4 (85) | 6 (100) | 13 (85) |

- Props. baseline_history: ~28 props and ~46 prop-period pairs (FULL, H1, H2, Q1, Q4). No Q2/Q3 (M). Combo periods only pra Q1/H1. final_hp: 20 props in 2024-25/2025-26 (no period, double/triple double, personal fouls, two-pointers), 32 this season (M on sample dates).
- 2026-01-09: final_hp 169 players, 2,462 player-prop pairs, 32,284 rows. baseline_history 257 players, 8,052 player-prop-period pairs, 60,457 rows (208 played) (M).
- Anchor = floor(projected mean)+0.5 (classification_ladder_v12.py, `d["anchor"]`). The ladder is centred on the projection, never a posted line. One anchor per player-prop-day (M).
- Players with no app line: present day-of. After the prune they survive only for props no board carried (e.g. 2026-01-09 points FULL 167 players vs points H1 237) (M). Code: prune_baseline_to_board.py:3-27, load_baseline_history.py (HISTORY_SCOPE default "board"), LOAD_PRUNE in load_baseline_ladder.py:~99-113.

### nba_score table families
| table | what it is |
|---|---|
| baseline_history (9.0 GB) | the baseline store, live and back data |
| baseline_history_h | 15-prop array-form "honest tier" side build (research_honest_history_build.py) |
| final_hp | board-scoped calibrated legs; engines read it |
| final_hp_derived | rungs beyond certified depth and whole-number neighbours |
| final_hp_all, final_hp_all_v2 | views (0 bytes) unioning the above |
| final_hp_v2_pre* | pre-change backups (I, from names) |
| board_scored (10 GB) | day-of record per app leg (score_board_legs.py) |
| board_hp, board_hp_tunables | board-centred experiment (build_board_hp.py) (I) |
| board_true_hp | model vs market "true" hp per leg (I, from columns) |
| leg_card_v2, board_roi | per-app leg ROI cards |
| prop_lane | small config table, 37 rows (NV) |
| _pf_*, _lr_* | scratch / research copies (I) |

## 2. How the number is built
Live: build_baseline_ladder.py string-patches nba/backtest/classification_ladder_v12.py (v12 below), builds virtual rows for the slate, then load_baseline_ladder.py applies LL0 and loads. Back data 2024-25/2025-26: same per-date builder and loader, loaded 2026-12-01..12 (recipe label "production patches"; M). final_hp: build_final_hp.py.

### Inputs (v12)
- Box scores: current season plus two previous. Minutes = mean of last 20 "competitive" games (margin<15, PF<6), carried across seasons, team-change reset after 5 games (v12:240-260).
- Minutes adjustments: blowout mix from the market spread, role-tier median multiplier, return ramp (v12:389-405); teammate-OUT with/without multiplier from the 09:00 ET injury report, clip 0.75-1.4 (build_baseline_ladder.py:~200-222).
- Rate: per-36 EWMA (alpha 0.08-0.15), shrunk to own rate-tier mean (v12:~463-495).
- Factors: opponent 15-game profile, pace, market implied totals, home, back-to-back, fit on TRAIN, clip +-0.35 log (v12:300-375, ~505-516). Season-phase ratio; band ratio cells (rebounds only by default).
- Distribution: NB (zero-adjusted for rare props), Normal when mean>=10 for "auto" props, compound for threes/FTM (v12:~605-622).

Note on the owner's definition: the baseline already uses market spread/total, injury report and, in LL0, rolling signals. It is player-board-agnostic but not market- or daily-agnostic.

Missing: starter/bench status and projected lineups, any short-window minutes weighting, rotation/depth-chart role change beyond the with/without multiplier, rest beyond back-to-back, on/off usage redistribution on rate (only minutes move), positional/defender matchup, foul risk, per-player distribution shape (I).

### Flattening / shrink steps
| # | step | file:line | size |
|---|---|---|---|
| 1 | Cell REPLACEMENT: p = (n*cell + 300*p)/(n+300), chained over (band,rung), (band,role,rung), (tier,role,rung); cells need n>=300, so each level gives the cell >=50%. Not for threes, blocks, steals, ftm | v12:~634-650 | LARGEST. M: 2026-12-13..20 offset 0, within-cell sd of p_raw .018 (points/reb/ast) against .055-.078 total; 11 STARTER rebounders with anchor 4.5 on 12-18 had 2 distinct pre-LL0 values despite rate36 5.0-6.8 |
| 2 | anchor = floor(mean)+0.5 discards the fraction; cells are keyed by offset from it | v12:~566 | I: proj 1.05 and 1.95 get the same line and nearly the same p |
| 3 | rate shrink (n*rate + k*tier_prior)/(n+k); n <= games this season + 8; k points 25, reb 40, blocks 50, FTM 60, TOV 95, PF 100, steals 125 | v12:~493-495 | prior weight at n=30: points 45%, reb 57%, steals 81%. Damped because the prior is the player's own tier (I) |
| 4 | dispersion prior blend (k=10, IoD clip 1-8), variance inflated (1+1/n) | v12:~518-529 | small to moderate (I) |
| 5 | factor multiplier clip +-0.35 log | v12:~514 | rarely binds (I) |
| 6 | early-season ceiling min(.99-.30*exp(-n/25)) on parametric p | v12:~620 | .79 at n=10, .90 at n=30; mostly overwritten by step 1. The Wilson clip at v12:~622-626 is effectively a no-op |
| 7 | monthly Platt per (prop, band, role, rung); skipped if max move >.15 | v12:~675-693 | M: mean abs move p_raw to p_more .02-.04 (mixed with step 8) |
| 8 | LL0 mix (load time): logit(p)+beta*x from rolling rates. Adds spread, does not flatten | load_baseline_ladder.py:118-145, baseline_mix_layer.py | M: the main source of player differences within a cell |
| 9 | as-of calibration shift by (prop, phase, baseline band, side), shrink n/(n+400) | build_final_hp.py:208-240; build_asof_calibration.py:140 | only for legs not using cmap |
| 10 | cmap3 map on logit(baseline) and line-minus-standard-line, ridge K 6000..300 toward parents, isotonic | calib_map_v2.py:19, calib_map_v3.py; build_final_hp.py:~610-640 | LARGEST on final: points sd .134 -> .012 (section 3) |
| 11 | pl1 per-prop layer and rc1 offsets (points, pra, pts_ast, pts_reb; p clipped .02-.98) | build_final_hp.py:~649-670; prop_layer_v1.py; recal_layer_v1.py | small (I) |
| 12 | confidence / score: confidence floor-and-cap, score | build_final_hp.py:85-96 | no effect on probability; score = final_hp*100 on all sampled rows (M) |

Uses of posted lines/market: baseline uses spread and total only, not prop lines. final_hp uses the board standard line L0 (PrizePicks window snapshot, else latest; else median of other books) in cmap3 (final_hp_board_cal.py:206-235). cal_chain "_nostd" = no standard line, identity.

Intentional flattening? Steps 1 and 10 are deliberate calibration choices. Step 10 is the honest consequence of a baseline with zero slope at the standard line. Step 1 is a design choice that throws away player information.

### Leak and consistency risks
- Per-date replay truncates box scores to < as-of date, so the monthly-tier, league-mean and implied-median look-aheads in honest_recipe.py do not apply to that path (I). They DO apply if history is ever built with build_baseline_history.py, which does not import the honest patches (code).
- Hyper-parameters (alpha, k_stab, BAND_RATIO fit on 2024-25, lambdas, LL0 signal set, cmap chain/K, pl1 cells) were chosen on the same seasons the history is judged on: back-data results are optimistic (I).
- L0 falls back to the latest snapshot when no window snapshot exists: possible late-line information in back data (I, share NV).
- One store, mixed formulas: 2026-27 holds both "HONEST" and non-honest recipe labels (M); LL0 is inactive for months without coefficients (early 2024-25) (M); pre-cmap days are identity.
- LL0, rc1 and calibration coefficients are trained on strictly earlier months (code headers; LL0 loop checked for beta, C/D schemes not fully read).
- Morning timing of nba_data market spread files: NV.

## 3. 2026-27 PrizePicks standard lines, baseline_hp -> final_hp (M, 10-20..12-22)
| prop | side | n | base mean/sd | final mean/sd | mean abs shift (logit) | hit | corr base | corr final | chain |
|---|---|---|---|---|---|---|---|---|---|
| points | Over | 5314 | .460/.134 | .488/.012 | .455 | .485 | .003 | .008 | cmap3+rc1 |
| rebounds | Over | 2641 | .435/.140 | .469/.025 | .430 | .469 | .006 | .009 | cmap3+pl1 |
| assists | Over | 1704 | .465/.142 | .477/.031 | .400 | .496 | .000 | -.014 | cmap3+pl1 |
| pra | Over | 5452 | .443/.143 | .479/.010 | .487 | .482 | -.004 | -.016 | cmap3+rc1 |
| pts_reb | Over | 5080 | .436/.138 | .480/.010 | .473 | .476 | .010 | .014 | cmap3+rc1 |
| pts_ast | Over | 4440 | .437/.146 | .484/.012 | .518 | .481 | .007 | .005 | cmap3+rc1 |
| reb_ast | Over | 2967 | .430/.138 | .474/.014 | .460 | .482 | .008 | .010 | cmap3+pl1 |
| threes_made | Over | 1483 | .449/.136 | .473/.059 | .314 | .515 | .006 | .006 | cmap3+pl1 |
| fantasy_score | Over | 2667 | .438/.126 | .451/.037 | .378 | .484 | -.002 | -.010 | cmap3+pl1 |
Under rows mirror these (fantasy_score Under: .562 -> .522, hit .510).

Both sides pooled, by baseline bucket:
| baseline | n | base | final | hit |
|---|---|---|---|---|
| <.25 | 3003 | .189 | .458 | .483 |
| .25-.35 | 6459 | .307 | .472 | .492 |
| .35-.45 | 12028 | .404 | .484 | .491 |
| .45-.55 | 15494 | .500 | .499 | .500 |
| .55-.65 | 11985 | .596 | .514 | .508 |
| .65-.75 | 6388 | .693 | .526 | .508 |
| .75+ | 2975 | .811 | .539 | .517 |

## 4. Why no skill at the standard line (M)
2026-27 (anchor vs PrizePicks line):
| prop | n | MAE anchor | MAE line | anchor bias | proj-minutes MAE | corr(anchor-line, over) |
|---|---|---|---|---|---|---|
| points | 5035 | 5.26 | 4.93 | -0.41 | 4.63 | .011 |
| rebounds | 2493 | 2.17 | 2.02 | -0.36 | 4.72 | -.001 |
| assists | 1625 | 1.73 | 1.62 | -0.25 | 4.40 | .017 |
| pra | 5234 | 6.66 | 6.15 | -0.78 | - | .011 |
| threes | 1407 | 1.24 | 1.16 | -0.14 | 4.49 | .019 |

- 2026-01-05..02-10: same picture (corr p vs over .002-.039). Projected minutes are WORSE than a plain last-5 average (points rows 4.60 vs 4.46 MAE).
- 2026-11-01..12-22: corr with over for L5-line, L15-line, L15 hit rate is -.014..+.025 for points, rebounds, assists. The line's MAE beats L5, L15 and median.
- Reading (I): the standard line already prices everything box scores say. The model is under-projected and noisier than the line, so where it disagrees strongly it is mostly its own error.

## 5. What would change something (proposals, untested)
1. Keep the baseline unpruned (or keep compact arrays for all players, as baseline_history_h does) so it can be graded on all outcomes, and judge it against actual box scores, not only posted lines.
2. Replace cell replacement with a level shift (the existing shift mode) for points, rebounds, assists; test log-loss at all offsets.
3. Minutes model: recency weighting, starter flag, lineup/injury role change; target beating last-5 MAE first. Remove the under-projection bias.
4. Keep centre = continuous mean (do not floor).
5. Skill versus the line, if any, has to come from information the line may not yet hold (late injury/lineup news, cross-book price differences). Test those directly.

## Not verified
Full-season coverage (sampled dates only); prop_lane content; board_hp/board_true_hp semantics; whether FE_PROP_LAYER / FE_SCORE_MODE are set in each workflow (inferred from cal_chain and score values); market spread snapshot timing; LL0 C/D training windows line by line; BAND/platt effects separately.
