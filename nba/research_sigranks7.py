"""Importable (read-only): round-15 as-of signal ranks (Phase 3 exhaustive).
 Usage redistribution (teammates regularly playing in the team's last 10 games but absent today):
 sg_vac_min : sum of their mean minutes     sg_vac_reb : sum of their mean rebounds
 sg_vac_fga : sum of their mean FGA         sg_vac_ast : sum of their mean assists
 Travel / time zone (arena tz of previous game -> this game, parsed from matchup):
 sg_tz_east : hours travelled eastward (+) / westward (-) since the team's last game (0 if same tz)
 sg_tz_abs  : absolute tz shift          sg_tz_home : home arena tz offset relative to ET (0 ET,-1 CT,-2 MT,-3 PT)
No look-ahead (as-of windows); *_lo = negated.
"""
from collections import defaultdict
import numpy as np

TZ = {"BOS": 0, "BKN": 0, "NYK": 0, "PHI": 0, "TOR": 0, "CLE": 0, "DET": 0, "IND": 0, "MIA": 0, "ORL": 0, "ATL": 0, "CHA": 0, "WAS": 0,
      "CHI": -1, "MIL": -1, "MIN": -1, "NOP": -1, "SAS": -1, "MEM": -1, "OKC": -1, "DAL": -1, "HOU": -1,
      "DEN": -2, "UTA": -2, "PHX": -2, "LAL": -3, "LAC": -3, "GSW": -3, "SAC": -3, "POR": -3, "SEA": -3}


def build(conn, dates, pids):
    n = len(dates)
    rows = conn.execute("""SELECT replace(player_id,'nba_',''), game_date, team_id, matchup, COALESCE(min,0), COALESCE(fga,0), COALESCE(reb,0), COALESCE(ast,0)
                           FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-08-01'""").fetchall()
    ptg = {}; tpl = defaultdict(lambda: defaultdict(dict))  # team -> date -> pid -> (min,fga,reb,ast)
    tloc = defaultdict(dict)  # team -> date -> home tz
    for pid, gd, tm, mu, mn, fga, reb, ast in rows:
        mu = mu or ""
        away = "@" in mu
        parts = mu.replace("vs.", "@").split("@")
        home_ab = (parts[-1] if away else parts[0]).strip()
        ptg[(pid, gd)] = tm
        tpl[tm][gd][pid] = (float(mn), float(fga), float(reb), float(ast))
        tloc[tm][gd] = TZ.get(home_ab)
    tdates = {t: sorted(v) for t, v in tpl.items()}
    nan = float("nan")
    keys = ("sg_vac_min", "sg_vac_reb", "sg_vac_fga", "sg_vac_ast", "sg_tz_east", "sg_tz_abs", "sg_tz_home")
    out = {k: np.full(n, nan) for k in keys}
    cache = {}
    for i, (d, p) in enumerate(zip(dates, pids)):
        tm = ptg.get((p, d))
        if tm is None: continue
        ck = (tm, d)
        if ck not in cache:
            td = tdates.get(tm, [])
            prev = [g for g in td if g < d]
            res = None
            if len(prev) >= 5:
                last10 = prev[-10:]
                today = set(tpl[tm].get(d, {}).keys())
                agg = defaultdict(lambda: [0, 0.0, 0.0, 0.0, 0.0])
                for g in last10:
                    for q, (mn, fga, reb, ast) in tpl[tm][g].items():
                        a = agg[q]; a[0] += 1; a[1] += mn; a[2] += fga; a[3] += reb; a[4] += ast
                vm = vf = vr = va = 0.0
                for q, a in agg.items():
                    if a[0] >= 5 and q not in today:
                        vm += a[1] / a[0]; vf += a[2] / a[0]; vr += a[3] / a[0]; va += a[4] / a[0]
                cur = tloc[tm].get(d); pl = tloc[tm].get(prev[-1])
                sh = (pl - cur) if (cur is not None and pl is not None) else None  # +: moved east (e.g. PT->ET: -3 - 0 => pl-cur = -3 means came from west)
                res = (vm, vf, vr, va, (-(pl - cur) if sh is not None else nan), (abs(sh) if sh is not None else nan), (cur if cur is not None else nan))
            cache[ck] = res
        r = cache[ck]
        if r is None: continue
        for k, v in zip(("sg_vac_min", "sg_vac_fga", "sg_vac_reb", "sg_vac_ast", "sg_tz_east", "sg_tz_abs", "sg_tz_home"), r):
            out[k][i] = v
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
