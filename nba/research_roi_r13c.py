#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - ROI-finder ROUND 13, task 4: the trailing gate x the builder PRIMARY structure UDBR + UDHR under P3L2G6 caps (2026-12-22).
Uses the structure pipeline unchanged (research_structure_r10: R9/R8/R7/R6 chain engine, strict monthly WFA, real voids, UD price tables, caps_series P3L2G6) and adds ONLY:
 as-of trailing features on the 'ud_rank' leg dicts (tr5/10/15/20, trav, trc14, trb10: strictly earlier days) and a gate filter applied to the pool of each set AFTER the pool is built (a patched eval8).
 Writes only nba_research.x_roi_r13_lines (tee is redirected away from the structure tables, no cells/series tables are written).
Variants (frozen before the run): see VARIANTS. Placebo: tr10/tr5/trav shuffled within month x bucket, NPL seeds, same gate .6 on both sets.
Env: RUN NPL PROCS DEND (default 2026-12-21)."""
import os, sys, math, collections, datetime as dt, time
os.environ.setdefault("DEND", "2026-12-21")
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, psycopg
import research_structure_r10 as ST
R9, R8, R7, R6 = ST.R9, ST.R8, ST.R7, ST.R6
E = os.environ.get; D = dt.date.fromisoformat
RUN = E("RUN", "r13c"); NPL = int(E("NPL", "20")); _wc = None; T0 = time.time(); KEY = 2_000_000


def tee(*a):
    global _wc
    msg = " ".join(str(x) for x in a); print(msg, flush=True)
    try:
        if _wc is None:
            _wc = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
            _wc.execute("create table if not exists nba_research.x_roi_r13_lines(run text, mode text, ts timestamptz default now(), line text)")
        _wc.execute("insert into nba_research.x_roi_r13_lines(run,mode,line) values (%s,%s,%s)", (RUN + "_UDBR", "R13C", msg))
    except Exception as e: print("tee-fail", e, flush=True)


for _m in (ST, R9, R8, R7, R6): _m.tee = tee
ST.save_series = lambda *a, **k: None; R9.save_series = ST.save_series; R8.save_series = ST.save_series; R7.save_series = ST.save_series; R9.save_cells = lambda rows: None; ST.save_cells = lambda rows: None


# ------------------------------------------------------------------ features (same definitions as research_roi_r13.Tr / attach13, as-of strictly earlier days)
class Tr:
    def __init__(self, src, keys):
        self.keys = keys; day = src.groupby(keys + ["d"], sort=True).v.mean().reset_index(); day["gc"] = day.groupby(keys, sort=False).ngroup()
        self.gc = day.gc.values.astype(np.int64); self.d = day.d.values.astype(np.int64); self.v = day.v.values.astype(float); self.key = self.gc * KEY + self.d
        self.ng = int(self.gc.max()) + 1; self.gst = np.searchsorted(self.gc, np.arange(self.ng)); self.cs = np.r_[0.0, np.cumsum(self.v)]; self.gm = day.drop_duplicates("gc")[keys + ["gc"]]

    def locate(self, leg):
        L = leg[self.keys + ["d"]].merge(self.gm, on=self.keys, how="left"); gc = L.gc.values; ok = ~np.isnan(gc); gci = np.where(ok, gc, 0).astype(np.int64); dd = L.d.values.astype(np.int64)
        return dict(ok=ok, gc=gci, d=dd, hi=np.searchsorted(self.key, gci * KEY + dd, side="left"), st=self.gst[gci])

    def last(self, loc, w, minp):
        lo = np.maximum(loc["st"], loc["hi"] - w); n = loc["hi"] - lo; val = (self.cs[loc["hi"]] - self.cs[lo]) / np.maximum(n, 1); return np.where(loc["ok"] & (n >= minp), val, np.nan)

    def cal(self, loc, k, minp):
        lo = np.searchsorted(self.key, loc["gc"] * KEY + loc["d"] - k, side="left"); n = loc["hi"] - lo; val = (self.cs[loc["hi"]] - self.cs[lo]) / np.maximum(n, 1); return np.where(loc["ok"] & (n >= minp), val, np.nan)


FEATS = ("tr5", "tr10", "tr15", "tr20", "trav", "trc14", "trb10")


def attach(raw, legs):
    idx = [i for i, r in enumerate(raw) if not r[11]]
    src = pd.DataFrame({"pid": [raw[i][8] for i in idx], "prop": [raw[i][2] for i in idx], "side": [raw[i][1] for i in idx], "d": [raw[i][0].toordinal() for i in idx], "v": [raw[i][4] for i in idx]})
    leg = pd.DataFrame({"pid": [l["pid"] for l in legs], "prop": [l["b"][1] for l in legs], "side": [l["b"][0] for l in legs], "d": [l["d"].toordinal() for l in legs]})
    t1 = Tr(src, ["pid", "prop", "side"]); loc = t1.locate(leg); F = {}
    for w, mp in ((5, 3), (10, 6), (15, 9), (20, 12)): F[f"tr{w}"] = t1.last(loc, w, mp)
    F["trav"] = np.where(np.isfinite(F["tr5"]) & np.isfinite(F["tr10"]), (F["tr5"] + F["tr10"]) / 2, np.nan); F["trc14"] = t1.cal(loc, 14, 3)
    sb = src.copy(); sb["v"] = np.where(sb.side == "Over", sb.v, 1.0 - sb.v); t2 = Tr(sb[["pid", "prop", "d", "v"]], ["pid", "prop"]); l2 = t2.locate(leg); p = t2.last(l2, 10, 6); ov = leg.side.values == "Over"
    F["trb10"] = np.where(ov, p, 1.0 - p)
    for k, a in F.items():
        for i, l in enumerate(legs): l[k] = float(a[i]) if a[i] == a[i] else float("nan")
    tee("FEATS|attached to %d legs: " % len(legs) + " ".join(f"{k}:{np.isfinite(a).mean():.2f}" for k, a in F.items()))
    return F


# ------------------------------------------------------------------ patched evaluator: identical to R8.eval8 plus per-set gate cfg['gates'] = {set_index: (feature, thr)}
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

# (name, T, gates-on-set-index {0: 2-pick Power x2, 1: 4-pick Flex x1})
G6 = lambda f, th, sets=(0, 1): {i: (f, th) for i in sets}
VARIANTS = [("ungated", .55, {}), ("tr10>=.6 both", .55, G6("tr10", .6)), ("tr10>=.55 both", .55, G6("tr10", .55)), ("tr10>=.65 both", .55, G6("tr10", .65)), ("tr5>=.6 both", .55, G6("tr5", .6)),
            ("trav>=.6 both", .55, G6("trav", .6)), ("trb10>=.6 both", .55, G6("trb10", .6)), ("trc14>=.6 both", .55, G6("trc14", .6)), ("tr15>=.6 both", .55, G6("tr15", .6)), ("tr20>=.6 both", .55, G6("tr20", .6)),
            ("tr10>=.6 2P only", .55, G6("tr10", .6, (0,))), ("tr10>=.6 4F only", .55, G6("tr10", .6, (1,))),
            ("T.53 tr10>=.6 both", .53, G6("tr10", .6)), ("T.52 tr10>=.6 both", .52, G6("tr10", .6)), ("T.50 tr10>=.6 both", .50, G6("tr10", .6)), ("T.57 tr10>=.6 both", .57, G6("tr10", .6)), ("T.53 ungated", .53, {}), ("T.57 ungated", .57, {})]


def drought(p, s, mk):
    b = (s > 0) & mk; x = p[b]; cs = np.cumsum(x); peak = 0.0; cur = 0; best = 0
    for v in cs:
        if v > peak: peak = v; cur = 0
        else: cur += 1
        best = max(best, cur)
    return best


def cfgs_for(variants, tagsfx=""):
    out = []; C = {}
    for nm, T, gt in variants:
        for fam, key in (("UDBR", "sr"), ("UDHR", "rav_hand_shr")):
            name = f"{fam}|{nm}{tagsfx}"; sets = R9.udb_sets(T, key); out.append(ST.mk8(name, "ud_rank", sets, "chain", gates=gt)); C[name] = ("ud_rank", sets, "chain", "UD")
    return out, C


def series_for(res, C, variants, G, tagsfx=""):
    byn = {c["name"]: r for c, r in res}; slips = ST.collect_slips(byn, {k: C[k] for k in C if k in byn}, G); order = list(C); out = {}
    for nm, T, gt in variants:
        a, b = f"UDBR|{nm}{tagsfx}", f"UDHR|{nm}{tagsfx}"
        if a in byn and b in byn:
            out[nm] = ST.caps_series(slips, {a, b}, (3, 2, 6), order, G)
            P1, S1 = R8.pnl(byn[a]["recs"], 2, "UD"); out["UDBR alone|" + nm] = (P1.sum(0), S1.sum(0)); P2, S2 = R8.pnl(byn[b]["recs"], 2, "UD"); out["UDHR alone|" + nm] = (P2.sum(0), S2.sum(0))
    return out


def main():
    rawu, rawp = ST.setup_core(ud_only=True); tee(f"SETUP13C|raw rows {len(rawu)}")
    ST.DAILY["on"] = False; R8.build_ds8("ud_rank", rawu, "r5hre", True, "rank"); R7.set_days(); ST.make_masks(); G = R6.GDAYS; M = ST.M
    legs = R6.DS["ud_rank"]["legs"]; F = attach(rawu, legs)
    tee(f"COMBO13|days {len(G)} {G[0]}..{G[-1]} regular days {int(M['nonpo'].sum())} HO days {int(M['HO'].sum())}; primary = UDBR(sr)+UDHR(rav_hand_shr) each UD2 Power x2 + UD4 Flex x1, caps P3L2G6; gates applied to the pool after qualification")
    cfgs, C = cfgs_for(VARIANTS); res = R8.par8(cfgs); ser = series_for(res, C, VARIANTS, G)
    base = ser["ungated"]
    for nm, (p, s) in ser.items():
        r = ST.describe("COMBO", nm, "M", p, s, save=False, quiet=True)
        if not r: tee(f"COMBO13|{nm}: n/a"); continue
        dr = drought(p, s, M["all"]); f = lambda z: "na" if z != z else "%+.1f" % z
        tee(f"COMBO13|{nm}: spd {r['spd']:.2f} slips {r['nsl']} ROI {r['roi']:+.1f} defl {r['defl']:+.1f} boot90 [{r['lo']:+.1f},{r['hi']:+.1f}] | 25/26 {f(r['h1'])} 26/27 {f(r['h2'])} HO12-10..21 {f(r['ho'])} (n {r['ho_n']}) last5d {f(r['hob'])} ({r['hob_n']}) | betting days {r['nd']} lose {r['lose']:.0f}% run {r['run']} dd {r['dd']:.1f}u drought {dr}d | strict {'PASS' if r['strict'] else 'fail'}")
        if nm != "ungated" and not nm.startswith(("UDBR alone", "UDHR alone")):
            q = ST.paired_roi(base[0], base[1], p, s, M["nonpo"]); q2 = ST.paired_roi(base[0], base[1], p, s, M["HO"])
            tee(f"COMBO13|PAIR {nm} minus ungated: dROI {q['d_roi']:+.1f} [{q['lo']:+.1f},{q['hi']:+.1f}] P(d>0) {q['p']:.2f} du/day {q['d_pd']:+.3f} [{q['pd_lo']:+.3f},{q['pd_hi']:+.3f}] | HO12-10..21 dROI {q2['d_roi']:+.1f} [{q2['lo']:+.1f},{q2['hi']:+.1f}] ({q2['n']}d)")
    # per-month ROI of the lead variant and its twin
    for nm in ("ungated", "tr10>=.6 both", "T.53 tr10>=.6 both"):
        p, s = ser[nm]; segs = []
        for (y, m) in sorted(set((d.year, d.month) for d in G if d >= D("2025-10-01"))):
            mk = np.array([(d.year, d.month) == (y, m) for d in G]) & M["nonpo"]
            if s[mk].sum() > 0: segs.append(f"{y}-{m:02d} {int(s[mk].sum())}sl {100*p[mk].sum()/s[mk].sum():+.0f}%")
        tee(f"COMBO13|MONTHS {nm}: " + "; ".join(segs))
    # holdout day detail
    for nm in ("ungated", "tr10>=.6 both"):
        p, s = ser[nm]; ix = np.where(M["HO"] & (s > 0))[0]; tee(f"COMBO13|HODAY {nm}: " + " ".join(f"{str(G[i])[5:]}:{int(s[i])}sl/{p[i]:+.2f}u" for i in ix))
    # placebo: shuffle the features within (month, bucket); gate .6 on both sets for tr10 / tr5 / trav; statistic = ROI and du/day vs ungated (IS = all regular days)
    n_ = len(legs); bm = {}; Bq = np.array([bm.setdefault(l["b"], len(bm)) for l in legs]); mon = np.array([l["d"].year * 12 + l["d"].month for l in legs]); g = mon * 1000 + Bq; o1 = np.lexsort((np.arange(n_), g))
    ORIG = {f: np.array([l[f] for l in legs]) for f in ("tr10", "tr5", "trav")}; pv = [("tr10 .6", G6("tr10", .6)), ("tr5 .6", G6("tr5", .6)), ("trav .6", G6("trav", .6))]
    real = {}
    for nm, key_ in (("tr10 .6", "tr10>=.6 both"), ("tr5 .6", "tr5>=.6 both"), ("trav .6", "trav>=.6 both")):
        p, s = ser[key_]; real[nm] = (100 * p[M["nonpo"]].sum() / max(s[M["nonpo"]].sum(), 1), float((p - base[0])[M["nonpo"]].mean()), float(100 * p[M["HO"]].sum() / max(s[M["HO"]].sum(), 1)))
    pl = []
    for seed in range(NPL):
        rng = np.random.default_rng(5000 + seed); o2 = np.lexsort((rng.random(n_), g))
        for f in ORIG:
            new = np.empty(n_); new[o1] = ORIG[f][o2]
            for l, v in zip(legs, new): l[f] = float(v)
        R6.PC.clear(); vs = [(nm, .55, gt) for nm, gt in pv]; cf_, C2 = cfgs_for(vs, f"|pl{seed}"); r2 = R8.par8(cf_); sr = series_for(r2, C2, vs, G, f"|pl{seed}"); st = {}
        for nm, _, _ in vs:
            p, s = sr[nm]; st[nm] = (100 * p[M["nonpo"]].sum() / max(s[M["nonpo"]].sum(), 1), float((p - base[0])[M["nonpo"]].mean()))
        pl.append(st); tee(f"COMBO13|PLACEBO seed {seed}: " + " ".join(f"{k} ROI {v[0]:+.1f} du {v[1]:+.3f}" for k, v in st.items()))
    for f in ORIG:
        for l, v in zip(legs, ORIG[f]): l[f] = float(v)
    R6.PC.clear()
    for nm in real:
        a = np.array([p[nm][0] for p in pl]); b = np.array([p[nm][1] for p in pl])
        tee(f"COMBO13|PLACEBO {nm} on primary P3L2G6: real ROI {real[nm][0]:+.1f} du/day gain {real[nm][1]:+.3f} (HO {real[nm][2]:+.1f}) | placebo ROI mean {a.mean():+.1f} sd {a.std():.1f} max {a.max():+.1f}; du gain mean {b.mean():+.3f} sd {b.std():.3f} max {b.max():+.3f} | real exceeds ROI {100*np.mean(a < real[nm][0]):.0f}% du {100*np.mean(b < real[nm][1]):.0f}% of {len(a)}")
    tee(f"ALL13C|DONE {time.time()-T0:.0f}s")


if __name__ == "__main__": main()
