#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PHASE 1A RANKINGS: every rank x every app x line_type x side x prop line, TOP DEPTH BANDS on REAL board legs (owner directive 2026-12-17 15:58 Bogota).
Legs = nba_score.board_roi (real daily board, real mult), graded by nba_score.cal_truth (no row = void, excluded). Leg metric = won*mult-1 (hit rate vs the leg's real multiplier).
Per day, legs of the (app, line_type, side, prop|ALL) set are ordered by each rank; cumulative tops (1..50) and slices (1-3, 4-6, ...) are measured per season
(24-25, 25-26, 26-27) and without the 5 best days. Prints TB| lines for every band with >=40 legs that is positive or near break-even (>= -3%) in the total.
Ranks: hit_prob (final HP), score_certified (final score), hit_rate_est, hit_rate_d, roi, roi_floor, score_roi, edge=hit_prob-breakeven, hp*mult, hre-breakeven, sample_n.
Env: DATABASE_URL, APPS (default all), MINN.
"""
import os, sys, time
from collections import defaultdict
import numpy as np, psycopg
T0 = time.time()
def log(m): print(f"[{time.time()-T0:6.0f}s] {m}", flush=True)
APPS = (os.environ.get("APPS") or "underdog,prizepicks,sleeper,fliff").split(",")
MINN = int(os.environ.get("MINN") or 40)
CUM = [1, 2, 3, 5, 8, 10, 15, 20, 30, 50, 10**6]
SL = [(1, 3), (4, 6), (7, 10), (11, 15), (16, 25), (26, 40), (41, 70)]
def season(d):
    s = d.isoformat()
    return 0 if s < "2025-07-01" else (1 if s < "2026-07-01" else 2)
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    for app in APPS:
        log(f"load {app}")
        rows = conn.execute("""SELECT r.game_date, r.line_type, r.side, r.prop, r.hit_prob, r.score_certified, r.hit_rate_est, r.hit_rate_d, r.roi, r.roi_floor, r.score_roi,
              r.breakeven, r.mult, r.sample_n, t.won
              FROM nba_score.board_roi r JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
              WHERE r.app=%s AND r.mult IS NOT NULL AND t.won IS NOT NULL""", (app,)).fetchall()
        log(f"{app}: {len(rows)} graded real legs")
        f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
        dates = [r[0] for r in rows]; lt = np.array([r[1] for r in rows]); sd = np.array([r[2] for r in rows]); pr = np.array([r[3] for r in rows])
        hp, sc, hre, hrd, roi, rf, sroi, be, mult, sn = f(4), f(5), f(6), f(7), f(8), f(9), f(10), f(11), f(12), f(13)
        won = np.array([float(r[14]) for r in rows]); pnl = won * mult - 1.0
        ssn = np.array([season(d) for d in dates]); dix = {d: i for i, d in enumerate(sorted(set(dates)))}; di = np.array([dix[d] for d in dates]); nd = len(dix)
        RK = {"hit_prob": hp, "score_certified": sc, "hit_rate_est": hre, "hit_rate_d": hrd, "roi": roi, "roi_floor": rf, "score_roi": sroi,
              "edge_hp_be": hp - be, "hp_x_mult": hp * mult, "edge_hre_be": hre - be, "sample_n": sn}
        for L in sorted(set(lt)):
            for S in sorted(set(sd)):
                base = (lt == L) & (sd == S)
                if base.sum() < MINN: continue
                for P in ["ALL"] + sorted(set(pr[base])):
                    m = base if P == "ALL" else base & (pr == P)
                    idx = np.where(m)[0]
                    if len(idx) < MINN: continue
                    for rn, v in RK.items():
                        ok = idx[~np.isnan(v[idx])]
                        if len(ok) < MINN: continue
                        o = ok[np.lexsort((-v[ok], di[ok]))]          # by day, value desc
                        dd = di[o]; first = np.r_[0, np.where(np.diff(dd) != 0)[0] + 1]
                        pos = np.arange(len(o)) - np.repeat(first, np.diff(np.r_[first, len(o)])) + 1
                        bands = [(f"top{n if n < 10**6 else 'all'}", pos <= n) for n in CUM] + [(f"r{a}-{b}", (pos >= a) & (pos <= b)) for a, b in SL]
                        for bn, bm in bands:
                            sel = o[bm]
                            if len(sel) < MINN: continue
                            x = pnl[sel]; roi_t = x.mean()
                            if roi_t < -0.03: continue
                            per = []
                            for s_ in (0, 1, 2):
                                k = sel[ssn[sel] == s_]
                                per.append(f"{100*pnl[k].mean():+.0f}%/{len(k)}" if len(k) >= 15 else "-")
                            dday = np.bincount(di[sel], weights=pnl[sel], minlength=nd); dn = np.bincount(di[sel], minlength=nd); act = dn > 0
                            ds = np.sort(dday[act]); w5 = (ds[:-5].sum() / max(1, (dn[act].sum() - 0))) if act.sum() > 10 else float("nan")
                            print(f"TB|{app}|{L}|{S}|{P}|{rn}|{bn}|n={len(sel)}|days={int(act.sum())}|hit={100*won[sel].mean():.1f}%|mult={mult[sel].mean():.2f}|roi={100*roi_t:+.1f}%|s24={per[0]}|s25={per[1]}|s26={per[2]}|w5={100*w5:+.1f}%", flush=True)
    log("done")
if __name__ == "__main__": main()
