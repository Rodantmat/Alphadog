"""Importable (read-only): round-6 as-of signal ranks (owner directive 2026-12-17 Phase 3; research log round 6).
build(conn, dates, pids) -> dict name -> float array aligned to the legs. Higher = more of the signal; *_lo = negated.
 sg_lead_out : sum of ppg (prior 20 games) of the player's team's top-3 scorers listed Out/Doubtful in the last injury snapshot at/before 21:00Z of game day (player himself excluded)
 sg_out_ast  : same but weighted by ast per game of those out players (playmakers out)
 sg_opp_ast  : opponent's assists allowed per game over its previous 15 games (as-of)
 sg_opp_pts  : opponent's points allowed per game over its previous 15 games (as-of)
 sg_opp_pace : opponent's total FGA+0.44*FTA+TOV per game over its previous 15 games (as-of)
No look-ahead: every value uses only games dated before the leg date; the opponent is taken from the schedule row of the game itself.
"""
from collections import defaultdict
import numpy as np


def _norm(s):
    return " ".join(str(s).lower().replace(".", "").replace("'", "").replace("-", " ").split())


def build(conn, dates, pids):
    n = len(dates)
    rows = conn.execute("""SELECT replace(player_id,'nba_',''), game_id, game_date, team_id, pts, ast, fga, fta, tov
                           FROM nba_stats.player_game_log WHERE game_date >= DATE '2024-09-01' ORDER BY game_date""").fetchall()
    ph = defaultdict(list)          # pid -> [(date, team, pts, ast)]
    game_team = defaultdict(lambda: defaultdict(lambda: [0.0, 0.0, 0.0]))  # game_id -> team -> [pts, ast, poss]
    gdate = {}
    pteam_game = {}                  # (pid, date) -> (team, game_id)
    for pid, gid, gd, tm, pts, ast, fga, fta, tov in rows:
        pts = float(pts or 0); ast = float(ast or 0)
        ph[pid].append((gd, tm, pts, ast))
        g = game_team[gid][tm]
        g[0] += pts; g[1] += ast; g[2] += float(fga or 0) + 0.44 * float(fta or 0) + float(tov or 0)
        gdate[gid] = gd
        pteam_game[(pid, gd)] = (tm, gid)
    # team allowed history: team -> [(date, pts_allowed, ast_allowed, poss_total)]
    allowed = defaultdict(list)
    for gid, teams in game_team.items():
        if len(teams) != 2: continue
        (t1, a), (t2, b) = list(teams.items())
        d = gdate[gid]
        allowed[t1].append((d, b[0], b[1], a[2] + b[2]))
        allowed[t2].append((d, a[0], a[1], a[2] + b[2]))
    for t in allowed: allowed[t].sort()
    # team roster by date (players who played for the team in the prior 20 team games) for top scorers
    name2pid = {}
    for pid, nm in conn.execute("SELECT replace(player_id,'nba_',''), full_name FROM nba_ref.players"):
        name2pid[_norm(nm)] = pid
    names = {r[0]: r[1] for r in conn.execute("SELECT team_id, full_name FROM nba_ref.team_roster_snapshot")}
    inj = defaultdict(dict)
    for gd, ts, tname, pl, st in conn.execute("""SELECT game_date, snapshot_ts, team, player_name, status FROM nba_daily.injury_report_snapshots
          WHERE snapshot_ts <= game_date::timestamptz + interval '21 hours' ORDER BY game_date, snapshot_ts"""):
        k = (gd, tname)
        if inj[k].get("_ts") != ts: inj[k] = {"_ts": ts}
        inj[k][pl] = st
    def avg_pa(pid, d, k=20):
        h = [x for x in ph.get(pid, []) if x[0] < d][-k:]
        if len(h) < 8: return None
        return np.mean([x[2] for x in h]), np.mean([x[3] for x in h])
    nan = float("nan")
    lead = np.full(n, nan); outast = np.full(n, nan); oa = np.full(n, nan); op = np.full(n, nan); opace = np.full(n, nan)
    team_players = defaultdict(set)
    for pid, h in ph.items():
        for x in h: team_players[x[1]].add(pid)
    cache = {}
    for i, (d, p) in enumerate(zip(dates, pids)):
        tg = pteam_game.get((p, d))
        if tg is None: continue
        tm, gid = tg
        opp = [t for t in game_team[gid] if t != tm]
        if opp:
            hist = [x for x in allowed.get(opp[0], []) if x[0] < d][-15:]
            if len(hist) >= 8:
                op[i] = np.mean([x[1] for x in hist]); oa[i] = np.mean([x[2] for x in hist]); opace[i] = np.mean([x[3] for x in hist])
        if tm in names:
            e = inj.get((d, names[tm]))
            if e is not None:
                key = (d, tm)
                if key not in cache:
                    sc = []
                    for q in team_players[tm]:
                        r = avg_pa(q, d)
                        if r is not None: sc.append((r[0], r[1], q))
                    sc.sort(reverse=True)
                    cache[key] = sc[:3]
                outs = {name2pid.get(_norm(k)) for k, v in e.items() if k != "_ts" and v in ("Out", "Doubtful")}
                tot = 0.0; ta = 0.0
                for ppg, apg, q in cache[key]:
                    if q != p and q in outs: tot += ppg; ta += apg
                lead[i] = tot; outast[i] = ta
    ob = np.full(n, nan); gap = np.full(n, nan)
    def last_gap(t, d):
        h = [x[0] for x in allowed.get(t, []) if x[0] < d]
        return min(4, (d - h[-1]).days) if h else None
    for i, (d, p) in enumerate(zip(dates, pids)):
        tg = pteam_game.get((p, d))
        if tg is None: continue
        tm, gid = tg
        opp = [t for t in game_team[gid] if t != tm]
        if not opp: continue
        ro = last_gap(opp[0], d); rt = last_gap(tm, d)
        if ro is None or rt is None: continue
        ob[i] = 1.0 if (ro <= 1 and rt > 1) else 0.0; gap[i] = rt - ro
    out = {"sg_lead_out": lead, "sg_out_ast": outast, "sg_opp_ast": oa, "sg_opp_pts": op, "sg_opp_pace": opace, "sg_opp_b2b": ob, "sg_rest_gap": gap}
    for k in list(out): out[k + "_lo"] = -out[k]
    return out
