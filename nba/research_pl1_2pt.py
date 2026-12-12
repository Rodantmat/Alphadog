"""PL1 grid for the derived props two_pointers_made / two_pointers_attempted (read-only).
Takes the stored final_hp_v2 (CMAP_TWIN replay, pre-PL1 for these props) near rungs |offset|<=2 with cal_truth outcomes, applies the PL1 formula
z' = logit(final_hp) + s*(a*logit(P_NB(stat>line|mu,k)) + b*ln(opp_allowed/league)) from prop_layer_v1 for a grid of (k, a, b), reports log-loss delta x1e-4 per split.
Env: P2_FROM (2026-10-22), P2_TO (2026-12-09). Negative delta = better.  Output: P2|prop|k|a|b|early|late|all."""
import os, sys, time, psycopg
import numpy as np, pandas as pd
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import prop_layer_v1 as PL
A = os.environ.get("P2_FROM", "2026-10-22"); B = os.environ.get("P2_TO", "2026-12-09")
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
COLS = {"two_pointers_made": "(fgm - fg3m)", "two_pointers_attempted": "(fga - fg3a)"}
for prop, col in COLS.items():
    t0 = time.time()
    cur = conn.cursor()
    cur.execute("""SELECT f.game_date, f.game_id::text, f.player_id::text, f.side, f.line::float8, f.final_hp::float8, t.won::int
                   FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
                   WHERE f.prop=%s AND abs(f.ladder_offset)<=2 AND f.final_hp IS NOT NULL AND f.game_date BETWEEN %s AND %s""", (prop, A, B))
    d = pd.DataFrame(cur.fetchall(), columns=["game_date", "game_id", "player_id", "side", "line", "p", "y"])
    print(f"P2|{prop}|rows={len(d)}", flush=True)
    st = PL._store(conn, col); cal = PL._calendar(conn)
    feats = {}
    for gd, gid, pid in set(zip(d.game_date, d.game_id, d.player_id)):
        feats[(gd, gid, pid)] = PL._features(st, cal, dict(hl=40, k0=100), gd, gid, pid)
    def ll(p, y):
        p = np.clip(p, 1e-6, 1 - 1e-6); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
    base = ll(d.p.to_numpy(), d.y.to_numpy())
    early = (d.game_date < pd.Timestamp("2026-11-09").date()).to_numpy()
    for k in (5, 15, 40):
        pn = np.array([PL._nb_over(feats[(g, i, p)][0], k, l) if feats[(g, i, p)] else np.nan for g, i, p, l in zip(d.game_date, d.game_id, d.player_id, d.line)])
        fo = np.array([feats[(g, i, p)][1] if feats[(g, i, p)] else 0.0 for g, i, p in zip(d.game_date, d.game_id, d.player_id)])
        have = ~np.isnan(pn); s = np.where(d.side == "Over", 1.0, -1.0); z0 = PL._logit(d.p.to_numpy())
        for a in (0.0, 0.02, 0.05, 0.10, 0.20):
            for b in (0.0, 0.25, 0.5, 1.0):
                if a == 0.0 and b == 0.0: continue
                z = z0 + np.where(have, s * (a * PL._logit(np.where(have, pn, 0.5)) + b * fo), 0.0)
                new = ll(PL._sigmoid(z), d.y.to_numpy()); dl = (new - base) * 1e4
                print(f"P2|{prop}|k={k}|a={a}|b={b}|early={dl[early].mean():+.2f}|late={dl[~early].mean():+.2f}|all={dl.mean():+.2f}", flush=True)
    print(f"P2|{prop}|done|{time.time()-t0:.0f}s", flush=True)
print("P2|DONE", flush=True)
