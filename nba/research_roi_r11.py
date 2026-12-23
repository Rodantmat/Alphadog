#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 11 (internal data analysis), 2026-12-22. Output table nba_research.x_roi_r11_lines (run, mode, ts, line).
ENGINE FIX (task 1): the r10 standalone engine (research_roi_r10.py MODE T*) is RETIRED. It never reproduced the builder (UD2 T.545 RK3 n10 +3.3 vs +19.7). This script generalises the EXACT builder replica
(research_roi_r9 -> r8 -> r7 -> r6 -> structure_r6: hre rank, strict monthly walk-forward qualification n>=60 on won*mm, hier k150 calibrated key, as-of side drop S:A:r0, REAL void evaluator,
c5/o10 caps, placeable-only for UD) to ANY app by swapping only the data loader (APP) and the payout table (UD tables for underdog, PP Power/Flex proxy for prizepicks/sleeper/fliff, mm=1).
The code path for APP=underdog is the unchanged r9 loader, so UD reproduces r9 by construction (MODE REPRO proves it numerically); PP/Sleeper/Fliff differ only in the SQL app filter,
line_type='regular' and mm=1 (PP-proxy payout, Sleeper/Fliff payouts UNCONFIRMED).
Env: APP (underdog|prizepicks|sleeper|fliff) MODES (REPRO,GRID,ADD72,BAND,LP) RUN QUAL (own|pp : qualification snapshots from own board or from PP legs, sleeper/fliff only) PROCS DEND NPL.
IS = days <= 2026-12-12, HO = 12-13..12-21 (9 days, snapshots as of Dec 1)."""
import os, sys, math, collections, datetime as dt, time
os.environ.setdefault("DEND", "2026-12-21")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, psycopg
from multiprocessing import Pool
import research_roi_r9 as R9
R8 = R9.R8; R7 = R9.R7; R6 = R9.R6; S = R9.S; R = R9.R

E = os.environ.get; D = dt.date.fromisoformat
APPN = E("APP", "underdog"); MODES = E("MODES", "REPRO").split(","); RUN = E("RUN", "r11"); QUAL = E("QUAL", "own"); PROCS = int(E("PROCS", "4")); NPL = int(E("NPL", "12"))
MODE = "R11"; _wc = None; T0 = time.time()
UDK = R7.UDK; TA = {"underdog": "UD", "prizepicks": "PP", "sleeper": "SL", "fliff": "FL"}[APPN]


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r11_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r11_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_" + TA, MODE, msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (R9, R8, R7, R6, S): _m.tee = tee
R8.MODE = MODE; R7.MODE = MODE; R6.MODE = MODE; R7.PROCS = PROCS; R8.PROCS = PROCS
R8.CAPS8.update({"o3": (3, 1, 2, {}), "o5": (5, 1, 2, {}), "o10": (10, 1, 2, {}), "o2": (2, 1, 2, {})})
HOLD0 = R9.HOLD0


# ================================================================== generalised loader (same as R8.load_all8, app parameterised; non-UD: regular lines only, mm=1, no placeable filter)
_ORIG_LOAD = R8.load_all8


def ld(conn, app):
    if app == "underdog": return _ORIG_LOAD(conn)
    MC = "mult" if app in ("sleeper", "fliff") else "1.7857::float8"      # Sleeper/Fliff 'regular' rows are ladders priced by native mult: keep native mult (PM pricing), PP stays flat 1.7857
    cols = f"game_date, side, prop, line_type, won, {MC}, hit_rate_est, hit_rate_d, replace(player_id,'nba_',''), roi_floor, score_roi, line"
    g = conn.execute(f"select {cols} from nba_research.legs_graded where app=%s and line_type='regular' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null", (app, S.DEND)).fetchall()
    gl = conn.execute(f"select {cols} from nba_research.legs_graded_live where app=%s and line_type='regular' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and won is not null and not coalesce(voided,false)", (app, S.DEND)).fetchall()
    vl = conn.execute(f"select {cols} from nba_research.legs_graded_live where app=%s and line_type='regular' and game_date>=date '2025-07-01' and game_date<=%s and hit_rate_est is not null and coalesce(voided,false)", (app, S.DEND)).fetchall()
    v = conn.execute("""select distinct on (b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line) b.game_date, b.side, b.prop, b.line_type, b.mult::float8, b.hit_rate_est, b.hit_rate_d,
        replace(b.player_id,'nba_',''), b.roi_floor, b.score_roi, b.line from nba_score.board_roi b
        where b.app=%s and b.line_type='regular' and b.game_date>=date '2025-07-01' and b.game_date<=%s and b.hit_rate_est is not null
          and not exists (select 1 from nba_research.legs_graded lg where lg.app=b.app and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_research.legs_graded_live lg where lg.app=b.app and lg.game_date=b.game_date and replace(lg.player_id,'nba_','')=replace(b.player_id,'nba_','') and lg.prop=b.prop and lg.side=b.side and lg.line_type=b.line_type and lg.line=b.line)
          and not exists (select 1 from nba_stats.player_game_log gl where replace(gl.player_id,'nba_','')=replace(b.player_id,'nba_','') and gl.game_date=b.game_date)
        order by b.game_date, replace(b.player_id,'nba_',''), b.prop, b.side, b.line, b.built_at desc""", (app, S.DEND)).fetchall()
    raw = []; lines = []; nv = 0
    ok = lambda d: not (S.PO0 <= d <= S.PO1)
    for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln in list(g) + list(gl):
        if not ok(d): continue
        raw.append((d, s, p, lt, float(w), float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), False)); lines.append(None if ln is None else float(ln))
    for d, s, p, lt, w, m, h, hd, pid, rf, sr, ln in vl:
        if not ok(d): continue
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True)); lines.append(None if ln is None else float(ln)); nv += 1
    for d, s, p, lt, m, h, hd, pid, rf, sr, ln in v:
        if not ok(d): continue
        raw.append((d, s, p, lt, None, float(m), float(h), None if hd is None else float(hd), pid, None if rf is None else float(rf), None if sr is None else float(sr), True)); lines.append(None if ln is None else float(ln)); nv += 1
    return raw, lines, nv, 0


def pay_pm(n, kind, legs):
    """PP Power/Flex table scaled by the native leg multipliers (mm = mult/1.7857), the 'PM' price of r10 (Sleeper/Fliff payouts UNCONFIRMED)"""
    h = int(sum(l["won"] for l in legs)); mmall = float(np.prod([l["mm"] for l in legs])); mmw = float(np.prod([l["mm"] for l in legs if l["won"]]))
    if kind == "P": return R.PPP[n] * mmall if h == n else 0.0
    return R.PPF[n].get(h, 0.0) * (mmall if h == n else mmw)


def slip_profit11(src, size, kind, cur):
    """real-void evaluator for every app (R7.slip_profit uses iid voids for PP); UD tables for UD, PP Power/Flex flat proxy for PP, PM (PP tables x native mm) for Sleeper/Fliff"""
    al = [not l["void"] for l in cur]
    if APPN in ("sleeper", "fliff"):
        if all(al): return pay_pm(size, kind, cur) - 1.0
        sub = [l for l, a in zip(cur, al) if a]; n2 = len(sub)
        if n2 < 2: return 0.0
        return pay_pm(n2, "P" if (kind == "F" and n2 == 2) else kind, sub) - 1.0
    price = "UD" if src == "UD" else "PP"
    return (R.pay(price, size, kind, cur) if all(al) else R.pay_void(price, size, kind, cur, al)) - 1.0


R7.slip_profit = slip_profit11
RAWG = {}


def setup11():
    t0 = time.time(); conn = psycopg.connect(os.environ["DATABASE_URL"]); conn.execute("SET statement_timeout = 0")
    ex, per = S.load_team(conn); S.TEAM["ex"], S.TEAM["per"] = ex, per
    raw, lines, nv, nfl = ld(conn, APPN); S.RAW = raw; RAWG["raw"] = raw; RAWG["lines"] = lines
    tee(f"SETUP|loaded {len(raw)} {APPN} legs ({nv} void), placeable-dropped {nfl}, DEND {S.DEND} in {time.time()-t0:.0f}s")
    S.build_datasets(["r5hre"], ["real"]); legs = S.DS[UDK]["legs"]
    R7.load_game(conn); R7.attach_game(legs); R8.attach_cal8(raw, lines, legs)
    if QUAL == "pp" and APPN in ("sleeper", "fliff"):
        rawp, _, nvp, _ = ld(conn, "prizepicks"); lg = S.finalize(S.make_legs(rawp, "r5hre", True)); S.DS[UDK]["snaps"] = lg["snaps"]
        tee(f"SETUP|qualification snapshots replaced by PP legs ({len(rawp)} rows)")
    S.GDAYS = sorted(d for d in S.DS[UDK]["byday"] if S.WF0 <= d <= S.DEND)
    tee(f"SETUP|legs {len(legs)} days {len(S.GDAYS)} {S.GDAYS[0]}..{S.GDAYS[-1]} HO days {sum(1 for d in S.GDAYS if d >= HOLD0)} ({time.time()-t0:.0f}s)")
    return conn


# ================================================================== metrics
def metr(P, Sl):
    is_, ho, h1, h2, m3 = R9.gmasks(); a = R9.summ(P, Sl, is_); b = R9.summ(P, Sl, is_ & h1); c = R9.summ(P, Sl, is_ & h2); h = R9.summ(P, Sl, ho); lo = None
    if a and a["nd"] >= 15:
        bm = (Sl > 0) & is_; bb = R8.boot_risk(P[bm], Sl[bm]); lo = None if bb is None else bb["roi_lo"]
    return dict(a=a, b=b, c=c, h=h, lo=lo)


def fr(v): return "na" if v is None else "%+.1f" % v["roi"]


def mline(tag, P, Sl):
    m = metr(P, Sl); a = m["a"]
    if a is None: return f"{tag}| n/a"
    h = m["h"]
    return (f"{tag}| spd {a['spd']:.1f} slips {a['n']:.0f} nd {a['nd']} ROI {a['roi']:+.1f} defl(b5) {'na' if m['lo'] is None else '%+.1f' % m['lo']} 25/26 {fr(m['b'])} 26/27 {fr(m['c'])} "
            f"HO {fr(h)} ({0 if h is None else int(h['n'])}) lose {a['lose']:.0f}% run {a['run']} dd {a['dd']:.1f}u dry {a['dry']}")


def pairline(tag, Pa, Sa, Pb, Sb):
    is_ = R9.gmasks()[0]; tee(f"{tag}| {R9.pf(R9.pair_days(Pa, Sa, Pb, Sb, is_ & ((Sa > 0) | (Sb > 0))))}")


# ================================================================== pools
PCX = {}


def pool_for(spec):
    kind = spec[0]
    if kind == "S": return S.pool(UDK, spec[1], spec[2], spec[3], spec[4])
    if spec in PCX: return PCX[spec]
    if kind == "F":   # fill: base pool legs first, extension pool (other line types / looser T) after
        _, T, RK, veto, eb, ee, T2 = spec; pb = S.pool(UDK, T, RK, veto, eb); pe = S.pool(UDK, T2, RK, veto, ee); out = {}
        for d in S.GDAYS:
            B = pb.get(d) or []; ids = set((c["pid"], c["b"]) for c in B); C = [dict(c, ext=0) for c in B] + [dict(c, ext=1) for c in (pe.get(d) or []) if (c["pid"], c["b"]) not in ids]
            if C: out[d] = C
        PCX[spec] = out; return out
    if kind == "B": PCX[spec] = band_pool(*spec[1:]); return PCX[spec]
    raise ValueError(spec)


def gate_ok(c, toks):
    for t in toks:
        if t.startswith("g:"):
            _, at, th = t.split(":"); v = c.get(at, float("nan"))
            if not (v == v and v >= float(th)): return False
        elif t.startswith("gl:"):   # low gate: trailing below threshold (placebo/negative control)
            _, at, th = t.split(":"); v = c.get(at, float("nan"))
            if not (v == v and v < float(th)): return False
    return True


def eval11(t):
    sname, spec, key, cap, asof, nl, filt = t
    try:
        pcap, share, gcap, Bd = R8.CAPS8[cap]; nd = len(S.GDAYS); ix = {d: i for i, d in enumerate(S.GDAYS)}; toks = [x for x in filt.split(",") if x]
        rtoks = [x for x in toks if not x.startswith(("g:", "gl:"))]; gtoks = [x for x in toks if x.startswith(("g:", "gl:"))]
        out = {n: (np.zeros(nd), np.zeros(nd)) for n in nl}; (src, size, kind, frac), = R8.STRUCTS8[sname]; pl = pool_for(spec); ao = R8.parse_rule(asof)[0] if asof else None
        for d in S.GDAYS:
            di = ix[d]; C = pl.get(d)
            if not C: continue
            Cuse = C
            if ao is not None:
                fam = np.array([c["fam"] for c in C]); sd = np.array([c["sd"] for c in C]); lb = np.array([c["lb"] for c in C]); m = ao.mask(d, fam, sd, lb); Cuse = [c for c, mm_ in zip(C, m) if not mm_]
                nv_ = [(c["fam"], c["sd"], c["lb"], c["won"] * c["mm"]) for c in C if not c["void"]]
                if nv_: ao.update(d, np.array([x[0] for x in nv_]), np.array([x[1] for x in nv_]), np.array([x[2] for x in nv_]), np.array([x[3] for x in nv_], float))
            if rtoks: Cuse = [c for c in Cuse if R8.keep_leg8(c, rtoks)]
            if gtoks: Cuse = [c for c in Cuse if gate_ok(c, gtoks)]
            if not Cuse: continue
            Cs = sorted(Cuse, key=lambda c: (c.get("ext", 0), -c[key], -c["hre"], c["pid"]))
            sl = R8.day_slips8(Cs, size, 30, pcap, share, gcap, Bd); pr = [slip_profit11(src, size, kind, cur) for cur in sl]; cs = np.concatenate([[0.0], np.cumsum(pr)])
            for n in nl:
                nn = min(len(sl), n); out[n][0][di] += cs[nn]; out[n][1][di] += nn
        return (t, out)
    except Exception as e:
        import traceback; print("ERR", t, repr(e), traceback.format_exc()[-800:], flush=True); return (t, None)


def prun(tasks):
    for t in tasks: pool_for(t[1])        # warm pool caches in parent (fork shares them)
    out = {}
    with Pool(PROCS) as pl:
        for i, (t, r) in enumerate(pl.imap_unordered(eval11, tasks, chunksize=1)):
            if r is not None: out[t] = r
            if (i + 1) % 25 == 0: tee(f"PROG|{i+1}/{len(tasks)} {time.time()-T0:.0f}s")
    return out


# ================================================================== trailing features + band pools (task 3)
THS = (0.6, 0.7, 0.8)
BA = {}


def attach_trailing(conn):
    import pandas as pd, research_atlas as ra
    legs = S.DS[UDK]["legs"]; raw = RAWG["raw"]; lines = RAWG["lines"]; LM = {}
    for r, l_ in zip(raw, lines):
        k = (r[0], r[8], r[2], r[1], r[3])
        if l_ is not None and (k not in LM or l_ < LM[k]): LM[k] = l_
    df = pd.DataFrame({"player_id": [l["pid"] for l in legs], "game_date": [l["d"] for l in legs], "prop": [l["b"][1] for l in legs], "side": [l["b"][0] for l in legs],
                       "line": [LM.get((l["d"], l["pid"], l["b"][1], l["b"][0], l["b"][2]), np.nan) for l in legs]})
    g = ra.load_gamelog(conn); gl = ra.add_gamelog_trail(df, g)
    # tr10: prior (strictly earlier days) on-board leg hit rate of the same player/prop/side, last 10 appearance-days, min 6
    t = pd.DataFrame({"pid": [r[8] for r in raw if not r[11]], "prop": [r[2] for r in raw if not r[11]], "side": [r[1] for r in raw if not r[11]], "d": [r[0].toordinal() for r in raw if not r[11]], "won": [r[4] for r in raw if not r[11]]})
    day = t.groupby(["pid", "prop", "side", "d"], sort=True).won.mean().reset_index(); gc = day.groupby(["pid", "prop", "side"], sort=False).ngroup().values
    tr = ra.roll_prior(gc, day.won.values, None, 10, 6); m = day[["pid", "prop", "side", "d"]].copy(); m["tr10"] = tr
    q = pd.DataFrame({"pid": df.player_id.values, "prop": df.prop.values, "side": df.side.values, "d": [x.toordinal() for x in df.game_date]}).merge(m, on=["pid", "prop", "side", "d"], how="left")
    trv = q.tr10.values; glv = gl["gl10"]; nfin = 0
    for i, l in enumerate(legs):
        l["gl10"] = float(glv[i]) if glv[i] == glv[i] else float("nan"); l["tr10"] = float(trv[i]) if trv[i] == trv[i] else float("nan"); nfin += (l["gl10"] == l["gl10"])
    tee(f"TRAIL|attached gl10/tr10 to {len(legs)} legs; gl10 available {nfin}, tr10 available {int(np.isfinite(trv).sum())}")


def band_arrays():
    if "A" in BA: return BA["A"]
    legs = S.DS[UDK]["legs"]; bm = {}; B = np.zeros(len(legs), int)
    for i, l in enumerate(legs): B[i] = bm.setdefault(l["b"], len(bm))
    A = dict(B=B, nb=len(bm), RK=np.array([l["rk"] for l in legs]), RL=np.array([l["rl"] for l in legs]), Dd=np.array([l["d"].toordinal() for l in legs]),
             V=np.array([l["won"] * l["mm"] for l in legs]), VOID=np.array([bool(l["void"]) for l in legs]), legs=legs)
    BA["A"] = A; return A


def band_pool(T, RK, tf, mode, nmin, seed):
    """qualification by rank x trailing-form bands (atlas rankxtrail family) inside the fixed engine. A leg qualifies if some band (b, rank<=r<=RK, trailing>=thr) has as-of (strictly before the month)
    n>=nmin and mean(won*mm)>=T and the leg lies in it. mode base = thr None only (builder-style control), trail = thr bands only, union = both. seed != None: tf shuffled within (month, b) = placebo."""
    A = band_arrays(); legs = A["legs"]; n = len(legs); B = A["B"]; tfv = np.array([l.get(tf, np.nan) for l in legs], float)
    Dd = A["Dd"]; mon = np.array([dt.date.fromordinal(int(x)).year * 12 + dt.date.fromordinal(int(x)).month for x in Dd])
    if seed is not None:
        rng = np.random.default_rng(seed); g = mon * 1000 + B; o1 = np.lexsort((np.arange(n), g)); o2 = np.lexsort((rng.random(n), g)); new = np.empty(n); new[o1] = tfv[o2]; tfv = new
    js = {"base": [0], "trail": [1, 2, 3], "union": [0, 1, 2, 3]}[mode]; thr = [None] + list(THS); ok = np.zeros(n, bool); okn = ~A["VOID"]
    for mo in sorted(set(mon[Dd >= S.WF0.toordinal()])):
        y, m_ = (mo - 1) // 12, (mo - 1) % 12 + 1; st = dt.date(y, m_, 1).toordinal(); idx = np.where(mon == mo)[0]; train = (Dd < st) & okn & (A["RK"] <= S.RKMAX)
        for j in js:
            tm = np.ones(n, bool) if j == 0 else np.nan_to_num(tfv, nan=-1.0) >= thr[j]; mj = train & tm
            for r in range(1, RK + 1):
                mk = mj & (A["RK"] <= r); nn = np.bincount(B[mk], minlength=A["nb"]); ss = np.bincount(B[mk], weights=A["V"][mk], minlength=A["nb"]); q = (nn >= nmin) & (ss / np.maximum(nn, 1) >= T)
                if not q.any(): continue
                tj = np.ones(len(idx), bool) if j == 0 else (np.nan_to_num(tfv[idx], nan=-1.0) >= thr[j]); ok[idx] |= tj & (A["RL"][idx] <= r) & q[B[idx]]
    day = collections.defaultdict(list)
    for i in np.where(ok & (Dd >= S.WF0.toordinal()))[0]:
        l = legs[i]
        if l["d"] in S.DS[UDK]["byday"]: day[l["d"]].append(dict(l, pv=.5))
    return dict(day)


# ================================================================== modes
def mode_repro():
    tee("REPRO|PRE-REG: APP=underdog uses the unchanged r9 loader; target r9 = UD2 T.545 RK3 n10 c5 hier S:A:r0: IS ROI +19.7 / 25/26 +22.1 / 26/27 +9.0 / HO -5.0 (35 slips) spd 8.0; r10 standalone gave +3.3")
    NL = (6, 10, 20, 30); tasks = [(sn, ("S", T, RK, "none", "hi"), "p_hier", cap, "S:A:r0", NL, "") for sn in ("UD2", "UD4", "UD5F") for (T, RK) in ((.545, 3), (.545, 5), (.535, 5)) for cap in ("c5", "o10")]
    res = prun(tasks)
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        for n in NL: tee(mline(f"REPRO|{t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} n{n}", *o[n]))
    t = ("UD2", ("S", .545, 3, "none", "hi"), "p_hier", "c5", "S:A:r0", NL, ""); P, Sl = res[t][10]; a = R9.summ(P, Sl, R9.gmasks()[0]); b = R9.summ(P, Sl, R9.gmasks()[0] & R9.gmasks()[2]); c = R9.summ(P, Sl, R9.gmasks()[0] & R9.gmasks()[3])
    tee(f"REPRO|CHECK UD2 T.545 RK3 n10 c5: ROI {a['roi']:+.2f} (target +19.7, diff {a['roi']-19.7:+.2f}) 25/26 {b['roi']:+.2f} (22.1) 26/27 {c['roi']:+.2f} (9.0) -> {'PASS within 1 pt' if abs(a['roi']-19.7) <= 1.0 and abs(c['roi']-9.0) <= 1.0 else 'FAIL'}")


def mode_grid():
    SN = ["PP2P", "PP3P", "PP4P", "PP5P", "PP6P", "PP3F", "PP4F", "PP5F", "PP6F"]; TRK = [(.52, 5), (.53, 7), (.535, 5), (.535, 7), (.545, 3), (.545, 5), (.545, 7), (.54, 7), (.55, 5)]; NL = (6, 8, 10, 12, 15, 20, 25, 30)
    tasks = [(sn, ("S", T, RK, "none", "none"), "p_hier", cap, asof, NL, "") for sn in SN for (T, RK) in TRK for cap in ("o10", "c5") for asof in ("S:A:r0", "")]
    tee(f"GRID|{TA} tasks {len(tasks)} QUAL={QUAL}"); res = prun(tasks); rows = []
    for t, o in res.items():
        for n in NL:
            P, Sl = o[n]; m = metr(P, Sl)
            if m["a"] is None: continue
            rows.append((t, n, m, P, Sl))
            if R9.gmasks()[0][Sl > 0].sum() >= 0: tee(mline(f"GRID|CELL {TA} {t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} asof[{t[4]}] n{n}", P, Sl))
    tee(f"GRID|SELECT {TA}: cells {len(rows)}; positive 26/27 and (25/26 na or positive), IS slips>=150, best by deflated bootstrap ROI per slips/day band (in-sample selection; HO = 9 days unseen)")
    pos = [r for r in rows if r[2]["c"] and r[2]["c"]["roi"] > 0 and (r[2]["b"] is None or r[2]["b"]["roi"] > 0) and r[2]["a"]["n"] >= 150]
    tee(f"GRID|COUNT {TA}: cells positive both seasons (26/27 only if no 25/26): {len(pos)}/{len(rows)}")
    for lb, lo_, hi_ in (("6-9", 5.5, 9.5), ("10-14", 9.5, 14.5), ("15-22", 14.5, 22.5), ("23-30", 22.5, 31)):
        c = [r for r in pos if lo_ <= r[2]["a"]["spd"] < hi_ and r[2]["lo"] is not None]
        if not c: tee(f"GRID|BEST {TA} spd {lb}: none"); continue
        for r in sorted(c, key=lambda z: -z[2]["lo"])[:3]:
            t = r[0]; tee(mline(f"GRID|BEST {TA} spd {lb} {t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} asof[{t[4]}] n{r[1]}", r[3], r[4]))
    # nested (honest) selection: pick the best cell on days <= 11-30 by ROI with >=100 slips, evaluate on 12-01..12-12 + HO
    G = S.GDAYS; sel = np.array([d <= D("2026-11-30") for d in G]); ev = np.array([D("2026-12-01") <= d for d in G]); best = None
    for r in rows:
        P, Sl = r[3], r[4]; b = (Sl > 0) & sel
        if Sl[b].sum() < 100: continue
        z = P[b].sum() / Sl[b].sum()
        if best is None or z > best[0]: best = (z, r)
    if best: r = best[1]; t = r[0]; b = (r[4] > 0) & ev; tee(f"GRID|NESTED {TA}: best on <=11-30 = {t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} asof[{t[4]}] n{r[1]} ({100*best[0]:+.1f}% selection ROI) -> 12-01..12-21 ROI {100*r[3][b].sum()/max(r[4][b].sum(),1):+.1f} on {r[4][b].sum():.0f} slips")
    return rows


def mode_add72():
    SN = ["PP2P", "PP3F", "PP4F", "PP5F", "PP6F", "PP3P", "PP4P"]; TS = (.52, .53, .535, .54, .545); RKS = (3, 5, 7); NL = (3, 6, 10, 15, 20, 30)
    tasks = [(sn, ("S", T, RK, "both", "none"), "hre", cap, asof, NL, "") for sn in SN for T in TS for RK in RKS for cap in ("c1",) for asof in ("",)]
    tee(f"ADD72|{TA} as-of pool method (veto 'both': bucket must be >= T in both season blocks as of each month, n>=60 / block2 n>=15 veto; all sides; hre order; cap2 share<=1) tasks {len(tasks)}"); res = prun(tasks)
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        for n in NL: tee(mline(f"ADD72|{TA} {t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} n{n}", *o[n]))
    # same cells without the both-seasons veto (builder pool, 'none') for the paired view: does the two-season rule add anything as-of?
    tasks2 = [(sn, ("S", T, RK, "none", "none"), "hre", "c1", "", NL, "") for sn in SN for T in TS for RK in RKS]; res2 = prun(tasks2)
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        t2 = (t[0], ("S", t[1][1], t[1][2], "none", "none"), "hre", "c1", "", NL, "")
        if t2 in res2:
            for n in (6, 15): pairline(f"ADD72|PAIR {TA} {t[0]} T{t[1][1]} RK{t[1][2]} n{n} veto-both minus none", res2[t2][n][0], res2[t2][n][1], o[n][0], o[n][1])
    # the reference ADDENDUM72 PP set: PP5F T.54 RK5 n6
    t = ("PP5F", ("S", .54, 5, "both", "none"), "hre", "c1", "", NL, "")
    if t in res: tee(mline(f"ADD72|REF ADDENDUM72 PP5F T.54 RK5 n6 as-of (in-sample was +11.5 / 8.9 / 21.2 / 5.5 spd)", *res[t][6]))


def mode_lp():
    """task 4: UD lower/higher payout legs as volume. excl hi = regular+lower (builder), none = + higher_payout, lo = regular+higher; fill = builder pool first, then extension legs"""
    SN = ["UD2", "UD3F", "UD4", "UD5F", "UD6F"]; NL = (3, 6, 10, 15, 20, 30); cfgs = [(.545, 3), (.545, 5), (.535, 5)]; tasks = []
    for sn in SN:
        for (T, RK) in cfgs:
            for cap in ("o10", "c5"):
                for nm, spec in (("base", ("S", T, RK, "none", "hi")), ("all", ("S", T, RK, "none", "none")), ("nolow", ("S", T, RK, "none", "lo")), ("fill", ("F", T, RK, "none", "hi", "none", T)), ("fillT52", ("F", T, RK, "none", "hi", "none", .52))):
                    tasks.append((sn, spec, "p_hier", cap, "S:A:r0", NL, ""));
    res = prun(tasks); name = {("S", "hi"): "base", ("S", "none"): "all", ("S", "lo"): "nolow"}
    def nm(t):
        s = t[1]
        if s[0] == "F": return "fill" if s[6] == s[1] else "fillT52"
        return name[(s[0], s[4])]
    for t, o in sorted(res.items(), key=lambda kv: (kv[0][0], kv[0][1][1], kv[0][1][2], kv[0][3], nm(kv[0]))):
        for n in NL: tee(mline(f"LP|{t[0]} T{t[1][1]} RK{t[1][2]} {t[3]} {nm(t)} n{n}", *o[n]))
    for sn in SN:
        for (T, RK) in cfgs:
            for cap in ("o10", "c5"):
                b = res.get((sn, ("S", T, RK, "none", "hi"), "p_hier", cap, "S:A:r0", NL, ""))
                for sp in (("S", T, RK, "none", "none"), ("F", T, RK, "none", "hi", "none", T), ("F", T, RK, "none", "hi", "none", .52)):
                    e = res.get((sn, sp, "p_hier", cap, "S:A:r0", NL, ""))
                    if b and e:
                        for n in (10, 30): pairline(f"LP|PAIR {sn} T{T} RK{RK} {cap} n{n} {sp[0]}{'' if sp[0]=='S' else sp[-1]}{sp[4]} minus base", b[n][0], b[n][1], e[n][0], e[n][1])


def mode_band(conn):
    attach_trailing(conn)
    SN = ["UD2", "UD4"] if TA == "UD" else ["PP2P", "PP5F"]; NL = (3, 6, 10, 20, 30); cfgs = [(.52, 5), (.535, 5), (.545, 5), (.535, 7)]; cap = "o10"; tasks = []
    for sn in SN:
        for (T, RK) in cfgs:
            tasks.append((sn, ("S", T, RK, "none", "hi" if TA == "UD" else "none"), "p_hier", cap, "S:A:r0", NL, ""))      # real builder qualification
            for tf in ("gl10", "tr10"):
                for mode in ("base", "trail", "union"): tasks.append((sn, ("B", T, RK, tf, mode, 40, None), "p_hier", cap, "S:A:r0", NL, ""))
            for tf in ("gl10", "tr10"): tasks.append((sn, ("S", T, RK, "none", "hi" if TA == "UD" else "none"), "p_hier", cap, "S:A:r0", NL, f"g:{tf}:.6"))   # gate on top of builder pool
    tee(f"BAND|{TA} tasks {len(tasks)}"); res = prun(tasks)
    def key(t): return (t[0], t[1][1], t[1][2])
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        lab = ("builder" if t[1][0] == "S" and not t[6] else (f"gate{t[6]}" if t[1][0] == "S" else f"band-{t[1][4]}-{t[1][3]}"))
        for n in NL: tee(mline(f"BAND|{t[0]} T{t[1][1]} RK{t[1][2]} {lab} n{n}", *o[n]))
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        if t[1][0] == "S" and not t[6]: continue
        b = res.get((t[0], ("S", t[1][1], t[1][2], "none", "hi" if TA == "UD" else "none"), "p_hier", cap, "S:A:r0", NL, ""))
        if b:
            lab = f"gate{t[6]}" if t[1][0] == "S" else f"band-{t[1][4]}-{t[1][3]}"
            for n in (10, 30): pairline(f"BAND|PAIR {t[0]} T{t[1][1]} RK{t[1][2]} {lab} n{n} minus builder", b[n][0], b[n][1], o[n][0], o[n][1])
    # placebo: tf shuffled within (month, b); same search (trail bands + gate), NPL seeds, for T.535 RK5
    for sn in SN:
        for tf in ("gl10", "tr10"):
            T, RK = .535, 5; spec_r = ("B", T, RK, tf, "trail", 40, None); real = res[(sn, spec_r, "p_hier", cap, "S:A:r0", NL, "")]; ptasks = [(sn, ("B", T, RK, tf, "trail", 40, s), "p_hier", cap, "S:A:r0", NL, "") for s in range(NPL)]
            pr = prun(ptasks)
            for n in (10, 30):
                is_ = R9.gmasks()[0]; f = lambda P, Sl: 100 * P[(Sl > 0) & is_].sum() / max(Sl[(Sl > 0) & is_].sum(), 1); g_ = lambda P, Sl: P[is_ & True].mean()
                rr = f(*real[n]); pp = np.array([f(*pr[t][n]) for t in ptasks if t in pr]); du = real[n][0][is_].mean(); pdu = np.array([pr[t][n][0][is_].mean() for t in ptasks if t in pr])
                tee(f"BAND|PLACEBO {sn} {tf} trail bands T{T} RK{RK} n{n}: real ROI {rr:+.1f} du/day {du:+.3f} spd {real[n][1][is_].mean():.1f} | placebo ROI mean {pp.mean():+.1f} sd {pp.std():.1f} du/day mean {pdu.mean():+.3f} sd {pdu.std():.3f} | real beats {100*(pp<rr).mean():.0f}% (du: {100*(pdu<du).mean():.0f}%) of {len(pp)} shuffles")

def mode_gate(conn):
    """task 3b: trailing-form gate (gl10/tr10 >= thr) on top of the builder pool, sweep + placebo (tf shuffled within month x bucket, same sweep, max-statistic)"""
    attach_trailing(conn); ex = "hi" if TA == "UD" else "none"
    SN = ["UD2", "UD3F", "UD4", "UD5F", "UD6F"] if TA == "UD" else ["PP2P", "PP3F", "PP4F", "PP5F"]; cfgs = [(.535, 5), (.545, 5), (.535, 7), (.545, 3)]; NL = (6, 10, 30); THR_ = (.5, .6, .7, .8); tasks = []; cap = "o10"
    for sn in SN:
        for (T, RK) in cfgs:
            tasks.append((sn, ("S", T, RK, "none", ex), "p_hier", cap, "S:A:r0", NL, ""))
            for tf in ("tr10", "gl10"):
                for th in THR_: tasks.append((sn, ("S", T, RK, "none", ex), "p_hier", cap, "S:A:r0", NL, f"g:{tf}:{th}"))
    tee(f"GATE|{TA} tasks {len(tasks)}"); res = prun(tasks); is_ = R9.gmasks()[0]
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        for n in NL: tee(mline(f"GATE|{t[0]} T{t[1][1]} RK{t[1][2]} {t[6] or 'builder'} n{n}", *o[n]))
    def stat(r, t, n):
        b = res[(t[0], t[1], t[2], t[3], t[4], t[5], "")] if r is res else r[(t[0], t[1], t[2], t[3], t[4], t[5], "")]
        return b
    for t, o in sorted(res.items(), key=lambda kv: str(kv[0])):
        if not t[6]: continue
        b = res[(t[0], t[1], t[2], t[3], t[4], t[5], "")]
        for n in (10,): pairline(f"GATE|PAIR {t[0]} T{t[1][1]} RK{t[1][2]} {t[6]} n{n} minus builder", b[n][0], b[n][1], o[n][0], o[n][1])
    # real max statistic over the gate sweep per (struct, cfg), du/day (IS) at n10
    def sweep_stat(rs):
        out = {}
        for sn in SN[:3]:
            for cfg in cfgs:
                sp = ("S", cfg[0], cfg[1], "none", ex); b = rs[(sn, sp, "p_hier", cap, "S:A:r0", NL, "")][10][0][is_].mean(); best = -9
                for tf in ("tr10", "gl10"):
                    for th in THR_: best = max(best, rs[(sn, sp, "p_hier", cap, "S:A:r0", NL, f"g:{tf}:{th}")][10][0][is_].mean() - b)
                out[(sn, cfg)] = best
        return out
    real = sweep_stat(res); legs = S.DS[UDK]["legs"]; n_ = len(legs); mon = np.array([l["d"].year * 12 + l["d"].month for l in legs]); Bc = np.array([hash(l["b"]) % 1000003 for l in legs]); g = mon * 1000003 + Bc
    orig = {a: np.array([l[a] for l in legs]) for a in ("tr10", "gl10")}; o1 = np.lexsort((np.arange(n_), g)); pl = []
    for seed in range(NPL):
        rng = np.random.default_rng(100 + seed); o2 = np.lexsort((rng.random(n_), g))
        for a in ("tr10", "gl10"):
            new = np.empty(n_); new[o1] = orig[a][o2]
            for l, v in zip(legs, new): l[a] = float(v)
        S.PC.clear(); PCX.clear(); pt = []
        for sn in SN[:3]:
            for (T, RK) in cfgs:
                pt.append((sn, ("S", T, RK, "none", ex), "p_hier", cap, "S:A:r0", NL, ""))
                for tf in ("tr10", "gl10"):
                    for th in THR_: pt.append((sn, ("S", T, RK, "none", ex), "p_hier", cap, "S:A:r0", NL, f"g:{tf}:{th}"))
        pl.append(sweep_stat(prun(pt)))
    for k, v in real.items():
        arr = np.array([p[k] for p in pl]); tee(f"GATE|PLACEBO {k[0]} T{k[1][0]} RK{k[1][1]}: real best-of-8 gate du/day gain {v:+.3f} | placebo best-of-8 mean {arr.mean():+.3f} sd {arr.std():.3f} max {arr.max():+.3f} | real exceeds {100*(arr<v).mean():.0f}% of {len(arr)} placebo sweeps")
    allr = np.mean(list(real.values())); allp = np.array([np.mean(list(p.values())) for p in pl]); tee(f"GATE|PLACEBO pooled mean best-of-8 gain over {len(real)} (struct,cfg): real {allr:+.3f} vs placebo {allp.mean():+.3f} sd {allp.std():.3f}; real exceeds {100*(allp<allr).mean():.0f}% of {len(allp)}")


def main():
    conn = setup11(); tee(f"START|APP {APPN} modes {MODES} QUAL {QUAL} procs {PROCS}")
    for m in MODES:
        t1 = time.time()
        if m == "REPRO": mode_repro()
        elif m == "GRID": mode_grid()
        elif m == "ADD72": mode_add72()
        elif m == "LP": mode_lp()
        elif m == "BAND": mode_band(conn)
        elif m == "GATE": mode_gate(conn)
        tee(f"{m}|DONE {time.time()-t1:.0f}s")
    tee(f"ALL|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
