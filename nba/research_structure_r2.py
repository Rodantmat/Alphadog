#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 2 (front: slip strategy and structure), 2026-12-22.
Leak audit + strict walk-forward + overlap-aware portfolios + causal day skipping / stake tiers + void (non-oracle) correction.
Pool method of research_structure_sweep.py. Modes:
  IS   = qualification on whole 25/26 AND 26/27 (owner rule, in-sample), all days
  ISw  = same IS pool, evaluated only on days >= 2026-01-01 (same window as WF)
  WFA  = strict monthly walk-forward: qualification on all days BEFORE the month starts, n>=NMIN, v>=T (both seasons pooled), days >= 2026-01-01
  WFB  = WFA + once the 26/27 prior n>=15, v>=T also required in 26/27 (owner two-season rule, walk-forward)
  OOS  = qualification on 25/26 only, evaluated on 26/27 days only
Sorts: hre, rf (roi_floor stored), sr (score_roi stored), ev (hre x MM; pre-day), v (in-bucket value: IS = full-sample = LEAKY; WF = prior days only)
Void model: each leg voids independently p=VOID (default 3.5%), slip shrinks to (n-1) structure, refund if <2 legs; NP Monte Carlo paths; reported as 'v35' rows (mean over paths).
Ladder entry = [size, kind, n_slips, T, RK]; all entries of a config share one player cap (2) and <=1 shared player between any two slips of the day (overlap-aware portfolio).
Env: PART=1|2|3|all, RUN=label, PROCS=4, NP=30, VOID=0.035, LIMIT=n."""
import os, sys, json, datetime as dt, collections, time
import numpy as np, psycopg
from multiprocessing import Pool
D = dt.date.fromisoformat
SPLIT = D("2026-07-01"); WF0 = D("2026-01-01")
RUN = os.environ.get("RUN", "r2"); PART = os.environ.get("PART", "all"); PROCS = int(os.environ.get("PROCS", "4")); NP = int(os.environ.get("NP", "30"))
VOID = float(os.environ.get("VOID", "0.035")); LIMIT = int(os.environ.get("LIMIT", "0"))
N1, N2, CAP, SHARE, RKMAX = 60, 15, 2, 1, 7
SRC = {"UD": ("underdog", None, "UD"), "PP": ("prizepicks", ["regular"], "PP")}
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
DATA = {}; CACHE = {}; SNAP = {}


def pay(price, n, kind, legs):
    h = sum(l["won"] for l in legs)
    if price == "PP": return PPF[n].get(int(h), 0.0) if kind == "F" else (PPP[n] if h == n else 0.0)
    mmall = float(np.prod([l["mm"] for l in legs])); mmw = float(np.prod([l["mm"] for l in legs if l["won"]]))
    if kind == "P": return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)


def pay_void(price, size, kind, legs, alive):
    sub = [l for l, a in zip(legs, alive) if a]; n2 = len(sub)
    if n2 < 2: return 1.0
    if n2 == size: return pay(price, size, kind, sub)
    k2 = "P" if (kind == "F" and n2 == 2) else kind
    return pay(price, n2, k2, sub)


def load_app(conn, app, tmm):
    src, lts, price = SRC[app]
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), roi_floor, score_roi from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (src,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, rf, sr in rows:
        if lts and lt not in lts: continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if src == "underdog" else 1.0), pid, float(rf) if rf is not None else float(h), float(sr) if sr is not None else float(h)))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid, rf, sr) in enumerate(L[:RKMAX]):
            t = tmm.get((pid, d))
            if t is None: continue
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=t, blk=2 if d >= SPLIT else 1, ev=h * mm, rf=rf, sr=sr))
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for r in range(l["rk"], RKMAX + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    # monthly snapshots (cumulative prior-only aggregates) for walk-forward
    legs.sort(key=lambda l: l["d"])
    snaps = {}; cur = collections.defaultdict(lambda: [0, 0.0]); i = 0
    months = sorted(set((l["d"].year, l["d"].month) for l in legs if l["d"] >= WF0))
    for (y, m) in months:
        start = dt.date(y, m, 1)
        while i < len(legs) and legs[i]["d"] < start:
            l = legs[i]
            for r in range(l["rk"], RKMAX + 1):
                a = cur[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
            i += 1
        snaps[(y, m)] = {k: list(v) for k, v in cur.items()}
    byday = collections.defaultdict(list)
    for l in legs: byday[l["d"]].append(l)
    return dict(legs=legs, agg=agg, price=price, snaps=snaps, byday=byday)


def qual_is(A, T, RK, mode):
    qb = {}; agg = A["agg"]
    for (b, r, k), a in agg.items():
        if k != 1 or r > RK: continue
        a2 = agg.get((b, r, 2))
        if a[0] < N1 or a[1] / a[0] < T: continue
        if mode == "IS" and not (a2 and a2[0] >= N2 and a2[1] / a2[0] >= T): continue
        qb[b] = max(qb.get(b, 0), r)
    return qb


def qual_wf(agg, T, RK, nmin, rule):
    qb = {}; keys = set((b, r) for (b, r, k) in agg if r <= RK)
    for (b, r) in keys:
        a1 = agg.get((b, r, 1), (0, 0.0)); a2 = agg.get((b, r, 2), (0, 0.0)); n = a1[0] + a2[0]
        if n < nmin: continue
        if (a1[1] + a2[1]) / n < T: continue
        if rule == "B" and a2[0] >= N2 and a2[1] / a2[0] < T: continue
        qb[b] = max(qb.get(b, 0), r)
    return qb


def vcomb(agg, b, r, mode):
    a1 = agg.get((b, r, 1), (0, 0.0)); a2 = agg.get((b, r, 2), (0, 0.0))
    if mode == "OOS": return a1[1] / a1[0]
    n = a1[0] + a2[0]
    return (a1[1] + a2[1]) / n if n else 0.0


def pool(app, T, RK, mode, nmin):
    key = (app, T, RK, mode if mode != "ISw" else "IS", nmin)
    if key in CACHE: return CACHE[key]
    A = DATA[app]; day = collections.defaultdict(list)
    if mode in ("IS", "ISw", "OOS"):
        m = "IS" if mode == "ISw" else mode; qb = qual_is(A, T, RK, m)
        for l in A["legs"]:
            if m == "OOS" and l["blk"] != 2: continue
            b = l["b"]
            if b not in qb or l["rk"] > qb[b]: continue
            x = dict(l); x["v"] = vcomb(A["agg"], b, l["rk"], m); day[l["d"]].append(x)
    else:
        rule = mode[-1]; qcache = {}
        for d, L in A["byday"].items():
            if d < WF0: continue
            mk = (d.year, d.month)
            if mk not in qcache: qcache[mk] = qual_wf(A["snaps"][mk], T, RK, nmin, rule)
            qb = qcache[mk]
            for l in L:
                b = l["b"]
                if b not in qb or l["rk"] > qb[b]: continue
                x = dict(l); x["v"] = vcomb(A["snaps"][mk], b, l["rk"], "WF"); day[d].append(x)
    CACHE[key] = day
    return day


def build_day(pools, ladder, sort):
    slips = []; sets = []; pc = {}
    for (size, kind, n, T, RK), C in zip(ladder, pools):
        C = sorted(C, key=lambda x: -x[sort])
        for _ in range(int(n)):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                pid = c["pid"]
                if c["team"] in ts or pid in ps or pc.get(pid, 0) >= CAP: continue
                bad = False
                for u in sets:
                    if len(ps & u) + (1 if pid in u else 0) > SHARE: bad = True; break
                if bad: continue
                cur.append(c); ts.add(c["team"]); ps.add(pid)
            if len(cur) < size: break
            slips.append((cur, size, kind)); sets.append(ps)
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def metrics(x, sk, is27):
    out = []
    for j in range(x.shape[1]):
        col = x[:, j]; cs = np.cumsum(col)
        mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
        for v in col:
            run = run + 1 if v < 0 else 0; bst = max(bst, run)
        best = -1e18; dry = cur = 0; mx = 0
        for v in cs:
            if v > best: best = v; cur = 0
            else: cur += 1; mx = max(mx, cur)
        m1 = ~is27
        out.append([100 * col.sum() / sk.sum(), (100 * col[m1].sum() / sk[m1].sum()) if m1.any() and sk[m1].sum() else np.nan,
                    (100 * col[is27].sum() / sk[is27].sum()) if is27.any() and sk[is27].sum() else np.nan, 100 * float((col < 0).mean()), bst, mdd, mx, float(col.sum()), float(col.min())])
    return np.array(out)


def evaluate(cfg, mode):
    app = cfg["app"]; price = DATA[app]["price"]; ladder = cfg["ladder"]; sort = cfg["sort"]; nmin = cfg.get("nmin", 60)
    if mode == "OOS": dmin = SPLIT
    elif mode == "IS": dmin = D("2025-07-01")
    else: dmin = WF0
    pools = [pool(app, T, RK, mode, nmin) for (_, _, _, T, RK) in ladder]
    days = sorted(d for d in set().union(*[set(p) for p in pools]) if d >= dmin)
    if len(days) < 5: return None
    skip = cfg.get("skip", "none"); skm = cfg.get("skm", "hre"); dstk = cfg.get("dstk", "none"); sstk = cfg.get("sstk", "none")
    hist = []; slist = []; rec = []
    for d in days:
        P = [p.get(d, []) for p in pools]
        seen = {}
        for C in P:
            for c in C: seen[(c["pid"], c["b"])] = c[skm]
        s = float(np.mean(sorted(seen.values(), reverse=True)[:6])) if seen else 0.0
        dmult = 1.0; skipped = False
        if skip != "none" or dstk != "none":
            if len(hist) >= 20:
                lo = np.quantile(hist, {"none": 1 / 3, "lo33": 1 / 3, "lo20": .2, "lo50": .5}.get(skip, 1 / 3)); hi = np.quantile(hist, 2 / 3)
                if skip != "none" and s < lo: skipped = True
                if dstk == "tier": dmult = .5 if s < np.quantile(hist, 1 / 3) else (1.5 if s >= hi else 1.0)
        if s > 0: hist.append(s)
        if skipped: continue
        for cur, size, kind in build_day(P, ladder, sort):
            av = float(np.mean([c["ev"] for c in cur])); sm = dmult
            if sstk == "tier" and len(slist) >= 30: sm *= .5 if av < np.quantile(slist, 1 / 3) else (1.5 if av >= np.quantile(slist, 2 / 3) else 1.0)
            slist.append(av); rec.append((d, size, kind, cur, sm))
    if len(rec) < 20: return None
    rng = np.random.default_rng(12345); m = len(rec)
    prof = np.zeros((m, 1 + NP)); st = np.array([r[4] for r in rec])
    for i, (d, size, kind, cur, sm) in enumerate(rec):
        prof[i, 0] = pay(price, size, kind, cur) - 1.0
        if NP:
            al = rng.random((NP, size)) >= VOID
            for j in range(NP): prof[i, 1 + j] = pay_void(price, size, kind, cur, al[j]) - 1.0
    st = st / st.mean(); ds = sorted(set(r[0] for r in rec)); idx = {d: k for k, d in enumerate(ds)}
    X = np.zeros((len(ds), 1 + NP)); SK = np.zeros(len(ds)); CN = np.zeros(len(ds))
    for i, r in enumerate(rec): k = idx[r[0]]; X[k] += prof[i] * st[i]; SK[k] += st[i]; CN[k] += 1
    is27 = np.array([d >= SPLIT for d in ds]); M = metrics(X, SK, is27)
    res = [("v0", float(CN.mean()), len(ds), M[0])]
    if NP: res.append(("v35", float(CN.mean()), len(ds), np.nanmean(M[1:], axis=0)))
    return res


def task(cfg):
    out = []
    for mode in cfg.get("modes", ["IS", "ISw", "WFA", "WFB", "OOS"]):
        try: r = evaluate(cfg, mode)
        except Exception as e: r = None; print("ERR", cfg, mode, repr(e), flush=True)
        if r:
            for tag, spd, nd, M in r: out.append((mode, tag, spd, nd, M, cfg))
    if len(CACHE) > 60: CACHE.clear()
    return out


def run_group(g):
    out = []
    for c in g: out += task(c)
    return out


def lad(*e): return [list(x) for x in e]


def configs():
    c = []
    UD = {"UD2x3": lad((2, "P", 3, .54, 5)), "UD4x3": lad((4, "F", 3, .54, 3)), "UD4x6base": lad((4, "F", 6, .535, 4)), "UD2x3base": lad((2, "P", 3, .535, 4)),
          "UD2+4 (2P first)": lad((2, "P", 3, .54, 5), (4, "F", 3, .54, 3)), "UD4+2 (4F first)": lad((4, "F", 3, .54, 3), (2, "P", 3, .54, 5)),
          "UD2x3+4x6 ADD72": lad((2, "P", 3, .54, 5), (4, "F", 6, .535, 4)), "UD2x2+4x2": lad((2, "P", 2, .54, 5), (4, "F", 2, .54, 3))}
    PPS = {"PP5x4": lad((5, "F", 4, .53, 3)), "PP5x6base": lad((5, "F", 6, .54, 5)), "PP3Px3": lad((3, "P", 3, .53, 3)),
           "PP3P+5F": lad((3, "P", 3, .53, 3), (5, "F", 3, .53, 3)), "PP5F+3P (5F first)": lad((5, "F", 3, .53, 3), (3, "P", 3, .53, 3)),
           "PP3Px3+5Fx4": lad((3, "P", 3, .53, 3), (5, "F", 4, .53, 3)), "PP5x3": lad((5, "F", 3, .53, 3))}
    for app, S, sorts in (("UD", UD, ["hre", "rf", "sr", "ev", "v"]), ("PP", PPS, ["hre", "rf", "sr", "v"])):
        for nm, ld in S.items():
            for so in sorts:
                c.append(dict(app=app, name=nm, ladder=ld, sort=so, tag="p12"))
    # nmin sensitivity for the main leads, WF only
    for app, nm, ld, so in (("UD", "UD2x3", UD["UD2x3"], "ev"), ("UD", "UD4x3", UD["UD4x3"], "ev"), ("PP", "PP5x4", PPS["PP5x4"], "hre"), ("PP", "PP3P+5F", PPS["PP3P+5F"], "hre")):
        for nm_ in (30, 120, 200): c.append(dict(app=app, name=nm, ladder=ld, sort=so, nmin=nm_, tag="nmin", modes=["WFA", "WFB"]))
    # part 3: day skipping and stake tiers (causal expanding quantiles)
    for app, nm, ld, so in (("UD", "UD2x3", UD["UD2x3"], "ev"), ("UD", "UD4x3", UD["UD4x3"], "ev"), ("UD", "UD2+4 (2P first)", UD["UD2+4 (2P first)"], "ev"),
                            ("PP", "PP5x4", PPS["PP5x4"], "hre"), ("PP", "PP3P+5F", PPS["PP3P+5F"], "hre"), ("PP", "PP5x6base", PPS["PP5x6base"], "hre")):
        for skip, skm, dstk, sstk in (("lo33", "hre", "none", "none"), ("lo20", "hre", "none", "none"), ("lo50", "hre", "none", "none"), ("lo33", "v", "none", "none"), ("none", "hre", "tier", "none"),
                                       ("none", "hre", "none", "tier"), ("none", "hre", "tier", "tier"), ("lo20", "hre", "none", "tier"), ("lo33", "hre", "none", "tier")):
            c.append(dict(app=app, name=nm, ladder=ld, sort=so, skip=skip, skm=skm, dstk=dstk, sstk=sstk, tag="p3", modes=["ISw", "WFA", "WFB"]))
    return c


def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0"); tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    cfgs = configs()
    if PART != "all": cfgs = [c for c in cfgs if (PART == "12" and c["tag"] in ("p12", "nmin")) or (PART == "3" and c["tag"] == "p3")]
    if LIMIT: cfgs = cfgs[:LIMIT]
    for app in sorted(set(c["app"] for c in cfgs)): DATA[app] = load_app(conn, app, tmm); print(f"LOAD|{app}|legs={len(DATA[app]['legs'])}|{time.time()-t0:.0f}s", flush=True)
    # group by (app, T/RK set) so pool caches are reused inside a worker
    groups = collections.defaultdict(list)
    for c in cfgs: groups[(c["app"], c["name"])].append(c)
    glist = list(groups.values()); print(f"GROUPS|{len(glist)}|cfgs={len(cfgs)}", flush=True)
    conn.execute("""create table if not exists nba_research.x_structure_r2(run text, tag text, app text, name text, sort text, mode text, void text, opts text, nmin int, spd double precision, days int,
        roi double precision, r2526 double precision, r2627 double precision, lose double precision, lrun double precision, dd double precision, dry double precision, units double precision, worst double precision)""")
    conn.commit(); nrow = 0

    with Pool(PROCS) as pl:
        for i, res in enumerate(pl.imap_unordered(run_group, glist)):
            rows = []
            for mode, tag, spd, nd, M, cfg in res:
                opts = "|".join(str(cfg.get(k, "")) for k in ("skip", "skm", "dstk", "sstk"))
                rows.append((RUN, cfg["tag"], cfg["app"], cfg["name"], cfg["sort"], mode, tag, opts, cfg.get("nmin", 60), spd, nd, *[None if np.isnan(float(v)) else float(v) for v in M]))
            if rows:
                conn.cursor().executemany("insert into nba_research.x_structure_r2 values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows); conn.commit(); nrow += len(rows)
            print(f"PROG|{i+1}/{len(glist)}|rows={nrow}|{time.time()-t0:.0f}s", flush=True)
    print(f"DONE|rows={nrow}|{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__": main()
