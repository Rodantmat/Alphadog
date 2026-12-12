#!/usr/bin/env python3
"""Period props: box-score truth for back-season ladder rungs -> nba_score.cal_truth (calibration training pool for the 'split' family).

Why: board_outcomes has period legs only from 2026-10-20, so the as-of period calibration starts cold in 2026-27 and 24-25 / 25-26 have no
period cells at all, although baseline_history_v2 carries full period ladders for those seasons. The truth is exact: the player's real
period stat (nba_stats.player_period_log) against the rung line (half-integer lines, no pushes).

Rows: for every baseline_history_v2 rung with period in Q1/H1/H2/Q4, prop in points/rebounds/assists/threes_made, |ladder_offset| <= PT_MAXOFF
(default 2), season in PT_SEASONS (default 2024-25,2025-26) and game_date before the first existing cal_truth day of that label: one Over and
one Under row, label = {prop}_{period lower} (points_q1, ...), won = 1/0. ON CONFLICT DO NOTHING (idempotent). Quarter-label Q4 / H2 are written
too so a future board that lists them is calibrated; labels with no board history are harmless to the as-of fit.
Env: DATABASE_URL, PT_WRITE=1 to write (default dry run: prints counts only), PT_SEASONS, PT_MAXOFF.
"""
import os

import psycopg

WRITE = os.environ.get("PT_WRITE", "0") == "1"
SEASONS = [s for s in os.environ.get("PT_SEASONS", "2024-25,2025-26").split(",") if s]
MAXOFF = int(os.environ.get("PT_MAXOFF", "2"))

SQL_BASE = """
WITH act AS (
  SELECT replace(l.season, '_', '-') AS sn, l.player_id, l.game_id,
         sum(CASE WHEN period = 1 THEN pts END) q1_pts, sum(CASE WHEN period IN (1,2) THEN pts END) h1_pts,
         sum(CASE WHEN period IN (3,4) THEN pts END) h2_pts, sum(CASE WHEN period = 4 THEN pts END) q4_pts,
         sum(CASE WHEN period = 1 THEN reb END) q1_reb, sum(CASE WHEN period IN (1,2) THEN reb END) h1_reb,
         sum(CASE WHEN period IN (3,4) THEN reb END) h2_reb, sum(CASE WHEN period = 4 THEN reb END) q4_reb,
         sum(CASE WHEN period = 1 THEN ast END) q1_ast, sum(CASE WHEN period IN (1,2) THEN ast END) h1_ast,
         sum(CASE WHEN period IN (3,4) THEN ast END) h2_ast, sum(CASE WHEN period = 4 THEN ast END) q4_ast,
         sum(CASE WHEN period = 1 THEN fg3m END) q1_3, sum(CASE WHEN period IN (1,2) THEN fg3m END) h1_3,
         sum(CASE WHEN period IN (3,4) THEN fg3m END) h2_3, sum(CASE WHEN period = 4 THEN fg3m END) q4_3
  FROM nba_stats.player_period_log l WHERE replace(l.season, '_', '-') = ANY(%(seasons)s) GROUP BY 1, 2, 3),
rung AS (
  SELECT b.game_date, b.player_id, b.prop || '_' || lower(b.period) AS label, b.line,
         CASE b.prop || '_' || b.period
           WHEN 'points_Q1' THEN a.q1_pts WHEN 'points_H1' THEN a.h1_pts WHEN 'points_H2' THEN a.h2_pts WHEN 'points_Q4' THEN a.q4_pts
           WHEN 'rebounds_Q1' THEN a.q1_reb WHEN 'rebounds_H1' THEN a.h1_reb WHEN 'rebounds_H2' THEN a.h2_reb WHEN 'rebounds_Q4' THEN a.q4_reb
           WHEN 'assists_Q1' THEN a.q1_ast WHEN 'assists_H1' THEN a.h1_ast WHEN 'assists_H2' THEN a.h2_ast WHEN 'assists_Q4' THEN a.q4_ast
           WHEN 'threes_made_Q1' THEN a.q1_3 WHEN 'threes_made_H1' THEN a.h1_3 WHEN 'threes_made_H2' THEN a.h2_3 WHEN 'threes_made_Q4' THEN a.q4_3 END AS v
  FROM nba_score.baseline_history_v2 b JOIN act a ON a.sn = b.season AND a.player_id = b.player_id AND a.game_id = b.game_id
  WHERE b.season = ANY(%(seasons)s) AND b.period IN ('Q1','H1','H2','Q4') AND abs(b.ladder_offset) <= %(maxoff)s)
"""


def main():
    prm = {"seasons": SEASONS, "maxoff": MAXOFF}
    with psycopg.connect(os.environ["DATABASE_URL"]) as con:
        r = con.execute(SQL_BASE + "SELECT label, count(*), count(v), min(game_date), max(game_date) FROM rung GROUP BY 1 ORDER BY 1", prm).fetchall()
        for x in r:
            print("PT|plan|" + "|".join(str(y) for y in x), flush=True)
        ex = con.execute("SELECT prop, count(*), min(game_date) FROM nba_score.cal_truth WHERE prop ~ '_(q1|q4|h1|h2)$' GROUP BY 1 ORDER BY 1").fetchall()
        for x in ex:
            print("PT|existing|" + "|".join(str(y) for y in x), flush=True)
        if not WRITE:
            print("PT|DRY RUN (PT_WRITE=1 to write)", flush=True)
            return
        con.commit()
        con.autocommit = True
        cur = con.cursor()
        ins = SQL_BASE + """
INSERT INTO nba_score.cal_truth
SELECT game_date, player_id, label, line, side, won FROM (
  SELECT game_date, player_id, label, line, 'Over' side, (v > line)::int won FROM rung WHERE v IS NOT NULL
  UNION ALL
  SELECT game_date, player_id, label, line, 'Under', (v < line)::int FROM rung WHERE v IS NOT NULL) t
WHERE NOT EXISTS (SELECT 1 FROM nba_score.cal_truth c WHERE c.prop = t.label AND c.game_date = t.game_date AND c.player_id = t.player_id AND c.line = t.line AND c.side = t.side)
ON CONFLICT DO NOTHING"""
        cur.execute(ins, prm)
        print(f"PT|inserted {cur.rowcount:,}", flush=True)
    print("PT|DONE", flush=True)


if __name__ == "__main__":
    main()
