#!/usr/bin/env python3
"""RESEARCH stage-6 atlas (READ-ONLY on production; writes ONLY nba_research.x_atlas6_*_<app>). Imports the unchanged stage-1..5 engines.
Env: APP=underdog|prizepicks|sleeper|fliff  STAGE6=ht,split,chosen,legrank,rules  BB=2000 BLK=5  NSPLIT=20 NPL=30  SYNTH=1 (offline smoke test)
Tasks
  ht      : PRE-REGISTERED test of the high-pre-game-total opposing-stack rule (UD). Family m=24 (3 pools x P2x8/F4x12 x side AN/UU x total-rule top-tercile/top-half). Total = morning game_lines_snapshots
            (window fills only older seasons), as-of expanding tertile/median over strictly earlier dates. Control = gs1 slips from the same pool on the SAME days, exposure matched (control truncated to the
            stack slip count of the day). Also vs nat and vs the same stack without the total condition (nested). Day-block bootstrap (block 5, B=2000), Holm and Westfall-Young across the 24.
  split   : split-pairs control. Same legs as the stack set, opposing pairs re-assigned to different slips (random valid swaps, NSPLIT draws, all constraints kept). d_raw = realised stack - realised split;
            d_adj subtracts the independence-expected difference (hit-rate-est product) so the pairing-by-multiplier effect is removed. Isolates correlation from pool quality.
  chosen  : ranking-chosen stack slips vs NPL random same-spec draws: feature gaps (pool position, hre, multiplier, side, total) and realised vs hre-expected gap.
  legrank : leg-level hit rate and residual (won - hre) by pool rank bucket x side (day-block CI).
  rules   : simple as-of non-stack rules (top-K truncation, hre above day-pool quantile, depth slices) vs nat K=70, exposure matched, Holm/WY per kind.
"""
import os, sys, math, json, gc, time, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import research_atlas as ra
import research_atlas2 as r2
import research_atlas3_s3 as s3
import research_atlas4_s4 as a4
import research_atlas4_s4b as b4
import research_atlas5_s5 as a5

APP = a4.APP; AS = a4.AS; SYNTH = a4.SYNTH; log = a4.log; emit = a5.emit
ST6 = os.environ.get("STAGE6", "ht,split,chosen,legrank,rules").split(",")
BB = int(os.environ.get("BB", "2000")); BLK = int(os.environ.get("BLK", "5")); NSPLIT = int(os.environ.get("NSPLIT", "20")); NPL = int(os.environ.get("NPL", "30"))
HT, HH = a4.B_HT, 16
S = a4.S
POOLS = a4.POOLS[APP]
UDSTR = [(2, "P", 8), (4, "F", 12)]
STRS = UDSTR if APP == "underdog" else [(3, "F", 8), (5, "F", 8), (6, "F", 8)]
T0 = time.time()

# =============================================================== environment: pre-game total as-of
def attach_total(ctx, conn):
    u = ctx.u; n = u.n
    if SYNTH:
        codes = pd.factorize(u.team)[0]; ctx.game = np.array([f"{d}-{min(c, c ^ 1)}-{max(c, c ^ 1)}" for d, c in zip(u.di, codes)], dtype=object)  # synthetic opposing teams so stacks exist
        rng = np.random.default_rng(5); gi, uq = pd.factorize(ctx.game); v = rng.normal(226, 9, len(uq)); ctx.tot = v[gi]
        thr = np.quantile(v, [1 / 3, 1 / 2, 2 / 3]); ctx.ht = ctx.tot > thr[2]; ctx.hh = ctx.tot > thr[1]
        ctx.env = (np.where(ctx.ht, HT, 0) | np.where(ctx.hh, HH, 0)).astype(np.int16); return
    ab = {r[1]: r[0] for r in conn.execute("select abbreviation, full_name from nba_ref.teams")}; ab["Los Angeles Clippers"] = "LAC"
    fr = []
    for lab in ("morning", "window"):
        rows = conn.execute("""select game_date, home_team, away_team, avg(point) filter (where market='totals' and outcome='Over') from nba_market.game_lines_snapshots
                               where snapshot_label=%s group by 1,2,3""", (lab,)).fetchall()
        x = pd.DataFrame(rows, columns=["game_date", "home", "away", "tot"]); x["lab"] = lab; fr.append(x)
        log(f"TOT|label {lab}: {len(x)} games, totals {int(x.tot.notna().sum())}")
    E = pd.concat(fr, ignore_index=True); E["game_date"] = pd.to_datetime(E.game_date).dt.date
    E["h"] = E.home.map(ab); E["a"] = E.away.map(ab); E = E.dropna(subset=["h", "a"])
    E["key"] = [f"{d.toordinal()}{min(h, a)}{max(h, a)}" for d, h, a in zip(E.game_date, E.h, E.a)]
    out = {}
    for lab in ("morning", "window"):
        for r in E[E.lab == lab].itertuples():
            if pd.notna(r.tot) and r.key not in out: out[r.key] = (r.game_date, float(r.tot), lab)
    rows = sorted(((v[0], k, v[1]) for k, v in out.items()), key=lambda x: x[0]); prior = []; thr = {}; i = 0
    for d in sorted({r[0] for r in rows}):
        thr[d] = tuple(np.quantile(prior, [1 / 3, 1 / 2, 2 / 3])) if len(prior) >= 150 else (np.nan,) * 3
        while i < len(rows) and rows[i][0] == d: prior.append(rows[i][2]); i += 1
    ht = {}; hh = {}
    for d, k, t in rows:
        q = thr[d]
        if np.isfinite(q[0]): ht[k] = t > q[2]; hh[k] = t > q[1]
    tot = np.full(n, np.nan); fh = np.zeros(n, bool); fk = np.zeros(n, bool); known = np.zeros(n, bool)
    for j, g in enumerate(ctx.game):
        v = out.get(g)
        if v: tot[j] = v[1]
        if g in ht: fh[j] = ht[g]; fk[j] = hh[g]; known[j] = True
    ctx.tot = tot; ctx.ht = fh; ctx.hh = fk
    ctx.env = (np.where(fh, HT, 0) | np.where(fk, HH, 0)).astype(np.int16)
    lab_share = pd.Series([v[2] for v in out.values()]).value_counts().to_dict()
    log(f"TOT|legs {n}: total known {100*np.isfinite(tot).mean():.1f}%, as-of bucket known {100*known.mean():.1f}%, top-tercile {100*fh.mean():.1f}%, top-half {100*fk.mean():.1f}%, label use {lab_share}")

# =============================================================== helpers
SPEC_BASE = {"AN": "AN", "UU": "UU"}
def stack_spec(side, env, nst=1): return S(2, side, "opp", env, nst)

def matched_day(prA, HA, prB, HB, ns):
    """exposure-matched day arrays: both truncated to the first m=min(countA,countB,ns) slips of the day."""
    pa = ~np.isnan(HA); pb = ~np.isnan(HB)
    ca = np.minimum(pa.sum(1), ns); cb = np.minimum(pb.sum(1), ns); m = np.minimum(ca, cb)
    j = np.arange(HA.shape[1])[None, :]; msk = j < m[:, None]
    PA = np.where(msk & pa, prA, 0.0).sum(1); PB = np.where(msk & pb, prB, 0.0).sum(1)
    return PA, PB, m.astype(float)

def day_roi(P, C, mask): return 100.0 * P[mask].sum() / max(C[mask].sum(), 1e-9)

def boot_pair(PA, PB, C, TD, cnt):
    """PA, PB, C: (n x K) test-day arrays -> D (B x K) ROI differences (A minus B) per 100, plus point estimates"""
    fa = cnt @ PA; fb = cnt @ PB; fc = np.maximum(cnt @ C, 1e-9)
    return (fa - fb) / fc * 100.0, (PA.sum(0) - PB.sum(0)) / np.maximum(C.sum(0), 1e-9) * 100.0

# =============================================================== TASK ht
def task_ht(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnt = a5.block_counts(n, BB, BLK, 21)
    fam = []; ctlcache = {}; rows = []; PK = []
    s1d = (u.blk_day[TD] == 1); s2d = (u.blk_day[TD] >= 2); hod = (u.dord[TD] >= s3.HO0.toordinal())
    def get(pk, size, st, spec_key, spec):
        k = (pk, size, st, spec_key)
        if k not in ctlcache:
            H, MA, MW, SG, TL, TE = a4.build4(ctx, s3.pool(ctx, *pk), size, spec)
            ctlcache[k] = (a4.payvec4(size, st, H, MA, MW, SG), H)
        return ctlcache[k]
    t0 = time.time()
    for pk in POOLS:
        for size, st, ns in UDSTR:
            gs1 = get(pk, size, st, "gs1", "gs1"); nat = get(pk, size, st, "nat", None)
            for side in ("AN", "UU"):
                anyenv = get(pk, size, st, f"any_{side}", stack_spec(side, 0))
                for ename, ebit in (("HTt", HT), ("HTh", HH)):
                    stk = get(pk, size, st, f"{ename}_{side}", stack_spec(side, ebit))
                    cfg = dict(wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", side=side, rule=ename, ns=ns)
                    arr = {}
                    for cn, ctl_ in (("gs1", gs1), ("nat", nat), ("any", anyenv)):
                        PA, PB, C = matched_day(stk[0], stk[1], ctl_[0], ctl_[1], ns); arr[cn] = (PA[TD], PB[TD], C[TD])
                    fam.append((cfg, arr))
        log(f"HT built pool {pk} {time.time()-t0:.0f}s")
    m = len(fam); log(f"HT family m={m}")
    res = {}
    for cn in ("gs1", "nat", "any"):
        PA = np.array([a[cn][0] for _, a in fam]).T; PB = np.array([a[cn][1] for _, a in fam]).T; C = np.array([a[cn][2] for _, a in fam]).T
        D, dobs = boot_pair(PA, PB, C, TD, cnt); se = D.std(0, ddof=1); t = dobs / np.where(se > 1e-9, se, np.nan); p = np.array([a5.norm_sf(x) for x in t])
        okf = np.nonzero(np.isfinite(p))[0]; hm = np.full(m, np.nan); wy = np.full(m, np.nan); bh = np.full(m, np.nan)
        if len(okf): hm[okf] = a5.holm(p[okf]); bh[okf] = a5.bh(p[okf]); wy[okf] = a5.wy_stepdown(D[:, okf], dobs[okf], se[okf])
        # per season / hold-out point estimates and nonparametric one-sided p
        d1 = np.array([100 * (PA[s1d, k].sum() - PB[s1d, k].sum()) / max(C[s1d, k].sum(), 1e-9) for k in range(m)])
        d2 = np.array([100 * (PA[s2d, k].sum() - PB[s2d, k].sum()) / max(C[s2d, k].sum(), 1e-9) for k in range(m)])
        dh = np.array([100 * (PA[hod, k].sum() - PB[hod, k].sum()) / max(C[hod, k].sum(), 1e-9) for k in range(m)])
        # family mean (average over the 24 designed configs)
        Dm = D.mean(1); dm = dobs.mean(); sem = Dm.std(ddof=1)
        res[cn] = dict(d=dobs, se=se, t=t, p=p, holm=hm, bh=bh, wy=wy, d1=d1, d2=d2, dh=dh, lo=np.quantile(D, .025, axis=0), hi=np.quantile(D, .975, axis=0),
                       PA=PA, PB=PB, C=C, fam_mean=(dm, float(np.quantile(Dm, .025)), float(np.quantile(Dm, .975)), a5.norm_sf(dm / sem if sem > 1e-9 else np.nan)))
        emit(f"HTFAM|{APP}", control=cn, m=m, mean_d=dm, ci_lo=float(np.quantile(Dm, .025)), ci_hi=float(np.quantile(Dm, .975)), p=a5.norm_sf(dm / sem if sem > 1e-9 else np.nan),
             raw_p05=int((p[okf] < .05).sum()), expected_by_chance=round(.05 * len(okf), 1), holm05=int(np.nansum(hm < .05)), bh05=int(np.nansum(bh < .05)), wy05=int(np.nansum(wy < .05)), max_t=float(np.nanmax(t)))
    store["HT"] = res; store["HTFAM"] = fam
    for i, (cfg, a) in enumerate(fam):
        row = dict(app=APP, **cfg, days=int((res["gs1"]["C"][:, i] > 0).sum()), slips=float(res["gs1"]["C"][:, i].sum()),
                   roi_stack=100 * res["gs1"]["PA"][:, i].sum() / max(res["gs1"]["C"][:, i].sum(), 1e-9), roi_gs1=100 * res["gs1"]["PB"][:, i].sum() / max(res["gs1"]["C"][:, i].sum(), 1e-9),
                   roi_nat=100 * res["nat"]["PB"][:, i].sum() / max(res["nat"]["C"][:, i].sum(), 1e-9), roi_any=100 * res["any"]["PB"][:, i].sum() / max(res["any"]["C"][:, i].sum(), 1e-9))
        for cn in ("gs1", "nat", "any"):
            r_ = res[cn]
            for f_ in ("d", "se", "t", "p", "holm", "bh", "wy", "d1", "d2", "dh", "lo", "hi"): row[f"{f_}_{cn}"] = float(r_[f_][i])
        rows.append(row)
        if cfg["wset"] == "W3" and cfg["lts"] == "RL" and cfg["struct"] == "P2" and cfg["side"] == "AN" and cfg["rule"] == "HTt": store["PRIMARY"] = i
    R = pd.DataFrame(rows); store["HTDF"] = R
    s3.tab_write(conn, f"x_atlas6_ht_{AS}", rows)
    for r in R.sort_values("t_gs1", ascending=False).itertuples():
        emit(f"HTROW|{APP}", wset=r.wset, lts=r.lts, struct=r.struct, side=r.side, rule=r.rule, days=r.days, slips=r.slips, roi_stack=r.roi_stack, roi_gs1=r.roi_gs1, roi_nat=r.roi_nat, roi_any=r.roi_any,
             d_gs1=r.d_gs1, lo=r.lo_gs1, hi=r.hi_gs1, p=r.p_gs1, holm=r.holm_gs1, wy=r.wy_gs1, d1=r.d1_gs1, d2=r.d2_gs1, dh=r.dh_gs1, d_nat=r.d_nat, p_nat=r.p_nat, d_any=r.d_any, lo_any=r.lo_any, hi_any=r.hi_any, p_any=r.p_any, wy_any=r.wy_any)
    pi = store.get("PRIMARY")
    if pi is not None:
        r = R.iloc[pi]
        emit(f"HTPRIMARY|{APP}", **{k: (v.item() if isinstance(v, np.generic) else v) for k, v in r.items() if k != "app"})
    # frustration of the best three (by t vs gs1) + primary: stack vs matched gs1
    top = list(R.sort_values("t_gs1", ascending=False).index[:3]) + ([pi] if pi is not None else [])
    for i in dict.fromkeys(top):
        for nm, k in (("stack", "PA"), ("gs1", "PB")):
            P = np.zeros(u.ND); C = np.zeros(u.ND); P[TD] = res["gs1"][k][:, i]; C[TD] = res["gs1"]["C"][:, i]
            fr = a5.frust(P, C, u)
            if fr: emit(f"HTFRUST|{APP}", cfg=f"{R.iloc[i].wset}{R.iloc[i].lts}{R.iloc[i].struct}{R.iloc[i].side}{R.iloc[i].rule}", which=nm, **{k_: v_ for k_, v_ in fr.items() if k_ in (
                "days", "slips_day", "roi", "roi_s1", "roi_s2", "roi_ho", "ho_days", "lose_day_pct", "run", "drought", "dd", "worst30", "neg30_share", "mc_p_neg60", "mc_dd_p95", "mc_run10_p")})
    # availability of high-total stack on days
    for r in R[(R.struct == "P2") & (R.side == "AN")].itertuples():
        pass

# =============================================================== independence expectation (UD)
def exp_profit(legs, size, st, hh, mm):
    hs = [hh[i] for i in legs]; ms = [mm[i] for i in legs]
    if st == "P": return 3.5 * ms[0] * ms[1] * hs[0] * hs[1] - 1.0
    tab = ra.UDF[size]; E = 0.0
    for bits in itertools.product((0, 1), repeat=size):
        k = sum(bits)
        if k not in tab: continue
        pr = 1.0; mw = 1.0
        for b, h_, m_ in zip(bits, hs, ms):
            if b: pr *= h_; mw *= m_
            else: pr *= (1 - h_)
        E += pr * tab[k] * mw
    return E - 1.0

def slip_pay(legs_list, size, st, ctx):
    u = ctx.u; W = u.won; mm = ctx.mm
    H = np.array([sum(W[i] for i in L) for L in legs_list]); MA = np.array([np.prod([mm[i] for i in L]) for L in legs_list]); MW = np.array([np.prod([mm[i] for i in L if W[i] > 0]) for L in legs_list])
    return ra.pay_vec(APP, size, st, H, MA, MW)

# =============================================================== split pairs
def npairs(sl, game): return len(sl) - len({game[i] for i in sl})

def split_day(slips, ctx, rng, tries=400):
    game, team, pid = ctx.game, ctx.u.team, ctx.u.pid
    S_ = [list(s) for s in slips]; k = len(S_)
    if k < 2: return None
    def valid(sl):
        return len({pid[i] for i in sl}) == len(sl) and len({team[i] for i in sl}) == len(sl) and len({game[i] for i in sl}) == len(sl) or False
    for _ in range(tries):
        bad = [j for j, s in enumerate(S_) if npairs(s, game) > 0]
        if not bad: return S_
        j = bad[int(rng.integers(len(bad)))]; sj = S_[j]
        gc_ = {}
        for i in sj: gc_.setdefault(game[i], []).append(i)
        cand = [i for v in gc_.values() if len(v) > 1 for i in v]; x = cand[int(rng.integers(len(cand)))]
        m = int(rng.integers(k - 1)); m = m if m < j else m + 1; sm = S_[m]; y = sm[int(rng.integers(len(sm)))]
        nj = [i for i in sj if i != x] + [y]; nm = [i for i in sm if i != y] + [x]
        if npairs(nj, game) + npairs(nm, game) >= npairs(sj, game) + npairs(sm, game): continue
        if len({pid[i] for i in nj}) < len(nj) or len({pid[i] for i in nm}) < len(nm): continue
        if len({team[i] for i in nj}) < len(nj) or len({team[i] for i in nm}) < len(nm): continue
        pj = {pid[i] for i in nj}; pm = {pid[i] for i in nm}
        if len(pj & pm) > 1: continue
        ok = True
        for o, so in enumerate(S_):
            if o in (j, m): continue
            po = {pid[i] for i in so}
            if len(pj & po) > 1 or len(pm & po) > 1: ok = False; break
        if not ok: continue
        S_[j] = nj; S_[m] = nm
    return S_ if all(npairs(s, game) == 0 for s in S_) else None

SPLIT_CFGS = [("UD_S1", ("W3", -0.03, "mmw", "RL"), 2, "P", "o2_AN", 8), ("UD_S2", ("W3", -0.03, "mmw", "ALL"), 2, "P", "o2_AN", 8), ("UD_S3", ("W3", -0.03, "mmw", "ALL"), 2, "P", "o2_UU", 8),
              ("UD_S4", ("W1", 0.03, "mmw", "ALL"), 4, "F", "o2x2_AN", 12), ("HT_P2_AN", ("W3", -0.03, "mmw", "RL"), 2, "P", "HT_AN", 8), ("HT_P2_UU", ("W3", -0.03, "mmw", "ALL"), 2, "P", "HT_UU", 8),
              ("HT_F4_AN", ("W1", 0.03, "mmw", "ALL"), 4, "F", "HT_AN", 12), ("ANY_F4_AN", ("W1", 0.03, "mmw", "ALL"), 4, "F", "o2_AN", 12), ("ANY_P2_UU_RL", ("W3", -0.03, "mmw", "RL"), 2, "P", "o2_UU", 8),
              ("HH_P2_AN", ("W3", -0.03, "mmw", "RL"), 2, "P", "HH_AN", 8)]
def spec_of(name):
    if name.startswith("HT_"): return stack_spec(name[3:], HT)
    if name.startswith("HH_"): return stack_spec(name[3:], HH)
    return a4.SPECS[name]

def task_split(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnt = a5.block_counts(n, BB, BLK, 33); rows = []
    hh = np.clip(u.hre, 0.02, 0.98); mm = ctx.mm
    s1d = (u.blk_day[TD] == 1); s2d = (u.blk_day[TD] >= 2)
    for lab, pk, size, st, sn, ns in SPLIT_CFGS:
        spec = spec_of(sn); pl = s3.pool(ctx, *pk)
        H, MA, MW, SG, TL, TE, RC = a4.build4(ctx, pl, size, spec, rec=True)
        days = [d for d in RC if len(RC[d]) >= 2 and u.blk_day[d] >= 1]
        Pst = np.zeros(u.ND); Est = np.zeros(u.ND); Psp = np.zeros(u.ND); Esp = np.zeros(u.ND); C = np.zeros(u.ND); okd = np.zeros(u.ND, bool); nfail = 0; ndraw = 0
        for d in days:
            sl = RC[d][:ns]
            if len(sl) < 2: continue
            act = slip_pay(sl, size, st, ctx); ex = np.array([exp_profit(L, size, st, hh, mm) for L in sl])
            ps = []; es = []
            for r in range(NSPLIT):
                rng = np.random.default_rng(1000 * (d + 1) + r); sp = split_day(sl, ctx, rng); ndraw += 1
                if sp is None: nfail += 1; continue
                ps.append(slip_pay(sp, size, st, ctx).sum()); es.append(sum(exp_profit(L, size, st, hh, mm) for L in sp))
            if not ps: continue
            Pst[d] = act.sum(); Est[d] = ex.sum(); Psp[d] = float(np.mean(ps)); Esp[d] = float(np.mean(es)); C[d] = len(sl); okd[d] = True
        mk = okd[TD]
        if mk.sum() < 20: log(f"SPLIT {lab}: only {int(mk.sum())} usable days"); continue
        c = C[TD] * mk; draw = (Pst[TD] - Psp[TD]) * mk; adj = ((Pst[TD] - Psp[TD]) - (Est[TD] - Esp[TD])) * mk
        fc = np.maximum(cnt @ c, 1e-9); Dr = cnt @ draw / fc * 100; Da = cnt @ adj / fc * 100; Dx = cnt @ ((Est[TD] - Esp[TD]) * mk) / fc * 100
        def pt(x, msk=None):
            m_ = mk if msk is None else (mk & msk); return 100 * x[m_].sum() / max(c[m_].sum(), 1e-9) if m_.any() else np.nan
        row = dict(app=APP, label=lab, wset=pk[0], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, days=int(mk.sum()), slips=float(c.sum()), split_fail_pct=100 * nfail / max(ndraw, 1),
                   roi_stack=pt(Pst[TD]), roi_split=pt(Psp[TD]), exp_stack=pt(Est[TD]), exp_split=pt(Esp[TD]), d_raw=pt(Pst[TD] - Psp[TD]), raw_lo=float(np.quantile(Dr, .025)), raw_hi=float(np.quantile(Dr, .975)), raw_p=float((Dr <= 0).mean()),
                   d_pair_exp=pt(Est[TD] - Esp[TD]), d_adj=pt((Pst[TD] - Psp[TD]) - (Est[TD] - Esp[TD])), adj_lo=float(np.quantile(Da, .025)), adj_hi=float(np.quantile(Da, .975)), adj_p=float((Da <= 0).mean()),
                   adj_s1=pt((Pst[TD] - Psp[TD]) - (Est[TD] - Esp[TD]), s1d), adj_s2=pt((Pst[TD] - Psp[TD]) - (Est[TD] - Esp[TD]), s2d))
        rows.append(row); emit(f"SPLIT|{APP}", **{k: v for k, v in row.items() if k != "app"})
        gc.collect()
    s3.tab_write(conn, f"x_atlas6_split_{AS}", rows); store["SPLIT"] = rows

# =============================================================== chosen vs random: pool-quality features
def task_chosen(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnt = a5.block_counts(n, BB, BLK, 44); rows = []; ols_rows = []
    hh = np.clip(u.hre, 0.02, 0.98); mm = ctx.mm
    for lab, pk, size, st, sn, ns in SPLIT_CFGS[:6]:
        spec = spec_of(sn); pl = s3.pool(ctx, *pk); idx, bounds = pl
        pos = np.full(u.n, np.nan)
        for d in range(u.ND):
            a, b = bounds[d], bounds[d + 1]
            for r_, i in enumerate(idx[a:b][:70]): pos[i] = r_ + 1
        def slips_of(seed):
            H, MA, MW, SG, TL, TE, RC = a4.build4(ctx, pl, size, spec, seed=seed, rec=True)
            recs = []
            for d, sl in RC.items():
                for L in sl[:ns]:
                    recs.append((d, L))
            return recs
        def feat(recs):
            if not recs: return None
            Ls = [L for _, L in recs]; pay = slip_pay(Ls, size, st, ctx); ex = np.array([exp_profit(L, size, st, hh, mm) for L in Ls])
            f = np.array([[np.mean([pos[i] for i in L]), np.mean([hh[i] for i in L]), np.sum([math.log(mm[i]) for i in L]), np.sum([ctx.sidev[i] < 0 for i in L]), float(any(ctx.ht[i] for i in L)),
                           np.mean([u.won[i] - hh[i] for i in L])] for L in Ls])
            return np.array([d for d, _ in recs]), pay, ex, f
        ch = feat(slips_of(None))
        if ch is None: continue
        rnd = []
        for r in range(NPL):
            x = feat(slips_of(2000 + r))
            if x is not None: rnd.append(x)
        if len(rnd) < 5: continue
        names = ["pool_pos", "hre", "sum_log_mm", "n_under", "ht_any", "resid_won_minus_hre"]
        dch = ch[0]; testm = u.blk_day[dch] >= 1
        # day sums for chosen
        def daysum(dd, vals):
            o = np.zeros(u.ND); np.add.at(o, dd, vals); return o[TD]
        Pc = daysum(dch, ch[1]); Ec = daysum(dch, ch[2]); Cc = daysum(dch, np.ones(len(dch)))
        Pr = np.array([daysum(x[0], x[1]) for x in rnd]).T; Er = np.array([daysum(x[0], x[2]) for x in rnd]).T; Cr = np.array([daysum(x[0], np.ones(len(x[0]))) for x in rnd]).T
        fc = np.maximum(cnt @ Cc, 1e-9); roi_c = cnt @ Pc / fc * 100; exp_c = cnt @ Ec / fc * 100
        fr = np.maximum(cnt @ Cr, 1e-9); roi_r = (cnt @ Pr / fr * 100).mean(1); exp_r = (cnt @ Er / fr * 100).mean(1)
        g_real = roi_c - roi_r; g_exp = exp_c - exp_r; g_cal = g_real - g_exp
        p0 = lambda a_, c_, r_: (100 * a_.sum() / max(c_.sum(), 1e-9))
        pr_ = np.mean([100 * Pr[:, k].sum() / max(Cr[:, k].sum(), 1e-9) for k in range(Pr.shape[1])]); er_ = np.mean([100 * Er[:, k].sum() / max(Cr[:, k].sum(), 1e-9) for k in range(Er.shape[1])])
        row = dict(app=APP, label=lab, wset=pk[0], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, n_chosen=int(len(dch)), n_rand_draws=len(rnd),
                   roi_chosen=p0(Pc, Cc, 0), roi_random=pr_, gap_real=p0(Pc, Cc, 0) - pr_, gap_real_lo=float(np.quantile(g_real, .025)), gap_real_hi=float(np.quantile(g_real, .975)),
                   exp_chosen=p0(Ec, Cc, 0), exp_random=er_, gap_exp=p0(Ec, Cc, 0) - er_, gap_exp_lo=float(np.quantile(g_exp, .025)), gap_exp_hi=float(np.quantile(g_exp, .975)),
                   gap_cal=(p0(Pc, Cc, 0) - pr_) - (p0(Ec, Cc, 0) - er_), gap_cal_lo=float(np.quantile(g_cal, .025)), gap_cal_hi=float(np.quantile(g_cal, .975)))
        for j, nm in enumerate(names):
            row[f"{nm}_chosen"] = float(ch[3][:, j].mean()); row[f"{nm}_random"] = float(np.mean([x[3][:, j].mean() for x in rnd]))
        rows.append(row); emit(f"CHOSEN|{APP}", **{k: v for k, v in row.items() if k != "app"})
        # weighted OLS, clustered by day: profit ~ chosen + features
        X = [np.column_stack([np.ones(len(dch)), np.ones(len(dch)), ch[3][:, :5]])]; Y = [ch[1]]; Wt = [np.ones(len(dch))]; Dd = [dch]
        for x in rnd:
            X.append(np.column_stack([np.ones(len(x[0])), np.zeros(len(x[0])), x[3][:, :5]])); Y.append(x[1]); Wt.append(np.full(len(x[0]), 1.0 / len(rnd))); Dd.append(x[0])
        X = np.vstack(X); Y = np.concatenate(Y); Wt = np.concatenate(Wt); Dd = np.concatenate(Dd)
        mu = X[:, 2:].mean(0); sd = X[:, 2:].std(0) + 1e-9
        def fit(cols):
            Xs = np.column_stack([X[:, :2]] + [((X[:, 2 + c] - mu[c]) / sd[c]) for c in cols]); sw = np.sqrt(Wt)
            beta = np.linalg.lstsq(Xs * sw[:, None], Y * sw, rcond=None)[0]; e = Y - Xs @ beta
            XtWX = np.linalg.pinv((Xs * Wt[:, None]).T @ Xs); meat = np.zeros((Xs.shape[1],) * 2)
            for d in np.unique(Dd):
                m_ = Dd == d; g = (Xs[m_] * (Wt[m_] * e[m_])[:, None]).sum(0); meat += np.outer(g, g)
            V = XtWX @ meat @ XtWX; return beta, np.sqrt(np.diag(V))
        b0, s0 = fit([])
        out = dict(app=APP, label=lab, coef_chosen_raw=100 * b0[1], se_raw=100 * s0[1])
        for c_, nm in enumerate(["pool_pos", "hre", "sum_log_mm", "n_under", "ht_any"]):
            b1, s1_ = fit([c_]); out[f"coef_after_{nm}"] = 100 * b1[1]; out[f"se_after_{nm}"] = 100 * s1_[1]
        bA, sA = fit(list(range(5))); out["coef_after_all"] = 100 * bA[1]; out["se_after_all"] = 100 * sA[1]
        for c_, nm in enumerate(["pool_pos", "hre", "sum_log_mm", "n_under", "ht_any"]): out[f"beta_{nm}_std"] = 100 * bA[2 + c_]; out[f"t_{nm}"] = bA[2 + c_] / sA[2 + c_]
        ols_rows.append(out); emit(f"CHOSENOLS|{APP}", **{k: v for k, v in out.items() if k != "app"})
        gc.collect()
    s3.tab_write(conn, f"x_atlas6_chosen_{AS}", rows); s3.tab_write(conn, f"x_atlas6_chosenols_{AS}", ols_rows)

# =============================================================== leg rank profile
def task_legrank(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; pos_t = np.full(u.ND, -1); pos_t[TD] = np.arange(len(TD)); nT = len(TD); rows = []
    BK = [(1, 5), (6, 10), (11, 20), (21, 35), (36, 70)]
    for pk in POOLS:
        idx, bounds = s3.pool(ctx, *pk); st = np.zeros((nT, len(BK) * 3, 5))
        for d in TD:
            a, b = bounds[d], bounds[d + 1]; sel = idx[a:b][:70]
            for r_, i in enumerate(sel):
                bi = next(k for k, (lo, hi) in enumerate(BK) if lo <= r_ + 1 <= hi); sd = 2 if ctx.sidev[i] < 0 else 1
                v = (1.0, u.won[i], float(np.clip(u.hre[i], .02, .98)), ctx.mm[i], u.won[i] * u.mult[i])
                for col in (bi * 3, bi * 3 + sd): st[pos_t[d], col] += v
        fn = lambda S: np.stack([S[..., 1] / np.maximum(S[..., 0], 1e-9), S[..., 1] / np.maximum(S[..., 0], 1e-9) - S[..., 2] / np.maximum(S[..., 0], 1e-9), S[..., 3] / np.maximum(S[..., 0], 1e-9), S[..., 4] / np.maximum(S[..., 0], 1e-9)], -1)
        cnt = a5.block_counts(nT, BB, BLK, 55); sums = np.einsum("bn,ncm->bcm", cnt, st); pt = fn(st.sum(0, keepdims=True))[0]; bs = fn(sums)
        lo = np.nanquantile(bs, .025, axis=0); hi = np.nanquantile(bs, .975, axis=0); tot = st.sum(0)
        for bi, (l, h) in enumerate(BK):
            for sd, sn in ((0, "all"), (1, "over"), (2, "under")):
                c = bi * 3 + sd
                row = dict(app=APP, wset=pk[0], lts=pk[3], rank_lo=l, rank_hi=h, side=sn, n=float(tot[c, 0]), hit=pt[c, 0], hit_lo=lo[c, 0], hit_hi=hi[c, 0], resid=pt[c, 1], resid_lo=lo[c, 1], resid_hi=hi[c, 1], mm_mean=pt[c, 2], leg_value=pt[c, 3], leg_value_lo=lo[c, 3], leg_value_hi=hi[c, 3], hre_mean=float(tot[c, 2] / max(tot[c, 0], 1e-9)))
                rows.append({k: (float(v) if isinstance(v, (np.floating, float)) else v) for k, v in row.items()}); emit(f"LEGRANK|{APP}", **{k: v for k, v in row.items() if k != "app"})
    s3.tab_write(conn, f"x_atlas6_legrank_{AS}", rows)

# =============================================================== simple as-of rules (non-stack)
def build_rule(ctx, pl, size, lo=1, hi=70, hq=None):
    u = ctx.u; idx, bounds = pl; team = u.team; shp = (u.ND, 30)
    H = np.full(shp, np.nan); MA = np.ones(shp); MW = np.ones(shp); SG = np.zeros(shp)
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        a, b = bounds[d], bounds[d + 1]
        if b - a < size: continue
        sel = idx[a:b][:70]
        if hq is not None:
            hv = u.hre[sel]; thr = np.quantile(hv, hq); sel = sel[hv >= thr]
        sel = sel[lo - 1:hi] if hq is None else sel[:hi]
        cands = [(int(u.pid[i]), team[i], u.won[i], ctx.mm[i], ctx.game[i]) for i in sel]
        for j, s_ in enumerate(s3.build_day3(cands, size, NSMAX=20)):
            H[d, j] = sum(c[2] for c in s_); MA[d, j] = float(np.prod([c[3] for c in s_])); MW[d, j] = float(np.prod([c[3] for c in s_ if c[2] > 0]))
            SG[d, j] = 1.0 if len({c[4] for c in s_}) < len(s_) else 0.0
    return H, MA, MW, SG

def task_rules(ctx, conn, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnt = a5.block_counts(n, BB, BLK, 66); rows = []
    RULES = [("K", f"top{k}", dict(lo=1, hi=k, hq=None)) for k in (10, 15, 20, 30, 45)] + [("Q", f"hre_q{int(q*100)}", dict(lo=1, hi=70, hq=q)) for q in (0.5, 0.75)] + \
            [("S", f"slice{lo}_{hi}", dict(lo=lo, hi=hi, hq=None)) for lo, hi in ((1, 12), (13, 24), (25, 40), (41, 70))]
    s1d = (u.blk_day[TD] == 1); s2d = (u.blk_day[TD] >= 2); hod = (u.dord[TD] >= s3.HO0.toordinal())
    for pk in POOLS:
        pl = s3.pool(ctx, *pk)
        for size, st, ns in STRS:
            H0, MA0, MW0, SG0 = build_rule(ctx, pl, size); pr0 = a4.payvec4(size, st, H0, MA0, MW0, SG0)
            if pr0 is None: continue
            fam = []
            for kind, nm, kw in RULES:
                H, MA, MW, SG = build_rule(ctx, pl, size, **kw); pr = a4.payvec4(size, st, H, MA, MW, SG)
                PA, PB, C = matched_day(pr, H, pr0, H0, ns)
                if C[TD].sum() < 100: continue
                fam.append((kind, nm, PA[TD], PB[TD], C[TD], float(np.nansum(~np.isnan(H)) / max((u.blk_day >= 1).sum(), 1))))
            if not fam: continue
            for kind in ("K", "Q", "S"):
                fk = [f for f in fam if f[0] == kind]
                if not fk: continue
                PA = np.array([f[2] for f in fk]).T; PB = np.array([f[3] for f in fk]).T; C = np.array([f[4] for f in fk]).T
                D, dobs = boot_pair(PA, PB, C, TD, cnt); se = D.std(0, ddof=1); t = dobs / np.where(se > 1e-9, se, np.nan); p = np.array([a5.norm_sf(x) for x in t])
                ok = np.nonzero(np.isfinite(p))[0]; hm = np.full(len(fk), np.nan); wy = np.full(len(fk), np.nan)
                if len(ok): hm[ok] = a5.holm(p[ok]); wy[ok] = a5.wy_stepdown(D[:, ok], dobs[ok], se[ok])
                for i, f in enumerate(fk):
                    r_ = lambda m_: 100 * f[2][m_].sum() / max(f[4][m_].sum(), 1e-9) if f[4][m_].sum() > 0 else np.nan
                    rb = lambda m_: 100 * f[3][m_].sum() / max(f[4][m_].sum(), 1e-9) if f[4][m_].sum() > 0 else np.nan
                    allm = np.ones(n, bool)
                    row = dict(app=APP, wset=pk[0], lts=pk[3], struct=f"{st}{size}", ns=ns, kind=kind, rule=f[1], days=int((f[4] > 0).sum()), slips=float(f[4].sum()), roi_rule=r_(allm), roi_nat70=rb(allm), d=float(dobs[i]), se=float(se[i]), t=float(t[i]), p=float(p[i]),
                               lo=float(np.quantile(D[:, i], .025)), hi=float(np.quantile(D[:, i], .975)), holm=float(hm[i]), wy=float(wy[i]), d_s1=r_(s1d) - rb(s1d), d_s2=r_(s2d) - rb(s2d), roi_s1=r_(s1d), roi_s2=r_(s2d), d_ho=r_(hod) - rb(hod), ho_days=int((f[4][hod] > 0).sum()), roi_ho=r_(hod))
                    rows.append(row); emit(f"RULE|{APP}", **{k: v for k, v in row.items() if k != "app"})
        gc.collect(); log(f"rules pool {pk} done")
    s3.tab_write(conn, f"x_atlas6_rules_{AS}", rows); store["RULES"] = rows

# =============================================================== main
def main():
    conn = None
    if not SYNTH:
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    versions, _ = r2.prep_versions(conn); df = versions["A"]
    log(f"universe version A: {len(df)} legs, {df.game_date.nunique()} days, {df.game_date.min()}..{df.game_date.max()}")
    g = r2.load_log2(conn); T, gm = r2.team_tables(g)
    u, F, team, A, agg, comp = r2.process(df, g, T, gm, None, do_rows=False, do_comp=True)
    ctx = s3.make_ctx(u, comp, F); s3.attach_games(ctx, gm)
    env = a4.load_env(conn); a4.attach_env(ctx, env)     # unchanged stage-4 env (needed by the stage-4 builder defaults)
    attach_total(ctx, conn)                              # stage-6: morning-snapshot total, as-of expanding tertile/median; overwrites ctx.env bits (HT=2, HH=16)
    log(f"ctx ready: days {u.ND}, test days {int((u.blk_day>=1).sum())}, app {APP}")
    store = {}
    if APP == "underdog":
        if "ht" in ST6: task_ht(ctx, conn, store)
        if "split" in ST6: task_split(ctx, conn, store)
        if "chosen" in ST6: task_chosen(ctx, conn, store)
    if "legrank" in ST6: task_legrank(ctx, conn, store)
    if "rules" in ST6: task_rules(ctx, conn, store)
    log("DONE")

if __name__ == "__main__":
    main()
