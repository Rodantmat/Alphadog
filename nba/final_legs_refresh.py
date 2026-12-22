"""FINAL LEGS REFRESH v1 (additive, 2026-12-22).

Grades live board legs (nba_score.board_roi, dates after the frozen legs_graded cut-off 2026-12-16) against
nba_stats.player_game_log into the NEW table nba_research.legs_graded_live (same columns as nba_research.legs_graded
plus voided / void_reason / stat_value / is_playin / is_playoff / board_built_at / graded_at).
Grading rules are EXACTLY nba/final_slips_build.py grade(): props points, rebounds, assists, reb_ast, oreb, threes_made,
pra, pts_reb, pts_ast, stocks, steals, blocks, turnovers; no game row -> void; stat == line -> void (push);
Over wins on stat > line, anything else wins on stat < line; unsupported prop or NULL stat -> not graded (row not written).
Only writes its own table. Idempotent upsert on (game_date, app, player_id, prop, line, side, line_type).

env: MODE=refresh (default; re-grades last LOOKBACK days + any missing date) | backfill (every date from FROM)
     DATE=YYYY-MM-DD (single date, any mode) FROM=2026-12-17 LOOKBACK=3 DRY=1
"""
import os, sys, datetime
import psycopg

MODE = os.environ.get("MODE", "refresh")
START = datetime.date.fromisoformat(os.environ.get("FROM", "2026-12-17"))   # first live date after legs_graded ends (2026-12-16)
LOOKBACK = int(os.environ.get("LOOKBACK", "3"))
PLAYIN0, PLAYOFF0 = datetime.date(2027, 4, 13), datetime.date(2027, 4, 17)  # 2026-27: play-in Apr 13-16, playoffs from Apr 17 (regular season ends Apr 11)

DDL = """CREATE TABLE IF NOT EXISTS nba_research.legs_graded_live(
    game_date date NOT NULL, app text NOT NULL, player_id text NOT NULL, prop text NOT NULL, line numeric NOT NULL,
    side text NOT NULL, line_type text NOT NULL,
    hit_prob double precision, score_certified double precision, hit_rate_est double precision, hit_rate_d double precision,
    roi double precision, roi_floor double precision, score_roi double precision, breakeven double precision,
    mult double precision, sample_n double precision, won integer,
    voided boolean NOT NULL DEFAULT false, void_reason text, stat_value numeric,
    is_playin boolean NOT NULL DEFAULT false, is_playoff boolean NOT NULL DEFAULT false,
    board_built_at timestamptz, graded_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (game_date, app, player_id, prop, line, side, line_type))"""

UPSERT = """
WITH b AS (
  SELECT DISTINCT ON (app, player_id, prop, line, side, line_type) *
  FROM nba_score.board_roi WHERE game_date = %(d)s
  ORDER BY app, player_id, prop, line, side, line_type, built_at DESC NULLS LAST),
p AS (
  SELECT DISTINCT ON (replace(player_id,'nba_','')) replace(player_id,'nba_','') pid, pts, reb, ast, oreb, fg3m, stl, blk, tov
  FROM nba_stats.player_game_log WHERE game_date = %(d)s ORDER BY replace(player_id,'nba_',''), updated_at DESC),
g AS (
  SELECT b.*, (p.pid IS NOT NULL) AS has_row,
    CASE b.prop WHEN 'points' THEN p.pts WHEN 'rebounds' THEN p.reb WHEN 'assists' THEN p.ast
      WHEN 'reb_ast' THEN coalesce(p.reb,0)+coalesce(p.ast,0) WHEN 'oreb' THEN p.oreb WHEN 'threes_made' THEN p.fg3m
      WHEN 'pra' THEN coalesce(p.pts,0)+coalesce(p.reb,0)+coalesce(p.ast,0)
      WHEN 'pts_reb' THEN coalesce(p.pts,0)+coalesce(p.reb,0) WHEN 'pts_ast' THEN coalesce(p.pts,0)+coalesce(p.ast,0)
      WHEN 'stocks' THEN coalesce(p.stl,0)+coalesce(p.blk,0) WHEN 'steals' THEN p.stl WHEN 'blocks' THEN p.blk
      WHEN 'turnovers' THEN p.tov END AS v
  FROM b LEFT JOIN p ON p.pid = replace(b.player_id,'nba_','')
  WHERE b.prop IN ('points','rebounds','assists','reb_ast','oreb','threes_made','pra','pts_reb','pts_ast','stocks','steals','blocks','turnovers'))
INSERT INTO nba_research.legs_graded_live(game_date, app, player_id, prop, line, side, line_type, hit_prob, score_certified,
  hit_rate_est, hit_rate_d, roi, roi_floor, score_roi, breakeven, mult, sample_n, won, voided, void_reason, stat_value,
  is_playin, is_playoff, board_built_at, graded_at)
SELECT game_date, app, player_id, prop, line, side, line_type, hit_prob, score_certified, hit_rate_est, hit_rate_d, roi, roi_floor,
  score_roi, breakeven, mult, sample_n,
  CASE WHEN NOT has_row OR v = line THEN NULL WHEN (side = 'Over' AND v > line) OR (side <> 'Over' AND v < line) THEN 1 ELSE 0 END,
  (NOT has_row OR v = line),
  CASE WHEN NOT has_row THEN 'no_game_row' WHEN v = line THEN 'push' END,
  v, game_date >= %(pi)s AND game_date < %(po)s, game_date >= %(po)s, built_at, now()
FROM g WHERE NOT has_row OR v IS NOT NULL
ON CONFLICT (game_date, app, player_id, prop, line, side, line_type) DO UPDATE SET
  hit_prob=EXCLUDED.hit_prob, score_certified=EXCLUDED.score_certified, hit_rate_est=EXCLUDED.hit_rate_est, hit_rate_d=EXCLUDED.hit_rate_d,
  roi=EXCLUDED.roi, roi_floor=EXCLUDED.roi_floor, score_roi=EXCLUDED.score_roi, breakeven=EXCLUDED.breakeven, mult=EXCLUDED.mult,
  sample_n=EXCLUDED.sample_n, won=EXCLUDED.won, voided=EXCLUDED.voided, void_reason=EXCLUDED.void_reason, stat_value=EXCLUDED.stat_value,
  is_playin=EXCLUDED.is_playin, is_playoff=EXCLUDED.is_playoff, board_built_at=EXCLUDED.board_built_at, graded_at=now()"""


def targets(conn, today):
    if os.environ.get("DATE"):
        return [datetime.date.fromisoformat(os.environ["DATE"])]
    yday = today - datetime.timedelta(days=1)
    have_board = [r[0] for r in conn.execute("select distinct game_date from nba_score.board_roi where game_date>=%s and game_date<=%s order by 1", (START, yday))]
    if MODE == "backfill":
        return have_board
    done = {r[0] for r in conn.execute("select distinct game_date from nba_research.legs_graded_live")}
    cut = yday - datetime.timedelta(days=LOOKBACK - 1)   # re-grade the last LOOKBACK days: late game-log rows fix earlier no_game_row voids
    return [d for d in have_board if d not in done or d >= cut]


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = 0")
    conn.execute(DDL)
    today = conn.execute("select (now() at time zone 'America/Los_Angeles')::date").fetchone()[0]
    for d in targets(conn, today):
        if d >= today: print(f"LIVEGRADE|{d}|skip (not finished, date >= today PT)"); continue
        nlog = conn.execute("select count(*) from nba_stats.player_game_log where game_date=%s", (d,)).fetchone()[0]
        nb = conn.execute("select count(*) from nba_score.board_roi where game_date=%s", (d,)).fetchone()[0]
        if nlog == 0: print(f"LIVEGRADE|{d}|skip (no player_game_log rows yet; board_rows={nb})"); continue
        if os.environ.get("DRY"): print(f"LIVEGRADE|{d}|dry log_rows={nlog} board_rows={nb}"); continue
        cur = conn.execute(UPSERT, dict(d=d, pi=PLAYIN0, po=PLAYOFF0))
        s = conn.execute("""select count(*), count(*) filter (where won=1), count(*) filter (where voided) from nba_research.legs_graded_live where game_date=%s""", (d,)).fetchone()
        print(f"LIVEGRADE|{d}|upserted={cur.rowcount}|rows={s[0]}|won={s[1]}|voided={s[2]}|log_rows={nlog}|board_rows={nb}")


if __name__ == "__main__":
    main()
