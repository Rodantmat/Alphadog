#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - schedule density (rest, 3-in-4) and form trend (min / fga last5 vs last20) buckets on UD+PP regular legs, prior games only.
Per app x prop x side x bucket: n, days, hit, breakeven, edge, roi, day-clustered t. Prints FS| lines (n>=300)."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
log = defaultdict(list)
for pid, d, mn, fga in conn.execute("SELECT replace(player_id::text,'nba_',''), game_date, min, fga FROM nba_stats.player_game_log WHERE min IS NOT NULL ORDER BY game_date"):
    try: m = float(mn); f = float(fga) if fga is not None else 0.0
    except Exception: continue
    log[pid].append((d, m, f))
rows = conn.execute("SELECT game_date, app, prop, side, replace(player_id::text,'nba_',''), won, breakeven, mult FROM nba_research.legs_graded WHERE app IN ('underdog','prizepicks') AND line_type='regular' AND won IS NOT NULL").fetchall()
agg = defaultdict(list)
for d, app, prop, side, pid, w, be, m in rows:
    g = [x for x in log.get(pid, []) if x[0] < d]
    if len(g) < 20: continue
    rest = (d - g[-1][0]).days
    n4 = sum(1 for x in g[-3:] if (d - x[0]).days <= 3)
    dens = "b2b" if rest <= 1 else "3in4" if n4 >= 2 else "rest2" if rest == 2 else "rest3+"
    m5 = np.mean([x[1] for x in g[-5:]]); m20 = np.mean([x[1] for x in g[-20:]])
    f5 = np.mean([x[2] for x in g[-5:]]); f20 = np.mean([x[2] for x in g[-20:]])
    dm = m5 - m20; df = f5 - f20
    mt = "min_dn" if dm < -2 else "min_up" if dm > 2 else "min_flat"
    ft = "fga_dn" if df < -1.5 else "fga_up" if df > 1.5 else "fga_flat"
    r = float(w) * float(m) - 1.0
    for key in (("D", dens), ("M", mt), ("F", ft)):
        agg[(app, prop, side, key[1])].append((d, float(w), float(be), r))
for k, L in sorted(agg.items()):
    if len(L) < 300: continue
    dd = defaultdict(float)
    for d, w, be, r in L: dd[d] += r
    ex = np.array(list(dd.values())); t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
    hit = np.mean([x[1] for x in L]); be = np.mean([x[2] for x in L]); roi = np.mean([x[3] for x in L])
    print(f"FS|{k[0]}|{k[1]}|{k[2]}|{k[3]}|n={len(L)}|days={len(dd)}|hit={100*hit:.1f}|be={100*be:.1f}|edge={100*(hit-be):+.1f}|roi={100*roi:+.1f}%|t_day={t:+.2f}", flush=True)
