# AGENT EXTRA LOG - ROUND 9 (2026-12-22 23:30-00:05Z; continuation of AGENT_EXTRA_LOG.md and AGENT_EXTRA_LOG_R8.md; treat as one document)
Scope: 12-23 operations verifier, GitHub cron lateness study + trigger-chain design, live-only owner tracker table, drawdown/exposure methods. No Worker/token created, no other actor's workflow touched. Commits: nba/research_extra_verify.py (new), nba/research_x_daily.py (v2, table did not exist yet), nba/research_x_adaptive.py (2 lines), nba/research_x_health.py (CAND_RE/EXPECT/dup check).

## 0. Findings that need a decision before 12-23 (read first)
1. **The adaptive builder gate would have skipped on most normal days** (fixed, EARLY_N 110 -> 240, my file). Gate ran the builder only if first tip <= 110 min away or now >= 22:20Z, else "leave to the cron". P3 finishes 21:34-21:46Z on normal days (12-18 21:42, 12-19 21:34, 12-21 21:46; 12-22 22:11 was the exception that made it fire) = 134-146 min before a 00:00Z tip, and the 22:20Z cron is hours late (section 2). Result without the fix: no builder rows before tip on 12-23 (first tip 12-24 00:00Z, P3 normally done ~21:40Z). With the fix the build runs ~3.6 min after P3 (12-22 measured: P3 done 22:11:33, adaptive run 22:13:24, rows 22:15:07). Trade-off: slips are built 30-40 min earlier than the 22:20Z slot; the re-check stages (T-120/T-60/T-30) cover later injury news. Also CAND_RE of the gate and of the health job knew only the 5 legacy sets (UD2/UD4/PP5/SL5/FL5), so UDBR/UDHR rows were invisible to "rows already exist" and to health; both now list every v3.7 set.
2. **GitHub crons are not usable for timing-critical jobs** (section 2): 82 firings of 10 workflows 12-16..12-22, median 5.4 h late, p90 10.4 h, minimum 2.6 h, none within 2.5 h. The five workflows added 12-22 (builder 22:20/15:05, re-check x7, health x2, legs-refresh) have ZERO scheduled firings so far (13/25/6/3 runs, all workflow_dispatch). The 23:30Z T-30 stamp for 12-22 was missing at 23:46Z (confirmed by the verifier WARN) -> dispatched manually at 23:48:13Z (RECHECK_T=30 DATE=2026-12-22, 6/6 slips stamped T=30, 0 changes, 12 min before tip). Expect the same for 12-23: dispatch RECHECK_T=120/60/30 manually (or approve the Worker design) until a Worker/chain exists.
3. The old health duplicate test (cap 2 per player per app, share<=1 across all slips of an app) would FAIL falsely once UDBR+UDHR+shadow sets coexist (v3.7 caps are per chain: UDBR P2, UDHR chain P3, shadows P2 in their own pool). Replaced by the chain-aware check shared with the verifier. 12-22 evening health DRY: fails=0 warns=1.
4. PP5 stake is 0.1 on main from 12-23 (another agent, composition r9) but the 12-22 live rows carry 0.4 (v3.6); verifier uses a per-profile stake table (v3.6: UD2 .3, PP5 .4; v3.7: SPECS).

## 1. One-dispatch verifier: nba/research_extra_verify.py
Dispatch (read-only on production; DRY=1 prints only, otherwise upserts nba_research.x_extra_verify (check_date, phase, check_name)):
`nba-research-run.yml  script=research_extra_verify.py  env="DATE=2026-12-23 PHASE=build"` (after ~22:30Z), then `PHASE=grade DATE=2026-12-23` after 15:40Z on 12-24, or `PHASE=all`. Output: `| PASS|WARN|FAIL|PEND|INFO | phase.check | detail` table + `VERIFYSUM|date|phase|PASS=n WARN=n FAIL=n PEND=n`. Exit 1 on any FAIL (red run). PEND = not yet due at now (NOW=<iso> simulates the clock). Profile auto: date < 12-23 = v3.6 rows, >= 12-23 = v3.7 (SPECS imported from main's builder, so a rule change is picked up).
| phase | check | PASS means |
|---|---|---|
| build | rows | per set count within SPECS max (stages x slips); primary UDBR/UDHR non-empty (WARN if pool-limited); unknown set = FAIL |
| build | once_only | all builder rows within 120 s of one build (no second snapshot), no duplicate (date,cand), <=1 non-test adaptive 'run' |
| build | timing_live | built before first tip, no BACKFILL flag, board built on the slate PT date, injury snapshot <=3 h before the board, lead >=30 min |
| build | structure | leg count = structure (S2/F4/F5), no single-leg slip, UD Standard <=2 picks, stake and app = spec of the profile |
| build | leg_fields | player/tier/factor/line_type/pid/side/prop/line on every leg, event_id key present (count with a value reported) |
| build | no_prediction_hidden_ud | 0 Prediction/hidden legs in underdog/sleeper/fliff slips: latest ud_line_flags row per (player, market, line) as of build +10 min (unverifiable legs counted) |
| build | no_pp_goblin_demon | every PP leg line_type regular AND 'standard' in newest pp_board_row run <= board build; swapped-in legs regular |
| build | availability | no build-time leg on an Out/Doubtful player (x_online_avail as of build +2 min); reports veto player count and board players affected per app; WARN if a current leg became Out/Doubtful after build (re-check should swap) |
| build | caps_share | no duplicate player/team in a slip, shared players <=1 inside each chain (UDBR->UDHR->UD4X2 chain incl. prior), chain caps player/leg/game per SPECS (v3.6: cap 2 per player per app, share<=1) |
| build | trigger_path | which trigger built (adaptive workflow_run / cron / manual) and P3-finish-to-build minutes |
| build | recheck_stamps | T=120/60/30 stamps present for every slip that existed before the stage and whose stage is >10 min past due (WARN with the manual dispatch hint) |
| build | swapped_legs | swapped-in legs carry player/tier/line_type |
| grade | status_betr | nothing pending after 15:05Z+30 min; Betr slips status void_review with NULL profit; non-Betr void_review = WARN |
| grade | regrade | independent recomputation of hits/voids from player_game_log (min<=0 or push = void) and profit via the builder's shrink tables: identical |
| grade | gamelog | 2 teams per game in player_game_log (PEND until 4 h after the last tip) |
| grade | legs_refresh_1525 | legs_graded_live has rows for the date, graded after the last tip |
| grade | tracker_1535 | x_tracker computed AFTER the grade (catches the cron-order inversion) |
| grade | daily_table / health_rows | x_extra_daily live rows (+ health row) for the date; x_extra_health evening(D)/morning(D+1) rows not FAIL |
**Dry data (run on main, DRY=1)**
| date | result | notes |
|---|---|---|
| 12-22 (6 live v3.6 rows; run 51201546669, 23:52Z, after the manual T-30) | PASS=13 WARN=1 (x_extra_health table absent) FAIL=0 PEND=5 INFO=1 | trigger_path PASS (adaptive workflow_run, P3 end 22:11:33 -> build +3.6 min), once_only PASS (span 0.2 s), availability PASS (15 players/31 keys vetoed as of build, 0 legs), PP legs 15/15 standard, UD 0 Prediction/hidden; recheck_stamps WARN at 23:46 (T=30 missing, run 51200014219 era) then PASS after the manual T-30 dispatch |
| 12-21 (11 backfill rows, v3.5/3.6) | FAIL=6 (expected: rows pre-date hygiene) | structure/fields/PP odds FAIL on legacy rows, timing WARN (all built after tip), regrade PASS (11 graded re-graded identical), tracker FAIL (computed before the 23:23Z grade), daily/health table not created yet |
The verifier discriminates: live 12-22 passes the rule checks, the backfilled 12-21 does not.

## 2. Cron lateness study (14-day window; run metadata via GitHub REST, created_at vs the cron slot)
Data: 167 scheduled runs 12-09..12-22 of 11 workflows (cpdb-autopilot excluded). Early dates (12-09..12-15) cannot be mapped to a slot because the crons changed; the stable window 12-16..12-22 (82 firings of 10 workflows) is used. Slot matching: each run to the earliest unused slot within 14 h before its created_at (multi-slot workflows can be mis-matched upward; single-slot workflows are exact).
| workflow (cron UTC) | firings/slots 12-16..12-22 | lateness min: min / median / p90 / max |
|---|---|---|
| nba-calib-daily (14:00) | 7/7 | 250 / 293 / 487 / 487 |
| nba-p2a-results (13:30) | 7/7 | 258 / 305 / 503 / 503 |
| nba-honest-referee (12:37) | 7/7 | 279 / 325 / 525 / 525 |
| nba-pp-payout-map (16:30, 19:45) | 13/14 | 170 / 251 / 400 / 401 |
| nba-friend-run (20:30, 15:00) | 13/14 | 167 / 278 / 448 / 454 |
| nba-shadow-track (22:15, 15:00) | 6/14 (43%) | 178 / 346 / 593 / 593 |
| nba-underdog-token-refresh (3,9,15,21:41) | 19/26 | 238 / 617 / 787 / 811 (mis-match inflated) |
| cpdb-load (11:23, 23:23) | 8/12 | 158 / 276 / 535 / 535 |
| all 10 | 82 | min 158, median 325 (5.4 h), p90 622 (10.4 h), max 811 |
Dropped firings: shadow-track 57%, token-refresh 27%, cpdb-load 33%. New 12-22 workflows: 0 scheduled firings so far (final-slips 25 runs, re-check 13, health 6, legs-refresh 3: all workflow_dispatch; slots 22:00/22:30/23:00/23:30 and 22:20 have passed without a run). GitHub documents that the schedule event "can be delayed during periods of high loads" with "the start of every hour" as a high-load time, that scheduled workflows run only on the default branch, and that in a public repository they are disabled after 60 days without repository activity (https://docs.github.com/actions/using-workflows/events-that-trigger-workflows). Several of our slots sit on the hour (22:00, 23:00, 00:00, 15:00); the measured 4-9 h delays are far beyond that and are a property of this repo's schedule queue, not of one slot.
**Reference (what works):** Cloudflare Worker `alphadog-nba-scheduler` (existing; dispatch via workflow_dispatch; tables nba_control.scheduler_dispatches / pipeline_runs): dispatch fires 2-3 s after the planned minute (P2A 11:30:02.9, P3 21:16:02.9, PPMAP 16:05:04); dispatch -> pipeline claim median P3 13 s (max 27 s, n=14), P2A 68 s (n=14), P2B 71 s (n=15), P1 69 s. workflow_run chain: P3 finished 22:11:33Z -> adaptive run created 22:13:24Z (+1.9 min) -> rows inserted 22:15:07Z (+3.6 min).
**Trigger-chain design (design only; nothing created):**
| step | trigger (minimal cost) | lateness | cost/day | owner approval |
|---|---|---|---|---|
| builder | P3 `workflow_run` -> adaptive gate (exists; EARLY_N fix done). Fallback: Worker dispatch of nba-final-slips.yml at first_tip - 150 min if no builder rows (Worker already computes first_tip for CLOSE) | +2-4 min after P3 | ~2 runner-min | fallback needs Worker plan edit |
| re-check T-120/-60/-30 | Worker dispatch at first_tip - T (3 dispatches, input `env=RECHECK_T=<T> AUTO=1`; needs the one-line workflow change `|| contains(inputs.env,'AUTO=1')`); no-GitHub-only alternative: one 'sleeper' job started by the build (sleep to T-120, run, sleep to T-60, run, to T-30, run; ~2 h of idle runner, free on a public repo, ~120 min/day billed if the repo goes private) | ~1 min (Worker) | 3 x ~1 min | Worker edit (design A) or none (design B, public repo only) |
| grade -> legs refresh -> tracker -> daily -> verify | one chain: `workflow_run` on nba-p2a-results (game log loaded ~11:45Z) then jobs in a single workflow with `needs:` order (grade; legs refresh; tracker; daily v2 which runs the verifier in-process); Worker fallback dispatch 15:05Z if no graded rows by 15:20Z | minutes after P2A | ~6 min | none for the chain; fallback needs Worker edit |
| health | the daily v2 health row replaces the 23:20/15:50 crons; evening health can be a step at the end of the build job | - | 1 min | none |
Total ~12 billed min/day (~360/month; zero while the repo is public, inside the 3000-min Team allowance if private). Existing GitHub crons stay as harmless fallbacks (builder is first-snapshot-wins, re-check is once per T label, daily is insert-only). The tracker-before-grade inversion seen in the 12-21 verify run is exactly what a clock-based pair of lateness-random crons produces; the chain removes it.

## 3. Live honest tracker table: nba_research.x_extra_daily v2 (deployed in nba/research_x_daily.py; table did not exist, so the new schema is the first schema)
Run by the existing 15:35Z step of nba-final-recheck.yml (python nba/research_x_daily.py, DAILY=1 / DAILY_ONLY=1); idempotent and catch-up (every live day in [LIVE_START=12-22, latest graded day] with no row or a changed graded/pending/units); insert-only; DRY=1 prints only. **Nothing before 2026-12-22 is ever stored** (LIVE_START; 12-18..12-21 in-sample rows are never backfilled); scope 'live' = built before the first tip of the slate and not BACKFILL (what the owner reads); scope 'all' is informational and also LIVE_START-bounded.
Rows per (report_date, scope, app, cset): app 'ALL' = every app, cset 'ALL' = roll-up of the app, cset = builder set (UDBR, UDHR, UD2, PP5, SL5...; legacy U4/UV*/P2/SL4/FL4/BT4 excluded).
| column | meaning |
|---|---|
| built, graded, pending, void_review | slips of the day |
| slips_cashed, hits_legs, voids_legs | profit>0 slips, leg hits, leg voids |
| stake_graded, units, roi | sum of stake; units = sum(profit x stake); roi = units/stake_graded |
| cum_graded, cum_units, cum_stake, running_roi | through the report day |
| days_graded, loss_streak, max_loss_streak | graded days; consecutive most recent days with units<0; longest ever |
| peak_units, drawdown_units, max_dd_units | equity peak, current drop from peak, deepest drop |
| drought_days, drought_slips, max_drought_days | days since the last day with units>0 (0 if today positive); consecutive most recent graded slips with profit<=0; longest day drought |
| status, note (health row only) | app='_HEALTH' cset='_HEALTH': PASS/FAIL + reasons |
Health row PASS only if: live rows exist, nothing pending, at least one graded live slip (or only Betr void_review), and the in-process verifier (build + grade phases for that day, skipping the two self-referential checks) has no FAIL. FAIL names the failing checks, e.g. `6 live slips still pending; no graded live slip; verifier FAIL: build.structure`. The same call upserts the verifier rows into x_extra_verify. Betr rows count as void_review (never in units).
Unit-tested aggregate() on a synthetic 3-day case (cum, running ROI, streak 2, drawdown, droughts all hand-checked) and DRY on main for 12-22: live ALL/ALL 6 built 0 graded 6 pending, health FAIL (pending + verifier), as expected before grading. First real rows: after the 12-23 grade.

## 4. New methods (web + as-of tests on the historical shadow rows)
Data: nba_research.x_roi_r9_slips run r9dump = per-slip profit and game ids of the primary chain UDBR+UDHR (P3L2G6, regular+lower_payout, 2025-26 from 2026-01-01 and 2026-27), playoff window 04-14..06-30 removed (builder skips it): 154 days, 887 slips, 5.8 slips/day, ROI +18.7% (25/26 +18.9, 26/27 +18.2), 53% losing days, longest losing run 8, max DD 28.0u (unit stake), longest underwater 16 days. In-sample/ex-post caveat as in the earlier rounds (the sets were selected on these days); every rule below is tested as-of (parameters from days < t only). Rule comparison uses EQUAL TURNOVER (rescaled to the baseline's total staked) so DD/drought are comparable.
**Sources (what was verified by fetch):** MacLean-Ziemba-Blazenko, "Growth versus security in dynamic investment analysis", Management Science 38(11), 1992 (fractional Kelly as a growth/security trade-off: https://ideas.repec.org/a/inm/ormnsc/v38y1992i11p1562-1585.html); Jacot & Mochkovitch, "Kelly criterion and fractional Kelly strategy for non-mutually exclusive bets", JQAS 19(1), 2023 (simultaneous correlated bets = concave optimisation solved numerically, fractional version shifts allocation: https://www.degruyterbrill.com/document/doi/10.1515/jqas-2020-0122/html); Hakobyan & Lototsky, "Optimal Betting: Beyond the Long-Term Growth", arXiv:2503.17927 (fluctuation variance rises with the fraction, plug-in Kelly biased upward under estimation error: https://arxiv.org/html/2503.17927v1). Listed by title only (not fetched): Baker & McHale 2013, "Optimal betting under parameter uncertainty: improving the Kelly criterion" (Decision Analysis 10(3)); Grossman & Zhou 1993, "Optimal investment strategies for controlling drawdowns" (Mathematical Finance 3(3)).
**4.1 Correlation of same-slate Under slips (the quantity Kelly needs)**
| measure | value |
|---|---|
| pair profit covariance / variance, slips of one day sharing a game | +0.278 (n=2006 pairs) |
| same, slips sharing no game | +0.046 (n=142) |
| slips touching a shared game per day (mean) | 13.0 (of 5.8 slips x ~4 legs) |
| variance of the day's total profit vs the sum of independent slip variances | 41.0 vs 18.0 -> design effect 2.28 |
So a stake sized as if the 5.8 slips were independent over-bets by about 2.0-2.3x; Under clusters (low scoring, early benches) win and lose together.
**4.2 Correlation-aware fractional Kelly (stake level; ROI is not changed by the level, only DD/ruin is)** Empirical-Kelly on the day outcomes (correlation embedded), 100-day block bootstrap x 4000 paths, honest-deflated ROI 12% (observed +18.7% minus a haircut, consistent with 'honest +8..+14'):
| stake (x corr-aware full Kelly = 1.90% of bankroll per slip) | per slip % bankroll | median 100-day wealth | P(final<1) | P(maxDD>=30%) | P(maxDD>=50%) | median maxDD | median longest underwater |
|---|---|---|---|---|---|---|---|
| 0.25x | 0.47% | 1.31 | 17.5% | 10.6% | 0.2% | 19.5% | 42 d |
| 0.50x | 0.95% | 1.60 | 21.1% | 69.6% | 13.8% | 35.3% | 43 d |
| 0.75x | 1.43% | 1.82 | 24.7% | 95.7% | 48.3% | 49.5% | 46 d |
| 1.00x | 1.90% | 1.83 | 28.7% | 99.6% | 77.8% | 61.7% | 49 d |
| 2.02x = naive independent-slip Kelly | 3.84% | 1.03 | 49.3% | 100% | 100% | 90.0% | 62 d |
Full Kelly at deflated ROI 8%: 1.20%/slip; at 18.7%: 3.15%/slip (quarter 0.79%). **Rule: the daily budget (all slips of the day) should be <= ~2.7% of bankroll at quarter-Kelly on an honest 12% ROI (<= 5.5% at half-Kelly, which already has a 70% chance of a 30% drawdown in 100 days).** This is a bankroll-sizing rule for the owner's stake ladder, not a profit rule. Not wired anywhere.
**4.3 As-of rules tested for lower DD/drought without lower ROI (equal turnover; base: ROI +18.7 (25/26 +18.9, 26/27 +18.2), DD 28.0u, drought 16 d, losing days 53%, run 8)**
| rule | best/representative variant | ROI (25/26, 26/27) | DD | drought | verdict |
|---|---|---|---|---|---|
| exposure budget: per-game slip cap G, per-day slip cap N (drop later slips) | G4 N6 (drops 119 of 887 slips) | +21.9 (+25.2, +16.6) | 27.7u | 17 d | no: 26/27 falls, DD/drought unchanged; N<=5 raises DD to 29-52u and droughts to 30-77 d |
| exposure budget G5 N6 | | +21.8 (+23.0, +19.7) | 29.3u | 13 d | no: DD +5%; ROI gain is the 38 dropped slips (ex-post), fragile |
| as-of Kelly-proportional stake (mu_t/var_t expanding window, clip [.5,1.5]) | all 12 clip/window/k variants | +11.7..+21.5 (26/27 +8.6..+17.0) | 21.0-29.2u | 17-67 d | no: 26/27 ROI below the base +18.2 in 12 of 12 variants; DD down only where droughts get longer |
| drawdown-scaled stake (m = max(floor, 1 - lam*DD/ref)) | 12 variants | +10.5..+15.9 | 25.5-32.4u | 42-67 d | reject: lower ROI, longer droughts (cuts stake at the bottom, misses the recovery) |
| set pause on drift (rolling W-day ROI < -x, virtual tracking, resume at -x/2) | W10: x .1/.2/.3; W15 x .1 | +10.0..+16.9 | 32.2-51.4u | 41-59 d | reject: DD up to 1.8x; W>=20 never triggers (0 paused days) |
| random pause (placebo, same duty cycle 10/20/30%) | 300 draws | median +18.6 | median 30.6 / 34.6 / 40.3u | 21-24 d | pause rules do worse than random pausing: stakes cut after losses miss mean reversion |
| loss-streak cut (x0.5 or 0 after n losing days) | n=4 f=0.5 | +17.4 (+19.5, +13.9) | 22.0u | 13 d | not robust: n=4 triggers rarely (few events), 26/27 ROI -4.3 pts; n=1,2 raise DD/drought |
**Verdict: nothing in 4.3 passes 'lower drawdown AND drought without lower ROI in both seasons'.** The only evidence-backed change is the stake LEVEL (4.2), which reduces drawdown risk without touching ROI, and the structural cap already in the builder (P3 L2 G6): a tighter game cap G5/G4 changes ROI by sampling luck, not by lower variance. No set-level pause or drawdown scaling is recommended; the CUSUM tracker (x_tracker) stays a monitor only.
Limitations: 154 days, sets chosen on these days, day-level bootstrap treats days as iid, streak rules have few trigger events, no shadow-row history of the 2026-27 builder yet (first live row is 12-22).

## 4b. Caution seen in the 12-22 v3.7 DRY (adaptive TEST run 51201274526, 23:50Z, DATE=2026-12-22)
v3.7 on the 12-22 board would build only UD2 x3, UD2X6 x1, PP5 x3; UDBR/UDHR/UD4/UD4X2/UDTH/SHXH/SHXN built 0 slips (UD Prediction legs removed before ranking: 564 per primary pool, 664 for the UD2/UD4 pools; avail_vetoed_unique_legs=0 although 15 players are Out/Doubtful, i.e. none of them was in a qualified pool). 12-22 is a 3-game slate; on 12-23 (15 games) the primary sets should fill. The verifier gives WARN 'primary set(s) empty' rather than FAIL, and the daily table shows UDBR/UDHR rows only when built. If UDBR/UDHR are empty on a normal 12-23 slate, check ud_line_flags coverage (prediction_market flag share) first.

## 5. 12-23 operations checklist (cron-independent)
| time (UTC) | action | check |
|---|---|---|
| ~21:16-22:12 | Worker dispatches P3 (21:16:03) | P3 finish time |
| P3 finish + 2-4 min | adaptive workflow_run builds (EARLY_N 240 now) | x_extra_adaptive row 'run', 'workflow_run' |
| +5 min | `research_extra_verify.py DATE=2026-12-23 PHASE=build` | rows (UDBR/UDHR/UD2/PP5/..), once_only, availability counts, no Prediction/PP goblin |
| 22:00 / 23:00 / 23:30 (T-120/-60/-30 for a 00:00Z tip on 12-24) | dispatch nba-final-recheck env `RECHECK_T=120|60|30 DATE=2026-12-23` (crons expected hours late) | recheck_stamps PASS |
| 23:20+ | health evening DRY=0 (writes x_extra_health) | row PASS/WARN |
| 12-24 15:05+ | `MODE=grade` dispatch of nba-final-slips if cron has not fired; legs refresh; tracker+daily (`DAILY_ONLY=1`) | verifier PHASE=grade, status_betr (BT rows void_review), daily health row PASS |

## 6. Handoff table
| item | status | evidence |
|---|---|---|
| 1 verifier | DONE (nba/research_extra_verify.py, 19 checks) | 12-22 PASS=13 FAIL=0; 12-21 backfill FAIL=6 (expected) |
| 1 builder gate defect | FIXED (EARLY_N 240) | P3 ends 21:34-21:46Z on normal days, gate skipped at >110 min |
| 1 12-22 T-30 stamp | DONE manually 23:48:13Z | 6/6 stamped, 0 changes |
| 2 cron lateness | DONE | 82 firings, median 5.4 h, p90 10.4 h, min 2.6 h; new workflows 0 scheduled firings |
| 2 trigger chain | DESIGN ONLY | P3 workflow_run (+3.6 min), Worker dispatch (13-71 s), P2A-chain grade; Worker/token changes need owner approval |
| 3 x_extra_daily v2 | DEPLOYED, first rows after 12-23 grade | DRY ok; per app/set, drawdown, drought, health PASS/FAIL, LIVE_START 12-22, nothing backfilled |
| 4 methods | DONE, no ROI-neutral DD/drought reducer | only stake level (<=2.7% bankroll/day at quarter-Kelly, design effect 2.28) |
| 5 log | this file |  |
