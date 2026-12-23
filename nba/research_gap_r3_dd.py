#!/usr/bin/env python3
"""GAP round 3 task 4: D01 4F ev_cov revisited as a DRAWDOWN-REDUCTION OVERLAY (not an ROI source). UD pool, as-of qualification, structures 4F x6 (target) and 2P x3 (control).
PRE-REGISTERED: metric = max drawdown (units) of ev_cov vs BASE, paired stationary block bootstrap over days (block 5, B=2000); also longest losing run, losing-day share, ROI shown for context.
Test family = 2 structures x 3 DD-type metrics (maxDD, longest run, losing-day share) = 6; Bonferroni alpha 0.05/6. Pass for DD-overlay: bootstrap P(DD_cov < DD_base) >= .975 (one-sided .025) AND both seasons separately DD_cov <= DD_base AND beats random-among-top-9 placebo (DD below placebo p10) AND ROI not worse (dROI >= 0).
Placebo: PLACEBO reps of random valid combos from the same top-9/14 pool (same cap/share/team rules) = tests whether the DD change is information (cov) or mere re-selection. Writes x_gap_r3_dd_*."""
import os, sys, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from research_gap_r2_pairs import *
PLACEBO = int(os.environ.get("PLACEBO", "40"))

def day_slips_rand(C, size, ns, rng, cap=2, share=1):
    C = sorted(C, key=lambda x: -x["hre"]); slips = []; pc = {}; sets = []
    for _ in range(ns):
        found = None
        for topn in (9, 14):
            pool = [c for c in C if pc.get(c["pid"], 0) < cap][:topn]; valid = []
            for combo in itertools.combinations(pool, size):
                if len({c["team"] for c in combo}) < size or len({c["pid"] for c in combo}) < size: continue
                ps = {c["pid"] for c in combo}
                if any(len(ps & u) > share for u in sets): continue
                valid.append(combo)
            if valid: found = valid[int(rng.integers(0, len(valid)))]; break
        if found is None: break
        sets.append({c["pid"] for c in found}); slips.append(list(found))
        for c in found: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
    return slips

def run_rand(L, mask, tmm, structs, rng):
    sub = L[mask]; byday = collections.defaultdict(list)
    for r in sub.itertuples(index=False):
        t = tmm.get((r.pid, r.d))
        if t is None: continue
        byday[r.d].append(dict(pid=r.pid, won=r.won, mm=r.mm, hre=r.hre, team=t, gid=r.gid, side=r.side, prop=r.prop))
    out = {}
    for (n, flex) in structs:
        rows = []
        for d in sorted(byday):
            for s in day_slips_rand(byday[d], n, ns_for("underdog", n, flex), rng): rows.append((d, pay("underdog", n, flex, s) - 1.0))
        out[(n, flex)] = pd.DataFrame(rows, columns=["d", "pnl"])
    return out

def dd_of(x):
    cs = np.cumsum(x); return float((np.maximum.accumulate(cs) - cs).max()) if len(x) else 0.0
def run_len(x):
    r = b = 0
    for v in x: r = r + 1 if v < 0 else 0; b = max(b, r)
    return b
def daily(res, days):
    g = res.groupby("d").pnl.sum(); return g.reindex(days).fillna(0.0).values

def block_boot_idx(n, size, B, seed):
    rng = np.random.default_rng(seed); nb = int(math.ceil(n / size)); st = rng.integers(0, n, (B, nb)); idx = (st[:, :, None] + np.arange(size)[None, None, :]) % n
    return idx.reshape(B, -1)[:, :n]

def main():
    c = conn(); L = load_legs(c); L = L[L.rk <= 5].reset_index(drop=True); tmm = team_map(c)
    gm = q(c, "select replace(player_id,'nba_','') pid, game_date d, game_id gid from nba_stats.player_game_log where game_date>=date '2025-10-01'"); gm["d"] = pd.to_datetime(gm["d"]).dt.date; gm = gm.drop_duplicates(["pid", "d"])
    L = L.merge(gm, on=["pid", "d"], how="left"); L["team"] = [tmm.get((a, b)) for a, b in zip(L.pid, L.d)]; L = L[L.gid.notna() & L.team.notna()].reset_index(drop=True)
    L["qual"] = asof_qual(L).values; PS = pair_stats(L); cm = CovModel(PS); mask = L.qual.values; structs = [(2, False), (4, True)]
    base = run_slips(L, mask, "hre", tmm, "underdog", structs); v_ind = run_ev(L, mask, tmm, cm, False, structs); v_cov = run_ev(L, mask, tmm, cm, True, structs)
    days = sorted(set(L.d[mask])); s27 = np.array([d >= S26 for d in days]); P("days", len(days), "26/27 days", int(s27.sum()))
    rows = []; boots = []
    for st in structs:
        lab = struct_label(st); xb = daily(base[st], days); xi = daily(v_ind[st], days); xc = daily(v_cov[st], days); nb_ = base[st].groupby("d").size().reindex(days).fillna(0).values; nc_ = v_cov[st].groupby("d").size().reindex(days).fillna(0).values
        for nm, x, nn in [("BASE", xb, nb_), ("ev_indep", xi, None), ("ev_cov", xc, nc_)]:
            for sea, m in [("all", np.ones(len(days), bool)), ("25/26", ~s27), ("26/27", s27)]:
                rows.append(dict(struct=lab, variant=nm, season=sea, days=int(m.sum()), units=float(x[m].sum()), maxdd=dd_of(x[m]), lose_run=run_len(x[m]), lose_days_pct=100 * float((x[m] < 0).mean()),
                                 roi=100 * float(x[m].sum() / max((base[st].groupby("d").size().reindex(days).fillna(0).values[m]).sum() if nn is None else nn[m].sum(), 1))))
        # paired block bootstrap of DD difference
        idx = block_boot_idx(len(days), 5, 2000, 17); dd_b = np.array([dd_of(xb[i]) for i in idx]); dd_c = np.array([dd_of(xc[i]) for i in idx]); dd_i = np.array([dd_of(xi[i]) for i in idx])
        rl_b = np.array([run_len(xb[i]) for i in idx]); rl_c = np.array([run_len(xc[i]) for i in idx]); ld_b = (xb[idx] < 0).mean(1); ld_c = (xc[idx] < 0).mean(1)
        rows.append(dict(struct=lab, variant="BOOT cov-base", season="all", maxdd=float((dd_c - dd_b).mean()), lose_run=float((rl_c - rl_b).mean()), lose_days_pct=100 * float((ld_c - ld_b).mean()),
                         units=float(np.percentile(dd_c - dd_b, 95)), roi=float((dd_c < dd_b).mean())))   # units=p95 of DD diff; roi col reused = P(DD_cov < DD_base)
        rows.append(dict(struct=lab, variant="BOOT cov-indep", season="all", maxdd=float((dd_c - dd_i).mean()), units=float(np.percentile(dd_c - dd_i, 95)), roi=float((dd_c < dd_i).mean())))
        rows.append(dict(struct=lab, variant="BOOT P(run_cov<run_base)", season="all", roi=float((rl_c < rl_b).mean()), lose_run=float((rl_c - rl_b).mean())))
        rows.append(dict(struct=lab, variant="BOOT P(losedays_cov<base)", season="all", roi=float((ld_c < ld_b).mean()), lose_days_pct=100 * float((ld_c - ld_b).mean())))
        # paired ROI difference
        pr_ = paired_report(base[st], v_cov[st]); rows.append(dict(struct=lab, variant="PAIRED dROI cov-base", season="all", roi=pr_["dROI"], units=pr_["p5"], maxdd=pr_["d2526"], lose_run=pr_["d2627"]))
    R = pd.DataFrame(rows); pr(R, "DD OVERLAY (BOOT rows: roi col = prob; units col = p95 of DD diff; PAIRED row: roi=dROI units=p5 maxdd=d25/26 lose_run=d26/27)", 3)
    # placebo
    PLr = []
    for rep in range(PLACEBO):
        rng = np.random.default_rng(1000 + rep); rr = run_rand(L, mask, tmm, structs, rng)
        for st in structs:
            x = daily(rr[st], days); PLr.append(dict(rep=rep, struct=struct_label(st), maxdd=dd_of(x), lose_run=run_len(x), lose_days_pct=100 * float((x < 0).mean()), units=float(x.sum()), nslips=len(rr[st])))
    PLd = pd.DataFrame(PLr); S = PLd.groupby("struct").agg(maxdd_mean=("maxdd", "mean"), maxdd_p10=("maxdd", lambda s: s.quantile(.1)), maxdd_min=("maxdd", "min"), run_mean=("lose_run", "mean"), units_mean=("units", "mean"), nslips=("nslips", "mean")).reset_index()
    obs = R[(R.variant == "ev_cov") & (R.season == "all")].set_index("struct"); S["obs_cov_maxdd"] = S.struct.map(obs.maxdd); S["obs_cov_units"] = S.struct.map(obs.units); S["cov_below_plc_p10"] = S.obs_cov_maxdd < S.maxdd_p10
    S["rank_pct_cov_dd"] = [float((PLd[PLd.struct == s].maxdd <= o).mean()) for s, o in zip(S.struct, S.obs_cov_maxdd)]; pr(S, "PLACEBO random-among-top9 combos (DD)", 2)
    save_table(c, "r3_dd_metrics", R); save_table(c, "r3_dd_placebo", S.assign(cov_below_plc_p10=S.cov_below_plc_p10.astype(int))); P("DONE R3 DD")
if __name__ == "__main__": main()
