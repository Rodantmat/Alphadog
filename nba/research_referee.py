"""RESEARCH (READ-ONLY) Phase 3 signal: referee crew foul tendency, strictly as-of (only games BEFORE each leg's game).
crew_pf  = mean over the game's officials of shrunk (official's prior mean game-total PF minus the league prior mean), k=30 prior games.
crew_fta = same for FTA.  Per-game totals come from nba_stats.player_game_log (sum of pf / fta over both teams).
Prints REF| lines: ROI of regular legs by crew tercile (low/mid/high) per app, side, prop, season block, plus unweighted all-prop view.
Env: APPS (default underdog,prizepicks,sleeper,fliff), LT (regular), K (30)."""
import os, time, datetime as dt
from collections import defaultdict
import numpy as np, psycopg
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
APPS = (os.environ.get("APPS") or "underdog,prizepicks,sleeper,fliff").split(",")
LT = os.environ.get("LT") or "regular"
K = float(os.environ.get("K") or 30)
def D(s): return dt.date.fromisoformat(s)
def blk(d): return 0 if d < D("2025-07-01") else (1 if d < D("2026-07-01") else 2)
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
g = conn.execute("""SELECT game_id, min(game_date), sum(pf)::float8, sum(fta)::float8 FROM nba_stats.player_game_log WHERE pf IS NOT NULL AND game_id IS NOT NULL GROUP BY 1 ORDER BY 2, 1""").fetchall()
log(f"games with box totals: {len(g)}")
off = defaultdict(list)
for gid, oid in conn.execute("SELECT game_id, COALESCE(nba_official_id::text, official_id::text) FROM nba_stats.game_officials").fetchall():
    off[str(gid)].append(oid)
log(f"games with officials: {len(off)}")
# as-of official tendencies, processed in date order; league mean is also as-of (expanding)
hist = defaultdict(lambda: [0.0, 0.0, 0])   # official -> [sum pf excess, sum fta excess, n]
lg_n = 0; lg_pf = 0.0; lg_fta = 0.0
crew = {}  # game_id -> (date, crew_pf, crew_fta) computed BEFORE the game is added
for gid, d, pf, fta in g:
    gid = str(gid)
    if lg_n < 50: crew[gid] = (d, None, None)
    else:
        m_pf, m_fta = lg_pf / lg_n, lg_fta / lg_n
        offs = off.get(gid, [])
        if len(offs) >= 2:
            a = [hist[o][0] / (hist[o][2] + K) for o in offs]; b = [hist[o][1] / (hist[o][2] + K) for o in offs]
            crew[gid] = (d, float(np.mean(a)), float(np.mean(b)))
        else: crew[gid] = (d, None, None)
    for o in off.get(gid, []):
        if lg_n >= 50:
            m_pf, m_fta = lg_pf / lg_n, lg_fta / lg_n
            hist[o][0] += pf - m_pf; hist[o][1] += fta - m_fta
        hist[o][2] += 1
    lg_n += 1; lg_pf += pf; lg_fta += fta
log(f"crews computed: {sum(1 for v in crew.values() if v[1] is not None)}")
pg = {}
for gid, d, pid in conn.execute("SELECT game_id, game_date, replace(player_id::text,'nba_','') FROM nba_stats.player_game_log WHERE game_id IS NOT NULL").fetchall():
    pg[(d, pid)] = str(gid)
for app in APPS:
    rows = conn.execute("SELECT game_date, side, prop, mult, won, player_id FROM nba_research.legs_graded WHERE app=%s AND line_type=%s", (app, LT)).fetchall()
    log(f"{app}: {len(rows)} legs")
    X = defaultdict(list)
    for d, side, prop, mult, won, pid in rows:
        gid = pg.get((d, str(pid)))
        c = crew.get(gid) if gid else None
        if not c or c[1] is None: continue
        X[(side, prop)].append((d, c[1], c[2], float(won) * float(mult) - 1.0))
    for (side, prop), L in sorted(X.items()):
        if len(L) < 600: continue
        for nm, ix in (("pf", 1), ("fta", 2)):
            v = np.array([l[ix] for l in L]); p = np.array([l[3] for l in L]); bl = np.array([blk(l[0]) for l in L])
            q1, q2 = np.quantile(v, [1/3, 2/3])
            for tn, m in (("low", v <= q1), ("mid", (v > q1) & (v <= q2)), ("high", v > q2)):
                parts = " ".join(f"b{k}={100*p[m & (bl == k)].mean():+.1f}%/{int((m & (bl == k)).sum())}" for k in range(3) if (m & (bl == k)).sum() >= 30)
                print(f"REF|{app}|{LT}|{side}|{prop}|{nm}|{tn}|n={int(m.sum())}|roi={100*p[m].mean():+.1f}%|{parts}", flush=True)
log("done")
