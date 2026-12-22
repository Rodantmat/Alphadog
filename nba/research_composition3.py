#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) composition round 3 (payout-aware fill sort). Derived from research_composition2.py. MODE: sort|cap|comp|live. Round 2 doc follows. MODE: wf | soft | port | side. Walk-forward pools: std (both seasons, in-sample rule),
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
    prox = (app == "slx"); dbapp = "underdog" if prox else app
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), score_roi, roi_floor from nba_research.legs_graded
      where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null and score_roi is not null and roi_floor is not null""", (dbapp,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, sr, rf in rows:
        s = s.lower()
        if (app in ('prizepicks', 'slx')) and lt != 'regular': continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if dbapp == 'underdog' and not prox else 1.0), pid, float(sr), float(rf)))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid, sr, rf) in enumerate(L[:7]):
            tg = tmm.get((pid, d))
            legs.append(dict(d=d, b=(s, p, lt), side=s, prop=p, rk=i + 1, hre=h, won=w, mm=mm, pid=pid, ev=h * mm, sr=sr, rf=rf, team=tg[0] if tg else None, game=tg[1] if tg else None))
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
_PC = {}
def pool(app, T, RK, pm):
    k = (app, T, RK, pm)
    if k not in _PC: _PC[k] = _pool(app, T, RK, pm)
    return _PC[k]
def _pool(app, T, RK, pm):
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
            flex = size >= 3 and not R.get("power"); teamcap = R.get("teamcap", 1); gamecap = R.get("gamecap", 9); pdist = R.get("pdist", 1)
            dteam = R.get("dteam", 99); dgame = R.get("dgame", 99); cap = R.get("cap", 2); share = R.get("share", 1)
            maxo = R.get("maxo", 99); maxu = R.get("maxu", 99); lt = R.get("lt", 0.0); lg = R.get("lg", 0.0)
            sk = R.get("sk", "hre"); static = sorted(C0, key=lambda x: -x[sk])
            for _ in range(ns):
                C = static if not (lt or lg) else sorted(C0, key=lambda x: -(x[sk] - lt * tc[x["team"]] - lg * gc[x["game"]]))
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
    cs = np.cumsum(x); pk = np.maximum.accumulate(cs); mdd = float((pk - cs).max()); run = bst = 0
    dr = bd = 0
    for i in range(len(cs)):
        dr = 0 if cs[i] >= pk[i] - 1e-9 and (i == 0 or cs[i] > pk[i - 1] + 1e-9) else dr + 1; bd = max(bd, dr)
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(days=len(ds), spd=n.mean(), roi=roi(np.ones(len(ds), bool)), r26=roi(m26), r27=roi(m27), lose=100 * (x < 0).mean(), run=bst, dd=mdd, drought=bd, worst=float(x.min()), units=x.sum(), ds=ds, x=x, n=n, nsl=n.sum())
RNG = np.random.default_rng(7)
CTX = {}; RUNID = os.environ.get("RUNID", "c3")
conn.execute("""create table if not exists nba_research.x_composition_res (run text, pm text, t double precision, rk int, nm text, rule text, spd double precision, nsl int, days int, roi double precision, roi_lo double precision, roi_hi double precision,
  r26 double precision, r27 double precision, lose double precision, runlen int, dd double precision, drought int, worst double precision, units double precision, du double precision, du_lo double precision, du_hi double precision, ts timestamptz default now())""")
conn.commit()
def show(tag, st, base=None):
    if not st: print(f"RES|{tag}|too few", flush=True); return
    x, n = st["x"], st["n"]; k = len(x); idx = RNG.integers(0, k, (1500, k)); r = 100 * x[idx].sum(1) / n[idx].sum(1); lo, hi = np.percentile(r, [5, 95])
    ex = ""; du = dlo = dhi = None
    if base is not None and base is not st:
        dm = dict(zip(base["ds"], base["x"])); dr = dict(zip(st["ds"], st["x"])); al = sorted(set(dm) | set(dr))
        diff = np.array([dr.get(d, 0.0) - dm.get(d, 0.0) for d in al]); i2 = RNG.integers(0, len(diff), (1500, len(diff))); m = diff[i2].mean(1)
        p = np.percentile(m, [5, 95]); ex = f"|dU/day={diff.mean():+.2f}[{p[0]:+.2f},{p[1]:+.2f}]"; du, dlo, dhi = float(diff.mean()), float(p[0]), float(p[1])
    print(f"RES|{tag}|nsl={st['nsl']}|d={st['days']}|spd={st['spd']:.1f}|ROI={st['roi']:+.1f}[{lo:+.0f},{hi:+.0f}]|r26={st['r26']:+.1f}|r27={st['r27']:+.1f}|lose%={st['lose']:.0f}|run={st['run']}|DD={st['dd']:.1f}|dr={st['drought']}|w={st['worst']:.0f}|U={st['units']:+.0f}{ex}", flush=True)
    if CTX:
        try:
            conn.execute("insert into nba_research.x_composition_res (run,pm,t,rk,nm,rule,spd,nsl,days,roi,roi_lo,roi_hi,r26,r27,lose,runlen,dd,drought,worst,units,du,du_lo,du_hi) values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
              (RUNID, CTX["pm"], CTX["T"], CTX["RK"], CTX["nm"], CTX["rule"], float(st["spd"]), int(st["nsl"]), int(st["days"]), float(st["roi"]), float(lo), float(hi), float(st["r26"]), float(st["r27"]), float(st["lose"]), int(st["run"]), float(st["dd"]), int(st["drought"]), float(st["worst"]), float(st["units"]), du, dlo, dhi)); conn.commit()
        except Exception as e: print("INSERT_ERR", e, flush=True); conn.rollback()
def one(app, price, T, RK, pm, size, ns, R): 
    day, nq = pool(app, T, RK, pm); return stats(build(day, [(price, size, ns, R)])), nq
A, B2, SX = "underdog", "prizepicks", "slx"
STR = {"UD2x3": (A, "UD", 2, 3, {}), "UD4x3": (A, "UD", 4, 3, {}), "UD4x6": (A, "UD", 4, 6, {}), "UD3x4": (A, "UD", 3, 4, {}),
       "PP5x3": (B2, "PP", 5, 3, {}), "PP5x6": (B2, "PP", 5, 6, {}), "PP4x4": (B2, "PP", 4, 4, {}),
       "SX3Px3": (SX, "PP", 3, 3, {"power": 1}), "SX5Fx3": (SX, "PP", 5, 3, {}), "SX4Fx4": (SX, "PP", 4, 4, {})}
def run(nm, T, RK, pm, R=None, base=None, tag=""):
    parts = nm.split("+"); cfgs = []
    for p in parts:
        app, price, size, ns, R0 = STR[p]; R2 = dict(R0); R2.update(R or {}); cfgs.append((price, size, ns, R2))
    CTX.update(pm=pm, T=T, RK=RK, nm=nm, rule=str(R or {}))
    day, nq = pool(STR[parts[0]][0], T, RK, pm); st = stats(build(day, cfgs))
    show(f"{tag}{pm}|T{T}RK{RK}|{nm}|{R or {}}", st, base); return st
MODE = os.environ.get("MODE", "sort"); STRS = os.environ.get("STRS", "UD2x3,UD4x3,UD4x6").split(",")
SK = os.environ.get("SK", "ev"); TS = [float(x) for x in os.environ.get("TS", ".52,.535,.54,.55").split(",")]; RKS = [int(x) for x in os.environ.get("RKS", "3,4,5,7").split(",")]
if MODE == "sort":
    for pm in PMS:
        for nm in STRS:
            for T in TS:
                for RK in RKS:
                    base = run(nm, T, RK, pm, {"sk": "hre"})
                    for sk in ("ev", "sr", "rf"): run(nm, T, RK, pm, {"sk": sk}, base)
elif MODE == "cap":
    CAPS = [{}, {"dgame": 3}, {"dgame": 4}, {"dgame": 5}, {"dgame": 6}, {"dteam": 2}, {"dteam": 3}, {"dteam": 4}, {"dgame": 4, "dteam": 3}, {"dgame": 4, "dteam": 2}, {"dgame": 5, "dteam": 3}, {"teamcap": 2}, {"gamecap": 2}, {"dgame": 3, "dteam": 2}]
    for pm in PMS:
        for nm in STRS:
            for T in TS:
                for RK in RKS:
                    base = run(nm, T, RK, pm, {"sk": SK})
                    for c in CAPS[1:]: run(nm, T, RK, pm, dict(c, sk=SK), base)
elif MODE == "comp":
    RULES = [{}, {"pdist": 2}, {"pdist": 3}, {"pdist": 4}, {"maxo": 0}, {"maxo": 1}, {"maxo": 2, "maxu": 2}, {"maxu": 1}, {"maxu": 2}, {"maxu": 3}, {"maxo": 3}, {"maxo": 2},
             {"pdist": 3, "dgame": 4}, {"maxo": 2, "pdist": 3}, {"maxo": 1, "maxu": 3}]
    for pm in PMS:
        for nm in STRS:
            for T in TS:
                for RK in RKS:
                    base = run(nm, T, RK, pm, {"sk": SK})
                    for c in RULES[1:]:
                        if "pdist" in c and c["pdist"] > STR[nm][2]: continue
                        run(nm, T, RK, pm, dict(c, sk=SK), base)
elif MODE == "live":
    # per-app honest (roll) numbers: base vs caps; env LIVE="nm:sk:T:RK;..." 
    for spec in os.environ["LIVE"].split(","):
        nm, sk, T, RK = spec.split(":"); T = float(T); RK = int(RK)
        for pm in PMS:
            base = run(nm, T, RK, pm, {"sk": sk}, tag="LIVE|")
            for c in [{"dgame": 6}, {"dgame": 5}, {"dgame": 4}, {"dgame": 3}, {"dteam": 4}, {"dteam": 3}, {"dteam": 2}, {"dgame": 4, "dteam": 3}, {"dgame": 5, "dteam": 3}, {"dgame": 3, "dteam": 2}]:
                run(nm, T, RK, pm, dict(c, sk=sk), base, tag="LIVE|")
