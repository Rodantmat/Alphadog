#!/usr/bin/env python3
"""RESEARCH (READ-ONLY except nba_research.x_online5_out) - ONLINE round 5 task 4: sportsbook-consensus (nba_market.market_consensus, snapshot 'window' ~19:38 UTC, before the build)
as sharp-market check on the v3.5 UD4/UD2 (and PP5) pools. Flags: UD line harder/easier than the consensus main line (side-aware); at equal line, consensus side probability <.50 / >=.55.
veto/boost slip tests with the research_online5 engine (void-aware, paired day-bootstrap CI, 20 placebos)."""
import os, collections
import numpy as np
import research_online5 as R5
from research_online5 import *
MK = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks", "turnovers": "turnovers", "points_rebounds_assists": "pra", "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast", "blocks_steals": "stocks"}
def main():
    conn, tmm, Rw, LN = R5.load()
    names = {}
    for fn, pid in conn.execute("select full_name, replace(player_id,'nba_','') from nba_stats.player_roster_snapshot"): names["".join(ch for ch in fn.lower() if ch.isalnum())] = pid
    C = collections.defaultdict(list)
    for d, pl, mk, ln, po, bk, sd in conn.execute("select game_date, player, market_key, line, p_over_median, books, p_over_sd from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2025-10-21' and market_key not like '%alternate' and p_over_median is not null"):
        pid = names.get("".join(ch for ch in pl.lower() if ch.isalnum())); prop = MK.get(mk.replace("player_", ""))
        if pid and prop: C[(d, pid, prop)].append((float(ln), float(po), int(bk or 0), float(sd or 0)))
    P(f"CONS|keys={len(C)}")
    for nm in os.environ.get("SETS", "UD4,UD2,PP5").split(","):
        app, size, ns, T, RK, lts = SETS[nm]; day = pool(Rw[app], app, tmm, T, RK, lts); days = sorted(day); allc = [c for L in day.values() for c in L]
        for c in allc:
            e = C.get((c["d"], c["pid"], c["prop"])); f = {}
            if e:
                m = min(e, key=lambda x: abs(x[0] - c["line"])); f["cov"] = True
                gap = (c["line"] - m[0]) if c["side"] == "Over" else (m[0] - c["line"])
                f["gap"] = "harder" if gap > 1e-9 else ("easier" if gap < -1e-9 else "equal")
                if f["gap"] == "equal":
                    ps = m[1] if c["side"] == "Over" else 1 - m[1]; f["ps"] = ps
                f["books"] = m[2]
            else: f["cov"] = False
            c["f"] = f
        cov = collections.Counter((c["f"].get("gap") if c["f"]["cov"] else "none") for c in allc)
        base = run(day, app, size, ns); b = summ(base[0], base[1], days)
        P(f"BASE|{nm}|cands={len(allc)}|coverage {dict(cov)}|slips={b['sl']}|ROI={b['roi']:+.1f}|25/26={b['r1']:+.1f}|26/27={b['r2']:+.1f}|lose={b['ld']:.0f}%|run={b['run']}|DD={b['dd']:.1f}|units={b['u']:+.1f}")
        FL = {"line harder than consensus": (lambda c: c["f"].get("gap") == "harder"), "line easier than consensus": (lambda c: c["f"].get("gap") == "easier"),
              "equal line, consensus side p<.50": (lambda c: c["f"].get("ps", 1) < .50), "equal line, consensus side p<.52": (lambda c: c["f"].get("ps", 1) < .52),
              "equal line, consensus side p>=.55": (lambda c: c["f"].get("ps", 0) >= .55), "no consensus coverage": (lambda c: not c["f"]["cov"])}
        for fn, fl in FL.items():
            for k in (1, 2):
                a = [c for c in allc if fl(c) and blk(c["d"]) == k]; z = [c for c in allc if not fl(c) and blk(c["d"]) == k]
                if a and z: P(f"LEG|{nm}|{fn}|season {k}|n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f} | rest n={len(z)} wr={np.mean([c['won'] for c in z]):.3f} v={np.mean([c['won']*c['mm'] for c in z]):.3f}")
            el = lambda c: c["f"]["cov"]
            if "easier" in fn or ">=.55" in fn:
                for bn, fac in R5.BOOST.items():
                    if bn == "b06": continue
                    kf = (lambda c, fl=fl, fac=fac: (c["K"] * fac if fac < 99 else c["K"] + 10) if fl(c) else c["K"])
                    R5.report(nm, f"{fn} boost|{bn}", day, app, size, ns, base, days, key=kf, elig=el, flag=fl)
            else:
                R5.report(nm, f"{fn} veto", day, app, size, ns, base, days, veto=fl, elig=(el if "no consensus" not in fn else None), flag=fl)
    try:
        conn.execute("create table if not exists nba_research.x_online5_out(tag text, ts timestamptz default now(), line text)")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_online5_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r5c"), l[:3000]) for l in R5.OUT])
        conn.commit(); print("SAVED", len(R5.OUT))
    except Exception as e: print("SAVEFAIL", e)
if __name__ == "__main__": main()
