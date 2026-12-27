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

## 10. Changes of 2026-12-25 (supersede anything above or in X2_DAILY_SCORING.md / X2_FINAL2.md that says otherwise)

**Gate defect.** Scoring run 51816910778 (16:47:12 UTC, started by the legs job) skipped everything: the gate saw P3 still running and set `go=0` before looking at the legs. 15,870 scoreable legs existed, no scores, first tip 17:00 UTC.

**Scoring trigger now.** A running P3 makes the scoring gate skip only when there are no legs yet. Legs present and not scored are scored, whatever P3 is doing. The monthly bundle cron still stands aside for P3. Replay of the gate with the 16:47 state: old `go=0`, new `go=1`.

**Early-slate rule (legs).** The legs workflow also listens to P3 `requested`. If the first tip is within 150 minutes of that event and no legs are stored for the date, job `wait` polls every 60 s (at most 40 minutes) until the `window` rows of PrizePicks, Underdog, Sleeper, the sportsbooks and Betr are archived (8 minutes after sportsbooks plus at least one DFS app, it stops waiting for the rest), then the legs job runs while P3 is still going. Other days: unchanged, P3 completion starts it. The completion run adds apps that were missing (Fliff Pick'Em). The concurrency group is now on the `legs` job only. Not yet exercised by a real P3 event; first chance 2026-12-26 (first tip 18:00 UTC).

**New columns of `x2_legs`** (rules of X2_PLAY_R1.md): `side_status` (1 open, 2 unknown, 3 closed), `special` (0 none, 1 goblin, 2 demon, 3 adjusted_odds, 4 flash/promo, 5 boost/discount/Betr tier), `prediction_market`, `evidence_ts` (fetched_at of the board file). Filled from the board files in git after the pretip insert and after grading; only rows with `side_status` NULL are written; a leg whose board file cannot be matched stays NULL until grading, then 2. PrizePicks matches a file at most 15 minutes older than the row's snapshot. `fliff` = 1 from the pick'em table. `fliff_sb` and `pick6` are not covered by the audit and are 2. Modes: `playcols` (fill a date or range).
Backfilled 2026-10-20..2026-12-25 from the raw board history (not copied from `x2_play_v`), 63 slate dates, 1,521,607 rows. Against the audit 10-20..12-23: every audit "closed" is 3, no audit special or unknown leg is playable. Differences: Underdog 10-20..10-30, board files without an option status give 2 where the audit says open; some Betr alternates the audit calls open are status 1 with `is_alt` true.

**`x2_daily_final` / `x2_daily_final2`** also carry those four columns plus `play_ok` (status 1, special 0, not prediction, not alternate, board before tip) and `play_rank` (rank by score among `play_ok` rows per date, app, side). Written after scoring; earlier columns unchanged. NULL means not classified when scored (possible on an early slate if P3 had not committed its board files; `x2_legs` is authoritative and is what the tracker reads).

**Official settlement.** Grade mode writes `x2_settle_legs` for graded dates after 2026-12-23 (functions of `research_x2_settle.py`), re-settling the last 6 days each run. Check: 12-23 recomputed, 52,135 rows, 0 differences from the stored rows (mode `settlecheck`, writes no settlement).

Run log of this change: `nba_research.x2_chainfix_log`.

## 11. Changes of 2026-12-26 (added 2026-12-27 UTC)

- **Fliff pick'em second pass on early slates** (modes `fliffwait` / `fliffcheck`, job `fliff`): production stores that board minutes before the first tip, after the main pass. The job waits for it (gives up 60 s before tip), adds only `fliff` rows, scores Fliff and runs the tracker for Fliff rules. Rows a pre-tip pass inserts after the slate's first tip carry `late_insert` = true (12-26: 1,764 Fliff rows, no picks made from them). Replays on 12-23 and 12-25 matched; the live path has not run on a real early slate yet.
- **Grading also on P2A completion**: the workflow runs mode `grade` when "NBA P2A Results (last night)" completes, besides the 15:13 UTC cron (on 12-26 that cron fired 4 h 12 min late). To be verified on 12-27.
- **Discounted PrizePicks lines**: `special` = 6 for dates from 12-27 on (X2_DEFECT7_R1.md), so `play_ok` is false.
- **Period-combo grader** (pushed 23:44 UTC 12-26): Underdog 1st-quarter / 1st-half combos had no stat mapping. Graded from the repo quarter files. `x2_settle_legs` got the added columns `combo_status` / `combo_actual` / `combo_src`; `status` is not changed. **Readers use `coalesce(combo_status, status)`.** Test run (grade, 12-25): 30 legs filled in `x2_legs`, 60 settlement rows given `combo_status`, 201 left without period data. Forward picks unchanged (12-25: 307; 12-26: 413).

## 12. Repro mismatch of 2026-12-25 (10 PrizePicks flags): traced, explained, closed (2026-12-27 UTC)

Run-log stage `repro` (16:09 and 23:46 UTC 12-26): 17,940 of 17,940 legs matched; `mult_src` differs on 3 rows and `mult_model` on 7. They are **7 rows, not 10** (the 3 are among the 7). All are PrizePicks demons, side O.

| player | prop | line | stored mult / mult_src / mult_model | rebuilt mult_src / mult_model |
|---|---|---|---|---|
| Giannis Antetokounmpo | threes_made | 1.5 | NULL / missing / NULL | modelled / 2.753 |
| Giannis Antetokounmpo | threes_made | 2.5 | NULL / missing / NULL | modelled / 5.764 |
| Neemias Queta | threes_made | 1.5 | NULL / missing / NULL | modelled / 2.753 |
| Jose Alvarado | points | 9.5 | 2.5 / captured / NULL | captured / 3.058 |
| Jose Alvarado | points | 14.5 | 6.074 / captured / NULL | captured / 5.764 |
| Tyler Kolek | points | 9.5 | 2.833 / captured / NULL | captured / 3.058 |
| Tyler Kolek | points | 14.5 | 6.942 / captured / NULL | captured / 5.764 |

("rebuilt" values: read from today's `nba_market.pp_leg_price`, the builder's source; the differing rows equal the run log's counts.)

**Cause.** `mult_model` is the factor of view `pp_leg_price`, which takes a missing anchor line from `nba_market.pp_anchor_rescue`. The rescue rows of these 7 keys were created 2026-12-25 16:47:41 UTC; the legs pre-tip pass ran 16:42:19 to 16:47:07. At capture they had no anchor, so no model factor; the rebuild sees the rescue. It is input arriving after the capture, not a change of the payout model (current model version dated 2026-09-21).

**Effect.** None on picks or results. The 7 rows are `special` = 2, which no playable rule accepts, and none is in `x2_fwd_picks` for 12-25. `mult`, `line`, `won` and the settlement are equal; `mult_src` / `mult_model` are descriptive. They are in `x2_daily_final2` as scored specials (scored from the stored `mult`; the 3 with `mult` NULL have no break-even there). Stored rows were not changed and no code was changed. A slate where the anchor rescue runs after the legs pass can show the same flag again; check `pp_anchor_rescue.created_at` first.
