#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - window->close consensus movement as a signal (steam / CLV proxy).
For each UD/PP regular leg with an exact-line main-market consensus at BOTH 'window' and 'close' snapshots (close exists only through 2026-06-13), side-adjusted movement mv = p_close - p_window. Buckets of mv; hit rate vs breakeven, per-day clustered t. Prints CLV| lines."""
import os, numpy as np, psycopg
from collections import defaultdict
CMAP = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_blocks": "blocks", "player_steals": "steals", "player_turnovers": "turnovers", "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast", "player_rebounds_assists": "reb_ast", "player_blocks_steals": "stocks"}
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
nm = {n.lower(): pid for pid, n in conn.execute("SELECT replace(player_id::text,'nba_',''), full_name FROM nba_ref.players").fetchall() if n}
pn = {v: k for k, v in nm.items()}
W = {}; C = {}
for lab, D in (("window", W), ("close", C)):
    for d, pl, mk, ln, p in conn.execute("SELECT game_date, lower(player), market_key, line, p_over_mean FROM nba_market.market_consensus WHERE snapshot_label=%s AND p_over_mean IS NOT NULL AND market_key NOT LIKE '%%alternate' AND game_date<'2026-06-14'", (lab,)):
        D[(d, pl, CMAP.get(mk), float(ln))] = float(p)
print("CLV|pairs", len([k for k in W if k in C]), flush=True)
rows = conn.execute("SELECT app, game_date, replace(player_id::text,'nba_',''), prop, line, side, won, breakeven, mult FROM nba_research.legs_graded WHERE line_type='regular' AND app IN ('underdog','prizepicks') AND game_date<'2026-06-14' AND line IS NOT NULL").fetchall()
agg = defaultdict(lambda: defaultdict(list))
for app, d, pid, prop, ln, side, won, be, mult in rows:
    pl = pn.get(pid)
    k = (d, pl, prop, float(ln))
    if pl is None or k not in W or k not in C: continue
    pw, pc = W[k], C[k]
    if side != "Over": pw, pc = 1 - pw, 1 - pc
    mv = pc - pw
    bk = "up>2" if mv > .02 else "up.5-2" if mv > .005 else "dn>2" if mv < -.02 else "dn.5-2" if mv < -.005 else "flat"
    for grp in ("ALL", prop):
        agg[(app, grp, bk)][d].append((float(won), float(be), float(won) * float(mult) - 1.0, pw))
for key in sorted(agg):
    days = agg[key]; n = sum(len(v) for v in days.values())
    if n < 150: continue
    ex = np.array([sum(w - b for w, b, _, _ in v) for v in days.values()]); legs = np.array([len(v) for v in days.values()])
    hit = sum(w for v in days.values() for w, *_ in v) / n; be = sum(b for v in days.values() for _, b, *_ in v) / n
    roi = sum(r for v in days.values() for _, _, r, _ in v) / n; wp = sum(p for v in days.values() for *_, p in v) / n
    t = ex.sum() / (np.sqrt(len(ex)) * ex.std() * 1.0 + 1e-9) / np.sqrt(1) if ex.std() > 0 else 0.0
    t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
    print(f"CLV|{key[0]}|{key[1]}|{key[2]}|n={n}|days={len(days)}|hit={100*hit:.1f}|be={100*be:.1f}|win_p={100*wp:.1f}|leg_roi={100*roi:+.1f}%|t_day={t:+.2f}", flush=True)
