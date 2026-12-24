# X2 daily scoring (written 2026-12-24)

Availability minutes, final HP and final score for every posted leg on five apps, computed before first tip with the research formulas. Additive: the existing scoring and slip pipeline is not switched. Research tables `nba_research.x2_daily_*` only.

## Files
| file | role |
|---|---|
| `nba/x2_daily_avail.py` | as-of availability-adjusted minutes; same function for history and live; strict per-leg injury-report cut-off |
| `nba/x2_daily_final.py` | baseline (interim base2 path), final HP (`research_x2_final.build` / `final_of`, imported unchanged), score, verify |
| `.github/workflows/nba-x2-daily-scoring.yml` | runs the two, then `nba/research_x2_forward.py` (MODE=run) as the last step, continue-on-error |

## Tables
`x2_daily_runs` (run log: date, stage, rows, duration, status, error, info), `x2_daily_avail`, `x2_daily_base`, `x2_daily_base_cal`, `x2_daily_models` (stored monthly models), `x2_daily_params` (copy of the month's fitted parameters), `x2_daily_final` (`hp`, `score` = strict price rule; `hp_hist`, `score_hist` = history price rule; `pre_tip`; 30 dates kept). About 27 MB in total on 2026-12-24, `x2_daily_final` 19 MB of it for one date of 48,045 legs (so roughly 0.6 GB if all 30 retained dates were that large; lower KEEP_DATES if that matters).

## Schedule
| trigger | what runs |
|---|---|
| P2A completed (about 11:30-12:00 UTC, 6:30-7:00 ET) | availability + baseline (`pre`), then forward tracker (this is also when last night is graded; the tracker step runs after P2A even on a no-slate day) |
| X2 Legs Daily completed (after P3) | `score`, then forward tracker |
| cron 12:47 UTC (7:47 ET), 18:37 UTC (13:37 ET), 23:17 UTC (18:17 ET) | fallbacks; GitHub crons on this repo start 2-5 h late, so do not rely on them |
| cron 13:23 UTC on the 1st | fit that month's baseline models (about 13 min) |

The gate skips a run when there is no slate, when these exact legs are already scored, or when P3 is in progress (non-manual runs). The slate day rolls at 04:00 ET.

The forward tracker does both things in MODE=run: it selects (new rules R26+ only before first tip) and grades any pending pick whose box scores are complete. There is no separate grading mode.

## 2026-12-25 (first tip 17:00 UTC = 12:00 ET): game 1 is at risk
Scheduler rule (`computePlan`): P2A 11:30, P2B 14:41, P3 16:31 UTC, P3 deadline 16:30. Recent P3 runs took 18-55 minutes and Legs Daily runs after P3 ends, so the automatic chain will probably score after 17:00. Effect: legs of the 17:00 game are skipped and the run is logged `missed_pre_tip_partial` (the four later games, 19:30 UTC onward, are scored pre-tip); the tracker's R26+ rules log `missed_pre_tip` for the whole day, and R1-R12 picks stored after 17:00 are labelled `stored_after_tip`.

Manual way to beat it (an owner decision, because it runs during P3): after P3's step "Archive boards into Postgres" is done (roughly 16:40-16:50 UTC), dispatch `NBA X2 Legs Daily` with mode=pretip, wait for it, then dispatch `NBA X2 Daily Scoring` with tasks=auto (the automatic chain stands aside while P3 runs). Boards archived later (Betr harvest) are not in that first pass, and the tracker freezes an R1-R12 selection on whatever board exists then. The clean alternative is an earlier P3 for that one date in the scheduler (production change, not made here).

## Re-run a date
Dispatch the workflow with `tasks`:
- `auto` with `date=YYYY-MM-DD`: what the schedule would do for that date
- `pre:DATE`: availability + baseline before legs exist
- `score:DATE`: live scoring; writes only games not yet tipped
- `replay:DATE`: rebuild a past date as if pre-tip (refused when real pre-tip rows exist)
- `bundle:YYYY-MM`, `base:DATE`, `verify`

## Proof results (production run 51646189071, 2026-12-24)
| check | result |
|---|---|
| monthly baseline refit vs `x2_base2`, 3,726 rows | max abs difference 0.0 (mean, phi, exp_min) |
| live-mode baseline vs `x2_base2`, 12-05, 12-10, 12-15, 12-20, 12-22 | 0.0, no missing or extra rows |
| final HP and score with research inputs, 2025-01-15, 2026-01-15, 2026-11-15, 2026-12-15, 2026-12-20 (4,451-32,073 legs) | max abs difference 0.0, no NaN mismatch |
| same with daily availability instead of `x2_avail_minutes` | hp max abs difference 0.0257 / 0.0122 / 0.0044 / 0.0088 on the dates reported, score max 0.039 |
| availability rebuild vs `x2_avail_minutes`, 10 dates, 1,813 common rows | p_play 0.000; inputs differ on 1 row; e_min differs on 1,803 rows (mean abs 0.07-0.18 min by date, max 2.58) |
| stored-model determinism, two separate runners, `pre:2026-12-25` (runs 51652442754 and 51655040937) | 159 rows, identical hash of e_min, p_play, fresh25 |

The e_min differences against the old table are attributed to the minutes model being refit (an inference: the other inputs match). Since commit 6907b1b the fitted model is stored per month, so a rebuild equals the live value. The stored research table was not rewritten. History has 527 rows the daily function does not produce: 519 on 2025-01-15 and 2025-03-12, where `nba_calendar.slate_games` has no rows, and 8 players history included only because the box score showed they played. The spread rule matches the stored December signals on 132 of 134 games.

## Per-leg availability cut-off
`research_x2_avail.py` uses one median board snapshot per game, so a leg could see an injury report stamped after its own snapshot. The daily path applies the cut per leg. On the sampled dates with legs no leg was affected (snapshots 21:18-21:34 UTC cross no report boundary ahead of the median), so it changed nothing there; it protects future days with staggered captures.

## Sharp price rule: owner decision needed
Strict rule: the sportsbook price must be stamped at or before the app board snapshot. On 2026-12-23 the book quotes are stamped 21:25:56-21:26:48 UTC, later than the PrizePicks, Underdog, Sleeper and Fliff Sportsbook boards (21:18-21:22). Replay of that date: 20,696 legs priced, 14,348 lost their price as late; max abs hp difference between strict and history price 0.118. The history (`x2_legs.p_mkt`, `x2_final_out`) used those later prices. Both are stored (`hp`/`score` strict, `hp_hist`/`score_hist` history rule). Either pick one as canonical and refit/rebuild on it, or capture the books before the app boards. Any back-test edge that leans on the history price may not be available live.

## Baseline source
Interim path (`x2_base2` where it has the date, else `x2_daily_base`, same functions). `x2_baseline_v2` exists and has 2026-12-25 CORE rows, but it is a different formula: on 2026-12-22 all 75 joined rows differ (max abs exp_min 2.34, first-prop mean 1.38), and its doc says it is not certified. Switching means setting BASE_TABLE, refitting the final-HP parameters on v2 and rebuilding the back data. The forward tracker picks its own baseline (BASE_SRC=auto: v2 first), so its R1-R12 baseline rules use v2 while `x2_daily_final` uses base2.

## Known gaps
- Strict-rule HP is not materialised for the whole back data, only for replayed dates.
- Final-HP parameters: no refit for January 2027 yet; the latest month is used with a warning.
- `nba_stats.player_period_log` stops at 2026-12-10, so period-prop inputs are stale.
- The forward tracker still lists R10 and R13-R25 as not scored; its file was not edited.
- Injury reports are only as fresh as the other pipelines ingest them. None was ingested for 12-25 yet on 2026-12-24.
- A month's first baseline fit needs about 13 minutes (more if its calibration is missing).
