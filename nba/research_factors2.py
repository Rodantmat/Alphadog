#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 2.
MODE=base   : reproduce ADDENDUM72 with the exact pool method (UD2x3 T.54 RK5, UD4x6 T.535 RK4, PP5x6 T.54 RK5) on the same legs.
MODE=resid  : LEG-LEVEL residual (won - hre) per (side,prop,feature,bin) per season, day-bootstrap CI, consistency screen, placebo null calibration.
MODE=slip   : slip-level test of residual-selected cells vs placebos, fit on one season and test on the other (fixed baseline qualification, FQ).
MODE=all    : base + resid + slip.
Env: APP(underdog|prizepicks) TOPN(10) B(1000) NPLAC(20) KS(10,20,40) LAM(1) K(300) NSEED(1) RUNTAG
Features are strictly pre-game (game log before the game date; schedule features use the team's own game list, which is known in advance)."""
import os, datetime as dt, collections, bisect, statistics as st, random
import numpy as np, psycopg
D = dt.date.fromisoformat
APP = os.environ.get("APP", "underdog"); MODE = os.environ.get("MODE", "all"); TOPN = int(os.environ.get("TOPN", "10"))
B = int(os.environ.get("B", "1000")); NPLAC = int(os.environ.get("NPLAC", "20")); KS = [int(x) for x in os.environ.get("KS", "10,20,40").split(",")]
LAM = float(os.environ.get("LAM", "1")); KSH = float(os.environ.get("K", "300")); NNOISE = int(os.environ.get("NNOISE", "10"))
OUT = []; _p = print
def print(*a, **k):
    _p(*a, **k); OUT.append(" ".join(str(x) for x in a))
def save(conn):
    try:
        conn.execute("create table if not exists nba_research.x_factors_out(tag text, ts timestamptz default now(), line text)")
        tag = os.environ.get("RUNTAG", "r2")
        with conn.cursor() as c: c.executemany("insert into nba_research.x_factors_out(tag,line) values (%s,%s)", [(tag, l[:3000]) for l in OUT])
        conn.commit(); _p("SAVED", len(OUT))
    except Exception as e: _p("SAVEFAIL", e)
def blk(d): return 2 if d >= D("2026-07-01") else 1
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.5)}; FLEX5 = {5: 10.0, 4: 2.5}; FLEX6 = {6: 25.0, 5: 2.6, 4: 0.25}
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
    if APP == "prizepicks": return PPF[n].get(int(h), 0.0) if flex else (PPP[n] if h == n else 0.0)
    return payud(n, flex, legs)
STAT = {"points": ("pts",), "rebounds": ("reb",), "assists": ("ast",), "threes_made": ("fg3m",), "steals": ("stl",), "blocks": ("blk",), "turnovers": ("tov",),
        "pra": ("pts", "reb", "ast"), "pts_reb": ("pts", "reb"), "pts_ast": ("pts", "ast"), "reb_ast": ("reb", "ast"), "stocks": ("stl", "blk"), "fantasy_score": ("fp",)}
TZ = dict(ATL=0, BOS=0, BKN=0, BRK=0, NYK=0, CHA=0, CHI=1, CLE=0, DAL=1, DEN=2, DET=0, GSW=3, HOU=1, IND=0, LAC=3, LAL=3, MEM=1, MIA=0, MIL=1, MIN=1, NOP=1, OKC=1, ORL=0, PHI=0, PHX=2.5, POR=3, SAC=3, SAS=1, TOR=0, UTA=2, WAS=0)
ALT = {"DEN", "UTA"}
FEATS = ["rest", "seq", "tz", "alt", "load", "ret", "role", "mintr", "form", "home", "oppdef", "pace", "blow", "refpf", "reffta"]
def load():
    conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""" + (" and line_type='regular'" if APP == "prizepicks" else "") + ("" if os.environ.get("NOORDER", "1") == "1" else " order by game_date, prop, side, line_type, replace(player_id,'nba_',''), line"), (APP,)).fetchall()
    G = collections.defaultdict(list); TG = collections.defaultdict(dict)
    for r in conn.execute("""select replace(player_id,'nba_',''), game_date, team_id, matchup, min, pts, reb, ast, fg3m, stl, blk, tov, nba_fantasy_pts, pf, fga, fta, plus_minus, game_id
        from nba_stats.player_game_log where game_date>=date '2024-10-01' and min is not null order by game_date"""):
        pid, d, tm, mu, mi, pts, reb, ast, f3, stl, blk_, tov, fp, pf, fga, fta, pm, gid = r
        f = lambda x: float(x) if x is not None else 0.0
        s = dict(pts=f(pts), reb=f(reb), ast=f(ast), fg3m=f(f3), stl=f(stl), blk=f(blk_), tov=f(tov), fp=f(fp), min=f(mi), pf=f(pf), fta=f(fta), pace=f(fga) + .44 * f(fta) + f(tov), pm=f(pm))
        home = " vs. " in mu; ab = mu.split()[0]; opp = mu.split()[-1]
        G[pid].append((d, s, tm, ab, opp, home, gid))
        t = TG[gid].setdefault(ab, dict(d=d, opp=opp, home=home, pid={}, tot=collections.Counter()))
        t["pid"][pid] = s["min"]
        for k_, v_ in s.items(): t["tot"][k_] += v_
    crew = collections.defaultdict(list)
    for gid, oid in conn.execute("select game_id, coalesce(nba_official_id::text, official_id::text) from nba_stats.game_officials"): crew[gid].append(oid)
    refgames = []
    for gid, c in crew.items():
        tt = TG.get(gid)
        if not tt: continue
        hab = next((ab for ab, t in tt.items() if t["home"]), None)
        if hab: refgames.append((next(iter(tt.values()))["d"], hab, c))
    refgames.sort(key=lambda x: x[0])
    return conn, tmm, rows, G, TG, refgames
def build(tmm, rows, G, TG, refgames):
    GD = {p: [x[0] for x in L] for p, L in G.items()}
    TL = collections.defaultdict(list)
    for gid, tt in TG.items():
        for ab, t in tt.items():
            o = tt.get(t["opp"])
            if o: TL[ab].append((t["d"], gid, t["tot"], o["tot"], t["home"], t["opp"]))
    for ab in TL: TL[ab].sort(key=lambda x: x[0])
    TLD = {ab: [x[0] for x in L] for ab, L in TL.items()}
    lg = collections.defaultdict(list)
    for ab, L in TL.items():
        for x in L:
            for k_ in ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fp", "pace"): lg[k_].append(x[2][k_])
    lgm = {k_: sum(v) / len(v) for k_, v in lg.items()}
    pfg = {}
    for gid, tt in TG.items():
        tp = tf = 0; hab = None; d = None
        for ab, t in tt.items():
            tp += t["tot"]["pf"]; tf += t["tot"]["fta"]; d = t["d"]
            if t["home"]: hab = ab
        if hab: pfg[(d, hab)] = (tp, tf)
    rp = collections.defaultdict(lambda: [0, 0.0, 0.0]); refc = {}
    for gd, ha, crew in refgames:
        v = [rp[o] for o in crew if rp[o][0] >= 15]
        if v: refc[(gd, ha)] = (sum(x[1] / x[0] for x in v) / len(v), sum(x[2] / x[0] for x in v) / len(v))
        t = pfg.get((gd, ha))
        if t:
            for o in crew: rp[o][0] += 1; rp[o][1] += t[0]; rp[o][2] += t[1]
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows: by[(d, s, p, lt)].append((float(h), float(w), float(mm if APP == "underdog" else 1.0), pid))
    legs = []; nofeat = 0
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for rk, (h, w, mm, pid) in enumerate(L[:TOPN]):
            leg = dict(d=d, b=(s, p, lt), rk=rk + 1, hre=h, won=w, mm=mm, pid=pid, team=tmm.get((pid, d)), blk=blk(d), res=w - h, fe={}, side=s, prop=p)
            legs.append(leg)
            gl = G.get(pid)
            if not gl: nofeat += 1; continue
            i = bisect.bisect_left(GD[pid], d)
            if i >= len(gl) or gl[i][0] != d: nofeat += 1; continue
            cur = gl[i]; prev = gl[:i]; team = cur[3]; opp = cur[4]; home = cur[5]; fe = leg["fe"]
            fe["home"] = "H" if home else "A"
            ti = bisect.bisect_left(TLD.get(team, []), d)
            tl = TL.get(team, [])
            if ti > 0 and ti < len(tl) and tl[ti][0] == d:
                pg = tl[ti - 1]; gap = (d - pg[0]).days
                fe["rest"] = "b2b" if gap <= 1 else ("1d" if gap == 2 else ("2-4d" if gap <= 5 else "long"))
                if gap <= 1: fe["seq"] = ("H" if pg[4] else "A") + ("H" if home else "A")
                loc_prev = team if pg[4] else pg[5]; loc_cur = team if home else opp
                if loc_prev in TZ and loc_cur in TZ:
                    sh = TZ[loc_cur] - TZ[loc_prev]
                    fe["tz"] = "east" if sh <= -1 else ("west" if sh >= 1 else "none")
                n4 = sum(1 for x in tl[max(0, ti - 3):ti] if (d - x[0]).days <= 3); n6 = sum(1 for x in tl[max(0, ti - 5):ti] if (d - x[0]).days <= 5)
                fe["load"] = "4in6" if n6 >= 3 else ("3in4" if n4 >= 2 else "light")
                # return from absence: team games played since player's last game
                if prev:
                    lastd = prev[-1][0]; tg_between = sum(1 for x in tl[max(0, ti - 12):ti] if x[0] > lastd)
                    fe["ret"] = "ret" if tg_between >= 3 else ("miss1-2" if tg_between >= 1 else "played")
            alt = "none"
            if (home and team in ALT): alt = "home_alt"
            elif ((not home) and opp in ALT): alt = "visit_alt"
            fe["alt"] = alt
            if prev:
                m10 = [x[1]["min"] for x in prev[-10:]]
                if len(m10) >= 5: a = sum(m10) / len(m10); fe["role"] = "heavy" if a >= 30 else ("mid" if a >= 22 else "bench")
                m3 = [x[1]["min"] for x in prev[-3:]]; m15 = [x[1]["min"] for x in prev[-15:]]
                if len(m15) >= 8:
                    dm = sum(m3) / len(m3) - sum(m15) / len(m15); fe["mintr"] = "up" if dm > 2 else ("down" if dm < -2 else "flat")
                keys = STAT.get(p)
                if keys and len(prev) >= 12:
                    vals = [sum(x[1][k_] for k_ in keys) for x in prev[-20:]]; sd = st.pstdev(vals) or 1.0
                    z = (sum(vals[-5:]) / 5 - sum(vals) / len(vals)) / sd; fe["form"] = "hot" if z > .4 else ("cold" if z < -.4 else "flat")
                if opp in TL and team in TL:
                    j = bisect.bisect_left(TLD[opp], d); o_l = TL[opp][max(0, j - 15):j]; j2 = bisect.bisect_left(TLD[team], d); t_l = TL[team][max(0, j2 - 15):j2]
                    if len(o_l) >= 8 and len(t_l) >= 8:
                        if keys:
                            ka = sum(sum(x[3][k_] for k_ in keys) for x in o_l) / len(o_l); kl = sum(lgm[k_] for k_ in keys)
                            r_ = ka / kl; fe["oppdef"] = "soft" if r_ > 1.03 else ("tough" if r_ < .97 else "avg")
                        pc = (sum(x[2]["pace"] for x in o_l) / len(o_l) + sum(x[2]["pace"] for x in t_l) / len(t_l)) / 2
                        fe["pace"] = "fast" if pc > lgm["pace"] * 1.02 else ("slow" if pc < lgm["pace"] * .98 else "mid")
                        mo = sum(x[2]["pm"] for x in o_l) / len(o_l); mt = sum(x[2]["pm"] for x in t_l) / len(t_l)
                        dv = abs(mt - mo); fe["blow"] = "big" if dv > 15 else ("mid" if dv > 7 else "close")
                rv = refc.get((d, team if home else opp))
                if rv is not None: leg["_rv"] = rv
    rv1 = sorted(l["_rv"][0] for l in legs if "_rv" in l); rv2 = sorted(l["_rv"][1] for l in legs if "_rv" in l)
    if rv1:
        a1, b1 = rv1[len(rv1) // 3], rv1[2 * len(rv1) // 3]; a2, b2 = rv2[len(rv2) // 3], rv2[2 * len(rv2) // 3]
        for l in legs:
            if "_rv" in l:
                x, y = l.pop("_rv"); l["fe"]["refpf"] = "lowpf" if x < a1 else ("highpf" if x > b1 else "midpf"); l["fe"]["reffta"] = "lowfta" if y < a2 else ("highfta" if y > b2 else "midfta")
    # centre residuals per (side,prop,line_type,rank,season): removes the top-of-bucket winner's-curse offset so cells measure RELATIVE effects
    cm = collections.defaultdict(lambda: [0, 0.0])
    for l in legs: a = cm[(l["b"], l["rk"], l["blk"])]; a[0] += 1; a[1] += l["res"]
    for l in legs: a = cm[(l["b"], l["rk"], l["blk"])]; l["res"] = l["res"] - a[1] / a[0]
    print(f"INFO|app={APP}|legs={len(legs)}|nofeat={nofeat}|cov=" + ",".join(f"{f}:{sum(1 for l in legs if f in l['fe'])/len(legs):.2f}" for f in FEATS), flush=True)
    return legs
CFGS_UD = [("UD2x3", .54, 5, 2, 3, False), ("UD4x6", .535, 4, 4, 6, True)]; CFGS_PP = [("PP5x6", .54, 5, 5, 6, True)]
def evaluate(legs, cfg, key="hre", fixed=None, fine=False, CAP=2, SHARE=1):
    name, T, RK, size, ns, flex = cfg
    b2 = collections.defaultdict(list)
    for l in legs: b2[(l["d"], l["b"])].append(l)
    agg = collections.defaultdict(lambda: [0, 0.0])
    for (d, b), L in b2.items():
        L.sort(key=lambda x: -x[key])
        for i, l in enumerate(L[:RK]):
            l["_rk"] = i + 1
            for r in range(i + 1, RK + 1): a = agg[(b, r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qual = {}
    for (b, r, k), a in agg.items():
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if not a2: continue
        v1, v2 = a[1] / a[0], a2[1] / a2[0]
        if a[0] >= 60 and a2[0] >= 15 and v1 >= T and v2 >= T: qual[(b, r)] = (v1, v2)
    qb = {}
    for (b, r) in qual: qb[b] = max(qb.get(b, 0), r)
    if fixed is not None: qb = fixed
    day = collections.defaultdict(list)
    for (d, b), L in b2.items():
        if b in qb:
            for l in L[:qb[b]]:
                if l["team"] is not None: day[d].append(l)
    res = []
    for d in sorted(day):
        C = sorted(day[d], key=lambda x: -x[key]); slips = []; pc = {}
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
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d, x in res: dd[d] += x; cnt[d] += 1
    return qb, dd, cnt
def summarize(dd, cnt):
    ds = sorted(dd)
    if not ds: return "none"
    x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds]); m27 = np.array([d >= D("2026-07-01") for d in ds]); m26 = ~m27
    roi = lambda m: 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run_ = bst = 0
    for v in x:
        run_ = run_ + 1 if v < 0 else 0; bst = max(bst, run_)
    return f"days={len(ds)}|slips/day={n.mean():.1f}|ROI={roi(np.ones(len(ds),bool)):+.1f}%|2526={roi(m26):+.1f}%|2627={roi(m27):+.1f}%|lose%={100*(x<0).mean():.0f}|run={bst}|DD={mdd:.1f}u"
def season_roi(dd, cnt, season):
    ds = [d for d in dd if blk(d) == season]; n = sum(cnt[d] for d in ds)
    return (100 * sum(dd[d] for d in ds) / n if n else float("nan")), n
def mode_base(legs):
    for cfg in (CFGS_UD if APP == "underdog" else CFGS_PP):
        qb, dd, cnt = evaluate(legs, cfg)
        print(f"BASE|{cfg[0]}|nbuckets={len(qb)}|{summarize(dd, cnt)}", flush=True)
def cells_of(l, prop_mode):
    out = []
    for f, b in l["fe"].items(): out.append((l["side"], l["prop"] if prop_mode else "ALL", f, b))
    return out
def accum(legs, prop_mode, feats_override=None):
    S = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0.0]))
    for l in legs:
        fe = l["fe"] if feats_override is None else feats_override(l)
        for f, b in fe.items():
            a = S[(l["side"], l["prop"] if prop_mode else "ALL", f, b)][l["d"]]; a[0] += 1; a[1] += l["res"]
    return S
def boot_cells(S, days, B, rng):
    """returns dict cell-> (n1,res1,lo1,hi1,n2,res2,lo2,hi2,res,lo,hi) with day-bootstrap 90% CI."""
    di = {d: i for i, d in enumerate(days)}; Dn = len(days); is2 = np.array([d >= D("2026-07-01") for d in days])
    cells = list(S); Sm = np.zeros((len(cells), Dn)); Nm = np.zeros((len(cells), Dn))
    for ci, c in enumerate(cells):
        for d, (n, s) in S[c].items(): Sm[ci, di[d]] = s; Nm[ci, di[d]] = n
    out = {}
    def bs(mask):
        idx = np.where(mask)[0]; k = len(idx)
        W = np.zeros((B, k))
        draws = rng.integers(0, k, (B, k))
        for b in range(B): W[b] = np.bincount(draws[b], minlength=k)
        num = W @ Sm[:, idx].T; den = W @ Nm[:, idx].T
        with np.errstate(all="ignore"): r = num / den
        return np.nanpercentile(r, [5, 95], axis=0), Sm[:, idx].sum(1), Nm[:, idx].sum(1)
    (c1, s1, n1) = bs(~is2); (c2, s2, n2) = bs(is2); (ca, sa, na) = bs(np.ones(Dn, bool))
    for ci, c in enumerate(cells):
        out[c] = (n1[ci], s1[ci] / max(n1[ci], 1), c1[0, ci], c1[1, ci], n2[ci], s2[ci] / max(n2[ci], 1), c2[0, ci], c2[1, ci], sa[ci] / max(na[ci], 1), ca[0, ci], ca[1, ci])
    return out
def passes(v, n1min=150, n2min=60, mag=.01):
    n1, r1, l1, h1, n2, r2, l2, h2, r, lo, hi = v
    return n1 >= n1min and n2 >= n2min and r1 * r2 > 0 and abs(r1) >= mag and abs(r2) >= mag and (lo > 0 or hi < 0)
def mode_resid(legs, conn):
    rng = np.random.default_rng(7); days = sorted({l["d"] for l in legs})
    for prop_mode in (True, False):
        tag = "PROP" if prop_mode else "POOLED"
        S = accum(legs, prop_mode); R = boot_cells(S, days, B, rng)
        ok = {c: v for c, v in R.items() if passes(v)}
        elig = [c for c, v in R.items() if v[0] >= 150 and v[4] >= 60]
        print(f"RESID|{APP}|{tag}|cells={len(R)}|eligible(n1>=150,n2>=60)={len(elig)}|pass={len(ok)}", flush=True)
        for c in sorted(R):
            v = R[c]
            if c[2] in os.environ.get("DUMPF", "").split(",") and v[0] >= 100 and v[4] >= 40:
                print(f"CELL|{APP}|{tag}|{c[0]}|{c[1]}|{c[2]}={c[3]}|n1={v[0]:.0f} res1={v[1]:+.4f} [{v[2]:+.3f},{v[3]:+.3f}]|n2={v[4]:.0f} res2={v[5]:+.4f} [{v[6]:+.3f},{v[7]:+.3f}]|pooled={v[8]:+.4f} [{v[9]:+.3f},{v[10]:+.3f}]", flush=True)
        # placebo null
        pn = []
        for sd in range(NNOISE):
            rr = random.Random(100 + sd)
            fo = {}
            def fo_(l, rr=rr):
                return {f"rnd{j}": rr.choice("abc") for j in range(len(FEATS))}
            Sp = accum(legs, prop_mode, fo_); Rp = boot_cells(Sp, days, max(200, B // 3), rng)
            pn.append(sum(1 for v in Rp.values() if passes(v)) / max(1, sum(1 for v in Rp.values() if v[0] >= 150 and v[4] >= 60)))
        print(f"NULL|{APP}|{tag}|pass_rate_placebo(mean,max)={np.mean(pn):.3f},{np.max(pn):.3f}|real_rate={len(ok)/max(1,len(elig)):.3f}", flush=True)
        # sign concordance across ALL eligible cells
        conc = np.mean([1.0 if R[c][1] * R[c][5] > 0 else 0.0 for c in elig]) if elig else float("nan")
        print(f"CONC|{APP}|{tag}|sign_concordance_all_eligible={conc:.3f}(50% = pure noise)", flush=True)
        for c, v in sorted(ok.items(), key=lambda kv: -abs(kv[1][8]) / max(1e-9, (kv[1][10] - kv[1][9]))):
            n1, r1, l1, h1, n2, r2, l2, h2, r, lo, hi = v
            print(f"SIG|{APP}|{tag}|{c[0]}|{c[1]}|{c[2]}={c[3]}|n1={n1:.0f} res1={r1:+.4f} [{l1:+.3f},{h1:+.3f}]|n2={n2:.0f} res2={r2:+.4f} [{l2:+.3f},{h2:+.3f}]|pooled={r:+.4f} [{lo:+.3f},{hi:+.3f}]", flush=True)
        if prop_mode: globals()["_R_PROP"] = R
        else: globals()["_R_POOL"] = R
    # features summary pooled over props (all line types): print every pooled cell with n
    R = globals()["_R_POOL"]
    for c in sorted(R):
        v = R[c]
        if v[0] >= 150 and v[4] >= 60:
            print(f"POOLCELL|{APP}|{c[0]}|{c[2]}={c[3]}|n1={v[0]:.0f} res1={v[1]:+.4f}|n2={v[4]:.0f} res2={v[5]:+.4f}|pooled={v[8]:+.4f} [{v[9]:+.3f},{v[10]:+.3f}]", flush=True)
def fit_cells(S, season, k, days_all, minn=100):
    """fit shrunk residuals on one season; return top-k cells by |z|."""
    out = []
    for c, dm in S.items():
        n = sum(v[0] for d, v in dm.items() if blk(d) == season); s = sum(v[1] for d, v in dm.items() if blk(d) == season)
        if n < minn: continue
        r = s / n; z = r / (0.5 / np.sqrt(n)); out.append((abs(z), c, r * n / (n + KSH)))
    out.sort(reverse=True); return {c: f for _, c, f in out[:k]}
def apply_adj(legs, fit, prop_mode):
    for l in legs:
        l["sc"] = l["hre"] + LAM * sum(fit.get((l["side"], l["prop"] if prop_mode else "ALL", f, b), 0.0) for f, b in l["fe"].items())
def mode_slip(legs):
    cfgs = CFGS_UD if APP == "underdog" else CFGS_PP
    for l in legs: l["sc"] = l["hre"]
    base = {}
    for cfg in cfgs:
        qb, dd, cnt = evaluate(legs, cfg, "hre"); base[cfg[0]] = (qb, dd, cnt)
        print(f"BASE|{cfg[0]}|{summarize(dd, cnt)}", flush=True)
    rng = np.random.default_rng(11); days = sorted({l["d"] for l in legs})
    for prop_mode in (True, False):
        tag = "PROP" if prop_mode else "POOLED"
        S = accum(legs, prop_mode)
        # placebo cell sets: random 3-bin features, same count of features as real
        PS = []
        for sd in range(NPLAC):
            rr = random.Random(500 + sd); assign = [{f"rnd{j}": rr.choice("abc") for j in range(len(FEATS))} for _ in legs]
            it = iter(assign)
            PS.append(accum(legs, prop_mode, lambda l, it=it: next(it)))
            # placebo apply needs per-leg bins: store them
            for l, a in zip(legs, assign): l.setdefault("_ph", []).append(a)
        for train, test in ((1, 2), (2, 1)):
            for k in KS:
                fit = fit_cells(S, train, k, days)
                for cfg in cfgs:
                    qb, ddb, cntb = base[cfg[0]]
                    rb, nb = season_roi(ddb, cntb, test)
                    apply_adj(legs, fit, prop_mode); _, dda, cnta = evaluate(legs, cfg, "sc", fixed=qb)
                    ra, na = season_roi(dda, cnta, test)
                    # paired day bootstrap of delta
                    dl = sorted(d for d in set(ddb) | set(dda) if blk(d) == test)
                    xa = np.array([dda.get(d, 0.0) for d in dl]); xb = np.array([ddb.get(d, 0.0) for d in dl]); nbb = np.array([cntb.get(d, 0) for d in dl]).sum()
                    bb = []
                    for _ in range(1000):
                        ix = rng.integers(0, len(dl), len(dl)); bb.append(100 * (xa[ix].sum() - xb[ix].sum()) / max(nbb, 1))
                    lo, hi = np.percentile(bb, [5, 95])
                    pdel = []
                    for pi in range(NPLAC):
                        # placebo fit on same train season
                        fp_ = fit_cells(PS[pi], train, k, days)
                        for l in legs: l["sc"] = l["hre"] + LAM * sum(fp_.get((l["side"], l["prop"] if prop_mode else "ALL", f, b), 0.0) for f, b in l["_ph"][pi].items())
                        _, ddp, cntp = evaluate(legs, cfg, "sc", fixed=qb); rp, _ = season_roi(ddp, cntp, test); pdel.append(rp - rb)
                    real = ra - rb; pr = np.array(pdel)
                    print(f"SLIP|{APP}|{tag}|{cfg[0]}|fit{'2526' if train==1 else '2627'}->test{'2627' if test==2 else '2526'}|k={k}|base={rb:+.1f}%|adj={ra:+.1f}%|delta={real:+.1f} [{lo:+.1f},{hi:+.1f}]|placebo mean={pr.mean():+.1f} p90={np.percentile(pr,90):+.1f} max={pr.max():+.1f}|real_beats_placebo={(real>pr).mean()*100:.0f}%|slips {nb}->{na}", flush=True)

RULES = {
 "alt_visit(Over+,Under-)": lambda l: (1 if l["fe"].get("alt") == "visit_alt" else 0) * (1 if l["side"] == "Over" else -1),
 "ret_miss1-2(Over-,Under+)": lambda l: (1 if l["fe"].get("ret") == "miss1-2" else 0) * (-1 if l["side"] == "Over" else 1),
 "ret_3plus(Under-)": lambda l: -1 if (l["fe"].get("ret") == "ret" and l["side"] == "Under") else 0,
 "under_b2b(+)": lambda l: 1 if (l["fe"].get("rest") == "b2b" and l["side"] == "Under") else 0,
 "under_seqAH(+)": lambda l: 1 if (l["fe"].get("seq") == "AH" and l["side"] == "Under") else 0,
 "over_pts_oppsoft(+)": lambda l: 1 if (l["fe"].get("oppdef") == "soft" and l["side"] == "Over" and l["prop"] in ("points", "pra", "pts_reb", "pts_ast")) else 0,
 "under_pts_oppsoft(-)": lambda l: -1 if (l["fe"].get("oppdef") == "soft" and l["side"] == "Under" and l["prop"] in ("points", "pra", "pts_reb", "pts_ast")) else 0,
 "ref_highfta_pts(Over+,Under-)": lambda l: (1 if (l["fe"].get("reffta") == "highfta" and l["prop"] in ("points", "pra", "pts_reb", "pts_ast")) else 0) * (1 if l["side"] == "Over" else -1),
}
def mode_rule(legs):
    cfgs = CFGS_UD if APP == "underdog" else CFGS_PP
    for l in legs: l["sc"] = l["hre"]
    base = {c[0]: evaluate(legs, c, "hre") for c in cfgs}
    for c in cfgs: print(f"BASE|{c[0]}|{summarize(base[c[0]][1], base[c[0]][2])}", flush=True)
    rng = np.random.default_rng(3); NP = int(os.environ.get("NPLAC", "30"))
    for rn, fn in RULES.items():
        sg = [fn(l) for l in legs]; nz = sum(1 for x in sg if x); prev = nz / len(legs)
        for dmag in (0.02, 0.05, -1.0):
            if dmag < 0 and not any(x < 0 for x in sg): continue
            for cfg in cfgs:
                qb, ddb, cntb = base[cfg[0]]
                def run(sig):
                    for l, x in zip(legs, sig):
                        if dmag > 0: l["sc"] = l["hre"] + dmag * x
                        else: l["sc"] = l["hre"] + (-1.0 if x < 0 else 0.0)
                    return evaluate(legs, cfg, "sc", fixed=qb)[1:]
                dda, cnta = run(sg)
                out = []
                for se in (1, 2, 0):
                    ds_ = [d for d in set(ddb) | set(dda) if se == 0 or blk(d) == se]
                    nb = sum(cntb.get(d, 0) for d in ds_); rb = 100 * sum(ddb.get(d, 0) for d in ds_) / max(nb, 1); na = sum(cnta.get(d, 0) for d in ds_); ra = 100 * sum(dda.get(d, 0) for d in ds_) / max(na, 1)
                    out.append((rb, ra))
                dl = sorted(set(ddb) | set(dda)); xa = np.array([dda.get(d, 0.0) for d in dl]); xb = np.array([ddb.get(d, 0.0) for d in dl]); nbt = sum(cntb.values())
                bb = []
                for _ in range(1000):
                    ix = rng.integers(0, len(dl), len(dl)); bb.append(100 * (xa[ix].sum() - xb[ix].sum()) / max(nbt, 1))
                lo, hi = np.percentile(bb, [5, 95])
                pd = {1: [], 2: [], 0: []}
                for ps in range(NP):
                    rr = random.Random(900 + ps)
                    sig = [(x if rr.random() < 1 else 0) for x in sg]
                    # placebo: same prevalence and sign mix, random legs of same side
                    sig = []
                    for l, x in zip(legs, sg):
                        sig.append((1 if l["side"] == "Over" else -1) * (1 if rr.random() < prev * 2 else 0) * (1 if True else 0)) if False else sig.append(0)
                    # sign pattern per rule: draw random flag with prob=prev among legs; sign copied from the rule's side convention
                    sgn_by_side = {}
                    for l, x in zip(legs, sg):
                        if x: sgn_by_side.setdefault(l["side"], x)
                    sig = [(sgn_by_side.get(l["side"], 0) if rr.random() < prev else 0) for l in legs]
                    dp, cp = run(sig)
                    for se in (1, 2, 0):
                        ds_ = [d for d in set(ddb) | set(dp) if se == 0 or blk(d) == se]
                        nb = sum(cntb.get(d, 0) for d in ds_); rb = 100 * sum(ddb.get(d, 0) for d in ds_) / max(nb, 1); na = sum(cp.get(d, 0) for d in ds_); ra = 100 * sum(dp.get(d, 0) for d in ds_) / max(na, 1)
                        pd[se].append(ra - rb)
                txt = "|".join(f"{nm}: base {o[0]:+.1f} adj {o[1]:+.1f} d={o[1]-o[0]:+.1f} plc mean {np.mean(pd[se]):+.1f} p90 {np.percentile(pd[se],90):+.1f} beat {100*(np.array(pd[se])<(o[1]-o[0])).mean():.0f}%" for nm, se, o in (("25/26", 1, out[0]), ("26/27", 2, out[1]), ("all", 0, out[2])))
                print(f"RULE|{APP}|{cfg[0]}|{rn}|d={dmag}|prev={prev*100:.1f}%|{txt}|all-delta CI [{lo:+.1f},{hi:+.1f}]", flush=True)
def main():
    conn, tmm, rows, G, TG, refgames = load()
    legs = build(tmm, rows, G, TG, refgames)
    if MODE in ("base", "all"): mode_base(legs)
    if MODE in ("resid", "all"): mode_resid(legs, conn)
    if MODE in ("slip", "all"): mode_slip(legs)
    if MODE == "rule": mode_rule(legs)
    save(psycopg.connect(os.environ["DATABASE_URL"]))
if __name__ == "__main__": main()
