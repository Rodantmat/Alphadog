#!/usr/bin/env python3
"""RESEARCH r10c (read-only): per-app best honest ROI sets with 6-30 slips/day variants (PP, Sleeper, Fliff via the r10 standalone as-of engine).
Grid app{PP,SL,FL} x struct{2P,3F,4F,5F,6F} x (T,RK){(.535,5),(.545,3),(.545,5),(.55,5)} x n{6,10,15,20,30}, Under side, cap 5, share<=1, as-of monthly calibration/qualification (engine of research_roi_r10).
'ROI deflated' = lower 5% bound of the IS day-block bootstrap (conservative). Table nba_research.x_roi_r10_lines run RUN mode T5."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
os.environ.setdefault("MODE", "T5")
import numpy as np, psycopg, time
import research_roi_r10 as R

def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); X = R.load(conn)
    is_, ho, h1, h2 = R.gm(X); rows = []
    for app in (1, 2, 3):
        tr = "own" if app < 3 - 1 else "donor"
        p, el = R.calibrate(X, app, 0, tr)
        for sk in ("2P", "3F", "4F", "5F", "6F"):
            st = "PP" + sk
            for T, RK in ((.535, 5), (.545, 3), (.545, 5), (.55, 5)):
                for n in (6, 10, 15, 20, 30):
                    P, Sl, LS = R.run_set(X, app, st, T, RK, n, 5, "U", 0, tr, p=p, el=el)
                    a = R.summ(P, Sl, is_)
                    if a is None: continue
                    b = R.summ(P, Sl, is_ & h1); c = R.summ(P, Sl, is_ & h2); h = R.summ(P, Sl, ho); lo, hi = R.boot_ci(P, Sl, is_)
                    rows.append((app, st, T, RK, n, a, b, c, h, lo))
                    R.tee(R.line(X, f"T5|CELL {R.ANAME[app]} {st} T{T} RK{RK} n{n}", P, Sl))
    R.tee("T5|SELECT per app and slips/day band: best by deflated ROI among cells positive in BOTH seasons (25/26 and 26/27), IS = to 12-12, in-sample grid selection (HO 9 days is the only unseen part)")
    for app in (1, 2, 3):
        for lb, lo_, hi_ in (("6-9", 5.5, 9.5), ("10-14", 9.5, 14.5), ("15-22", 14.5, 22.5), ("23-30", 22.5, 31)):
            c = [r for r in rows if r[0] == app and lo_ <= r[5]["spd"] < hi_ and r[6] and r[7] and r[6]["roi"] > 0 and r[7]["roi"] > 0 and r[5]["n"] >= 150]
            if not c: R.tee(f"T5|BEST {R.ANAME[app]} spd {lb}: none positive in both seasons"); continue
            r = max(c, key=lambda z: z[9]); a, b, cc, h = r[5], r[6], r[7], r[8]
            R.tee(f"T5|BEST {R.ANAME[app]} spd {lb}: {r[1]} T{r[2]} RK{r[3]} n{r[4]} | spd {a['spd']:.1f} ROI {a['roi']:+.1f} deflated(boot5) {r[9]:+.1f} 25/26 {b['roi']:+.1f} 26/27 {cc['roi']:+.1f} HO {'na' if h is None else '%+.1f'%h['roi']} losing {a['lose']:.0f}% run {a['run']} dd {a['dd']:.1f}u")
    R.tee(f"T5|DONE {time.time()-t0:.0f}s")

if __name__ == "__main__": main()
