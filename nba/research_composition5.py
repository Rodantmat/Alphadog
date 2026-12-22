#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 5. Prints only. MODE g1 (gates), s2 (UD4 volume/slices/companions), p3 (portfolio/corr/frontier/MC).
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
    if pm in ("pool", "poolnv"):
        c1 = cumwin(app, rkey, S1, min(hi, S2), RK); c2 = cumwin(app, rkey, S2, hi, RK) if hi > S2 else {}
        for k_ in set(c1) | set(c2):
            n1, s1 = c1.get(k_, (0, 0.0)); n2, s2 = c2.get(k_, (0, 0.0)); n = n1 + n2; sm = s1 + s2
            if n >= N1 and sm / n >= T and not (pm == "pool" and n2 >= N2 and s2 / n2 < T): q[k_[0]] = max(q.get(k_[0], 0), k_[1])
        return q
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
            C0 = [c for c in C0 if R.get("rmin", 1) <= c["rk"] <= R.get("rmax", 99)]
            if not C0: continue
            flex = size >= 3 and not R.get("power"); teamcap = R.get("teamcap", 1); dteam = R.get("dteam", 99); dgame = R.get("dgame", 99)
            capp = R.get("cap", 2); share = R.get("share", 1); lt = R.get("lt", 0.0); lg = R.get("lg", 0.0); sk = R.get("sk", "sr")
            static = sorted(C0, key=lambda x: (-x[sk], -x["hre"], x["pid"]))
            if R.get("slice"): static = [c for i_, c in enumerate(static) if i_ % R["slice"][1] == R["slice"][0]]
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
                slips.append(ps); out.append(dict(d=d, ci=ci, idx=_, name=cfg["name"], price=price, size=size, flex=flex, legs=cur))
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
STK = {"UD": ("underdog", "UD"), "PP": ("prizepicks", "PP"), "SX": ("slx", "PP")}
def mk(kind, size, ns, T, RK, pm, R=None, label=None, power=False, rkey="ev"):
    app, price = STK[kind]; R2 = dict(R or {}); R2.setdefault("sk", "ev")
    if power: R2["power"] = 1
    return dict(name=label or f"{kind}{size}x{ns}", pool=pool(app, rkey, T, RK, pm)[0], size=size, ns=ns, price=price, R=R2)
def emit(tag, st, base=None, lab=""):
    if not st: print(f"RES|{tag}|{lab}|too few", flush=True); return
    x, n = st["x"], st["n"]; kk = len(x); idx = RNG.integers(0, kk, (1500, kk)); r = 100 * x[idx].sum(1) / n[idx].sum(1); lo, hi = np.percentile(r, [5, 95]); du = ""
    if base is not None and base is not st:
        dm = dict(zip(base["ds"], base["x"])); dr_ = dict(zip(st["ds"], st["x"])); al = sorted(set(dm) | set(dr_))
        diff = np.array([dr_.get(d, 0.0) - dm.get(d, 0.0) for d in al]); i2 = RNG.integers(0, len(diff), (1500, len(diff))); p = np.percentile(diff[i2].mean(1), [5, 95]); du = f"|du={diff.mean():+.2f}[{p[0]:+.2f},{p[1]:+.2f}]"
    print(f"RES|{tag}|{lab}|spd={st['spd']:.1f}|ROI={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|H1={st['r26']:+.1f}|H2={st['r27']:+.1f}|lose={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|U={st['units']:+.0f}{du}", flush=True)
def go(cfgs, fn=p_det, stakes=None):
    sl = build_multi(cfgs); return stats(*agg(sl, fn, stakes)), sl
def sub(sl, name): return [s for s in sl if s["name"] == name]
TS = [float(x) for x in os.environ.get("TS", ".52,.535,.545,.55,.56").split(",")]; RKS = [int(x) for x in os.environ.get("RKS", "3,4,5,6").split(",")]
PM = os.environ.get("PMS", "roll,rollboth,pool,poolnv").split(",")

if MODE == "g1":
    res = collections.defaultdict(list)
    for nm, kind, size, ns, pw in [("UD4x3", "UD", 4, 3, 0), ("UD2x3", "UD", 2, 3, 1), ("UD4x6", "UD", 4, 6, 0), ("PP5x3", "PP", 5, 3, 0)]:
        for T in TS:
            for RK in RKS:
                if kind == "PP" and T < .54: continue
                base = None
                for pm in PM + ["std"]:
                    st, _ = go([mk(kind, size, ns, T, RK, pm, power=bool(pw))])
                    if pm == "roll": base = st
                    if st: res[(nm, pm)].append((T, RK, st))
                    if (T, RK) in ((.545, 4), (.54, 5), (.55, 5)): emit("g1cell", st, base if pm != "roll" else None, f"{nm}|{pm}|T{T}RK{RK}")
    for (nm, pm), L in sorted(res.items()):
        a = lambda k: float(np.mean([s[k] for _, _, s in L])); both = sum(1 for _, _, s in L if s["r26"] > 0 and s["r27"] > 0); pos = sum(1 for _, _, s in L if s["roi"] > 0)
        print(f"G1SUM|{nm}|{pm}|cells={len(L)}|ROI={a('roi'):+.1f}|H1={a('r26'):+.1f}|H2={a('r27'):+.1f}|pos={pos}|bothH={both}|DD={a('dd'):.0f}|lose={a('lose'):.0f}|spd={a('spd'):.1f}|U={a('units'):+.0f}", flush=True)
    for nm in ("UD4x3", "UD2x3", "UD4x6", "PP5x3"):
        for p2 in PM:
            if p2 == "roll" or (nm, p2) not in res: continue
            d_ = []
            for (T, RK, s), (T0, RK0, s0) in zip(res[(nm, p2)], res[(nm, "roll")]):
                dm = dict(zip(s0["ds"], s0["x"])); dd_ = dict(zip(s["ds"], s["x"])); al = sorted(set(dm) | set(dd_)); d_.append(np.mean([dd_.get(d, 0) - dm.get(d, 0) for d in al]))
            print(f"G1PAIR|{nm}|{p2} minus roll|mean dU/day over cells={np.mean(d_):+.3f}|cells>0={sum(1 for v in d_ if v>0)}/{len(d_)}", flush=True)

elif MODE == "s2":
    CELLS = [(.545, 4), (.535, 4), (.555, 4), (.545, 3), (.545, 5)]
    for pm in PM[:4]:
        for T, RK in CELLS:
            tg = f"s2|{pm}|T{T}RK{RK}"
            base, bsl = go([mk("UD", 4, 3, T, RK, pm, label="UD4a")]); emit(tg, base, None, "UD4x3 alone (base)")
            for ns in (4, 5, 6, 8):
                st, _ = go([mk("UD", 4, ns, T, RK, pm)]); emit(tg, st, base, f"UD4x{ns} share<=1")
            for ns in (3, 4, 6):
                st, _ = go([mk("UD", 4, ns, T, RK, pm, {"share": 0})]); emit(tg, st, base, f"UD4x{ns} player-disjoint")
            for ns in (4, 6):
                st, _ = go([mk("UD", 4, ns, T, RK, pm, {"share": 2})]); emit(tg, st, base, f"UD4x{ns} share<=2")
            for sh in (1, 0):
                st, _ = go([mk("UD", 4, 3, T, RK, pm, {"rmax": 2, "share": sh}, "UD4a"), mk("UD", 4, 3, T, RK, pm, {"rmin": 3, "share": sh}, "UD4b")]); emit(tg, st, base, f"UD4x3[rank1-2]+UD4x3[rank3-{RK}] share<={sh}")
            for ns in (2, 3):
                st, _ = go([mk("UD", 4, ns, T, RK, pm, {"slice": (0, 2), "share": 0}, "UD4a"), mk("UD", 4, ns, T, RK, pm, {"slice": (1, 2), "share": 0}, "UD4b")]); emit(tg, st, base, f"UD4 slices even/odd x{ns}+{ns} disjoint")
            for csz, cns in ((3, 3), (3, 2), (5, 3), (5, 2), (3, 4)):
                for cT, cRK, rmin, tagc in ((T, RK, 1, "leftover"), (T, RK + 2, RK + 1, "deeper ranks only"), (T - .01, RK + 2, 1, "looser T leftover"), (T, RK, 1, "disjoint")):
                    R = {"rmin": rmin}
                    if tagc == "disjoint": R["share"] = 0
                    st, sl = go([mk("UD", 4, 3, T, RK, pm, label="UD4a"), mk("UD", csz, cns, cT, cRK, pm, R, label=f"C{csz}")]); emit(tg, st, base, f"UD4x3 + UD{csz}x{cns} {tagc}")
                    c_ = stats(*agg(sub(sl, f"C{csz}"), p_det)); emit(tg + "|marg", c_, None, f"  companion UD{csz}x{cns} {tagc} alone-inside")
            s2_, sl2 = go([mk("UD", 2, 3, .54, 5, pm, power=True, label="UD2")]); emit(tg, s2_, base, "UD2x3 independent")
            st, _ = go([mk("UD", 3, 3, T, RK, pm, label="C3"), mk("UD", 4, 3, T, RK, pm, label="UD4a")]); emit(tg, st, base, "UD3x3 FIRST then UD4x3 (order check)")

elif MODE == "p3":
    pm = PM[0]
    NSMAX = dict(UD4=10, UD2=8, PP5=10, SX5=10, UD3=6)
    UDT = float(os.environ.get("UDT", ".545")); UDRK = int(os.environ.get("UDRK", "4")); PPT = float(os.environ.get("PPT", ".55")); PPRK = int(os.environ.get("PPRK", "5"))
    print(f"P3CELLS|UD4 T{UDT} RK{UDRK}|PP5/SX5 T{PPT} RK{PPRK}", flush=True)
    cfgsrc = {"UD4": ("UD", 4, 10, UDT, UDRK, False), "UD2": ("UD", 2, 8, .54, 5, True), "PP5": ("PP", 5, 10, PPT, PPRK, False), "SX5": ("SX", 5, 10, PPT, PPRK, False)}
    SL = {}
    for k, (kind, size, ns, T, RK, pw) in cfgsrc.items(): SL[k] = build_multi([mk(kind, size, ns, T, RK, pm, power=pw, label=k)])
    both_ = build_multi([mk("UD", 4, 3, UDT, UDRK, pm, label="UD4"), mk("UD", 3, 6, UDT, UDRK, pm, label="UD3")]); SL["UD3"] = [s for s in both_ if s["name"] == "UD3"]
    alld = sorted({s["d"] for v in SL.values() for s in v}); di = {d: i for i, d in enumerate(alld)}; ND = len(alld)
    h2 = np.array([d >= S2 for d in alld])
    U = {}; UE = {}; CN = {}
    for k, v in SL.items():
        ns = NSMAX[k]; a = np.zeros((ND, ns)); e = np.zeros((ND, ns)); c = np.zeros((ND, ns))
        for s in v:
            if s["idx"] < ns: a[di[s["d"]], s["idx"]] = p_det(s); e[di[s["d"]], s["idx"]] = p_exp(s, VP); c[di[s["d"]], s["idx"]] = 1
        U[k] = np.concatenate([np.zeros((ND, 1)), np.cumsum(a, 1)], 1); UE[k] = np.concatenate([np.zeros((ND, 1)), np.cumsum(e, 1)], 1); CN[k] = np.concatenate([np.zeros((ND, 1)), np.cumsum(c, 1)], 1)
    print(f"P3|pm={pm}|days={ND}", flush=True)
    def comb(w, E=False, stake=None):
        x = np.zeros(ND); n = np.zeros(ND); kk = np.zeros(ND)
        for k, a in w.items():
            if a == 0: continue
            sk = 1.0 if stake is None else stake[k]
            x += sk * (UE if E else U)[k][:, a]; n += sk * CN[k][:, a]; kk += CN[k][:, a]
        return x, n, kk
    def met(x, n, kk):
        cs = np.cumsum(x); pk = np.maximum.accumulate(np.maximum(cs, 0)); dd = float((pk - cs).max()); run = bst = dr = bd = 0
        for i in range(len(cs)):
            dr = 0 if cs[i] > (pk[i - 1] if i else 0) + 1e-9 else dr + 1; bd = max(bd, dr)
        for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
        r = lambda m: 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
        return dict(spd=kk.mean(), roi=r(np.ones(ND, bool)), h1=r(~h2), h2=r(h2), lose=100 * (x < 0).mean(), run=bst, dd=dd, dr=bd, u=x.sum())
    base_w = {"UD4": 3, "UD2": 3, "PP5": 3, "SX5": 3}
    names = list(base_w); M = np.array([U[k][:, base_w[k]] for k in names]); C = np.corrcoef(M)
    print("P3CORR|names=" + ",".join(names) + "|" + "|".join(",".join(f"{v:+.2f}" for v in r) for r in C), flush=True)
    for k1, n1, k2, n2 in (("UD4", 3, "PP5", 3), ("UD4", 6, "PP5", 6), ("UD4", 3, "PP5", 6), ("UD4", 6, "PP5", 3), ("UD4", 3, "SX5", 3), ("UD2", 3, "PP5", 3)):
        a = U[k1][:, n1]; b = U[k2][:, n2]; m = (CN[k1][:, n1] > 0) & (CN[k2][:, n2] > 0)
        lose1 = a < 0; lose2 = b < 0
        print(f"P3PAIR|{k1}x{n1} vs {k2}x{n2}|corr all days={np.corrcoef(a,b)[0,1]:+.2f}|corr both-active={np.corrcoef(a[m],b[m])[0,1]:+.2f}|P({k2} loses|{k1} loses)={100*(lose1&lose2).sum()/max(lose1.sum(),1):.0f}%|P({k2} loses)={100*lose2.mean():.0f}%|both lose={100*(lose1&lose2).mean():.0f}%", flush=True)
    for k in SL:
        for a in range(1, NSMAX[k] + 1):
            m_ = met(U[k][:, a], CN[k][:, a], CN[k][:, a]); print(f"P3LAD|{k}|ns={a}|spd={m_['spd']:.1f}|ROI={m_['roi']:+.1f}|H1={m_['h1']:+.1f}|H2={m_['h2']:+.1f}|lose={m_['lose']:.0f}|run={m_['run']}|DD={m_['dd']:.0f}|dr={m_['dr']}|U={m_['u']:+.0f}", flush=True)
    grid = []
    for a in (0, 1, 2, 3, 4, 6, 8, 10):
        for b in (0, 2, 3, 4, 6):
            for c in (0, 1, 2, 3, 4, 6, 8, 10):
                for d in (0, 3, 6, 10):
                    for e in (0, 3, 6):
                        w = {"UD4": a, "UD2": b, "PP5": c, "SX5": d, "UD3": e}
                        if sum(w.values()) == 0 or (a == 0 and e > 0): continue
                        x, n, kk = comb(w); m_ = met(x, n, kk); grid.append((w, m_))
    print(f"P3GRID|n={len(grid)}", flush=True)
    bins = [(2, 3), (3, 4), (4, 5), (5, 6), (6, 8), (8, 10), (10, 14), (14, 20), (20, 40)]
    def fmt(w, m_): return f"UD4={w['UD4']} UD2={w['UD2']} UD3={w['UD3']} PP5={w['PP5']} SX5={w['SX5']}|spd={m_['spd']:.1f}|ROI={m_['roi']:+.1f}|H1={m_['h1']:+.1f}|H2={m_['h2']:+.1f}|lose={m_['lose']:.0f}|run={m_['run']}|DD={m_['dd']:.0f}|dr={m_['dr']}|U={m_['u']:+.0f}"
    FIN = []
    for lo, hi in bins:
        G = [(w, m_) for w, m_ in grid if lo <= m_["spd"] < hi]
        if not G: print(f"P3FRONT|spd[{lo},{hi})|none", flush=True); continue
        Gb = sorted([g for g in G if g[1]["h1"] > 0 and g[1]["h2"] > 0], key=lambda g: -g[1]["roi"])[:3]
        Gp = sorted([g for g in G if g[1]["roi"] > 0], key=lambda g: -g[1]["roi"])[:1]
        for lab, GG in (("bothH>0", Gb), ("ROI>0", Gp)):
            for w, m_ in GG: print(f"P3FRONT|spd[{lo},{hi})|{lab}|{fmt(w, m_)}", flush=True)
        if Gb: FIN.append(Gb[0][0])
        print(f"P3FRONT|spd[{lo},{hi})|n_combos={len(G)}|n_roi>0={sum(1 for g in G if g[1]['roi']>0)}|n_bothH>0={sum(1 for g in G if g[1]['h1']>0 and g[1]['h2']>0)}|n_roi>=25={sum(1 for g in G if g[1]['roi']>=25)}|best={max(g[1]['roi'] for g in G):+.1f}", flush=True)
    for lo, hi in bins:
        G = [g for g in grid if lo <= g[1]["spd"] < hi and g[1]["h1"] > 0]
        if not G: print(f"P3HOLD|spd[{lo},{hi})|no H1-positive combo", flush=True); continue
        w, m_ = max(G, key=lambda g: g[1]["h1"]); print(f"P3HOLD|spd[{lo},{hi})|chosen on H1 best|{fmt(w, m_)}", flush=True)
    FIXED = [{"UD4": 3}, {"UD4": 4}, {"UD4": 6}, {"UD4": 3, "UD3": 3}, {"UD4": 3, "PP5": 3}, {"UD4": 6, "PP5": 3}, {"UD4": 3, "UD2": 3}, {"UD4": 3, "UD2": 3, "PP5": 3}, {"UD4": 3, "UD2": 3, "PP5": 3, "SX5": 3},
             {"UD4": 6, "UD2": 3, "PP5": 6, "SX5": 6}, {"UD4": 10, "UD2": 6, "PP5": 10, "SX5": 10}, {"PP5": 3}, {"PP5": 6}, {"UD2": 3}]
    for w in FIN: FIXED.append(w)
    full = lambda w: {k: w.get(k, 0) for k in ("UD4", "UD2", "UD3", "PP5", "SX5")}
    sd = {k: float(np.std(U[k][:, max(1, NSMAX[k] // 2)] / max(1, NSMAX[k] // 2))) for k in NSMAX}
    def mc(x, H, S=4000, B=5):
        n = len(x); nb = -(-H // B); st = RNG.integers(0, n - B + 1, (S, nb)); ix = (st[:, :, None] + np.arange(B)[None, None, :]).reshape(S, -1)[:, :H]; v = x[ix]; cs = np.cumsum(v, 1)
        pmx = np.maximum(np.maximum.accumulate(np.concatenate([np.zeros((S, 1)), cs[:, :-1]], 1), 1), 0); dd = (np.maximum.accumulate(np.maximum(cs, 0), 1) - cs).max(1)
        ar = np.arange(H)[None, :]; lh = np.maximum.accumulate(np.where(cs > pmx + 1e-9, ar, -1), 1); dr = (ar - lh).max(1)
        run = np.zeros(S); bst = np.zeros(S)
        for t in range(H): run = np.where(v[:, t] < 0, run + 1, 0); bst = np.maximum(bst, run)
        q = lambda a, p: float(np.percentile(a, p))
        return dict(pp=100 * (cs[:, -1] > 0).mean(), med=q(cs[:, -1], 50), p5=q(cs[:, -1], 5), dd50=q(dd, 50), dd90=q(dd, 90), dd95=q(dd, 95), run90=q(bst, 90), dr50=q(dr, 50), dr90=q(dr, 90), lose=100 * (v < 0).mean())
    for w in FIXED:
        w = full(w); lab = " ".join(f"{k}x{v}" for k, v in w.items() if v)
        x, n, kk = comb(w); m_ = met(x, n, kk); xe, ne, ke = comb(w, True); me = met(xe, ne, ke)
        print(f"P3SET|{lab}|{fmt(w, m_).split('|', 1)[1]}|voidROI={me['roi']:+.1f}", flush=True)
        for H in (90, 180):
            r = mc(xe, H); print(f"P3MC|{lab}|H={H}|P(profit)={r['pp']:.0f}%|med={r['med']:+.0f}|p5={r['p5']:+.0f}|DD p50/p90/p95={r['dd50']:.0f}/{r['dd90']:.0f}/{r['dd95']:.0f}|losing-run p90={r['run90']:.0f}|drought p50/p90={r['dr50']:.0f}/{r['dr90']:.0f}|lose%={r['lose']:.0f}", flush=True)
        act = [k for k, v in w.items() if v]
        if len(act) > 1:
            inv = {k: 1 / sd[k] for k in act}; s0 = np.mean(list(inv.values())); stk = {k: inv.get(k, 1) / s0 for k in w}
            x2, n2, k2 = comb(w, False, stk); m2 = met(x2, n2, k2); xe2, _, _ = comb(w, True, stk)
            r = mc(xe2, 90); print(f"P3SIZED|{lab}|stakes=" + ",".join(f"{k}:{stk[k]:.2f}" for k in act) + f"|ROI={m2['roi']:+.1f}|H1={m2['h1']:+.1f}|H2={m2['h2']:+.1f}|DD={m2['dd']:.0f}|dr={m2['dr']}|MC90 DD p90={r['dd90']:.0f} P(profit)={r['pp']:.0f}%", flush=True)
print("DONE", MODE, flush=True)
