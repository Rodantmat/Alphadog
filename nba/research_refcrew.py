"""Helper (import only): as-of referee crew foul/FTA tendency per (game_date, bare player_id). See research_referee.py for method."""
from collections import defaultdict
import numpy as np
def build(conn, K=30.0):
    g = conn.execute("SELECT game_id, min(game_date), sum(pf)::float8, sum(fta)::float8 FROM nba_stats.player_game_log WHERE pf IS NOT NULL AND game_id IS NOT NULL GROUP BY 1 ORDER BY 2, 1").fetchall()
    off = defaultdict(list)
    for gid, oid in conn.execute("SELECT game_id, COALESCE(nba_official_id::text, official_id::text) FROM nba_stats.game_officials").fetchall():
        off[str(gid)].append(oid)
    hist = defaultdict(lambda: [0.0, 0.0, 0]); n = 0; spf = 0.0; sfta = 0.0; crew = {}
    for gid, d, pf, fta in g:
        gid = str(gid); offs = off.get(gid, [])
        if n >= 50 and len(offs) >= 2:
            crew[gid] = (float(np.mean([hist[o][0] / (hist[o][2] + K) for o in offs])), float(np.mean([hist[o][1] / (hist[o][2] + K) for o in offs])))
        for o in offs:
            if n >= 50: hist[o][0] += pf - spf / n; hist[o][1] += fta - sfta / n
            hist[o][2] += 1
        n += 1; spf += pf; sfta += fta
    pg = {}
    for gid, d, pid in conn.execute("SELECT game_id, game_date, replace(player_id::text,'nba_','') FROM nba_stats.player_game_log WHERE game_id IS NOT NULL").fetchall():
        c = crew.get(str(gid))
        if c: pg[(d, pid)] = c
    return pg
