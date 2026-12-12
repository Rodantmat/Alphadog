"""Builds nba_score.player_resid_coef (LL5): per (prop, side, player, month) as-of ridge residual offset on the logit, applied AFTER LL3 (nba/prop_layer_v1.py, FE_PLAYER_LAYER=1).
For game month m the offset is d = sum(y - p) / (sum p(1-p) + K) over the player's legs of the same prop/side in strictly earlier months (p = the LL5 input = post-LL3 final_hp); z' = z + d.
Study 2026-12-08 (research_player_resid.py, walk-forward log-loss delta x1e-4 on all legs of the prop/side, 24-25 / 25-26 / 26-27, negative = better):
  threes_made Over K=50 -6.20/-6.31/-11.58; threes_made Under K=100 -0.40/-5.24/-5.77; stocks Over K=50 -3.22/-2.85/-8.71.
  thin 2026-27-only props (K=100, wired at the smaller strength): double_double Over -3.84, Under -4.60; fta Over -0.71; oreb Under -0.74; personal_fouls Over -0.82, Under -0.33; fantasy_score Over -0.53.
Exact inversion: PR_INVERT=1 treats the stored final_hp_v2 as POST-LL5 and recovers the input per leg with z0 = z - d_applied (d read from the existing table for the leg's (prop, side, player, month)); the table is then rebuilt from the recovered inputs.
Env: PR_INVERT (0/1), PR_ONLY (comma list prop:side), PR_FROM (2024-10-22), PR_TO (2026-12-31)."""
import os, time, psycopg
import numpy as np, pandas as pd
PRK = {("threes_made", "Over"): 30.0, ("threes_made", "Under"): 100.0, ("stocks", "Over"): 30.0,
       ("double_double", "Over"): 30.0, ("double_double", "Under"): 30.0, ("fta", "Over"): 30.0, ("oreb", "Under"): 30.0,
       ("personal_fouls", "Over"): 20.0, ("personal_fouls", "Under"): 30.0, ("fantasy_score", "Over"): 30.0,
       ("blocks", "Over"): 20.0, ("blocks", "Under"): 20.0, ("steals", "Over"): 30.0, ("steals", "Under"): 30.0, ("turnovers", "Over"): 30.0,
       ("fg3a", "Over"): 30.0, ("fg3a", "Under"): 30.0, ("two_pointers_made", "Over"): 30.0}  # K retuned 2026-12-08 21:10Z on final_hp_v2_prepr (PR_SRC study); dd Over / threes_made / stocks pending
A = os.environ.get("PR_FROM", "2024-10-22"); B = os.environ.get("PR_TO", "2026-12-31"); INV = os.environ.get("PR_INVERT", "0") == "1"; ONLY = os.environ.get("PR_ONLY")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(sql, args=None):
    global conn
    for t in range(6):
        try:
            with conn.cursor() as c:
                c.execute(sql, args)
                return c.fetchall() if c.description else None
        except Exception as e:
            print(f"PRB|retry|{type(e).__name__}|{e}", flush=True); time.sleep(10)
            conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    raise SystemExit("query failed")
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
q("""CREATE TABLE IF NOT EXISTS nba_score.player_resid_coef (prop text, side text, mo date, pid text, d float8, n int, PRIMARY KEY (prop, side, mo, pid))""")
keys = [k for k in PRK if (not ONLY) or f"{k[0]}:{k[1]}" in ONLY.split(",")]
new_rows = []
for (prop, side) in keys:
    K = PRK[(prop, side)]; t0 = time.time()
    rows = q("""SELECT f.game_date, f.player_id::text, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
                ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL AND f.game_date BETWEEN %s AND %s""", (prop, side, A, B))
    if not rows:
        print(f"PRB|{prop}|{side}|no rows", flush=True); continue
    d = pd.DataFrame(rows, columns=["gd", "pid", "p", "y"]); d["gd"] = pd.to_datetime(d.gd)
    d["mo"] = d.gd.dt.to_period("M").dt.to_timestamp().dt.date
    p = d.p.to_numpy().astype("float64").clip(1e-4, 1 - 1e-4)
    if INV:
        old = {(r[0], r[1]): r[2] for r in q("SELECT mo, pid, d FROM nba_score.player_resid_coef WHERE prop=%s AND side=%s", (prop, side))}
        off = np.array([old.get((m, pid), 0.0) for m, pid in zip(d.mo, d.pid)])
        p = sig(logit(p) - off).clip(1e-4, 1 - 1e-4)
    d["p"] = p; d["r"] = d.y - d.p; d["w"] = d.p * (1 - d.p)
    g = d.groupby(["pid", "mo"], as_index=False).agg(S1=("r", "sum"), I=("w", "sum"), N=("p", "size")).sort_values(["pid", "mo"])
    for c in ("S1", "I", "N"):
        g["c" + c] = g.groupby("pid")[c].cumsum()          # inclusive of this month: used for the NEXT month
    mos = sorted(d.mo.unique())
    # row for (pid, month m) = cumulative through the latest month < m in which the player had legs; emitted for every month >= first month after the player's first leg
    first = g.groupby("pid").mo.min().to_dict()
    gi = {pid: grp[["mo", "cS1", "cI", "cN"]].to_numpy() for pid, grp in g.groupby("pid")}
    n_rows = 0
    for pid, arr in gi.items():
        for m in mos:
            if m <= first[pid]:
                continue
            prior = arr[arr[:, 0] < m]
            if len(prior) == 0:
                continue
            _, s1, ii, nn = prior[-1]
            new_rows.append((prop, side, m, pid, float(s1 / (ii + K)), int(nn))); n_rows += 1
    print(f"PRB|{prop}|{side}|K={K:g}|legs={len(d):,}|rows={n_rows:,}|{time.time()-t0:.0f}s", flush=True)
with conn.cursor() as cc:
    for (prop, side) in keys:
        cc.execute("DELETE FROM nba_score.player_resid_coef WHERE prop=%s AND side=%s", (prop, side))
    cc.executemany("INSERT INTO nba_score.player_resid_coef (prop, side, mo, pid, d, n) VALUES (%s,%s,%s,%s,%s,%s) ON CONFLICT DO NOTHING", new_rows)
print(f"PRB|written {len(new_rows):,} rows", flush=True)
print("PRB|DONE", flush=True)
