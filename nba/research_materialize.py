"""Research speed-up: materialize graded legs ONCE into scratch schema nba_research (new tables only; no production table is touched).
legs_graded : board_roi JOIN cal_truth (the join that made every engine load for hours under contention)
trail_day   : cal_truth aggregated per (day, player, prop, side) used by the trailing ranks
Re-runnable: drops and rebuilds only nba_research.* tables."""
import os, time, psycopg
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
conn.execute("SET statement_timeout = 0")
conn.execute("CREATE SCHEMA IF NOT EXISTS nba_research")
conn.execute("DROP TABLE IF EXISTS nba_research.legs_graded")
log("build legs_graded")
conn.execute("""CREATE TABLE nba_research.legs_graded AS
SELECT r.game_date, r.app, r.player_id, r.prop, r.line, r.side, r.line_type, r.hit_prob, r.score_certified, r.hit_rate_est, r.hit_rate_d,
       r.roi, r.roi_floor, r.score_roi, r.breakeven, r.mult, r.sample_n, t.won::int AS won
FROM nba_score.board_roi r JOIN nba_score.cal_truth t
  ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.mult IS NOT NULL AND t.won IS NOT NULL""")
conn.execute("CREATE INDEX ON nba_research.legs_graded (app, game_date)")
conn.execute("ANALYZE nba_research.legs_graded")
log("legs_graded rows: %s" % conn.execute("SELECT count(*) FROM nba_research.legs_graded").fetchone()[0])
conn.execute("DROP TABLE IF EXISTS nba_research.trail_day")
log("build trail_day")
conn.execute("""CREATE TABLE nba_research.trail_day AS
SELECT game_date, player_id::text AS player_id, prop, side, avg(won::int)::float8 AS w
FROM nba_score.cal_truth WHERE won IS NOT NULL GROUP BY 1,2,3,4""")
conn.execute("CREATE INDEX ON nba_research.trail_day (game_date)")
conn.execute("ANALYZE nba_research.trail_day")
log("trail_day rows: %s" % conn.execute("SELECT count(*) FROM nba_research.trail_day").fetchone()[0])
log("done")
