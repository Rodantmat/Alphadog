#!/usr/bin/env python3
"""X2 NOPRICE13: what the missing same-line sportsbook price costs in picks. Exact live scoring (x2_final2.run_day) with the stored strict price and with it blank.
Research only, NBA. READ-ONLY: prints, writes nothing. Env: STEP (every n-th slate, default 1), PART=i/n (slates i mod n), MAXMIN (stop after minutes, default 300)."""
import os, subprocess, sys, time
subprocess.run([sys.executable, "-m", "pip", "install", "-q", "numpy==2.4.6", "pandas==3.1.2", "scipy==1.17.1", "lightgbm==4.5.0"], check=True)
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, psycopg
import x2_final2 as F2
T0 = time.time(); log = lambda *a: print(f"PG|[{time.time()-T0:5.0f}s]", *a, flush=True)


def pick(L, R, app):
    p = R.p_win.values.astype(float); be = R.be.values.astype(float); lt = L["lt"].astype(str).values
    ok = (L.app == app).values & np.isfinite(p) & np.isfinite(be) & (L.line.values.astype(float) > 0) & np.isin(lt, ["regular", "lower_payout", "higher_payout"])
    ok &= ((L.side == "U").values if app == "underdog" else (lt == "regular"))
    i = np.flatnonzero(ok); i = i[np.argsort(-(p / be)[i], kind="stable")]; _, f = np.unique(L.nk.values[i], return_index=True); return i[np.sort(f)][:20], p, be


def main():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET default_transaction_read_only = on"); c.execute("SET max_parallel_workers_per_gather = 0"); c.execute("SET statement_timeout='300s'")
    days = [str(r[0]) for r in c.execute("SELECT DISTINCT game_date FROM nba_research.x2_baseline_v2_rows WHERE layer='D' AND game_date<'2026-11-22' ORDER BY 1").fetchall()][::int(os.environ.get("STEP") or 1)]
    a, n = map(int, (os.environ.get("PART") or "0/1").split("/")); days = days[a::n]; log("slates", len(days), days[0], days[-1]); bad = 0
    for k, D in enumerate(days):
        if time.time() - T0 > 60 * float(os.environ.get("MAXMIN") or 300): log("time limit at", D); break
        try:
            L = F2.load_legs(c, D, D, True); y = F2.label(L); X = L.drop(columns=["won", "void", "st"])
            A, info = F2.run_day(c, D, X); B, _ = F2.run_day(c, D, X, np.full(len(X), np.nan))
            if A is None: continue
            s = c.execute("SELECT count(*) FROM nba_research.x2_final2_scores WHERE game_date=%s", (D,)).fetchone()[0]
            st = pd.DataFrame(c.execute("SELECT app,name_key nk,prop,line::float8,side,p_win::float8 FROM nba_research.x2_final2_v WHERE game_date=%s AND app='underdog'", (D,)).fetchall(), columns=["app", "nk", "prop", "line", "side", "ps"])
            z = L.assign(pa=A.p_win.values, line=L.line.astype(float))[["app", "nk", "prop", "line", "side", "pa"]].merge(st, on=["app", "nk", "prop", "line", "side"]); same = float((abs(z.pa - z.ps) < 1e-3).mean()) if len(z) else float("nan")
            for app in ("underdog", "prizepicks"):
                row = []
                for R in (A, B):
                    i, p, be = pick(L, R, app)
                    for t in (10, 20): j = i[:t]; j = j[np.isfinite(y[j])]; row += [len(j), round(float((y[j] - be[j]).sum()), 4), round(float(p[j].sum()), 3), int(y[j].sum())]
                ia, ib = pick(L, A, app)[0][:10], pick(L, B, app)[0][:10]
                print("ROW", D, app, *row, len(set(ia) & set(ib)), round(same, 3), info["params_month"], flush=True)
        except Exception as e:
            bad += 1; log("failed", D, type(e).__name__, str(e)[:160])
            if bad > 8: raise
        if k % 25 == 0: log(k, D, len(L), "legs")
    log("DONE", bad, "failed")


if __name__ == "__main__": main()
