#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - rung-ladder interpolation: de-vigged p_over at the app line interpolated from the window ladder (rung_market p_over_book, books-weighted),
plus ladder skew (p_over@line+1 - p_over@line-1). Bucket (p_side - breakeven) and skew by app x prop x side; hit vs breakeven, day-clustered t. Prints RG| lines (n>=300)."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
pn = {pid: n.lower() for pid, n in conn.execute("SELECT replace(player_id::text,'nba_',''), full_name FROM nba_ref.players").fetchall() if n}
MK = {"points": "player_points", "rebounds": "player_rebounds", "assists": "player_assists", "threes_made": "player_threes", "pra": "player_points_rebounds_assists", "pts_reb": "player_points_rebounds", "pts_ast": "player_points_assists", "reb_ast": "player_rebounds_assists"}
lad = defaultdict(dict)
for d, pl, mk, ln, p, bk in conn.execute("SELECT game_date, lower(player), market, line, p_over_book, books FROM nba_market.rung_market WHERE snapshot_label='window' AND p_over_book IS NOT NULL"):
    lad[(d, pl, mk)][float(ln)] = float(p)
def interp(L, x):
    xs = sorted(L)
    if x in L: return L[x], True
    lo = [a for a in xs if a < x]; hi = [a for a in xs if a > x]
    if not lo or not hi: return None, False
    a, b = lo[-1], hi[0]
    if b - a > 4: return None, False
    return L[a] + (L[b] - L[a]) * (x - a) / (b - a), False
rows = conn.execute("SELECT game_date, app, prop, side, replace(player_id::text,'nba_',''), line, won, breakeven, mult FROM nba_research.legs_graded WHERE app IN ('underdog','prizepicks') AND line_type='regular' AND won IS NOT NULL AND line IS NOT NULL").fetchall()
agg = defaultdict(list); matched = 0
for d, app, prop, side, pid, ln, w, be, m in rows:
    mk = MK.get(prop)
    L = lad.get((d, pn.get(pid), mk)) if mk else None
    if not L: continue
    p, exact = interp(L, float(ln))
    if p is None: continue
    ps = p if side == "Over" else 1 - p
    e = ps - float(be)
    sk = None
    a, _ = interp(L, float(ln) - 1); b, _ = interp(L, float(ln) + 1)
    if a is not None and b is not None: sk = (b - a) if side == "Over" else -(b - a)
    matched += 1
    r = float(w) * float(m) - 1.0
    eb = "e<-5" if e < -.05 else "e-5..0" if e < 0 else "e0..5" if e < .05 else "e5..10" if e < .10 else "e10+"
    agg[(app, prop, side, "EDGE_" + eb)].append((d, float(w), float(be), r))
    if sk is not None:
        sb = "skew_flat" if abs(sk) < .15 else "skew_steep" if abs(sk) > .30 else "skew_mid"
        agg[(app, prop, side, "SK_" + sb)].append((d, float(w), float(be), r))
print(f"RG|matched_legs={matched}|ladders={len(lad)}", flush=True)
for k, L in sorted(agg.items()):
    if len(L) < 300: continue
    dd = defaultdict(float)
    for d, w, be, r in L: dd[d] += r
    ex = np.array(list(dd.values())); t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
    hit = np.mean([x[1] for x in L]); be = np.mean([x[2] for x in L]); roi = np.mean([x[3] for x in L])
    print(f"RG|{k[0]}|{k[1]}|{k[2]}|{k[3]}|n={len(L)}|days={len(dd)}|hit={100*hit:.1f}|be={100*be:.1f}|edge={100*(hit-be):+.1f}|roi={100*roi:+.1f}%|t_day={t:+.2f}", flush=True)
