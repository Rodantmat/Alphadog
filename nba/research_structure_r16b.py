#!/usr/bin/env python3
"""RESEARCH (READ-ONLY on production) - STRUCTURE ROUND 16b (tasks 4 and 5): combined all-apps election table + forward-test checkpoint thresholds (100/200/300 slips).
Imports research_structure_r16 (-> r15 -> r14 -> ... r6). Builds: UD books (T.55 primary, P4 k.5, N_emp<=3.0 wide, P5 W2 k.3 core-heavy), UD gated sets read from the r16 GATE run (nba_research.x_structure_r16_series, run GATE16RUN), PP core (R14/R15 book, PP pricing), Fliff core (PP-proxy x .9, UNCONFIRMED).
Output: per-set daily stake, per-app daily stake caps (admission by priority until the cap), combined all-apps daily stake / pnl / risk, shadow-only sets at stake 0, and a block-bootstrap checkpoint study (100/200/300 slips) under H_real, H_defl (-8 pts), H_null (ROI 0), H_neg (-10%).
Env: RUN16 PROCS GATE16RUN (run name of the r16 GATE stage whose series are read). Writes only nba_research.x_structure_r16_lines / _cells / _series."""
import os, sys, collections, math, time, json
os.environ.setdefault("DEND", "2026-12-21")
import numpy as np
import psycopg
import research_structure_r16 as X
R15 = X.R15; R14 = X.R14; R13 = X.R13; R12 = X.R12; R11 = X.R11; R10 = X.R10; R9 = X.R9; R8 = X.R8; R7 = X.R7; R6 = X.R6
S_, mk8 = X.S_, X.mk8; M = X.M; tee = X.tee; fx = X.fx; arr_w = X.arr_w; cap_select = X.cap_select; neff_cap = X.neff_cap; PW = X.PW; WSCH = X.WSCH
collect2, collect3, fl, drought_is, daily_stats, evm = X.R14.collect2, X.collect3, X.fl, X.drought_is, X.daily_stats, X.evm
RUN = os.environ.get("RUN16", "r16b"); G16 = os.environ.get("GATE16RUN", "r16g"); NAN = float("nan")
X.STG = "ELECT"; X.RUN = RUN
NAN = float("nan")


def load_series(table, run, name):
    G = R6.GDAYS; ix = {d: i for i, d in enumerate(G)}; c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    try: rows = c.execute(f"select d, profit, staked, {'n' if table.endswith('r16_series') else 'staked'} from nba_research.{table} where run=%s and name=%s", (run, name)).fetchall()
    except Exception as e: tee("R16b|series-load-fail", table, run, name, repr(e)); return None
    c.close()
    if not rows: return None
    P = np.zeros(len(G)); S = np.zeros(len(G)); N = np.zeros(len(G))
    for d, p, s, n in rows:
        if d in ix: P[ix[d]] += p; S[ix[d]] += s; N[ix[d]] += n
    return P, S, N


def stake_cap(kept, wf, scale, cap):
    """per day admit slips in priority order while the day's stake (scale x sum w) stays <= cap units; the first slip of a day is always admitted"""
    byd = collections.defaultdict(list)
    for x in kept: byd[x["di"]].append(x)
    out = []
    for di, L in byd.items():
        used = 0.0
        for j, x in enumerate(sorted(L, key=lambda z: (z["prio"], z["seq"]))):
            w = scale * wf(x)
            if j == 0 or used + w <= cap + 1e-9: out.append(x); used += w
    return out


def safe_scale(p, s, p_ref, s_ref):
    nonpo = M["nonpo"]; bm = nonpo & (s > 0); bmk = nonpo & (s_ref > 0); sc = {}
    sc["a"] = .3 * p_ref[bmk].std() / p[bm].std()
    ms = [mk for mk in (M["H1"], M["H2"]) if (bm & mk).sum() > 20 and (bmk & mk).sum() > 20]
    sc["b"] = min(.3 * p_ref[bmk & mk].std() / p[bm & mk].std() for mk in ms)
    ms2 = [mk for mk in (nonpo, M["H1"], M["H2"]) if (bm & mk).sum() > 20 and (bmk & mk).sum() > 20]
    sc["c"] = min(.3 * abs(np.percentile(p_ref[bmk & mk], 5)) / abs(np.percentile(p[bm & mk], 5)) for mk in ms2)
    return min(sc.values()), sc


def app_stats(p, s, n, scale, label):
    nonpo = M["nonpo"]; r = R13.full(p, s, label, "ELECT", n=n, save=False)
    if r is None: return None
    bm = nonpo & (s > 0); st = scale * s[bm]; dp = scale * p[bm]
    r.update(dict(stake_mean=float(st.mean()), stake_p95=float(np.percentile(st, 95)), stake_max=float(st.max()), daysd=float(dp.std()), dd_u=float(scale * r["dd"]), dr=drought_is(p, s), p5=float(np.percentile(dp, 5))))
    return r


def row(app, name, struct, r, scale, verdict):
    return (f"R16b|ELECTROW {app} | {name} | {struct} | spd {r['spd']:.2f} | ROI {fx(r['roi'])} (defl {fx(r['defl'])}) | 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} (n {r['ho_n']}) | lose {r['lose']:.0f}% run {r['run']} drought {r['dr']}d | "
            f"core unit {scale:.3f}u -> daily stake mean {r['stake_mean']:.2f}u p95 {r['stake_p95']:.2f}u max {r['stake_max']:.2f}u day sd {r['daysd']:.2f}u p5-day {r['p5']:+.2f}u dd {r['dd_u']:.1f}u | {verdict}")


def block_paths(p, s, n, nslips, H, nsim=2000, blk=7, seed=161):
    """block bootstrap of days (all regular days incl. zero-bet days, so calendar days are real) until cumulative slips >= nslips; H shifts profit to hypothesis ROI: 'real' as is, 'defl' -8 pts of stake, 'null' ROI 0, 'neg' -10%"""
    nonpo = M["nonpo"]; idx = np.where(nonpo)[0]; pp = p[idx]; ss = s[idx]; nn = n[idx]; roi0 = pp.sum() / ss.sum()
    tgt = {"real": roi0, "defl": roi0 - .08, "null": 0.0, "neg": -.10}[H]; pp = pp - (roi0 - tgt) * ss
    rng = np.random.default_rng(seed); L = len(idx); res = []
    for _ in range(nsim):
        cs = 0.0; days = []; tot = 0.0; st = 0.0
        while cs < nslips:
            z = int(rng.integers(0, L))
            for k in range(blk):
                j = (z + k) % L; days.append(j); cs += nn[j]
                if cs >= nslips: break
        a = pp[days]; b = ss[days]; roi = 100 * a.sum() / b.sum(); cum = np.cumsum(a); dd = float(np.max(np.maximum.accumulate(np.maximum(cum, 0)) - cum)) if len(cum) else 0.0
        bet = b > 0; lose = (a < 0) & bet; run = best = 0
        for q, w in zip(lose, bet):
            if not w: continue
            run = run + 1 if q else 0; best = max(best, run)
        res.append((roi, dd, best, 100 * lose.sum() / max(1, bet.sum()), len(days), cs))
    return np.array(res)


def stage_ELECT():
    rawu, rawp = R12.prep(True, False)
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); rfl, _ = R8.load_raw8(conn, "fliff", ["regular"]); conn.close()
    R8.build_ds8("fl_nat", rfl, "r5hre", True, "none"); R12.finish_prep(); nonpo = M["nonpo"]; G = R6.GDAYS; nd = len(G); ds = "ud_rank"
    tee("R16b|PREREG ELECT (frozen before any run): UD sets built in this process (T.55 primary, P4 k.5 W0 P6L5G12, N_emp<=3.0 wide P12L10G24 W0 with the R15 realised rho, P5 W2 k.3 P6L5G12) + gated GA/GB sets read from the r16 GATE run series; PP core = PP4F59 (w1) + PP4F57/PP5F57/PP5F59 (w.5) x3 RK5 T named, caps P6L5G12, confirmed PP Flex table; Fliff core = FL3P57 (w1), FL3P55 x2, FL4P57 (w.5), PP-proxy x.9 UNCONFIRMED, caps P6L5G12. Core unit per set = SAFE scale (min of pooled sd parity, worst-season sd parity, 5%-tail parity vs the live primary at 0.3u). Per-app daily stake caps by admission in priority order. Combined = UD set + PP at 0.1u shadow pilot (and 0). Shadow-only sets listed at stake 0. Checkpoint study: 7-day block bootstrap of the set's regular days until 100/200/300 slips.")
    byn, slips, order, fixed = X.build_port16(ds); av = set(order); wfW0 = lambda x: PW[x["set"]]
    kept0 = [x for x in cap_select(slips, {"B55", "H55"}, (3, 2, 6)) if nonpo[x["di"]]]; p0, s0, n0 = arr_w(kept0)
    poolk = [x for x in cap_select(slips, set(order), (12, 10, 24)) if nonpo[x["di"]]]; rt, v = R15.pair_corr_table(poolk); rho = {c: rt[c][0] for c in rt}
    fullk = [x for x in cap_select(slips, {"BD", "HD", "B57", "H57", "F4", "F4b", "B55", "H55"}, (6, 5, 12)) if nonpo[x["di"]]]
    p4k, _ = neff_cap(fullk, wfW0, .5); nk, ne, rk = R15.risk_cap(poolk, wfW0, rho, "N", 3.0)
    fk = [x for x in cap_select(slips, set(order), (6, 5, 12)) if nonpo[x["di"]]]; W2 = WSCH["W2"]; wf2 = lambda x: W2[x["set"]]; k2, _ = neff_cap(fk, wf2, .3)
    UD = collections.OrderedDict()
    UD["UD T.55 primary P3L2G6 (live)"] = (kept0, lambda x: 1.0, "B+H T.55 P3L2G6, 1 unit per slip")
    UD["UD P4 k.5 W0 P6L5G12"] = (p4k, wfW0, "P4 sources W0 1/.5, N_eff k.5, caps P6L5G12")
    UD["UD N_emp<=3.0 wide P12L10G24 W0"] = (nk, wfW0, "all 16 sources W0, empirical budget N_emp<=3.0, caps P12L10G24")
    UD["UD P5 W2 k.3 P6L5G12 (core-heavy)"] = (k2, wf2, "all 16 sources W2 1/.75/.4/.2, N_eff k.3, caps P6L5G12")
    rows = {}; SERIES = {}
    for nm, (kept, wf, st_) in UD.items():
        p, s, n = arr_w(kept, wf); SERIES[nm] = (p, s, n); sc, parts = safe_scale(p, s, p0, s0)
        r = app_stats(p, s, n, sc, nm)
        if r: rows[nm] = (r, sc, st_); tee(f"R16b|SAFE {nm}: scales a {parts['a']:.3f} b {parts['b']:.3f} c {parts['c']:.3f} -> core unit {sc:.3f}u")
    gate_sets = [("GATEFIX_GA_Wa_k.5", "UD gated core GA Wa k.5 P6L5G12 (tr10>=.6)"), ("GATEFIX_GB25_Wa_k.5", "UD gated core + 25% ungated fill k.5"), ("GATEFIX_GA_Wb_k.3", "UD gated core GA Wb k.3 P6L5G12")]
    for sname, lab in gate_sets:
        z = load_series("x_structure_r16_series", G16, sname)
        if z is None: tee(f"R16b|GATE series {sname} not found in run {G16}"); continue
        p, s, n = z; sc, parts = safe_scale(p, s, p0, s0); r = app_stats(p, s, n, sc, lab)
        if r: rows[lab] = (r, sc, "gated sources (GATE run)"); SERIES[lab] = (p, s, n); tee(f"R16b|SAFE {lab}: scales a {parts['a']:.3f} b {parts['b']:.3f} c {parts['c']:.3f} -> core unit {sc:.3f}u (series cover all regular days)")
    # PP and Fliff cores
    CPP = collections.OrderedDict([("PP4F59", (4, "F", 3, .59, 5, 1.0)), ("PP4F57", (4, "F", 3, .57, 5, .5)), ("PP5F57", (5, "F", 3, .57, 5, .5)), ("PP5F59", (5, "F", 3, .59, 5, .5))])
    CFL = collections.OrderedDict([("FL3P57", (3, "P", 1, .57, 5, 1.0)), ("FL3P55b", (3, "P", 2, .55, 5, .5)), ("FL4P57", (4, "P", 1, .57, 5, .5))])
    ALL = collections.OrderedDict()
    for k, (sz, kd, n_, T, RK, w) in CPP.items(): ALL[k] = ("pp_excl", [S_(sz, kd, n_, T, RK, "hre", "b2", "none")], "chain", "PP")
    for k, (sz, kd, n_, T, RK, w) in CFL.items(): ALL[k] = ("fl_nat", [S_(sz, kd, n_, T, RK, "hre", "b2", "none")], "chain", "FL")
    res = R8.par8([mk8(k, ALL[k][0], ALL[k][1], ALL[k][2]) for k in ALL]); bn2 = {c["name"]: r for c, r in res}
    W = {k: v[5] for k, v in list(CPP.items()) + list(CFL.items())}; wfa = lambda x: W[x["set"]]
    APPS = {}
    for app, CC, mkpr in (("PP", CPP, lambda: R14.pr_scale("PP", 1.0)), ("FL", CFL, lambda: R14.pr_fl(.9))):
        srcs = [k for k in CC if k in bn2]; slp = collect2(bn2, {k: ALL[k] for k in srcs}, srcs, mkpr()); kept = [x for x in cap_select(slp, set(srcs), (6, 5, 12)) if nonpo[x["di"]]]
        p, s, n = arr_w(kept, wfa); APPS[app] = (kept, p, s, n)
    pp_scale = .1; fl_scale = 0.0
    for app, nm, struct, scl, ver in (("PP", "PP core P6L5G12", "PP4F59 w1 + PP4F57/PP5F57/PP5F59 w.5, caps P6L5G12", .1, "SHADOW pilot <=0.1u (hold-out negative)"), ("FL", "Fliff native core P6L5G12", "FL3P57 w1 + FL3P55/FL4P57 w.5 (PP proxy x.9, UNCONFIRMED)", .1, "SHADOW 0 (unconfirmed table)")):
        kept, p, s, n = APPS[app]; r = app_stats(p, s, n, scl, nm)
        if r: rows[nm] = (r, scl, struct); SERIES[nm] = (p, s, n)
    # print election rows
    verdicts = {"UD T.55 primary P3L2G6 (live)": "LIVE (current)", "UD P4 k.5 W0 P6L5G12": "SHADOW-strong (hindsight kappa)", "UD N_emp<=3.0 wide P12L10G24 W0": "SHADOW (6/day, empirical budget)", "UD P5 W2 k.3 P6L5G12 (core-heavy)": "SHADOW (core-heavy, hindsight k)"}
    for nm, (r, sc, st_) in rows.items():
        app = "UD" if nm.startswith("UD") else ("PP" if nm.startswith("PP") else "FL")
        tee(row(app, nm, st_, r, sc, verdicts.get(nm, "SHADOW (see GATE log)" if "gated" in nm else ("SHADOW pilot <=0.1u" if app == "PP" else "SHADOW stake 0"))))
        save_cell_ = X.save_cell; save_cell_("ELECT", nm, r, json.dumps(dict(scale=sc, stake_mean=r["stake_mean"], stake_p95=r["stake_p95"], stake_max=r["stake_max"])))
    # per-app daily stake caps (UD sets)
    for nm in ("UD P4 k.5 W0 P6L5G12", "UD N_emp<=3.0 wide P12L10G24 W0", "UD P5 W2 k.3 P6L5G12 (core-heavy)"):
        kept, wf, _ = UD[nm]; sc = rows[nm][1]
        for cap in (1.0, 1.25, 1.5, 2.0, 99.0):
            k3 = stake_cap(kept, wf, sc, cap); p, s, n = arr_w(k3, wf); r = app_stats(p, s, n, sc, nm)
            if r: tee(f"R16b|CAPROW {nm} daily cap {cap}u: spd {r['spd']:.2f} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} | lose {r['lose']:.0f}% run {r['run']} drought {r['dr']}d dd {r['dd_u']:.1f}u | daily stake mean {r['stake_mean']:.2f}u p95 {r['stake_p95']:.2f}u max {r['stake_max']:.2f}u")
    # combined all-apps (UD set + PP pilot), daily series at actual stake units
    ppk, ppp, pps, ppn = APPS["PP"]; flk, flp, fls, fln = APPS["FL"]
    def comb(label, parts):
        P = sum(sc * SERIES[nm][0] for nm, sc in parts); S = sum(sc * SERIES[nm][1] for nm, sc in parts); N = sum(SERIES[nm][2] for nm, sc in parts)
        bm = nonpo & (S > 0); r = R13.full(P, S, label, "ELECTC", n=N, save=False)
        if r is None: return
        st = S[bm]; dp = P[bm]; cr = ""
        if len(parts) > 1:
            a = SERIES[parts[0][0]][0] * parts[0][1]; b = SERIES[parts[1][0]][0] * parts[1][1]; cr = f" | daily-pnl corr {parts[0][0][:12]}~{parts[1][0][:8]} {np.corrcoef(a[nonpo], b[nonpo])[0,1]:+.2f}"
        tee(f"R16b|COMBO {label}: slips/day {r['spd']:.2f} ROI {fx(r['roi'])} (defl {fx(r['defl'])}) 25/26 {fx(r['h1'])} 26/27 {fx(r['h2'])} HO {fx(r['ho'])} | lose {r['lose']:.0f}% run {r['run']} drought {drought_is(P, S)}d | TOTAL daily stake mean {st.mean():.2f}u p95 {np.percentile(st,95):.2f}u max {st.max():.2f}u | day sd {dp.std():.2f}u p5 {np.percentile(dp,5):+.2f}u dd {r['dd']:.1f}u (actual units){cr}")
    base_ud = [nm for nm in UD if nm in rows]
    for ud in ("UD T.55 primary P3L2G6 (live)", "UD P4 k.5 W0 P6L5G12", "UD N_emp<=3.0 wide P12L10G24 W0", "UD P5 W2 k.3 P6L5G12 (core-heavy)"):
        if ud not in rows: continue
        sc = rows[ud][1]
        comb(f"{ud} alone", [(ud, sc)])
        if "PP core P6L5G12" in SERIES: comb(f"{ud} + PP pilot 0.1u", [(ud, sc), ("PP core P6L5G12", .1)])
    # checkpoint study
    tee("R16b|PREREG SPEC thresholds: for each set the 7-day block bootstrap draws regular days (zero-bet days kept) until the cumulative slip count reaches N (100/200/300); hypotheses: real (as in-sample), defl (-8 pts), null (ROI 0), neg (-10%). PASS threshold tau_pass(N) = 95th percentile of ROI_N under null; FAIL threshold tau_fail(N) = 5th percentile of ROI_N under defl; power = P(ROI_N >= tau_pass | defl) and P(ROI_N < tau_fail | null). Path alarms (DD, longest losing-day run) = 95th percentile under defl.")
    for nm in ("UD T.55 primary P3L2G6 (live)", "UD P4 k.5 W0 P6L5G12", "UD N_emp<=3.0 wide P12L10G24 W0", "UD P5 W2 k.3 P6L5G12 (core-heavy)", "UD gated core GA Wa k.5 P6L5G12 (tr10>=.6)", "UD gated core GA Wb k.3 P6L5G12", "PP core P6L5G12"):
        if nm not in SERIES: continue
        p, s, n = SERIES[nm]; sc = rows[nm][1]; spd = float(n[nonpo & (n > 0)].sum() / max(1, nonpo.sum()))
        for N in (100, 200, 300):
            out = {H: block_paths(p, s, n, N, H, nsim=1500) for H in ("real", "defl", "null", "neg")}
            tp = float(np.percentile(out["null"][:, 0], 95)); tf = float(np.percentile(out["defl"][:, 0], 5)); sdn = float(out["null"][:, 0].std())
            pw = float((out["defl"][:, 0] >= tp).mean()); pwr = float((out["real"][:, 0] >= tp).mean()); fw = float((out["null"][:, 0] < tf).mean()); fneg = float((out["neg"][:, 0] < tf).mean())
            dd95 = float(np.percentile(out["defl"][:, 1], 95)) * sc; run95 = float(np.percentile(out["defl"][:, 2], 95)); lo = float(np.percentile(out["defl"][:, 3], 5)); hi = float(np.percentile(out["defl"][:, 3], 95)); days = float(np.median(out["defl"][:, 4]))
            tee(f"R16b|SPEC {nm} N={N}: median calendar days (regular days) {days:.0f} | ROI_N sd under null {sdn:.1f} | PASS tau {tp:+.1f}% (false-pass 5%; power under defl {100*pw:.0f}%, under real {100*pwr:.0f}%) | FAIL tau {tf:+.1f}% (false-fail 5% under defl; power vs null {100*fw:.0f}%, vs -10% {100*fneg:.0f}%) | defl-path p95: DD {dd95:.1f}u at core unit {sc:.3f}u, longest losing-day run {run95:.0f}, losing-day share p5-p95 {lo:.0f}-{hi:.0f}% | ROI_N under defl median {np.median(out['defl'][:,0]):+.1f} [p5 {np.percentile(out['defl'][:,0],5):+.1f}, p95 {np.percentile(out['defl'][:,0],95):+.1f}]")
    tee("R16b|ELECT done")


if __name__ == "__main__":
    t0 = time.time(); tee(f"R16b|START run {RUN} gate-run {G16} procs {R8.PROCS}")
    stage_ELECT(); tee(f"R16b|DONE in {time.time()-t0:.0f}s")
