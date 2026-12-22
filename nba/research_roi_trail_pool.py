#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) front ROI: baseline pool (T,RK) plus ADDED pool of trailing-conditioned buckets, incremental slips/day and ROI.
Env: APP(underdog|prizepicks) PRICE(UD|PP) LTS(csv line types) T RK (baseline) TA (added-pool v threshold) TR (trail min) TW (window) NA1 NA2 (min legs)
STRUCTS e.g. 2S,3F,4F,5F,6F (S std/power, F flex) NB (baseline slips/day) NAD (added slips/day) SORTA(trhre|hre) WF(0/1 weekly walk-forward from 2026-11-08) CAP SHARE"""
import os, datetime as dt, collections
import numpy as np, psycopg
D = dt.date.fromisoformat
E = os.environ.get
T = float(E("T", ".54")); RK = int(E("RK", "5")); TA = float(E("TA", ".54")); TR = float(E("TR", ".7")); TW = int(E("TW", "10"))
NA1 = int(E("NA1", "100")); NA2 = int(E("NA2", "30")); NB = int(E("NB", "3")); NAD = int(E("NAD", "3"))
APP = E("APP", "underdog"); PRICE = E("PRICE", "UD"); LTS = E("LTS", "regular").split(",")
STRUCTS = E("STRUCTS", "2S,3F,4F,5F,6F").split(","); SORTA = E("SORTA", "trhre"); WF = E("WF", "0") == "1"
CAP = int(E("CAP", "2")); SHARE = int(E("SHARE", "1")); N1 = int(E("N1", "60")); N2 = int(E("N2", "15")); TRN = int(E("TRN", "8"))
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
SPLIT = D("2026-07-01"); WF0 = D("2026-11-08")
def pay(n, flex, legs):
    h = sum(l["won"] for l in legs)
    if PRICE == "PP": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def qualify(legs, upto):
    """legs: dict list; use only legs with d<upto. returns (set of baseline (bucket) -> maxrank, set of added buckets)"""
    agg = collections.defaultdict(lambda: [0, 0.0]); ag2 = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        if l["d"] >= upto: continue
        k = 1 if l["d"] >= SPLIT else 0
        if l["rk"] <= RK:
            for r in range(l["rk"], RK + 1):
                a = agg[(l["b"], r, k)]; a[0] += 1; a[1] += l["won"] * l["mm"]
        if l["tr"] is not None and l["trn"] >= TRN and l["tr"] >= TR:
            a = ag2[(l["b"], k)]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qb = {}
    for (b, r, k), a in agg.items():
        if k != 0: continue
        a2 = agg.get((b, r, 1))
        if a2 and a[0] >= N1 and a2[0] >= N2 and a[1] / a[0] >= T and a2[1] / a2[0] >= T: qb[b] = max(qb.get(b, 0), r)
    qa = set()
    for (b, k), a in ag2.items():
        if k != 0: continue
        a2 = ag2.get((b, 1))
        if a2 and a[0] >= NA1 and a2[0] >= NA2 and a[1] / a[0] >= TA and a2[1] / a2[0] >= TA: qa.add(b)
    return qb, qa
def build(cands, size, flex, ns, sl_used, pc, pay_fn):
    out = []
    for _ in range(ns):
        cur = []; ts = set(); ps = set()
        for c in cands:
            if len(cur) == size: break
            if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
            if any(len((ps | {c["pid"]}) & u) > SHARE for u in sl_used): continue
            cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
        if len(cur) < size: break
        sl_used.append(ps); out.append(pay_fn(size, flex, cur) - 1.0)
        for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return out
def stats(label, dd, cnt, extra=""):
    ds = sorted(dd)
    if not ds or sum(cnt[d] for d in ds) < 15: print(f"{label}|too few"); return
    x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
    def roi(m): return (100 * x[m].sum() / n[m].sum()) if n[m].sum() else float("nan")
    m27 = np.array([d >= SPLIT for d in ds]); m26 = ~m27; m1108 = np.array([d >= WF0 for d in ds])
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    # slips/day over active days and over all season days
    print(f"{label}|days={len(ds)}|slips/day={n.mean():.2f}|ROI={roi(np.ones(len(ds), bool)):+.1f}%|R2526={roi(m26):+.1f}%({m26.sum()}d)|R2627={roi(m27):+.1f}%({m27.sum()}d)|Nov8+={roi(m1108):+.1f}%({m1108.sum()}d)|units={x.sum():+.0f}|lose={100*(x<0).mean():.0f}%|run={bst}d|maxDD={mdd:.1f}u {extra}", flush=True)
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    q = f"""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), tr, trn from (
      select *, avg(won) over (partition by player_id,prop,side,line_type order by game_date rows between {TW} preceding and 1 preceding) tr,
      count(*) over (partition by player_id,prop,side,line_type order by game_date rows between {TW} preceding and 1 preceding) trn
      from nba_research.legs_graded where app=%s and hit_rate_est is not null and won is not null and mult is not null and line_type = any(%s)) z where game_date>=date '2025-07-01'"""
    rows = conn.execute(q, (APP, LTS)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, tr, trn in rows:
        by[(d, s, p, lt)].append((float(h), float(w), float(mm) if (APP == 'underdog' or lt in ('goblin','demon')) else 1.0, pid, None if tr is None else float(tr), int(trn)))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid, tr, trn) in enumerate(L):
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, tr=tr, trn=trn, team=tmm.get((pid, d))))
    days = sorted({l["d"] for l in legs}); byday = collections.defaultdict(list)
    for l in legs:
        if l["team"] is not None: byday[l["d"]].append(l)
    if WF:
        evaldays = [d for d in days if d >= WF0]; qcache = {}
        def qual_for(d):
            wk = WF0 + dt.timedelta(days=7 * ((d - WF0).days // 7))
            if wk not in qcache: qcache[wk] = qualify(legs, wk)
            return qcache[wk]
    else:
        evaldays = days; fixed = qualify(legs, D("2100-01-01"))
        def qual_for(d): return fixed
        qb, qa = fixed
        print(f"CFG|APP={APP}|T={T}|RK={RK}|TA={TA}|TR={TR}|TW={TW}|WF={int(WF)}|base_buckets={len(qb)}|added_buckets={len(qa)}")
        for b in sorted(qa): print("ADDQ|", b, "in_base" if b in qb else "new")
    for st in STRUCTS:
        size = int(st[:-1]); flex = st[-1] == "F"
        R = {k: (collections.defaultdict(float), collections.defaultdict(int)) for k in ("base", "add", "comb")}
        for d in evaldays:
            qb, qa = qual_for(d)
            base = sorted([l for l in byday[d] if l["b"] in qb and l["rk"] <= qb[l["b"]]], key=lambda x: -x["hre"])
            added = [l for l in byday[d] if l["b"] in qa and l["tr"] is not None and l["trn"] >= TRN and l["tr"] >= TR]
            added = sorted(added, key=(lambda x: (-x["tr"], -x["hre"])) if SORTA == "trhre" else (lambda x: -x["hre"]))
            used = []; pc = {}
            xb = build(base, size, flex, NB, used, pc, pay)
            pool_all = {id(l): l for l in added}
            xa = build(added, size, flex, NAD, used, pc, pay)  # added slips share-limited vs base slips
            for x in xb: R["base"][0][d] += x; R["base"][1][d] += 1
            for x in xa: R["add"][0][d] += x; R["add"][1][d] += 1
            for x in xb + xa: R["comb"][0][d] += x; R["comb"][1][d] += 1
        for k in ("base", "add", "comb"):
            stats(f"RES|{APP}|{st}|{k}|WF={int(WF)}|T={T}|RK={RK}|TA={TA}|TR={TR}|NB={NB}|NAD={NAD}", *R[k])
if __name__ == "__main__": main()
