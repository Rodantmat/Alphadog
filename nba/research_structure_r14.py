#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 14 (front: slip strategy and structure), 2026-12-22.
Imports research_structure_r13b (-> r13 -> r12 -> ... r6): same evaluator, monthly as-of qualification (n>=60), void-aware exact pricing, caps, deflation (8 pts), paired 7-day block CIs.
Stages (env STG14):
  ASOF  task 1 : as-of replacement for the hindsight Under-only wide sources: mixed-side (M) and as-of side-veto (AO) sources vs the hindsight Under-only (U) at the same shapes; 6-30/day ladders
  PORT  task 2 : multi-strategy UD book (depth-aware primary + T.57 P4L3G8 + 4F add-on + as-of volume tier) with exposure caps (player/leg/game/team), effective-independent-bets budget cap, portfolio metrics
  TIP   task 3 : first-tip / last-tip per slip, pool depth per day, depth-aware stake test, same-night sequencing test (early vs late settlement)
  APP   task 4 : per-app books PP / Betr (PP legs, Betr tables) / Sleeper / Fliff natives with caps, payout-scale break-even
Env: STG14 RUN14 PROCS LIMIT
Writes only nba_research.x_structure_r14_lines / x_structure_r14_cells / x_structure_r14_series."""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r13b as B13
R13 = B13.R13; R12, R11, R10 = R13.R12, R13.R11, R13.R10
R9, R8, R7, R6 = R13.R9, R13.R8, R13.R7, R13.R6
S_, mk8, pnl = R8.S_, R8.mk8, R8.pnl
M = R10.M
STG = os.environ.get("STG14", "ASOF"); RUN = os.environ.get("RUN14", "r14"); LIMIT = int(os.environ.get("LIMIT", "0"))
fx = R13.fx; cap_select = R13.cap_select; arr_w = R13.arr_w; seg = R13.seg
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r14_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r14_lines(run,stage,line) values (%s,%s,%s)", (RUN, STG, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r14_cells(run text, stage text, name text, variant text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r14_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN, stage, name, "M", r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r14_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r14_series where run=%s and name=%s", (RUN, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r14_series values (%s,%s,%s,%s,%s)", [(RUN, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (B13, R13, R12, R11, R10, R9, R8, R7, R6): m_.tee = tee
for m_ in (R13, R12, R11, R10, R9, R8, R7): m_.save_series = save_series
R13.save_cell = save_cell
R11.save_cell = lambda *a, **k: None
nonpo_ = lambda: M["nonpo"]


# ------------------------------------------------------------------ as-of side veto (qualification wrapper)
_Q0 = R6.qualify


def qualify_ao(snap, T, RK, veto, excl, nmin=60):
    """excl 'AO|<base>|<thr>': a SIDE (Under/Over) is allowed in a month only if its pooled trailing value (mean won*mm over all buckets with rank cutoff RK, base exclusion applied, strictly before the month) >= thr (n>=nmin). As-of: uses only the monthly snapshot."""
    if not excl.startswith("AO|"): return _Q0(snap, T, RK, veto, excl, nmin)
    _, base, thr = excl.split("|"); thr = float(thr); ex = R6.EXCL[base]; agg = {"Under": [0, 0.0], "Over": [0, 0.0]}
    for (b, r, k), a in snap.items():
        if r != RK or ex(b): continue
        agg[b[0]][0] += a[0]; agg[b[0]][1] += a[1]
    bad = sorted(sd for sd, (n, s) in agg.items() if n >= nmin and s / n < thr)
    tmp = "AOX|" + base + "|" + ",".join(bad)
    if tmp not in R6.EXCL: R6.EXCL[tmp] = (lambda b, ex=ex, bad=tuple(bad): bool(ex(b) or b[0] in bad))
    return _Q0(snap, T, RK, veto, tmp, nmin)


R6.qualify = qualify_ao


# ------------------------------------------------------------------ helpers
def drought_is(p, s, mask=None): return B13.drought_is(p, s, M["nonpo"] if mask is None else mask)


def fl(r, label, p, s): return R13.line(r, label) + f" | drought in-season {drought_is(p, s)}d"


def daily_stats(p, s, n):
    m = M["nonpo"] & (s > 0)
    if m.sum() == 0: return "no bet days"
    st = s[m]; nn = n[m]
    return f"bet-days {int(m.sum())} | slips/bet-day mean {nn.mean():.1f} p95 {np.percentile(nn,95):.0f} max {nn.max():.0f} | staked units/day (1u core) mean {st.mean():.2f} p95 {np.percentile(st,95):.2f} max {st.max():.2f}"


def report(label, kept, wf, stage, p0=None, s0=None, save=True, dd=True):
    p, s, n = arr_w(kept, wf); r = R13.full(p, s, label, stage, n=n, save=False)
    if r is None: tee(f"R14|{stage} {label}: too few slips"); return None, p, s, n
    pl = (" | " + R13.pair("vs T55 primary", p0, s0, p, s)) if p0 is not None else ""
    tee(f"R14|{stage} " + fl(r, label, p, s) + pl + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} pre-12-09 {fx(r['pre'])} | " + daily_stats(p, s, n))
    if dd: R13.ddline(label, p, s)
    if save: save_cell(stage, label, r, json.dumps(dict(dis=drought_is(p, s))))
    save_series(f"{stage}_{label.replace(' ', '_').replace('+', 'p')}", p, s)
    return r, p, s, n


def collect2(byn, C, order, prfn=None):
    """per-slip records; prfn(setname, rec)->net units, default UD/PP pricing by C[k][3]"""
    G = R6.GDAYS; out = []
    for k in C:
        r = byn.get(k)
        if r is None: continue
        seq = collections.Counter()
        for rr in r["recs"]:
            di = rr[0]; d = G[di]; legs = rr[9]; seq[di] += 1
            pr = prfn(k, rr) if prfn else R8.rec_pr(C[k][3], rr)
            out.append(dict(di=di, d=str(d), set=k, prio=order.index(k), seq=seq[di], pr=pr, legs=legs, over=any(l[2] == "Over" for l in legs),
                            game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    return out


def src_alone(byn, k, nsets, price="UD"):
    P, S = pnl(byn[k]["recs"], nsets, price); return P.sum(0), S.sum(0)


def neff_cap(kept, wf, kappa, rho=.15):
    """effective-independent-bets budget: per day N_eff = sum over games m_g/(1+rho(m_g-1)), m_g = distinct legs (pid,prop,side) of that game among ALL the day's candidate slips; budget = kappa*N_eff stake units;
    slips are admitted in priority order until the budget is used (a slip that does not fit is skipped, later cheaper slips may still fit)."""
    byday = collections.defaultdict(list)
    for x in kept: byday[x["di"]].append(x)
    out = []; ne = {}
    for di, L in byday.items():
        legs = {}
        for x in L:
            for l, g in zip(x["legs"], x["game"]): legs[(l[0], l[1], l[2])] = g
        cg = collections.Counter(legs.values()); N = sum(m / (1 + rho * (m - 1)) for m in cg.values()); ne[di] = N; B = kappa * N; used = 0.0
        for x in sorted(L, key=lambda z: (z["prio"], z["seq"])):
            w = wf(x)
            if used + w <= B + 1e-9: out.append(x); used += w
    return out, ne


def ladder(tag, slips, order, wmap, k0, avail, p0, s0, targets=B13.TARGETS):
    nonpo = M["nonpo"]; g = {}
    wf = (lambda x: wmap[x["set"]]) if wmap else None
    for k in range(k0, len(order) + 1):
        srcs = set(order[:k])
        if not srcs <= avail: continue
        for cn, cap in B13.CAPS_L:
            kept = [x for x in cap_select(slips, srcs, cap) if nonpo[x["di"]]]; p, s, n = arr_w(kept, wf)
            if s.sum() < 30: continue
            m = nonpo & (n > 0); spd = float(n[m].sum()) / max(1, int(m.sum())); S1 = float(s[M["H1"]].sum()); S2 = float(s[M["H2"]].sum())
            g[(k, cn)] = dict(spd=spd, roi=100 * float(p[nonpo].sum()) / max(float(s[nonpo].sum()), 1e-9), h1=100 * float(p[M["H1"]].sum()) / S1 if S1 else float("nan"), h2=100 * float(p[M["H2"]].sum()) / S2 if S2 else float("nan"), kept=kept)
    sel = {}
    for T in targets:
        hit = None
        for k in range(k0, len(order) + 1):
            for cn, _ in B13.CAPS_L:
                if (k, cn) in g and g[(k, cn)]["spd"] >= .95 * T: hit = (k, cn); break
            if hit: break
        if not hit:
            tee(f"R14|LADTARGET {tag} {T}/day: NOT REACHABLE (max spd {max((v['spd'] for v in g.values()), default=0):.2f})"); continue
        kept = g[hit]["kept"]; p, s, n = arr_w(kept, wf); nm = f"{tag}{T}"; r = R13.full(p, s, nm, "LAD", n=n, save=False)
        tee(f"R14|LADSEL {tag} target {T}/day -> k={hit[0]} (+{order[hit[0]-1]}) caps {hit[1]}: " + fl(r, nm, p, s) + " | " + R13.pair("vs T55 primary", p0, s0, p, s) + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} pre-12-09 {fx(r['pre'])} | " + daily_stats(p, s, n))
        R13.ddline(nm, p, s); save_cell("LAD", nm, r, json.dumps(dict(k=hit[0], cap=hit[1], dis=drought_is(p, s)))); save_series(f"LAD_{nm}", p, s); sel[T] = (p, s, hit)
    return sel


# ------------------------------------------------------------------ source definitions
def ud_ctx():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); return "ud_rank"


UEX = None


def wide_cfgs(ds):
    """task-1 grid: shapes of the R11 wide sources x side treatment: U = hindsight Under-only (regular+lower), M = mixed sides (excl hi), AO50/AO53 = mixed with as-of side veto thr .50/.53"""
    global UEX
    UEX = R9.reg_excl(None, "Under", ["regular", "lower_payout"])
    shapes = [("s4", 4, "F", 3, .54, 4, "sr"), ("s2", 2, "P", 4, .54, 5, "sr"), ("h4", 4, "F", 3, .54, 4, "rav_hand_shr"), ("h2", 2, "P", 4, .54, 5, "rav_hand_shr"),
              ("L4", 4, "F", 4, .52, 6, "sr"), ("L2", 2, "P", 6, .52, 6, "sr"), ("W4", 4, "F", 6, .52, 7, "sr"), ("W2", 2, "P", 10, .52, 7, "sr"), ("WW4", 4, "F", 8, .50, 7, "sr"), ("WW2", 2, "P", 14, .50, 7, "sr")]
    modes = [("U", UEX), ("M", "hi"), ("AO50", "AO|hi|0.50"), ("AO53", "AO|hi|0.53")]
    C = collections.OrderedDict()
    for sn, size, kind, n, T, RK, key in shapes:
        for mn, ex in modes: C[f"{mn}_{sn}"] = (ds, [S_(size, kind, n, T, RK, key, "none", ex)], "chain", "UD")
    return C, shapes, [m[0] for m in modes]


def core_cfgs(ds):
    C = collections.OrderedDict()
    for T in (.59, .57, .55):
        t = int(round(T * 100)); C[f"B{t}"] = (ds, R13.src_sets(T, "sr"), "chain", "UD"); C[f"H{t}"] = (ds, R13.src_sets(T, "rav_hand_shr"), "chain", "UD")
    C["G59"] = (ds, [S_(2, "P", 3, .59, 5, "sr", "none", "hi")], "chain", "UD")
    return C


# ------------------------------------------------------------------ ASOF
def stage_ASOF():
    ds = ud_ctx(); nonpo = M["nonpo"]
    tee("R14|PREREG ASOF (frozen before any run): replace the hindsight Under-only wide sources (R11 U*, UX*) by sources that need no hindsight: M = mixed sides (Over+Under, regular+lower, T lower) and AO50/AO53 = mixed with an as-of SIDE veto (a side is allowed in month m only if its pooled trailing value mean(won*mm), rank<=RK, before month m, >= .50 / .53, n>=60). Shapes = R11 wide sources s4,s2,h4,h2 (T.54), L4,L2 (T.52), W4,W2 (T.52), WW4,WW2 (T.50). Part A: source-alone rows U vs M vs AO50 vs AO53 per shape (ROI, both seasons, Over share). Part B: 6..30/day ladders, priority = core (B59,H59,G59,B57,H57,B55,H55) then wide sources in the R11/R13 order with weights core 1, T.55 fillers .5, wide group1 (s4,s2,h4,h2) .25, wide group2 (L,W,WW) .1, ladders TIER-U (hindsight, = r13 LAD TIER with U* sources), TIER-M, TIER-AO50, TIER-AO53; caps P3L2G6..P16L12G32; target rule as r13. Under-only U rows are the hindsight reference, never a recommendation.")
    CW, shapes, modes = wide_cfgs(ds); CC = core_cfgs(ds); ALL = collections.OrderedDict(list(CC.items()) + list(CW.items())); names = list(ALL)
    if LIMIT: names = names[:LIMIT] + [k for k in ("B55", "H55") if k not in names[:LIMIT]]
    res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    # part A
    tee("R14|ASOFA source-alone rows (1u/slip, UD pricing, own chain, <=1 shared player): shape mode: slips ROI 25/26 26/27 Over-share")
    for sn, size, kind, n, T, RK, key in shapes:
        for mn in modes:
            k = f"{mn}_{sn}"
            if k not in byn: continue
            p, s = src_alone(byn, k, 1); r = R13.full(p, s, k, "ASOFA", save=False)
            if r is None: tee(f"R14|ASOFA {k}: too few"); continue
            ov = np.mean([l[2] == "Over" for rr in byn[k]["recs"] for l in rr[9]]) if byn[k]["recs"] else float("nan")
            tee(f"R14|ASOFA {k} ({size}{kind}x{n} RK{RK} T{T} {key}): spd {r['spd']:.2f} slips {r['nsl']} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} lose {r['lose']:.0f}% run {r['run']} Over-legs {100*ov:.0f}% {'BOTH-POS' if r['h1']>0 and r['h2']>0 else ''}")
            save_cell("ASOFA", k, r, "")
    # part B ladders
    avail = set(byn)
    CCs = CC
    def sources_for(mode):
        wide1 = [f"{mode}_{x}" for x in ("s4", "s2", "h4", "h2")]; wide2 = [f"{mode}_{x}" for x in ("L4", "L2", "W4", "W2", "WW4", "WW2")]
        order = ["B59", "H59", "G59", "B57", "H57", "B55", "H55"] + wide1 + wide2
        w = {**{k: 1 for k in ("B59", "H59", "G59", "B57", "H57")}, **{"B55": .5, "H55": .5}, **{k: .25 for k in wide1}, **{k: .1 for k in wide2}}
        return order, w
    # primary reproduction (T55 B+H P3L2G6) from the flat slips
    ordp = ["B55", "H55"]; C_ = {k: ALL[k] for k in ordp if k in byn}
    slips0 = collect2(byn, C_, ordp); kept0 = [x for x in cap_select(slips0, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0)
    r0 = R13.full(p0, s0, "T55 primary", "LAD", n=n0, save=False); tee("R14|ASOFPRIMARY " + fl(r0, "T55 primary B55+H55 P3L2G6 (reproduced)", p0, s0))
    for mode in ("U", "M", "AO50", "AO53"):
        order, w = sources_for(mode); order = [k for k in order if k in byn]
        C = {k: ALL[k] for k in order}; slips = collect2(byn, C, order); av = set(order)
        tee(f"R14|ASOFB mode {mode}: sources built " + ", ".join(f"{k}:{sum(1 for x in slips if x['set']==k)}" for k in order))
        ladder("TIER" + mode + "_", slips, order, {k: w[k] for k in order}, 5, av, p0, s0)
    # flat as-of ladder (stake weights all 1) for AO50 = does stake weighting matter?
    order, w = sources_for("AO50"); order = [k for k in order if k in byn]; C = {k: ALL[k] for k in order}; slips = collect2(byn, C, order)
    ladder("FLATAO50_", slips, order, None, 5, set(order), p0, s0, targets=(10, 20, 30))
    tee("R14|ASOF done")


# ------------------------------------------------------------------ PORT
def port_sources(ds):
    """depth-aware primary (BD,HD: g3 D20), fixed T.57 (B57,H57), 4F add-on (F4), fillers T.55 (B55,H55), volume as-of (AO50 wide)"""
    UEXl = R9.reg_excl(None, "Under", ["regular", "lower_payout"])
    fixed = collections.OrderedDict()
    fixed["B57"] = (ds, R13.src_sets(.57, "sr"), "chain", "UD"); fixed["H57"] = (ds, R13.src_sets(.57, "rav_hand_shr"), "chain", "UD")
    fixed["B55"] = (ds, R13.src_sets(.55, "sr"), "chain", "UD"); fixed["H55"] = (ds, R13.src_sets(.55, "rav_hand_shr"), "chain", "UD")
    fixed["F4"] = (ds, [S_(4, "F", 2, .57, 5, "sr", "none", "hi")], "chain", "UD")            # 4F add-on: two extra 4-pick Flex slips per day from the T.57 pool (RK5)
    fixed["F4b"] = (ds, [S_(4, "F", 2, .55, 5, "rav_hand_shr", "none", "hi")], "chain", "UD")
    AOx = "AO|hi|0.50"
    fixed["VM4"] = (ds, [S_(4, "F", 3, .54, 4, "sr", "none", AOx)], "chain", "UD"); fixed["VM2"] = (ds, [S_(2, "P", 4, .54, 5, "sr", "none", AOx)], "chain", "UD")
    fixed["VH4"] = (ds, [S_(4, "F", 3, .54, 4, "rav_hand_shr", "none", AOx)], "chain", "UD"); fixed["VH2"] = (ds, [S_(2, "P", 4, .54, 5, "rav_hand_shr", "none", AOx)], "chain", "UD")
    fixed["VW4"] = (ds, [S_(4, "F", 6, .52, 7, "sr", "none", AOx)], "chain", "UD"); fixed["VW2"] = (ds, [S_(2, "P", 10, .52, 7, "sr", "none", AOx)], "chain", "UD")
    fixed["VX4"] = (ds, [S_(4, "F", 8, .50, 7, "sr", "none", AOx)], "chain", "UD"); fixed["VX2"] = (ds, [S_(2, "P", 14, .50, 7, "sr", "none", AOx)], "chain", "UD")
    depth = [dict(name="BD", ds=ds, sets=R13.src_sets(.55, "sr"), rule=("adapt", 20, [.59, .57, .55])), dict(name="HD", ds=ds, sets=R13.src_sets(.55, "rav_hand_shr"), rule=("adapt", 20, [.59, .57, .55]))]
    return fixed, depth


PW = {"BD": 1, "HD": 1, "B57": 1, "H57": 1, "F4": .5, "F4b": .5, "B55": .5, "H55": .5, "VM4": .25, "VM2": .25, "VH4": .25, "VH2": .25, "VW4": .1, "VW2": .1, "VX4": .1, "VX2": .1}
PORDER = ["BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55", "VM4", "VM2", "VH4", "VH2", "VW4", "VW2", "VX4", "VX2"]


def build_port(ds):
    fixed, depth = port_sources(ds)
    names = list(fixed)
    if LIMIT: names = names[:LIMIT]
    res = R8.par8([mk8(k, fixed[k][0], fixed[k][1], fixed[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    res2 = R13.par13(depth if not LIMIT else depth[:1]); byn.update({c["name"]: r for c, r in res2})
    C = {k: (None, None, None, "UD") for k in PORDER if k in byn}; order = [k for k in PORDER if k in byn]
    slips = collect2(byn, C, order); return byn, slips, order


def stage_PORT():
    ds = ud_ctx(); nonpo = M["nonpo"]
    tee("R14|PREREG PORT (frozen before any run): sources in priority BD,HD (depth-aware g3 D20 primary, key sr / rav_hand_shr), B57,H57 (T.57 P4L3G8 chain), F4 (4F add-on: 4Fx2 T.57 RK5 sr), F4b (4Fx2 T.55 RK5 rav_hand_shr), B55,H55 (T.55 fillers), volume as-of AO50 sources VM4,VM2,VH4,VH2 (T.54), VW4,VW2 (T.52), VX4,VX2 (T.50). Stake weights BD,HD,B57,H57 = 1; F4,F4b,B55,H55 = .5; VM*,VH* = .25; VW*,VX* = .1 (multiples of the core unit, fixed before the run). Books: P1 depth primary alone; P2 = P1+T.57; P3 = P2+4F add-on; P4 = P3+fillers; P5 = P4+volume. Exposure caps joint (player,leg,game; team ceil(.6G); identical leg sets deduped) P3L2G6..P16L12G32. Independent-bets cap: budget = kappa x N_eff (N_eff = sum over games m/(1+.15(m-1)) of distinct legs of the day's candidate slips), kappa in {1,1.5,2,3}. Honest deflated ROI = ROI - 8 pts. Reference = T.55 primary B55+H55 P3L2G6 (reproduced).")
    byn, slips, order = build_port(ds); av = set(order)
    tee("R14|PORT sources built: " + ", ".join(f"{k}:{sum(1 for x in slips if x['set']==k)}" for k in order))
    C0 = [k for k in ("B55", "H55") if k in av]
    kept0 = [x for x in cap_select(slips, set(C0), (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0)
    r0 = R13.full(p0, s0, "T55 primary", "PORT", n=n0, save=False); tee("R14|PORTPRIMARY " + fl(r0, "T55 primary P3L2G6 (reproduced)", p0, s0))
    wf = lambda x: PW[x["set"]]
    books = [("P1 depth", ["BD", "HD"]), ("P2 depth+T57", ["BD", "HD", "B57", "H57"]), ("P3 +4Fadd", ["BD", "HD", "B57", "H57", "F4", "F4b"]), ("P4 +fill55", ["BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"]),
             ("P5 +volume", PORDER)]
    caps = [("P4L3G8", (4, 3, 8)), ("P6L5G12", (6, 5, 12)), ("P8L6G16", (8, 6, 16)), ("P12L10G24", (12, 10, 24)), ("P16L12G32", (16, 12, 32))]
    store = {}
    for bn, srcs in books:
        srcs = [k for k in srcs if k in av]
        for cn, cap in caps:
            if bn == "P1 depth" and cn not in ("P4L3G8",): continue
            if bn in ("P2 depth+T57", "P3 +4Fadd") and cn not in ("P4L3G8", "P6L5G12"): continue
            kept = [x for x in cap_select(slips, set(srcs), cap) if nonpo[x["di"]]]
            r, p, s, n = report(f"{bn} {cn}", kept, wf, "PORT", p0, s0)
            if r is not None: store[(bn, cn)] = (kept, p, s, n)
    # independent-bets cap on the P5 and P4 books at larger caps
    for bn, cn in (("P5 +volume", "P12L10G24"), ("P5 +volume", "P6L5G12"), ("P4 +fill55", "P8L6G16"), ("P4 +fill55", "P6L5G12")):
        if (bn, cn) not in store: continue
        kept = store[(bn, cn)][0]
        for kap in (.4, .5, .6, .75, 1.0):
            k2, ne = neff_cap(kept, wf, kap); nm = f"{bn} {cn} Neff-k{kap}"
            report(nm, k2, wf, "PORTN", p0, s0)
        tee(f"R14|PORTN N_eff per day for {bn} {cn}: mean {np.mean(list(neff_cap(kept, wf, 99)[1].values())):.1f}")
    # correlation between book components (daily pnl at their own weights, shared caps P8L6G16, components capped jointly)
    comps = [("depth BD+HD", ["BD", "HD"]), ("T57 B+H", ["B57", "H57"]), ("4F add-on", ["F4", "F4b"]), ("T55 fill", ["B55", "H55"]), ("volume AO", ["VM4", "VM2", "VH4", "VH2", "VW4", "VW2", "VX4", "VX2"])]
    ser = {}
    for cn_, srcs in comps:
        srcs = set(k for k in srcs if k in av); kept = [x for x in cap_select(slips, srcs, (8, 6, 16)) if nonpo[x["di"]]]; p, s, n = arr_w(kept, wf); ser[cn_] = (p, s, n)
        r = R13.full(p, s, cn_, "PORTC", n=n, save=False)
        if r: tee("R14|PORTC alone " + fl(r, cn_ + " (own caps P8L6G16, own weights)", p, s))
    keys = list(ser)
    tee("R14|PORTCORR daily pnl correlation (bet days of either): " + " ; ".join(f"{a}~{b} {R12.corr(ser[a][0], ser[b][0], nonpo):+.2f}" for i, a in enumerate(keys) for b in keys[i + 1:]))
    # empirical effective independent slips per day: design effect from the day-level pnl variance of the P5 book (P12L10G24)
    if ("P5 +volume", "P12L10G24") in store:
        kept, p, s, n = store[("P5 +volume", "P12L10G24")]; m = nonpo & (s > 0)
        allpr = np.array([x["pr"] for x in kept]); v = float(np.var(allpr)) if len(allpr) > 1 else float("nan")   # unit-stake per-slip variance; weights enter through sw2
        byd = collections.defaultdict(list)
        for x in kept: byd[x["di"]].append(wf(x))
        sw2 = np.mean([sum(w * w for w in L) for L in byd.values()]); sw = np.mean([sum(L) for L in byd.values()])
        V = float(np.var(p[m])); DE = V / (v * sw2) if v * sw2 > 0 else float("nan")
        eff = np.mean([(sum(L) ** 2) / sum(w * w for w in L) for L in byd.values()])
        tee(f"R14|PORTEFF P5 P12L10G24: day-pnl variance {V:.2f}u^2, independent-slip variance sum/day {v*sw2:.2f}u^2 -> design effect {DE:.2f}; weighted slips/day (sum w)^2/sum w^2 = {eff:.1f}; empirical effective independent bets/day = {eff/DE:.1f}" if DE == DE else "R14|PORTEFF n/a")
    tee("R14|PORT done")


# ------------------------------------------------------------------ TIP
TEAMNAMES = {"Atlanta Hawks": ["ATL"], "Boston Celtics": ["BOS"], "Brooklyn Nets": ["BKN", "BRK"], "Charlotte Hornets": ["CHA", "CHO"], "Chicago Bulls": ["CHI"], "Cleveland Cavaliers": ["CLE"], "Dallas Mavericks": ["DAL"],
             "Denver Nuggets": ["DEN"], "Detroit Pistons": ["DET"], "Golden State Warriors": ["GSW", "GS"], "Houston Rockets": ["HOU"], "Indiana Pacers": ["IND"], "Los Angeles Clippers": ["LAC"], "LA Clippers": ["LAC"], "L.A. Clippers": ["LAC"],
             "Los Angeles Lakers": ["LAL"], "Memphis Grizzlies": ["MEM"], "Miami Heat": ["MIA"], "Milwaukee Bucks": ["MIL"], "Minnesota Timberwolves": ["MIN"], "New Orleans Pelicans": ["NOP", "NO"], "New York Knicks": ["NYK", "NY"],
             "Oklahoma City Thunder": ["OKC"], "Orlando Magic": ["ORL"], "Philadelphia 76ers": ["PHI"], "Phoenix Suns": ["PHX", "PHO"], "Portland Trail Blazers": ["POR"], "Sacramento Kings": ["SAC"], "San Antonio Spurs": ["SAS", "SA"],
             "Toronto Raptors": ["TOR"], "Utah Jazz": ["UTA", "UTAH"], "Washington Wizards": ["WAS", "WSH"]}


def load_tips():
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn2 = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rows = conn.execute("select game_date, home_team, away_team, min(commence_time) from nba_market.board_snapshots where game_date>=date '2026-01-01' and commence_time is not null group by 1,2,3").fetchall(); conn.close()
    tip = {}; bad = collections.Counter()
    for d, h, a, ct in rows:
        for nm in (h, a):
            if nm is None: continue
            al = TEAMNAMES.get(nm)
            if not al: bad[nm] += 1; continue
            for x in al:
                if (d, x) not in tip or ct < tip[(d, x)]: tip[(d, x)] = ct
    tm = conn2.execute("select distinct team_id, split_part(matchup,' ',1) from nba_stats.player_game_log where game_date>=date '2026-01-01'").fetchall(); conn2.close()
    a2id = collections.defaultdict(set)
    for tid, ab in tm: a2id[ab].add(tid)
    for (d, ab), ct in list(tip.items()):
        for tid in a2id.get(ab, ()): tip[(d, tid)] = ct
    tee(f"R14|TIPMAP team ids {sum(len(v) for v in a2id.values())} abbreviations {len(a2id)}")
    tee(f"R14|TIPMAP games-rows {len(rows)} (date,alias) keys {len(tip)} unmapped team names {dict(bad)}")
    return tip


def slip_tips(x, tip):
    G = R6.GDAYS; d = G[x["di"]]; ts = []
    for l in x["legs"]:
        t = tip.get((d, l[4]))
        if t is None: return None
        ts.append(t)
    return min(ts), max(ts)


def stage_TIP():
    ds = ud_ctx(); nonpo = M["nonpo"]; G = R6.GDAYS
    tee("R14|PREREG TIP (frozen before any run): (a) first-tip / last-tip per slip and per day from nba_market.board_snapshots commence_time joined by (game date, team); (b) pool depth per day = # candidate legs of the first set of the B chain (2P RK5 sr, excl hi) at T .59/.57/.55 (as-of monthly); (c) depth-aware STAKE test: ROI of the fixed-T.55 primary and of the depth set by depth bucket (<10,10-19,20-29,>=30), stake multipliers 1/1/1/1 vs .5/1/1/1 vs .5/1/1.5/1.5 chosen from buckets BEFORE seeing results (pre-registered, ROI by bucket is the report); (d) same-night sequencing: slips of the primary-depth book split by the day's median slip last-tip into EARLY (settles first) and LATE; report ROI of LATE conditional on EARLY day result (lost/won), day-level correlation, and the same split with random slip labels as placebo (200 shuffles); stop-rule candidate = skip LATE slips if EARLY lost every slip.")
    tip = load_tips()
    byn, slips, order = build_port(ds); av = set(order); wf = lambda x: PW[x["set"]]
    kept = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57"}, (4, 3, 8)) if nonpo[x["di"]]]
    # (a)
    firsts = {}; lasts = {}; cov = 0; tot = 0; dayt = collections.defaultdict(list)
    for x in kept:
        tot += 1; t = slip_tips(x, tip)
        if t is None: continue
        cov += 1; x["ft"], x["lt"] = t; dayt[x["di"]].append(t)
    tee(f"R14|TIPA slips with all leg tips resolved {cov}/{tot} ({100*cov/max(tot,1):.0f}%)")
    et = lambda t: (t.astimezone(dt.timezone(dt.timedelta(hours=-5)))).hour + t.astimezone(dt.timezone(dt.timedelta(hours=-5))).minute / 60.0
    if dayt:
        spans = [(max(l for f, l in v) - min(f for f, l in v)).total_seconds() / 3600 for v in dayt.values()]
        fts = [et(min(f for f, l in v)) for v in dayt.values()]
        gaps = [(min(l for f, l in v) - min(f for f, l in v)).total_seconds() / 3600 for v in dayt.values()]
        tee(f"R14|TIPA per bet day (primary-depth + T.57 book): first-tip ET hour mean {np.mean(fts):.1f} p10 {np.percentile(fts,10):.1f} p90 {np.percentile(fts,90):.1f}; span first slip-first-tip to last slip-last-tip {np.mean(spans):.1f}h (p90 {np.percentile(spans,90):.1f}); earliest-settling slip settles {np.mean(gaps):.1f}h after first tip")
    # slip-level: hours from first tip to slip's last tip
    sl_ = [(x["lt"] - x["ft"]).total_seconds() / 3600 for x in kept if "ft" in x]
    if sl_: tee(f"R14|TIPA slip span first leg tip to last leg tip: mean {np.mean(sl_):.1f}h p90 {np.percentile(sl_,90):.1f}h; slips with all legs in one game window (<=1h) {100*np.mean([v<=1 for v in sl_]):.0f}%")
    # (b)(c) depth
    sets0 = R13.src_sets(.55, "sr")[0]; dep = {}
    for T in (.59, .57, .55):
        pl = R6.pool(ds, T, sets0["RK"], sets0.get("veto", "b2"), sets0.get("excl", "none")); dep[T] = np.array([len(pl.get(d) or []) for d in G])
    md = nonpo
    tee("R14|TIPB pool depth per regular day (B chain 2P RK5): " + " | ".join(f"T{T}: mean {dep[T][md].mean():.1f} p10 {np.percentile(dep[T][md],10):.0f} median {np.percentile(dep[T][md],50):.0f} p90 {np.percentile(dep[T][md],90):.0f} share<10 {100*np.mean(dep[T][md]<10):.0f}%" for T in dep))
    dd55 = dep[.55]
    for lab, srcs, cap in (("T55 primary (B55+H55 P3L2G6)", {"B55", "H55"}, (3, 2, 6)), ("depth primary (BD+HD P4L3G8)", {"BD", "HD"}, (4, 3, 8)), ("T57 (B57+H57 P4L3G8)", {"B57", "H57"}, (4, 3, 8))):
        kp = [x for x in cap_select(slips, srcs, cap) if nonpo[x["di"]]]; p, s, n = arr_w(kp)
        bk = [("<10", lambda v: v < 10), ("10-19", lambda v: 10 <= v < 20), ("20-29", lambda v: 20 <= v < 30), (">=30", lambda v: v >= 30)]
        parts = []
        for bn, f in bk:
            mk = np.array([bool(f(v)) for v in dd55]) & nonpo & (s > 0)
            parts.append(f"{bn}: {int(mk.sum())}d {int(n[mk].sum())}sl ROI {fx(100*float(p[mk].sum())/max(float(s[mk].sum()),1e-9))} lose {100*float(np.mean(p[mk]<0)) if mk.sum() else float('nan'):.0f}%")
        tee(f"R14|TIPC {lab}: ROI by T.55 pool depth bucket | " + " | ".join(parts))
        for nm, mult in (("A uniform", (1, 1, 1, 1)), ("B thin-half", (.5, 1, 1, 1)), ("C thin-half deep-1.5", (.5, 1, 1.5, 1.5))):
            wd = np.ones(len(G))
            for (bn, f), mv in zip(bk, mult): wd[np.array([bool(f(v)) for v in dd55])] = mv
            pw, sw = p * wd, s * wd; r = R13.full(pw, sw, f"{lab} {nm}", "TIPC", n=n, save=False)
            if r: tee(f"R14|TIPCSTAKE {lab} stake {nm}: " + fl(r, "stake rule", pw, sw) + " | " + R13.pair("vs uniform", p, s, pw, sw))
    # (d) sequencing
    ok = [x for x in kept if "ft" in x]; byd = collections.defaultdict(list)
    for x in ok: byd[x["di"]].append(x)
    E_all = []; L_all = []; rows = []
    for di, L in byd.items():
        if len(L) < 4: continue
        ts = sorted(x["lt"] for x in L); med = ts[len(ts) // 2]; E = [x for x in L if x["lt"] < med]; La = [x for x in L if x["lt"] >= med]
        if not E or not La: continue
        rows.append((di, np.mean([x["pr"] for x in E]), np.mean([x["pr"] for x in La]), all(x["pr"] < 0 for x in E), len(E), len(La), sum(x["pr"] for x in La), sum(1 for x in La)))
    tee(f"R14|TIPD days with >=4 slips and a resolvable early/late split: {len(rows)}")
    if len(rows) >= 20:
        e = np.array([r[1] for r in rows]); l = np.array([r[2] for r in rows]); lost = np.array([r[3] for r in rows])
        cr = float(np.corrcoef(e, l)[0, 1])
        rng = np.random.default_rng(14); pc = []
        for _ in range(200):
            cc = []
            for di, L in byd.items():
                if len(L) < 4: continue
                idx = rng.permutation(len(L)); h = len(L) // 2; a = [L[i]["pr"] for i in idx[:h]]; b = [L[i]["pr"] for i in idx[h:]]
                if a and b: cc.append((np.mean(a), np.mean(b)))
            aa = np.array(cc); pc.append(float(np.corrcoef(aa[:, 0], aa[:, 1])[0, 1]))
        tee(f"R14|TIPD corr(day mean pnl of EARLY half, LATE half) {cr:+.3f} | placebo random-halves mean {np.mean(pc):+.3f} sd {np.std(pc):.3f} -> z {(cr-np.mean(pc))/max(np.std(pc),1e-9):+.1f}")
        sL = np.array([r[6] for r in rows]); nL = np.array([r[7] for r in rows])
        for lab, mk in (("EARLY all lost", lost), ("EARLY not all lost", ~lost)):
            if mk.sum():
                tee(f"R14|TIPD LATE-half ROI when {lab}: {int(mk.sum())} days, {int(nL[mk].sum())} late slips, ROI {fx(100*sL[mk].sum()/max(nL[mk].sum(),1))}, mean day pnl {sL[mk].mean():+.2f}u")
        # stop-rule effect: skip LATE slips on days where EARLY lost every slip
        tot_all = sum(r[6] for r in rows); tot_stop = sum(r[6] for r in rows if not r[3]); n_all = sum(r[7] for r in rows); n_stop = sum(r[7] for r in rows if not r[3])
        tee(f"R14|TIPD stop-rule (skip LATE slips when every EARLY slip lost): late slips {n_all}->{n_stop}, late profit {tot_all:+.1f}u -> {tot_stop:+.1f}u (late ROI {fx(100*tot_all/max(n_all,1))} -> {fx(100*tot_stop/max(n_stop,1))}); a positive change means the rule would have cut LOSSES")
    tee("R14|TIP done")


# ------------------------------------------------------------------ APP
def pr_scale(price, sc):
    def f(k, rr):
        g = R8.rec_pr(price, rr) + 1.0
        if g > 0: g *= sc
        return g - 1.0
    return f


def pr_sl(sc):
    def f(k, rr):
        x = R9.sl_net(rr[3], rr[2], rr[4], rr[5], rr[6], True); na = sum(1 for v in rr[5] if not v)
        if na >= 2: x = (x + 1.0) * sc - 1.0
        return x
    return f


def pr_fl(sc):
    def f(k, rr):
        g = R8.rec_pr("PP", rr) + 1.0; na = sum(1 for v in rr[5] if not v)
        if g > 0 and na >= 2:
            for w, v, m in zip(rr[4], rr[5], rr[6]):
                if w > .5 and not v: g *= m * 1.7857 / 1.808
            g *= sc
        return g - 1.0
    return f


def stage_APP():
    rawu, rawp = R12.prep(True, False)
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rs, _ = R8.load_raw8(conn, "sleeper", ["regular"]); rfl, _ = R8.load_raw8(conn, "fliff", ["regular"]); conn.close()
    R8.build_ds8("sl_nat", rs, "r5hre", True, "none"); R8.build_ds8("fl_nat", rfl, "r5hre", True, "none"); R12.finish_prep(); nonpo = M["nonpo"]
    tee("R14|PREREG APP (frozen before any run): per-app books with the same exposure caps and weights, shadow stake 0 (units shown at 1u core only to size the evidence). PP book: PP4F59 (4Fx3 T.59 RK5, w1), PP4F57 (4Fx3 T.57, w.5), PP5F57 (5Fx3 T.57, w.5), PP5F59 (5Fx3 T.59, w.5), caps P3L2G6 / P4L3G8 / P6L5G12, PP price tables. Betr = the SAME slips priced with the measured Betr tables (no Betr own graded history). Sleeper native book (own graded legs since 2026-10-20): SL3Px1 T.57, SL2Px1 T.57, SL4Fx1 T.57 (w1,.5,.5); Fliff native book: FL3Px1 T.57, FL3Px2 T.55, FL4Px1 T.57 (w1,.5,.5); payout scale on the win payout .7,.8,.9,1.0,1.1,1.2,1.3, break-even scale = scale where raw ROI crosses 0 (and +8 for deflated). Sleeper/Fliff tables unconfirmed; Betr measured (partial).")
    CPP = collections.OrderedDict([("PP4F59", ("pp_excl", [S_(4, "F", 3, .59, 5, "hre", "b2", "none")], "chain", "PP")), ("PP4F57", ("pp_excl", [S_(4, "F", 3, .57, 5, "hre", "b2", "none")], "chain", "PP")),
                                   ("PP5F57", ("pp_excl", [S_(5, "F", 3, .57, 5, "hre", "b2", "none")], "chain", "PP")), ("PP5F59", ("pp_excl", [S_(5, "F", 3, .59, 5, "hre", "b2", "none")], "chain", "PP"))])
    CSL = collections.OrderedDict([("SL3P57", ("sl_nat", [S_(3, "P", 1, .57, 5, "hre", "b2", "none")], "chain", "SL")), ("SL2P57", ("sl_nat", [S_(2, "P", 1, .57, 5, "hre", "b2", "none")], "chain", "SL")), ("SL4F57", ("sl_nat", [S_(4, "F", 1, .57, 5, "hre", "b2", "none")], "chain", "SL"))])
    CFL = collections.OrderedDict([("FL3P57", ("fl_nat", [S_(3, "P", 1, .57, 5, "hre", "b2", "none")], "chain", "FL")), ("FL3P55b", ("fl_nat", [S_(3, "P", 2, .55, 5, "hre", "b2", "none")], "chain", "FL")), ("FL4P57", ("fl_nat", [S_(4, "P", 1, .57, 5, "hre", "b2", "none")], "chain", "FL"))])
    ALL = collections.OrderedDict(list(CPP.items()) + list(CSL.items()) + list(CFL.items())); names = list(ALL)
    if LIMIT: names = names[:LIMIT]
    res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    W = {"PP4F59": 1, "PP4F57": .5, "PP5F57": .5, "PP5F59": .5, "SL3P57": 1, "SL2P57": .5, "SL4F57": .5, "FL3P57": 1, "FL3P55b": .5, "FL4P57": .5}
    wf = lambda x: W[x["set"]]
    caps = [("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8)), ("P6L5G12", (6, 5, 12))]
    books = [("PP", list(CPP), lambda sc: pr_scale("PP", sc)), ("BETR", list(CPP), lambda sc: pr_scale("BETR", sc)), ("SL", list(CSL), pr_sl), ("FL", list(CFL), pr_fl)]
    for app, srcs, mkpr in books:
        srcs = [k for k in srcs if k in byn]
        if not srcs: tee(f"R14|APP {app}: no sources built"); continue
        for cn, cap in caps:
            if app in ("SL", "FL") and cn == "P6L5G12": continue
            sl9 = collect2(byn, {k: ALL[k] for k in srcs}, srcs, mkpr(1.0 if app in ("PP", "BETR") else .9))
            kept = [x for x in cap_select(sl9, set(srcs), cap) if nonpo[x["di"]]]
            r, p, s, n = report(f"{app} book {cn}" + (" x0.9" if app in ("SL", "FL") else ""), kept, wf, "APP")
            if r is None: continue
            # payout scale sweep
            row = []
            for sc in (.7, .8, .9, 1.0, 1.1, 1.2, 1.3):
                slx = collect2(byn, {k: ALL[k] for k in srcs}, srcs, mkpr(sc)); kx = [x for x in cap_select(slx, set(srcs), cap) if nonpo[x["di"]]]; px, sx, nx = arr_w(kx, wf)
                rx = R13.full(px, sx, "sc", "APPS", n=nx, save=False)
                row.append((sc, rx["roi"] if rx else float("nan"), rx["h1"] if rx else float("nan"), rx["h2"] if rx else float("nan")))
            tee(f"R14|APPSCALE {app} book {cn}: payout scale -> ROI (25/26, 26/27): " + " | ".join(f"x{a:.1f} {fx(b)} ({fx(c)},{fx(d)})" for a, b, c, d in row))
            be = None
            for (a1, b1, _, _), (a2, b2, _, _) in zip(row, row[1:]):
                if b1 == b1 and b2 == b2 and b1 < 0 <= b2: be = a1 + (a2 - a1) * (0 - b1) / (b2 - b1)
            be8 = None
            for (a1, b1, _, _), (a2, b2, _, _) in zip(row, row[1:]):
                if b1 == b1 and b2 == b2 and b1 < 8 <= b2: be8 = a1 + (a2 - a1) * (8 - b1) / (b2 - b1)
            tee(f"R14|APPBE {app} book {cn}: break-even payout scale (raw ROI 0) {('%.2f' % be) if be else ('already >0 at x0.7' if row[0][1] > 0 else 'not reached by x1.3')}; deflated break-even (raw ROI +8) {('%.2f' % be8) if be8 else ('already >= +8 at x0.7' if row[0][1] >= 8 else 'not reached by x1.3')}")
    tee("R14|APP done")


# ------------------------------------------------------------------ SEQ (feasible same-night sequencing)
def stage_SEQ():
    ds = ud_ctx(); nonpo = M["nonpo"]; tip = load_tips()
    SETTLE = dt.timedelta(hours=2.5); LEAD = dt.timedelta(minutes=5)
    tee("R14|PREREG SEQ (frozen before any run): feasible same-night sequencing. A slip j can be HELD and decided after earlier slips settle only if all slips used to decide have settled (last leg tip + 2.5h) before j's first leg tip minus 5 min. Rule(k): skip slip j if at least k slips of the day have settled before that moment and ALL of them lost (k=1,2,3); also rule N: skip j if >=2 settled and their net profit < 0. Book = depth primary + T.57 (BD,HD,B57,H57) P4L3G8, 1u/slip. Effect = profit of the skipped slips with sign flipped (positive = rule saves money). Placebo = 400 shuffles of slip outcomes (pr) within each day keeping every slip's tip times, rule re-applied; z = (real - placebo mean)/sd. In-sample, one season-and-a-half, day-block dependence ignored in the placebo (it keeps day structure).")
    byn, slips, order = build_port(ds)
    kept = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57"}, (4, 3, 8)) if nonpo[x["di"]]]
    byd = collections.defaultdict(list)
    for x in kept:
        t = slip_tips(x, tip)
        if t is None: continue
        x["ft"], x["lt"] = t; byd[x["di"]].append(x)
    tee(f"R14|SEQ slips with tips {sum(len(v) for v in byd.values())}/{len(kept)} on {len(byd)} days")
    def apply(rule, prs=None):
        saved = 0.0; skipped = 0; held = 0; trig_days = set(); tot = 0
        for di, L in byd.items():
            pr = [x["pr"] for x in L] if prs is None else prs[di]
            for j, x in enumerate(L):
                tot += 1; settled = [i for i, y in enumerate(L) if y["lt"] + SETTLE <= x["ft"] - LEAD]
                if not settled: continue
                held += 1
                res = [pr[i] for i in settled]
                if rule[0] == "k": hit = len(res) >= rule[1] and all(v < 0 for v in res)
                else: hit = len(res) >= 2 and sum(res) < 0
                if hit: saved -= pr[j]; skipped += 1; trig_days.add(di)
        return saved, skipped, held, len(trig_days), tot
    rng = np.random.default_rng(14)
    for rule in (("k", 1), ("k", 2), ("k", 3), ("N",)):
        real, sk, held, td, tot = apply(rule); pl = []
        for _ in range(400):
            prs = {di: list(rng.permutation([x["pr"] for x in L])) for di, L in byd.items()}; pl.append(apply(rule, prs)[0])
        pl = np.array(pl)
        tee(f"R14|SEQRULE {rule}: slips {tot}, holdable (some slip settled before its first tip) {held} ({100*held/max(tot,1):.0f}%), skipped {sk} on {td} days | profit saved by skipping {real:+.1f}u (per skipped slip {real/max(sk,1):+.2f}u) | placebo mean {pl.mean():+.1f}u sd {pl.std():.1f}u -> z {(real-pl.mean())/max(pl.std(),1e-9):+.1f}, P(placebo>=real) {np.mean(pl>=real):.3f}")
    tee("R14|SEQ done")


STAGES = {"ASOF": stage_ASOF, "PORT": stage_PORT, "TIP": stage_TIP, "APP": stage_APP, "SEQ": stage_SEQ}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R14|START stage {STG} run {RUN} procs {R8.PROCS} limit {LIMIT}")
    STAGES[STG](); tee(f"R14|DONE stage {STG} in {time.time()-t0:.0f}s")
