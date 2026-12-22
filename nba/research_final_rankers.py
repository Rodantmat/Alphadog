#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) front ROI round 3: COMBINED ranker walk-forward (pre-registered), all apps.
Pool method (live builder): bucket (side,prop,line_type) qualifies at loosest rank r<=RK by hit_rate_est when avg(won*mm)>=T in 25/26 and 26/27 (only data BEFORE each test block).
Candidates = legs of qualified buckets with hre-rank <= qualified rank + EXT, sorted by RANKER, greedy slips (distinct player+team, player cap 2/day, share<=1).
RANKERS (pre-registered, fixed settings, no tuning): hre | ev=hre*mm | sr=score_roi | rf=roi_floor | tr=hre*exp(5*(bl-.5)) | evtr=ev*exp(5*(bl-.5)) | ens=mean pct-rank of (sr,rf,evtr) inside the day's candidate list
bl = Bayes-shrunk L10 trailing win rate: (t10*n10+1.5)/(n10+3), t10 = mean over the previous 10 board-days of the daily mean win of (player,prop,side,line_type); no same-day leakage.
Env: TASK=1 grid UD | 2 EXT sweep | 3 PP/Betr proxy + Sleeper/Fliff | 4 UD combined UD2>UD4 (+mixed) ; WARM=100 ; RANKERS=... ; EXT=0 ; SETS=...
Output lines: R|label|... and PAIR|."""
import os, datetime as dt, collections, math
import numpy as np, psycopg
D = dt.date.fromisoformat; E = os.environ.get
TASKS = E("TASK", "1").split(","); WARM = int(E("WARM", "100")); EXT = int(E("EXT", "0"))
RK_ALL = E("RANKERS", "hre,ev,sr,rf,tr,evtr,ens").split(",")
CAP, SHARE, N1, N2 = 2, 1, 60, 15
SPLIT = D("2026-07-01"); START = D("2025-07-01")
FLEXUD = {3: {3: 3.25, 2: 1.09}, 4: {4: 7.2, 3: 1.5}, 5: {5: 10.0, 4: 2.5}, 6: {6: 25.0, 5: 2.6, 4: 0.25}}
PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
BETR = {2: 3.0, 3: 6.0, 4: 10.0}
SETDEF = {
 "UD2": dict(size=2, kind="UDS", ns=3, T=.54, RK=5, U="UD", grp="UD"),
 "UD3": dict(size=3, kind="UDF", ns=6, T=.535, RK=4, U="UD", grp="UD"),
 "UD4": dict(size=4, kind="UDF", ns=6, T=.535, RK=4, U="UD", grp="UD"),
 "UD5": dict(size=5, kind="UDF", ns=6, T=.535, RK=4, U="UD", grp="UD"),
 "PP4": dict(size=4, kind="PPF", ns=6, T=.54, RK=5, U="PP", grp="PP"),
 "PP5": dict(size=5, kind="PPF", ns=6, T=.54, RK=5, U="PP", grp="PP"),
 "PP6": dict(size=6, kind="PPF", ns=6, T=.54, RK=5, U="PP", grp="PP"),
 "BT2": dict(size=2, kind="BET", ns=3, T=.54, RK=5, U="PP", grp="BT"),
 "BT3": dict(size=3, kind="BET", ns=3, T=.54, RK=5, U="PP", grp="BT"),
 "SL5": dict(size=5, kind="PPF", ns=10, T=.53, RK=7, U="UD", grp="SL", mode="der", app="sleeper"),
 "FL5": dict(size=5, kind="PPF", ns=10, T=.53, RK=7, U="UD", grp="FL", mode="der", app="fliff"),
 "PP3": dict(size=3, kind="PPF", ns=6, T=.54, RK=5, U="PP", grp="PP"),
 "SLM2": dict(size=2, kind="PROD", ns=3, T=1.03, RK=5, U="SLB", grp="SLM", mode="ownm", app="sleeper"),
 "SLM3": dict(size=3, kind="PROD", ns=3, T=1.03, RK=5, U="SLB", grp="SLM", mode="ownm", app="sleeper"),
 "FLM2": dict(size=2, kind="PROD", ns=3, T=1.03, RK=5, U="FLB", grp="FLM", mode="ownm", app="fliff"),
 "FLM3": dict(size=3, kind="PROD", ns=3, T=1.03, RK=5, U="FLB", grp="FLM", mode="ownm", app="fliff"),
 "SLO": dict(size=5, kind="PPF", ns=10, T=.54, RK=5, U="SLB", grp="SLO", mode="own", app="sleeper"),
 "FLO": dict(size=5, kind="PPF", ns=10, T=.54, RK=5, U="FLB", grp="FLO", mode="own", app="fliff"),
}
def pay(sd, legs):
    n = sd["size"]; h = int(sum(l["won"] for l in legs)); k = sd["kind"]
    if k == "PPF": return PPF[n].get(h, 0.0)
    if k == "BET": return BETR[n] if h == n else 0.0
    if k == "PROD": return float(np.prod([l["mu"] for l in legs])) if h == n else 0.0
    mmall = float(np.prod([l["mm"] for l in legs])); mmw = float(np.prod([l["mm"] for l in legs if l["won"]]))
    if k == "UDS": return 3.5 * mmall if h == n else 0.0
    t = FLEXUD[n]
    if h == n: return t[n] * mmall
    return t.get(h, 0.0) * mmw
def season(d): return 1 if d >= SPLIT else 0
def shr(t, n): return 0.5 if not n or t is None else (t * n + 1.5) / (n + 3)
LEGS = {"UD": [], "PP": [], "SLB": [], "FLB": []}; BYDAY = {k: collections.defaultdict(list) for k in LEGS}
OWN = {"sleeper": {}, "fliff": {}}; BDAYS = {"sleeper": set(), "fliff": set()}
def load():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-06-01' order by 1,2"): tmm[(p_, g_)] = t_
    TRDEF = E("TRDEF", "daily")
    base = """with b as (select app, replace(player_id,'nba_','') pid, prop, side, line_type, game_date, won, mult, hit_rate_est h, score_roi sr, roi_floor rf
        from nba_research.legs_graded where app in ('underdog','prizepicks','sleeper','fliff') and (app='underdog' or line_type='regular')
        and hit_rate_est is not null and won is not null and mult is not null and game_date>=date '2025-05-01')"""
    if TRDEF == "daily":
        q = base + """, dly as (select app,pid,prop,side,line_type,game_date, avg(won) w from b group by 1,2,3,4,5,6),
      tr as (select app,pid,prop,side,line_type,game_date,
        avg(w) over (partition by app,pid,prop,side,line_type order by game_date rows between 10 preceding and 1 preceding) t10,
        count(*) over (partition by app,pid,prop,side,line_type order by game_date rows between 10 preceding and 1 preceding) n10 from dly)
      select b.app,b.game_date,b.side,b.prop,b.line_type,b.won,b.mult,b.h,b.sr,b.rf,b.pid,tr.t10,tr.n10 from b join tr using (app,pid,prop,side,line_type,game_date) where b.game_date>=date '2025-06-01'"""
    else:  # round-2 definition: last 10 ROWS (same-day rows of other lines can leak)
        q = base + """, tr as (select app,pid,prop,side,line_type,game_date,won,mult,h,sr,rf,
        avg(won) over (partition by app,pid,prop,side,line_type order by game_date rows between 10 preceding and 1 preceding) t10,
        count(*) over (partition by app,pid,prop,side,line_type order by game_date rows between 10 preceding and 1 preceding) n10 from b)
      select app,game_date,side,prop,line_type,won,mult,h,sr,rf,pid,t10,n10 from tr where game_date>=date '2025-06-01'"""
    by = collections.defaultdict(list); f = lambda x: None if x is None else float(x)
    for app, d, s, p, lt, w, mult, h, sr, rf, pid, t10, n10 in conn.execute(q):
        if app in ("sleeper", "fliff"): OWN[app][(d, pid, p, s)] = (float(w), f(sr), f(rf), float(h), float(mult)); BDAYS[app].add(d)
        U = {"underdog": "UD", "prizepicks": "PP", "sleeper": "SLB", "fliff": "FLB"}[app]
        mm = float(mult) / 1.7857 if app == "underdog" else 1.0; mu = float(mult)
        by[(U, d, s, p, lt)].append(dict(U=U, d=d, lt=lt, b=(s, p, lt), won=float(w), mm=mm, mu=mu, hre=float(h), sroi=f(sr) or 0.0, rfl=f(rf) or 0.0, pid=pid, bl=shr(f(t10), int(n10 or 0)), team=tmm.get((pid, d))))
    for k, L in by.items():
        L.sort(key=lambda x: -x["hre"])
        for i, l in enumerate(L[:10]):
            l["rk"] = i + 1; LEGS[k[0]].append(l)
            if l["team"] is not None: BYDAY[k[0]][l["d"]].append(l)
    print("LOAD|" + "|".join(f"{k}={len(v)}" for k, v in LEGS.items()) + f"|sl_days={len(BDAYS['sleeper'])}|fl_days={len(BDAYS['fliff'])}", flush=True)
QC = {}
def qualify(U, upto, T, RK, reg=False):
    key = (U, upto, T, RK, reg)
    if key in QC: return QC[key]
    agg = collections.defaultdict(lambda: [0, 0.0]); kc = season(upto) if upto < D("2099-01-01") else 1
    for l in LEGS[U]:
        if l["d"] >= upto or l["d"] < START or l["rk"] > RK or (reg and l["lt"] != "regular"): continue
        k = season(l["d"])
        for r in range(l["rk"], RK + 1):
            a = agg[(l["b"], r, k)]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qb = {}
    for b in {k[0] for k in agg}:
        for r in range(1, RK + 1):
            a0 = agg.get((b, r, 0), [0, 0.0]); a1 = agg.get((b, r, 1), [0, 0.0]); n = a0[0] + a1[0]
            if n < N1 or (a0[1] + a1[1]) / n < T: continue
            if a0[0] >= N1 and a0[1] / a0[0] < T: continue
            if a1[0] >= N2 and a1[1] / a1[0] < T: continue
            qb[b] = max(qb.get(b, 0), r)
    QC[key] = qb; return qb
def qualify_own(U, upto, T, RK, nmin=40, useu=False):
    key = ("own", U, upto, T, RK, useu)
    if key in QC: return QC[key]
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in LEGS[U]:
        if l["d"] >= upto or l["rk"] > RK: continue
        for r in range(l["rk"], RK + 1): a = agg[(l["b"], r)]; a[0] += 1; a[1] += l["won"] * (l["mu"] if useu else 1.0)
    qb = {}
    for (b, r), a in agg.items():
        if a[0] >= nmin and a[1] / a[0] >= T: qb[b] = max(qb.get(b, 0), r)
    QC[key] = qb; return qb
def pct(v):
    o = np.argsort(np.argsort(v)); return o / max(len(v) - 1, 1)
def order(c, rk):
    if not c: return c
    if rk == "hre": key = [x["hre"] for x in c]
    elif rk == "ohre": key = [x.get("ohre", x["hre"]) for x in c]
    elif rk == "ev": key = [x["hre"] * x["mm"] for x in c]
    elif rk == "sr": key = [x["sroi"] for x in c]
    elif rk == "rf": key = [x["rfl"] for x in c]
    elif rk == "tr": key = [x["hre"] * math.exp(5 * (x["bl"] - .5)) for x in c]
    elif rk == "evtr": key = [x["hre"] * x["mm"] * math.exp(5 * (x["bl"] - .5)) for x in c]
    elif rk == "ens":
        a = pct(np.array([x["sroi"] for x in c])); b = pct(np.array([x["rfl"] for x in c])); e = pct(np.array([x["hre"] * x["mm"] * math.exp(5 * (x["bl"] - .5)) for x in c])); key = list(a + b + e)
    elif rk == "ens2":  # no stored columns: ev + trailing only
        key = [x["hre"] * x["mm"] * math.exp(5 * (x["bl"] - .5)) for x in c]
    else: raise ValueError(rk)
    return [c[i] for i in sorted(range(len(c)), key=lambda i: -key[i])]
def build(c, sd, used, pc):
    out = []
    for _ in range(sd["ns"]):
        cur = []; ts = set(); ps = set()
        for x in c:
            if len(cur) == sd["size"]: break
            if x["team"] in ts or x["pid"] in ps or pc.get(x["pid"], 0) >= CAP: continue
            if any(len((ps | {x["pid"]}) & u) > SHARE for u in used): continue
            cur.append(x); ts.add(x["team"]); ps.add(x["pid"])
        if len(cur) < sd["size"]: break
        used.append(ps); out.append(pay(sd, cur) - 1.0)
        for x in cur: pc[x["pid"]] = pc.get(x["pid"], 0) + 1
    return out
def cands(d, nm, upto, ext):
    sd = SETDEF[nm]; mode = sd.get("mode", "pool"); U = sd["U"]
    if mode in ("own", "ownm"):
        qb = qualify_own(U, upto, sd["T"], sd["RK"], 40, mode == "ownm")
        c = [l for l in BYDAY[U].get(d, []) if l["b"] in qb and l["rk"] <= min(qb[l["b"]] + ext, 10)]
        return [dict(l, mm=l["mu"]) for l in c] if mode == "ownm" else c
    qb = qualify(U, upto, sd["T"], sd["RK"], mode == "der")
    c = [l for l in BYDAY[U].get(d, []) if l["b"] in qb and l["rk"] <= min(qb[l["b"]] + ext, 10) and (mode != "der" or l["lt"] == "regular")]
    if mode == "der":
        own = OWN[sd["app"]]; out = []
        for l in c:
            o = own.get((d, l["pid"], l["b"][1], l["b"][0]))
            if o: out.append(dict(l, won=o[0], sroi=o[1] or 0.0, rfl=o[2] or 0.0, ohre=o[3], mm=1.0))
        return out
    return c
def sim_day(d, names, upto, R, ext):
    st = {}; res = {}
    for nm in names:
        g = SETDEF[nm]["grp"]; used, pc = st.setdefault(g, ([], {}))
        res[nm] = build(order(cands(d, nm, upto, ext), R[nm] if isinstance(R, dict) else R), SETDEF[nm], used, pc)
    return res
def blocks(days, kind, warm):
    ds = sorted(days)
    if kind == "W":  # weekly after warm days (own boards)
        out = []; i = warm
        while i < len(ds): out.append((ds[i], ds[i:i + 7])); i += 7
        return out
    start = ds[warm] if kind == "M" else ds[0]; bl = [start]; m = dt.date(start.year, start.month, 1)
    while True:
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
        if m > ds[-1]: break
        bl.append(m)
    return [(b, [d for d in ds if b <= d < (bl[i + 1] if i + 1 < len(bl) else dt.date(2100, 1, 1))]) for i, b in enumerate(bl)]
def daylist(U, names):
    if any(SETDEF[n].get("mode") in ("der", "own", "ownm") for n in names):
        app = SETDEF[names[0]]["app"]; base = sorted(d for d in BDAYS[app] if d in BYDAY["UD"] or SETDEF[names[0]]["mode"] in ("own", "ownm"))
        return base
    return sorted(d for d in BYDAY[SETDEF[names[0]]["U"]] if d >= D("2025-10-01"))
def wf_run(names, R, ext, warm):
    mode = SETDEF[names[0]].get("mode", "pool")
    days = daylist(None, names)
    kind = "M" if mode == "pool" else ("M0" if mode == "der" else "W")
    wm = warm if mode == "pool" else 20
    rows = collections.defaultdict(list)
    for b, ds in blocks(days, kind, wm):
        for d in ds:
            r = sim_day(d, names, b, R, ext)
            for nm in names: rows[nm].append((d, r[nm]))
            rows["ALL"].append((d, [x for nm in names for x in r[nm]]))
    return rows
def fix_run(names, R, ext):
    days = daylist(None, names); rows = collections.defaultdict(list)
    for d in days:
        r = sim_day(d, names, D("2100-01-01"), R, ext)
        for nm in names: rows[nm].append((d, r[nm]))
        rows["ALL"].append((d, [x for nm in names for x in r[nm]]))
    return rows
def stats(label, rows):
    rows = [(d, p) for d, p in rows if p]; n = sum(len(p) for _, p in rows)
    if n < 15: print(f"R|{label}|too few"); return None
    x = np.array([sum(p) for _, p in rows]); c = np.array([len(p) for _, p in rows]); ds = [d for d, _ in rows]
    m27 = np.array([d >= SPLIT for d in ds]); m26 = ~m27
    def roi(m): return (100 * x[m].sum() / c[m].sum()) if c[m].sum() else float("nan")
    cs = np.cumsum(x); hw = np.maximum.accumulate(cs); mdd = float((hw - cs).max()); run = bst = 0
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    dr = cur = 0; best = -1e9
    for i, v in enumerate(cs):
        if v > best + 1e-9: best = v; cur = 0
        else: cur += 1
        dr = max(dr, cur)
    mon = collections.defaultdict(float)
    for d, v in zip(ds, x): mon[(d.year, d.month)] += v
    pm = sum(1 for v in mon.values() if v > 0)
    print(f"R|{label}|days={len(ds)}|slips/d={n/len(ds):.2f}|ROI={100*x.sum()/n:+.1f}%|R2526={roi(m26):+.1f}%({m26.sum()}d)|R2627={roi(m27):+.1f}%({m27.sum()}d)|lose={100*(x<0).mean():.0f}%|run={bst}d|DD={mdd:.1f}u|drought={dr}d|posmonths={pm}/{len(mon)}|u/day={x.mean():+.2f}", flush=True)
    return x.sum() / n * 100
def pair(label, rA, r0):
    a = {d: sum(p) for d, p in rA}; b = {d: sum(p) for d, p in r0}; ds = sorted(set(a) | set(b))
    diff = np.array([a.get(d, 0.0) - b.get(d, 0.0) for d in ds]); rng = np.random.default_rng(1)
    bs = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)])
    print(f"PAIR|{label}|days={len(ds)}|diff_u/day={diff.mean():+.3f}|CI95=[{np.percentile(bs,2.5):+.3f},{np.percentile(bs,97.5):+.3f}]|P(<=0)={(bs<=0).mean():.2f}", flush=True)
def grid(nm, rankers, ext=0, warm=None, fixed=True):
    warm = WARM if warm is None else warm; base = None
    for rk in rankers:
        rr = wf_run([nm], rk, ext, warm)[nm]; stats(f"WF|{nm}|{rk}|EXT={ext}|warm={warm}", rr)
        if rk == rankers[0]: base = rr
        else: pair(f"{nm}|{rk}_vs_{rankers[0]}|EXT={ext}|warm={warm}", rr, base)
        if fixed: stats(f"FIX|{nm}|{rk}|EXT={ext}", fix_run([nm], rk, ext)[nm])
def main():
    load()
    if "1" in TASKS:
        for nm in E("SETS", "UD2,UD3,UD4,UD5").split(","): grid(nm, RK_ALL, EXT)
    if "2" in TASKS:
        for nm in E("SETS", "UD2,UD4").split(","):
            for ex in (0, 1, 2, 3): grid(nm, RK_ALL if not E("RANKERS") else RK_ALL, ex, fixed=False)
    if "3" in TASKS:
        rk = E("RANKERS", "hre,sr,rf,tr,ens").split(",")
        for nm in E("SETS", "PP3,PP4,PP5,PP6,BT2,BT3").split(","): grid(nm, rk, EXT)
        for nm in E("SETS3", "SL5,FL5").split(","): grid(nm, rk + ["ohre"], EXT, fixed=True)
        for nm in E("SETSO", "SLM2,SLM3,FLM2,FLM3").split(","): grid(nm, rk + (["ev"] if nm[2] == "M" else []), EXT, fixed=False)
    if "4" in TASKS:
        for r2, r4 in [(a, a) for a in RK_ALL] + [tuple(x.split("+")) for x in E("MIXED", "").split(",") if x]:
            names = ["UD2", "UD4"]; R = {"UD2": r2, "UD4": r4}
            base = wf_run(names, {"UD2": "hre", "UD4": "hre"}, 0, WARM)["ALL"] if r2 != "hre" or r4 != "hre" else None
            rr = wf_run(names, R, EXT, WARM)
            for nm in names: stats(f"WFC|{nm}|{r2}/{r4}|EXT={EXT}", rr[nm])
            stats(f"WFC|COMB|{r2}/{r4}|EXT={EXT}|warm={WARM}", rr["ALL"])
            if base is not None: pair(f"COMB|{r2}/{r4}_vs_hre", rr["ALL"], base)
            fx = fix_run(names, R, EXT); stats(f"FIXC|COMB|{r2}/{r4}|EXT={EXT}", fx["ALL"])
if __name__ == "__main__": main()
