#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - POOL SLIP SEARCH on Underdog legs (all line types), owner criterion 2026-12-22 14:04 Bogota:
a bucket qualifies when its per-leg value v=avg(won*MM) is >= T in BOTH 2025-26 and 2026-27 (24/25 not required).
Bucket = (side, prop, line_type, rank-in-day<=RK by hit_rate_est). Daily slips are built from the qualified legs.
Env: T (default .535), RK (3), N1 min days 2526 (60), N2 min days 2627 (15), SIZES (comma, e.g. 2,3,4), NS slips/day (comma),
     SORT (hre|v), CAP (player cap, 2), SHARE (max shared players between slips, 1), STRUCT (S2 for size2 standard else flex), DUMP=1.
Prints PF| and DAYS| lines. In-sample on both seasons by design (owner rule), so also prints split halves and leave-one-month-out."""
import os, datetime as dt, collections
import numpy as np, psycopg
D = dt.date.fromisoformat
T = float(os.environ.get("T", ".535")); RK = int(os.environ.get("RK", "3"))
N1 = int(os.environ.get("N1", "60")); N2 = int(os.environ.get("N2", "15"))
SIZES = [int(x) for x in os.environ.get("SIZES", "2,3,4").split(",")]
NSS = [int(x) for x in os.environ.get("NS", "1,3,6").split(",")]
APP = os.environ.get("APP", "underdog"); PRICE = os.environ.get("PRICE", "UD"); LTS = os.environ.get("LTS", "").split(",") if os.environ.get("LTS") else None
SORT = os.environ.get("SORT", "hre"); CAP = int(os.environ.get("CAP", "2")); SHARE = int(os.environ.get("SHARE", "1"))
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
def blk(d): return 2 if d >= D("2026-07-01") else 1
CP, SLB, BETR = 1.788, {2: 1.0, 3: 1.0797, 4: 1.102}, {2: 3.0, 3: 6.0, 4: 10.0}
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
def pay(n, flex, legs):
    h = sum(l["won"] for l in legs)
    if PRICE == "PP": return (PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0))
    if PRICE in ("SL", "FL", "BT"):
        if h != n: return 0.0
        return CP ** n * SLB[n] if PRICE == "SL" else (CP ** n if PRICE == "FL" else BETR[n])
    return payud(n, flex, legs)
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
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    OTHER = "prizepicks" if APP == "underdog" else "underdog"
    XM = os.environ.get("XM", "off"); XT = float(os.environ.get("XT", "0"))
    rows = conn.execute("""select g.game_date, g.side, g.prop, g.line_type, g.won, g.mult/1.7857, g.hit_rate_est, replace(g.player_id,'nba_',''),
        case when o.line is null or g.line_type<>'regular' then null when g.side='Over' then o.line-g.line else g.line-o.line end
        from nba_research.legs_graded g left join (select game_date, player_id, prop, side, avg(line) line from nba_research.legs_graded where app=%s and line_type='regular' group by 1,2,3,4) o
        on o.game_date=g.game_date and o.player_id=g.player_id and o.prop=g.prop and o.side=g.side
        where g.app=%s and g.game_date>=date '2025-07-01' and g.hit_rate_est is not null and g.won is not null and g.mult is not null""", (OTHER, APP)).fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, fav in rows:
        if LTS and lt not in LTS: continue
        if fav is not None:
            fav = float(fav)
            if XM == "veto" and fav < -XT: continue
            if XM == "vetoz" and fav <= XT and lt == "regular": continue
            if XM == "boost" and fav < 1: continue
        elif XM == "boostn" and lt == "regular": continue
        by[(d, s, p, lt)].append((float(h), float(w), float(mm if APP == 'underdog' else 1.0), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:RK]):
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tmm.get((pid, d)), blk=blk(d)))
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
    print(f"CFG|XM={XM}|XT={XT}|T={T}|RK={RK}|qualified_bucket_ranks={len(qual)}", flush=True)
    for (b, r), (v1, v2, n1, n2) in sorted(qual.items(), key=lambda kv: -min(kv[1][0], kv[1][1])):
        print(f"QUAL|{b[0]}.{b[1]}.{b[2]}|rk<={r}|v2526={v1:.3f}({n1})|v2627={v2:.3f}({n2})")
    # best (loosest rank) per bucket
    qb = {}
    for (b, r), v in qual.items(): qb[b] = max(qb.get(b, 0), r)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
    for size in SIZES:
        for ns in NSS:
            flex = size >= 3
            res = []
            for d in sorted(day):
                C = sorted(day[d], key=lambda x: -x["hre"])
                slips = []; pc = {}
                for _ in range(ns):
                    cur = []; ts = set(); ps = set()
                    for c in C:
                        if len(cur) == size: break
                        if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                        if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                        cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
                    if len(cur) < size: break
                    slips.append(ps); res.append((d, pay(size, flex, cur) - 1.0))
                    for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
            if len(res) < 20: print(f"PF|size={size}|ns={ns}|too few"); continue
            dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
            for d, x in res: dd[d] += x; cnt[d] += 1
            ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
            def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
            m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27; m1108 = np.array([d >= D("2026-11-08") for d in ds])
            cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
            for v in x:
                run = run + 1 if v < 0 else 0; bst = max(bst, run)
            mid = len(ds) // 2
            print(f"PF|size={size}|ns={ns}|days={len(ds)}|slips/day={n.mean():.1f}|ROI={roi(np.ones(len(ds), bool)):+.1f}%|ROI2526={roi(m26):+.1f}%({m26.sum()}d)|ROI2627={roi(m27):+.1f}%({m27.sum()}d)|Nov8+={roi(m1108):+.1f}%({m1108.sum()}d)|firsthalf={roi(np.arange(len(ds))<mid):+.1f}%|secondhalf={roi(np.arange(len(ds))>=mid):+.1f}%|units={x.sum():+.0f}|losedays={100*(x<0).mean():.0f}%|lose_run={bst}d|maxDD={mdd:.1f}u|worst={x.min():.1f}u", flush=True)
            if os.environ.get("DUMP"): print(f"DAYS|{size}|{ns}|" + ";".join(f"{d}:{dd[d]:.2f}:{cnt[d]}" for d in ds))
if __name__ == "__main__": main()

