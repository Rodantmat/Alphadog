"""Builds nba_score.line_layer_coef (LL1): per (prop, side, line, month) ridge logit recalibration  z' = z + a + b*z,
fit on ladder_offset=0 legs of strictly EARLIER months (as-of), against cal_truth. Applied by nba/prop_layer_v1.py after PL1/RC1 (FE_PROP_LAYER=1).
Studies 2026-12-06 (nba/research_line_layer.py walk-forward, log-loss delta, negative = better; lam is the ridge strength in equivalent legs):
 assists lam100 -5.1/-17.9/-4.2e-4, stocks -16.3/-7.0/-20.1, steals -19.4/-31.5/-30.9 (all 3 seasons); thin props (2026-27 only): ftm -35.2, fta -27.7, oreb -9.6, double_double -76.3 (lam100), fgm -0.7 (lam300).
 Not wired (worse in >=1 season): rebounds, points, pra, pts_ast, pts_reb, reb_ast, threes_made, blocks, turnovers, fga, fg3a, personal_fouls.
LL_INVERT=0 (default): the stored final_hp_v2 is PRE-LL -> use as the training pool directly.
LL_INVERT=1: the stored final_hp_v2 is POST-LL -> the pre-LL logit is recovered exactly with the coefficients that were applied (read from the existing table):
 z_pre = (z_post - a) / (1 + b). Fit is sequential by month, so the new table is a pure function of the data. Deterministic: same input -> same table.
"""
import os, time, psycopg
import numpy as np, pandas as pd
LL = {"assists": 100.0, "stocks": 100.0, "steals": 100.0, "ftm": 100.0, "fta": 100.0, "oreb": 100.0, "double_double": 100.0, "fgm": 300.0, "blocks": 1000.0}
# data-sufficiency gate: the layer switches on for a prop only once the as-of pool holds at least this many legs (same rule live and back data). blocks: fitted on thinner early history it loses in 2024-25, gain -3.1e-4 / -6.0e-4 in 2025-26 / 2026-27 once the pool is 30,000+ legs (study 2026-12-07).
LLMIN = {"blocks": 30000}
A = os.environ.get("LL_FROM", "2024-10-22"); B = os.environ.get("LL_TO", "2026-12-31"); INV = os.environ.get("LL_INVERT", "0") == "1"
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else None
        except Exception as e:
            print(f"LL|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10)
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
q("""CREATE TABLE IF NOT EXISTS nba_score.line_layer_coef (prop text, side text, line numeric, mo date, a float8, b float8, n int, PRIMARY KEY (prop, side, line, mo))""")
old = {}
if INV:
    for r in q("SELECT prop, side, line::float8, mo, a, b FROM nba_score.line_layer_coef"): old[(r[0], r[1], r[2], r[3])] = (r[4], r[5])
    print(f"LL|loaded {len(old):,} applied coefficients for inversion", flush=True)
new_rows = []
for prop, lam in LL.items():
    t0 = time.time()
    rows = q("""SELECT f.game_date, f.side, f.line::float8, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                WHERE f.prop=%s AND f.ladder_offset=0 AND f.game_date BETWEEN %s AND %s""", (prop, A, B))
    if not rows: print(f"LL|{prop}|no rows", flush=True); continue
    d = pd.DataFrame(rows, columns=["d", "side", "line", "hp", "y"]); d["d"] = pd.to_datetime(d["d"])
    d["mo"] = d["d"].dt.to_period("M").dt.to_timestamp().dt.date
    d["z"] = logit(d["hp"].to_numpy())
    if INV:
        a_ = np.array([old.get((prop, s, l, m), (0.0, 0.0))[0] for s, l, m in zip(d["side"], d["line"], d["mo"])])
        b_ = np.array([old.get((prop, s, l, m), (0.0, 0.0))[1] for s, l, m in zip(d["side"], d["line"], d["mo"])])
        d["z"] = (d["z"].to_numpy() - a_) / (1 + b_)
    d["key"] = d["side"] + "|" + d["line"].astype(str)
    n_k = 0
    for mo in sorted(d["mo"].unique()):
        pool = d[d["mo"] < mo]
        if len(pool) < max(100, LLMIN.get(prop, 0)): continue
        for key, g in pool.groupby("key"):
            if len(g) < 30: continue
            th = fit(g["z"].to_numpy(), g["y"].to_numpy(), lam)
            s, l = key.split("|"); new_rows.append((prop, s, float(l), mo, float(th[0]), float(th[1]), int(len(g)))); n_k += 1
    print(f"LL|{prop}|lam={lam:g}|legs={len(d):,}|coefficients={n_k:,}|{time.time()-t0:.0f}s", flush=True)
# future months (live): the latest pool is applied to any month after the last one (written for the next 2 months)
with conn.cursor() as c:
    c.execute("DELETE FROM nba_score.line_layer_coef")
    c.executemany("INSERT INTO nba_score.line_layer_coef (prop, side, line, mo, a, b, n) VALUES (%s,%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", new_rows)
print(f"LL|written {len(new_rows):,} rows", flush=True)
print("LL|DONE", flush=True)
