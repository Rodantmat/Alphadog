"""Build nba_score.cal_truth (one row per graded leg: game_date, player_id, our prop name, line, side, won) from board_outcomes, month by month."""
import os, psycopg, datetime as dt
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = conn.cursor()
cur.execute("CREATE TABLE IF NOT EXISTS nba_score.cal_truth (game_date date NOT NULL, player_id text NOT NULL, prop text NOT NULL, line numeric NOT NULL, side text NOT NULL, won smallint NOT NULL, PRIMARY KEY (game_date, player_id, prop, line, side))")
cur.execute("DROP TABLE IF EXISTS nba_score._cal_pmap"); cur.execute("CREATE UNLOGGED TABLE nba_score._cal_pmap AS SELECT p.player, m.player_id::text player_id FROM (SELECT DISTINCT player FROM nba_market.board_outcomes) p JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(p.player)"); cur.execute("CREATE INDEX ON nba_score._cal_pmap(player)"); cur.execute("SELECT count(*) FROM nba_score._cal_pmap"); print("TRUTH|pmap", cur.fetchone(), flush=True)
SQL = """INSERT INTO nba_score.cal_truth SELECT o.game_date, pm.player_id, CASE replace(replace(o.market_key,'player_',''),'_alternate','')
 WHEN 'threes' THEN 'threes_made' WHEN 'points_rebounds_assists' THEN 'pra' WHEN 'points_rebounds' THEN 'pts_reb' WHEN 'points_assists' THEN 'pts_ast'
 WHEN 'rebounds_assists' THEN 'reb_ast' WHEN 'blocks_steals' THEN 'stocks' ELSE replace(replace(o.market_key,'player_',''),'_alternate','') END,
 o.line, o.side, max(CASE WHEN o.side IN ('Over','Yes') THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END)
 FROM nba_market.board_outcomes o JOIN nba_score._cal_pmap pm ON pm.player = o.player
 WHERE o.leg_result IN ('over_win','under_win') AND o.game_date >= %s AND o.game_date < %s GROUP BY 1,2,3,4,5 ON CONFLICT DO NOTHING"""
d = dt.date(2024, 10, 1)
while d < dt.date(2026, 12, 2):
    n = (d.replace(day=1) + dt.timedelta(days=32)).replace(day=1)
    cur.execute(SQL, (d, n)); print(f"TRUTH|{d}|{cur.rowcount:,}", flush=True); d = n
cur.execute("SELECT count(*), min(game_date), max(game_date) FROM nba_score.cal_truth"); print("TRUTH|DONE|", cur.fetchone()); cur.execute("DROP TABLE nba_score._cal_pmap")
