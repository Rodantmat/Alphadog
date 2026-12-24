# X2 RETIREMENT PLAN (read-only audit, 2026-12-24 ~18:00-18:30 UTC)

Nothing was deleted, renamed, altered or written in the database. This file is the only output. Every step below is for the orchestrator to run LATER, after sign-off.

## 0. Method and limits
- Sizes: `pg_total_relation_size` (includes indexes). Rows: `reltuples` estimates. MB = 1,048,576 bytes.
- Dates: exact min/max only where marked "exact"; otherwise from `pg_stats` (approximate, can lag days).
- Last write: not derivable from `pg_stat_user_tables` (no timestamps; counters look partly reset around 12-22, many tables show n_live 0). `built_at` max is given where read.
- Readers/writers: text scan of a shallow clone (commit ae040bd / fabf634) of nba code and workflows. "LIVE" = file reachable from a scheduled or pipeline workflow or the UI worker through file names and imports. This over-counts (a mention or an import counts), which is the safe direction. Not scanned: MLB code, other repos, ad hoc SQL by other chats, data-driven names other than `classification_config`.
- DB views checked through `pg_depend` rewrite rules, functions through `prosrc` text. Triggers, foreign keys and pg_cron jobs were NOT checked: check before step A.

## 1. Size by class (database 84 GB)
| class | relations | MB | rule |
|---|---|---|---|
| PRODUCT of formulas (tables >50 MB, incl. derived market tables) | 63 | 46,877 | retire only after switch, or if no live reader |
| RAW INGREDIENT (+ nba_stats / ref / team / calendar) | 82 | 14,945 | NEVER |
| SCRATCH of earlier chats (`_*`, `x_*`, `*_pre*`, `*_stage`) | 358 | 7,232 | per group |
| This chat's `nba_research.x2_*` | 85 | 2,664 | per table |
| UNKNOWN (board_hp, psr_slips, p31_cells, ua2_strats) | 4 | 533 | DO NOT TOUCH |
| Other small NBA tables (<=50 MB) | ~213 | 881 | keep |
| Config / control / friend / jessi | 39 | 19 | keep |
| NOT OURS: cpdb 3,882; score 2,108; archive 2,095; market 769; classification 618; daily 524; stats_hitter 456; stats_pitcher 404; backtest 313; team 225; deals 139; context 115; other ~175 | | ~11,800 | out of scope |
| pg_temp (session temp tables; `pg_temp_57._fe_board_keys` 905 MB) | | ~930 | not a retirement item (see 9) |

## 2. Inventory of every NBA table over 50 MB
Format: name MB (date range). Status: USE = live reader or writer; SAFE = section 4; HOLD = section 5; RAW = never.

### 2.1 RAW INGREDIENT (never delete)
nba_market.board_snapshots 9,483 (2024-10-22..2026-12-25 exact); board_outcomes 2,865 (..2026-12-23 exact; graded, treat as ingredient); pp_board_row 873; pp_quote 315; ud_line_flags 169 (2026-10-20..); game_lines_snapshots 128; app_link_ids 89 (2026-11-04..); nba_daily.injury_report_snapshots 587; nba_stats.player_period_log 83 (2023-10-24..). Also `nba_research.x2_raw_*` (small backfill) and `legs_graded_live` (33 MB, only clean pre-tip record): never.

### 2.2 PRODUCT (old formulas / derived)
| table (nba_score unless said) | MB | rows M | dates | status |
|---|---|---|---|---|
| board_scored | 10,036 | 16.5 | 2024-10-22..2026-12-23 exact | USE |
| baseline_history | 8,999 | 16.6 | ..2026-12-23 exact | USE |
| final_hp | 5,676 | 9.1 | ..2026-12-23 exact | USE |
| leg_card_v2 | 2,055 | 2.4 | ..2026-11-21 exact | USE |
| cal_truth | 2,008 | 14.8 | ..2026-12-22 exact | USE |
| tier_map_legs | 1,010 | 2.5 | 2024-10-22..2026-04-12 | USE |
| nba_market.prop_universe / board_tiers_v2 / market_consensus / board_rung_keys / rung_market | 898 / 827 / 809 / 778 / 347 | 1.7 / 3.3 / 3.9 / 5.6 / 1.2 | 2024-10-22.. | USE (rebuilt from ingredients; keep) |
| board_roi | 868 | 2.5 | ..2026-12-19 | USE |
| availability_delta | 730 | 2.7 | 2024-10-26..2026-12-21 | USE |
| final_hp_derived | 622 | 1.6 | ..2026-12-16 | USE |
| slip_engine_slips[_mf,_wo][_nosteals] (6) | 2,676 | 2.9 | two seasons to 2026-04-12 | USE (dynamic names) |
| slip_engine_legs[_mf,_wo][_nosteals] (6), _post | 1,499 | 10.8 | same | USE |
| baseline_history_h | 483 | 0.85 | ..2026-12-22 | USE |
| board_true_hp | 466 | 2.0 | ..2026-12-19 | USE |
| tier_map_legs_sel, _sel_wo, _sel_mf | 372 each | 2.7 each | to 2026-04-12 | USE |
| ud_tier_map_legs_curr / _curr_mf / ud_tier_map_legs | 351 / 186 / 175 | 1.3 each | to 2026-04-12 | USE |
| ud_slip_engine_slips_dlt_orig2_mf / _orig2; legs _orig2_mf / _orig2 | 253 / 243 / 144 / 143 | 0.26-1.0 | to 2026-04-12 | USE |
| ud_window_legs / _curr / ud_cand_leg_features_x / ud_leg_nvw / ud_stat_actual / rung_books_window | 118 / 116 / 99 / 59 / 58 / 74 | | to 2026-04-12 | USE |
| cand_leg_features / replay_audit_slips / ua3 / board_std_line | 108 / 102 / 73 / 72 | | | USE (replay_audit_slips feeds the slip screen) |
| nba_research.legs_graded | 407 | 2.4 | ..2026-12-16 | USE (core) |
| nba_market.pp_leg_price_cons / pp_model_vs_price / derived_backsim | 325 / 227 / 57 | | 2024-10..2026-06 | HOLD (DB functions) |
| pp_alt_price_v2 | 170 | 0.71 | 355 dates, built 2026-11-21 | HOLD (only past goblin/demon price estimate used by research) |
| ud_slip_engine_slips_dlt_recert2 / _center; legs same | 242 / 177 / 143 / 105 | | built 2026-10-03 | SAFE |
| nba_research.trail_day / ud_leg_clv / ud_cand_leg_features | 201 / 188 / 77 | | to 2026-12-16 / 2026-04 | SAFE |
| tier_map_player_trail2 / trail | 147 / 134 | 0.83 each | to 2026-04-12 | SAFE |
| board_hp / psr_slips / p31_cells / ua2_strats | 253 / 109 / 90 / 81 | | board_hp ..2026-10-20 | UNKNOWN: DO NOT TOUCH |

### 2.3 SCRATCH of earlier chats
| group | MB | status |
|---|---|---|
| `_lr_app_legs` 1,203, `_lr_legs_h` 887, `_lr_legs_hp` 877, `_lr_legs_push` 1 | 2,968 | USE (honest-referee cron, final_live in P3) |
| `_mf_study_fs` | 131 | USE (betr_live_slip_engine.py:245, main_ui/roi.js:96) |
| `period_calib_stage` (name says stage, is live) | 694 | USE |
| `final_hp_v2_prebq` 578, `_prepr` 290, `_prebt` 202, `_prebl` 131, `_preblocks` 11 (all built 12-07/08, dates to 2026-12-03) | 1,212 | SAFE |
| `_pf_*` (5), `_bk_confidence_model_v2_20261130` | 86 | SAFE |
| `x_*` live-referenced (structure, online, extra, tracker, board_hourly ...; 55 tables) | 55 | USE |
| `x_salvage_ud_*`, `x_ud_clean_legs`, `x_bettime_legs` (34 tables, written 12-23) | 1,667 | HOLD |
| `x_atlas*` (103 tables; X2_PRIOR_WORK_INDEX.md says band tables are owner-ordered "keep") | 275 | HOLD |
| other `x_*` with no live reference (146 tables; 100 have no script in repo, so export is the only copy) | 144 | SAFE |

Date columns of x_/x2 study tables span 2024-10-22..2026-12-22 where present.

## 3. Dependency map (live writers and readers; research_/audit_/test_ files omitted unless they are the only one)
| table | writers | readers (first hits) | switch first |
|---|---|---|---|
| board_scored | score_board_legs.py:507 | main_ui/board.js:105, common.js:117, slips.js:515, certify_pipeline.py:176, live_slip_engine.py:1189, honest_live_slip_engine.py:272, apply_market_anchor.py:4, final_live.py:10, wf p3:181 (17 files) | P3 scoring, screen, engines, certifier |
| baseline_history | load_baseline_ladder.py:182, prune_baseline_to_board.py:187 | build_final_hp.py:13, score_board_legs.py:258, build_confidence_v3.py:77, build_availability_delta.py:219, build_market_anchor.py:92, wf p2a:349, p2b:441 (21) | P2A/P2B/P3 load + final scoring |
| final_hp (views final_hp_all, final_hp_all_v2) | build_final_hp.py:479 | main_ui/board.js, health.js:40, live_slip_engine.py:959, ud_live_slip_engine.py:158, P5 builders, build_confidence_v3.py:69 (43) | final scoring, P5, engines, screen, views |
| final_hp_derived | build_final_hp.py:566, build_whole_number_hp.py:40, score_board_legs.py:537 | main_ui/slips.js:518,738, live_slip_engine.py:1034, main-ui worker:20 | same as final_hp |
| board_true_hp | apply_market_anchor.py:86 | main_ui/board.js:106, friend_engine.py:1070, wf p3:1063 | anchor step, screen, friend page |
| board_roi (views x_salvage_v_board_*) | main_ui/board.js:507 | final_slips_build.py:6, final_books.py:3, live_slip_engine.py:266, wf calib-daily:49 | Final Slips chain, screen |
| cal_truth | swap_build_cal_truth.py:4, swap_extend_calib_inputs_v1.py:24 | swap_build_calib_map_v1/v3 (calib-daily cron) | calib-daily |
| period_calib_stage | research_period_stage.py:15 | swap_build_calib_map_v3.py:43 | calib-daily |
| leg_card_v2 | research_leg_card.py:40 (manual) | final_live.py:431, final_betr.py:239 (P3 via final_live_slip_engine.py) | P3 final-live step |
| _lr_legs_h / _hp (view v_legs_honest) | research_legs_h_build.py:75, research_leg_model_h.py:384 | final_live.py:388,417, audit_honest_referee.py:6 | honest referee cron, final_live |
| _lr_app_legs | research_leg_roi_cache.py:75 | research_legs_h_build.py:182, audit_honest_referee.py:7 | same |
| tier_map_legs* | build_tier_map_bands.py:61, build_tier_map_sel.py:88, sql/build_tier_map_legs_sel_wo.sql:61, DB funcs build_*_mf / _wo | build_slip_engine.py:69, certify_slip_system.py:145, live_slip_engine.py:1948 | P5 weekly requalification |
| slip_engine_*{SUFFIX} | build_slip_engine.py:81 (P5; SE_TABLE_SUFFIX "", _nosteals, _mf, _wo, _post) | live_slip_engine.py:122-130,2393, main_ui/slips.js:305,363,690, validate/certify | P5 + live engine; `live_backtest_suffix` = `_wo` (previous `_mf`, the documented revert path, still rebuilt weekly at wf p5:97-98) |
| ud_slip_engine_*{SUFFIX} | build_ud_slip_engine.py:56 | ud_live_slip_engine.py:630,637; config ud_table = _dlt_orig2_mf; build_price_shop_ledger.py:149 | P5 + Underdog engine |
| prop_universe | DB function rebuild_prop_universe | 9 files incl live_slip_engine.py:946, prune_baseline_to_board.py:19 | keep |
| board_std_line | final_hp_board_cal.py:264 | swap_build_calib_map_v1/v3 | calib-daily |

SAFE candidates, all references found:
- final_hp_v2_pre*: no live file, view, function or config key. Only research_pr_measure.py / research_pr_build.py / research_player_resid.py (manual; `_prepr`) and NBA_PROPLINE_PHASE_2026-12-04.md:48 (documented LL5 log-loss numbers depend on `_prepr`).
- ud_slip_*_center: validate_ud_slip_strategies.py:34 (manual workflow default). ud_slip_*_dlt_recert2: simulate_ud_bankroll.py:32 (manual).
- tier_map_player_trail, trail2: no reference in any code.
- _pf_*: audit_parity_final_hp.py, audit_parity_board_roi.mjs, audit_x2_leak.py (manual). NBA_ONE_FRAME_REBUILD_2026-11-30.md describes them.
- trail_day: research_materialize.py:27 rebuilds it (from cal_truth). ud_leg_clv: research only (CLV studies). ud_cand_leg_features: build_ud_signal_matrix.py:53 rebuilds it.

## 4. Order of operations and space freed (safe-now track)
Run only outside P2/P3/Final-chain windows. Nothing here needs the new formula.

| step | what | frees MB | running MB |
|---|---|---|---|
| A | Drop 6 EXACT duplicate indexes (no data) | 9,308 | 9,308 |
| B1 | final_hp_v2_pre* (5) | 1,212 | 10,520 |
| B2 | ud_slip_* _center and _dlt_recert2 (4) | 667 | 11,187 |
| B3 | tier_map_player_trail, trail2 | 281 | 11,468 |
| B4 | _pf_*, _bk_* | 86 | 11,554 |
| B5 | old x_* with no live reference (excl. salvage/bettime/ud_clean/atlas) | 144 | 11,698 |
| B6 | trail_day, ud_leg_clv, ud_cand_leg_features | 466 | 12,164 |

**Safe now: ~11.9 GB (9.1 GB indexes + 2.8 GB tables), 1 GB = 1,024 MB.**

### Step A detail
Same columns, order, opclass, options, predicate (verified via pg_index). Keep the name the code creates (`CREATE INDEX IF NOT EXISTS`, store_redirect.py:18, build_confidence_v3.py:283), so nothing rebuilds the dropped one.

| drop | MB | keep (identical) | definition (btree) |
|---|---|---|---|
| nba_score.board_scored_v2_uidx | 2,920 | board_scored_uidx (1,130) | UNIQUE (game_date, app, player_id, prop, line, side) |
| nba_score.board_scored_v2_game_date_app_player_id_prop_line_side_idx | 2,920 | board_scored_uidx | same |
| nba_score.baseline_history_v2_game_date_player_id_prop_line_proj_min__idx | 1,825 | baseline_history_lookup_idx (1,242) | (game_date, player_id, prop, line) INCLUDE (proj_min, rate36, used_emp, role_tier) |
| nba_score.final_hp_game_date_player_id_prop_line_side_idx | 1,243 | final_hp_uidx (1,243) | UNIQUE (game_date, player_id, prop, line, side) |
| nba_score.availability_delta_game_date_player_id_prop_line_side_idx | 231 | availability_delta_uidx (231) | UNIQUE (game_date, player_id, prop, line, side) |
| nba_score.final_hp_season_game_date_prop_idx | 169 | final_hp_lookup (159) | (season, game_date, prop) |

Use `DROP INDEX CONCURRENTLY`, one at a time; then confirm one scoring run (ON CONFLICT still has its unique arbiter) and EXPLAIN one screen query. Undo: `CREATE [UNIQUE] INDEX CONCURRENTLY <name> ON <table> ...` with the definition above (minutes each, not measured).

## 5. HOLD: blocked, and what unblocks
| item | MB | blocked by | unblock |
|---|---|---|---|
| x_salvage_ud_*, x_ud_clean_legs, x_bettime_legs (+views x_salvage_v_*, x_bettime_v_*) | 1,667 | study written 12-23; X2_PRIOR_WORK_INDEX.md says "active - keep" | owner of that study closes it; then export, drop views and tables |
| x_atlas* | 275 | "keep" bands | owner decision |
| pp_leg_price_cons, pp_model_vs_price, derived_backsim | 609 | DB functions build_prop_universe / refresh_leg_price_cons / build_derived_* | prove the function chain regenerates them, or retire the functions |
| pp_alt_price_v2 | 170 | only source of past goblin/demon price estimates | real prices replace it |
| board_hp, psr_slips, p31_cells, ua2_strats | 533 | UNKNOWN (referenced only through imports of research files) | run-time trace; until then DO NOT TOUCH |

## 6. This chat's x2 tables
x2_baseline_v2 is **NOT certified yet**: X2_BASELINE_V2.md still says history rebuild, live proof and scorecard "not yet run"; the table holds 245,767 v2.0 rows (2024-10-22..2026-12-25) but `x2_baseline_v2_runs` shows replay DIFF on 2026-10-20 (run 14, max diff 1685 on x1000 values) and 2026-11-13 (run 15, 1660). So x2_base2 is not superseded today.

| table(s) | MB | superseded by / when | live or ongoing reader | documents whose numbers depend | regenerate with |
|---|---|---|---|---|---|
| x2_base2, _props, _cal | ~94 | x2_baseline_v2, after certification AND research_x2_forward.py runs on BASE_SRC=x2_baseline_v2; forward rules R13-R25 also need x2_avail_minutes | research_x2_forward.py:189,344 | BASE2_R1, GATES_R1, PERIOD_R1, BETR_UNDER_R1, FORWARD_REGISTRY (13 X2 docs) | research_x2_base2.py |
| x2_bands, _bands_packed, _bands_placebo | 405 | slip phase 1 closed | none live | ENGINE_SPEC, ENGINE_SPEC_P2, MISSION_LOG_P4/P7 | research_x2_phase1.py |
| x2_layers | 1 | same | none | MISSION_LOG | research_x2_phase2_layers.py |
| x2_slips_* (7) + x2_ud_shadow_slips | 140 | new slip phase (keep ud_shadow_*: ongoing shadow log) | research_x2_udmodel_check.py | ENGINE_SPEC_P2, MISSION_LOG_P5/P6, DEFENSE_R1 | research_x2_phase3_slips.py, phase4_portfolio.py |
| x2_model_p | 246 | new final scoring | view x2_model_legs; research_x2_ud_shadow.py | MODEL_R1, UD_CANDIDATE, MISSION_LOG_P5-P7 | research_x2_model.py |
| x2_stress_*, x2_untested_* | 14 | study closed | none | STRESS_R1, MISSION_LOG_P5 | research_x2_stress.py, research_x2_untested.py |
| x2_legs_repair_before | 16 | after repair accepted | none | none found | NO script: export only |
| x2_timing_legs, x2_betr_under_legs, x2_*_out, *_cells | ~230 | studies closed | scripts of the same study | matching _R1 doc | matching research_x2_*.py |
| x2_legs (1,008), x2_baseline_v2_* (~410), x2_signals_player/game (~114), x2_avail_minutes, x2_raw_*, x2_fwd_*, x2_legs_runs/cert, x2_ud_shadow_log | | CURRENT, do not retire | x2_legs_daily.py, x2_bv2_core.py:69, forward | | |

Retirable later from x2: about 0.9 GB (base2 + bands + slips + model_p + stress + untested + repair_before). Regeneration is possible from scripts but NOT guaranteed identical (x2_legs was repaired after several studies), so export before drop.

## 7. Recovery design (all routes cost $0)
| route | cost / limit | verdict |
|---|---|---|
| (a) move to schema `x2_trash` (`ALTER TABLE ... SET SCHEMA`) | free; frees NO space; instant undo | stage 1 for every table. 14 days for SAFE, 35 days for post-switch products |
| (b) export to GitHub Release asset | free on the existing repo; 2 GiB per file, 1,000 assets per release, no total cap (GitHub documented limits, not re-checked online here) | primary durable copy |
| GitHub Actions artifacts | 90 days max retention | no |
| Cloudflare R2 free 10 GB | shared with cpdb-thumbs, cpdb-photos, wedding-media (ext/docs/BUILD_SPEC.md:68); current usage not measured | avoid |
| owner's D: drive | free; needs laptop on | second copy of irreplaceable exports only |
| DO managed backups | 7 days, restores a whole new cluster | safety net only |
| (c) regenerate from code | free | only as an extra; old formula states cannot be reproduced (code and inputs moved) |

**The repo is public, so release assets are public** (same as the existing db-archive releases: odds history and strategy tables). If that is not wanted for a table, put its export on D: instead.

Existing coverage: releases db-archive-2026-10-08 / 10-14 / 11-01 / 12-02 (nba-db-history-archive.yml, nba/dump_db_history.py) hold the big ingredients plus board_scored, baseline_history, final_hp, board_tiers_v2. 12-02 sizes: board_scored 399 MB gz (table 10,036), final_hp 220 (5,676), baseline_history 187 (8,999), board_snapshots 239 (9,483). They are 3 weeks old and miss later writes: run a fresh one before any post-switch step. That script skips tables without `game_date`, writes no checksum, only exports rows inside season windows, and uses `--clobber`: do not reuse it unchanged for retirement.

Estimated compressed sizes (estimate: 30-200 B of text per row from 1-3% samples, gzip 5-8x): final_hp_v2_pre* ~150 MB; x_bettime ~100 MB; salvage+ud_clean ~200 MB; x2_bands* ~80 MB; other SAFE tables together <200 MB. Safe-now exports total well under 0.5 GB.

Export + restore procedure (per table):
1. `pg_dump -Fc -t <schema.table>` on an Actions runner (DDL, indexes and data; runner disk ~14 GB).
2. Record row count, sha256 of the file, and `count(*)` + `sum(hashtextextended(t::text,0))` of the table.
3. Upload to release `retire-YYYY-MM-DD` (never clobber); download again and compare sha256.
4. Restore test: restore into a scratch database on the runner (service container), compare count and hash sum.
5. Restore for real: `pg_restore -d $DATABASE_URL -t <table> <file>`. Time not measured: expect minutes for <300 MB tables, up to about an hour for board_scored with indexes.

Trash-stage traps: views follow a moved table silently (drop or repoint them first); DB functions and Python look up by name; writers with `CREATE TABLE IF NOT EXISTS` recreate an empty table without error. During the wait, check daily that `to_regclass(old_name)` is still NULL.

## 8. Precondition checklist (per candidate; all must be ticked)
- [ ] 1. Replacement exists for every date the old table covers (or: candidate is scratch/snapshot with no replacement needed, stated in the sign-off).
- [ ] 2. Certification passed; document named (baseline: X2_BASELINE_V2.md must show pass, no DIFF dates; final scoring: certification doc still to be written).
- [ ] 3. No live reader or writer: re-run the grep on current main, plus pg_depend, prosrc, foreign keys, triggers, cron.job, classification_config.
- [ ] 4. Not an ingredient.
- [ ] 5. Export verified by row count and checksum.
- [ ] 6. Restore tested.
- [ ] 7. Waiting period in x2_trash passed with no error and no re-created table.
- [ ] 8. Orchestrator sign-off line in X2_PREDICTION_LOG.md (table, MB, release tag, sha256, date).
Step A (indexes) needs only 3 (names and ON CONFLICT ON CONSTRAINT) and 8.

## 9. After the pipeline switch (only after section 8; MB net of step A)
Retention rules that still apply: owner 2026-09-25 (ingredients never lost, products rebuildable), one set per day, board-scoped after grading (NBA_COMPASS.md facts 116 and 138, NBA_DATABASE.md §T26.7).

| step | what | MB | running after A+B |
|---|---|---|---|
| C1 | slip engines, tier maps, ud engine/window/feature tables (32) - after P5 is rebuilt on the new chain | 8,453 | 20,617 |
| C2 | board_scored, board_roi, leg_card_v2, _lr_*, _mf_study_fs, ua3, board_std_line - after scoring, screen, referee switch | 10,364 | 30,981 |
| C3 | baseline_history(_h), final_hp(_derived), board_true_hp, cal_truth, period_calib_stage - last | 15,711 | 46,692 |
| D | closed studies: section 5 first two rows (~1.9 GB) and x2 (~0.9 GB) | ~2,800 | ~49,500 |

Post-switch potential is ~33.7 GB (34,528 MB, net of step A); the new final-scoring tables will take back part of it (not sized yet). DROP returns space at once; moving to x2_trash does not. History the screen or research still shows for past dates (replay_audit_slips, old board_scored dates) must be served from the new tables before C2.

## Notes for the orchestrator
- `pg_temp_57._fe_board_keys` (905 MB) is a temp table created by build_final_hp.py; it disappears when that session ends. Check which session holds it if it persists; do not treat it as a table to retire.
- NBA total ~71 GB of 84 GB. After A + B the NBA share would be ~59 GB.
- Anything not listed as SAFE is not safe.
