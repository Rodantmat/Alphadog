#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS. Re-rank legs inside buckets by hit_rate_est + walk-forward shrunk residual per (side,feature,bin), then pool-method qualification + slip ROI.
Env: APP(underdog|prizepicks) CFG(name) FEATS(comma|none|all) LAM(float) KEY(side|prop) K(shrink n, 400) TOPN(15)
Features: rest, mintr, form, home, oppdef, pace, tmout, blow, ref. Adjustment uses ONLY legs from prior days (walk-forward)."""
import os, datetime as dt, collections, bisect, statistics as st
import numpy as np, psycopg
D = dt.date.fromisoformat
APP = os.environ.get("APP", "underdog"); FEATS = os.environ.get("FEATS", "all"); LAM = float(os.environ.get("LAM", "1")); KEY = os.environ.get("KEY", "side")
K = float(os.environ.get("K", "400")); TOPN = int(os.environ.get("TOPN", "15")); SWEEP = os.environ.get("SWEEP", "1")
ALLF = ["rest", "mintr", "form", "home", "oppdef", "pace", "tmout", "blow", "ref"]
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}; PPF = {3: {3: 3.0, 2: 1.0}, 4: {4: 6.0, 5: 0, 3: 1.5}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.25}}
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
def blk(d): return 2 if d >= D("2026-07-01") else 1
def payud(n, flex, legs):
    h = sum(l["won"] for l in legs); mmall = np.prod([l["mm"] for l in legs]); mmw = np.prod([l["mm"] for l in legs if l["won"]])
    if not flex: return 3.5 * mmall if h == n else 0.0
    if n in FLEX:
        top, sec = FLEX[n]
        return top * mmall if h == n else (sec * mmw if h == n - 1 else 0.0)
    tab = FLEX5 if n == 5 else FLEX6
    return tab.get(int(h), 0.0) * (mmall if h == n else mmw)
def paypp(n, flex, legs):
    h = sum(l["won"] for l in legs)
    return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
STAT = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",), "blocks": ("blk",), "turnovers": ("tov",),
        "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "stocks": ("stl", "blk"), "fantasy_score": ("fp",)}
OUT = []; BASEQ = {}
_p = print
def print(*a, **k):
    _p(*a, **k); OUT.append(" ".join(str(x) for x in a))
def save(conn):
    try:
        conn.execute("create table if not exists nba_research.x_factors_out(tag text, ts timestamptz default now(), line text)")
        tag = os.environ.get("RUNTAG", "t")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_factors_out(tag,line) values (%s,%s)", [(tag, l) for l in OUT])
        conn.commit(); _p("SAVED", len(OUT))
    except Exception as e: _p("SAVEFAIL", e)
def main():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_',''), line from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""" + (" and line_type='regular'" if APP == "prizepicks" else ""), (APP,)).fetchall()
    # game log
    G = collections.defaultdict(list); TG = collections.defaultdict(dict); gm = {}
    for r in conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, matchup, min, pts, reb, ast, fg3m, stl, blk, tov, nba_fantasy_pts, pf, fga, fta, plus_minus, game_id
        from nba_stats.player_game_log where game_date>=date '2025-04-01' and min is not null order by game_date"""):
        pid, d, tm, mu, mi, pts, reb, ast, f3, stl, blk_, tov, fp, pf, fga, fta, pm, gid = r
        f = lambda x: float(x) if x is not None else 0.0
        s = dict(pts=f(pts), reb=f(reb), ast=f(ast), fg3m=f(f3), stl=f(stl), blk=f(blk_), tov=f(tov), fp=f(fp), min=f(mi), pf=f(pf), pace=f(fga) + .44 * f(fta) + f(tov), pm=f(pm))
        home = " vs. " in mu; ab = mu.split()[0]; opp = mu.split()[-1]
        G[pid].append((d, s, tm, ab, opp, home, gid))
        t = TG[gid].setdefault(ab, dict(d=d, opp=opp, home=home, pid={}, tot=collections.Counter()))
        t["pid"][pid] = s["min"]
        for k_, v_ in s.items(): t["tot"][k_] += v_
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    # team game list: team abbr -> [(date, gid)] with totals for/against
    TL = collections.defaultdict(list)
    for gid, tt in TG.items():
        for ab, t in tt.items():
            o = tt.get(t["opp"])
            if o: TL[ab].append((t["d"], gid, t["tot"], o["tot"], o["pid"] and t["pid"]))
    for ab in TL: TL[ab].sort(key=lambda x: x[0])
    TLD = {ab: [x[0] for x in L] for ab, L in TL.items()}
    # league avg per game by stat (rough, season to date ignored: use global means)
    lg = collections.defaultdict(list)
    for ab, L in TL.items():
        for d, gid, a, b, _ in L: 
            for k_ in ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fp", "pace"): lg[k_].append(a[k_])
    lgm = {k_: sum(v) / len(v) for k_, v in lg.items()}
    # refs
    refs = {}; rp = collections.defaultdict(lambda: [0, 0.0]); refgames = []
    try:
        for gd, ha, o1, o2, o3, o4 in conn.execute("select game_date, home_abbr, o1,o2,o3,o4 from nba_research.ref_history order by game_date"):
            refgames.append((gd, ha, [x for x in (o1, o2, o3, o4) if x]))
    except Exception as e: print("refwarn", e)
    # per-game total pf by (date, home abbr)
    pfg = {}
    for gid, tt in TG.items():
        tot = 0; hab = None; d = None
        for ab, t in tt.items():
            tot += t["tot"]["pf"]; d = t["d"]
            if t["home"]: hab = ab
        if hab: pfg[(d, hab)] = tot
    refcrew = {}  # (date,home)-> crew mean of prior ref avg pf (walk-forward)
    for gd, ha, crew in sorted(refgames, key=lambda x: x[0]):
        v = [rp[o][1] / rp[o][0] for o in crew if rp[o][0] >= 15]
        if v: refcrew[(gd, ha)] = sum(v) / len(v)
        t = pfg.get((gd, ha))
        if t:
            for o in crew: rp[o][0] += 1; rp[o][1] += t
    print(f"INFO|refgames={len(refgames)}|refcrew={len(refcrew)}|legs={len(rows)}", flush=True)
    def lastn(arr, i, n): return arr[max(0, i - n):i]
    # candidate selection: top TOPN per bucket-day by baseline hre
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid, line in rows: by[(d, s, p, lt)].append((float(h), float(w), float(mm), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for h, w, mm, pid in L[:TOPN]:
            gl = G.get(pid); 
            if not gl: continue
            i = bisect.bisect_left(GD[pid], d)
            if i >= len(gl) or gl[i][0] != d: continue
            cur = gl[i]; prev = gl[:i]
            team = cur[3]; opp = cur[4]; home = cur[5]; gid = cur[6]
            fe = {}
            fe["home"] = "H" if home else "A"
            if prev:
                gap = (d - prev[-1][0]).days
                fe["rest"] = "b2b" if gap <= 1 else ("1d" if gap == 2 else ("2-4d" if gap <= 5 else "long"))
                m3 = [x[1]["min"] for x in prev[-3:]]; m15 = [x[1]["min"] for x in prev[-15:]]
                if len(m15) >= 8:
                    dm = sum(m3) / len(m3) - sum(m15) / len(m15); fe["mintr"] = "up" if dm > 2 else ("down" if dm < -2 else "flat")
                keys = STAT.get(p)
                if keys and len(prev) >= 12:
                    vals = [sum(x[1][k_] for k_ in keys) for x in prev[-20:]]; sd = st.pstdev(vals) or 1.0
                    z = (sum(vals[-5:]) / 5 - sum(vals) / len(vals)) / sd; fe["form"] = "hot" if z > .4 else ("cold" if z < -.4 else "flat")
                # teammate out minutes
                tg = TG[gid].get(team)
                if tg:
                    out = 0.0
                    # rotation players: avg min last 15 >=20 and in team's previous games
                    cand = set()
                    for dd, g2, a, b, _ in TL[team][max(0, bisect.bisect_left(TLD[team], d) - 5):bisect.bisect_left(TLD[team], d)]:
                        cand |= set(TG[g2][team]["pid"].keys())
                    for q in cand:
                        if q in tg["pid"] or q == pid: continue
                        qi = bisect.bisect_left(GD[q], d); qm = [x[1]["min"] for x in lastn(G[q], qi, 15)]
                        if len(qm) >= 5 and sum(qm) / len(qm) >= 20: out += sum(qm) / len(qm)
                    fe["tmout"] = "none" if out == 0 else ("some" if out < 45 else "lots")
                # opp def / pace / blowout
                if opp in TL and team in TL:
                    j = bisect.bisect_left(TLD[opp], d); o_l = TL[opp][max(0, j - 15):j]
                    j2 = bisect.bisect_left(TLD[team], d); t_l = TL[team][max(0, j2 - 15):j2]
                    if len(o_l) >= 8 and len(t_l) >= 8:
                        if keys:
                            ka = sum(sum(x[3][k_] for k_ in keys) for x in o_l) / len(o_l); kl = sum(lgm[k_] for k_ in keys)
                            r_ = ka / kl; fe["oppdef"] = "soft" if r_ > 1.03 else ("tough" if r_ < .97 else "avg")
                        pc = (sum(x[2]["pace"] for x in o_l) / len(o_l) + sum(x[2]["pace"] for x in t_l) / len(t_l)) / 2
                        fe["pace"] = "fast" if pc > lgm["pace"] * 1.02 else ("slow" if pc < lgm["pace"] * .98 else "mid")
                        mo = sum(x[2]["pm"] for x in o_l) / len(o_l); mt = sum(x[2]["pm"] for x in t_l) / len(t_l)
                        dv = abs(mt - mo); fe["blow"] = "big" if dv > 15 else ("mid" if dv > 7 else "close")
                hab = team if home else opp
                rv = refcrew.get((d, hab))
                if rv is not None: fe["ref"] = rv
            legs.append(dict(d=d, b=(s, p, lt), hre=h, won=w, mm=mm, pid=pid, team=team, fe=fe, blk=blk(d), res=w - h))
    # ref to bins by tercile
    rvs = sorted(l["fe"]["ref"] for l in legs if "ref" in l["fe"])
    if rvs:
        c1, c2 = rvs[len(rvs) // 3], rvs[2 * len(rvs) // 3]
        for l in legs:
            if "ref" in l["fe"]: v = l["fe"]["ref"]; l["fe"]["ref"] = "lowpf" if v < c1 else ("highpf" if v > c2 else "midpf")
    print(f"INFO|candidate_legs={len(legs)}|feat_cov=" + ",".join(f"{f}:{sum(1 for l in legs if f in l['fe'])/len(legs):.2f}" for f in ALLF), flush=True)
    # standalone signal table: residual by (side,feat,bin) per season
    tab = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for f, b in l["fe"].items(): a = tab[(l["b"][0], f, b, l["blk"])]; a[0] += 1; a[1] += l["res"]
    for k_ in sorted(tab):
        if k_[3] == 1:
            a1 = tab[k_]; a2 = tab.get((k_[0], k_[1], k_[2], 2), [0, 0])
            print(f"SIG|{k_[0]}|{k_[1]}|{k_[2]}|n1={a1[0]}|res1={a1[1]/a1[0]:+.4f}|n2={a2[0]}|res2={(a2[1]/a2[0] if a2[0] else float('nan')):+.4f}")
    # walk-forward adjusted score
    def run(feats, lam, key):
        S = collections.defaultdict(lambda: [0, 0.0])
        bd = collections.defaultdict(list)
        for l in legs: bd[l["d"]].append(l)
        for d in sorted(bd):
            for l in bd[d]:
                adj = 0.0
                for f in feats:
                    b = l["fe"].get(f)
                    if b is None: continue
                    kk = (l["b"][0] if key == "side" else (l["b"][0], l["b"][1]), f, b); n, sm = S[kk]
                    adj += (sm / n) * n / (n + K) if n else 0.0
                l["sc"] = l["hre"] + lam * adj
            for l in bd[d]:
                for f in feats:
                    b = l["fe"].get(f)
                    if b is None: continue
                    a = S[(l["b"][0] if key == "side" else (l["b"][0], l["b"][1]), f, b)]; a[0] += 1; a[1] += l["res"]
        return
    def evaluate(cfgname, T, RK, size, ns, flex, N1=60, N2=15, CAP=2, SHARE=1, fixed=None):
        b2 = collections.defaultdict(list)
        for l in legs: b2[(l["d"], l["b"])].append(l)
        agg = collections.defaultdict(lambda: [0, 0.0]); rk = {}
        for (d, b), L in b2.items():
            L.sort(key=lambda x: -x["sc"])
            for i, l in enumerate(L[:RK]):
                l["rk"] = i + 1
                for r in range(i + 1, RK + 1): a = agg[(b, r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
        qual = {}
        for (b, r, k), a in agg.items():
            if k != 1: continue
            a2 = agg.get((b, r, 2))
            if not a2: continue
            v1, v2 = a[1] / a[0], a2[1] / a2[0]
            if a[0] >= N1 and a2[0] >= N2 and v1 >= T and v2 >= T: qual[(b, r)] = (v1, v2)
        qb = {}
        for (b, r) in qual: qb[b] = max(qb.get(b, 0), r)
        if fixed is not None: qb = fixed
        BASEQ[cfgname] = BASEQ.get(cfgname) or dict(qb)
        day = collections.defaultdict(list)
        for (d, b), L in b2.items():
            if b in qb:
                for l in L[:qb[b]]: day[d].append(l)
        pool = {}
        for M in (3, 6):
            a = [[0, 0.0], [0, 0.0]]
            for d in day:
                for l in sorted(day[d], key=lambda x: -x["sc"])[:M]: a[blk(d) - 1][0] += 1; a[blk(d) - 1][1] += l["won"] * l["mm"]
            pool[M] = f"v{M}={a[0][1]/max(a[0][0],1):.3f}/{a[1][1]/max(a[1][0],1):.3f}"
        res = []
        for d in sorted(day):
            C = sorted(day[d], key=lambda x: -x["sc"]); slips = []; pc = {}
            for _ in range(ns):
                cur = []; ts = set(); ps = set()
                for c in C:
                    if len(cur) == size: break
                    if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                    if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                    cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
                if len(cur) < size: break
                slips.append(ps); res.append((d, (payud(size, flex, cur) if APP == "underdog" else paypp(size, flex, cur)) - 1.0))
                for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
        if len(res) < 20: return f"{cfgname}|nq={len(qual)}|too few"
        dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
        for d, x in res: dd[d] += x; cnt[d] += 1
        ds = sorted(dd); x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds])
        m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27
        roi = lambda m: 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
        cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run_ = bst = 0
        for v in x:
            run_ = run_ + 1 if v < 0 else 0; bst = max(bst, run_)
        return f"{cfgname}|nq={len(qual)}|slips/day={n.mean():.1f}|ROI={roi(np.ones(len(ds),bool)):+.1f}%|2526={roi(m26):+.1f}%|2627={roi(m27):+.1f}%|lose%={100*(x<0).mean():.0f}|run={bst}|DD={mdd:.1f}u|units={x.sum():+.0f}|{pool[3]}|{pool[6]}"
    if APP == "underdog": CF = [("UD2x3", .54, 5, 2, 3, False), ("UD4x6", .535, 4, 4, 6, True)]
    else: CF = [("PP5x6", .54, 5, 5, 6, True), ("PP5x10rk7", .53, 7, 5, 10, True)]
    import random
    if FEATS == "placebo":
        run([], 0, KEY)
        for c in CF:
            if TOPN >= c[2]: print(f"PF|{APP}|feats=none|" + evaluate(*c), flush=True)
        for sd in range(int(os.environ.get("NSEED", "8"))):
            rnd = random.Random(sd)
            for l in legs: l["fe"]["rnd"] = rnd.choice("abc")
            run(["rnd"], LAM, KEY)
            for c in CF:
                if TOPN >= c[2]:
                    print(f"PF|{APP}|feats=placebo{sd}|lam={LAM}|" + evaluate(*c), flush=True)
                    print(f"FQ|{APP}|feats=placebo{sd}|lam={LAM}|" + evaluate(*c, fixed=BASEQ[c[0]]), flush=True)
        return
    sets = [("none", [])]
    if FEATS == "sweep": sets += [(f, [f]) for f in ALLF] + [("all", ALLF), ("rest+mintr+tmout", ["rest", "mintr", "tmout"]), ("form+oppdef+pace", ["form", "oppdef", "pace"])]
    else: sets = [(FEATS, ALLF if FEATS == "all" else FEATS.split(","))]
    for nm, fs in sets:
        for lam in ([LAM] if nm == "none" else [float(x) for x in os.environ.get("LAMS", str(LAM)).split(",")]):
            run(fs, lam, KEY)
            for c in CF:
                if TOPN < c[2]: continue
                print(f"PF|{APP}|feats={nm}|lam={lam}|key={KEY}|" + evaluate(*c), flush=True)
                if nm != "none": print(f"FQ|{APP}|feats={nm}|lam={lam}|key={KEY}|" + evaluate(*c, fixed=BASEQ[c[0]]), flush=True)
if __name__ == "__main__":
    main()
    save(psycopg.connect(os.environ["DATABASE_URL"]))
