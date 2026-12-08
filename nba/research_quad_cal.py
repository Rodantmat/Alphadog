"""Study (2026-12-08): smooth-parametric post-hoc recalibration for residual miscalibrated cells.
Motivation (CalArena 2026 benchmark, arXiv 2605.30188): quadratic / Platt-on-logits / beta calibration beat binning on Brier / log-loss.
For each (prop, side): walk-forward by month m: fit on ALL legs strictly before m the logistic model y ~ a + b*z + c*z^2
(z = logit of the stored final_hp) with a ridge pull toward identity (a=0, b=1, c=0) of strength LAM, apply to month m.
Variants: QUAD (a,b,c), PLATT (a,b), SHIFT (a only).
Output: PQ|prop|side|variant|LAM=..|24-25=..|25-26=..|26-27=..|ALLNEG/mixed (log-loss delta x1e-4 on all legs, negative = better).
Env: PQ_PROPS (comma list), PQ_LAMS (default 100,1000,5000), PQ_SRC (default final_hp_v2).
"""
import os, time, psycopg
import numpy as np, pandas as pd
PROPS = os.environ.get("PQ_PROPS", "threes_made,reb_ast,double_double,stocks,assists").split(",")
LAMS = [float(x) for x in os.environ.get("PQ_LAMS", "100,1000,5000").split(",")]
SRC = os.environ.get("PQ_SRC", "final_hp_v2")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"PQ|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def season(gd): return np.where(gd < "2025-09-01", "24-25", np.where(gd < "2026-09-01", "25-26", "26-27"))
def design(z, var):
    if var == "SHIFT": return np.ones((len(z), 1))
    if var == "PLATT": return np.column_stack([np.ones(len(z)), z])
    return np.column_stack([np.ones(len(z)), z, z * z])
def fit(z, y, var, lam):
    """ridge-to-identity logistic: offset z (identity) + X theta; theta0 = 0 in the (a, b-1, c) parametrisation"""
    X = design(z, var)
    if var != "SHIFT":
        X = X.copy(); X[:, 1] = z   # coefficient on z is (b - 1): identity slope handled by the offset
    th = np.zeros(X.shape[1])
    for _ in range(25):
        p = sig(z + X @ th); w = p * (1 - p)
        g = X.T @ (y - p) - lam * np.r_[0.0, th[1:]] if X.shape[1] > 1 else X.T @ (y - p) - lam * 0.0 * th
        H = (X * w[:, None]).T @ X + lam * np.diag(np.r_[1e-6, np.ones(X.shape[1] - 1)]) if X.shape[1] > 1 else (X * w[:, None]).T @ X + 1e-6
        step = np.linalg.solve(np.atleast_2d(H), g)
        th = th + step
        if np.abs(step).max() < 1e-6: break
    return th
def apply(z, th, var):
    X = design(z, var)
    if var != "SHIFT": X = X.copy(); X[:, 1] = z
    return sig(z + X @ th)
for prop in PROPS:
    for side in ("Over", "Under"):
        t0 = time.time()
        rows = q(("""SELECT f.game_date::text, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                    ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                    WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL AND f.game_date>='2024-11-04'""").replace("final_hp_v2", SRC), (prop, side))
        if not rows: continue
        d = pd.DataFrame(rows, columns=["gd", "p", "y"]); d["mo"] = d.gd.str[:7]; d["s"] = season(d.gd)
        z = logit(d.p.values); y = d.y.values.astype(float); mos = sorted(d.mo.unique())
        base = ll(sig(z), y)
        for var in ("SHIFT", "PLATT", "QUAD"):
            for lam in LAMS:
                new = base.copy()
                for m in mos[1:]:
                    tr = (d.mo.values < m); te = (d.mo.values == m)
                    if tr.sum() < 200: continue
                    th = fit(z[tr], y[tr], var, lam)
                    new[te] = ll(apply(z[te], th, var), y[te])
                res = {s: float(1e4 * (new[d.s.values == s] - base[d.s.values == s]).mean()) if (d.s.values == s).any() else None for s in ("24-25", "25-26", "26-27")}
                vals = [v for v in res.values() if v is not None]
                tag = "ALLNEG" if vals and all(v < 0 for v in vals) else "mixed"
                f = lambda v: "None" if v is None else "%+.2f" % v
                print(f"PQ|{prop}|{side}|{var}|LAM={lam:g}|24-25={f(res['24-25'])}|25-26={f(res['25-26'])}|26-27={f(res['26-27'])}|{tag}", flush=True)
        print(f"PQN|{prop}|{side}|legs={len(d):,}|{time.time()-t0:.0f}s", flush=True)
print("PQ|DONE", flush=True)
