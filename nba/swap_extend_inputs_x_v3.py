"""Backfill nba_score.board_std_line and nba_score.cal_truth for the 18 extra props (additive, idempotent). Env: EX_FROM (default 2024-10-22), EX_TO (default board_scored max), EX_CHUNK (days, default 7). Prints EXX| lines."""
import os, sys, datetime as dt, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_inputs_x_v3 as X
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.autocommit = False
conn.execute("SET statement_timeout = 0")
a = dt.date.fromisoformat(os.environ.get("EX_FROM", "2024-10-22"))
b = dt.date.fromisoformat(os.environ["EX_TO"]) if os.environ.get("EX_TO") else conn.execute("SELECT max(game_date) FROM nba_score.board_scored").fetchone()[0]
CH = int(os.environ.get("EX_CHUNK", "7"))
tot = 0
while a <= b:
    e = min(a + dt.timedelta(days=CH - 1), b)
    for t in range(4):
        try:
            n = X.extend_std_lines(conn, a, e); break
        except Exception as ex:
            print(f"EXX|retry|{a}|{type(ex).__name__}", flush=True)
            try: conn.close()
            except Exception: pass
            conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    else:
        raise SystemExit("std line chunk failed")
    tot += n; print(f"EXX|std_line|{a}..{e}|{n:,}", flush=True)
    a = e + dt.timedelta(days=1)
print(f"EXX|std_line TOTAL {tot:,}", flush=True)
lo = dt.date.fromisoformat(os.environ.get("EX_FROM", "2024-10-22")) - dt.timedelta(days=1)
hi = conn.execute("SELECT max(game_date) FROM nba_market.board_outcomes").fetchone()[0]
n = X.extend_cal_truth(conn, lo, hi)
print(f"EXX|cal_truth|{lo}..{hi}|{n:,}", flush=True)
for r in conn.execute("SELECT prop, count(*), count(DISTINCT game_date) FROM nba_score.cal_truth WHERE prop = ANY(%s) GROUP BY 1 ORDER BY 2 DESC", (X.PROPS_X,)).fetchall():
    print(f"EXX|truth_by_prop|{r[0]}|{r[1]:,}|days={r[2]}", flush=True)
for r in conn.execute("SELECT prop, count(*) FROM nba_score.board_std_line WHERE prop = ANY(%s) GROUP BY 1 ORDER BY 2 DESC", (X.PROPS_X,)).fetchall():
    print(f"EXX|std_by_prop|{r[0]}|{r[1]:,}", flush=True)
print("EXX|DONE", flush=True)
