# X2 FORWARD LOG - shadow tracking of the frozen rules (paper only, nothing is ever placed)

Rules: `nba/research/X2_FORWARD_REGISTRY.md`. Script: `nba/research_x2_forward.py`. Tables: `nba_research.x2_fwd_picks` (every pick), `x2_fwd_days`, `x2_fwd_log`.
This file is a snapshot written by hand from run 51624840235 (2026-12-24 about 16:30 UTC). The workflow is read-only and does not update it.

## Read this first
- **There is no truly forward evidence yet.** No stored pick was made before its day's first tip. 12-22 is `pre_freeze_maybe_seen`, 12-23 is `pre_freeze_unseen_by_studies`.
- **12-24 has no games**, so there are no picks for today.
- **R4-R9, R11a/b and R12 cannot be tracked past 2026-12-22**: `x2_base2` ends there and `x2_baseline_v2` did not exist when checked. Until a daily as-of baseline is written in that layout before first tip, only R1-R3 collect days. A baseline added later yields `stored_after_tip` picks (12-23: `pre_freeze_unseen_by_studies`), not forward ones.
- 12-25: the first tip (17:00 UTC) is before the window capture (about 21:20 UTC), so nothing that day can be stored before the first tip.

## Results so far (12-22 and 12-23, graded)
| rule | 12-22 (maybe seen) hit/graded | 12-22 flat ROI % | 12-23 (unseen by studies) hit/graded | 12-23 flat ROI % |
|---|---|---|---|---|
| R1 | 0/2, 1 void | -100.0 | 2/5 | -25.2 |
| R2 | no eligible leg | - | 1/1 | +87.1 |
| R3 | no eligible leg | - | 1/3 | -37.6 |
| R4 | 4/5 | +47.6 | no baseline | - |
| R5 | 1/2 | -7.7 | no baseline | - |
| R6 | 0/3 | -100.0 | no baseline | - |
| R7 | 4/5 | +49.7 | no baseline | - |
| R8 | 6/10 | +10.6 | no baseline | - |
| R9 | 4/9, 1 void | -31.5 | no baseline | - |
| R11a | 4/6, 1 void | +23.0 | no baseline | - |
| R11b | 5/9, 1 void | +2.5 | no baseline | - |
| R12 | 9/16 | -6.5 | no baseline | - |
| R10 | registered, not scored | - | - | - |

These samples are far too small to say anything about any rule. R11a is a subset of R11b. R12 flat ROI pays the multiplier (about 1 / break-even); its 16 legs are on 11 players.

## Reproduction on the back data
`study` ranks the way the source study did; `frozen` applies the registered rule.

| rule | season | study n | study hit % | frozen n | frozen hit % | frozen break-even % | frozen ROI % | frozen legs/day | frozen days |
|---|---|---|---|---|---|---|---|---|---|
| R1 | 2024-25 | 1027 | 55.5 | 1027 | 55.5 | 53.4 | 3.8 | 5.0 | 214 |
| R1 | 2025-26 | 1013 | 57.1 | 1013 | 57.1 | 53.4 | 6.8 | 5.0 | 212 |
| R1 | 2026-27 | 231 | 59.3 | 231 | 59.3 | 53.4 | 11.0 | 4.0 | 59 |
| R2 | 2024-25 | 954 | 55.8 | 954 | 55.8 | 53.4 | 4.3 | 4.7 | 213 |
| R2 | 2025-26 | 933 | 55.1 | 933 | 55.1 | 53.4 | 3.1 | 4.7 | 209 |
| R2 | 2026-27 | 170 | 57.1 | 170 | 57.1 | 53.4 | 6.8 | 3.5 | 50 |
| R3 | 2024-25 | 1030 | 53.7 | 1030 | 53.7 | 53.4 | 0.4 | 5.0 | 214 |
| R3 | 2025-26 | 1010 | 55.6 | 1010 | 55.6 | 53.4 | 4.1 | 5.0 | 212 |
| R3 | 2026-27 | 210 | 58.6 | 210 | 58.6 | 53.4 | 9.6 | 4.2 | 53 |
| R4 | 2024-25 | 1013 | 55.1 | 969 | 54.3 | 54.2 | 0.2 | 4.8 | 213 |
| R4 | 2025-26 | 1038 | 57.0 | 1006 | 56.9 | 54.2 | 4.9 | 5.0 | 208 |
| R4 | 2026-27 | 295 | 59.0 | 268 | 59.7 | 54.2 | 10.2 | 5.0 | 59 |
| R5 | 2024-25 | 326 | 53.4 | 314 | 53.2 | 54.2 | -1.9 | 1.8 | 178 |
| R5 | 2025-26 | 379 | 57.8 | 367 | 58.0 | 54.2 | 7.1 | 1.9 | 197 |
| R5 | 2026-27 | 114 | 59.6 | 111 | 60.4 | 54.2 | 11.4 | 2.0 | 58 |
| R6 | 2024-25 | 639 | 52.0 | 561 | 53.1 | 54.2 | -2.0 | 3.0 | 213 |
| R6 | 2025-26 | 627 | 55.0 | 551 | 55.4 | 54.2 | 2.1 | 3.0 | 209 |
| R6 | 2026-27 | 177 | 59.3 | 166 | 59.6 | 54.2 | 10.0 | 3.0 | 59 |
| R7 | 2026-27 | 193 | 64.8 | 185 | 64.9 | 58.0 | 11.3 | 4.8 | 40 |
| R8 | 2026-27 | 517 | 58.2 | 491 | 59.3 | 54.3 | 9.2 | 9.9 | 52 |
| R9 | 2026-27 | 476 | 65.3 | 462 | 64.9 | 61.5 | 6.0 | 8.7 | 55 |
| R11a | 2024-25 | 1488 | 54.6 | 1334 | 54.5 | 54.2 | 0.5 | 7.0 | 213 |
| R11a | 2025-26 | 1463 | 55.5 | 1295 | 55.6 | 54.2 | 2.6 | 7.0 | 209 |
| R11a | 2026-27 | 413 | 56.4 | 370 | 55.7 | 54.2 | 2.7 | 7.0 | 59 |
| R11b | 2024-25 | 2095 | 53.3 | 1894 | 53.4 | 54.2 | -1.5 | 9.9 | 213 |
| R11b | 2025-26 | 2065 | 55.0 | 1842 | 55.4 | 54.2 | 2.3 | 10.0 | 209 |
| R11b | 2026-27 | 588 | 56.5 | 525 | 56.6 | 54.2 | 4.4 | 10.0 | 59 |
| R12 | 2026-27 | 1352 | 56.1 | 1352 | 56.1 | 53.3 | 4.5 | 26.6 | 53 |

- 2026-27 study counts equal the registry's for R1-R8, R11a and R11b; hit rates are within 0.5 points. R9 has 476 legs against 478.
- R1-R3 2024-25 do **not** reproduce (R1 1,027 legs v 844; R2 954 v 775; R3 1,030 v 841). Likely cause, not verified: the study's walk-forward price recalibration has no value in the first months, while the frozen rule ranks on the raw market probability. 2025-26 matches except R1 (1,013 at 57.1 v 1,011 at 56.6).

R12 against X2_ALT_R1:

| baseline rows | half | legs | days | hit % | flat ROI % |
|---|---|---|---|---|---|
| all rows (as the study) | 10-20..11-20 | 637 | 25 | 56.7 | 4.6 |
| all rows (as the study) | 11-21.. | 719 | 28 | 55.8 | 4.9 |
| asof_universe (frozen) | 10-20..11-20 | 636 | 25 | 56.6 | 4.4 |
| asof_universe (frozen) | 11-21.. | 716 | 28 | 55.6 | 4.6 |

The study's R12 leg counts, hit rates and ROI reproduce exactly with all rows.

Forward path (legs builder run now) v stored `x2_legs` path on 10-28, 11-14, 12-05, 12-18, 12-21: **100 % identical picks for every rule** (R1 21, R2 12, R3 20, R4 25, R5 10, R6 15, R7 18, R8 50, R9 39, R11a 35, R11b 48, R12 135).

## Daily run
Workflow `nba-research-run.yml`, inputs: `script=research_x2_forward.py`, `env=MODE=run`
Run after the window capture (about 21:20 UTC) and before the first tip; a later run grades. No schedule was created. Check that no NBA pipeline is running first.
A (rule, date) already selected is never reselected. `no_legs`, `no_baseline` and `no_score` days are retried.

## Sample needed
About 3,500 independent legs tell a true 54.5 % from 52.4 % (one-sided 5 %, 80 % power). It is a common yardstick, not each rule's own break-even. Legs are not fully independent, so these are minimums. About 170 slate days a season.

| rule | graded legs/day (2026-27 back data) | slate days for 3,500 | seasons |
|---|---|---|---|
| R1 | 3.9 | 900 | 5.3 |
| R2 | 3.4 | 1,030 | 6.1 |
| R3 | 4.0 | 875 | 5.1 |
| R4 | 4.5 | 780 | 4.6 |
| R5 | 1.9 | 1,840 | 10.8 |
| R6 | 2.8 | 1,250 | 7.4 |
| R7 | 4.6 | 760 | 4.5 |
| R8 | 9.4 | 370 | 2.2 |
| R9 | 8.4 | 420 | 2.5 |
| R11a | 6.3 | 560 | 3.3 |
| R11b | 8.9 | 390 | 2.3 |
| R12 | 25.5 | 140 | 0.8 (more in practice: one player supplies several correlated legs) |

R1-R3 are likely to be far slower than shown: Underdog 1.0x Under lines have nearly vanished in December (12-22: 3 picks in R1, none in R2 or R3; 12-23: 5, 1, 3).

## 2026-12-24 about 19:25 UTC - R26-R39 frozen; self-test run 51651910602 (success)
- Command: `MODE=dry DRY_DATE=2026-12-23` (commit 6b1d052f). Freeze timestamp 19:30 UTC. Definition hashes: registry and `x2_fwd_rules`.
- R1-R25 unchanged: definition hashes identical before and after; the stored R1-R12 picks have the same per-rule fingerprint (rank, player, prop, line, side, multiplier, break-even, score, evidence, result) before and after.
- R26-R39 have no row in `x2_fwd_picks` or `x2_fwd_days`. The dry-run selections are in `x2_fwd_dryrun` only.
- The 80 stored R1-R12 picks got the new flags; all 80 settle from `x2_settle_legs`. `priced` for them was filled once by SQL from `x2_legs.p_mkt` (21 priced).

**Dry run on 2026-12-23. This is NOT forward evidence**: a played date, replay rows of `x2_daily_final` (`pre_tip` false). It shows that the selectors work; the hit counts say nothing about a rule.

| rule | eligible | picks | hit | miss | void | half / whole | priced |
|---|---|---|---|---|---|---|---|
| R26-R29 | not scored: input missing | 0 | - | - | - | - | - |
| R30 | 2020 | 11 | 7 | 4 | 0 | 11 / 0 | 3 |
| R31 | 2020 | 5 | 3 | 2 | 0 | 5 / 0 | 2 |
| R32 | 1680 | 10 | 5 | 5 | 0 | 10 / 0 | 3 |
| R33 | 1680 | 20 | 12 | 7 | 1 | 20 / 0 | 6 |
| R34 | 2036 | 10 | 8 | 2 | 0 | 5 / 5 | 1 |
| R35 | 1774 | 10 | 6 | 4 | 0 | 9 / 1 | 1 |
| R36 | 1231 | 5 | 2 | 3 | 0 | 5 / 0 | 0 |
| R37 | 256 | 15 | 7 | 8 | 0 | 13 / 0 (2 other) | 3 |
| R38 | 2020 | 20 | 13 | 6 | 1 | 12 / 8 | 3 |
| R39 | 2020 | 20 | 12 | 7 | 1 | 19 / 1 | 6 |

**To collect forward days.** `MODE=run` must run before the first tip, after `x2_daily_final` has `pre_tip` rows and (R34, R39) after layer D of the day exists. No schedule was created here. On 12-25 the first tip is 17:00 UTC; if the legs or layer D are not there by then, R26+ record `missed_pre_tip` or `input_missing` and no pick. A (rule, date) once selected is never reselected.

## 2026-12-24 (later): R40-R56 added, R26-R39 freeze audit
- R40-R51 in the script (commit b295bfce, blob 6ccab513), frozen 23:48:50-51 UTC. R52-R56 (X2_UNPR_R1, X2_UDV_R1) registered by SQL as definitions only: no selection code yet. See the registry.
- R1-R39: all 40 definition hashes and the `x2_fwd_picks` rows of R1-R12 are identical before and after (per-rule row fingerprint). R26-R39 had no picks.
- `MODE=fsprep` (run 51688279076): FS training cache 2026-10-20..12-22, week 12-21 fits (Fliff 77,768 legs, Sleeper 200,430).
- Dry run 2026-12-23 (run 51688839035, `x2_fwd_dryrun` only, replay data, not evidence). Picks (hit-miss-void): R40 10 (5-5-0), R41 10 (5-5-0), R42 5 (3-2-0), R43 5 (3-2-0), R44 5 (1-4-0), R45 5 (1-4-0), R46 7 (5-2-0), R47 13 (8-5-0), R48 10 (7-3-0), R49 10 (5-5-0), R50 10 (8-2-0), R51 5 (5-0-0).
- `MODE=run WRITE=0` (run 51689456696) finished without error; the daily workflow still calls `python -u nba/research_x2_forward.py` with `MODE=run`.
- Freeze audit R26-R39: stored 19:30:00 UTC is later than the real freeze (commit checked out 19:22:32, rows 19:22:52); noted in `x2_fwd_rules.committed_at` / `audit_note`, nothing else changed.
- Open: no `x2_daily_final` rows for 2026-12-25 yet (first tip 17:00 UTC; without pre-tip rows the day logs `missed_pre_tip`). FS weekly refit from 2026-12-28 needs the prior days graded in `x2_legs`, else `input_missing` and retried. R46-R47 need a daily minrisk scorer. R52-R56 need code. Slips and control legs are stored just after the picks, in a separate transaction: check the run log for `slips / control not stored`.

## 2026-12-25 about 00:10-00:20 UTC: R52-R56 selection and grading code
- Commit 7bbee669 (script blob d7f78971), additive block before `__main__`. Definitions unchanged (all 57 hashes match). `computable` set true with an audit note for R52-R56.
- Unchanged, compared before and after: all 57 definition hashes / freeze times / definitions, R1-R51 rule rows, and the 200 stored picks (full-row md5 over the original columns, 3ae8562cb957af4827d12d8cecd6cf2e).
- Dry run 2026-12-23 (run 51691805298, `x2_fwd_dryrun` only, replay rows, not evidence). Picks (hit-miss-void): R52 input_missing (all sportsbook rows stamped after the PrizePicks board); R53 5 (5-0-0, pool 674); R54 10 (5-5-0, pool 237; 9 shared with R49, one flagged prediction leg replaced); R55 10 (5-5-0); R56 10 (6-4-0). X2UNPR-G: no strict book line on any R53-R56 pick.
- R54 dry slips: 5 std2, 10 std2_twice, 2 flex4; tier from the stored 12-23 quote (3.5x; 7.2/1.4).
- `MODE=run WRITE=0` (run 51692685266) success.
- Not exercised: the live write path of R52-R56 (pick insert, `pred_flag`, R54 slip storage and grading), since no forward date existed yet. On 12-25 check the run log for `slips / flags not stored` and `grading / report failed`.
- R46-R47 still have no daily minutes-risk scorer.

## 2026-12-25 - FIRST FORWARD SLATE (early slate, first tip 17:00 UTC)

Chain run by the coordinating session (this chat's own x2 workflows only; production untouched):
- 16:35-16:36 UTC: 'window' boards for all apps archived by production P3 (still running).
- 16:40:52 UTC: nba-x2-legs-daily.yml dispatched (mode=pretip, dates=2026-12-25) -> success; x2_legs 2026-12-25 = 17,940 rows (betr 3,471; fliff 1,112; fliff_sb 1,534; prizepicks 5,522; sleeper 2,607; underdog 3,694).
- 16:47:12 UTC: NBA X2 Daily Scoring started automatically on legs completion but its gate found nothing to do (all work steps skipped) - DEFECT in the gate, to fix.
- 16:47:45 UTC: nba-x2-daily-scoring.yml dispatched by hand (tasks=auto, date=2026-12-25) -> success: x2_daily_final 15,870 legs (6,708 priced; 4,629 prices dropped as later than the board), x2_daily_final2 15,870 (15,641 scored), written 16:51 UTC.
- 16:52:06-16:52:45 UTC: forward tracker stored 307 picks for 34 rules, 49 players, six apps. ALL 307 stored before first tip (17:00:00 UTC), 0 late captures.
- Rules with picks: R1, R4-R9, R11a, R11b, R12, R30-R45, R48-R51, R53-R56. No picks: R2, R3, R10, R13-R29, R46, R47, R52 (inputs missing or nothing qualified - see x2_fwd_days/log).
- Baseline v2.2 DAY layer for 12-25: built 15:36 UTC by its own trigger (254 players; cut-off 15:35 UTC).

These are the first genuinely forward picks of the study (stored before tip). Grading follows after the games.

## 2026-12-26: grading of 12-25, first fully automatic chain, R76-R85

### Grading of 2026-12-25
307 stored picks: 172 hit, 125 miss, 10 void. Official settlement for the date: 17,940 rows in x2_settle_legs. The first grade came from a manual dispatch (run 51972839537) because the 15:13 UTC legs cron had not fired yet. It fired at 19:25 UTC (run 51996754301), 4 h 12 min late, not dropped. The legs workflow now also grades when the P2A results job completes.

### First automatic chain (first tip 18:00 UTC, 8 games), all times UTC
| time | step |
|---|---|
| 17:31:03 | production P3 dispatched (rule: min(21:15, first tip - 30 min)) |
| 17:31:05 | legs job started by itself and waited for the boards |
| 17:40:37 | boards archived |
| 17:45:51 | legs done, 24,855 rows with playability |
| 17:46-17:57 | scoring |
| 17:56:20 | production stored the Fliff pick'em board (after the legs had read the boards) |
| 17:56:52-17:57:27 | tracker stored 413 picks for 44 rules, all before tip, late_capture false |

Not selected at the time: R2 (no score), R62 (no legs), R26-R29, R40-R43, R46, R47, R52, R53, R65-R68 (input missing). Every Fliff pick'em rule was among them.

After tip, 1,764 Fliff pick'em rows were added to x2_legs (about 18:20). They carry late_insert = true and no tracker pick was made from them.

Early slates for the owner (production not changed): P3 starts 30 minutes before the first tip and its "Fliff Pick'Em board" step lands about 4 minutes before tip. Moving that step to right after "Archive boards into Postgres" would give the research chain and the owner more time.

### New frozen rules R76-R85 (registered 19:54:31 UTC, first scoring date 2026-12-27)
| rule | code | def hash (first 12) | content |
|---|---|---|---|
| R76 | SL7-U1 | 8e6a4797729a | Underdog Lower regular at 1.0x, p_adj, top 10, 2-pick Standard $2 |
| R77 | SL7-U2 | a018c916fa3b | Underdog Lower multiplier main lines, value > 0.03, U1 top 10 out, rank pairs $2 |
| R78 | SL7-F1 | 7173fb7047fc | Fliff pick'em, R67 selection, top 5, random pairs, Max $10 |
| R79 | SL7-F3 | 78f4ad0885a8 | Fliff pick'em favourites (1 < mult < 1.5), F2 top 10 out, rank pairs, Max $10 |
| R80 | UDF2R7-UV | 4b2f5953f43d | Underdog Lower non-alternate, rank p_win x multiplier, top 10, $2 |
| R81 | SL7-S1 | b0992b9caeaa | Sleeper Lower regular, FS recalibration r1, top 10, Max $5 |
| R82 | SL7-P5 | e4dc3a912dfa | PrizePicks, Sleeper/Fliff de-vigged anchor (computable from x2_legs), 3-pick Power and 4-pick Flex $5 |
| R83 | GCAP7-E6 | 4abd557fe754 | portfolio F2 + U1 |
| R84 | GCAP7-E10 | 076ac539f3d8 | portfolio F2 + F3 + U1 + U2 |
| R85 | GCAP7-E14 | c70e1c50db20 | portfolio F2 + F3 + U1 + U2 + S1 + P5a + P2 |

Portfolios: apps in the order Fliff, Underdog, Sleeper, PrizePicks; one slip per player per day across apps; one game in at most max(1, floor(0.34 x the app's slips)) slips on 3+ game slates. Slips are stored as built, with the pairing seed md5(rule|date), in nba_research.x2_fwd_port_slips (created with the first stored slips) and flagged skip_small_slate on 1-2 game dates. They are graded with the official app rules from x2_settle_legs. Definitions are in x2_fwd_rules; R1-R75 are unchanged (fingerprint 0bbe35f0f1daceea392350bcbac6cf08 before and after).

Dry runs (mechanics only, not evidence; x2_fwd_dryrun and x2_fwd_port_slips_dry): 2026-12-26 (run 52000054461) and 2026-12-25 (run 52000676302, every slip graded). No player twice and no slip with two legs of one game or team.

What to watch: the game cap squeezes the later sets. On both dry dates R84 (E10) built only F2 and U1 slips, the same composition as E6, and R85 (E14) built no F3, U2 or P2 slip. This follows the written rule (the cap is per app and sets are built in listed order). F3 also had few candidates (3 on 12-26).

The Fliff pass selects R40-R43, R65-R68, R78, R79 and R83-R85 after the board lands. It has not yet run live on an early slate.
