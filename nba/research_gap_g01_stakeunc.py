#!/usr/bin/env python3
"""GAP G01 - stake tiers by cross-book uncertainty (read-only; nba_research.x_gap_g01_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *
from research_gap_f01_effbets import dd_stats

def main():
    c = conn(); L = load_legs(c).reset_index(drop=True); tmm = team_map(c)
    L["mk"] = L.prop.map(MK)
    CS = q(c, f"select game_date d, {SQL_NORM} pn, market_key mk, line::float line, p_over_sd::float sd, books from nba_market.market_consensus where snapshot_label='window' and game_date>=date '2025-11-01' and books>=3 and p_over_sd is not null")
    CS["d"] = pd.to_datetime(CS["d"]).dt.date; CS = CS.drop_duplicates(["d", "pn", "mk", "line"])
    L = L.merge(CS[["d", "pn", "mk", "line", "sd", "books"]], on=["d", "pn", "mk", "line"], how="left")
    P("legs", len(L), "with cross-book sd", int(L.sd.notna().sum()), L.groupby("season").sd.apply(lambda s: float(s.notna().mean())).to_dict())
    L["qual"] = asof_qual(L).values; sub = L[L.qual]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d))
        if t is None: continue
        byday[r.d].append(dict(pid=r.pid, won=r.won, mm=r.mm, hre=r.hre, team=t, sd=r.sd))
    recs = []
    for d in sorted(byday):
        for (n, flex) in UD_STRUCT:
            for s in build_day_slips(byday[d], n, ns_for("underdog", n, flex), 2, 1, "hre"):
                sds = [l["sd"] for l in s if l["sd"] == l["sd"]]
                recs.append(dict(d=d, st=struct_label((n, flex)), pnl=pay("underdog", n, flex, s) - 1.0, u=np.mean(sds) if len(sds) >= max(1, len(s) // 2) else np.nan, h=np.mean([l["hre"] for l in s])))
    R = pd.DataFrame(recs); P("slips", len(R), R.groupby("st").size().to_dict(), "slips with u", float(R.u.notna().mean()))
    rng = np.random.default_rng(11); rows = []; gate = []
    for st, g in R.groupby("st"):
        g = g.sort_values("d").reset_index(drop=True); days = g.d.values
        if len(g) < 150: continue
        def tiers(col, narrow_high=True):
            t = np.ones(len(g)); vals = g[col].values; dseq = g.d.values
            for i in range(len(g)):
                prev = vals[:np.searchsorted(dseq, dseq[i], side="left")]; prev = prev[~np.isnan(prev)]
                if len(prev) < 60 or np.isnan(vals[i]): continue
                lo, hi = np.quantile(prev, [1 / 3, 2 / 3]); rank = 0 if vals[i] <= lo else (1 if vals[i] <= hi else 2); t[i] = rank
            return t
        tu = tiers("u"); th = tiers("h")
        stake_u = np.array([1.5, 1.0, 0.5])[tu.astype(int)] if False else np.where(tu == 0, 1.5, np.where(tu == 1, 1.0, 0.5))        # low sd (narrow) -> bigger stake
        stake_u_rev = np.where(tu == 0, 0.5, np.where(tu == 1, 1.0, 1.5))
        stake_h = np.where(th == 2, 1.5, np.where(th == 1, 1.0, 0.5))                                                              # high hre -> bigger stake (mean-hre scaler comparator)
        # untouched slips (no u) keep 1.0 -> note: tiers() returns 1 for those => stake 1.0
        pnl = g.pnl.values; s27 = np.array([d >= S26 for d in days])
        def norm(s): return s * len(s) / s.sum()
        variants = {"flat": np.ones(len(g)), "unc_tier": norm(stake_u), "unc_tier_rev": norm(stake_u_rev), "hre_tier": norm(stake_h)}
        def met(s, m=None):
            m = np.ones(len(g), bool) if m is None else m; x = s[m] * pnl[m]; byd = pd.Series(x).groupby(pd.Series(days[m])).sum(); r = dd_stats(np.arange(len(byd)), byd.values); r["roi"] = 100 * x.sum() / s[m].sum(); r["units_day"] = float(byd.mean()); return r
        for vn, s in variants.items():
            for sc, m in [("all", None), ("25/26", ~s27), ("26/27", s27)]:
                r = met(s, m); r.update(struct=st, variant=vn, scope=sc); rows.append(r)
        # paired dU/day with day-block bootstrap vs flat, and random-tier placebo
        for vn in ["unc_tier", "unc_tier_rev", "hre_tier"]:
            d_ = variants[vn] * pnl - pnl; dd = pd.Series(d_).groupby(pd.Series(days)).sum(); b = paired_boot_series(dd.index, dd.values)
            pl = []
            for it in range(200):
                perm = rng.permutation(variants[vn]); pl.append(float(pd.Series(perm * pnl - pnl).groupby(pd.Series(days)).sum().mean()))
            r26 = float(pd.Series((variants[vn] * pnl - pnl)[~s27]).groupby(pd.Series(days[~s27])).sum().mean()); r27 = float(pd.Series((variants[vn] * pnl - pnl)[s27]).groupby(pd.Series(days[s27])).sum().mean())
            f = met(variants["flat"]); v = met(variants[vn])
            gate.append(dict(struct=st, variant=vn, dU_day=float(dd.mean()), p5=float(np.percentile(b, 5)), p95=float(np.percentile(b, 95)), dU_day_2526=r26, dU_day_2627=r27, placebo_p90=float(np.percentile(pl, 90)), flat_dd=f["maxdd"], var_dd=v["maxdd"], flat_roi=f["roi"], var_roi=v["roi"], ok=bool(np.percentile(b, 5) > 0 and r26 > 0 and r27 > 0 and dd.mean() > np.percentile(pl, 90))))
    M = pd.DataFrame(rows); pr(M[M.scope == "all"], "G01 metrics (equal total stake) all days", 2); G = pd.DataFrame(gate); pr(G, "G01 paired gate vs flat (dU/day = units per day at equal total stake)", 3)
    P("G01 pass count", int(G.ok.sum()), "of", len(G))
    for nm, df in [("metrics", M), ("gate", G)]: save_table(c, f"g01_{nm}", df)
    P("DONE G01")
if __name__ == "__main__": main()
