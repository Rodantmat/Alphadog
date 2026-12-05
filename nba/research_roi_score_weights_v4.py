"""SCORE_ROI granular as-of fit (read-only, shadow store). Owner 2026-12-04: nothing is dropped, no hand constants, no caps - granularity is the solution.
The score_roi mix is FITTED: realised return (won x mult - 1) is regressed on the ingredients [1, est-.5, roi, floor, cert/100] with a ridge hierarchy
global -> app -> (app, line_type, side), each level shrunk toward its parent with strength LAM (legs). Coefficients for a Monday use only legs of EARLIER weeks (as-of).
Score = predicted return; ranked per (date, app). Compared on the SAME legs against the old keys cert, est, roi, fl and the old blend: top 5/10/20% hit rate and realised return, Spearman vs realised return.
Env: RS_FROM (2025-01-06), RS_TO (2026-12-01), RS_LAMS (default 30,300,3000), RS_MINN (training legs for a group to use its own level, default 300)."""
import os, time, numpy as np, pandas as pd, psycopg
A = os.environ.get("RS_FROM", "2025-01-06"); B = os.environ.get("RS_TO", "2026-12-01")
LAMS = [float(x) for x in os.environ.get("RS_LAMS", "30,300,3000").split(",")]
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT r.game_date, r.app, r.line_type, r.side, r.hit_prob::float8 hp, r.score_certified::float8 cert, r.hit_rate_est::float8 est, r.roi::float8 roi, r.roi_floor::float8 fl, r.score_roi::float8 blend, r.mult::float8 mult, t.won
FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.game_date BETWEEN %s AND %s AND r.hit_rate_est IS NOT NULL AND r.score_roi IS NOT NULL AND r.roi_floor IS NOT NULL AND r.breakeven > 0 AND r.breakeven < 1"""
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date()
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(SQL, (lo, hi)); parts.append(pd.DataFrame(c.fetchall(), columns=["gd", "app", "lt", "side", "hp", "cert", "est", "roi", "fl", "blend", "mult", "won"])); break
        except Exception as e:
            print(f"RS4|retry|{lo}|{type(e).__name__}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"])
    else: raise SystemExit("load failed")
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd); df["won"] = df.won.astype("float64"); df["ret"] = df.won * df.mult - 1.0
df["lt"] = df["lt"].fillna("na").astype(str)
df = df.sort_values(["gd", "app", "lt", "side", "hp", "est", "roi"], kind="mergesort").reset_index(drop=True)
df["wk"] = df.gd - pd.to_timedelta(df.gd.dt.weekday, unit="D")
print(f"RS4|data|{len(df):,}|{df.gd.min().date()}..{df.gd.max().date()}", flush=True)
X = np.column_stack([np.ones(len(df)), df.est.values - 0.5, df.roi.values, df.fl.values, df.cert.values / 100.0]); y = df.ret.values; P = X.shape[1]
weeks = sorted(df.wk.unique()); wk_idx = {w: np.where(df.wk.values == w)[0] for w in weeks}
def stat(ix):
    return X[ix].T @ X[ix], X[ix].T @ y[ix], len(ix)
keys_grp = list(df.groupby(["app", "lt", "side"]).groups.keys())
grp_ix = {k: np.where((df.app.values == k[0]) & (df.lt.values == k[1]) & (df.side.values == k[2]))[0] for k in keys_grp}
apps = sorted(df.app.unique())
def solve(M, v, lam, prior):
    return np.linalg.solve(M + lam * np.eye(P), v + lam * prior)
res = {lam: np.full(len(df), np.nan) for lam in LAMS}
for wi, w in enumerate(weeks):
    cur = wk_idx[w]
    past = np.where(df.wk.values < w)[0]
    if len(past) < 20000: continue
    Mg, vg, ng = stat(past)
    for lam in LAMS:
        b0 = solve(Mg, vg, 1.0, np.array([0.0, 0, 1.0, 0, 0]))
        bapp = {}
        for a in apps:
            ia = past[df.app.values[past] == a]
            bapp[a] = solve(*stat(ia)[:2], lam, b0) if len(ia) else b0
        for k in keys_grp:
            ci = cur[(df.app.values[cur] == k[0]) & (df.lt.values[cur] == k[1]) & (df.side.values[cur] == k[2])]
            if not len(ci): continue
            ip = past[(df.app.values[past] == k[0]) & (df.lt.values[past] == k[1]) & (df.side.values[past] == k[2])]
            b = solve(*stat(ip)[:2], lam, bapp[k[0]]) if len(ip) else bapp[k[0]]
            res[lam][ci] = X[ci] @ b
    if wi % 10 == 0: print(f"RS4|week|{w.date()}", flush=True)
ok = ~np.isnan(res[LAMS[0]])
d = df[ok].copy(); print(f"RS4|eval|{len(d):,}|{d.gd.min().date()}..{d.gd.max().date()}", flush=True)
for lam in LAMS: d[f"fit{int(lam)}"] = res[lam][ok]
KEYS = ["cert", "est", "roi", "fl", "blend"] + [f"fit{int(l)}" for l in LAMS]
for app, g in list(d.groupby("app")) + [("ALL", d)]:
    for k in KEYS:
        pct = g.groupby(["gd", "app"])[k].rank(pct=True, method="average")
        out = [f"RS4|TOP|{app}|{k}"]
        for q in (0.05, 0.10, 0.20):
            m = pct >= 1 - q
            out.append(f"q{int(q*100)}: n={int(m.sum()):,} hit={g.won[m].mean():.4f} ret={100*g.ret[m].mean():+.2f}%")
        out.append(f"spearman_ret={pd.Series(g[k].rank(method='average')).corr(pd.Series(g.ret.rank(method='average'))):+.4f}")
        print("|".join(out), flush=True)
print("RS4|DONE", flush=True)
