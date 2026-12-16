"""Blocks tail-shape study (read-only), 2026-12-16. Takes the stored FINAL final_hp_v2 for a prop (default blocks; env TL_PROP, TL_COL) at |ladder_offset|<=2
with cal_truth outcomes and tests, per season (24-25 / 25-26 / 26-27), two one-parameter families on top of the whole chain (log-loss delta x1e-4, negative = better):
  T  temperature  z' = alpha * z            (alpha < 1 pulls tails to the centre; per side Over / Under / both)
  P  extra PL1    z' = z + s*(a*logit(P_NB(stat>line|mu,k)) + b*ln(opp/league))  (k, a, b grid)
Output lines: TL|prop|family|params|side|24-25|25-26|26-27|ALLNEG/mixed. Wire only a setting that is negative in all 3 seasons (and passes the as-of rule).
Env: TL_PROP (blocks), TL_COL (blk), TL_FROM (2024-10-22), TL_TO (2026-12-02)."""
import os, sys, time, psycopg
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prop_layer_v1 as PL
PROP = os.environ.get("TL_PROP", "blocks"); COL = os.environ.get("TL_COL", "blk")
COL = {"stocks": "(stl + blk)", "reb_ast": "(COALESCE(reb,0)+COALESCE(ast,0))"}.get(COL, COL)
A = os.environ.get("TL_FROM", "2024-10-22"); B = os.environ.get("TL_TO", "2026-12-02")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
cur = conn.cursor()
cur.execute("""SELECT f.game_date, f.game_id::text, f.player_id::text, f.side, f.line::float8, f.final_hp::float8, t.won::int
               FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
               WHERE f.prop=%s AND abs(f.ladder_offset)<=2 AND f.final_hp IS NOT NULL AND f.game_date BETWEEN %s AND %s""", (PROP, A, B))
d = pd.DataFrame(cur.fetchall(), columns=["game_date", "game_id", "player_id", "side", "line", "p", "y"])
print(f"TL|{PROP}|rows={len(d):,}", flush=True)
def ll(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
y = d.y.to_numpy(); p0 = d.p.to_numpy(); z0 = PL._logit(p0); base = ll(p0, y)
gd = pd.to_datetime(d.game_date)
seas = np.where(gd < "2025-07-01", 0, np.where(gd < "2026-07-01", 1, 2))
over = (d.side == "Over").to_numpy(); s = np.where(over, 1.0, -1.0)
def rep(fam, params, side, new):
    dl = (ll(new, y) - base) * 1e4
    m = [dl[seas == k].mean() for k in range(3)]
    tag = "ALLNEG" if all(x < 0 for x in m) else "mixed"
    print(f"TL|{PROP}|{fam}|{params}|{side}|24-25={m[0]:+.2f}|25-26={m[1]:+.2f}|26-27={m[2]:+.2f}|{tag}", flush=True)
for alpha in (0.80, 0.85, 0.90, 0.95, 1.05):
    for side, mask in (("Over", over), ("Under", ~over), ("both", np.ones(len(d), bool))):
        z = np.where(mask, alpha * z0, z0); rep("T", f"alpha={alpha}", side, PL._sigmoid(z))
# PL1-style extra term
st = PL._store(conn, COL); cal = PL._calendar(conn)
feats = {}
for g, i, pl in set(zip(d.game_date, d.game_id, d.player_id)):
    feats[(g, i, pl)] = PL._features(st, cal, dict(hl=40, k0=100), g, i, pl)
for k in (5, 15, 40):
    pn = np.array([PL._nb_over(feats[(g, i, pl)][0], k, l) if feats[(g, i, pl)] else np.nan for g, i, pl, l in zip(d.game_date, d.game_id, d.player_id, d.line)])
    fo = np.array([feats[(g, i, pl)][1] if feats[(g, i, pl)] else 0.0 for g, i, pl in zip(d.game_date, d.game_id, d.player_id)])
    have = ~np.isnan(pn)
    for a in (-0.05, -0.02, 0.02, 0.05):
        for b in (0.0, 0.25):
            z = z0 + np.where(have, s * (a * PL._logit(np.where(have, pn, 0.5)) + b * fo), 0.0)
            rep("P", f"k={k},a={a},b={b}", "both", PL._sigmoid(z))
print("TL|DONE", flush=True)
