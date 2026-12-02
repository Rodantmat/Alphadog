"""Range worker for cal_truth (uses existing nba_score._cal_pmap). Env TR_FROM, TR_TO (YYYY-MM-DD)."""
import os, psycopg, datetime as dt
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = conn.cursor()
SQL = """INSERT INTO nba_score.cal_truth SELECT o.game_date, pm.player_id, CASE replace(replace(o.market_key,'player_',''),'_alternate','')
 WHEN 'threes' THEN 'threes_made' WHEN 'points_rebounds_assists' THEN 'pra' WHEN 'points_rebounds' THEN 'pts_reb' WHEN 'points_assists' THEN 'pts_ast'
 WHEN 'rebounds_assists' THEN 'reb_ast' WHEN 'blocks_steals' THEN 'stocks' ELSE replace(replace(o.market_key,'player_',''),'_alternate','') END,
 o.line, o.side, max(CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END)
 FROM nba_market.board_outcomes o JOIN nba_score._cal_pmap pm ON pm.player = o.player
 WHERE o.leg_result IN ('over_win','under_win') AND o.game_date >= %s AND o.game_date < %s GROUP BY 1,2,3,4,5 ON CONFLICT DO NOTHING"""
d = dt.date.fromisoformat(os.environ["TR_FROM"]); E = dt.date.fromisoformat(os.environ["TR_TO"])
while d < E:
    n = (d.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    cur.execute(SQL, (d, min(n, E))); print(f"TRUTH|{d}|{cur.rowcount:,}", flush=True); d = n
print("TRUTH|RANGE_DONE")
