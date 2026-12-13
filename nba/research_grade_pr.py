"""Grades LL5 (player_resid_coef): per season log-loss of stored final_hp_v2 (post-LL5) vs input recovered as z - d (exact). delta e-4 = post - pre, negative = better."""
import os, psycopg
import numpy as np, pandas as pd
conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
def q(s, a=None):
    with conn.cursor() as c:
        c.execute(s, a); return c.fetchall()
def logit(p): p = np.clip(p, 1e-4, 1 - 1e-4); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -20, 20)))
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return float(-np.mean(y * np.log(p) + (1 - y) * np.log(1 - p)))
KEYS = [("threes_made", "Over"), ("threes_made", "Under"), ("stocks", "Over"), ("double_double", "Over"), ("double_double", "Under"), ("fta", "Over"),
        ("oreb", "Under"), ("personal_fouls", "Over"), ("personal_fouls", "Under"), ("fantasy_score", "Over"), ("blocks", "Over"), ("blocks", "Under"),
        ("steals", "Over"), ("steals", "Under"), ("turnovers", "Over"), ("fg3a", "Over"), ("fg3a", "Under"), ("two_pointers_made", "Over")]
for prop, side in KEYS:
    rows = q("""SELECT f.season, f.game_date, f.player_id::text, f.final_hp::float8, t.won::int FROM nba_score.final_hp_v2 f JOIN nba_score.cal_truth t
        ON t.game_date=f.game_date AND t.player_id=f.player_id AND t.prop=f.prop AND t.line=f.line AND t.side=f.side
        WHERE f.prop=%s AND f.side=%s AND f.ladder_offset=0 AND f.final_hp IS NOT NULL AND f.game_date>='2024-10-22'""", (prop, side))
    if not rows: print(f"GPR|{prop}|{side}|no rows"); continue
    d = pd.DataFrame(rows, columns=["s", "gd", "pid", "p", "y"]); d["gd"] = pd.to_datetime(d.gd)
    d["mo"] = d.gd.dt.to_period("M").dt.to_timestamp().dt.date
    old = {(r[0], r[1]): r[2] for r in q("SELECT mo, pid, d FROM nba_score.player_resid_coef WHERE prop=%s AND side=%s", (prop, side))}
    off = np.array([old.get((m, pid), 0.0) for m, pid in zip(d.mo, d.pid)])
    d["pre"] = sig(logit(d.p.to_numpy().astype(float)) - off)
    for s, g in d.groupby("s"):
        y = g.y.to_numpy(); a = ll(g.p.to_numpy(), y); b = ll(g.pre.to_numpy(), y)
        print(f"GPR|{prop}|{side}|{s}|n={len(g)}|delta_e4={(a - b) * 1e4:+.2f}", flush=True)
print("GPR|DONE")
