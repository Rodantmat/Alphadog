"""Study LL5 candidate (2026-12-08): per-(prop, side, player) as-of ridge residual offset on the logit, applied after the full chain (final_hp_v2).
For month m the player offset is d = sum(y - p) / (sum p(1-p) + K) over that player's legs of the same prop/side in strictly earlier months (as-of, no leakage); z' = z + d.
Output: PRS|prop|side|K=..|24-25=..|25-26=..|26-27=..|ALLNEG/mixed (log-loss delta x1e-4 on ALL legs of the prop/side, negative = better) and PRN|n legs with an offset.
Env: PR_PROPS (comma list, default threes_made,reb_ast,stocks,assists,points,rebounds), PR_KS (default 30,100,300,1000), PR_MINN (min prior legs for the player, default 0)."""
import os, time, psycopg
import numpy as np, pandas as pd
PROPS = os.environ.get("PR_PROPS", "threes_made,reb_ast,stocks,assists,points,rebounds").split(",")
KS = [float(x) for x in os.environ.get("PR_KS", "30,100,300,1000").split(",")]
MINN = int(os.environ.get("PR_MINN", "0"))
SRC = os.environ.get("PR_SRC", "final_hp_v2")   # e.g. final_hp_v2_prepr = the pre-LL5 inputs, to tune K on the true LL5 input
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args); return c.fetchall()
        except Exception as e:
            print(f"PR|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def ll(p, y): p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def season(gd): return np.where(gd < "2025-09-01", "24-25", np.where(gd < "2026-09-01", "25-26", "26-27"))
for prop in PROPS:
    for side in ("Over", "Under"):
        t0 = time.time()
        rows = q("""SELECT f.game_date::text, f.player_id::text, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                    ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                    WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL AND f.game_date>='2024-11-04'""".replace("final_hp_v2", SRC), (prop, side))
        if not rows:
            continue
        d = pd.DataFrame(rows, columns=["gd", "pid", "p", "y"]); d["p"] = d.p.clip(1e-4, 1 - 1e-4)
        d["mo"] = d.gd.str[:7]; d["r"] = d.y - d.p; d["w"] = d.p * (1 - d.p); d["s"] = season(d.gd)
        g = d.groupby(["pid", "mo"], as_index=False).agg(S1=("r", "sum"), I=("w", "sum"), N=("p", "size")).sort_values(["pid", "mo"])
        for c in ("S1", "I", "N"):
            g["c" + c] = g.groupby("pid")[c].cumsum() - g[c]   # strictly earlier months
        d = d.merge(g[["pid", "mo", "cS1", "cI", "cN"]], on=["pid", "mo"], how="left")
        base = ll(d.p.values, d.y.values); z = logit(d.p.values)
        for K in KS:
            off = np.where(d.cN.values >= max(MINN, 1), d.cS1.values / (d.cI.values + K), 0.0)
            new = ll(sig(z + off), d.y.values)
            res = {s: float(1e4 * (new[d.s.values == s] - base[d.s.values == s]).mean()) if (d.s.values == s).any() else None for s in ("24-25", "25-26", "26-27")}
            vals = [v for v in res.values() if v is not None]
            tag = "ALLNEG" if vals and all(v < 0 for v in vals) else "mixed"
            print(f"PRS|{prop}|{side}|K={K:g}|24-25={res['24-25'] if res['24-25'] is None else format(res['24-25'], '+.2f')}|25-26={format(res['25-26'], '+.2f') if res['25-26'] is not None else None}|26-27={format(res['26-27'], '+.2f') if res['26-27'] is not None else None}|{tag}", flush=True)
        print(f"PRN|{prop}|{side}|legs={len(d):,}|with offset={(d.cN.values >= 1).sum():,}|{time.time()-t0:.0f}s", flush=True)
print("PR|DONE", flush=True)
