#!/usr/bin/env python3
"""GAP F01 - effective-independent-bets exposure cap (read-only; nba_research.x_gap_f01_*)."""
import os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

def dd_stats(dates, x):
    o = np.argsort(dates); x = np.asarray(x)[o]; cs = np.cumsum(x); peak = np.maximum.accumulate(np.concatenate([[0], cs]))[1:]
    dd = float((peak - cs).max()); run = bst = 0
    for v in x: run = run + 1 if v < 0 else 0; bst = max(bst, run)
    last = -1; drought = 0; pk = -1e9
    for i, v in enumerate(cs):
        if v > pk: pk = v; last = i
        drought = max(drought, i - last)
    return dict(maxdd=dd, lose_run=bst, losedays=100 * float((x < 0).mean()), drought=drought, units=float(cs[-1]))
def main():
    c = conn(); L = load_legs(c).reset_index(drop=True); tmm = team_map(c)
    gm = q(c, "select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_','') pid, game_date d, game_id gid from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2")
    gm["d"] = pd.to_datetime(gm["d"]).dt.date; gmap = {(a, b): g for a, b, g in zip(gm.pid, gm.d, gm.gid)}
    L["qual"] = asof_qual(L).values; L["resid"] = L.won - L.hre
    sub = L[L.qual]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d)); g = gmap.get((r.pid, r.d))
        if t is None or g is None: continue
        byday[r.d].append(dict(pid=r.pid, prop=r.prop, won=r.won, mm=r.mm, hre=r.hre, team=t, gid=g, resid=r.resid))
    # slips: UD 2Px3 + 4Fx6, with leg identity
    recs = []
    for d in sorted(byday):
        for (n, flex, ns) in [(2, False, 3), (4, True, 6)]:
            for s in build_day_slips(byday[d], n, ns, 2, 1, "hre"): recs.append(dict(d=d, st=f"{n}{'F' if flex else 'P'}", pnl=pay("underdog", n, flex, s) - 1.0, legs=[(l["pid"], l["prop"], l["gid"]) for l in s]))
    P("slips", len(recs), "days", len(set(r["d"] for r in recs)))
    days = sorted(set(r["d"] for r in recs)); bd = {d: [r for r in recs if r["d"] == d] for d in days}
    # expanding same-game residual correlation rho from pool legs of prior days (all qualified legs same game)
    rho_by = {}; sp = 0.0; sc = 0; s2 = 0.0; n2 = 0
    for d in days:
        rho_by[d] = max(0.0, (sp / sc) / (s2 / n2)) if sc >= 200 and n2 > 0 else 0.0
        gl = collections.defaultdict(list)
        for l in byday[d]: gl[l["gid"]].append(l["resid"])
        for g_, rs in gl.items():
            for i in range(len(rs)):
                s2 += rs[i] ** 2; n2 += 1
                for j in range(i + 1, len(rs)): sp += rs[i] * rs[j]; sc += 1
    P("rho path (every 20th day):", {str(d): round(rho_by[d], 3) for d in days[::20]})
    nef = {}; slips_d = {}
    for d in days:
        e = collections.Counter(); gl = collections.defaultdict(list)
        for r in bd[d]:
            for lg in r["legs"]: e[lg] += 1
        for lg in e: gl[lg[2]].append(e[lg])
        S = sum(e.values()); rho = rho_by[d]; V = sum(v * v for v in e.values())
        for g_, es in gl.items(): V += rho * (sum(es) ** 2 - sum(v * v for v in es))
        nef[d] = S * S / V if V > 0 else 0.0; slips_d[d] = len(bd[d])
    ne = pd.Series(nef); P("n_eff distribution: mean", round(ne.mean(), 2), "q25/50/75/90", ne.quantile([.25, .5, .75, .9]).round(2).tolist(), "slips/day mean", round(np.mean(list(slips_d.values())), 2))
    D_ = pd.DataFrame({"d": days, "pnl": [sum(r["pnl"] for r in bd[d]) for d in days], "n": [len(bd[d]) for d in days], "neff": [nef[d] for d in days]})
    def apply(scale):
        s = np.asarray(scale, float); s = s * D_.n.sum() / (s * D_.n).sum()     # equal total stake
        return s
    def metrics(s, label, mask=None):
        m = np.ones(len(D_), bool) if mask is None else mask; x = s[m] * D_.pnl.values[m]; nn = s[m] * D_.n.values[m]
        r = dd_stats(np.arange(m.sum()), x); r.update(label=label, roi=100 * x.sum() / nn.sum(), days=int(m.sum())); return r
    s27 = np.array([d >= S26 for d in D_.d]); rows = []
    base_s = np.ones(len(D_))
    def full(s, label):
        for nm, m in [("all", None), ("25/26", ~s27), ("26/27", s27)]:
            r = metrics(s, label, m); r["scope"] = nm; rows.append(r)
    full(base_s, "BASE flat")
    variants = {}
    for qn in [50, 60, 70, 80]:
        cap = np.array([np.quantile(D_["neff"].values[:i], qn / 100) if i >= 20 else np.inf for i in range(len(D_))])      # prior-days quantile only
        variants[f"neff_cap_q{qn}"] = apply(np.minimum(1.0, cap / np.maximum(D_["neff"].values, 1e-9)))
        capn = np.array([np.quantile(D_.n.values[:i], qn / 100) if i >= 20 else np.inf for i in range(len(D_))])
        variants[f"slipcount_cap_q{qn}"] = apply(np.minimum(1.0, capn / np.maximum(D_.n.values, 1e-9)))
    for nm, s in variants.items(): full(s, nm)
    R = pd.DataFrame(rows); pr(R, "F01 metrics at EQUAL total stake (units of 1u/slip)", 2)
    # paired bootstrap of dROI and dDD for each neff variant; placebo = permuted scale vector
    base_dd = metrics(base_s, "b")["maxdd"]; out = []; rng = np.random.default_rng(5)
    for nm, s in variants.items():
        v = metrics(s, nm); dd_red = 100 * (1 - v["maxdd"] / base_dd)
        # paired roi difference by day blocks
        xb = D_.pnl.values; nbv = D_.n.values; B = 3000; size = 5; nb_ = int(np.ceil(len(xb) / size)); idx = rng.integers(0, nb_, (B, nb_))
        bx0 = np.array([xb[i * size:(i + 1) * size].sum() for i in range(nb_)]); bn0 = np.array([nbv[i * size:(i + 1) * size].sum() for i in range(nb_)])
        bx1 = np.array([(s * xb)[i * size:(i + 1) * size].sum() for i in range(nb_)]); bn1 = np.array([(s * nbv)[i * size:(i + 1) * size].sum() for i in range(nb_)])
        dr = 100 * (bx1[idx].sum(1) / bn1[idx].sum(1) - bx0[idx].sum(1) / bn0[idx].sum(1))
        d26 = metrics(s, nm, ~s27)["roi"] - metrics(base_s, "b", ~s27)["roi"]; d27 = metrics(s, nm, s27)["roi"] - metrics(base_s, "b", s27)["roi"]
        pl = []
        for it in range(200):
            sp_ = rng.permutation(s); pl.append(metrics(sp_, "p")["maxdd"])
        out.append(dict(variant=nm, dROI=100 * (v["roi"] / 100 - metrics(base_s, "b")["roi"] / 100), p5=float(np.percentile(dr, 5)), p95=float(np.percentile(dr, 95)), dROI_2526=d26, dROI_2627=d27, maxdd=v["maxdd"], base_maxdd=base_dd, dd_reduction_pct=dd_red, placebo_dd_p10=float(np.percentile(pl, 10)), placebo_dd_mean=float(np.mean(pl)),
                        lose_run=v["lose_run"], drought=v["drought"], losedays=v["losedays"], gate=bool(dd_red >= 15 and d26 >= -1 and d27 >= -1 and v["maxdd"] < np.percentile(pl, 10))))
    O = pd.DataFrame(out); pr(O, "F01 gate table (DD down >=15% AND dROI>=-1 in both seasons AND beats placebo p10)", 2)
    for nm, df in [("metrics", R), ("gate", O), ("neff", D_)]: save_table(c, f"f01_{nm}", df.astype({k: str for k in df.columns if df[k].dtype == object}))
    P("DONE F01")
if __name__ == "__main__": main()
