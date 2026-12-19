#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - negative-filter interaction on ranked picks: UD (and PP) Under rebounds, top-N/day by hit_rate_est, with filters on prior-game form (fga_dn, min_dn) and rest.
Prints FL| lines: block (post/pre/last/old/all), filter, N, legs, days, hit, be, leg_roi, t_day."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
log = defaultdict(list)
for pid, d, mn, fga in conn.execute("SELECT replace(player_id::text,'nba_',''), game_date, min, fga FROM nba_stats.player_game_log WHERE min IS NOT NULL ORDER BY game_date"):
    try: log[pid].append((d, float(mn), float(fga) if fga is not None else 0.0))
    except Exception: pass
def blk(d):
    s = str(d)
    return "post" if s >= "2026-11-07" else "pre" if s >= "2026-07-01" else "last" if s >= "2025-07-01" else "old"
def feats(pid, d):
    g = [x for x in log.get(pid, []) if x[0] < d]
    if len(g) < 20: return None
    dm = np.mean([x[1] for x in g[-5:]]) - np.mean([x[1] for x in g[-20:]])
    df = np.mean([x[2] for x in g[-5:]]) - np.mean([x[2] for x in g[-20:]])
    return dm, df, (d - g[-1][0]).days
for app in ("underdog", "prizepicks"):
    rows = conn.execute("SELECT game_date, replace(player_id::text,'nba_',''), won, breakeven, mult, hit_rate_est FROM nba_research.legs_graded WHERE app=%s AND side='Under' AND prop='rebounds' AND line_type='regular' AND hit_rate_est IS NOT NULL AND won IS NOT NULL", (app,)).fetchall()
    byd = defaultdict(list)
    for d, pid, w, be, m, h in rows:
        f = feats(pid, d)
        byd[d].append((float(h), float(w), float(be), float(m), f))
    ok = {"none": lambda f: True, "no_fga_dn": lambda f: f is not None and f[1] >= -1.5, "no_min_dn": lambda f: f is not None and f[0] >= -2, "no_fga_min_dn": lambda f: f is not None and f[1] >= -1.5 and f[0] >= -2, "need_fga_flat_up": lambda f: f is not None and f[1] >= -0.5, "no_b2b": lambda f: f is not None and f[2] >= 2}
    for N in (2, 3):
        for fn, fc in ok.items():
            out = defaultdict(list)
            for d, v in byd.items():
                pick = [x for x in sorted(v, key=lambda x: -x[0]) if fc(x[4])][:N]
                for x in pick: out[blk(d)].append((d, x[1], x[2], x[1] * x[3] - 1.0))
            for b in ("post", "pre", "last", "all"):
                L = [y for v in out.values() for y in v] if b == "all" else out.get(b, [])
                if len(L) < 30: continue
                dd = defaultdict(float)
                for d, w, be, r in L: dd[d] += r
                ex = np.array(list(dd.values())); t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
                print(f"FL|{app}|top{N}|{fn}|{b}|legs={len(L)}|days={len(dd)}|hit={100*np.mean([x[1] for x in L]):.1f}|be={100*np.mean([x[2] for x in L]):.1f}|leg_roi={100*np.mean([x[3] for x in L]):+.1f}%|t_day={t:+.2f}", flush=True)
