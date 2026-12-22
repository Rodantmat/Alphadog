#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 4. Writes only nba_research.x_composition4_res / x_composition4_daily.
MODE: t1 (bucket RANK key x fill SORT key grid inside roll qualification), t2 (exact live-builder simulation + void downgrade + neighbour grid),
t3 (soft dgame penalty UD4x6 + tertile stake), t4 (daily series of candidate components for correlation / portfolio work).
Pools: roll = expanding window, buckets re-qualified each month on data BEFORE the month (combined seasons), test 2026-01..;
rollboth = live-faithful: months >=2026-07 need v>=T in BOTH 25/26 block and 2026-27-to-date block (N2>=15); earlier months combined; std = in-sample both seasons.
Env: MODE RUNID PMS TS RKS STRS VP(void prob per leg, default .035)"""
import os, datetime as dt, collections, itertools, json
import numpy as np, psycopg
D = dt.date.fromisoformat
MODE = os.environ.get("MODE", "t1"); PMS = os.environ.get("PMS", "roll,rollboth").split(","); RUNID = os.environ.get("RUNID", "c4")
N1 = 60; N2 = 15; S2 = D("2026-07-01"); S1 = D("2025-07-01"); BIG = D("2100-01-01"); VP = float(os.environ.get("VP", "0.035"))
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]; return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def pay(price, n, flex, legs):
    h = sum(l["won"] for l in legs)
    if price == "PP": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    return payud(n, flex, legs)
def pay_k(price, size, flex, keep):  # void downgrade: remaining legs re-priced as a smaller slip; <=1 leg -> refund
    k = len(keep)
    if k == size: return pay(price, size, flex, keep)
    if k <= 1: return 1.0
    if price == "UD": return payud(k, flex and k >= 3, keep)
    h = int(sum(l["won"] for l in keep))
    return PPF[k].get(h, 0.0) if (flex and k >= 3) else (PPP[k] if h == k else 0.0)
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
tmm = {}
for p_, g_, t_, m_ in conn.execute("select distinct on (player_id, game_date) replace(player_id,'nba_',''), game_date, team_id, matchup from nba_stats.player_game_log where game_date>=date '2025-07-01' order by player_id, game_date"):
    a = m_.replace(" vs. ", " @ ").split(" @ "); tmm[(p_, g_)] = (t_, str(g_) + "".join(sorted(a)))
RAW = {}
def raw(app):
    if app in RAW: return RAW[app]
    prox = (app == "slx"); dbapp = "underdog" if prox else app
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor from nba_research.legs_graded
      where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null and score_roi is not null and roi_floor is not null""", (dbapp,)).fetchall()
    out = []
    for d, s, p, lt, w, mm, h, pid, sr, rf in rows:
        if app in ('prizepicks', 'slx') and lt != 'regular': continue
        out.append((d, s.lower(), p, lt, float(w), float(mm) if (dbapp == 'underdog' and not prox) else 1.0, float(h), pid, float(sr), float(rf)))
    RAW[app] = out; return out
KEYF = {"hre": lambda h, mm, sr, rf: h, "ev": lambda h, mm, sr, rf: h * mm, "sr": lambda h, mm, sr, rf: sr, "rf": lambda h, mm, sr, rf: rf}
DATA = {}
def getlegs(app, rkey):
    k = (app, rkey)
    if k in DATA: return DATA[k]
    kf = KEYF[rkey]; by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, sr, rf in raw(app): by[(d, s, p, lt)].append((kf(h, mm, sr, rf), h, w, mm, pid, sr, rf))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: (-x[0], -x[1], x[4]))
        for i, (kv, h, w, mm, pid, sr, rf) in enumerate(L[:7]):
            tg = tmm.get((pid, d))
            legs.append(dict(d=d, b=(s, p, lt), side=s, prop=p, rk=i + 1, hre=h, won=w, mm=mm, pid=pid, ev=h * mm, sr=sr, rf=rf, team=tg[0] if tg else None, game=tg[1] if tg else None))
    bym = collections.defaultdict(list)
    for l in legs: bym[(l["d"].year, l["d"].month)].append(l)
    DATA[k] = (legs, {}, bym); return DATA[k]
def cumwin(app, rkey, lo, hi, RK):
    L, cache, _ = getlegs(app, rkey); k = (lo, hi)
    if k not in cache:
        s = collections.defaultdict(lambda: [0, 0.0])
        for l in L:
            if lo <= l["d"] < hi: a = s[(l["b"], l["rk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
        cache[k] = s
    s = cache[k]; out = {}
    for b in {b for b, _ in s}:
        n = 0; sm = 0.0
        for r in range(1, RK + 1):
            a = s.get((b, r))
            if a: n += a[0]; sm += a[1]
            out[(b, r)] = (n, sm)
    return out
def qbuckets(app, rkey, T, RK, pm, hi=None):
    q = {}
    if pm == "std" or (pm == "rollboth" and hi >= S2):
        c1 = cumwin(app, rkey, S1, S2, RK); c2 = cumwin(app, rkey, S2, BIG if pm == "std" else hi, RK)
        for (b, r), (n, sm) in c1.items():
            n2, s2 = c2.get((b, r), (0, 0))
            if n >= N1 and n2 >= N2 and sm / n >= T and s2 / n2 >= T: q[b] = max(q.get(b, 0), r)
        return q
    c = cumwin(app, rkey, S1, hi, RK)
    for (b, r), (n, sm) in c.items():
        if n >= N1 and sm / n >= T: q[b] = max(q.get(b, 0), r)
    return q
_PC = {}
def pool(app, rkey, T, RK, pm):
    k = (app, rkey, T, RK, pm)
    if k not in _PC:
        L, _, bym = getlegs(app, rkey); day = collections.defaultdict(list); nq = []
        def add(legs_, q):
            for l in legs_:
                if l["team"] is not None and l["b"] in q and l["rk"] <= q[l["b"]]: day[l["d"]].append(l)
        if pm == "std": q = qbuckets(app, rkey, T, RK, pm); nq.append(len(q)); add(L, q)
        else:
            for (y, m) in sorted(bym):
                lo = D(f"{y}-{m:02d}-01")
                if lo < D("2026-01-01"): continue
                q = qbuckets(app, rkey, T, RK, pm, lo); nq.append(len(q)); add(bym[(y, m)], q)
        _PC[k] = (day, nq)
    return _PC[k]
def build_multi(cfgs, R_all=None):
    """cfgs: list of dict(name, pool, size, ns, price, R). Shared per-day state across cfgs (overlap<=1, player cap, exposure counters). Returns slip list."""
    days = set()
    for c in cfgs: days |= set(c["pool"])
    out = []
    for d in sorted(days):
        pc = {}; slips = []; tc = collections.Counter(); gc = collections.Counter()
        for ci, cfg in enumerate(cfgs):
            C0 = cfg["pool"].get(d)
            if not C0: continue
            size, ns, price, R = cfg["size"], cfg["ns"], cfg["price"], cfg["R"]
            flex = size >= 3 and not R.get("power"); teamcap = R.get("teamcap", 1); dteam = R.get("dteam", 99); dgame = R.get("dgame", 99)
            capp = R.get("cap", 2); share = R.get("share", 1); lt = R.get("lt", 0.0); lg = R.get("lg", 0.0); sk = R.get("sk", "sr")
            static = sorted(C0, key=lambda x: (-x[sk], -x["hre"], x["pid"]))
            for _ in range(ns):
                C = static if not (lt or lg) else sorted(C0, key=lambda x: (-(x[sk] - lt * tc[x["team"]] - lg * gc[x["game"]]), -x["hre"], x["pid"]))
                cur = []; ps = set(); tcs = collections.Counter()
                for c in C:
                    if len(cur) == size: break
                    if c["pid"] in ps or pc.get(c["pid"], 0) >= capp: continue
                    if tcs[c["team"]] >= teamcap: continue
                    if tc[c["team"]] >= dteam or gc[c["game"]] >= dgame: continue
                    if any(len((ps | {c["pid"]}) & u) > share for u in slips): continue
                    cur.append(c); ps.add(c["pid"]); tcs[c["team"]] += 1
                if len(cur) < size: break
                slips.append(ps); out.append(dict(d=d, ci=ci, name=cfg["name"], price=price, size=size, flex=flex, legs=cur))
                for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1; tc[c["team"]] += 1; gc[c["game"]] += 1
    return out
def p_det(s): return pay(s["price"], s["size"], s["flex"], s["legs"]) - 1.0
def p_exp(s, vp):
    n = s["size"]; tot = 0.0
    for m in itertools.product((0, 1), repeat=n):
        pr = 1.0
        for v in m: pr *= vp if v else 1 - vp
        keep = [l for l, v in zip(s["legs"], m) if not v]
        tot += pr * (pay_k(s["price"], n, s["flex"], keep) - 1.0)
    return tot
def p_mc(s, vp, rng):
    m = rng.random(s["size"]) < vp; keep = [l for l, v in zip(s["legs"], m) if not v]
    return pay_k(s["price"], s["size"], s["flex"], keep) - 1.0
def tert_stakes(slips, mode, score="sr"):
    """expanding tertile stake: thresholds from slips of EARLIER days only (same cfg name). mode (lo,mid,hi) stakes."""
    st = {}; hist = collections.defaultdict(list); byday = collections.defaultdict(list)
    for i, s in enumerate(slips): byday[s["d"]].append(i)
    for d in sorted(byday):
        add = []
        for i in byday[d]:
            s = slips[i]; sc = float(np.mean([l[score] for l in s["legs"]])); h = hist[s["name"]]
            if len(h) < 30: st[i] = mode[1]
            else:
                a, b = np.percentile(h, [33.3, 66.7]); st[i] = mode[0] if sc < a else (mode[2] if sc >= b else mode[1])
            add.append((s["name"], sc))
        for nm, sc in add: hist[nm].append(sc)
    return st
def agg(slips, fn, stakes=None):
    dd = collections.defaultdict(float); cn = collections.defaultdict(float); ns = collections.defaultdict(int)
    for i, s in enumerate(slips):
        k = 1.0 if stakes is None else stakes[i]; dd[s["d"]] += fn(s) * k; cn[s["d"]] += k; ns[s["d"]] += 1
    return dd, cn, ns
def stats(dd, cn, ns):
    ds = sorted(dd)
    if len(ds) < 15: return None
    x = np.array([dd[d] for d in ds]); n = np.array([cn[d] for d in ds]); k = np.array([ns[d] for d in ds])
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    m27 = np.array([d >= S2 for d in ds]); cs = np.cumsum(x); pk = np.maximum.accumulate(cs); mdd = float((pk - cs).max()); run = bst = dr = bd = 0
    for i in range(len(cs)):
        newhi = (i == 0 and cs[i] > 0) or (i > 0 and cs[i] > pk[i - 1] + 1e-9)
        dr = 0 if newhi else dr + 1; bd = max(bd, dr)
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(days=len(ds), spd=k.mean(), nsl=int(k.sum()), roi=roi(np.ones(len(ds), bool)), r26=roi(~m27), r27=roi(m27), lose=100 * (x < 0).mean(), run=bst, dd=mdd, drought=bd,
                worst=float(x.min()), units=float(x.sum()), stk=float(n.sum()), ds=ds, x=x, n=n)
RNG = np.random.default_rng(11)
conn.execute("""create table if not exists nba_research.x_composition4_res (run text, task text, pm text, t double precision, rk int, nm text, tag text, spd double precision, nsl int, days int, roi double precision, roi_lo double precision, roi_hi double precision,
  r26 double precision, r27 double precision, lose double precision, runlen int, dd double precision, drought int, worst double precision, units double precision, stk double precision, du double precision, du_lo double precision, du_hi double precision, extra text, ts timestamptz default now())""")
conn.execute("create table if not exists nba_research.x_composition4_daily (run text, series text, d date, u double precision, n double precision, k int)")
conn.commit()
def emit(task, pm, T, RK, nm, tag, st, base=None, extra=None):
    if not st: print(f"RES|{task}|{pm}|T{T}RK{RK}|{nm}|{tag}|too few", flush=True); return
    x, n = st["x"], st["n"]; kk = len(x); idx = RNG.integers(0, kk, (1500, kk)); r = 100 * x[idx].sum(1) / n[idx].sum(1); lo, hi = np.percentile(r, [5, 95])
    du = dlo = dhi = None
    if base is not None and base is not st:
        dm = dict(zip(base["ds"], base["x"])); dr_ = dict(zip(st["ds"], st["x"])); al = sorted(set(dm) | set(dr_))
        diff = np.array([dr_.get(d, 0.0) - dm.get(d, 0.0) for d in al]); i2 = RNG.integers(0, len(diff), (1500, len(diff))); m = diff[i2].mean(1)
        p = np.percentile(m, [5, 95]); du, dlo, dhi = float(diff.mean()), float(p[0]), float(p[1])
    print(f"RES|{task}|{pm}|T{T}RK{RK}|{nm}|{tag}|spd={st['spd']:.1f}|ROI={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|r26={st['r26']:+.1f}|r27={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|U={st['units']:+.0f}" + ("" if du is None else f"|du={du:+.2f}[{dlo:+.2f},{dhi:+.2f}]"), flush=True)
    try:
        conn.execute("insert into nba_research.x_composition4_res (run,task,pm,t,rk,nm,tag,spd,nsl,days,roi,roi_lo,roi_hi,r26,r27,lose,runlen,dd,drought,worst,units,stk,du,du_lo,du_hi,extra) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
          (RUNID, task, pm, T, RK, nm, tag, float(st["spd"]), st["nsl"], st["days"], float(st["roi"]), float(lo), float(hi), float(st["r26"]), float(st["r27"]), float(st["lose"]), int(st["run"]), float(st["dd"]), int(st["drought"]), float(st["worst"]), float(st["units"]), float(st["stk"]), du, dlo, dhi, json.dumps(extra) if extra else None)); conn.commit()
    except Exception as e: print("INSERT_ERR", e, flush=True); conn.rollback()
def store_daily(series, dd, cn, ns):
    for d in sorted(dd): conn.execute("insert into nba_research.x_composition4_daily values (%s,%s,%s,%s,%s,%s)", (RUNID, series, d, float(dd[d]), float(cn[d]), int(ns[d])))
    conn.commit()
def mc_stats(slips, nd=40, stakes=None):
    rng = np.random.default_rng(5); res = []
    for _ in range(nd):
        pn = [p_mc(s, VP, rng) for s in slips]; dd = collections.defaultdict(float); cn = collections.defaultdict(float); ns = collections.defaultdict(int)
        for i, s in enumerate(slips): k = 1.0 if stakes is None else stakes[i]; dd[s["d"]] += pn[i] * k; cn[s["d"]] += k; ns[s["d"]] += 1
        res.append(stats(dd, cn, ns))
    res = [r for r in res if r]
    return {k: float(np.mean([r[k] for r in res])) for k in ("roi", "r26", "r27", "lose", "run", "dd", "drought", "units")} | {"dd_p90": float(np.percentile([r["dd"] for r in res], 90)), "roi_p5": float(np.percentile([r["roi"] for r in res], 5)), "roi_p95": float(np.percentile([r["roi"] for r in res], 95))}
A, B2, SX = "underdog", "prizepicks", "slx"
STR = {"UD2x3": (A, "UD", 2, 3, {"power": 1}), "UD4x3": (A, "UD", 4, 3, {}), "UD4x6": (A, "UD", 4, 6, {}), "PP5x3": (B2, "PP", 5, 3, {}), "PP5x6": (B2, "PP", 5, 6, {}), "PP4x4": (B2, "PP", 4, 4, {}), "SX5x3": (SX, "PP", 5, 3, {})}
def cfg_of(nm, rkey, T, RK, pm, R=None, label=None):
    app, price, size, ns, R0 = STR[nm]; R2 = dict(R0); R2.update(R or {}); R2.setdefault("sk", "sr")
    return dict(name=label or nm, pool=pool(app, rkey, T, RK, pm)[0], size=size, ns=ns, price=price, R=R2)
TS = [float(x) for x in os.environ.get("TS", ".52,.535,.54,.55,.56").split(",")]; RKS = [int(x) for x in os.environ.get("RKS", "3,4,5,6,7").split(",")]
STRS = os.environ.get("STRS", "UD2x3,UD4x3,UD4x6").split(",")
def run1(nm_list, pm, T, RK, rkey, R=None, base=None, tag="", mc=False, stakes_mode=None, store=None, extra=None, sscore="sr"):
    cfgs = []
    for nm, (t_, rk_) in zip(nm_list, [(T, RK)] * len(nm_list)): cfgs.append(cfg_of(nm, rkey, t_, rk_, pm, R))
    sl = build_multi(cfgs); stk = tert_stakes(sl, stakes_mode, sscore) if stakes_mode else None
    st = stats(*agg(sl, p_det, stk))
    if mc and st: extra = dict(extra or {}, mc=mc_stats(sl, 30, stk))
    emit(MODE, pm, T, RK, "+".join(nm_list), tag, st, base, extra)
    if store and st: store_daily(store, *agg(sl, p_det, stk))
    return st, sl
if MODE == "t1":
    COMBOS = [("hre", "hre"), ("hre", "sr"), ("sr", "sr"), ("ev", "ev"), ("ev", "sr"), ("rf", "rf"), ("rf", "sr"), ("sr", "ev")]
    for pm in PMS:
        for nm in STRS:
            for T in TS:
                for RK in RKS:
                    base = None
                    for rkey, sk in COMBOS:
                        st, _ = run1([nm], pm, T, RK, rkey, {"sk": sk}, base, tag=f"rank={rkey}/sort={sk}")
                        if base is None: base = st
elif MODE == "t2":
    # EXACT live builder logic: UD2 (T.54 RK5 power x3 sr) then UD4 (T.54 RK3 flex x3 sr) overlap-aware, PP5 (T.55 RK5 x3 reg), SL5 proxy; rank key = sr
    for pm in PMS + ["std"]:
        for lab, comps in [("UD2", [("UD2x3", .54, 5)]), ("UD4", [("UD4x3", .54, 3)]), ("UD2>UD4", [("UD2x3", .54, 5), ("UD4x3", .54, 3)]), ("PP5", [("PP5x3", .55, 5)]), ("SX5", [("SX5x3", .55, 5)])]:
            cfgs = [cfg_of(n, "sr", t, r, pm) for n, t, r in comps]; sl = build_multi(cfgs)
            st = stats(*agg(sl, p_det)); ex = {"mc": mc_stats(sl, 40)} if st else None
            sve = stats(*agg(sl, lambda s: p_exp(s, VP)))
            if ex and sve: ex["exp_void"] = {"roi": sve["roi"], "units": sve["units"], "dd": sve["dd"]}
            emit("t2", pm, comps[0][1], comps[0][2], lab, "live-as-deployed", st, None, ex)
            if pm != "std" and st:
                for nm_ in {s["name"] for s in sl}:
                    sub = [s for s in sl if s["name"] == nm_]; store_daily(f"live|{pm}|{lab}|{nm_}", *agg(sub, p_det)); store_daily(f"liveV|{pm}|{lab}|{nm_}", *agg(sub, lambda s: p_exp(s, VP)))
                store_daily(f"live|{pm}|{lab}|ALL", *agg(sl, p_det))
        if pm == "std": continue
        # hre-rank variant (old v2 builder qualification by hre) for reference
        cfgs = [cfg_of("UD2x3", "hre", .54, 5, pm, {"sk": "hre"}), cfg_of("UD4x3", "hre", .54, 3, pm, {"sk": "hre"})]; sl = build_multi(cfgs); emit("t2", pm, .54, 5, "UD2>UD4", "old-hre-rank+sort", stats(*agg(sl, p_det)))
        # neighbour grid of the deployed pair
        for T in TS:
            for rk2 in (4, 5, 6):
                for rk4 in (3, 4, 5):
                    cfgs = [cfg_of("UD2x3", "sr", T, rk2, pm), cfg_of("UD4x3", "sr", T, rk4, pm)]; sl = build_multi(cfgs)
                    emit("t2g", pm, T, rk2 * 10 + rk4, "UD2>UD4", f"rk2={rk2},rk4={rk4}", stats(*agg(sl, p_det)))
elif MODE == "t3":
    for pm in PMS:
        for T, RK in [(.535, 3), (.535, 4), (.535, 5), (.55, 3), (.55, 4), (.55, 5), (.54, 4)]:
            base, _ = run1(["UD4x6"], pm, T, RK, "sr", {}, None, tag="base")
            for lg in (1, 2, 3, 5, 8, 12): run1(["UD4x6"], pm, T, RK, "sr", {"lg": lg}, base, tag=f"soft-game lg={lg}")
            for dg in (3, 5): run1(["UD4x6"], pm, T, RK, "sr", {"dgame": dg}, base, tag=f"hard dgame={dg}")
            run1(["UD4x6"], pm, T, RK, "sr", {"lg": 3, "lt": 2}, base, tag="soft lg=3 lt=2")
        for nm in ("UD2x3", "UD4x3", "UD4x6"):
            for T, RK in [(.535, 3), (.535, 4), (.54, 3), (.54, 5), (.55, 4), (.55, 5)]:
                base, _ = run1([nm], pm, T, RK, "sr", {}, None, tag="flat")
                for mode in [(.5, 1, 1.5), (.75, 1, 1.25), (1.5, 1, .5)]:
                    for sc in ("sr", "ev"): run1([nm], pm, T, RK, "sr", {}, base, tag=f"tertile{mode}/{sc}", stakes_mode=mode, sscore=sc)
elif MODE == "t4":
    for pm in PMS:
        for lab, comps in [("UD2", [("UD2x3", .54, 5)]), ("UD4x3", [("UD4x3", .54, 3)]), ("UD4x6", [("UD4x6", .54, 3)]), ("UD2>UD4x3", [("UD2x3", .54, 5), ("UD4x3", .54, 3)]), ("UD2>UD4x6", [("UD2x3", .54, 5), ("UD4x6", .54, 3)]),
                           ("PP5x3", [("PP5x3", .55, 5)]), ("PP5x6", [("PP5x6", .55, 4)]), ("PP4x4", [("PP4x4", .55, 4)]), ("SX5x3", [("SX5x3", .55, 5)])]:
            sl = build_multi([cfg_of(n, "sr", t, r, pm) for n, t, r in comps]); st = stats(*agg(sl, p_det)); emit("t4", pm, comps[0][1], comps[0][2], lab, "comp", st)
            if st:
                for nm_ in sorted({s["name"] for s in sl}):
                    sub = [s for s in sl if s["name"] == nm_]; store_daily(f"c|{pm}|{lab}|{nm_}", *agg(sub, p_det)); store_daily(f"cV|{pm}|{lab}|{nm_}", *agg(sub, lambda s: p_exp(s, VP)))
elif MODE == "t6":
    # order of sets inside the shared UD overlap rule (deployed cells), void MC, daily series
    for pm in PMS:
        for lab, comps in [("UD4>UD2", [("UD4x3", .54, 3), ("UD2x3", .54, 5)]), ("UD2>UD4", [("UD2x3", .54, 5), ("UD4x3", .54, 3)]), ("UD4x6>UD2", [("UD4x6", .54, 3), ("UD2x3", .54, 5)]),
                           ("UD4>UD2 T.55", [("UD4x3", .55, 4), ("UD2x3", .55, 5)]), ("UD4>UD2 T.535", [("UD4x3", .535, 4), ("UD2x3", .535, 5)])]:
            sl = build_multi([cfg_of(n, "sr", t, r, pm) for n, t, r in comps]); st = stats(*agg(sl, p_det))
            emit("t6", pm, comps[0][1], comps[0][2], lab, "order", st, None, {"mc": mc_stats(sl, 30)} if st else None)
            for nm_ in sorted({s["name"] for s in sl}):
                sub = [s for s in sl if s["name"] == nm_]; st2 = stats(*agg(sub, p_det)); emit("t6", pm, comps[0][1], comps[0][2], lab + "|" + nm_, "component", st2)
                if lab in ("UD4>UD2", "UD4x6>UD2"): store_daily(f"o|{pm}|{lab}|{nm_}", *agg(sub, p_det)); store_daily(f"oV|{pm}|{lab}|{nm_}", *agg(sub, lambda s: p_exp(s, VP)))
print("DONE", MODE, flush=True)
