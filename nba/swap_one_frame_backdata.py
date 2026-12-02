"""Swap rebuilt back data (_v2 store) into production, per NBA_ONE_FRAME_REBUILD section 7. One transaction per table.
Backs up the replaced production rows into <name>_old1130 first. SWAP_TABLES optional comma list. Idempotent: backup is created once."""
import os, sys, psycopg
FROM, TO = "2024-10-22", "2026-06-30"
SPEC = [  # (table, date column, upper-bound clause on date col)
    ("baseline_history", "game_date"), ("final_hp", "game_date"), ("final_hp_derived", "game_date"),
    ("board_scored", "game_date"), ("availability_delta", "game_date"), ("board_roi", "game_date"),
    ("ladder_calibration_asof", "as_of_date")]
only = [t for t in os.environ.get("SWAP_TABLES", "").split(",") if t]
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=False)
cur = conn.cursor()
for t, dc in SPEC:
    if only and t not in only: continue
    hi = "2026-10-20" if t == "ladder_calibration_asof" else TO
    lo = "2000-01-01" if t == "ladder_calibration_asof" else FROM
    rng = f"{dc} >= '{lo}' AND {dc} < '{hi}'" if t == "ladder_calibration_asof" else f"{dc} BETWEEN '{FROM}' AND '{TO}'"
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_score' AND table_name=%s", (t,))
    a = {r[0] for r in cur.fetchall()}
    cur.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_score' AND table_name=%s ORDER BY ordinal_position", (t + "_v2",))
    cols = [r[0] for r in cur.fetchall() if r[0] in a]
    cl = ", ".join(cols)
    cur.execute("SELECT to_regclass(%s)", (f"nba_score.{t}_old1130",))
    if cur.fetchone()[0] is None:
        cur.execute(f"CREATE TABLE nba_score.{t}_old1130 AS SELECT * FROM nba_score.{t} WHERE {rng}")
    cur.execute(f"SELECT count(*) FROM nba_score.{t}_old1130"); nb = cur.fetchone()[0]
    cur.execute(f"DELETE FROM nba_score.{t} WHERE {rng}"); nd = cur.rowcount
    cur.execute(f"INSERT INTO nba_score.{t} ({cl}) SELECT {cl} FROM nba_score.{t}_v2 WHERE {rng}"); ni = cur.rowcount
    conn.commit()
    print(f"SWAP|{t}|backup={nb:,}|deleted={nd:,}|inserted={ni:,}", flush=True)
print("SWAP|DONE")
