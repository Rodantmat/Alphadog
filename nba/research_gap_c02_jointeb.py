#!/usr/bin/env python3
"""GAP C02 - joint EB shrink across rank neighbours and the other side (read-only; nba_research.x_gap_c02_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

def joint_eb(L, ks=(50, 100, 200), RK=5, wn=0.5, wo=0.5):
    """as-of (strictly earlier days) estimates per leg. returns dict name -> array.
    bucket_k150: cell (side,prop,lt,rk) value EB k=150 to global (lt,rk); joint_k: kernel over rk+-1 (wn) and other side (wo)."""
    L2 = L.sort_values("d", kind="stable"); n_ = len(L2); out = {f"{m}": np.full(len(L), np.nan) for m in ["bucket150"] + [f"joint{k}" for k in ks] + [f"jointside{k}" for k in ks]}
    pos = pd.Series(np.arange(len(L)), index=L.index)
    C = collections.defaultdict(lambda: [0.0, 0]); G = collections.defaultdict(lambda: [0.0, 0])
    other = {"Over": "Under", "Under": "Over", "over": "under", "under": "over"}
    for d, g in L2.groupby("d", sort=True):
        sub = g[g["rk"] <= RK]
        for i, s, p, lt, rk, v in zip(sub.index, sub["side"], sub["prop"], sub["lt"], sub["rk"].astype(int), sub["v"]):
            gg = G[(lt, rk)]
            if gg[1] < 50: continue
            g0 = gg[0] / gg[1]; a = C[(s, p, lt, rk)]; j = pos[i]
            out["bucket150"][j] = (a[0] + 150 * g0) / (a[1] + 150)
            R = a[0]; N = a[1]; R2 = a[0]; N2 = a[1]
            for dr in (-1, 1):
                b = C.get((s, p, lt, rk + dr))
                if b: R += wn * b[0]; N += wn * b[1]; R2 += wn * b[0]; N2 += wn * b[1]
            o = C.get((other.get(s, s), p, lt, rk))
            if o: R2 += wo * o[0]; N2 += wo * o[1]
            for k in ks:
                out[f"joint{k}"][j] = (R + k * g0) / (N + k); out[f"jointside{k}"][j] = (R2 + k * g0) / (N2 + k)
        for s, p, lt, rk, v in zip(sub["side"], sub["prop"], sub["lt"], sub["rk"].astype(int), sub["v"]):
            a = C[(s, p, lt, rk)]; a[0] += v; a[1] += 1; gg = G[(lt, rk)]; gg[0] += v; gg[1] += 1
    return out

def main():
    c = conn(); L = load_legs(c).reset_index(drop=True); tmm = team_map(c)
    L["qual"] = asof_qual(L).values; est = joint_eb(L)
    for k_, v_ in est.items(): L["e_" + k_] = v_
    R = L[(L.rk <= 5) & L.e_bucket150.notna()].copy(); P("scored legs rk<=5", len(R), R.season.value_counts().to_dict())
    rows = []
    for seas in ["25/26", "26/27", "both"]:
        S = R if seas == "both" else R[R.season == seas]
        b0 = brier(S.e_bucket150.values, S.v.values); pb = np.clip(S.e_bucket150.values / S.mm.values, 0.02, 0.98); l0 = logloss(pb, S.won.values)
        for nm in [c_ for c_ in S.columns if c_.startswith("e_joint")]:
            ok = S[nm].notna().values; b1 = brier(S[nm].values[ok], S.v.values[ok]); pj = np.clip(S[nm].values[ok] / S.mm.values[ok], 0.02, 0.98); l1 = logloss(pj, S.won.values[ok])
            d1 = day_boot(S.d.values[ok], b0[ok] - b1); d2 = day_boot(S.d.values[ok], l0[ok] - l1)
            rows.append(dict(season=seas, est=nm[2:], n=int(ok.sum()), dMSE_v_x1e4=1e4 * d1["mean"], p5=1e4 * d1["p5"], p95=1e4 * d1["p95"], dLL_x1e4=1e4 * d2["mean"], LLp5=1e4 * d2["p5"], LLp95=1e4 * d2["p95"]))
    G1 = pd.DataFrame(rows); pr(G1, "G1 leg-level improvement vs bucket EB k150 (positive = joint better): MSE of v and log-loss of p=v/mm", 2)
    # placebo for leg-level: permute joint est within day x prop
    for nm in ["e_joint100", "e_jointside100"]:
        S = R[R[nm].notna()]; real = (brier(S.e_bucket150.values, S.v.values) - brier(S[nm].values, S.v.values)).mean(); pl = []
        for it in range(20):
            pp = permute_within(S.reset_index(drop=True), nm, seed=it); pl.append((brier(S.e_bucket150.values, S.v.values) - brier(pp, S.v.values)).mean())
        P(f"PLACEBO {nm}: real dMSE={real*1e4:+.2f}e-4 placebo mean {np.mean(pl)*1e4:+.2f} p90 {np.percentile(pl,90)*1e4:+.2f} max {np.max(pl)*1e4:+.2f}")
    # slip level: qualification by joint estimate vs T
    def qmask(col, T, minn=0): return (L.rk <= 5).values & (L[col].values >= T)
    V = {}
    for col in ["e_joint50", "e_joint100", "e_joint200", "e_jointside100"]:
        for T in [0.54, 0.55, 0.56]: V[f"{col[2:]}_T{T}"] = (qmask(col, T), "hre")
    V["bucket150_T.55"] = (qmask("e_bucket150", 0.55), "hre")
    for col in ["e_joint100"]:
        L["kv"] = np.where(L[col].notna(), L[col], np.nan); V["joint100_fillkey_T.55"] = (qmask(col, 0.55), "kv")
    L["kv"] = L["e_joint100"].fillna(0.0)
    MT, PD, allr = slip_family(L, tmm, (L.qual.values, "hre"), V, "underdog", tag="C02")
    pr(MT[MT.variant.isin(["BASE", "bucket150_T.55", "joint100_T0.55", "joint50_T0.55", "jointside100_T0.55", "joint100_fillkey_T.55"])], "SLIP metrics", 2)
    pr(PD[(PD.struct.isin(["2P", "4F"]))], "PAIRED vs BASE (asof_qual EB k150 T.55) 2P and 4F", 2)
    pr(PD[PD.G2], "G2 passes", 2)
    P("G2 pass count", int(PD.G2.sum()), "of", len(PD))
    for nm, df in [("g1", G1), ("metrics", MT), ("paired", PD)]: save_table(c, f"c02_{nm}", df)
    P("DONE C02")
if __name__ == "__main__": main()
