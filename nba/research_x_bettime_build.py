#!/usr/bin/env python3
"""RESEARCH (writes only nba_research.x_bettime_*): bet-time leg table for all apps and seasons (SEASON_BAR_P6).
A board_roi leg is bet-time (ok) when: its player/prop/line/side is in the app's decision-window snapshot taken before that game's tip
(closing-only rows drop), the game tips after 13:15 PT (the P3 run can bet it) and the player is not Out/Doubtful on the last injury report
<= 16:15 ET. Underdog multiplier = 1.7857 x the window modifier. PrizePicks has no stored price (modelled multiplier kept).
The estimates (hit_rate_est etc.) are still the 12-16 rebuild for dates before 12-17. Env: D0 D1 WORKERS."""
import os, sys, time, datetime as dt
from concurrent.futures import ThreadPoolExecutor
import psycopg

URL = os.environ["DATABASE_URL"]
def conn():
    c = psycopg.connect(URL, autocommit=True); c.execute("SET statement_timeout = 0")
    c.execute("SET enable_nestloop = off"); c.execute("SET work_mem = '128MB'"); return c   # CTE row estimates of 1 gave nested loops (minutes per day)

LG = "game_date,app,player_id,prop,line,side,line_type,hit_prob,score_certified,hit_rate_est,hit_rate_d,roi,roi_floor,score_roi,breakeven,mult,sample_n".split(",")
MK = [("points","points"),("rebounds","rebounds"),("assists","assists"),("threes","threes_made"),("blocks","blocks"),("steals","steals"),("turnovers","turnovers"),
      ("points_rebounds_assists","pra"),("points_rebounds","pts_reb"),("points_assists","pts_ast"),("rebounds_assists","reb_ast"),("blocks_steals","stocks"),
      ("double_double","double_double"),("to_record_a_double_double","double_double"),("triple_double","triple_double"),("to_record_a_triple_double","triple_double"),
      ("fantasy_points","fantasy_score"),("ftm","ftm"),("fga","fga"),("fgm","fgm"),("fta","fta"),("threes_attempted","fg3a"),("oreb","oreb"),("dreb","dreb"),("personal_fouls","personal_fouls"),
      ("two_pointers_made","two_pointers_made"),("two_pointers_attempted","two_pointers_attempted"),("two_pointers_attempts","two_pointers_attempted"),("dunks","dunks"),
      ("quarters_with_3+_points","quarters_3p_points"),("quarters_with_5+_points","quarters_5p_points"),("pra_h1","pra_h1"),("1h_pts_+_rebs_+_asts","pra_h1"),("pra_q1","pra_q1"),("1q_pts_+_rebs_+_asts","pra_q1")]
for p, q in (("points","points"),("rebounds","rebounds"),("assists","assists"),("threes","threes_made")):
    for per in ("q1","q4","h1","h2"): MK.append((f"{p}_{per}", f"{q}_{per}"))
VALS = ",".join(f"('player_{a}','{b}')" for a, b in MK)

SQL = f"""
INSERT INTO nba_research.x_bettime_legs ({",".join(LG)}, won, player, mult_stored, in_window, pre_tip, early_tip, out_at_cut, price_checked, ok, voided, is_playin, is_playoff, board_built_at, built_at)
WITH br AS MATERIALIZED (SELECT * FROM nba_score.board_roi WHERE game_date = %(d)s),
bs AS MATERIALIZED (SELECT app, player_id, prop, line, side, player, game_id, nba_ref.norm_name(player) np FROM nba_score.board_scored WHERE game_date = %(d)s),
mk(mk, prop) AS (VALUES {VALS}),
w0 AS MATERIALIZED (SELECT CASE WHEN s.bookmaker LIKE 'betr%%' THEN 'betr' ELSE s.bookmaker END app, s.player, mk.prop, s.line, lower(s.side) side, s.multiplier::float8 mult, s.snapshot_ts, s.commence_time
   FROM nba_market.board_snapshots s JOIN mk ON mk.mk = replace(replace(s.market_key, '_alternate', ''), '_promo', '')
   WHERE s.game_date = %(d)s AND s.snapshot_label = 'window' AND s.line IS NOT NULL),
nn AS MATERIALIZED (SELECT player, nba_ref.norm_name(player) np FROM (SELECT DISTINCT player FROM w0) z),
w AS MATERIALIZED (SELECT DISTINCT ON (w0.app, nn.np, w0.prop, w0.line, w0.side) w0.app, nn.np, w0.prop, w0.line, w0.side, w0.mult, w0.snapshot_ts, w0.commence_time
   FROM w0 JOIN nn USING (player) ORDER BY w0.app, nn.np, w0.prop, w0.line, w0.side, w0.snapshot_ts DESC, w0.mult),
inj AS MATERIALIZED (SELECT DISTINCT ON (player_name) player_name, status FROM nba_daily.injury_report_snapshots
   WHERE game_date = %(d)s AND snapshot_ts <= ((%(d)s::date + time '16:15')::timestamp AT TIME ZONE '-05:00'::interval) ORDER BY player_name, snapshot_ts DESC),
out AS MATERIALIZED (SELECT DISTINCT nba_ref.norm_name(CASE WHEN position(',' in player_name) > 0 THEN trim(split_part(player_name, ',', 2)) || ' ' || trim(split_part(player_name, ',', 1)) ELSE player_name END) np
   FROM inj WHERE lower(status) IN ('out', 'doubtful')),
tip AS MATERIALIZED (SELECT game_id::text gid, min(game_datetime_utc) t FROM nba_calendar.games WHERE game_date = %(d)s GROUP BY 1),
lv AS MATERIALIZED (SELECT app, player_id, prop, line, side, won, voided, is_playin, is_playoff, board_built_at FROM nba_research.legs_graded_live WHERE game_date = %(d)s),
ct AS MATERIALIZED (SELECT player_id, prop, line, side, won FROM nba_score.cal_truth WHERE game_date = %(d)s),
j AS (
  SELECT br.*, COALESCE(lv.won, t.won) w_, bs.player pl, w.mult wm, (w.np IS NOT NULL) inw,
         (w.np IS NOT NULL AND w.snapshot_ts < COALESCE(tip.t, w.commence_time, 'infinity')) pre,
         COALESCE(COALESCE(tip.t, w.commence_time) <= ((%(d)s::date + time '13:15') AT TIME ZONE 'America/Los_Angeles'), false) early,
         (o.np IS NOT NULL) isout, lv.voided, lv.is_playin, lv.is_playoff, lv.board_built_at
  FROM br
  LEFT JOIN bs ON bs.app = br.app AND bs.player_id = br.player_id AND bs.prop = br.prop AND bs.line = br.line AND bs.side = br.side
  LEFT JOIN w ON w.app = br.app AND w.np = bs.np AND w.prop = br.prop AND w.line = br.line AND w.side = lower(br.side)
  LEFT JOIN out o ON o.np = bs.np
  LEFT JOIN tip ON tip.gid = bs.game_id::text
  LEFT JOIN lv ON lv.app = br.app AND lv.player_id = br.player_id AND lv.prop = br.prop AND lv.line = br.line AND lv.side = br.side
  LEFT JOIN ct t ON t.player_id = br.player_id AND t.prop = br.prop AND t.line = br.line AND t.side = br.side)
SELECT game_date, app, player_id, prop, line, side, line_type, hit_prob, score_certified, hit_rate_est, hit_rate_d, roi, roi_floor, score_roi,
  CASE WHEN app = 'underdog' AND wm > 0 THEN 1.0 / (1.785714285714286 * wm) ELSE breakeven END,
  CASE WHEN app = 'underdog' AND wm > 0 THEN 1.785714285714286 * wm ELSE mult END,
  sample_n, w_, pl, mult, inw, pre, early, isout,
  (app = 'underdog' AND COALESCE(wm, 0) > 0) OR (app IN ('sleeper','fliff')),
  (inw AND pre AND NOT early AND NOT isout), voided, is_playin, is_playoff, board_built_at, now()
FROM j
"""

def main():
    c = conn()
    resume = os.environ.get("RESUME") == "1"   # keep the days already inserted
    if not resume:
        c.execute("DROP TABLE IF EXISTS nba_research.x_bettime_legs CASCADE")
        c.execute("CREATE TABLE nba_research.x_bettime_legs AS SELECT * FROM nba_research.legs_graded LIMIT 0")
        c.execute("""ALTER TABLE nba_research.x_bettime_legs ADD COLUMN player text, ADD COLUMN mult_stored float8, ADD COLUMN in_window bool, ADD COLUMN pre_tip bool, ADD COLUMN early_tip bool,
          ADD COLUMN out_at_cut bool, ADD COLUMN price_checked bool, ADD COLUMN ok bool, ADD COLUMN voided bool, ADD COLUMN is_playin bool, ADD COLUMN is_playoff bool, ADD COLUMN board_built_at timestamptz, ADD COLUMN built_at timestamptz""")
    d0, d1 = os.environ.get("D0", "2024-10-22"), os.environ.get("D1", "2026-12-21")
    days = [r[0] for r in c.execute("select d::date from generate_series(%s::date, %s::date, '1 day') d where exists (select 1 from nba_score.board_roi where game_date = d::date) order by 1", (d0, d1))]
    if resume:
        have = {r[0] for r in c.execute("select distinct game_date from nba_research.x_bettime_legs")}
        days = [d for d in days if d not in have]
    print(f"BT|days {len(days)}", flush=True)
    def one(d):
        t = time.time()
        for a in range(3):
            try:
                with conn() as k: n = k.execute(SQL, {"d": d}).rowcount
                print(f"BT|{d}|{n}|{time.time()-t:.0f}s", flush=True); return n
            except Exception as e:
                print(f"BT|retry|{d}|{type(e).__name__}|{str(e)[:300]}", flush=True); err = e; time.sleep(5)
        raise err
    days = days[::-1]        # newest season first: interim scoring needs 26/27
    tot = one(days[0]) if days else 0     # fail fast on a schema error
    with ThreadPoolExecutor(int(os.environ.get("WORKERS", "6"))) as ex: tot += sum(ex.map(one, days[1:]))
    c.execute("CREATE INDEX x_bettime_legs_i ON nba_research.x_bettime_legs (app, game_date)")
    cols = ",".join(LG)
    c.execute(f"CREATE VIEW nba_research.x_bettime_v_lg AS SELECT {cols}, won FROM nba_research.x_bettime_legs WHERE ok AND won IS NOT NULL AND game_date <= date '2026-12-16'")
    c.execute(f"CREATE VIEW nba_research.x_bettime_v_lgl AS SELECT {cols}, won, coalesce(voided,false) voided, NULL::text void_reason, NULL::float8 stat_value, coalesce(is_playin,false) is_playin, coalesce(is_playoff,false) is_playoff, board_built_at, built_at AS graded_at FROM nba_research.x_bettime_legs WHERE ok AND game_date >= date '2026-12-17' AND (won IS NOT NULL OR voided)")
    c.execute(f"CREATE VIEW nba_research.x_bettime_v_board AS SELECT {cols}, built_at FROM nba_research.x_bettime_legs WHERE ok")
    print(f"BT|DONE|rows {tot}", flush=True)
    for r in c.execute("""select case when game_date < '2025-07-01' then '24/25' when game_date < '2026-07-01' then '25/26' when game_date < '2026-11-09' then '26/27A' else '26/27B' end s, app, line_type, count(*),
        round(100*avg(in_window::int),1), round(100*avg(early_tip::int),1), round(100*avg(out_at_cut::int),1), round(100*avg(ok::int),1),
        round(100*avg((in_window and mult_stored is not null and abs(mult - mult_stored) > 0.01)::int),2) from nba_research.x_bettime_legs group by 1,2,3 order by 2,3,1"""):
        print("BTS|" + "|".join(str(x) for x in r), flush=True)

if __name__ == "__main__": main()
