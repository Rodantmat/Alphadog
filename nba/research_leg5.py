#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - robustness of Sleeper (real boards) / Fliff leads: top-N/day by rank, leg ROI with the best 5 and best 10 days removed, per-line distribution, share of ROI from top players. Prints L5| lines."""
import os, numpy as np, psycopg
from collections import defaultdict, Counter
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
def run(app, prop, side, N, rank):
    rows = conn.execute("SELECT game_date, replace(player_id::text,'nba_',''), line, won, breakeven, mult, " + rank + " FROM nba_research.legs_graded WHERE app=%s AND prop=%s AND side=%s AND line_type='regular' AND " + rank + " IS NOT NULL AND won IS NOT NULL", (app, prop, side)).fetchall()
    byd = defaultdict(list)
    for d, pid, ln, w, be, m, r in rows: byd[d].append((float(r), pid, float(ln), float(w), float(be), float(m)))
    picks = []
    for d, v in byd.items():
        for r, pid, ln, w, be, m in sorted(v, key=lambda x: -x[0])[:N]: picks.append((d, pid, ln, w, be, m, w * m - 1.0))
    if len(picks) < 20: return
    dd = defaultdict(float); cnt = defaultdict(int)
    for p in picks: dd[p[0]] += p[6]; cnt[p[0]] += 1
    days = sorted(dd, key=lambda d: -dd[d])
    def roi_without(k):
        drop = set(days[:k]); L = [p for p in picks if p[0] not in drop]
        return np.mean([p[6] for p in L]) if L else float("nan")
    roi = np.mean([p[6] for p in picks]); pc = Counter(p[1] for p in picks)
    top = pc.most_common(3)
    lines = Counter(p[2] for p in picks).most_common(4)
    # leave-one-player-out worst case
    byp = defaultdict(list)
    for p in picks: byp[p[1]].append(p[6])
    worst = min(np.mean([x for q, v in byp.items() if q != pid for x in v]) for pid in list(byp)[:60]) if len(byp) > 3 else float("nan")
    print(f"L5|{app}|{prop}|{side}|top{N}|{rank}|legs={len(picks)}|days={len(dd)}|players={len(byp)}|roi={100*roi:+.1f}%|no_best5={100*roi_without(5):+.1f}%|no_best10={100*roi_without(10):+.1f}%|loo_player_min={100*worst:+.1f}%|top_players={top}|lines={lines}", flush=True)
for rank in ("roi", "score_roi"):
    for N in (2, 3):
        run("sleeper", "steals", "Under", N, rank)
for app, prop, side in (("sleeper", "blocks", "Under"), ("sleeper", "turnovers", "Under"), ("fliff", "pra", "Under"), ("fliff", "rebounds", "Under"), ("fliff", "points", "Under")):
    for rank in ("hit_rate_est", "score_roi"):
        for N in (2, 3): run(app, prop, side, N, rank)
