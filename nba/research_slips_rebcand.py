#!/usr/bin/env python3
"""
RESEARCH (READ-ONLY) - SLEEPER / FLIFF CROSS-APP TRANSFER REPLAY ON THE ONE-FORMULA STORE (2026-12-17; owner 12:10 Bogota).
Documented method (NBA_HONEST_REBUILD.md pass 24 / 27 / 29, honest_live_slip_engine 'onto'): the Underdog / PrizePicks blend lists are built on their
own boards; each qualified (player, prop) is then PLAYED on the target app at THAT APP'S Under line and multiplier, graded at that line.
Codes by name (live set): S4 4F tl, S5 4M tl, S6 5F tl, S7 5M ppo, S9 2M tl-noast, S10 3M ppo diff-prop noast, S11 2M ppo rebounds, S12 5M ppo diff-prop,
S13 6F avg;  F4 4M tl, F5 5M tl, F7 5M ppo, F8 2M tl-noast, F9 3M dp, F10 2M reb, F11 5M ppo dp, F12 6M ppo mult>=1.8.  tl = top 2 of the Underdog list + top 5
of the PrizePicks list by blend; ppo = the PrizePicks list; avg = PrizePicks by (blend + model) / 2.
Real boards exist only since 2026-10-20 (49 slates): judged first half (10-20..11-13) vs second half (11-14..12-16) and Nov 8+.
Grid: source order {tl, ppo blend, ppo avg, ppo model, ud blend, ud model} x pool {all, noast, rebounds, dp, mult>=1.8, lt10} x size 2-6 x {max, flex(SL)} x gcap {1,2},
with random-order placebo.  Env: DATABASE_URL, APP (SL|FL).
"""
import os, sys, math, time, importlib.util
from collections import defaultdict
import numpy as np
import psycopg
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
T0 = time.time()
APP = (os.environ.get("APP") or "SL").upper()
BK = {"SL": "sleeper", "FL": "fliff"}[APP]


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def mod(app):
    os.environ["APP"] = app
    spec = importlib.util.spec_from_file_location(f"E_{app}", os.path.join(os.path.dirname(os.path.abspath(__file__)), "research_slips_elected.py"))
    m = importlib.util.module_from_spec(spec); spec.loader.exec_module(m); return m


if APP == "SL":
    import sleeper_live_slip_engine as SLE
SINGLE = ("points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers")


def pay(slip, st, PR):
    live = [l for l in slip if l["hit"] is not None]
    if len(live) < 2:
        return 1.0
    if APP == "SL":
        return float(SLE.payout([{"hit": l["hit"], "factor": l["m"], "team": l["team"]} for l in live], st, PR))
    if not all(l["hit"] for l in live):
        return 0.0
    return float(int(math.prod(l["m"] for l in live) * 100 + 1e-6) / 100.0)


def pick(rows, k, gcap=1, dp=False):
    out, pl, gm, pr = [], set(), defaultdict(int), set()
    for l in rows:
        if l["pid"] in pl or gm[l["gid"]] >= gcap or (dp and l["prop"] in pr):
            continue
        out.append(l); pl.add(l["pid"]); gm[l["gid"]] += 1; pr.add(l["prop"])
        if len(out) == k:
            return out
    return None


def risk(x):
    x = np.array(x, float)
    if not len(x):
        return 0.0, 0, 0
    c = np.concatenate([[0], np.cumsum(x)]); dd = float(np.max(np.maximum.accumulate(c) - c)); run = best = 0
    for v in x:
        run = run + 1 if v < 0 else 0; best = max(best, run)
    return dd, int((x < 0).sum()), best


def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    PR = SLE.pricing(conn) if APP == "SL" else None
    EU, EP = mod("UD"), mod("PP")
    log("loading UD / PP lists"); dU = EU.load(conn); dP = EP.load(conn)
    tgt = defaultdict(dict)
    for d, pid, prop, ln, m, won in conn.execute("""
        SELECT r.game_date, r.player_id::text, r.prop, r.line::float8, r.mult::float8, t.won
        FROM nba_score.board_roi r LEFT JOIN nba_score.cal_truth t ON t.game_date=r.game_date AND t.player_id=r.player_id AND t.prop=r.prop AND t.line=r.line AND t.side=r.side
        WHERE r.app=%s AND r.side='Under' AND r.line_type='regular' AND r.prop = ANY(%s) AND r.mult IS NOT NULL""", (BK, list(SINGLE))).fetchall():
        tgt[d][(pid, prop)] = (ln, m, None if won is None else int(won))
    ds = sorted(d for d in tgt if d in dU and d in dP and len(tgt[d]) > 20)
    log(f"{APP}: {len(ds)} slates")
    H1 = set(ds[: len(ds) // 2]); H2 = set(ds[len(ds) // 2:])
    N8 = {d for d in ds if d.isoformat() >= "2026-11-08"}

    def byrank(L, key):
        seen, o = set(), []
        for l in sorted(L, key=key):
            if (l["pid"], l["prop"]) not in seen:
                seen.add((l["pid"], l["prop"])); o.append(l)
        return o

    def onto(d, L):
        out = []
        for l in L:
            t = tgt[d].get((l["pid"], l["prop"]))
            if t is None:
                continue
            ln, m, h = t
            out.append(dict(l, line=ln, m=m, hit=h))
        return out

    R = EP.RANKS
    import random
    half = lambda L: [l for l in L if abs(l["line"] % 1) > 1e-9]
    POOLS = {"reb": lambda l: l["prop"] == "rebounds", "reb+pts": lambda l: l["prop"] in ("rebounds", "points"), "reb+ast": lambda l: l["prop"] in ("rebounds", "assists"),
             "pts": lambda l: l["prop"] == "points", "ast": lambda l: l["prop"] == "assists", "thr": lambda l: l["prop"] == "threes_made", "all": lambda l: True}
    RK = {"blend": R["blend"], "avg": R["avg"], "model": R["ph"], "pb": R["pb"]}
    STR = [(n, "max") for n in range(3, 8)] + ([(n, "flex") for n in range(3, 8)] if APP == "SL" else [])
    SRC = {"ppo": lambda d: half(dP[d]), "udo": lambda d: dU[d], "both": lambda d: half(dP[d]) + dU[d]}
    cells = [(s, p, rk, gc, n, st) for s in SRC for p in POOLS for rk in RK for gc in (1, 2) for n, st in STR]
    G = np.full((len(cells), len(ds)), np.nan)
    for di, d in enumerate(ds):
        for ci, (s, p, rk, gc, n, st) in enumerate(cells):
            L = [l for l in onto(d, byrank(SRC[s](d), RK[rk])) if POOLS[p](l)]
            sl = pick(L, n, gcap=gc)
            if sl is not None:
                G[ci, di] = pay(sl, st, PR) - 1.0
    # placebo: same pool/source/gcap/size, random order, 40 seeds
    PL = {}
    for s in ("ppo",):
        for p in ("reb", "reb+pts", "pts", "all"):
            for n, st in STR:
                for gc in (1, 2):
                    M = np.full((40, len(ds)), np.nan)
                    for sd in range(40):
                        rg = random.Random(sd)
                        for di, d in enumerate(ds):
                            L = [l for l in onto(d, SRC[s](d)) if POOLS[p](l)]
                            rg.shuffle(L); sl = pick(L, n, gcap=gc)
                            if sl is not None:
                                M[sd, di] = pay(sl, st, PR) - 1.0
                    PL[(s, p, gc, n, st)] = M
    i1 = np.array([d in H1 for d in ds]); i2 = np.array([d in H2 for d in ds]); i8 = np.array([d in N8 for d in ds])
    def mm(X):
        n = (~np.isnan(X)).sum(-1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return n, np.nansum(X, -1) / n
    print(f"\n#### {APP} REB CANDIDATE: {len(ds)} slates, H1 {len(H1)}d, H2 {len(H2)}d, Nov8+ {len(N8)}d")
    print("source|pool|rank|gcap size : H1 / H2 / Nov8+ | placebo(40 random orders) H1 mean [p90] H2 mean [p90] | w/o5 best days | neg days run dd units")
    for ci, (s, p, rk, gc, n, st) in enumerate(cells):
        if s != "ppo" or rk != "blend" or p not in ("reb", "reb+pts", "reb+ast", "pts", "all"):
            continue
        x = G[ci]; n1, a1 = mm(x[i1]); n2, a2 = mm(x[i2]); n8, a8 = mm(x[i8])
        if n1 < 8 or n2 < 8:
            continue
        pl = PL.get((s, p, gc, n, st)); ptxt = ""
        if pl is not None:
            _, q1 = mm(pl[:, i1]); _, q2 = mm(pl[:, i2])
            ptxt = f"{100*np.nanmean(q1):+4.0f}% [{100*np.nanpercentile(q1,90):+4.0f}] {100*np.nanmean(q2):+4.0f}% [{100*np.nanpercentile(q2,90):+4.0f}]"
        xa = x[~np.isnan(x)]; dd, neg, run = risk(xa)
        print(f"{s}|{p}|{rk}|g{gc} {n}{st[0].upper()}: {100*a1:+4.0f}% ({int(n1)}d) {100*a2:+4.0f}% ({int(n2)}d) {100*a8:+4.0f}% | {ptxt} | {100*np.sort(xa)[:-5].mean():+4.0f}% | {neg} {run} {dd:.1f} {xa.sum():+.1f}")
    # ranker comparison inside the reb pool, 6M/6F ppo g1
    print("\nRANK COMPARISON inside reb pool (ppo, g1):")
    for ci, (s, p, rk, gc, n, st) in enumerate(cells):
        if s == "ppo" and p == "reb" and gc == 1 and n in (5, 6) :
            x = G[ci]; n1, a1 = mm(x[i1]); n2, a2 = mm(x[i2]); n8, a8 = mm(x[i8])
            print(f"  {rk:6s} {n}{st[0].upper()}: H1 {100*a1:+4.0f}% ({int(n1)}d) H2 {100*a2:+4.0f}% ({int(n2)}d) Nov8+ {100*a8:+4.0f}%")
    # per-day list for the headline cell
    for ci, (s, p, rk, gc, n, st) in enumerate(cells):
        if (s, p, rk, gc, n, st) == ("ppo", "reb", "blend", 1, 6, "max"):
            print("\nDAYS ppo|reb|blend|g1 6M:", " ".join(f"{d.strftime('%m-%d')}:{G[ci, di]:+.1f}" for di, d in enumerate(ds) if not np.isnan(G[ci, di])))
    log("done")


if __name__ == "__main__":
    main()
