#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 13b (continuation of r13 after the killed agent), 2026-12-22/23.
Imports research_structure_r13 (-> r12 -> r11 ... r6): same evaluator, qualification, caps, voids, deflation (8 pts), paired 7-day block CIs.
Stages (env STG13):
  LAD     task 2 : tiered ladder 6..30 slips/day: core high-T (B59,H59,G59,B57,H57) + T.55 fillers + R11 wide sources, flat vs tier stake weights, caps P3L2G6..P16L12G32; honest deflated ROI, DD p95, drought (calendar and in-season)
  DEPTH2  task 3 : finer / flatter depth-aware threshold grid (Dmin 6..30, 3-level and 5-level T grid) + adaptive core with T.55 fillers
  APP     task 5 : per-app structure tables: PP native, Betr (PP legs, measured Betr tables), Sleeper / Fliff natives (own graded legs since 2026-10-20, payout scale .8/.9/1.0)
  RECALC  recompute metrics (in-season drought, season slip counts, run, lose) of stored r13a series from nba_research.x_structure_r13_series
Env: STG13 RUN13 PROCS LIMIT
Writes only nba_research.x_structure_r13_lines / x_structure_r13_cells / x_structure_r13_series (run ids differ from r13a)."""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r13 as R13
R12, R11, R10 = R13.R12, R13.R11, R13.R10
R9, R8, R7, R6 = R13.R9, R13.R8, R13.R7, R13.R6
S_, mk8, pnl = R8.S_, R8.mk8, R8.pnl
M = R10.M
tee = R13.tee; fx = R13.fx; full = R13.full; line = R13.line; pair = R13.pair; seg = R13.seg; arr_w = R13.arr_w; cap_select = R13.cap_select
STG = os.environ.get("STG13", "LAD"); LIMIT = int(os.environ.get("LIMIT", "0"))
CAPS_L = [("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8)), ("P5L4G10", (5, 4, 10)), ("P6L5G12", (6, 5, 12)), ("P8L6G16", (8, 6, 16)), ("P10L8G20", (10, 8, 20)), ("P12L10G24", (12, 10, 24)), ("P16L12G32", (16, 12, 32))]


def drought_is(p, s, mask, gapcap=7):
    """longest stretch below the equity high-water in IN-SEASON days: calendar days between consecutive bet days are capped at gapcap (removes the Apr-Oct off-season)"""
    G = R6.GDAYS; idx = np.where(mask & (s > 0))[0]
    if len(idx) == 0: return 0
    cs = np.cumsum(p[idx]); hw = np.maximum.accumulate(np.maximum(cs, 0)); t = 0; tlast = 0; mx = 0; prev = G[idx[0]]
    for c_, h_, i in zip(cs, hw, idx):
        t += min((G[i] - prev).days, gapcap); prev = G[i]
        if c_ >= h_ - 1e-12: tlast = t
        else: mx = max(mx, t - tlast)
    return int(mx)


def fline(r, label, p, s):
    return R13.line(r, label) + f" | drought in-season {drought_is(p, s, M['nonpo'])}d"


def ddl(label, p, s): return R13.ddline(label, p, s)


# ------------------------------------------------------------------ LAD
WCORE = {"B59": 1, "H59": 1, "G59": 1, "B57": 1, "H57": 1}
WFILL = {"B55": .5, "H55": .5}
WWIDE1 = {k: .25 for k in ("U4sr", "U2sr", "U4h", "U2h", "X4F2", "FAMth", "FAMdf")}
WWIDE2 = {k: .1 for k in ("U4L", "U2L", "UW4", "UW2", "UWW4", "UWW2", "UX4", "UX2", "UX3")}
TIERW = {**WCORE, **WFILL, **WWIDE1, **WWIDE2}
TIER_ORDER = ["B59", "H59", "G59", "B57", "H57", "B55", "H55", "U4sr", "U2sr", "U4h", "U2h", "X4F2", "FAMth", "FAMdf", "U4L", "U2L", "UW4", "UW2", "UWW4", "UWW2", "UX4", "UX2", "UX3"]
BASE_ORDER = ["B55", "H55", "U4sr", "U2sr", "U4h", "U2h", "X4F2", "U4L", "U2L", "FAMth", "FAMdf", "UW4", "UW2", "UWW4", "UWW2", "UX4", "UX2", "UX3"]   # = R11 ladder order (UDBR=B55, UDHR=H55)
TARGETS = (6, 8, 10, 12, 15, 20, 25, 30)


def lad_sources(ds):
    Cw, _ = R11.sources(); Uex = R9.reg_excl(None, "Under", ["regular", "lower_payout"]); C = collections.OrderedDict()
    for T in (.59, .57, .55):
        t = int(round(T * 100)); C[f"B{t}"] = (ds, R13.src_sets(T, "sr"), "chain", "UD"); C[f"H{t}"] = (ds, R13.src_sets(T, "rav_hand_shr"), "chain", "UD")
    C["G59"] = (ds, [S_(2, "P", 3, .59, 5, "sr", "none", "hi")], "chain", "UD")
    for k in Cw:
        if k not in ("UDBR", "UDHR"): C[k] = Cw[k]
    C["UX4"] = (ds, [S_(4, "F", 10, .48, 8, "sr", "none", Uex)], "chain", "UD")
    C["UX2"] = (ds, [S_(2, "P", 20, .48, 8, "sr", "none", Uex)], "chain", "UD")
    C["UX3"] = (ds, [S_(3, "F", 8, .48, 8, "sr", "none", Uex)], "chain", "UD")
    return C


def stage_LAD():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); nonpo = M["nonpo"]; ds = "ud_rank"
    tee("R13b|PREREG LAD (frozen before any run): UD only. Priority order TIER = " + ",".join(TIER_ORDER) + " ; BASE (R11 ladder, flat, T.55) = " + ",".join(BASE_ORDER) + ". Stake weights (multiples of the core unit): core B59,H59,G59,B57,H57 = 1; T.55 fillers B55,H55 = .5; wide U4sr,U2sr,U4h,U2h,X4F2,FAMth,FAMdf = .25; wider U4L,U2L,UW*,UWW*,UX* = .1; scheme FLAT = all 1. Caps P3L2G6..P16L12G32 (cap_select: player/leg/game, team ceil(.6 G), identical leg sets deduped, higher priority never displaced). Target pick (per scheme) = first (k sources ascending from the first 5 of the order, caps ascending) with unweighted slips/day >= .95 x target, targets 6,8,10,12,15,20,25,30. Honest deflated ROI = weighted ROI - 8 pts; paired 7-day block CI vs (a) T.55 primary B55+H55 P3L2G6 flat and (b) the R11-style BASE ladder at the same target. UX* (T.48 RK8 Under-only) added to reach 30/day; Under-only is a hindsight choice (R11). In-season drought = calendar days between bet days capped at 7 (off-season removed).")
    C = lad_sources(ds); names = list(C)
    if LIMIT: names = names[:LIMIT] + [k for k in ("B55", "H55") if k not in names[:LIMIT]]
    res = R8.par8([mk8(k, C[k][0], C[k][1], C[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    order = TIER_ORDER
    slips = R11.collect(byn, {k: C[k] for k in order if k in byn}, order)
    avail = [k for k in order if k in byn]
    tee("R13b|LAD sources built: " + ", ".join(f"{k}:{sum(1 for x in slips if x['set']==k)}" for k in avail))
    # note: R11.collect priority = index in `order`; BASE order priority differs, so re-index for the baseline via a second collect
    slips_b = R11.collect(byn, {k: C[k] for k in BASE_ORDER if k in byn}, BASE_ORDER)
    kp, wm0 = None, None
    kept0 = [x for x in cap_select(slips_b, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0)
    r0 = full(p0, s0, "T55 primary P3L2G6", "LAD", n=n0); tee("R13b|LADPRIMARY " + fline(r0, "T55 primary B55+H55 P3L2G6 (reproduced)", p0, s0))
    def grid_for(sl, ordr, wmap, k0):
        g = {}
        for k in range(k0, len(ordr) + 1):
            srcs = set(ordr[:k])
            if not srcs <= set(avail): continue
            for cn, cap in CAPS_L:
                kept = [x for x in cap_select(sl, srcs, cap) if nonpo[x["di"]]]; p, s, n = arr_w(kept, (lambda x: wmap[x["set"]]) if wmap else None)
                if s.sum() < 30: continue
                m = nonpo & (n > 0); spd = float(n[m].sum()) / max(1, int(m.sum())); S1 = float(s[M["H1"]].sum()); S2 = float(s[M["H2"]].sum())
                g[(k, cn)] = dict(spd=spd, roi=100 * float(p[nonpo].sum()) / max(float(s[nonpo].sum()), 1e-9), h1=100 * float(p[M["H1"]].sum()) / S1 if S1 else float("nan"), h2=100 * float(p[M["H2"]].sum()) / S2 if S2 else float("nan"), kept=kept)
        return g
    schemes = [("TIER", slips, TIER_ORDER, TIERW, 5), ("FLAT", slips, TIER_ORDER, None, 5), ("BASE", slips_b, BASE_ORDER, None, 2)]
    sel = {}
    for sn, sl, ordr, wmap, k0 in schemes:
        g = grid_for(sl, ordr, wmap, k0)
        for (k, cn), q in sorted(g.items(), key=lambda t: (t[0][0], [c[0] for c in CAPS_L].index(t[0][1]))):
            tee(f"R13b|LADGRID {sn} k={k} (+{ordr[k-1]}) {cn}: spd {q['spd']:.2f} ROI {fx(q['roi'])} 25/26 {fx(q['h1'])} 26/27 {fx(q['h2'])}{'  <-- non-positive season' if (q['h1'] != q['h1'] or q['h2'] != q['h2'] or q['h1'] <= 0 or q['h2'] <= 0) else ''}")
        for T in TARGETS:
            hit = None
            for k in range(k0, len(ordr) + 1):
                for cn, _ in CAPS_L:
                    if (k, cn) in g and g[(k, cn)]["spd"] >= .95 * T: hit = (k, cn); break
                if hit: break
            if not hit:
                mx = max((v["spd"] for v in g.values()), default=0)
                tee(f"R13b|LADTARGET {sn} {T}/day: NOT REACHABLE with the pre-registered sources and caps up to P16L12G32 (max spd {mx:.2f})"); continue
            sel[(sn, T)] = (hit, g[hit]["kept"], wmap)
    pbase = {}
    for (sn, T), (hit, kept, wmap) in sorted(sel.items(), key=lambda t: (t[0][1], t[0][0])):
        p, s, n = arr_w(kept, (lambda x: wmap[x["set"]]) if wmap else None); nm = f"{sn}{T}"; r = full(p, s, nm, "LAD", n=n, save=False)
        ordr = TIER_ORDER if sn != "BASE" else BASE_ORDER
        tee(f"R13b|LADSEL {sn} target {T}/day -> k={hit[0]} (+{ordr[hit[0]-1]}) caps {hit[1]}: " + fline(r, nm, p, s) + " | " + pair("vs T55 primary", p0, s0, p, s) + f" | both seasons {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} pre-12-09 {fx(r['pre'])}")
        dd = ddl(nm, p, s); R13.save_cell("LAD", nm, r, json.dumps(dict(k=hit[0], cap=hit[1], dd=dd, drought_is=drought_is(p, s, nonpo))))
        R13.save_series(f"LAD_{nm}", p, s)
        if sn == "BASE": pbase[T] = (p, s)
    for (sn, T), (hit, kept, wmap) in sorted(sel.items(), key=lambda t: (t[0][1], t[0][0])):
        if sn == "BASE" or T not in pbase: continue
        p, s, n = arr_w(kept, (lambda x: wmap[x["set"]]) if wmap else None)
        tee(f"R13b|LADPAIR {sn}{T} vs BASE{T} (R11-style flat T.55 ladder at the same target): " + pair("paired", pbase[T][0], pbase[T][1], p, s))
    tee("R13b|LAD done")


# ------------------------------------------------------------------ DEPTH2
def stage_DEPTH2():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); nonpo = M["nonpo"]; G = R6.GDAYS; ds = "ud_rank"
    tee("R13b|PREREG DEPTH2 (frozen before any run): adaptive depth rule = highest T in the grid whose own as-of pool (same RK, excl hi) has >= Dmin candidates that day, else T.55. Grids: g5 = {.59,.58,.57,.56,.55}, g3 = {.59,.57,.55}. Dmin g5 in {14,16,18,20,24,30}, g3 in {6,8,10,12,14,16,20}. Sources B (sr) and H (rav_hand_shr), caps P3L2G6/P4L3G8. Baselines fixed .55/.57/.59. Tiered adaptive = core adapt(g5,D14) + filler fixed T.55 at weight .5 (fill modes always/empty). Read: smooth monotone-ish dependence on Dmin = usable; isolated best Dmin = noise. Dmin in the earlier r13a run was 6..14 (edge optimum 14).")
    g5 = [.59, .58, .57, .56, .55]; g3 = [.59, .57, .55]; cfgs = []
    for src, key in (("B", "sr"), ("H", "rav_hand_shr")):
        for T in (.55, .57, .59): cfgs.append(dict(name=f"{src}|fix{T:.2f}", ds=ds, sets=R13.src_sets(T, key), rule=("fix", T)))
        for D in (14, 16, 18, 20, 24, 30): cfgs.append(dict(name=f"{src}|g5D{D}", ds=ds, sets=R13.src_sets(.55, key), rule=("adapt", D, g5)))
        for D in (6, 8, 10, 12, 14, 16, 20): cfgs.append(dict(name=f"{src}|g3D{D}", ds=ds, sets=R13.src_sets(.55, key), rule=("adapt", D, g3)))
    if LIMIT: cfgs = cfgs[:LIMIT]
    res = R13.par13(cfgs); byn = {c["name"]: r for c, r in res}; order = [c["name"] for c in cfgs]; slips = R13.collect_by(byn, [n for n in order if n in byn], order)
    rules = ["fix0.55", "fix0.57", "fix0.59"] + [f"g5D{D}" for D in (14, 16, 18, 20, 24, 30)] + [f"g3D{D}" for D in (6, 8, 10, 12, 14, 16, 20)]
    for capn, cap in R13.CAPS:
        base = {}
        for rl in rules:
            nmb, nmh = f"B|{rl}", f"H|{rl}"
            if nmb not in byn or nmh not in byn: continue
            kept = [x for x in cap_select(slips, {nmb, nmh}, cap) if nonpo[x["di"]]]; p, s, n = arr_w(kept); r = full(p, s, f"{rl} {capn}", "DEPTH2", n=n); base[rl] = (p, s)
            if r is None: continue
            pl = "" if rl == "fix0.55" or "fix0.55" not in base else " | " + pair("vs fixed T.55", base["fix0.55"][0], base["fix0.55"][1], p, s)
            ut = collections.Counter()
            for (nm_, rr_) in ((nmb, byn[nmb]), (nmh, byn[nmh])):
                for (si, T), c in rr_["used"].items(): ut[T] += c
            tot = sum(ut.values()) or 1
            tee("R13b|DEPTH2 " + fline(r, f"{rl} {capn}", p, s) + pl + " | T usage " + " ".join(f"{T:.2f}:{100*c/tot:.0f}%" for T, c in sorted(ut.items(), reverse=True)) + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} pre-12-09 {fx(r['pre'])}")
            if rl.startswith("g5D14") or rl.startswith("g3D10") or rl.startswith("fix"): R11.dd_table(f"{rl} {capn}", p, s)
            R13.save_series(f"DEPTH2_{rl}_{capn}", p, s)
        # tiered adaptive: core adapt g5 D14 + filler fixed .55
        for corer in ("g5D14", "g5D18", "g3D10"):
            cs = {f"B|{corer}", f"H|{corer}"}; fs = {"B|fix0.55", "H|fix0.55"}
            if not (cs | fs) <= set(byn): continue
            for w in (.5, 1.0):
                for mode in ("always", "empty"):
                    kept, wm = R13.tier_kept(slips, [(cs, 1.0), (fs, w)], cap, nonpo, mode); p, s, n = arr_w(kept, lambda x: wm[x["set"]]); nm = f"{corer}+F55 w{w} {mode} {capn}"; r = full(p, s, nm, "DEPTH2T", n=n)
                    if r is None: continue
                    pl2 = (" | " + pair("vs fixed T.55", base["fix0.55"][0], base["fix0.55"][1], p, s)) if "fix0.55" in base else ""
                    tee("R13b|DEPTH2T " + fline(r, nm, p, s) + pl2 + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} pre-12-09 {fx(r['pre'])}")
                    if w == .5 and mode == "always": R11.dd_table(nm, p, s)
                    R13.save_series("DEPTH2T_" + nm.replace(" ", "_").replace("+", "p"), p, s)
    tee("R13b|DEPTH2 done")


# ------------------------------------------------------------------ APP
PP_SHAPES = [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (2, "F"), (3, "F"), (4, "F"), (5, "F"), (6, "F"), (7, "F")]
PP_ONLY = {(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")}
BETR_OK = set(PP_SHAPES)
SLFL = [(2, "P"), (3, "P"), (4, "P"), (3, "F"), (4, "F"), (5, "F")]


def app_row(app, nm, p, s, sc=None, minn=60):
    nonpo = M["nonpo"]; n = int((s * nonpo).sum())
    if n < minn: return None
    r = full(p, s, nm, "APP", n=None)
    if r is None: return None
    r["dis"] = drought_is(p, s, nonpo); return r


def stage_APP():
    rawu, rawp = R12.prep(True, False)
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rs, _ = R8.load_raw8(conn, "sleeper", ["regular"]); rfl, _ = R8.load_raw8(conn, "fliff", ["regular"]); conn.close()
    R8.build_ds8("sl_nat", rs, "r5hre", True, "none"); R8.build_ds8("fl_nat", rfl, "r5hre", True, "none"); R12.finish_prep(); nonpo = M["nonpo"]; G = R6.GDAYS
    tee("R13b|PREREG APP (frozen before any run): per-app structure tables. PP native: PP legs (regular, standard-only builder scope not enforceable historically -> regular line_type), key hre, veto b2, RK5, independent sets, shapes 2P..6P and 3F..6F, n in {1,3}, T in {.55,.57,.59}, PP price tables (Power 3/6/10/20/37.5, Flex 3F 2.25/1.25, 4F 6/1.5, 5F 10/2/.4, 6F 25/2/.4). Betr = the SAME PP-leg sets priced with the measured Betr Perfect/Dynamic tables (all-LESS discount, 2..7 picks) - no Betr own-board graded history exists (pnl uses R7.pay_betr). Sleeper / Fliff natives: each app's own graded legs since 2026-10-20 (26/27 only, 25/26 untestable), shapes 2P,3P,4P,3F,4F,5F, n in {1,2}, T in {.53,.55,.57}, RK5; Sleeper = support-page table x own multiplier ratios (LOW confidence), Fliff = PP proxy table x own mult; payout scale x.8/.9/1.0 on the win payout. Cell report needs >=60 slips (PP/Betr) or >=20 (Sleeper/Fliff). Selection (pre-registered): per app, best cell by deflated ROI among cells positive in 25/26 AND 26/27 (PP/Betr) / positive in 26/27 at scale .9 (Sleeper/Fliff), with a T-neighbour also positive; report hold-out 12-10..21 for the pick.")
    cfgs = []
    for size, kind in PP_SHAPES:
        for n in (1, 3):
            for T in (.55, .57, .59): cfgs.append(mk8(f"PP|{size}{kind}x{n}|T{T}", "pp_excl", [S_(size, kind, n, T, 5, "hre", "b2", "none")], "indep"))
    for app, ds in (("SL", "sl_nat"), ("FL", "fl_nat")):
        for size, kind in SLFL:
            for n in (1, 2):
                for T in (.53, .55, .57): cfgs.append(mk8(f"{app}|{size}{kind}x{n}|T{T}", ds, [S_(size, kind, n, T, 5, "hre", "b2", "none")], "indep"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = R8.par8(cfgs); byn = {c["name"]: r for c, r in res}; rows = collections.OrderedDict()
    for nm, r in byn.items():
        app, st, T = nm.split("|"); shp = (int(st[0]), st[1]); n = int(st.split("x")[1])
        if app == "PP":
            for price, label, shapes in (("PP", "PP", PP_ONLY), ("BETR", "BETR", BETR_OK)):
                if shp not in shapes: continue
                P, S = pnl(r["recs"], 1, price); p, s = P.sum(0), S.sum(0); x = app_row(label, f"{label} {st} {T}", p, s)
                if x: rows[(label, st, T, 1.0)] = (x, p, s)
        else:
            for sc in (.8, .9, 1.0):
                P, S = (R12.sl_pnl if app == "SL" else R12.fl_pnl)(r["recs"], 1, sc); p, s = P.sum(0), S.sum(0); x = app_row(app, f"{app} {st} {T} x{sc}", p, s, minn=20)
                if x: rows[(app, st, T, sc)] = (x, p, s)
    ok2 = lambda x: x["h1"] == x["h1"] and x["h1"] > 0 and x["h2"] == x["h2"] and x["h2"] > 0
    for app in ("PP", "BETR", "SL", "FL"):
        L = [(k, v) for k, v in rows.items() if k[0] == app]
        if not L: tee(f"R13b|APP {app}: no cell"); continue
        tee(f"R13b|APPTAB {app}: structure rows (all cells with enough slips): shape x n x T [scale]: spd slips ROI defl 25/26 26/27 HO(n) lose run dd(1u) drought-cal/in-season")
        for (a, st, T, sc), (x, p, s) in sorted(L, key=lambda t: (t[0][1], t[0][2], t[0][3])):
            if app in ("SL", "FL") and sc != .9: continue
            tee(f"R13b|APPROW {app} {st} {T}" + (f" x{sc}" if app in ("SL", "FL") else "") + f": spd {x['spd']:.2f} slips {x['nsl']} ROI {fx(x['roi'])} (defl {fx(x['defl'])}) 25/26 {fx(x['h1'])} 26/27 {fx(x['h2'])} HO {fx(x['ho'])} (n {x['ho_n']}) lose {x['lose']:.0f}% run {x['run']} dd {x['dd']:.1f}u drought {x['drought']}d/{x['dis']}d" + (" | BOTH-POS" if ok2(x) else ""))
        shapes_ = sorted(set(k[1] for k, _ in L), key=lambda z: (z[1], int(z[0])))
        tee(f"R13b|APPSUM {app}: per shape mean over cells (T x n" + (" , scale .9" if app in ("SL", "FL") else "") + ")")
        for st in shapes_:
            Ls = [v[0] for k, v in L if k[1] == st and (app not in ("SL", "FL") or k[3] == .9)]
            if not Ls: continue
            both = [x for x in Ls if ok2(x)]
            tee(f"R13b|APPSUM {app} {st}: cells {len(Ls)} mean ROI {np.mean([x['roi'] for x in Ls]):+.1f} (25/26 {np.nanmean([x['h1'] for x in Ls]):+.1f} 26/27 {np.nanmean([x['h2'] for x in Ls]):+.1f}) both-seasons-positive {len(both)}/{len(Ls)} mean spd {np.mean([x['spd'] for x in Ls]):.2f} mean lose {np.mean([x['lose'] for x in Ls]):.0f}% max run {max(x['run'] for x in Ls)}")
        # selection
        cand = []
        for (a, st, T, sc), (x, p, s) in L:
            if app in ("SL", "FL"):
                if sc != .9 or not (x["h2"] == x["h2"] and x["h2"] > 0): continue
            else:
                if not ok2(x): continue
                Tf = float(T[1:]); nb = [1 for (a2, st2, T2, sc2), (x2, _p2, _s2) in L if st2 == st and abs(abs(float(T2[1:]) - Tf) - .02) < 1e-9 and ok2(x2)]
                if not nb: continue
            cand.append(((a, st, T, sc), x, p, s))
        cand.sort(key=lambda t: -t[1]["defl"])
        for k, x, p, s in cand[:5]:
            tee(f"R13b|APPPICK {app} {k[1]} {k[2]}" + (f" x{k[3]}" if app in ("SL", "FL") else "") + ": " + R13.line(x, "pick") + f" | in-season drought {x['dis']}d | HO {fx(x['ho'])} (n {x['ho_n']})")
            if k == cand[0][0]: R11.dd_table(f"{app} {k[1]} {k[2]}", p, s)
        if not cand: tee(f"R13b|APPPICK {app}: no cell passes the selection rule")
    tee("R13b|APP done")


# ------------------------------------------------------------------ RECALC
def runlen(p, s, mask):
    idx = np.where(mask & (s > 0))[0]; best = cur = 0
    for i in idx:
        if p[i] < 0: cur += 1; best = max(best, cur)
        else: cur = 0
    return best


def stage_RECALC():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    src_run = os.environ.get("SRCRUN", "r13a")
    rows = c.execute("select name, d, profit, staked from nba_research.x_structure_r13_series where run=%s order by name, d", (src_run,)).fetchall(); c.close()
    byn = collections.OrderedDict()
    for nm, d, pr, st in rows: byn.setdefault(nm, []).append((d, pr, st))
    tee(f"R13b|RECALC {len(byn)} series from run {src_run}")
    for nm, L in byn.items():
        days = [x[0] for x in L]; p = np.array([x[1] for x in L]); s = np.array([x[2] for x in L]); n = len(L)
        pos = p > 0
        t = 0; tlast = 0; mx = 0; prev = days[0]; cs = np.cumsum(p); hw = np.maximum.accumulate(np.maximum(cs, 0))
        for i in range(n):
            t += min((days[i] - prev).days, 7); prev = days[i]
            if cs[i] >= hw[i] - 1e-12: tlast = t
            else: mx = max(mx, t - tlast)
        h1 = np.array([d <= dt.date(2026, 7, 1) for d in days]); h2 = ~h1
        ho = np.array([d >= dt.date(2026, 12, 10) for d in days])
        lose = 100 * float((p < 0).mean()); run = 0; cur = 0
        for v in p:
            if v < 0: cur += 1; run = max(run, cur)
            else: cur = 0
        peak = np.maximum.accumulate(np.concatenate([[0], cs]))[1:]; dd = float((peak - cs).max())
        tee(f"R13b|RECALC {nm}: bet-days {n} (25/26 {int(h1.sum())} 26/27 {int(h2.sum())} HO {int(ho.sum())}) staked units {s.sum():.0f} (25/26 {s[h1].sum():.0f} 26/27 {s[h2].sum():.0f} HO {s[ho].sum():.0f}) ROI {100*p.sum()/max(s.sum(),1e-9):+.1f} 25/26 {100*p[h1].sum()/max(s[h1].sum(),1e-9):+.1f} 26/27 {100*p[h2].sum()/max(s[h2].sum(),1e-9):+.1f} | lose-days {lose:.0f}% run {run} | in-season drought {mx}d | dd {dd:.1f}u | profit {p.sum():+.1f}u")


STAGES = {"LAD": stage_LAD, "DEPTH2": stage_DEPTH2, "APP": stage_APP, "RECALC": stage_RECALC}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R13b|START stage {STG} run {os.environ.get('RUN13','r13')} procs {R8.PROCS} limit {LIMIT}")
    STAGES[STG](); tee(f"R13b|DONE stage {STG} in {time.time()-t0:.0f}s")
