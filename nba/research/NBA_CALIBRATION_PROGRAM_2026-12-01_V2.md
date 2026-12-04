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
Note: baseline_history.proj_min is NULL on ~79% of rows (8,406 of 10,635 on 2025-12-10), so a projected-minutes feature is not usable as a global feature; configs 'pm'/'pmfamlt' are in the script but are NOT run.

## 12. Production form of the winning design (to build after the K / pooling sweep) — DESIGN, nothing in production changed yet
Integration point (read from nba/build_final_hp.py lines 557-584): today `cal_shift` comes from the as-of per (prop, phase, band, side) table, then for 12 props the board-centred chain overwrites final_hp (L1 re-centre + L2 logistic).
Replacement = ONE function final_hp = sigmoid( map_cell( logit(baseline_hp), d ) ) where cell = deepest available of global > side > family,side > prop,side > prop,side,line-type and map_cell is the fitted hinge map (c0 + c1 z + 7 hinges + d + d z).
Stored as a dated, versioned tunable set: nba_score.calib_map_v1(as_of_date, level, cell_key, theta[11], n_train, k) — one row per cell per as-of date, written by a daily as-of job (P2B step) from labels with game_date < as_of_date ONLY.
Determinism rule (owner): build_final_hp for date D reads the set with the greatest as_of_date <= D and nothing else; the same date rerun reads the same rows -> identical numbers. If a number differs, the set (formula version) differs; every row carries formula_version.
Tests to pass before approval (each prints counts and a PASS/FAIL line):
 T1 determinism: refit set for 25 sampled dates twice -> theta identical to 1e-12; rebuild final_hp for those dates twice -> bit-identical.
 T2 as-of leak: for every as_of_date the max label date used < as_of_date; shuffle-test: permute labels dated >= as_of -> theta unchanged.
 T3 monotonicity: each cell map non-decreasing in z over [-6, 6] (report violations, never clip).
 T4 walk-forward accuracy: monthly log-loss, Brier, smooth ECE per prop x side x line type x role x app x phase; every cell with n>=300 inside its binomial 99.9% band after multiplicity correction.
 T5 bet-population: stated >= .65 gap by prop x side x app x tier within +-1.5 pts where n>=1000; rare props reported separately with their sample size.
 T6 ROI: board_roi hit-rate and ROI by tier/app before vs after on the same legs.
 T7 scoped recompute equivalence: recompute only changed props/dates on a shadow, diff against a full recompute of 10 sampled days -> zero differences.
 T8 simulation: draw outcomes from the calibrated probabilities, refit, recover the same map (no drift) on 200 simulated seasons.

## 13. P6 round 2 + audit results (2026-12-02 ~19:00 UTC)

Walk-forward, 2024-11..2026-06, n=5,078,928, baseline_hp input, no caps. Reference P5 (= base): ll_cal .53759.

| config | chain / K | ll_cal | brier_cal |
|---|---|---|---|
| base (P5) | side/fam,side/prop,side/prop,side,lt  K 3000,1500,600,300,150 | .53759 | .18162 |
| propk | prop-level K 1200 | .53759 | .18162 |
| kx4 | all K x4 | .53763 | .18165 |
| rolehi | + role level (K 1200/600) | .53770 | .18169 |
| noprop | fam,side,lt only (no prop level) | .53896 | .18198 |

Findings: the map is flat in K (x2, x4, prop-K identical); role cells add nothing; removing the prop level costs .0014 ll. DECISION: cmap1 chain/K stay as in calib_map_v1.py (global > side > fam,side > prop,side > prop,side,lt; K 3000,1500,600,300,150). One formula for every day, no per-day/range exceptions.

Audit (audit_calib_map_v1, 12 as-of dates, 5.2M rows): T2 as-of leak PASS (0.0 diff, all dates). T1 determinism FAILED at float noise (theta diff 6e-15..3e-12 when rows arrive shuffled): cause = ties in the sort key ordering identical-feature rows differently. Fix: sort key now includes d and won (total order). Re-audit pending. T3 monotonicity in z: 213-333 violations per date, worst -0.4..-0.9 pts of probability: reported, design decision pending (candidate: monotone-constrained hinge terms / isotonic projection applied identically to all cells - a formula change, not a patch).

## 14. cmap1 built, wired and wiring-checked (2026-12-02/03)
- Formula (calib_map_v1.py): final_hp = sigmoid(map_cell(logit(baseline_hp), d)); d = (line - L0)/sqrt(max(L0,1)); map = c0 + c1 z + 7 hinges (knots -3,-1.5,-.6,0,.6,1.5,3) + d + d z; hierarchy global > side > fam,side > prop,side > prop,side,lt, K 3000/1500/600/300/150, penalized Newton, NO caps. The T3 finding was resolved by a monotone projection applied identically to every cell (formula change, not a patch). Sort key total order fixed the T1 float noise.
- As-of rule: weekly sets; a Monday set is fitted on labels with game_date < Monday (MIN_TRAIN 100000); a day uses the set of the Monday on/before it; 109 sets stored in nba_score.calib_map_v1 (the stray future 12/07 set removed). Identity map only before the first set; after it build_final_hp REFUSES loudly if the as-of set is missing.
- Equivalence test (research_calib_equiv_v1.py): stored-vs-fresh theta <= 2e-13 (bar 1e-9, float noise only), scope and rerun exactly 0.
- Daily refresh: nba-calib-daily.yml (06:00 PT: extend board_std_line + cal_truth, then build the Monday set when missing) + a safety step in nba-p2b-slate.yml before final_hp.
- Input gap found and closed: board_std_line / cal_truth had stopped before the latest graded days; swap_extend_calib_inputs_v1.py (idempotent) extends them with the SAME code that built them.
- DB reads of the label history are windowed (10 days) with reconnect + retry (AdminShutdown / SSL EOF on long reads).
- WIRING CHECK (research_calib_wiring_v1.py, shadow replay of build_final_hp on 4 sampled days -> final_hp_v2 vs an independent application of the stored sets): first run FAILED on 4 of 6 days (max diff up to .43). Cause: the day build recomputed the standard line L0 from board_snapshots while the calibration was fitted on the stored board_std_line; ~0.6% of legs had a different L0. FIX (one standard line per day for every consumer): std_lines(date=) now reads board_std_line when the day exists and ensure_std_lines() freezes the day the first time it is priced (final_hp_board_cal.py, build_final_hp.py). After the fix: table-vs-live L0 differences 0 of 30,366 legs (2026-03-10), all 4 days PASS (max diff 5e-6 = stored rounding), and a second replay of 2026-03-10 gives an identical content hash (92fea3757e23).
- Still to do (in order): T4-T8 battery incl. rare-prop cells by data (no caps), scoped back-data recompute on the shadow store (calibration > final_hp > confidence refit > confidence/score/edge/tier > board_scored > board_roi), certification, swap with _old1130 backups, final results table.

## 15. Scrutiny battery on cmap1 and the cmap2 candidate (2026-12-03)
Same loader and apply as production: stored weekly as-of sets applied to every graded board leg (research_calib_battery_v1.py, 109 sets, 2024-11-04..2026-11-30, about 12.2M legs).
- cmap1: ll .57616 (raw .61067), Brier .19814, ECE40 .00514. Bet population (stated >= .65) Over side within about 0.5 pt in every bin; Under side within 0.6 pt except the top bin.
- Diagnosis of the Under side (research_calib_diag_v1.py): the Under tail (stated > .9) was 4.1 pts too high (n=29,142) and Under legs far above the standard line (d > 1) 3.8-4.1 pts too high at Underdog and Novig. Raw baseline was NOT off there, so the map bent the wrong way where the line sits far from L0 -> missing granularity in d, not a cap problem.
- Variants walk-forward (research_calib_variants_v1.py, 5 as-of dates x next 28 days, every variant fitted only on labels before its date): V0 cmap1 ll .56848; V1 tail knots +-2.25 no help; V2 d-hinges relu(d-1), relu(-d-1) and x z: ll .56796, Under pc>.9 gap -8.25 -> -1.89, Under d>1 -0.96 -> +0.13; V4 deepest K 75 clearly worse (.57298); V5 deepest K 600 .56794; V6 family-line-type level no help; V9 hinges + every K x2 best: ll .56772, Brier .19487, Over +0.07, Under -0.15, Under pc>.9 -1.82, Underdog Under +0.2, Novig -0.4; V8 hinges + K 600/600 .56776; V10 hinges + deepest K 1200 .56789.
- cmap2 = V9, separate module nba/calib_map_v2.py, table nba_score.calib_map_v2, 109 weekly sets, production stays cmap1 until certified. Full battery on cmap2: ll .57594, Brier .19815, ECE40 .00453 (cmap1 .00514); the flagged prop x side x line-type cells are 51 of 143 vs 52 (the per-cell z overstates because legs repeat across apps and lines).
- NOT a map problem (left to the confidence layer and the baseline rebuild): (a) Under legs at BetRivers, DraftKings, BetOnline and PrizePicks stay 7-12 pts short in every variant (app-specific selection, those apps' Unders are rare and sit where they disagree with the market); (b) steals and stocks bet-population gaps of 4-5 pts with the same sign on both sides in 2024-25 and 2025-26 but fine in 2026-10/11 -> baseline drift was TESTED AND REFUTED: production baseline_history vs the shadow replay (baseline_history_v2) on 8 days x (points, steals, stocks) = 24 day-prop pairs, 0.00000 mean and max difference, same recipe. The steals/stocks gap is therefore board composition and selection (2026-11 steals legs average p_more .27 vs .41-.49 in earlier months: a different mix of lines), to be handled by granularity in the map or the confidence layer, not by rebuilding the baseline.
- Found while mapping the confidence stage (fit_confidence_asof_batch.py, copy of build_confidence_v3 main()): the confidence refit still contains caps and fixed budgets (cell gate n>=300 and >=30 cells, 2000-leg minimum, separation tested only at the 5%/95% extremes, a 0.40 cap with redistribution, a 0.04 floor share, a 29-point budget; cells are prop x role_tier x rung_dist x kind, no app, no side). That conflicts with the standing no-caps rule, so the confidence refit stage must be redesigned on the same granularity principle (hierarchical shrinkage, app x side features) and tested, not just rerun. Not yet analysed: how confidence feeds score/edge/tier.
- Round 3 (same walk-forward, hinges on): K x2 ll .56772 | K x3 .56768 | K x4 .56770 -> flat plateau (differences 4e-5), K x2 kept, no value between x2 and x4 changes any gap by more than 0.3 pt. Adding a line-level bucket level (prop,side,floor(L0),line-type) was WORSE (.56812) and did not fix steals (Over -3.4, Under +4.7). Conclusion: no shrinkage or line-structure change in the map fixes the rare props; the missing information is a player feature. Round 4 RESULT: role_tier (baseline_history) as a cell level is WORSE and does not fix steals: V9 ll .56772 | V14 (prop,side,role,lt) .56852, steals Over -6.4 | V15 (family,side,role first) .56813, steals Over -6.4. Five granularity routes (tail knots, family line-type pooling, line-level bucket, K sweep x2..x4, role tier) are exhausted for steals/stocks; the monthly raw table shows steals were overconfident in 2024-25 and 2025-26 (raw .71-.73 vs real .58-.62) and fine from 2026-10, i.e. a level shift in time -> round 5 tested recency weighting (half-life 180 / 90 days, same hierarchy, no caps). Round 5 RESULT: no help (ll V9 .56772 | HL180 .56775 | HL90 .56799; steals Over -6.8 / -7.2 in the 5-window test). Reading it against the FULL two-year out-of-sample battery on cmap2: steals Over -1.80 (n=3,198, se .81), steals Under +0.68, stocks Over +0.15, stocks Under +2.74 (n=1,051, se 1.34), blocks and turnovers thin -> the +-5 gaps are a feature of the 5 short windows (n=2.4k), not of the history; over the whole history the rare props are within about 2 se. DECISION: the map is at its achievable optimum with the features available (prop, side, line vs standard line, baseline probability); cmap2 (V9) is the candidate to certify. Rare-prop residuals stay documented and are watched by the daily out-of-sample monitor, not capped.
- Open: app-level feature in the confidence refit (app x side); ROI/hit-rate tier tables (T6), scoped-recompute equivalence (T7), simulation (T8).

## 16. Scoped back-data recompute on the shadow store with cmap2 (2026-12-03)
- build_final_hp.py now takes FE_CMAP_VER (1 = production default, 2 = calib_map_v2 / table calib_map_v2 / label cmap2); passed through the replay workflow `env` input. Production daily workflows stay on cmap1 until certification.
- WIRING CHECK v2 (research_calib_wiring_v2.py; WC_MOD/WC_TAB/WC_LABEL): 2026-03-10 replay -> 31,092 rows all cmap2, max diff vs independent application of the stored cmap2 set 5.0e-6 (stored rounding), hash dec80fe61106 PASS; second replay of the same day identical.
- Shadow baseline filled: baseline_history_v2 had only 8 sample days; production baseline_history == shadow on all 8 days (0 difference, same recipe), calibration never touches the baseline, so the remaining days were copied (466 days, 13,426,693 rows, equal to production). Method note: a NOT EXISTS anti-join against the growing table stalled (no index on game_date); copy by explicit date ranges instead.
- final_hp replay with FE_CMAP_VER=2 over 2024-11-04..2026-12-02 (three parallel jobs): 451 days complete, 7.02M cmap2 rows + 1.12M 'asof'-chain rows (the non-family props, same as production). The 13 days 2024-10-22..11-03 have no as-of set (nothing to train on) and stay on the production early chain. final_hp does not read availability_delta.
- availability_delta replay done (336 of 337 production days in delta_v2).
- Confidence refit on cmap2 final_hp (fit_confidence_asof_batch.py via swap_fit_confidence_asof.py, CB_STORE=v2). Two findings: (1) the batch driver did not set `jit = off` (the original builder does, after the 2026-10-21 JIT pathology): the board_tiers_v2 aggregate ran 55+ min instead of ~1; fixed. (2) PROBE 2026-03-09..11 (5.8M graded legs before each cutoff): with the calibrated final_hp NO factor separates the realised |gap| at the 5%/95% extremes, so every factor falls to the floor share and the 'fit' is the constant definition (complete/prov/depth/role/vol/exp/books/agree 0.8788 points each, time 8.79, phase 13.18; sum 29). This is the same outcome the 2026-11-21 note recorded for the honest store: once final_hp is calibrated, a measured-gap deduction model has nothing to measure, and what remains in the formula (the 0.40 cap, the 0.04 floor share, the 29-point budget) are constants. Confidence is therefore a DEFINITION of data gaps, not a calibrated quantity; whether and how it should enter score/edge/tier is an owner decision to be presented with numbers (options table) after the tier/ROI tables are built. All 760 daily cutoffs are being written to confidence_model_v2 in four parallel jobs.
- Because board scoring takes each leg's confidence/score/edge from final_hp's stored columns, final_hp must be replayed a second time after the confidence sets exist (values unchanged, confidence/score/edge/tier updated), then board_scored, then board_roi.

## 17. Pass-2, board and ROI on the shadow store (2026-12-03, PT afternoon)
- Pass-2 final_hp replay (FE_CMAP_VER=2) finished: 0 cmap2 dates pending; 453 cmap2 days in final_hp_v2.
- board_scored_v2 (score_board_legs, FE_CMAP_VER=2): 453 days = production's 453. Lesson: the first 2026-01-01:2026-12-02 launch silently wrote nothing for the 42 current-season days (2026-10-20..12-02); a dedicated rerun for that range filled them. After any replay, compare distinct game_date counts with production before moving on.
- board_roi_v2 (nba-replay-roi.yml, store v2, three chunks): 453 days, 2,300,381 rows.
- T6 (ROI and hit rate by tier and app, before = production board_scored/board_roi, after = cmap2 v2 tables): outcomes come from nba_market.board_outcomes joined through nba_ref.player_name_map (the same grading the confidence refit uses). The first join (norm_name per row over ~8M rows) ran 25+ min; build the name map once on distinct player names and join on it (nba_score._t6_names, _t6_graded are scratch tables, drop after the tables are delivered).
- Same-day check on 2026-12-03: today's live slips use cmap1 production; the cmap2 numbers are shadow only until certification.

## 18. CERTIFICATION RUN LOG (started 2026-12-03 16:40 PT, per the owner's 15:56 request: validate before anything else)
Tool: nba/audit_state_hash_v2.py (read-only; md5 per day per layer; AH_COLS = per-column; AH_ALL = every day, core final_hp columns, monthly hashes).
- WIRING CHECK v2 (research_calib_wiring_v2.py, cmap2): 9 of 9 sampled days with a board PASS (2025-02-12, 04-09, 05-14, 10-28, 12-23, 2026-01-20, 04-14, 10-27, 11-24, 11-30 counted from two runs): every row cmap2, no other chain, max diff 5.0e-06 (stored rounding). 2024-12-18 and 2026-02-17/18 have no board (0 rows) - empty days, not failures.
- RERUN IDENTITY, first pass (18 sampled days, replay final_hp -> board -> board_roi on the shadow store): board_scored and board_roi hashes IDENTICAL before/after on every comparable day; final_hp hash DIFFERED on all comparable days. Per-column test (2026-11-24, 2025-11-18): final_hp, cal_shift, confidence, score, edge, cal_chain, baseline_hp identical; ONLY conf_tier differs. A second replay of an already replayed day is identical in every column.
- ROOT CAUSE conf_tier: production has no classification_config 'final_hp_conf_cuts' row, so the tier cutpoints come from the leg distribution on record and move with the population (diagnostic column only: no selection, score or edge reads it; board_scored.tier is NULL). That violates 'one formula for every date'. FIX: three FIXED cutpoints = quartiles of confidence over the whole one-formula store (453 days, 8,623,730 legs): 0.913 / 0.9253 / 0.9396, passed as FE_CONF_CUTS in every replay (live config row to be written at the swap). Proven: replays with the fixed cuts give an identical conf_tier twice in a row (2025-11-18 md5 e5a0a80c both times).
- NOTE: tier is cut on unrounded confidence; the stored confidence has 4 decimals, so a SQL re-derivation from the stored column disagrees on ~0.07% of legs near a cut - conf_tier must be produced by the replay, not re-derived.
- FULL-HISTORY RERUN IDENTITY: PASS (2026-12-03 20:05 PT). All 453 days replayed (two days silently skipped by the chunks, 2024-11-04 and 2025-10-21, were replayed separately; always compare day counts). 'allpost' monthly md5 equals 'allpre' in all 20 months, same day and row counts (e.g. 2024-11 25 days 527,796 rows b51a94b8; 2026-12 2 days 64,570 rows 376e0d59). Method: 'allpre' monthly hashes taken for all 453 days (core columns, conf_tier excluded), then final_hp replayed over everything with FE_CONF_CUTS in three season chunks, then 'allpost' compared month by month. Pre hashes: 2024-11 b51a94b8, 2024-12 3db351e8, 2025-01 b05d81be, 02 e779dfa1, 03 5e6eab4d, 04 2f7edc80, 05 dec22c7f, 06 d5fdbc19, 10 b4eb41e7, 11 83eafc0e, 12 ae61b0bf, 2026-01 9279892c, 02 d5543223, 03 43101ab6, 04 053b063c, 05 8b8dc00d, 06 937f140a, 10 992678cf, 11 b6508576, 12 376e0d59.
- BASELINE IDENTITY (audit_baseline_identity_v2.py, 2026-12-03 18:31 PT): baseline_history (production) vs baseline_history_v2 (shadow), all 466 days 2024-10-22..2026-12-02, md5 over key + every value column: 465 days BYTE-IDENTICAL. The one different day, 2026-12-02, is a retention effect, not a formula difference: production now holds 45,025 rows (trimmed after the day settled), shadow holds the full 115,272 of the same build (same loaded_at); all 45,025 production rows exist in shadow with identical anchor/p_more/p_less/p_raw. VERDICT PASS (classification/baseline layer is one formula on every day).
- calib_map_v2 own audit (audit_calib_map_v2.py: T1 determinism, T2 as-of leak, T3 monotone incl. d=+-2): first run died (AdminShutdown: the server terminated the session during the 15-minute data load while three replay chunks were writing); to be rerun when the replays finish.
- LESSON: the research workflow cannot write tables (printing only); log greps repeat lines three times, so print compact aggregates. Long sessions can be terminated by the server: reconnect per chunk.
- OWNER REQUEST 2026-12-03 15:56 PT: do NOT jump ahead (T6 tables were premature). The recalibration, formula and back data exist but must be VALIDATED and CERTIFIED first: calibrated to a trustworthy point, the same formula for every day, rerun of any day gives identical numbers, across ALL pipelines (classification/baseline, final hp, confidence, per-leg hit rate and ROI, final score and everything they depend on). Re-check logs/docs against his earlier decisions, report DONE / MISSING with time estimates. Strategies and slips start only when he gives the coordinates.
- Status at that point. DONE: cmap2 formula and 109 weekly sets; shadow back data final_hp (2 passes), availability_delta, confidence sets, board_scored_v2 (453 days), board_roi_v2 (453 days); wiring check on 1 day; cmap1 audits (leak, determinism, equivalence). MISSING (certification): same-day rerun identity on many days for every stage; wiring check on many days; calib_map_v2 own T1/T2/T3 audit; T7; T8; as-of leak audit incl. confidence sets; baseline identity over full history; live-vs-replay zero-drift test; early 13 days and non-family props still on older chains (one-formula violation to resolve); app x side Under gap (7-14 pts at PrizePicks/Sleeper/Fliff in the T6 tables); confidence layer definition decision; scratch tables _t6_* to drop.
- Operations note (owner rule): the owner presses Submit himself; Claude fills legs and the stake only. On 2026-12-03 a keypad automation click on Fliff hit Submit and entered a 3-pick slip. Never use generic last-button clicks on a Fliff keypad; stop at a filled cart.
