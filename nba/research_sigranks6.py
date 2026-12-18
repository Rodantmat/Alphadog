"""Importable (read-only): round-13 as-of signal ranks (Phase 3 exhaustive: starter role + referee crews; officials register exists, 4,085 games).
 sg_start10   : share of last 10 team games the player started
 sg_start_chg : starts in last 3 minus start share in the 10 before (role change up/down)
 sg_crew_pf   : mean combined personal fouls of prior games each of the 3 officials worked (avg over officials, >=8 games each), as-of
 sg_crew_pts  : same for combined points (pace/free-throw proxy)
 sg_crew_fta  : same for combined free-throw attempts
No look-ahead: only games dated before the leg date; crew is known ~9am ET on game day (NBA posts assignments).
*_lo = negated.
"""
from collections import defaultdict
import numpy as np


def build(conn, dates, pids):
    n = len(dates)
    st = conn.execute("""SELECT replace(s.player_id,'nba_',''), l.game_date, s.is_starter
                         FROM nba_stats.player_game_starter_status s
                         JOIN nba_stats.player_game_log l ON l.game_id=s.game_id AND l.player_id=s.player_id""").fetchall()
    sh = defaultdict(list)
    for pid, gd, s in st: sh[pid].append((gd, 1.0 if s else 0.0))
    for p in sh: sh[p].sort()
    g = conn.execute("""SELECT game_id, min(game_date), sum(pf), sum(pts), sum(fta) FROM nba_stats.player_game_log
                        WHERE game_date >= DATE '2023-10-01' GROUP BY game_id""").fetchall()
    gi = {r[0]: (r[1], float(r[2] or 0), float(r[3] or 0), float(r[4] or 0)) for r in g}
    off = conn.execute("SELECT game_id, coalesce(nba_official_id::text, official_id::text) FROM nba_stats.game_officials").fetchall()
    crew = defaultdict(list)
    for gid, o in off:
        if gid in gi: crew[gid].append(o)
    oh = defaultdict(list)  # official -> [(date, pf, pts, fta)]
    for gid, os_ in crew.items():
        d, pf, pts, fta = gi[gid]
        for o in os_: oh[o].append((d, pf, pts, fta))
    for o in oh: oh[o].sort()
    # player -> game -> crew
    pg = conn.execute("""SELECT replace(player_id,'nba_',''), game_date, game_id FROM nba_stats.player_game_log
                         WHERE game_date >= DATE '2024-09-01'""").fetchall()
    pgg = {(p, d): gid for p, d, gid in pg}
    nan = float("nan")
    out = {k: np.full(n, nan) for k in ("sg_start10", "sg_start_chg", "sg_crew_pf", "sg_crew_pts", "sg_crew_fta")}
    for i, (d, p) in enumerate(zip(dates, pids)):
        h = [x[1] for x in sh.get(p, []) if x[0] < d]
        if len(h) >= 10:
            out["sg_start10"][i] = np.mean(h[-10:])
            if len(h) >= 13: out["sg_start_chg"][i] = np.mean(h[-3:]) - np.mean(h[-13:-3])
        gid = pgg.get((p, d))
        if gid and gid in crew:
            vals = []
            for o in crew[gid]:
                hh = [x for x in oh[o] if x[0] < d]
                if len(hh) >= 8: vals.append((np.mean([x[1] for x in hh]), np.mean([x[2] for x in hh]), np.mean([x[3] for x in hh])))
            if vals:
                a = np.mean(vals, axis=0)
                out["sg_crew_pf"][i], out["sg_crew_pts"][i], out["sg_crew_fta"][i] = a
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
