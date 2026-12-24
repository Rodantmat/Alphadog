# X2 BASELINE V2: one formula, one code path, every day (started 2026-12-24)

## Status
| stage | state |
|---|---|
| 1 builder, storage, history rebuild | v2.0 built 2026-12-24: 485 dates, 245,510 rows, 284 MB, 23 minutes. **NOT certified**: see the open defect |
| 2 daily workflow, 2026-12-25 slate | CORE for 12-25 written 2026-12-24 17:54 UTC (257 players, 10 teams). DAY for 12-25 is due after its cut-off, 15:35 UTC on 12-25 |
| 3 formula improvements | lab 1 done; v2.1 in preparation |
| 4 scorecard | first run on v2.0 started 2026-12-24 |

**Progress 2026-12-24 19:52 UTC.** v2.1 history finished 19:34 UTC (485 dates, 245,510 rows, 43 minutes). Replay of 42 dates with every later result removed (2024-25: 11, 2025-26: 11, 2026-27: 20, of which 13 between 10-20 and 11-21): **42 pass, 0 fail on values**, 26,506 rows, 8,932,522 numbers, largest difference 0; 2026-10-20 and 2026-11-13 pass. Not equal: 16 CORE rows (src = 3) are in history and cannot be made live. v2.2 removes that rule; its rebuild started 19:51 UTC and must pass the same replay with identical rows too.

**Column audit (X2_COLAUDIT_R1), findings confirmed, fixed in v2.2.** Points 1 to 3 are one defect: the team came only from the last game played.
1. src = 3 rows (340 in 2024-25, 361 in 2025-26) exist only because the player appeared in the box score. The live path cannot create them, history did. Until v2.2 is in, filter `asof_universe`.
2. Status mismatches: on 9 sampled dates every mismatch is a player listed under another team than his row (for example Davis and Russell on DAL while WAS lists them, March 2026). Same-team statuses all match.
3. Traded players not yet debuted: v2.2 gives a player the team of the latest dated evidence strictly before the game (appearance, injury-report line, weekly roster).
4. NBA Cup final (game id 006...): not in the player or team logs, so it gets no rows and is not counted. Two teams' rest before their next game is overstated once a season.

**Open defect in v2.0 (fixed in the code for v2.1).** Replay with every later result removed: 10 of 12 dates identical, 2 different (2026-10-20, 2026-11-13). Cause: a player who had not played yet took his position from a list built from box scores, which included his later first game. It can only touch roster-only players before their first game: at most 390 CORE rows, 68 players, all in 2026-27. They are not used for training or for team totals. v2.1 reads the position from the static player list for everybody.

Nothing in P1 / P2 / P3, final HP, scoring, builder or the slip screen reads this yet. No existing file, table or workflow was changed.

## Files
| file | role |
|---|---|
| nba/x2_bv2_core.py | the one code path: inputs, features, monthly model bundle, prediction, pricing |
| nba/x2_bv2_run.py | STAGE=history, auto, live, refit_check |
| .github/workflows/nba-x2-baseline-v2.yml | daily job |
| nba/research_x2_bv2_lab.py, _lab2.py, _score.py | formula tests, scorecard + certification |

## Definition
- CORE (layer C): box scores, schedule, weekly roster snapshot. Only games dated strictly before the slate date.
- DAY (layer D): CORE + the official injury report published at or before one fixed cut-off per slate: 15:20 ET, or first tip minus 85 minutes if that is earlier. Publish time comes from the PDF file name (ET with daylight saving), not from the stored snapshot_ts. The rule is per slate, not per game and not a median of leg times.
- No posted line, price, spread or total enters any feature, target, dispersion or calibration map.
- Models for a date are the bundle of its month, fitted on games before the first day of that month.
- Players expected out stay in the table (`exp_out`, `status`); their numbers mean "if he plays".
- Overtime: full game and second half (h2 = full minus first half) include overtime; fourth quarter does not.

## Schema (nba_research)
| object | content |
|---|---|
| x2_baseline_v2_rows | one row per game_date, layer, player_id, game_id: team, opponent, home, src, status, exp_out, missed, p_play, exp_min, min_q10, min_q90, min_sd, mean[166], phi[166] (stored x1000), formula_version, cut_at, built_at |
| x2_baseline_v2_props | prop_id, prop, stat, period, dist (nb, gamma, bern, bb4). mean[prop_id+1] |
| x2_baseline_v2_alias | app prop name to prop |
| x2_baseline_v2_maps | calibration maps by month, layer, prop, 5 size bins x 51 points |
| x2_baseline_v2_models | the fitted monthly bundles |
| x2_baseline_v2_runs | one row per run or skip |
| x2_baseline_v2_v (view) | one row per player and prop, with its calibration map |
| x2_bv2_price(date, layer, player, prop, line) | P(over), P(under), P(push) at any line |

src: 1 = last appearance was for this team within its last 41 games; 2 = weekly roster snapshot (2026-27 only); 3 = known only from the box score (2024-25 and 2025-26, not strictly as-of, flagged).

## Reading it like x2_base2
View `x2_baseline_v2` has game_date, player_id, game_id, asof_universe (src <> 3), exp_min, mean[], phi[] for CORE, and abs_exp_min, abs_mean[], abs_phi[] for DAY. View `x2_baseline_v2_cal` has prop_id, month, mu_bin, mu_from, g. Same formulas as the prototype: P(over) = 1 - G(F(line)). nba/research_x2_forward.py can use BASE_SRC=x2_baseline_v2 without a change.
