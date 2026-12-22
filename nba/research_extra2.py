#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=extra round 2. Env: SECT=comma list of S1 (void rates), S2 (leg-level injury residual), S3 (calibration), S4 (sims: real-void/recheck), S5 (walk-forward order/stake).
Legs SQL for the baseline is byte-identical to research_pool_slips.py; extra info (void legs, injury status) comes from separate lookups."""
import os, datetime as dt, collections, random, re, unicodedata, bisect
import numpy as np, psycopg
D = dt.date.fromisoformat
SECT = os.environ.get("SECT", "S1,S2,S3,S4,S5").split(",")
def blk(d): return 2 if d >= D("2026-07-01") else 1
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}
FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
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
def pay(PRICE, n, flex, legs):
    h = sum(l["won"] for l in legs)
    if PRICE == "PP": return (PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0))
    return payud(n, flex, legs)
def pay_void(PRICE, size, flex, legs):
    alive = [l for l in legs if not l["void"]]; k = len(alive)
    if k == size: return pay(PRICE, size, flex, legs)
    if k < 2: return 1.0
    if PRICE == "PP": return pay(PRICE, k, k >= 3 and flex, alive)
    if flex and k >= 3: return pay(PRICE, k, True, alive)
    return 1.0
def nn(s):
    s = unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"[^a-z ]", " ", s.replace("'", "").replace(".", ""))
    return " ".join(t for t in s.split() if t not in ("jr", "sr", "ii", "iii", "iv", "v"))
def inj_name(s):
    if "," in s: l, f = s.split(",", 1); s = f.strip() + " " + l.strip()
    return nn(s)

def load_common(conn):
    pidname = {}
    for p, f in conn.execute("select replace(player_id,'nba_',''), full_name from nba_stats.player_roster_snapshot"): pidname[p] = nn(f)
    inj = {}
    for d, nm, sp, sf, rc in conn.execute("select d, player_name, status_at_pick, status_final, reason_class from nba_score.injury_asof_pick"):
        inj[(d.date() if hasattr(d, "date") else d, inj_name(nm))] = (sp, sf, rc)
    tl = collections.defaultdict(list)
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2024-07-01' order by 1,2"): tl[p_].append((g_, t_))
    mins = {}
    for p_, g_, m_ in conn.execute("select replace(player_id,'nba_',''), game_date, max(\"min\"::text) from nba_stats.player_game_log where game_date>=date '2024-07-01' group by 1,2"): mins[(p_, g_)] = m_
    return pidname, inj, tl, mins
def team_of(tl, pid, d):
    L = tl.get(pid)
    if not L: return None
    i = bisect.bisect_right([x[0] for x in L], d) - 1
    return L[max(i, 0)][1]
def mnum(m):
    try:
        if m is None: return None
        if ":" in m: a, b = m.split(":")[:2]; return int(a) + int(b) / 60
        return float(m)
    except Exception: return None

def load_app(conn, app, start, common, wide=False, lts=None):
    pidname, inj, tl, mins = common
    ud = app == "underdog"
    if wide:
        graded = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), line from nba_research.legs_graded
          where app=%s and game_date>=%s::date and hit_rate_est>=.5 and won is not null and mult is not null""", (app, start)).fetchall()
    else:
        graded = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), line from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""", (app,)).fetchall()
    # NOTE: baseline order differs from pool script (extra column) but row order from heap scan is the same; verified by BASE row
    gk = set()
    rows = []
    for d, s, p, lt, w, mm, h, pid, line in graded:
        if lts and lt not in lts: continue
        gk.add((d, pid, p, float(line), s, lt))
        rows.append(dict(d=d, s=s, p=p, lt=lt, won=float(w), mm=float(mm if ud else 1.0), h=float(h), pid=pid, void=False, bh=None))
    board = conn.execute("""select game_date, side, prop, line_type, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), line, built_at from nba_score.board_roi
        where app=%s and game_date>=%s::date and game_date<=date '2026-12-16' and hit_rate_est is not null and mult is not null""".replace("hit_rate_est is not null", "hit_rate_est>=.5" if wide else "hit_rate_est is not null"), (app, start)).fetchall()
    seen = set(); nv = 0
    bt = {}
    for d, s, p, lt, mm, h, pid, line, bat in board:
        if lts and lt not in lts: continue
        k = (d, pid, p, float(line), s, lt)
        hh = None
        if bat is not None:
            off = (bat - dt.datetime(d.year, d.month, d.day, tzinfo=dt.timezone.utc)).total_seconds() / 3600
            hh = int(off) if off < 30 else None
        bt[k] = hh
        if k in gk or k in seen: continue
        seen.add(k)
        rows.append(dict(d=d, s=s, p=p, lt=lt, won=0.0, mm=float(mm if ud else 1.0), h=float(h), pid=pid, void=True, bh=hh)); nv += 1
    for r in rows:
        r["team"] = None; r["sp"] = r["sf"] = None
        nm = pidname.get(r["pid"])
        if nm:
            x = inj.get((r["d"], nm))
            if x: r["sp"], r["sf"] = x[0], x[1]
        r["min"] = mnum(mins.get((r["pid"], r["d"])))
    return rows, gk, bt

def mk_legs(rows, tl, RK, realv):
    by = collections.defaultdict(list)
    for r in rows:
        if r["void"] and not realv: continue
        by[(r["d"], r["s"], r["p"], r["lt"])].append(r)
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x["h"])
        for i, r in enumerate(L[:RK]):
            t = team_of(tl, r["pid"], d) if r["void"] else None
            legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=r["h"], won=r["won"], mm=r["mm"], pid=r["pid"], team=t, blk=blk(d), void=r["void"], sp=r["sp"], sf=r["sf"], known=False))
    return legs
def fill_team(legs, tmm):
    for l in legs:
        if l["team"] is None and not l["void"]: l["team"] = tmm.get((l["pid"], l["d"]))

def qualify(legs, RK, T, N1, N2, wf):
    agg = collections.defaultdict(lambda: [0, 0.0]); ex = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        if l["void"]: continue
        e = ex[(l["b"], l["rk"], l["blk"])]; e[0] += 1; e[1] += l["won"] * l["mm"]
        for r in range(l["rk"], RK + 1):
            a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qual = {}
    for (b, r, k), a in list(agg.items()):
        if k != 1: continue
        a2 = agg.get((b, r, 2)); v1 = a[1] / a[0]
        if wf:
            if a[0] >= N1 and v1 >= T: qual[(b, r)] = v1
        else:
            if not a2: continue
            v2 = a2[1] / a2[0]
            if a[0] >= N1 and a2[0] >= N2 and v1 >= T and v2 >= T: qual[(b, r)] = v1
    qb = {}
    for (b, r) in qual: qb[b] = max(qb.get(b, 0), r)
    return qual, qb, ex

def metrics(res, STK=0.0, med=None):
    """res: list of (d,p,mh). returns dict"""
    if len(res) < 15: return None
    if med is None: med = float(np.median([m for _, _, m in res]))
    dd = collections.defaultdict(float); cnt = collections.defaultdict(float); n0 = collections.defaultdict(int)
    for d, x, m in res:
        s = float(np.clip(1 + STK * (m - med) / 0.02, .5, 2)) if STK else 1.0
        dd[d] += x * s; cnt[d] += s; n0[d] += 1
    ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds]); nn_ = np.array([n0[d] for d in ds])
    m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27
    def roi(m): return 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run = bst = 0
    for v in x:
        run = run + 1 if v < 0 else 0; bst = max(bst, run)
    return dict(days=len(ds), spd=nn_.mean(), roi=roi(np.ones(len(ds), bool)), r26=roi(m26), d26=int(m26.sum()), r27=roi(m27), d27=int(m27.sum()), units=x.sum(), lose=100 * (x < 0).mean(), run=bst, dd=mdd)
def fmt(m):
    if not m: return "too few"
    return f"days={m['days']}|spd={m['spd']:.1f}|ROI={m['roi']:+.1f}|25/26={m['r26']:+.1f}({m['d26']}d)|26/27={m['r27']:+.1f}({m['d27']}d)|units={m['units']:+.0f}|lose%={m['lose']:.0f}|run={m['run']}|DD={m['dd']:.1f}"

def known_fn(mode, seed=""):
    def f(l):
        sp, sf = l["sp"], l["sf"]
        if mode == "none": return False
        if mode == "pickD": return sp in ("Out", "Doubtful")
        if mode == "pickQ": return sp in ("Out", "Doubtful", "Questionable")
        if mode == "final": return sf == "Out" or sp == "Out"
        h = random.Random(f"{seed}{l['d']}{l['pid']}").random()
        if mode == "c80": return (sf == "Out" or sp == "Out") and h < .8
        if mode == "c50": return (sf == "Out" or sp == "Out") and h < .5
        if mode == "pickQ+c80": return sp in ("Out", "Doubtful", "Questionable") or (sf == "Out" and h < .8)
        raise ValueError(mode)
    return f

def simulate(legs, qb, size, ns, PRICE, order="desc", cal=None, realv=False, know="none", CAP=2, SHARE=1, tmin=None, tmax=None):
    kf = known_fn(know)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None:
            if tmin and l["d"] < tmin: continue
            if tmax and l["d"] >= tmax: continue
            day[l["d"]].append(l)
    flex = size >= 3; res = []
    for d in sorted(day):
        if order == "desc": key = lambda x: -x["hre"]
        elif order == "asc": key = lambda x: x["hre"]
        elif order == "cal": key = lambda x: -cal.get((x["b"], x["rk"]), 0.0)
        else: key = lambda x: random.Random(f"1o{d}{x['pid']}{x['b']}").random()
        C = [c for c in sorted(day[d], key=key) if not (realv and kf(c))]
        slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < size: break
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
            slips.append(ps)
            p = (pay_void(PRICE, size, flex, cur) if realv else pay(PRICE, size, flex, cur)) - 1.0
            res.append((d, p, float(np.mean([c["hre"] for c in cur]))))
    return res

CFGS = [("UD4x6", "underdog", "UD", .535, 4, 4, 6, None), ("UD2x3", "underdog", "UD", .54, 5, 2, 3, None), ("PP5x6", "prizepicks", "PP", .54, 5, 5, 6, ["regular"])]

def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    common = load_common(conn); pidname, inj, tl, mins = common
    tmm = {}
    for p_, L in tl.items():
        for g_, t_ in L: tmm[(p_, g_)] = t_
    print(f"LOAD|roster_names={len(pidname)}|inj_rows={len(inj)}|inj_range={min(k[0] for k in inj)}..{max(k[0] for k in inj)}", flush=True)
    wide = {}
    if "S1" in SECT or "S2" in SECT or "S3" in SECT:
        for app in ("underdog", "prizepicks"):
            rows, gk, bt = load_app(conn, app, "2024-10-01", common, wide=True)
            wide[app] = rows
            print(f"LOADW|{app}|rows={len(rows)}|void={sum(r['void'] for r in rows)}", flush=True)
    def season(d): return "24/25" if d < D("2025-07-01") else ("25/26" if d < D("2026-07-01") else "26/27")
    if "S1" in SECT:
        for app, rows in wide.items():
            for lab, flt in (("all", lambda r: True), ("hre>=.535", lambda r: r["h"] >= .535)):
                g = collections.defaultdict(lambda: [0, 0, 0.0, 0.0, 0])
                for r in rows:
                    if not flt(r): continue
                    k = (season(r["d"]), r["sp"] or ("noinj" if season(r["d"]) != "26/27" else "n/a"))
                    a = g[k]; a[0] += 1; a[1] += r["void"]
                    if not r["void"]:
                        a[2] += r["won"]; a[3] += r["h"]; a[4] += 1
                for k in sorted(g):
                    a = g[k]
                    print(f"S1|{app}|{lab}|{k[0]}|status_at_pick={k[1]}|n={a[0]}|void%={100*a[1]/a[0]:.1f}|wr_played={a[2]/max(a[4],1):.3f}|hre={a[3]/max(a[4],1):.3f}|resid={100*(a[2]-a[3])/max(a[4],1):+.1f}")
                # Q status_final
                g2 = collections.defaultdict(lambda: [0, 0])
                for r in rows:
                    if not flt(r) or r["sp"] is None: continue
                    k = (season(r["d"]), r["sp"], r["sf"]); g2[k][0] += 1; g2[k][1] += r["void"]
                for k in sorted(g2):
                    if g2[k][0] >= 30: print(f"S1b|{app}|{lab}|{k[0]}|pick={k[1]}|final={k[2]}|n={g2[k][0]}|void%={100*g2[k][1]/g2[k][0]:.1f}")
            # build hour (true builds only)
            g = collections.defaultdict(lambda: [0, 0, 0, 0])
            for r in rows:
                if r["bh"] is None or r["d"] < D("2026-10-01"): continue
                a = g[r["bh"]]; a[0] += 1; a[1] += r["void"]
                if r["h"] >= .535: a[2] += 1; a[3] += r["void"]
            for h in sorted(g): print(f"S1h|{app}|buildhour_since_midnightUTC={h}|n={g[h][0]}|void%={100*g[h][1]/g[h][0]:.1f}|hre>=.535 n={g[h][2]}|void%={100*g[h][3]/max(g[h][2],1):.1f}")
            # by date for 26/27 true builds
            g = collections.defaultdict(lambda: [0, 0, 0, 0, set()])
            for r in rows:
                if r["bh"] is None or r["d"] < D("2026-10-01"): continue
                a = g[r["d"]]; a[0] += 1; a[1] += r["void"]; a[4].add(r["bh"])
                if r["h"] >= .535: a[2] += 1; a[3] += r["void"]
            for d in sorted(g): print(f"S1d|{app}|{d}|hours={sorted(g[d][4])}|n={g[d][0]}|void%={100*g[d][1]/g[d][0]:.1f}|hre>=.535 n={g[d][2]} void%={100*g[d][3]/max(g[d][2],1):.1f}")
        for r in conn.execute("select game_date, comp, status, hits, voids, board_built_at, snapshot_at from nba_research.shadow_slips order by 1,2"): print("SHADOW|", r)
        for r in conn.execute("select game_date, app, cand, structure, status, hits, voids, board_built_at, built_at from nba_score.final_slips order by 1,2,3"): print("FINAL|", r)
    if "S2" in SECT:
        for app, rows in wide.items():
            for lab, flt in (("all", lambda r: True), ("hre>=.535", lambda r: r["h"] >= .535)):
                for ss in ("24/25", "25/26"):
                    for sp in (None, "Available", "Probable", "Questionable", "Doubtful", "Out"):
                        L = [r for r in rows if flt(r) and season(r["d"]) == ss and r["sp"] == sp]
                        if len(L) < 30: continue
                        P = [r for r in L if not r["void"]]
                        v = sum(r["void"] for r in L) / len(L)
                        wr = np.mean([r["won"] for r in P]); h = np.mean([r["h"] for r in P]); vv = np.mean([r["won"] * r["mm"] for r in P])
                        # EV per leg incl void as refund (1.0 stake-return => contributes neutral): value per posted leg
                        lm = [r["min"] for r in P if r["min"] is not None]
                        print(f"S2|{app}|{lab}|{ss}|pick={sp}|n={len(L)}|void%={100*v:.1f}|wr_played={wr:.3f}|hre={h:.3f}|resid={100*(wr-h):+.1f}|v_avg={vv:.3f}|min<15%={100*np.mean([m<15 for m in lm]):.1f}")
    if "S3" in SECT:
        for app, rows in wide.items():
            P = [r for r in rows if not r["void"]]
            for ss in ("24/25", "25/26", "26/27"):
                for lt in ("all", "regular"):
                    L = [r for r in P if season(r["d"]) == ss and (lt == "all" or r["lt"] == lt)]
                    if len(L) < 500: continue
                    hs = np.array([r["h"] for r in L]); ws = np.array([r["won"] for r in L])
                    qs = np.quantile(hs, np.linspace(0, 1, 11))
                    for i in range(10):
                        m = (hs >= qs[i]) & (hs <= qs[i + 1] if i == 9 else hs < qs[i + 1])
                        print(f"S3dec|{app}|{ss}|{lt}|dec{i+1}|n={m.sum()}|hre={hs[m].mean():.3f}|wr={ws[m].mean():.3f}|resid={100*(ws[m].mean()-hs[m].mean()):+.1f}")
                    # logistic slope
                    x = hs - hs.mean(); b = np.cov(x, ws)[0, 1] / x.var()
                    print(f"S3slope|{app}|{ss}|{lt}|n={len(L)}|linear slope wr on hre={b:.2f} (1=calibrated)|mean hre={hs.mean():.3f}|mean wr={ws.mean():.3f}")
            # fixed bands
            bands = [(.0, .5), (.5, .52), (.52, .535), (.535, .55), (.55, .57), (.57, .60), (.60, 1.0)]
            for ss in ("25/26", "26/27"):
                for (a, b) in bands:
                    L = [r for r in P if season(r["d"]) == ss and a <= r["h"] < b]
                    if len(L) >= 50:
                        print(f"S3band|{app}|{ss}|[{a},{b})|n={len(L)}|hre={np.mean([r['h'] for r in L]):.3f}|wr={np.mean([r['won'] for r in L]):.3f}|v={np.mean([r['won']*r['mm'] for r in L]):.3f}")
            # by prop for hre>=.535
            for ss in ("25/26", "26/27"):
                g = collections.defaultdict(list)
                for r in P:
                    if season(r["d"]) == ss and r["h"] >= .535: g[r["p"]].append(r)
                for p in sorted(g):
                    if len(g[p]) >= 100: print(f"S3prop|{app}|{ss}|{p}|n={len(g[p])}|hre={np.mean([r['h'] for r in g[p]]):.3f}|wr={np.mean([r['won'] for r in g[p]]):.3f}|resid={100*(np.mean([r['won'] for r in g[p]])-np.mean([r['h'] for r in g[p]])):+.1f}")
    # simulations -------------------------------------------------------------
    if "S3" in SECT or "S4" in SECT or "S5" in SECT:
        for name, app, price, T, RK, size, ns, lts in CFGS:
            rows, gk, bt = load_app(conn, app, "2025-07-01", common, lts=lts)
            for realv in (False, True):
                if realv and "S4" not in SECT: continue
                legs = mk_legs(rows, tl, RK, realv); fill_team(legs, tmm)
                qual, qb, ex = qualify(legs, RK, T, 60, 15, wf=False)
                print(f"CFG|{name}|realv={realv}|legs={len(legs)}|void_legs={sum(l['void'] for l in legs)}|qualified={len(qual)}", flush=True)
                if "S4" in SECT:
                    for kn in (["none"] if not realv else ["none", "pickD", "pickQ", "final", "c80", "c50", "pickQ+c80"]):
                        res = simulate(legs, qb, size, ns, price, "desc", realv=realv, know=kn)
                        print(f"S4|{name}|realv={realv}|recheck={kn}|{fmt(metrics(res))}", flush=True)
                if not realv and "S3" in SECT:
                    # rank wr within qualified pool legs, by season
                    g = collections.defaultdict(lambda: [0, 0.0, 0.0])
                    for l in legs:
                        if l["b"] in qb and l["rk"] <= qb[l["b"]] and not l["void"]:
                            a = g[(l["blk"], l["rk"])]; a[0] += 1; a[1] += l["won"]; a[2] += l["hre"]
                    for k in sorted(g): print(f"S3rank|{name}|{'25/26' if k[0]==1 else '26/27'}|rank{k[1]}|n={g[k][0]}|hre={g[k][2]/g[k][0]:.3f}|wr={g[k][1]/g[k][0]:.3f}")
                    res = simulate(legs, qb, size, ns, price, "desc")
                    for ss, lo, hi in (("25/26", D("2025-07-01"), D("2026-07-01")), ("26/27", D("2026-07-01"), D("2030-01-01"))):
                        R = [x for x in res if lo <= x[0] < hi]
                        if len(R) < 30: continue
                        mh = np.array([x[2] for x in R]); pp = np.array([x[1] for x in R]); q = np.quantile(mh, [0, .2, .4, .6, .8, 1])
                        for i in range(5):
                            m = (mh >= q[i]) & (mh <= q[i + 1] if i == 4 else mh < q[i + 1])
                            print(f"S3slipq|{name}|{ss}|Q{i+1}|n={m.sum()}|mean_hre={mh[m].mean():.3f}|ROI={100*pp[m].mean():+.1f}")
                    # also per-leg hre quintile within pool legs
                    for blkk, ss in ((1, "25/26"), (2, "26/27")):
                        L = [l for l in legs if l["b"] in qb and l["rk"] <= qb[l["b"]] and not l["void"] and l["blk"] == blkk]
                        if len(L) < 200: continue
                        hs = np.array([l["hre"] for l in L]); ws = np.array([l["won"] * l["mm"] for l in L]); q = np.quantile(hs, [0, .2, .4, .6, .8, 1])
                        for i in range(5):
                            m = (hs >= q[i]) & (hs <= q[i + 1] if i == 4 else hs < q[i + 1])
                            print(f"S3poolq|{name}|{ss}|Q{i+1}|n={m.sum()}|hre={hs[m].mean():.3f}|v={ws[m].mean():.3f}|wr={np.mean([l['won'] for l,mm in zip(L,m) if mm]):.3f}")
                if not realv and "S5" in SECT:
                    # walk-forward: qualification on block 1 only; evaluate train (25/26) and test (26/27)
                    qualw, qbw, ex = qualify(legs, RK, T, 60, 15, wf=True)
                    prior = float(np.mean(list(qualw.values()))) if qualw else .5
                    cal = {}
                    for (b, r, k), e in ex.items():
                        if k == 1: cal[(b, r)] = (e[1] + 30 * prior) / (e[0] + 30)
                    print(f"WFQ|{name}|wf_qualified={len(qualw)} (owner both-season qualified={len(qual)})|overlap={len(set(qualw)&set(qual))}", flush=True)
                    for qlab, qbb in (("WFqual", qbw), ("ownerqual", qb)):
                        for order in ("desc", "asc", "rand", "cal"):
                            tr = simulate(legs, qbb, size, ns, price, order, cal=cal, tmax=D("2026-07-01"))
                            te = simulate(legs, qbb, size, ns, price, order, cal=cal, tmin=D("2026-07-01"))
                            med = float(np.median([m for _, _, m in tr])) if tr else None
                            for stk in (0, -1, 1):
                                mt = metrics(tr, stk, med); me = metrics(te, stk, med)
                                print(f"S5|{name}|{qlab}|order={order}|STK={stk}|TRAIN25/26 {fmt(mt) if mt else 'few'}|TEST26/27 {fmt(me) if me else 'few'}", flush=True)
if __name__ == "__main__": main()
