"""Importable (read-only): round-12 as-of signal ranks (Phase 3 exhaustive; research: altitude DEN/UTA visitors, travel, home/away).
 sg_away     : 1 if the player's team is away
 sg_alt      : 1 if player's team is the visitor at DEN or UTA (altitude)
 sg_alt_home : 1 if player's team is the home team at DEN or UTA
 sg_road_len : consecutive away games for the player's team before this one (road-trip fatigue)
 sg_rest_d   : days since the player's team last game (capped 5)
No look-ahead; *_lo = negated.
"""
from collections import defaultdict
import numpy as np


def build(conn, dates, pids):
    n = len(dates)
    rows = conn.execute("""SELECT replace(player_id,'nba_',''), game_id, game_date, team_id, matchup
                           FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-09-01'""").fetchall()
    ptg = {}; tg = defaultdict(dict)  # team -> date -> away(bool)
    for pid, gid, gd, tm, mu in rows:
        away = '@' in (mu or '')
        parts = (mu or '').replace('vs.', '@').split('@')
        home_ab = parts[-1].strip() if away else parts[0].strip()
        ptg[(pid, gd)] = (tm, away, home_ab)
        tg[tm][gd] = away
    tdates = {t: sorted(v) for t, v in tg.items()}
    nan = float("nan")
    out = {k: np.full(n, nan) for k in ("sg_away", "sg_alt", "sg_alt_home", "sg_road_len", "sg_rest_d")}
    for i, (d, p) in enumerate(zip(dates, pids)):
        x = ptg.get((p, d))
        if x is None: continue
        tm, away, hab = x
        alt = hab in ("DEN", "UTA")
        out["sg_away"][i] = 1.0 if away else 0.0
        out["sg_alt"][i] = 1.0 if (alt and away) else 0.0
        out["sg_alt_home"][i] = 1.0 if (alt and not away) else 0.0
        prev = [g for g in tdates.get(tm, []) if g < d]
        if prev:
            out["sg_rest_d"][i] = min((d - prev[-1]).days, 5)
            k = 0
            for g in reversed(prev):
                if tg[tm][g]: k += 1
                else: break
            out["sg_road_len"][i] = k
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
