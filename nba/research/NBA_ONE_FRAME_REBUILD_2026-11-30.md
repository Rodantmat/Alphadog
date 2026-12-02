# NBA ONE FRAME REBUILD (started 2026-11-30 21:01 PT) - the working document

READ THIS FIRST before touching baseline, final HP, final score, confidence, leg ROI, hit rate or their back data. Update it after every step.
Companion files (same folder): NBA_PARITY_AUDIT_2026-11-30.md (stored-table checks), NBA_PIPELINE_MAP_AND_REPLAY_TEST_2026-11-30.md
(the daily pipeline, step by step; its section 4 sample used the honest recipe against production and is superseded by section 2 here).
Older design record: nba/NBA_HONEST_REBUILD.md sections 8au / 8av (2026-11-20/21) and "ONE FRAME FOR RESEARCH AND PRODUCTION" (2026-11-27).

## 0. Owner instructions (verbatim intent)
- 2026-11-30 20:29 PT: the same pipeline must reproduce the stored numbers of recent live days with ZERO drift; check that back data exists for every day.
- 2026-11-30 21:01 PT: first understand if there are issues with ROI, hit rate and final score logics; fix them; if live is fine keep it.
  Then replicate the proper logic to every single day and re-run the full back data with the same formulas - one trustworthy set once and for all.
  Document and read the documentation so nothing drifts. Do it now; done, validated and verified.
- Standing (2026-11-20 20:58 PT): "run the same formula for every single day ... homogeneous throughout the whole dataset and back data".
- Standing (2026-11-27): ONE FRAME for research and production - approved plan: production builders switch to the honest recipe so live = the replayed store.

## 1. Facts proven on 2026-11-30 (production code, live days 11-24, 11-25, 11-27, 11-28, 11-29)
| test | how | result |
|---|---|---|
| baseline ladder | nba-parity-replay.yml (source=exact: nba/data restored from that day's "NBA P2B inputs" commit; same env as P2B; honest=0) vs the ladder P2B committed | 11-24 30,283 / 11-27 106,563 / 11-28 52,502 rungs IDENTICAL (11-25, 11-29 running at the time of writing) |
| final HP, score, edge, confidence, cal shift, chain, conf tier | audit_parity_final_hp.py: current build_final_hp.py, model state from model_params_history for the date, writes only nba_score._pf_final_hp | 128,518 legs, 5 days, IDENTICAL; final_hp_derived routed rows identical |
| real hit rate (grading) | board_outcomes leg_result vs stat_actual / line | 131,401 graded legs, 0 wrong (double-double Yes/No stored as line -1, graded correctly) |
| leg ROI, estimated hit rate, ROI-aware score | nba-parity-roi.yml: the worker's own roiSnapshot() (nba/main_ui/board.js) into nba_score._pf_board_roi | uncapped: differs 11-24..11-27 (inputs grew after P3); PF_ASOF=1 (inputs capped at the stored snapshot time): every common leg identical to 1e-9 on all 5 days |
Last change to scoring code before these days: 2026-11-21 18:14 PT (score_board_legs one confidence). Code in use = code of those days.

## 2. Issues found in the live logic (and the decision for each)
| # | issue | evidence | decision |
|---|---|---|---|
| I1 | Production baseline is NOT the formula of the back data | back seasons were built by the batch harness (leaky month-end tier, NBA_HONEST_REBUILD 8/8e); live runs the day builder with BT_HONEST=0; the replayed store (_v2) runs the day builder with BT_HONEST=1 | switch live to BT_HONEST=1 (approved 2026-11-27); back data = the _v2 replay of the same builder |
| I2 | Confidence model refit every morning and jumps | model_params_history: the factor carrying the ~9-point deduction flips role -> books/depth (10-23) -> time (11-05) -> completeness (11-19); scores move 5-8 points with no code change | fixed confidence definition (classification_config confidence_fixed, decided 2026-11-21, NBA_HONEST_REBUILD 8av); the _v2 store already uses it |
| I3 | board_scored vs final_hp disagree on confidence / score for the same leg | live era: confidence lower by ~0.045, score ~8 pts on ~99% of legs; history 6-8 pts of probability (two calibration chains) | one store: board_scored takes final_hp's confidence under the honest recipe (score_board_legs, 2026-11-21) - turns on with I1 |
| I4 | Back final_hp mixes calibration states | final_hp cal_chain: board / asof / NULL (1.1M unlabelled rows) | _v2 store: board-centred chain refit as of every date on every graded leg (BC_TRAIN_SRC=outcomes) |
| I5 | Production board-centred tunables frozen at 2026-10-23 | final_hp_board_cal max as_of 2026-10-23 while _v2 has one set per date to 2026-11-27 | add a daily fit step (P2B, before final_hp) so live = the store's rule |
| I6 | Leg ROI snapshot reads the LATEST row of growing tables | PP payout-map runs, app snapshots, UD flags, tier rows added after P3 change kinds / prices on replay | live behaviour kept (it reads at P3 time); every replay caps those reads at the live snapshot time (replay_board_roi.mjs) |
| I7 | board_roi keeps rows of an earlier same-day snapshot | 11-28: 103 legs, 11-29: 24 legs written by the first P3 pass, not by the second (upsert, no delete) | keep: those are the legs' pre-tip values; documented |
| I8 | No ROI / estimated hit rate on back data | board_roi starts 2026-11-11 | build board_roi_v2 for every date with the worker's own code |
| I9 | Two days missing everywhere | 2024-12-14 and 2025-12-13 (NBA Cup semifinals, 2 games each): no baseline / final_hp / board_scored in production or _v2 | replay them into _v2 |
| I10 | Live slip engine month models train on _v2 history but score live legs on production numbers | final_live.py / research_leg_model_h.py read _v2 for training; live_frame reads production board_scored | closed by I1 (one store) |
| I11 | Five _v2 board-centred sets fitted on the WRONG training source | final_hp_board_cal_v2 rows built 2026-11-28 08:22 (as_of 11-22, 11-23, 11-24, 11-25, 11-27) have n_train 852,365 (tier_map default) vs 5.9M for the 11-21 batch (BC_TRAIN_SRC=outcomes); FP_V2 replay moves final_hp on 11-24 / 11-27 (median 0.85 / 0.67 pts) | refit every date in ONE run with BC_TRAIN_SRC=outcomes, then rebuild final_hp / board / ROI for every date |
| I12 | _v2 confidence definition overwritten | confidence_model_v2 refit 2026-11-28 08:19 (deductions 0.9..9.06, separation > 0); the fixed definition (2.9 per missing item, base 99, floor 55; NBA_HONEST_REBUILD 8av) is what priced the stored _v2 rows: restored 2026-11-30 21:40 PT (backup nba_score._bk_confidence_model_v2_20261130) and the replay reproduces stored confidence and score exactly (FP_V2 on 2024-11-15, 2025-11-20, 2026-11-10: score median move 0.00, top-50 50/50) | keep the fixed definition; classification_config confidence_fixed at the switch so no refit can overwrite it again |
| N1 | conf_tier in _v2 does not follow the confidence order (all tiers span 0.868..) | final_hp_v2 2025-01 | diagnostic only (no selection reads conf_tier per build_final_hp); check after FP_V2 audit |
Final score arithmetic (score_and_edge) and grading: no issue (proven identical everywhere).

## 3. The one formula (what every day, past and future, is computed with)
- Baseline: nba/baseline/build_baseline_ladder.py + build_combos_ladder.py + build_periods_ladder.py (classification_ladder_v12 + production patches) with BT_HONEST=1 (honest_recipe.py: day-by-day tier, TRAIN-season league means and implied total, AS20 roster rule). Live: day-of inputs; past dates: BT_REPLAY=1 with the season backfill files.
- Final HP: nba/build_final_hp.py: as-of ladder calibration (ladder_calibration_asof, refit each morning on legs before the date) + board-centred chain (final_hp_board_cal, one set per as-of date, BC_TRAIN_SRC=outcomes) + market term (rung_market) + FIXED confidence (confidence_fixed) + fixed tier cuts 0.9069 / 0.9134 / 0.919 (final_hp_conf_cuts) + score_and_edge (CONF_NEUTRAL 0.85, lift 0.50, drop 0.35, break-even 0.560).
- Board: nba/score_board_legs.py: every app's leg takes final_hp's own number and confidence where final_hp holds the leg; the chain otherwise.
- Leg ROI / estimated hit rate / ROI score: nba/main_ui/roi.js + board.js roiSnapshot (calibration nba_score._mf_study_fs, kappa / price weights ROI_DEFAULT, roiScore w 0.45). Note: _mf_study_fs was fitted on 2024-25 / 2025-26 PrizePicks legs, so on those seasons the hit-rate correction is in-sample (same formula, documented).
- Real hit rate: nba_market.board_outcomes (P2A grader), unchanged.

## 4. Execution plan and status (update every step)
| step | what | status |
|---|---|---|
| S1 | prove live code reproduces live days (section 1) | DONE: baseline 11-24, 11-25, 11-27, 11-28 IDENTICAL (11-29 running) |
| S2 | prove the _v2 store reproduces from the builders: baseline (nba-parity-replay source=current honest=1 compare=v2, 5 dates over 3 seasons); final_hp (audit_formula_parity FP_V2=1, 9 dates) | final_hp: final_hp identical on every history date (median 0.00, >1 pt 0%); score moved ~3 pts until I12 fixed, then 0.00; 11-24 / 11-27 moved (I11). Baseline: RUNNING |
| S2b | full downstream rerun of the store, ONE run per step, every date 2024-10-22 .. 2026-11-30 (fixes I11, adds I9 days): board_cal (BC_TRAIN_SRC=outcomes) -> final_hp for the 5 new dates -> asof_cal (all seasons) -> final_hp all dates (FE_CONF_CUTS=0.9069,0.9134,0.919) -> delta -> board -> ROI | waits S4 |
| S3 | live-vs-replay input gap for the one formula: day-of inputs honest=1 vs _v2 (nba-parity-replay source=exact honest=1 compare=v2, 11-24, 11-27) | RUNNING |
| S4 | fill _v2 baseline 11-28, 11-29, 11-30, 2024-12-14, 2025-12-13 (nba-replay-baseline honest=1) | RUNNING |
| S5 | _v2 downstream for those dates (nba-replay-downstream: board_cal, asof_cal, final_hp, delta, board) | waits S4 |
| S6 | board_roi_v2 for every date (nba-replay-roi.yml); tool check first: store=prod 11-11..11-29 vs production board_roi | tool check DONE: 11-24..11-29 identical on every common leg; 11-14, 11-16, 11-19, 11-23 0-1 legs differ; 11-17, 11-18, 11-20..11-22 76-114 legs (0.5-1%) differ - inputs of those days not capturable as-of (the cap is the day's last ROI write; earlier reads saw fewer rows); 11-11..11-13 differ more (board code changed 11-18: PrizePicks kind flag) |
| S7 | switch: confidence_fixed + final_hp_conf_cuts rows; honest_recipe DEFAULT 1; P2B daily board-cal fit step; swap tables (switch_formula_v2.py + board_roi); compatibility views <name>_v2 for research readers | waits S2-S6 |
| S8 | validate after switch: next P2A / P2B / P3 on the one formula; replay that day = stored (zero drift) | waits S7 |

## 5. CLEAN SLATE (owner 2026-11-30 21:34 PT: "the correct way is re run everything for every day again, fresh and reliable clean slate")
- 21:45 PT: every store table renamed to <name>_v2bk1130 (kept, nothing deleted) and recreated EMPTY with the same structure: baseline_history_v2, final_hp_v2,
  final_hp_derived_v2, board_scored_v2, ladder_calibration_asof_v2, final_hp_board_cal_v2, confidence_model_v2, availability_delta_v2, board_roi_v2;
  view final_hp_all_v2 re-created on the new tables. confidence_model_v2 holds ONLY the fixed definition (10 factors x 2.9, base 99, floor 55).
- Obsolete runs cancelled (stray board-cal 46583403841, replays 46580532055 / 46580539934); its orphan DB query terminated.
- 21:50 PT: baseline for ALL 464 slate dates 2024-10-22 .. 2026-11-30 dispatched: nba-replay-baseline.yml honest=1, 40 runs of 11-12 dates
  (date lists: nba/research/one_frame_baseline_chunks_2026-11-30.txt). The two NBA Cup semifinal days (2024-12-14, 2025-12-13) are included; the
  first attempt produced 0 rows for 2024-12-14 (cause under investigation - see open items).
- Then, each step ONE run over every date, in this order (none starts before the previous one is complete and checked):
  1. board_cal  (nba-replay-downstream step board_cal, dates 2024-10-22:2026-11-30, BC_TRAIN_SRC=outcomes)
  2. final_hp pass 1 (all dates, FE_CONF_CUTS=0.9069,0.9134,0.919) - gives the baseline_hp rows the as-of calibration learns from
  3. asof_cal (all three seasons) - cells as of each date from legs graded before it
  4. final_hp pass 2 (all dates) - the final numbers
  5. delta (all dates), 6. board (all dates), 7. ROI (nba-replay-roi.yml, store v2, all dates)
  8. checks: coverage per date and table; reproduction samples (FP_V2, parity replay) on fresh rows; calibration by fifth per season.

## 6. SCOPE DECISION (owner 2026-11-30 22:13 PT) - SUPERSEDES sections 3 / 4 / 5 where they differ
"Whatever is live pipeline ... is already proven to be working properly; your work now is fix the back data, past 2 seasons and the dates in this
season that also need to be fixed." => THE LIVE PIPELINE IS THE REFERENCE. Live is not switched. The back data is rebuilt WITH THE LIVE FORMULA
(BT_HONEST=0, live confidence refit rule, live board-centred tunable sets). The honest-recipe store is NOT the target (kept as <name>_v2bk1130).
- 22:1x PT: the 41 honest-recipe baseline runs cancelled; 65 dates they had written truncated from baseline_history_v2.
- Input reconstruction (the only non-live element, unavoidable): a past date has no daily roster file, so BT_ROSTER=as20 rebuilds that day's
  roster with the as-of rule (last game for the team, within its last 20 games). Code: build_baseline_ladder.py / build_periods_ladder.py /
  build_availability_delta.py honour BT_ROSTER=as20 only when set; live default unchanged.
- 22:16 PT: baseline for all 424 dates of 2024-25 and 2025-26 dispatched (nba-replay-baseline.yml honest=0 roster=as20, 40 runs; lists in
  one_frame_baseline_chunks_2026-11-30.txt).
- 2026-27 (live season): baseline rows ARE live output with the current formula (no baseline code change all season except the 11-21 honest
  module, off by default; replay of 5 days identical) - kept. final_hp: P2A rebuilds with current code + that day's model state (5 days
  identical); 10-20 .. 10-22 were built before the board-centred switch (10-23) -> rebuilt with snapshots. board_roi exists from 11-11 ->
  10-20 .. 11-10 built by the worker's own snapshot code with inputs capped at the day's P3 time.
Plan for the two past seasons, each step one run over every date, in order:
  1. baseline (running)          2. final_hp pass 1 (live code; as-of chain + board-centred production sets; confidence not final yet)
  3. as-of calibration (live code, per season)     4. confidence model AS OF each date (C3_ASOF = the date; live refits every morning on
     legs graded before the slate) - one model per date      5. final_hp pass 2 (each date reads its own dated confidence model)
  6. availability delta (BT_ROSTER=as20)  7. board scoring  8. leg ROI / estimated hit rate / ROI score (worker code)  9. certification:
     coverage, replays of sample dates = stored, calibration by fifth per season, comparison with the old back data.
  10. swap the rebuilt past-season rows into production (2026-27 live rows untouched except the dates named above).

## 7. LIVE-FORMULA BACK DATA - execution log (from 2026-11-30 22:16 PT; times are PT from the run records; read with section 6)
Facts that fix the order of the steps (read from the code, 2026-11-30):
- final_hp's probability does NOT depend on the confidence model (confidence feeds only confidence / score / conf_tier; build_final_hp.py 600-660).
  The as-of calibration learns from final_hp.baseline_hp (pre-calibration), so: pass 1 (rows) -> asof_cal -> pass 2 (final probabilities) ->
  confidence fit per date on pass-2 probabilities -> pass 3 (confidence / score with each date's own model). Pass 3 changes nothing but
  confidence, score, edge, conf_tier.
- Live P2B runs build_confidence_v3.py WITHOUT C3_ASOF on stats_seasons(3): every graded leg before the slate (P2A grades yesterday first).
  For a past date D that is C3_ASOF = D. nba/fit_confidence_asof_batch.py (+ nba-fit-confidence.yml) runs the builder's own SQL and
  confidence_of(), cut at game_date < D for every D, with the gate / separation / cap / floor / budget code copied line for line; writes
  dated sets into confidence_model_v2. Where the cell gate is not met the builder writes nothing and the previous model stays: same here.
- Production has NO classification_config confidence_fixed and NO final_hp_conf_cuts: live refits confidence daily and takes tier cutpoints from
  the leg distribution. The replay reads the store's own legs for the cutpoints (conf_tier only; no selection reads conf_tier).
- nba-replay-downstream.yml exports BT_HONEST=1 by default: every downstream run of this rebuild passes env "BT_HONEST=0 BT_ROSTER=as20".
- Board-centred tunables: live reads production final_hp_board_cal (427 sets 2024-11-09 .. 2026-10-23, latest set <= date). 22:26 PT: all 427
  copied into final_hp_board_cal_v2 unchanged (the live state; not refit).
- Runner capacity: the account runs a fixed number of jobs at once (other repos share it); the 40 baseline jobs filled it. Two baseline runs
  cancelled to free slots for the validation / 2026-27 runs, their dates re-dispatched when slots free (coverage is checked per date before every
  downstream step anyway): 22:26 PT 46589260762 (2024-12-02,2025-01-14,2025-02-28,2025-04-09,2025-05-24,2025-11-16,2025-12-29,2026-02-07,
  2026-03-25,2026-05-07) and 22:27 PT 46589257731 (2024-12-01,2025-01-13,2025-02-27,2025-04-08,2025-05-23,2025-11-15,2025-12-28,2026-02-06,
  2026-03-24,2026-05-06).
Runs:
| time PT | run | what | result |
|---|---|---|---|
| 22:16 | nba-replay-baseline x40 | baseline 424 history dates, honest=0 roster=as20 | running |
| 22:23 | nba-fit-confidence 46590117489 | VALIDATION: store=prod, seasons 2026-27,2025-26,2024-25, cutoffs 10-20,10-23,11-05,11-19,11-25,11-29,11-30 vs model_params_history | queued |
| 22:24 | nba-replay-roi 46590147685 | 2026-27 board_roi for 10-23..11-10 (store=prod -> board_roi_v2, inputs capped at board_scored build time) | queued |
| 22:24 | nba-research-run 46590209880 | 2026-27 final_hp 10-20..10-22 with that day's snapshots -> nba_score._pf_final_hp (audit_parity_final_hp.py) | queued |
Swap rules (step 10), fixed now so nothing drifts:
- Production rows of 2024-10-22 .. 2026-06-30 are replaced from the store for: baseline_history, final_hp, final_hp_derived, board_scored,
  availability_delta; board_roi gets those dates added (it starts 2026-11-11 today). Old rows are kept in <name>_old1130 backups first.
- confidence_model: the dated history sets are NOT copied into production. build_final_hp reads ONLY dated sets as soon as any dated row exists
  (build_final_hp.py ~320), which would silently replace live's undated daily model. They stay in confidence_model_v2 (+ backup) as the record of
  which model priced each past date.
- ladder_calibration_asof: history as-of cells (as_of_date < 2026-10-20) replaced from the store; live cells untouched.
- final_hp_board_cal: unchanged (the store used the production sets).
- 2026-27: final_hp 10-20..10-22 from nba_score._pf_final_hp(_derived) then board_scored rescored for those dates (live code) and board_roi added
  for 10-20..11-10.
- nba/audit_one_frame_cert.py (nba-research-run): coverage per date x table, leg counts vs production, calibration by fifth per season (store vs
  production), confidence tiers, ROI estimated vs real hit rate. Run before the swap; again on production after it.

### 7.1 Fitter validation (run 46590117489, 23:46 PT, store=prod vs model_params_history)
| cutoff | max |deduction difference| vs the live model of that morning | reading |
|---|---|---|
| 2026-11-30 | 0.0000 | identical |
| 2026-11-29 | 0.0000 | identical |
| 2026-11-25 | 0.0000 | identical |
| 2026-11-05 | 0.0000 | identical |
| 2026-10-23 | 0.0065 | same factors / ranks; last-digit drift from final_hp rows rebuilt since |
| 2026-11-19 | 0.3267 | same ranking of factors, 0.3 point drift: the fit reads final_hp rows of earlier days AS THEY ARE TODAY (P2A rebuilds each day with the model of its morning) |
| 2026-10-20 | 8.4 | expected: before the board-centred switch (10-23) the legs the live fit saw carried the old probabilities; production holds them rebuilt |
Reading: the batch fitter IS the live fit (4 of 7 cutoffs bit-identical; the 3 that differ are explained by the state of the input rows, which the
history store replaces with its own consistently rebuilt rows - exactly what live would have held on that morning). Cost: loading the legs 76 min,
each cutoff after that seconds - so history runs as ~8 range jobs (each loads once).

### 7.2 Progress log
- 2026-12-01 04:00-05:00 PT: baseline 40 runs hit the workflow's 340-min job limit on 10 of them (10-11 dates/run take >5h40 on busy days); 27 dates not loaded
  (2025-12-29, 2026-02-06/07, 03-11/15/17/18/24/25/31, 04-04/15/18/19/21/23/27/29/30, 05-06/07/13/19/30, 06-05/08/13). Re-dispatched ONE DATE PER RUN
  (honest=0 roster=as20). Lesson: chunks of 10 are too big; later steps use <=3 dates/job where per-date cost is high.
- final_hp pass 1 (nba-replay-downstream step=final_hp, env BT_HONEST=0 BT_ROSTER=as20, store via store_redirect): dispatched per 21-day range as baseline days
  landed; 2024-10-22 .. 2025-12-31 done, 2026-01-01 .. 2026-06-30 running. Gap pass for dates that landed late is needed (query: dates in baseline_history_v2
  without final_hp_v2).
- final_hp_board_cal_v2 = copy of production's 427 sets (live state).
- 2026-12-01 08:29 PT (16:29 UTC): 12 confidence fit jobs (run 46691826871) dispatched, ranges cover 2024-10-22..2026-06-30, seasons 2025-26,2024-25, store v2, write=1.
  At 10:02 PT all 12 still loading the graded frame (~76 min load, then seconds per cutoff). Next: verify dated sets in confidence_model_v2 (undated rows deleted),
  then pass 3 final_hp (dated confidence), step=board, ROI replay, certification, swap.
- 2026-12-01 12:30 PT: the 12 parallel fit jobs were still on the market temp table after 2h51 (12 jobs contend for the same DB CPU: each load ~12x slower than the
  76 min solo). CANCELLED. Lesson: the load is the cost, cutoffs are seconds -> ONE job for the whole range 2024-10-22..2026-06-30 (write=1).
- 2026-12-01 14:40 PT: single fit job 46726568221 SUCCESS: confidence_model_v2 holds 599 dated sets (2024-11-09 .. 2026-06-30), undated rows removed. Dates before 2024-11-09 have no
  set (cell gate not met) -> build_final_hp uses the conformal fallback for them (its own rule for a slate older than every model).
  PASS 3 final_hp dispatched (25 ranges of 21 days, BT_HONEST=0 BT_ROSTER=as20): each date now reads its own dated model. Next: step=board, ROI replay, certification, swap.
- 2026-12-01 17:45 PT: PASS 3 final_hp done (25/25 success; final_hp_v2 424 days, 7,998,106 rows - same count, confidence/score/edge/tier now from each date's own model; avg confidence
  0.57 on 2024-10-30 = conformal fallback before the first model, 0.86-0.88 after). Dispatched step=board in 7-day ranges (BT_HONEST=0 BT_ROSTER=as20) -> board_scored_v2.
- 2026-12-01 18:25 PT: BOARD scoring done (80/80 success): board_scored_v2 = 424 days, 13,991,766 rows, 0 slate dates missing. ROI replay (nba-replay-roi, store v2) dispatched in 25 ranges of 21 days.

### 7.2 ROI, certification, calibration decision, swap, cleanup (12-01 PT)
- ROI v2: 424 history days, 1,768,480 rows. Certification on the store (run 46795976567): coverage complete, 0 dates missing; estimated vs real hit rate
  PP 24-25 .4627/.4634, 25-26 .4536/.4557; UD 24-25 .4961/.4995, 25-26 .5038/.4993. Two leg-count outliers (2025-10-21, 2026-01-18) were the old
  production rows being different (old data), not the store; after the swap the leg-count check shows 0 outliers.
- Calibration finding: store gaps by fifth (24-25 up to +-0.026, 25-26 up to +-0.012) are similar to LIVE 2026-27 production (10-23..11-29, 36 slates:
  -0.0125 .. +0.030). Old production back data looked tighter (+-0.017) only because it was calibrated in-sample. Decision: the rebuilt data is the
  honest as-of behaviour of the live pipeline -> accepted.
- Swap (run 46801404614, nba-swap-backdata.yml / swap_one_frame_backdata.py): baseline_history 12,513,896; final_hp 7,998,106; final_hp_derived 1,214,854;
  board_scored 13,991,766; availability_delta 2,179,928; board_roi +1,768,480; ladder_calibration_asof 42,137 (history cells). Backups <name>_old1130.
- Production certification after swap (run 46806358978): 0 missing dates, 0 leg-count outliers, calibration by fifth identical to the store.
- Cleanup (owner request 19:53 PT): dropped baseline_history_old1130, all *_v2bk1130 backups, and the _v2 shadow copies of baseline_history, final_hp,
  final_hp_derived, board_scored, availability_delta (+ view final_hp_all_v2). Kept: confidence_model_v2 (dated sets = record), final_hp_board_cal_v2,
  ladder_calibration_asof_v2, board_roi_v2 (needed for the 2026-27 step), final_hp/board_scored/final_hp_derived _old1130 (rollback), _pf_* tables.
- 2026-27 step (12-01 PT): production final_hp / board_scored 10-20..10-22 already matched _pf_final_hp counts (8168/26072/4464), so unchanged. board_roi
  10-20..11-10 added to production (replay run 46809945183 for 10-20..10-22 + copy of 10-23..11-10); production board_roi now 10-20..12-01, 41 days.
  board_roi_v2 dropped afterwards. DB size 95 GB -> ~70 GB. REBUILD COMPLETE AND CERTIFIED.
