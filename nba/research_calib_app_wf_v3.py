"""APP LAYER test (read-only). Does a logit offset per (app, side) [and (app, prop, side)] on top of the STORED final_hp add out-of-sample value?
Walk-forward by week: offsets for week W use only legs with game_date < Monday(W) (all-history or trailing 56 days). Ridge-shrunk 1-parameter Newton fits (K_APP shrinkage, no caps).
Variants: V0 none | V1 (app,side) all history | V2 (app,side) trailing 56d | V3 (app,prop,side) all history shrunk toward its (app,side) offset | V4 (app,prop,side) trailing 56d.
Prints APP| lines: total log-loss and Brier per variant, bias (bet population final_hp>=.65) per app x side for V0 and V1/V3, number of test legs. Gate for adoption: out-of-sample ll improves AND bet-population |bias| shrinks."""
import os, sys, time, numpy as np, pandas as pd, psycopg
A = os.environ.get("AP_FROM", "2024-11-01"); B = os.environ.get("AP_TO", "2026-12-01"); K1 = float(os.environ.get("AP_K1", "300")); K2 = float(os.environ.get("AP_K2", "300"))
conn = psycopg.connect(os.environ["DATABASE_URL"])
SQL = """SELECT b.game_date, b.app, b.prop, b.side, b.final_hp::float8 hp, t.won
FROM nba_score.board_scored b JOIN nba_score.cal_truth t ON t.game_date=b.game_date AND t.player_id=b.player_id AND t.prop=b.prop AND t.line=b.line AND t.side=b.side
WHERE b.game_date BETWEEN %s AND %s AND b.final_hp IS NOT NULL"""
parts = []
for s in pd.date_range(A, B, freq="4D"):
    lo = s.date(); hi = min(s + pd.Timedelta(days=3), pd.Timestamp(B)).date(); p_ = None
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(SQL, (lo, hi)); p_ = pd.DataFrame(c.fetchall(), columns=["gd", "app", "prop", "side", "hp", "won"]); break
        except Exception as e:
            print(f"APP|retry|{lo}|{type(e).__name__}", flush=True)
            try: conn.close()
            except Exception: pass
            time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"])
    if p_ is None: raise SystemExit("load failed")
    p_["won"] = p_.won.astype("int8"); p_["hp"] = p_.hp.astype("float32"); parts.append(p_)
df = pd.concat(parts, ignore_index=True); del parts
df["gd"] = pd.to_datetime(df.gd); df["hp"] = df.hp.clip(1e-4, 1 - 1e-4)
df["z"] = np.log(df.hp / (1 - df.hp)).astype("float32")
for c in ("app", "prop", "side"): df[c] = df[c].astype("category")
print(f"APP|data|{len(df):,}|apps={list(df.app.cat.categories)}", flush=True)
df["wk"] = (df.gd - pd.to_timedelta(df.gd.dt.dayofweek, unit="D")).dt.normalize()
weeks = sorted(df.wk.unique())


def sig(x): return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def offsets(tr, keys, k, prior):
    """tr: training frame with z, won; keys: list of columns; prior: dict key->offset of parent (or {}). Returns dict key->offset."""
    out = {}
    g = tr.groupby(keys, observed=True)
    for key, idx in g.indices.items():
        z = tr.z.values[idx].astype("float64"); y = tr.won.values[idx].astype("float64")
        par = prior.get(key[:-1] if (isinstance(key, tuple) and len(keys) == 3) else (key if len(keys) == 2 else key), 0.0) if prior else 0.0
        a = par
        for _ in range(8):
            p = sig(z + a); gr = (y - p).sum() - k * (a - par); h = (p * (1 - p)).sum() + k; a = a + gr / h
        out[key if isinstance(key, tuple) else (key,)] = a
    return out


V = ["V0", "V1", "V2", "V3", "V4"]
tot = {v: [0.0, 0.0, 0] for v in V}; agg = {}
t0 = time.time()
for wi, W in enumerate(weeks):
    te = df[df.wk == W]
    tr_all = df[df.gd < W]
    if len(tr_all) < 200000 or len(te) == 0: continue
    tr_rec = tr_all[tr_all.gd >= W - pd.Timedelta(days=56)]
    o1 = offsets(tr_all, ["app", "side"], K1, {}); o2 = offsets(tr_rec, ["app", "side"], K1, {})
    o3 = offsets(tr_all, ["app", "prop", "side"], K2, {(a, s): v for (a, s), v in o1.items()})
    o4 = offsets(tr_rec, ["app", "prop", "side"], K2, {(a, s): v for (a, s), v in o2.items()})
    ka = list(zip(te.app.astype(str), te.side.astype(str))); kp = list(zip(te.app.astype(str), te.prop.astype(str), te.side.astype(str)))
    o1s = {(str(a), str(s)): v for (a, s), v in o1.items()}; o2s = {(str(a), str(s)): v for (a, s), v in o2.items()}
    o3s = {tuple(map(str, k)): v for k, v in o3.items()}; o4s = {tuple(map(str, k)): v for k, v in o4.items()}
    z = te.z.values.astype("float64"); y = te.won.values.astype("float64")
    s1 = np.array([o1s.get(k, 0.0) for k in ka]); s2 = np.array([o2s.get(k, 0.0) for k in ka])
    s3 = np.array([o3s.get(k, o1s.get((k[0], k[2]), 0.0)) for k in kp]); s4 = np.array([o4s.get(k, o2s.get((k[0], k[2]), 0.0)) for k in kp])
    bet = te.hp.values >= .65
    for v, sh in zip(V, [np.zeros(len(te)), s1, s2, s3, s4]):
        p = np.clip(sig(z + sh), 1e-6, 1 - 1e-6)
        tot[v][0] += -(y * np.log(p) + (1 - y) * np.log(1 - p)).sum(); tot[v][1] += ((p - y) ** 2).sum(); tot[v][2] += len(y)
        if v in ("V0", "V1", "V3"):
            for (a, s), m in pd.Series(np.arange(len(te))).groupby(list(zip(te.app.astype(str).values, te.side.astype(str).values))).indices.items():
                mb = m[bet[m]]
                if len(mb):
                    r = agg.setdefault((v, a, s), [0, 0.0, 0.0]); r[0] += len(mb); r[1] += (y[mb] - p[mb]).sum(); r[2] += (y[mb] - te.hp.values[mb]).sum()
    if wi % 10 == 0: print(f"APP|week|{W.date()}|{time.time()-t0:.0f}s", flush=True)
for v in V:
    print(f"APP|SUMMARY|{v}|n={tot[v][2]:,}|ll={tot[v][0]/tot[v][2]:.5f}|brier={tot[v][1]/tot[v][2]:.5f}", flush=True)
for (v, a, s), (n, b, b0) in sorted(agg.items()):
    print(f"APP|BET|{v}|{a}|{s}|n={n:,}|bias_after={100*b/n:+.2f}pt|bias_stored_hp={100*b0/n:+.2f}pt", flush=True)
print("APP|DONE", flush=True)
