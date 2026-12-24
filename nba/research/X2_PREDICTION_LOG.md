# X2 PREDICTION LOG (phase started 2026-12-23 21:57 Bogota)

Directives: nba/research/X2_OWNER_DIRECTIVES.md Part 4. Order: baseline -> final HP / final score -> slips. Baseline must be board-agnostic and daily-data-agnostic, all outcomes every day. Slips work and the Underdog shadow tracker are paused (owner, 22:10). Earlier phase: X2_MISSION_LOG.md .. _P8.md.

## 21:57-22:10 Matrices (PrizePicks, 2026-27, regular lines, top-N a day per prop x side)
- Ranked by final HP, baseline HP and final score (score = final_hp*100, same order as final HP). No band above ~61-63%, those on 100-160 legs; most props 47-57%. Source: nba_score.board_scored joined to nba_research.x2_legs (side o/u vs Over/Under, fantasy_points->fantasy_score, threes_attempted->fg3a, player_id cast to text). No quarter/half props on the stored PP board; multi-player combos have no HP; dunks ungraded.
- Calibration (PP 2026-27): across all lines final HP is calibrated (78% -> 78%); on regular lines baseline 19% -> hit 47%, 85% -> 54%; 61.6k of 75k regular legs have final HP in 45-55%.

## 22:23 Round 1 (four agents) - results
1. X2_BASELINE_AUDIT.md - nba_score.baseline_history covers 95-98% of players who played (final_hp only 65-70%, posted legs only). ~28 props, 46 prop-period pairs, no Q2/Q3. Ladder centred on own projection. Uses market spread/total and 09:00 ET injury report (so not daily-agnostic). Flattening steps: cell replacement n/(n+300) chained x3 (v12:634-650), tier shrink k=25..125, anchor floor, cmap3 calibration map at final (points sd .134 -> .012). Lacks starters, short-window minutes, usage shift when teammates out. Plain L5/L15 also have no skill at the line.
2. X2_PROJ_ERROR.md - 254,986 main-line legs, 3 seasons. MAE points: line 5.00, baseline 5.29, season mean 5.29. Baseline AUC 0.50-0.51, slope 0.02-0.10; market AUC ~0.52. Causes: minutes (baseline proj MAE 4.74 vs last-5 4.59; with actual minutes the gap to the line nearly vanishes), teammate absences, low bias (+0.9 pts, +1.1 PRA), overconfidence, role-ups. Blend weight: market 0.96, baseline 0.03. LIVE DEFECT (not fixed, owner asked): score_board_legs.py step 4b overrides the day-of injury adjustment with stored final_hp for exact legs.
3. X2_ONLINE_R4_PROJECTION.md - ~30 sources; none shows box-score projection beating a sharp close. Ranked build list: market-anchored residual, availability at build time, minutes model, minutes x rates, vacated usage (shrunk), minutes distribution, joint simulation, shrunk opponent/pace, calibrate on main lines, line-movement/CLV.
4. X2_RAW_BACKFILL.md - raw data essentially complete: game logs 2023-24+, all four quarters (nba_stats.player_period_log; x2_raw_player_period fills 12-12..12-22 + playoffs), starters, timestamped injury snapshots, odds. Missing: 2022-23 logs, some dunks, play-by-play. cdn.nba.com blocks the runner (403).
Own check: PP points Nov 2026, 2,771 legs: line MAE 4.89 vs last-10 5.16; last-10 closer 43.3% - consistent with agent 2.

## 23:41 Check 1
- DB 82 GB; x2 tables ~2 GB. Pipelines undisturbed (Final Re-check 04:38 UTC success).
- Still running: prototype board-agnostic baseline (Opus; nba/research_x2_base2.py, table x2_base2; told to build all four quarters and both halves, minutes and bias first).
- Round 2 launched: (a) daily availability layer - as-of injury snapshots, minutes model, vacated usage; scorecard vs line (x2_avail_*; X2_AVAIL_R1.md). (b) market-anchored residual model - which feature groups add information beyond the market; hold-out 2026-27 (x2_resid_*; X2_RESID_R1.md).
- Open with owner: fix the live step-4b override or leave to the other chat.

## 00:11 Owner: free hand, decisions grounded on research/data/test, nothing dropped. Launched read-only audit of the live step-4b override (X2_STEP4B_AUDIT.md): confirm, test fix on graded legs, propose diff; apply only if the test confirms.

## 01:03 Check 2
- X2_RESID_R1.md (market-anchored residual, 209k priced regular legs, walk-forward monthly, 2026-27 held out): none of 12 feature groups (form vs line, minutes/role trends, book disagreement, cross-app gap, rest, spread/total, opponent/pace, teammate-out, referees, old baseline/final HP, past hit rate) adds out-of-sample information beyond the recalibrated market price; no regular-line test survives Holm over 60 tests; all features together worse than recalibrated price. Unpriced PP/UD lines: AUC ~0.52. Only stable gain: recalibration of the price (Under tilt).
- Bands that hold in all three seasons: Underdog Under ordered by market price. Own SQL check (x2_legs, underdog, regular, Under, top 5 a day by p_mkt): PRA 56.0% (1,065) / 57.2% (1,053) / 58.5% (236); rebounds 55.9 / 54.6 / 56.3; points 53.8 / 55.1 / 57.7. Agent's figures 56.3/56.6/59.3 etc. - consistent. Break-even 53.45% (2-pick Standard today; era payouts lower in 2024-26). These come from the market price, not from the system's numbers. No PrizePicks band passes.
- Not yet tested (the two running agents): rebuilt minutes model and availability layer; also untested: line movement / news after board capture.
- DB 83 GB. New tables: x2_base2 89 MB, x2_avail_minutes 26 MB, others < 6 MB. Pipelines undisturbed.
- Running: prototype baseline (Opus), availability layer, step-4b audit.

## 01:30-01:56 (12-24) Results
- X2_BASE2_R1.md: prototype board-agnostic baseline, 89,344 player-days x 53 props (Q1-Q4, halves), minutes MAE 4.59-4.86 vs old 5.3; projection better than old on every prop; line still ahead on points and combos; PP regular AUC .508-.512 vs market .517-.521; slope 0.07-0.19 (over-confident at the centre); goblin/demon slope .92-.95.
- X2_AVAIL_R1.md: minutes MAE 4.37-4.38 with as-of injury reports; closes 53% of old-baseline-to-line gap; usage adjustment ~no value; blend with market adds 0. injury_report_snapshots.snapshot_ts is 1h late in daylight time (publish time rebuilt from PDF filenames).
- X2_NEWS_R1.md: no tradable news-timing edge at existing snapshots (0 of 368 cells above break-even in both seasons). Lead: sharp moved 3pt+ with app unmoved (PP 55.7/53.4, Betr 57.9), 1-2 legs a day, untestable in 2026-27 (no sharp close capture).
- 01:56 owner: find the best formula, wire it online, rebuild back data with one formula for all days (mandatory), then the final scoring pipeline.

## 02:20 FAILURE
Both running agents (baseline v2 build; step-4b audit) ended as stopped; x2 did not restart them and scheduled no check. Idle until 10:49. Owner reprimand 10:51. Rule recorded in directives.

## 10:50-10:53 Restart, five streams
1. Baseline v2 build + wiring (Opus): one code path, CORE and DAY outputs, history rebuild with one formula_version, certification, daily workflow nba-x2-baseline-v2.yml, live = history identity proof, scorecard. Tables x2_baseline_v2*.
2. Step-4b live defect audit (X2_STEP4B_AUDIT.md).
3. Period props + thin markets scorecard on the new baseline (X2_PERIOD_R1.md).
4. Final scoring stage design (final HP / score / leg ROI on top of the new baseline; X2_FINAL_R1.md).
5. Alt-line / goblin / demon / modifier pricing value scan (X2_ALT_R1.md).
Loop check every 30-45 min. Watch: GitHub Actions minutes (small plan shared with production), DB 82 GB.
