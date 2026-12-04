"""ROI LAYER redesign test (read-only, shadow store). board_roi_v2 holds, per leg: hit_prob (= final_hp), hit_rate_est (the CURRENT layer's estimate, calibrated on the
frozen old-chain study table _mf_study_fs that includes later outcomes = look-ahead, plus fixed price blend constants), breakeven / mult (the app price). Labels: cal_truth.won.
Walk-forward by week (training = legs with game_date < Monday(W) only), by group g = (app, line_type, side):
  A  p = hit_prob (final_hp alone)
  B  p = hit_rate_est (current layer; optimistic for 2024-25 because its table saw later outcomes)
  C  logistic recalibration  logit p = a + b*z            (z = logit hit_prob), ridge to (a=0, b=1)
  D  logistic with price     logit p = a + b*z + c*zb     (zb = logit of the break-even), ridge to (0, 1, 0)
Ridge strength RK (default 300 legs). No caps. Metrics: out-of-sample log loss and Brier (all legs and per app x line_type), realised ROI (won*mult-1) of legs the variant
prices at predicted ROI > 0 and of the weekly top decile of predicted ROI.
Env: RO_FROM, RO_TO, RO_K. Prints ROI| lines."""
import os, sys, time, numpy as np, pandas as pd, psycopg
A = os.environ.get("RO_FROM", "2024-11-01"); B = os.environ.get("RO_TO", "2026-12-01"); RK = float(os.environ.get("RO_K", "300"))
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT r.game_date, r.app, r.line_type, r.side, r.hit_prob::float8 hp, r.hit_rate_est::float8 est, r.breakeven::float8 be, r.mult::float8 mult, t.won
FROM nba_score.board_roi_v2 r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
WHERE r.game_date BETWEEN %s AND %s AND r.hit_prob IS NOT NULL AND r.hit_rate_est IS NOT NULL AND r.breakeven > 0 AND r.breakeven < 1"""
parts = []
for s in pd.date_range(A, B, freq="14D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp(B)).date(); p_ = None
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(SQL, (lo, hi)); p_ = pd.DataFrame(c.fetchall(), columns=["gd", "app", "lt", "side", "hp", "est", "be", "mult", "won"]); break
        except Exception as e:
            print(f"ROI|retry|{lo}|{type(e).__name__}", flush=True)
            try: conn.close()
            except Exception: pass
            time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"])
    if p_ is None: raise SystemExit("load failed")
    p_["won"] = p_.won.astype("int8"); parts.append(p_)
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd)
for c in ("hp", "est", "be"): df[c] = df[c].astype("float64").clip(1e-4, 1 - 1e-4)
df["z"] = np.log(df.hp / (1 - df.hp)); df["zb"] = np.log(df.be / (1 - df.be))
df["lt"] = df["lt"].fillna("na"); df["g"] = df.app.astype(str) + "|" + df["lt"].astype(str) + "|" + df.side.astype(str)
df["wk"] = (df.gd - pd.to_timedelta(df.gd.dt.dayofweek, unit="D")).dt.normalize()
print(f"ROI|data|{len(df):,}|groups={df.g.nunique()}", flush=True)
sig = lambda x: 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def fit(X, y, prior, k, it=10):
    b = prior.copy(); P = np.diag([k] * len(prior))
    for _ in range(it):
        p = sig(X @ b); g = X.T @ (y - p) - k * (b - prior); H = (X * (p * (1 - p))[:, None]).T @ X + P
        b = b + np.linalg.solve(H, g)
    return b


def ev(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p)), (p - y) ** 2


V = ["A", "B", "C", "D"]; tot = {v: [0.0, 0.0, 0] for v in V}; grp = {}; roi_pos = {v: [0, 0.0] for v in V}; roi_top = {v: [0, 0.0] for v in V}
ext = {}; weeks = sorted(df.wk.unique()); t0 = time.time()
for wi, W in enumerate(weeks):
    te = df[df.wk == W]; tr = df[df.gd < W]
    if len(tr) < 150000 or len(te) == 0: continue
    cC = {}; cD = {}
    for g, idx in tr.groupby("g").indices.items():
        z = tr.z.values[idx]; zb = tr.zb.values[idx]; y = tr.won.values[idx].astype("float64")
        cC[g] = fit(np.c_[np.ones(len(idx)), z], y, np.array([0.0, 1.0]), RK)
        cD[g] = fit(np.c_[np.ones(len(idx)), z, zb], y, np.array([0.0, 1.0, 0.0]), RK)
    pC = np.empty(len(te)); pD = np.empty(len(te)); z = te.z.values; zb = te.zb.values; gk = te.g.values
    for i in range(len(te)):
        bc = cC.get(gk[i]); bd = cD.get(gk[i])
        pC[i] = sig(bc[0] + bc[1] * z[i]) if bc is not None else te.hp.values[i]
        pD[i] = sig(bd[0] + bd[1] * z[i] + bd[2] * zb[i]) if bd is not None else te.hp.values[i]
    y = te.won.values.astype("float64"); ret = y * te.mult.values - 1.0
    for v, p in zip(V, [te.hp.values, te.est.values, pC, pD]):
        ll, br = ev(p, y); tot[v][0] += ll.sum(); tot[v][1] += br.sum(); tot[v][2] += len(y)
        pr = p * te.mult.values - 1.0; m = pr > 0
        roi_pos[v][0] += int(m.sum()); roi_pos[v][1] += ret[m].sum()
        per = "P2627" if W >= pd.Timestamp("2026-10-01") else ("P2526" if W >= pd.Timestamp("2025-10-01") else "P2425")
        e = ext.setdefault((per, v), [0.0, 0.0, 0, 0, 0.0, 0, 0.0]); e[0] += ll.sum(); e[1] += br.sum(); e[2] += len(y); e[3] += int(m.sum()); e[4] += ret[m].sum()
        if len(pr) >= 10:
            thr = np.quantile(pr, 0.9); mt = pr >= thr; roi_top[v][0] += int(mt.sum()); roi_top[v][1] += ret[mt].sum()
            e[5] += int(mt.sum()); e[6] += ret[mt].sum()
        for (a, l), ix in pd.Series(np.arange(len(te))).groupby([te.app.values, te["lt"].values]).indices.items():
            r = grp.setdefault((a, l, v), [0.0, 0]); r[0] += ll[ix].sum(); r[1] += len(ix)
    if wi % 10 == 0: print(f"ROI|week|{W.date()}|{time.time()-t0:.0f}s", flush=True)
for v in V: print(f"ROI|SUMMARY|{v}|n={tot[v][2]:,}|ll={tot[v][0]/tot[v][2]:.5f}|brier={tot[v][1]/tot[v][2]:.5f}", flush=True)
for v in V:
    n, s = roi_pos[v]; n2, s2 = roi_top[v]
    print(f"ROI|REALISED|{v}|pred_roi>0 n={n:,} mean_return={100*s/max(n,1):+.2f}%|top_decile n={n2:,} mean_return={100*s2/max(n2,1):+.2f}%", flush=True)
for (per, v), e in sorted(ext.items()):
    print(f"ROI|PERIOD|{per}|{v}|n={e[2]:,}|ll={e[0]/e[2]:.5f}|brier={e[1]/e[2]:.5f}|pos n={e[3]:,} ret={100*e[4]/max(e[3],1):+.2f}%|top n={e[5]:,} ret={100*e[6]/max(e[5],1):+.2f}%", flush=True)
keys = sorted({(a, l) for a, l, v in grp})
for a, l in keys:
    n = grp[(a, l, "A")][1]
    if n < 20000: continue
    print(f"ROI|GROUP|{a}|{l}|n={n:,}|" + "|".join(f"{v}={grp[(a, l, v)][0]/n:.5f}" for v in V), flush=True)
print("ROI|DONE", flush=True)
