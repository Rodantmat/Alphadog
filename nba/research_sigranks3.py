"""Importable (read-only): round-9 as-of signal ranks (owner directive Phase 3; research round 9).
 sg_game_miss : mean over both teams of (total missed FG in each team's previous 15 games, both teams combined) = rebound-opportunity volume
 sg_opp_miss  : opponent's own missed FG per game over its previous 15 games
 sg_team_miss : player's own team's missed FG per game over its previous 15 games
 sg_blow      : mean over both teams of |final margin| over their previous 15 games (blowout proneness)
 sg_opp_rbpct : opponent's rebound share (reb / (reb + opp reb)) over its previous 15 games
No look-ahead: only games dated before the leg date. *_lo = negated.
"""
from collections import defaultdict
import numpy as np


def build(conn, dates, pids):
    n = len(dates)
    rows = conn.execute("""SELECT replace(player_id,'nba_',''), game_id, game_date, team_id, pts, fgm, fga, reb
                           FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-09-01'""").fetchall()
    gt = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0, 0.0]))  # gid -> team -> [pts, miss, reb, _]
    gdate = {}; ptg = {}
    for pid, gid, gd, tm, pts, fgm, fga, reb in rows:
        g = gt[gid][tm]
        g[0] += float(pts or 0); g[1] += float(fga or 0) - float(fgm or 0); g[2] += float(reb or 0)
        gdate[gid] = gd; ptg[(pid, gd)] = (tm, gid)
    hist = defaultdict(list)  # team -> [(date, own_miss, combined_miss, abs_margin, reb_share)]
    for gid, teams in gt.items():
        if len(teams) != 2: continue
        (t1, a), (t2, b) = list(teams.items()); d = gdate[gid]
        tot = a[1] + b[1]; mg = abs(a[0] - b[0]); rs = a[2] + b[2]
        if rs <= 0: continue
        hist[t1].append((d, a[1], tot, mg, a[2] / rs)); hist[t2].append((d, b[1], tot, mg, b[2] / rs))
    for t in hist: hist[t].sort()
    nan = float("nan")
    gm = np.full(n, nan); om = np.full(n, nan); tm_ = np.full(n, nan); bl = np.full(n, nan); orb = np.full(n, nan)
    def last(t, d, k=15):
        h = [x for x in hist.get(t, []) if x[0] < d][-k:]
        return h if len(h) >= 8 else None
    for i, (d, p) in enumerate(zip(dates, pids)):
        tg = ptg.get((p, d))
        if tg is None: continue
        tm, gid = tg
        opp = [t for t in gt[gid] if t != tm]
        if not opp: continue
        ho = last(opp[0], d); ht = last(tm, d)
        if ho is None or ht is None: continue
        gm[i] = (np.mean([x[2] for x in ho]) + np.mean([x[2] for x in ht])) / 2
        om[i] = np.mean([x[1] for x in ho]); tm_[i] = np.mean([x[1] for x in ht])
        bl[i] = (np.mean([x[3] for x in ho]) + np.mean([x[3] for x in ht])) / 2
        orb[i] = np.mean([x[4] for x in ho])
    out = {"sg_game_miss": gm, "sg_opp_miss": om, "sg_team_miss": tm_, "sg_blow": bl, "sg_opp_rbpct": orb}
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
