"""Importable (read-only): round-11 as-of signal ranks (owner directive Phase 3, exhaustive coverage).
 sg_min_trend : mean minutes last 5 games / mean minutes last 15 (role growth)
 sg_min_lvl   : mean minutes last 15 (role size)
 sg_min_vol   : std of minutes last 15, negated at *_lo (stable role)
 sg_pf_rate   : personal fouls per 36 min over last 15 (foul-trouble proneness)
 sg_p3in4     : player's team games in the 4 days before the leg date (3-in-4 fatigue)
 sg_opp3in4   : same for the opponent
 sg_opp_3pa   : opponent's 3PA per game allowed? no: opponent's own 3PA per game over last 15 (long-rebound volume)
 sg_opp_oreb  : opponent's offensive rebounds per game over last 15
 sg_own_oreb  : player's team offensive rebounds per game over last 15
No look-ahead: only games dated before the leg date. *_lo = negated.
"""
from collections import defaultdict
import numpy as np


def build(conn, dates, pids):
    n = len(dates)
    rows = conn.execute("""SELECT replace(player_id,'nba_',''), game_id, game_date, team_id, "min", pf, fg3a, oreb
                           FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-09-01'""").fetchall()
    ph = defaultdict(list)          # pid -> [(date, min, pf)]
    gt = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0]))  # gid -> team -> [3pa, oreb]
    gdate = {}; ptg = {}
    for pid, gid, gd, tm, mn, pf, a3, orb in rows:
        mn = float(mn or 0)
        if mn > 0: ph[pid].append((gd, mn, float(pf or 0)))
        g = gt[gid][tm]; g[0] += float(a3 or 0); g[1] += float(orb or 0)
        gdate[gid] = gd; ptg[(pid, gd)] = (tm, gid)
    for p in ph: ph[p].sort()
    th = defaultdict(list)          # team -> [(date, 3pa, oreb)]
    tdates = defaultdict(set)
    for gid, teams in gt.items():
        for t, v in teams.items():
            th[t].append((gdate[gid], v[0], v[1])); tdates[t].add(gdate[gid])
    for t in th: th[t].sort()
    nan = float("nan")
    names = ["sg_min_trend", "sg_min_lvl", "sg_min_vol", "sg_pf_rate", "sg_p3in4", "sg_opp3in4", "sg_opp_3pa", "sg_opp_oreb", "sg_own_oreb"]
    out = {k: np.full(n, nan) for k in names}

    def last(lst, d, k):
        h = [x for x in lst if x[0] < d][-k:]
        return h

    def g4(t, d):
        return sum(1 for x in tdates.get(t, ()) if 0 < (d - x).days <= 4)

    for i, (d, p) in enumerate(zip(dates, pids)):
        tg = ptg.get((p, d))
        if tg is None: continue
        tm, gid = tg
        opp = [t for t in gt[gid] if t != tm]
        h = last(ph.get(p, []), d, 15)
        if len(h) >= 8:
            m = np.array([x[1] for x in h]); pf = np.array([x[2] for x in h])
            out["sg_min_lvl"][i] = m.mean()
            out["sg_min_trend"][i] = m[-5:].mean() / max(m.mean(), 1e-6)
            out["sg_min_vol"][i] = m.std()
            out["sg_pf_rate"][i] = pf.sum() / max(m.sum(), 1e-6) * 36
        out["sg_p3in4"][i] = g4(tm, d)
        if opp:
            out["sg_opp3in4"][i] = g4(opp[0], d)
            ho = last(th.get(opp[0], []), d, 15)
            if len(ho) >= 8:
                out["sg_opp_3pa"][i] = np.mean([x[1] for x in ho]); out["sg_opp_oreb"][i] = np.mean([x[2] for x in ho])
        ht = last(th.get(tm, []), d, 15)
        if len(ht) >= 8: out["sg_own_oreb"][i] = np.mean([x[2] for x in ht])
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
