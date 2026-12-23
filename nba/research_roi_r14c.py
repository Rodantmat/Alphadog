#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 14, task 3: WHY the trailing gate hurts the builder PRIMARY (UDBR + UDHR, each 2Px2 T.55 RK5 + 4Fx1 RK3, caps P3L2G6) and a gated pool
feeding the primary structure with RELAXED caps / looser T / larger n (2026-12-22). Structure pipeline unchanged (research_structure_r10 chain; strict monthly WFA; real voids; UD price tables).
Adds ONLY: as-of features (research_roi_r14f.build on the structure-chain raw rows), a patched eval8 with per-set gates (as r13c), slip-level diagnostics, relaxed-cap series, shuffled-feature placebo.
Writes only nba_research.x_roi_r14_lines. Env: RUN NPL PROCS DEND (default 2026-12-21).
PRE-REGISTRATION (before any run): gates (both sets) HEADG = tr10>=.6, trE>=.6, trav>=.6, ebX_k8_w10>=.03, ebA_k8_w10>=.6. Variants = ungated and each gate at T in {.55,.53,.52,.50}, nmode base (2Px2 + 4Fx1) and big (2Px3 + 4Fx2).
Caps per variant: P3L2G6 (primary), P4L3G8, P5L3G10, none. Diagnostics: (D1) daily gated pool size vs ungated, (D2) slips of the ungated primary by gate status of their legs (all pass / some fail / NaN) with ROI,
(D3) slips raw vs kept after caps and the reason (P/L/G) for ungated and gated, plus ROI of dropped slips, (D4) per-set (2P vs 4F, BR vs HR) contribution.
OOS windows: HO9 = 12-13..12-21, OOS5 = 12-17..12-21 (n reported)."""
import os, sys, math, collections, datetime as dt, time
os.environ.setdefault("DEND", "2026-12-21")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, psycopg
import research_structure_r10 as ST
import research_roi_r14f as FT
R9, R8, R7, R6 = ST.R9, ST.R8, ST.R7, ST.R6
E = os.environ.get; D = dt.date.fromisoformat
RUN = E("RUN", "r14c"); NPL = int(E("NPL", "10")); _wc = None; T0 = time.time()


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r14_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r14_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_UDBR", "R14C", msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (ST, R9, R8, R7, R6): _m.tee = tee
ST.save_series = lambda *a, **k: None; R9.save_series = ST.save_series; R8.save_series = ST.save_series; R7.save_series = ST.save_series; R9.save_cells = lambda rows: None; ST.save_cells = lambda rows: None
S_ = ST.S_


# ------------------------------------------------------------------ patched evaluator (identical to r13c.eval8g)
def eval8g(cfg):
    ds = cfg["ds"]; GD = R6.GDAYS; ix = {d: i for i, d in enumerate(GD)}; sets = cfg["sets"]; exa = cfg.get("ex"); recs = []; gates = cfg.get("gates", {})
    pools = [R6.pool(ds, s["T"], s["RK"], s.get("veto", "b2"), s.get("excl", "none")) for s in sets]
    for d in GD:
        gpc = {}; gsets = []
        for si, s in enumerate(sets):
            C = pools[si].get(d)
            if not C: continue
            if exa: C = [c for c in C if c.get("ex_" + exa)]
            g = gates.get(si)
            if g: C = [c for c in C if (c.get(g[0], float("nan")) == c.get(g[0], float("nan"))) and c[g[0]] >= g[1]]
            if not C: continue
            Cs = R6.fill_order(C, s["key"])
            if cfg["mode"] == "chain": pc, ss = gpc, gsets
            else: pc, ss = {}, []
            for cur in R8.build_set8(Cs, s["size"], s["n"], set(), pc, ss, s.get("ovmin", 0), s.get("ovmax", 99)):
                recs.append((ix[d], si, s["size"], s["kind"], tuple(l["won"] for l in cur), tuple(bool(l["void"]) for l in cur), tuple(l["mm"] for l in cur),
                             tuple((l.get("own_" + exa) if exa else None) for l in cur), tuple(l["side"] for l in cur),
                             tuple((l["pid"], l["prop"], l["side"], l["line"], l["team"], l["void"]) for l in cur)))
    return dict(recs=recs)


R8.eval8 = eval8g
VETO = E("VETO", "0") == "1"
HEADG = [("tr10", .6), ("trE", .6), ("trav", .6), ("ebX_k8_w10", .03), ("ebA_k8_w10", .6)]
if VETO: HEADG = [("v" + f, th) for f, th in HEADG]
CAPS = {"P3L2G6": (3, 2, 6), "P4L3G8": (4, 3, 8), "P5L3G10": (5, 3, 10), "nocap": (99, 99, 99)}


def sets_for(T, nmode, key):
    if nmode == "base": return R9.udb_sets(T, key)
    return [S_(2, "P", 3, T, 5, key, "none", "hi"), S_(4, "F", 2, T, 3, key, "none", "hi")]


def fT(T): return ("%.2f" % T)[1:]


def mkvariants():
    V = [("ungated T.55 base", .55, "base", {})]
    for T in (.55, .53, .52, .50):
        for nm in ("base", "big"):
            if not (T == .55 and nm == "base"): V.append((f"ungated T{fT(T)} {nm}", T, nm, {}))
            for f, th in HEADG: V.append((f"{f}>={th:g} T{fT(T)} {nm}", T, nm, {0: (f, th), 1: (f, th)}))
    return V


def drought(p, s, mk):
    b = (s > 0) & mk; x = p[b]; cs = np.cumsum(x); peak = 0.0; cur = 0; best = 0
    for v in cs:
        if v > peak: peak = v; cur = 0
        else: cur += 1
        best = max(best, cur)
    return best


def cfgs_for(variants, tagsfx=""):
    out = []; C = {}
    for nm, T, nmode, gt in variants:
        for fam, key in (("UDBR", "sr"), ("UDHR", "rav_hand_shr")):
            name = f"{fam}|{nm}{tagsfx}"; sets = sets_for(T, nmode, key); out.append(ST.mk8(name, "ud_rank", sets, "chain", gates=gt)); C[name] = ("ud_rank", sets, "chain", "UD")
    return out, C


def collect14(byn, C, G):
    out = []
    for k, v in C.items():
        if k not in byn: continue
        price = v[3]
        for rr in byn[k]["recs"]:
            d = G[rr[0]]; legs = rr[9]
            out.append(dict(d=str(d), set=k, si=rr[1], pr=R8.rec_pr(price, rr), legs=legs, game=[R7.GAME.get((l[0], d)) or f"{d}-{l[4]}" for l in legs]))
    return out


def caps_keep(slips, sub, cap, order, G):
    """as ST.caps_series but returns the kept slips and the dropped ones with the first violated cap"""
    byday = collections.defaultdict(list)
    for k_ in slips:
        if k_["set"] in sub: byday[k_["d"]].append(k_)
    pcap, lcap, gcap = cap; pr_ = {n: i for i, n in enumerate(order)}; kept = []; drop = []
    for d, L in byday.items():
        pc = collections.Counter(); lc = collections.Counter(); gc = collections.Counter()
        for k_ in sorted(L, key=lambda k_: pr_[k_["set"]]):
            pids = [l[0] for l in k_["legs"]]; lk = [(l[0], l[1], l[2]) for l in k_["legs"]]; gm = set(k_["game"])
            why = "P" if any(pc[x] + 1 > pcap for x in pids) else ("L" if any(lc[x] + 1 > lcap for x in lk) else ("G" if any(gc[x] + 1 > gcap for x in gm) else None))
            if why: drop.append((why, k_)); continue
            for x in pids: pc[x] += 1
            for x in lk: lc[x] += 1
            for x in gm: gc[x] += 1
            kept.append(k_)
    return kept, drop


def summ_slips(L, key=lambda s: s["pr"]):
    n = len(L); u = sum(key(s) for s in L)
    return "n %d u %+.1f ROI %s" % (n, u, "na" if n == 0 else "%+.1f" % (100 * u / n))


def main():
    rawu, rawp = ST.setup_core(ud_only=True); tee(f"SETUP14C|raw rows {len(rawu)}")
    ST.DAILY["on"] = False; R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank"); R7.set_days(); ST.make_masks(); G = R6.GDAYS; M = ST.M
    legs = R6.DS["ud_rank"]["legs"]; F = FT.build(rawu, [r[12] for r in rawu], legs)
    if VETO: F.update(FT.add_veto(F, legs))
    tee("FEATS14C|" + " ".join(f"{k}:{np.isfinite(a).mean():.2f}" for k, a in F.items() if not k.startswith("n")))
    GI = {str(d): i for i, d in enumerate(G)}; ho9 = np.array([d >= D("2026-12-13") for d in G]) & M["nonpo"]; oos5 = M["HOb"]; allm = M["nonpo"]
    tee(f"COMBO14|days {len(G)} {G[0]}..{G[-1]} regular days {int(allm.sum())} HO9 days {int(ho9.sum())} OOS5 days {int(oos5.sum())}")
    # ---------------- D1 pool sizes (before any shuffling)
    pools = [R6.pool("ud_rank", .55, 5, "none", "hi"), R6.pool("ud_rank", .55, 3, "none", "hi")]
    for si, nm in ((0, "2P pool (T.55 RK5)"), (1, "4F pool (T.55 RK3)")):
        for f, th in HEADG:
            a = []; b = []
            for d in G:
                C = pools[si].get(d) or []
                if not C: continue
                a.append(len(C)); b.append(sum(1 for c in C if c.get(f, float("nan")) == c.get(f, float("nan")) and c[f] >= th))
            a = np.array(a); b = np.array(b)
            tee(f"D1|{nm} {f}>={th:g}: days {len(a)} mean pool ungated {a.mean():.1f} gated {b.mean():.1f} (pass {100*b.sum()/max(a.sum(),1):.0f}%) | days with <4 gated legs {int((b < 4).sum())} (ungated {int((a < 4).sum())}) <2 gated {int((b < 2).sum())}; median ungated {np.median(a):.0f} gated {np.median(b):.0f}")
    # leg-level result inside the primary pools: pass vs fail
    for si, nm in ((0, "2P pool"), (1, "4F pool")):
        for f, th in HEADG:
            cs = [c for d in G for c in (pools[si].get(d) or []) if not c["void"]]
            x = np.array([c.get(f, np.nan) for c in cs]); w = np.array([c["won"] for c in cs], float); ph = np.array([c.get("p_hier", np.nan) for c in cs]); fin = np.isfinite(x); p = fin & (x >= th); q = fin & (x < th)
            tee(f"D1L|{nm} {f}>={th:g}: PASS n {int(p.sum())} won {w[p].mean():.3f} resid {np.nanmean((w-ph)[p]):+.4f} | FAIL n {int(q.sum())} won {w[q].mean():.3f} resid {np.nanmean((w-ph)[q]):+.4f} | NaN n {int((~fin).sum())} won {w[~fin].mean():.3f}")
    # ---------------- main grid
    V = mkvariants(); cfgs, C = cfgs_for(V); tee(f"COMBO14|variants {len(V)} cfgs {len(cfgs)}"); res = R8.par8(cfgs); byn = {c["name"]: r for c, r in res}
    slips = collect14(byn, C, G); order = list(C); ser = {}
    for nm, T, nmode, gt in V:
        a, b = f"UDBR|{nm}", f"UDHR|{nm}"
        if a not in byn or b not in byn: continue
        for cn, cap in CAPS.items(): ser[(nm, cn)] = ST.caps_series(slips, {a, b}, cap, order, G)
    base = ser[("ungated T.55 base", "P3L2G6")]; rows = []
    for (nm, cn), (p, s) in ser.items():
        r = ST.describe("COMBO", f"{nm} {cn}", "M", p, s, save=False, quiet=True)
        if not r: tee(f"COMBO14|{nm} {cn}: n/a"); continue
        dr = drought(p, s, allm); f = lambda z: "na" if z != z else "%+.1f" % z
        wt = lambda mk: "%s/%d" % (f(100 * p[mk].sum() / s[mk].sum() if s[mk].sum() > 0 else float("nan")), int(s[mk].sum()))
        q = ST.paired_roi(base[0], base[1], p, s, allm)
        tee(f"COMBO14|{nm} | {cn}: spd {r['spd']:.2f} slips {r['nsl']} ROI {r['roi']:+.1f} defl {r['defl']:+.1f} | 25/26 {f(r['h1'])} 26/27 {f(r['h2'])} | HO9 {wt(ho9)} OOS5 {wt(oos5)} | days {r['nd']} lose {r['lose']:.0f}% run {r['run']} dd {r['dd']:.1f}u dry {dr} | vs primary dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] du/day {q['d_pd']:+.3f} [{q['pd_lo']:+.3f},{q['pd_hi']:+.3f}]")
        rows.append((nm, cn, r, dr, q))
    # ---------------- D3 / D2 / D4 diagnostics
    tee("D3|slips raw vs kept after caps (UDBR+UDHR union, all regular days); drop reason = first violated cap (P player, L player-prop-side, G game)")
    for nm in ["ungated T.55 base"] + [f"{f}>={th:g} T.55 base" for f, th in HEADG] + [f"{f}>={th:g} T.53 base" for f, th in HEADG[:1]] + ["ungated T.55 big"] + [f"{f}>={th:g} T.55 big" for f, th in HEADG[:1]]:
        sub = {f"UDBR|{nm}", f"UDHR|{nm}"}
        if not all(x in byn for x in sub): continue
        raw_ = [k_ for k_ in slips if k_["set"] in sub and allm[GI[k_["d"]]]]
        for cn in ("P3L2G6", "P4L3G8"):
            kept, drop = caps_keep(raw_, sub, CAPS[cn], order, G); cnt = collections.Counter(w for w, _ in drop)
            tee(f"D3|{nm} {cn}: raw {len(raw_)} ({len(raw_)/max(allm.sum(),1):.2f}/day) kept {len(kept)} dropped {len(drop)} (P {cnt['P']} L {cnt['L']} G {cnt['G']}) | KEPT {summ_slips(kept)} | DROPPED {summ_slips([k_ for _, k_ in drop])}")
    # D2: classify slips of the ungated primary by leg gate status
    FM = {}
    for l in legs: FM[(str(l["d"]), l["pid"], l["b"][1], l["b"][0], l["line"])] = l
    sub0 = {"UDBR|ungated T.55 base", "UDHR|ungated T.55 base"}; raw0 = [k_ for k_ in slips if k_["set"] in sub0 and allm[GI[k_["d"]]]]
    kept0, drop0 = caps_keep(raw0, sub0, CAPS["P3L2G6"], order, G)
    for f, th in HEADG:
        cl = collections.defaultdict(list)
        for k_ in kept0:
            st = []
            for lg in k_["legs"]:
                l = FM.get((k_["d"], lg[0], lg[1], lg[2], lg[3])); v = float("nan") if l is None else l.get(f, float("nan")); st.append(None if v != v else v >= th)
            cl["allpass" if all(x is True for x in st) else ("hasNaN" if any(x is None for x in st) else "somefail")].append(k_)
            cl["size%d_%s" % (len(k_["legs"]), "allpass" if all(x is True for x in st) else ("hasNaN" if any(x is None for x in st) else "somefail"))].append(k_)
        tee(f"D2|primary kept slips by {f}>={th:g}: " + " | ".join(f"{k} {summ_slips(v)}" for k, v in sorted(cl.items())))
    # D4: per set contribution ungated vs gated (tr10, ebX)
    for nm in ("ungated T.55 base", "tr10>=0.6 T.55 base", "ebX_k8_w10>=0.03 T.55 base"):
        sub = {f"UDBR|{nm}", f"UDHR|{nm}"}
        if not all(x in byn for x in sub): continue
        raw_ = [k_ for k_ in slips if k_["set"] in sub and allm[GI[k_["d"]]]]; kept, drop = caps_keep(raw_, sub, CAPS["P3L2G6"], order, G)
        tee(f"D4|{nm} P3L2G6 kept by set: " + " | ".join(f"{fam} {'2P' if si == 0 else '4F'} {summ_slips([k_ for k_ in kept if k_['set'].startswith(fam) and k_['si'] == si])}" for fam in ("UDBR", "UDHR") for si in (0, 1)))
        pl_ = collections.Counter(); 
        for k_ in kept:
            for lg in k_["legs"]: pl_[(k_["d"], lg[0])] += 1
        byday = collections.defaultdict(int)
        for (d, pid), c in pl_.items(): byday[d] += 1
        tee(f"D4|{nm}: mean distinct players per betting day {np.mean(list(byday.values())):.1f}; mean slips/player/day {np.mean(list(pl_.values())):.2f}")
    # per-month ROI of the key variants
    for nm, cn in (("ungated T.55 base", "P3L2G6"), ("tr10>=0.6 T.55 base", "P3L2G6"), ("ebX_k8_w10>=0.03 T.55 base", "P3L2G6")):
        if (nm, cn) not in ser: continue
        p, s = ser[(nm, cn)]; segs = []
        for (y, m) in sorted(set((d.year, d.month) for d in G if d >= D("2025-10-01"))):
            mk = np.array([(d.year, d.month) == (y, m) for d in G]) & allm
            if s[mk].sum() > 0: segs.append(f"{y}-{m:02d} {int(s[mk].sum())}sl {100*p[mk].sum()/s[mk].sum():+.0f}%")
        tee(f"MONTHS|{nm} {cn}: " + "; ".join(segs))
        ix = np.where(ho9 & (s > 0))[0]; tee(f"HODAY|{nm} {cn}: " + " ".join(f"{str(G[i])[5:]}:{int(s[i])}sl/{p[i]:+.2f}u" for i in ix))
    # ---------------- placebo (gate .6 on both sets with shuffled features): primary caps and the T.53 big/relaxed variant
    n_ = len(legs); bm = {}; Bq = np.array([bm.setdefault(l["b"], len(bm)) for l in legs]); mon = np.array([l["d"].year * 12 + l["d"].month for l in legs]); g = mon * 1000 + Bq; o1 = np.lexsort((np.arange(n_), g))
    PF = tuple(f for f, th in HEADG if f in ("tr10", "trE", "trav", "ebX_k8_w10", "vtr10", "vtrE", "vtrav", "vebX_k8_w10")); ORIG = {f: np.array([l[f] for l in legs]) for f in PF}
    PV = [("T.55 base", .55, "base", "P3L2G6"), ("T.53 big", .53, "big", "P4L3G8")]; pl = []
    realv = {}
    for f, th in HEADG:
        if f not in PF: continue
        for lab, T, nmode, cn in PV:
            p, s = ser[(f"{f}>={th:g} {lab}", cn)]; p0, s0 = ser[(f"ungated {lab}" if lab != "T.55 base" else "ungated T.55 base", cn)]
            realv[(f, lab)] = (100 * p[allm].sum() / max(s[allm].sum(), 1), float((p - p0)[allm].mean()), float((p - base[0])[allm].mean()))
    for seed in range(NPL):
        rng = np.random.default_rng(9000 + seed); o2 = np.lexsort((rng.random(n_), g))
        for f in PF:
            new = np.empty(n_); new[o1] = ORIG[f][o2]
            for l, v in zip(legs, new): l[f] = float(v)
        R6.PC.clear(); vs = [(f"{f}>={th:g} {lab}", T, nmode, {0: (f, th), 1: (f, th)}) for f, th in HEADG if f in PF for lab, T, nmode, cn in PV]
        cf_, C2 = cfgs_for(vs, f"|pl{seed}"); r2 = R8.par8(cf_); b2 = {c["name"]: r for c, r in r2}; sl2 = collect14(b2, C2, G); o2n = list(C2); st = {}
        for f, th in HEADG:
            if f not in PF: continue
            for lab, T, nmode, cn in PV:
                nm = f"{f}>={th:g} {lab}"; p, s = ST.caps_series(sl2, {f"UDBR|{nm}|pl{seed}", f"UDHR|{nm}|pl{seed}"}, CAPS[cn], o2n, G)
                p0, s0 = ser[(f"ungated {lab}" if lab != "T.55 base" else "ungated T.55 base", cn)]
                st[(f, lab)] = (100 * p[allm].sum() / max(s[allm].sum(), 1), float((p - p0)[allm].mean()), float((p - base[0])[allm].mean()))
        pl.append(st); tee(f"PLACEBO14|seed {seed}: " + " ".join(f"{k[0]}/{k[1]} ROI {v[0]:+.1f} du {v[1]:+.3f}" for k, v in st.items()))
    for f in PF:
        for l, v in zip(legs, ORIG[f]): l[f] = float(v)
    R6.PC.clear()
    for k, rv in realv.items():
        a = np.array([p[k][0] for p in pl]); b = np.array([p[k][1] for p in pl])
        tee(f"PLACEBO14|{k[0]} {k[1]}: real ROI {rv[0]:+.1f} du/day vs own twin {rv[1]:+.3f} (vs primary {rv[2]:+.3f}) | placebo ROI mean {a.mean():+.1f} sd {a.std():.1f} max {a.max():+.1f}; du mean {b.mean():+.3f} sd {b.std():.3f} max {b.max():+.3f} | real exceeds ROI {100*np.mean(a < rv[0]):.0f}% du {100*np.mean(b < rv[1]):.0f}% of {len(a)}")
    tee(f"ALL14C|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
