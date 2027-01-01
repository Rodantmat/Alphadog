# LL0 monthly coefficient roll-forward log

## 2027-01 (run 2027-01-01 ~05:31 PT, scheduled task)
- Run 1 (nba-research-run.yml, id 53145611480): FAILED. research_bm_build.py queried nba_score.baseline_history_v2, which no longer exists (table was renamed to nba_score.baseline_history; the old baseline_history_v2_* index names remain on it, same columns incl. proj_min, rate36, p_pre_ll0).
- Fix: repointed the 4 table references in nba/research_bm_build.py from baseline_history_v2 to baseline_history (commits 3c2ed3f, e93287c, a1932a5, b8c5fbb). No other logic changed.
- Run 2 (id 53146894634): SUCCESS. "BMR|written 179 rows", DONE.
- Verify: nba_score.baseline_mix_coef mo=2027-01-01 has rows for all 17 props (assists 15, blocks 15, dreb 15, fantasy_score 15, fga 15, rebounds 15, oreb 9, personal_fouls 9, points 9, pts_reb 9, steals 9, stocks 9, fgm 7, fta 7, ftm 7, reb_ast 7, threes_made 7).
- Loader file nba/baseline_mix_props.txt: non-empty, all 17 props listed (LL0 on).
- Slate log check ('LL0 baseline mix: N rungs moved'): not done, first P2B slate of the day had not run yet at this time.
- NOTE for next month: research scripts elsewhere may still reference baseline_history_v2; worth a repo grep.
