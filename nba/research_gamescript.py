#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - game-script (blowout/pace) buckets: |closing spread| and total x app x prop x side, regular legs through 2026-06-13.
Caveat: pinnacle closing line is used as a proxy for the P3-time line (closing exists only through 2026-06-14). Prints GS| lines."""
import os, numpy as np, psycopg
from collections import defaultdict
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
AB = {"Atlanta Hawks":"ATL","Boston Celtics":"BOS","Brooklyn Nets":"BKN","Charlotte Hornets":"CHA","Chicago Bulls":"CHI","Cleveland Cavaliers":"CLE","Dallas Mavericks":"DAL","Denver Nuggets":"DEN","Detroit Pistons":"DET","Golden State Warriors":"GSW","Houston Rockets":"HOU","Indiana Pacers":"IND","Los Angeles Clippers":"LAC","LA Clippers":"LAC","Los Angeles Lakers":"LAL","Memphis Grizzlies":"MEM","Miami Heat":"MIA","Milwaukee Bucks":"MIL","Minnesota Timberwolves":"MIN","New Orleans Pelicans":"NOP","New York Knicks":"NYK","Oklahoma City Thunder":"OKC","Orlando Magic":"ORL","Philadelphia 76ers":"PHI","Phoenix Suns":"PHX","Portland Trail Blazers":"POR","Sacramento Kings":"SAC","San Antonio Spurs":"SAS","Toronto Raptors":"TOR","Utah Jazz":"UTA","Washington Wizards":"WAS"}
sp = {}
for d, h, a, s, t in conn.execute("SELECT game_date, home_team, away_team, home_spread, total_line FROM nba_market.game_lines_closing WHERE bookmaker='draftkings_an' AND home_spread IS NOT NULL AND total_line IS NOT NULL AND game_date<'2026-06-14'"):
    if h in AB and a in AB: sp[(d, AB[h], AB[a])] = (abs(float(s)), float(t))
print(f"GS|games_with_lines={len(sp)}", flush=True)
team = {}
for pid, d, mu in conn.execute("SELECT replace(player_id::text,'nba_',''), game_date, matchup FROM nba_stats.player_game_log WHERE game_date<'2026-06-14' AND matchup IS NOT NULL"):
    p = mu.replace(" vs. ", " @ ").split(" @ ")
    if len(p) == 2: team[(pid, d)] = (p[0].strip(), p[1].strip(), " vs. " in mu)
rows = conn.execute("SELECT game_date, app, prop, side, replace(player_id::text,'nba_',''), won, breakeven, mult FROM nba_research.legs_graded WHERE app IN ('underdog','prizepicks') AND line_type='regular' AND won IS NOT NULL AND game_date<'2026-06-14'").fetchall()
def sb(x): return "sp<4" if x < 4 else "sp4-8" if x < 8 else "sp8-12" if x < 12 else "sp12+"
def tb(x): return "tot<221" if x < 221 else "tot221-229" if x < 229 else "tot229-237" if x < 237 else "tot237+"
agg = defaultdict(list)
for d, app, prop, side, pid, w, be, m in rows:
    tm = team.get((pid, d))
    if not tm: continue
    home = tm[2]; h, a = (tm[0], tm[1]) if home else (tm[1], tm[0])
    g = sp.get((d, h, a))
    if not g: continue
    r = float(w) * float(m) - 1.0
    for key in (("S", sb(g[0])), ("T", tb(g[1]))):
        agg[(app, prop, side, key)].append((d, float(w), float(be), r))
print(f"GS|matched_legs={sum(len(v) for k,v in agg.items() if k[3][0]=='S')}", flush=True)
for k, L in sorted(agg.items()):
    if len(L) < 300: continue
    dd = defaultdict(float)
    for d, w, be, r in L: dd[d] += r
    ex = np.array(list(dd.values())); t = ex.mean() / (ex.std() / np.sqrt(len(ex)) + 1e-9)
    hit = np.mean([x[1] for x in L]); be = np.mean([x[2] for x in L]); roi = np.mean([x[3] for x in L])
    print(f"GS|{k[0]}|{k[1]}|{k[2]}|{k[3][1]}|n={len(L)}|days={len(dd)}|hit={100*hit:.1f}|be={100*be:.1f}|edge={100*(hit-be):+.1f}|roi={100*roi:+.1f}%|t_day={t:+.2f}", flush=True)
