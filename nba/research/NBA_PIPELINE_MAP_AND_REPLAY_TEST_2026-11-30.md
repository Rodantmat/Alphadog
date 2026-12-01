# NBA PIPELINE MAP AND REPLAY TEST (2026-11-30)

Owner question (2026-11-30 20:21 PT): run the current metrics, formulas and code on any past day. Do the numbers equal what is stored?
If they drift a little: fine. If they differ a lot: the stored back data was made by a different metric and must be rebuilt by the current pipeline.
Companion file: NBA_PARITY_AUDIT_2026-11-30.md (stored-table checks).

## 1. The daily pipeline, exactly (workflow -> script -> table)
Times are Pacific. A slate day D moves through five workflows.

### P1 weekly static (Monday cron, nba-p1-weekly-static.yml) - team / player static tables, DARKO, shot quality, playtypes. Not per-leg.

### P2A "last night" (about 03:30, nba-p2a-results.yml) - everything about D-1
1. Daily delta ingestion (stats.nba.com game logs, advanced, measure types, quarters, starters/officials) -> repo files nba/data/*.json -> Postgres writer workers.
2. Content checks (box scores for every final game must exist), delta gap audit.
3. Grade last night's board -> nba_market.board_outcomes (leg_result, stat_actual); prop_universe holds stat_actual / hit.
4. Sportsbook consensus + event map for last 3 days (build_market_derived.py).
5. Prune D-1 baseline to the board (prune_baseline_to_board.py) -> nba_score.baseline_prune_log.
6. REBUILD D-1 final_hp from the complete board (build_final_hp.py, FE_WRITE=1) -> nba_score.final_hp  <- the stored final_hp of a past day is this one.
7. Whole-number lines for D-1 (build_whole_number_hp.py) -> final_hp_derived.
8. Grade paper picks, saved slips (reconcile), live slips (live_slip_engine LS_MODE=grade), Underdog / Sleeper / Fliff / Betr grades, unit update.

### P2B slate (about 08:05, nba-p2b-slate.yml) - build today's model, market-free
1. Rosters (scrape_nba_stats_players, sync_current_rosters), player name map refresh.
2. Day-before injury report (scrape_nba_injury_report.py, INJURY_MODE daily) -> nba_daily.injury_report_snapshots.
3. Referee crews (polled), morning game line (capture_game_lines_morning.py, export_market_spreads.py).
4. Morning DFS boards (PrizePicks, Underdog, Sleeper, Fliff) -> archive_live_boards.py -> nba_market.board_snapshots; board_rung_keys refreshed.
5. Baseline ladder, per prop pair (nba/baseline/build_baseline_ladder.py, BT_CUTOFF=baseline 09:00 ET), components, combos (build_combos_ladder.py), periods (build_periods_ladder.py);
   merge -> nba/data/nba_baseline_ladder_D.json -> load_baseline_ladder.py -> nba_score.baseline_history (+ baseline_ladder_runs).
6. Refits on everything graded through D-1: build_asof_calibration.py (ladder_calibration_asof), build_blowout_model.py, build_confidence_v3 (confidence_model, confidence_verification), snapshot_model_params.py (model_params_history).
7. build_final_hp.py (FE_DATE=D, FE_WRITE=1) -> nba_score.final_hp (market-free); build_whole_number_hp.py -> final_hp_derived. Certify P2.

### P3 afternoon (13:15 PT or first tip - 30 min, nba-p3-afternoon-light.yml) - the decision board
1. Day-of injury report (loaded to nba_daily.injury_report_snapshots); PrizePicks board, Betr harvest dispatch, other boards; archive -> board_snapshots (label window); rung keys; board tiers (goblin / standard / demon).
2. Live sportsbook props (Odds API) -> board_snapshots; market snapshot + rung_market; consensus.
3. Wait for P2B. Market refresh of final_hp (build_final_hp.py again, gated by classification_config market_feed.refresh_final_hp; table suffix _wo) -> final_hp rewritten with the market term.
4. Availability delta (build_availability_delta.py).
5. score_board_legs.py -> nba_score.board_scored: every app, every rung, both sides; day-of hit probability (board_centred final_hp when classification_config final_hp_board_centre.enabled, on since 2026-10-23), confidence (final_hp's stored one where the same leg exists, since 2026-11-21 honest recipe), score and edge via build_final_hp.score_and_edge.
6. Leg ROI and ROI-aware score -> nba_score.board_roi (before the pick, and again after).
7. Slip engines per app (live_slip_engine, final_live_slip_engine FL_APP=..., honest strategies, Underdog / Sleeper / Fliff / Betr engines), exposure coordinator, PrizePicks slip quotes, warm Slips screen, paper trackers, price-shopping ledger, market-anchored probability (board_true_hp).

### P4 / P5
P4 live_slip_engine.py (grade / calibrate / edge). P5 weekly requalification of strategies against the backtest tables.

## 2. What moves between "the live day" and "a replay of that day" (inputs that are NOT stored per day)
- Injury report snapshots at the moment of the run (day-before at P2B, day-of at P3) - stored from 2026-09-23 only.
- Morning game line / spreads captured live; referee crews posted ~06:30-07:00 PT.
- Board contents at the window (lines, rungs, goblin/demon) - board_snapshots (stored from the start of 2026-27; history boards were backfilled).
- Sportsbook market at the window (live feed since 2026-11-22; history uses a different window/close capture).
- Refit parameters as of D (ladder_calibration_asof, confidence_model): snapshotted in model_params_history from 2026-10.
- Next-morning prune and next-morning final_hp rebuild (the stored final_hp is not the number seen at pick time).

## 3. Back-data builders and replay tools that already exist
- Production history: nba-baseline-history.yml / nba-combos-history.yml / nba-periods-history.yml (baseline_history), nba-final-hp-rebuild.yml and nba-final-hp-fast.yml (final_hp, board chain), nba-score-history.yml (board_scored).
- REPLAY of the daily code over past days, parallel store, never touches production: nba-replay-baseline.yml (same P2B builders, BT_REPLAY=1, BT_HONEST=1, loads nba_score.baseline_history_v2) and nba-replay-downstream.yml
  (replay_downstream.py via store_redirect.py: final_hp, delta, board, board_cal, asof_cal, confidence -> *_v2 tables).
- Full v2 store present (built 2026-11-21): baseline_history_v2 6.04M / 6.46M / 0.68M rows (2024-25 / 2025-26 / 2026-27, 212 / 210 / 37 days), final_hp_v2 3.79M / 4.20M / 0.68M, board_scored_v2 5.88M / 8.09M / 1.12M. Recipe label "HONEST classification_ladder_v12 + production patches". 2026-27 v2 stops at 2026-11-27.
- Earlier parity audits: audit_formula_parity, audit_calib_live_parity (live = research 8 of 8), audit_honest_live_replay, audit_one_number (10-23), nba-pp-parity, nba-ud-live-parity.

## 4. Sample test: current pipeline replayed (v2) vs stored production, same leg
Sample days: 2024-12-10, 2025-03-12 (2024-25); 2025-12-09, 2026-03-11 (2025-26); 2026-11-10, 2026-11-24 (2026-27, live days). Replay = BT_HONEST=1.
### 4.1 Baseline probability (period FULL, all rungs)
| day | rungs | mean abs diff p | rungs off > 0.01 | > 0.03 | > 0.05 | anchor differs | role tier differs | variance band differs |
|---|---|---|---|---|---|---|---|---|
| 2024-12-10 | 3,295 | 0.050 | 80% | 55% | 37% | 38% | 0% | 11% |
| 2025-03-12 | 13,757 | 0.038 | 78% | 46% | 25% | 33% | 0% | 7% |
| 2025-12-09 | 4,047 | 0.052 | 83% | 57% | 39% | 49% | 0% | 7% |
| 2026-03-11 | 9,538 | 0.040 | 80% | 48% | 29% | 34% | 0% | 5% |
| 2026-11-10 (live) | 9,169 | 0.027 | 73% | 33% | 12% | 11% | 0% | 1% |
| 2026-11-24 (live) | 5,863 | 0.025 | 71% | 31% | 10% | 10% | 0% | 1% |
Projected minutes identical on every prop. By prop (2026-11-10 and 11-24 pooled) mean abs diff: personal fouls .049, fta .048, turnovers .045, ftm .044, stocks .039, fg3a .037, steals .036, blocks .032, rebounds .029, assists .028, reb+ast .027,
fantasy .026, pts+ast .025, points .025, pts+reb .024, pra .021, threes .018, double-double .017.
Who is closer to the box score (Over legs, six days, 3,006 + 5,396 legs): 2024-25 log-loss stored 0.634 vs replay 0.655 (stored better); 2025-26 stored 0.624 vs replay 0.622 (equal).
### 4.2 final_hp table (stored vs replay), all legs of the day
| day | legs | mean abs diff final_hp | > 0.03 | > 0.05 | mean abs diff confidence | confidence bias (replay - stored) | mean abs diff score |
|---|---|---|---|---|---|---|---|
| 2024-12-10 | 6,142 | 0.039 | 49% | 27% | 0.038 | -0.038 | 7.1 |
| 2025-03-12 | 25,530 | 0.029 | 37% | 15% | 0.034 | -0.034 | 6.0 |
| 2025-12-09 | 7,562 | 0.034 | 37% | 18% | 0.033 | -0.032 | 6.4 |
| 2026-03-11 | 17,660 | 0.029 | 36% | 15% | 0.030 | -0.028 | 5.4 |
| 2026-11-10 | 16,882 | 0.026 | 33% | 13% | 0.049 | +0.048 | 8.5 |
| 2026-11-24 | 10,364 | 0.023 | 27% | 9% | 0.030 | +0.030 | 5.8 |
### 4.3 board_scored (PrizePicks board legs), stored vs replay
| day | legs | mean abs diff final_hp | > 0.05 | confidence bias (replay - stored) | mean abs diff score |
|---|---|---|---|---|---|
| 2024-12-10 | 429 | 0.099 | 68% | -0.044 | 9.9 |
| 2025-03-12 | 1,551 | 0.074 | 54% | -0.034 | 8.2 |
| 2025-12-09 | 1,347 | 0.072 | 56% | -0.039 | 8.6 |
| 2026-03-11 | 3,385 | 0.078 | 58% | -0.033 | 9.2 |
| 2026-11-10 | 4,865 | 0.026 | 11% | -0.006 | 4.8 |
| 2026-11-24 | 2,951 | 0.025 | 11% | -0.025 | 5.6 |

## 5. Reading
- The arithmetic (score, edge) is one function everywhere: proven.
- The numbers are not: replaying the current code moves the baseline probability by 2.5-5 points on average and by more than 5 points on 10-39% of rungs. Even on live days, where the stored number was produced by the same daily code, the replay is off by 2.5 points.
  That means the day's own inputs (injury report at run time, live line, board, refit state) are part of the number and are not reproduced by a replay; some of it is the deliberate honest tier fix.
- History board_scored is further away than final_hp (7-10 points) because it carries the older chain.
- Verdict: by the owner's rule the back data is NOT tight enough to be treated as the same metric. The v2 replay store is the current pipeline over the whole history and exists for 2024-10-22 .. 2026-11-27.

## 6. Open (next steps)
1. Split the live-day gap into causes: replay a live day with BT_HONEST=0 into a scratch table and compare with the stored live baseline; then vary one input at a time (injury report, game line, cutoff).
2. Replay tool gaps for the whole system: ROI per leg (board_roi) and hit rate have no replay path yet; board_scored v2 stops at 2026-11-27.
3. Decision: adopt the v2 replay (current pipeline) as the back data and rebuild the strategies / ROI on it, versus fixing the replay to reproduce live exactly first.
