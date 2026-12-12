"""Extend the calibration INPUT tables to the latest graded day with the SAME code/rules that built them (no hand fixes):
 1) nba_score.board_std_line  <- final_hp_board_cal.materialize_std_lines (PrizePicks main line else median across books) for days after its max up to board_scored's max
 2) nba_score.cal_truth       <- same SQL as swap_build_cal_truth.py for days after its max up to board_outcomes' max
Idempotent. Env: EX_CHUNK (days per std-line chunk, default 7). Prints EX| lines."""
import os, sys, datetime as dt, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import final_hp_board_cal as BC
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.autocommit = False
CH = int(os.environ.get("EX_CHUNK", "7"))
def one(q): return conn.execute(q).fetchone()[0]
sl, bs = one("SELECT max(game_date) FROM nba_score.board_std_line"), one("SELECT max(game_date) FROM nba_score.board_scored")
print(f"EX|std_line max={sl} board_scored max={bs}", flush=True)
a = sl + dt.timedelta(days=1)
while a <= bs:
    b = min(a + dt.timedelta(days=CH - 1), bs)
    n = BC.materialize_std_lines(conn, a, b); print(f"EX|std_line|{a}..{b}|{n:,}", flush=True); a = b + dt.timedelta(days=1)
conn.commit()
ct, bo = one("SELECT max(game_date) FROM nba_score.cal_truth"), one("SELECT max(game_date) FROM nba_market.board_outcomes")
print(f"EX|cal_truth max={ct} board_outcomes max={bo}", flush=True)
if bo > ct:
    conn.commit(); conn.autocommit = True
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS nba_score._cal_pmap"); cur.execute("CREATE UNLOGGED TABLE nba_score._cal_pmap AS SELECT p.player, m.player_id::text player_id FROM (SELECT DISTINCT player FROM nba_market.board_outcomes) p JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(p.player)"); cur.execute("CREATE INDEX ON nba_score._cal_pmap(player)")
    SQL = """INSERT INTO nba_score.cal_truth SELECT o.game_date, pm.player_id, CASE replace(replace(o.market_key,'player_',''),'_alternate','')
 WHEN 'threes' THEN 'threes_made' WHEN 'points_rebounds_assists' THEN 'pra' WHEN 'points_rebounds' THEN 'pts_reb' WHEN 'points_assists' THEN 'pts_ast'
 WHEN 'rebounds_assists' THEN 'reb_ast' WHEN 'blocks_steals' THEN 'stocks' WHEN 'two_pointers_attempts' THEN 'two_pointers_attempted' ELSE replace(replace(o.market_key,'player_',''),'_alternate','') END,
 o.line, o.side, max(CASE WHEN o.side IN ('Over','Yes') THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END)
 FROM nba_market.board_outcomes o JOIN nba_score._cal_pmap pm ON pm.player = o.player
 WHERE o.leg_result IN ('over_win','under_win') AND o.game_date > %s AND o.game_date <= %s GROUP BY 1,2,3,4,5 ON CONFLICT DO NOTHING"""
    cur.execute(SQL, (ct, bo)); print(f"EX|cal_truth|{ct}..{bo}|{cur.rowcount:,}", flush=True)
    cur.execute("DROP TABLE nba_score._cal_pmap")
print("EX|DONE", one("SELECT max(game_date) FROM nba_score.board_std_line"), one("SELECT max(game_date) FROM nba_score.cal_truth"))
