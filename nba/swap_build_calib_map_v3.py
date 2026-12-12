"""Build nba_score.calib_map_v3 (formula cmap3): one set of hierarchical cells per Monday as-of date, fitted ONLY from cal_truth labels with game_date < as_of_date,
over ALL props in nba/calib_map_v3.py FAM (12 original + 18 others). Same loader/rules as swap_build_calib_map_v2. Idempotent (CB_REDO=1 refits).
Env: CB_FROM (2024-10-22), CB_TO (today), CB_REDO, CB_SET_FROM."""
import os, sys, json, time, datetime as dt, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
if os.environ.get("CMAP_TWIN") == "1":   # fit the cmap3 TWIN (calib_map_v3_v2) from the parallel store (board_scored_v2), as the replays read it
    import store_redirect
    store_redirect.activate()
import calib_map_v3 as C
A = os.environ.get("CB_FROM", "2024-10-22"); B = os.environ.get("CB_TO", str(dt.date.today())); REDO = os.environ.get("CB_REDO", "") == "1"
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = conn.cursor()
cur.execute("""CREATE TABLE IF NOT EXISTS nba_score.calib_map_v3 (as_of_date date NOT NULL, level smallint NOT NULL, cell_key text NOT NULL, theta double precision[] NOT NULL,
 n_train integer NOT NULL, k double precision NOT NULL, formula_version text NOT NULL, built_at timestamptz NOT NULL DEFAULT now(), PRIMARY KEY (as_of_date, level, cell_key))""")
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM {BS} b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
BS = os.environ.get("CB_BS", "nba_score.board_scored")
if BS not in ("nba_score.board_scored", "nba_score.board_scored_v2"):
    raise SystemExit(f"REFUSED: CB_BS {BS!r}")
SQL = SQL.replace("{BS}", BS)
if not REDO:
    cur.execute("SELECT 1 FROM nba_score.calib_map_v3 WHERE as_of_date=%s AND formula_version=%s LIMIT 1", (C.asof_for(dt.date.fromisoformat(B)), C.FORMULA_VERSION))
    if cur.fetchone():
        print(f"CB|up_to_date|as_of={C.asof_for(dt.date.fromisoformat(B))} exists", flush=True); sys.exit(0)
parts = []; _chunks = []
for _per in pd.period_range(A, B, freq="M"):
    _s = max(pd.Timestamp(A), _per.start_time).date(); _e = min(pd.Timestamp(B), _per.end_time).date()
    while _s <= _e:
        _chunks.append((_s, min(_e, _s + dt.timedelta(days=9)))); _s = _s + dt.timedelta(days=10)
for per in _chunks:
    lo, hi = per
    for _try in range(4):
        try:
            p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except (psycopg.errors.AdminShutdown, psycopg.OperationalError) as _e:
            print(f"CB|retry|{per}|{_try}|{str(_e)[:80]}", flush=True)
            time.sleep(20 * (_try + 1))
            conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); cur = conn.cursor()
    else:
        raise SystemExit(f"CB|FAILED load {per}")
    if os.environ.get("CB_STAGE") == "1":   # twin only: back-season PERIOD legs that never had a board (research_period_stage.py); board rows win
        _st = pd.read_sql("SELECT game_date, prop, side, baseline_hp::float8 hp, line::float8 line, l0::float8 l0, won, player_id FROM nba_score.period_calib_stage WHERE game_date BETWEEN %s AND %s", conn, params=(lo, hi))
        if len(_st):
            if len(p_):
                _k = set(zip(pd.to_datetime(p_.game_date), p_.prop))   # board covers this (date, label): its rows win, stage skipped for the whole slate
                _st = _st[[(k not in _k) for k in zip(pd.to_datetime(_st.game_date), _st.prop)]]
            _st = _st.drop(columns=["player_id"])[list(p_.columns)] if len(p_) else _st.drop(columns=["player_id"])
            p_ = pd.concat([p_, _st], ignore_index=True) if len(p_) else _st
    if len(p_): parts.append(p_)
    print(f"CB|load|{per}|{len(p_):,}", flush=True)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
print("CB|legs_by_prop|" + ",".join(f"{k}={v}" for k, v in df.prop.value_counts().items()), flush=True)
df["gd"] = pd.to_datetime(df.game_date)
cur.execute("SELECT DISTINCT as_of_date FROM nba_score.calib_map_v3 WHERE formula_version=%s", (C.FORMULA_VERSION,)); have = {r[0] for r in cur.fetchall()}
SA = os.environ.get("CB_SET_FROM", A)
d = C.asof_for(SA) + dt.timedelta(days=7); end = dt.date.fromisoformat(B); made = 0
while d <= end:
    n_tr = int((df.gd < pd.Timestamp(d)).sum())
    if n_tr >= C.MIN_TRAIN and (REDO or d not in have):
        t0 = time.time()
        cells = C.fit_asof(df, d)
        rows = [(d, lv, json.dumps(list(key)), [float(x) for x in th], int(n), float(C.KS[lv]), C.FORMULA_VERSION) for (lv, key), (th, n) in sorted(cells.items(), key=lambda kv: (kv[0][0], str(kv[0][1])))]
        with conn.transaction():
            cur.execute("DELETE FROM nba_score.calib_map_v3 WHERE as_of_date=%s AND formula_version=%s", (d, C.FORMULA_VERSION))
            cur.executemany("INSERT INTO nba_score.calib_map_v3 (as_of_date, level, cell_key, theta, n_train, k, formula_version) VALUES (%s,%s,%s,%s,%s,%s,%s)", rows)
        made += 1; print(f"CB|set|{d}|train={n_tr:,}|cells={len(cells)}|{time.time()-t0:.0f}s", flush=True)
    d += dt.timedelta(days=7)
cur.execute("DELETE FROM nba_score.calib_map_v3 WHERE formula_version=%s AND as_of_date > %s", (C.FORMULA_VERSION, end)); print("CB|dropped_future_sets|", cur.rowcount)
cur.execute("SELECT count(*), count(DISTINCT as_of_date), min(as_of_date), max(as_of_date) FROM nba_score.calib_map_v3"); print("CB|DONE|new_sets=", made, cur.fetchone())
