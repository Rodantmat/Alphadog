#!/usr/bin/env python3
"""RESEARCH round 6, task 5 (writes ONLY nba_research.x_online6_out) - ideas from the online scan, tested in the round-5 framework (v3.5 pools UD4 / UD2, void-aware, paired day-bootstrap CI, 20 placebos):
 BLOW  blowout risk: |morning spread| >= 8/10/12 -> Over veto, Under boost (StatsBench/RotoWire 'garbage time' rule: spread >= 12 or 20-pt Q4 leads rest starters)
 HOT   regression after hot/cold streaks: L5 vs L20 average of the leg's own stat (ratio): hot Over veto, cold Under veto, cold Over boost
 FATIG schedule fatigue: team back-to-back, 3 games in 4 days, 4 in 6 days (Over veto / Under boost), opponent on back-to-back (Over boost)
 TIP   game start time from the official report (tip ET < 19:00 / < 17:00): Over veto / Under boost
 TRAV  travel: arena time-zone shift >= 2 h eastward vs the team's previous game venue, 1 day or less since: Over veto
Everything uses only information known before tip (schedule, morning spread, own stat history). Env: SETS (UD4,UD2), NPS, RUNTAG"""
import os, bisect, collections, datetime as dt, statistics as st
import numpy as np, psycopg
from zoneinfo import ZoneInfo
import research_online5 as R5
from research_online5 import *
OUT6 = []
_P = R5.P
def P6(*a):
    s = " ".join(str(x) for x in a); print(s, flush=True); OUT6.append(s)
R5.P = P6; P = P6      # report() inside R5 calls module-level P -> route into OUT6 (R5.P rebinding is enough since report uses the module global)
def main():
    conn, tmm, Rw, LN = R5.load()
    G = collections.defaultdict(list); TD = collections.defaultdict(list); VEN = {}; TID = {}
    for pid, d, mi, mu, tid, pts, reb, ast, oreb, f3, stl, blk, tov in conn.execute("""select replace(player_id,'nba_',''), game_date, min, matchup, team_id, pts, reb, ast, oreb, fg3m, stl, blk, tov
            from nba_stats.player_game_log where game_date>=date '2025-04-01' and min is not null order by game_date"""):
        home = " vs. " in mu; ab = R5.ABB.get(mu.split()[0], mu.split()[0]); opp = R5.ABB.get(mu.split()[-1], mu.split()[-1])
        v = {"points": pts, "rebounds": reb, "assists": ast, "oreb": oreb, "threes_made": f3, "steals": stl, "blocks": blk, "turnovers": tov,
             "pra": (pts or 0) + (reb or 0) + (ast or 0), "pts_reb": (pts or 0) + (reb or 0), "pts_ast": (pts or 0) + (ast or 0), "reb_ast": (reb or 0) + (ast or 0), "stocks": (stl or 0) + (blk or 0)}
        G[pid].append((d, float(mi), ab, opp, home, {k: (None if x is None else float(x)) for k, x in v.items()}))
        if (ab, d) not in VEN: VEN[(ab, d)] = (home, opp); TD[ab].append(d)
        TID[ab] = tid
    for ab in TD: TD[ab] = sorted(set(TD[ab]))
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    # arena time zone (UTC offset hours, standard time) per team abbr
    TZ = {}
    try:
        tzn = {tid: z for tid, z in conn.execute("select team_id, timezone from nba_ref.arenas")}
        for ab, tid in TID.items():
            z = tzn.get(tid) or tzn.get(str(tid).replace("nba_", ""))
            if z:
                try: TZ[ab] = ZoneInfo(z).utcoffset(dt.datetime(2026, 1, 15)).total_seconds() / 3600
                except Exception: pass
    except Exception as e: P(f"TZFAIL {e}")
    P(f"LOAD|players={len(G)}|teams with tz={len(TZ)}")
    spr = collections.defaultdict(list)
    for d, h, a, m, o, p in conn.execute("select game_date,home_team,away_team,market,outcome,point from nba_market.game_lines_snapshots where snapshot_label='morning' and market='spreads' and point is not null and game_date>=date '2025-07-01'"):
        c = R5.CANON.get(h)
        if c and o == h: spr[(d, c)].append(float(p))
    SPR = {k: st.median(v) for k, v in spr.items()}
    tip = {}
    for d, mu, gt in conn.execute("select game_date, matchup, min(game_time) from nba_daily.injury_report_snapshots where game_date>=date '2025-10-01' and game_time ~ '^[0-9]+:[0-9]+$' group by 1,2"):
        h_, m_ = [int(x) for x in gt.split(":")]; h_ = h_ + 12 if h_ <= 11 else h_
        a, b = mu.split("@"); tip[(d, R5.ABB.get(b, b))] = h_ + m_ / 60; tip[(d, R5.ABB.get(a, a))] = h_ + m_ / 60
    P(f"LOAD|spreads={len(SPR)}|tips={len(tip)}")
    def feat(c):
        d = c["d"]; pid = c["pid"]; gl = G.get(pid); f = {}
        if not gl: return f
        i = bisect.bisect_left(GD[pid], d)
        row = next((x for x in gl[i:i + 1] if x[0] == d), None)       # the game itself gives team / opponent / venue (schedule fact known pre-tip)
        if row is None: return f
        ab, opp, home = row[2], row[3], row[4]; hab = ab if home else opp
        sp = SPR.get((d, R5.ABB.get(hab, hab)))
        if sp is not None: f["asp"] = abs(sp); f["fav"] = (sp if home else -sp) < 0
        prev = gl[max(0, i - 20):i]
        if len(prev) >= 15:
            a20 = np.mean([x[5][c["prop"]] for x in prev if x[5].get(c["prop"]) is not None] or [np.nan]); a5 = np.mean([x[5][c["prop"]] for x in prev[-5:] if x[5].get(c["prop"]) is not None] or [np.nan])
            if a20 and a20 > 0 and not np.isnan(a5): f["ratio"] = a5 / a20
        td = TD.get(ab, []); j = bisect.bisect_left(td, d)
        if j > 0:
            f["b2b"] = (d - td[j - 1]).days == 1
            f["g4"] = sum(1 for x in td[max(0, j - 3):j] if (d - x).days <= 3) + 1
            f["g6"] = sum(1 for x in td[max(0, j - 5):j] if (d - x).days <= 5) + 1
            pg = td[j - 1]; pv = VEN.get((ab, pg))
            if pv and ab in TZ:
                pv_tz = TZ.get(ab if pv[0] else pv[1]); cur_tz = TZ.get(ab if home else opp)
                if pv_tz is not None and cur_tz is not None: f["east"] = (cur_tz - pv_tz) if (d - pg).days <= 1 else 0.0
        to = VEN.get((opp, d)); tdo = TD.get(opp, []); jo = bisect.bisect_left(tdo, d)
        if jo > 0: f["opp_b2b"] = (d - tdo[jo - 1]).days == 1
        f["tip"] = tip.get((d, ab))
        return f
    FL = {}
    def over(c): return c["side"] == "Over"
    def under(c): return c["side"] == "Under"
    for X in (8, 10, 12):
        FL[f"BLOW |spread|>={X} Over veto"] = (lambda c, X=X: over(c) and c["f"].get("asp", 0) >= X, lambda c: "asp" in c["f"], "veto")
    FL["BLOW |spread|>=10 Under boost"] = (lambda c: under(c) and c["f"].get("asp", 0) >= 10, lambda c: "asp" in c["f"], "boost")
    FL["BLOW favourite by >=8 Over veto"] = (lambda c: over(c) and c["f"].get("fav") and c["f"].get("asp", 0) >= 8, lambda c: "asp" in c["f"], "veto")
    for R_ in (1.2, 1.3):
        FL[f"HOT L5/L20>={R_} Over veto"] = (lambda c, R_=R_: over(c) and c["f"].get("ratio", 0) >= R_, lambda c: "ratio" in c["f"], "veto")
    FL["HOT L5/L20<=0.8 Under veto"] = (lambda c: under(c) and c["f"].get("ratio", 9) <= .8, lambda c: "ratio" in c["f"], "veto")
    FL["COLD L5/L20<=0.85 Over boost"] = (lambda c: over(c) and c["f"].get("ratio", 9) <= .85, lambda c: "ratio" in c["f"], "boost")
    FL["HOT L5/L20>=1.2 Under boost"] = (lambda c: under(c) and c["f"].get("ratio", 0) >= 1.2, lambda c: "ratio" in c["f"], "boost")
    FL["FATIG team b2b Over veto"] = (lambda c: over(c) and c["f"].get("b2b") is True, lambda c: "b2b" in c["f"], "veto")
    FL["FATIG team b2b Under boost"] = (lambda c: under(c) and c["f"].get("b2b") is True, lambda c: "b2b" in c["f"], "boost")
    FL["FATIG 3 in 4 Over veto"] = (lambda c: over(c) and c["f"].get("g4", 0) >= 3, lambda c: "g4" in c["f"], "veto")
    FL["FATIG 4 in 6 Over veto"] = (lambda c: over(c) and c["f"].get("g6", 0) >= 4, lambda c: "g6" in c["f"], "veto")
    FL["FATIG opponent b2b Over boost"] = (lambda c: over(c) and c["f"].get("opp_b2b") is True, lambda c: "opp_b2b" in c["f"], "boost")
    FL["TIP tip<19:00 ET Over veto"] = (lambda c: over(c) and (c["f"].get("tip") or 99) < 19, lambda c: c["f"].get("tip") is not None, "veto")
    FL["TIP tip<19:00 ET Under boost"] = (lambda c: under(c) and (c["f"].get("tip") or 99) < 19, lambda c: c["f"].get("tip") is not None, "boost")
    FL["TIP tip<17:00 ET Over veto"] = (lambda c: over(c) and (c["f"].get("tip") or 99) < 17, lambda c: c["f"].get("tip") is not None, "veto")
    FL["TRAV east shift>=2h within 1d Over veto"] = (lambda c: over(c) and c["f"].get("east", 0) >= 2, lambda c: "east" in c["f"], "veto")
    for nm in os.environ.get("SETS", "UD4,UD2").split(","):
        app, size, ns, T, RK, lts = SETS[nm]; day = pool(Rw[app], app, tmm, T, RK, lts); days = sorted(day); allc = [c for L in day.values() for c in L]
        for c in allc: c["f"] = feat(c)
        cov = collections.Counter(k for c in allc for k in c["f"] if c["f"][k] is not None)
        base = run(day, app, size, ns); b = summ(base[0], base[1], days)
        P(f"BASE|{nm}|days={len(days)}|cands={len(allc)}|feature coverage {dict(cov)}|slips={b['sl']}|ROI={b['roi']:+.1f}|25/26={b['r1']:+.1f}|26/27={b['r2']:+.1f}|lose={b['ld']:.0f}%|run={b['run']}|DD={b['dd']:.1f}|units={b['u']:+.1f}")
        for fn, (fl, el, kind) in FL.items():
            for k in (1, 2):
                a = [c for c in allc if el(c) and fl(c) and blk(c["d"]) == k]; z = [c for c in allc if el(c) and not fl(c) and blk(c["d"]) == k]
                if len(a) >= 5 and z: P(f"LEG|{nm}|{fn}|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
            if kind == "veto": R5.report(nm, fn, day, app, size, ns, base, days, veto=fl, elig=el, flag=fl)
            else:
                for bn, fac in R5.BOOST.items():
                    if bn == "b06": continue
                    kf = (lambda c, fl=fl, fac=fac: (c["K"] * fac if fac < 99 else c["K"] + 10) if fl(c) else c["K"])
                    R5.report(nm, f"{fn}|{bn}", day, app, size, ns, base, days, key=kf, elig=el, flag=fl)
    conn.execute("create table if not exists nba_research.x_online6_out(tag text, ts timestamptz default now(), line text)")
    with conn.cursor() as c: c.executemany("insert into nba_research.x_online6_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r6_ideas"), l[:3000]) for l in OUT6 + R5.OUT])
    conn.commit(); print("SAVED", len(OUT6))
if __name__ == "__main__": main()
