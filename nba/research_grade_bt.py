"""Grades LL3 (bin_tier_coef): per season log-loss of stored final_hp_v2 (post-LL3) vs the recovered pre-LL3 probability. delta e-4 = post - pre, negative = better. Mirrors research_bt_build.py tiering + inversion."""
import os, psycopg
import numpy as np, pandas as pd
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(s, a=None):
    with conn.cursor() as c:
        c.execute(s, a); return c.fetchall()
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
BTK = {("double_double", "Under"): "line", ("stocks", "Over"): "min", ("steals", "Under"): "min", ("rebounds", "Over"): "min", ("points", "Under"): "linetop", ("pra", "Over"): "linetop", ("pra", "Under"): "linetop"}
cuts = {r[0]: (r[1], r[2]) for r in q("SELECT k, c1, c2 FROM nba_score.bin_tier_cuts")}
old = {}
for r in q("SELECT prop, side, tier, mo, b, mp, d FROM nba_score.bin_tier_coef ORDER BY prop, side, tier, mo, b"):
    old.setdefault((r[0], r[1], r[2], r[3]), []).append((r[5], r[6]))
pg = pd.DataFrame(q("""SELECT nba_player_id::text, game_date, "min"::float FROM nba_stats.player_game_log WHERE game_date >= '2023-10-01' AND "min" IS NOT NULL AND "min" > 0 ORDER BY 1, 2"""), columns=["pid", "gd", "mn"])
pg["gd"] = pd.to_datetime(pg.gd)
pg["m10"] = pg.groupby("pid")["mn"].transform(lambda s: s.shift(1).rolling(10, min_periods=5).mean())
m10 = pg.dropna(subset=["m10"]).drop_duplicates(["pid", "gd"])[["pid", "gd", "m10"]]
for (prop, side), mode in BTK.items():
    rows = q("""SELECT f.season, f.game_date, f.player_id::text, f.line::float8, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
        ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.game_date>='2024-10-22'""", (prop, side))
    if not rows: print(f"GBT|{prop}|{side}|no rows"); continue
    d = pd.DataFrame(rows, columns=["s", "gd", "pid", "line", "p", "y"]); d["gd"] = pd.to_datetime(d.gd)
    if mode == "min":
        d = d.merge(m10, on=["pid", "gd"], how="inner"); val = d.m10.values; c = cuts["min"]
    else:
        val = d.line.values; c = cuts[prop]
    d["tier"] = np.searchsorted(np.array(c), val, side="right")
    d["mo"] = d.gd.dt.to_period("M").dt.to_timestamp().dt.date
    z0 = logit(d.p.to_numpy().astype(float)); zp = z0.copy(); moa = d.mo.to_numpy(); tia = d.tier.to_numpy()
    for mo in d.mo.unique():
        for tr in range(3):
            cand = [m for (pp, ss, tt, m) in old if pp == prop and ss == side and tt == tr and m <= mo]
            if not cand: continue
            st = old[(prop, side, tr, max(cand))]; mps = np.array([x[0] for x in st]); ds = np.array([x[1] for x in st])
            idx = np.where((moa == mo) & (tia == tr))[0]
            if len(idx) == 0: continue
            z = z0[idx].copy()
            for _ in range(30): z = z0[idx] - np.interp(sig(z), mps, ds)
            zp[idx] = z
    d["pre"] = sig(zp)
    for s, g in d.groupby("s"):
        y = g.y.to_numpy(); a = ll(g.p.to_numpy(), y); b = ll(g.pre.to_numpy(), y)
        print(f"GBT|{prop}|{side}|{s}|n={len(g)}|post={a:.5f}|pre={b:.5f}|delta_e4={(a - b) * 1e4:+.2f}", flush=True)
print("GBT|DONE")
