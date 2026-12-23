#!/usr/bin/env python3
"""RESEARCH stage-5 atlas: multiplicity-corrected re-test of designed same-game stacks, environment (total/spread) conditioning, frustration of the best stack sets vs the primary.
READ-ONLY on production; writes ONLY nba_research.x_atlas5_*_<app>. Imports the unchanged stage-1..4b engines (research_atlas*.py, research_atlas4_s4.py, research_atlas4_s4b.py).
Env: APP=underdog|prizepicks|sleeper|fliff   STAGE5=grid,mult,placebo,env,frust,freeze   NP=200 (placebo draws, min 200 enforced unless the time budget stops it, then it is flagged)
     PLK=8 (configs in the placebo family)  TBPL=150 (placebo time budget, minutes)  BB=2000 (bootstrap draws)  BLK=5 (day-block length)  SYNTH=1 (offline smoke test)
Tasks
  grid    : full stack grid (the same family searched in stages 4/4b: 3 pools x structures x ~37 specs x slips/day) -> per-config daily series
  mult    : paired day-block bootstrap of every designed config vs gs1 (no two legs in one game) and vs nat, JOINT over the whole grid -> raw p, Holm, BH-FDR, Westfall-Young step-down max-T;
            spec-level (average over the grid) tests; block-length sensitivity 1/5/10
  placebo : >=200 random same-game-pair draws for the top-PLK opposing-team configs: per-config p, family-wise max-z p, paired day-block CI vs the mean random set
  env     : (a) pair-level residual covariance of same-game pairs by pair type and by pre-game total/spread bucket and realised margin/total shock (mechanism),
            (b) slip-level standardised stack-vs-gs1/nat ROI within total x spread cells + clustered OLS with environment and side-mix controls (does the edge survive conditioning?)
  frust   : frustration of the best 3 stack sets (by Westfall-Young) vs the app primary proxy (and the literal UD2 pool-method builder for Underdog): losing days, runs, in-season drought, DD, windows, MC
  freeze  : frozen candidate definitions for the forward shadow test
"""
import os, sys, math, json, gc, time, itertools, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import research_atlas as ra
import research_atlas2 as r2
import research_atlas3_s3 as s3
import research_atlas4_s4 as a4
import research_atlas4_s4b as b4   # side effect: superset specs (o2xM_*, a4_*, a5_*, a3x2_*) patched into a4

APP = a4.APP; AS = a4.AS; SYNTH = a4.SYNTH; log = a4.log; SPECS = a4.SPECS
ST5 = os.environ.get("STAGE5", "grid,mult,placebo,env,frust,freeze").split(",")
NP5 = int(os.environ.get("NP", "200")); PLK = int(os.environ.get("PLK", "8")); TBPL = float(os.environ.get("TBPL", "150"))
BB = int(os.environ.get("BB", "2000")); BLK = int(os.environ.get("BLK", "5"))
NSS = a4.NSS; POOLS = a4.POOLS; STRUCTS = a4.STRUCTS; EVD = a4.EVD; EVN = a4.EVN
THRU_COMMON = dt.date(2026, 12, 16)
T0 = time.time()

def emit(tag, **kw):
    o = {}
    for k, v in kw.items():
        if isinstance(v, np.generic): v = v.item()
        if isinstance(v, float): v = None if not math.isfinite(v) else round(v, 5)
        o[k] = v
    log(tag + "|" + json.dumps(o, default=str))

def is_stack(sn): return isinstance(SPECS[sn], dict)
def is_opp(sn): return isinstance(SPECS[sn], dict) and (SPECS[sn]["team"] == "opp" or bool(os.environ.get("DEBUG_OPP")))
def spec_json(sn): return json.dumps(SPECS[sn], sort_keys=True) if isinstance(SPECS[sn], dict) else json.dumps(SPECS[sn])

# =============================================================== stats helpers
def norm_sf(t):
    return 0.5 * math.erfc(t / math.sqrt(2.0)) if np.isfinite(t) else np.nan

def block_counts(n, B, block, seed):
    rng = np.random.default_rng(seed); block = max(1, min(block, n)); nb = int(math.ceil(n / block))
    st = rng.integers(0, n - block + 1, (B, nb)); sel = (st[:, :, None] + np.arange(block)).reshape(B, -1)[:, :n]
    return np.bincount((sel + (np.arange(B)[:, None] * n)).ravel(), minlength=B * n).reshape(B, n).astype(np.float64)

def holm(p):
    p = np.asarray(p, float); o = np.argsort(p); m = len(p); out = np.empty(m); run = 0.0
    for r, i in enumerate(o):
        run = max(run, min(1.0, (m - r) * p[i])); out[i] = run
    return out

def bh(p):
    p = np.asarray(p, float); o = np.argsort(p)[::-1]; m = len(p); out = np.empty(m); run = 1.0
    for r, i in enumerate(o):
        k = m - r; run = min(run, p[i] * m / k); out[i] = run
    return out

def wy_stepdown(D, d_obs, se):
    """Westfall-Young step-down max-T on a (B x K) bootstrap matrix D of the differences."""
    B, K = D.shape; ok = np.isfinite(se) & (se > 1e-9); out = np.full(K, np.nan)
    if ok.sum() == 0: return out
    ix = np.nonzero(ok)[0]; t = d_obs[ix] / se[ix]; Ts = (D[:, ix] - d_obs[ix][None, :]) / se[ix][None, :]
    o = np.argsort(-t); Tso = Ts[:, o]; U = np.maximum.accumulate(Tso[:, ::-1], axis=1)[:, ::-1]
    ps = ((U >= t[o][None, :]).sum(0) + 1.0) / (B + 1.0); ps = np.maximum.accumulate(ps)
    res = np.empty(len(ix)); res[o] = ps; out[ix] = res
    return out

def boot_diff(PK, CK, PB, CB, cnt):
    """bootstrap of 100*(sumP/sumC)_k - 100*(sumPb/sumCb)_k for K configs at once; PK etc. are (n x K) masked day arrays; cnt (B x n)."""
    B = cnt.shape[0]; K = PK.shape[1]; D = np.empty((B, K)); R = np.empty((B, K))
    for a in range(0, K, 400):
        sl = slice(a, min(K, a + 400)); fp = cnt @ PK[:, sl]; fc = cnt @ CK[:, sl]; bp = cnt @ PB[:, sl]; bc = cnt @ CB[:, sl]
        rf = fp / np.maximum(fc, 1e-9) * 100; D[:, sl] = rf - bp / np.maximum(bc, 1e-9) * 100; R[:, sl] = rf
    return D, R

# =============================================================== grid
def build_grid(ctx):
    u = ctx.u; SER = {}; PRK = {}; t0 = time.time(); nb = 0
    for pk in POOLS[APP]:
        pl = s3.pool(ctx, *pk)
        for size, st in STRUCTS[APP]:
            for sn, spec in SPECS.items():
                if not a4.compat(spec, size, st): continue
                H, MA, MW, SG, TL, TE = a4.build4(ctx, pl, size, spec); nb += 1
                pr = a4.payvec4(size, st, H, MA, MW, SG)
                if pr is None: break
                if (~np.isnan(H)).sum() < 50: continue
                PRK[(pk, size, st, sn)] = (pr, H, SG); prev = None
                for ns in NSS:
                    p, c = a4.series(pr, H, ns)
                    if (c > 0).sum() < 40: continue
                    if prev is not None and np.array_equal(prev, c): continue
                    prev = c; SER[(pk, size, st, sn, ns)] = (p, c)
                if nb % 40 == 0: log(f"grid builds {nb}, configs {len(SER)}, {time.time()-t0:.0f}s")
        gc.collect(); log(f"grid pool {pk} done: builds {nb} configs {len(SER)} {time.time()-t0:.0f}s")
    return SER, PRK

def ctl(SER, pk, size, st, sn_ctl, ns):
    for k in sorted([x for x in NSS if x <= ns], reverse=True):
        if (pk, size, st, sn_ctl, k) in SER: return SER[(pk, size, st, sn_ctl, k)]
    return None

# =============================================================== task mult
def task_mult(ctx, conn, SER, store):
    u = ctx.u; TD = np.nonzero(u.blk_day >= 1)[0]; n = len(TD); cnts = {b: block_counts(n, BB, b, 11 + b) for b in (1, BLK, 10)}
    rows = []
    keys = [k for k in SER if k[3] not in ("nat", "gs1")]
    log(f"MULT: grid configs {len(SER)}, designed {len(keys)}, test days {n}")
    mats = {}
    for cname in ("gs1", "nat"):
        PK = []; CK = []; PB = []; CB = []; kk = []
        for k in keys:
            pk, size, st, sn, ns = k; cc = ctl(SER, pk, size, st, cname, ns)
            if cc is None: continue
            p, c = SER[k]; pb, cb = cc; m = (c[TD] > 0) & (cb[TD] > 0)
            if m.sum() < 40: continue
            PK.append(p[TD] * m); CK.append(c[TD] * m); PB.append(pb[TD] * m); CB.append(cb[TD] * m); kk.append(k)
        mats[cname] = (np.array(PK).T, np.array(CK).T, np.array(PB).T, np.array(CB).T, kk)
        log(f"MULT: control {cname}: {len(kk)} testable configs")
    res = {}
    for cname, (PK, CK, PB, CB, kk) in mats.items():
        D, R = boot_diff(PK, CK, PB, CB, cnts[BLK]); d_obs = (PK.sum(0) / np.maximum(CK.sum(0), 1e-9) - PB.sum(0) / np.maximum(CB.sum(0), 1e-9)) * 100
        se = D.std(0, ddof=1); t = d_obs / np.where(se > 1e-9, se, np.nan); p_n = np.array([norm_sf(x) for x in t])
        okm = np.isfinite(p_n); fam_all = np.nonzero(okm)[0]
        opp = np.array([is_opp(k[3]) for k in kk]); fam_opp = np.nonzero(okm & opp)[0]
        out = dict(kk=kk, d=d_obs, se=se, t=t, p=p_n, roi_lo=np.quantile(R, .025, axis=0), roi_hi=np.quantile(R, .975, axis=0), D=D)
        for nm, fam in (("all", fam_all), ("opp", fam_opp)):
            h = np.full(len(kk), np.nan); q = np.full(len(kk), np.nan); w = np.full(len(kk), np.nan)
            if len(fam):
                h[fam] = holm(p_n[fam]); q[fam] = bh(p_n[fam]); w[fam] = wy_stepdown(D[:, fam], d_obs[fam], se[fam])
            out["holm_" + nm] = h; out["bh_" + nm] = q; out["wy_" + nm] = w
            m = len(fam); sig = lambda v: int(np.nansum(v[fam] < 0.05)) if m else 0
            emit(f"MULTSUM|{APP}", control=cname, family=nm, m=m, raw_p05=int((p_n[fam] < 0.05).sum()) if m else 0, expected_by_chance=round(0.05 * m, 1), holm05=sig(h), bh05=sig(q), wy05=sig(w),
                 max_t=float(np.nanmax(t[fam])) if m else None, median_d=float(np.nanmedian(d_obs[fam])) if m else None, share_d_pos=float((d_obs[fam] > 0).mean()) if m else None)
        res[cname] = out
    store["MULT"] = res
    # per-config rows and top tables
    qual = {}
    for k in keys:
        pk, size, st, sn, ns = k; p, c = SER[k]; m = s3.metrics3(p, c, u)
        qual[k] = dict(m=m, q=bool(m["roi_s1"] > 0 and m["roi_s2"] > 0 and m["days_s2"] >= EVD and m["slips_day"] * m["days"] >= EVN))
    store["QUAL"] = qual
    for cname, o in res.items():
        for i, k in enumerate(o["kk"]):
            pk, size, st, sn, ns = k; m = qual[k]["m"]
            rows.append(dict(app=APP, control=cname, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, opp=int(is_opp(sn)), same_team=int(sn in a4.SAME_TEAM), qual=int(qual[k]["q"]),
                             slips_day=m["slips_day"], roi_all=m["roi_all"], roi_dev=m["roi_dev"], roi_s1=m["roi_s1"], roi_s2=m["roi_s2"], roi_ho=m["roi_ho"], ho_days=m["ho_days"], d=o["d"][i], se=o["se"][i], t=o["t"][i], p_norm=o["p"][i],
                             holm_all=o["holm_all"][i], bh_all=o["bh_all"][i], wy_all=o["wy_all"][i], holm_opp=o["holm_opp"][i], bh_opp=o["bh_opp"][i], wy_opp=o["wy_opp"][i], roi_lo=o["roi_lo"][i], roi_hi=o["roi_hi"][i]))
    s3.tab_write(conn, f"x_atlas5_mult_{AS}", rows)
    R = pd.DataFrame(rows); store["MULTDF"] = R
    for cname in ("gs1", "nat"):
        g = R[R.control == cname]
        for r in g[g.opp == 1].sort_values("t", ascending=False).head(25).itertuples():
            emit(f"MULTTOP|{APP}", control=cname, wset=r.wset, lts=r.lts, struct=r.struct, spec=r.spec, ns=r.ns, qual=r.qual, slips_day=r.slips_day, roi_all=r.roi_all, roi_s1=r.roi_s1, roi_s2=r.roi_s2, roi_ho=r.roi_ho, d=r.d, se=r.se, t=r.t,
                 p=r.p_norm, holm=r.holm_opp, bh=r.bh_opp, wy=r.wy_opp, wy_all=r.wy_all)
        gq = g[(g.qual == 1) & (g.opp == 1)]
        for r in gq.sort_values("t", ascending=False).head(12).itertuples():
            emit(f"MULTQUAL|{APP}", control=cname, wset=r.wset, lts=r.lts, struct=r.struct, spec=r.spec, ns=r.ns, slips_day=r.slips_day, roi_all=r.roi_all, d=r.d, t=r.t, p=r.p_norm, holm=r.holm_opp, bh=r.bh_opp, wy=r.wy_opp)
    # spec level: average over the grid
    srow = []
    for cname, o in res.items():
        kk = o["kk"]; sp = np.array([k[3] for k in kk])
        for bl in (1, BLK, 10):
            PK, CK, PB, CB, _ = mats[cname]
            if bl == BLK: D = o["D"]
            else: D, _R = boot_diff(PK, CK, PB, CB, cnts[bl])
            specs = sorted(set(sp)); pv = []; rr = []
            for s_ in specs:
                cols = np.nonzero(sp == s_)[0]
                if len(cols) < 3: continue
                dm = o["d"][cols].mean(); Db = D[:, cols].mean(1); se = Db.std(ddof=1); t = dm / se if se > 1e-9 else np.nan; p = norm_sf(t)
                rr.append(dict(app=APP, control=cname, block=bl, spec=s_, n_cfg=len(cols), mean_d=dm, se=se, t=t, p=p, ci_lo=float(np.quantile(Db, .025)), ci_hi=float(np.quantile(Db, .975)), opp=int(is_opp(s_)), same_team=int(s_ in a4.SAME_TEAM))); pv.append(p)
            if rr:
                h = holm(np.array(pv)); q = bh(np.array(pv))
                for i, r_ in enumerate(rr):
                    r_["holm"] = h[i]; r_["bh"] = q[i]; srow.append(r_)
                    if bl == BLK or r_["opp"]: emit(f"MULTSPEC|{APP}", **{k_: v_ for k_, v_ in r_.items() if k_ != "app"})
    s3.tab_write(conn, f"x_atlas5_multspec_{AS}", srow)

# =============================================================== task placebo
def pick_top(store, K, control="gs1"):
    R = store["MULTDF"]; g = R[(R.control == control) & (R.opp == 1) & (R.qual == 1)].copy()
    if not len(g): g = R[(R.control == control) & (R.opp == 1)].copy()
    g = g.sort_values("t", ascending=False); seen = set(); out = []
    for r in g.itertuples():
        key = (r.wset, r.marg, r.lts, r.struct, r.spec)
        if key in seen: continue
        seen.add(key); out.append(r)
        if len(out) >= K: break
    return out

def task_placebo(ctx, conn, SER, store):
    u = ctx.u; top = pick_top(store, PLK); cfgs = []
    for r in top:
        pk = (r.wset, r.marg, "mmw", r.lts); size = int(r.struct[1:]); st = r.struct[0]; cfgs.append(dict(pk=pk, size=size, st=st, sn=r.spec, ns=int(r.ns), pl=s3.pool(ctx, *pk), obs=SER[(pk, size, st, r.spec, int(r.ns))]))
    if not cfgs: log("PLACEBO: no configs"); return
    # timing pass
    def one_draw(sd):
        out = []
        for c in cfgs:
            H, MA, MW, SG, TL, TE = a4.build4(ctx, c["pl"], c["size"], SPECS[c["sn"]], seed=5000 + sd); pr = a4.payvec4(c["size"], c["st"], H, MA, MW, SG); out.append(a4.series(pr, H, c["ns"]))
        return out
    t0 = time.time(); draws = [one_draw(0)]; t1 = time.time() - t0
    while len(cfgs) > 3 and t1 * NP5 / 60.0 > TBPL: cfgs.pop(); draws[0].pop(); log(f"PLACEBO: dropping config to fit budget, now {len(cfgs)} ({t1:.1f}s per draw)")
    log(f"PLACEBO: {len(cfgs)} configs, {t1:.1f}s per draw, target {NP5} draws, est {t1*NP5/60:.0f} min")
    sd = 1
    while sd < NP5 and (time.time() - t0) / 60.0 < TBPL:
        draws.append(one_draw(sd)); sd += 1
        if sd % 20 == 0: log(f"PLACEBO draws {sd}/{NP5} {time.time()-t0:.0f}s")
    N = len(draws); flag = "ok" if N >= 200 else f"FEWER_THAN_200_DRAWS({N})"
    log(f"PLACEBO: {N} draws done, flag {flag}")
    rows = []; TD = u.blk_day >= 1
    obs_roi = []; plc_roi = []
    for ci, c in enumerate(cfgs):
        p, cc = c["obs"]; mo = s3.metrics3(p, cc, u); obs_roi.append((mo["roi_all"], mo["roi_dev"]))
        pr_ = [s3.metrics3(d[ci][0], d[ci][1], u) for d in draws]; plc_roi.append(np.array([[m["roi_all"], m["roi_dev"]] for m in pr_]))
    # family-wise max-z on roi_all
    Z = np.zeros((N, len(cfgs))); zo = np.zeros(len(cfgs))
    for ci in range(len(cfgs)):
        a = plc_roi[ci][:, 0]; mu = np.nanmean(a); sdv = np.nanstd(a, ddof=1) or 1.0; Z[:, ci] = (a - mu) / sdv; zo[ci] = (obs_roi[ci][0] - mu) / sdv
    mz = np.nanmax(Z, 1)
    for ci, c in enumerate(cfgs):
        a = plc_roi[ci][:, 0]; b = plc_roi[ci][:, 1]; pk = c["pk"]
        pm = np.mean([d[ci][0] for d in draws], 0); cm = np.mean([d[ci][1] for d in draws], 0)
        base = ctl(SER, pk, c["size"], c["st"], "gs1", c["ns"]); p, cc = c["obs"]
        mask = (cc > 0) & (cm > 0) & (u.blk_day >= 1); dm, lo, hi, pz = s3.paired_ci(p, cc, pm, cm, mask, B=BB, block=BLK)
        row = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{c['st']}{c['size']}", spec=c["sn"], ns=c["ns"], draws=N, flag=flag, obs_roi=obs_roi[ci][0], obs_roi_dev=obs_roi[ci][1],
                   plc_mean=float(np.nanmean(a)), plc_sd=float(np.nanstd(a, ddof=1)), plc_p95=float(np.nanquantile(a, .95)), plc_max=float(np.nanmax(a)), p_placebo=(1 + int((a >= obs_roi[ci][0]).sum())) / (N + 1),
                   p_placebo_dev=(1 + int((b >= obs_roi[ci][1]).sum())) / (N + 1), p_familywise=(1 + int((mz >= zo[ci]).sum())) / (N + 1), z_obs=float(zo[ci]),
                   gs1_roi=(s3.metrics3(*base, u)["roi_all"] if base is not None else np.nan), d_vs_meanplacebo=dm, ci_lo=lo, ci_hi=hi, p_block=pz)
        rows.append(row); emit(f"PLACEBO5|{APP}", **row)
    s3.tab_write(conn, f"x_atlas5_placebo_{AS}", rows); store["PLACEBO"] = rows

# =============================================================== environment
def asof_bucket(env, field, absval=False, minprior=150):
    rows = []
    for k, v in env.items():
        val = v[field]
        if np.isfinite(val): rows.append((v["date"], k, abs(val) if absval else val))
    rows.sort(key=lambda x: x[0]); prior = []; thr = {}; i = 0
    for d in sorted({r[0] for r in rows}):
        thr[d] = (np.quantile(prior, 1 / 3), np.quantile(prior, 2 / 3)) if len(prior) >= minprior else (np.nan, np.nan)
        while i < len(rows) and rows[i][0] == d: prior.append(rows[i][2]); i += 1
    out = {}
    for d, k, val in rows:
        lo, hi = thr[d]; out[k] = -1 if not np.isfinite(lo) else (0 if val < lo else (2 if val > hi else 1))
    return out

def env_arrays(ctx, env, T):
    u = ctx.u; n = u.n; tot = np.full(n, np.nan); spr = np.full(n, np.nan); tb = np.full(n, -1, np.int8); sb = np.full(n, -1, np.int8)
    rt = np.full(n, np.nan); rm = np.full(n, np.nan)
    if env is None:
        rng = np.random.default_rng(9); gi, uq = pd.factorize(ctx.game); v = rng.normal(225, 10, len(uq)); w = np.abs(rng.normal(6, 4, len(uq)))
        tot = v[gi]; spr = w[gi]; tb = np.digitize(tot, np.quantile(v, [1 / 3, 2 / 3])).astype(np.int8); sb = np.digitize(spr, np.quantile(w, [1 / 3, 2 / 3])).astype(np.int8)
        rt = tot + rng.normal(0, 12, n); rm = spr + rng.normal(0, 6, n)
    else:
        bt = asof_bucket(env, "tot"); bs = asof_bucket(env, "hsp", absval=True)
        for j, g in enumerate(ctx.game):
            v = env.get(g)
            if v is None: continue
            tot[j] = v["tot"]; spr[j] = abs(v["hsp"]) if np.isfinite(v["hsp"]) else np.nan; tb[j] = bt.get(g, -1); sb[j] = bs.get(g, -1)
        rl = {}
        for r in T.itertuples():
            if pd.isna(r.pts) or pd.isna(r.a_pts): continue
            kk = f"{r.game_date.toordinal()}{min(r.tm, r.opp)}{max(r.tm, r.opp)}"
            rl[kk] = (float(r.pts + r.a_pts), float(abs(r.pts - r.a_pts)))
        for j, g in enumerate(ctx.game):
            v = rl.get(g)
            if v: rt[j], rm[j] = v
    ctx.tot, ctx.spr, ctx.tb, ctx.sb, ctx.rtot, ctx.rmar = tot, spr, tb, sb, rt, rm
    ctx.shock = rt - tot
    log(f"ENV5: legs {n}; total known {100*np.isfinite(tot).mean():.1f}%, as-of total bucket known {100*(tb>=0).mean():.1f}%, spread bucket known {100*(sb>=0).mean():.1f}%, realised known {100*np.isfinite(rt).mean():.1f}%")

def cell_boot(day_stats, B, block, seed, fn):
    """day_stats (n x C x m): per-day sufficient statistics; fn(sums (B x C x m)) -> (B x C) statistic; returns point, lo, hi."""
    n = day_stats.shape[0]; cnt = block_counts(n, B, block, seed)
    sums = np.einsum("bn,ncm->bcm", cnt, day_stats); pt = fn(day_stats.sum(0, keepdims=True))[0]
    bs = fn(sums); return pt, np.nanquantile(bs, .025, axis=0), np.nanquantile(bs, .975, axis=0)

def cov_fn(S):  # S[...,:] = n, sum zi*zj, sum (zi+zj)/2
    n = np.maximum(S[..., 0], 1e-9); return S[..., 1] / n - (S[..., 2] / n) ** 2

def task_env(ctx, conn, SER, store, env, T):
    u = ctx.u; env_arrays(ctx, env, T)
    pk = POOLS[APP][-1] if APP == "underdog" else POOLS[APP][0]; pl = s3.pool(ctx, *pk); idx, bounds = pl
    pw = np.clip(u.hre, 0.02, 0.98); sdv = np.sqrt(pw * (1 - pw)); z = (u.won - pw) / sdv
    TDl = np.nonzero(u.blk_day >= 1)[0]; pos = np.full(u.ND, -1); pos[TDl] = np.arange(len(TDl)); nT = len(TDl)
    # ---------- (a) pair-level covariance
    rec = []
    for d in TDl:
        a, b = bounds[d], bounds[d + 1]; sel = idx[a:b][:70]; bg = {}
        for i in sel: bg.setdefault(ctx.game[i], []).append(i)
        for g_, L in bg.items():
            for i, j in itertools.combinations(L, 2):
                if u.pid[i] == u.pid[j]: continue
                si, sj = ctx.sidev[i], ctx.sidev[j]; ty = "UU" if si == sj == -1 else ("OO" if si == sj == 1 else "OU"); rel = "same" if u.team[i] == u.team[j] else "opp"
                rec.append((pos[d], ty + "_" + rel, z[i] * z[j], (z[i] + z[j]) / 2, int(ctx.tb[i]), int(ctx.sb[i]), ctx.rmar[i], ctx.shock[i], ctx.tot[i]))
    P = pd.DataFrame(rec, columns=["pos", "type", "zz", "zm", "tb", "sb", "rmar", "shock", "tot"])
    log(f"ENV5: pair rows {len(P)} from {P.pos.nunique() if len(P) else 0} days (pool {pk})")
    if len(P):
        P["rm_b"] = np.where(~np.isfinite(P.rmar), -1, np.where(P.rmar < 6, 0, np.where(P.rmar < 15, 1, 2)))
        qs = np.nanquantile(P.shock, [1 / 3, 2 / 3]) if np.isfinite(P.shock).any() else [0, 0]
        P["sh_b"] = np.where(~np.isfinite(P.shock), -1, np.digitize(P.shock.fillna(0), qs))
        dims = [("all", np.zeros(len(P), int)), ("pre_total", P.tb.values), ("pre_spread", P.sb.values), ("real_margin", P.rm_b.values), ("real_total_shock", P.sh_b.values)]
        rows = []
        for ty in ("UU_opp", "OO_opp", "OU_opp", "UU_same", "OO_same", "OU_same"):
            Q = P[P.type == ty]
            if len(Q) < 60: continue
            for dn, dv in dims:
                dvv = pd.Series(dv, index=P.index)[Q.index].values
                vals = sorted(set(dvv))
                st = np.zeros((nT, len(vals), 3))
                for ci, v_ in enumerate(vals):
                    m = dvv == v_; g_ = Q[m].groupby("pos")
                    ix = g_.size().index.values; st[ix, ci, 0] = g_.size().values; st[ix, ci, 1] = g_.zz.sum().values; st[ix, ci, 2] = g_.zm.sum().values
                pt, lo, hi = cell_boot(st, BB, BLK, 21, cov_fn)
                for ci, v_ in enumerate(vals):
                    r_ = dict(app=APP, pool=f"{pk[0]}_{pk[3]}", pair_type=ty, dim=dn, bucket=int(v_), n_pairs=int(st[:, ci, 0].sum()), days=int((st[:, ci, 0] > 0).sum()), rho=float(pt[ci]), lo=float(lo[ci]), hi=float(hi[ci]),
                              mean_zz=float(st[:, ci, 1].sum() / max(st[:, ci, 0].sum(), 1)), mean_zm=float(st[:, ci, 2].sum() / max(st[:, ci, 0].sum(), 1)))
                    rows.append(r_)
                    if ty in ("UU_opp", "OO_opp", "OU_opp", "UU_same"): emit(f"ENVPAIR|{APP}", **{k_: v_2 for k_, v_2 in r_.items() if k_ != "app"})
        s3.tab_write(conn, f"x_atlas5_envpair_{AS}", rows)
        # leg-level side x total x spread residuals (is it just 'Unders in low-total games hit'?)
        L = []
        for d in TDl:
            a, b = bounds[d], bounds[d + 1]
            for i in idx[a:b][:70]: L.append((pos[d], int(ctx.sidev[i]), int(ctx.tb[i]), z[i], u.won[i] * ctx.mm[i] - 1.0))
        Lf = pd.DataFrame(L, columns=["pos", "side", "tb", "z", "v"]); lrows = []
        for sd_, sdn in ((-1, "Under"), (1, "Over")):
            Q = Lf[Lf.side == sd_]
            for tb_ in (-1, 0, 1, 2):
                q = Q[Q.tb == tb_]
                if len(q) < 80: continue
                st = np.zeros((nT, 1, 3)); g_ = q.groupby("pos"); ix = g_.size().index.values; st[ix, 0, 0] = g_.size().values; st[ix, 0, 1] = g_.z.sum().values; st[ix, 0, 2] = g_.v.sum().values
                pt, lo, hi = cell_boot(st, BB, BLK, 22, lambda S: S[..., 1] / np.maximum(S[..., 0], 1e-9))
                pt2, lo2, hi2 = cell_boot(st, BB, BLK, 23, lambda S: S[..., 2] / np.maximum(S[..., 0], 1e-9))
                r_ = dict(app=APP, side=sdn, total_bucket=tb_, n=len(q), mean_z=float(pt[0]), z_lo=float(lo[0]), z_hi=float(hi[0]), mean_value=float(pt2[0]), v_lo=float(lo2[0]), v_hi=float(hi2[0]))
                lrows.append(r_); emit(f"ENVLEG|{APP}", **{k_: v_ for k_, v_ in r_.items() if k_ != "app"})
        s3.tab_write(conn, f"x_atlas5_envleg_{AS}", lrows)
    # ---------- (b) slip-level standardised comparison + clustered regression
    focus = focus_cfgs(store, SER)
    srows = []
    for fc in focus:
        pk, size, st, sn, ns = fc["key"]; pl2 = s3.pool(ctx, *pk); sets = {}
        for nm, spec in (("stack", SPECS[sn]), ("gs1", "gs1"), ("nat", None)):
            H, MA, MW, SG, TL, TE, RC = a4.build4(ctx, pl2, size, spec, rec=True); pr = a4.payvec4(size, st, H, MA, MW, SG); recs = []
            for d, sl in RC.items():
                if pos[d] < 0: continue
                for j, legs in enumerate(sl[:ns]):
                    if j >= 30 or np.isnan(H[d, j]): continue
                    tv = ctx.tot[legs]; sv = ctx.spr[legs]
                    recs.append((pos[d], pr[d, j], float(np.nanmean(tv)) if np.isfinite(tv).any() else np.nan, float(np.nanmean(sv)) if np.isfinite(sv).any() else np.nan,
                                 float(np.mean(ctx.sidev[legs] < 0)), float(SG[d, j]), float(np.mean(ctx.pgrp[legs] == 2))))
            sets[nm] = pd.DataFrame(recs, columns=["pos", "pay", "tot", "spr", "fu", "sg", "ptsshare"])
        allr = pd.concat(sets.values()); ok = allr.tot.notna() & allr.spr.notna()
        if ok.sum() < 200 or min(len(v) for v in sets.values()) < 100: log(f"ENV5 slip-level: too few slips for {fc['key']}"); continue
        q1 = np.nanquantile(allr.tot, [1 / 3, 2 / 3]); q2 = np.nanquantile(allr.spr, [1 / 3, 2 / 3])
        for v in sets.values():
            v["cell"] = np.where(v.tot.notna() & v.spr.notna(), np.digitize(v.tot.fillna(0), q1) * 3 + np.digitize(v.spr.fillna(0), q2), -1)
        stats = {}
        for nm, v in sets.items():
            S = np.zeros((nT, 9, 2))
            for c_ in range(9):
                q = v[v.cell == c_]
                if len(q): g_ = q.groupby("pos"); ix = g_.size().index.values; S[ix, c_, 0] = g_.pay.sum().values; S[ix, c_, 1] = g_.size().values
            stats[nm] = S
        tot_cnt = {nm: stats[nm][:, :, 1].sum(0) for nm in stats}; wts = tot_cnt["stack"] * (np.minimum.reduce([tot_cnt[nm] for nm in stats]) >= 15)
        if wts.sum() <= 0: continue
        def stdiff(S2, a_, b_, w=wts):
            sa = S2[a_]; sb_ = S2[b_]; ra_ = sa[..., 0] / np.maximum(sa[..., 1], 1e-9); rb_ = sb_[..., 0] / np.maximum(sb_[..., 1], 1e-9); ww = np.broadcast_to(w, ra_.shape)
            return (ww * (ra_ - rb_)).sum(-1) / np.maximum(ww.sum(-1), 1e-9) * 100
        cnt = block_counts(nT, BB, BLK, 31)
        for a_, b_ in (("stack", "gs1"), ("stack", "nat"), ("nat", "gs1")):
            comb = {nm: np.einsum("bn,ncm->bcm", cnt, stats[nm]) for nm in (a_, b_)}; pt = stdiff({a_: stats[a_].sum(0, keepdims=True), b_: stats[b_].sum(0, keepdims=True)}, a_, b_)[0]
            bs = stdiff(comb, a_, b_)
            raw = (stats[a_][:, :, 0].sum() / max(stats[a_][:, :, 1].sum(), 1e-9) - stats[b_][:, :, 0].sum() / max(stats[b_][:, :, 1].sum(), 1e-9)) * 100
            r_ = dict(app=APP, wset=pk[0], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, contrast=f"{a_}_vs_{b_}", raw_d=float(raw), std_d=float(pt), lo=float(np.quantile(bs, .025)), hi=float(np.quantile(bs, .975)), p_le0=float((bs <= 0).mean()),
                      n_stack=int(tot_cnt[a_].sum()), n_ctl=int(tot_cnt[b_].sum()), cells_used=int((wts > 0).sum()), share_explained=float(1 - pt / raw) if abs(raw) > 1e-9 else np.nan)
            srows.append(r_); emit(f"ENVSTD|{APP}", **{k_: v_ for k_, v_ in r_.items() if k_ != "app"})
        # cluster-robust OLS: stack vs gs1, with controls
        A = pd.concat([sets["stack"].assign(trt=1), sets["gs1"].assign(trt=0)]); A = A[A.tot.notna() & A.spr.notna()].copy()
        A["tz"] = (A.tot - A.tot.mean()) / (A.tot.std() or 1.0); A["sz"] = (A.spr - A.spr.mean()) / (A.spr.std() or 1.0)
        for lab, cols in (("none", ["trt"]), ("env", ["trt", "tz", "sz"]), ("env+side", ["trt", "tz", "sz", "fu"]), ("env+side+prop", ["trt", "tz", "sz", "fu", "ptsshare"])):
            X = np.column_stack([np.ones(len(A))] + [A[c].values for c in cols]); y = A.pay.values
            try:
                XtXi = np.linalg.inv(X.T @ X); beta = XtXi @ X.T @ y; e = y - X @ beta; meat = np.zeros((X.shape[1],) * 2)
                for pz_, ix in A.groupby("pos").indices.items(): s_ = X[ix].T @ e[ix]; meat += np.outer(s_, s_)
                V = XtXi @ meat @ XtXi; se_ = math.sqrt(V[1, 1]); b = beta[1] * 100
                r_ = dict(app=APP, wset=pk[0], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, controls=lab, coef_roi_pts=float(b), se=float(se_ * 100), t=float(beta[1] / se_) if se_ > 0 else np.nan, n=len(A), clusters=int(A.pos.nunique()))
                srows.append(r_); emit(f"ENVREG|{APP}", **{k_: v_ for k_, v_ in r_.items() if k_ != "app"})
            except Exception as ex: log(f"ENVREG failed {lab}: {ex}")
    s3.tab_write(conn, f"x_atlas5_envstd_{AS}", [{**r, "controls": r.get("controls", ""), "contrast": r.get("contrast", "")} for r in srows])

# =============================================================== focus configs, frustration, freeze
STAGE4_OWNER = {"underdog": [("W3", "RL", "P2", "o2_AN", 8), ("W1", "ALL", "F4", "o2x2_AN", 12), ("W3", "RL", "F4", "a3_UU", 12), ("W3", "RL", "F6", "o2_UU", 8)],
                "prizepicks": [("W1", "REG", "F5", "o2_AN", 8), ("W3", "REG", "F6", "o2x2_AN", 8)], "sleeper": [("W3", "REG", "F6", "o2x2_AN", 8), ("W3", "REG", "P3", "o2_AN", 5)], "fliff": [("W2", "REG", "F6", "o2_AN_lt", 12)]}

def focus_cfgs(store, SER):
    """best 3 designed opposing-team configs by Westfall-Young (qualified, distinct pool/size/struct/spec) + stage-4 owner rows present in the grid."""
    R = store["MULTDF"]; g = R[(R.control == "gs1") & (R.opp == 1) & (R.qual == 1) & (R.wy_opp.notna())].sort_values(["wy_opp", "t"], ascending=[True, False])
    out = []; seen = set()
    for r in g.itertuples():
        k = ((r.wset, r.marg, "mmw", r.lts), int(r.struct[1:]), r.struct[0], r.spec, int(r.ns)); kk = k[:4]
        if kk in seen or k not in SER: continue
        seen.add(kk); out.append(dict(key=k, tag="best3"))
        if len(out) >= 3: break
    if not out:  # fallback (no qualified config): best by t, flagged
        for r in pick_top(store, 3):
            k = ((r.wset, r.marg, "mmw", r.lts), int(r.struct[1:]), r.struct[0], r.spec, int(r.ns))
            if k in SER and k[:4] not in seen: seen.add(k[:4]); out.append(dict(key=k, tag="best3_unqualified"))
    for (w, lts, stz, sn, ns) in STAGE4_OWNER.get(APP, []):
        for k in SER:
            if k[0][0] == w and k[0][3] == lts and k[2] + str(k[1]) == stz and k[3] == sn and k[4] == ns and k[:4] not in seen: seen.add(k[:4]); out.append(dict(key=k, tag="stage4_owner"))
    return out

def prim_defs():
    if APP == "underdog": return [("UD2_proxy_RL", ("W3", -0.03, "mmw", "RL"), 2, "P", 3), ("UD2_proxy_ALL", ("W3", -0.03, "mmw", "ALL"), 2, "P", 3), ("UD4_proxy_RL", ("W3", -0.03, "mmw", "RL"), 4, "F", 5)]
    if APP == "prizepicks": return [("PP5_proxy", ("W3", -0.03, "mmw", "REG"), 5, "F", 5)]
    return [("SLFL5_proxy", POOLS[APP][0], 5, "F", 8)]

def frust(p, c, u, through=None, scale=1.0):
    act = (c > 0) & (u.blk_day >= 1)
    if through is not None: act &= (u.dord <= through.toordinal())
    ix = np.nonzero(act)[0]
    if len(ix) < 20: return None
    x = p[ix] * scale; cc = c[ix] * scale; bd = u.blk_day[ix]; ho = u.dord[ix] >= s3.HO0.toordinal()
    def seq(xx):
        cs = pk = dd = 0.0; run = best = 0; uw = ub = 0
        for v in xx:
            cs += v; pk = max(pk, cs); dd = max(dd, pk - cs)
            if v < 0: run += 1; best = max(best, run)
            else: run = 0
            uw = uw + 1 if cs < pk - 1e-9 else 0; ub = max(ub, uw)
        return best, ub, dd
    r_all = seq(x); r1 = seq(x[bd == 1]) if (bd == 1).any() else (np.nan,) * 3; r2_ = seq(x[bd >= 2]) if (bd >= 2).any() else (np.nan,) * 3
    w30 = np.convolve(x, np.ones(30), "valid") if len(x) >= 30 else np.array([np.nan]); w7 = np.convolve(x, np.ones(7), "valid") if len(x) >= 7 else np.array([np.nan])
    d = dict(days=len(ix), slips_day=float(cc.sum() / len(ix) / scale), roi=float(x.sum() / cc.sum() * 100), roi_s1=float(x[bd == 1].sum() / cc[bd == 1].sum() * 100) if (bd == 1).any() else np.nan,
             roi_s2=float(x[bd >= 2].sum() / cc[bd >= 2].sum() * 100) if (bd >= 2).any() else np.nan, roi_ho=float(x[ho].sum() / cc[ho].sum() * 100) if ho.any() else np.nan, ho_days=int(ho.sum()),
             lose_day_pct=float((x < 0).mean() * 100), run=r_all[0], drought=r_all[1], dd=r_all[2], run_s1=r1[0], drought_s1=r1[1], dd_s1=r1[2], run_s2=r2_[0], drought_s2=r2_[1], dd_s2=r2_[2],
             worst_day=float(x.min()), worst7=float(np.nanmin(w7)), worst30=float(np.nanmin(w30)), neg30_share=float((w30 < 0).mean() * 100) if np.isfinite(w30).all() else np.nan, units=float(x.sum()))
    # block-bootstrap MC, 60 active-day horizon
    rng = np.random.default_rng(3); S = 1500; H = 60; bl = 5; nb = H // bl; st = rng.integers(0, max(len(x) - bl, 1), (S, nb)); sim = x[np.minimum((st[:, :, None] + np.arange(bl)).reshape(S, -1), len(x) - 1)]
    cs = np.cumsum(sim, 1); ddm = (np.maximum.accumulate(np.maximum(cs, 0), 1) - cs).max(1); lr = np.zeros(S); cur = np.zeros(S)
    for j in range(sim.shape[1]): cur = np.where(sim[:, j] < 0, cur + 1, 0); lr = np.maximum(lr, cur)
    d.update(mc_p_neg60=float((cs[:, -1] < 0).mean() * 100), mc_dd_med=float(np.median(ddm)), mc_dd_p95=float(np.quantile(ddm, .95)), mc_run10_p=float((lr >= 10).mean() * 100), mc_run_p95=float(np.quantile(lr, .95)))
    return d

def pool_ud2_literal(conn):
    """literal port of nba/research_pool_slips.py for the Underdog UD2 builder rule: Standard(Power) 2, T=.54, RK=5, 3 slips/day, all line types, sort by hre."""
    import collections
    T, RK, N1, N2, CAP, SHARE, NS = 0.54, 5, 60, 15, 2, 1, 3
    D_ = dt.date.fromisoformat
    tmm = {}
    for p_, g_, t_ in conn.execute("select distinct on (replace(player_id,'nba_',''), game_date) replace(player_id,'nba_',''), game_date, team_id from nba_stats.player_game_log where game_date>=date '2025-07-01' order by 1,2"): tmm[(p_, g_)] = t_
    rows = conn.execute("""select game_date, side, prop, line_type, won, mult/1.7857, hit_rate_est, replace(player_id,'nba_','') from nba_research.legs_graded
        where app='underdog' and game_date>=date '2025-07-01' and hit_rate_est is not null and won is not null and mult is not null""").fetchall()
    by = collections.defaultdict(list)
    for d, s, p, lt, w, mm, h, pid in rows: by[(d, s, p, lt)].append((float(h), float(w), float(mm), pid))
    legs = []
    for (d, s, p, lt), L in by.items():
        L.sort(key=lambda x: -x[0])
        for i, (h, w, mm, pid) in enumerate(L[:RK]): legs.append(dict(d=d, b=(s, p, lt), rk=i + 1, hre=h, won=w, mm=mm, pid=pid, team=tmm.get((pid, d)), blk=2 if d >= D_("2026-07-01") else 1))
    agg = collections.defaultdict(lambda: [0, 0.0])
    for l in legs:
        for r in range(l["rk"], RK + 1): a = agg[(l["b"], r, l["blk"])]; a[0] += 1; a[1] += l["won"] * l["mm"]
    qb = {}
    for (b, r, k), a in list(agg.items()):
        if k != 1: continue
        a2 = agg.get((b, r, 2))
        if a2 and a[0] >= N1 and a2[0] >= N2 and a[1] / a[0] >= T and a2[1] / a2[0] >= T: qb[b] = max(qb.get(b, 0), r)
    day = collections.defaultdict(list)
    for l in legs:
        if l["b"] in qb and l["rk"] <= qb[l["b"]] and l["team"] is not None: day[l["d"]].append(l)
    out = {}
    for d in sorted(day):
        C = sorted(day[d], key=lambda x: -x["hre"]); slips = []; pc = {}; pnl = 0.0; cnt = 0
        for _ in range(NS):
            cur = []; ts = set(); ps = set()
            for c in C:
                if len(cur) == 2: break
                if c["team"] in ts or c["pid"] in ps or pc.get(c["pid"], 0) >= CAP: continue
                if any(len((ps | {c["pid"]}) & u_) > SHARE for u_ in slips): continue
                cur.append(c); ts.add(c["team"]); ps.add(c["pid"])
            if len(cur) < 2: break
            slips.append(ps); h = sum(c["won"] for c in cur); mmall = float(np.prod([c["mm"] for c in cur])); pnl += (3.5 * mmall if h == 2 else 0.0) - 1.0; cnt += 1
            for c in cur: pc[c["pid"]] = pc.get(c["pid"], 0) + 1
        if cnt: out[d] = (pnl, cnt)
    log(f"UD2 literal pool builder: {len(out)} days, qualified buckets {len(qb)}")
    return out

def task_frust(ctx, conn, SER, PRK, store):
    u = ctx.u; focus = focus_cfgs(store, SER); prim = {}
    for nm, pk, size, st, ns in prim_defs():
        k = (pk, size, st, "nat", ns)
        if k not in SER:
            pl = s3.pool(ctx, *pk); H, MA, MW, SG, TL, TE = a4.build4(ctx, pl, size, None); pr = a4.payvec4(size, st, H, MA, MW, SG)
            if pr is None: continue
            prim[nm] = a4.series(pr, H, ns)
        else: prim[nm] = SER[k]
    if APP == "underdog" and not SYNTH:
        try:
            lit = pool_ud2_literal(conn); p = np.zeros(u.ND); c = np.zeros(u.ND); dmap = {d: i for i, d in enumerate(u.dates)}
            for d, (pn, cn) in lit.items():
                if d in dmap: p[dmap[d]] = pn; c[dmap[d]] = cn
            prim["UD2_literal_pool_builder"] = (p, c)
        except Exception as ex: log(f"UD2 literal failed: {ex}")
    sets = dict(prim); labels = {}
    for i, f in enumerate(focus):
        k = f["key"]; nm = f"{f['tag']}_{k[0][0]}{k[0][3]}_{k[2]}{k[1]}_{k[3]}_x{k[4]}"; sets[nm] = SER[k]; labels[nm] = f
    rows = []; main_ref = next(iter(prim)) if prim else None
    for through, lab in ((None, "to_12-21"), (THRU_COMMON, "to_12-16_common")):
        for ref in prim:
            pref, cref = prim[ref]; fr = frust(pref, cref, u, through)
            if fr is None: continue
            spd_ref = fr["slips_day"]
            names = (list(prim) if ref == main_ref else [ref]) + list(labels)
            for nm in names:
                p, c = sets[nm]; f0 = frust(p, c, u, through)
                if f0 is None: continue
                for scl_lab, scl in (("raw", 1.0), ("matched", spd_ref / f0["slips_day"] if f0["slips_day"] > 0 else 1.0)):
                    f_ = frust(p, c, u, through, scl)
                    if f_ is None: continue
                    mk = (c > 0) & (cref > 0) & (u.blk_day >= 1)
                    if through is not None: mk &= u.dord <= through.toordinal()
                    cr = float(np.corrcoef(p[mk], pref[mk])[0, 1]) if mk.sum() > 20 else np.nan
                    dm, lo, hi, pz = s3.paired_ci(p, c, pref, cref, mk, B=BB, block=BLK)
                    row = dict(app=APP, window=lab, vs_primary=ref, set=nm, kind=labels.get(nm, {}).get("tag", "primary"), scale=scl_lab, d_vs_primary=dm, ci_lo=lo, ci_hi=hi, p_le0=pz, corr_daily=cr, **f_)
                    rows.append(row)
                    if scl_lab == "matched" or nm in prim: emit(f"FRUST|{APP}", **{k_: v_ for k_, v_ in row.items() if k_ != "app"})
            for nm in labels:  # 50/50 blend (exposure matched) of each best set with the reference primary
                p, c = sets[nm]; f0 = frust(p, c, u, through)
                if f0 is None: continue
                s_ = spd_ref / f0["slips_day"]; pb = 0.5 * p * s_ + 0.5 * pref; cb = 0.5 * c * s_ + 0.5 * cref; fb = frust(pb, cb, u, through)
                if fb: emit(f"BLEND|{APP}", window=lab, vs_primary=ref, set=nm, **fb)
    s3.tab_write(conn, f"x_atlas5_frust_{AS}", rows); store["FRUSTROWS"] = rows; store["FOCUS"] = focus

def task_freeze(ctx, conn, SER, store):
    rows = []
    for f in store.get("FOCUS", focus_cfgs(store, SER)):
        pk, size, st, sn, ns = f["key"]; m = store["QUAL"][f["key"]]["m"]; R = store["MULTDF"]
        g = R[(R.control == "gs1") & (R.wset == pk[0]) & (R.lts == pk[3]) & (R.struct == f"{st}{size}") & (R.spec == sn) & (R.ns == ns)]
        row = dict(app=APP, kind=f["tag"], wset=pk[0], marg=pk[1], rv=pk[2], lts=pk[3], struct=f"{st}{size}", spec=sn, spec_json=spec_json(sn), ns=ns, slips_day=m["slips_day"], roi_all=m["roi_all"], roi_s1=m["roi_s1"], roi_s2=m["roi_s2"],
                   roi_ho=m["roi_ho"], ho_days=m["ho_days"], lose_day_pct=m["lose_day_pct"], lose_run=m["lose_run"], max_dd=m["max_dd"], wy_opp=float(g.wy_opp.iloc[0]) if len(g) else np.nan, d_gs1=float(g.d.iloc[0]) if len(g) else np.nan,
                   frozen_on="2026-12-22", first_forward_day="2026-12-22", data_through="2026-12-21")
        rows.append(row); emit(f"FREEZE|{APP}", **{k_: v_ for k_, v_ in row.items() if k_ != "app"})
    s3.tab_write(conn, f"x_atlas5_freeze_{AS}", rows)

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
    env = a4.load_env(conn); a4.attach_env(ctx, env)
    log(f"ctx ready: days {u.ND}, test days {int((u.blk_day>=1).sum())}; specs {len(SPECS)}")
    store = {}; SER, PRK = build_grid(ctx); store["n_cfg"] = len(SER)
    task_mult(ctx, conn, SER, store)
    if "placebo" in ST5: task_placebo(ctx, conn, SER, store)
    if "env" in ST5: task_env(ctx, conn, SER, store, env, T)
    if "frust" in ST5: task_frust(ctx, conn, SER, PRK, store)
    if "freeze" in ST5: task_freeze(ctx, conn, SER, store)
    log("DONE")

if __name__ == "__main__":
    main()
