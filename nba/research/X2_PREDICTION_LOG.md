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

## 10:53-12:21 (12-24) Results of the restarted round
- X2_PERIOD_R1.md: period props (2026-27 only, unpriced): baseline AUC .55-.57, level with app price, over-confident (slope .36-.54); nothing survives correction. Watch list -> forward registry.
- X2_ALT_R1.md: no bettable mispricing on goblins/demons/modifier lines on any app; PP modelled multipliers overstate on selected legs (2.03 modelled vs 1.58 real).
- X2_PPMULT_R1.md: PP alt multiplier model (db_functions.sql:514, constants from ~115 legs on 09-21, never refit; quotes never override). Live ROI board 12-17..23: all 36 shown-positive demons with a quote are negative at the quote (3.33 shown vs 2.29). Stored D/G ROI 12-17..22 does not reproduce from the current formula. Corrected estimator built (MAE .252 -> .181). Screen change NOT made - awaiting owner.
- X2_STEP4B_AUDIT.md: defect TRUE (score_board_legs.py:304-331 applied, :374-399 overwritten; build_final_hp.py:525-536 never reads delta). Fix gain small (log loss -.0008 all, -.0027 adjusted legs). DECISION: not patched in the old pipeline; carried through by design in the new final scoring.
- X2_FORWARD_REGISTRY.md / X2_FORWARD_LOG.md: 12 frozen rules, picks stored before grading; needs daily baseline before first tip.
- X2_SHARPMOVE_R1.md: books moved 3+ pts, app unmoved: hit 54.1-54.8% (+3.3 to +4.7 over quiet legs) = break-even, not a rule; 2026-27 has no sportsbook close capture; P3 re-run overwrites the window price.
- X2_FINAL_R1.md: final HP design (c) hierarchical ridge blend anchored on market; calibrated; ranking power only on unpriced legs (demons .642->.734, consensus-only regular .522->.563, steals/blocks .579->.636). History = live identical on 3 dates.
- X2_VERIFY_R1.md (independent): no leak. B1 PP all-prop Under top 20: -1.0 / +1.8 / +6.8 (baseline-only +0.9 / +2.2 / +4.6; random -5 to -6) - survives family-wise correction. B2 marginal; B3 demons artefact of modelled multipliers; B4 Betr +4.9 / +11.1 borderline; B5 Underdog fails.
- X2_BETR_CERT.md + X2_BETR_APP_READ_2026-12-24.md: October quotes = reduced all-LESS table; screen today = STANDARD table at 2-6 picks, all props read, no same-game cut; >= 2 teams required. Agent created a second tab group on DESKTOP-ELPMOMG (rule breach, reported).
- X2_LEGS_DAILY.md: x2_legs daily job wired (nba-x2-legs-daily.yml after P3; grading next morning); 12-22, 12-23 backfilled; determinism 48/48 on 5 dates; non-deterministic p_mkt on 10-20..11-21 (two odds sources, unstable sort) and one player-day team flip -> repair stream.
## 12:21 Check 4
- Baseline v2 build (Opus, 90 min): nothing visible yet -> nudged to land stage 1 (v2.0 = prototype formula in one code path, history rebuild, certification), then workflow; 12-25 slate before 17:00 UTC.
- Running: baseline v2; slip simulation prep; PP Less deep study (strict protocol); legs determinism repair; Betr Less deep study (strict protocol).
- DB 83 GB. Pending owner answer: ROI board change for unquoted goblins/demons.

## 12:21-12:50 (12-24)
- Owner 12:24 / 12:25 / 12:43: apply all layering, signals, enhancements on all props and apps; strong and reliable ROI is the only must; 25-30+ slips a day; do not stop at the first find; validate every number deeply; keep docs and online research going.
- X2_BETR_UNDER_R1.md (strict protocol): top 5 Unders dev +5.8% / val +3.6% / final +9.5% [-2.3, 20.4]; on props that existed in 2025-26 the rule lost 3.0% in 2026-27; gain is new markets (8% with a sharp price). Not confirmed for money.
- X2_UNDER_R1.md (strict protocol): PP Unders top 20 final +4.3% [-0.6, 8.8]; pre-registered refined rule agree50+n10 final +8.3% [+0.8, 15.7], hit .596; market-only -2.3; all Unders -6.1. Five new markets (~30% of legs) carry nearly all of orig's profit and ~60% of the refined rule's. Baseline direction right, size overstated (.65-.69 predicted, .56 hit). Mirror: UD Unders +0.9/+2.1/+3.6, Betr +2.2/-0.6, Sleeper -4.7, Fliff -1.8, PP Overs -5.5/-1.5/+0.1.
- X2_SLIPSIM_R1.md: same-player props correlated +7 to +13.5 pts; other pairs ~0. PP top-20 Flex4 chosen on 2025-26 (+9.2%) lost on 2026-27 (-5.5%); 2/3-pick structures lose; only 5-pick positive both seasons (few slips). Half-point-only rule cuts top-20 leg ROI to +0.8/+3.2. Portfolio of the three bands ~6-7 slips a day, +7.6..10.2% then +2.2..3.7%.
- Forward registry: R13 (PP orig), R14 (agree50+n10), R15 (Betr top 5) frozen 17:33 UTC; not scoring until the daily chain exists.
- Running (8): baseline v2 build+wiring (Opus; its workflow file now exists, a run failed 17:23 UTC - being debugged); daily availability + final scorer wiring; signal/layer search all apps (strict protocol); Underdog/Sleeper/Fliff price-aware study; x2_legs determinism repair; unpriced new-markets study; online research round 5 (Under bias, new markets, portfolio volume, operator limits); independent verification R2 of the Under, slip and Betr numbers.
- Emerging hypothesis: the baseline's ranking has power where no sharp price exists (new/thin/period markets). To be tested once on December by the new-markets study.


## 2026-12-24 12:50-13:45 Bogota (17:50-18:45 UTC)

Owner directives received 12:52 / 12:54 / 13:05 (verbatim in X2_OWNER_DIRECTIVES.md): mine and backfill any helpful factor, player-profile granulation, board profiles, bad-day avoidance; train the system as a prediction machine on past seasons and current-season days; remove old data once the new is proven and replicated, with a recovery route (five-condition retirement rule recorded; nothing deleted).

Results landed (agent numbers unless marked CHECKED):
- X2_NEWMKT_R1: pooled unpriced defensive-stat Unders top 10, December only: 64.5% vs 54.0% BE, +19.8% [4.2, 35.3]. LATER CORRECTION (X2_BADDAYS_R1, X2_R5TEST_R1): about -1.5% to +1.9% on 2024-26 / all seasons -> UNPROVEN, December is where it was found.
- X2_LAYER2_R1: 250,544 cells; none of 15 pre-registered helping rules has interval above zero; hurting layers real (6,792 vs 89 by chance).
- X2_APPS3_R1: price-aware EV top 10 UD +2.0, Sleeper +2.4, Fliff +7.7 (intervals include zero); Sleeper fantasy-points Under top 5 +26.7% from ~14,800 cells (unproven).
- X2_GATES_R1: gates do not improve frozen selections (+0.4..+1.5, intervals include zero); lift unranked pools toward break-even; volume ceiling ~28 two-pick / 18 three-pick slips a day at about break-even (~56 distinct players/day).
- X2_ONLINE_R5_EDGES: ideas list; X2_R5TEST_R1: none survives (return from absence, big underdogs, steals 1.5, threes 2.5+, minimum gap, derived lines). First-half-exit Unders hit 87-97% (1-2% of legs); if voided PP top-20 +2.2 -> +0.8.
- X2_APP_RULES_OFFICIAL: on published rules of all five apps a LESS on an early-exit player is graded normally; MORE protected on PP (reboot), Sleeper, Betr (void), UD entry-level Rescue. Fantasy score PP/UD/Sleeper/Betr: pts 1, reb 1.2, ast 1.5, blk 3, stl 3, tov -1; Fliff blk 1, stl 1, tov -2. Open: PP discretionary DNP for very limited activity; OT on 2H/4Q; Betr all-Less price.
- X2_BOARDPROF_R1: six stable profiles, all reduce to players-out count; none separates frozen selections (direction flips by season; 8 pre-registered switch rules include zero). Same strategy on every board.
- X2_BADDAYS_R1: bad days not predictable (46 features, none survives FDR; day score LOMO r -.04); streaks/drawdowns at chance; no gate/scaling/stop-loss; spreading across apps and players is the only lever (losing days 26% vs 33%). Flag: x2_signals_player.min_std is a mean, not an sd -> column audit launched.
- X2_VERIFY_R2: arithmetic reproduces (PP Under top 20 .574 +4.2; top 10 .595 +8.1; Betr top 5 +9.5 [-1.9, 20.7]); no inflating errors. KEY: on HALF-POINT lines only (owner rule for PP live slips) PP Under is -1.3/+0.2/-0.1 (top 20) and +0.3/+1.2/+0.7 (top 10); the edge sits on whole-number lines. Flex-4 result was grouping luck (60 random groupings avg +2.6 / +0.8). agree50 filter adds nothing.
- X2_LEGS_REPAIR: root cause = two odds sources + unstable sort 10-20..11-21; 68,812 rows on 40 dates updated, before-images in x2_legs_repair_before (CHECKED: 68,812 / 40); deterministic rule in builder; daily repro check (CHECKED 12-23: 52,135 rebuilt, 0 diff). Incidents: builder broken 17:21-17:33 UTC by a bad patch (fixed 8f77873), workspace disk filled by clones (cleaned), agent used git/gh outside the bridge.
- X2_RETIREMENT_PLAN (read-only): DB 84 GB; duplicate indexes 7-9 GB (CHECKED 6.9 GB by own query); 2.8 GB tables with no live reader; ~33.7 GB after pipeline switch. Nothing deleted; non-x2 objects wait for owner go-ahead.
- Baseline v2 (CHECKED 13:43): layer C 123,012 rows / 486 days to 2026-12-25, layer D 122,755 rows / 485 days to 12-23, one formula_version v2.0, 0 duplicates. Replay-vs-history DIFF on 2026-10-20 and 2026-11-13 (CHECKED run 15) -> NOT certified; agent told to find cause, fix, replay >= 30 dates.
- Forward registry: R1-R25 frozen (R16-R25 at 18:01 UTC).

Streams running at 13:45 (10): baseline v2 build+wiring (Opus), daily availability + final scorer wiring, thin-stat projection, player profiles, ML training engine (Opus), official-rules settlement layer (X2_SETTLE_R1, incl. whole vs half-point anatomy), probability conversion (X2_DIST_R1), price-repair re-run (X2_RERUN_R1), portfolio stage (X2_PORT_R1; PP run both half-point-only and whole-lines-allowed), derived-column audit (X2_COLAUDIT_R1).

Standing position: ranking works mostly on whole-number and thin/new markets; nothing certified for money; nothing meets the ROI bar. DB 83 GB, x2 tables 3.0 GB. Production pipelines not touched.

## 2026-12-24 13:45-15:12 Bogota (18:45-20:12 UTC)

Events: session server restart ~19:33 UTC stopped 11 agents; 8 auto-resumed, 3 restarted by hand (baseline v2, ML engine, daily scoring). Workspace disk hit 96% from 3 GB repo clones; six stale clones removed (now 63%); agents told not to clone. In-app read BLOCKED: this chat's tab group no longer exists in Chrome on DESKTOP-ELPMOMG; no new group created (owner rule) - waiting for owner.

Results landed (agent numbers unless CHECKED):
- X2_DIST_R1: keep current full-game distribution (alternatives +0.1..+2.2% worse CRPS; blend -0.01%). Calibration slope on box scores ~1.0 for all groups; on POSTED lines points 0.19, combos 0.14, fantasy 0.18, shot volume 0.28, reb/ast 0.49, threes 0.57, tov/pf 0.74, oreb/dreb 0.78, stl/blk 1.10. Gap is in the mean vs the line, not the shape.
- X2_COLAUDIT_R1: 7 defects in x2 research tables (min_std is a mean; layer-2 rest gates off by one; injury snapshot 1h late in DST; traded players keep old team; rest_days = calendar days; p_mkt 11 books vs 7 columns; row-existence leak via same-day box scores incl. baseline src=3). Fix-and-retest stream running (X2_SIGFIX_R1).
- X2_THIN_R1: small gains, mainly H1/H2 points (log score -12..-16 x1000) and period reb/ast/3pm; none on stl/blk/oreb in 2026-27. x2_thin_proj 89,344 rows, 26 props adopted (CHECKED). X2_THINLINE_R1: on posted lines thin does NOT beat baseline v2; 0 of 11 pre-registered selections positive after Holm; no Q2-Q4/H2 legs are posted on any app.
- X2_SETTLE_R1: official settlement layer x2_settle_legs 3,918,895 rows 1:1 (CHECKED); 0 LESS legs change; 27,610 MORE legs loss->void (PP/Betr/Sleeper), MORE ROI +0.8..+1.4 pts but still about -10..-15%. Whole vs half: no hit-rate advantage overall; half-point legs INSIDE PP LESS top 20 hit 54.0/56.2/57.8%; half-only loss comes from REFILL (replacement legs hit 51-53%); ranking over-selects whole lines because it ignores tie risk.
- X2_RERUN_R1 (price repair): baseline-ranked selections identical old vs new; price-dependent results move ~1 pt or less; a few borderline intervals now touch zero; one Betr EV rule not replicated (-11.7 vs -7.7 published).
- X2_PROFILE_R1: x2_profile_player 106,465 player-days x 380 features (165 MB CHECKED); nothing adoptable; only 'teammate' block worth a paired test (+0.2-0.3% MAE).
- Forward registry: R26-R39 added and frozen (R1-R25 hashes unchanged); tracker is now last step of the x2 daily scoring workflow.
- X2_ONLINE_R6: no proven new edge; Underdog 4-pick Flex 3-of-4 payout claimed cut to 1.2x by a blog (our tables 1.4x, live builder 1.5x) - unverified; best self-graded public record +3.4% per pick on 18,847 picks.
- X2_R6TEST_R1: no new rule survives (blocks Under, arena, referee, star, calendar, line-move trading, cross-app best line). MINUTES ORACLE: 45-51% of losing PP LESS top-20 legs had 4+ minutes above expectation; with actual minutes ROI would be +38..+47% (unattainable ceiling). Causes: role-up 43-55%, unlisted teammate absence 31-37%, blowout 19-27%, OT 11-15%, fouls 7-11%.
- X2_MLPRED_R1: independent GBM engine level with baseline v2.1 on 2026-27 (minutes MAE 4.42 vs 4.43; points 4.49 vs 4.47); blend +0.1-0.3% CRPS; line still ahead on points/combos (half-point gap +0.058 pts, +0.120 PRA); LESS top 20 on ten main props: no cell of 81 above zero. Conclusion: need new information, not more modelling.
- X2_PORT_R1 (portfolio): PP/UD/Betr - no portfolio reliably positive out of sample at any slip count; opt30 (UD 2-pick Standard top 20 + Betr 5-pick Perfect) VAL +0.6 [-8.3, 9.8], 2026-27 +3.2 [-7.5, 13.8], DD $157, 54% losing days. PP variants 2026-27: A half-point refilled +1.9, B whole lines +6.5, C half-point no refill +17.3, tie-aware +8.2 (all intervals include zero; 2-3 slips/day). LEAD: Fliff 2-pick Max top 10 +35.2 [13, 59] (Oct-Nov +42.9; Dec +22.1 [-11, 57]); Sleeper 2-pick +11.6. Price-dependent -> independent break-attempt running (X2_FS_R1).
- X2_DAILY_SCORING: daily availability + final scorer wired (x2_daily_*); history=live identical on 5 dates with same inputs; minutes model monthly refit differs slightly (hp max .0257). FOUND: sportsbook quotes stamped ~21:26 UTC, AFTER app boards (21:18-21:22) on 12-23; strict rule drops price on 14,348 legs -> strict price study running (X2_STRICT_R1). Daily final still on x2_base2 (baseline v2 not certified).
- X2_FINAL_PRODUCT_DRAFT.md written (living draft; 18 spot checks, 17 match).
- Baseline v2: full history rebuilt as v2.1 (C 123,012 / 486 days; D 122,755 / 485 days) (CHECKED); 46 runs in 45 min, 0 DIFF since 19:00 UTC (CHECKED); certification write-up pending. Agent's chunked pushes (~18 commits in 30 min) were starving the pages deploy -> told to batch.

Scheduled: 2026-12-25 16:40 UTC early-slate chain (dispatch x2 legs daily then x2 daily scoring before the 17:00 UTC first tip).

Streams running at 15:12 (8): baseline v2 certification, what-the-line-knows (X2_DISTILL_R1), signal fix + re-test (X2_SIGFIX_R1), rank-depth frontier (X2_DEPTH_R1), strict price timing (X2_STRICT_R1), later news and lineups (X2_LATE_R1), Fliff/Sleeper break-attempt (X2_FS_R1), minutes upside-risk model (Opus, X2_MINRISK_R1).

Standing position: nothing meets the ROI bar; nothing certified for money. DB 84 GB; x2 3.8 GB. Production pipelines not touched.

## 2026-12-24 15:12-18:35 Bogota (20:12-23:35 UTC)

Events: session server DOWN about 21:05-23:30 UTC (2.5 h; the 21:39 UTC loop check fired late at 23:32). On return: two agents auto-resumed (unpriced edge, leg-rank model); Underdog validation sent a resume message (state unconfirmed). One agent (later news) had stalled on a WebFetch permission prompt at ~20:15 UTC: stopped and resumed without web fetching. Push storm fixed: pages deploys succeeded again at 20:36 and 20:43 UTC. Quiet window for pushes 21:00-23:30 UTC introduced.

Results landed (agent numbers unless CHECKED):
- X2_SIGFIX_R1 (doc written by coordinator): fixes added as new columns; minutes volatility NOT supported (0 of 204 cells pass validation); corrected rest gates: no usable layer; tz fix changes nothing. NOTE: its injury 'avoid' cell sizes (-10.8/-7.5/-5.8) were NOT reproduced by the draft author (pooled PP Under: -1.8/-4.1/-2.2); direction holds, size overstated.
- X2_DEPTH_R1: only about the top 10 LESS legs a day per app keep a same-sign edge (PP +0.8/+3.0/+8.8, UD +2.0/+4.9/+5.1, Betr -/+3.4/+1.6); ranks 11-30 ~ break-even; Sleeper/Fliff negative at every depth by baseline rank; no alternative ordering extends depth; capacity at 10 legs/app = 9 three-pick slips/day (each leg once). Unpriced beat priced inside top 20 in every app/season.
- X2_LATE_R1: injury news after the standard cut closes 13/2/1.5% of the gap to the line; perfect starters 19-29% (upper bound); boards in 2026-27 are captured ~16:20-16:29 ET, AFTER our 15:20 ET cut; no late-news rule survives; no free clean lineup source confirmed (nba.com terms bar gambling use).
- X2_DISTILL_R1 (2026-27 section appended by coordinator): own data explains 17-28% of line-minus-baseline gap, line history +14-16 pts, ~57-63% unexplained; line-free correction FAILS; line-history correction improves main-prop calibration (slope .27->.35, log loss -.0047), worse on thin props; no improvement of top LESS picks.
- X2_FS_R1 (independent attack on Fliff/Sleeper): replicates (Fliff 2-pick +31.4 [9,54]; Dec +20.3 [-13,56]); profit comes from one functional form of final HP (price/market only -2, independent model -2); model EV on picks +2.3%/leg vs realised +13.1%; honest estimate Fliff 2-pick ~+8% (-15..+35), Sleeper ~0. Paper-track rules FS-F2/F5/S5 proposed.
- X2_MINRISK_R1 (Opus): +4-minute games AUC .56-.60 (lift 1.3-1.5) but losers AUC .49-.50; 0 of 10 pre-registered rules beat plain (9 below); riskiest third of PP top-20 did as well or better. ~2/3 of extra-minute games tied to no named event. Defect: phantom roster-only players in 2026-27 depth features.
- X2_STRICT_R1: 2024-26 no lookahead; 2026-27 51.9% of priced legs used a later price (PP 65.4, UD 70.4, Sleeper 75.1, Fliff-sb 77.1, Betr 0.05, Fliff pick'em 0); from 11-22 those four apps lose every own price under the strict rule; baseline-only and unpriced conclusions hold; score/gate/EV December results stand only via later (borrowed) prices. Recommendation (PRODUCTION change, owner decision): run capture_odds_props.py before the first board scrape in nba-p3-afternoon-light.yml (no extra credits); a second pull ~150 credits/day.
- Baseline v2.2 (Opus; doc pushed 23:32 UTC, commit 0de621a): one formula version, 485 dates, 254,064 rows, 0 duplicates (CHECKED); live=history 44/44 replay dates incl. 10-20 and 11-13; causes fixed (position from a later game; src=3 rows; traded-player team; double rows on team-change days). Open: refit_check DIFF on 2025-03 and 2026-11 (CHECKED: 206 / 224 parts differ; believed last-digit rounding across runner CPUs; size unmeasured). Scorecard log loss regular lines: PP DAY .7040/.7041/.7024 vs old .7393/.7357/.7412 vs market .6925/.6926/.6923. v2.3 candidate (quarter-forecast correction) passed its test, not adopted.
- X2_FINAL_PRODUCT_DRAFT.md updated (commit 5dd89a1): nothing meets the ROI bar; decisions (a)-(k) with options and numbers.

Scheduled: 2026-12-25 15:55 UTC baseline DAY-layer check; 16:40 UTC early-slate chain.

Streams at 18:35 (5): unpriced-leg edge (X2_UNPR_R1), direct leg-outcome ranking model (Opus, X2_LEGRANK_R1), Underdog validation (X2_UDV_R1, state to confirm), final scoring v2 on baseline v2.2 (Opus, X2_FINAL2 / x2_final2_*), forward tracker rules R40+ (FS-F2/F5/S5, H1) with freeze-time audit of R26-R39.

Standing position: nothing meets the ROI bar; nothing certified for money. DB 85 GB. Production pipelines not touched.

## 2026-12-24 18:35-20:00 Bogota (23:35 UTC - 01:00 UTC 12-25)

Results landed (agent numbers unless CHECKED):
- X2_UNPR_R1: 'unpriced' hypothesis NOT supported. Unpriced-only LESS top 10: every app x season interval includes zero; not better than all legs; same-prop same-day priced vs unpriced shows no difference; 2026-27 gain = new prop types. 0 of 10 pre-registered pass Holm. 44% of top-10 players appear on 2+ apps.
- X2_UDV_R1 (Underdog attack): ranking skill real; flat top 10 +2.0/+4.9/+6.0, all +3.7 [1.1, 6.4]; 2-pick Standard top 10 +6.4 [0.9, 12.0], ~4.6 slips/day; ranks 11-20 about -1; Flex fails grouping luck; a 1.7% multiplier haircut on 2024-26 gives +2.2 [-0.4, 4.8]; fails multiple testing (>=480 variants tried). Honest size ~+2%/leg; ~600 slate days to confirm.
- X2_LEGRANK_R1 (Opus): models trained directly on leg outcomes with line-relative features do not beat the plain baseline ranking; 0 of 10 pre-registered pass; depth not extended; only the baseline feature group helps in all seasons; 2026-27 PP/Betr profit sits in props added this season (PP top 20: +0.4 old, +8.5 new).
- X2_PPBV_R1 (PrizePicks/Betr attack): PP half-point top 10 -3.2/+1.2/+2.9, all -0.6 [-3.1, 2.1] -> no edge under the live rule; whole lines +0.8/+3.0/+8.6 (+2.7 all); result depends on ranking input (2026-27: adj 8.6, core 2.6, v2.2 8.5); old props 2026-27 negative on every input; every PP structure under the live rule negative or ~0 over three seasons. Betr top 5: +4.4 / +9.5 replicate but input-dependent (9.5 / 7.4 / 0.8 / 1.9), old props negative, payout table unsettled. New-market LESS side closed far more often (More-only 16/27/24% vs 2-4%) -> playability audit launched (X2_PLAY_R1).
- Forward registry: R40-R56 frozen (FS-F2/F5/S5 with strict and latest price twins, H1, depth top 10s, unpriced rules, Underdog 2-pick); R52 cannot score while sportsbook rows are stamped after the boards; freeze-time audit of R26-R39 recorded (stored 19:30, real 19:22; no picks affected). Selection code for R52-R56 added (dry run ok; MODE=run WRITE=0 ok).
- X2_FINAL_PRODUCT_DRAFT.md round 3 (commit 9fb6f76): per-app honest estimates; file is at the 64 KB tool limit -> continue in X2_FINAL_PRODUCT_DRAFT_V2.md (one document, two files).
- Correction: baseline replay evidence in x2_baseline_v2_runs is 46 ok replay runs on 45 dates with no failure (the agent's '44 of 44' was its own count).
- Observation (production, not x2): 'NBA Final Chain' scheduled run 51676358321 (22:13 UTC 12-24) failed at verifier: grade.health_rows 2026-12-23 evening=FAIL (f=1,w=2). Not touched; owner informed.

Streams at 20:00 (3): final scoring v2 on baseline v2.2 (Opus), top-10-pool cross-app portfolio (X2_PORT2_R1), playability audit (X2_PLAY_R1).

Standing position: seven modelling routes exhausted; edge = small, top ~10 LESS legs/day per app, mostly new markets; under the PrizePicks half-point rule about zero; nothing meets the ROI bar; nothing certified for money. DB 85 GB.

## 2026-12-24 20:00-20:50 Bogota (01:00-01:50 UTC 12-25)

- X2_PORT2_R1 (top-10 pools only, per-player cap across apps): nothing confirmed out of sample; Underdog 2-pick Standard +6.0 [0.6, 11.6] pooled at 4.6 slips/day (2024-25 alone +0.5); ceiling inside top 10 about 13.7 slips/day at ~+5.5 (interval includes zero); 25-30/day only by dilution at ~+1; bankroll for 95th-pct drawdown < 25%: $496-737 (UD 2-pick) to ~$2,800 (27/day diluted). 59% of top-10 player-days are on 2+ apps.
- X2_FINAL_PRODUCT_DRAFT_V2.md created (commit 7417386): continuation of the draft; verdict after attacks on all five apps: nothing meets the ROI bar. Corrections: 'new markets close LESS more often' holds for PrizePicks only; x2_fwd_picks has 200 after-the-fact picks (12-22/23), forward evidence still zero; 37 of 57 rules computable.
- X2_SPACE_PLAN.md (read-only, commit ec6f18d): x2 = 4.5 GB in 165 tables; 163 MB reclaimable with no data removed; ~2.06 GB after retirement conditions; no table passes all five conditions (no tested restore). Research growth ~2 GB/day -> new streams restricted to compact outputs. Do NOT lower KEEP_DATES (x2_fwd_fs_train depends on x2_daily_final history).
- X2_PLAY_R1 (doc pushed by coordinator, commit e7d3cdd): 2026-27 top-10 LESS on provably playable legs: Underdog (no prediction-market legs) +5.6 [-2.6, 13.8]; Betr +2.3 [-5.3, 10.0]; PrizePicks: LESS closed on 1 of 600 selected, but 434 carry adjusted_odds (payout not quoted), 137 lack allowed_wager_types, only 28 clean -> strict clean-only refill -4.1 [-11.5, 3.4]; clean+unknown +4.4. 2024-26: no side-status evidence at all. UD: 23% of selected legs are prediction_market (+0.2% vs +7.9% for the rest). x2_play_legs compacted 350 MB -> 31 MB (CHECKED). Daily job does not carry playability evidence -> four columns specified (side_status, special, prediction_market, evidence_ts); to be added to the x2 daily jobs after the 12-25 early slate.
- Launched: payout reality from stored quotes (X2_PAYQ_R1: PrizePicks adjusted odds, Underdog prediction legs).
- BLOCKED by the session's safety check: an agent to build and test the export/restore recovery route (workflow exporting x2 tables to GitHub artifacts/releases) was denied as possible sensitive-information leakage (public repo). Not worked around; put to the owner.

Streams at 20:50 (2): final scoring v2 on baseline v2.2 (Opus), payout reality (X2_PAYQ_R1).

## 2026-12-24 20:50-21:35 Bogota (01:50-02:35 UTC 12-25)

- X2_PAYQ_R1: in 11,475 stored PrizePicks quotes (standard-line slips, different games, 2-6 picks) adjusted_odds did not change the payout (mean factor 0.9999; one 6-pick all-Under exception ~0.98/leg); only 12 adjusted new-market LESS legs quoted, none a selected leg. PP top 10 re-priced (whole lines allowed): standard +8.6 flat; 5% lower +4.6; 10% lower +0.6. Underdog prediction legs: Flex off on 159/159 quoted slips; 2-pick with one prediction leg refused 28/28; R49 6.0 -> 5.7 when dropped and refilled; prediction only -1.9; stored 1.0x on prediction legs unreliable. Minimal in-app read list written.
- X2_FINAL2 (Opus; corrected doc pushed by coordinator, commit 28a286d): final scoring v2 formula f2.1 (ridge logistic anchored on market + baseline v2.2 DAY with line-history correction on main props; <=56 numbers; monthly refit). f2.0 was VOID (sign error on LESS) -> 2026-27 read twice. Certification: every posted playable non-promo leg (3,756,211 rows; CHECKED ~3.75M rows, 300 MB), one version, 0 duplicates, live=history on 24 dates (21 identical, 3 differ <= 6e-8), leak test 0. 2026-27 log loss/slope: PP .6915/.98 vs baseline .7022/.25. Ranking for profit NOT improved: PP top 20 57.1%/+3.7 vs baseline 58.9%/+7.0; Betr 58.8%/+6.9 vs 56.5%/+2.7; UD/Sleeper/Fliff hit up, ROI not. Latest-price variant PP top 20 59.5%/+8.1 (possible lookahead; under independent check). PP matrix: 13 of 208 cells beat break-even in all three seasons, all LESS. Baseline refit rounding closed: max 7.5e-15. Daily: x2_daily_final.py also writes v2 (x2_daily_final2 48,045 rows for the 12-23 replay, CHECKED).
- X2_FINAL_PRODUCT_DRAFT_V2.md updated (commit af53226): study declared ready for owner decisions (a)-(o). CORRECTION: the 'old .735-.741' log loss was the OLD BASELINE; the old LIVE final HP is .6972 (PP) - close to baseline v2.2 (.6952); f2.1 .6912. Switching gains less than previously stated.
- Streams at 21:35 (2): independent check of final scoring v2 (X2_F2CHK_R1), baseline v2.3 candidates paired test (X2_BV23_R1; no rebuild, aggregates only).
- DB 85 GB; x2 4.27 GB.

## 2026-12-24 21:35-22:22 Bogota (02:35-03:22 UTC 12-25)

- X2_F2CHK_R1 (independent check of final scoring v2 f2.1): PASS on sign/direction (all 26 app x season x side cells), LESS+MORE sum, fit windows, strict price (0 violations on 3.76M legs), coverage/keys (0 duplicates), daily = history (12-23: 48,045 legs, 0 diff), scorecard reproduces, own re-implementation matches to 6e-8. FAIL 1: playability not respected (scores include goblin/demon/alternate/prediction/unknown legs; 2026-27 PrizePicks 14,532 open regular vs 451,526 special) -> cannot feed a slip screen until filtered. FAIL 2: baseline DAY injury cut-off is after the leg's board for 9-11% of 2024-25 and 28-33% of 2025-26 legs (median 29-39 min); 0% in 2026-27. Latest-price PrizePicks gain (+8.1) is lookahead vs the board; vs baseline ranking only +1.1 [-4.2, 6.3]. Verdict: do NOT replace the baseline ranking on any app; use p_win as probability/EV input. Matrix reproduced: 9 of 152 cells beat break-even in all three seasons (shuffle mean 0.44, never 9 in 500), all LESS.
- Session server restarted about 03:15 UTC; the baseline v2.3 candidates agent was stopped and resumed by message, with two additions (quantify the cut-off-after-board effect; posted-line read-out on open legs only).
- Streams at 22:22 (1): baseline v2.3 candidates paired test (X2_BV23_R1).

## 2026-12-24 22:22-23:08 Bogota (03:22-04:08 UTC 12-25) - STUDY COMPLETE ON CURRENT DATA

- X2_BV23_R1: seven baseline candidates paired-tested against v2.2; none passes the pre-registered adoption rule. Quarter/half correction real but small (-0.20/-0.34/-0.23% CRPS on period props); teammate block and absent-teammate volume rejected; recent form and ML blend too small; no visible change in top picks on posted lines (2026-27 open legs: PP top 10 -0.5 pts, UD +0.2, Betr -0.4). Late DAY cut-off in 2024-26 flatters log loss by .00003 and top-N hit by ~0.1 pt: negligible, no rule change recommended. Leak tests 0 differences; v2.2 DAY rows reproduced (114,908 rows, max diff 4e-6).
- X2_FINAL_PRODUCT_DRAFT_V2.md final fold-in (commit 9a418dc, 56 KB): verdict - nothing meets the ROI bar; study complete; decisions a-p and 'what needs the owner' table (section 18). Correction: 3,736,942 of 3,756,211 legs carry a score (19,269 unscored).
- Production observations (not x2, not touched): 'NBA Final Slips Health' run 51714557101 (03:08 UTC 12-25) failed: missing boards / no builder rows for 12-24 evening (CHECKED in the run log) - 12-24 had no NBA games; 'NBA Final Chain' verifier failure 22:13 UTC 12-24 (12-23 evening health flag).
- No research stream running. Remaining: owner decisions; in-app read (blocked); forward paper-tracking from the 12-25 slate; after the early slate: playability columns in the x2 daily jobs, final score filtered on playability, settlement layer extended daily.
- Scheduled: 13:00 UTC 12-25 morning check; 15:55 UTC DAY-layer check; 16:40 UTC early-slate chain.

## 2026-12-25 08:00-11:56 Bogota (13:00-16:56 UTC) - first live slate

- Overnight x2 jobs ran (baseline CORE for 12-25: 254 players; daily scoring pre-stage ok). Production 'NBA Final Chain' failed again 11:45 UTC at its verifier on the stored health row for 12-24 evening (no-game day; not x2; not touched).
- 15:36 UTC: first LIVE baseline v2.2 DAY-layer build (status ok, 254 players) started by its own trigger.
- 16:40-16:52 UTC: early-slate chain run by hand: legs 17,940 rows; daily final 15,870 legs (v1 and v2); forward tracker 307 picks, 34 rules, 49 players, all stored before the 17:00 UTC first tip. Details in X2_FORWARD_LOG.md.
- DEFECT: the automatic scoring run after the legs job found nothing to do (gate); a manual dispatch was needed. To fix with the playability columns after the slate.

## 2026-12-25 12:42-14:20 Bogota - daily chain build (gate, playability, settlement, twins)

One build stream on this chat's own daily jobs. Nothing in production touched. Details: `X2_LEGS_DAILY.md` section 10 and `X2_FORWARD_REGISTRY.md` (these supersede `X2_DAILY_SCORING.md`, `X2_FINAL2.md` and `X2_FORWARD_LOG.md` where they differ, until those three are updated).

- Scoring gate defect (run 51816910778, 16:47 UTC): the gate saw production P3 still running and stopped before it looked at the legs. Fixed: a running P3 blocks scoring only when no legs exist yet. Replay of the 16:47 state: old go=0, new go=1.
- Early slates: when the first tip is within 150 minutes of the P3 request, a `wait` job starts the legs as soon as the window boards are archived (waits at most 40 minutes). The PrizePicks board file is accepted only if it is within 15 minutes. NOT yet run on a real event - first real test 2026-12-26 (first tip 18:00 UTC).
- Playability columns on `x2_legs`: `side_status` (1 open, 2 unknown, 3 closed), `special` (0 none, 1 goblin, 2 demon, 3 adjusted_odds, 4 promo, 5 tier/boost), `prediction_market`, `evidence_ts`. Backfilled 2026-10-20..12-25, 63 slate dates, 1,521,607 rows. Checked by coordinator: 0 unfilled rows in the season; 12-25 status counts per app equal the stream's table.
- `x2_daily_final` and `x2_daily_final2` carry the four columns plus `play_ok` and `play_rank`. The 12-25 score rows were not rescored (new columns empty for that date). On an early slate `play_ok` can be empty in the score tables if P3 had not committed its board files; the tracker reads `x2_legs`.
- Grade mode now extends `x2_settle_legs` (official settlement) for dates after 12-23. No-write recompute of 12-23 matched 52,135 stored rows (stream's number).
- Tracker: R57-R70 = playable-only twins of R48, R49, R50, R51, R30-R33, R40-R45 (in that order); R71-R75 = PrizePicks twins of R48, R30-R33 that allow adjusted-odds legs and flag them. Frozen 2026-12-25 18:41:52 UTC (checked by coordinator in `x2_fwd_rules.frozen_at`); first scoring date 2026-12-26. Strict PrizePicks half-point twins are thin (R63/R64 had 6 eligible legs in the 12-25 dry run).
- Unchanged, checked by coordinator: `x2_fwd_picks` 507 rows, 307 for 12-25, all 307 created before 17:00 UTC; `x2_fwd_rules` 76 rows (57 old + 19 new). Stream's hashes before = after for R1-R56, all stored picks, and old columns of `x2_legs` on five dates and of both score tables on 12-23 (not re-derived by coordinator).
- `x2_legs` grew 1013 -> 1040 MB. Early-slate wait job can use up to about 40 extra Actions minutes on such days.

## 2026-12-25 22:52 Bogota onward - ROUND 7 (owner: study not finished until everything is tried and all risk is measured)

Owner, 22:52: measure drawdowns on all apps and combined, losing-day streaks, droughts; exhaust every resource to raise ROI. Six streams started 03:55 UTC 12-26 (rules in workspace r7/COMMON.md): risk7, place7, corr7, latewin7, online7, mult7. A seventh (fliffd7) started 05:2x UTC.

### place7 - placement-time pricing (X2_PLACE7_R1.md), reported 05:1x UTC
- A sportsbook price stamped minutes after the board is NOT lookahead at placement: P3 finishes 11-25 min after the board (median) and after the stamp on every day.
- On playable legs the later price adds nothing measurable. The PrizePicks "+8.1% on latest price" is withdrawn: on playable half-point legs top 20 hit 57.03% strict vs 56.91% latest; the gain sat on legs not proven offered or whole lines.
- No replicated edge in waiting for the closing line. No price-aware top-N structure has a lower bound above zero under the placement rule.
- Line still there at tip-25 (playable legs): PrizePicks 88.1% same / 6.6% moved / 5.3% gone; Underdog 90.5 / 6.7 / 2.8; Sleeper 91.2 / 5.0 / 3.8. No boards stored between the afternoon board and tip-25.
- Survivor: Fliff published ranking (x2_fs_picks A_pub). Checked by coordinator from stored rows: top 10, 47 days, 455 decided legs, hit 57.4%, per-leg ROI +13.1% (Nov +17.6%, Dec +7.3%). Stream: 2-pick Max top 10 +35% [6,65] (206 slips, DD $110), top 5 +62% [19,108] (86 slips); strict-price variant weaker on slips. One season, fading.
- Observation for the pipeline owner (not x2): from 11-22, on at least 1 day in 10 P3 finished at or after the first tip.
- fliffd7 started: independent reproduction, decomposition, derived history from PrizePicks/Underdog seasons, walk-forward, risk table.

### online7 - exhaustion audit (X2_ONLINE7_R1.md), reported about 05:50 UTC 12-26
- Had everything been tried? No. Inventory of all earlier tests, new online round, ranked gap list. Five untested or partly tested ideas run (about 460 lines read, 2026-27 already read many times): none electable.
- T1 anchor from Sleeper/Fliff multipliers at the same line, top 10 a day: PrizePicks +7.7 [1.1, 14.5] (Oct-Nov +6.2, Dec +10.5; f2.1 on same legs +2.4; random -8.4). Not elected: one season; 591 of 610 legs are adjusted_odds (if they pay 0.95, +3.1 with interval through zero); earlier-captured Sleeper alone +6.5 [-0.5, 14.1]. Other apps negative or zero. PrizePicks slips from it, one a day: 3-Power +50.8 [-11, 120], 4-Flex +27.5 [-25, 83], droughts 24-53 days.
- Exchange price (20 days) ranks ahead of the book mean, no interval above zero. Low-count/high-line cells, app routing, skew, weekend: nothing.
- Still untried: Kalshi/Polymarket prop price history (stream pmkt7 started 05:5x UTC); real PrizePicks payout on adjusted_odds slips (in-app read, owner); contest formats (no data); minute-level timing (no snapshots).

### risk7 - preliminary risk table (stream note 06:3x UTC; full doc X2_RISK7_R1.md to follow; not yet verified by coordinator)
Pooled 3 seasons unless marked: slips/day | ROI [95%] | max DD | longest losing-day run | % losing days | longest drought.
UD 2-pick once 4.6 | +6.5 [1,12] | $102 | 10 | 53% | 21 (26-27: 3). Fliff 2-Max (47 days) 4.7 | +33.6 [10,56] | $129 | 3 | 40% | 2. Sleeper 2-Max 4.6 | +10.0 [-5,25] | $88 | 5 | 48% | 2. PP 4-Flex half-point 1.7 | -0.3 [-11,11] | $244 | 12 | 66% | 39. PP 5-Flex 1.1 | +7.1 [-11,26] | $158 | 13 | 70% | 60. Betr 4-Flex reduced/standard 1.6 | -6.6 / +4.3 | $64 / $45 | 9 | 61/60% | 38. PP+UD+Betr 13.7/day +5.5 [-1,12] | $329 | 10 | 54% | 21 (26-27 +12.4, $107, 7, 49%, 1). All five 6.6/day +13.7 [6,22] | $179 | 10 | 52% | 21 (26-27 +22.7, $142, 4, 42%, 2). +Fliff+Sleeper 18.3 / 22.9 (26-27) +21.3 / +19.6 | $189 / $242 | 4 / 5 | 41% | 1. Diluted 27.3 +0.3 [-3,4] | $476 | 8 | 53% | 21.

### latewin7 - later per-window build (X2_LATEWIN7_R1.md), reported about 06:45 UTC
- Nothing to elect: building later per tip window does not beat the afternoon build in any app (top-10 LESS per leg: PP +2.3 control vs +2.1 late; UD +3.5 vs +2.9; Betr +3.5 vs +2.1; Sleeper -3.2 vs -9.6; Fliff -4.4 vs -5.9). 3,097 slip cells, none above +30% in both 2025-26 and 2026-27.
- Late news identifies only about 6% of the losers who played 4+ extra minutes; dropping them moves ROI by 0.3-0.4 points.
- Lead, not electable: LESS on a recent starter who comes off the bench (PP +7.0 [2,12], UD +9.4 [4,15] per leg) - needs announced lineups with times, which we do not hold; uses the box-score starter flag (upper bound).
- Teammate Overs after late scratches -9.3 / -5.7; starter-returns Unders about 0; stale lines about 0.
- Side finding sent to attack (stream udblend7): Underdog 2-pick, blended ranker, top-10 LESS +14.0 (lower bound +5.6), +9.9 / +17.9 / +15.8 by season, DD $70; placeholder multipliers for 2024-26.

### mult7 - non-standard legs as value legs (X2_MULT7_R1.md), reported about 06:55 UTC
- No special-leg type wins blind on any app. 4,378 ranked rules, 195 survivors (shuffled outcomes: 106/109/66); 16 with interval above zero (shuffled 3/16/8). PrizePicks, Sleeper, Betr: nothing holds. Public claims fail: goblins -9% per leg, demons -36%, Unders above 2x no edge.
- Candidate 1, Underdog alt-Under 2-pick Standard ($2): Lower legs with multiplier m != 1, open, not prediction-market; value = f2.1 strict p_win - 0.5345/m > 0.03; top 10 a day, one per player, paired by rank, different teams. 2026-27: 4.1 slips/day, 229 slips, +35.5% [5,65], DD $27.8, losing-day run 4, drought 4, 45% losing days; Oct +28, Nov +44, Dec +24; without 3 best days +17; 2025-26 +6.8, 2024-25 +8.0 (price-derived multipliers). About 70% steals, 1Q/1H, threes.
- Candidate 2, Fliff favourite Unders 2-pick ($10): Under with odds < 1.5, baseline v2.2 p - 1/odds > 0, top 30 a day, pairs from different games. 2026-27: 2.5 slips/day, +22.3% [6,39], DD $28 (unit to be verified), run 3, drought 5, 34% losing days. Mixed into Fliff top-10 2-pick: 6.0/day, +29.8% [10,50], DD $84.
- Both picked on 2026-27, not certified. Attack streams started 06:5x UTC: udalt7, flifffav7.
- PrizePicks adjusted_odds payout from stored quotes: 6,741 quotes with one adjusted LESS leg all paid the standard table (Oct 20-Nov 30); December thin (75 quotes, 1 reduced: 6-pick 33.5x instead of 37.5x). Factor 1.00 best estimate, not proof.

### risk7 - final (X2_RISK7_R1.md, commit acc3f16; rows in x2_risk7_out; coordinator re-read the 13.7 and 22.9 rows and the Underdog per-season rows from the table: they match the report)
- Same slips as X2_PORT2_R1; totals reproduce. No new evidence of edge.
- Underdog 2-pick per season: 2024-25 +0.5% (DD $92, run 9), 2025-26 +10.6% (DD $82, run 8), 2026-27 +12.0% (DD $31, run 5).
- PrizePicks half-point refilled: 4-Flex -0.3 [-11,11], DD $244, run 12, drought 39; 5-Flex +7.1 [-11,26], DD $158, run 13, drought 60. Whole lines: 4-Flex +5.9 [-5,17], 5-Flex +8.9 [-8,27]. The draft's +35.2% 5-Flex was the un-refilled version on 117 days.
- Betr 4-Flex reduced -6.6 / standard +4.3; 3-Perfect -6.5 / +1.9.
- Combined: three apps 13.7/day pooled +5.5 [-1,12], DD $329, run 10, 54% losing days, bankroll $1,578; 26-27 +12.4, DD $107, run 7. Five apps 22.9/day (26-27) +19.6 [5,34], DD $242, run 5, 41% losing days, drought 1, worst day -$115, bankroll $1,902; with leg cap 2: 19.7/day, +22.1, DD $202.
- Daily profits between apps nearly uncorrelated (-0.19..+0.26); combined DD 40-63% below the sum of parts. Droughts of 21/17 days = one-game playoff days.
- Exposure uncapped: 22.9 set reaches 25 slips on one game ($107 lost to one game on the worst day). Game cap 30% not workable at this volume by dropping slips; needs rebuild-with-cap.

### fliffd7 - attack on the Fliff published ranking (X2_FLIFFD7_R1.md, commit c0cda71), reported about 07:20 UTC
- Reproduction exact (470 of 470 legs). Top 5 per leg +22.9 [8.7,36.4]; top 10 +13.1 [2.0,24.0]. Beats matched random by 20 points [10,30]. Not a blind Under effect (all Unders -6%), not sportsbook lag (ranking on de-vig price -1.2%); only the full recalibration works (fragile). Steals/blocks/stocks 58% of picks. Nov-to-Dec fade is noise (-10 [-32,12]).
- Derived history (PrizePicks/Underdog lines + fitted Fliff pricing): 2024-25 -12..-3, 2025-26 -2..+4; the method also gives -11..0 on 2026-27 where real boards give +13, so it neither supports nor refutes.
- Frozen out-of-sample inside 2026-27: top 5 per leg +9 [-14,34], 2-pick +29 [-13,78]; top 10 +5 [-11,21], 2-pick +17 [-13,50]. Plan on these.
- Risk (11-02..12-22): top 5 2-pick 2 slips/day +56 [25,86], DD $73, run 4, drought 3, 39% losing days, bankroll $291 (95th $594); top 10 2-pick 4.7/day +34 [13,57], DD $115, run 3, drought 2, 40%, bankroll $459 ($984).
- Verdict of the stream: elect small (top 5, two 2-pick slips, $20/day) on real 2026-27 boards only; strict reading of "derive and use if positive" = reject. Wiring definition in the report section 6.

### corr7 - correlation and expected-value slip builder (X2_CORR7_R1.md, commit c144bde), reported about 07:50 UTC
- Nothing clears the bar. About 1,200 builder cells and 190 stack cells.
- DEFECTS FOUND: (1) f2.1 p_win invalid for double_double stored with line -1 (Underdog 2024-26, Betr); coordinator confirmed 1,538 rows with line = -1 in x2_final2_scores (apps 1 and 3). (2) promo/discounted PrizePicks lines stored as regular (104 legs hit 70%); 30 more discounted single lines. Stream defect7 started to measure reach on every candidate and prepare the fix; udalt7 and udblend7 told to exclude them.
- Closest: Underdog 2-pick Standard, top 3 slips a day by EV: +13 [1,24] pooled (+5/+20/+14), 2.8 slips/day, DD $100, run 7, drought 7, 46% losing days; K picked after the fact (K=5/10/15: +1/-2/-1 on 2026-27).
- EV builder best per app (5 a day, chosen after): UD Flex-4 +17 [4,30] (+22/+19/-6) DD $144 run 13; PP Flex-6 +19 [-22,66] DD $282 run 19; Betr Power-2 +2; Sleeper Power-2 +5; Fliff Power-2 -8. Combined five apps: Power-2 EV +3 [-9,17] (26-27 -6) DD $476; Flex-4 EV +6 [-5,16] (26-27 -12) DD $392.
- Correlation: same player different props strong (+7..+13 points) but not playable for NBA; teammates slightly negative; opponents about zero; adding correlation to EV ranking gives no ROI gain. Named stacks: none elected (PP two starter Unders on favourites +31/+39/+71 on 2026-27, positive 2025-26, negative 2024-25, intervals span zero).

### udalt7 - attack on the Underdog multiplier-Unders 2-pick (X2_UDALT7_R1.md), reported about 09:00 UTC
- Reproduces (229 slips, 2026-27 +35.8 [6,66], DD $27.5, run 4, drought 4, 45% losing days). Matched random never reaches it in 300 draws; 459 of 477 legs on the stored board with identical multiplier; 26 of 26 priced quotes = 3.5 x m1 x m2; f2.1 exists for steals, threes, 1Q/1H; overlap with the regular Underdog set 2 props (daily correlation .12).
- Against it: from Nov 9 +30.5 [-1,63] (to Nov 8 +45.9); history is a different population (alternate rungs, 43 of 126,415 main lines): 2024-25 +8.5 [-8,25], 2025-26 +7.1 [-25,40] (-4.1 under a stricter promo filter); best-of-search under shuffled outcomes p .83-1.00; walk-forward choice of the best rule -4.8 (+6.7 with positive history required); without best 8 days +0.8. Main lines, different games: +27.7 [2,53], 3.8 slips/day, DD $35.
- Stream verdict: reject at the owner's bar; judgement of true ROI +5 to +15. Small-run definition recorded in the doc. Unproven payout: 1Q/1H Lower in a 2-pick, alternate rungs, same-game pairs, limits.

### udblend7 - attack on the Underdog blended ranker (X2_UDBLEND7_R1.md, commit bf123e9f), reported about 09:35 UTC
- Verdict: the blend (50/50 logit of baseline v2 layer D and the 9-book no-vig probability) does not double Underdog ROI; same candidate as the baseline rank with at most +0..+3 points, unproven. Nothing to elect.
- Source +14.0 used a forward-looking "game must have a close board" filter and 3.5x for all dates. Strict rules, all games, 3.5x: blend +9.5 [3,16] (+8.0/+14.2/-2.1), 4.8 slips/day, DD $101, run 11, drought 4, 54% losing days; baseline in the same harness +3.3 [-3,10] (-1.0/+8.7/-0.6), DD $158, run 18. With the dated payout (3x before 2026-02-20, assumed date): blend -0.8 [-7,5] (-6.5/+5.4/-2.1).
- 2026-27 on 1.0x lines only (real prices): blend +9.2, baseline +9.3. Leg hit top-10 LESS 55.9% vs 55.5%. Fitted weight on development (0.8) gives 0.0 validation, -1.8 on 2026-27.
- Shuffle null: best null cell never above +13.8 in 500 shuffles vs observed best +20.9: there is ranking skill on Underdog Unders, not a blend advantage.
- TO RECONCILE in the slate: Underdog 2026-27 is +12.0 in risk7 (no prediction legs, PORT2 loader) but -0.6..-2.1 in this harness (all multipliers at 3.5x) and +9.3 on 1.0x lines; and whether the elected Underdog numbers for 2024-26 use 3x or 3.5x before 2026-02-20 (future play pays 3.5x).

### flifffav7 - attack on Fliff favourite Unders 2-pick (X2_FLIFFFAV7_R1.md, commit a084520), reported about 10:10 UTC
- Reproduces: 101 slips, 2.46/day, +22.3 [5,39], DD $28 (order-dependent; bootstrap 95% $71), run 3, drought 3, 34% losing days. Halves +23/+21, walk-forward +19; without best 5 days +11.5, without best 5 players +7.5.
- Derived history (sportsbook lines + Fliff pricing fitted on 2026-27): 2024-25 +5.3 [-1,12], 2025-26 +3.4 [-3,10], derived 2026-27 +3.0 [-15,21].
- Not Fliff under-pricing: Fliff charges its usual vig (price x book fair = 0.908); model expected +3.9 per leg, realised +9.3. Best of 423 Fliff rules under shuffled outcomes matches it 86% of the time; beats random favourite Unders p=.014.
- Odds cut 1.6 +11, 1.7 -2. Mixed with the regular Fliff set: no reliable drawdown gain (the $129 -> $84 claim came from interleaving); wire as a separate set.
- Verdict of the stream: elect small, low priority, plan +3..+8 per slip; reject if Fliff will not take legs under 1.5 in a 2-pick (never observed in stored quotes). Script's derived section crashed and is replaced by SQL in the report appendix.

### defect7 - reach of the two data defects (X2_DEFECT7_R1.md, commit fc578ae4), reported about 10:25 UTC
- No election candidate selected a defect leg: every candidate and combined set is unchanged (before = after). Sentinel line (line < 0, double_double only): Underdog 1,008 rows 2024-11-04..2026-05-09, Betr 530 rows 2025-11-23..2026-05-13; none in 2026-27 daily tables or in the 12-25 forward picks. Discounted PrizePicks Overs stored as regular: 40 / 57 / 7 by season (hit .78/.82/.71).
- What did flip were the corr7 builders that use f2.1 on both sides. X2_FINAL2 evaluation still includes the sentinel rows (not re-run).
- Patch prepared, NOT applied (workspace r7/defect7/defect7.patch; compiles; not run on data): line <= 0 unscoreable and play_ok false; discounted PrizePicks rows special = 6; one-off SQL adds a defect column. To check before applying: filters written as special IN (1,2,4); whether the tracker reads special.
- Production read-only: no line <= 0 in board_scored / board_roi / final_hp; promos filed separately; 29 PrizePicks regular rows in board_roi sit 3+ below other apps (capture-time differences).
- slate7 started about 10:30 UTC: final election slate with reconciliation of the Underdog numbers, exposure caps by rebuilding, wiring sheet.

### pmkt7 - Kalshi/Polymarket price anchor (X2_PMKT7_R1.md), reported about 10:56 UTC
- Nothing electable. Kalshi: free, keyless, tight (median spread .01-.03, quote age 2 min); player-prop history starts 2026-01-16. Coverage of our leg-sides 2026-27: PrizePicks 29.9%, Underdog 47.5%, Sleeper 47.9%, Fliff 61.8%, Betr 29.7%; 2025-26 about 14-17%. Polymarket thin, not measured by app.
- Calibration (test-half log loss): Kalshi .68109, book mean .68178, f2.1 .68134. Blends fitted on the first half are worse on the second.
- Top 10 a day by Kalshi edge: ROI -10.1%..-0.2% across apps and seasons; no interval above zero. Combined slips 2025-26 / 2026-27: Power-2 -1.7 / -15.6, Power-3 +11.0 / -19.1, Flex-4 -1.5 / -1.0.
- Tables x2_pmkt7_px (about 6 MB), x2_pmkt7_res. Runs 51916845644 (backfill, budget to about 13:06 UTC) and 51910677712 (stuck probe, times out about 12:21 UTC and may overwrite x2_pmkt7_res with older cells) left running; eval to be rerun after 13:10 UTC with the early 2026-27 dates.

### slate7 - final election slate (X2_SLATE7_R1.md, commit cc9ee61; rows in x2_slate7_out; coordinator re-read E10 and E23 portfolio rows: match), reported about 11:45 UTC
- Reconciliation: Underdog 2-pick paid 3x until 2026-02-20 (confirmed by Underdog's X post), 3.5x after. Earlier +6.0/+6.5 used 3.5x in all seasons. U1 as wired (1.0x main lines, open, non-prediction, caps): 2026-27 +9.2 [-3,22]; pooled +4.6 at today's table, -4.7 as paid (24-25 -14.9, 25-26 +0.8 as paid; -2.0 / +9.6 at 3.5x).
- Single sets, 2026-27 with all caps (ROI; slips/day; DD; honest expectation): U1 +9.2; 3.0; $27; +2..+5. U2 multiplier Unders +22.6 [-7,53]; 2.3; $21; +5..+15. F1 Fliff top 5 +61.8 [30,94]; 1.8; $77; frozen +29 [-13,78]. F2 Fliff top 10 +31.0 [8,55]; 2.8; $117; frozen +17, about +8. F3 Fliff favourites +25.4 [3,46]; 1.7; $31; +3..+8. S1 Sleeper +8.8 [-9,28]; 2.9; $78; about 0. P1 PP 4-Flex half +18.5 [-13,53] (pooled -2.0); P2 5-Flex half +21.2 [-13,59] (pooled +5.6); P5a anchor 3-Power +29.7 [-4,68]; P5b anchor 4-Flex +43.8 [3,90] (adjusted_odds legs, factor assumed 1.00). B1 Betr reduced -2.0, standard +9.5.
- Portfolios 2026-27, all caps: E6 (F2,U1) 5.1/day +24.0 [5,43] DD $116; E10 (F2,F3,U1,U2) 8.3/day +25.5 [9,43] DD $107 run 4 41% losing days drought 1 bankroll $896; E14 (+S1,P5a,P2) 12.5/day +20.4 [9,33] DD $108; E18 (E10 legs x2) 14.7/day +24.0 [8,41] DD $177; E23 (E10+S1, x2) 18.6/day +19.3 [5,34] DD $203; MAXPOS 20.5/day +20.2 [8,34] DD $176. Without the game cap E23 is 31.8/day +20.4 DD $207. Honest expectation of every portfolio about +5..+7.
- Exposure: max 2 slips per leg/player; one game holds up to 10-26 slips across apps (worst day from one game -$46..-$110): the 34% game cap holds inside each app, not across apps.
- New variant seen on test data, sent to attack (udf2r7): Underdog U1 ranked by f2.1 over all main lines +27.0 capped in 2026-27.

### doc7 - final document continuation pushed: X2_FINAL_PRODUCT_DRAFT_V3.md (47 KB, sections 19-26, commit 02b1b42); pointer line added to V2 (0d518df). 5 spot checks match.

### udf2r7 - Underdog 2-pick ranked by final score f2.1, three seasons (X2_UDF2R7_R1.md, commit e2e929cf), reported about 13:25 UTC
- Reproduces +9.2 (baseline rank, 1.0x) and +27.0 [7,49] (f2.1 value = p_win x multiplier over all non-alternate main lines incl. lower_payout/higher_payout; 495 of 600 top-10 legs are not in the 1.0x pool). f2.1 monthly parameters are walk-forward.
- Top 10 Lower, capped, today's 3.5x, by season 24-25 / 25-26 / 26-27 / pooled: f2.1 value all main lines +9.3 / +10.0 / +27.0 / +12.1 [5,19]; f2.1 p_win 1.0x +9.5 / +10.0 / +5.6 / +9.2; baseline p_adj 1.0x -1.9 / +10.1 / +5.9 / +4.3; random -5.8 / -5.3 / -7.0. Paired f2.1 minus baseline (1.0x): +11.4 [-1,23] / 0.0 / -0.3 / +4.9 [-3,12]. As paid (3x before 2026-02-20) f2.1 value: -5.4 / +1.3 / +27.0.
- Risk, f2.1 value rule, $2: legs once 2.91 slips/day, +12.1 [5,19], DD $68, losing-day runs 7/6, 46% losing days, drought 6 (31 incl. one-game days), bankroll $348; legs twice 4.83/day, +10.7 [3,19], DD $108. 2026-27 to Nov 8 +29.4, from Nov 9 +25.9.
- Against: the +27 comes from multiplier main lines that exist only in 2026-27; raw p_win over all lines (today's play_rank) -3.7 in 2026-27; Higher side with multipliers -40% (f2.1 miscalibrated on high-multiplier Overs). Stream verdict: shadow only. Coordinator note: at 1.0x the f2.1 rank is never worse than the baseline rank by season and is positive in all three; candidate to replace U1's ranker, owner decision.
- Operational: on 2026-12-25 the score tables had play_ok / play_rank NULL (rows scored before the columns existed); anything wired on play_ok must be checked on the 12-26 slate.

### pmkt7 evaluation rerun (run 51956243401, 13:47 UTC, full 2026-27 dates 54-61 days): verdict unchanged. Kalshi top-10 flat ROI (coordinator read from x2_pmkt7_res): Betr -4.5 [-10,1] / +1.2 [-7,9]; Fliff -4.9 [-12,2]; PrizePicks -5.0 [-10,1] / +3.3 [-4,10] (other variant -4.3); Sleeper -2.6 [-9,4]; Underdog -6.6 [-13,0] / +0.4 [-6,7] (other variant -7.4). No interval above zero.

## ROUND 8 - owner 2026-12-26 10:01 Bogota: "Realign with my directives and be sure you exhaust the possibilities"
Realignment: the original order (rank x prop line bands, trailings, layering, signals, composition, all structures, gates, election ladder to 25-30 slips) is re-run on the new numbers. Streams started 15:05 UTC (rules r8/COMMON8.md): bands8, trail8, f2val8, sig8, struct8.

### gcap7 - cross-app exposure caps (X2_GCAP7_R1.md, commit dab98f9f), reported about 15:10 UTC
- 219 builds. A cross-app "one game at most G% of stake" cap on top of the per-app 34% cap does not pay (costs 0-8 ROI points; on 7+ game slates the top game already averages 32% of stake). What cuts the worst day: one slip per player per day across all apps, and no entries on 1-2 game slates.
- 2026-27, as wired -> with those two rules (slips/day, ROI, max DD, worst day): E6 5.1->5.6, 24.0->25.8, $116->$107, -44->-43. E10 8.3->9.0, 25.5->28.5, $107->$97, -49->-46. E14 12.5->13.1, 20.4->23.1, $108->$106, -56->-57. E18 14.7->9.0 (becomes E10). E23 18.6->11.2, 19.3->23.3, $203->$105, -102->-53. MAXPOS 20.5->13.1, 20.2->23.1, $176->$106, -109->-57.
- Cost on the leg-reuse options: 36-39% fewer slips and profit falls with them (E23 $1059 -> $714); most of the drawdown gain is simply betting less.
- Does not hold: flat $ caps per game; guards on high-total slates; Over legs (-18.1%); prop-family caps; substitutes hit 50.9-55.4% vs 57-59% for core legs.
- Lead, needs a pre-registered test: replacing the per-app cap by a cross-app G50 cap: E10 11.5 slips, +26.9%, DD $77, worst day -54.
- Only 60 slate days in 2026-27: worst-day and drawdown figures rest on few events.

### Forward tracker - first slate graded (2026-12-25; graded 12:05 UTC 12-26 by the scoring run after P2A; coordinator read from x2_fwd_picks)
307 picks unchanged: 172 hit, 125 miss, 10 void (57.9% of decided). One day proves nothing. Main rules (hits-misses): Underdog R49 top-10 LESS 4-6, R54 4-6, R55 5-5, R56 (baseline v2.2 rank) 6-4, R37 7-3; Fliff R40 top-10 strict 6-4, R41 latest 7-3, R42/R43 top-5 3-2; Sleeper R44/R45 3-2; PrizePicks R48 5-4, R32 half-point refill 5-5, R33 12-8, R39 13-6; Betr R50 4-6, R36 4-1, R51 MORE 3-1. No 'NBA X2 Legs Daily' grade run had started by 15:35 UTC (cron 15:13 late); x2_settle_legs extension for 12-25 still to confirm. Production: P2A failed at 11:30 UTC and succeeded on retry 11:43; 'NBA Final Chain' failed 11:36 and succeeded 12:03 (not x2, not touched).

### 2026-12-26 pre-tip chain (first automatic run; first tip 18:00 UTC) - coordinator checked in the tables
- Production P3 dispatched 17:31:03 UTC (rule: first tip - 30 min). This chat's legs job started by itself 17:31:05 (wait job), boards archived 17:40:37, legs done about 17:46: 24,855 leg-sides, playability filled (0 unfilled). Scoring 17:46-17:57: x2_daily_final2 21,844 rows, play_ok true on 4,558. Tracker: 413 picks, 44 rules, created 17:56:52-17:57:27 UTC, 0 late, 0 after tip. Twins scored: R57-R61, R63, R64, R69-R75 (not the Fliff twins).
- DEFECT: production stored the Fliff pick'em board only at 17:56:20 UTC, after the legs job had read the boards: no 'fliff' pick'em rows in x2_legs / x2_daily_final for 12-26; R40-R43 and R65-R68 = input_missing. Stream chain8 started 18:05 UTC to fix (wait for / second pass on the Fliff board), make grading robust (the 15:13 UTC cron did not fire; grade for 12-25 was dispatched by hand 16:08 UTC, x2_settle_legs has 17,940 rows for 12-25), apply the tested defect7 patch, add tracker rules for the election-slate sets, finish owed docs.
- For the owner (production, not touched): on an early slate the whole build starts 30 minutes before first tip, and the Fliff board landed 3.5 minutes before tip; picks were ready 2.5 minutes before tip.
- Next slate 2026-12-27: 12 games, first tip 20:30 UTC.

**This file is at its size limit. The log continues in `X2_PREDICTION_LOG_V2.md`; the two are one document.**
