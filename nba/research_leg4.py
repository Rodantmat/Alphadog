#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - leg-level cluster-by-day test: Sleeper Under steals (real boards), PP/UD Under rebounds. Prints LEG4| lines."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
def blk(d):
    s = str(d)
    return "post" if s >= "2026-11-07" else "pre" if s >= "2026-07-01" else "last" if s >= "2025-07-01" else "old"
def test(app, prop, side, N, rank):
    rows = conn.execute("SELECT game_date, replace(player_id::text,'nba_',''), line, won, breakeven, mult, " + rank + " FROM nba_research.legs_graded WHERE app=%s AND prop=%s AND side=%s AND line_type='regular' AND " + rank + " IS NOT NULL AND won IS NOT NULL", (app, prop, side)).fetchall()
    byd = defaultdict(list)
    for d, pid, ln, w, be, m, r in rows: byd[d].append((float(r), pid, float(w), float(be), float(m)))
    out = defaultdict(list); players = defaultdict(set)
    for d, v in byd.items():
        for r, pid, w, be, m in sorted(v, key=lambda x: -x[0])[:N]:
            out[blk(d)].append((d, w, be, w * m - 1.0)); players[blk(d)].add(pid)
    for b in ("post", "pre", "last", "old", "all"):
        L = [x for k, v in out.items() for x in v] if b == "all" else out.get(b, [])
        if len(L) < 10: continue
        dd = defaultdict(float)
        for d, w, be, r in L: dd[d] += (r)
        ex = np.array(list(dd.values())); t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
        pl = len(set().union(*players.values())) if b == "all" else len(players[b])
        print(f"LEG4|{app}|{prop}|{side}|top{N}|{rank}|{b}|legs={len(L)}|days={len(dd)}|players={pl}|hit={100*np.mean([x[1] for x in L]):.1f}|be={100*np.mean([x[2] for x in L]):.1f}|leg_roi={100*np.mean([x[3] for x in L]):+.1f}%|t_day={t:+.2f}", flush=True)
for N in (1, 2, 3, 5):
    for rk in ("hit_rate_est", "score_roi", "roi"):
        test("sleeper", "steals", "Under", N, rk)
for N in (2, 3):
    test("prizepicks", "rebounds", "Under", N, "hit_rate_est")
    test("sleeper", "points", "Under", N, "score_roi")
