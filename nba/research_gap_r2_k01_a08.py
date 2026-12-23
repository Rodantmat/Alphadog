#!/usr/bin/env python3
"""GAP round 2 - K01 per-player rung choice (UD regular/lower/higher) and A08 void probability model (leg-level; slip stage not testable in the pool evaluator, see log). Tables nba_research.x_gap_r2_k01_*, x_gap_r2_a08_*."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_r2lib import *

def asof_val(L, RK=5, k=150, min_n=30, valcol="v"):
    L2 = L.sort_values("d", kind="stable"); val = pd.Series(np.nan, index=L2.index)
    S = collections.defaultdict(lambda: [0.0, 0]); G = collections.defaultdict(lambda: [0.0, 0])
    for d, g in L2.groupby("d", sort=True):
        sub = g[g["rk"] <= RK]
        for i, s, p, lt, rk in zip(sub.index, sub["side"], sub["prop"], sub["lt"], sub["rk"]):
            a = S[(s, p, lt, int(rk))]; gg = G[(lt, int(rk))]
            if a[1] >= min_n and gg[1] > 0: val[i] = (a[0] + k * gg[0] / gg[1]) / (a[1] + k)
        for s, p, lt, rk, v in zip(sub["side"], sub["prop"], sub["lt"], sub["rk"], sub[valcol]):
            a = S[(s, p, lt, int(rk))]; a[0] += v; a[1] += 1; gg = G[(lt, int(rk))]; gg[0] += v; gg[1] += 1
    return val.reindex(L.index)

def k01(c):
    L = load_legs(c, lts=("regular", "lower_payout", "higher_payout")); L = L[L.rk <= 5].reset_index(drop=True); tmm = team_map(c)
    L["cv"] = asof_val(L).values; L["qual"] = (L.cv >= 0.55).values
    P("legs", len(L), "by lt", L["lt"].value_counts().to_dict(), "qualified by lt", L[L.qual]["lt"].value_counts().to_dict())
    # leg-level: realised leg value by lt among qualified, by season
    rows = []
    for lt in ["regular", "lower_payout", "higher_payout"]:
        for s in ["25/26", "26/27"]:
            h = L[(L["lt"] == lt) & L.qual & (L.season == s)]
            if len(h) >= 100: b = day_boot(h.d, (h.v - 1.0).values); rows.append(dict(lt=lt, season=s, n=len(h), value_minus1_pct=100 * b["mean"], p5=100 * b["p5"], p95=100 * b["p95"], hit=float(h.won.mean()), mm=float(h.mm.mean())))
    LV = pd.DataFrame(rows); pr(LV, "K01 qualified leg value-1 by line type (pct)", 2)
    # one rung per (d,pid,prop,side): highest as-of cell value among qualified rungs
    Q = L[L.qual].copy(); Q["grp"] = Q.d.astype(str) + "|" + Q.pid + "|" + Q.prop + "|" + Q.side; best = Q.sort_values("cv", ascending=False).drop_duplicates("grp").index
    onebest = np.zeros(len(L), bool); onebest[best] = True
    multi = Q.groupby("grp").size(); P("qualified player-prop-sides with >1 rung:", int((multi > 1).sum()), "of", len(multi))
    # leg-level paired: for groups with >1 qualified rung, chosen (best cv) vs the other rung(s)
    G = Q[Q.grp.isin(multi[multi > 1].index)].copy(); G["chosen"] = G.index.isin(best); rows = []
    for s in ["25/26", "26/27"]:
        h = G[G.season == s]; a = h[h.chosen].groupby("d").v.mean(); b_ = h[~h.chosen].groupby("d").v.mean(); j = pd.concat([a, b_], axis=1, keys=["c", "o"]).dropna()
        if len(j) > 15: bb = day_boot(j.index, (j.c - j.o).values); rows.append(dict(season=s, n_groups=int(h.grp.nunique()), days=len(j), diff_pp=100 * bb["mean"], p5=100 * bb["p5"], p95=100 * bb["p95"]))
    GD = pd.DataFrame(rows); pr(GD, "K01 G1: chosen rung (highest as-of cell value) minus other qualified rung, leg value per day (pct pts)", 2)
    base_m = (L.qual & L["lt"].isin(["regular", "lower_payout"])).values
    L["kcv"] = L.cv.fillna(L.hre)
    V = {"add_higher": (L.qual.values, "hre"), "one_rung_best_cv": (L.qual.values & onebest, "hre"), "fill_by_cv": (base_m, "kcv"), "add_higher_fill_cv": (L.qual.values & onebest, "kcv")}
    MT, PD, _ = slip_family(L, tmm, (base_m, "hre"), V, "underdog", tag="K01"); pr(PD, "K01 paired vs BASE (regular+lower, fill hre)", 2); pr(MT, "K01 metrics", 2)
    for nm, df in [("legs", LV), ("g1", GD), ("paired", PD), ("metrics", MT)]: save_table(c, f"r2_k01_{nm}", df)

def a08(c):
    ctx = Ctx(c)
    B = q(c, f"select distinct game_date d, {SQL_NORM} pn from nba_market.board_snapshots where bookmaker='underdog' and snapshot_label='window' and game_date>=date '2025-11-01' and game_date<=date '2026-12-21'")
    B["d"] = pd.to_datetime(B["d"]).dt.date; B = B[B.d.map(in_reg)]; B["pid"] = B.pn.map(ctx.pn2pid); B = B[B.pid.notna()].reset_index(drop=True)
    rows = []
    for pid, pn, d in zip(B.pid.values, B.pn.values, B.d.values):
        p = ctx.P.get(pid)
        if p is None: rows.append(None); continue
        do = O(d); k = int(np.searchsorted(p["do"], do, side="left"))
        if k < 10 or (do - int(p["do"][k - 1])) > 40: rows.append(None); continue
        am = float(p["mn"][max(0, k - 20):k].mean())
        if am < 15: rows.append(None); continue
        today = k < len(p["do"]) and int(p["do"][k]) == do; ab = p["abbr"][k - 1]; inj = ctx.INJ.get((d, ab), {}); po = inj.get(pn, 0.0)
        nout = sum(1 for pn2, po2 in inj.items() if po2 >= 0.9 and pn2 != pn and (ctx.pn2pid.get(pn2) in ctx.P) and float(ctx.P[ctx.pn2pid[pn2]]["mn"][-20:].mean()) >= 18)
        rest = do - int(p["do"][k - 1]); mn3 = float(p["mn"][max(0, k - 3):k].mean())
        rows.append((d, pid, int(not today), po, float(po >= 0.9), float(0.3 <= po < 0.9), am, min(rest, 10), float(rest >= 8), float(rest == 1), nout, mn3 / max(am, 1.0)))
    cols = ["d", "pid", "void", "po", "out_doubt", "qd", "avgmin", "rest", "ret", "b2b", "nout", "mintr"]; D_ = pd.DataFrame([r for r in rows if r], columns=cols); D_["season"] = D_.d.map(season); D_["month"] = D_.d.map(lambda d: d.strftime("%Y-%m"))
    P("A08 population", len(D_), D_.groupby("season").void.agg(["mean", "size"]).to_dict("index"), "voids with out/doubt", float(D_[D_.void == 1].out_doubt.mean()))
    from research_gap_a01_nbmodel import auc
    y = D_.void.values.astype(float); res = []
    Xb = lambda df: np.column_stack([np.ones(len(df)), df.out_doubt.values, df.qd.values, df.po.values])
    Xm = lambda df: np.column_stack([np.ones(len(df)), df.out_doubt.values, df.qd.values, df.po.values, df.avgmin.values / 30, df.rest.values / 5, df.ret.values, df.b2b.values, df.nout.values / 2, df.mintr.values])
    pb = np.full(len(D_), np.nan); pm = np.full(len(D_), np.nan)
    for m in sorted(D_.month.unique()):
        tr = (D_.month < m).values; te = (D_.month == m).values
        if tr.sum() < 5000 or y[tr].sum() < 50: continue
        bb = irls(Xb(D_[tr]), y[tr], np.array([0.0, 0, 0, 0])); bm = irls(Xm(D_[tr]), y[tr], np.array([0.0] + [2.0] * 9)); pb[te] = expit(Xb(D_[te]) @ bb); pm[te] = expit(Xm(D_[te]) @ bm)
    for s in ["25/26", "26/27"]:
        for scope, sel in [("all", np.ones(len(D_), bool)), ("not_out_doubt", (D_.out_doubt == 0).values)]:
            m = (D_.season == s).values & sel & ~np.isnan(pm); S = D_[m]
            if S.void.sum() < 30: continue
            d1 = logloss(pb[m], y[m]) - logloss(pm[m], y[m]); b = day_boot(S.d.values, d1)
            res.append(dict(season=s, scope=scope, n=int(m.sum()), voids=int(y[m].sum()), void_rate=float(y[m].mean()), dLL_x1e4=1e4 * b["mean"], p5=1e4 * b["p5"], p95=1e4 * b["p95"], auc_base=auc(pb[m], y[m].astype(int)), auc_model=auc(pm[m], y[m].astype(int)),
                            top_decile_capture=float(y[m][pm[m] >= np.percentile(pm[m], 90)].sum() / max(y[m].sum(), 1))))
    R = pd.DataFrame(res); pr(R, "A08 void-probability model (nested monthly) vs status-only baseline (Out/Doubtful veto equivalent)", 4)
    save_table(c, "r2_a08_g1", R)

def main():
    c = conn(); which = os.environ.get("WHICH", "both")
    if which in ("both", "k01"): k01(c)
    if which in ("both", "a08"): a08(c)
    P("DONE R2 K01 A08")
if __name__ == "__main__": main()
