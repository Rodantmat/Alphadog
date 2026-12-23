#!/usr/bin/env python3
"""RESEARCH (READ-ONLY) - ROI-finder ROUND 14 shared feature module (no database access, no builder imports).
Builds as-of (strictly earlier days) trailing features on a list of leg dicts from the raw graded rows:
  tr5, tr10 (same side outcome mean, last N appearance-days, min 3/6), trE (EWMA alpha .15, min 6), trav = (tr5+tr10)/2, trb10 (both sides pooled, oriented),
  EB at the LINE-BUCKET level (new in r14): every past row of the same player/prop/side is compared to what its OWN line bucket (prop, side, floor(line)) paid as-of that day
  (two-level shrunk base rate: bucket -> prop-side -> .5), excess_i = won_i - p_bucket_asof(day_i); then
     ebX_k{K}_w{W} = sum(excess over the last W appearance-days) / (n + K)      (empirical-Bayes shrunk excess, 0 = nothing known, needs n >= 3)
     ebA_k{K}_w{W} = (sum(won over last W days) + K * p0_current_bucket) / (n + K)  (shrunk absolute hit rate toward the CURRENT line bucket's as-of base rate)
  p0 (current bucket as-of base rate), nW (appearance-days available in the window).
Raw row layout (both chains): r[0]=date r[1]=side r[2]=prop r[3]=line_type r[4]=won r[8]=pid r[11]=void ; lines = parallel list of line values (or r[12] for the structure chain)."""
import numpy as np, pandas as pd, math

KEY = 2_000_000
EBK = (4, 8, 16); EBW = (5, 10, 20)
K0 = 40.0    # bucket -> prop-side shrink; K00 = 50 prop-side -> .5
K00 = 50.0


class Tr:
    def __init__(self, src, keys):
        self.keys = keys
        day = src.groupby(keys + ["d"], sort=True).v.mean().reset_index()
        day["gc"] = day.groupby(keys, sort=False).ngroup(); self.day = day
        self.gc = day.gc.values.astype(np.int64); self.d = day.d.values.astype(np.int64); self.v = day.v.values.astype(float)
        self.key = self.gc * KEY + self.d; self.ng = int(self.gc.max()) + 1 if len(day) else 0
        self.gst = np.searchsorted(self.gc, np.arange(self.ng)); self.cs = np.r_[0.0, np.cumsum(self.v)]
        self.gm = day.drop_duplicates("gc")[keys + ["gc"]]

    def locate(self, leg):
        L = leg[self.keys + ["d"]].merge(self.gm, on=self.keys, how="left"); gc = L.gc.values; ok = ~np.isnan(gc)
        gci = np.where(ok, gc, 0).astype(np.int64); dd = L.d.values.astype(np.int64)
        hi = np.searchsorted(self.key, gci * KEY + dd, side="left"); st = self.gst[gci] if self.ng else np.zeros(len(L), int)
        return dict(ok=ok, gc=gci, d=dd, hi=hi, st=st)

    def last(self, loc, w, minp):
        lo = np.maximum(loc["st"], loc["hi"] - w); n = loc["hi"] - lo; val = (self.cs[loc["hi"]] - self.cs[lo]) / np.maximum(n, 1)
        return np.where(loc["ok"] & (n >= minp), val, np.nan)

    def lastsn(self, loc, w):
        lo = np.maximum(loc["st"], loc["hi"] - w); n = loc["hi"] - lo; s = self.cs[loc["hi"]] - self.cs[lo]
        return np.where(loc["ok"], s, 0.0), np.where(loc["ok"], n, 0)

    def ewma(self, loc, alpha=.15, minp=6):
        e = np.zeros(len(self.v)); prev = 0.0; pg = -1
        for i in range(len(self.v)):
            if self.gc[i] != pg: prev = self.v[i]; pg = self.gc[i]
            else: prev = alpha * self.v[i] + (1 - alpha) * prev
            e[i] = prev
        h1 = np.maximum(loc["hi"] - 1, 0); n = loc["hi"] - loc["st"]
        return np.where(loc["ok"] & (n >= minp), e[h1], np.nan)


class Cum:
    """as-of (strictly earlier days) sum / count of won per group key"""
    def __init__(self, df, keys):
        self.keys = keys
        g = df.groupby(keys + ["d"], sort=True).won.agg(["sum", "count"]).reset_index(); g["gc"] = g.groupby(keys, sort=False).ngroup()
        self.gc = g.gc.values.astype(np.int64); self.key = self.gc * KEY + g.d.values.astype(np.int64); self.ng = int(self.gc.max()) + 1
        self.gst = np.searchsorted(self.gc, np.arange(self.ng)); self.cs = np.r_[0.0, np.cumsum(g["sum"].values.astype(float))]; self.cn = np.r_[0.0, np.cumsum(g["count"].values.astype(float))]
        self.gm = g.drop_duplicates("gc")[keys + ["gc"]]

    def query(self, q, d):
        L = q[self.keys].merge(self.gm, on=self.keys, how="left"); gc = L.gc.values; ok = ~np.isnan(gc); gci = np.where(ok, gc, 0).astype(np.int64)
        hi = np.searchsorted(self.key, gci * KEY + d.astype(np.int64), side="left"); st = self.gst[gci]
        s = np.where(ok, self.cs[hi] - self.cs[st], 0.0); n = np.where(ok, self.cn[hi] - self.cn[st], 0.0)
        return s, n


def lbucket(line):
    return np.where(np.isfinite(line), np.floor(np.where(np.isfinite(line), line, 0.0)), -1.0)


def base_rate(cb, cps, q, d):
    """two-level shrunk as-of hit rate of the bucket (prop, side, floor(line)) of the query rows q (cols prop, side, lb) on day d"""
    s2, n2 = cps.query(q, d); p2 = (s2 + K00 * .5) / (n2 + K00)
    s1, n1 = cb.query(q, d); return (s1 + K0 * p2) / (n1 + K0)


def build(raw, lines, legs, want_eb=True):
    idx = [i for i, r in enumerate(raw) if not r[11]]
    src = pd.DataFrame({"pid": [raw[i][8] for i in idx], "prop": [raw[i][2] for i in idx], "side": [raw[i][1] for i in idx], "d": [raw[i][0].toordinal() for i in idx],
                        "v": [float(raw[i][4]) for i in idx], "line": [np.nan if lines[i] is None else float(lines[i]) for i in idx]})
    LM = {}
    for r, l_ in zip(raw, lines):
        k = (r[0], r[8], r[2], r[1], r[3])
        if l_ is not None and (k not in LM or l_ < LM[k]): LM[k] = l_
    leg = pd.DataFrame({"pid": [l["pid"] for l in legs], "prop": [l["b"][1] for l in legs], "side": [l["b"][0] for l in legs], "d": [l["d"].toordinal() for l in legs],
                        "line": [LM.get((l["d"], l["pid"], l["b"][1], l["b"][0], l["b"][2]), np.nan) for l in legs]})
    F = {}
    t1 = Tr(src[["pid", "prop", "side", "d", "v"]], ["pid", "prop", "side"]); loc = t1.locate(leg)
    F["tr5"] = t1.last(loc, 5, 3); F["tr10"] = t1.last(loc, 10, 6); F["trE"] = t1.ewma(loc, .15, 6)
    F["trav"] = np.where(np.isfinite(F["tr5"]) & np.isfinite(F["tr10"]), (F["tr5"] + F["tr10"]) / 2, np.nan)
    sb = src.copy(); sb["v"] = np.where(sb.side == "Over", sb.v, 1.0 - sb.v)
    t2 = Tr(sb[["pid", "prop", "d", "v"]], ["pid", "prop"]); loc2 = t2.locate(leg); ov = (leg.side.values == "Over"); p = t2.last(loc2, 10, 6); F["trb10"] = np.where(ov, p, 1.0 - p)
    if want_eb:
        # ---- line-bucket base rates (as-of)
        sd = src.rename(columns={"v": "won"}).copy(); sd["lb"] = lbucket(sd.line.values)
        cb = Cum(sd[["prop", "side", "lb", "d", "won"]], ["prop", "side", "lb"]); cps = Cum(sd[["prop", "side", "d", "won"]], ["prop", "side"])
        pe = base_rate(cb, cps, sd[["prop", "side", "lb"]], sd.d.values)           # expectation for each historical row on its own day
        sd["v"] = sd.won.values - pe
        t3 = Tr(sd[["pid", "prop", "side", "d", "v"]], ["pid", "prop", "side"]); loc3 = t3.locate(leg)
        leg["lb"] = lbucket(leg.line.values); p0 = base_rate(cb, cps, leg[["prop", "side", "lb"]], leg.d.values); F["p0"] = p0
        for W in EBW:
            s, n = t3.lastsn(loc3, W); F[f"n{W}"] = n.astype(float)
            for K in EBK: F[f"ebX_k{K}_w{W}"] = np.where(n >= 3, s / (n + K), np.nan)
        for W in (10,):
            sw, n = t1.lastsn(loc, W)
            for K in EBK: F[f"ebA_k{K}_w{W}"] = np.where(n >= 3, (sw + K * p0) / (n + K), np.nan)
    for k, a in F.items():
        for i, l in enumerate(legs): l[k] = float(a[i]) if a[i] == a[i] else float("nan")
    return F


VETO_SRC = ("tr5", "tr10", "trE", "trav", "trb10", "ebX_k4_w5", "ebX_k4_w10", "ebX_k8_w5", "ebX_k8_w10", "ebX_k8_w20", "ebX_k16_w10", "ebA_k8_w10", "ebA_k4_w10")


def add_veto(F, legs):
    """veto form (post-hoc, motivated by the r14c D2 diagnostic): v<name> = feature, but legs with NO history (NaN) pass (value 1.0). Gate v<name> >= thr then removes only KNOWN-cold legs."""
    out = {}
    for k in VETO_SRC:
        if k not in F: continue
        a = np.where(np.isfinite(F[k]), F[k], 1.0); out["v" + k] = a
        for i, l in enumerate(legs): l["v" + k] = float(a[i])
    return out
