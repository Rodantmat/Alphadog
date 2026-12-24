# X2 derived-column audit, round 1

Read-only audit of derived columns in the NBA x2 tables. Nothing was fixed. Checks are samples, not full-table proofs.

## Bottom line

- `min_std` holds a season-to-date MEAN of played minutes, not a standard deviation. Confirmed.
- One study feature (`min_cv` in `research_x2_resid.py`) used it as a standard deviation. No headline conclusion that was checked rests on it.
- Other real problems: injury `snapshot_ts` is 1 h late in daylight time; traded players who have not yet debuted stay on the old team; `x2_legs.rest_days` and two layer2 rest gates do not mean what their names say.
- No value-level future leak was found in the recomputed columns. Row existence does leak in three places (D7).

## 1. min_std

- 240 sampled player-dates (n_season_games >= 2): stored value equals the season-to-date mean in 240/240 (max diff 0.0001). It equals the sample SD in 3 (coincidence).
- Average stored value 19.0 / 20.2 / 20.6 against true SD 5.57 / 5.57 / 5.05 (2024-25 / 2025-26 / 2026-27).

| player_id | game_date | stored min_std | recomputed mean | recomputed SD | games |
|---|---|---|---|---|---|
| 202710 | 2025-02-10 | 30.5576 | 30.5576 | 8.4252 | 26 |
| 1629661 | 2025-02-10 | 32.0404 | 32.0404 | 5.2703 | 37 |
| 1629029 | 2026-02-10 | 35.525 | 35.5250 | 5.3370 | 42 |
| 203076 | 2026-12-10 | 34.6724 | 34.6724 | 3.2503 | 20 |

Writer, `nba/research_x2_signals.py` line 785: `r["min_std"] = mean(mn[si]) if len(si) else np.nan`.

The file's convention is `_std` = season-to-date mean and `_sd` = standard deviation, so the code follows it; the name invites the misreading. Recommended: rename to `min_season_mean`, and add `min_season_sd = mn[si].std(ddof=1) if len(si) > 1 else np.nan`.

### Readers of min_std

| Reader | Use | Headline depends on it? |
|---|---|---|
| research_x2_resid.py line 133 (feature list), line 253 `min_cv = min_std / max(min_l10, 5)` | Treats it as SD. It is really season mean over L10 mean | No. X2_RESID_R1 finds no feature group adds to price. But minutes volatility was never actually tested |
| research_x2_phase2_layers.py `load_signal_matrix` (`SELECT *`) | May carry it into a feature matrix | Not verified |
| research_x2_phase1.py `add_signals` | Excluded from the explicit list; only `SIGNALS="all"` would include it (default "0") | No |
| research_x2_model.py, model2.py, layer2.py | Explicit lists without it | No |
| X2_SIGNALS_CERT.md | Lists coverage only; no value check | Certification missed it |

## 2. Column verdicts

"OK" means the recomputation matched on the sample. Columns not listed were not recomputed.

| Table | OK | Other verdicts | Sample |
|---|---|---|---|
| x2_signals_player, form/usage/starter | 38 (n_prior_games, n_season_games, days_rest, g_last7, g_last14, b2b_played, last_game_date, new_team, min_l1/l3/l5/l10, min_trend, role_jump_min, pf_l20, foul_trouble_rate_l20, pf_per36_l20, plus_minus_l10, fga_l10, pfd_l10, points_l10_mean/sd/med/max, pra_l10_mean, fantasy_l10_mean, points_vsopp_mean, points_venue_mean, points_othervenue_mean, venue_n, starter_share_l10, started_last, usg_l1/l3/l5/l10, usg_trend, games_with_team_season) | min_std MISLABELLED | 300 rows, 100 per season, 300/300 |
| x2_signals_player, other | team_games_missed_just_before (300/300); dvp_points, dvp_games (210/210) | games_since_return UNVERIFIABLE (not recomputed) | |
| x2_signals_player, team schedule and ratings | off/def/pace and opponent allowances (std = season mean, l10), forced turnovers, rest/density | 1-2 rows of 293 differ on counts (D8) | 293 |
| x2_signals_player, injury status | inj_status, inj_status_w match once D2 is applied (77/80, 80/80, 77/80; misses are mostly accented names) | affected by D2; team/opp WRONG for D3 rows | 240 |
| x2_signals_player, vacated | tm_vac_min/pts/usg 93/98/100 of 100 by season; mismatches trace to D3, stored values right | affected by D2 | 300 |
| x2_signals_player, market | mkt_points_line, mkt_points_pover exact in 93/92/96 of 94/92/96 names found | name-match gaps are in the audit method or join | 300 |
| x2_signals_game | 5 (spread_home, total, implied_home, line_books, line_ts_utc), 210/210; no line after tip | implied_away, ml_home_prob, moves, ref/env/travel not recomputed | 70 per season |
| x2_legs, form and outcome | 15 (min5, min10, gp, mean10, mean20, sd10, sd20, hr5, hr10, hr20, hr_season, stat_actual, won, void, mins_to_tip), 300/300 | rest_days MISLABELLED (D4) | 300 |
| x2_legs, context | opp, is_home, game_id, b2b, opp_b2b, team (600/600), spread, total, gl_src (236/236) | | 600 |
| x2_legs, price | p_mkt (180/180 where all books have a column), p_dk, p_fd (475 raw recomputes) | p_mkt/n_books not reconstructible from per-book columns (D6). p_fd 2026-27: 103/121, max diff 0.0063, 18 unexplained. p_dk 104/105, max 0.0009 | 2024-25 price sample is small (23 DK, 30 FD) |
| x2_legs, line type, multipliers, playable, is_alt, promo_mult | none | UNVERIFIABLE (source passthrough, not recomputed) | |
| x2_avail_team | report_ts never after tip; absent-player minutes (756/756 within rounding, strictly prior games) | vac_min/usg/ast/reb weighting UNVERIFIABLE | |
| x2_avail_minutes | none | e_min, p_play, x_* are model outputs, UNVERIFIABLE | |
| x2_baseline_v2_rows | exp_out, cut_at (same ET date, 11:35-15:20), team_id and home (165/165), games missed (300/300), min_sd is a real SD, min_q10 <= exp_min <= q90 | status 284/300 (11 status N not comparable, 5 unexplained); mean, phi, exp_min, p_play UNVERIFIABLE; src=3 rows LEAKS-FUTURE (D7) | 300 |
| x2_base2 | none certified | mean/phi/exp_min UNVERIFIABLE; asof_universe=false rows LEAKS-FUTURE (D7) | |

No nba_research table matching x2_profile% or x2_daily% exists. x2_baseline_v2 alias/props/maps lookups were not recomputed.

## 3. Defects

### D1. min_std is a mean (MISLABELLED)
See section 1. Effect: `min_cv` measured a minutes trend ratio, not volatility.

### D2. injury_report_snapshots.snapshot_ts is 1 h late in daylight time (WRONG)
- Evidence: the 2025-04-10 07PM ET report (time from its file name) is stored as 2025-04-11 00:30Z; the true time is 23:30Z. The 2025-01-15 (standard time) sample is correct. ET wall time was stamped with a fixed -05:00.
- Affects: x2_signals_player/_game injury columns (inj_status, inj_reason, tm_vac_*, opp_vac*, out counts, team_report_in); injury features in resid, model, layer2, phase1; the optional absence layer in base2.
- Not affected: research_x2_avail.py and x2_bv2_core.py re-derive the time from the file name.
- Direction: conservative, no leak. Up to 1 h of pre-cutoff news is dropped from March to November, so injury effects are likely understated.
- Fix: parse the time from source_url with America/New_York at load, and repair stored rows.

### D3. Traded players not yet debuted keep the old team (WRONG)
- Evidence, 2026-02-22: player 203076 and 1626156 carry team_id 1610612742 (DAL) and 1629027 carries 1610612737 (ATL), while all are listed Out on the Washington report. team_id, opp, game_id and home/away follow the old team.
- Frequency: 2025-02-07..28, 28 of 1186 listed rows (13 players); 2026-02-06..28, 54 of 1287 (20 players). Full history not counted.
- Cause: `nba/research_x2_signals.py` line 629 `uni.setdefault(p, tid)` keeps the last-appearance team.
- Effect: small on leg studies (mostly Out players, never graded). Team vacancy sums were right.
- Fix: let the injury report team override the last-appearance team.

### D4. x2_legs.rest_days is calendar days since last game (MISLABELLED)
- 1 = back-to-back, never 0; capped at 999; offseason gaps reach 597. x2_signals days_rest uses 0 = back-to-back.
- Writer: research_x2_legs_build.py `gd.toordinal() - int(ds[idx - 1])`.
- Users: resid (clipped at 7), model, model2 (ML features; a monotone shift, harmless). Any hand-written rest filter would be off by one.
- Fix: rename days_since_last, or subtract 1.

### D5. layer2 rest gate labels are off by one (MISLABELLED)
- `nba/research_x2_layer2.py` line 172: `a("rest>=2d", drest >= 3); a("rest_1d", drest == 2)` where drest is days_rest (0 = back-to-back).
- "rest_1d" selects two days off; "rest>=2d" selects three or more. Exactly one day off has no gate.
- Affects X2_LAYER2_R1 section 7 ("rest" shows no broad effect): the one-day-rest cut was never tested. b2b gates are separate and unaffected.
- Fix: `drest >= 2` and `drest == 1`, then rerun those gates.

### D6. p_mkt covers 11 books, per-book columns cover 7
- betrivers, betonlineag, fanatics and williamhill_us count in p_mkt and n_books but have no column; n_books differed from the populated per-book count in 208 of 388 rows.
- research_x2_model2.py `clean_bovada` recomputes p_mkt/n_books from the 7 columns only, silently dropping the other 4 books on repaired rows (rebounds/assists, 2026-10-20..11-04).
- Fix: document, add the columns, and recompute the cleanup from raw.

### D7. Row existence uses same-day box scores (LEAKS-FUTURE)
- x2_signals_player universe includes players known from that day's box. Documented in the cert: never filter on "has a row".
- x2_base2 asof_universe=false (3/1133, 5/853, 1/329 rows on three day slices). research_x2_thin.py loads the flag; whether it filters on it was not verified.
- x2_baseline_v2_rows src=3 (layer D: 340 rows 2024-25, 361 rows 2025-26). Flagged; filter asof_universe in studies.
- X2_BASELINE_V2.md also records an open position defect in v2.0 (up to 390 CORE rows, 2026-27). Not re-measured here.
- Direction: keeping these rows can flatter results for players whose appearance was unknown beforehand.

### D8. Smaller items
- The 2026-12-11 NBA Cup final (0062600001) is in the schedule-based team counts but not in player/team logs, so team_rest_days and player days_rest disagree around it (player 201144, 2026-12-13: 1 against 4 from logs).
- x2_legs: unmatched_player and no_boxscore rows have void=false and won NULL (622 PrizePicks regular rows in Nov 2026). Filter won IS NOT NULL.
- p_pin, p_nov, p_px are empty for Underdog rows in 2024-25 and 2025-26; layer2 p_pin gates have no history there. p_mkt covers about 32% of 2026-27 Underdog rows.
- tz offsets ignore daylight time (Phoenix off by 1 h part of the year). Code read only.
- venue means use the last 30 same-venue games across seasons; l10 windows cross seasons.

## 4. Not verified

- Model outputs (projections, probabilities, multipliers) beyond basic sanity checks.
- games_since_return, travel/timezone/altitude, age, position, referee, moneyline and line-move columns, pp_points_line against the board.
- l10 columns for props other than points, PRA and fantasy (same code loop); fg3a_l10, fta_l10.
- Line type flags and multipliers against raw boards.
- Whether phase2_layers feeds min_std into any result, and whether thin filters asof_universe.
- Some sample checks have fewer than 200 rows per source column (vacated 100 per season, injury 240 total, 2024-25 prices).
