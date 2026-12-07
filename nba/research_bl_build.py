"""Builds nba_score.bin_layer_coef (LL2): per (prop, side, month) smooth probability-bin recalibration applied AFTER LL1 (nba/prop_layer_v1.py, FE_PROP_LAYER=1).
For month m, training legs = ladder_offset 0 legs of strictly EARLIER months (as-of), input probability p = the probability that enters LL2 (post PL1/RC1/LL1), truth = cal_truth.
Per 0.05 bin b: d_b = sum(y - p) / (sum p(1-p) + K)  (one ridge Newton step of the logit offset; K in information units); mp_b = mean p in the bin. Applied as z' = z + interp(p; mp_b -> d_b) (continuous).
Studies 2026-12-07 (nba/research_bin_layer.py walk-forward, log-loss delta, negative = better): wired keys (prop, side) with K and data gate MIN (as-of pool of that prop+side must hold >= MIN legs):
  blocks Under K=100 MIN=15000: 24-25 off (pool too thin), 25-26 -2.6e-4, 26-27 -10.6e-4;  assists Under K=100: -0.8 / -1.8 / -0.4e-4 (all 3 seasons).
Not wired (a season worse or flat): every other prop/side (threes_made, turnovers, pra, pts_ast, pts_reb, reb_ast, rebounds, steals, stocks, points, assists Over, blocks Over ...).
BL_INVERT=0: stored final_hp_v2 is PRE-LL2 -> training pool as is.  BL_INVERT=1: stored final_hp_v2 is POST-LL2 -> the LL2 input is recovered with the coefficients that were applied (read from the existing table) by the fixed point
 z_pre = z_post - g(sigmoid(z_pre)) (30 iterations from z_post; g is small and smooth so it contracts). Fit is sequential by month, so the table is a pure function of the data.
Env: BL_FROM (2024-10-22), BL_TO (2026-12-31), BL_INVERT (0/1)."""
import os, time, psycopg
import numpy as np, pandas as pd
BLK = {("blocks", "Under"): (100.0, 15000), ("assists", "Under"): (100.0, 0)}   # (prop, side): (K, MIN pool)
NB = 20
A = os.environ.get("BL_FROM", "2024-10-22"); B = os.environ.get("BL_TO", "2026-12-31"); INV = os.environ.get("BL_INVERT", "0") == "1"
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else None
        except Exception as e:
            print(f"BLB|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10)
            globals()["conn"] = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
q("""CREATE TABLE IF NOT EXISTS nba_score.bin_layer_coef (prop text, side text, mo date, b int, mp float8, d float8, n int, PRIMARY KEY (prop, side, mo, b))""")
old = {}
if INV:
    for r in q("SELECT prop, side, mo, b, mp, d FROM nba_score.bin_layer_coef ORDER BY prop, side, mo, b"):
        old.setdefault((r[0], r[1], r[2]), []).append((r[4], r[5]))
    print(f"BLB|loaded {len(old):,} applied coefficient sets for inversion", flush=True)
new_rows = []
for (prop, side), (K, MINP) in BLK.items():
    t0 = time.time()
    rows = q("""SELECT f.game_date, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.game_date BETWEEN %s AND %s""", (prop, side, A, B))
    if not rows: print(f"BLB|{prop}|{side}|no rows", flush=True); continue
    d = pd.DataFrame(rows, columns=["d", "p", "y"]); d["d"] = pd.to_datetime(d["d"])
    d["mo"] = d["d"].dt.to_period("M").dt.to_timestamp().dt.date
    p = d["p"].to_numpy().astype("float64").clip(1e-4, 1 - 1e-4)
    if INV:
        zp = logit(p).copy(); z0 = zp.copy()
        for mo in d["mo"].unique():
            # latest applied set with month <= this month (same lookup as the apply path)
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
    print(f"BLB|{prop}|{side}|K={K:g}|MIN={MINP}|legs={len(d):,}|month sets={n_sets}|{time.time()-t0:.0f}s", flush=True)
with conn.cursor() as c:
    c.execute("DELETE FROM nba_score.bin_layer_coef")
    c.executemany("INSERT INTO nba_score.bin_layer_coef (prop, side, mo, b, mp, d, n) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", new_rows)
print(f"BLB|written {len(new_rows):,} rows", flush=True)
print("BLB|DONE", flush=True)
