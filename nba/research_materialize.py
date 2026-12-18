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
conn.execute("SET max_parallel_workers_per_gather = 0")
conn.execute("""CREATE TABLE nba_research.legs_graded (game_date date, app text, player_id text, prop text, line numeric, side text, line_type text, hit_prob float8, score_certified float8, hit_rate_est float8, hit_rate_d float8, roi float8, roi_floor float8, score_roi float8, breakeven float8, mult float8, sample_n float8, won int)""")
for app in ("underdog","prizepicks","sleeper","fliff","betr"):
    for lo, hi in (("2024-01-01","2025-07-01"),("2025-07-01","2026-07-01"),("2026-07-01","2027-07-01")):
        conn.execute("""INSERT INTO nba_research.legs_graded
SELECT r.game_date, r.app, r.player_id, r.prop, r.line, r.side, r.line_type, r.hit_prob, r.score_certified, r.hit_rate_est, r.hit_rate_d,
       r.roi, r.roi_floor, r.score_roi, r.breakeven, r.mult, r.sample_n, t.won::int
FROM nba_score.board_roi r JOIN nba_score.cal_truth t
  ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.app=%s AND r.game_date>=%s AND r.game_date<%s AND r.mult IS NOT NULL AND t.won IS NOT NULL""", (app, lo, hi))
        log(f"{app} {lo} done")
conn.execute("CREATE INDEX ON nba_research.legs_graded (app, game_date)")
conn.execute("ANALYZE nba_research.legs_graded")
log("legs_graded rows: %s" % conn.execute("SELECT count(*) FROM nba_research.legs_graded").fetchone()[0])
conn.execute("DROP TABLE IF EXISTS nba_research.trail_day")
log("build trail_day")
conn.execute("CREATE TABLE nba_research.trail_day (game_date date, player_id text, prop text, side text, w float8)")
for lo, hi in (("2024-01-01","2025-01-01"),("2025-01-01","2025-07-01"),("2025-07-01","2026-01-01"),("2026-01-01","2026-07-01"),("2026-07-01","2027-07-01")):
    conn.execute("""INSERT INTO nba_research.trail_day SELECT game_date, player_id::text, prop, side, avg(won::int)::float8
FROM nba_score.cal_truth WHERE won IS NOT NULL AND game_date>=%s AND game_date<%s GROUP BY 1,2,3,4""", (lo, hi))
    log(f"trail_day {lo} done")
conn.execute("CREATE INDEX ON nba_research.trail_day (game_date)")
conn.execute("ANALYZE nba_research.trail_day")
log("trail_day rows: %s" % conn.execute("SELECT count(*) FROM nba_research.trail_day").fetchone()[0])
log("done")
