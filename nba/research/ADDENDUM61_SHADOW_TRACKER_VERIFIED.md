# ADDENDUM61 - Shadow tracker (approved 2026-12-19 15:00 Bogota; parallel to production)

Design: nba/research_shadow_track.py + .github/workflows/nba-shadow-track.yml. Writes ONLY nba_research.shadow_slips (PK game_date, comp). No P1-P5 file touched.
Snapshot cron 22:15Z (17:15 Bogota) from nba_score.board_roi (UD regular), first snapshot wins (ON CONFLICT DO NOTHING), skipped if board older than 6h. Grade cron 15:00Z (10:00 Bogota) from nba_stats.player_game_log; DNP/push -> void_review.
Comps: UD_PAIR_P2, UD_F3_REB, UD_F3_RA, UD_F4_CORE, UD_F4_PRA, UD_F4_STK.

Test 2026-12-18 (forced, board_built_at 2026-12-18T21:41Z = valid pre-game): 5 rows, no duplicates, all graded hits=0, profit_ud=-1.
Independent SQL re-grade from player_game_log (all legs, both F4 quads):
- 1642863 Under reb 7.5: actual 12 -> miss
- 202699 Over pts 10.5: actual 10 -> miss
- 1641707 Over reb 3.5: actual 3 -> miss
- 1642276 Over reb_ast 11.5: actual 9 -> miss
- 1626168 Over reb 5.5: actual 4 -> miss
- 1641744 Over pra 17.5: actual 15 -> miss
Result: script grading matches SQL (0 hits everywhere). Tracker grading VERIFIED on this sample. Single losing day is not evidence about the strategy.
12-17: no composition (no UD Under.rebounds leg on board). UD_F4_STK 12-18: none (no Under.stocks leg).
First true forward snapshot: 2026-12-19 at 22:15Z.
