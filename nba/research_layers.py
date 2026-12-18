#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 2 LAYERING (owner directive 2026-12-17): stack ranks/trailings on real board legs.
Per (app, line_type, side, prop|ALL) and per day: stage 1 keeps the top N legs by rank A (N in N1), stage 2 keeps the top M of those by rank B (M in M2).
Ranks = base (hit_prob, score_certified, ...) + trailing (tr5..streak) + extra (form vs line, minutes, rest) + consensus. Leg metric = won*mult-1 on REAL graded legs.
Prints LY| lines for every layered band with n>=MINN and ROI >= LYMIN, with seasons and the without-5-best-days ROI, plus the single-rank baseline of rank B for comparison (lift).
Env: DATABASE_URL, APPS, LTS (default regular), MINN (100), LYMIN (0.03), N1 (5,10,20,40), M2 (1,2,3,5), PROPS (default ALL + biggest), SIDES.
"""
import os, sys, time
import numpy as np, psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import research_rank_extra as RX
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
APPS = (os.environ.get("APPS") or "underdog").split(",")
LTS = (os.environ.get("LTS") or "regular").split(",")
SIDES = (os.environ.get("SIDES") or "Under,Over").split(",")
MINN = int(os.environ.get("MINN") or 100)
PLACEBO = os.environ.get("PLACEBO") == "1"   # replace every rank by random noise (same engine, same filters): measures the false-positive rate of the search
LYMIN = float(os.environ.get("LYMIN") or 0.03)
WF = os.environ.get("WF") == "1"  # select on first half only, so the second half is an honest test
N1 = [int(x) for x in (os.environ.get("N1") or "5,10,20,40").split(",")]
M2 = [int(x) for x in (os.environ.get("M2") or "1,2,3,5").split(",")]
PROPS = (os.environ.get("PROPS") or "points,rebounds,assists,threes_made,pra,pts_reb,pts_ast,reb_ast,steals,blocks,stocks,turnovers,fantasy_score").split(",")

def pos_in_day(v, idx, di):
    """1-based position by value desc within each day, for legs idx (NaN excluded -> 10**9)."""
    out = np.full(len(idx), 10**9)
    ok = np.where(~np.isnan(v[idx]))[0]
    if len(ok) == 0: return out
    o = ok[np.lexsort((-v[idx][ok], di[idx][ok]))]
    dd = di[idx][o]; first = np.r_[0, np.where(np.diff(dd) != 0)[0] + 1]
    pos = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)])) + 1
    out[o] = pos
    return out

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    for app in APPS:
        log(f"load {app}")
        ltx = "line_type"
        if os.environ.get("EQUIV") == "1" and app == "underdog":  # certified UD relabel: 24-25 lower_payout with mult>=1.75 is regular
            ltx = "CASE WHEN game_date < DATE '2025-07-01' AND line_type='lower_payout' AND mult >= 1.75 THEN 'regular' ELSE line_type END"
        rows = conn.execute("""SELECT game_date, """ + ltx + """, side, prop, hit_prob, score_certified, hit_rate_est, hit_rate_d, roi, roi_floor, score_roi,
              breakeven, mult, sample_n, won, player_id, line
              FROM nba_research.legs_graded WHERE app=%s""", (app,)).fetchall()
        log(f"{app}: {len(rows)} graded legs")
        f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
        dates = [r[0] for r in rows]; lt = np.array([r[1] for r in rows]); sd = np.array([r[2] for r in rows]); pr = np.array([r[3] for r in rows])
        hp, sc, hre, hrd, roi, rf, sroi, be, mult, sn = f(4), f(5), f(6), f(7), f(8), f(9), f(10), f(11), f(12), f(13)
        won = np.array([float(r[14]) for r in rows]); pnl = won * mult - 1.0
        ssn = np.array([RX.season(d) for d in dates]); dix = {d: i for i, d in enumerate(sorted(set(dates)))}; di = np.array([dix[d] for d in dates]); nd = len(dix)
        half = di >= (nd // 2)
        pids = [str(r[15]) for r in rows]; lines = [r[16] for r in rows]
        RK = {"hit_prob": hp, "score_certified": sc, "hit_rate_est": hre, "hit_rate_d": hrd, "roi": roi, "roi_floor": rf, "score_roi": sroi,
              "edge_hp_be": hp - be, "hp_x_mult": hp * mult, "edge_hre_be": hre - be, "sample_n": sn}
        RK.update(RX.trail_ranks(conn, dates, [r[15] for r in rows], list(pr), list(sd)))
        RK.update(RX.extra_ranks(conn, dates, pids, list(pr), list(sd), lines))
        RK.update(RX.cons_ranks(conn, dates, pids, list(pr), list(sd), lines, hp, be))
        if os.environ.get("SIG") == "1":
            import research_sigranks as SR
            RK.update(SR.build(conn, dates, pids))
        if os.environ.get("SIG") == "2":
            import research_sigranks2 as SR2
            RK.update(SR2.build(conn, dates, pids))
        if PLACEBO:
            rng = np.random.default_rng(7); RK = {k: rng.random(len(v)) for k, v in RK.items()}
        names = [k for k, v in RK.items() if np.isfinite(v).sum() > 0.05 * len(v)]
        log(f"{app}: {len(names)} ranks usable")
        for L in LTS:
            for S in SIDES:
                base = (lt == L) & (sd == S)
                for P in ["ALL"] + PROPS:
                    m = base if P == "ALL" else base & (pr == P)
                    idx = np.where(m)[0]
                    if len(idx) < MINN * 3: continue
                    POS = {k: pos_in_day(RK[k], idx, di) for k in names}
                    for a in names:
                        for N in N1:
                            s1 = np.where(POS[a] <= N)[0]
                            if len(s1) < MINN: continue
                            sub = idx[s1]
                            for b in names:
                                if b == a: continue
                                p2 = pos_in_day(RK[b], sub, di)
                                for M in M2:
                                    sel = sub[p2 <= M]
                                    if len(sel) < MINN: continue
                                    x = pnl[sel]; rt = x.mean()
                                    h1p = pnl[sel[~half[sel]]]
                                    if WF:
                                        if len(h1p) < 40 or h1p.mean() < LYMIN: continue
                                    elif rt < LYMIN: continue
                                    per = []
                                    for s_ in (0, 1, 2):
                                        k = sel[ssn[sel] == s_]
                                        per.append(f"{100*pnl[k].mean():+.0f}%/{len(k)}" if len(k) >= 15 else "-")
                                    dday = np.bincount(di[sel], weights=pnl[sel], minlength=nd); dn = np.bincount(di[sel], minlength=nd); act = dn > 0
                                    ds = np.sort(dday[act]); w5 = (ds[:-5].sum() / max(1, dn[act].sum())) if act.sum() > 10 else float("nan")
                                    h1 = pnl[sel[~half[sel]]]; h2 = pnl[sel[half[sel]]]
                                    print(f"LY|{app}|{L}|{S}|{P}|{a}|top{N}|{b}|top{M}|n={len(sel)}|h1={100*h1.mean() if len(h1) else float('nan'):+.1f}%/{len(h1)}|h2={100*h2.mean() if len(h2) else float('nan'):+.1f}%/{len(h2)}|days={int(act.sum())}|hit={100*won[sel].mean():.1f}%|mult={mult[sel].mean():.2f}|roi={100*rt:+.1f}%|s24={per[0]}|s25={per[1]}|s26={per[2]}|w5={100*w5:+.1f}%", flush=True)
    log("done")
if __name__ == "__main__": main()
