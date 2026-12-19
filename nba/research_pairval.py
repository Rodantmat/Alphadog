#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - PAIR VALIDATION for Phase 4 composition leads (owner directive 2026-12-17).
For each PAIRS entry "rank:Side.prop+Side.prop" (best leg per bucket per day by rank, distinct team+player, UD/PP 2-pick Power):
 prints day count, per-leg hit, both-hit, ROI under 4 pricings (real mods, flat 3.5, flat 3.4, flat 3.0), best-5/10-days-removed, leave-one-player-out (worst, median),
 monthly ROI, season-block ROI, drawdown, losing run, and a matched random-pair placebo (same days, same two buckets, random distinct-team legs from the same buckets, PLN reps).
ANCHOR mode: ANCHOR="rank:Under.rebounds" prints the table of that anchor x every other bucket (cluster evidence).
Env: APPS, LT, PAIRS, ANCHOR, PLN.
"""
import os, itertools, datetime as dt
import numpy as np, psycopg
APP = (os.environ.get("APPS") or "underdog").split(",")[0]; LT = os.environ.get("LT") or "regular"
W = [1.0, 0.25, 0.25, 0.1]
PROPS = ["points", "rebounds", "assists", "threes_made", "pra", "pts_reb", "pts_ast", "reb_ast", "stocks", "steals", "blocks", "turnovers"]
def D(s): return dt.date.fromisoformat(s)
def blk(d):
    if d >= D("2026-07-01"): return 0 if d >= D("2026-11-07") else 1
    return 2 if d >= D("2025-07-01") else 3
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows = conn.execute("""SELECT game_date, side, prop, hit_prob, hit_rate_est, score_roi, roi, mult, won, replace(player_id,'nba_','')
        FROM nba_research.legs_graded WHERE app=%s AND (line_type=%s OR (%s::boolean AND line_type='lower_payout' AND game_date < DATE '2025-07-01' AND mult >= 1.75)) AND prop = ANY(%s)""", (APP, LT, os.environ.get("EQUIV") == "1", PROPS)).fetchall()
    dates = [r[0] for r in rows]; udates = sorted(set(dates)); dix = {d: i for i, d in enumerate(udates)}
    di = np.array([dix[d] for d in dates]); bl = np.array([blk(d) for d in dates])
    side = np.array([r[1] for r in rows]); prop = np.array([r[2] for r in rows])
    f = lambda i: np.array([np.nan if r[i] is None else float(r[i]) for r in rows])
    RK = {"hit_prob": f(3), "hit_rate_est": f(4), "score_roi": f(5), "roi": f(6)}
    mult = f(7); won = np.array([float(r[8]) for r in rows]); pids = [str(r[9]) for r in rows]
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log order by 1,2"):
        tmm[(p_, g_)] = t_
    TEAM = [tmm.get((p_, d_)) for p_, d_ in zip(pids, dates)]
    MM = mult / 1.7857; ud = APP == "underdog"; BASE = 3.5 if ud else 3.0
    grp = {}
    for i in range(len(rows)): grp.setdefault((di[i], side[i], prop[i]), []).append(i)
    def bestlegs(r, b):
        out = {}
        for (d, s, p), ix in grp.items():
            if s != b[0] or p != b[1]: continue
            c = [i for i in ix if not np.isnan(RK[r][i])]
            if c: out[d] = sorted(c, key=lambda i: -RK[r][i])
        return out
    def pick2(a, b):
        if TEAM[a] is None or TEAM[b] is None or TEAM[a] == TEAM[b] or pids[a] == pids[b]: return False
        return True
    def run(r, b1, b2, detail):
        L1 = bestlegs(r, b1); L2 = bestlegs(r, b2); P = {}
        for d in sorted(set(L1) & set(L2)):
            if pick2(L1[d][0], L2[d][0]): P[d] = (L1[d][0], L2[d][0])
        return P, L1, L2
    def pnl(P, price):
        out = {}
        for d, (a, b) in P.items():
            h = won[a] * won[b]
            m = (BASE * MM[a] * MM[b] if price == "real" and ud else (BASE if price == "real" else price))
            out[d] = h * m - 1.0
        return out
    def stats(x, ks):
        x = np.array(x); bb = np.array([bl[di == 0][0] if False else 0 for _ in x])
    def summarize(tag, P):
        ks = sorted(P); res = {}
        for price in ("real", 3.5, 3.4, 3.0):
            pn = pnl(P, price); x = np.array([pn[d] for d in ks]); res[price] = x
        x = res["real"]; bb = np.array([bl[P[d][0]] for d in ks])
        num = sum(W[k] * x[bb == k].sum() for k in range(4)); den = sum(W[k] * (bb == k).sum() for k in range(4))
        h1 = np.mean([won[P[d][0]] for d in ks]); h2 = np.mean([won[P[d][1]] for d in ks]); hb = np.mean([won[P[d][0]] * won[P[d][1]] for d in ks])
        s = np.sort(x)[::-1]; cs = np.cumsum(x); dd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
        for v in x:
            run = run + 1 if v < 0 else 0; bst = max(bst, run)
        pl = {}
        for i, d in enumerate(ks):
            for leg in P[d]: pl.setdefault(pids[leg], []).append(i)
        lo = []
        for pid, ii in pl.items():
            m = np.ones(len(ks), bool); m[ii] = False
            if m.sum() > 30: lo.append(x[m].mean())
        mo = {}
        for i, d in enumerate(ks): mo.setdefault(udates[d].strftime("%y-%m"), []).append(x[i])
        t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x))) if len(x) > 2 and x.std() > 0 else 0
        print(f"PV|{tag}|days={len(x)}|leg1_hit={100*h1:.1f}%|leg2_hit={100*h2:.1f}%|both={100*hb:.1f}%|mmavg={np.mean([MM[P[d][0]]*MM[P[d][1]] for d in ks]):.3f}|ROI_real={100*x.mean():+.1f}%|W={100*num/max(den,1e-9):+.1f}%|t={t:.2f}|flat3.5={100*res[3.5].mean():+.1f}%|flat3.4={100*res[3.4].mean():+.1f}%|flat3.0={100*res[3.0].mean():+.1f}%|no_best5={100*s[5:].mean():+.1f}%|no_best10={100*s[10:].mean():+.1f}%|LOO_min={100*min(lo):+.1f}%|LOO_med={100*np.median(lo):+.1f}%|DD={dd:.1f}u|run={bst}d|blocks=" + "/".join(f"{nm}{100*x[bb==k].mean():+.0f}%({int((bb==k).sum())}d)" for k, nm in enumerate(["post", "pre", "last", "old"]) if (bb == k).sum()), flush=True)
        print(f"PVM|{tag}|" + " ".join(f"{k}:{100*np.mean(v):+.0f}%/{len(v)}" for k, v in sorted(mo.items())), flush=True)
        return x
    def placebo(r, b1, b2, P, n):
        rng = np.random.default_rng(3); ks = sorted(P); out = []
        L1 = {d: [i for i in grp.get((d, b1[0], b1[1]), [])] for d in ks}; L2 = {d: [i for i in grp.get((d, b2[0], b2[1]), [])] for d in ks}
        for _ in range(n):
            tot = 0.0; cnt = 0
            for d in ks:
                a = L1[d]; b = L2[d]
                if not a or not b: continue
                for __ in range(5):
                    i = a[rng.integers(len(a))]; j = b[rng.integers(len(b))]
                    if pick2(i, j):
                        h = won[i] * won[j]; tot += h * (BASE * MM[i] * MM[j] if ud else BASE) - 1.0; cnt += 1; break
            if cnt: out.append(100 * tot / cnt)
        return out
    for spec in [s for s in (os.environ.get("PAIRS") or "").split(",") if s]:
        r, pr = spec.split(":"); a, b = pr.split("+"); b1 = tuple(a.split(".", 1)); b2 = tuple(b.split(".", 1))
        P, L1, L2 = run(r, b1, b2, True)
        if len(P) < 20: print(f"PV|{spec}|days={len(P)}"); continue
        summarize(spec, P)
        pls = placebo(r, b1, b2, P, int(os.environ.get("PLN") or 40))
        print(f"PVP|{spec}|placebo(random legs from same buckets, real mods) mean={np.mean(pls):+.1f}% sd={np.std(pls):.1f} max={max(pls):+.1f}%", flush=True)
    if os.environ.get("ANCHOR"):
        r, a = os.environ["ANCHOR"].split(":"); b1 = tuple(a.split(".", 1))
        for s in ("Under", "Over"):
            for p in PROPS:
                b2 = (s, p)
                if b2 == b1: continue
                P, _, _ = run(r, b1, b2, False)
                if len(P) < 60: continue
                x = np.array([pnl(P, "real")[d] for d in sorted(P)]); t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
                print(f"PVA|{r}|{a}+{s}.{p}|days={len(x)}|both={100*np.mean([won[P[d][0]]*won[P[d][1]] for d in P]):.1f}%|ROI={100*x.mean():+.1f}%|t={t:.2f}", flush=True)
if __name__ == "__main__": main()
