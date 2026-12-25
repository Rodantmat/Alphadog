# X2 SPACE PLAN - `nba_research.x2_*` only (read-only audit, 2026-12-25 ~01:00-01:15 UTC)

Nothing was deleted, dropped, truncated, vacuumed, altered or written in the database. Every action below is a proposal for a later, signed-off run. Nothing outside `x2_*` is proposed for removal. Extends section 6 of `X2_RETIREMENT_PLAN.md` (there: 85 relations, 2.7 GB; now 165 tables + 7 views).

## 0. Method and limits
- x2 footprint **4,545 MB** (database 91.5e9 bytes, about 85 GB). MB = 1,048,576 bytes; GB = 1,024 MB.
- Sizes: `pg_total_relation_size`; rows: `reltuples` / live-tuple counters; bloat: `pgstattuple_approx` on the main suspects, width estimate from `pg_stats` for the rest over 9 MB.
- Write time is not stored by Postgres; "last analyze" is the proxy.
- Readers: name match over the x2 scripts fetched one by one from main (the `nba/` listing stops at 1,000 entries, so a script not named in a doc or table family could be missed) and the three x2 workflows. The whole repo and the main UI worker were NOT searched. `pg_views`, `pg_proc`, `pg_depend`, foreign keys and triggers were checked: only x2 views and the function `x2_bv2_price` reference x2 tables. No `cron.job` table in this database; no `x2_trash` schema yet.
- "none found" means no script other than the creator names the table.
- Work was running during the audit (`x2_play_legs` rebuilt at 00:44, `x2_final2_scores` analyzed 01:06, `x2_port2_out` being queried): sizes of those move.
- "Created by": `r:name` = `nba/research_x2_name.py`; others are `nba/<name>.py`. Rebuild runtime of closed-study tables is not recorded anywhere I read; each is one `nba-research-run.yml` run (limit 340 min). Known: baseline v2 history 45 min (46 runs), monthly daily bundle 803 s, daily `pre` stage 167 s.

## 1. Classes
| class | MB | meaning |
|---|---|---|
| LIVE-DAILY | 2,276 | read or written by legs daily, baseline v2, daily scoring or the forward tracker |
| SUPERSEDED | 773 | phase 1-3 bands and slips, `x2_model_p`, legs-repair images |
| IN-WORK | 665 | final scoring v2 history, play audit, port2 |
| INTERMEDIATE | 631 | closed-study working tables, rebuildable by re-running the script (not guaranteed identical: `x2_legs` was repaired after several studies) |
| EVIDENCE | 204 | result tables behind published numbers |

## 2. Stages (in order)
| stage | what | frees MB | cumulative | x2 left | risk |
|---|---|---|---|---|---|
| 1 | Bloat and rarely used indexes, no data removed | ~163 | 163 | 4,382 | short exclusive lock |
| 2 | Export-then-drop phase 1-3: `x2_bands`, `_bands_packed`, `_bands_placebo`, `x2_slips_*`, `x2_layers`, `x2_portfolios` | 509 | 672 | 3,873 | low: only phase scripts and the closed UD model check read them |
| 3 | Export-then-drop closed-study intermediates (631) and legs-repair images (29) | 660 | 1,332 | 3,213 | low-medium: some studies are hours old |
| 4 | Export-then-drop `x2_model_p` and view `x2_model_legs` | 235 | 1,567 | 2,978 | medium: UD shadow and UD model check read the view |
| 5 | Compaction with code change: settlement exceptions (~270), play-legs codes (~150), drop `x2_final2_scores_ad` (~25) | ~445 | 2,012 | 2,533 | medium: needs a 0-difference proof |
| 6 | After the daily job leaves base2: `x2_base2`, `_props`, `_cal`, `_eval` (93); baseline v2 model bundles older than 2 months (~115) | ~208 | ~2,220 | ~2,325 | higher: forward tracker and reproduction |

Reclaimable now with no data removed: **~163 MB** (optionally +50 to 100 MB from `x2_legs`). After conditions are met: **~2,060 MB** more.

### Stage 1 detail (not run)
| action | size now | reclaim | notes |
|---|---|---|---|
| `VACUUM (FULL, ANALYZE) nba_research.x2_signals_player` | 255 | ~125 | 52% free space: every row updated twice (216,582 updates on 108,291 rows). Read daily by `x2_bv2_core` (positions) |
| same, `x2_baseline_v2_maps` | 20 | ~10 | 51% free after delete and re-insert |
| same, `x2_daily_final` | 19 | ~9 | recurs: delete and re-insert each run |
| same, `x2_legrank_scores`, `x2_legrank_out` | 71 | ~13 | |
| `DROP INDEX` `x2_thin_fantasy_i` (0 scans), `x2_thin_proj_i` (7), `x2_mlpred_proj_i` (4) | 6 | 6 | undo: `CREATE INDEX ... (game_date, player_id)` |
| optional `VACUUM FULL x2_legs` | 1,008 | 50-100 | 68,812 updated rows left ~52 MB free (5%). Needs ~1 GB temporary disk and blocks legs daily, scoring and studies. Not worth it now |

Lock and time (estimates, not measured): VACUUM FULL takes ACCESS EXCLUSIVE and writes a new copy. Each table under 300 MB: seconds to under a minute on this server; `x2_legs`: 1-3 minutes plus WAL. Run one at a time, outside P2/P3 and x2 job windows, with `SET lock_timeout='5s'`.

### Stage 5 detail
- `x2_settle_legs` (318 MB): `status = box_status` and `flags = 0` for all but 485,993 of 3,918,895 rows. Store only those (about 45 MB) and rebuild the name as a view: `x2_legs` left join exceptions, default status derived from the box grade. Readers stay unchanged. Proof required before the drop: view equals table on all rows (count and hash). `research_x2_settle.py` must write the new form.
- `x2_play_legs` (347 MB, 3,474,604 rows, being written): repeats the text key of `x2_legs` plus text `reason` and `src`. Smallint codes and ids would give about 190 MB. Cheapest to change now, in `research_x2_play.py`, before readers appear. Do not VACUUM it while it is being rebuilt.
- Top-N per day is not proposed for any leg table: the studies and the walk-forward fits read all legs.

## 3. Export-then-drop: the five conditions
C1 replacement exists for every date and is certified; C2 nothing live reads it; C3 product, not a captured ingredient; C4 tested recovery route; C5 logged.
| group | C1 | C2 | C3 | C4 | C5 |
|---|---|---|---|---|---|
| stage 2 | NOT MET formally: closed study, no like-for-like replacement; owner sign-off that it is scratch | met (phase scripts only) | met | NOT MET | NOT MET |
| stage 3 intermediates | NOT MET formally, same sign-off per study | met for the daily jobs; manual readers: `timing_legs` (news, ppbv, r6test), `profile_player` (minrisk), `thin_proj` (thinline), `betr_under_legs` (5 scripts), `port_legs` (udv) | met | NOT MET | NOT MET |
| stage 3 repair images | NOT MET until the repair is accepted; `x2_legs_repair_before` is the only copy of the old values (no committed writer found) | `_before`: rerun; `_new`: gates | met | NOT MET | NOT MET |
| `x2_model_p` | NOT MET: final2 is the replacement; its 2026-27 read and certification are not recorded in `X2_FINAL2.md` | confirm the UD shadow tracker will not run again on `x2_model_legs` | met | NOT MET | NOT MET |
| `x2_base2` set | NOT MET: baseline v2.2 is certified (draft, identity only) but the daily job and R13-R25 inputs are still base2 | NOT MET (`x2_daily_final`, forward) | met | NOT MET | NOT MET |
| older v2 model bundles | NOT MET: run `refit_check` on several months first | history and refit stages read them; live needs the current month | met | NOT MET | NOT MET |

No table satisfies all five today. No restore has been tested.

## 4. Recovery route (no cost)
1. `ALTER TABLE ... SET SCHEMA x2_trash` (instant undo, frees nothing). Wait 7-14 days. Drop or repoint views first; `CREATE TABLE IF NOT EXISTS` writers will silently recreate an empty table, so check the old names daily.
2. `pg_dump -Fc -t <table>`; record row count, sha256 and a hash sum of the table; restore into a scratch database and compare.
3. Keep the file, then drop.

Destination. The repo is public, so release assets (and Actions artifacts) are public. No column name matching token, password, cookie, email, account or key was found (contents not inspected).
- Acceptable for a public release (box-score and model numbers only, by their columns): `x2_thin_proj`, `_fantasy`, `_cal`, `_props`, `_params`, `x2_mlpred_proj`, `_cal`, `_props`, `x2_late_minutes`, `x2_baseline_v2_models`, `x2_base2*`, `x2_avail_minutes`.
- Owner's D: drive (paid sportsbook prices or strategy results): everything else, including all of stages 2 and 4, the repair images, `x2_timing_legs`, `x2_betr_under_legs`, `x2_port_legs`, `x2_legrank_scores`, `x2_distill_pred`, `x2_boardprof_*`, `x2_baddays_legs`, `x2_sharpmove_legs`, `x2_slipsim_legs`, `x2_profile_player` (line-derived columns), `x2_settle_legs`, `x2_play_legs`.

To confirm before anything: owner sign-off; which studies are closed; re-run the reader search on current main including the main UI and workflows; D: drive available.

## 5. Growth forecast
Daily jobs (estimates from current bytes per row and about 28,000 legs a day, last-14-day mean):
| item | MB/day | retention now |
|---|---|---|
| `x2_legs` | ~7.6 | none |
| `x2_final2_scores` and `_price` (once the daily path is wired) | ~3.4 | none |
| `x2_baseline_v2_rows`, listing, monthly bundles | ~0.8 | none |
| daily avail, base, forward tables, logs | ~0.5 | avail none |
| **steady total** | **~12** | |
| `x2_daily_final` | fills to 200-600 MB | `KEEP_DATES = 30` (19 MB today, one date) |
| `x2_daily_final2` | fills to ~130 MB | `KEEP = 18` |

So about 27 MB/day for the first 30 slate days, then about 12.

| x2 size | daily jobs, no plan | stage 1 only | full plan |
|---|---|---|---|
| 5 GB | ~Jan 15 | ~Jan 21 | not this season |
| 6 GB | ~end of March | ~mid April | not this season |
| 8 GB | not in 2026-27 | not in 2026-27 | not in 2026-27 |

**Research streams are the real driver**: 4.4 GB appeared in about two days (~2 GB/day). At that rate, without the plan: 5 GB within hours, 6 GB in under a day, 8 GB in under two days. With the full plan: 8 GB about three days after it. A retention rule per new study (export or drop on close) matters more than the daily jobs.

## 6. Findings to know
- `x2_fwd_fs_train` caches training rows read from `x2_daily_final` for dates after 12-22. Once daily_final trims (30 dates) the cache cannot be rebuilt: never drop it, and do not set `KEEP_DATES` low.
- The same trim deletes the only pre-tip record of daily scores after 30 slates. Decide before about late January whether to export it.
- `x2_final2.daily()` says it is called by `x2_daily_final`, but the committed `x2_daily_final.py` read here does not call it; `x2_daily_final2` and `x2_final2_price` are empty.
- No creating script found: `x2_legs_repair_before`, `_new`, `_scan`, `x2_pp_quote`. `x2_step4b_out*` name a script in the audit doc that was not opened.
- Large tables with no reader besides their creator: `x2_play_legs` (new), `x2_mlpred_proj`, `x2_legrank_scores`, `x2_late_minutes`, `x2_depth_out`, `x2_thin_fantasy`, `x2_distill_pred`, `x2_bands_placebo`.
- Never remove: `x2_raw_*` and `x2_pp_quote` (captured), `x2_fwd_*` (forward evidence).

## 7. Full inventory (165 tables, 01:07 UTC, largest first)
| table | MB | heap/index/toast | rows est | dead | last analyze (UTC) | created by | read by (code) | class | recommendation |
|---|---|---|---|---|---|---|---|---|---|
| x2_legs | 1008.3 | 977.1/30.9/0.0 | 3857443 | 173428 | 12-23 07:28 | r:legs_build,x2_legs_daily | r:alt, r:apps3, r:avail, r:baddays, r:base2 +47 | LIVE-DAILY | KEEP (central; optional VACUUM FULL ~50 MB) |
| x2_play_legs | 347.1 | 323.2/23.8/0.0 | 3474534 | 0 | 12-25 00:45 | r:play | none found | IN-WORK | WAIT (in work); then COMPACT to ids/codes (~-150 MB) |
| x2_settle_legs | 318.4 | 291.4/26.9/0.0 | 3918895 | 0 | 12-24 18:29 | r:settle | r:depth, r:forward, r:fs, r:legrank, r:play +6 | LIVE-DAILY | COMPACT: exceptions table + view (~-270 MB) |
| x2_final2_scores | 299.7 | 274.2/25.5/0.0 | 3756279 | 0 | 12-25 01:06 | x2_final2 | r:final2_eval | IN-WORK | WAIT (in work); later drop btree _ad (~-25 MB) |
| x2_baseline_v2_rows | 294.4 | 284.1/10.2/0.0 | 254064 | 0 | 12-24 20:20 | x2_bv2_run | r:dist, r:distill, r:forward, r:late, r:legrank +6 | LIVE-DAILY | KEEP |
| x2_signals_player | 255.1 | 248.5/6.5/0.0 | 108291 | 0 | 12-24 19:51 | r:signals | r:baddays, r:base2, r:defense, r:dist, r:forward +16 | LIVE-DAILY | COMPACT: VACUUM FULL (~-125 MB) |
| x2_model_p | 234.8 | 234.6/0.1/0.0 | 2678355 | 0 | 12-23 09:22 | r:model | r:ud_shadow | SUPERSEDED | EXPORT-THEN-DROP (stage 4) |
| x2_bands_packed | 190.8 | 63.0/0.0/127.8 | 93850 | 0 | 12-23 11:50 | r:phase1 | r:phase2_layers | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_bands | 174.9 | 174.8/0.0/0.0 | 817847 | 0 | 12-23 11:50 | r:phase1 | r:phase2_layers | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_profile_player | 165.4 | 163.1/2.3/0.0 | 106465 | 0 | 12-24 18:49 | r:profile | r:minrisk | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_baseline_v2_models | 128.9 | 0.0/0.0/128.8 | 28 | 0 | 12-24 20:12 | x2_bv2_run | none found | LIVE-DAILY | KEEP; optional export older months (~-115 MB) |
| x2_base2 | 89.4 | 87.4/1.9/0.0 | 89344 | 0 | 12-24 05:54 | r:base2 | r:alt, r:apps3, r:baddays, r:bv2_lab, r:depth +18 | LIVE-DAILY | KEEP until daily job leaves base2 (stage 6) |
| x2_timing_legs | 89.3 | 89.2/0.0/0.0 | 644563 | 0 | 12-24 02:50 | r:timing | r:news, r:ppbv, r:r6test | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_slips_sets | 83.2 | 10.0/0.0/73.1 | 21474 | 0 | 12-23 11:57 | r:phase3_slips | r:phase4_portfolio, r:udmodel_check | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_strict_price | 56.1 | 35.4/20.6/0.0 | 328834 | 0 | 12-24 20:42 | r:strict | r:forward, r:legrank, r:ppbv, r:unpr, x2_final2 | LIVE-DAILY | KEEP |
| x2_thin_proj | 56.0 | 54.1/1.9/0.0 | 89344 | 0 | 12-24 18:51 | r:thin | r:thinline | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_mlpred_proj | 56.0 | 53.9/2.1/0.0 | 96379 | 0 | 12-24 19:15 | r:mlpred | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_legrank_scores | 54.7 | 54.6/0.0/0.0 | 298474 | 0 | 12-25 00:13 | r:legrank | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3); VACUUM FULL ~-8 MB meanwhile |
| x2_late_minutes | 47.5 | 47.5/0.0/0.0 | 752140 | 0 | 12-24 20:39 | r:late | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_betr_under_legs | 38.0 | 37.9/0.0/0.0 | 216499 | 0 | 12-24 17:27 | r:betr_under | r:baddays, r:ppbv, r:r5test, r:r6test, r:verify2 | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_depth_out | 37.0 | 37.0/0.0/0.0 | 94322 | 0 | 12-24 20:18 | r:depth | none found | EVIDENCE | KEEP |
| x2_thin_fantasy | 30.8 | 28.9/1.9/0.0 | 89344 | 0 | 12-24 18:51 | r:thin | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_avail_minutes | 25.7 | 25.6/0.0/0.0 | 260887 | 0 | 12-24 06:18 | r:avail | r:baddays, r:depth, r:final, r:forward, r:newmkt +8 | LIVE-DAILY | KEEP |
| x2_minrisk_scores | 25.6 | 21.8/3.8/0.0 | 94372 | 0 | 12-24 20:51 | r:minrisk | r:forward | LIVE-DAILY | KEEP |
| x2_port_legs | 24.7 | 24.6/0.0/0.0 | 209065 | 0 | 12-24 19:42 | r:port | r:udv | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_distill_pred | 22.5 | 22.5/0.0/0.0 | 291736 | 0 | 12-24 20:42 | r:distill | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_baseline_v2_maps | 20.4 | 19.7/0.6/0.0 | 2948 | 0 | 12-24 20:21 | x2_bv2_run | r:dist, r:distill, r:forward, r:late, r:legrank +5 | LIVE-DAILY | COMPACT: VACUUM FULL (~-10 MB) |
| x2_bands_placebo | 20.1 | 20.1/0.0/0.0 | 98374 | 0 | 12-23 11:50 | r:phase1 | none found | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_slips_strategies | 19.5 | 19.5/0.0/0.0 | 35772 | 0 | 12-23 11:57 | r:phase3_slips | r:phase4_portfolio, r:udmodel_check | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_daily_final | 19.4 | 18.8/0.6/0.0 | 48045 | 0 | 12-24 19:31 | x2_daily_final | r:final2_eval, r:forward, r:strict, x2_final2 | LIVE-DAILY | KEEP; VACUUM FULL ~-9 MB |
| x2_boardprof_picks | 18.7 | 18.6/0.0/0.0 | 200333 | 0 | 12-24 18:06 | r:boardprof | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_legrank_out | 16.6 | 16.5/0.0/0.0 | 31538 | 0 | 12-25 00:14 | r:legrank | none found | EVIDENCE | KEEP |
| x2_legs_repair_before | 14.9 | 14.8/0.0/0.0 | 68610 | 0 | 12-24 17:50 | not found | r:rerun | SUPERSEDED | EXPORT-THEN-DROP (stage 3) |
| x2_slips_daily | 14.3 | 13.4/0.0/0.8 | 35478 | 0 | 12-23 11:57 | r:phase3_slips | r:phase4_portfolio, r:udmodel_check | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_legs_repair_new | 13.7 | 13.6/0.0/0.0 | 67215 | 0 | 12-24 17:40 | not found | r:gates, r:verify2 | SUPERSEDED | EXPORT-THEN-DROP (stage 3) |
| x2_baddays_legs | 11.4 | 11.4/0.0/0.0 | 93781 | 0 | 12-24 18:04 | r:baddays | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_stress_cells | 11.3 | 11.2/0.0/0.0 | 69972 | 0 | 12-23 10:22 | r:stress | none found | EVIDENCE | KEEP |
| x2_thinline_out | 10.0 | 9.9/0.0/0.0 | 10381 | 0 | 12-24 19:26 | r:thinline | none found | EVIDENCE | KEEP |
| x2_layer2_cells | 9.3 | 9.2/0.0/0.0 | 59458 | 0 | 12-24 17:40 | r:layer2 | none found | EVIDENCE | KEEP |
| x2_sigfix_out | 9.3 | 9.2/0.0/0.0 | 22805 | 0 | 12-24 20:18 | r:sigfix | none found | EVIDENCE | KEEP |
| x2_model_results | 9.0 | 8.9/0.0/0.0 | 83956 | 0 | 12-23 10:56 | r:model | none found | EVIDENCE | KEEP |
| x2_sharpmove_legs | 8.9 | 8.9/0.0/0.0 | 56760 | 0 | 12-24 16:57 | r:sharpmove | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_apps3_out | 7.8 | 7.8/0.0/0.0 | 14944 | 0 | 12-24 17:31 | r:apps3 | none found | EVIDENCE | KEEP |
| x2_final_out | 7.6 | 7.2/0.0/0.3 | 21323 | 0 | 12-24 16:41 | r:final | r:apps3, r:baddays, r:betr_under, r:boardprof, r:forward +14 | LIVE-DAILY | KEEP |
| x2_final2_models | 7.5 | 0.0/0.0/7.5 | 29 | 0 | 12-25 00:49 | x2_final2 | none found | IN-WORK | WAIT |
| x2_minrisk_out | 7.1 | 7.0/0.0/0.0 | 2317 | 0 | 12-24 20:55 | r:minrisk | none found | EVIDENCE | KEEP |
| x2_rerun_out | 6.9 | 5.7/0.0/1.2 | 13425 | 0 | 12-24 19:31 | r:rerun | none found | EVIDENCE | KEEP |
| x2_slipsim_out | 6.4 | 6.3/0.0/0.0 | 13666 | 0 | 12-24 17:24 | r:slipsim | none found | EVIDENCE | KEEP |
| x2_port2_legs | 6.2 | 6.2/0.0/0.0 | 54720 | 0 | 12-25 00:59 | r:port2 | none found | IN-WORK | WAIT |
| x2_resid_out | 5.7 | 5.7/0.0/0.0 | 9800 | 0 | 12-24 05:50 | r:resid | none found | EVIDENCE | KEEP |
| x2_unpr_out | 5.7 | 5.6/0.0/0.0 | 13990 | 0 | 12-24 21:21 | r:unpr | none found | EVIDENCE | KEEP |
| x2_raw_player_period | 5.2 | 3.6/1.6/0.0 | 24895 | 0 | 12-24 03:48 | r:raw_backfill | r:base2, r:dist, r:forward, r:period, r:profile +4 | LIVE-DAILY | KEEP (raw ingredient) |
| x2_slips_legs | 4.9 | 0.0/0.0/4.9 | 9 | 0 |  | r:phase3_slips | r:phase4_portfolio, r:udmodel_check | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_slipsim_legs | 4.8 | 4.7/0.0/0.0 | 45014 | 0 | 12-24 17:24 | r:slipsim | r:baddays, r:verify2 | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_daily_models | 4.7 | 0.0/0.0/4.7 | 3 | 1 |  | x2_daily_final | none found | LIVE-DAILY | KEEP |
| x2_fwd_fs_train | 4.5 | 0.0/0.0/4.5 | 98 | 0 | 12-24 23:45 | r:forward | none found | LIVE-DAILY | KEEP (cannot be rebuilt once daily_final trims) |
| x2_period_eval | 4.2 | 4.2/0.0/0.0 | 5867 | 0 | 12-24 16:02 | r:period | none found | EVIDENCE | KEEP |
| x2_news_events | 4.0 | 4.0/0.0/0.0 | 40543 | 0 | 12-24 06:24 | r:news | none found | EVIDENCE | KEEP |
| x2_dist_eval | 4.0 | 3.9/0.0/0.0 | 8118 | 0 | 12-24 18:43 | r:dist | none found | EVIDENCE | KEEP |
| x2_port2_out | 3.1 | 3.1/0.0/0.0 | 5841 | 0 | 12-25 01:03 | r:port2 | none found | IN-WORK | WAIT |
| x2_newmkt_out | 3.1 | 3.1/0.0/0.0 | 7085 | 0 | 12-24 17:41 | r:newmkt | none found | EVIDENCE | KEEP |
| x2_port_out | 3.1 | 3.0/0.0/0.0 | 4777 | 0 | 12-24 19:44 | r:port | none found | EVIDENCE | KEEP |
| x2_ud_caps_out | 3.0 | 2.9/0.0/0.0 | 4800 | 0 | 12-24 02:21 | r:ud_caps | none found | EVIDENCE | KEEP |
| x2_baseline_v2_eval | 2.8 | 2.8/0.0/0.0 | 9607 | 0 | 12-24 20:52 | r:bv2_score | none found | EVIDENCE | KEEP |
| x2_r6test_out | 2.8 | 2.7/0.0/0.0 | 2641 | 0 | 12-24 19:58 | r:r6test | none found | EVIDENCE | KEEP |
| x2_baseline_v2_listing | 2.6 | 1.6/1.0/0.0 | 31294 | 0 | 12-24 19:52 | x2_bv2_run | r:minrisk | LIVE-DAILY | KEEP |
| x2_signals_game | 2.5 | 2.4/0.1/0.0 | 3079 | 0 | 12-23 07:22 | r:signals | r:avail, r:baddays, r:boardprof, r:distill, r:layer2 +12 | LIVE-DAILY | KEEP |
| x2_ppbv_out | 2.5 | 2.3/0.1/0.0 | 5990 | 0 | 12-25 00:29 | r:ppbv | none found | EVIDENCE | KEEP |
| x2_strict_out | 2.3 | 1.4/0.0/0.9 | 1775 | 0 | 12-24 21:08 | r:strict | none found | EVIDENCE | KEEP |
| x2_avail_team | 2.2 | 2.2/0.0/0.0 | 18468 | 0 | 12-24 06:18 | r:avail | r:ppbv, r:udv, r:verify, r:verify2 | EVIDENCE | KEEP |
| x2_base2_cal | 1.9 | 1.9/0.0/0.0 | 6890 | 0 | 12-24 05:54 | r:base2 | r:alt, r:mlpred, r:period, r:play, r:ppbv +7 | LIVE-DAILY | KEEP |
| x2_base2_eval | 1.8 | 1.7/0.0/0.0 | 5730 | 0 | 12-24 05:59 | r:base2 | none found | EVIDENCE | KEEP |
| x2_profile_out | 1.8 | 1.7/0.0/0.0 | 647 | 0 | 12-24 19:21 | r:profile | none found | EVIDENCE | KEEP |
| x2_boardprof_out | 1.6 | 1.6/0.0/0.0 | 5796 | 0 | 12-24 18:12 | r:boardprof | none found | EVIDENCE | KEEP |
| x2_model2_out | 1.6 | 1.5/0.0/0.0 | 5730 | 0 | 12-24 03:22 | r:model2 | none found | EVIDENCE | KEEP |
| x2_mlpred_eval | 1.5 | 1.4/0.0/0.0 | 3351 | 0 | 12-24 19:51 | r:mlpred | none found | EVIDENCE | KEEP |
| x2_sharpmove_out | 1.5 | 1.4/0.0/0.0 | 2132 | 0 | 12-24 16:57 | r:sharpmove | none found | EVIDENCE | KEEP |
| x2_thin_eval | 1.4 | 1.4/0.0/0.0 | 2416 | 0 | 12-24 18:51 | r:thin | r:thinline | EVIDENCE | KEEP |
| x2_dist_params | 1.4 | 1.3/0.0/0.0 | 8039 | 0 | 12-24 18:43 | r:dist | r:forward, r:minrisk | LIVE-DAILY | KEEP |
| x2_alt_out | 1.3 | 1.2/0.0/0.0 | 1724 | 0 | 12-24 16:23 | r:alt | none found | EVIDENCE | KEEP |
| x2_baddays_out | 1.1 | 1.0/0.0/0.0 | 1904 | 0 | 12-24 18:21 | r:baddays | none found | EVIDENCE | KEEP |
| x2_layers | 1.1 | 1.0/0.0/0.0 | 4589 | 0 | 12-23 09:41 | r:phase2_layers | r:phase3_slips | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_stress_out | 1.0 | 0.9/0.0/0.0 | 1540 | 0 | 12-23 10:22 | r:stress | none found | EVIDENCE | KEEP |
| x2_gates_out | 0.9 | 0.9/0.0/0.0 | 2746 | 182 | 12-24 18:05 | r:gates | none found | EVIDENCE | KEEP |
| x2_boardprof_days | 0.9 | 0.9/0.0/0.0 | 1451 | 81 | 12-24 18:06 | r:boardprof | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_late_out | 0.9 | 0.9/0.0/0.0 | 3075 | 0 | 12-24 20:38 | r:late | none found | EVIDENCE | KEEP |
| x2_fs_picks | 0.9 | 0.9/0.0/0.0 | 5964 | 0 | 12-24 20:34 | r:fs | r:play, r:port2 | EVIDENCE | KEEP |
| x2_daily_avail | 0.9 | 0.5/0.3/0.0 | 2764 | 159 | 12-24 19:31 | x2_daily_avail | r:late, x2_daily_final | LIVE-DAILY | KEEP |
| x2_distill_out | 0.8 | 0.8/0.0/0.0 | 2410 | 0 | 12-24 20:42 | r:distill | none found | EVIDENCE | KEEP |
| x2_sigfix_evidence | 0.8 | 0.8/0.0/0.0 | 1285 | 0 | 12-24 19:51 | r:sigfix | none found | EVIDENCE | KEEP |
| x2_final2_names | 0.8 | 0.3/0.4/0.0 | 5234 | 0 | 12-25 01:07 | x2_final2 | none found | IN-WORK | WAIT |
| x2_r5test_out | 0.7 | 0.7/0.0/0.0 | 1627 | 288 | 12-24 18:09 | r:r5test | none found | EVIDENCE | KEEP |
| x2_minrisk_models | 0.7 | 0.0/0.0/0.7 | 1 | 0 |  | r:minrisk | none found | EVIDENCE | KEEP |
| x2_leads_results | 0.6 | 0.6/0.0/0.0 | 687 | 48 | 12-23 09:58 | r:leads | none found | EVIDENCE | KEEP |
| x2_news_out | 0.5 | 0.5/0.0/0.0 | 1670 | 0 | 12-24 06:24 | r:news | none found | EVIDENCE | KEEP |
| x2_udv_out | 0.5 | 0.4/0.0/0.0 | 1026 | 0 | 12-24 23:41 | r:udv | none found | EVIDENCE | KEEP |
| x2_daily_base | 0.5 | 0.4/0.0/0.0 | 562 | 0 | 12-24 19:01 | x2_daily_final | r:forward | LIVE-DAILY | KEEP |
| x2_mlpred_cal | 0.5 | 0.4/0.0/0.0 | 1440 | 0 | 12-24 19:15 | r:mlpred | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_thin_cal | 0.5 | 0.4/0.0/0.0 | 1520 | 0 | 12-24 18:51 | r:thin | r:thinline | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_untested_cells | 0.4 | 0.4/0.0/0.0 | 298 | 0 | 12-23 14:04 | r:untested | none found | EVIDENCE | KEEP |
| x2_fs_out | 0.4 | 0.4/0.0/0.0 | 493 | 0 | 12-24 20:35 | r:fs | none found | EVIDENCE | KEEP |
| x2_projerr_out | 0.4 | 0.4/0.0/0.0 | 2368 | 0 | 12-24 03:44 | r:projerr | none found | EVIDENCE | KEEP |
| x2_verify2_out | 0.4 | 0.4/0.0/0.0 | 632 | 0 | 12-24 18:26 | r:verify2 | none found | EVIDENCE | KEEP |
| x2_avail_out | 0.4 | 0.4/0.0/0.0 | 1020 | 0 | 12-24 06:18 | r:avail | x2_daily_avail | EVIDENCE | KEEP |
| x2_step4b_out_stored | 0.4 | 0.4/0.0/0.0 | 418 | 0 | 12-24 18:37 | r:step4b_test (named in audit doc) | none found | EVIDENCE | KEEP |
| x2_daily_params | 0.4 | 0.0/0.0/0.3 | 19 | 0 |  | x2_daily_final | none found | LIVE-DAILY | KEEP |
| x2_verify_out | 0.4 | 0.3/0.0/0.0 | 803 | 0 | 12-24 17:03 | r:verify | none found | EVIDENCE | KEEP |
| x2_fwd_picks | 0.3 | 0.2/0.0/0.0 | 200 | 0 | 12-24 19:39 | r:forward | none found | LIVE-DAILY | KEEP |
| x2_ud_shadow_out | 0.3 | 0.2/0.0/0.0 | 552 | 0 | 12-24 01:21 | r:ud_shadow | none found | EVIDENCE | KEEP |
| x2_defense_out | 0.3 | 0.2/0.0/0.0 | 1745 | 0 | 12-23 13:14 | r:defense | none found | EVIDENCE | KEEP |
| x2_slips_pools | 0.3 | 0.2/0.0/0.0 | 900 | 0 | 12-23 11:53 | r:phase3_slips | none found | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_layer2_main | 0.2 | 0.2/0.0/0.0 | 2237 | 0 | 12-24 17:40 | r:layer2 | none found | EVIDENCE | KEEP |
| x2_settle_out | 0.2 | 0.2/0.0/0.0 | 251 | 0 | 12-24 19:04 | r:settle | none found | EVIDENCE | KEEP |
| x2_step4b_out | 0.2 | 0.2/0.0/0.0 | 378 | 0 | 12-24 06:58 | r:step4b_test (named in audit doc) | none found | EVIDENCE | KEEP |
| x2_under_out | 0.2 | 0.2/0.0/0.0 | 553 | 0 | 12-24 17:27 | r:under | none found | EVIDENCE | KEEP |
| x2_settle_lines | 0.2 | 0.2/0.0/0.0 | 367 | 0 | 12-24 18:46 | r:settle | none found | EVIDENCE | KEEP |
| x2_strict_dates | 0.2 | 0.2/0.0/0.0 | 1591 | 0 | 12-24 20:42 | r:strict | r:unpr, x2_final2 | LIVE-DAILY | KEEP |
| x2_fwd_dryrun | 0.2 | 0.2/0.0/0.0 | 262 | 0 | 12-25 00:13 | r:forward | none found | LIVE-DAILY | KEEP |
| x2_leak_lines | 0.2 | 0.2/0.0/0.0 | 905 | 0 | 12-23 06:22 | audit_x2_leak | none found | EVIDENCE | KEEP |
| x2_legs_runs | 0.2 | 0.1/0.0/0.0 | 126 | 0 | 12-24 18:14 | x2_legs_daily | none found | LIVE-DAILY | KEEP |
| x2_ppmult_out | 0.2 | 0.1/0.0/0.1 | 30 | 30 | 12-24 16:53 | r:ppmult | none found | EVIDENCE | KEEP |
| x2_untested_out | 0.2 | 0.1/0.0/0.0 | 498 | 0 | 12-23 14:04 | r:untested | none found | EVIDENCE | KEEP |
| x2_betr_under_out | 0.2 | 0.1/0.0/0.0 | 458 | 0 | 12-24 17:28 | r:betr_under | none found | EVIDENCE | KEEP |
| x2_final2_out | 0.2 | 0.1/0.0/0.0 | 340 | 0 | 12-25 00:32 | r:final2_eval | none found | IN-WORK | WAIT |
| x2_legs_cert_daily | 0.2 | 0.1/0.0/0.0 | 54 | 38 | 12-24 17:00 | x2_legs_daily | none found | LIVE-DAILY | KEEP |
| x2_portfolios | 0.1 | 0.1/0.0/0.1 | 25 | 0 |  | r:phase4_portfolio | none found | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_baseline_v2_runs | 0.1 | 0.1/0.0/0.0 | 109 | 0 | 12-24 20:27 | x2_bv2_run | none found | LIVE-DAILY | KEEP |
| x2_udcheck_out | 0.1 | 0.1/0.0/0.0 | 271 | 0 | 12-23 12:27 | r:udmodel_check | none found | EVIDENCE | KEEP |
| x2_fwd_rules | 0.1 | 0.1/0.0/0.0 | 40 | 17 | 12-24 23:44 | r:forward | none found | LIVE-DAILY | KEEP |
| x2_rerun_params | 0.1 | 0.0/0.0/0.1 | 2 | 0 |  | r:rerun | none found | EVIDENCE | KEEP |
| x2_legs_repair_scan | 0.1 | 0.1/0.0/0.0 | 284 | 0 | 12-24 18:04 | not found | none found | SUPERSEDED | EXPORT-THEN-DROP (stage 3) |
| x2_thin_params | 0.1 | 0.1/0.0/0.0 | 410 | 0 | 12-24 18:51 | r:thin | r:thinline | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_profile_dict | 0.1 | 0.1/0.0/0.0 | 380 | 0 | 12-24 18:48 | r:profile | r:minrisk | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_defense_legfacts | 0.1 | 0.1/0.0/0.0 | 459 | 0 | 12-23 13:14 | r:defense | none found | EVIDENCE | KEEP |
| x2_baseline_v2_props | 0.1 | 0.0/0.0/0.0 | 166 | 0 | 12-24 17:23 | x2_bv2_run | r:dist, r:forward, r:late, r:legrank, r:mlpred +3 | LIVE-DAILY | KEEP |
| x2_fwd_log | 0.1 | 0.0/0.0/0.0 | 22 | 0 | 12-24 19:41 | r:forward | none found | LIVE-DAILY | KEEP |
| x2_daily_runs | 0.1 | 0.0/0.0/0.0 | 13 | 0 |  | x2_daily_final | none found | LIVE-DAILY | KEEP |
| x2_ud_shadow_legs | 0.1 | 0.0/0.0/0.0 | 54 | 0 | 12-24 01:29 | r:ud_shadow | none found | EVIDENCE | KEEP |
| x2_layer2_test | 0.1 | 0.0/0.0/0.0 | 42 | 0 |  | r:layer2 | none found | EVIDENCE | KEEP |
| x2_slips_structures | 0.0 | 0.0/0.0/0.0 | 60 | 0 | 12-23 11:45 | r:phase3_slips | none found | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_final2_props | 0.0 | 0.0/0.0/0.0 | 50 | 0 |  | x2_final2 | none found | IN-WORK | WAIT |
| x2_mlpred_props | 0.0 | 0.0/0.0/0.0 | 12 | 0 |  | r:mlpred | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_pp_quote | 0.0 | 0.0/0.0/0.0 | 1 | 0 |  | not found | none found | EVIDENCE | KEEP (captured quote) |
| x2_layer2_out | 0.0 | 0.0/0.0/0.0 | 4 | 0 |  | r:layer2 | r:forward, r:gates | LIVE-DAILY | KEEP |
| x2_thin_props | 0.0 | 0.0/0.0/0.0 | 39 | 39 | 12-24 18:58 | r:thin | r:thinline | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_boardprof_def | 0.0 | 0.0/0.0/0.0 | 3 | 0 |  | r:boardprof | none found | INTERMEDIATE | EXPORT-THEN-DROP (stage 3) |
| x2_fwd_days | 0.0 | 0.0/0.0/0.0 | 24 | 23 |  | r:forward | none found | LIVE-DAILY | KEEP |
| x2_fwd_fs_fits | 0.0 | 0.0/0.0/0.0 | 4 | 0 |  | r:forward | none found | LIVE-DAILY | KEEP |
| x2_baseline_v2_alias | 0.0 | 0.0/0.0/0.0 | 126 | 0 | 12-24 17:23 | x2_bv2_run | r:dist, r:distill, r:forward, r:ppbv, r:udv +1 | LIVE-DAILY | KEEP |
| x2_base2_props | 0.0 | 0.0/0.0/0.0 | 53 | 0 | 12-24 05:54 | r:base2 | r:alt, r:bv2_lab, r:forward, r:mlpred, r:period +7 | LIVE-DAILY | KEEP |
| x2_dist_choice | 0.0 | 0.0/0.0/0.0 | 34 | 0 |  | r:dist | none found | EVIDENCE | KEEP |
| x2_ud_shadow_log | 0.0 | 0.0/0.0/0.0 | 7 | 12 |  | r:ud_shadow | none found | EVIDENCE | KEEP |
| x2_ud_shadow_slips | 0.0 | 0.0/0.0/0.0 | 32 | 0 |  | r:ud_shadow | none found | EVIDENCE | KEEP |
| x2_port_prereg | 0.0 | 0.0/0.0/0.0 | 1 | 0 |  | r:port | none found | EVIDENCE | KEEP |
| x2_daily_base_cal | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | x2_daily_final | none found | LIVE-DAILY | KEEP |
| x2_daily_final2 | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | x2_final2 | none found | LIVE-DAILY | KEEP |
| x2_play_out | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | r:play | none found | IN-WORK | WAIT |
| x2_final2_price | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | x2_final2 | none found | IN-WORK | WAIT |
| x2_fwd_slips | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | r:forward | none found | LIVE-DAILY | KEEP |
| x2_fwd_ud_slips | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | r:forward | none found | LIVE-DAILY | KEEP |
| x2_port2_prereg | 0.0 | 0.0/0.0/0.0 | 1 | 0 |  | r:port2 | none found | IN-WORK | WAIT |
| x2_fwd_slip_days | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | r:forward | none found | LIVE-DAILY | KEEP |
| x2_slips_runs | 0.0 | 0.0/0.0/0.0 | 117 | 0 | 12-23 11:57 | r:phase3_slips | none found | SUPERSEDED | EXPORT-THEN-DROP (stage 2) |
| x2_fwd_control | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | r:forward | none found | LIVE-DAILY | KEEP |
| x2_final2_priced_dates | 0.0 | 0.0/0.0/0.0 | 0 | 0 |  | x2_final2 | none found | IN-WORK | WAIT |
