"""Importable (read-only): as-of signal ranks for the layering engine (owner directive 2026-12-17, Phase 3).
build(conn, dates, pids) -> dict name -> float array aligned to the legs. Higher = more of the signal; *_lo = negated.
 sg_rest  : days since the player's previous game (capped 4)       sg_nout : teammates listed Out/Doubtful in the last injury snapshot at/before 21:00Z of game day
 sg_mintr : avg min last 3 - avg min last 10 (as-of)               sg_cpf / sg_cfta : as-of referee crew foul / FTA tendency (research_refcrew)
 sg_min10 : avg minutes last 10 games (role size)                  sg_b2b : 1 if played yesterday
No look-ahead: every value uses only information dated before the game (injury snapshot taken the same day before the P3 build time).
"""
from collections import defaultdict
import numpy as np
import research_refcrew as RC
def build(conn, dates, pids):
    n = len(dates)
    hist = defaultdict(list)
    for pid, gd, team, mn in conn.execute("SELECT replace(player_id,'nba_',''), game_date, team_id, min FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-09-01' ORDER BY game_date"):
        hist[pid].append((gd, team, float(mn) if mn is not None else np.nan))
    rest = np.full(n, np.nan); mintr = np.full(n, np.nan); m10 = np.full(n, np.nan); team = [None] * n
    for i, (d, p) in enumerate(zip(dates, pids)):
        h = hist.get(p)
        if not h: continue
        prev = [x for x in h if x[0] < d]
        if not prev: continue
        rest[i] = min(4, (d - prev[-1][0]).days); team[i] = prev[-1][1]
        a3 = [x[2] for x in prev[-3:] if x[2] == x[2]]; a10 = [x[2] for x in prev[-10:] if x[2] == x[2]]
        if len(a10) >= 6: m10[i] = np.mean(a10)
        if len(a3) == 3 and len(a10) >= 6: mintr[i] = np.mean(a3) - np.mean(a10)
    names = {r[0]: r[1] for r in conn.execute("SELECT team_id, full_name FROM nba_ref.team_roster_snapshot")}
    inj = defaultdict(dict)
    for gd, ts, tname, pl, st in conn.execute("""SELECT game_date, snapshot_ts, team, player_name, status FROM nba_daily.injury_report_snapshots
          WHERE snapshot_ts <= game_date::timestamptz + interval '21 hours' ORDER BY game_date, snapshot_ts"""):
        k = (gd, tname)
        if inj[k].get("_ts") != ts: inj[k] = {"_ts": ts}
        inj[k][pl] = st
    nout = np.full(n, np.nan)
    for i, (d, t) in enumerate(zip(dates, team)):
        if t is None or t not in names: continue
        e = inj.get((d, names[t]))
        if e is not None: nout[i] = sum(1 for k, v in e.items() if k != "_ts" and v in ("Out", "Doubtful"))
    rc = RC.build(conn); nan = float("nan")
    cpf = np.array([rc.get((d, p), (nan, nan))[0] for d, p in zip(dates, pids)]); cft = np.array([rc.get((d, p), (nan, nan))[1] for d, p in zip(dates, pids)])
    b2b = np.where(np.isnan(rest), np.nan, (rest <= 1).astype(float))
    out = {"sg_rest": rest, "sg_nout": nout, "sg_mintr": mintr, "sg_cpf": cpf, "sg_cfta": cft, "sg_min10": m10, "sg_b2b": b2b}
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
