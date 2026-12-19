#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - travel distance / timezone shift from the previous game's arena to tonight's arena (prior games only), UD+PP regular legs.
Prints TR| lines: app|prop|side|bucket|n|days|hit|be|edge|roi|t_day (n>=300)."""
import os, math, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
A = {"ATL":(33.76,-84.40,0),"BOS":(42.37,-71.06,0),"BKN":(40.68,-73.97,0),"CHA":(35.23,-80.84,0),"CHI":(41.88,-87.67,-1),"CLE":(41.50,-81.69,0),"DAL":(32.79,-96.81,-1),"DEN":(39.75,-105.01,-2),"DET":(42.34,-83.06,0),"GSW":(37.77,-122.39,-3),"HOU":(29.75,-95.36,-1),"IND":(39.76,-86.16,0),"LAC":(34.04,-118.27,-3),"LAL":(34.04,-118.27,-3),"MEM":(35.14,-90.05,-1),"MIA":(25.78,-80.19,0),"MIL":(43.04,-87.92,-1),"MIN":(44.98,-93.28,-1),"NOP":(29.95,-90.08,-1),"NYK":(40.75,-73.99,0),"OKC":(35.46,-97.52,-1),"ORL":(28.54,-81.38,0),"PHI":(39.90,-75.17,0),"PHX":(33.45,-112.07,-2),"POR":(45.53,-122.67,-3),"SAC":(38.58,-121.50,-3),"SAS":(29.43,-98.44,-1),"TOR":(43.64,-79.38,0),"UTA":(40.77,-111.90,-2),"WAS":(38.90,-77.02,0)}
ALIAS = {"PHO":"PHX","BRK":"BKN","NOH":"NOP","CHO":"CHA","UTH":"UTA","NJN":"BKN"}
def ab(x): x = ALIAS.get(x, x); return x if x in A else None
def km(a, b):
    la1, lo1, _ = A[a]; la2, lo2, _ = A[b]
    p = math.pi / 180; x = math.sin((la2-la1)*p/2)**2 + math.cos(la1*p)*math.cos(la2*p)*math.sin((lo2-lo1)*p/2)**2
    return 12742 * math.asin(math.sqrt(x))
games = defaultdict(list)
for pid, d, mu in conn.execute("SELECT replace(player_id::text,'nba_',''), game_date, matchup FROM nba_stats.player_game_log WHERE matchup IS NOT NULL ORDER BY game_date"):
    home = " vs. " in mu; p = mu.replace(" vs. ", " @ ").split(" @ ")
    if len(p) != 2: continue
    t, o = ab(p[0].strip()), ab(p[1].strip())
    if t and o: games[pid].append((d, t if home else o, t))
rows = conn.execute("SELECT game_date, app, prop, side, replace(player_id::text,'nba_',''), won, breakeven, mult FROM nba_research.legs_graded WHERE app IN ('underdog','prizepicks') AND line_type='regular' AND won IS NOT NULL").fetchall()
cur = {}
for pid, g in games.items():
    for i, x in enumerate(g): cur[(pid, x[0])] = i
agg = defaultdict(list)
for d, app, prop, side, pid, w, be, m in rows:
    i = cur.get((pid, d))
    if i is None or i < 1: continue
    pv, tn = games[pid][i-1], games[pid][i]
    if (d - pv[0]).days > 4: continue
    dist = km(pv[1], tn[1]); tz = A[tn[1]][2] - A[pv[1]][2]
    db = "km<400" if dist < 400 else "km400-1500" if dist < 1500 else "km1500+"
    zb = "tz_east" if tz >= 2 else "tz_west" if tz <= -2 else "tz_none"
    r = float(w) * float(m) - 1.0
    for key in (db, zb): agg[(app, prop, side, key)].append((d, float(w), float(be), r))
for k, L in sorted(agg.items()):
    if len(L) < 300: continue
    dd = defaultdict(float)
    for d, w, be, r in L: dd[d] += r
    ex = np.array(list(dd.values())); t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
    hit = np.mean([x[1] for x in L]); be = np.mean([x[2] for x in L]); roi = np.mean([x[3] for x in L])
    print(f"TR|{k[0]}|{k[1]}|{k[2]}|{k[3]}|n={len(L)}|days={len(dd)}|hit={100*hit:.1f}|be={100*be:.1f}|edge={100*(hit-be):+.1f}|roi={100*roi:+.1f}%|t_day={t:+.2f}", flush=True)
