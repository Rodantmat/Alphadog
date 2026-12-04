"""AUDIT cmap3 (read-only). T1 stored==refit: for AU_N as-of Mondays spread over the history the stored set equals a fresh fit_asof(labels < D) (max |theta diff|).
T2 no leak: the global n_train of the stored set equals the count of labelled legs with game_date < D exactly, and a refit that ADDS the legs of [D, D+7) differs (so the data would have mattered).
T3 monotone: for ALL stored sets, every cell's apply curve (pav_prob) is non-decreasing in z over |z|<=4 for d in -3..3 step .5 (violations must be 0).
T4 coverage: every prop in FAM has a cell at levels 3 in the latest set, or falls back to its family (reports which).
Prints CM3| lines."""
import os, sys, json, time, datetime as dt, numpy as np, pandas as pd, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calib_map_v3 as C
A = os.environ.get("AU_FROM", "2024-10-22"); B = os.environ.get("AU_TO", "2026-12-01"); N = int(os.environ.get("AU_N", "12"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
SQL = """SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.baseline_hp::float8 hp, b.line::float8 line, sl.line::float8 l0, t.won
FROM nba_score.board_scored b JOIN nba_score.board_std_line sl ON sl.game_date=b.game_date AND sl.player_id=b.player_id AND sl.prop=b.prop
JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.prop = ANY(%s) ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side"""
parts = []
for s in pd.date_range(A, B, freq="5D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=4), pd.Timestamp(B)).date(); p_ = None
    for t in range(6):
        try: p_ = pd.read_sql(SQL, conn, params=(lo, hi, list(C.FAM))); break
        except Exception as e:
            print(f"CM3|retry|{lo}|{type(e).__name__}", flush=True); time.sleep(10)
            try: conn.close()
            except Exception: pass
            conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    if p_ is None: raise SystemExit("load failed")
    if len(p_): parts.append(p_)
df = C.prepare(pd.concat(parts, ignore_index=True)); del parts
df["gd"] = pd.to_datetime(df.game_date)
print(f"CM3|data|{len(df):,}", flush=True)
rows = conn.execute("SELECT as_of_date, level, cell_key, theta, n_train FROM nba_score.calib_map_v3 ORDER BY as_of_date, level, cell_key").fetchall()
by = {}
for a, lv, ck, th, n in rows: by.setdefault(a, []).append((lv, ck, th, n))
sets = {a: C.cells_from_rows(v) for a, v in by.items()}
asofs = sorted(sets); print(f"CM3|sets|{len(asofs)}|{asofs[0]}..{asofs[-1]}", flush=True)
pick = [asofs[i] for i in np.linspace(0, len(asofs) - 1, N).astype(int)]
fails = 0
for D in pick:
    D_ts = pd.Timestamp(D); tr = df[df.gd < D_ts]
    cells = C.fit_asof(df, D)
    st = sets[D]; md = 0.0; miss = 0
    for k, (th, n) in cells.items():
        if k not in st: miss += 1; continue
        md = max(md, float(np.abs(th - st[k][0]).max()))
    extra = len(set(st) - set(cells))
    t1 = md < 1e-9 and miss == 0 and extra == 0
    n_ok = st[(0, ())][1] == len(tr)
    plus = df[df.gd < D_ts + pd.Timedelta(days=7)]
    th_plus = C.fit_set(plus)[(0, ())][0]; diff = float(np.abs(th_plus - st[(0, ())][0]).max())
    t2 = n_ok and diff > 1e-6
    fails += (not t1) + (not t2)
    print(f"CM3|T1|{D}|max_diff={md:.2e}|missing={miss}|extra={extra}|{'PASS' if t1 else 'FAIL'}", flush=True)
    print(f"CM3|T2|{D}|n_train={st[(0, ())][1]:,}|labels_before={len(tr):,}|n_match={n_ok}|with_future_differs_by={diff:.2e}|{'PASS' if t2 else 'FAIL'}", flush=True)
zs = np.round(np.arange(-6, 6.0001, 0.05), 4); viol_in = 0; tot = 0; worst = 0.0
for a in asofs:
    for k, (th, n) in sets[a].items():
        for dv in np.arange(-3, 3.01, 0.5):
            zz = zs; t_ = np.tile(th, (len(zz), 1)); p = C.pav_prob(t_, zz, np.full_like(zz, dv)); inr = np.abs(zz) <= 4
            dd = np.diff(p[inr]); tot += 1
            if dd.min() < -1e-12: viol_in += 1; worst = min(worst, float(dd.min()))
print(f"CM3|T3|sets={len(asofs)}|curves={tot}|violations_in_range={viol_in}|worst={worst:.2e}|{'PASS' if viol_in == 0 else 'FAIL'}", flush=True)
last = sets[asofs[-1]]
for p_ in sorted(C.FAM):
    has = [s for s in ("Over", "Under") if (3, (p_, s)) in last]
    print(f"CM3|T4|{p_}|fam={C.FAM[p_]}|prop_side_cells={len(has)}", flush=True)
print(f"CM3|DONE|fails={fails + (viol_in > 0)}", flush=True)
