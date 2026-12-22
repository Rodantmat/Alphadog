#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 13 (front: slip strategy and structure), 2026-12-22.
Engine = R12/R11/R10/R9/R8/R7/R6 machinery (strict monthly as-of qualification n>=60, real voids, exact-void evaluator, placeable-rank board, outcome-shuffle placebos).
Window Jan 1 - Dec 21 2026, playoffs skipped, H1 = 25/26, H2 = 26/27, hold-out 12-10..12-21, 1u/slip (tier weights = stake multiples of the core unit), deflated = raw - 8 pts, paired CIs = 7-day block bootstrap.
Stages (env STG13):
  PLAT  task 1 : threshold plateau T .55-.62 (.01 steps) for UD 2P Standard / 3F / 4F / 5F Flex x RK 3-6 x caps P3L2G6, P4L3G8 + the B/H composite; smoothness/spike stats; nested as-of choice of T
  PLB   task 1 : placebo (outcome shuffle) of the T surface and of the nested selection
  TIER  tasks 2+5 : core(high T) + lower-T fillers at stake weights and fill modes; frontier ROI / spd / drought / run / DD p95; PP 4F/5F T.57 combination; owner table inputs
  DEPTH task 3 : pool-depth-aware threshold (lower T on thin days) vs fixed T
Env: STG13 RUN13 PROCS LIMIT NPB
Writes only nba_research.x_structure_r13_lines / x_structure_r13_cells / x_structure_r13_series."""
import os, sys, collections, math, time, json, itertools, datetime as dt
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r12 as R12
R11 = R12.R11; R10 = R11.R10
R9, R8, R7, R6 = R10.R9, R10.R8, R10.R7, R10.R6
S_, mk8, pnl = R8.S_, R8.mk8, R8.pnl
M = R10.M
STG13 = os.environ.get("STG13", "PLAT"); RUN13 = os.environ.get("RUN13", "r13"); LIMIT = int(os.environ.get("LIMIT", "0")); NPB = int(os.environ.get("NPB", "3"))
_wc = None
fx = R11.fx
TS = [.55, .56, .57, .58, .59, .60, .61, .62]
CAPS = [("P3L2G6", (3, 2, 6)), ("P4L3G8", (4, 3, 8))]


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_structure_r13_lines(run text, stage text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_structure_r13_lines(run,stage,line) values (%s,%s,%s)", (RUN13, STG13, msg))
    except Exception as e: print("tee-fail", e, flush=True)


CELL_DDL = """create table if not exists nba_research.x_structure_r13_cells(run text, stage text, name text, variant text, spd double precision, nslips int, roi double precision, defl double precision,
 h1 double precision, h2 double precision, ho double precision, ho_n int, lose double precision, run_len int, dd double precision, drought int, extra text)"""


def save_cell(stage, name, r, extra=""):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute(CELL_DDL)
        c.execute("insert into nba_research.x_structure_r13_cells values (%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s,%s)",
                  (RUN13, stage, name, "M", r["spd"], r["nsl"], r["roi"], r["defl"], r["h1"], r["h2"], r["ho"], r["ho_n"], r["lose"], r["run"], r["dd"], r.get("drought", -1), extra))
        c.close()
    except Exception as e: print("cell-fail", e, flush=True)


def save_series(name, p, s):
    try:
        c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        c.execute("create table if not exists nba_research.x_structure_r13_series(run text, name text, d date, profit double precision, staked double precision)")
        c.execute("delete from nba_research.x_structure_r13_series where run=%s and name=%s", (RUN13, name))
        with c.cursor() as cur:
            cur.executemany("insert into nba_research.x_structure_r13_series values (%s,%s,%s,%s,%s)", [(RUN13, name, d, float(a), float(b)) for d, a, b in zip(R6.GDAYS, p, s) if b > 0])
        c.close()
    except Exception as e: print("series-fail", e, flush=True)


for m_ in (R12, R11, R10, R9, R8, R7, R6): m_.tee = tee
for m_ in (R12, R11, R10, R9, R8, R7): m_.save_series = save_series
R11.save_cell = lambda *a, **k: None
cap_select = R11.cap_select; drought = R11.drought


def full(p, s, label, stage, n=None, extra="", save=True):
    r = R11.full(p, s, label, stage, save=False)
    if r is None: return None
    if n is not None:  # true slip counts when s carries stake weights
        m = M["nonpo"] & (n > 0); r["spd"] = float(n[m].sum()) / max(1, int(m.sum())); r["nsl"] = int(n[M["nonpo"]].sum())
    if save: save_cell(stage, label, r, extra)
    return r


def line(r, label): return R11.line(r, label)


def seg(p, s, mask): return R12.seg(p, s, mask)


def pair(label, p0, s0, p, s): return R12.pair_line(label, p0, s0, p, s)


def arr_w(kept, wf=None):
    G = R6.GDAYS; P = np.zeros(len(G)); S = np.zeros(len(G)); N = np.zeros(len(G))
    for k_ in kept:
        w = 1.0 if wf is None else wf(k_)
        P[k_["di"]] += w * k_["pr"]; S[k_["di"]] += w; N[k_["di"]] += 1
    return P, S, N


# ------------------------------------------------------------------ smoothness / plateau statistics
def surf_stats(vals):
    v = np.array(vals, float)
    if np.isnan(v).all(): return "n/a"
    d = np.abs(np.diff(v)); mad = np.nanmean(d) if (~np.isnan(d)).any() else float("nan"); mx = np.nanmax(d) if (~np.isnan(d)).any() else float("nan")
    sp = [v[i] - .5 * (v[i - 1] + v[i + 1]) for i in range(1, len(v) - 1) if not np.isnan(v[i - 1:i + 2]).any()]
    ok = ~np.isnan(v); sr = float("nan")
    if ok.sum() >= 4:
        a = np.argsort(np.argsort(v[ok])); b = np.arange(ok.sum()); sr = float(np.corrcoef(a, b)[0, 1]) if np.std(a) > 0 else float("nan")
    return f"meanAbsStep {mad:.1f} maxStep {mx:.1f} maxSpike {max(sp, key=abs) if sp else float('nan'):+.1f} spearman(T,ROI) {sr:+.2f}"


def plateau_runs(ts, rois, h1s, h2s, tol=6.0):
    """T on plateau: ROI within tol of mean of its neighbours (or edge: of the neighbour), both seasons > 0 for T and its neighbours; returns contiguous runs"""
    n = len(ts); on = []
    for i in range(n):
        nb = [j for j in (i - 1, i + 1) if 0 <= j < n]
        if any(np.isnan([rois[j], h1s[j], h2s[j]]).any() for j in [i] + nb): on.append(False); continue
        okk = all(h1s[j] > 0 and h2s[j] > 0 for j in [i] + nb) and abs(rois[i] - np.mean([rois[j] for j in nb])) <= tol
        on.append(bool(okk))
    runs = []; cur = []
    for t, o in zip(ts, on):
        if o: cur.append(t)
        elif cur: runs.append(cur); cur = []
    if cur: runs.append(cur)
    return runs


# ------------------------------------------------------------------ nested (as-of) threshold choice
def nested_select(series, Ts, rule, minn=40, shrink=150.0, default=.55, allowed=None):
    """walk-forward by calendar month: threshold of month m chosen from trailing (days before month start, regular days) staked ROI of each T.
    rule: raw = argmax trailing ROI (n>=minn else default); smooth = argmax of 3-T neighbour pooled trailing ROI; shrink = argmax p/(s+shrink)"""
    G = R6.GDAYS; nonpo = M["nonpo"]; nd = len(G); months = sorted(set((d.year, d.month) for d in G)); pout = np.zeros(nd); sout = np.zeros(nd); chosen = []
    cp = {T: 0.0 for T in Ts}; cs = {T: 0.0 for T in Ts}; cand = [T for T in Ts if (allowed is None or T in allowed)]
    for mo in months:
        idx = np.array([(d.year, d.month) == mo for d in G]); sc = {}
        for T in cand:
            i = Ts.index(T)
            if rule == "raw": sc[T] = cp[T] / cs[T] if cs[T] >= minn else None
            elif rule == "shrink": sc[T] = cp[T] / (cs[T] + shrink) if cs[T] >= minn else None
            else:
                nb = [Ts[j] for j in (i - 1, i, i + 1) if 0 <= j < len(Ts)]; ns = sum(cs[x] for x in nb)
                sc[T] = sum(cp[x] for x in nb) / ns if ns >= minn else None
        valid = [T for T in cand if sc[T] is not None]; Tstar = max(valid, key=lambda t: sc[t]) if valid else default
        pout[idx] = series[Tstar][0][idx]; sout[idx] = series[Tstar][1][idx]; chosen.append((mo, Tstar))
        for T in Ts:
            msk = idx & nonpo; cp[T] += float(series[T][0][msk].sum()); cs[T] += float(series[T][1][msk].sum())
    return pout, sout, chosen


def months_mask(first):
    G = R6.GDAYS; return np.array([d >= first for d in G]) & M["nonpo"]


# ------------------------------------------------------------------ parallel helpers for the custom (depth-aware) evaluator
def eval13(cfg):
    """chain evaluator with a per-day threshold rule. cfg: name, ds, sets (S_ with T ignored), rule ('fix',T) | ('adapt', Dmin, grid)"""
    ds = cfg["ds"]; GD = R6.GDAYS; ix = {d: i for i, d in enumerate(GD)}; sets = cfg["sets"]; rule = cfg["rule"]; recs = []; used = collections.Counter(); grid = [rule[1]] if rule[0] == "fix" else rule[2]
    pools = {(si, T): R6.pool(ds, T, s["RK"], s.get("veto", "b2"), s.get("excl", "none")) for si, s in enumerate(sets) for T in grid}
    for d in GD:
        gpc = {}; gsets = []
        for si, s in enumerate(sets):
            if rule[0] == "fix": T = rule[1]
            else:
                T = min(grid)
                for t in sorted(grid, reverse=True):
                    if len(pools[(si, t)].get(d) or []) >= rule[1]: T = t; break
            C = pools[(si, T)].get(d)
            if not C: continue
            used[(si, T)] += 1
            Cs = R6.fill_order(C, s["key"])
            for cur in R8.build_set8(Cs, s["size"], s["n"], set(), gpc, gsets, s.get("ovmin", 0), s.get("ovmax", 99)):
                recs.append((ix[d], si, s["size"], s["kind"], tuple(l["won"] for l in cur), tuple(bool(l["void"]) for l in cur), tuple(l["mm"] for l in cur),
                             tuple(None for l in cur), tuple(l["side"] for l in cur), tuple((l["pid"], l["prop"], l["side"], l["line"], l["team"], l["void"]) for l in cur)))
    return dict(recs=recs, used=dict(used))


def worker13(cfg):
    try: return (cfg, eval13(cfg))
    except Exception as e:
        import traceback; print("ERR", cfg["name"], repr(e), traceback.format_exc()[-900:], flush=True); return (cfg, None)


def par13(cfgs):
    from multiprocessing import Pool
    out = []
    with Pool(R8.PROCS) as pl:
        for i, r in enumerate(pl.imap_unordered(worker13, cfgs, chunksize=1)):
            if r[1] is not None: out.append(r)
    return out


def src_sets(T, key): return R9.udb_sets(T, key)


def collect_by(byn, names, order):
    C = {k: (None, None, None, "UD") for k in names}
    return R11.collect(byn, C, order)


# ------------------------------------------------------------------ PLAT
def stage_PLAT():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); nonpo = M["nonpo"]; ds = "ud_rank"
    tee("R13|PREREG PLAT (frozen before any run): grid T .55..62 step .01; families UD 2Px2 Standard, 3Fx1, 4Fx1, 5Fx1 Flex (key sr, excl hi, regular+lower, placeable-rank board) x RK 3,4,5,6; composite B(T)=UDBR sets (2Px2 RK5 + 4Fx1 RK3 key sr) + H(T)=UDHR sets (key rav_hand_shr); caps P3L2G6 and P4L3G8 (cap_select, identical leg-sets deduped); strict monthly as-of qualification n>=60; void-aware; playoffs skipped. Plateau rule: T on plateau if ROI within 6 pts of its neighbours' mean and both seasons positive for T and its neighbours. Nested as-of choice by month: raw trailing ROI (n>=40), 3-T pooled smooth, shrink (p/(s+150)), restricted {.55,.57,.59}; default .55 until trailing n>=40. Selection-visible: the .57/.59 sets (R10). Paired CIs 7-day blocks vs T.55.")
    fams = [("2P", 2, "P", 2), ("3F", 3, "F", 1), ("4F", 4, "F", 1), ("5F", 5, "F", 1)]; cfgs = []; C = collections.OrderedDict()
    for T in TS:
        t = int(round(T * 100))
        for nm, size, kind, n in fams:
            for RK in (3, 4, 5, 6):
                k = f"F|{nm}|RK{RK}|T{t}"; sets = [S_(size, kind, n, T, RK, "sr", "none", "hi")]; C[k] = (ds, sets, "chain", "UD")
        C[f"B{t}"] = (ds, src_sets(T, "sr"), "chain", "UD"); C[f"H{t}"] = (ds, src_sets(T, "rav_hand_shr"), "chain", "UD")
    order = list(C); names = order[::max(1, len(order) // LIMIT)][:LIMIT] if LIMIT else order
    res = R8.par8([mk8(k, C[k][0], C[k][1], C[k][2]) for k in names]); byn = {c["name"]: r for c, r in res}
    slips = R11.collect(byn, {k: C[k] for k in names if k in byn}, order)
    tee(f"R13|PLAT built {len(byn)}/{len(names)} sources, {len(slips)} slips")
    rows = {}
    for capn, cap in CAPS:
        # families
        for nm, size, kind, n in fams:
            for RK in (3, 4, 5, 6):
                vals = {}
                for T in TS:
                    k = f"F|{nm}|RK{RK}|T{int(round(T*100))}"
                    if k not in byn: continue
                    kept = [x for x in cap_select(slips, {k}, cap) if nonpo[x["di"]]]; p, s, _ = arr_w(kept)
                    if s.sum() < 20: continue
                    r = full(p, s, f"{k} {capn}", "PLATF")
                    if r is None or r["nsl"] < 60: continue
                    vals[T] = (r, p, s)
                if len(vals) < 4: continue
                ts = sorted(vals); g = lambda key: [vals[t][0][key] if t in vals else float("nan") for t in TS]
                rois, h1s, h2s = g("roi"), g("h1"), g("h2")
                pr = plateau_runs(TS, rois, h1s, h2s)
                tee(f"R13|PLATF {nm} RK{RK} {capn} | ROI by T .55-.62: " + " ".join(fx(x) for x in rois) + " | 25/26: " + " ".join(fx(x) for x in h1s) + " | 26/27: " + " ".join(fx(x) for x in h2s)
                    + " | spd: " + " ".join("%.2f" % x for x in g("spd")) + " | drought d: " + " ".join("%d" % x if x == x else "na" for x in g("drought")) + " | " + surf_stats(rois)
                    + " | plateau runs: " + (";".join(f"{r_[0]:.2f}-{r_[-1]:.2f}" for r_ in pr) if pr else "none"))
        # composite B+H
        series = {}
        for T in TS:
            t = int(round(T * 100))
            if f"B{t}" not in byn or f"H{t}" not in byn: continue
            kept = [x for x in cap_select(slips, {f"B{t}", f"H{t}"}, cap) if nonpo[x["di"]]]; p, s, _ = arr_w(kept)
            if s.sum() < 20: continue
            series[T] = (p, s)
        if .55 not in series: continue
        p0, s0 = series[.55]; rr = {}
        for T in TS:
            if T not in series: continue
            p, s = series[T]; r = full(p, s, f"BH{int(round(T*100))} {capn}", "PLATBH"); rr[T] = r
            pl = "" if T == .55 else " | " + pair(f"vs T.55", p0, s0, p, s)
            tee("R13|PLATBH " + line(r, f"B+H T{T:.2f} {capn}") + pl + f" | both seasons {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} | pre-12-09 {fx(r['pre'])}")
            save_series(f"PLATBH_{int(round(T*100))}_{capn}", p, s)
        rois = [rr[T]["roi"] if T in rr else float("nan") for T in TS]; h1s = [rr[T]["h1"] if T in rr else float("nan") for T in TS]; h2s = [rr[T]["h2"] if T in rr else float("nan") for T in TS]
        pr = plateau_runs(TS, rois, h1s, h2s)
        tee(f"R13|PLATBHSUM {capn}: ROI " + " ".join(fx(x) for x in rois) + " | " + surf_stats(rois) + " | plateau runs " + (";".join(f"{r_[0]:.2f}-{r_[-1]:.2f}" for r_ in pr) if pr else "none")
            + " | T.57 minus mean(.56,.58) " + fx(rois[2] - .5 * (rois[1] + rois[3])) + " | T.59 minus mean(.58,.60) " + fx(rois[4] - .5 * (rois[3] + rois[5])))
        # nested
        Ts = [T for T in TS if T in series]; post = months_mask(dt.date(2026, 3, 1))
        for rule, allowed in (("raw", None), ("smooth", None), ("shrink", None), ("raw", {.55, .57, .59})):
            pn, sn, ch = nested_select(series, Ts, rule, allowed=allowed); nm_ = f"NESTED-{rule}{'-r3' if allowed else ''} {capn}"
            r = full(pn, sn, nm_, "PLATNEST")
            if r is None: continue
            tee("R13|PLATNEST " + line(r, nm_) + " | " + pair("vs fixed T.55", p0, s0, pn, sn) + " | " + pair("vs fixed T.57", series[.57][0], series[.57][1], pn, sn) if .57 in series else "R13|PLATNEST " + line(r, nm_))
            tee(f"R13|PLATNEST {nm_} post-Feb ROI {fx(seg(pn, sn, post)[0])} vs fixed T.55 {fx(seg(p0, s0, post)[0])} / .57 {fx(seg(*series[.57], post)[0]) if .57 in series else 'na'} / .59 {fx(seg(*series[.59], post)[0]) if .59 in series else 'na'} | months: " + " ".join(f"{mo[0]%100}-{mo[1]:02d}:{T:.2f}" for mo, T in ch))
            save_series("PLATNEST_" + nm_.replace(" ", "_"), pn, sn)
    tee("R13|PLAT done")


# ------------------------------------------------------------------ PLB placebo
PB13 = {}


def pb13(seed):
    try:
        R8.build_ds8(f"pb{seed}", PB13["raw"], "r5hre", True, "rank", shuffle=seed); R7.set_days(); out = {}; byn = {}
        for n_, sets in PB13["items"]:
            byn[n_] = R8.eval8(mk8(n_, f"pb{seed}", sets, "chain"))
        order = [n_ for n_, _ in PB13["items"]]; slips = collect_by(byn, order, order); series = {}
        for T in TS:
            t = int(round(T * 100)); kept = [x for x in cap_select(slips, {f"B{t}", f"H{t}"}, (3, 2, 6)) if M["nonpo"][x["di"]]]; p, s, _ = arr_w(kept)
            if s.sum() >= 10: series[T] = (p, s)
        res = {f"T{T:.2f}": 100 * float(series[T][0][M["nonpo"]].sum()) / max(float(series[T][1][M["nonpo"]].sum()), 1e-9) for T in series}
        for rule in ("raw", "smooth", "shrink"):
            pn, sn, _ = nested_select(series, sorted(series), rule); res["nested-" + rule] = 100 * float(pn[M["nonpo"]].sum()) / max(float(sn[M["nonpo"]].sum()), 1e-9)
        R6.DS.pop(f"pb{seed}", None); R6.PC.clear(); return res
    except Exception as e:
        import traceback; print("PBERR", seed, repr(e), traceback.format_exc()[-800:], flush=True); return None


def stage_PLB():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); ds = "ud_rank"
    tee("R13|PREREG PLB: outcome shuffle (seeds 1..NPB) of the full pipeline for B(T)+H(T) at P3L2G6, T .55-.62, plus the nested selection rules on the shuffled series; real must exceed the placebo max to count as separated.")
    items = []
    for T in TS:
        t = int(round(T * 100)); items.append((f"B{t}", src_sets(T, "sr"))); items.append((f"H{t}", src_sets(T, "rav_hand_shr")))
    if LIMIT: items = items[:LIMIT]
    PB13["raw"] = rawu; PB13["items"] = items
    from multiprocessing import Pool
    with Pool(min(R8.PROCS, max(1, NPB))) as pl: outs = pl.map(pb13, list(range(1, NPB + 1)))
    outs = [o for o in outs if o]
    # real
    names = [n_ for n_, _ in items]; cfgs = [mk8(n_, ds, sets, "chain") for n_, sets in items]; res = R8.par8(cfgs); byn = {c["name"]: r for c, r in res}
    slips = collect_by(byn, names, names); series = {}
    for T in TS:
        t = int(round(T * 100)); kept = [x for x in cap_select(slips, {f"B{t}", f"H{t}"}, (3, 2, 6)) if M["nonpo"][x["di"]]]; p, s, _ = arr_w(kept)
        if s.sum() >= 10: series[T] = (p, s)
    real = {f"T{T:.2f}": 100 * float(series[T][0][M["nonpo"]].sum()) / max(float(series[T][1][M["nonpo"]].sum()), 1e-9) for T in series}
    for rule in ("raw", "smooth", "shrink"):
        pn, sn, _ = nested_select(series, sorted(series), rule); real["nested-" + rule] = 100 * float(pn[M["nonpo"]].sum()) / max(float(sn[M["nonpo"]].sum()), 1e-9)
    for k, v in real.items():
        vals = [o[k] for o in outs if k in o]
        if vals: tee(f"R13|PLBRES {k} (P3L2G6 B+H): real {v:+.1f} | shuffle n {len(vals)} mean {np.mean(vals):+.1f} max {np.max(vals):+.1f} | real above all placebos: {'YES' if v > np.max(vals) else 'NO'}")


# ------------------------------------------------------------------ TIER
def build_ud_sources(ds):
    C = collections.OrderedDict()
    for T in (.59, .57, .55):
        t = int(round(T * 100)); C[f"B{t}"] = (ds, src_sets(T, "sr"), "chain", "UD"); C[f"H{t}"] = (ds, src_sets(T, "rav_hand_shr"), "chain", "UD")
    C["G59"] = (ds, [S_(2, "P", 3, .59, 5, "sr", "none", "hi")], "chain", "UD")
    return C


def tier_kept(slips, tiers, cap, nonpo, mode):
    """tiers = [(srcset, weight)] in priority order; first tier = core. mode: always | empty | sparse | to3 | to4.
    cap_select over ALL tier sources at once (core has priority, so the core selection equals the core-only selection); fillers then filtered by the day rule (filler slips never displace core slips)."""
    allsrc = set().union(*[t[0] for t in tiers]); kept = [x for x in cap_select(slips, allsrc, cap) if nonpo[x["di"]]]
    core = tiers[0][0]; ncore = collections.Counter(x["di"] for x in kept if x["set"] in core); out = []; fill_ct = collections.Counter(); wmap = {}
    for ti, (srcs, w) in enumerate(tiers):
        for sname in srcs: wmap[sname] = w
    for x in sorted(kept, key=lambda z: (z["di"], z["prio"], z["seq"])):
        if x["set"] in core: out.append(x); continue
        nc = ncore[x["di"]]; tot = nc + fill_ct[x["di"]]
        ok = (mode == "always") or (mode == "empty" and nc == 0) or (mode == "sparse" and nc < 2) or (mode == "to3" and tot < 3) or (mode == "to4" and tot < 4)
        if ok: out.append(x); fill_ct[x["di"]] += 1
    return out, wmap


def ddline(label, p, s):
    dd = R11.dd_table(label, p, s)
    return {f"{st:.1f}": dict(dd_raw=a["dd95"], dd_hc=b["dd95"], dr_raw=a["dr95"], dr_hc=b["dr95"], run95=a["ls95"], pneg_raw=a["pneg"], pneg_hc=b["pneg"]) for st, (a, b) in dd.items()}


def stage_TIER():
    rawu, rawp = R12.prep(True, False); R12.finish_prep(); nonpo = M["nonpo"]; ds = "ud_rank"
    tee("R13|PREREG TIER (frozen before any run): sources B(T)=UDBR sets, H(T)=UDHR sets for T .59/.57/.55 (+G59 2Px3 T.59 RK5), priority = high T first. Core C59=[B59,H59] or C57=[B57,H57]; fillers F57=[B57,H57] or F55=[B55,H55] (3-tier .59/.57/.55 weights 1/.5/.25 also), filler stake weights .25/.5/1 of the core unit, fill modes: always | empty (filler only on days the core placed 0 slips) | sparse (core<2) | to3 / to4 (fillers fill the day up to 3 / 4 slips total); caps P3L2G6 and P4L3G8 (cap_select, core priority, filler never displaces core). Metrics: ROI staked-weighted, slips/day (unweighted count), 25/26, 26/27, HO 12-10..21, losing days, longest losing run, longest drought (calendar days under the equity high-water), p95 100-day DD (raw/hc 8 pts) at 0.1/0.2/0.3u of the core unit. Paired CI vs the T.55 primary (B55+H55 at 1u). Selection rules pre-registered: (a) min drought among rows with raw ROI >= +18, both seasons >0, HO > 0; (b) max spd among ROI >= +18 and drought <= 60d; (c) max ROI among spd >= 3.5. PP combination: PP4Fx3 / PP5Fx3 T.57 RK5 (hre, b2) native, weight 1/3 or 2/3 of the UD unit (builder 0.1u vs 0.3u); derived Sleeper/Fliff: payouts unconfirmed + own-board history 26/27 only -> both-seasons rule cannot hold -> not combined.")
    C = build_ud_sources(ds); order = list(C)
    res = R8.par8([mk8(k, C[k][0], C[k][1], C[k][2]) for k in order]); byn = {c["name"]: r for c, r in res}
    slips = R11.collect(byn, {k: C[k] for k in order if k in byn}, order)
    ppC = collections.OrderedDict([("PP4F57", ("pp_excl", [S_(4, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP")), ("PP5F57", ("pp_excl", [S_(5, "F", 3, .57, 5, "hre", "b2", "none")], "indep", "PP")),
                                   ("PP4F59", ("pp_excl", [S_(4, "F", 3, .59, 5, "hre", "b2", "none")], "indep", "PP"))])
    pres = R8.par8([mk8(k, v[0], v[1], v[2]) for k, v in ppC.items()]); pby = {c["name"]: r for c, r in pres}; ppser = {}
    for k, v in ppC.items():
        if k not in pby: continue
        P, S = pnl(pby[k]["recs"], len(v[1]), "PP"); p, s = P.sum(0) * nonpo, S.sum(0) * nonpo; ppser[k] = (p, s)
        r = full(p, s, k, "TIERPP"); tee("R13|TIERPP " + line(r, k + " native (1u/slip)") + f" | both seasons {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'}")
    base = {}
    rowsall = []
    for capn, cap in CAPS:
        kept, wm = tier_kept(slips, [({"B55", "H55"}, 1.0)], cap, nonpo, "always"); p0, s0, n0 = arr_w(kept); r0 = full(p0, s0, f"T55 primary {capn}", "TIER", n=n0)
        dd0 = ddline(f"T55 primary {capn}", p0, s0); base[capn] = (p0, s0)
        tee("R13|TIER " + line(r0, f"T55 primary {capn}")); save_series(f"TIER_T55_{capn}", p0, s0)
        specs = []
        for core, cn in ((["B59", "H59"], "C59"), (["B57", "H57"], "C57")):
            specs.append((f"{cn} alone", [(set(core), 1.0)], "always"))
        for w in (.25, .5, 1.0):
            for mode in ("always", "empty", "sparse", "to3", "to4"):
                specs.append((f"C59+F57 w{w} {mode}", [({"B59", "H59"}, 1.0), ({"B57", "H57"}, w)], mode))
                specs.append((f"C59+F55 w{w} {mode}", [({"B59", "H59"}, 1.0), ({"B55", "H55"}, w)], mode))
                specs.append((f"C57+F55 w{w} {mode}", [({"B57", "H57"}, 1.0), ({"B55", "H55"}, w)], mode))
        for mode in ("always", "empty", "sparse", "to3", "to4"):
            specs.append((f"C59+F57 .5+F55 .25 {mode}", [({"B59", "H59"}, 1.0), ({"B57", "H57"}, .5), ({"B55", "H55"}, .25)], mode))
        if LIMIT: specs = specs[::max(1, len(specs) // LIMIT)][:LIMIT]
        for label, tiers, mode in specs:
            kept, wm = tier_kept(slips, tiers, cap, nonpo, mode); p, s, n = arr_w(kept, lambda x: wm[x["set"]])
            if n.sum() < 30: continue
            nm = f"{label} {capn}"; r = full(p, s, nm, "TIER", n=n)
            if r is None: continue
            dd = ddline(nm, p, s); pl = pair("vs T55 primary", p0, s0, p, s)
            ex = json.dumps(dict(dd=dd, pre=r["pre"]))
            save_cell("TIER", nm, r, ex)
            tee("R13|TIER " + line(r, nm) + " | " + pl + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} | pre-12-09 {fx(r['pre'])}")
            save_series("TIER_" + nm.replace(" ", "_").replace("+", "p"), p, s); rowsall.append((nm, capn, r, p, s, dd))
    # selection rules (a)(b)(c) per cap
    for capn, _ in CAPS:
        R = [x for x in rowsall if x[1] == capn and "alone" not in x[0]]
        ca = [x for x in R if x[2]["roi"] >= 18 and x[2]["h1"] > 0 and x[2]["h2"] > 0 and x[2]["ho"] == x[2]["ho"] and x[2]["ho"] > 0]
        cb = [x for x in R if x[2]["roi"] >= 18 and x[2]["drought"] <= 60]; cc = [x for x in R if x[2]["spd"] >= 3.5]
        pick = {}
        if ca: pick["a"] = min(ca, key=lambda x: (x[2]["drought"], -x[2]["spd"]))
        if cb: pick["b"] = max(cb, key=lambda x: x[2]["spd"])
        if cc: pick["c"] = max(cc, key=lambda x: x[2]["roi"])
        for k_, x in pick.items(): tee(f"R13|TIERPICK {capn} rule({k_}): {x[0]} spd {x[2]['spd']:.2f} ROI {fx(x[2]['roi'])} 25/26 {fx(x[2]['h1'])} 26/27 {fx(x[2]['h2'])} HO {fx(x[2]['ho'])} lose {x[2]['lose']:.0f}% run {x[2]['run']} drought {x[2]['drought']}d")
        for k_ in ("a", "b", "c"):
            if k_ not in pick: tee(f"R13|TIERPICK {capn} rule({k_}): no row satisfies the rule")
        # PP combination with each pick + the primary T.55 and C59/C57 alone
        cands = [(f"rule({k_}) {pick[k_][0]}", pick[k_][3], pick[k_][4]) for k_ in pick] + [("T55 primary", *base[capn])]
        for cn, p, s in cands:
            for ppn in ("PP4F57", "PP5F57", "PP4F57+PP5F57"):
                for w in (1 / 3, 2 / 3):
                    if ppn not in ppser and "+" not in ppn: continue
                    if "+" in ppn: pp_, ps_ = ppser["PP4F57"][0] + ppser["PP5F57"][0], ppser["PP4F57"][1] + ppser["PP5F57"][1]
                    else: pp_, ps_ = ppser[ppn]
                    pc_, sc_ = p + w * pp_, s + w * ps_; nm = f"{cn} + {w:.2f}x{ppn} {capn}"; r = full(pc_, sc_, nm, "TIERPP2")
                    if r is None: continue
                    n_ud = arr_w([])[2]
                    tee("R13|COMB " + line(r, nm) + " | " + pair("vs UD book alone", p, s, pc_, sc_) + f" | corr daily PnL UD vs PP {R12.corr(p, pp_, nonpo):+.2f} | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'}")
                    if abs(w - 1 / 3) < 1e-9: ddline(nm, pc_, sc_)
    tee("R13|TIER done")


# ------------------------------------------------------------------ DEPTH
def stage_DEPTH():
    rawu, _ = R12.prep(False, False); R12.finish_prep(); nonpo = M["nonpo"]; G = R6.GDAYS; ds = "ud_rank"
    tee("R13|PREREG DEPTH (frozen before any run): depth = number of qualified candidates in the SET's own as-of pool (same RK, excl hi) on the build day (known at build time). Rules per set: fixed T .55/.57/.59, or adaptive = the highest T in grid {.59,.58,.57,.56,.55} whose pool has >= Dmin candidates that day (else .55), Dmin in {6,8,10,12,14}; B and H sources (2Px2 RK5 + 4Fx1 RK3), caps P3L2G6 / P4L3G8; paired vs fixed T.55 and fixed T.57/.59. Thin-day diagnostic: fixed-T series on days with 2P pool depth at T.55 below 9 vs >= 9.")
    pool55 = R6.pool(ds, .55, 5, "none", "hi"); depth = np.array([len(pool55.get(d) or []) for d in G], float)
    for yy, mm in sorted(set((d.year, d.month) for d in G)):
        ix = [i for i, d in enumerate(G) if (d.year, d.month) == (yy, mm) and nonpo[i]]
        if not ix: continue
        row = []
        for T in (.55, .57, .59):
            pl_ = R6.pool(ds, T, 5, "none", "hi"); row.append(np.mean([len(pl_.get(G[i]) or []) for i in ix]))
        tee(f"R13|DEPTHDIAG {yy}-{mm:02d} 2P RK5 pool mean legs/day: T.55 {row[0]:.1f} T.57 {row[1]:.1f} T.59 {row[2]:.1f} (days {len(ix)})")
    grid = [.59, .58, .57, .56, .55]; cfgs = []
    for src, key in (("B", "sr"), ("H", "rav_hand_shr")):
        for T in (.55, .57, .59): cfgs.append(dict(name=f"{src}|fix{T:.2f}", ds=ds, sets=src_sets(T, key), rule=("fix", T)))
        for D in (6, 8, 10, 12, 14): cfgs.append(dict(name=f"{src}|adapt{D}", ds=ds, sets=src_sets(.55, key), rule=("adapt", D, grid)))
    if LIMIT: cfgs = cfgs[:LIMIT]
    res = par13(cfgs); byn = {c["name"]: r for c, r in res}; order = [c["name"] for c in cfgs]; slips = collect_by(byn, [n for n in order if n in byn], order)
    rules = ["fix0.55", "fix0.57", "fix0.59"] + [f"adapt{D}" for D in (6, 8, 10, 12, 14)]; thin = (depth < 9) & nonpo; deep = (depth >= 9) & nonpo
    tee(f"R13|DEPTHDAYS thin days (<9 legs) {int(thin.sum())} deep {int(deep.sum())} of {int(nonpo.sum())}; thin days in 26/27 {int((thin & M['H2']).sum())}, in 25/26 {int((thin & M['H1']).sum())}")
    for capn, cap in CAPS:
        base = {}
        for rl in rules:
            nmb, nmh = f"B|{rl}", f"H|{rl}"
            if nmb not in byn or nmh not in byn: continue
            kept = [x for x in cap_select(slips, {nmb, nmh}, cap) if nonpo[x["di"]]]; p, s, n = arr_w(kept); r = full(p, s, f"{rl} {capn}", "DEPTH", n=n); base[rl] = (p, s)
            if r is None: continue
            pl = "" if rl == "fix0.55" or "fix0.55" not in base else " | " + pair("vs fixed T.55", base["fix0.55"][0], base["fix0.55"][1], p, s)
            if rl.startswith("adapt") and "fix0.57" in base: pl += " | " + pair("vs fixed T.57", base["fix0.57"][0], base["fix0.57"][1], p, s)
            ut = collections.Counter()
            for (nm_, rr_) in ((nmb, byn[nmb]), (nmh, byn[nmh])):
                for (si, T), c in rr_["used"].items(): ut[T] += c
            tot = sum(ut.values()) or 1
            tee("R13|DEPTH " + line(r, f"{rl} {capn}") + pl + f" | thin-day ROI {fx(seg(p, s, thin)[0])} (n {seg(p, s, thin)[1]}) deep-day ROI {fx(seg(p, s, deep)[0])} (n {seg(p, s, deep)[1]}) | T usage " + " ".join(f"{T:.2f}:{100*c/tot:.0f}%" for T, c in sorted(ut.items(), reverse=True)) + f" | both {'POS' if r['h1']>0 and r['h2']>0 else 'NOT-POS'} pre-12-09 {fx(r['pre'])}")
            R11.dd_table(f"{rl} {capn}", p, s); save_series(f"DEPTH_{rl}_{capn}", p, s)
    tee("R13|DEPTH done")


STAGES = {"PLAT": stage_PLAT, "PLB": stage_PLB, "TIER": stage_TIER, "DEPTH": stage_DEPTH}
if __name__ == "__main__":
    t0 = time.time(); tee(f"R13|START stage {STG13} run {RUN13} DEND {R6.DEND} procs {R8.PROCS} limit {LIMIT} npb {NPB}")
    STAGES[STG13](); tee(f"R13|DONE stage {STG13} in {time.time()-t0:.0f}s")
