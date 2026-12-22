#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) FRONT=FACTORS round 5: genuinely new factor families, leg-level first then slip-level for survivors.
Reuses research_factors2/3/4 engine (honest monthly walk-forward qualification, ev=hre*mm key, UD4x3 T.545 RK4, UD2x3 T.54 RK5, and RL55 = T.55 regular+lower_payout).
Families: F1 opponent-adjusted (defense vs position, opp pace, opp rebound rate); F2 player distribution (empirical clearing prob with shrinkage, volatility, line-value gap);
F3 splits/schedule (home-away split, density, road sequence, exact rest, tz); F4 game script (team ATS / total trend within season, teammates/opp out from as-of injury snapshots);
F5 prop-family structure (combo-vs-components coherence, cross-prop conflict, same-game slip constraint); F6 season weighting 1.0/.25/.25/.1.
Env: MODE=all|leg|slip|w|base  PO=0|1 (1: playoff legs get team from last known team instead of being silently dropped)  NPLAC(20) B(1000) RUNTAG CFGS."""
import os
os.environ.setdefault("TOPN", "15"); os.environ.setdefault("B", "1000")
import bisect, collections, datetime as dt, itertools, math, random, re, statistics as st
import numpy as np
import research_factors2 as f2
import research_factors3 as f3
import research_factors4 as f4
from research_factors2 import D, blk, summarize, STAT, TZ
P = f2.print; APP = f2.APP
MODE = os.environ.get("MODE", "all"); PO = os.environ.get("PO", "0") == "1"; NPLAC = int(os.environ.get("NPLAC", "20"))
SEAS1 = D("2025-07-01"); SEAS2 = D("2026-07-01")
STATK = ("pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "fp"); KIX = {k: i for i, k in enumerate(STATK)}
FAMOF = f4.FAM
NEWF5 = ["oppdefpos", "opp_pace", "opp_rebr", "pegap", "pe40gap", "val10b", "val20b", "vol", "lined", "vsplit", "dens7", "road_seq", "rest_x", "orest_x", "tz_mag",
         "ats_tr", "tot_tr", "oats_tr", "otot_tr", "tmout_f", "tmout_role", "oppout_f", "coh", "xprop"]

# ------------------------------------------------------------------ data prep
def prep_all():
    conn, tmm, rows, G, TG, refgames = f2.load()
    legs = f2.build(tmm, rows, G, TG, refgames)
    f3.add_feats(legs, G, TG, conn)
    TOT, SPR = f4.load_lines2(conn, "morning"); WIN, _ = f4.load_lines2(conn, "window")
    TL, TLD = f3.tl_build(TG)
    f4.attach(legs, G, TOT, SPR, WIN, TL, TLD)
    return conn, G, TG, legs, TOT, SPR, TL, TLD

def attach_lines(conn, legs):
    m = {}
    for d, s, p, lt, w, h, pid, line in conn.execute("""select game_date, side, prop, line_type, won, hit_rate_est, replace(player_id,'nba_',''), line from nba_research.legs_graded
        where app=%s and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""" + (" and line_type='regular'" if APP == "prizepicks" else ""), (APP,)):
        m[(d, s, p, lt, pid, float(h), float(w))] = float(line)
    n = 0
    for l in legs:
        l["line"] = m.get((l["d"], l["side"], l["prop"], l["b"][2], l["pid"], l["hre"], l["won"])); n += l["line"] is not None
    P(f"INFO5|lines attached {n}/{len(legs)}", flush=True)

def fill_playoff(legs, G):
    regd = set(x[0] for L in G.values() for x in L); GD = {p: [x[0] for x in L] for p, L in G.items()}; n = 0; nn = 0
    for l in legs:
        l["team0"] = l["team"]; l["po"] = False; l["team1"] = l["team"]
        if l["team"] is None:
            nn += 1
            if l["d"] not in regd and l["d"].month in (4, 5, 6) and l["blk"] == 1:
                L = G.get(l["pid"])
                if L:
                    i = bisect.bisect_left(GD[l["pid"]], l["d"])
                    if i > 0 and (l["d"] - L[i - 1][0]).days <= 60: l["po"] = True; l["team1"] = L[i - 1][2]; n += 1
    P(f"INFO5|legs with team None={nn}; playoff-date legs recoverable with last-known team={n} (dropped from slips when PO=0)", flush=True)

def set_po(legs, on):
    for l in legs: l["team"] = l["team1"] if (on and l["po"]) else l["team0"]

def load_pos(conn):
    pm = {}
    for npid, pos in conn.execute("select nba_player_id, position from nba_ref.players where position is not null"):
        if pos: pm[str(npid)] = pos[0]
    return pm

def build_allowed(G, pm):
    tmp = collections.defaultdict(dict); LS = collections.defaultdict(lambda: np.zeros(8)); LN = collections.defaultdict(float)
    for pid, L in G.items():
        pg = pm.get(pid)
        if not pg: continue
        for (d, s, tm, ab, opp, home, gid) in L:
            if s["min"] < 10: continue
            e = tmp[(opp, pg)].get((d, gid))
            if e is None: e = tmp[(opp, pg)][(d, gid)] = [0, np.zeros(8)]
            e[0] += 1; e[1] += np.array([s[k] for k in STATK])
            LN[pg] += 1; LS[pg] += np.array([s[k] for k in STATK])
    A = {}
    for k, dm in tmp.items():
        ks = sorted(dm); ds = [x[0] for x in ks]; cn = np.zeros(len(ks) + 1); cs = np.zeros((len(ks) + 1, 8))
        for j, kk in enumerate(ks): cn[j + 1] = cn[j] + dm[kk][0]; cs[j + 1] = cs[j] + dm[kk][1]
        A[k] = (ds, cn, cs)
    return A, LN, LS

def norm_name(n):
    n = n.lower().strip()
    if "," in n:
        last, first = [x.strip() for x in n.split(",", 1)]; n = first + " " + last
    n = re.sub(r"[.'`\u2019-]", "", n); n = re.sub(r"\b(jr|sr|ii|iii|iv)\b", "", n)
    return re.sub(r"\s+", " ", n).strip()

def load_injuries(conn):
    nm = {}
    for npid, fn in conn.execute("select nba_player_id, full_name from nba_ref.players where full_name is not null"): nm[norm_name(fn)] = str(npid)
    inj = {}; miss = collections.Counter(); hit = 0
    q = """select game_date, team, player_name, status from (
             select game_date, team, player_name, status, rank() over (partition by game_date, team order by snapshot_ts desc) r
             from nba_daily.injury_report_snapshots
             where game_date >= date '2025-09-01' and snapshot_ts <= ((game_date::timestamp + interval '21 hours 30 minutes') at time zone 'UTC')) x where r = 1"""
    for d, team, pn, status in conn.execute(q):
        if not team: continue
        c = f3.CANON.get(team.replace("LA Clippers", "Los Angeles Clippers"))
        if not c: continue
        e = inj.setdefault((d, c), [False, set()])
        if status != "NOT_YET_SUBMITTED": e[0] = True
        if status in ("Out", "Doubtful") and pn:
            p = nm.get(norm_name(pn))
            if p: e[1].add(p); hit += 1
            else: miss[pn] += 1
    P(f"INFO5|injury snapshots (team,day)={len(inj)} mapped out/doubtful rows={hit} unmapped names={len(miss)} sample={list(miss)[:5]}", flush=True)
    return inj

def add_new(legs, G, TG, conn, TOT, SPR, TL, TLD):
    GD = {p: [x[0] for x in L] for p, L in G.items()}; pm = load_pos(conn); A, LN, LS = build_allowed(G, pm); inj = load_injuries(conn)
    allp = [x[2]["pace"] for L in TL.values() for x in L]; LGP = sum(allp) / len(allp)
    ser = {}
    def series(pid, prop):
        k = (pid, prop)
        if k not in ser:
            keys = STAT.get(prop); L = G.get(pid)
            ser[k] = None if (not keys or not L) else [sum(x[1][kk] for kk in keys) for x in L]
        return ser[k]
    def opp_ratio(opp, pg, d, keys):
        a = A.get((opp, pg))
        if not a or not keys or pg not in LN: return None
        ds, cn, cs = a; i = bisect.bisect_left(ds, d); lo = max(0, i - 15)
        if i - lo < 8: return None
        S = cs[i] - cs[lo]; n = cn[i] - cn[lo]
        if n < 15: return None
        return (sum(S[KIX[k]] for k in keys) / n) / (sum(LS[pg][KIX[k]] for k in keys) / LN[pg])
    def ats_trail(ab, d):
        tl = TL.get(ab); tld = TLD.get(ab)
        if not tl: return None, None
        ti = bisect.bisect_left(tld, d); ss = SEAS2 if d >= SEAS2 else SEAS1; ra = []; rt = []
        for x in tl[max(0, ti - 20):ti]:
            if x[0] < ss: continue
            hab = f3.ABB.get(ab if x[4] else x[5]); k = (x[0], hab); sp = SPR.get(k); tt = TOT.get(k); mo = x[2]["pts"] - x[3]["pts"]
            if sp is not None:
                mh = mo if x[4] else -mo; rh = mh + sp; ra.append(rh if x[4] else -rh)
            if tt is not None: rt.append(x[2]["pts"] + x[3]["pts"] - tt)
        return (sum(ra) / len(ra) if len(ra) >= 6 else None), (sum(rt) / len(rt) if len(rt) >= 6 else None)
    def team_feats(ab, opp, d, home):
        fe = {}; tl = TL.get(ab); tld = TLD.get(ab)
        if not tl: return fe
        ti = bisect.bisect_left(tld, d)
        if ti == 0 or ti >= len(tl) or tl[ti][0] != d: return fe
        pg = tl[ti - 1]; gap = (d - pg[0]).days
        fe["rest_x"] = "r0" if gap <= 1 else "r1" if gap == 2 else "r2" if gap == 3 else "r3p"
        n7 = sum(1 for x in tl[max(0, ti - 6):ti] if (d - x[0]).days <= 7); fe["dens7"] = "lo" if n7 <= 2 else "mid" if n7 == 3 else "hi"
        s = 0; j = ti - 1
        while j >= 0 and tl[j][4] == home and s < 8: s += 1; j -= 1
        if not home: fe["road_seq"] = "A" + (str(s + 1) if s < 3 else "4p")
        elif s == 0:
            t = 0; j2 = ti - 1
            while j2 >= 0 and not tl[j2][4] and t < 8: t += 1; j2 -= 1
            fe["road_seq"] = "H1r" if t >= 3 else "H1"
        else: fe["road_seq"] = "H2p"
        lp = ab if pg[4] else pg[5]; lc = ab if home else opp
        if lp in TZ and lc in TZ:
            mag = abs(TZ[lc] - TZ[lp]); fe["tz_mag"] = "tz2p" if mag >= 2 else ("tz1" if mag >= 1 else "tz0")
        ot = TL.get(opp); otd = TLD.get(opp)
        if ot:
            oi = bisect.bisect_left(otd, d); w = ot[max(0, oi - 15):oi]
            if len(w) >= 8:
                pc = sum(x[2]["pace"] for x in w) / len(w); fe["opp_pace"] = "fast" if pc > LGP * 1.02 else ("slow" if pc < LGP * .98 else "mid")
                a = sum(x[2]["reb"] for x in w); b = sum(x[3]["reb"] for x in w); r = a / (a + b) if (a + b) else .5
                fe["opp_rebr"] = "strong" if r >= .515 else ("weak" if r <= .485 else "mid")
            if oi > 0 and oi < len(ot) and ot[oi][0] == d:
                og = (d - ot[oi - 1][0]).days; fe["orest_x"] = "r0" if og <= 1 else "r1" if og == 2 else "r2" if og == 3 else "r3p"
        a1, t1 = ats_trail(ab, d); a2, t2 = ats_trail(opp, d)
        if a1 is not None: fe["ats_tr"] = "hot" if a1 >= 2.5 else ("cold" if a1 <= -2.5 else "mid")
        if t1 is not None: fe["tot_tr"] = "over" if t1 >= 3 else ("under" if t1 <= -3 else "mid")
        if a2 is not None: fe["oats_tr"] = "hot" if a2 >= 2.5 else ("cold" if a2 <= -2.5 else "mid")
        if t2 is not None: fe["otot_tr"] = "over" if t2 >= 3 else ("under" if t2 <= -3 else "mid")
        return fe
    outc = {}
    def fresh_out(tcan, ab, d, pid):
        k = (tcan, d)
        if k not in outc:
            io = inj.get((d, tcan)); res = None
            if io and io[0]:
                tl = TL.get(ab); tld = TLD.get(ab); ti = bisect.bisect_left(tld, d) if tl else 0
                lim = tl[ti - 5][0] if (tl and ti >= 5) else None; items = []
                for p in io[1]:
                    L2 = G.get(p)
                    if not L2 or lim is None: continue
                    j = bisect.bisect_left(GD[p], d)
                    if j < 5 or L2[j - 1][0] < lim: continue
                    am = sum(x[1]["min"] for x in L2[max(0, j - 10):j]) / len(L2[max(0, j - 10):j])
                    if am >= 12: items.append((p, am))
                res = items
            outc[k] = res
        r = outc[k]
        if r is None: return None
        return sum(am for p, am in r if p != pid)
    tfc = {}; cnt = collections.Counter()
    for l in legs:
        fe = l["fe"]; pid = l["pid"]; d = l["d"]; L = G.get(pid)
        l["pe20"] = l["gap"] = l["pe40"] = l["val10"] = l["val20"] = l["cv"] = None
        if not L: continue
        i = bisect.bisect_left(GD[pid], d)
        if i >= len(L) or L[i][0] != d: continue
        cur = L[i]; team, opp, home = cur[3], cur[4], cur[5]; tcan = f3.ABB.get(team, team); ocan = f3.ABB.get(opp, opp)
        key = (team, opp, d)
        if key not in tfc: tfc[key] = team_feats(team, opp, d, home)
        fe.update(tfc[key])
        keys = STAT.get(l["prop"]); pg = pm.get(pid)
        if pg and keys:
            r = opp_ratio(opp, pg, d, keys)
            if r is not None: fe["oppdefpos"] = "soft" if r >= 1.05 else ("tough" if r <= .95 else "avg")
        vals = series(pid, l["prop"]); line = l["line"]; side = l["side"]; dr = 1 if side == "Over" else -1
        if vals and line is not None and i >= 10:
            v20 = vals[max(0, i - 20):i]; v10 = vals[max(0, i - 10):i]; v40 = vals[max(0, i - 40):i]
            m20 = sum(v20) / len(v20); m10 = sum(v10) / len(v10); sd = max(st.pstdev(v20), .5)
            hit = lambda v: sum((1.0 if x > line else (.5 if x == line else 0.0)) if side == "Over" else (1.0 if x < line else (.5 if x == line else 0.0)) for x in v)
            pe20 = (hit(v20) + 2) / (len(v20) + 4); l["pe20"] = pe20; l["gap"] = pe20 - l["hre"]
            if len(v40) >= 25: l["pe40"] = (hit(v40) + 2) / (len(v40) + 4)
            l["val10"] = dr * (m10 - line) / sd; l["val20"] = dr * (m20 - line) / sd; l["cv"] = sd / max(m20, 1.0)
            g = l["gap"]; fe["pegap"] = "pn2" if g <= -.15 else "pn1" if g <= -.05 else "p0" if g < .05 else "pp1" if g < .15 else "pp2"
            if l["pe40"] is not None:
                g = l["pe40"] - l["hre"]; fe["pe40gap"] = "pn2" if g <= -.15 else "pn1" if g <= -.05 else "p0" if g < .05 else "pp1" if g < .15 else "pp2"
            for nm_, x in (("val10b", l["val10"]), ("val20b", l["val20"])):
                fe[nm_] = "neg2" if x <= -.5 else "neg1" if x <= -.15 else "zero" if x < .15 else "pos1" if x < .5 else "pos2"
            ad = abs(line - m20) / sd; fe["lined"] = "near" if ad < .2 else ("mid" if ad < .6 else "far")
            hv = []; ov = []
            for j in range(max(0, i - 60), i): (hv if L[j][5] == home else ov).append(vals[j])
            if len(hv) >= 8 and len(ov) >= 8:
                df = dr * (sum(hv) / len(hv) - sum(ov) / len(ov)) / sd; fe["vsplit"] = "vfav" if df >= .25 else ("vunf" if df <= -.25 else "vneu")
        fo = fresh_out(tcan, team, d, pid)
        if fo is not None:
            f_ = "none" if fo <= 0 else ("some" if fo < 25 else "big"); fe["tmout_f"] = f_
            if "role" in fe: fe["tmout_role"] = fe["role"] + "_" + f_
        fo2 = fresh_out(ocan, opp, d, pid)
        if fo2 is not None: fe["oppout_f"] = "none" if fo2 <= 0 else ("some" if fo2 < 25 else "big")
    # volatility terciles per prop (full-sample cuts; flagged)
    cvs = collections.defaultdict(list)
    for l in legs:
        if l["cv"] is not None: cvs[l["prop"]].append(l["cv"])
    cut = {p: (sorted(v)[len(v) // 3], sorted(v)[2 * len(v) // 3]) for p, v in cvs.items() if len(v) >= 300}
    for l in legs:
        if l["cv"] is not None and l["prop"] in cut:
            a, b = cut[l["prop"]]; l["fe"]["vol"] = "lowv" if l["cv"] < a else ("highv" if l["cv"] > b else "midv")
    # F5: combo coherence + cross-prop conflict
    med = {}
    for d, pid, prop, ln in conn.execute("select game_date, replace(player_id,'nba_',''), prop, percentile_cont(0.5) within group (order by line) from nba_research.legs_graded where app=%s and game_date>=date '2025-07-01' and line_type='regular' group by 1,2,3", (APP,)):
        med[(d, pid, prop)] = float(ln)
    COMP = {"pra": ("points", "rebounds", "assists"), "pts_reb": ("points", "rebounds"), "pts_ast": ("points", "assists"), "reb_ast": ("rebounds", "assists")}
    cohv = collections.defaultdict(list)
    for l in legs:
        l["coh"] = None
        cs_ = COMP.get(l["prop"])
        if cs_ and l["line"] is not None:
            vv = [med.get((l["d"], l["pid"], c)) for c in cs_]; cm = med.get((l["d"], l["pid"], l["prop"]))
            if cm is not None and all(v is not None for v in vv): l["coh"] = cm - sum(vv); cohv[l["prop"]].append(l["coh"])
    ccut = {p: (sorted(v)[len(v) // 3], sorted(v)[2 * len(v) // 3]) for p, v in cohv.items() if len(v) >= 200}
    for l in legs:
        if l["coh"] is not None and l["prop"] in ccut:
            a, b = ccut[l["prop"]]; l["fe"]["coh"] = "clo" if l["coh"] <= a else ("chi" if l["coh"] >= b else "cmid")
    GRP = {"pts": ("points", "pra", "pts_reb", "pts_ast"), "reb": ("rebounds", "pra", "pts_reb", "reb_ast"), "ast": ("assists", "pra", "pts_ast", "reb_ast")}
    byp = collections.defaultdict(list)
    for l in legs: byp[(l["d"], l["pid"])].append(l)
    for L_ in byp.values():
        if len(L_) < 2: continue
        for l in L_:
            groups = [g for g, ps in GRP.items() if l["prop"] in ps]; same = opp_ = 0
            for o in L_:
                if o is l or o["prop"] == l["prop"]: continue
                if any(o["prop"] in GRP[g] for g in groups):
                    if o["side"] == l["side"]: same += 1
                    else: opp_ += 1
            l["fe"]["xprop"] = "conflict" if opp_ > 0 else ("agree" if same > 0 else "alone")
    P("INFO5|coverage|" + ",".join(f"{f}:{sum(1 for l in legs if f in l['fe'])/len(legs):.2f}" for f in NEWF5), flush=True)

# ------------------------------------------------------------------ leg-level machinery
def accum5(legs, mode, flt):
    S = collections.defaultdict(lambda: collections.defaultdict(lambda: [0, 0.0]))
    for l in legs:
        fe = flt(l)
        if not fe: continue
        g = "ALL" if mode == "ALL" else (FAMOF(l["prop"]) if mode == "FAM" else l["prop"])
        for f, b in fe.items():
            a = S[(l["side"], g, f, b)][l["d"]]; a[0] += 1; a[1] += l["res"]
    return S

def cell_pt(S):
    out = {}
    for c, dm in S.items():
        n1 = s1 = n2 = s2 = 0
        for d, (n, s) in dm.items():
            if d >= SEAS2: n2 += n; s2 += s
            else: n1 += n; s1 += s
        out[c] = (n1, s1 / n1 if n1 else 0.0, n2, s2 / n2 if n2 else 0.0)
    return out

def oos_stat(pt):
    sel = [v for v in pt.values() if v[0] >= 200 and v[2] >= 60 and abs(v[1]) >= .015 and abs(v[1]) / (0.49 / math.sqrt(v[0])) >= 2.0]
    if not sel: return 0, float("nan"), float("nan")
    return len(sel), float(np.mean([1.0 if v[1] * v[3] > 0 else 0.0 for v in sel])), float(np.mean([np.sign(v[1]) * v[3] * 100 for v in sel]))

def brier_report(legs):
    for sn, se in (("25/26", 1), ("26/27", 2)):
        for top in (15, 5):
            X = [l for l in legs if l["pe20"] is not None and l["blk"] == se and l["rk"] <= top]
            if not X: continue
            y = np.array([l["won"] for l in X]); h = np.array([l["hre"] for l in X]); p = np.array([l["pe20"] for l in X])
            out = f"BRIER5|{sn}|rank<={top}|n={len(X)}|hre {np.mean((y-h)**2):.5f}|pe20 {np.mean((y-p)**2):.5f}|"
            for w in (.1, .2, .3, .5): out += f"blend{w} {np.mean((y-((1-w)*h+w*p))**2):.5f}|"
            out += f"corr(res,gap) {np.corrcoef(y-h, p-h)[0,1]:+.4f}|slope {np.polyfit(p-h, y-h, 1)[0]:+.4f}"
            P(out, flush=True)
    for nm in ("pegap", "val10b", "val20b", "vol", "xprop", "coh"):
        for se in (1, 2):
            a = collections.defaultdict(lambda: [0, 0.0])
            for l in legs:
                b = l["fe"].get(nm)
                if b is not None and l["blk"] == se: a[(l["side"], b)][0] += 1; a[(l["side"], b)][1] += l["res"]
            P(f"BINS5|{nm}|season {se}|" + " ".join(f"{k[0][0]}:{k[1]}:n{v[0]}:{100*v[1]/v[0]:+.1f}" for k, v in sorted(a.items()) if v[0] >= 100), flush=True)

def leg_screen(legs):
    rng = np.random.default_rng(55); days = sorted({l["d"] for l in legs}); flt = lambda l: {f: b for f, b in l["fe"].items() if f in NEWF5}
    sel = {}
    for mode in ("ALL", "FAM", "PROP"):
        S = accum5(legs, mode, flt); R = f2.boot_cells(S, days, 500, rng); pt = cell_pt(S)
        elig = [c for c, v in R.items() if v[0] >= 150 and v[4] >= 60]; ok = {c: v for c, v in R.items() if f2.passes(v)}
        pn = []; po = []
        for sd in range(10):
            rr = random.Random(900 + sd)
            Sp = accum5(legs, mode, lambda l, rr=rr: {f"rnd{j}": rr.choice("abc") for j in range(len(NEWF5))}); Rp = f2.boot_cells(Sp, days, 250, rng)
            pn.append(sum(1 for v in Rp.values() if f2.passes(v)) / max(1, sum(1 for v in Rp.values() if v[0] >= 150 and v[4] >= 60))); po.append(oos_stat(cell_pt(Sp)))
        conc = np.mean([1.0 if R[c][1] * R[c][5] > 0 else 0.0 for c in elig]) if elig else float("nan")
        no, kp, sg = oos_stat(pt)
        P(f"SCR5|{mode}|eligible={len(elig)}|pass={len(ok)}|rate={len(ok)/max(1,len(elig)):.3f}|placebo mean={np.mean(pn):.3f} max={np.max(pn):.3f}|sign_conc={conc:.3f}|OOS(fit 25/26 -> 26/27) real: cells={no} kept={kp:.2f} mean signed res2={sg:+.2f}pt|placebo: cells={np.nanmean([x[0] for x in po]):.1f} kept={np.nanmean([x[1] for x in po]):.2f} signed={np.nanmean([x[2] for x in po]):+.2f}pt (max {np.nanmax([x[2] for x in po]):+.2f})", flush=True)
        for c, v in sorted(ok.items(), key=lambda kv: -abs(kv[1][8])):
            n1, r1, l1, h1, n2, r2, l2, h2, r, lo, hi = v
            P(f"SCRSIG5|{mode}|{c[0]}|{c[1]}|{c[2]}={c[3]}|n1={n1:.0f} res1={100*r1:+.2f} [{100*l1:+.1f},{100*h1:+.1f}]|n2={n2:.0f} res2={100*r2:+.2f} [{100*l2:+.1f},{100*h2:+.1f}]|pooled={100*r:+.2f} [{100*lo:+.1f},{100*hi:+.1f}]", flush=True)
        soft = [(c, v) for c, v in R.items() if v[0] >= 300 and v[4] >= 100 and v[1] * v[5] > 0 and abs(v[1]) >= .015 and abs(v[5]) >= .015]
        for c, v in sorted(soft, key=lambda kv: -min(abs(kv[1][1]), abs(kv[1][5])))[:40]:
            P(f"SOFT5|{mode}|{c[0]}|{c[1]}|{c[2]}={c[3]}|n1={v[0]:.0f} res1={100*v[1]:+.2f}|n2={v[4]:.0f} res2={100*v[5]:+.2f}|pooled={100*v[8]:+.2f} [{100*v[9]:+.1f},{100*v[10]:+.1f}]", flush=True)
        # rule candidates
        A_ = [(c, v) for c, v in ok.items() if mode != "PROP"]
        A_ += [(c, v) for c, v in sorted(soft, key=lambda kv: -min(abs(kv[1][1]), abs(kv[1][5]))) if mode != "PROP" and c not in ok][:6]
        B_ = [(c, v) for c, v in R.items() if mode != "PROP" and v[0] >= 300 and (v[2] > 0 or v[3] < 0) and abs(v[1]) >= .02]
        B_ = sorted(B_, key=lambda kv: -abs(kv[1][1]) / max(1e-9, kv[1][3] - kv[1][2]))[:8]
        sel[mode] = (A_[:10], B_)
    return sel

# ------------------------------------------------------------------ slip machinery
def stats(dd, cnt):
    ds = sorted(dd)
    if not ds: return dict(roi=float("nan"), r1=float("nan"), r2=float("nan"), lose=float("nan"), run=0, dd=0.0, n=0)
    x = np.array([dd[d] for d in ds]); n = np.array([cnt[d] for d in ds]); m2 = np.array([d >= SEAS2 for d in ds])
    roi = lambda m: 100 * x[m].sum() / n[m].sum() if n[m].sum() else float("nan")
    cs = np.cumsum(x); mdd = float((np.maximum.accumulate(cs) - cs).max()); run_ = bst = 0
    for v in x:
        run_ = run_ + 1 if v < 0 else 0; bst = max(bst, run_)
    return dict(roi=roi(np.ones(len(ds), bool)), r1=roi(~m2), r2=roi(m2), lose=100 * (x < 0).mean(), run=bst, dd=mdd, n=int(n.sum()))

TABLE = []
def verdict(dl, lo, hi, pd, st_a, st_b):
    pa = pd[:, 2]; beat = 100 * (pa < dl[2]).mean(); p90 = np.percentile(pa, 90)
    both_pos = dl[0] > 0 and dl[1] > 0 and st_a["r1"] > 0 and st_a["r2"] > 0
    if both_pos and lo > 0 and dl[2] > p90 and beat >= 90: return "adopt-candidate"
    if both_pos and beat >= 80: return "shadow"
    return "reject"

def rtest(C, name, flag, elig, mods=("demote", "boost"), rng=None, npl=None, fam=""):
    npl = NPLAC if npl is None else npl
    fl = {id(l): bool(flag(l)) for l in C.legs}; prev = float(np.mean([fl[id(l)] for l in C.legs if elig(l)] or [0]))
    if sum(fl.values()) < 30: P(f"R5|{C.name}|{name}|skip(n<30 flagged)"); return
    sb = stats(C.ddb, C.cntb)
    for mod in mods:
        mk = (lambda f: (lambda l: 10.0 if f[id(l)] else 0.0)) if mod == "demote" else (lambda f: (lambda l: -0.03 if f[id(l)] else 0.0))
        dda, cnta = C.run(adj=mk(fl)); dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng)
        pd = np.array([C.delta(*C.run(adj=mk(f4.plc_flags(C.legs, flag, elig, 4000 + s)[0]))) for s in range(npl)]); sa = stats(dda, cnta)
        vd = verdict(dl, lo, hi, pd, sa, sb)
        P(f"R5|{C.name}|{fam}|{name}|{mod}|flag={100*prev:.1f}%|ROI {sa['roi']:+.1f} (base {sb['roi']:+.1f}) 25/26 {sa['r1']:+.1f} 26/27 {sa['r2']:+.1f} lose {sa['lose']:.0f}% run {sa['run']} DD {sa['dd']:.1f}u|d25/26 {dl[0]:+.1f} d26/27 {dl[1]:+.1f} dall {dl[2]:+.1f} CI [{lo:+.1f},{hi:+.1f}]|plc all mean {pd[:,2].mean():+.1f} p90 {np.percentile(pd[:,2],90):+.1f} beat {100*(pd[:,2]<dl[2]).mean():.0f}%|plc26/27 mean {pd[:,1].mean():+.1f} p90 {np.percentile(pd[:,1],90):+.1f} beat {100*(pd[:,1]<dl[1]).mean():.0f}%|slips {sb['n']}->{sa['n']}|{vd}", flush=True)
        TABLE.append((f"{name}/{mod}", C.name, sa, sb, dl, (lo, hi), pd, vd))

def cell_flag(c):
    side, g, f, b = c
    if g == "ALL": return lambda l: l["side"] == side and l["fe"].get(f) == b
    if g in ("pts", "reb", "ast", "tpm", "ra", "oth"): return lambda l: l["side"] == side and FAMOF(l["prop"]) == g and l["fe"].get(f) == b
    return lambda l: l["side"] == side and l["prop"] == g and l["fe"].get(f) == b
def cell_elig(c): return lambda l, f=c[2]: f in l["fe"]

def apriori_rules():
    O = lambda l: l["side"] == "Over"; U = lambda l: l["side"] == "Under"; fe = lambda l, k: l["fe"].get(k)
    rb = lambda l: FAMOF(l["prop"]) == "reb"
    return [
        ("AP oppdefpos: Over vs tough / Under vs soft", lambda l: (O(l) and fe(l, "oppdefpos") == "tough") or (U(l) and fe(l, "oppdefpos") == "soft"), lambda l: "oppdefpos" in l["fe"]),
        ("AP opp_pace: Over vs slow / Under vs fast", lambda l: (O(l) and fe(l, "opp_pace") == "slow") or (U(l) and fe(l, "opp_pace") == "fast"), lambda l: "opp_pace" in l["fe"]),
        ("AP opp_rebr: reb Over vs strong / reb Under vs weak", lambda l: rb(l) and ((O(l) and fe(l, "opp_rebr") == "strong") or (U(l) and fe(l, "opp_rebr") == "weak")), lambda l: rb(l) and "opp_rebr" in l["fe"]),
        ("AP vsplit unfavourable venue split", lambda l: fe(l, "vsplit") == "vunf", lambda l: "vsplit" in l["fe"]),
        ("AP fatigue: Over & (tz2p or A4p or dens hi)", lambda l: O(l) and (fe(l, "tz_mag") == "tz2p" or fe(l, "road_seq") == "A4p" or fe(l, "dens7") == "hi"), lambda l: "road_seq" in l["fe"]),
        ("AP rest r0 (b2b) Over", lambda l: O(l) and fe(l, "rest_x") == "r0", lambda l: "rest_x" in l["fe"]),
        ("AP pegap<=-.05 (empirical clears less than hre)", lambda l: fe(l, "pegap") in ("pn1", "pn2"), lambda l: "pegap" in l["fe"]),
        ("AP pegap<=-.15", lambda l: fe(l, "pegap") == "pn2", lambda l: "pegap" in l["fe"]),
        ("AP line value negative (val10<=-.15)", lambda l: fe(l, "val10b") in ("neg1", "neg2"), lambda l: "val10b" in l["fe"]),
        ("AP line far from mean (lined=far)", lambda l: fe(l, "lined") == "far", lambda l: "lined" in l["fe"]),
        ("AP bench/mid Under with big fresh star out", lambda l: U(l) and fe(l, "tmout_role") in ("bench_big", "mid_big"), lambda l: "tmout_role" in l["fe"]),
        ("AP Over heavy-role with big teammate out (usage up) [boost-type]", lambda l: O(l) and fe(l, "tmout_f") == "big", lambda l: "tmout_f" in l["fe"]),
        ("AP Under with big teammate out", lambda l: U(l) and fe(l, "tmout_f") == "big", lambda l: "tmout_f" in l["fe"]),
        ("AP combo Over when combo line inflated (coh=chi)", lambda l: O(l) and fe(l, "coh") == "chi", lambda l: "coh" in l["fe"]),
        ("AP combo Under when combo line deflated (coh=clo)", lambda l: U(l) and fe(l, "coh") == "clo", lambda l: "coh" in l["fe"]),
        ("AP cross-prop conflict (same player, correlated prop other side)", lambda l: fe(l, "xprop") == "conflict", lambda l: "xprop" in l["fe"]),
        ("AP ATS: own team cold vs spread (Over)", lambda l: O(l) and fe(l, "ats_tr") == "cold", lambda l: "ats_tr" in l["fe"]),
        ("AP team total trend: Under when team totals run over", lambda l: U(l) and fe(l, "tot_tr") == "over", lambda l: "tot_tr" in l["fe"]),
    ]

def run5(b2, cfg, qbm, key, adj=None, gcap=None, gmap=None, CAP=2, SHARE=1):
    name, T, RK, size, ns, flex = cfg[:6]
    day = collections.defaultdict(list)
    for (d, b), L in b2.items():
        qb = qbm.get(d.replace(day=1))
        if not qb or b not in qb: continue
        for l in L[:qb[b]]:
            if l["team"] is None: continue
            day[d].append(l)
    dd = collections.defaultdict(float); cnt = collections.defaultdict(int)
    for d in sorted(day):
        C = sorted(day[d], key=lambda x: (-(x[key] - (adj(x) if adj else 0.0)), x["pid"])); slips = []; pc = {}
        for _ in range(ns):
            cur = []; ts = set(); ps = set(); gc = collections.Counter()
            for c in C:
                if len(cur) == size: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                g = (gmap.get(id(c)) if gmap is not None else c["gk"]) if gcap is not None else None
                if g is not None and gc[g] >= gcap: continue
                if any(len((ps | {c["pid"]}) & u) > SHARE for u in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
                if g is not None: gc[g] += 1
            if len(cur) < size: break
            slips.append(ps); dd[d] += f2.pay(size, flex, cur) - 1.0; cnt[d] += 1
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return dd, cnt

def report_row(C, name, dda, cnta, rng, pd=None, fam=""):
    dl = C.delta(dda, cnta); lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng); sa = stats(dda, cnta); sb = stats(C.ddb, C.cntb)
    vd = verdict(dl, lo, hi, pd, sa, sb) if pd is not None else "n/a"
    ptxt = f"|plc all mean {pd[:,2].mean():+.1f} p90 {np.percentile(pd[:,2],90):+.1f} beat {100*(pd[:,2]<dl[2]).mean():.0f}%|plc26/27 mean {pd[:,1].mean():+.1f} p90 {np.percentile(pd[:,1],90):+.1f}" if pd is not None else ""
    P(f"R5|{C.name}|{fam}|{name}|ROI {sa['roi']:+.1f} (base {sb['roi']:+.1f}) 25/26 {sa['r1']:+.1f} 26/27 {sa['r2']:+.1f} lose {sa['lose']:.0f}% run {sa['run']} DD {sa['dd']:.1f}u|d25/26 {dl[0]:+.1f} d26/27 {dl[1]:+.1f} dall {dl[2]:+.1f} CI [{lo:+.1f},{hi:+.1f}]{ptxt}|slips {sb['n']}->{sa['n']}|{vd}", flush=True)
    TABLE.append((name, C.name, sa, sb, dl, (lo, hi), pd if pd is not None else np.zeros((1, 3)), vd))

def continuous_tests(C, rng):
    """pe-gap blend (rerank only FQ and requalified), line-value rank adjustment, structural same-game cap; each with permutation placebos."""
    legs = C.legs; rr = random.Random(77)
    def permuted(attr, seed):
        r = random.Random(seed); grp = collections.defaultdict(list)
        for l in legs:
            if l.get(attr) is not None: grp[(l["b"], l["blk"])].append(l)
        out = {}
        for L in grp.values():
            v = [l[attr] for l in L]; r.shuffle(v)
            for l, x in zip(L, v): out[id(l)] = x
        return out
    npl = max(8, NPLAC // 2)
    for attr, lams, fam in (("gap", (.1, .2, .4), "F2 blend"), ("val10", (.01, .02, .04), "F5 line-value"), ("val20", (.01, .02, .04), "F5 line-value")):
        for lam in lams:
            adj = lambda l, a=attr, lam=lam: -lam * max(-2.0, min(2.0, l[a])) if l.get(a) is not None else 0.0   # boost when positive
            dda, cnta = C.run(adj=adj)
            pds = []
            for s in range(npl):
                pm_ = permuted(attr, 5000 + s); ad2 = lambda l, pm_=pm_, lam=lam: -lam * max(-2.0, min(2.0, pm_[id(l)])) if id(l) in pm_ else 0.0
                pds.append(C.delta(*C.run(adj=ad2)))
            report_row(C, f"{attr} FQ-rerank lam={lam}", dda, cnta, rng, np.array(pds), fam)
    for lam in (.15, .3):                       # requalified blend of probabilities
        for l in legs: l["evb"] = ((1 - lam) * l["hre"] + lam * l["pe20"] if l["pe20"] is not None else l["hre"]) * l["mm"]
        b2, qbm = f3.wf_qual(legs, C.cfg[:6], "evb"); dda, cnta = f4.run2(b2, C.cfg, qbm, "evb")
        pds = []
        for s in range(max(6, npl // 2)):
            pm_ = permuted("pe20", 6000 + s)
            for l in legs: l["evb"] = ((1 - lam) * l["hre"] + lam * pm_[id(l)] if id(l) in pm_ else l["hre"]) * l["mm"]
            b3, q3 = f3.wf_qual(legs, C.cfg[:6], "evb"); d3, c3 = f4.run2(b3, C.cfg, q3, "evb"); pds.append(C.delta(d3, c3))
        report_row(C, f"pe20 blend REQUALIFIED w={lam}", dda, cnta, rng, np.array(pds), "F2 blend")
    # same-game structure: at most 1 / 2 legs per game (placebo: game labels permuted within day)
    for gc_ in (1, 2):
        dda, cnta = run5(C.b2, C.cfg, C.qbm, "ev", gcap=gc_)
        pds = []
        for s in range(npl):
            r = random.Random(7000 + s); gm = {}; byd = collections.defaultdict(list)
            for l in legs: byd[l["d"]].append(l)
            for L in byd.values():
                v = [l["gk"] for l in L]; r.shuffle(v)
                for l, g in zip(L, v): gm[id(l)] = g
            d3, c3 = run5(C.b2, C.cfg, C.qbm, "ev", gcap=gc_, gmap=gm); pds.append(C.delta(d3, c3))
        report_row(C, f"same-game cap {gc_} legs/game", dda, cnta, rng, np.array(pds), "F5 structure")

# ------------------------------------------------------------------ F6 weighting
def wvec(ds, ms, W):
    wp, wpre, wl, wo = W
    if ms >= SEAS2: cur0 = SEAS2.toordinal(); cut = D("2026-11-07").toordinal(); prev0 = SEAS1.toordinal()
    else: cur0 = SEAS1.toordinal(); cut = D("2025-11-07").toordinal(); prev0 = D("2024-07-01").toordinal()
    return np.where(ds >= cut, wp, np.where(ds >= cur0, wpre, np.where(ds >= prev0, wl, wo)))

def qual_w(out, ms, T, RK, W, N1=60):
    mso = ms.toordinal(); qb = {}
    for b, (ds, cn, cs) in out.items():
        i = int(np.searchsorted(ds, mso))
        if i == 0: continue
        w = wvec(ds[:i], ms, W)
        dn = np.vstack([cn[0:1], np.diff(cn[:i], axis=0)]); dsum = np.vstack([cs[0:1], np.diff(cs[:i], axis=0)])
        wn = w @ dn; ws = w @ dsum; rawn = cn[i - 1]
        for r in range(RK, 0, -1):
            if rawn[r - 1] >= N1 and wn[r - 1] > 0 and ws[r - 1] / wn[r - 1] >= T: qb[b] = r; break
    return qb

def weighting_mode(legs, rng):
    DIR = (1.0, .25, .25, .1)
    for name in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(","):
        C = f4.Cfg(legs, name); cfg = C.cfg; T, RK = cfg[1], cfg[2]; out = f3.qual_tables(C.b2, RK); months = f3.months_of(C.legs)
        def run_variant(W, both):
            qbm = {}
            for ms in months:
                q = qual_w(out, ms, T, RK, W)
                if both:
                    q0 = C.qbm[ms]; q = {b: min(r, q0[b]) for b, r in q.items() if b in q0}
                qbm[ms] = q
            return f4.run2(C.b2, cfg, qbm, "ev")
        def show(label, dd, cnt, pd=None):
            dl = C.delta(dd, cnt); lo, hi = f3.delta_ci(C.ddb, C.cntb, dd, cnt, rng); sa = stats(dd, cnt); sb = stats(C.ddb, C.cntb)
            ptxt = f"|placebo (all distinct weight permutations) mean {pd[:,2].mean():+.1f} p90 {np.percentile(pd[:,2],90):+.1f} max {pd[:,2].max():+.1f} rank-of-directive {int((pd[:,2]<dl[2]).sum())}/{len(pd)}|plc 26/27 mean {pd[:,1].mean():+.1f} max {pd[:,1].max():+.1f}" if pd is not None else ""
            P(f"W5|{name}|{label}|ROI {sa['roi']:+.1f} (base {sb['roi']:+.1f}) 25/26 {sa['r1']:+.1f} 26/27 {sa['r2']:+.1f} lose {sa['lose']:.0f}% run {sa['run']} DD {sa['dd']:.1f}u|d25/26 {dl[0]:+.1f} d26/27 {dl[1]:+.1f} dall {dl[2]:+.1f} CI [{lo:+.1f},{hi:+.1f}]{ptxt}", flush=True)
            TABLE.append((f"F6 {label}", name, sa, sb, dl, (lo, hi), pd if pd is not None else np.zeros((1, 3)), "see log"))
        for label, W, both in (("unweighted pool (control, no both-season rule)", (1, 1, 1, 1), False), ("unweighted pool + both-season rule", (1, 1, 1, 1), True),
                               ("directive 1/.25/.25/.1 weighted pool", DIR, False), ("directive weighted + both-season rule", DIR, True),
                               ("soft 1/.5/.5/.25 weighted pool", (1, .5, .5, .25), False), ("hard 1/.1/.1/.05 weighted pool", (1, .1, .1, .05), False)):
            dd, cnt = run_variant(W, both)
            if label.startswith("directive 1/"):
                pds = []
                for perm in set(itertools.permutations(DIR)):
                    d3, c3 = run_variant(perm, False); pds.append(C.delta(d3, c3))
                show(label, dd, cnt, np.array(pds))
            else: show(label, dd, cnt)

# ------------------------------------------------------------------ main
def slip_mode(legs, sel, rng):
    ap = apriori_rules()
    for name in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(","):
        C = f4.Cfg(legs, name); P(f"BASE5|{name}|PO={int(PO)}|{summarize(C.ddb, C.cntb)}", flush=True)
        for nm, fn, el in ap: rtest(C, nm, fn, el, rng=rng, fam="a-priori")
        for mode, (A_, B_) in sel.items():
            for c, v in A_:
                rtest(C, f"cell {c[0]}|{c[1]}|{c[2]}={c[3]} (res1 {100*v[1]:+.1f} res2 {100*v[5]:+.1f})", cell_flag(c), cell_elig(c), mods=("demote",) if v[8] < 0 else ("boost",), rng=rng, fam=f"screen-{mode} both-season fit (in-sample)")
            for c, v in B_:
                # OOS: cell chosen on 25/26 only; direction from 25/26 sign; judge d26/27 vs placebo 26/27
                rtest(C, f"cell {c[0]}|{c[1]}|{c[2]}={c[3]} (res1 {100*v[1]:+.1f} -> res2 {100*v[5]:+.1f})", cell_flag(c), cell_elig(c), mods=("demote",) if v[1] < 0 else ("boost",), rng=rng, fam=f"screen-{mode} OOS fit 25/26 judge 26/27")
        continuous_tests(C, rng)

def main():
    conn, G, TG, legs, TOT, SPR, TL, TLD = prep_all()
    fill_playoff(legs, G); attach_lines(conn, legs); add_new(legs, G, TG, conn, TOT, SPR, TL, TLD)
    for l in legs: l["ev"] = l["hre"] * l["mm"]
    set_po(legs, PO); rng = np.random.default_rng(505)
    P(f"INFO5|MODE={MODE} PO={int(PO)} legs={len(legs)} with team={sum(1 for l in legs if l['team'] is not None)}", flush=True)
    if MODE in ("all", "leg", "slip"):
        brier_report(legs); sel = leg_screen(legs)
        if MODE in ("all", "slip"): slip_mode(legs, sel, rng)
    if MODE == "base":
        for name in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(","):
            C = f4.Cfg(legs, name); P(f"BASE5|{name}|PO={int(PO)}|{summarize(C.ddb, C.cntb)}", flush=True)
    if MODE == "po":
        pod = {l["d"] for l in legs if l["po"]}
        for name in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(","):
            C = f4.Cfg(legs, name)
            for lab, sel in (("playoff days only", lambda d: d in pod), ("regular season days only", lambda d: d not in pod)):
                dd = {d: v for d, v in C.ddb.items() if sel(d)}; cn = {d: C.cntb[d] for d in dd}; sx = stats(dd, cn)
                P(f"PO5|{name}|{lab}|days={len(dd)}|slips={sx['n']}|ROI {sx['roi']:+.1f}|lose {sx['lose']:.0f}%|run {sx['run']}|DD {sx['dd']:.1f}u", flush=True)
            # months within 25/26 incl playoffs
            for mth in (3, 4, 5, 6):
                dd = {d: v for d, v in C.ddb.items() if d.month == mth and d.year == 2026 and d < SEAS2}; cn = {d: C.cntb[d] for d in dd}
                if dd: sx = stats(dd, cn); P(f"PO5M|{name}|2026-{mth:02d}|days={len(dd)}|slips={sx['n']}|ROI {sx['roi']:+.1f}|lose {sx['lose']:.0f}%", flush=True)
    if MODE == "blend":
        npb = int(os.environ.get("NPB", "20"))
        for name in os.environ.get("CFGS", "UD4x3,UD2x3,UD4x3RL55,UD2x3RL55").split(","):
            C = f4.Cfg(legs, name); sb = stats(C.ddb, C.cntb)
            def permuted_(seed):
                r = random.Random(seed); grp = collections.defaultdict(list)
                for l in C.legs:
                    if l["pe20"] is not None: grp[(l["b"], l["blk"])].append(l)
                out = {}
                for L_ in grp.values():
                    v = [l["pe20"] for l in L_]; r.shuffle(v)
                    for l, x in zip(L_, v): out[id(l)] = x
                return out
            for lam in (.05, .1, .15, .2, .25):
                for l in C.legs: l["evb"] = ((1 - lam) * l["hre"] + lam * l["pe20"] if l["pe20"] is not None else l["hre"]) * l["mm"]
                b2, qbm = f3.wf_qual(C.legs, C.cfg[:6], "evb"); dda, cnta = f4.run2(b2, C.cfg, qbm, "evb"); dl = C.delta(dda, cnta); sa = stats(dda, cnta)
                lo, hi = f3.delta_ci(C.ddb, C.cntb, dda, cnta, rng); pds = []
                for s_ in range(npb):
                    pm_ = permuted_(8000 + s_)
                    for l in C.legs: l["evb"] = ((1 - lam) * l["hre"] + lam * pm_[id(l)] if id(l) in pm_ else l["hre"]) * l["mm"]
                    b3, q3 = f3.wf_qual(C.legs, C.cfg[:6], "evb"); d3, c3 = f4.run2(b3, C.cfg, q3, "evb"); pds.append(C.delta(d3, c3))
                pd = np.array(pds); sel = verdict(dl, lo, hi, pd, sa, sb)
                P(f"BL5|{name}|PO={int(PO)}|w={lam}|ROI {sa['roi']:+.1f} (base {sb['roi']:+.1f}) 25/26 {sa['r1']:+.1f} 26/27 {sa['r2']:+.1f} lose {sa['lose']:.0f}% run {sa['run']} DD {sa['dd']:.1f}u|d25/26 {dl[0]:+.1f} d26/27 {dl[1]:+.1f} dall {dl[2]:+.1f} CI [{lo:+.1f},{hi:+.1f}]|plc(n={npb}) all mean {pd[:,2].mean():+.1f} p90 {np.percentile(pd[:,2],90):+.1f} max {pd[:,2].max():+.1f} beat {100*(pd[:,2]<dl[2]).mean():.0f}%|plc 26/27 mean {pd[:,1].mean():+.1f} p90 {np.percentile(pd[:,1],90):+.1f}|{sel}", flush=True)
    if MODE in ("all", "w"): weighting_mode(legs, rng)
    for t in TABLE:
        nm, cfg, sa, sb, dl, ci, pd, vd = t
        P(f"TABLE5|{nm}|{cfg}|PO={int(PO)}|ROI after {sa['roi']:+.1f} (base {sb['roi']:+.1f})|25/26 {sa['r1']:+.1f}|26/27 {sa['r2']:+.1f}|lose {sa['lose']:.0f}%|run {sa['run']}|DD {sa['dd']:.1f}u|delta {dl[2]:+.1f} [{ci[0]:+.1f},{ci[1]:+.1f}]|plc p90 {np.percentile(pd[:,2],90):+.1f}|{vd}", flush=True)
    import psycopg
    f2.save(psycopg.connect(os.environ["DATABASE_URL"]))

if __name__ == "__main__": main()
