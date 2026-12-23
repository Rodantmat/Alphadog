#!/usr/bin/env python3
"""GAP round 2 - D03 empirical pair dependence + D01 slip-EV optimiser (UD pool, as-of qualification). Writes nba_research.x_gap_r2_pairs_*."""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_common import *

CLS = {"points": "S", "threes_made": "S", "pra": "M", "pts_reb": "M", "pts_ast": "M", "reb_ast": "M", "rebounds": "R", "assists": "A", "steals": "D", "blocks": "D", "stocks": "D", "turnovers": "D"}
def tkey(sa, sb, pa, pb):
    return "".join(sorted([sa[0].upper(), sb[0].upper()])) + ":" + "-".join(sorted([CLS.get(pa, "D"), CLS.get(pb, "D")]))

def pair_stats(L):
    rows = []
    for (d, gid), g in L.groupby(["d", "gid"]):
        if len(g) < 2: continue
        a = g.reset_index(drop=True); n = len(a)
        for i in range(n):
            for j in range(i + 1, n):
                x, y = a.iloc[i], a.iloc[j]
                if x.team == y.team or x.pid == y.pid: continue
                rows.append((d, tkey(x.side, y.side, x.prop, y.prop), x.won - x.hre, y.won - y.hre, x.won * y.won, x.hre * y.hre, x.season))
    return pd.DataFrame(rows, columns=["d", "type", "ra", "rb", "wab", "hab", "season"])

class CovModel:
    def __init__(self, PS, k=1500.0):
        self.k = k; PS = PS.assign(c=PS.ra * PS.rb); g = PS.groupby(["type", "d"]).agg(s=("c", "sum"), n=("c", "size")).reset_index().sort_values("d"); self.T = {}
        for t, x in g.groupby("type"): self.T[t] = (np.array([dd.toordinal() for dd in x.d]), np.cumsum(x.s.values), np.cumsum(x.n.values))
    def cov(self, t, d):
        v = self.T.get(t)
        if v is None: return 0.0
        i = int(np.searchsorted(v[0], d.toordinal(), side="left")) - 1
        return float(v[1][i] / (v[2][i] + self.k)) if i >= 0 else 0.0

def ev_combo(combo, flex, cm, d, use_cov):
    n = len(combo); p = [c["hre"] for c in combo]; mm = [c["mm"] for c in combo]; mmall = float(np.prod(mm))
    adj = 0.0
    if use_cov:
        for i in range(n):
            for j in range(i + 1, n):
                if combo[i]["gid"] == combo[j]["gid"] and combo[i]["team"] != combo[j]["team"]:
                    adj += cm.cov(tkey(combo[i]["side"], combo[j]["side"], combo[i]["prop"], combo[j]["prop"]), d) / max(p[i] * p[j], 1e-6)
    pall = float(np.prod(p)) * (1.0 + adj)
    if not flex: return 3.5 * mmall * pall
    if n == 4:
        p3 = sum((1 - p[i]) * float(np.prod([p[j] for j in range(n) if j != i])) * float(np.prod([mm[j] for j in range(n) if j != i])) for i in range(n))
        return 7.2 * mmall * pall + 1.5 * p3
    if n == 3:
        p2 = sum((1 - p[i]) * float(np.prod([p[j] for j in range(n) if j != i])) * float(np.prod([mm[j] for j in range(n) if j != i])) for i in range(n))
        return 3.25 * mmall * pall + 1.09 * p2
    return 0.0

def day_slips_ev(C, size, ns, flex, cm, d, use_cov, cap=2, share=1):
    C = sorted(C, key=lambda x: -x["hre"]); slips = []; pc = {}; sets = []
    for _ in range(ns):
        found = None
        for topn in (9, 14):
            pool = [c for c in C if pc.get(c["pid"], 0) < cap][:topn]; best = None; bev = -1e9
            for combo in itertools.combinations(pool, size):
                if len({c["team"] for c in combo}) < size or len({c["pid"] for c in combo}) < size: continue
                ps = {c["pid"] for c in combo}
                if any(len(ps & u) > share for u in sets): continue
                ev = ev_combo(combo, flex, cm, d, use_cov)
                if ev > bev: bev, best = ev, combo
            if best is not None: found = best; break
        if found is None: break
        sets.append({c["pid"] for c in found}); slips.append(list(found))
        for c in found: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips

def run_ev(L, mask, tmm, cm, use_cov, structs):
    sub = L[mask]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d))
        if t is None: continue
        byday[r.d].append(dict(pid=r.pid, won=r.won, mm=r.mm, hre=r.hre, team=t, gid=r.gid, side=r.side, prop=r.prop))
    out = {}
    for (n, flex) in structs:
        rows = []
        for d in sorted(byday):
            for s in day_slips_ev(byday[d], n, ns_for("underdog", n, flex), flex, cm, d, use_cov): rows.append((d, pay("underdog", n, flex, s) - 1.0))
        out[(n, flex)] = pd.DataFrame(rows, columns=["d", "pnl"])
    return out

def main():
    c = conn(); L = load_legs(c); L = L[L.rk <= 5].reset_index(drop=True); tmm = team_map(c)
    gm = q(c, "select replace(player_id,'nba_','') pid, game_date d, game_id gid from nba_stats.player_game_log where game_date>=date '2025-10-01'"); gm["d"] = pd.to_datetime(gm["d"]).dt.date; gm = gm.drop_duplicates(["pid", "d"])
    L = L.merge(gm, on=["pid", "d"], how="left"); L["team"] = [tmm.get((a, b)) for a, b in zip(L.pid, L.d)]; L = L[L.gid.notna() & L.team.notna()].reset_index(drop=True)
    L["qual"] = asof_qual(L).values; P("legs rk<=5", len(L), "qual", int(L.qual.sum()))
    PS = pair_stats(L); P("same-game opposite-team pairs", len(PS)); PS["c"] = PS.ra * PS.rb
    rows = []
    for t, x in PS.groupby("type"):
        for s in ["25/26", "26/27"]:
            h = x[x.season == s]
            if len(h) < 500: rows.append(dict(type=t, season=s, n=len(h))); continue
            b = day_boot(h.d, h.c.values); rows.append(dict(type=t, season=s, n=len(h), cov_x1e4=1e4 * b["mean"], p5=1e4 * b["p5"], p95=1e4 * b["p95"], joint_hit=float(h.wab.mean()), prod_hre=float(h.hab.mean()), excess_pp=100 * float((h.wab - h.hab).mean())))
    G1 = pd.DataFrame(rows); pr(G1, "D03 G1: residual covariance of same-game opposite-team pairs (rk<=5) by pair type", 3)
    allp = PS.groupby("season").apply(lambda h: pd.Series(dict(n=len(h), cov_x1e4=1e4 * day_boot(h.d, h.c.values)["mean"], p5=1e4 * day_boot(h.d, h.c.values)["p5"], p95=1e4 * day_boot(h.d, h.c.values)["p95"]))).reset_index(); pr(allp, "D03 all same-game opposite-team pairs", 3)
    # control: cross-game random pairs (same day)
    rng = np.random.default_rng(5); ctl = []
    for d, g in L.groupby("d"):
        a = g.reset_index(drop=True)
        if len(a) < 6: continue
        for _ in range(300):
            i, j = rng.integers(0, len(a), 2); x, y = a.iloc[i], a.iloc[j]
            if x.gid != y.gid and x.pid != y.pid: ctl.append((d, (x.won - x.hre) * (y.won - y.hre), x.season))
    CT = pd.DataFrame(ctl, columns=["d", "c", "season"]); ctld = CT.groupby("season").apply(lambda h: pd.Series(dict(n=len(h), cov_x1e4=1e4 * day_boot(h.d, h.c.values)["mean"], p5=1e4 * day_boot(h.d, h.c.values)["p5"], p95=1e4 * day_boot(h.d, h.c.values)["p95"]))).reset_index(); pr(ctld, "CONTROL cross-game pairs", 3)
    cm = CovModel(PS); structs = [(2, False), (4, True)]; mask = (L.qual.values)
    base = run_slips(L, mask, "hre", tmm, "underdog", structs); v_ind = run_ev(L, mask, tmm, cm, False, structs); v_cov = run_ev(L, mask, tmm, cm, True, structs)
    vres = {"D01_ev_indep(control)": v_ind, "D01_ev_cov": v_cov}; allr = {"BASE": base}; allr.update(vres); MT = metrics_table(allr)
    Md, NB = delta_matrix(base, vres); rc = rc_family(Md, NB); rows = []
    for nm in vres:
        for st in structs:
            r = paired_report(base[st], vres[nm][st]); k = (nm, st); r.update(variant=nm, struct=struct_label(st), p_rc=rc["p_rc"], deflated=float(rc["defl"][k]))
            r["G2"] = bool(r["p5"] > 0 and r["d2526"] > 0 and r["d2627"] > 0 and r["dhold"] >= 0 and rc["p_rc"] < 0.20 and r["deflated"] >= 2); rows.append(r)
    for st in structs:   # covariance effect isolated: cov vs indep
        r = paired_report(v_ind[st], v_cov[st]); r.update(variant="cov_vs_indep", struct=struct_label(st), p_rc=np.nan, deflated=np.nan, G2=False); rows.append(r)
    PD = pd.DataFrame(rows); pr(PD, "D01/D03 paired vs BASE (dROI % points)", 2); pr(MT, "metrics", 2)
    for nm, df in [("g1", G1), ("all", allp), ("ctl", ctld), ("paired", PD), ("metrics", MT)]: save_table(c, f"r2_pairs_{nm}", df)
    P("DONE R2 PAIRS")
if __name__ == "__main__": main()
