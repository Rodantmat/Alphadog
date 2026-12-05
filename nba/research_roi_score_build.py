"""SCORE_ROI coefficients (chosen 2026-12-04 from research_roi_score_weights_v4: the fitted mix beats the hand blend on every app).
Per Monday W: realised return (won x mult - 1) regressed on x = [1, est-.5, roi, floor, certified/100] with a ridge hierarchy global -> app -> (app, line_type, side), each level shrunk toward its parent
with strength LAM (legs), trained ONLY on legs of earlier weeks. Writes
  nba_score.roi_score_coef(asof, app, lt, side, b0..b4)   - one row per (app, lt, side) seen in training plus an app level (lt = '*', side = '*') used for unseen groups
  nba_score.roi_score_cdf(asof, app, pm, v)               - pm = 0..1000 (permille); v = the predicted return at that permille over the app's training legs (the score is the percentile of the prediction in this distribution)
No caps, no hand constants. Deterministic: rows sorted, values rounded to 9 decimals. Training source: board_roi_v2 x cal_truth (est, roi, floor, certified do not depend on the score layer).
Env: RS_FROM (2025-01-06), RS_TO (last Monday written, default 2026-12-07), RS_LAM (300), RS_MINTR (20000 training legs overall), RS_INCR (1 = only Mondays after the last stored set), RS_SRC (board_roi_v2 | board_roi)."""
import os, time, numpy as np, pandas as pd, psycopg
A = os.environ.get("RS_FROM", "2025-01-06"); B = os.environ.get("RS_TO", "2026-12-07"); LAM = float(os.environ.get("RS_LAM", "300")); MINTR = int(os.environ.get("RS_MINTR", "20000"))
INCR = os.environ.get("RS_INCR") == "1"; SRC = os.environ.get("RS_SRC", "board_roi_v2"); assert SRC in ("board_roi_v2", "board_roi")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
SQL = f"""SELECT r.game_date, r.app, coalesce(r.line_type,'na'), r.side, r.hit_rate_est::float8, r.roi::float8, r.roi_floor::float8, r.score_certified::float8, r.mult::float8, t.won
FROM nba_score.{SRC} r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL AND r.roi_floor IS NOT NULL AND r.breakeven > 0 AND r.breakeven < 1"""
parts = []
for s in pd.date_range("2024-10-22", B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(SQL, (lo, hi)); parts.append(pd.DataFrame(c.fetchall(), columns=["gd", "app", "lt", "side", "est", "roi", "fl", "cert", "mult", "won"])); break
        except Exception as e:
            print(f"RSB|retry|{lo}|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    else: raise SystemExit("load failed")
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd)
df = df.sort_values(["gd", "app", "lt", "side", "est", "roi", "fl", "cert"], kind="mergesort").reset_index(drop=True)
df["wk"] = df.gd - pd.to_timedelta(df.gd.dt.day_of_week, unit="D")
X = np.column_stack([np.ones(len(df)), df.est.values - 0.5, df.roi.values, df.fl.values, df.cert.values / 100.0]).astype("float64")
y = (df.won.astype("float64").values * df.mult.values.astype("float64") - 1.0); P = X.shape[1]
APP = df.app.values; LT = df["lt"].values; SD = df.side.values; WK = df.wk.values
print(f"RSB|data|{len(df):,}|{df.gd.min().date()}..{df.gd.max().date()}", flush=True)
with conn.cursor() as c:
    c.execute("CREATE TABLE IF NOT EXISTS nba_score.roi_score_coef (asof date, app text, lt text, side text, b0 float8, b1 float8, b2 float8, b3 float8, b4 float8, PRIMARY KEY (asof, app, lt, side))")
    c.execute("CREATE TABLE IF NOT EXISTS nba_score.roi_score_cdf (asof date, app text, pm int, v float8, PRIMARY KEY (asof, app, pm))")
    if not INCR:
        c.execute("DELETE FROM nba_score.roi_score_coef"); c.execute("DELETE FROM nba_score.roi_score_cdf")
    c.execute("SELECT max(asof) FROM nba_score.roi_score_coef"); mx = c.fetchone()[0]
def solve(Mv, lam, prior):
    return np.linalg.solve(Mv[0] + lam * np.eye(P), Mv[1] + lam * prior)
def stat(ix): return X[ix].T @ X[ix], X[ix].T @ y[ix]
PRM = np.array([0.0, 0, 1.0, 0, 0]); PM = np.linspace(0, 1, 1001)
mondays = [d for d in pd.date_range(pd.Timestamp(A), pd.Timestamp(B)) if d.dayofweek == 0]
if INCR and mx is not None: mondays = [d for d in mondays if d.date() > mx]
total = 0
for W in mondays:
    past = np.where(WK < np.datetime64(W))[0]
    if len(past) < MINTR: continue
    b0 = solve(stat(past), 1.0, PRM); rows = []; cdf = []
    for app in sorted(set(APP[past])):
        ia = past[APP[past] == app]; bapp = solve(stat(ia), LAM, b0)
        rows.append((W.date(), app, "*", "*", *[round(float(v), 9) for v in bapp]))
        pred = np.empty(len(ia))
        keys = sorted({(l, s) for l, s in zip(LT[ia], SD[ia])})
        for l, s in keys:
            m = (LT[ia] == l) & (SD[ia] == s); ig = ia[m]
            bg = solve(stat(ig), LAM, bapp); rows.append((W.date(), app, l, s, *[round(float(v), 9) for v in bg])); pred[m] = X[ig] @ bg
        qv = np.quantile(pred, PM)
        cdf += [(W.date(), app, int(i), round(float(v), 9)) for i, v in enumerate(qv)]
    rows.sort(); cdf.sort()
    with conn.cursor() as c:
        c.executemany("INSERT INTO nba_score.roi_score_coef VALUES (%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows)
        c.executemany("INSERT INTO nba_score.roi_score_cdf VALUES (%s,%s,%s,%s)", cdf)
    total += len(rows); print(f"RSB|asof|{W.date()}|coef_rows={len(rows)}|train={len(past):,}", flush=True)
print(f"RSB|DONE|coef_rows={total}", flush=True)
