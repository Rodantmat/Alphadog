#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - does an 'avoid legs whose consensus moved against the side (window->close)' filter improve the UD Under rebounds baseline (top-N/day by hit_rate_est)?  Close exists through 2026-06-13 only. Prints CLV2| lines."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
pn = {pid: n.lower() for pid, n in conn.execute("SELECT replace(player_id::text,'nba_',''), full_name FROM nba_ref.players").fetchall() if n}
W = {}; C = {}
for lab, D in (("window", W), ("close", C)):
    for d, pl, ln, p in conn.execute("SELECT game_date, lower(player), line, p_over_mean FROM nba_market.market_consensus WHERE snapshot_label=%s AND p_over_mean IS NOT NULL AND market_key='player_rebounds' AND game_date<'2026-06-14'", (lab,)):
        D[(d, pl, float(ln))] = float(p)
rows = conn.execute("SELECT game_date, replace(player_id::text,'nba_',''), line, won, breakeven, mult, hit_rate_est FROM nba_research.legs_graded WHERE app='underdog' AND side='Under' AND prop='rebounds' AND line_type='regular' AND game_date<'2026-06-14' AND hit_rate_est IS NOT NULL AND line IS NOT NULL").fetchall()
byd = defaultdict(list)
for d, pid, ln, won, be, mult, hre in rows:
    pl = pn.get(pid); k = (d, pl, float(ln))
    mv = (-(C[k] - W[k])) if (k in W and k in C) else None  # Under: side prob = 1-p
    byd[d].append((float(hre), float(won), float(be), float(mult), mv))
def run(N, filt):
    legs = []; ds = set()
    for d, v in byd.items():
        v = sorted(v, key=lambda x: -x[0])
        if filt == "none": pick = v[:N]
        elif filt == "avoid_dn2": pick = [x for x in v if x[4] is None or x[4] >= -0.02][:N]
        elif filt == "need_up": pick = [x for x in v if x[4] is not None and x[4] > 0.0][:N]
        elif filt == "matched_only": pick = [x for x in v if x[4] is not None][:N]
        for x in pick: legs.append((d, x[1], x[2], x[1] * x[3] - 1.0)); ds.add(d)
    if not legs: return
    dd = defaultdict(list)
    for d, w, b, r in legs: dd[d].append((w - b, r))
    ex = np.array([sum(a for a, _ in v) for v in dd.values()])
    t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
    hit = np.mean([l[1] for l in legs]); be = np.mean([l[2] for l in legs]); roi = np.mean([l[3] for l in legs])
    print(f"CLV2|top{N}|{filt}|legs={len(legs)}|days={len(ds)}|hit={100*hit:.1f}|be={100*be:.1f}|leg_roi={100*roi:+.1f}%|t_day={t:+.2f}", flush=True)
for N in (1, 2, 3, 5, 8):
    for f in ("none", "matched_only", "avoid_dn2", "need_up"): run(N, f)
# movement buckets among ALL Under rebounds legs with a match
bk = defaultdict(list)
for v in byd.values():
    for x in v:
        if x[4] is None: continue
        b = "dn>2" if x[4] < -.02 else "dn.5-2" if x[4] < -.005 else "up>2" if x[4] > .02 else "up.5-2" if x[4] > .005 else "flat"
        bk[b].append((x[1], x[2], x[1] * x[3] - 1.0))
for b, v in sorted(bk.items()): print(f"CLV2|ALLUR|{b}|n={len(v)}|hit={100*np.mean([a for a,_,_ in v]):.1f}|be={100*np.mean([c for _,c,_ in v]):.1f}|roi={100*np.mean([r for *_,r in v]):+.1f}%", flush=True)
