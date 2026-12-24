# X2 BASELINE V2: one formula, one code path, every day (2026-12-24)

## Status
| stage | state |
|---|---|
| 1 history rebuild | v2.2 built 2026-12-24 20:21 UTC: 485 dates, 254,064 rows, 1,753 s, one formula_version. Certified, see below |
| 2 daily workflow | live. CORE for 2026-12-25 written (254 players, 10 teams). DAY for 12-25 is due after its cut-off, 15:35 UTC; no live DAY build has run yet, only replays of past dates through the same function |
| 3 scorecard | done on v2.0 and v2.2 (x2_baseline_v2_eval) |
| 4 next candidate | quarter-mean correction, small gain, NOT adopted yet (see Lab 3) |

Nothing in P1 / P2 / P3, final HP, scoring, builder or the slip screen reads this yet. No existing file, table or workflow was changed.

## Certification of v2.2
| check | result |
|---|---|
| Live = history. Dates rebuilt from zero by the live path with every box score of that date and later removed, compared cell by cell | 44 of 44 dates pass, 0 fail (13 in 2024-25, 13 in 2025-26, 18 in 2026-27, incl. 2026-10-20 and 2026-11-13). 25,919 rows, 8,734,703 numbers, largest difference 0, 0 rows on one side only, 0 status differences |
| Leak in fitted parts: month bundle refitted from inputs cut at the month start | **No look-ahead.** 2026-11 and 2025-03 each reproduced the stored bundle exactly (0 parts differ) in one run. In another run of the same code each differed (224 and 206 parts, listed ones all period-prop spread numbers). Likely cause: runners have different CPUs and numpy rounds the last digit differently (local test: up to 4e-16). The size on the real bundles is not measured; refit_check should report it and use a tolerance. Live and history read the same stored bundle, so daily identity is not affected |
| Report source: lines read again from the league archive against the database, 2026-12-23 | 139 = 139, none on one side only; rows built from them identical |
| Duplicates (date, layer, player, game), incomplete arrays, missing dates | 0, 0, none |
| Injury-report status in the DAY rows, all dates | 30,509 lines, 30,393 have a row, 2 differ (listed by two teams at once), 116 lines have no row (0.4%) |
| Players who played and have a CORE row | 99.2 / 99.2 / 99.7% by season; 20+ minutes 99.6 / 99.6 / 99.8%; 0-8 minutes 97.7 / 97.8 / 99.0%. Missing 217 / 239 / 28, of which 78 / 81 / 6 are the player's first game in our logs |
| Graded app legs against the box scores used | 36 props, 0 mismatches, 0 without a box value |
| Quarters against full game, regulation games | differ in 34 player-games (rebounds, 2024-25) and 2 (assists, 2026-27) |
| Games: player log = team log = schedule | 1230 / 1230 / 1230 / 452 |

Not verified: the box scores were checked against the apps' graded results and each other, not against a second official source.

### Defects found and fixed on the way
1. v2.0 replay differed on 2026-10-20 and 2026-11-13: players with no earlier game took their position from their later first game. At most 390 CORE rows, 68 players. Fixed in v2.1 (static position list).
2. src = 3 rows (340 + 361) existed only because the player was in the box score. Rule removed in v2.2.
3. Traded players sat on their old team, so their report status was missed. v2.2 uses the latest dated evidence strictly before the game (appearance, injury-report line, weekly roster).
4. x2_bv2_price returned two rows for a player first listed by a new team that day (104 player-days). It now returns the new team. In view x2_baseline_v2 such a player appears with the old team and exp_out = true.

### Known limits
- NBA Cup finals are in no player or team log: no rows, and two teams' rest is overstated once a season.
- Dunks: no data for 2023-24, about 93% of player-games in 2024-25 and 2025-26, none after 2026-12-12 (upstream feed stopped).
- Position and name lists are today's lists, not as-of lists.
- Player availability in 2024-25 and 2025-26 has no weekly roster source, so debuts are missed.
- 2024-25 training starts from 2023-24, so its first months rest on fewer games.

## Scorecard v2.2
Log loss on regular lines, common rows. Lower is better, a coin is 0.6931.

| app | season | CORE v2.0 | CORE v2.2 | DAY v2.0 | DAY v2.2 | old baseline | market |
|---|---|---|---|---|---|---|---|
| PrizePicks | 2024-25 | .7067 | .7064 | .7045 | .7040 | .7393 | .6925 |
| PrizePicks | 2025-26 | .7078 | .7079 | .7043 | .7041 | .7357 | .6926 |
| PrizePicks | 2026-27 hold-out | .7056 | .7057 | .7014 | .7024 | .7412 | .6923 |
| Underdog | 2024-25 | .7076 | .7072 | .7051 | .7041 | .7395 | .6925 |
| Underdog | 2025-26 | .7084 | .7086 | .7052 | .7049 | .7354 | .6924 |
| Underdog | 2026-27 hold-out | .7046 | .7053 | .7020 | .7033 | .7347 | .6923 |

- v2.2 is a data repair, not a better forecast: against v2.0 it is level, and DAY is about .001 worse on the hold-out.
- On regular PrizePicks and Underdog lines the baseline alone is worse than a coin and worse than the market in every season. It is much better than the old baseline (DAY minus old: -.035 / -.032 / -.037 PrizePicks, standard error .002 to .003).
- Used next to the market it adds .0001 to .0002 log loss. Treat it as an input to scoring, not as a probability to bet on.

Median forecast error (MAE), all regular lines: line / CORE / DAY
| season | line | CORE | DAY |
|---|---|---|---|
| 2024-25 | 4.496 | 4.593 | 4.569 |
| 2025-26 | 4.016 | 4.099 | 4.069 |
| 2026-27 | 3.097 | 3.111 | 3.093 |

The line wins on points and combos; DAY is level or slightly better on rebounds, assists and threes.

PrizePicks alternate lines, log loss DAY / old / market: goblins .6442 / .6745 / .6374, .6465 / .6730 / .6346, .6830 / .7191 / .6742; demons .5928 / .6203 / .5853, .5941 / .6171 / .5854, .6583 / .6918 / .6505.

PrizePicks top picks per day and prop pooled, hit % / shuffled placebo % (2024-25, 2025-26, 2026-27)
| pick | CORE | DAY | old | placebo |
|---|---|---|---|---|
| Under top 5 | 52.9 / 54.5 / 53.7 | 53.3 / 54.5 / 54.7 | 51.0 / 53.5 / 53.1 | 51.8 / 52.3 / 51.6 |
| Under top 20 | 52.1 / 52.9 / 52.5 | 52.3 / 52.9 / 52.9 | 51.4 / 52.5 / 51.9 | 51.6 / 52.0 / 51.5 |
| Over top 5 | 49.8 / 50.1 / 52.7 | 49.6 / 51.2 / 52.9 | 49.1 / 49.3 / 49.9 | 48.2 / 47.8 / 48.4 |

Cells of the matrix above the 95% placebo mark in all three seasons: DAY 7, CORE 6, old 0 of 192.
Period props have few graded lines: only points Q1 (650), rebounds Q1 (286) and points H1 (232) on the regular lines of 2026-27 are worth reading.

## What changed against the prototype, measured gain
| change | gain |
|---|---|
| CORE minutes model | MAE 4.892 / 4.851 / 4.603 to 4.843 / 4.805 / 4.537 |
| DAY minutes model on as-of reports | 4.790 / 4.656 / 4.433 (prototype 4.788 / 4.699 / 4.494): none in 2024-25 |
| boosted means, CORE | deviance points -0.7 / -0.3 / -1.0%, PRA -0.7 / -0.2 / -1.1%, FGA -0.6 / -0.2 / -0.9% |
| quarter calibration (v2.1) | own-level slope .82 / .86 / .81 to .96 / .96 / .88, log loss -.0005 |
| rejected, no gain | minutes mixture, full-game shrink, second dispersion fit |

### Lab 3 (paired walk-forward, CORE, period props of points, rebounds, assists, threes)
| candidate | log loss change 2024-25 / 2025-26 / 2026-27 | decision |
|---|---|---|
| A boosted correction of quarter means | -.0004 / -.0008 / -.0009 | passes; needs a new version and full rebuild; not in v2.2 |
| B spread as a power of the mean | +.0001 / .0000 / -.0001 | rejected |
| C makes from attempts x percentage | threes -0.1% deviance; field goals and free throws mixed | rejected |

Not tested: the 'teammate' block of X2_PROFILE_R1.

## Daily workflow (.github/workflows/nba-x2-baseline-v2.yml)
- CORE: when P2A completes (about 11:47 UTC, 6:47 ET). DAY: when the PrizePicks payout map starts (P3 minus 40 min, 20:36 UTC, 15:36 ET in winter); on early slates also when P2B completes. P3 completing is the catch-up.
- Fallback crons in UTC: 12:23, 17:27, 20:43, and on 12-25 15:41 and 16:03. GitHub starts crons late on this repo.
- The cut-off is fixed, so a late DAY build gives the same numbers. It waits for a running pipeline and does not start within 4 minutes of P3.
- Build time about 10 s per slate, 1 to 2 minutes of runner time. Every run or skip writes a row in x2_baseline_v2_runs.
- Manual: input env = `STAGE=live DATE=YYYY-MM-DD LAYER=CD`; add `DRY=1 PURGE=1` for the replay, `FETCH=1` for the archive check; `STAGE=refit_check MONTH=YYYY-MM`; `STAGE=history` for a full rebuild.
- Results depend on the pinned package versions in the workflow. Changing one needs a full rebuild. A full rebuild on another CPU type can differ in the last digits of the fitted numbers.

## Files
| file | role |
|---|---|
| nba/x2_bv2_core.py | the one code path: inputs, features, monthly bundle, prediction, pricing |
| nba/x2_bv2_run.py | STAGE = history, auto, live, refit_check |
| nba/research_x2_bv2_lab.py, _lab2.py, _lab3.py, _score.py | formula tests, scorecard and certification |

## Definition
- CORE (layer C): box scores, schedule, weekly roster snapshot, team by injury-report line of earlier days. Only games dated strictly before the slate date.
- DAY (layer D): CORE + the official injury report published at or before one fixed cut-off per slate: 15:20 ET, or first tip minus 85 minutes if earlier. Publish time comes from the PDF file name, not from snapshot_ts.
- No posted line, price, spread or total enters any feature, target, dispersion or calibration map.
- Models for a date are the bundle of its month, fitted on games before the first day of that month.
- Players expected out stay in the table (`exp_out`, `status`); their numbers mean "if he plays".
- Overtime: full game and second half include it; fourth quarter does not.

## Schema (nba_research), 449 MB in total
| object | content |
|---|---|
| x2_baseline_v2_rows (294 MB) | one row per game_date, layer, player_id, game_id: team, opponent, home, src, status, exp_out, missed, p_play, exp_min, min_q10, min_q90, min_sd, mean[166], phi[166] (x1000), formula_version, cut_at, built_at |
| x2_baseline_v2_models (128 MB) | the fitted monthly bundles, 28 |
| x2_baseline_v2_maps (20 MB) | calibration maps by month, layer, prop, 5 size bins x 51 points |
| x2_baseline_v2_listing, _eval, _runs, _props, _alias (5 MB) | as-of report lines, scorecard, run log, prop list, app names |
| x2_baseline_v2_v (view) | one row per player and prop, with its calibration map |
| x2_bv2_price(date, layer, player, prop, line) | P(over), P(under), P(push) at any line |

src: 1 = team of his last game; 2 = weekly roster; 4 = new team by an earlier injury report; 5 = first listed by this team today (DAY only). Status X = another team lists him today (counts as out).

## Reading it like x2_base2
View `x2_baseline_v2`: game_date, player_id, game_id, asof_universe (now always true), exp_min, mean[], phi[] for CORE, and abs_exp_min, abs_mean[], abs_phi[] for DAY. View `x2_baseline_v2_cal`: prop_id, month, mu_bin, mu_from, g. P(over) = 1 - G(F(line)). nba/research_x2_forward.py can use BASE_SRC=x2_baseline_v2 without a change.
