#!/usr/bin/env python3
"""GAP C01 - as-of Over source by prop x line type (read-only; nba_research.x_gap_c01_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

def asof_cell(L, RK=5, k=150, valcol="v"):
    """as-of EB value of cell (prop, lt, side) over legs rank<=RK from strictly earlier days."""
    L2 = L.sort_values("d", kind="stable"); cv = pd.Series(np.nan, index=L2.index); cn = pd.Series(0.0, index=L2.index)
    S = collections.defaultdict(lambda: [0.0, 0]); G = collections.defaultdict(lambda: [0.0, 0])
    for d, g in L2.groupby("d", sort=True):
        for i, s, p, lt in zip(g.index, g["side"], g["prop"], g["lt"]):
            a = S[(p, lt, s)]; gg = G[lt]
            if a[1] > 0 and gg[1] > 0: cv[i] = (a[0] + k * gg[0] / gg[1]) / (a[1] + k); cn[i] = a[1]
        sub = g[g["rk"] <= RK]
        for s, p, lt, v in zip(sub["side"], sub["prop"], sub["lt"], sub[valcol]):
            a = S[(p, lt, s)]; a[0] += v; a[1] += 1; gg = G[lt]; gg[0] += v; gg[1] += 1
    return cv.reindex(L.index), cn.reindex(L.index)

def main():
    c = conn(); L = load_legs(c); tmm = team_map(c); L = L.reset_index(drop=True)
    L["qual"] = asof_qual(L).values; L["cellv"], L["celln"] = [x.values for x in asof_cell(L)]
    L["over"] = L.side.str.lower().str.startswith("o"); L["lroi"] = L.v - 1
    P("legs", len(L), "qual", int(L.qual.sum()), "qual over share", float(L[L.qual].over.mean()), "by season", L[L.qual].season.value_counts().to_dict())
    # --- leg-level residual by cell (rank<=5)
    R = L[L.rk <= 5]; rows = []
    for (p, lt, s), g in R.groupby(["prop", "lt", "side"]):
        for seas in ["25/26", "26/27"]:
            h = g[g.season == seas]
            if len(h) >= 150: b = day_boot(h.d, h.lroi.values); rows.append(dict(prop=p, lt=lt, side=s, season=seas, n=len(h), leg_roi_pct=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"], hre=float(h.hre.mean()), hit=float(h.won.mean())))
    CELL = pd.DataFrame(rows); both = CELL.pivot_table(index=["prop", "lt", "side"], columns="season", values="leg_roi_pct").dropna()
    both["pos_both"] = (both["25/26"] > 0) & (both["26/27"] > 0); P("cells positive in both seasons:", int(both.pos_both.sum()), "of", len(both)); pr(both.reset_index(), "cell leg ROI% (rank<=5)", 2)
    ov = L[L.over & (L.rk <= 5)]; un = L[~L.over & (L.rk <= 5)]
    for nm, g in [("Over rk<=5", ov), ("Under rk<=5", un), ("Over qual", ov[ov.qual]), ("Under qual", un[un.qual])]:
        for seas in ["25/26", "26/27"]:
            h = g[g.season == seas]; b = day_boot(h.d, h.lroi.values); P(f"LEG {nm} {seas}: n={len(h)} legROI={100*b['mean']:+.2f}% CI90[{100*b['p5']:+.2f},{100*b['p95']:+.2f}]")
    # --- variants
    Ts = [0.50, 0.52, 0.54, 0.56]; base = (L.qual.values, "hre"); V = {"over_drop_global": (L.qual.values & ~L.over.values, "hre")}
    for T in Ts:
        keepo = np.where(L.over.values, (L.cellv.values >= T) & (L.celln.values >= 50), True)
        V[f"cell_over_T{T}"] = (L.qual.values & keepo, "hre")
        keepb = (L.cellv.values >= T) & (L.celln.values >= 50)
        V[f"cell_both_T{T}"] = (L.qual.values & keepb, "hre")
    # leg-level kept vs dropped Over (G1 flavour)
    rows = []
    for T in Ts:
        qo = L[L.qual & L.over & (L.celln >= 50)]; kept = qo[qo.cellv >= T]; drop = qo[qo.cellv < T]
        for seas in ["25/26", "26/27"]:
            k_, d_ = kept[kept.season == seas], drop[drop.season == seas]
            if len(k_) < 100 or len(d_) < 100: rows.append(dict(T=T, season=seas, n_kept=len(k_), n_drop=len(d_))); continue
            dk = k_.groupby("d").lroi.mean(); dd = d_.groupby("d").lroi.mean(); j = pd.concat([dk, dd], axis=1, keys=["k", "d"]).dropna()
            b = day_boot(j.index, (j.k - j.d).values) if len(j) > 15 else dict(mean=np.nan, p5=np.nan, p95=np.nan)
            rows.append(dict(T=T, season=seas, n_kept=len(k_), n_drop=len(d_), roi_kept=100 * k_.lroi.mean(), roi_drop=100 * d_.lroi.mean(), diff_pp=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"]))
    KD = pd.DataFrame(rows); pr(KD, "G1 qualified Over legs: kept vs dropped by per-cell as-of rule (leg ROI diff, day-paired)", 2)
    # nested monthly threshold
    months = L.d.map(lambda d: d.strftime("%Y-%m")); nest = np.ones(len(L), bool); picks = {}
    qo = L.qual & L.over & (L.celln >= 50)
    for mo in sorted(months.unique()):
        prev = qo & (months < mo).values
        if prev.sum() < 300: continue
        best = max(Ts, key=lambda T: float((L.lroi[prev & (L.cellv >= T)]).sum())); picks[mo] = best
        ix = (months == mo).values; nest[ix] = np.where(L.over.values[ix], (L.cellv.values[ix] >= best) & (L.celln.values[ix] >= 50), True)
    V["nested_cell_over"] = (L.qual.values & nest, "hre"); P("NESTED T by month", picks)
    MT, PD, allr = slip_family(L, tmm, base, V, "underdog", tag="C01")
    pr(MT[MT.variant.isin(["BASE", "over_drop_global", "cell_over_T0.52", "cell_over_T0.54", "cell_both_T0.52", "nested_cell_over"])], "SLIP metrics (UD pool, as-of qualification T.55 RK5)", 2)
    pr(PD, "PAIRED vs BASE (dROI in % points of base slips; G2 flags)", 2)
    # placebo for best variant on 2P and 4F
    best = PD[PD.struct.isin(["2P", "4F"])].sort_values("dROI", ascending=False).iloc[0]; P("best variant", best.variant, best.struct, f"dROI={best.dROI:+.2f}")
    sts = [(2, False), (4, True)]; bres = run_slips(L, base[0], "hre", tmm, "underdog", sts); pls = []
    cv = L.cellv.values.copy()
    for it in range(20):
        Lp = L.copy(); Lp["cellv"] = permute_within(Lp, "cellv", by=("d", "prop"), seed=it)
        T = float(best.variant.split("T")[-1]) if "T" in best.variant else 0.52
        keepo = np.where(Lp.over.values, (Lp.cellv.values >= T) & (Lp.celln.values >= 50), True)
        vr = run_slips(Lp, L.qual.values & keepo, "hre", tmm, "underdog", sts); pls.append(paired_report(bres[(4, True) if best.struct == "4F" else (2, False)], vr[(4, True) if best.struct == "4F" else (2, False)])["dROI"])
    P(f"PLACEBO dROI {best.struct}: real={best.dROI:+.2f} placebo mean {np.mean(pls):+.2f} p90 {np.percentile(pls,90):+.2f} max {np.max(pls):+.2f}")
    for nm, df in [("cells", both.reset_index()), ("keptdrop", KD), ("metrics", MT), ("paired", PD)]: save_table(c, f"c01_{nm}", df)
    P("DONE C01")
if __name__ == "__main__": main()
