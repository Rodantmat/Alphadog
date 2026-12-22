#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - ONLINE front round 3: NON-ORACLE evaluator for the ADDENDUM72 candidate sets.
Problem: nba_research.legs_graded has no DNP / push rows, so research_pool_slips.py silently replaces scratched players
by the next-best played leg (oracle). Here the candidate board = legs_graded rows + board rows of nba_score.board_roi that
never got graded (DNP = no player_game_log row that date; 'ungraded' = log row exists, e.g. push). Slips are FIXED at
placement from that full board (ranks computed on the full board). Bucket qualification (qb) is taken from the graded legs
exactly as ADD72 (same SQL text, same order) so ORACLE row reproduces ADD72 to the unit.
Rows per config:
  ORACLE   = research_pool_slips logic on graded legs only (reproduces ADD72)
  NOREC    = non-oracle, slips fixed at placement, void legs removed, slip downgraded (n-1 payout table; <2 legs left -> refund)
  REC_f    = late re-check: a fraction f of true DNP legs is known before lock and replaced by the next qualified non-DNP
             leg (same team/player/cap/share rules); the rest (and all pushes) stay and void. f in RECF (default 1,0.75,0.5).
Env: CFGS (default all) names from UD2,UD4,PP5,SLX ; RECF ; SEEDS (default 5) for partial re-check averaging ;
     SLXLT (line types for SLX proxy (UD regular legs priced with the PP Flex table = ADD72 SL5/FL5 research row), default regular)."""
import os, datetime as dt, collections, random, bisect
import numpy as np, psycopg
D = dt.date.fromisoformat
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
def blk(d): return 2 if d >= D("2026-07-01") else 1
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
RECF = [float(x) for x in os.environ.get("RECF", "1,0.75,0.5").split(",")]
SEEDS = int(os.environ.get("SEEDS", "5"))
CFG = {
    "UD2": dict(APP="underdog", PRICE="UD", T=.54, RK=5, SIZE=2, NS=3, LTS=None),
    "UD4": dict(APP="underdog", PRICE="UD", T=.535, RK=4, SIZE=4, NS=6, LTS=None),
    "PP5": dict(APP="prizepicks", PRICE="PP", T=.54, RK=5, SIZE=5, NS=6, LTS=["regular"]),
    "SLX": dict(APP="underdog", PRICE="PP", T=.53, RK=7, SIZE=5, NS=10, LTS=(os.environ.get("SLXLT", "regular").split(",") or None)),
}
N1, N2, CAP, SHARE = 60, 15, 2, 1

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
def pay(price, n, flex, legs):
    h = sum(l["won"] for l in legs)
    if price == "PP": return (PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0))
    return payud(n, flex, legs)
def slip_pnl(price, legs):
    """pnl of a slip whose legs (void already removed) are given; <2 legs -> refund"""
    n = len(legs)
    if n < 2: return 0.0
    return pay(price, n, n >= 3, legs) - 1.0

def stats(res, tag, quiet=False):
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d, x in res: dd[d] += x; cnt[d] += 1
    ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
    m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    s = dict(roi=roi(np.ones(len(ds), bool)), r26=roi(m26), r27=roi(m27), spd=n.mean(), nsl=int(n.sum()), ld=100 * (x < 0).mean(), run=bst, dd=mdd, units=x.sum(), days=len(ds))
    if not quiet: print(f"RES|{tag}|slips={s['nsl']}|slips/day={s['spd']:.2f}|ROI={s['roi']:+.1f}%|ROI2526={s['r26']:+.1f}%|ROI2627={s['r27']:+.1f}%|units={s['units']:+.1f}|losedays={s['ld']:.0f}%|lose_run={s['run']}d|maxDD={s['dd']:.1f}u", flush=True)
    return s

def load(conn, app):
    tmm, minm = {}, {}
    teams = collections.defaultdict(list)
    for p_, g_, t_, m_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id, min from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"):
        tmm[(p_, g_)] = t_; minm[(p_, g_)] = m_; teams[p_].append((g_, t_))
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    gkeys = collections.Counter()
    ghre = {}
    for gd, pid, p_, s_, lt, ln, h in conn.execute("select game_date, replace(player_id,'nba_',''), prop, side, line_type, line, hit_rate_est from nba_research.legs_graded where app=%s and game_date>=date '2025-07-01'", (app,)):
        k = (gd, pid, p_, s_, lt, round(float(ln), 4)); gkeys[k] += 1; ghre[k] = float(h) if h is not None else None
    extra = []; bseen = collections.Counter(); same = diff = 0
    for gd, pid, p_, s_, lt, ln, h, m_ in conn.execute("""select game_date, replace(player_id,'nba_',''), prop, side, line_type, line, hit_rate_est, mult from nba_score.board_roi
        where app=%s and game_date>=date '2025-07-01' and game_date<=(select max(game_date) from nba_research.legs_graded)""", (app,)):
        if h is None or m_ is None: continue
        k = (gd, pid, p_, s_, lt, round(float(ln), 4)); bseen[k] += 1
        if bseen[k] <= gkeys.get(k, 0):
            if ghre.get(k) is not None:
                if abs(ghre[k] - float(h)) < 1e-9: same += 1
                else: diff += 1
            continue
        extra.append((gd, s_, p_, lt, float(m_) / 1.7857, float(h), pid))
    print(f"LOAD|app={app}|graded_rows={len(rows)}|board_extra_rows={len(extra)}|hre_equal_on_matched={same}|hre_differs={diff}", flush=True)
    return tmm, minm, teams, rows, extra

def team_of(tmm, teams, pid, d):
    t = tmm.get((pid, d))
    if t is not None: return t
    L = teams.get(pid)
    if not L: return None
    i = bisect.bisect_left(L, (d,))
    c = []
    if i > 0: c.append(L[i - 1])
    if i < len(L): c.append(L[i])
    return min(c, key=lambda x: abs((x[0] - d).days))[1]

def run_cfg(name, c, data, store):
    app, price, T, RK, SIZE, NS, LTS = c["APP"], c["PRICE"], c["T"], c["RK"], c["SIZE"], c["NS"], c["LTS"]
    tmm, minm, teams, rows, extra = data
    def mmv(mm): return float(mm if app == 'underdog' else 1.0)
    def build_pool(include_extra):
        by = collections.defaultdict(list)
        for d, s, p, lt, w, mm, h, pid in rows:
            if LTS and lt not in LTS: continue
            by[(d, s, p, lt)].append((float(h), float(w), mmv(mm), pid, None))   # graded: team only from the log row (ADD72 rule)
        if include_extra:
            for d, s, p, lt, mm, h, pid in extra:
                if LTS and lt not in LTS: continue
                kind = "ungraded" if (pid, d) in minm and (minm[(pid, d)] or 0) > 0 else "dnp"
                by[(d, s, p, lt)].append((h, 0.0, mmv(mm), pid, kind))
        legs = []
        for (d, s, p, lt), L in by.items():
            L.sort(key=lambda x: -x[0])
            for i, (h, w, mm, pid, kind) in enumerate(L[:RK]):
                legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=(tmm.get((pid, d)) if kind is None else team_of(tmm, teams, pid, d)), blk=blk(d), void=kind))
        return legs
    legs_o = build_pool(False)
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs_o:
        for r in range(l["rk"], RK + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qual = {}
    for (b, r, k), a in list(agg.items()):
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if not a2: continue
        v1, v2 = a[1] / a[0], a2[1] / a2[0]
        if a[0] >= N1 and a2[0] >= N2 and v1 >= T and v2 >= T: qual[(b, r)] = 1
    qb = {}
    for (b, r) in qual: qb[b] = max(qb.get(b, 0), r)
    print(f"CFG|{name}|qualified={len(qual)}|buckets={len(qb)}", flush=True)
    def mkday(legs):
        day = collections.defaultdict(list)
        for l in legs:
            if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
        return day
    dayO = mkday(legs_o); legs_n = build_pool(True); dayN = mkday(legs_n)
    def greedy(day):
        sl = {}
        for d in sorted(day):
            C = sorted(day[d], key=lambda x: -x["hre"]); slips = []; ps_l = []; pc = {}
            for _ in range(NS):
                cur = []; ts = set(); ps = set()
                for x in C:
                    if len(cur) == SIZE: break
                    if x["team"] in ts or x["pid"] in ps or pc.get(x["pid"], 0) >= CAP: continue
                    if any(len((ps | {x["pid"]}) & u) > SHARE for u in ps_l): continue
                    cur.append(x); ts.add(x["team"]); ps.add(x["pid"])
                if len(cur) < SIZE: break
                slips.append(cur); ps_l.append(ps)
                for x in cur: pc[x["pid"]] = pc.get(x["pid"], 0) + 1
            if slips: sl[d] = slips
        return sl
    so = greedy(dayO); sn = greedy(dayN)
    res = {}
    res["ORACLE"] = [(d, slip_pnl(price, s)) for d in sorted(so) for s in so[d]]
    res["NOREC"] = [(d, slip_pnl(price, [x for x in s if x["void"] is None])) for d in sorted(sn) for s in sn[d]]
    nl = sum(len(s) for d in sn for s in sn[d]); nv = sum(1 for d in sn for s in sn[d] for x in s if x["void"]); nd = sum(1 for d in sn for s in sn[d] for x in s if x["void"] == "dnp")
    ns_aff = sum(1 for d in sn for s in sn[d] if any(x["void"] for x in s)); nsl = sum(len(sn[d]) for d in sn)
    print(f"VOIDSTAT|{name}|legs={nl}|void_legs={nv} ({100*nv/nl:.2f}%)|dnp_legs={nd} ({100*nd/nl:.2f}%)|slips_hit_by_void={ns_aff}/{nsl} ({100*ns_aff/nsl:.1f}%)", flush=True)
    def recheck(f, seed):
        rnd = random.Random(seed); out = []
        for d in sorted(sn):
            C = sorted(dayN[d], key=lambda x: -x["hre"])
            known = {id(x) for x in C if x["void"] == "dnp" and rnd.random() < f}
            cur = [list(s) for s in sn[d]]
            for i in range(len(cur)):
                bad = [x for x in cur[i] if id(x) in known]
                if not bad: continue
                others = [s for j, s in enumerate(cur) if j != i]
                pc = collections.Counter(x["pid"] for s in others for x in s)
                new = [x for x in cur[i] if id(x) not in known]
                for _ in bad:
                    ps = {x["pid"] for x in new}; ts = {x["team"] for x in new}; rep = None
                    for x in C:
                        if id(x) in known or x["pid"] in ps or x["team"] in ts or pc.get(x["pid"], 0) >= CAP: continue
                        if any(len((ps | {x["pid"]}) & {y["pid"] for y in u}) > SHARE for u in others): continue
                        rep = x; break
                    if rep is not None: new.append(rep)
                cur[i] = new
            for s in cur: out.append((d, slip_pnl(price, [x for x in s if x["void"] is None])))
        return out
    for f in RECF:
        if f >= 1.0: res[f"REC_{f:g}"] = recheck(f, 0)
        else:
            runs = [stats(recheck(f, sd), "", quiet=True) for sd in range(SEEDS)]
            res[f"REC_{f:g}"] = recheck(f, 0)
            avg = {k: float(np.mean([r[k] for r in runs])) for k in ("roi", "r26", "r27", "ld", "dd", "units")}
            print(f"RESAVG|{name}|REC_{f:g}|mean over {SEEDS} seeds|ROI={avg['roi']:+.1f}%|ROI2526={avg['r26']:+.1f}%|ROI2627={avg['r27']:+.1f}%|losedays={avg['ld']:.0f}%|maxDD={avg['dd']:.1f}u|maxrun={max(r['run'] for r in runs)}d", flush=True)
    for k, v in res.items():
        stats(v, f"{name}|{k}")
        store.setdefault(k, {})[name] = v
    # day-block bootstrap of NOREC - ORACLE ROI gap and REC_1 - NOREC
    def dayu(v):
        dd = collections.defaultdict(float); cc = collections.defaultdict(int)
        for d, x in v: dd[d] += x; cc[d] += 1
        return dd, cc
    rnd = random.Random(11)
    for a, b in (("NOREC", "ORACLE"), ("REC_1", "NOREC")):
        da, ca = dayu(res[a]); db, cb = dayu(res[b]); days = sorted(set(da) | set(db)); gaps = []
        for _ in range(1000):
            sm = [rnd.choice(days) for _ in days]
            ra = sum(da.get(d, 0) for d in sm) / max(1, sum(ca.get(d, 0) for d in sm)); rb = sum(db.get(d, 0) for d in sm) / max(1, sum(cb.get(d, 0) for d in sm))
            gaps.append(100 * (ra - rb))
        gaps.sort(); print(f"GAP|{name}|{a}-{b}|ROI pts mean={np.mean(gaps):+.2f} CI95=[{gaps[25]:+.2f},{gaps[975]:+.2f}]", flush=True)

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    names = os.environ.get("CFGS", "UD2,UD4,PP5,SLX").split(",")
    store = {}; cache = {}
    for nm in names:
        c = CFG[nm]
        if c["APP"] not in cache: cache[c["APP"]] = load(conn, c["APP"])
        run_cfg(nm, c, cache[c["APP"]], store)
    for k in store:
        for combo, members in (("UD2+UD4", ("UD2", "UD4")), ("ALL", ("UD2", "UD4", "PP5", "SLX"))):
            if all(m in store[k] for m in members):
                stats([r for m in members for r in store[k][m]], f"{combo}|{k}")
if __name__ == "__main__": main()
