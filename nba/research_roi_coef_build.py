"""ROI LAYER coefficients (variant D of research_roi_layer_v3, chosen 2026-12-04): per week W (Monday) and group g = (app, line_type, side), fit on legs with game_date < W only
   logit p = a + b*z + c*zb     z = logit(hit_prob = final_hp), zb = logit(break-even price)    ridge RK toward (a,b,c) = (0,1,0).
Writes nba_score.roi_coef(asof, app, lt, side, a, b, c, n). No caps, no hand constants. Deterministic: rows sorted, coefficients rounded to 9 decimals.
Training source: nba_score.board_roi_v2 (hit_prob = final_hp and breakeven = app price do not depend on the ROI layer) joined to cal_truth.
Env: RC_FROM (first training day, default 2024-10-22), RC_TO (last Monday written, default 2026-12-07), RC_K (default 300), RC_MIN (min training legs, default 150000)."""
import os, time, numpy as np, pandas as pd, psycopg
A = os.environ.get("RC_FROM", "2024-10-22"); B = os.environ.get("RC_TO", "2026-12-07"); RK = float(os.environ.get("RC_K", "300")); MINTR = int(os.environ.get("RC_MIN", "150000"))
INCR = os.environ.get("RC_INCR") == "1"; SRC = os.environ.get("RC_SRC", "board_roi_v2")
assert SRC in ("board_roi_v2", "board_roi")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
SQL = f"""SELECT r.game_date, r.app, r.line_type, r.side, r.hit_prob::float8, r.breakeven::float8, t.won
FROM nba_score.{SRC} r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.game_date BETWEEN %s AND %s AND r.hit_prob IS NOT NULL AND r.breakeven > 0 AND r.breakeven < 1"""
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(SQL, (lo, hi)); parts.append(pd.DataFrame(c.fetchall(), columns=["gd", "app", "lt", "side", "hp", "be", "won"])); break
        except Exception as e:
            print(f"RC|retry|{lo}|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    else: raise SystemExit("load failed")
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd); df["won"] = df.won.astype("int8")
for c in ("hp", "be"): df[c] = df[c].astype("float64").clip(1e-4, 1 - 1e-4)
df["lt"] = df["lt"].fillna("na").astype(str); df["app"] = df.app.astype(str); df["side"] = df.side.astype(str)
df = df.sort_values(["gd", "app", "lt", "side", "hp", "be", "won"], kind="mergesort").reset_index(drop=True)
df["z"] = np.log(df.hp / (1 - df.hp)); df["zb"] = np.log(df.be / (1 - df.be)); df["g"] = df.app + "|" + df["lt"] + "|" + df.side
print(f"RC|data|{len(df):,}|groups={df.g.nunique()}|{df.gd.min().date()}..{df.gd.max().date()}", flush=True)
sig = lambda x: 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def fit(X, y, prior, k, it=10):
    b = prior.copy(); P = np.diag([k] * len(prior))
    for _ in range(it):
        p = sig(X @ b); g = X.T @ (y - p) - k * (b - prior); H = (X * (p * (1 - p))[:, None]).T @ X + P
        b = b + np.linalg.solve(H, g)
    return b


with conn.cursor() as c:
    c.execute("CREATE TABLE IF NOT EXISTS nba_score.roi_coef (asof date, app text, lt text, side text, a float8, b float8, c float8, n int, PRIMARY KEY (asof, app, lt, side))")
    if not INCR: c.execute("DELETE FROM nba_score.roi_coef")
    c.execute("SELECT max(asof) FROM nba_score.roi_coef"); _mx = c.fetchone()[0]
mondays = [d for d in pd.date_range(pd.Timestamp(A), pd.Timestamp(B)) if d.dayofweek == 0]
if INCR and _mx is not None: mondays = [d for d in mondays if d.date() > _mx]   # weekly refresh: only Mondays after the last stored set (earlier rows never change: as-of)
rows_total = 0
for W in mondays:
    tr = df[df.gd < W]
    if len(tr) < MINTR: continue
    out = []
    for g, idx in tr.groupby("g").indices.items():
        app, lt, side = g.split("|", 2)
        z = tr.z.values[idx]; zb = tr.zb.values[idx]; y = tr.won.values[idx].astype("float64")
        bd = fit(np.c_[np.ones(len(idx)), z, zb], y, np.array([0.0, 1.0, 0.0]), RK)
        out.append((W.date(), app, lt, side, round(float(bd[0]), 9), round(float(bd[1]), 9), round(float(bd[2]), 9), int(len(idx))))
    out.sort()
    with conn.cursor() as c:
        c.executemany("INSERT INTO nba_score.roi_coef (asof, app, lt, side, a, b, c, n) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)", out)
    rows_total += len(out)
    print(f"RC|asof|{W.date()}|groups={len(out)}|train={len(tr):,}", flush=True)
print(f"RC|DONE|rows={rows_total}", flush=True)
