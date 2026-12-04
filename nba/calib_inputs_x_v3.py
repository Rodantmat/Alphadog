"""CALIBRATION INPUTS for the 18 'other' props (cmap3). ADDITIVE ONLY: never deletes or rewrites a row of nba_score.board_std_line / nba_score.cal_truth that already
exists (the 12 family props keep exactly the rows cmap1/cmap2 were fitted on). Same standard-line rule as final_hp_board_cal.std_lines() (PrizePicks main line,
else the median single main line of the other books) and the same grading as cal_truth (nba_market.board_outcomes, over_win / under_win).
Prop names are the board / baseline names (fantasy_score, fg3a, ...), market keys are the snapshot names."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import final_hp_board_cal as BC

# snapshot market_key -> board prop (main, non-alternate markets only; same convention as BC.MARKETS)
MARKETS_X = {
    "player_fantasy_points": "fantasy_score", "player_threes_attempted": "fg3a", "player_fga": "fga", "player_fgm": "fgm",
    "player_fta": "fta", "player_ftm": "ftm", "player_oreb": "oreb", "player_dreb": "dreb", "player_personal_fouls": "personal_fouls",
    "player_double_double": "double_double", "player_to_record_a_double_double": "double_double",
    "player_points_q1": "points_q1", "player_rebounds_q1": "rebounds_q1", "player_assists_q1": "assists_q1", "player_threes_q1": "threes_made_q1",
    "player_points_h1": "points_h1", "player_rebounds_h1": "rebounds_h1", "player_assists_h1": "assists_h1", "player_threes_h1": "threes_made_h1",
}
PROPS_X = sorted(set(MARKETS_X.values()))
# board_outcomes market name (market_key without 'player_' / '_alternate') -> board prop, for the graded truth
TRUTH_X = {k.replace("player_", ""): v for k, v in MARKETS_X.items()}


def extend_std_lines(conn, a, b):
    """add (never replace) the standard lines of the extra props for [a, b]; returns rows inserted"""
    conn.execute("""CREATE TABLE IF NOT EXISTS nba_score.board_std_line (game_date date, player_id text, prop text, line numeric,
                    src text, built_at timestamptz DEFAULT now(), PRIMARY KEY (game_date, player_id, prop))""")
    conn.commit()
    rows = [(d, pid, MARKETS_X[mk], line, src) for d, pid, mk, line, src in conn.execute(
        BC.STD_LINE_SQL.format(scope="b.game_date BETWEEN %(a)s AND %(b)s"), {"a": a, "b": b, "mk": list(MARKETS_X)})]
    n = 0
    with conn.cursor() as cur:
        cur.executemany("INSERT INTO nba_score.board_std_line (game_date, player_id, prop, line, src) VALUES (%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", rows)
    conn.commit()
    return len(rows)


def extend_cal_truth(conn, a, b):
    """add (never replace) graded legs of the extra props with game_date in (a, b]; idempotent"""
    cur = conn.cursor()
    cur.execute("DROP TABLE IF EXISTS nba_score._cal_pmap")
    cur.execute("CREATE UNLOGGED TABLE nba_score._cal_pmap AS SELECT p.player, m.player_id::text player_id FROM (SELECT DISTINCT player FROM nba_market.board_outcomes) p "
                "JOIN nba_ref.player_name_map m ON m.norm_name = nba_ref.norm_name(p.player)")
    cur.execute("CREATE INDEX ON nba_score._cal_pmap(player)")
    case = " ".join(f"WHEN '{k}' THEN '{v}'" for k, v in TRUTH_X.items())
    sql = f"""INSERT INTO nba_score.cal_truth SELECT o.game_date, pm.player_id,
      CASE replace(replace(o.market_key,'player_',''),'_alternate','') {case} END, o.line, o.side,
      max(CASE WHEN o.side='Over' THEN (o.leg_result='over_win')::int ELSE (o.leg_result='under_win')::int END)
      FROM nba_market.board_outcomes o JOIN nba_score._cal_pmap pm ON pm.player = o.player
      WHERE o.leg_result IN ('over_win','under_win') AND o.game_date > %s AND o.game_date <= %s
        AND replace(replace(o.market_key,'player_',''),'_alternate','') = ANY(%s) GROUP BY 1,2,3,4,5 ON CONFLICT DO NOTHING"""
    cur.execute(sql, (a, b, list(TRUTH_X)))
    n = cur.rowcount
    cur.execute("DROP TABLE nba_score._cal_pmap")
    conn.commit()
    return n
