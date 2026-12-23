# X2 as-of signal tables - certification (2026-12-23)

Script `nba/research_x2_signals.py` (workflow `nba-research-run.yml`, env `STAGE=sample|month|all`, `MONTH=YYYY-MM`). Writes only `nba_research.x2_signals_player` and `nba_research.x2_signals_game`. Both are dropped and rebuilt on every run, so a sample or month run REPLACES the full table: end with `STAGE=all`.

## Tables
| table | unique key | rows (2024-25 / 2025-26 / 2026-27) | cols | size |
|---|---|---|---|---|
| x2_signals_player | game_date, player_id | 108,291 (46,880 / 46,707 / 14,704) | 286 | 111 MB |
| x2_signals_game | game_date, game_id | 3,079 (1,320 / 1,321 / 438) | 187 | 2.9 MB |

Dates: 485, 2024-10-22 to 2026-12-22. `player_id` / `team_id` are the numeric NBA id as text without `nba_` (use `'nba_'||player_id` against prefixed tables). Player to game: `(game_date, game_id)`. DB size 82,872 -> 83,051 MB during the final run (other jobs were writing too).

**Row existence is not a signal**: the player universe is "appeared in the last 60 days" plus that date's box (roster membership only) plus injury/market names. Never filter on "has a row".

## Runs
| run id | stage | note |
|---|---|---|
| 51265290884 | sample | first version |
| 51270138516 | sample | fixed version; hand checks |
| 51270704930 | month 2026-11 | 7,298 rows |
| 51271566244 | all | full build |
| 51274204482 | all | final build (name aliases): current tables |

## As-of guarantee per signal (d = game_date)
| signals | source | guarantee |
|---|---|---|
| rest, density, form, minutes, usage, starter, fouls, shot volume, per-stat distributions, splits, vs-opponent, new team, role, games since return | nba_stats player_game_log (+postseason, advanced, starter_status), 2023-24 on, min>0 | game_date < d |
| team rest / density / travel | team_game_log, nba_calendar.games, static city table in script | previous games < d; today's venue is public |
| team / opponent ratings, pace, allowances, win pct | nba_team team_game_log (+advanced), current season | game_date < d |
| dvp_* (by G/F/C) | recomputed from player logs | game_date < d, needs 5+ opponent games |
| out_def_quality, out_good_def_n | nba_ref.defender_ratings, channel def_pts | as_of_date < d (builder fits on games before as_of_date); date in def_rating_asof |
| injury status / vacated (no suffix) | nba_daily.injury_report_snapshots | latest snapshot_ts < first tip of the slate |
| same, suffix `_w` | same | snapshot_ts <= window board time and < first tip |
| spread, total, moneyline, implied totals | nba_market.game_lines_snapshots | window (2024-26) or morning (2026-27), snapshot_ts < commence_time; see line_src, line_ts_utc. Closing table never read |
| spread / total / ml move | same | window minus morning; 2024-26 only |
| mkt_* | nba_market.market_consensus, label window | dropped when slate window time >= that game's tip, and for 2026-11-15 PHI (board taken in play) |
| pp_{prop}_line / _move | nba_market.board_tiers_v2, PrizePicks anchor, morning and window | 2026-27 only (no morning boards earlier); move = window - morning |
| officials | 2026-27: referee_assignments_log with captured_at < tip (published_pregame); 2024-26: box-score crew (boxscore_crew) | tendencies from games < d, 730-day window; per-ref values need 5+ games; crew values shrunk with 20 pseudo-games |
| env_*_todate / _ratio | team logs, regular season | games < d against the last full regular season |
| age, position | career totals / nba_ref.players; fallback prior starting slot | static facts |

Caveat: the 2024-26 crew is the one that worked the game, not the morning announcement (late replacements would differ).

## Hand checks (independent SQL against the source tables)
| check | n | mismatches |
|---|---|---|
| 10 players x 15 sample dates (5 per season): prior games, rest, games last 7/14, minutes l5/l10, points mean/median, reb max, ast sd, 3PM min, starter share, usg l5, fga l10 (re-run on final table) | 150 rows | 0 |
| team def rating l10, pace, rest, games last 7 | 244 team-games | 0 |
| spread and total | 122 games | 0 |
| teammates OUT/DOUBTFUL count vs last pre-tip report | 145 rows with a report | 0 after allowing for names with no NBA id |
| vacated minutes (sample stage) | 10 team-dates | 7 exact; 3 differ where the report name has broken spacing that the check SQL could not match (the script normalizes it) |
| first referee's games and foul mean | 15 games | 0 |
| mkt points line / books vs consensus | 65 of 72 matched by exact name | 0 |
| last_game_date < d, days_rest >= 0 | 108,291 rows | 0 |
| line_ts_utc < tip_utc, def_rating_asof < d | 3,079 games | 0 |

## Distribution sanity (final table)
min_l10 0.09-43.9; usg_l10 max 1.0 (tiny-minute games); age 19-42; tm_vac_min max 276; g_last7 max 5; g_last14 max 9. Game means by season: total 226.1 / 229.5 / 226.0, team off rating 113.1 / 114.8 / 112.6, slate size 8.4 / 8.1 / 9.0. Playoff games 84 / 85 / 0, play-in 6 / 6 / 0.

## Read before using
- inj_status='Out' with a market line: 525 rows (priced at the window, ruled out by the last report). Use the `_w` columns for decisions made at window time.
- tm_vac_* count only teammates who played within 45 days (longer absences add 0). On opening dates they are 0 even with players out.
- tm_out_n omits report names with no NBA id (rookies / two-way, mostly never played).
- inj_status='NotListed' = report submitted and player absent from it; NULL = no report / not yet submitted.
- games_since_return is NULL when there was no 3+ game absence this season. days_rest includes the off-season.
- dvp_* is a ratio (1.0 = league average).
- mkt_* covers about 40% of rows (priced players only); steals/blocks thin in 2026-27 (4-10%).
- Stage flags: opening_weeks = first 21 days; bar_period A = Aug 1 to Nov 8, B = from Nov 9; post_allstar, is_playin, is_playoffs.

## Exclusions
| excluded | why |
|---|---|
| touches, passes, drives, rebound chances (player_tracking_detail_asof) | stale: prior-season values through 2026-11-16, then frozen near 13-14 games |
| quarter / period features | player_period_log ends 2026-12-10 and has no playoffs |
| current-snapshot season tables (splits, lineup, on/off, season, shot, playtype, impact profiles) | would leak; as-of copies exist only from 2026-10 |
| nba_team.defense_vs_position(_asof) | recomputed from logs instead |
| game_lines_closing, close boards | not known at decision time |
| player line movement 2024-26 | no morning player boards |

## Source-table defects
1. player_tracking_detail_asof stale (above); the producer needs a look.
2. nba_ref.players / players_asof: birth_date empty for every player.
3. board_snapshots: PrizePicks snapshot_ts can be an old time (2026-12-01 on the 2026-12-10 board).
4. board_snapshots 2026-11-15, PHI home: 361 FanDuel window rows stamped 20:20 UTC against an 18:10 tip; market_consensus window for that game is suspect.
5. game_lines_snapshots: 2026-27 has the morning label only.
6. nba_calendar.games has no 2024-25: is_cup NULL and neutral-site games not detected that season (travel/altitude wrong for those games).
7. Injury report names with broken spacing ("Caldwell- Pope") and mixed suffix formats.
8. player_period_log writes season as `2026_27`, unlike the other logs.

## Columns and coverage (% of rows non-null, 2024-25 / 2025-26 / 2026-27)
`{prop}` = points, rebounds, assists, threes_made, steals, blocks, turnovers, pra, pts_reb, pts_ast, reb_ast, stocks, fantasy (mkt_/pp_: the priced subset). `{side}` = home, away. `refN` = ref1, ref2, ref3. The full per-column coverage with mean/p01/p50/p99 is in the log of run 51274204482.

### x2_signals_player
- 100/100/100: game_date, player_id, season, game_id, team_id, opp_team_id, is_home, team_b2b, team_g_prev3d, team_three_in_4, team_four_in_6, team_g_last7, team_g_last14, team_season_game_no, venue_alt_ft, high_alt_venue, opp_b2b, opp_three_in_4, opp_four_in_6, opp_g_last7, opp_g_last14, opp_tg_n, n_prior_games, team_report_in, team_report_in_w
- 93/100/100: position, position_src
- 86/100/100: age
- 99/99/97: team_rest_days, travel_east, prev_city, travel_km, tz_change, prev_alt_ft, opp_rest_days, opp_travel_km, opp_tz_change, team_pace_std, team_pace_l10, team_off_rtg_std, team_off_rtg_l10, opp_def_rtg_std, opp_def_rtg_l10, opp_pace_std, opp_pace_l10, opp_allow_pts_std, opp_allow_pts_l10, opp_allow_reb_std, opp_allow_reb_l10, opp_allow_ast_std, opp_allow_ast_l10, opp_allow_fg3m_std, opp_allow_fg3m_l10, opp_allow_fg3a_std, opp_allow_fta_std, opp_forced_tov_std
- 98/99/99: n_season_games, last_game_date, days_rest, g_last7, g_last14, b2b_played, new_team, games_with_team_season, min_l1, min_l3, min_l5, min_l10, min_trend, started_last, starter_share_l10, usg_l1, usg_l3, usg_l5, usg_l10, usg_trend, pf_l20, foul_trouble_rate_l20, pf_per36_l20, plus_minus_l10, fga_l10, fg3a_l10, fta_l10, pfd_l10, vsopp_n, venue_n, {prop}_l10_mean, {prop}_l10_med, {prop}_l10_min, {prop}_l10_max
- 94/94/89: min_std
- 93/95/94: role_jump_min, role_up, role_down
- 96/98/97: {prop}_l10_sd
- 97/98/98: {prop}_venue_mean, {prop}_othervenue_mean
- 80/85/86: {prop}_vsopp_mean
- 97/96/97: inj_status, tm_vac_min, tm_vac_pts, tm_vac_reb, tm_vac_ast, tm_out_n, tm_q_n, tm_out_rot_n, tm_vac_min_new, tm_vac_usg
- 95/96/97: inj_status_w, tm_vac_min_w, tm_vac_pts_w, tm_vac_reb_w, tm_vac_ast_w, tm_out_n_w, tm_q_n_w, tm_out_rot_n_w, tm_vac_min_new_w, tm_vac_usg_w
- 30/29/26: inj_reason, inj_reason_w (only listed players have one)
- 96/96/97: opp_out_n, opp_vac_min
- 88/89/72: opp_out_good_def_n
- 80/83/67: opp_out_def_quality
- 95/95/97: opp_out_n_w, opp_vac_min_w
- 87/88/72: opp_out_good_def_n_w
- 78/81/66: opp_out_def_quality_w
- 93/93/89: team_games_missed_just_before
- 56/53/26: games_since_return
- 88/95/84: dvp_games, dvp_points, dvp_rebounds, dvp_assists, dvp_threes_made, dvp_steals, dvp_blocks, dvp_turnovers
- 38/41/40: mkt_books_max, mkt_n_markets
- 32-38 / 32-40 / 25-37: mkt_{prop}_line, mkt_{prop}_books, mkt_{prop}_pover (8 non steal/block markets; no turnovers, stocks, fantasy)
- 28-33 / 13-26 / 4-10: the same three for steals, blocks
- 0 / 0 / 13-40: pp_{prop}_line
- 0 / 0 / 12-38: pp_{prop}_move

### x2_signals_game
- 100/100/100: game_date, game_id, season, {side}_team_id, {side}_abbr, tip_utc, first_tip_utc, window_ts_utc, window_before_tip, slate_games, opening_weeks, bar_period, post_allstar, is_playoffs, is_playin, neutral_site, venue_alt_ft, line_src, ml_home_prob, line_books, line_ts_utc, {side}_b2b, {side}_g_prev3d, {side}_three_in_4, {side}_four_in_6, {side}_g_last7, {side}_g_last14, {side}_season_game_no, {side}_tg_n, {side}_report_in, {side}_report_in_w, env_games_todate, ref_src, ref_n, refN_id, refN_games, crew_rated, crew_pf, crew_pf_vs_lg, crew_fta, crew_fta_vs_lg, crew_pts, crew_pts_vs_lg, crew_pace, crew_pace_vs_lg, crew_homew, crew_homew_vs_lg, crew_min_games
- 0/100/100: is_cup
- 100/100/99: spread_home, total, implied_home, implied_away, blowout_p15
- 100/100/0: spread_move, total_move, ml_home_move
- 99/99/96: {side}_rest_days, {side}_prev_city, {side}_travel_km, {side}_tz_change, {side}_prev_alt_ft, {side}_off_rtg_std/l10, {side}_def_rtg_std/l10, {side}_pace_std/l10, {side}_allow_pts/reb/ast/fg3m/fg3a/fta_std/l10, {side}_forced_tov_std/l10, {side}_pts_for_std/l10, {side}_win_pct_std, env_pts/pace/fta/fg3a/pf_todate and _ratio
- 96/96/96-98: {side}_out_n, q_n, out_rot_n, vac_min, vac_min_new, vac_usg
- 95/95/96-98: the same six with _w
- 78-80 / 81-83 / 65: {side}_out_def_quality (and _w, 1-3 points lower)
- 88/88/70-72: {side}_out_good_def_n (_w: 86/87/70-72)
- 91/92/72: def_rating_asof
- 100/99/98: refN_pf, refN_fta, refN_pts, refN_pace, refN_homew
