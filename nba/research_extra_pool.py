#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=extra. Extends nba/research_pool_slips.py with:
 XL    cross-app line filter on regular lines: drop legs whose own line is worse than the mean regular line of the other apps by >= XLT (default .25). XL=0 off, 1 drop unfavourable, 2 also require favourable (delta>=XLT) for regular lines
 MINH  slip floor: build a slip only if mean hre of its legs >= MINH
 STKK  stake scaling slope: stake=clip(1+STKK*(slip_mean_hre-median)/.02, .5, 2)
 VOID  per-leg void prob (DNP) simulated; CATCH share of voids known before lock (late re-check) and replaced by next candidate
 Prints PF| lines with weighted ROI, losing days, run, DD, and DOW| lines. Other env same as research_pool_slips.py"""
import os, datetime as dt, collections, random
import numpy as np, psycopg
D = dt.date.fromisoformat
T = float(os.environ.get("T", ".535")); RK = int(os.environ.get("RK", "3"))
N1 = int(os.environ.get("N1", "60")); N2 = int(os.environ.get("N2", "15"))
SIZES = [int(x) for x in os.environ.get("SIZES", "2,3,4").split(",")]
NSS = [int(x) for x in os.environ.get("NS", "1,3,6").split(",")]
APP = os.environ.get("APP", "underdog"); PRICE = os.environ.get("PRICE", "UD"); LTS = os.environ.get("LTS", "").split(",") if os.environ.get("LTS") else None
CAP = int(os.environ.get("CAP", "2")); SHARE = int(os.environ.get("SHARE", "1"))
XL = int(os.environ.get("XL", "0")); XLT = float(os.environ.get("XLT", ".25"))
MINH = float(os.environ.get("MINH", "0")); STKK = float(os.environ.get("STKK", "0"))
ORDER = os.environ.get("ORDER", "desc")
VOID = float(os.environ.get("VOID", "0")); CATCH = float(os.environ.get("CATCH", "0")); SEED = os.environ.get("SEED", "1")
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
def blk(d): return 2 if d >= D("2026-07-01") else 1
CP, SLB, BETR = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}, {2: 3.0, 3: 6.0, 4: 10.0}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        if h == n: return top * mmall
        if h == n - 1: return sec * mmw
        return 0.0
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def pay(n, flex, legs):
    h = sum(l["won"] for l in legs)
    if PRICE == "PP": return (PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0))
    if PRICE in ("SL", "FL", "BT"):
        if h != n: return 0.0
        return CP ** n * SLB[n] if PRICE == "SL" else (CP ** n if PRICE == "FL" else BETR[n])
    return payud(n, flex, legs)
def pay_void(size, flex, legs):
    alive = [l for l in legs if not l["void"]]; k = len(alive)
    if k == size: return pay(size, flex, legs)
    if k < 2: return 1.0
    if PRICE == "PP": return pay(k, k >= 3 and flex, alive)
    if PRICE == "UD":
        if flex and k >= 3: return pay(k, True, alive)
        return 1.0
    if PRICE in ("SL", "FL", "BT") and k in SLB: return pay(k, flex, alive)
    return 1.0
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    xl = {}
    if XL:
        for d, pid, pr, sd, delta in conn.execute("""with r as (select game_date,app,replace(player_id,'nba_','') pid,prop,side,line from nba_research.legs_graded where line_type='regular' and game_date>=date '2025-07-01'),
          a as (select * from r where app=%s) select a.game_date,a.pid,a.prop,a.side, case when a.side='Over' then avg(b.line)-a.line else a.line-avg(b.line) end
          from a join r b on a.game_date=b.game_date and a.pid=b.pid and a.prop=b.prop and a.side=b.side and b.app<>a.app and not (b.app='sleeper') group by a.game_date,a.pid,a.prop,a.side,a.line""", (APP,)): xl[(d, pid, pr, sd)] = float(delta)
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (APP,)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows:
        if LTS and lt not in LTS: continue
        if XL and lt == 'regular':
            dl = xl.get((d, pid, p, s))
            if dl is not None:
                if dl <= -XLT: continue
                if XL == 2 and dl < XLT: continue
            elif XL == 2: continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if APP == 'underdog' else 1.0), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:RK]):
            r = random.Random(f"{SEED}{d}{pid}"); isv = r.random() < VOID; known = isv and r.random() < CATCH
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tmm.get((pid, d)), blk=blk(d), void=isv, known=known))
    agg = collections.defaultdict(lambda: [0, 0.0, 0, 0.0])
    for l in legs:
        for r in range(l["rk"], RK + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qual = {}
    for (b, r, k), a in list(agg.items()):
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if not a2: continue
        v1, v2 = a[1] / a[0], a2[1] / a2[0]
        if a[0] >= N1 and a2[0] >= N2 and v1 >= T and v2 >= T: qual[(b, r)] = (v1, v2, a[0], a2[0])
    print(f"CFG|ORDER={ORDER}|APP={APP}|T={T}|RK={RK}|XL={XL}|MINH={MINH}|STKK={STKK}|VOID={VOID}|CATCH={CATCH}|qualified={len(qual)}", flush=True)
    qb = {}
    for (b, r), v in qual.items(): qb[b] = max(qb.get(b, 0), r)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
    for size in SIZES:
        for ns in NSS:
            flex = size >= 3; res = []
            for d in sorted(day):
                kf = (lambda x: -x["hre"]) if ORDER == "desc" else ((lambda x: x["hre"]) if ORDER == "asc" else (lambda x: random.Random(f"{SEED}o{d}{x['pid']}{x['b']}").random()))
                C = [c for c in sorted(day[d], key=kf) if not c["known"]]
                slips = []; pc = {}
                for _ in range(ns):
                    cur = []; ts = set(); ps = set()
                    for c in C:
                        if len(cur) == size: break
                        if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                        if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                        cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
                    if len(cur) < size: break
                    mh = float(np.mean([c["hre"] for c in cur]))
                    for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
                    slips.append(ps)
                    if mh < MINH: continue
                    p = (pay_void(size, flex, cur) if VOID else pay(size, flex, cur)) - 1.0
                    res.append((d, p, mh))
            if len(res) < 20: print(f"PF|size={size}|ns={ns}|too few"); continue
            med = float(np.median([m for _, _, m in res]))
            dd = collections.defaultdict(float); cnt = collections.defaultdict(float); n0 = collections.defaultdict(int)
            for d, x, m in res:
                s = float(np.clip(1 + STKK * (m - med) / 0.02, .5, 2)) if STKK else 1.0
                dd[d] += x * s; cnt[d] += s; n0[d] += 1
            ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds]); nn = np.array([n0[d] for d in ds])
            def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
            m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27; m1108 = np.array([d >= D("2026-11-08") for d in ds])
            cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
            for v in x:
                run = run + 1 if v < 0 else 0; bst = max(bst, run)
            print(f"PF|size={size}|ns={ns}|days={len(ds)}|slips/day={nn.mean():.1f}|stake/day={n.mean():.1f}|ROI={roi(np.ones(len(ds), bool)):+.1f}%|ROI2526={roi(m26):+.1f}%({m26.sum()}d)|ROI2627={roi(m27):+.1f}%({m27.sum()}d)|Nov8+={roi(m1108):+.1f}%({m1108.sum()}d)|units={x.sum():+.0f}|losedays={100*(x<0).mean():.0f}%|lose_run={bst}d|maxDD={mdd:.1f}u|worstday={x.min():.1f}u|zero_days={0}", flush=True)
            if os.environ.get("STREAK"):
                lose = (x < 0)
                ac = float(np.corrcoef(x[:-1], x[1:])[0, 1])
                cond = []
                for k in range(4):
                    idx = [i for i in range(k, len(x)) if all(lose[i-j-1] for j in range(k)) and (k == 0 or True) and (i-k-1 < 0 or not lose[i-k-1] or k == 0)]
                    cond.append((k, len(idx), round(float(np.mean([x[i] > 0 for i in idx])) if idx else float('nan'), 3), round(float(np.sum([x[i] for i in idx]) / max(np.sum([n[i] for i in idx]), 1e-9) * 100), 1) if idx else float('nan')))
                print(f"STREAK|size={size}|ns={ns}|acf1={ac:+.3f}|(k_prev_losses,n,P(win),ROI%)={cond}")
                for K in (1, 2, 3):
                    for F in (0.0, 0.5):
                        run = 0; xs = []; ns_ = []
                        for i in range(len(x)):
                            m = F if run >= K else 1.0
                            xs.append(x[i] * m); ns_.append(n[i] * m)
                            run = run + 1 if x[i] < 0 else 0
                        xs = np.array(xs); ns_ = np.array(ns_); c2 = np.cumsum(xs); dd2 = float((np.maximum.accumulate(c2) - c2).max())
                        print(f"THR|size={size}|ns={ns}|after{K}losedays_stake x{F}|ROI={100*xs.sum()/ns_.sum():+.1f}%|units={xs.sum():+.0f}|maxDD={dd2:.1f}u|stake_total={ns_.sum():.0f}")
            if os.environ.get("DOW"):
                for k in range(7):
                    m = np.array([d.weekday() == k for d in ds])
                    if m.sum(): print(f"DOW|size={size}|ns={ns}|dow={k}|days={m.sum()}|ROI={roi(m):+.1f}%|ROI2526={100*x[m&m26].sum()/max(n[m&m26].sum(),1e-9):+.1f}%({(m&m26).sum()}d)|ROI2627={100*x[m&m27].sum()/max(n[m&m27].sum(),1e-9):+.1f}%({(m&m27).sum()}d)")
if __name__ == "__main__": main()
