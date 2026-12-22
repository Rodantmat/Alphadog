#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) front ROI round 2: continuous trailing score as ranking multiplier inside qualified buckets,
strict monthly walk-forward (qualify+tune only on data before each test block), UD/Sleeper/Fliff derived, overlap-aware additions.
Env: TASK=1|2|3|4 (comma ok)  WSCH=W1,L10,EQ  AGRID=0,2,5,10,30  EXT=0  WARM=100  SETS=UD2,UD4
score = hre*exp(A*(blend-.5)); blend = weighted mean of shrunk trailing win rates (L5,L10,L20,all) (w W1=1/.25/.25/.1)"""
import os, datetime as dt, collections, math
import numpy as np, psycopg
D = dt.date.fromisoformat; E = os.environ.get
TASKS = E("TASK", "1").split(","); WSCH = E("WSCH", "W1,L10,EQ").split(","); AGRID = [float(x) for x in E("AGRID", "0,2,5,10,30").split(",")]
EXT = int(E("EXT", "0")); WARM = int(E("WARM", "100")); SETN = E("SETS", "UD2,UD4").split(",")
CAP, SHARE, N1, N2, TRN = 2, 1, 60, 15, 8
TA, TR = float(E("TA", ".54")), float(E("TR", ".7")); NAD = int(E("NAD", "3"))
SPLIT = D("2026-07-01"); ADDLT = E("ADDLT", "regular")
W = {"W1": (1, .25, .25, .1), "L10": (0, 1, 0, 0), "EQ": (1, 1, 1, 1)}
SETDEF = {"UD2": dict(size=2, flex=False, ns=3, T=.54, RK=5, price="UD", grp="UD"),
          "UD4": dict(size=4, flex=True, ns=6, T=.535, RK=4, price="UD", grp="UD"),
          "SL5": dict(size=5, flex=True, ns=10, T=.53, RK=7, price="PP", grp="SL", board="sl", reg=True),
          "FL5": dict(size=5, flex=True, ns=10, T=.53, RK=7, price="PP", grp="FL", board="fl", reg=True),
          "ADD2": dict(size=2, flex=False, ns=NAD, price="UD", grp="UD", added=True),
          "ADD4": dict(size=4, flex=True, ns=NAD, price="UD", grp="UD", added=True)}
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
PPF = {5: {5: 10.0, 4: 2.0, 3: 0.4}}
def pay(sd, legs):
    n = sd["size"]; h = sum(l["won"] for l in legs)
    if sd["price"] == "PP": return PPF[5].get(int(h), 0.0)
    mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not sd["flex"]: return 3.5 * mmall if h == n else 0.0
    top, sec = FLEX[n]
    return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
def season(d): return 1 if d >= SPLIT else 0
def shr(t, n): return 0.5 if not n else (t * n + 1.5) / (n + 3)
def blend(l, w):
    s = [shr(l["t5"], l["n5"]), shr(l["t10"], l["n10"]), shr(l["t20"], l["n20"]), shr(l["ta"], l["na"])]
    return sum(a * b for a, b in zip(w, s)) / sum(w)
LEGS = []; BYDAY = collections.defaultdict(list); BOARD = {"sl": set(), "fl": set()}; BDAYS = {"sl": set(), "fl": set()}
def load():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-06-01' order by 1,2"): tmm[(p_, g_)] = t_
    def wn(n): return f"rows between {n} preceding and 1 preceding"
    P = "partition by player_id,prop,side,line_type order by game_date"
    q = f"""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), t5,n5,t10,n10,t20,n20,ta,na from (
      select *, avg(won) over ({P} {wn(5)}) t5, count(*) over ({P} {wn(5)}) n5, avg(won) over ({P} {wn(10)}) t10, count(*) over ({P} {wn(10)}) n10,
      avg(won) over ({P} {wn(20)}) t20, count(*) over ({P} {wn(20)}) n20, avg(won) over ({P} rows between unbounded preceding and 1 preceding) ta,
      count(*) over ({P} rows between unbounded preceding and 1 preceding) na
      from nba_research.legs_graded where app='underdog' and hit_rate_est is not null and won is not null and mult is not null) z where game_date>=date '2025-06-01'"""
    by = collections.defaultdict(list)
    for r in conn.execute(q):
        d, s, p, lt, w, mm, h, pid = r[:8]; f = lambda x: None if x is None else float(x)
        by[(d, s, p, lt)].append(dict(d=d, lt=lt, b=(s, p, lt), won=float(w), mm=float(mm), hre=float(h), pid=pid, t5=f(r[8]), n5=int(r[9]), t10=f(r[10]), n10=int(r[11]), t20=f(r[12]), n20=int(r[13]), ta=f(r[14]), na=int(r[15]), team=tmm.get((pid, d))))
    for k, L in by.items():
        L.sort(key=lambda x: -x["hre"])
        for i, l in enumerate(L):
            l["rk"] = i + 1
            for nm, w in W.items(): l["bl_" + nm] = blend(l, w)
            LEGS.append(l)
            if l["rk"] <= 10 and l["team"] is not None: BYDAY[l["d"]].append(l)
    for key, app in (("sl", "sleeper"), ("fl", "fliff")):
        for d, pid, p, s in conn.execute("select distinct game_date, replace(player_id,'nba_',''), prop, side from nba_research.legs_graded where app=%s and line_type='regular'", (app,)):
            BOARD[key].add((d, pid, p, s)); BDAYS[key].add(d)
    print(f"LOAD|legs={len(LEGS)}|days={len(BYDAY)}|sl_days={len(BDAYS['sl'])}|fl_days={len(BDAYS['fl'])}", flush=True)
QC = {}
def qualify(upto, T, RK, reg=False):
    key = (upto, T, RK, reg)
    if key in QC: return QC[key]
    agg = collections.defaultdict(lambda: [0, 0.0]); kc = season(upto) if upto < D("2099-01-01") else 1
    for l in LEGS:
        if l["d"] >= upto or l["rk"] > RK or (reg and l["lt"] != "regular"): continue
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
            if kc == 1 and a0[0] >= N1 and a1[0] < N2 and False: continue
            qb[b] = max(qb.get(b, 0), r)
    QC[key] = qb; return qb
def qualify_added(upto):
    key = ("add", upto)
    if key in QC: return QC[key]
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in LEGS:
        if l["d"] >= upto or l["lt"] != ADDLT or l["t10"] is None or l["n10"] < TRN or l["t10"] < TR: continue
        a = agg[(l["b"], season(l["d"]))]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qa = set()
    for b in {k[0] for k in agg}:
        a0 = agg.get((b, 0), [0, 0.0]); a1 = agg.get((b, 1), [0, 0.0]); n = a0[0] + a1[0]
        if n < 100 or (a0[1] + a1[1]) / n < TA: continue
        if a0[0] >= 100 and a0[1] / a0[0] < TA: continue
        if a1[0] >= 30 and a1[1] / a1[0] < TA: continue
        qa.add(b)
    QC[key] = qa; return qa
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
def cands(d, nm, upto, A, ws):
    sd = SETDEF[nm]; L = BYDAY.get(d, [])
    if sd.get("added"):
        qa = qualify_added(upto)
        c = [l for l in L if l["lt"] == ADDLT and l["b"] in qa and l["t10"] is not None and l["n10"] >= TRN and l["t10"] >= TR]
        return sorted(c, key=lambda x: (-x["t10"], -x["hre"]))
    qb = qualify(upto, sd["T"], sd["RK"], sd.get("reg", False))
    c = [l for l in L if l["b"] in qb and l["rk"] <= qb[l["b"]] + EXT]
    if "board" in sd and d in BDAYS[sd["board"]]: c = [l for l in c if (d, l["pid"], l["b"][1], l["b"][0]) in BOARD[sd["board"]]]
    Aa = A.get(nm, 0.0) if isinstance(A, dict) else A
    return sorted(c, key=lambda x: -x["hre"] * math.exp(Aa * (x["bl_" + ws] - .5)))
def sim_day(d, names, upto, A, ws):
    st = {}; res = {}
    for nm in names:
        g = SETDEF[nm]["grp"]; used, pc = st.setdefault(g, ([], {}))
        res[nm] = build(cands(d, nm, upto, A, ws), SETDEF[nm], used, pc)
    return res
def stats(label, rows):
    """rows: list of (d, [profits])"""
    rows = [(d, p) for d, p in rows if p]
    n = sum(len(p) for _, p in rows)
    if n < 15: print(f"{label}|too few"); return None
    x = np.array([sum(p) for _, p in rows]); c = np.array([len(p) for _, p in rows]); ds = [d for d, _ in rows]
    m27 = np.array([d >= SPLIT for d in ds]); m26 = ~m27
    def roi(m): return (100 * x[m].sum() / c[m].sum()) if c[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    roi_all = 100 * x.sum() / n
    print(f"{label}|days={len(ds)}|slips/d={n/len(ds):.2f}|ROI={roi_all:+.1f}%|R2526={roi(m26):+.1f}%({m26.sum()}d)|R2627={roi(m27):+.1f}%({m27.sum()}d)|lose={100*(x<0).mean():.0f}%|run={bst}d|DD={mdd:.1f}u|units={x.sum():+.0f}", flush=True)
    return roi_all
def pair(label, rA, r0):
    a = {d: sum(p) for d, p in rA}; b = {d: sum(p) for d, p in r0}; ds = sorted(set(a) | set(b))
    diff = np.array([a.get(d, 0.0) - b.get(d, 0.0) for d in ds]); rng = np.random.default_rng(1)
    bs = np.array([diff[rng.integers(0, len(diff), len(diff))].mean() for _ in range(2000)])
    print(f"PAIR|{label}|days={len(ds)}|mean_diff_units/day={diff.mean():+.3f}|CI95=[{np.percentile(bs,2.5):+.3f},{np.percentile(bs,97.5):+.3f}]|P(diff<=0)={(bs<=0).mean():.2f}", flush=True)
def blocks(warm):
    ds = sorted(d for d in BYDAY if d >= D("2025-10-01")); start = ds[warm]; bl = [start]
    m = dt.date(start.year, start.month, 1)
    while True:
        m = dt.date(m.year + (m.month == 12), m.month % 12 + 1, 1)
        if m > ds[-1]: break
        bl.append(m)
    out = []
    for i, b in enumerate(bl):
        e = bl[i + 1] if i + 1 < len(bl) else dt.date(2100, 1, 1)
        out.append((b, e, [d for d in ds if b <= d < e]))
    return out, ds
def wf_run(names, A_by_block, ws, warm):
    bl, ds = blocks(warm); rows = collections.defaultdict(list)
    for i, (b, e, days) in enumerate(bl):
        A = A_by_block(i, b, ds) if callable(A_by_block) else A_by_block
        for d in days:
            r = sim_day(d, names, b, A, ws)
            for nm in names: rows[nm].append((d, r[nm]))
            rows["ALL"].append((d, [x for nm in names for x in r[nm]]))
    return rows
def tuner(nm, ws):
    cache = {}
    def f(i, b, ds):
        tr = [d for d in ds if b - dt.timedelta(days=90) <= d < b]; best = None
        for A in AGRID:
            p = [x for d in tr for x in sim_day(d, [nm], b, A, ws)[nm]]
            if len(p) < 30: continue
            r = sum(p) / len(p)
            if best is None or r > best[0]: best = (r, A)
        cache[b] = best[1] if best else 0.0
        return cache[b]
    f.cache = cache; return f
def leg_level(ws, warm):
    bl, ds = blocks(warm); out = collections.defaultdict(lambda: [0, 0.0])
    for b, e, days in bl:
        qb = qualify(b, .54, 5, False)
        for d in days:
            for l in BYDAY[d]:
                if l["b"] in qb and l["rk"] <= qb[l["b"]]:
                    v = l["bl_" + ws]; bn = 0 if v < .45 else 1 if v < .5 else 2 if v < .55 else 3 if v < .6 else 4
                    a = out[(season(d), bn)]; a[0] += 1; a[1] += l["won"] * l["mm"]
    for k in sorted(out): print(f"LEG|{ws}|season={'26/27' if k[0] else '25/26'}|blendbin={['<.45','.45-.5','.5-.55','.55-.6','>.6'][k[1]]}|n={out[k][0]}|v={out[k][1]/out[k][0]:.3f}")
def main():
    load()
    if "1" in TASKS:
        for ws in WSCH:
            leg_level(ws, WARM)
            for nm in SETN:
                base0 = wf_run([nm], 0.0, ws, WARM)[nm]
                for A in AGRID:
                    rr = wf_run([nm], A, ws, WARM)[nm]; stats(f"T1WF|{nm}|{ws}|A={A}|EXT={EXT}", rr)
                    if A > 0: pair(f"{nm}|{ws}|A={A}_vs_0", rr, base0)
                tu = tuner(nm, ws); stats(f"T1WF|{nm}|{ws}|tunedA|EXT={EXT}", wf_run([nm], tu, ws, WARM)[nm]); print("TUNEDA|", nm, ws, {str(k): v for k, v in sorted(tu.cache.items())})
                for A in AGRID:  # in-sample fixed qualification (live-like)
                    rows = [(d, sim_day(d, [nm], D("2100-01-01"), A, ws)[nm]) for d in sorted(BYDAY) if d >= D("2025-10-01")]
                    stats(f"T1FIX|{nm}|{ws}|A={A}|EXT={EXT}", rows)
    if "2" in TASKS:
        for warm in (60, 100, 140):
            for nm in ("UD2", "UD4"):
                stats(f"T2WF|{nm}|warm={warm}|A=0", wf_run([nm], 0.0, "W1", warm)[nm])
                stats(f"T2WF|{nm}|warm={warm}|A=5W1", wf_run([nm], 5.0, "W1", warm)[nm])
            for sc in (("UD2", "ADD2"), ("UD4", "ADD4")):
                r = wf_run(list(sc), 0.0, "W1", warm); stats(f"T2WF|{sc[0]}+{sc[1]}|warm={warm}|base", r[sc[0]]); stats(f"T2WF|{sc[0]}+{sc[1]}|warm={warm}|added", r[sc[1]]); stats(f"T2WF|{sc[0]}+{sc[1]}|warm={warm}|comb", r["ALL"])
    if "3" in TASKS:
        for nm in ("SL5", "FL5"):
            for ws in WSCH[:2]:
                for A in AGRID:
                    stats(f"T3WF|{nm}|{ws}|A={A}", wf_run([nm], A, ws, WARM)[nm])
                    rows = [(d, sim_day(d, [nm], D("2100-01-01"), A, ws)[nm]) for d in sorted(BYDAY) if d >= D("2025-10-01")]
                    stats(f"T3FIX|{nm}|{ws}|A={A}", rows)
    if "5" in TASKS: task5()
    if "4" in TASKS:
        for scen in (["UD2", "UD4"], ["UD2", "UD4", "ADD2"], ["UD2", "UD4", "ADD4"], ["UD2", "UD4", "ADD2", "ADD4"]):
            for A in (0.0, 5.0):
                tag = "+".join(scen)
                r = wf_run(scen, A, "W1", WARM)
                for nm in scen: stats(f"T4WF|{tag}|A={A}|{nm}", r[nm])
                stats(f"T4WF|{tag}|A={A}|COMBINED", r["ALL"])
                rows = collections.defaultdict(list)
                for d in sorted(BYDAY):
                    if d < D("2025-10-01"): continue
                    x = sim_day(d, scen, D("2100-01-01"), A, "W1")
                    for nm in scen: rows[nm].append((d, x[nm]))
                    rows["ALL"].append((d, [y for nm in scen for y in x[nm]]))
                for nm in scen: stats(f"T4FIX|{tag}|A={A}|{nm}", rows[nm])
                stats(f"T4FIX|{tag}|A={A}|COMBINED", rows["ALL"])
def fixrows(order, Ad, ws):
    out = []
    for d in sorted(BYDAY):
        if d < D("2025-10-01"): continue
        r = sim_day(d, order, D("2100-01-01"), Ad, ws); out.append((d, [y for nm in order for y in r[nm]]))
    return out
def task5():
    order_opts = (["UD2", "UD4"], ["UD4", "UD2"])
    for ws in WSCH:
        for order in order_opts:
            tag = ">".join(order)
            base = wf_run(order, {}, ws, WARM)["ALL"]; stats(f"T5WF|{tag}|{ws}|live(A=0)", base)
            fx0 = None
            for A in (2.0, 5.0, 10.0):
                for cfg in ("UD2only", "UD4only", "both"):
                    Ad = {"UD2": A if cfg != "UD4only" else 0.0, "UD4": A if cfg != "UD2only" else 0.0}
                    r = wf_run(order, Ad, ws, WARM)
                    stats(f"T5WF|{tag}|{ws}|A={A}|{cfg}|COMB", r["ALL"]); pair(f"{tag}|{ws}|A={A}|{cfg}_vs_live", r["ALL"], base)
                    rows = fixrows(order, Ad, ws)
                    stats(f"T5FIX|{tag}|{ws}|A={A}|{cfg}|COMB", rows)
            rows = fixrows(order, {}, ws)
            stats(f"T5FIX|{tag}|{ws}|live(A=0)|COMB", rows)
if __name__ == "__main__": main()
