# X2 RAW BACK DATA: inventory, gaps, backfill (2026-12-23)

All numbers measured by SQL on this date unless marked "not verified". The raw data is essentially present. The gaps are small and listed in section 3.

## 1. Inventory

| input | where | coverage | state |
|---|---|---|---|
| Player game log with minutes | nba_stats.player_game_log | 2023-24, 2024-25, 2025-26: 1230 games each; 2026-27: 437 games to 12-22 | complete against team_game_log; 0 duplicate (player, game) |
| Postseason player log | nba_stats.player_game_log_postseason | 5,786 rows | present |
| Advanced / scoring / usage logs | nba_stats.player_game_log_advanced, _scoring, _usage | 88,971 rows each | present |
| Quarter box scores Q1-Q4 | nba_stats.player_period_log | 2023-24..2025-26: all 1230 games x 4 quarters; 2026-27: 355 games to 12-10 (regular season only) | see 3 |
| Quarter rows not in the DB | nba/data/nba_player_game_log_q*_2026_27.json, q*_postseason_*.json | to 12-22 | now loaded, section 2 |
| Starters, DNP/DND comments | nba_stats.player_game_starter_status (+_postseason) | all 4,127 regular games, every one with exactly 10 starters | complete |
| Team game logs (basic/advanced/scoring/four factors) | nba_team.team_game_log* | 2023-24..2026-27 | basic log: all games |
| Schedule | nba_market.schedule_norm; nba_calendar.games | schedule_norm: all 4,127; calendar (tip time): 2025-26, 2026-27 only | 2024-25 tips available in game_lines_snapshots.commence_time; 2023-24 tips not found |
| Injury report snapshots with timestamps | nba_daily.injury_report_snapshots (1.75M rows) | 2024-25: 163/163 game days; 2025-26: 164/164; 2026-27: 60/60; every day has a snapshot before 17:00 (snapshot_ts timezone not verified) | complete for the 3 seasons; none for 2023-24 |
| Inactive lists | starter_status.comment (376 "Inactive" rows) + injury report | completeness of inactive lists not verified | |
| Dunks | nba_stats.player_dunks | 2024-25, 2025-26 all games; 2026-27 to 12-12 | see 3 |
| Game odds | nba_market.game_lines_snapshots, game_lines_closing | lines on every game day 2024-25..2026-27 (checked by day, not by game); closing table ends 2026-06-14, 2026-27 is in snapshots | present |
| Player prop odds | nba_market.board_snapshots (33M rows) | every game day 2024-25 (163), 2025-26 (164), 2026-27 (60) | present (per-game / per-prop completeness not checked) |
| Play-by-play | not found (table names in all schemas, nba/data file names) | none | see 3 |

## 2. What was filled
Only quarter rows that existed in repo files but not in the database: table `nba_research.x2_raw_player_period` (24,895 rows, 5.4 MB, source = 'repo_stats_file'). Nothing external was pulled.
- 2026-27 games of 12-12..12-22: 82 games, Q1-Q4.
- Postseason 2023-24, 2024-25, 2025-26: Q1-Q4.
- It holds ONLY the missing games. Full quarter history = nba_stats.player_period_log UNION ALL this table (player_id there is bare, here 'nba_<id>').

Certification (quarter sum vs full-game log, 14 counting stats):

| set | regulation games | player-games | mismatches | OT games | player-games | differ |
|---|---|---|---|---|---|---|
| 2023-24 playoffs | 85 | 1,752 | 0 | 3 | 52 | 30 |
| 2024-25 playoffs | 84 | 1,824 | 0 | 6 | 110 | 62 |
| 2025-26 playoffs | 85 | 1,929 | 0 | 6 | 118 | 61 |
| 2026-27 12-12..12-22 | 80 | 1,728 | 0 | 2 | 41 | 22 |

Every player-game in the log had quarter rows. Duplicates: 0. OT differences are expected: there is no OT row. 20 sampled 2026-27 player-games: 19 identical, 1 differs (rebounds, turnovers), consistent with OT.

Same check on the existing nba_stats.player_period_log: regulation games 2023-24 0 of 25,250 differ, 2024-25 34 of 25,151 (the ten games inspected: rebounds only), 2025-26 0 of 25,564, 2026-27 2 of 9,263.

**OT / 2nd half:** per-player OT totals = full game minus Q1..Q4; second half including OT = full game minus H1. No pull needed. Separate OT1/OT2 is not available.

**Derivable, not gaps:** 2PM/2PA, combos, fantasy score, double/triple double, halves, "quarters with N+ points".

## 3. Real gaps still open

| gap | size | matters for | route |
|---|---|---|---|
| Dunks 2023-24 | 1,230 games | dunk prop history only | existing nba-dunks.yml (input seasons) uses stats.nba.com through the owner's proxy; writes existing tables, so outside this task |
| Dunks 2026-27 12-13..12-22 | 74 games | dunk prop, current | same workflow (inputs seasons/months) |
| 2022-23 player/team game logs | 1 season | 2024-25 back data: the baseline uses current + 2 previous files, and no 2022-23 file exists, so 2024-25 is built with 1 prior season | existing nba-backfill scrapers (stats.nba.com + proxy); not verified for 2022-23 |
| Play-by-play | all seasons | first basket / first-to-score / first-N-minutes props only | not stored; no free route from the runner was found (below) |
| Tip times 2023-24 | 1 history season | little | |

The owner is not needed for any of these unless the existing proxy-based scrapers fail.

## 4. Source blocked
cdn.nba.com liveData boxscore returned HTTP 403 to the GitHub runner on all 5 probe games (run 51503082138, plain HTTPS). No workaround was attempted (no proxy, no browser impersonation). The CDN parser in `nba/research_x2_raw_backfill.py` passed only a synthetic one-period test; it is uncertified on real games.

## 5. Sizes
Database 84,213 MB at the start of this task, 84,219 MB after (other agents were also writing). New: nba_research.x2_raw_player_period, 5.4 MB. No other table created, nothing modified or deleted.

## 6. Note for the baseline
Q2 and Q3 raw data exist for every season. The missing Q2/Q3 props in baseline_history are a model-build choice, not a raw-data gap.
