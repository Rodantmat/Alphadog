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
    half = lambda L: [l for l in L if abs(l["line"] % 1) > 1e-9]
    rows = []        # name -> list of (d, value|None)
    names = {}

    def code(name, k, st, fn, **kw):
        names[name] = (k, st, fn, kw)

    if APP == "SL":
        code("S4 4F tl", 4, "flex", lambda d, U, P, tl: onto(d, tl)); code("S5 4M tl", 4, "max", lambda d, U, P, tl: onto(d, tl)); code("S6 5F tl", 5, "flex", lambda d, U, P, tl: onto(d, tl))
        code("S7 5M ppo", 5, "max", lambda d, U, P, tl: onto(d, P)); code("S9 2M tl noast", 2, "max", lambda d, U, P, tl: [l for l in onto(d, tl) if l["prop"] != "assists"])
        code("S10 3M ppo dp noast", 3, "max", lambda d, U, P, tl: [l for l in onto(d, P) if l["prop"] != "assists"], dp=True)
        code("S11 2M ppo reb", 2, "max", lambda d, U, P, tl: [l for l in onto(d, P) if l["prop"] == "rebounds"])
        code("S12 5M ppo dp", 5, "max", lambda d, U, P, tl: onto(d, P), dp=True)
        code("S13 6F avg", 6, "flex", lambda d, U, P, tl: onto(d, byrank(P, R["avg"])))
    else:
        code("F4 4M tl", 4, "max", lambda d, U, P, tl: onto(d, tl)); code("F5 5M tl", 5, "max", lambda d, U, P, tl: onto(d, tl))
        code("F7 5M ppo", 5, "max", lambda d, U, P, tl: onto(d, P)); code("F8 2M tl noast", 2, "max", lambda d, U, P, tl: [l for l in onto(d, tl) if l["prop"] != "assists"])
        code("F9 3M ppo dp noast", 3, "max", lambda d, U, P, tl: [l for l in onto(d, P) if l["prop"] != "assists"], dp=True)
        code("F10 2M ppo reb", 2, "max", lambda d, U, P, tl: [l for l in onto(d, P) if l["prop"] == "rebounds"])
        code("F11 5M ppo dp", 5, "max", lambda d, U, P, tl: onto(d, P), dp=True)
        code("F12 6M ppo m>=1.8", 6, "max", lambda d, U, P, tl: [l for l in onto(d, P) if l["m"] >= 1.8])
    res = {n: [] for n in names}; liveset = []
    spread_cut = 8.0
    for d in ds:
        U = byrank(dU[d], R["blend"]); P = byrank(half(dP[d]), R["blend"])
        tl = sorted(U[:2] + P[:5], key=R["blend"])
        built = []
        for n, (k, st, fn, kw) in names.items():
            s = pick(fn(d, U, P, tl), k, **kw)
            res[n].append((d, None if s is None else pay(s, st, PR) - 1.0))
            if s is not None:
                sps = [l["spread"] for l in s if l["spread"] is not None]
                if sps and sum(sps) / len(sps) > spread_cut:
                    continue
                ps = {l["pid"] for l in s}
                if any(len(ps & {x["pid"] for x in b}) >= 4 for b in built):
                    continue
                built.append(s); 
                built[-1] = s
        liveset.append((d, sum(pay(s, names[n][1], PR) - 1.0 for n, s in [(None, b) for b in built] if False)))
    # live-set with composition: recompute properly
    liveset = []
    for d in ds:
        U = byrank(dU[d], R["blend"]); P = byrank(half(dP[d]), R["blend"]); tl = sorted(U[:2] + P[:5], key=R["blend"])
        built = []; tot = 0.0
        for n, (k, st, fn, kw) in names.items():
            s = pick(fn(d, U, P, tl), k, **kw)
            if s is None:
                continue
            sps = [l["spread"] for l in s if l["spread"] is not None]
            if sps and sum(sps) / len(sps) > spread_cut:
                continue
            ps = {l["pid"] for l in s}
            if any(len(ps & {x["pid"] for x in b}) >= 4 for b in built):
                continue
            built.append(s); tot += pay(s, st, PR) - 1.0
        liveset.append((d, tot, len(built)))
    print(f"\n#### {APP} NAMED CODES, transfer onto the app's own board (stake 1; H1 = {min(H1)}..{max(H1)} {len(H1)}d, H2 = {min(H2)}..{max(H2)} {len(H2)}d)")
    print(f"{'code':<22} {'H1':>16} {'H2':>16} {'Nov8+':>16} | slips w/o2best  neg run   dd   units")
    for n, v in res.items():
        def f(S):
            x = [y for d, y in v if y is not None and d in S]
            return f"{100*np.mean(x):+5.0f}% ({len(x):2d}d)" if x else "-"
        xa = np.array([y for d, y in v if y is not None])
        if len(xa) < 3:
            print(f"{n:<22} {f(H1):>16} {f(H2):>16} {f(N8):>16} | {len(xa)}"); continue
        dd, neg, run = risk(xa)
        print(f"{n:<22} {f(H1):>16} {f(H2):>16} {f(N8):>16} | {len(xa):4d} {100*np.sort(xa)[:-2].mean():+5.0f}% {neg:4d} {run:3d} {dd:5.1f} {xa.sum():+7.1f}")
    for tag, S in (("H1", H1), ("H2", H2), ("Nov8+", N8), ("all", set(ds))):
        x = np.array([y for d, y, n in liveset if d in S]); n_ = sum(n for d, y, n in liveset if d in S)
        if len(x):
            dd, neg, run = risk(x)
            print(f"LIVE SET {tag}: {len(x)} slates, {n_} slips ({n_/len(x):.1f}/day), units {x.sum():+.1f}, ROI {100*x.sum()/max(1,n_):+.0f}%, losing days {neg}, longest run {run}, dd {dd:.1f}u")

    # ---------------- grid with placebo
    import random
    sources = {"tl": lambda U, P, tl: tl, "ppo_blend": lambda U, P, tl: P, "ppo_avg": lambda U, P, tl: byrank(P, R["avg"]), "ppo_model": lambda U, P, tl: byrank(P, R["ph"]),
               "ud_blend": lambda U, P, tl: U, "ud_model": lambda U, P, tl: byrank(U, R["ph"]),
               "ppo_pb": lambda U, P, tl: byrank(P, R["pb"]), "ppo_geo": lambda U, P, tl: byrank(P, R["geo"]), "ppo_est": lambda U, P, tl: byrank(P, R["est"]), "ppo_rf": lambda U, P, tl: byrank(P, R["rf"]),
               "ud_pb": lambda U, P, tl: byrank(U, R["pb"]), "ud_avg": lambda U, P, tl: byrank(U, R["avg"]), "ud_geo": lambda U, P, tl: byrank(U, R["geo"]), "rnd": None}
    pools = {"all": lambda l: True, "noast": lambda l: l["prop"] != "assists", "reb": lambda l: l["prop"] == "rebounds", "m18": lambda l: l["m"] >= 1.8, "lt10": lambda l: l["line"] < 10,
             "reb+ast": lambda l: l["prop"] in ("rebounds", "assists"), "reb+pts": lambda l: l["prop"] in ("rebounds", "points"), "pts": lambda l: l["prop"] == "points", "thr": lambda l: l["prop"] == "threes_made",
             "def": lambda l: l["prop"] in ("rebounds", "steals", "blocks"), "lt10na": lambda l: l["line"] < 10 and l["prop"] != "assists", "home": lambda l: bool(l.get("home")), "bench": lambda l: l.get("am") is not None and l["am"] < 22, "starter": lambda l: (l.get("am") or 0) >= 28}
    STR = [(n, "max") for n in range(2, 7)] + ([(n, "flex") for n in range(3, 7)] if APP == "SL" else [])
    cells = [(s, p, gc, dp, n, st) for s in sources for p in pools for gc in (1, 2) for dp in (False, True) for n, st in STR]
    G = np.full((len(cells), len(ds)), np.nan)
    for di, d in enumerate(ds):
        U = byrank(dU[d], R["blend"]); P = byrank(half(dP[d]), R["blend"]); tl = sorted(U[:2] + P[:5], key=R["blend"])
        rng = random.Random(di)
        for ci, (s, p, gc, dp, n, st) in enumerate(cells):
            if s == "rnd":
                L = list(onto(d, U + P)); rng.shuffle(L)
            else:
                L = onto(d, sources[s](U, P, tl))
            L = [l for l in L if pools[p](l)]
            sl = pick(L, n, gcap=gc, dp=dp)
            if sl is not None:
                G[ci, di] = pay(sl, st, PR) - 1.0
    i1 = np.array([d in H1 for d in ds]); i2 = np.array([d in H2 for d in ds]); i8 = np.array([d in N8 for d in ds])
    def mm(X):
        n = (~np.isnan(X)).sum(1)
        with np.errstate(invalid="ignore", divide="ignore"):
            return n, np.nansum(X, 1) / n
    n1, m1 = mm(G[:, i1]); n2, m2 = mm(G[:, i2]); n8, m8 = mm(G[:, i8])
    rnd = np.array([c[0] == "rnd" for c in cells]); ok = (n1 >= 10) & (n2 >= 10)
    both = ok & (m1 > 0) & (m2 > 0) & (m8 >= 0)
    print(f"\n#### {APP} GRID {len(cells)} cells: eligible {int((ok & ~rnd).sum())} real / {int((ok & rnd).sum())} random; positive in H1 and H2 and Nov8+ >= 0: real {int((both & ~rnd).sum())} ({100*(both&~rnd).sum()/max(1,(ok&~rnd).sum()):.1f}%) vs RANDOM {int((both & rnd).sum())} ({100*(both&rnd).sum()/max(1,(ok&rnd).sum()):.1f}%)")
    idx = np.where(ok & ~rnd)[0]
    if len(idx) > 10:
        rho = float(np.corrcoef(np.argsort(np.argsort(m1[idx])), np.argsort(np.argsort(m2[idx])))[0, 1])
        top = idx[np.argsort(-m1[idx])][:25]
        print(f"walk-forward H1->H2: rank corr {rho:+.2f}; top25 by H1: {int((m2[top] > 0).sum())}/25 positive in H2, median {100*np.median(m2[top]):+.0f}%, mean {100*np.mean(m2[top]):+.0f}%")
    def w5(i):
        x = G[i][~np.isnan(G[i])]
        return float(np.sort(x)[:-5].mean()) if len(x) > 10 else float('nan')
    hv = [i for i in np.where(both & ~rnd)[0] if w5(i) >= 0]
    hr = [i for i in np.where(both & rnd)[0] if w5(i) >= 0]
    print(f"HARVEST {APP}: robust real {int((both & ~rnd).sum())}; also positive without 5 best days real {len(hv)} of {int((ok & ~rnd).sum())} vs RANDOM {len(hr)} of {int((ok & rnd).sum())}")
    for i in sorted(hv, key=lambda i: -min(m1[i], m2[i]))[:40]:
        s_, p_, gc_, dp_, n_, st_ = cells[i]; xa = G[i][~np.isnan(G[i])]; dd_, neg_, run_ = risk(xa)
        print(f"  HV {s_}|{p_}|g{gc_}{'|dp' if dp_ else ''} {n_}{st_[0].upper()}  H1 {100*m1[i]:+.0f}% ({int(n1[i])}d) H2 {100*m2[i]:+.0f}% ({int(n2[i])}d) Nov8+ {100*m8[i]:+.0f}% w5 {100*w5(i):+.0f}% neg {neg_} run {run_} dd {dd_:.1f}u units {xa.sum():+.1f}")
    for i in np.where(both & ~rnd)[0][np.argsort(-np.minimum(m1, m2)[both & ~rnd])][:15]:
        s, p, gc, dp, n, st = cells[i]
        print(f"  {s}|{p}|g{gc}{'|dp' if dp else ''} {n}{st[0].upper()}  H1 {100*m1[i]:+.0f}% ({int(n1[i])}d) H2 {100*m2[i]:+.0f}% ({int(n2[i])}d) Nov8+ {100*m8[i]:+.0f}%")
    log("done")


if __name__ == "__main__":
    main()
