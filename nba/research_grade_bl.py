"""Grades LL2 (bin_layer_coef): per season log-loss of stored final_hp_v2 (post-LL2) vs the recovered pre-LL2 probability. delta e-4 = post - pre, negative = better."""
import os, psycopg
import numpy as np, pandas as pd
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(s, a=None):
    with conn.cursor() as c:
        c.execute(s, a); return c.fetchall()
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
old = {}
for r in q("SELECT prop, side, mo, b, mp, d FROM nba_score.bin_layer_coef ORDER BY prop, side, mo, b"):
    old.setdefault((r[0], r[1], r[2]), []).append((r[4], r[5]))
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
for prop, side in [("blocks", "Under"), ("assists", "Under")]:
    rows = q("""SELECT f.season, f.game_date, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
        ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.game_date>='2024-10-22'""", (prop, side))
    d = pd.DataFrame(rows, columns=["s", "d", "p", "y"]); d["d"] = pd.to_datetime(d["d"])
    d["mo"] = d["d"].dt.to_period("M").dt.to_timestamp().dt.date
    z0 = logit(d.p.to_numpy().astype(float)); zp = z0.copy(); moa = d.mo.to_numpy()
    for mo in d.mo.unique():
        cand = [m for (pp, ss, m) in old if pp == prop and ss == side and m <= mo]
        if not cand: continue
        st = old[(prop, side, max(cand))]; mps = np.array([x[0] for x in st]); ds = np.array([x[1] for x in st])
        idx = np.where(moa == mo)[0]; z = z0[idx].copy()
        for _ in range(30): z = z0[idx] - np.interp(sig(z), mps, ds)
        zp[idx] = z
    d["pre"] = sig(zp)
    for s, g in d.groupby("s"):
        y = g.y.to_numpy()
        print(f"GBL|{prop}|{side}|{s}|n={len(g)}|post={ll(g.p.to_numpy(), y):.5f}|pre={ll(g.pre.to_numpy(), y):.5f}|delta_e4={(ll(g.p.to_numpy(), y) - ll(g.pre.to_numpy(), y)) * 1e4:+.2f}", flush=True)
print("GBL|DONE")
