#!/usr/bin/env python3
"""RESEARCH (READ-ONLY except nba_research.x_online5_out) - ONLINE round 5 task 4b: leg-level gradient of sportsbook consensus side probability (window snapshot, equal line only)
in WIDE UD / PP pools (T .50, RK<=5, all days both seasons). Hit-rate and mm-value difference flagged vs rest by prob bin, per season, day-block 95% CI, plus UD line-vs-consensus gap bins."""
import os, collections
import numpy as np
import research_online5 as R5
from research_online5 import *
from research_online5c import MK
rng2 = np.random.default_rng(5)
def dboot(legs, fl, key, Bn=2000):
    days = sorted({c["d"] for c in legs}); di = {d: i for i, d in enumerate(days)}; n = len(days)
    day = np.array([di[c["d"]] for c in legs]); x = np.array([key(c) for c in legs], float); f = np.array([fl(c) for c in legs], bool)
    sf = np.bincount(day, weights=x * f, minlength=n); nf = np.bincount(day, weights=f.astype(float), minlength=n)
    sr = np.bincount(day, weights=x * ~f, minlength=n); nr = np.bincount(day, weights=(~f).astype(float), minlength=n)
    e0 = sf.sum() / max(nf.sum(), 1) - sr.sum() / max(nr.sum(), 1); idx = rng2.integers(0, n, (Bn, n))
    e = sf[idx].sum(1) / np.maximum(nf[idx].sum(1), 1) - sr[idx].sum(1) / np.maximum(nr[idx].sum(1), 1)
    return 100 * e0, 100 * np.percentile(e, 2.5), 100 * np.percentile(e, 97.5)
def main():
    conn, tmm, Rw, LN = R5.load()
    names = {}
    for fn, pid in conn.execute("select full_name, replace(player_id,'nba_','') from nba_stats.player_roster_snapshot"): names["".join(ch for ch in fn.lower() if ch.isalnum())] = pid
    C = collections.defaultdict(list)
    for d, pl, mk, ln, po, bk, sd in conn.execute("select game_date, player, market_key, line, p_over_median, books, p_over_sd from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2025-10-21' and market_key not like '%alternate' and p_over_median is not null"):
        pid = names.get("".join(ch for ch in pl.lower() if ch.isalnum())); prop = MK.get(mk.replace("player_", ""))
        if pid and prop: C[(d, pid, prop)].append((float(ln), float(po), int(bk or 0)))
    for app, T, RK, lts in (("underdog", .50, 5, None), ("underdog", .50, 5, ["regular"]), ("prizepicks", .50, 5, ["regular"])):
        day = pool(Rw[app], app, tmm, T, RK, lts); allc = [c for L in day.values() for c in L]; nm = f"{app[:2].upper()} wide T{T} RK{RK} {'reg' if lts else 'all'}"
        eq = []
        for c in allc:
            e = C.get((c["d"], c["pid"], c["prop"]))
            if not e: continue
            m = min(e, key=lambda x: abs(x[0] - c["line"]))
            if abs(m[0] - c["line"]) < 1e-9: c["ps"] = m[1] if c["side"] == "Over" else 1 - m[1]; eq.append(c)
        P(f"WIDE|{nm}|legs={len(allc)}|equal-line with consensus={len(eq)}")
        bins = [(0, .45), (.45, .50), (.50, .52), (.52, .55), (.55, .60), (.60, 1.01)]
        for k in (0, 1, 2):
            sub = [c for c in eq if k == 0 or blk(c["d"]) == k]
            if not sub: continue
            P(f"  season {'both' if k == 0 else k}|n={len(sub)} base wr={np.mean([c['won'] for c in sub]):.3f} v={np.mean([c['won']*c['mm'] for c in sub]):.3f} mean hre/K={np.mean([c['K'] for c in sub]):.3f}")
            for lo, hi in bins:
                a = [c for c in sub if lo <= c["ps"] < hi]
                if len(a) >= 20: P(f"    p_side in [{lo:.2f},{hi:.2f}) n={len(a)} wr={np.mean([c['won'] for c in a]):.3f} v={np.mean([c['won']*c['mm'] for c in a]):.3f}")
            for th in (.50, .52):
                fl = lambda c, th=th: c["ps"] < th
                e1 = dboot(sub, fl, lambda c: c["won"]); e2 = dboot(sub, fl, lambda c: c["won"] * c["mm"])
                P(f"    FLAG p<{th}: wr diff {e1[0]:+.1f} pts [{e1[1]:+.1f},{e1[2]:+.1f}] | v diff {e2[0]:+.1f} [{e2[1]:+.1f},{e2[2]:+.1f}] | flagged n={sum(1 for c in sub if fl(c))}")
            for side in ("Over", "Under"):
                s2 = [c for c in sub if c["side"] == side]
                if len(s2) > 50:
                    fl = lambda c: c["ps"] < .50; e1 = dboot(s2, fl, lambda c: c["won"])
                    P(f"    {side}: FLAG p<.50 wr diff {e1[0]:+.1f} [{e1[1]:+.1f},{e1[2]:+.1f}] flagged n={sum(1 for c in s2 if fl(c))}/{len(s2)}")
    try:
        conn.execute("create table if not exists nba_research.x_online5_out(tag text, ts timestamptz default now(), line text)")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_online5_out(tag,line) values (%s,%s)", [(os.environ.get("RUNTAG", "r5d"), l[:3000]) for l in R5.OUT])
        conn.commit(); print("SAVED", len(R5.OUT))
    except Exception as e: print("SAVEFAIL", e)
if __name__ == "__main__": main()
