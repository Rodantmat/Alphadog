#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 12 (front: slip strategy and structure), 2026-12-22.
Engine = R11/R10/R9/R8/R7/R6 machinery (strict monthly as-of qualification n>=60, real voids, exact-void evaluator, chain/indep pools, outcome-shuffle placebos, legs_graded_live unioned).
Window Jan 1 - Dec 21 2026, playoffs skipped, H1 = 25/26, H2 = 26/27, hold-out 12-10..12-21, variant M, 1u/slip, deflated = raw - 8 pts, paired CIs = 7-day block bootstrap.
Stages (env STG12):
  XAPP  task 1+2 : cross-app MIRROR books (same legs, other apps' payout tables), exposure/correlation, cross-app leg caps, line-shopping by ex-ante EV (+ random-assignment placebo), reverse PP-native -> UD
  ALT   task 3   : PP goblin / demon Power sets (separate line_type pools, payout = PP Power x prod(leg mult ratio)), UD line-type pools and higher+lower PAIR slips
  RCK   task 4   : late re-check lift = replace a voided leg by the next qualified candidate with catch rate q (historic re-check log has ~1 day, so simulated on the history)
  SAFE  task 5   : 2-leg 'safe' vs 3-6-leg Flex lottery frontier: ROI, losing days, run, drought, DD p95 at .1/.2/.3u, mixes
Env: STG12 RUN12 PROCS LIMIT NPB
Writes only nba_research.x_structure_r12_lines / x_structure_r12_cells / x_structure_r12_series."""
import os, sys, collections, math, time, json, itertools, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r11 as R11
R10 = R11.R10
R9, R8, R7, R6 = R10.R9, R10.R8, R10.R7, R10.R6
S_, mk8, pnl, met8 = R8.S_, R8.mk8, R8.pnl, R8.met8
M = R10.M
STG12 = os.environ.get("STG12", "XAPP"); RUN12 = os.environ.get("RUN12", "r12"); LIMIT = int(os.environ.get("LIMIT", "0")); NPB = int(os.environ.get("NPB", "3"))
_wc = None
fx = R11.fx


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r12_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r12_lines(run,stage,line) values (%s,%s,%s)", (RUN12, STG12, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r12_cells(run text, stage text, name text, variant text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r12_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN12, stage, name, "M", r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r12_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r12_series where run=%s and name=%s", (RUN12, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r12_series values (%s,%s,%s,%s,%s)", [(RUN12, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R11, R10, R9, R8, R7, R6): m_.tee = tee
for m_ in (R11, R10, R9, R8, R7): m_.save_series = save_series
R11.save_cell = lambda *a, **k: None
arr_from = R11.arr_from; cap_select = R11.cap_select; quick = R11.quick; drought = R11.drought


def full(p, s, label, stage="X", save=True, extra=""):
    r = R11.full(p, s, label, stage, save=False)
    if r is not None and save: save_cell(stage, label, r, extra)
    return r


def line(r, label): return R11.line(r, label)


def seg(p, s, mask):
    m = mask & (s > 0); n = float(s[m].sum())
    return (100 * float(p[m].sum()) / n if n > 0 else float("nan")), int(n)


def corr(pa, pb, mask):
    m = mask & ((pa != 0) | (pb != 0))
    if m.sum() < 10 or np.std(pa[m]) == 0 or np.std(pb[m]) == 0: return float("nan")
    return float(np.corrcoef(pa[m], pb[m])[0, 1])


def pair_line(label, p0, s0, p, s):
    pr = R6.paired(p0, s0, p, s, M["nonpo"])
    return f"{label}: paired vs base dROI {pr['d_roi']:+.1f} [{pr['lo']:+.1f},{pr['hi']:+.1f}] P>0 {pr['p']:.2f}; dProfit/day {pr['d_pd']:+.3f}u [{pr['pd_lo']:+.3f},{pr['pd_hi']:+.3f}]"


def prep(pp=True, exist=True):
    rawu, rawp = R10.setup_core(exist=exist, ud_only=not pp)
    R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank")
    if pp: R8.build_ds8("pp_excl", rawp, "r5hre", True, "none")
    return rawu, rawp


def finish_prep(): R7.set_days(); R10.make_masks()


# ------------------------------------------------------------------ listing maps
UDK = {}; HRE_U = {}; PPK = {}; HRE_P = {}; OWN = {"SL": set(), "FL": set()}; NMAP = {"PP": {}, "SL": {}, "FL": {}}


def add_n(app, raw):
    """own-line map: (day, player, prop, side) -> [(line, won, void, hit_rate_est, own mult ratio)] of the app's OWN graded legs (regular lines)"""
    for (d, s, p, lt, w, m, h, hd, pid, rf, sr, isv, ln, cert) in raw:
        if lt != "regular": continue
        NMAP[app].setdefault((d, pid, p, s), []).append((ln, 0.0 if w is None else float(w), bool(isv), h, m / 1.7857))


def build_maps(rawu, rawp):
    for (d, s, p, lt, w, m, h, hd, pid, rf, sr, isv, ln, cert) in rawu:
        k = (d, pid, p, s, ln)
        if k not in UDK or lt == "regular": UDK[k] = (m / 1.7857, lt); HRE_U[k] = h
    if rawp:
        for (d, s, p, lt, w, m, h, hd, pid, rf, sr, isv, ln, cert) in rawp:
            k = (d, pid, p, s, ln); PPK[k] = True; HRE_P[k] = h
    for a, nm in (("SL", "sleeper"), ("FL", "fliff")):
        OWN[a] = set(k[0] for k in R7.EXIST[nm])


def own_mask(app):
    G = R6.GDAYS; return np.array([d in OWN[app] for d in G]) & M["nonpo"]


def keys_of(rr, d): return [(d, l[0], l[1], l[2], l[3]) for l in rr[9]]


def ctx_for(app, rr, d):
    """None = not listed on that app at the same player/prop/side/line; else per-app context (own multiplier ratios for UD/SL).
    apps ending in n = own-line mode: same player/prop/side listed on the app at ITS OWN regular line (nearest to the UD line), graded on that line (outcome, void, hit-rate, multiplier all the app's own)"""
    ks = keys_of(rr, d)
    if app.endswith("n"):
        a2 = app[:2]; won = []; void = []; hs = []; mm = []; same = 0
        for k, l in zip(ks, rr[9]):
            L = NMAP[a2].get((k[0], k[1], k[2], k[3]))
            if not L: return None
            e = min(L, key=lambda x: (abs(x[0] - k[4]), x[0]))
            won.append(e[1]); void.append(e[2]); hs.append(e[3]); mm.append(e[4]); same += int(abs(e[0] - k[4]) < 1e-9)
        return (tuple(won), tuple(void), tuple(hs), tuple(mm), same)
    if app == "UD": return ()
    if app == "PP": return () if all(k in PPK for k in ks) else None
    if app == "UDm":
        if not all(k in UDK for k in ks): return None
        return tuple(UDK[k][0] for k in ks)
    ex = R7.EXIST["sleeper" if app == "SL" else "fliff"]
    if not all(k in ex for k in ks): return None
    return tuple(ex[k] / 1.7857 for k in ks)


def price12(app, rr, ctx, sc=1.0, won=None, void=None):
    if app.endswith("n"):
        w = ctx[0] if won is None else won; v = ctx[1] if void is None else void; rr2 = rr[:4] + (w, v) + rr[6:]
        if app == "PPn": return R8.rec_pr("PP", rr2)
        na = sum(1 for x in v if not x)
        x = R8.rec_pr("PP", rr2) if app == "FLn" else R9.sl_net(rr[3], rr[2], w, v, ctx[3], False)
        if na >= 2: x = (x + 1.0) * sc - 1.0
        return x
    w = rr[4] if won is None else won; v = rr[5] if void is None else void; rr2 = rr[:4] + (w, v) + rr[6:]
    if app == "UD" or app == "PP": return R8.rec_pr(app, rr2)
    if app == "UDm": return R8.rec_pr("UD", rr2[:6] + (ctx,) + rr2[7:])
    na = sum(1 for x in v if not x)
    x = R8.rec_pr("PP", rr2) if app == "FL" else R9.sl_net(rr[3], rr[2], w, v, ctx, False)
    if na >= 2: x = (x + 1.0) * sc - 1.0
    return x


def ev12(app, rr, ctx, hs, sc=1.0):
    n = len(rr[4]); tot = 0.0; nv = (False,) * n
    if app.endswith("n"): hs = ctx[2]
    for wt in itertools.product((0.0, 1.0), repeat=n):
        pw = 1.0
        for w, h in zip(wt, hs): pw *= h if w else (1.0 - h)
        tot += pw * price12(app, rr, ctx, sc, won=wt, void=nv)
    return tot


def collect12(res_by_name, C, order):
    G = R6.GDAYS; out = []
    for k, v in C.items():
        r = res_by_name.get(k)
        if r is None: continue
        price = v[3]; seq = collections.Counter()
        for rr in r["recs"]:
            di = rr[0]; d = G[di]; legs = rr[9]; seq[di] += 1
            out.append(dict(di=di, d=str(d), dd=d, set=k, prio=order.index(k), seq=seq[di], pr=R8.rec_pr(price, rr), legs=legs, rec=rr, price=price, app=price, aprio=0,
                            over=any(l[2] == "Over" for l in legs), game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    return out


def cap_cross(items, cap):
    """shared exposure caps across apps: player, leg reuse (pid,prop,side), game, team; identical leg-sets deduped PER APP; priority = app priority, then source priority, then sequence"""
    pcap, lcap, gcap = cap; tcap = int(math.ceil(.6 * gcap)); byday = collections.defaultdict(list)
    for k_ in items: byday[k_["di"]].append(k_)
    kept = []
    for di in sorted(byday):
        pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter(); tc = collections.Counter(); seen = set()
        for k_ in sorted(byday[di], key=lambda x: (x["aprio"], x["prio"], x["seq"])):
            pids = [l[0] for l in k_["legs"]]; lk = [(l[0], l[1], l[2]) for l in k_["legs"]]; gm = set(k_["game"]); tm = [l[4] for l in k_["legs"]]
            sig = (k_["app"], tuple(sorted(lk)))
            if sig in seen: continue
            if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lk) or any(gc[x] + 1 > gcap for x in gm) or any(tc[x] + 1 > tcap for x in set(tm)): continue
            seen.add(sig)
            for x in pids: pc[x] += 1
            for x in lk: lc[x] += 1
            for x in gm: gc[x] += 1
            for x in set(tm): tc[x] += 1
            kept.append(k_)
    return kept


def exposure(items):
    """slips containing the same (day, player, prop, side) leg across all apps"""
    c = collections.Counter()
    for k_ in items:
        for l in set((l[0], l[1], l[2]) for l in k_["legs"]): c[(k_["di"],) + l] += 1
    v = np.array(list(c.values())) if c else np.array([0])
    return float(v.mean()), int(v.max()), float((v >= 3).mean() * 100)


def mirror_items(prim, app, sc=1.0, aprio=1):
    out = []
    for k_ in prim:
        ctx = ctx_for(app, k_["rec"], k_["dd"])
        if ctx is None: continue
        out.append(dict(k_, app=app, aprio=aprio, pr=price12(app, k_["rec"], ctx, sc), ctx=ctx))
    return out


# ------------------------------------------------------------------ XAPP: tasks 1 and 2
def stage_XAPP():
    rawu, rawp = prep(True, True); finish_prep(); build_maps(rawu, rawp); G = R6.GDAYS
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rs, _ = R8.load_raw8(conn, "sleeper", None); rfl, _ = R8.load_raw8(conn, "fliff", None); conn.close()
    add_n("PP", rawp); add_n("SL", rs); add_n("FL", rfl)
    tee("R12|PREREG XAPP: primary = UDBR+UDHR (R10/R11 sets) at caps P3L2G6 (3.5/day) and P4L3G8 (4.8/day). EXACT mirror = the same slip legs (same player/prop/side/line, identical outcomes) priced on another app where ALL legs are listed at the same number (PP regular; Sleeper/Fliff own-board days >= 2026-10-20, payout scale .8/.9/1.0). OWN-LINE mirror (PPn/SLn/FLn) = same player/prop/side listed on that app at ITS OWN regular line nearest to the UD line, graded on that line with the app's own outcome/void/hit-rate/multiplier (partly independent outcomes). Line shopping = per slip choose the app with the best ex-ante EV (own hit_rate_est, independent legs, exact enumeration, no voids assumed) with switch margins 0/.02/.05; placebo = random assignment among listed apps (200 draws). Cross-app exposure caps shared by all apps (priority UD>PP>SL>FL).")
    tee(f"R12|XAPP days {len(G)} regular {int(M['nonpo'].sum())} H1 {int(M['H1'].sum())} H2 {int(M['H2'].sum())} HO {int(M['HO'].sum())}; own-board days SL {int(own_mask('SL').sum())} FL {int(own_mask('FL').sum())}; own-line maps PP {len(NMAP['PP'])} SL {len(NMAP['SL'])} FL {len(NMAP['FL'])}")
    C, _ = R11.sources(); names = ["UDBR", "UDHR"]; Cx = {k: C[k] for k in names}
    res = R8.par8([mk8(k, Cx[k][0], Cx[k][1], Cx[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    slips = collect12(byn, Cx, names)
    tee(f"R12|XAPP built {len(slips)} raw slips")
    nonpo = M["nonpo"]
    for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
        prim = [k_ for k_ in cap_select(slips, {"UDBR", "UDHR"}, cap) if nonpo[k_["di"]]]; p0, s0 = arr_from(prim)
        r0 = full(p0, s0, f"UD primary {capn}", "XAPP"); tee("R12|XAPP " + line(r0, f"UD primary {capn}"))
        books = {"UD": (p0, s0)}; items_by = {"UD": prim}
        for app, scs in (("PP", (1.0,)), ("PPn", (1.0,)), ("SL", (.8, .9, 1.0)), ("SLn", (.8, .9, 1.0)), ("FL", (.8, .9, 1.0)), ("FLn", (.8, .9, 1.0))):
            for sc in scs:
                it = mirror_items(prim, app, sc); nm = f"{app} mirror x{sc}" if app[:2] in ("SL", "FL") else f"{app} mirror"
                if not it: tee(f"R12|XAPP {capn} {nm}: no slip fully listed"); continue
                p, s = arr_from(it); listed = len(it) / max(1, len(prim))
                r = full(p, s, f"{nm} {capn}", "XAPP", extra=f"listed {listed:.2f}")
                sameln = (np.mean([k_["ctx"][4] / len(k_["legs"]) for k_ in it]) * 100) if app.endswith("n") else 100.0
                tee(f"R12|XAPP {capn} {nm}: listed {100*listed:.0f}% of primary slips (legs on identical line {sameln:.0f}%) | " + line(r, nm))
                keep_ids = set(id(k_["rec"]) for k_ in it); pu = np.zeros(len(G)); su = np.zeros(len(G))
                for k_ in prim:
                    if id(k_["rec"]) in keep_ids: pu[k_["di"]] += k_["pr"]; su[k_["di"]] += 1
                ru = quick(pu, su)
                tee("R12|XAPP " + pair_line(f"{capn} {nm} vs the same slips on UD (UD ROI on them {ru['roi']:+.1f})", pu, su, p, s) + f" | daily-PnL corr with UD book {corr(p0, p, nonpo):+.2f}")
                key = app if app in ("PP", "PPn") else f"{app}{sc}"; books[key] = (p, s)
                if app in ("PP", "PPn") or sc == .9: items_by[app] = it
                if app in ("PP", "PPn"): R11.dd_table(f"{capn} {nm}", p, s)
        # combined multi-app books under shared exposure caps
        for lab, itl in (("UD+PP exact", prim + items_by.get("PP", [])), ("UD+PPn own-line", prim + items_by.get("PPn", [])),
                         ("UD+PPn+SLn+FLn (SL/FL x0.9)", prim + items_by.get("PPn", []) + items_by.get("SLn", []) + items_by.get("FLn", []))):
            for lc in (2, 3, 4):
                kept = cap_cross(itl, (max(cap[0], lc + 1), lc, cap[2] * 2)); p, s = arr_from(kept)
                if s.sum() < 5: continue
                r = full(p, s, f"{lab} leg-cap {lc} {capn}", "XAPP"); em, ex_, e3 = exposure(kept)
                per = collections.Counter(k_["app"] for k_ in kept)
                tee(f"R12|XAPP COMB {capn} {lab} cross-app leg cap {lc}: " + line(r, "book") + f" | slips by app {dict(per)} | exposure per leg mean {em:.2f} max {ex_} legs>=3 slips {e3:.0f}% | " + pair_line("vs UD primary", p0, s0, p, s))
                if lc == 4 and lab != "UD+PP exact": R11.dd_table(f"{capn} {lab} cap{lc}", p, s)
        for a, b in (("UD", "PP"), ("UD", "PPn"), ("UD", "SLn0.9"), ("UD", "FLn0.9"), ("PPn", "SLn0.9"), ("PP", "SL0.9")):
            if a in books and b in books:
                om = own_mask(b[:2]) if b[:2] in ("SL", "FL") else nonpo
                tee(f"R12|XAPP {capn} daily-PnL correlation {a} vs {b}: all days {corr(books[a][0], books[b][0], nonpo):+.2f}; own-board days {corr(books[a][0], books[b][0], om):+.2f}")
        # ---------------- line shopping (task 2)
        shop = []
        for k_ in prim:
            rr = k_["rec"]; d = k_["dd"]; hs = [HRE_U.get(kk) for kk in keys_of(rr, d)]
            if any(h is None for h in hs): continue
            opts = {}
            for app in ("UD", "PP", "PPn", "SL", "FL", "SLn", "FLn"):
                if app[:2] in OWN and d not in OWN[app[:2]]: continue
                ctx = ctx_for(app, rr, d)
                if ctx is None: continue
                sc = .9 if app[:2] in ("SL", "FL") else 1.0
                opts[app] = (ev12(app, rr, ctx, hs, sc), price12(app, rr, ctx, sc))
            shop.append((k_, opts))
        for apps, lab in ((("UD", "PP"), "UD/PP exact"), (("UD", "PPn"), "UD/PPn own-line"), (("UD", "PPn", "SLn", "FLn"), "UD/PPn/SLn/FLn own-line (SL,FL x0.9)")):
            for delta in (0.0, .02, .05):
                P = np.zeros(len(G)); S = np.zeros(len(G)); mv = collections.Counter(); evg = 0.0
                for k_, opts in shop:
                    av = {a: v for a, v in opts.items() if a in apps}; best = max(av, key=lambda a: av[a][0])
                    pick = best if av[best][0] - av["UD"][0] > delta else "UD"
                    mv[pick] += 1; P[k_["di"]] += av[pick][1]; S[k_["di"]] += 1; evg += av[pick][0] - av["UD"][0]
                pb0 = np.zeros(len(G)); sb0 = np.zeros(len(G))
                for k_, opts in shop: pb0[k_["di"]] += opts["UD"][1]; sb0[k_["di"]] += 1
                r = full(P, S, f"shop {lab} d{delta} {capn}", "XAPP")
                tee(f"R12|XAPP SHOP {capn} {lab} margin {delta}: slips moved {dict(mv)} mean ex-ante EV gain {100*evg/max(1,len(shop)):+.1f} pts/slip | " + line(r, "assigned book") + " | " + pair_line("vs fixed UD", pb0, sb0, P, S))
                if lab == "UD/PPn own-line" and delta == 0.0 and capn == "P3L2G6": R11.dd_table("shop UD/PPn d0", P, S); save_series("XAPP_shop_UDPPn", P, S)
            rng = np.random.default_rng(11); rois = []
            for _ in range(200):
                P = np.zeros(len(G)); S = np.zeros(len(G))
                for k_, opts in shop:
                    av = [a for a in opts if a in apps]; a = av[rng.integers(len(av))]; P[k_["di"]] += opts[a][1]; S[k_["di"]] += 1
                rois.append(100 * P.sum() / max(1, S.sum()))
            P = np.zeros(len(G)); S = np.zeros(len(G))
            for k_, opts in shop:
                av = {a: v for a, v in opts.items() if a in apps}; best = max(av, key=lambda a: av[a][0]); P[k_["di"]] += av[best][1]; S[k_["di"]] += 1
            real = 100 * P.sum() / max(1, S.sum())
            tee(f"R12|XAPP SHOPPLACEBO {capn} {lab}: EV-choice ROI {real:+.1f} vs random listed-app assignment mean {np.mean(rois):+.1f} sd {np.std(rois):.1f} max {np.max(rois):+.1f}; EV choice above {100*np.mean([real > x for x in rois]):.0f}% of random assignments")
        for app in ("UD", "PP", "PPn"):
            e = [o[app][0] for _, o in shop if app in o]; rl = [o[app][1] for _, o in shop if app in o]
            tee(f"R12|XAPP EVCAL {capn} {app}: slips {len(e)} mean ex-ante EV {100*np.mean(e):+.1f} vs realised {100*np.mean(rl):+.1f}")
    # ---------------- reverse: PP-native sets mirrored to UD at UD's listed multiplier
    PPS = {"PP4Fx3-T57": (4, "F", 3, .57), "PP5Fx3-T57": (5, "F", 3, .57), "PP5Fx3-T55": (5, "F", 3, .55), "PP6Fx3-T57": (6, "F", 3, .57)}
    cfg = [mk8(k, "pp_excl", [S_(v[0], v[1], v[2], v[3], 5, "hre", "b2", "none")], "indep") for k, v in PPS.items()]
    res = R8.par8(cfg); byp = {c["name"]: r for c, r in res}
    for k in PPS:
        if k not in byp: continue
        P0, S0 = pnl(byp[k]["recs"], 1, "PP"); p0, s0 = P0.sum(0), S0.sum(0)
        r0 = full(p0, s0, f"{k} on PP", "REV"); tee("R12|REV " + line(r0, f"{k} on PP (native)"))
        rows = []; pu = np.zeros(len(G)); su = np.zeros(len(G)); pn = np.zeros(len(G)); sn = np.zeros(len(G)); P = np.zeros(len(G)); S = np.zeros(len(G)); mv = 0
        for rr in byp[k]["recs"]:
            d = G[rr[0]]; ctx = ctx_for("UDm", rr, d)
            if ctx is None: continue
            hs = [HRE_P.get(kk) for kk in keys_of(rr, d)]
            ev_pp = ev12("PP", rr, (), hs); ev_ud = ev12("UDm", rr, ctx, hs)
            x_pp = price12("PP", rr, ()); x_ud = price12("UDm", rr, ctx)
            pn[rr[0]] += x_pp; sn[rr[0]] += 1; pu[rr[0]] += x_ud; su[rr[0]] += 1
            pick_ud = ev_ud > ev_pp; mv += int(pick_ud); P[rr[0]] += x_ud if pick_ud else x_pp; S[rr[0]] += 1
        if su.sum() < 5: tee(f"R12|REV {k}: no slip fully listed on UD"); continue
        r1 = full(pu, su, f"{k} mirrored to UD", "REV"); r2 = full(P, S, f"{k} shop PP/UD", "REV")
        tee(f"R12|REV {k}: listed on UD {int(su.sum())} of {int(s0.sum())} slips | " + line(r1, "UD mirror (same legs)") + " | " + pair_line("UD mirror vs same slips on PP", pn, sn, pu, su))
        tee(f"R12|REV {k} shop (EV): {mv} of {int(S.sum())} moved to UD | " + line(r2, "assigned") + " | " + pair_line("vs fixed PP", pn, sn, P, S))


# ------------------------------------------------------------------ IND: independent per-app books (native sets) + portfolio diversification + Sleeper/Fliff native
def sl_pnl(recs, nsets, sc):
    """Sleeper native: support-page table x product of the winning legs' own-multiplier ratios (own mult*1.7857/1.808); scale sc on the win payout"""
    nd = len(R6.GDAYS); P = np.zeros((nsets, nd)); S = np.zeros((nsets, nd))
    for r in recs:
        x = R9.sl_net(r[3], r[2], r[4], r[5], r[6], True); na = sum(1 for v in r[5] if not v)
        if na >= 2: x = (x + 1.0) * sc - 1.0
        P[r[1], r[0]] += x; S[r[1], r[0]] += 1
    return P, S


def fl_pnl(recs, nsets, sc):
    """Fliff native: PP Flex/Power proxy table x product of the winning legs' own-multiplier ratios (own mult*1.7857/1.808); scale sc on the win payout"""
    nd = len(R6.GDAYS); P = np.zeros((nsets, nd)); S = np.zeros((nsets, nd))
    for r in recs:
        g = R8.rec_pr("PP", r) + 1.0; na = sum(1 for v in r[5] if not v)
        if g > 0 and na >= 2:
            for w, v, m in zip(r[4], r[5], r[6]):
                if w > .5 and not v: g *= m * 1.7857 / 1.808
            g *= sc
        P[r[1], r[0]] += g - 1.0; S[r[1], r[0]] += 1
    return P, S


def stage_IND():
    rawu, rawp = prep(True, False)
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rs, _ = R8.load_raw8(conn, "sleeper", ["regular"]); rfl, _ = R8.load_raw8(conn, "fliff", ["regular"]); conn.close()
    R8.build_ds8("sl_nat", rs, "r5hre", True, "none"); R8.build_ds8("fl_nat", rfl, "r5hre", True, "none"); finish_prep(); G = R6.GDAYS; nonpo = M["nonpo"]
    tee("R12|PREREG IND: independent per-app books = each app's own qualified sets on its own board/lines: UD primary UDBR+UDHR P3L2G6; PP native PP4Fx3-T57, PP5Fx3-T57, PP6Fx3-T57 (lottery), PP5Fx3-T55, PP3Px3-T57; Sleeper/Fliff native (own graded legs since 2026-10-20, walk-forward qualification on their own history, 2P/3P/4P/3F/4F/5F, T .53/.55/.57, RK5, x1/x2; Sleeper table = support-page table LOW confidence, Fliff = PP Flex proxy; payout scale .8/.9/1.0): exploratory, 26/27 only. Portfolio = sum of the app books at equal stake per slip (and UD + w x PP); metrics incl. daily-PnL correlations and DD p95 at .1/.2/.3u.")
    C, _ = R11.sources(); Cx = {k: C[k] for k in ("UDBR", "UDHR")}
    PPS = collections.OrderedDict([("PP4Fx3-T57", (4, "F", 3, .57)), ("PP5Fx3-T57", (5, "F", 3, .57)), ("PP6Fx3-T57", (6, "F", 3, .57)), ("PP5Fx3-T55", (5, "F", 3, .55)), ("PP3Px3-T57", (3, "P", 3, .57)), ("PP4Fx3-T59", (4, "F", 3, .59))])
    cfg = [mk8(k, Cx[k][0], Cx[k][1], Cx[k][2]) for k in Cx] + [mk8(k, "pp_excl", [S_(v[0], v[1], v[2], v[3], 5, "hre", "b2", "none")], "indep") for k, v in PPS.items()]
    nat = []
    for app, ds in (("SL", "sl_nat"), ("FL", "fl_nat")):
        for size, kind in ((2, "P"), (3, "P"), (4, "P"), (3, "F"), (4, "F"), (5, "F")):
            for n in (1, 2):
                for T in (.53, .55, .57): nat.append(mk8(f"{app}|{size}{kind}x{n}|T{T}", ds, [S_(size, kind, n, T, 5, "hre", "b2", "none")], "indep"))
    if LIMIT: nat = nat[::max(1, len(nat) // LIMIT)][:LIMIT]
    res = R8.par8(cfg + nat); byn = {c["name"]: r for c, r in res}
    slips = collect12(byn, {k: Cx[k] for k in Cx}, list(Cx)); prim = [k_ for k_ in cap_select(slips, {"UDBR", "UDHR"}, (3, 2, 6)) if nonpo[k_["di"]]]; pu, su = arr_from(prim)
    B = collections.OrderedDict(); B["UD primary P3L2G6"] = (pu, su)
    for k in PPS:
        if k in byn:
            P, S = pnl(byn[k]["recs"], 1, "PP"); B[k] = (P.sum(0), S.sum(0))
    for nm, (p, s) in B.items():
        r = full(p, s, nm, "IND"); tee("R12|IND " + line(r, nm))
    names = list(B)
    tee("R12|INDCORR daily-PnL correlation matrix (regular days with a bet in either book): " + " ; ".join(f"{a} vs {b} {corr(B[a][0], B[b][0], nonpo):+.2f}" for i, a in enumerate(names) for b in names[i + 1:]))
    # portfolios at equal stake per slip
    pf = [("UD + PP4F", ["UD primary P3L2G6", "PP4Fx3-T57"]), ("UD + PP4F + PP5F", ["UD primary P3L2G6", "PP4Fx3-T57", "PP5Fx3-T57"]), ("UD + PP4F + PP5F + PP3P", ["UD primary P3L2G6", "PP4Fx3-T57", "PP5Fx3-T57", "PP3Px3-T57"]),
          ("UD + PP4F(T59)", ["UD primary P3L2G6", "PP4Fx3-T59"])]
    for lab, parts in pf:
        if not all(x in B for x in parts): continue
        for ws in ((1, 1, 1, 1), (1, .5, .5, .5), (1, .25, .25, .25)):
            p = sum(B[x][0] * ws[i] for i, x in enumerate(parts)); s = sum(B[x][1] * ws[i] for i, x in enumerate(parts))
            wl = "/".join(f"{w:g}" for w in ws[:len(parts)]); r = full(p, s, f"{lab} w {wl}", "IND")
            if r: tee("R12|INDPF " + line(r, f"{lab} stake weights {wl}") + " | " + pair_line("vs UD primary alone", pu, su, p, s)); R11.dd_table(f"{lab} w {wl}", p, s)
    # Sleeper / Fliff native (exploratory)
    for app in ("SL", "FL"):
        rows = []
        for c in nat:
            if not c["name"].startswith(app) or c["name"] not in byn: continue
            for sc in (.8, .9, 1.0):
                P, S = (sl_pnl if app == "SL" else fl_pnl)(byn[c["name"]]["recs"], 1, sc); p, s = P.sum(0), S.sum(0); n = int((s * nonpo).sum())
                if n >= 20: rows.append((c["name"], sc, n, 100 * float((p * nonpo).sum()) / n, p, s))
        for st in ("2Px1", "3Px1", "4Px1", "3Fx1", "4Fx1", "5Fx1", "2Px2", "3Px2", "4Px2", "3Fx2", "4Fx2", "5Fx2"):
            L = [x for x in rows if f"|{st}|" in x[0]]
            if not L: continue
            parts = []
            for sc in (.8, .9, 1.0):
                Ls = [x for x in L if x[1] == sc]
                if Ls: parts.append(f"x{sc}: cells {len(Ls)} slips {np.mean([x[2] for x in Ls]):.0f} mean ROI {np.mean([x[3] for x in Ls]):+.1f} pos {sum(1 for x in Ls if x[3] > 0)}/{len(Ls)}")
            tee(f"R12|INDNAT {app} {st}: " + " | ".join(parts))
        top = sorted([x for x in rows if x[1] == .9], key=lambda x: -x[3])[:3]
        for nm, sc, n, roi, p, s in top:
            ho = R10.segroi(p, s, M["HO"]); tee(f"R12|INDNATTOP {nm} x{sc}: slips {n} ROI {roi:+.1f} HO {fx(ho[0])} (n {ho[1]}) lose {100*np.mean(p[(s>0)&nonpo] < 0):.0f}% (26/27 only, table unconfirmed)")


# ------------------------------------------------------------------ ALT: task 3
PPP = {2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 37.5}


def gd_net(rr):
    """PP Power with goblin/demon legs: slip pays PP Power table x product of the legs' multiplier ratios (mult/1.7857) when all alive legs hit; voids shrink the slip (n2<2 refund)"""
    _, si, size, kind, won, void, mm, own, side, legs = rr
    al = [not v for v in void]; n2 = sum(al)
    if n2 < 2: return 0.0
    ws = [w for w, a in zip(won, al) if a]; ms = [m for m, a in zip(mm, al) if a]
    if all(w > .5 for w in ws): return PPP[n2] * float(np.prod(ms)) - 1.0
    return -1.0


def gd_pnl(recs, nsets):
    nd = len(R6.GDAYS); P = np.zeros((nsets, nd)); S = np.zeros((nsets, nd))
    for r in recs: P[r[1], r[0]] += gd_net(r); S[r[1], r[0]] += 1
    return P, S


def stage_ALT():
    rawu, _ = R10.setup_core(exist=False, ud_only=True)
    R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank")
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    rawg, ng = R8.load_raw8(conn, "prizepicks", ["goblin"]); rawd, nd_ = R8.load_raw8(conn, "prizepicks", ["demon"]); conn.close()
    R8.build_ds8("pp_gob", rawg, "r5hre", True, "none"); R8.build_ds8("pp_dem", rawd, "r5hre", True, "none"); finish_prep(); G = R6.GDAYS
    tee(f"R12|PREREG ALT: PP goblin and demon are SEPARATE line_type pools (never mixed with regular lines or each other), Power only, 2-4 picks, payout = PP Power table x prod(leg mult/1.7857) (a68/ranking-log quote check: slip payout = product of per-leg m); T in .50/.53/.55/.57, RK 3/5, n 1-2 slips, keys hre and ev(hre x mult); strict rule = positive 25/26 and 26/27 with >=60 slips; hold-out 12-10..21. UD line-type pools (regular / lower_payout / higher_payout / lower+higher / regular+lower) 2Px2 T.55 RK5 and 4Fx1 T.55 RK3 on the placeable-rank board, alone and added to the primary UDBR+UDHR at P3L2G6; PAIR slips = higher_payout legs + lower_payout legs in one slip (2P: 1H+1L; 4F: 2H+2L).")
    tee(f"R12|ALT graded goblin {len(rawg)-ng} (+{ng} void) demon {len(rawd)-nd_} (+{nd_} void); days {len(G)} regular {int(M['nonpo'].sum())}")
    cfgs = []
    for ds in ("pp_gob", "pp_dem"):
        for size in (2, 3, 4):
            for n in (1, 2):
                for T in (.50, .53, .55, .57):
                    for RK in (3, 5):
                        for key in ("hre", "ev"): cfgs.append(mk8(f"{ds}|{size}Px{n}|T{T}|RK{RK}|{key}", ds, [S_(size, "P", n, T, RK, key, "b2", "none")], "indep"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    res = R8.par8(cfgs); rows = {}
    for c, r in res:
        P, S = gd_pnl(r["recs"], 1); p, s = P.sum(0), S.sum(0); d_ = full(p, s, c["name"], "ALTGD", save=False)
        if d_: rows[c["name"]] = (d_, p, s)
    for ds in ("pp_gob", "pp_dem"):
        L = [(n, v[0]) for n, v in rows.items() if n.startswith(ds) and v[0]["nsl"] >= 60]
        both = [x for x in L if x[1]["h1"] > 0 and x[1]["h2"] > 0]
        tee(f"R12|ALTGD {ds}: cells with >=60 slips {len(L)} of {sum(1 for n in rows if n.startswith(ds))} | mean ROI {np.mean([x[1]['roi'] for x in L]) if L else float('nan'):+.1f} | positive in both seasons {len(both)} | cells with any slips {sum(1 for n in rows if n.startswith(ds))}")
        for n, d_ in sorted(both, key=lambda x: -x[1]["roi"])[:6]:
            tee("R12|ALTGD " + line(d_, n)); save_cell("ALTGD", n, d_)
        for n, d_ in sorted(L, key=lambda x: -x[1]["roi"])[:3]: tee("R12|ALTGDTOP " + line(d_, n))
        if not L: tee(f"R12|ALTGD {ds}: no cell reaches 60 slips (no qualified bucket at these T): the market prices the leg at/above its hit rate")
    # ---- UD line-type pools
    LT = collections.OrderedDict([("reg", ["regular"]), ("low", ["lower_payout"]), ("high", ["higher_payout"]), ("low+high", ["lower_payout", "higher_payout"]), ("reg+low", ["regular", "lower_payout"]), ("all", None)])
    cfgs = []
    for tag, lts in LT.items():
        ex = R9.reg_excl(None, "both", lts) if lts else "none"
        for key in ("sr", "ev"):
            cfgs.append(mk8(f"LT|{tag}|2Px2|{key}", "ud_rank", [S_(2, "P", 2, .55, 5, key, "none", ex)], "chain"))
            cfgs.append(mk8(f"LT|{tag}|4Fx1|{key}", "ud_rank", [S_(4, "F", 1, .55, 3, key, "none", ex)], "chain"))
            cfgs.append(mk8(f"LT|{tag}|2P4F|{key}", "ud_rank", [S_(2, "P", 2, .55, 5, key, "none", ex), S_(4, "F", 1, .55, 3, key, "none", ex)], "chain"))
    if LIMIT: cfgs = cfgs[:LIMIT]
    res = R8.par8(cfgs); byn = {c["name"]: (c, r) for c, r in res}
    for nm in sorted(byn):
        c, r = byn[nm]; P, S = pnl(r["recs"], len(c["sets"]), "UD"); p, s = P.sum(0), S.sum(0); d_ = full(p, s, nm, "ALTLT")
        if d_: tee("R12|ALTLT " + line(d_, nm) + f" | both seasons {'POS' if d_['h1']>0 and d_['h2']>0 else 'NOT-POS'}")
    # primary + each line-type source (chain priority: primary first)
    C, _ = R11.sources(); Cx = {k: C[k] for k in ("UDBR", "UDHR")}
    res = R8.par8([mk8(k, Cx[k][0], Cx[k][1], Cx[k][2]) for k in Cx]); bp = {c["name"]: r for c, r in res}
    order = ["UDBR", "UDHR"]; slips = collect12(bp, Cx, order); prim = cap_select(slips, {"UDBR", "UDHR"}, (3, 2, 6)); p0, s0 = arr_from(prim)
    r0 = full(p0, s0, "UDBR+UDHR P3L2G6", "ALTLT"); tee("R12|ALTLT " + line(r0, "primary UDBR+UDHR P3L2G6"))
    add = {}
    for nm, (c, r) in byn.items():
        if nm.endswith("|2P4F|sr") or nm.endswith("|2P4F|ev"):
            add[nm] = (c, r)
    for nm, (c, r) in add.items():
        ex_slips = []; seq = collections.Counter()
        for rr in r["recs"]:
            di = rr[0]; d = G[di]; seq[di] += 1
            ex_slips.append(dict(di=di, d=str(d), dd=d, set=nm, prio=10, seq=seq[di], pr=R8.rec_pr("UD", rr), legs=rr[9], rec=rr, price="UD", app="UD", aprio=0, over=False, game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in rr[9]]))
        allsl = [dict(k_) for k_ in slips] + ex_slips
        kept = cap_select(allsl, {"UDBR", "UDHR", nm}, (3, 2, 6)); p, s = arr_from(kept)
        d_ = full(p, s, f"primary + {nm} P3L2G6", "ALTLT")
        if d_: tee("R12|ALTLT " + line(d_, f"primary + {nm}") + " | " + pair_line("vs primary", p0, s0, p, s) + f" | both seasons {'POS' if d_['h1']>0 and d_['h2']>0 else 'NOT-POS'}")
    # ---- higher+lower PAIR slips
    pools = {}

    def pair_recs(name, size, nh, T, RK, key, n):
        recs = []; pl = R6.pool("ud_rank", T, RK, "none", "none")
        for di, d in enumerate(G):
            Cd = pl.get(d)
            if not Cd: continue
            H = [c for c in Cd if c["b"][2] == "higher_payout"]; L = [c for c in Cd if c["b"][2] == "lower_payout"]
            if len(H) < nh or len(L) < size - nh: continue
            Hs = R6.fill_order(H, key) if H else []; Ls = R6.fill_order(L, key) if L else []; used = []; pc = {}
            for _ in range(n):
                cur = []; ts = set(); ps = set()
                for lst, need in ((Hs, nh), (Ls, size - nh)):
                    got = 0
                    for c in lst:
                        if got == need: break
                        pid = c["pid"]
                        if pid in ps or c["team"] in ts or pc.get(pid, 0) >= R6.CAP: continue
                        if any(len(ps & u) + (1 if pid in u else 0) > R6.SHARE for u in used): continue
                        cur.append(c); ts.add(c["team"]); ps.add(pid); got += 1
                if len(cur) < size: break
                used.append(ps)
                for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
                recs.append((di, 0, size, "P" if size == 2 else "F", tuple(l["won"] for l in cur), tuple(bool(l["void"]) for l in cur), tuple(l["mm"] for l in cur), tuple(None for _ in cur), tuple(l["side"] for l in cur),
                             tuple((l["pid"], l["prop"], l["side"], l["line"], l["team"], l["void"]) for l in cur)))
        return recs
    for key in ("sr", "ev"):
        for (nm, size, nh, T, RK, n) in (("PAIR2 1H+1L", 2, 1, .55, 5, 2), ("PAIR2 1H+1L T.53", 2, 1, .53, 5, 2), ("PAIR4 2H+2L", 4, 2, .55, 5, 1), ("PAIR4 2H+2L T.53", 4, 2, .53, 5, 1), ("PAIR4 1H+3L", 4, 1, .55, 5, 1)):
            recs = pair_recs(nm, size, nh, T, RK, key, n)
            if not recs: tee(f"R12|ALTPAIR {nm} {key}: no slips"); continue
            P, S = pnl(recs, 1, "UD"); p, s = P.sum(0), S.sum(0); d_ = full(p, s, f"{nm} {key}", "ALTPAIR")
            if d_: tee("R12|ALTPAIR " + line(d_, f"{nm} {key}") + f" | both seasons {'POS' if d_['h1']>0 and d_['h2']>0 else 'NOT-POS'}")


# ------------------------------------------------------------------ RCK: task 4
def stage_RCK():
    rawu, _ = prep(False, False); finish_prep(); G = R6.GDAYS
    tee("R12|PREREG RCK: baseline = void-aware evaluator (a slip is placed with the leg that later voids; the slip shrinks, a 2-pick refunds). Re-check = a leg that voids is replaced BEFORE lock with probability q (caught by the injury report) by the next candidate of the same qualified pool (builder fill order, distinct player and team, not already in the slip); the replacement is taken as-is (its own outcome incl. its own void). q = .5/.75/1.0 (5 seeds each for q<1). Historic nba_score.final_slips holds ONE day with recheck rows (12-22, 2 changed slips), so the lift cannot be read from the live log: it is a simulation on the history.")
    C, _ = R11.sources(); Cx = {k: C[k] for k in ("UDBR", "UDHR")}; names = list(Cx)
    res = R8.par8([mk8(k, Cx[k][0], Cx[k][1], Cx[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    slips = collect12(byn, Cx, names)
    pools = {}
    for k in names:
        pools[k] = [R6.pool(Cx[k][0], s["T"], s["RK"], s.get("veto", "b2"), s.get("excl", "none")) for s in Cx[k][1]]
    for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
        prim = cap_select(slips, {"UDBR", "UDHR"}, cap); p0, s0 = arr_from(prim)
        r0 = full(p0, s0, f"no re-check {capn}", "RCK"); tee("R12|RCK " + line(r0, f"no re-check (void-aware baseline) {capn}"))
        nv = sum(1 for k_ in prim if any(k_["rec"][5])); legs = sum(len(k_["rec"][4]) for k_ in prim); vl = sum(sum(1 for v in k_["rec"][5] if v) for k_ in prim)
        pv = [k_["pr"] for k_ in prim if any(k_["rec"][5])]; pn = [k_["pr"] for k_ in prim if not any(k_["rec"][5])]
        tee(f"R12|RCK {capn}: slips with >=1 void leg {nv} of {len(prim)} ({100*nv/max(1,len(prim)):.1f}%), void legs {vl} of {legs} ({100*vl/max(1,legs):.1f}%); mean profit of void-containing slips {100*np.mean(pv) if pv else float('nan'):+.1f}% vs clean {100*np.mean(pn):+.1f}%")

        def apply(q, seed):
            rng = np.random.default_rng(seed); out = []; nrep = 0
            for k_ in prim:
                rr = k_["rec"]
                if not any(rr[5]): out.append(k_); continue
                won = list(rr[4]); void = list(rr[5]); mm = list(rr[6]); side = list(rr[8]); lg = list(rr[9]); pids = set(l[0] for l in lg); tms = set(l[4] for l in lg)
                for i in range(len(void)):
                    if not void[i] or rng.random() > q: continue
                    si = rr[1]; Cd = pools[k_["set"]][si].get(k_["dd"]) or []
                    st = Cx[k_["set"]][1][si]
                    for c in R6.fill_order(Cd, st["key"]):
                        if c["pid"] in pids or c["team"] in tms: continue
                        pids.add(c["pid"]); tms.add(c["team"]); won[i] = c["won"]; void[i] = bool(c["void"]); mm[i] = c["mm"]; side[i] = c["side"]
                        lg[i] = (c["pid"], c["prop"], c["side"], c["line"], c["team"], bool(c["void"])); nrep += 1; break
                rr2 = (rr[0], rr[1], rr[2], rr[3], tuple(won), tuple(void), tuple(mm), rr[7], tuple(side), tuple(lg))
                out.append(dict(k_, rec=rr2, pr=R8.rec_pr(k_["price"], rr2)))
            return out, nrep
        for q in (.5, .75, 1.0):
            seeds = (1,) if q == 1.0 else (1, 2, 3, 4, 5); rois = []; h1s = []; h2s = []; last = None
            for sd in seeds:
                kept, nrep = apply(q, sd); p, s = arr_from(kept); d_ = quick(p, s); rois.append(d_["roi"]); h1s.append(d_["h1"]); h2s.append(d_["h2"]); last = (kept, p, s, nrep)
            kept, p, s, nrep = last; r = full(p, s, f"re-check q{q} {capn}", "RCK")
            tee(f"R12|RCK {capn} q={q}: replaced legs (last seed) {nrep} | mean ROI {np.mean(rois):+.1f} (25/26 {np.nanmean(h1s):+.1f} 26/27 {np.nanmean(h2s):+.1f}) lift vs no re-check {np.mean(rois)-r0['roi']:+.2f} pts | " + line(r, f"q{q} last seed") + " | " + pair_line("vs no re-check", p0, s0, p, s))
        # live log
    tee("R12|RCK live log: see query of nba_score.final_slips (recheck / legs_orig) - only 2026-12-22 has recheck rows, no outcomes yet")


# ------------------------------------------------------------------ SAFE: task 5
def stage_SAFE():
    rawu, rawp = prep(True, False); finish_prep(); G = R6.GDAYS
    tee("R12|PREREG SAFE: 2-pick 'safe' = UD 2P Standard / PP 2P Power at high hit-rate legs (T .55-.61, RK 3/5, x1-3) vs 3-6-leg Flex lottery (UD 3F/4F/5F/6F, PP 3F/4F/5F/6F); metrics: ROI, 25/26, 26/27, HO, losing days, longest losing run, drought, DD p95 at .1/.2/.3u (raw/haircut 8 pts); mixes safe + w x lottery (w .25/.5/1).")
    ud = "ud_rank"; ex = "hi"; cfgs = []
    for n in (1, 2, 3):
        for T in (.55, .57, .59, .61):
            for RK in (3, 5): cfgs.append(mk8(f"UD|2Px{n}|T{T}|RK{RK}", ud, [S_(2, "P", n, T, RK, "sr", "none", ex)], "indep"))
    for size in (3, 4, 5, 6):
        for n in (1, 2):
            for T in (.53, .55, .57):
                for RK in (3, 5): cfgs.append(mk8(f"UD|{size}Fx{n}|T{T}|RK{RK}", ud, [S_(size, "F", n, T, RK, "sr", "none", ex)], "indep"))
    for size, kind in ((2, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")):
        for n in (1, 3):
            for T in (.55, .57, .59, .61):
                cfgs.append(mk8(f"PP|{size}{kind}x{n}|T{T}|RK5", "pp_excl", [S_(size, kind, n, T, 5, "hre", "b2", "none")], "indep"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R12|SAFE cfgs {len(cfgs)}")
    res = R8.par8(cfgs); rows = {}
    for c, r in res:
        price = "PP" if c["name"].startswith("PP") else "UD"; P, S = pnl(r["recs"], 1, price); p, s = P.sum(0), S.sum(0); d_ = full(p, s, c["name"], "SAFE")
        if d_: rows[c["name"]] = (d_, p, s)
    def okp(d_): return d_["strict_pre"] and d_["pre"] > 0
    for fam in ("UD|2P", "UD|3F", "UD|4F", "UD|5F", "UD|6F", "PP|2P", "PP|3F", "PP|4F", "PP|5F", "PP|6F"):
        L = [(n, v[0]) for n, v in rows.items() if n.startswith(fam) and v[0]["nsl"] >= 60]
        if not L: tee(f"R12|SAFESUM {fam}: no cell with >=60 slips"); continue
        both = [x for x in L if x[1]["h1"] > 0 and x[1]["h2"] > 0]
        tee(f"R12|SAFESUM {fam}: cells {len(L)} mean ROI {np.mean([x[1]['roi'] for x in L]):+.1f} spd mean {np.mean([x[1]['spd'] for x in L]):.2f} losing days mean {np.mean([x[1]['lose'] for x in L]):.0f}% run mean {np.mean([x[1]['run'] for x in L]):.0f} both-seasons-positive {len(both)}/{len(L)} strict_pre {sum(1 for x in L if okp(x[1]))}")
    # strict-pre selection (data <= 12-09), then report hold-out + risk table
    sel = [n for n, v in rows.items() if okp(v[0]) and v[0]["nsl"] >= 60]
    tee(f"R12|SAFESEL cells passing strict rule <=12-09: {len(sel)} of {len(rows)}; positive in hold-out {sum(1 for n in sel if rows[n][0]['ho'] == rows[n][0]['ho'] and rows[n][0]['ho'] > 0)}")
    best = {}
    for n in sel:
        fam = n.split("|")[0] + "|" + n.split("|")[1][:2]
        if fam not in best or rows[n][0]["pre"] > rows[best[fam]][0]["pre"]: best[fam] = n
    for fam, n in sorted(best.items()):
        d_, p, s = rows[n]; tee("R12|SAFEBEST " + line(d_, n) + f" | pre-12-09 ROI {fx(d_['pre'])}")
        R11.dd_table(n, p, s); save_series("SAFE_" + n.replace("|", "_"), p, s)
    # mixes: safe core + w x lottery
    safes = [n for n in best.values() if "2P" in n]; lots = [n for n in best.values() if any(t in n for t in ("5F", "6F", "4F"))]
    for sn in safes[:2]:
        for ln_ in lots[:4]:
            for w in (.25, .5, 1.0):
                p = rows[sn][1] + w * rows[ln_][1]; s = rows[sn][2] + w * rows[ln_][2]; d_ = full(p, s, f"MIX {sn} + {w} x {ln_}", "SAFEMIX")
                if d_:
                    tee("R12|SAFEMIX " + line(d_, f"{sn} + {w}x {ln_}")); R11.dd_table(f"MIX {sn}+{w}x{ln_}", p, s)
    # frontier: for the primary-like candidates, stake that gives hc-DD p95 <= 5u / 10u over 100 days
    for n, (d_, p, s) in sorted(rows.items(), key=lambda kv: -kv[1][0]["pre"] if kv[1][0]["pre"] == kv[1][0]["pre"] else 1e9)[:0]: pass


# ------------------------------------------------------------------ HT: high-threshold 'safe' UD (T .57/.59) tiers vs the T.55 primary (task 5 follow-up of the SAFE frontier)
def stage_HT():
    rawu, _ = prep(False, False); finish_prep(); G = R6.GDAYS; nonpo = M["nonpo"]
    tee("R12|PREREG HT (frozen after SAFE showed UD 2P at T.57-.61 positive in both seasons; the T grid .57/.59 was visible in R10 as UDBR T.57 +25.9): sources in priority order B59,H59,B57,H57,B55,H55 where B(T)=UDBR sets at threshold T (2Px2 RK5 + 4Fx1 RK3, key sr), H(T)=UDHR sets (key rav_hand_shr); compositions = tiers of these (high T first, T.55 as filler) at caps P3L2G6 and P4L3G8; paired vs the T.55 primary (B55+H55); placebo = outcome shuffle (3 seeds) of B59 and B57; walk-forward monthly qualification, void-aware, placeable-rank board. Plateau rule: T.57 and T.59 must both be positive in both seasons.")
    ds = "ud_rank"; C = collections.OrderedDict()
    for T in (.59, .57, .55):
        t = int(round(T * 100)); C[f"B{t}"] = (ds, R9.udb_sets(T, "sr"), "chain", "UD"); C[f"H{t}"] = (ds, R9.udb_sets(T, "rav_hand_shr"), "chain", "UD")
    C["B61"] = (ds, R9.udb_sets(.61, "sr"), "chain", "UD")
    C["G59"] = (ds, [S_(2, "P", 3, .59, 5, "sr", "none", "hi")], "chain", "UD"); C["G57"] = (ds, [S_(2, "P", 3, .57, 5, "sr", "none", "hi")], "chain", "UD")
    order = list(C); names = order[:6] if LIMIT else order
    res = R8.par8([mk8(k, C[k][0], C[k][1], C[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    slips = collect12(byn, {k: C[k] for k in names if k in byn}, order)
    for k in names:
        if k not in byn: continue
        P, S = pnl(byn[k]["recs"], len(C[k][1]), "UD"); p, s = P.sum(0), S.sum(0); r = full(p, s, k, "HTSRC")
        if r: tee("R12|HTSRC " + line(r, f"{k} alone (own chain)") + f" | both seasons {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'}")
    comps = collections.OrderedDict([("T.55 primary (B55+H55)", ["B55", "H55"]), ("T.57 (B57+H57)", ["B57", "H57"]), ("T.59 (B59+H59)", ["B59", "H59"]), ("T.61 B61 alone", ["B61"]),
                                     ("tier .59 then .57", ["B59", "H59", "B57", "H57"]), ("tier .59 then .55 filler", ["B59", "H59", "B55", "H55"]), ("tier .57 then .55 filler", ["B57", "H57", "B55", "H55"]),
                                     ("tier .59/.57/.55", ["B59", "H59", "B57", "H57", "B55", "H55"]), ("G59 2Px3 only", ["G59"]), ("G57 2Px3 only", ["G57"]), ("G59 + B59 + H59", ["G59", "B59", "H59"])])
    for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
        base = None
        for cn, srcs in comps.items():
            if not all(x in byn for x in srcs): continue
            kept = [k_ for k_ in cap_select(slips, set(srcs), cap) if nonpo[k_["di"]]]; p, s = arr_from(kept)
            if s.sum() < 20: continue
            r = full(p, s, f"{cn} {capn}", "HT")
            if base is None and cn.startswith("T.55 primary"): base = (p, s)
            pl = (" | " + pair_line("vs T.55 primary", base[0], base[1], p, s)) if base is not None and not cn.startswith("T.55 primary") else ""
            tee("R12|HT " + line(r, f"{cn} {capn}") + pl + f" | both seasons {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} | pre-12-09 {fx(r['pre'])} HO {fx(r['ho'])}")
            if capn == "P3L2G6": R11.dd_table(f"{cn} {capn}", p, s); save_series("HT_" + cn.replace(" ", "_").replace("+", "p") + "_" + capn, p, s)
            lat = quick(p, s)
    # daily-stake guide: DD p95 hc vs stake for the best tier
    # placebo
    items = [(k, C[k][1], "chain", "UD") for k in ("B59", "B57", "B55") if k in byn]
    R11.PB["raw"] = rawu; R11.PB["items"] = items
    if NPB > 0 and items:
        from multiprocessing import Pool
        with Pool(min(R8.PROCS, 3)) as pl: outs = pl.map(R11.pb11, list(range(1, NPB + 1)))
        for j, it in enumerate(items):
            vals = [o[j] for o in outs if o and o[j] is not None]
            P, S = pnl(byn[it[0]]["recs"], len(it[1]), "UD"); real = quick(P.sum(0), S.sum(0))["roi"]
            if vals: tee(f"R12|HTPLACEBO {it[0]}: real {real:+.1f} | shuffle n {len(vals)} mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} max {np.max(vals):+.1f} | real above all placebos: {'YES' if real > np.max(vals) else 'NO'}")


STAGES = {"XAPP": stage_XAPP, "IND": stage_IND, "HT": stage_HT, "ALT": stage_ALT, "RCK": stage_RCK, "SAFE": stage_SAFE}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R12|START stage {STG12} run {RUN12} DEND {R6.DEND} procs {R8.PROCS} limit {LIMIT} npb {NPB}")
    STAGES[STG12](); tee(f"R12|DONE stage {STG12} in {time.time()-t0:.0f}s")
