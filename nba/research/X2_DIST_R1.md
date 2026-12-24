# X2 DIST R1: which outcome distribution per stat (research only, 2026-12-24)

## PRE-REGISTRATION (committed after the dev/validation run 51643580932, BEFORE the 2026-27 read)
The dev run loaded no game after 2026-06-30. Script `nba/research_x2_dist.py`, workflow `nba-research-run.yml`, `STAGE=dev` then `STAGE=final`.
- Cut-off: pooled parameters for month M use games before the first day of M; player multipliers use games before the slate date.
- Development 2024-11-01..2026-01-31, validation 2026-02-01..06-30. Choice = lowest box-score CRPS on development, per stat.
- Stored in `nba_research.x2_dist_choice`; the final run reads it from there.

| choice | stats |
|---|---|
| base (current: NB or gamma + map) | pts, fgm, fta, ftm, pf, pra, pr, pa, ra, fantasy, pts_q1, ast_q1, fg3m_q1, fg3m_h1 |
| base_raw (current without the map) | reb, ast, fg3m, fg3a, dreb, stocks |
| mix (minutes mixture) | stl, blk, dunks |
| mix_gap (mixture split by strength gap) | tov, oreb |
| blend (half current, half calibrated mixture) | fga, fg2a, fg2m, reb_q1, reb_h1, ast_h1 |
| nbcal (NB with power-law variance + map) | pra_q1, pra_h1 |
| zinb (zero-inflated NB) | pts_h1 |

Stated in advance for 2026-27:
1. Primary comparison: `chosen` against `base`, on box scores and on regular lines. Secondary: `mix`, `mixcal`, `blend`.
2. Expected result from development and validation: full-game differences under 0.1% of CRPS (no practical gain); small gain on first-quarter and
   first-half props; no change in calibration slope against posted lines; no dependable change in top-10 / top-20 Under hit rate.
3. A ranking gain counts only if its day-clustered 95% interval excludes zero in 2026-27 for the same app and list size as before; about 80 family-by-list
   cells are read per period, so a few such intervals are expected by chance.
