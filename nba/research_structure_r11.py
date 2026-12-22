#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 11 (front: slip strategy and structure), 2026-12-22.
Engine = R10/R9/R8/R7/R6 machinery (strict monthly as-of qualification n>=60, real voids, exact-void evaluator, chain/indep pools, outcome-shuffle placebos, legs_graded_live unioned).
Window Jan 1 - Dec 21 2026, playoffs 04-14..06-30 skipped, H1 = 25/26, H2 = 26/27, hold-out 12-10..12-21, variant M (monthly qualification snapshot, R9/R10-comparable).
PRE-REGISTERED (before any run, see log): fixed priority order of sources, fixed cap ladder, target selection = first (n_sources ascending, caps ascending) cell whose spd >= 0.95*target.
Stages (env STG11): VOL (task 1 volume ladder + task 2 Under-only composition + task 4 sequencing) | PPX (task 3 PP Under-only 2-6 picks Power/Flex) | SLF (task 3 Sleeper/Fliff Under-only, payout scale .7-1.1)
Env: STG11 RUN11 PROCS LIMIT NPB
Writes only nba_research.x_structure_r11_lines / x_structure_r11_cells / x_structure_r11_series."""
import os, sys, collections, math, time, json, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r10 as R10
R9, R8, R7, R6 = R10.R9, R10.R8, R10.R7, R10.R6
S_, mk8, pnl, met8 = R8.S_, R8.mk8, R8.pnl, R8.met8
M = R10.M
STG11 = os.environ.get("STG11", "VOL"); RUN11 = os.environ.get("RUN11", "r11"); LIMIT = int(os.environ.get("LIMIT", "0")); NPB = int(os.environ.get("NPB", "3"))
_wc = None


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r11_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r11_lines(run,stage,line) values (%s,%s,%s)", (RUN11, STG11, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r11_cells(run text, stage text, name text, variant text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, variant, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r11_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN11, stage, name, variant, r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r11_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r11_series where run=%s and name=%s", (RUN11, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r11_series values (%s,%s,%s,%s,%s)", [(RUN11, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R10, R9, R8, R7, R6): m_.tee = tee
R10.save_series = save_series; R9.save_series = save_series; R8.save_series = save_series; R7.save_series = save_series
R10.save_cells = lambda rows: None; R9.save_cells = lambda rows: None
fx = lambda z: "na" if z != z else "%+.1f" % z


# ------------------------------------------------------------------ helpers
def drought(p, s, mask):
    """longest stretch in calendar days below the equity high-water mark (bet days of the mask), incl. an unfinished one"""
    G = R6.GDAYS; idx = np.where(mask & (s > 0))[0]
    if len(idx) == 0: return 0
    cs = np.cumsum(p[idx]); hw = np.maximum.accumulate(np.maximum(cs, 0)); last = G[idx[0]]; mx = 0
    for c_, h_, i in zip(cs, hw, idx):
        if c_ >= h_ - 1e-12: last = G[i]
        else: mx = max(mx, (G[i] - last).days)
    return int(mx)


def full(p, s, label="", stage="X", save=False, extra=""):
    r = R10.describe(stage, label, "M", p, s, save=False, quiet=True)
    if r is None: return None
    r["drought"] = drought(p, s, M["nonpo"])
    if save: save_cell(stage, label, "M", r, extra)
    return r


def line(r, label):
    return (f"{label}: spd {r['spd']:.2f} slips {r['nsl']} | ROI {fx(r['roi'])} (defl {fx(r['defl'])}) boot90 [{fx(r['lo'])},{fx(r['hi'])}] | 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} (n {r['ho_n']}) | "
            f"lose {r['lose']:.0f}% run {r['run']} drought {r['drought']}d dd {r['dd']:.1f}u(1u)")


def dd_table(label, p, s):
    out = {}
    for st in (.1, .2, .3):
        a = R9.mc2(p, s, M["nonpo"], st, 0.0); b = R9.mc2(p, s, M["nonpo"], st, .08); out[st] = (a, b)
    tee(f"R11|DD {label}: " + " | ".join(f"@{st:.1f}u DD p95 raw/hc {a['dd95']:.1f}/{b['dd95']:.1f}u drought95 {a['dr95']:.0f}/{b['dr95']:.0f}d lose-run95 {a['ls95']:.0f} P(100d<0) {100*a['pneg']:.0f}/{100*b['pneg']:.0f}%" for st, (a, b) in out.items()))
    return out


def arr_from(kept):
    G = R6.GDAYS; P = np.zeros(len(G)); S = np.zeros(len(G))
    for k_ in kept: P[k_["di"]] += k_["pr"]; S[k_["di"]] += 1
    return P, S


def collect(res_by_name, C, order):
    """per-slip records with day index, priority (source order, then build sequence), exact-void profit, legs, game ids"""
    G = R6.GDAYS; out = []
    for k, v in C.items():
        r = res_by_name.get(k)
        if r is None: continue
        price = v[3]; seq = collections.Counter()
        for rr in r["recs"]:
            di = rr[0]; d = G[di]; legs = rr[9]; seq[di] += 1
            out.append(dict(di=di, d=str(d), set=k, prio=order.index(k), seq=seq[di], pr=R8.rec_pr(price, rr), legs=legs, over=any(l[2] == "Over" for l in legs),
                            game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    return out


def cap_select(slips, srcs, cap):
    """greedy by (priority, sequence) per day under exposure caps: player, leg reuse (pid,prop,side), game, team; identical leg sets deduped"""
    pcap, lcap, gcap = cap; tcap = int(math.ceil(.6 * gcap)); byday = collections.defaultdict(list)
    for k_ in slips:
        if k_["set"] in srcs: byday[k_["di"]].append(k_)
    kept = []
    for di in sorted(byday):
        pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter(); tc = collections.Counter(); seen = set()
        for k_ in sorted(byday[di], key=lambda x: (x["prio"], x["seq"])):
            pids = [l[0] for l in k_["legs"]]; lk = [(l[0], l[1], l[2]) for l in k_["legs"]]; gm = set(k_["game"]); tm = [l[4] for l in k_["legs"]]
            sig = tuple(sorted(lk))
            if sig in seen: continue
            if any(pc[x] + 1 > pcap for x in pids) or any(lc[x] + 1 > lcap for x in lk) or any(gc[x] + 1 > gcap for x in gm) or any(tc[x] + 1 > tcap for x in set(tm)): continue
            seen.add(sig)
            for x in pids: pc[x] += 1
            for x in lk: lc[x] += 1
            for x in gm: gc[x] += 1
            for x in set(tm): tc[x] += 1
            kept.append(k_)
    return kept


def asof_veto(slips, srcs, suffix="v", minn=40):
    """AS-OF Over veto: a slip containing an Over leg is dropped on day t if the Over-containing slips of the same sources over days < t have n>=minn and ROI<0.
    uses only prior-day information (no hindsight): returns renamed slips (set + suffix)"""
    byday = collections.defaultdict(list)
    for k_ in slips:
        if k_["set"] in srcs: byday[k_["di"]].append(k_)
    n = 0; tot = 0.0; out = []
    for di in sorted(byday):
        veto = n >= minn and tot < 0
        for k_ in byday[di]:
            if k_["over"] and veto: continue
            out.append(dict(k_, set=k_["set"] + suffix))
        for k_ in byday[di]:
            if k_["over"]: n += 1; tot += k_["pr"]
    return out


# ------------------------------------------------------------------ sources
CAPS = [("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8)), ("P5L4G10", (5, 4, 10)), ("P6L5G12", (6, 5, 12)), ("P8L6G16", (8, 6, 16)), ("P10L8G20", (10, 8, 20))]
TARGETS = (5, 6, 8, 10, 12, 15, 20)


def sources():
    Uex = R9.reg_excl(None, "Under", ["regular", "lower_payout"]); exTh = R10.exfam(["threes_made"], "both", ["regular", "lower_payout"]); exDfU = R10.exfam(["steals", "blocks", "stocks"], "Under", ["regular", "lower_payout"])
    ds = "ud_rank"; C = collections.OrderedDict()
    C["UDBR"] = (ds, R9.udb_sets(.55, "sr"), "chain", "UD")
    C["UDHR"] = (ds, R9.udb_sets(.55, "rav_hand_shr"), "chain", "UD")
    C["U4sr"] = (ds, [S_(4, "F", 3, .54, 4, "sr", "none", Uex)], "chain", "UD")
    C["U2sr"] = (ds, [S_(2, "P", 4, .54, 5, "sr", "none", Uex)], "chain", "UD")
    C["U4h"] = (ds, [S_(4, "F", 3, .54, 4, "rav_hand_shr", "none", Uex)], "chain", "UD")
    C["U2h"] = (ds, [S_(2, "P", 4, .54, 5, "rav_hand_shr", "none", Uex)], "chain", "UD")
    C["X4F2"] = (ds, [S_(4, "F", 2, .54, 3, "sr", "none", "hi")], "chain", "UD")
    C["U4L"] = (ds, [S_(4, "F", 4, .52, 6, "sr", "none", Uex)], "chain", "UD")
    C["U2L"] = (ds, [S_(2, "P", 6, .52, 6, "sr", "none", Uex)], "chain", "UD")
    C["FAMth"] = (ds, [S_(2, "P", 2, .55, 5, "sr", "none", exTh)], "chain", "UD")
    C["FAMdf"] = (ds, [S_(3, "F", 1, .53, 4, "sr", "none", exDfU)], "chain", "UD")
    C["UW4"] = (ds, [S_(4, "F", 6, .52, 7, "sr", "none", Uex)], "chain", "UD")
    C["UW2"] = (ds, [S_(2, "P", 10, .52, 7, "sr", "none", Uex)], "chain", "UD")
    C["UWW4"] = (ds, [S_(4, "F", 8, .50, 7, "sr", "none", Uex)], "chain", "UD")
    C["UWW2"] = (ds, [S_(2, "P", 14, .50, 7, "sr", "none", Uex)], "chain", "UD")
    CTRL = collections.OrderedDict()   # mixed-side controls (Over allowed) for task 2
    CTRL["M2sr"] = (ds, [S_(2, "P", 4, .54, 5, "sr", "none", "hi")], "chain", "UD")
    CTRL["M4sr"] = (ds, [S_(4, "F", 3, .54, 4, "sr", "none", "hi")], "chain", "UD")
    return C, CTRL


def quick(p, s):
    m = M["nonpo"] & (s > 0); n = float(s[m].sum())
    if n == 0: return None
    h1 = float(s[M["H1"]].sum()); h2 = float(s[M["H2"]].sum())
    return dict(spd=n / m.sum(), nsl=int(n), roi=100 * float(p[m].sum()) / n, h1=100 * float(p[M["H1"]].sum()) / h1 if h1 else float("nan"), h2=100 * float(p[M["H2"]].sum()) / h2 if h2 else float("nan"))


def stage_VOL():
    rawu, _ = R10.setup_core(ud_only=True)
    R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank"); R7.set_days(); R10.make_masks(); G = R6.GDAYS
    tee("R11|PREREG sources in fixed priority order UDBR,UDHR,U4sr,U2sr,U4h,U2h,X4F2,U4L,U2L,FAMth,FAMdf,UW4,UW2,UWW4,UWW2 (U* = Under-only regular+lower_payout legs, chained, <=1 shared player, cap 2/player/day); caps ladder P3L2G6,P4L3G8,P5L4G10,P6L5G12,P8L6G16,P10L8G20 (+team cap ceil(.6*G), identical leg-sets deduped); target pick = first (k sources asc, caps asc) with spd>=.95*target; Under-only choice is a HINDSIGHT choice from ROI r7, controlled by mixed-side M2sr/M4sr and an as-of Over veto; variant M (monthly as-of qualification); playoffs skipped; void-aware exact evaluator; placeable-rank universe; 1u/slip, deflation = 8 pts")
    tee(f"R11|VOL days {len(G)} ({G[0]}..{G[-1]}) regular {int(M['nonpo'].sum())} H1 {int(M['H1'].sum())} H2 {int(M['H2'].sum())} HO {int(M['HO'].sum())}")
    C, CTRL = sources(); ALL = collections.OrderedDict(list(C.items()) + list(CTRL.items())); order = list(ALL)
    names = list(ALL)
    if LIMIT: names = names[:LIMIT] + [k for k in ("M2sr", "M4sr") if k not in names[:LIMIT]]
    res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    slips = collect(byn, {k: ALL[k] for k in names if k in byn}, order)
    avail = [k for k in C if k in byn]
    tee(f"R11|VOL sources built: " + ", ".join(f"{k}:{sum(1 for x in slips if x['set']==k)}" for k in avail + [k for k in CTRL if k in byn]))
    # source-alone rows (no cap, own chain): evidence per source
    for k in avail + [k for k in CTRL if k in byn]:
        P, S = pnl(byn[k]["recs"], len(ALL[k][1]), "UD"); p, s = P.sum(0), S.sum(0); r = full(p, s, k, "SRC", save=True)
        if r: tee("R11|SRC " + line(r, k))
    primary = cap_select(slips, {"UDBR", "UDHR"}, (3, 2, 6)); pp, ps = arr_from(primary); rp = full(pp, ps, "UDBR+UDHR P3L2G6", "LADDER", save=True)
    tee("R11|PRIMARY " + line(rp, "UDBR+UDHR P3L2G6 (R10 primary reproduced; R10: spd 3.50 ROI +18.2 25/26 +19.3 26/27 +16.1)"))
    # ---------------- TASK 1: volume ladder grid
    grid = {}
    for k in range(2, len(avail) + 1):
        src = set(avail[:k])
        for cn, cap in CAPS:
            kept = cap_select(slips, src, cap); p, s = arr_from(kept); q = quick(p, s)
            if q: grid[(k, cn)] = (q, kept)
    tee("R11|GRID (n sources in priority order [" + ",".join(avail) + "]) x caps: k cap spd ROI 25/26 26/27")
    for (k, cn), (q, _) in sorted(grid.items(), key=lambda t: (t[0][0], [c[0] for c in CAPS].index(t[0][1]))):
        tee(f"R11|GRID k={k} +{avail[k-1]} {cn}: spd {q['spd']:.2f} slips {q['nsl']} ROI {fx(q['roi'])} 25/26 {fx(q['h1'])} 26/27 {fx(q['h2'])}{'  <-- non-positive season' if (q['h1'] != q['h1'] or q['h2'] != q['h2'] or q['h1'] <= 0 or q['h2'] <= 0) else ''}")
    sel = {}
    for T in TARGETS:
        for k in range(2, len(avail) + 1):
            hit = [(cn, grid[(k, cn)]) for cn, _ in CAPS if (k, cn) in grid and grid[(k, cn)][0]["spd"] >= .95 * T]
            if hit: sel[T] = (k, hit[0][0], hit[0][1][1]); break
        if T not in sel: tee(f"R11|LADDER target {T}/day: NOT REACHABLE with the 13 pre-registered sources and caps up to P10L8G20 (max spd {max(v[0]['spd'] for v in grid.values()):.2f})")
    for T, (k, cn, kept) in sel.items():
        p, s = arr_from(kept); r = full(p, s, f"LAD{T}", "LADDER", save=True, extra=f"k={k} caps={cn} src={avail[:k]}")
        pr = R6.paired(pp, ps, p, s, M["nonpo"])
        tee(f"R11|LADDER target {T}/day -> k={k} (+{avail[k-1]}) caps {cn}: " + line(r, f"LAD{T}") + f" | paired vs primary dROI {pr['d_roi']:+.1f} [{pr['lo']:+.1f},{pr['hi']:+.1f}] P>0 {pr['p']:.2f}; dProfit/day {pr['d_pd']:+.3f}u [{pr['pd_lo']:+.3f},{pr['pd_hi']:+.3f}] | positive both seasons: {'YES' if r['h1'] > 0 and r['h2'] > 0 else 'NO'}")
        dd_table(f"LAD{T}", p, s); save_series(f"LAD{T}", p, s)
    # ---------------- TASK 2: Under-only UD2/UD4 on top of UDBR/UDHR vs mixed-side controls vs as-of veto
    mixed = [x for x in slips if x["set"] in ("M2sr", "M4sr")]; veto = asof_veto(mixed, {"M2sr", "M4sr"}, "v"); slips2 = slips + veto
    base = {"UDBR", "UDHR"}
    variants = {"+U2sr+U4sr (Under-only)": base | {"U2sr", "U4sr"}, "+U2sr+U4sr+U2h+U4h": base | {"U2sr", "U4sr", "U2h", "U4h"}, "+M2sr+M4sr (mixed sides)": base | {"M2sr", "M4sr"},
                "+M2sr+M4sr as-of Over veto": base | {"M2srv", "M4srv"}, "Under-only alone U2sr+U4sr": {"U2sr", "U4sr"}, "mixed alone M2sr+M4sr": {"M2sr", "M4sr"}, "UDBR+UDHR+U4sr only": base | {"U4sr"}, "UDBR+UDHR+U2sr only": base | {"U2sr"}}
    ordx = {n: i for i, n in enumerate(order)}
    for x in slips2:
        if x["set"].endswith("v") and x["set"][:-1] in ordx: x["prio"] = ordx[x["set"][:-1]]
    nover = sum(1 for x in mixed if x["over"]); nvet = len(mixed) - len(veto)
    tee(f"R11|TASK2 mixed-side controls: {len(mixed)} slips, {nover} contain an Over leg; as-of Over veto dropped {nvet} slips; Over-containing slips ROI {100*sum(x['pr'] for x in mixed if x['over'])/max(1,nover):+.1f} vs Under-only-legs slips {100*sum(x['pr'] for x in mixed if not x['over'])/max(1,len(mixed)-nover):+.1f}")
    for capn, cap in (("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))):
        pc = cap_select(slips2, base, cap); p0, s0 = arr_from(pc)
        for nme, srcs in variants.items():
            kept = cap_select(slips2, srcs, cap); p, s = arr_from(kept)
            if s.sum() < 5: continue
            r = full(p, s, f"{nme} {capn}", "TASK2", save=True); pr = R6.paired(p0, s0, p, s, M["nonpo"])
            tee("R11|TASK2 " + line(r, f"{nme} {capn}") + f" | paired vs UDBR+UDHR same caps dROI {pr['d_roi']:+.1f} [{pr['lo']:+.1f},{pr['hi']:+.1f}] P>0 {pr['p']:.2f} | both seasons {'POS' if r['h1'] > 0 and r['h2'] > 0 else 'NOT-POS'}")
            if nme.startswith("+U2sr+U4sr (") or nme.startswith("+M2sr+M4sr as"): save_series(f"T2_{nme.split(' ')[0]}_{capn}", p, s)
    # placebo (outcome shuffle, whole pipeline) for the two Under-only sources
    items = [("U2sr", ALL["U2sr"][1], "chain", "UD"), ("U4sr", ALL["U4sr"][1], "chain", "UD"), ("UDBR", ALL["UDBR"][1], "chain", "UD")]
    items = [i for i in items if i[0] in byn]; PB["raw"] = rawu; PB["items"] = items
    if NPB > 0 and items:
        from multiprocessing import Pool
        with Pool(min(R8.PROCS, 3)) as pl: outs = pl.map(pb11, list(range(1, NPB + 1)))
        for j, it in enumerate(items):
            vals = [o[j] for o in outs if o and o[j] is not None]
            P, S = pnl(byn[it[0]]["recs"], len(it[1]), "UD"); real = quick(P.sum(0), S.sum(0))["roi"]
            if vals: tee(f"R11|PLACEBO {it[0]}: real {real:+.1f} | shuffle n {len(vals)} mean {np.mean(vals):+.1f} sd {np.std(vals):.1f} max {np.max(vals):+.1f} | real above all placebos: {'YES' if real > np.max(vals) else 'NO'}")
    # ---------------- TASK 4: sequencing on primary and on ladder cells 8 and 12
    for lab, kept in (("primary 3.5/day", primary),) + tuple((f"LAD{T}", sel[T][2]) for T in (8, 12) if T in sel):
        seq_tests(lab, kept)


PB = {"raw": None, "items": []}


def pb11(seed):
    try:
        R8.build_ds8(f"pb{seed}", PB["raw"], "r5hre", True, "rank", shuffle=seed); R7.set_days(); out = []
        for nme, sets, mode, price in PB["items"]:
            r = R8.eval8(mk8(nme, f"pb{seed}", sets, mode)); P, S = pnl(r["recs"], len(sets), price); p, s = P.sum(0), S.sum(0); m = s * M["nonpo"]
            out.append(100 * float((p * M["nonpo"]).sum()) / max(float(m.sum()), 1e-9) if m.sum() >= 10 else None)
        R6.DS.pop(f"pb{seed}", None); R6.PC.clear(); return out
    except Exception as e:
        import traceback; print("PBERR", seed, repr(e), traceback.format_exc()[-600:], flush=True); return None


# ------------------------------------------------------------------ SEQ: ordering under a daily slip budget and early stop (stake 1u per slip)
def seq_arrays(kept, mode, rng, ncap=None, lstop=None):
    G = R6.GDAYS; P = np.zeros(len(G)); S = np.zeros(len(G)); byday = collections.defaultdict(list)
    for k_ in kept: byday[k_["di"]].append(k_)
    for di, L in byday.items():
        L = sorted(L, key=lambda x: (x["prio"], x["seq"]))
        if mode == "worst": L = L[::-1]
        elif mode == "rand": L = [L[i] for i in rng.permutation(len(L))]
        if ncap: L = L[:ncap]
        loss = 0
        for k_ in L:
            P[di] += k_["pr"]; S[di] += 1
            if k_["pr"] < 0:
                loss += 1
                if lstop and loss >= lstop: break
    return P, S


def seq_tests(label, kept, NR=30):
    rng = np.random.default_rng(7); p0, s0 = arr_from(kept); b = quick(p0, s0); m0 = met8(p0, s0, M["all"])
    tee(f"R11|SEQ {label}: baseline (no cap, no stop) spd {b['spd']:.2f} slips {b['nsl']} ROI {fx(b['roi'])} lose {m0['lose']:.0f}% run {int(m0['run'])} dd {m0['dd']:.1f}u drought {drought(p0, s0, M['nonpo'])}d")
    for N in (2, 3, 4, 5, 6, 8):
        if N >= b["spd"] * 1.6: continue
        rows = {}
        for md in ("best", "worst"):
            p, s = seq_arrays(kept, md, rng, ncap=N); rows[md] = (p, s)
        rr = [seq_arrays(kept, "rand", rng, ncap=N) for _ in range(NR)]
        def st(p, s):
            q = quick(p, s); m = met8(p, s, M["all"]); return q["roi"], m["dd"], m["lose"], int(m["run"]), q["spd"], q["h1"], q["h2"]
        sb, sw = st(*rows["best"]), st(*rows["worst"]); sr_ = np.array([st(*x) for x in rr])
        pbest = float(np.mean([sb[0] > x for x in sr_[:, 0]]))
        pr = R6.paired(rows["worst"][0], rows["worst"][1], rows["best"][0], rows["best"][1], M["nonpo"])
        tee(f"R11|SEQCAP {label} N<={N}/day: best-first ROI {sb[0]:+.1f} (25/26 {fx(sb[5])} 26/27 {fx(sb[6])}) dd {sb[1]:.1f}u lose {sb[2]:.0f}% run {sb[3]} spd {sb[4]:.2f} | worst-first ROI {sw[0]:+.1f} dd {sw[1]:.1f}u | random mean ROI {sr_[:,0].mean():+.1f} sd {sr_[:,0].std():.1f} dd {sr_[:,1].mean():.1f}u lose {sr_[:,2].mean():.0f}% | best beats {100*pbest:.0f}% of random orders | best minus worst dROI {pr['d_roi']:+.1f} [{pr['lo']:+.1f},{pr['hi']:+.1f}] | vs no-cap ROI {sb[0]-b['roi']:+.1f}, dd {sb[1]-m0['dd']:+.1f}u")
    byd = collections.defaultdict(list)
    for k_ in kept: byd[k_["di"]].append(k_)
    aa = [0, 0, 0, 0]
    for L_ in byd.values():
        L_ = sorted(L_, key=lambda x: (x["prio"], x["seq"]))
        for a_, b_ in zip(L_[:-1], L_[1:]): aa[(0 if a_["pr"] > 0 else 1) * 2 + (0 if b_["pr"] > 0 else 1)] += 1
    tee(f"R11|SEQDEP {label}: consecutive same-day slips: P(next profitable | prev profitable) {aa[0]/max(1,aa[0]+aa[1]):.3f} vs P(next profitable | prev losing) {aa[2]/max(1,aa[2]+aa[3]):.3f} (n {aa[0]+aa[1]} / {aa[2]+aa[3]}); the early-stop gain below exists only through this same-night dependence")
    shuf = [dict(k_) for k_ in kept]; prs = np.array([k_["pr"] for k_ in shuf]); prng = np.random.default_rng(3)
    for L in (1, 2, 3, 4):
        gains = []
        for _ in range(10):
            pm = prng.permutation(prs)
            for k_, v_ in zip(shuf, pm): k_["pr"] = float(v_)
            ps_, ss_ = arr_from(shuf); pst, sst = seq_arrays(shuf, "best", rng, lstop=L); gains.append(quick(pst, sst)["roi"] - quick(ps_, ss_)["roi"])
        tee(f"R11|SEQPLACEBO {label} stop after {L}: slip outcomes shuffled across days (breaks same-night dependence) dROI mean {np.mean(gains):+.1f} sd {np.std(gains):.1f}")
    for L in (1, 2, 3, 4):
        pb_, sb_ = seq_arrays(kept, "best", rng, lstop=L); qb = quick(pb_, sb_); mb = met8(pb_, sb_, M["all"])
        rr = [seq_arrays(kept, "rand", rng, lstop=L) for _ in range(NR)]
        qs = np.array([[quick(p, s)["roi"], met8(p, s, M["all"])["dd"], met8(p, s, M["all"])["lose"], quick(p, s)["spd"]] for p, s in rr])
        pr = R6.paired(p0, s0, pb_, sb_, M["nonpo"])
        tee(f"R11|SEQSTOP {label} stop after {L} loss(es)/day: best-first spd {qb['spd']:.2f} slips {qb['nsl']} ROI {fx(qb['roi'])} (25/26 {fx(qb['h1'])} 26/27 {fx(qb['h2'])}) dd {mb['dd']:.1f}u lose {mb['lose']:.0f}% run {int(mb['run'])} drought {drought(pb_, sb_, M['nonpo'])}d | random-order mean ROI {qs[:,0].mean():+.1f} dd {qs[:,1].mean():.1f}u spd {qs[:,3].mean():.2f} | paired vs no-stop dROI {pr['d_roi']:+.1f} [{pr['lo']:+.1f},{pr['hi']:+.1f}] dProfit/day {pr['d_pd']:+.3f}u [{pr['pd_lo']:+.3f},{pr['pd_hi']:+.3f}] | dd change {mb['dd']-m0['dd']:+.1f}u | CAVEAT: needs slips settled before the next is placed (same-night slips are not)")


# ------------------------------------------------------------------ PPX: PP Power/Flex 2-6 picks, Under-only regular standard lines
def stage_PPX():
    _, rawp = R10.setup_core()
    R8.build_ds8("pp_excl", rawp, "r5hre", True, "none"); R7.set_days(); R10.make_masks(); G = R6.GDAYS
    PUex = R9.reg_excl(None, "Under", ["regular"]); cfgs = []; meta = {}
    shapes = [(2, "P"), (3, "P"), (4, "P"), (5, "P"), (6, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")]
    for size, kind in shapes:
        for n in (1, 2, 3):
            for T in (.53, .55, .57, .59):
                for tag, ex in (("U", PUex), ("M", "none")):
                    nme = f"PP{tag} {size}{kind}x{n} T{T}"; cfgs.append(mk8(nme, "pp_excl", [S_(size, kind, n, T, 5, "hre", "b2", ex)], "indep"))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R11|PPX cfgs {len(cfgs)} (9 shapes x n1-3 x T.53-.59 x Under-only vs both sides), regular standard lines only, PP price tables")
    res = R8.par8(cfgs); rows = {}
    for c, r in res:
        P, S = pnl(r["recs"], 1, "PP"); p, s = P.sum(0), S.sum(0); d_ = full(p, s, c["name"], "PPX")
        if d_: rows[c["name"]] = (d_, p, s)
    def okp(d_): return d_ is not None and d_["strict_pre"] and d_["pre"] > 0
    for tag in ("U", "M"):
        tee(f"R11|PPXSUM side={'Under-only' if tag=='U' else 'both sides'}: per shape (cells with >=60 slips): n cells, mean ROI, positive in both seasons, strict+plateau count")
        for size, kind in shapes:
            L = [(nm, v[0]) for nm, v in rows.items() if nm.startswith(f"PP{tag} {size}{kind}x") and v[0]["nsl"] >= 60]
            if not L: tee(f"R11|PPXSUM {tag} {size}{kind}: no cell with >=60 slips"); continue
            both = [x for x in L if x[1]["h1"] > 0 and x[1]["h2"] > 0]
            tee(f"R11|PPXSUM {tag} {size}{kind}: cells {len(L)} mean ROI {np.mean([x[1]['roi'] for x in L]):+.1f} (H1 {np.nanmean([x[1]['h1'] for x in L]):+.1f} H2 {np.nanmean([x[1]['h2'] for x in L]):+.1f}) both-seasons-positive {len(both)}/{len(L)} spd mean {np.mean([x[1]['spd'] for x in L]):.2f} | best-by-pre: " +
                (lambda b: f"{b[0]} ROI {fx(b[1]['roi'])} 25/26 {fx(b[1]['h1'])} 26/27 {fx(b[1]['h2'])} HO {fx(b[1]['ho'])} (n {b[1]['ho_n']}) boot90 [{fx(b[1]['lo'])},{fx(b[1]['hi'])}]")(max(L, key=lambda x: x[1]['pre'] if x[1]['pre'] == x[1]['pre'] else -999)))
    # pre-registered selection: strict rule on data <=12-09, both seasons >0, >=60 slips, T plateau (a neighbour T also passes), then look at the hold-out
    import re
    sel = []
    for nm, (d_, p, s) in rows.items():
        if not okp(d_): continue
        T = float(re.search(r"T(0?\.\d+)", nm).group(1)); nb = [re.sub(r"T0?\.\d+", f"T{round(T+dd,2)}", nm) for dd in (-.02, .02)]
        pl = sum(1 for k in nb if k in rows and okp(rows[k][0])); d_["plateau"] = pl
        if pl >= 1: sel.append(nm)
    tee(f"R11|PPXSEL cells passing strict rule <=12-09 with a plateau neighbour: {len(sel)} of {len(rows)}")
    for nm in sorted(sel, key=lambda n: -rows[n][0]["pre"]):
        d_ = rows[nm][0]
        tee(f"R11|PPXSEL {nm}: " + line(d_, nm) + f" | pre-12-09 ROI {fx(d_['pre'])} plateau {d_['plateau']}/2")
    if sel:
        ho = [rows[n][0]["ho"] for n in sel if rows[n][0]["ho"] == rows[n][0]["ho"]]
        tee(f"R11|PPXHO selected {len(sel)}; positive in 12-10..12-21 hold-out {sum(1 for x in ho if x>0)}/{len(ho)}; mean hold-out ROI {np.mean(ho):+.1f}; all-cells mean hold-out ROI {np.nanmean([v[0]['ho'] for v in rows.values()]):+.1f}")
    tee("R11|PPXTAB owner table rows (builder-like cells T.57, n3 for F / n3 for P; Under-only vs both sides):")
    for size, kind in shapes:
        for tag in ("U", "M"):
            nm = f"PP{tag} {size}{kind}x3 T0.57"
            if nm in rows: tee("R11|PPXTAB " + line(rows[nm][0], nm))
    # placebo for the top 3 selected Under-only cells
    top = [n for n in sorted(sel, key=lambda n: -rows[n][0]["pre"]) if n.startswith("PPU")][:3]
    if top and NPB > 0:
        import re as _re
        PB["raw"] = rawp; items = []
        for n in top:
            m_ = _re.match(r"PPU (\d)([PF])x(\d) T(0?\.\d+)", n); items.append((n, [S_(int(m_.group(1)), m_.group(2), int(m_.group(3)), float(m_.group(4)), 5, "hre", "b2", PUex)], "indep", "PP"))
        PB["items"] = items
        from multiprocessing import Pool
        with Pool(min(R8.PROCS, 3)) as pl_: outs = pl_.map(pb11n, list(range(1, NPB + 1)))
        for j, it in enumerate(items):
            vals = [o[j] for o in outs if o and o[j] is not None]
            if vals: tee(f"R11|PPXPLACEBO {it[0]}: real {rows[it[0]][0]['roi']:+.1f} | shuffle n {len(vals)} mean {np.mean(vals):+.1f} max {np.max(vals):+.1f} (PP placebo sits far below zero: PP payout shape; uninformative on its own)")
    for nm in sel[:6]: save_series("PPX_" + nm.replace(" ", "_"), rows[nm][1], rows[nm][2])


def pb11n(seed):
    try:
        R8.build_ds8(f"pb{seed}", PB["raw"], "r5hre", True, "none", shuffle=seed); R7.set_days(); out = []
        for nme, sets, mode, price in PB["items"]:
            r = R8.eval8(mk8(nme, f"pb{seed}", sets, mode)); P, S = pnl(r["recs"], len(sets), price); p, s = P.sum(0), S.sum(0); m = s * M["nonpo"]
            out.append(100 * float((p * M["nonpo"]).sum()) / max(float(m.sum()), 1e-9) if m.sum() >= 10 else None)
        R6.DS.pop(f"pb{seed}", None); R6.PC.clear(); return out
    except Exception as e:
        import traceback; print("PBERR", seed, repr(e), traceback.format_exc()[-600:], flush=True); return None


# ------------------------------------------------------------------ SLF: Sleeper / Fliff Under-only derived sets, payout scale .7-1.1 (own-board days only: 26/27 only)
SCALES = (.7, .8, .9, 1.0, 1.1)


def stage_SLF():
    rawu, _ = R10.setup_core(exist=True, ud_only=True)
    R8.build_ds8("ud_excl", rawu, "r5hre", True, "none"); R7.set_days(); R10.make_masks(); G = R6.GDAYS
    R6.EXCL["nonregU"] = lambda b: b[2] != "regular" or b[0] != "Under"
    win = M["flag"]; cfgs = []
    shapes = [(2, "P"), (3, "P"), (4, "P"), (3, "F"), (4, "F"), (5, "F")]
    for app in ("sleeper", "fliff"):
        for size, kind in shapes:
            for n in (1, 2):
                for T in (.53, .55, .57):
                    for RK in (3, 5):
                        for tag, ex in (("U", "nonregU"), ("M", "nonreg")): cfgs.append(mk8(f"{app}|{tag}|{size}{kind}x{n}|T{T}|RK{RK}", "ud_excl", [S_(size, kind, n, T, RK, "sr", "b2", ex)], "indep", ex=app))
    if LIMIT: cfgs = cfgs[::max(1, len(cfgs) // LIMIT)][:LIMIT]
    tee(f"R11|SLF cfgs {len(cfgs)} (own-board days >= 2026-10-20 only; 25/26 UNTESTABLE; Sleeper table = support-page table (LOW confidence), Fliff = PP Flex proxy)")
    res = R8.par8(cfgs); rows = []
    for c, r in sorted(res, key=lambda t: t[0]["name"]):
        app, tag, st, T, RK = c["name"].split("|"); size = int(st[0]); kind = st[1]
        for pricing in (("table", "ownmult") if app == "sleeper" else ("PPproxy",)):
            for sc in SCALES:
                p = np.zeros(len(G)); s = np.zeros(len(G))
                for rr in r["recs"]:
                    _, si, sz, kd, won, void, mm, own, side, _l = rr
                    if not win[rr[0]] or any(o is None for o in own): continue
                    na = sum(1 for v in void if not v)
                    net = R9.sl_net(kd, sz, won, void, own, pricing == "ownmult") if app == "sleeper" else R8.rec_pr("PP", rr)
                    if na >= 2: net = (net + 1.0) * sc - 1.0
                    p[rr[0]] += net; s[rr[0]] += 1
                ns = int(s.sum())
                if ns >= 15: rows.append((app, tag, st, T, RK, pricing, sc, ns, 100 * p.sum() / ns, p, s))
    for app in ("sleeper", "fliff"):
        for st in ("2Px1", "3Px1", "4Px1", "3Fx1", "4Fx1", "5Fx1", "2Px2", "3Px2", "4Px2", "3Fx2", "4Fx2", "5Fx2"):
            for pricing in sorted(set(x[5] for x in rows if x[0] == app)):
                for tag in ("U", "M"):
                    L = [x for x in rows if x[0] == app and x[1] == tag and x[2] == st and x[5] == pricing]
                    if not L: continue
                    parts = []
                    for sc in SCALES:
                        Ls = [x for x in L if x[6] == sc]
                        if Ls: parts.append(f"x{sc}: mean {np.mean([x[8] for x in Ls]):+.1f} pos {sum(1 for x in Ls if x[8]>0)}/{len(Ls)}")
                    b = [x for x in L if x[6] == 1.0 and x[3] == "T.55" or (x[6] == 1.0 and x[3] == ".55")]
                    tee(f"R11|SLFTAB {app} {st} {'Under-only' if tag=='U' else 'both sides'} [{pricing}] cells {len(L)//len(SCALES)} mean slips {np.mean([x[7] for x in L]):.0f}: " + " | ".join(parts))
    # builder-like cell detail incl. hold-out and break-even scale
    tee("R11|SLFCELL builder-like cells (T.55 RK5 x1), per payout scale, with hold-out 12-10..21 and break-even scale k* = 1/(1+ROI@1.0):")
    for x in rows:
        app, tag, st, T, RK, pricing, sc, ns, roi, p, s = x
        if sc != 1.0 or T not in ("T.55", "T0.55") or RK != "RK5" or not st.endswith("x1"): continue
        ho = R10.segroi(p, s, M["HO"]); ks = 1 / (1 + roi / 100) if roi > -99 else float("nan")
        scs = " / ".join(f"{100*(((1+roi/100))*k-1):+.0f}" for k in SCALES)
        tee(f"R11|SLFCELL {app} {'Under' if tag=='U' else 'both'} {st} [{pricing}] n {ns} ROI@1.0 {roi:+.1f} | ROI at scale .7/.8/.9/1.0/1.1 ~ {scs} (linear in win payout) | break-even scale {ks:.2f} | HO {fx(ho[0])} (n {ho[1]}) | lose {100*np.mean(p[s>0] < 0):.0f}%")


STAGES = {"VOL": stage_VOL, "PPX": stage_PPX, "SLF": stage_SLF}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R11|START stage {STG11} run {RUN11} DEND {R6.DEND} procs {R8.PROCS} limit {LIMIT} npb {NPB}")
    STAGES[STG11](); tee(f"R11|DONE stage {STG11} in {time.time()-t0:.0f}s")
