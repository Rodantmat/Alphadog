"""Walk-forward test of a per-(prop, side, line) logit recalibration on top of final_hp_v2 (read-only).
For each month m, for each (side, line) key: fit z' = z + a + b*z on all strictly earlier rows (ridge on a, b, strength LAM in equivalent observations),
apply to month m, compare log-loss against the stored final_hp. Reported per prop, per LAM, per season: n, base ll, new ll, delta (negative delta = better).
Env: LP_PROPS (comma list, default all with data), LP_FROM (2024-10-22), LP_TO (2026-12-03), LP_LAMS (30,100,300), LP_MINPRIOR (200).
No cap anywhere: the shrinkage is the only regulariser and it is data-driven.
"""
import os, time, math, psycopg
import numpy as np, pandas as pd
A = os.environ.get("LP_FROM", "2024-10-22"); B = os.environ.get("LP_TO", "2026-12-03")
LAMS = [float(x) for x in os.environ.get("LP_LAMS", "30,100,300").split(",")]
MINP = int(os.environ.get("LP_MINPRIOR", "200"))
MINK = int(os.environ.get("LP_MINKEY", "30"))
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"LP|retry|{type(e).__name__}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def fit(z, y, lam):
    th = np.zeros(2)
    for _ in range(25):
        p = sig(z + th[0] + th[1] * z)
        g = np.array([np.sum(p - y), np.sum((p - y) * z)]) + np.array([lam * th[0], 3 * lam * th[1]])
        w = np.maximum(p * (1 - p), 1e-6)
        H = np.array([[np.sum(w), np.sum(w * z)], [np.sum(w * z), np.sum(w * z * z)]]) + np.diag([lam, 3 * lam])
        step = np.linalg.solve(H, g); th -= step
        if np.abs(step).max() < 1e-7: break
    return th
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
props = os.environ.get("LP_PROPS")
props = props.split(",") if props else [r[0] for r in q("SELECT prop FROM nba_score.final_hp_v2 WHERE game_date BETWEEN %s AND %s AND ladder_offset=0 GROUP BY 1 HAVING count(*) > 20000 ORDER BY 1", (A, B))]
for prop in props:
    t0 = time.time()
    rows = q("""SELECT f.game_date, f.season, f.side, f.line::float8, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                WHERE f.prop=%s AND f.ladder_offset=0 AND f.game_date BETWEEN %s AND %s""", (prop, A, B))
    if not rows: continue
    d = pd.DataFrame(rows, columns=["d", "season", "side", "line", "hp", "y"]); d["d"] = pd.to_datetime(d["d"]); d["mo"] = d["d"].dt.to_period("M")
    d["z"] = logit(d["hp"].to_numpy()); d["key"] = d["side"] + "|" + d["line"].astype(str)
    base = ll(d["hp"].to_numpy(), d["y"].to_numpy())
    res = {lam: np.full(len(d), np.nan) for lam in LAMS}
    for mo in sorted(d["mo"].unique()):
        cur = d["mo"] == mo; prior = d["mo"] < mo
        if prior.sum() < MINP: continue
        for key, gi in d[cur].groupby("key").groups.items():
            pr = d[prior & (d["key"] == key)]
            for lam in LAMS:
                if len(pr) < MINK: p = d.loc[gi, "hp"].to_numpy()
                else:
                    th = fit(pr["z"].to_numpy(), pr["y"].to_numpy(), lam)
                    zz = d.loc[gi, "z"].to_numpy(); p = sig(zz + th[0] + th[1] * zz)
                res[lam][d.index.get_indexer(gi)] = ll(p, d.loc[gi, "y"].to_numpy())
    for lam in LAMS:
        m = ~np.isnan(res[lam])
        for s in sorted(d["season"].unique()):
            mm = m & (d["season"] == s).to_numpy()
            if mm.sum() < 500: continue
            print(f"LP|{prop}|lam={lam:g}|{s}|n={mm.sum():,}|base={base[mm].mean():.5f}|new={res[lam][mm].mean():.5f}|delta={1e4*(res[lam][mm].mean()-base[mm].mean()):+.2f}e-4", flush=True)
    print(f"LP|{prop}|done|{time.time()-t0:.0f}s", flush=True)
print("LP|DONE", flush=True)
