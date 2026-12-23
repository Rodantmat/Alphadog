#!/usr/bin/env python3
"""GAP A15 - player volatility x line distance (read-only; nba_research.x_gap_a15_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

STAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "threes_made": ["fg3m"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"], "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"], "steals": ["stl"], "blocks": ["blk"], "stocks": ["stl", "blk"], "turnovers": ["tov"]}
def features(c, L, W=20, MINN=8):
    g = q(c, "select replace(player_id,'nba_','') pid, game_date d, min::float mn, pts::float pts, reb::float reb, ast::float ast, fg3m::float fg3m, stl::float stl, blk::float blk, tov::float tov from nba_stats.player_game_log where game_date>=date '2024-10-01' and coalesce(min,0)>0")
    g["d"] = pd.to_datetime(g["d"]).dt.date; g = g.sort_values(["pid", "d"]); ix = {p: (x.d.values, x) for p, x in g.groupby("pid")}
    mean = np.full(len(L), np.nan); sd = np.full(len(L), np.nan); cache = {}
    for j, (pid, prop, d) in enumerate(zip(L.pid.values, L.prop.values, L.d.values)):
        if prop not in STAT or pid not in ix: continue
        dates, x = ix[pid]; k = int(np.searchsorted(dates, d, side="left")); lo = max(0, k - W)
        if k - lo < MINN: continue
        key = (pid, prop)
        if key not in cache: cache[key] = x[STAT[prop]].sum(axis=1).values
        v = cache[key][lo:k]; mean[j] = v.mean(); sd[j] = v.std(ddof=1)
    return mean, sd

def main():
    c = conn(); L = load_legs(c).reset_index(drop=True); tmm = team_map(c)
    m, s = features(c, L); L["m20"] = m; L["sd20"] = s
    L = L[L.m20.notna() & (L.sd20 > 0) & (L.m20 > 0)].reset_index(drop=True)
    L["cv"] = L.sd20 / L.m20; over = L.side.str.lower().str.startswith("o").values; L["over"] = over
    L["dz"] = np.where(over, (L.m20 - L.line) / L.sd20, (L.line - L.m20) / L.sd20)   # side-aligned: >0 means line on the favourable side of the mean
    L["resid"] = L.won - L.hre; L["qual"] = asof_qual(L).values; P("legs with features", len(L), L.season.value_counts().to_dict())
    # as-of terciles of cv per prop from earlier months
    L["month"] = L.d.map(lambda d: d.strftime("%Y-%m")); L["cvt"] = np.nan; L["cvz"] = np.nan
    for prop, g in L.groupby("prop"):
        for mo in sorted(g.month.unique()):
            prev = g[g.month < mo]
            if len(prev) < 400: continue
            q1, q2 = prev.cv.quantile([1 / 3, 2 / 3]); mu, sg = prev.cv.mean(), prev.cv.std(); ix = g.index[g.month == mo]
            L.loc[ix, "cvt"] = np.where(L.loc[ix, "cv"] <= q1, 0, np.where(L.loc[ix, "cv"] <= q2, 1, 2)); L.loc[ix, "cvz"] = (L.loc[ix, "cv"] - mu) / sg
    Z = L[L.cvt.notna() & (L.rk <= 12)].copy(); P("scored legs rk<=12", len(Z), Z.season.value_counts().to_dict())
    Z["dzb"] = pd.cut(Z.dz, [-99, -0.25, 0.25, 0.75, 99], labels=["far_unfav", "near_mean", "mod_fav", "far_fav"]).astype(str)
    rows = []
    for (sd_, t, db), g in Z.groupby([Z.over.map({True: "Over", False: "Under"}), "cvt", "dzb"]):
        r = dict(side=sd_, cv_tercile=int(t), dist=db)
        for seas in ["25/26", "26/27"]:
            h = g[g.season == seas]
            if len(h) >= 300: b = day_boot(h.d.values, h.resid.values); r[f"n_{seas}"] = len(h); r[f"resid_{seas}"] = 100 * b["mean"]; r[f"p5_{seas}"] = 100 * b["p5"]; r[f"p95_{seas}"] = 100 * b["p95"]
        rows.append(r)
    CELL = pd.DataFrame(rows); pr(CELL, "G1 residual (won - hre, pp) by side x cv tercile x line distance, rank<=12", 2)
    sig = 0
    for r in rows:
        a, b = r.get("resid_25/26"), r.get("resid_26/27")
        if a is not None and b is not None and a * b > 0 and ((r["p5_25/26"] > 0 and r["p5_26/27"] > 0) or (r["p95_25/26"] < 0 and r["p95_26/27"] < 0)): sig += 1; P("SIGNIF both seasons:", r)
    P(f"cells with CI excluding 0 same sign in both seasons: {sig} of {len(rows)} (chance ~{len(rows)*0.05*0.05:.2f} at 90% two-sided each)")
    # slope regressions resid ~ x per side/season
    rows = []
    for fname in ["cvz", "dz"]:
        for sd_, mk in [("Over", Z.over), ("Under", ~Z.over)]:
            for seas in ["25/26", "26/27"]:
                h = Z[mk & (Z.season == seas)]; x = (h[fname] - h[fname].mean()).values; r_ = h.resid.values
                b = day_boot(h.d.values, x * r_, x * x); rows.append(dict(feature=fname, side=sd_, season=seas, n=len(h), slope=b["mean"], p5=b["p5"], p95=b["p95"]))
    SL = pd.DataFrame(rows); pr(SL, "slope of (won-hre) on feature (per unit)", 4)
    # placebo: permute cvz within day x prop
    h = Z[Z.over]; x = (h.cvz - h.cvz.mean()).values; real = (x * h.resid.values).sum() / (x * x).sum(); pl = []
    for it in range(20):
        xp = permute_within(h.reset_index(drop=True), "cvz", seed=it); xp = xp - xp.mean(); pl.append((xp * h.resid.values).sum() / (xp * xp).sum())
    P(f"PLACEBO Over cvz slope real={real:+.4f} placebo p90={np.percentile(pl,90):+.4f} min={np.min(pl):+.4f} max={np.max(pl):+.4f}")
    # slip level: nested monthly slope tilt on fill key (rank among pool) and exclusion of top-cv tercile
    L["k_cv"] = L.hre; L["k_dz"] = L.hre; L["k_both"] = L.hre; ZZ = L[L.cvz.notna() & (L.rk <= 12)]
    for mo in sorted(L.month.unique()):
        prev = ZZ[ZZ.month < mo]
        if len(prev) < 800: continue
        ix = L.index[(L.month == mo) & L.cvz.notna()]
        for sidev in [True, False]:
            pv = prev[prev.over == sidev]; ii = ix[L.loc[ix, "over"].values == sidev]
            if len(pv) < 400 or len(ii) == 0: continue
            bcv = ((pv.cvz - pv.cvz.mean()) * pv.resid).sum() / ((pv.cvz - pv.cvz.mean()) ** 2).sum(); bdz = ((pv.dz - pv.dz.mean()) * pv.resid).sum() / ((pv.dz - pv.dz.mean()) ** 2).sum()
            L.loc[ii, "k_cv"] = L.loc[ii, "hre"] + bcv * (L.loc[ii, "cvz"] - pv.cvz.mean()); L.loc[ii, "k_dz"] = L.loc[ii, "hre"] + bdz * (L.loc[ii, "dz"] - pv.dz.mean())
            L.loc[ii, "k_both"] = L.loc[ii, "hre"] + bcv * (L.loc[ii, "cvz"] - pv.cvz.mean()) + bdz * (L.loc[ii, "dz"] - pv.dz.mean())
    base = (L.qual.values, "hre"); V = {"tilt_cv": (L.qual.values, "k_cv"), "tilt_dz": (L.qual.values, "k_dz"), "tilt_both": (L.qual.values, "k_both"),
        "excl_high_cv": (L.qual.values & ~(L.cvt.fillna(0).values == 2), "hre"), "excl_far_unfav": (L.qual.values & ~((L.dz.values < -0.25)), "hre"), "only_low_cv": (L.qual.values & (L.cvt.fillna(0).values == 0), "hre")}
    MT, PD, allr = slip_family(L, tmm, base, V, "underdog", tag="A15")
    pr(MT[MT.variant.isin(["BASE", "tilt_both", "excl_high_cv"])], "SLIP metrics", 2); pr(PD, "PAIRED vs BASE", 2); P("G2 passes", int(PD.G2.sum()), "of", len(PD))
    for nm, df in [("cells", CELL), ("slopes", SL), ("metrics", MT), ("paired", PD)]: save_table(c, f"a15_{nm}", df.astype({k: str for k in df.columns if df[k].dtype == object}))
    P("DONE A15")
if __name__ == "__main__": main()
