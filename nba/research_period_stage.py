"""Stage back-season PERIOD calibration rows (no board existed for them, so board_scored_v2 has none).
Builds nba_score.period_calib_stage (twin-only, research): one row per (game_date, player_id, label, line, side) with
baseline_hp = baseline_history_v2.p_more (Over) / p_less (Under) at ladder |offset|<=PS_MAXOFF, l0 = synthetic standard line =
the ladder rung whose p_more is nearest .5 (lower line on ties), won = box truth from nba_score.cal_truth (period labels).
Rows already present in board_scored_v2 are excluded at read time by the builder (board wins).
Env: PS_FROM (2024-11-01) PS_TO (2026-12-09) PS_MAXOFF (2) PS_WRITE (1 to write; else dry-run counts).
Prints PS| lines."""
import os, psycopg
FROM = os.environ.get("PS_FROM", "2024-11-01"); TO = os.environ.get("PS_TO", "2026-12-09")
MAXOFF = int(os.environ.get("PS_MAXOFF", "2")); WRITE = os.environ.get("PS_WRITE", "0") == "1"
# synthetic standard line: the rung whose p_more is nearest a pseudo-random target in [TLO, THI] (hash of date/player/prop/period), NOT nearest .5:
# picking by p~.5 truncated the baseline-p range inside the line-offset-0 cell and wrecked the slope (2026-12-12). Default band matches 26-27 board (mean .435 sd .15).
TLO = float(os.environ.get("PS_TLO", "0.17")); THI = float(os.environ.get("PS_THI", "0.70"))
con = psycopg.connect(os.environ["DATABASE_URL"]); cur = con.cursor()
cur.execute("""CREATE TABLE IF NOT EXISTS nba_score.period_calib_stage (
 game_date date NOT NULL, player_id text NOT NULL, prop text NOT NULL, line numeric NOT NULL, side text NOT NULL,
 baseline_hp double precision NOT NULL, l0 numeric NOT NULL, won smallint NOT NULL, built_at timestamptz NOT NULL DEFAULT now(),
 PRIMARY KEY (game_date, player_id, prop, line, side))""")
con.commit()
SQL = """
WITH r AS (
  SELECT h.game_date, h.player_id::text pid, h.prop || '_' || lower(h.period) label, h.line, h.p_more, h.p_less, h.ladder_offset,
         row_number() OVER (PARTITION BY h.game_date, h.player_id, h.prop, h.period
           ORDER BY abs(h.p_more - (%s + (%s - %s) * ((abs(hashtext(h.game_date::text || h.player_id::text || h.prop || h.period)) %% 10000) / 10000.0))), h.line) rk
  FROM nba_score.baseline_history_v2 h
  WHERE h.period IN ('Q1','Q4','H1','H2') AND h.prop IN ('points','rebounds','assists','threes_made')
    AND h.game_date BETWEEN %s AND %s AND (h.line * 2) %% 2 = 1),
s AS (SELECT game_date, pid, label, line l0 FROM r WHERE rk = 1),
x AS (SELECT r.game_date, r.pid, r.label, r.line, s.l0, 'Over' side, r.p_more::float8 hp FROM r JOIN s USING (game_date, pid, label) WHERE abs(r.line - s.l0) <= %s
      UNION ALL
      SELECT r.game_date, r.pid, r.label, r.line, s.l0, 'Under', r.p_less::float8 FROM r JOIN s USING (game_date, pid, label) WHERE abs(r.line - s.l0) <= %s)
SELECT x.game_date, x.pid, x.label, x.line, x.side, x.hp, x.l0, t.won
FROM x JOIN nba_score.cal_truth t ON t.game_date=x.game_date AND t.player_id::text=x.pid AND t.prop=x.label AND t.line=x.line AND t.side=x.side
WHERE x.hp IS NOT NULL AND x.hp > 0 AND x.hp < 1"""
if not WRITE:
    cur.execute("SELECT label, count(*) FROM (" + SQL + ") q GROUP BY 1 ORDER BY 1", (TLO, THI, TLO, FROM, TO, MAXOFF, MAXOFF))
    for r in cur.fetchall(): print(f"PS|plan|{r[0]}|{r[1]:,}", flush=True)
else:
    cur.execute("TRUNCATE nba_score.period_calib_stage")
    cur.execute("INSERT INTO nba_score.period_calib_stage (game_date, player_id, prop, line, side, baseline_hp, l0, won) "
                "SELECT game_date, pid, label, line, side, hp, l0, won FROM (" + SQL + ") q ON CONFLICT DO NOTHING", (TLO, THI, TLO, FROM, TO, MAXOFF, MAXOFF))
    print(f"PS|inserted|{cur.rowcount:,}", flush=True); con.commit()
    cur.execute("SELECT prop, count(*), min(game_date), max(game_date) FROM nba_score.period_calib_stage GROUP BY 1 ORDER BY 1")
    for r in cur.fetchall(): print(f"PS|stage|{r[0]}|{r[1]:,}|{r[2]}|{r[3]}", flush=True)
