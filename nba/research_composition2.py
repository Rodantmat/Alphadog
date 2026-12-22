#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 2. MODE: wf | soft | port | side. Walk-forward pools: std (both seasons, in-sample rule),
wf1 (qualify 25/26 only, test 26/27), roll (expanding, qualify on data < month start, test months 2026-01..).
Env: MODE, PMS (comma list of std,wf1,roll), N1,N2."""
import os, datetime as dt, collections
import numpy as np, psycopg
D = dt.date.fromisoformat
MODE = os.environ.get("MODE", "wf"); PMS = os.environ.get("PMS", "wf1,roll,std").split(",")
N1 = int(os.environ.get("N1", "60")); N2 = int(os.environ.get("N2", "15"))
S2 = D("2026-07-01"); S1 = D("2025-07-01")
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
conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
tmm = {}
for p_, g_, t_, m_ in conn.execute("select distinct on (player_id, game_date) replace(player_id,'nba_',''), game_date, team_id, matchup from nba_stats.player_game_log where game_date>=date '2025-07-01' order by player_id, game_date"):
    a = m_.replace(" vs. ", " @ ").split(" @ "); tmm[(p_, g_)] = (t_, str(g_) + "".join(sorted(a)))
def load(app):
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
      where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows:
        s = s.lower()
        if app == 'prizepicks' and lt != 'regular': continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if app == 'underdog' else 1.0), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:7]):
            tg = tmm.get((pid, d))
            legs.append(dict(d=d, b=(s, p, lt), side=s, prop=p, rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tg[0] if tg else None, game=tg[1] if tg else None))
    return legs
DATA = {}
def getlegs(app):
    if app not in DATA:
        L = load(app); DATA[app] = (L, {}, collections.defaultdict(list))
        for l in L: DATA[app][2][(l["d"].year, l["d"].month)].append(l)
    return DATA[app]
def cumwin(app, lo, hi, RK):
    L, cache, _ = getlegs(app); k = (lo, hi)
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
BIG = D("2100-01-01")
def qbuckets(app, T, RK, pm, hi=None):
    if pm == "std":
        c1 = cumwin(app, S1, S2, RK); c2 = cumwin(app, S2, BIG, RK); q = {}
        for (b, r), (n, sm) in c1.items():
            n2, s2 = c2.get((b, r), (0, 0))
            if n >= N1 and n2 >= N2 and sm / n >= T and s2 / n2 >= T: q[b] = max(q.get(b, 0), r)
        return q
    c = cumwin(app, S1, S2 if pm == "wf1" else hi, RK); q = {}
    for (b, r), (n, sm) in c.items():
        if n >= N1 and sm / n >= T: q[b] = max(q.get(b, 0), r)
    return q
def pool(app, T, RK, pm):
    L, _, bym = getlegs(app); day = collections.defaultdict(list); nq = []
    def add(legs_, q):
        for l in legs_:
            if l["team"] is not None and l["b"] in q and l["rk"] <= q[l["b"]]: day[l["d"]].append(l)
    if pm == "std": q = qbuckets(app, T, RK, pm); nq.append(q); add(L, q)
    elif pm == "wf1": q = qbuckets(app, T, RK, pm); nq.append(q); add([l for l in L if l["d"] >= S2], q)
    else:
        for (y, m) in sorted(bym):
            lo = D(f"{y}-{m:02d}-01")
            if lo < D("2026-01-01"): continue
            q = qbuckets(app, T, RK, pm, lo); nq.append(q); add(bym[(y, m)], q)
    return day, nq
def build(day, configs, price_default="UD"):
    """configs: list of (price,size,ns,R). Shared per-day state across configs (cross-config overlap enforced). returns list (d,u,ci)."""
    res = []
    for d in sorted(day):
        C0 = day[d]; pc = {}; slips = []; tc = collections.Counter(); gc = collections.Counter()
        for ci, (price, size, ns, R) in enumerate(configs):
            flex = size >= 3; teamcap = R.get("teamcap", 1); gamecap = R.get("gamecap", 9); pdist = R.get("pdist", 1)
            dteam = R.get("dteam", 99); dgame = R.get("dgame", 99); cap = R.get("cap", 2); share = R.get("share", 1)
            maxo = R.get("maxo", 99); maxu = R.get("maxu", 99); lt = R.get("lt", 0.0); lg = R.get("lg", 0.0)
            static = sorted(C0, key=lambda x: -x["hre"])
            for _ in range(ns):
                C = static if not (lt or lg) else sorted(C0, key=lambda x: -(x["hre"] - lt * tc[x["team"]] - lg * gc[x["game"]]))
                cur = []; ps = set(); tcs = collections.Counter(); gcs = collections.Counter(); sc = collections.Counter(); props = set()
                for c in C:
                    if len(cur) == size: break
                    if c["pid"] in ps or pc.get(c["pid"], 0) >= cap: continue
                    if tcs[c["team"]] >= teamcap or gcs[c["game"]] >= gamecap: continue
                    if tc[c["team"]] >= dteam or gc[c["game"]] >= dgame: continue
                    if any(len((ps | {c["pid"]}) & u) > share for u in slips): continue
                    if c["side"] == "over" and sc["over"] >= maxo: continue
                    if c["side"] == "under" and sc["under"] >= maxu: continue
                    last = len(cur) == size - 1
                    if pdist > 1 and last and len(props | {c["prop"]}) < min(pdist, size): continue
                    if pdist > 1 and c["prop"] in props and len(props) < min(pdist, size) and (size - len(cur)) <= (min(pdist, size) - len(props)): continue
                    cur.append(c); ps.add(c["pid"]); tcs[c["team"]] += 1; gcs[c["game"]] += 1; sc[c["side"]] += 1; props.add(c["prop"])
                if len(cur) < size: break
                slips.append(ps); res.append((d, pay(price, size, flex, cur) - 1.0, ci))
                for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1; tc[c["team"]] += 1; gc[c["game"]] += 1
    return res
def stats(res):
    if len(res) < 20: return None
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for r in res: dd[r[0]] += r[1]; cnt[r[0]] += 1
    ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    m27 = np.array([d >= S2 for d in ds]); m26 = ~m27
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(days=len(ds), spd=n.mean(), roi=roi(np.ones(len(ds), bool)), r26=roi(m26), r27=roi(m27), lose=100 * (x < 0).mean(), run=bst, dd=mdd, units=x.sum(), ds=ds, x=x, n=n, nsl=n.sum())
RNG = np.random.default_rng(7)
def show(tag, st, base=None):
    if not st: print(f"RES|{tag}|too few", flush=True); return
    x, n = st["x"], st["n"]; k = len(x); idx = RNG.integers(0, k, (1500, k)); r = 100 * x[idx].sum(1) / n[idx].sum(1); lo, hi = np.percentile(r, [5, 95])
    ex = ""
    if base is not None and base is not st:
        dm = dict(zip(base["ds"], base["x"])); dr = dict(zip(st["ds"], st["x"])); al = sorted(set(dm) | set(dr))
        diff = np.array([dr.get(d, 0.0) - dm.get(d, 0.0) for d in al]); i2 = RNG.integers(0, len(diff), (1500, len(diff))); m = diff[i2].mean(1)
        p = np.percentile(m, [5, 95]); ex = f"|dU/day={diff.mean():+.2f}[{p[0]:+.2f},{p[1]:+.2f}]"
    print(f"RES|{tag}|nsl={st['nsl']}|d={st['days']}|spd={st['spd']:.1f}|ROI={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|r26={st['r26']:+.1f}|r27={st['r27']:+.1f}|lose%={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|U={st['units']:+.0f}{ex}", flush=True)
def one(app, price, T, RK, pm, size, ns, R): 
    day, nq = pool(app, T, RK, pm); return stats(build(day, [(price, size, ns, R)])), nq
A, B2 = "underdog", "prizepicks"
if MODE == "wf":
    for pm in PMS:
        for T in (.52, .53, .535, .54, .55, .56):
            for RK in (3, 4, 5, 6, 7):
                day, nq = pool(A, T, RK, pm)
                nb = np.mean([len(q) for q in nq]); no = np.mean([sum(1 for b in q if b[0] == "over") for q in nq])
                base = stats(build(day, [("UD", 4, 6, {})])); tag = f"{pm}|T={T}|RK={RK}|qb={nb:.0f}(over {no:.0f})"
                show(tag + "|UD4base", base)
                show(tag + "|UD4_2U2O", stats(build(day, [("UD", 4, 6, {"maxo": 2, "maxu": 2})])), base)
                show(tag + "|UD4_2U2O_share2", stats(build(day, [("UD", 4, 6, {"maxo": 2, "maxu": 2, "share": 2})])), base)
elif MODE == "soft":
    SETS = [("UD4", A, "UD", 4, 6), ("UD2", A, "UD", 2, 3), ("PP5", B2, "PP", 5, 6)]
    for pm in PMS:
        for nm, app, price, size, ns in SETS:
            day, nq = pool(app, .535, 4, pm); base = stats(build(day, [(price, size, ns, {})])); show(f"{pm}|{nm}|BASE", base)
            for R in [{"dteam": 1}, {"dteam": 2}, {"dteam": 3}, {"dgame": 3}, {"dgame": 4}] + [{"lt": v} for v in (.005, .01, .02, .04, .08)] + [{"lg": v} for v in (.005, .01, .02, .04, .08)] + [{"lt": v, "lg": v} for v in (.01, .02, .04)] + [{"lt": .02, "lg": .01, "dteam": 3}]:
                show(f"{pm}|{nm}|{R}", stats(build(day, [(price, size, ns, R)])), base)
elif MODE == "side":
    for pm in PMS:
        for (T, RK) in ((.535, 4), (.54, 5)):
            for nm, app, price, size, ns in (("UD4", A, "UD", 4, 6), ("UD2", A, "UD", 2, 3), ("UD3", A, "UD", 3, 4), ("PP5", B2, "PP", 5, 6)):
                day, nq = pool(app, T, RK, pm); base = stats(build(day, [(price, size, ns, {})])); show(f"{pm}|T{T}RK{RK}|{nm}|BASE", base)
                for o in range(0, size + 1):
                    show(f"{pm}|T{T}RK{RK}|{nm}|{size-o}U{o}O", stats(build(day, [(price, size, ns, {"maxo": o, "maxu": size - o})])), base)
                for pd in (2, 3, 4):
                    if pd <= size: show(f"{pm}|T{T}RK{RK}|{nm}|pdist{pd}", stats(build(day, [(price, size, ns, {"pdist": pd})])), base)
                if size == 4:
                    for pd in (2, 3): show(f"{pm}|T{T}RK{RK}|{nm}|2U2O+pdist{pd}", stats(build(day, [(price, size, ns, {"maxo": 2, "maxu": 2, "pdist": pd})])), base)
elif MODE == "port":
    for pm in PMS:
        for (T, RK) in ((.535, 4), (.54, 5)):
            dU, _ = pool(A, T, RK, pm); dP, _ = pool(B2, T, RK, pm); t = f"{pm}|T{T}RK{RK}"
            u = lambda s, R={}, n=None: ("UD", s, n, R)
            def sep(day, cfgs):  # independent (no cross-config overlap)
                r = []
                for c in cfgs: r += build(day, [c])
                return r
            ud4, ud2, ud3 = ("UD", 4, 6, {}), ("UD", 2, 3, {}), ("UD", 3, 3, {})
            ud4s = ("UD", 4, 6, {"maxo": 2, "maxu": 2}); ud4s3 = ("UD", 4, 3, {"maxo": 2, "maxu": 2})
            b = stats(sep(dU, [ud4, ud2])); show(f"{t}|UD|UD4x6+UD2x3 SEP(no overlap)", b)
            show(f"{t}|UD|UD4x6 alone", stats(build(dU, [ud4])), b); show(f"{t}|UD|UD2x3 alone", stats(build(dU, [ud2])), b)
            show(f"{t}|UD|UD4x6>UD2x3 SHARED", stats(build(dU, [ud4, ud2])), b); show(f"{t}|UD|UD2x3>UD4x6 SHARED", stats(build(dU, [ud2, ud4])), b)
            show(f"{t}|UD|UD2x3>UD4_2U2Ox6 SHARED", stats(build(dU, [ud2, ud4s])), b); show(f"{t}|UD|UD4_2U2Ox6>UD2x3 SHARED", stats(build(dU, [ud4s, ud2])), b)
            show(f"{t}|UD|UD2x3>UD4_2U2Ox3>UD4x6 SHARED", stats(build(dU, [ud2, ud4s3, ud4])), b)
            show(f"{t}|UD|UD2x3>UD3x3>UD4x6 SHARED", stats(build(dU, [ud2, ud3, ud4])), b)
            show(f"{t}|UD|UD4x6 dteam3 > UD2x3", stats(build(dU, [("UD", 4, 6, {"dteam": 3}), ud2])), b)
            pp5 = lambda n, R={}: ("PP", 5, n, R); pb = stats(build(dP, [pp5(6)])); show(f"{t}|PP|PP5x6 alone", pb)
            for n in (2, 3, 4): show(f"{t}|PP|PP5x{n} alone", stats(build(dP, [pp5(n)])), pb)
            show(f"{t}|PP|PP5x4 dteam2", stats(build(dP, [pp5(4, {"dteam": 2})])), pb); show(f"{t}|PP|PP5x6 dteam2", stats(build(dP, [pp5(6, {"dteam": 2})])), pb)
            show(f"{t}|PP|PP5x3>PP4x2 SHARED", stats(build(dP, [pp5(3), ("PP", 4, 2, {})])), pb); show(f"{t}|PP|PP5x3>PP3x2 SHARED", stats(build(dP, [pp5(3), ("PP", 3, 2, {})])), pb)
            # cross-app combined (UD + PP separate apps -> independent players)
            for nmU, cU in (("UD4x6+UD2x3 SEP", None), ("UD4x6>UD2x3 SH", [ud4, ud2]), ("UD2x3>UD4_2U2Ox6 SH", [ud2, ud4s])):
                ru = sep(dU, [ud4, ud2]) if cU is None else build(dU, cU)
                for nmP, cP in (("PP5x6", [pp5(6)]), ("PP5x4", [pp5(4)]), ("PP5x3", [pp5(3)]), ("PP5x3>PP3x2", [pp5(3), ("PP", 3, 2, {})])):
                    rp = build(dP, cP); cb = stats(ru + rp)
                    show(f"{t}|COMB|{nmU} + {nmP}", cb, b)
