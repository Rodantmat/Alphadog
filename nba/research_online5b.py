#!/usr/bin/env python3
"""RESEARCH (READ-ONLY except nba_research.x_online5_out) - ONLINE round 5 task 3: as-of NBA official injury report (nba_research.x_online_inj, both seasons)
-> own-status / star-teammate-out flags on the v3.5 UD4 / UD2 pools; veto (swap) and boost; paired CI, 20 placebos, void-aware (reuses research_online5 engine).
Report used = latest report with ET time <= 05:15 PM on the game date (before the 22:20 UTC build)."""
import os, bisect, collections, datetime as dt
import numpy as np
import research_online5 as R5
from research_online5 import *
def main():
    conn, tmm, Rw, LN = R5.load()
    names = {}
    for fn, pid in conn.execute("select full_name, replace(player_id,'nba_','') from nba_stats.player_roster_snapshot"): names["".join(ch for ch in fn.lower() if ch.isalnum())] = pid
    inj = conn.execute("select game_date, team, player, status from nba_research.x_online_inj").fetchall()
    P(f"INJ|rows={len(inj)}|dates={len({r[0] for r in inj})}|min={min(r[0] for r in inj)}|max={max(r[0] for r in inj)}")
    # minutes history + team abbreviation per player-game
    G = collections.defaultdict(list)
    for pid, d, mi, mu in conn.execute("select replace(player_id,'nba_',''), game_date, min, matchup from nba_stats.player_game_log where game_date>=date '2025-04-01' and min is not null order by game_date"): G[pid].append((d, float(mi), mu.split()[0]))
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    def l10(pid, d):
        gl = G.get(pid); 
        if not gl: return None
        i = bisect.bisect_left(GD[pid], d); prev = gl[max(0, i - 10):i]
        return (sum(x[1] for x in prev) / len(prev), prev[-1][2], prev[-1][0]) if len(prev) >= 5 else None
    miss = collections.Counter(); ST = collections.defaultdict(dict)   # (d, ab) -> {pid: status}
    for d, team, pl, stt in inj:
        if "," in pl: last, first = pl.split(",", 1); nm = (first.strip() + " " + last.strip())
        else: nm = pl
        key = "".join(ch for ch in nm.lower() if ch.isalnum()); pid = names.get(key)
        ab = CANON.get(team) or CANON.get(team.replace("LA Clippers", "Los Angeles Clippers"))
        if pid is None: miss[stt] += 1; continue
        ST[(d, ab)][pid] = stt
    P(f"NAMEMAP|unmatched rows by status {dict(miss)}|team-days={len(ST)}")
    def feat(c):
        d = c["d"]; pid = c["pid"]; r = l10(pid, d); f = {}
        if r is None: return f
        ab = ABB.get(r[1], r[1]); roster = ST.get((d, ab))
        if roster is None: f["covered"] = False; return f
        f["covered"] = True; own = roster.get(pid)
        f["own_q"] = own in ("Questionable", "Doubtful"); f["own_prob"] = own == "Probable"; f["own_avail_listed"] = own == "Available"
        so = sq = so20 = 0
        for tp, tst in roster.items():
            if tp == pid: continue
            m = l10(tp, d)
            if not m: continue
            if tst in ("Out", "Doubtful") and (d - m[2]).days <= (int(os.environ.get("FRESH", "7")) if os.environ.get("FRESH") else 10**6):
                if m[0] >= 24: so += 1
                if m[0] >= 18: so20 += 1
            if tst == "Questionable" and m[0] >= 24: sq += 1
        f["star_out"] = so; f["rot_out"] = so20; f["star_q"] = sq
        return f
    for nm in os.environ.get("SETS", "UD4,UD2").split(","):
        app, size, ns, T, RK, lts = SETS[nm]; day = pool(Rw[app], app, tmm, T, RK, lts); days = sorted(day); allc = [c for L in day.values() for c in L]
        for c in allc: c["f"] = feat(c)
        cov = sum(1 for c in allc if c["f"].get("covered")); 
        base = run(day, app, size, ns); b = summ(base[0], base[1], days)
        P(f"BASE|{nm}|days={len(days)}|cands={len(allc)}|covered={cov}|slips={b['sl']}|ROI={b['roi']:+.1f}|25/26={b['r1']:+.1f}|26/27={b['r2']:+.1f}|lose={b['ld']:.0f}%|run={b['run']}|DD={b['dd']:.1f}|units={b['u']:+.1f}")
        FL = {
            "own Questionable/Doubtful": (lambda c: c["f"].get("own_q") is True),
            "own Probable": (lambda c: c["f"].get("own_prob") is True),
            "FRESH star(>=24m) teammate Out/Doubtful, any side": (lambda c: c["f"].get("star_out", 0) >= 1),
            "FRESH star teammate Out, Over": (lambda c: c["side"] == "Over" and c["f"].get("star_out", 0) >= 1),
            "FRESH star teammate Out, Under": (lambda c: c["side"] == "Under" and c["f"].get("star_out", 0) >= 1),
            "FRESH >=18m teammate Out x2+": (lambda c: c["f"].get("rot_out", 0) >= 2),
            "star teammate Questionable": (lambda c: c["f"].get("star_q", 0) >= 1),
        }
        for fn, fl in FL.items():
            fl_all = [c for c in allc if fl(c)]
            for k in (1, 2):
                a = [c for c in fl_all if blk(c["d"]) == k]; z = [c for c in allc if c["f"].get("covered") and not fl(c) and blk(c["d"]) == k]
                if a and z: P(f"LEG|{nm}|{fn}|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
            R5.report(nm, f"{fn} veto", day, app, size, ns, base, days, veto=fl, elig=(lambda c: c["f"].get("covered")), flag=fl)
            if "Out" in fn and "Over" in fn and "FRESH" in fn:
                for bn, fac in R5.BOOST.items():
                    if bn == "b06": continue
                    kf = (lambda c, fl=fl, fac=fac: (c["K"] * fac if fac < 99 else c["K"] + 10) if fl(c) else c["K"])
                    R5.report(nm, f"{fn} boost|{bn}", day, app, size, ns, base, days, key=kf, elig=(lambda c: c["side"] == "Over" and c["f"].get("covered")), flag=fl)
    try:
        conn.execute("create table if not exists nba_research.x_online5_out(tag text, ts timestamptz default now(), line text)")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_online5_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r5b"), l[:3000]) for l in R5.OUT])
        conn.commit(); print("SAVED", len(R5.OUT))
    except Exception as e: print("SAVEFAIL", e)
if __name__ == "__main__": main()
