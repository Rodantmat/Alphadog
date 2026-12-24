# X2 LEGS DAILY: keeping nba_research.x2_legs current

Written 2026-12-24. Script `nba/x2_legs_daily.py`, workflow `.github/workflows/nba-x2-legs-daily.yml`.
The script imports the builder `nba/research_x2_legs_build.py` and calls its `process()` per date, so history and new days use one set of formulas
(sportsbook source rule and Bovada exclusion are inside the builder since 2026-12-24, see X2_LEGS_REPAIR.md).
One thing is not the builder's code: the fallback grader `grade_one` (a copy of the builder's outcome block, section 2).

## 1. Schedule

| Stage | Trigger | UTC | ET (winter / summer) |
|---|---|---|---|
| pretip | when "NBA P3 Afternoon Light" completes | follows P3 | follows P3 |
| pretip fallback | cron `53 22 * * *` | 22:53 | 17:53 EST / 18:53 EDT |
| grade, backfill, cert | cron `13 15 * * *` | 15:13 | 10:13 EST / 11:13 EDT |

- GitHub crons on this repo have been measured 2-4 hours late. Treat the cron times as earliest times.
- Early tips: P3 itself is scheduled from the slate (first tip minus 30 min when that is earlier than 13:15 PT), and pretip follows its completion. The 22:53 UTC fallback is too late for an early slate.
- pretip stands aside while P3 is in progress. Grade mode has no such guard, so a late cron can run beside another pipeline. It writes only research tables.
- One run at a time (concurrency group `alphadog-nba-x2-legs-daily`), timeout 30 min, no commits, no deploys.

## 2. Stages

- **pretip**: needs a 'window' board snapshot at least 5 min old, and sportsbook rows unless less than 60 min remain to the first tip. Builds the date, blanks `stat_actual, won, void, void_reason`, and inserts only apps that have no row for the date. A stored app is never re-captured. Legs whose own game had already tipped at insert time are counted in the run log (`legs_inserted_after_own_tip`); their board capture is still pre-tip.
- **grade**: waits for box scores (and quarter data) of every game until the date is 3 days old. Adds missing apps (logged as stage `backfill`), then updates the four outcome columns only where `void IS NULL`. Outcomes come from a same-code rebuild; a stored leg that is not in the rebuild is graded by `grade_one`. Differences in `mult`, `p_mkt`, `opp` between pre-tip and rebuild are logged (`feature_drift_pretip_vs_rebuild`) and the stored pre-tip values are kept.
- **cert**: writes one row per date to `nba_research.x2_legs_cert_daily`.
- **repro** (2026-12-24): after grading, rebuilds the newest graded date and compares every non-key column with the stored rows. Run-log stage `repro` (ok / mismatch by column and app); a mismatch also flags the cert row `NOT REPRODUCIBLE` and raises a workflow warning. Changes nothing in `x2_legs`.
- Grade mode with no dates picks up, within the last 14 days: dates with no PrizePicks/Underdog/Sleeper rows, ungraded pre-tip dates, and dates not certified with 0 pending.

## 3. How to re-run a date

Actions > NBA X2 Legs Daily > Run workflow, with `mode` and `dates` (`YYYY-MM-DD[,YYYY-MM-DD]`).

- `grade` / `backfill`: add what is missing and grade what is ungraded. Safe to repeat.
- `cert`: recompute the certification row.
- `determinism`: rebuild vs stored (stage `determinism`), two builds from shuffled inputs (`determinism_shuffled`), stored-row grader self-test (`grader_selftest`). Writes only run-log rows (and the cert flag on a mismatch).
- `pretip`: capture a date (only before its games).
- Existing rows are never recomputed or deleted. Changing a stored date is a separate, owner-approved operation.

Run log: `nba_research.x2_legs_runs` (date, stage, status, rows by app, duration, `backfilled`, detail, error, GitHub run id). The backfilled flag lives here and in the cert table; `x2_legs` has no such column.

## 4. Determinism and 5. Bovada (superseded 2026-12-24)

The source ties (10-20..11-21), the mutable team rows and the Bovada handling were repaired; the rule, the rows changed and the proof are in
`X2_LEGS_REPAIR.md`. Only the defective ParlayAPI Bovada rows are excluded now; Odds API Bovada rebounds / assists for 10-20..11-04 are
back in the table. `nba/capture_parlay_props.py` still maps by `market_key` alone, so the defect can return if that feed returns.

## 6. Backfill done 2026-12-24

| App | 2026-12-22 | 2026-12-23 |
|---|---|---|
| prizepicks | 3,622 | 16,978 |
| underdog | 2,387 | 9,024 |
| sleeper | 1,797 | 7,859 |
| betr | 2,154 | 10,332 |
| fliff_sb | 1,038 | 4,536 |
| fliff | 756 | 3,406 |
| total | 11,754 | 52,135 |

These were the only missing 2026-27 game days (10-20..12-23). No 2025-26 slate date lacks PrizePicks/Underdog. 2024-25 was not gap-checked (`nba_calendar.slate_games` has no rows for it). Fliff pick'em is absent 10-20..10-25 and 12-11 (not investigated).

## 7. Certification (2026-10-20..12-23)

62 game days, 1,503,667 rows: 0 duplicate keys, 0 rows captured after tip, 0 ungraded pending, 62/62 passed. "Passed" means rows exist, no duplicates, nothing captured after tip. It does not certify prices or multipliers.
43 days carry a warning for an app more than 40% away from its 14-day median row count; slate size drives much of this, but each warning was not examined.

Against `nba_research.legs_graded_live` (12-17..12-23, the days both exist), 0 differences in `won` and in the stat value:

| App | matched | both graded |
|---|---|---|
| prizepicks | 41,993 | 40,952 |
| sleeper | 21,905 | 21,402 |
| underdog | 14,829 | 14,395 |
| fliff | 12,636 | 12,348 |

Betr and fliff_sb are not in the live table.

| App | days | rows | sharp price share (p_mkt) | multiplier source |
|---|---|---|---|---|
| prizepicks | 62 | 491,871 | .339 | captured 4.4%, modelled 54.9%, table_constant 27.4%, missing 13.3% |
| underdog | 62 | 318,234 | .314 | captured |
| sleeper | 62 | 221,676 | .478 | captured |
| betr | 55 | 257,540 | .355 | missing 100% |
| fliff_sb | 62 | 127,926 | .667 | captured |
| fliff | 55 | 86,420 | .885 | captured |

## 8. Open reliability issues and unverified items

1. Source ties: repaired (X2_LEGS_REPAIR.md).
2. Upstream box-score rows are mutable; the daily `repro` stage detects drift but cannot restore old inputs.
3. Pre-tip rows resolve names and teams from logs as they stand before the game; a debutant or traded player can differ from a later rebuild.
4. Rows the rebuild would add to an app already captured pre-tip are not inserted (counted as `rebuild_keys_not_stored`).
5. Betr has no per-leg multipliers. PrizePicks goblin/demon multipliers are mostly modelled and the model overstates on selected legs (`X2_ALT_R1.md`).
6. Pre-tip rows have `won` and `void` NULL until graded; filter on them in studies.
7. Not yet exercised on real data: the pretip insert, the grade UPDATE, the `workflow_run` trigger and both crons. Only dispatch runs have happened (pretip tested on 2026-12-20: nothing to insert). First real slate: 2026-12-25, first tip 17:00 UTC. Check the run log that day.

## 9. Cost

Each workflow run takes roughly 1.5-3.5 min of runner time. Backfill compute was 7 s (12-22) and 21 s (12-23). Sizes on 2026-12-24: `x2_legs` 992 MB (977 MB before), `x2_legs_runs` 144 kB, `x2_legs_cert_daily` 120 kB, database 83 GB.
