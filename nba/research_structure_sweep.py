#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE SWEEP engine (front: slip strategy and structure), 2026-12-22.
Pool method of research_pool_slips.py generalised: mixed-size ladders, sort (hre|v|ev), per-slip min avg v, adaptive slip count by day
strength, fallback tier (looser T for extra slips, half stake), stake weighting. Each config evaluated twice:
  IS  = qualification on 2025-26 AND 2026-27 (owner rule, in-sample by design), evaluated over all days
  OOS = qualification on 2025-26 ONLY (n>=60, v>=T), evaluated on 2026-27 days only (true out-of-sample for 26/27)
Writes results to nba_research.x_structure_res (new research table). Env: STAGE=1 (built-in grid) | CFGFILE=nba/research/x.json,
RUN=label, APPS=UD,PP,SLX,BT, LIMIT=n (debug), PROCS=4.
Apps: UD underdog legs priced Underdog (Std 2 / Flex 3-6, MM); PP prizepicks regular legs, PP table (Power 2-6, Flex 3-6);
SLX underdog regular legs, PP Flex/Power proxy (Sleeper/Fliff, UNCONFIRMED); BT prizepicks regular legs, Betr Power 2-4 (proxy)."""
import os, sys, json, datetime as dt, collections, itertools, time
import numpy as np, psycopg
from multiprocessing import Pool
D = dt.date.fromisoformat
SPLIT = D("2026-07-01"); NOV8 = D("2026-11-08")
RUN = os.environ.get("RUN", "s1"); STAGE = os.environ.get("STAGE", "1"); CFGFILE = os.environ.get("CFGFILE")
APPS = os.environ.get("APPS", "UD,PP,SLX,BT").split(","); LIMIT = int(os.environ.get("LIMIT", "0")); PROCS = int(os.environ.get("PROCS", "4"))
N1, N2, CAP, SHARE, RKMAX = 60, 15, 2, 1, 7
SRC = {"UD": ("underdog", None, "UD"), "PP": ("prizepicks", ["regular"], "PP"), "SLX": ("underdog", ["regular"], "PP"), "BT": ("prizepicks", ["regular"], "BT")}
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
BETR = {2: 3.0, 3: 6.0, 4: 10.0}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
DATA = {}; CACHE = {}


def pay(price, n, kind, legs):
    h = sum(l["won"] for l in legs)
    if price == "PP": return PPF[n].get(int(h), 0.0) if kind == "F" else (PPP[n] if h == n else 0.0)
    if price == "BT": return BETR[n] if h == n else 0.0
    mmall = float(np.prod([l["mm"] for l in legs])); mmw = float(np.prod([l["mm"] for l in legs if l["won"]]))
    if kind == "P": return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)


def load_app(conn, app, tmm):
    src, lts, price = SRC[app]
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (src,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows:
        if lts and lt not in lts: continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if src == "underdog" else 1.0), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:RKMAX]):
            t = tmm.get((pid, d))
            if t is None: continue
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=t, blk=2 if d >= SPLIT else 1, ev=h * mm))
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for r in range(l["rk"], RKMAX + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    return dict(legs=legs, agg=agg, price=price)


def qual(A, T, RK, mode):
    qb = {}; agg = A["agg"]
    for (b, r, k), a in agg.items():
        if k != 1 or r > RK: continue
        a2 = agg.get((b, r, 2))
        if a[0] < N1 or a[1] / a[0] < T: continue
        if mode == "IS" and not (a2 and a2[0] >= N2 and a2[1] / a2[0] >= T): continue
        qb[b] = max(qb.get(b, 0), r)
    return qb


def vleg(A, l, mode):
    a = A["agg"][(l["b"], l["rk"], 1)]; a2 = A["agg"].get((l["b"], l["rk"], 2))
    if mode == "IS" and a2: return (a[1] + a2[1]) / (a[0] + a2[0])
    return a[1] / a[0]


def pool(app, T, RK, fb, mode):
    key = (app, T, RK, fb, mode)
    if key in CACHE: return CACHE[key]
    A = DATA[app]; q1 = qual(A, T, RK, mode); q2 = qual(A, round(T - fb, 4), RK, mode) if fb else q1
    day = collections.defaultdict(list)
    for l in A["legs"]:
        if mode == "OOS" and l["blk"] != 2: continue
        b = l["b"]
        if b not in q2 or l["rk"] > q2[b]: continue
        t1 = b in q1 and l["rk"] <= q1[b]
        if not t1 and not fb: continue
        x = dict(l); x["tier"] = 1 if t1 else 2; x["v"] = vleg(A, l, mode); day[l["d"]].append(x)
    strength = {}
    for d, C in day.items():
        t1 = sorted([c["v"] for c in C if c["tier"] == 1], reverse=True)[:6]
        strength[d] = float(np.mean(t1)) if t1 else 0.0
    CACHE[key] = (day, strength)
    return CACHE[key]


def build_day(C, ladder, sort, minv, mult):
    key = {"hre": "hre", "v": "v", "ev": "ev"}[sort]
    C = sorted(C, key=lambda x: (x["tier"], -x[key]))
    slips = []; sets = []; pc = {}
    for size, kind, n in ladder:
        for _ in range(int(round(n * mult))):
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
            av = sum(c["v"] for c in cur) / size
            if av < minv: break
            slips.append((cur, size, kind, av, any(c["tier"] == 2 for c in cur))); sets.append(ps)
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips


def tert(vals, lo=1 / 3, hi=2 / 3):
    return float(np.quantile(vals, lo)), float(np.quantile(vals, hi))


def evaluate(cfg, mode):
    app = cfg["app"]; price = DATA[app]["price"]; T = cfg["T"]; RK = cfg["RK"]; fb = cfg.get("fb", 0); minv = cfg.get("minv", 0); ad = cfg.get("ad", "none"); stk = cfg.get("stk", "flat")
    day, strength = pool(app, T, RK, fb, mode)
    if len(day) < 5: return None
    sv = list(strength.values()); q_lo, q_hi = tert(sv)
    M = {"none": (1, 1, 1), "ad1": (.5, 1, 1.5), "ad2": (0, 1, 1.5), "ad3": (.5, 1, 1), "ad4": (0, 1, 1), "ad5": (.5, 1, 2)}[ad]
    rec = []
    for d in sorted(day):
        s = strength[d]; mult = M[0] if s < q_lo else (M[2] if s >= q_hi else M[1])
        if mult <= 0: continue
        for cur, size, kind, av, isfb in build_day(day[d], [tuple(x) for x in cfg["ladder"]], cfg.get("sort", "hre"), minv, mult):
            rec.append([d, pay(price, size, kind, cur) - 1.0, av, isfb, s])
    if len(rec) < 20: return None
    avs = np.array([r[2] for r in rec]); st = np.ones(len(rec))
    if stk in ("tert", "lin", "sq", "day"):
        if stk == "tert": a, b = tert(avs); st = np.where(avs < a, .5, np.where(avs >= b, 1.5, 1.0))
        elif stk == "lin": st = avs / avs.mean()
        elif stk == "sq": st = (avs / avs.mean()) ** 3
        else:
            ss = np.array([r[4] for r in rec]); st = np.where(ss < q_lo, .5, np.where(ss >= q_hi, 1.5, 1.0))
    if fb: st = st * np.where([r[3] for r in rec], cfg.get("fbst", .5), 1.0)
    st = st / st.mean()
    dd = collections.defaultdict(float); ds = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for r, s_ in zip(rec, st): dd[r[0]] += r[1] * s_; ds[r[0]] += s_; cnt[r[0]] += 1
    days = sorted(dd); x = np.array([dd[d] for d in days]); sk = np.array([ds[d] for d in days]); n = np.array([cnt[d] for d in days])
    def roi(m): return float(100 * x[m].sum() / sk[m].sum()) if sk[m].sum() else None
    m27 = np.array([d >= SPLIT for d in days]); m1108 = np.array([d >= NOV8 for d in days]); allm = np.ones(len(days), bool)
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(mode=mode, days=len(days), spd=float(n.mean()), roi=roi(allm), r2526=roi(~m27) if (~m27).any() else None, r2627=roi(m27) if m27.any() else None,
                nov8=roi(m1108) if m1108.any() else None, lose=float(100 * (x < 0).mean()), lrun=int(bst), dd=mdd, units=float(x.sum()), worst=float(x.min()), stake=float(sk.sum()))


def task(group):
    out = []
    for cfg in group:
        for mode in ("IS", "OOS"):
            try: r = evaluate(cfg, mode)
            except Exception as e: r = None; print("ERR", cfg, mode, repr(e), flush=True)
            if r: r["cfg"] = cfg; out.append(r)
    CACHE.clear() if len(CACHE) > 40 else None
    return out


def L(*a): return [list(x) for x in a]


def gen2a():
    cfgs = []
    def add(app, ladders, bases, sorts, **kw):
        for lad in ladders:
            for T,RK in bases:
                for so in sorts:
                    c=dict(app=app,ladder=lad,sort=so,T=T,RK=RK); c.update(kw); cfgs.append(c)
    ud=[L((2,'P',n)) for n in (2,3,4,5)]+[L((3,'F',n)) for n in (3,4)]+[L((4,'F',n)) for n in (3,4,6)]
    for a in (2,3,4):
        for b in (2,3,4,6): ud.append(L((2,'P',a),(4,'F',b)))
        for b in (2,3,4): ud.append(L((2,'P',a),(3,'F',b)))
        for b in (1,2,3): ud.append(L((2,'P',a),(5,'F',b)))
    ud+=[L((2,'P',3),(4,'F',3),(5,'F',2)),L((2,'P',3),(3,'F',2),(4,'F',3)),L((2,'P',2),(4,'F',2),(5,'F',1),(6,'F',1)),L((4,'F',3),(5,'F',3)),L((4,'F',4),(6,'F',2)),L((2,'P',3),(3,'F',3),(4,'F',3),(5,'F',2),(6,'F',1)),L((2,'P',4),(4,'F',4),(5,'F',2))]
    add('UD',ud,[(.54,5),(.54,3),(.53,3),(.535,4)],['hre','ev','v'])
    pp=[L((5,'F',n)) for n in (3,4,6,8)]+[L((4,'F',n)) for n in (3,5,6,8)]+[L((6,'F',n)) for n in (2,3,5)]+[L((3,'P',n)) for n in (3,5,8)]+[L((2,'P',n)) for n in (3,5,8)]+[L((3,'F',n)) for n in (3,5)]
    pp+=[L((4,'F',4),(5,'F',4)),L((5,'F',3),(6,'F',2)),L((2,'P',3),(5,'F',4)),L((3,'P',3),(5,'F',3)),L((3,'P',3),(4,'F',3),(5,'F',3)),L((2,'P',3),(3,'P',3),(4,'F',3),(5,'F',3))]
    add('PP',pp,[(.54,5),(.53,3),(.54,3),(.53,5)],['hre','v'])
    add('SLX',pp,[(.53,7),(.53,5),(.54,5),(.54,3)],['hre','v'])
    bt=[L((3,'P',n)) for n in (3,5,8,12)]+[L((2,'P',n)) for n in (3,5,8)]+[L((4,'P',n)) for n in (2,3,5)]+[L((2,'P',3),(3,'P',3)),L((2,'P',3),(3,'P',3),(4,'P',2)),L((3,'P',3),(4,'P',3))]
    add('BT',bt,[(.53,3),(.54,3),(.52,3),(.53,5)],['hre','v'])
    return cfgs


def gen2b():
    B = [("UD", L((2,'P',3)), "ev", .54, 5), ("UD", L((4,'F',3)), "ev", .54, 3), ("UD", L((4,'F',4)), "ev", .54, 3), ("UD", L((2,'P',3),(4,'F',3)), "ev", .54, 3), ("UD", L((2,'P',3),(4,'F',3)), "ev", .54, 5),
         ("PP", L((5,'F',4)), "v", .53, 3), ("PP", L((3,'P',3),(5,'F',3)), "v", .53, 3), ("PP", L((5,'F',6)), "v", .53, 3), ("PP", L((3,'P',3),(4,'F',3),(5,'F',3)), "v", .53, 3), ("PP", L((5,'F',6)), "hre", .54, 5),
         ("SLX", L((3,'P',3)), "v", .54, 5), ("SLX", L((3,'P',5)), "v", .54, 3), ("BT", L((3,'P',12)), "v", .53, 3), ("BT", L((3,'P',3),(4,'P',3)), "v", .54, 3), ("BT", L((3,'P',5)), "v", .54, 3)]
    cfgs = []
    for app, lad, so, T, RK in B:
        base = dict(app=app, ladder=lad, sort=so, T=T, RK=RK)
        def mk(**kw):
            c = dict(base); c.update(kw); cfgs.append(c)
        mk()
        for mv in (.56, .58, .60, .63): mk(minv=mv)
        for ad in ("ad1", "ad2", "ad3", "ad4", "ad5"): mk(ad=ad)
        for st in ("tert", "lin", "sq", "day"): mk(stk=st)
        big = [[a, b, c * 2] for a, b, c in lad]
        for fb in (.015, .03): mk(fb=fb, ladder=big); mk(fb=fb, ladder=big, fbst=1.0)
        for ad in ("ad1", "ad2", "ad3", "ad5"):
            for st in ("tert", "lin", "sq", "day"): mk(ad=ad, stk=st)
        for mv in (.58, .60):
            for ad in ("ad1", "ad3", "ad4"): mk(minv=mv, ad=ad)
    return cfgs


def stage1():
    NSS = [1, 3, 5, 8, 12, 18, 24, 30]; TS = [.52, .53, .54, .55]; RKS = [3, 5, 7]
    combos = {"UD": [(2, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")],
              "PP": [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")],
              "SLX": [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")],
              "BT": [(2, "P"), (3, "P"), (4, "P")]}
    groups = []
    for app in APPS:
        sorts = ["hre", "v", "ev"] if app == "UD" else ["hre", "v"]
        for T in TS:
            for RK in RKS:
                g = [dict(app=app, ladder=[[sz, k, ns]], sort=so, T=T, RK=RK) for (sz, k) in combos[app] for ns in NSS for so in sorts]
                groups.append(g)
    return groups


def main():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    if CFGFILE or STAGE in ("2a", "2b"):
        cfgs = json.load(open(os.path.join("nba/research", CFGFILE))) if CFGFILE else (gen2a() if STAGE == "2a" else gen2b()); apps = sorted(set(c["app"] for c in cfgs))
    else: apps = APPS
    for app in apps: DATA[app] = load_app(conn, app, tmm); print(f"LOAD|{app}|legs={len(DATA[app]['legs'])}|{time.time()-t0:.0f}s", flush=True)
    if CFGFILE or STAGE in ("2a", "2b"):
        byk = collections.defaultdict(list)
        for c in cfgs: byk[(c["app"], c["T"], c["RK"], c.get("fb", 0), c.get("sort"))].append(c)
        groups = list(byk.values())
    else: groups = stage1()
    if LIMIT: groups = groups[:LIMIT]
    print(f"GROUPS|{len(groups)}|cfgs={sum(len(g) for g in groups)}", flush=True)
    conn.execute("""create table if not exists nba_research.x_structure_res(run text, app text, mode text, label text, cfg jsonb, days int, spd double precision, roi double precision,
        r2526 double precision, r2627 double precision, nov8 double precision, lose double precision, lrun int, dd double precision, units double precision, worst double precision, stake double precision)""")
    conn.commit(); nrow = 0
    with Pool(PROCS) as pl:
        for i, res in enumerate(pl.imap_unordered(task, groups)):
            rows = [(RUN, r["cfg"]["app"], r["mode"], json.dumps(r["cfg"]["ladder"]) + "|" + r["cfg"].get("sort", "hre"), json.dumps(r["cfg"]), r["days"], r["spd"], r["roi"], r["r2526"], r["r2627"], r["nov8"], r["lose"], r["lrun"], r["dd"], r["units"], r["worst"], r["stake"]) for r in res]
            if rows:
                conn.cursor().executemany("insert into nba_research.x_structure_res values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)", rows); conn.commit(); nrow += len(rows)
            if i % 10 == 0: print(f"PROG|{i+1}/{len(groups)}|rows={nrow}|{time.time()-t0:.0f}s", flush=True)
    print(f"DONE|rows={nrow}|{time.time()-t0:.0f}s", flush=True)


if __name__ == "__main__": main()
