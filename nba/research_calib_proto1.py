"""CALIBRATION PROTOTYPE 1 (read-only): second layer in logit space, per-(prop, side) slope+intercept, hierarchical shrinkage, strictly as-of.
Level0 = side, level1 = prop x side. theta=(a,b); penalty (k/2)*||theta - theta_parent||^2 (parent of level0 = (0,1)).
Walk-forward: for each test month M, fit on legs with game_date < first day of M (monthly refit in this prototype; daily later), apply to M.
Reports logloss / brier / top (>=.65) gap, raw vs calibrated, per prop x side. Prints CP1| lines."""
import os, numpy as np, pandas as pd, psycopg
A = os.environ.get("CP_FROM", "2024-10-22"); B = os.environ.get("CP_TO", "2025-01-31")
K0 = float(os.environ.get("CP_K0", "2000")); K1 = float(os.environ.get("CP_K1", "500"))
conn = psycopg.connect(os.environ["DATABASE_URL"])
df = pd.read_sql("""SELECT DISTINCT ON (b.game_date, b.player_id, b.prop, b.line, b.side) b.game_date, b.prop, b.side, b.final_hp::float8 hp, t.won
FROM nba_score.board_scored b JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s ORDER BY b.game_date, b.player_id, b.prop, b.line, b.side""", conn, params=(A, B))
E = 1e-4; df["hp"] = df.hp.clip(E, 1 - E); df["z"] = np.log(df.hp / (1 - df.hp)); df["mon"] = pd.to_datetime(df.game_date).dt.to_period("M")
print(f"CP1|rows|{len(df):,}|K0={K0}|K1={K1}", flush=True)
def fit(z, y, prior, k):
    th = np.array(prior, float); X = np.c_[np.ones(len(z)), z]
    for _ in range(50):
        p = 1 / (1 + np.exp(-np.clip(X @ th, -30, 30)))
        g = X.T @ (y - p) - k * (th - prior); H = -(X.T * (p * (1 - p))) @ X - k * np.eye(2)
        s = np.linalg.solve(H, g); th -= s
        if abs(s).max() < 1e-9: break
    return th
def sig(x): return 1 / (1 + np.exp(-np.clip(x, -30, 30)))
def ll(p, y): p = np.clip(p, E, 1 - E); return -np.mean(y * np.log(p) + (1 - y) * np.log(1 - p))
out = []
for m in sorted(df.mon.unique())[1:]:
    tr = df[df.mon < m]; te = df[df.mon == m].copy()
    if len(tr) < 50000: continue
    th0 = {s: fit(g.z.values, g.won.values, (0, 1), K0) for s, g in tr.groupby("side")}
    th1 = {k: fit(g.z.values, g.won.values, th0[k[1]], K1) for k, g in tr.groupby(["prop", "side"])}
    te["pc"] = [sig(th1.get((p, s), th0[s])[0] + th1.get((p, s), th0[s])[1] * z) for p, s, z in zip(te.prop, te.side, te.z)]
    out.append(te)
    print(f"CP1|month={m}|train={len(tr):,}|test={len(te):,}|ll_raw={ll(te.hp.values, te.won.values):.5f}|ll_cal={ll(te.pc.values, te.won.values):.5f}", flush=True)
r = pd.concat(out)
print(f"CP1|ALL|n={len(r):,}|ll_raw={ll(r.hp.values, r.won.values):.5f}|ll_cal={ll(r.pc.values, r.won.values):.5f}|brier_raw={np.mean((r.hp-r.won)**2):.5f}|brier_cal={np.mean((r.pc-r.won)**2):.5f}")
for lab, d in (("raw_top65", r[r.hp >= .65]), ("cal_top65", r[r.pc >= .65])):
    print(f"CP1|{lab}|n={len(d):,}|stated={(d.hp if lab.startswith('raw') else d.pc).mean():.4f}|real={d.won.mean():.4f}|gap={d.won.mean()-(d.hp if lab.startswith('raw') else d.pc).mean():+.4f}")
for (p, s), d in r.groupby(["prop", "side"]):
    dr, dc = d[d.hp >= .65], d[d.pc >= .65]
    if len(dr) < 500 or len(dc) < 300: continue
    print(f"CP1|PS|{p}|{s}|n_top_raw={len(dr)}|gap_raw={dr.won.mean()-dr.hp.mean():+.4f}|n_top_cal={len(dc)}|gap_cal={dc.won.mean()-dc.pc.mean():+.4f}|ll_raw={ll(d.hp.values,d.won.values):.4f}|ll_cal={ll(d.pc.values,d.won.values):.4f}")
print("CP1|DONE")
