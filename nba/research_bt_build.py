"""Builds nba_score.bin_tier_coef (LL3): per (prop, side, tier, month) smooth probability-bin recalibration applied AFTER LL2 (nba/prop_layer_v1.py, FE_TIER_LAYER=1).
Tier = tercile of the LINE (mode 'line') or of the player's mean minutes over his last 10 appearances before the game (mode 'min', as-of). Cut points are frozen in nba_score.bin_tier_cuts
(computed once from the study window; reused on every later run unless BT_RECUT=1) so back data and live use identical tiers.
Studies 2026-12-07 (research_bin_tier.py / research_bin_mintier.py, walk-forward log-loss delta, negative = better; seasons 24-25/25-26/26-27 in e-4):
  double_double Under line-tier K=100: 26-27 -1.52 (only season with data);  stocks Over min-tier K=1000: -1.1/-0.7/-0.8;  steals Under min-tier K=1000: -2.0/-1.8/-0.2;  rebounds Over min-tier K=1000: -0.2/-0.3/-1.2.
Per 0.05 bin b: d_b = sum(y - p)/(sum p(1-p) + K), mp_b = mean p; month m uses strictly earlier months (as-of). Applied as z' = z + interp(p; mp -> d).
BT_INVERT=0: stored final_hp_v2 is PRE-LL3.  BT_INVERT=1: stored is POST-LL3; the LL3 input is recovered with the applied coefficients (read from the existing table) by the 30-iteration fixed point.
Env: BT_FROM (2024-10-22), BT_TO (2026-12-31), BT_INVERT (0/1), BT_RECUT (0/1), BT_ONLY (comma list of prop:side to build, default all; other keys are kept untouched)."""
import os, time, psycopg
import numpy as np, pandas as pd
BTK = {("double_double", "Under"): ("line", 100.0), ("stocks", "Over"): ("min", 1000.0), ("steals", "Under"): ("min", 1000.0), ("rebounds", "Over"): ("min", 1000.0),
       ("points", "Under"): ("linetop", 1000.0), ("pra", "Over"): ("linetop", 1000.0), ("pra", "Under"): ("linetop", 1000.0)}
# mode 'linetop' (2026-12-08): only the top line quintile (line >= 80th percentile of the prop's study-window lines) gets a layer; cuts stored as (q80, 1e9) so tier 1 = top, tier 0 = identity (no rows written)
NB = 20; NT = 3
A = os.environ.get("BT_FROM", "2024-10-22"); B = os.environ.get("BT_TO", "2026-12-31"); INV = os.environ.get("BT_INVERT", "0") == "1"; RECUT = os.environ.get("BT_RECUT", "0") == "1"
ONLY = os.environ.get("BT_ONLY")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else None
        except Exception as e:
            print(f"BTB|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10)
            conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
q("""CREATE TABLE IF NOT EXISTS nba_score.bin_tier_coef (prop text, side text, tier int, mo date, b int, mp float8, d float8, n int, PRIMARY KEY (prop, side, tier, mo, b))""")
q("""CREATE TABLE IF NOT EXISTS nba_score.bin_tier_cuts (k text PRIMARY KEY, c1 float8, c2 float8)""")
cuts = {r[0]: (r[1], r[2]) for r in q("SELECT k, c1, c2 FROM nba_score.bin_tier_cuts")}
# trailing-10 minutes per (player, date), strictly before the date (same rule as the apply path)
pg = pd.DataFrame(q("""SELECT nba_player_id::text, game_date, "min"::float FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL AND "min" > 0 ORDER BY 1, 2"""), columns=["pid", "gd", "mn"])
pg["gd"] = pd.to_datetime(pg.gd)
pg["m10"] = pg.groupby("pid")["mn"].transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean())
m10 = pg.dropna(subset=["m10"]).drop_duplicates(["pid", "gd"])[["pid", "gd", "m10"]]
print(f"BTB|minutes rows|{len(m10):,}", flush=True)
if RECUT or "min" not in cuts:
    parts = []
    for s in pd.date_range("2024-11-04", "2026-12-03", freq="14D"):
        lo = s.date(); hi = min(s + pd.Timedelta(days=13), pd.Timestamp("2026-12-03")).date()
        parts.append(pd.DataFrame(q("""SELECT f.game_date, f.player_id::text FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
            WHERE f.game_date BETWEEN %s AND %s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL""", (lo, hi)), columns=["gd", "pid"]))
    a = pd.concat(parts, ignore_index=True); a["gd"] = pd.to_datetime(a.gd)
    a = a.merge(m10, on=["pid", "gd"], how="inner")
    c = np.quantile(a.m10.values, [1 / NT, 2 / NT]); cuts["min"] = (float(c[0]), float(c[1])); del a, parts
    q("INSERT INTO nba_score.bin_tier_cuts (k, c1, c2) VALUES ('min', %s, %s) ON CONFLICT (k) DO UPDATE SET c1=EXCLUDED.c1, c2=EXCLUDED.c2", cuts["min"])
for (prop, side), (mode, K) in BTK.items():
    if mode in ("line", "linetop") and (prop not in cuts or RECUT):
        ln = np.array([float(r[0]) for r in q("""SELECT f.line FROM nba_score.final_hp_v2 f WHERE f.prop=%s AND f.ladder_offset=0 AND f.game_date BETWEEN '2024-11-04' AND '2026-12-03' AND f.final_hp IS NOT NULL""", (prop,))])
        c = np.quantile(ln, [1 / NT, 2 / NT]) if mode == "line" else np.array([np.quantile(ln, 0.8), 1e9]); cuts[prop] = (float(c[0]), float(c[1]))
        q("INSERT INTO nba_score.bin_tier_cuts (k, c1, c2) VALUES (%s, %s, %s) ON CONFLICT (k) DO UPDATE SET c1=EXCLUDED.c1, c2=EXCLUDED.c2", (prop, cuts[prop][0], cuts[prop][1]))
print("BTB|cuts|" + "|".join(f"{k}={v[0]:.4f},{v[1]:.4f}" for k, v in sorted(cuts.items())), flush=True)
old = {}
if INV:
    for r in q("SELECT prop, side, tier, mo, b, mp, d FROM nba_score.bin_tier_coef ORDER BY prop, side, tier, mo, b"):
        old.setdefault((r[0], r[1], r[2], r[3]), []).append((r[5], r[6]))
    print(f"BTB|loaded {len(old):,} applied coefficient sets for inversion", flush=True)
keys = [k for k in BTK if (not ONLY) or f"{k[0]}:{k[1]}" in ONLY.split(",")]
new_rows = []
for (prop, side) in keys:
    mode, K = BTK[(prop, side)]; t0 = time.time()
    rows = q("""SELECT f.game_date, f.player_id::text, f.line::float8, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.game_date BETWEEN %s AND %s""", (prop, side, A, B))
    if not rows: print(f"BTB|{prop}|{side}|no rows", flush=True); continue
    d = pd.DataFrame(rows, columns=["gd", "pid", "line", "p", "y"]); d["gd"] = pd.to_datetime(d["gd"])
    if mode == "min":
        d = d.merge(m10, on=["pid", "gd"], how="inner"); val = d.m10.values; c = cuts["min"]
    else:
        val = d.line.values; c = cuts[prop]
    d["tier"] = np.searchsorted(np.array(c), val, side="right")
    d["mo"] = d["gd"].dt.to_period("M").dt.to_timestamp().dt.date
    p = d["p"].to_numpy().astype("float64").clip(1e-4, 1 - 1e-4)
    if INV:
        zp = logit(p).copy(); z0 = zp.copy(); moa = d["mo"].to_numpy(); tia = d["tier"].to_numpy()
        for mo in d["mo"].unique():
            for tr in range(NT):
                cand = [m for (pp, ss, tt, m) in old if pp == prop and ss == side and tt == tr and m <= mo]
                if not cand: continue
                st = old[(prop, side, tr, max(cand))]; mps = np.array([x[0] for x in st]); ds = np.array([x[1] for x in st])
                idx = np.where((moa == mo) & (tia == tr))[0]
                if len(idx) == 0: continue
                z = z0[idx].copy()
                for _ in range(30):
                    z = z0[idx] - np.interp(sig(z), mps, ds)
                zp[idx] = z
        p = sig(zp).clip(1e-4, 1 - 1e-4)
    d["p"] = p; d["b"] = np.minimum((p * NB).astype(int), NB - 1)
    n_sets = 0
    for tr in ([1] if mode == "linetop" else range(NT)):
        dt = d[d.tier == tr]
        for mo in sorted(d["mo"].unique()):
            pool = dt[dt["mo"] < mo]
            if len(pool) < 100: continue
            g = pool.assign(r=pool["y"] - pool["p"], w=pool["p"] * (1 - pool["p"])).groupby("b").agg(S1=("r", "sum"), I=("w", "sum"), SP=("p", "sum"), N=("p", "size"))
            if len(g) < 3: continue
            for b, r in g.iterrows():
                new_rows.append((prop, side, tr, mo, int(b), float(r.SP / r.N), float(r.S1 / (r.I + K)), int(r.N)))
            n_sets += 1
    print(f"BTB|{prop}|{side}|{mode}|K={K:g}|legs={len(d):,}|month sets={n_sets}|{time.time()-t0:.0f}s", flush=True)
with conn.cursor() as cc:
    for (prop, side) in keys:
        cc.execute("DELETE FROM nba_score.bin_tier_coef WHERE prop=%s AND side=%s", (prop, side))
    cc.executemany("INSERT INTO nba_score.bin_tier_coef (prop, side, tier, mo, b, mp, d, n) VALUES (%s,%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", new_rows)
print(f"BTB|written {len(new_rows):,} rows", flush=True)
print("BTB|DONE", flush=True)
