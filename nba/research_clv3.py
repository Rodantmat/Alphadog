#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - can the window->close consensus move on UD Under rebounds be predicted at P3 time from PRIOR-game features only (no leakage)?
Features (prior games only): gap=line-trail10 reb mean, mindelta=last-game min - trail10 min mean, rest days.
Prints CLV3| lines: feature bucket -> n, mean Under-side move (prob pts), share down>2pts, hit, breakeven."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
pn = {pid: n.lower() for pid, n in conn.execute("SELECT replace(player_id::text,'nba_',''), full_name FROM nba_ref.players").fetchall() if n}
W = {}; C = {}
for lab, D in (("window", W), ("close", C)):
    for d, pl, ln, p in conn.execute("SELECT game_date, lower(player), line, p_over_mean FROM nba_market.market_consensus WHERE snapshot_label=%s AND p_over_mean IS NOT NULL AND market_key='player_rebounds' AND game_date<'2026-06-14'", (lab,)):
        D[(d, pl, float(ln))] = float(p)
log = defaultdict(list)
for pid, d, reb, mn in conn.execute("SELECT replace(player_id::text,'nba_',''), game_date, reb, min FROM nba_stats.player_game_log WHERE reb IS NOT NULL AND min IS NOT NULL ORDER BY game_date"):
    try: m = float(mn)
    except Exception: continue
    log[pid].append((d, float(reb), m))
rows = conn.execute("SELECT game_date, replace(player_id::text,'nba_',''), line, won, breakeven FROM nba_research.legs_graded WHERE app='underdog' AND side='Under' AND prop='rebounds' AND line_type='regular' AND game_date<'2026-06-14' AND line IS NOT NULL").fetchall()
recs = []
for d, pid, ln, won, be in rows:
    k = (d, pn.get(pid), float(ln))
    if k not in W or k not in C: continue
    g = [x for x in log.get(pid, []) if x[0] < d]
    if len(g) < 10: continue
    t = g[-10:]
    gap = float(ln) - np.mean([x[1] for x in t]); md = g[-1][2] - np.mean([x[2] for x in t]); rest = (d - g[-1][0]).days
    mv = -(C[k] - W[k])
    recs.append((gap, md, rest, mv, float(won), float(be)))
print(f"CLV3|matched_legs={len(recs)}", flush=True)
A = np.array(recs)
def rep(name, mask):
    s = A[mask]
    if len(s) < 30: return
    print(f"CLV3|{name}|n={len(s)}|mean_move={100*s[:,3].mean():+.2f}pts|dn2={100*(s[:,3]<-.02).mean():.1f}%|up2={100*(s[:,3]>.02).mean():.1f}%|hit={100*s[:,4].mean():.1f}|be={100*s[:,5].mean():.1f}", flush=True)
for nm, col, cuts in (("gap", 0, (-9, -1.5, -.5, .5, 1.5, 9)), ("mindelta", 1, (-99, -6, -2, 2, 6, 99)), ("rest", 2, (0, 1.5, 2.5, 3.5, 99))):
    for lo, hi in zip(cuts[:-1], cuts[1:]):
        rep(f"{nm}[{lo},{hi})", (A[:, col] >= lo) & (A[:, col] < hi))
for c in (0, 1, 2):
    r = np.corrcoef(A[:, c], A[:, 3])[0, 1]
    print(f"CLV3|corr_move_vs_feat{c}|r={r:+.3f}|n={len(A)}", flush=True)
