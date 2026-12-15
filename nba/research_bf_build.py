"""Builds nba_score.bin_final_coef (LL6): per (prop, side, month) smooth probability-bin recalibration applied LAST (after LL5) (nba/prop_layer_v1.py, FE_FINAL_BIN_LAYER=1).
Same fit as LL2 (research_bl_build.py): month m trains on ladder_offset 0 legs of strictly EARLIER months, p = the probability that enters LL6 (the full chain output), truth = cal_truth.
Per 0.05 bin b: d_b = sum(y - p) / (sum p(1-p) + K); mp_b = mean p in the bin; applied z' = z + interp(p; mp_b -> d_b).
Study 2026-12-15 (research_bin_layer.py on the final store, log-loss delta e-4, negative better): turnovers Over K=300 24-25 -0.84 / 25-26 -5.12 / 26-27 -6.12 (all 3 seasons negative); K=1000 -1.04/-3.63/-0.69.
Every other prop/side was mixed (a season worse). BF_INVERT=0: stored final_hp_v2 is PRE-LL6 (pool as is). BF_INVERT=1: stored is POST-LL6, inverted with the applied table.
Env: BF_FROM (2024-10-22), BF_TO (2026-12-31), BF_INVERT (0/1).\"\"\"
import os, time, psycopg
import numpy as np, pandas as pd
BFK = {("turnovers", "Over"): (300.0, 0)}   # (prop, side): (K, MIN pool)
NB = 20
A = os.environ.get("BF_FROM", "2024-10-22"); B = os.environ.get("BF_TO", "2026-12-31"); INV = os.environ.get("BF_INVERT", "0") == "1"
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else None
        except Exception as e:
            print(f"BFB|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
q("""CREATE TABLE IF NOT EXISTS nba_score.bin_final_coef (prop text, side text, mo date, b int, mp float8, d float8, n int, PRIMARY KEY (prop, side, mo, b))""")
old = {}
if INV:
    for r in q("SELECT prop, side, mo, b, mp, d FROM nba_score.bin_final_coef ORDER BY prop, side, mo, b"):
        old.setdefault((r[0], r[1], r[2]), []).append((r[4], r[5]))
    print(f"BFB|loaded {len(old):,} applied coefficient sets for inversion", flush=True)
new_rows = []
for (prop, side), (K, MINP) in BFK.items():
    t0 = time.time()
    rows = q("""SELECT f.game_date, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.game_date BETWEEN %s AND %s""", (prop, side, A, B))
    if not rows: print(f"BFB|{prop}|{side}|no rows", flush=True); continue
    d = pd.DataFrame(rows, columns=["d", "p", "y"]); d["d"] = pd.to_datetime(d["d"])
    d["mo"] = d["d"].dt.to_period("M").dt.to_timestamp().dt.date
    p = d["p"].to_numpy().astype("float64").clip(1e-4, 1 - 1e-4)
    if INV:
        zp = logit(p).copy(); z0 = zp.copy()
        for mo in d["mo"].unique():
            cand = [m for (pp, ss, m) in old if pp == prop and ss == side and m <= mo]
            if not cand: continue
            st = old[(prop, side, max(cand))]; mps = np.array([x[0] for x in st]); ds = np.array([x[1] for x in st])
            idx = np.where(d["mo"].to_numpy() == mo)[0]
            z = z0[idx].copy()
            for _ in range(30):
                z = z0[idx] - np.interp(sig(z), mps, ds)
            zp[idx] = z
        p = sig(zp).clip(1e-4, 1 - 1e-4)
    d["p"] = p; d["b"] = np.minimum((p * NB).astype(int), NB - 1)
    mos = sorted(d["mo"].unique()); n_sets = 0
    for mo in mos:
        pool = d[d["mo"] < mo]
        if len(pool) < max(100, MINP): continue
        g = pool.assign(r=pool["y"] - pool["p"], w=pool["p"] * (1 - pool["p"])).groupby("b").agg(S1=("r", "sum"), I=("w", "sum"), SP=("p", "sum"), N=("p", "size"))
        if len(g) < 3: continue
        for b, r in g.iterrows():
            new_rows.append((prop, side, mo, int(b), float(r.SP / r.N), float(r.S1 / (r.I + K)), int(r.N)))
        n_sets += 1
    print(f"BFB|{prop}|{side}|K={K:g}|MIN={MINP}|legs={len(d):,}|month sets={n_sets}|{time.time()-t0:.0f}s", flush=True)
with conn.cursor() as c:
    c.execute("DELETE FROM nba_score.bin_final_coef")
    c.executemany("INSERT INTO nba_score.bin_final_coef (prop, side, mo, b, mp, d, n) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", new_rows)
print(f"BFB|written {len(new_rows):,} rows", flush=True)
print("BFB|DONE", flush=True)
