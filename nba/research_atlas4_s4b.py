#!/usr/bin/env python3
"""RESEARCH stage-4b (read-only on production; writes ONLY nba_research.x_atlas4b_*_<app> + re-writes the x_atlas4_*_<app> tables with the superset grid).
Extends research_atlas4_s4.py (imported unchanged) with
  * more stack specs: o2xM_* (max number of opposing-team same-game pairs per slip = size//2, i.e. what the natural builder does by itself), k=4 / k=5 one-game stacks, 3+3 stacks
  * 'decomp': descriptive decomposition of the natural and top stack slips by number of same-game pairs / pair side type / pair game environment (no selection involved)
  * 'wave2': designed two-wave builder (early slips from first-wave games, late slips from games tipping >= EW + game length later) so that the early slips settle before the late slips lock:
             the only way a realisable intra-day stop can exist. Stop test on that structure, paired CI vs the same single-wave set
  * 'slate': share of days / slips where staggering is physically possible (from start times)
Env: APP, NP (placebo draws, default 40), TOPK, GAMEMIN, EW (first-wave window in minutes, default 90), STAGE4B=stacks,decomp,wave2,f01,front
"""
import os, sys, math, json, gc, time, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd
import research_atlas as ra
import research_atlas2 as r2
import research_atlas3_s3 as s3
import research_atlas4_s4 as a4

APP = a4.APP; log = a4.log; emit = s3.emit; S = a4.S; SPECS = a4.SPECS
EW = float(os.environ.get("EW", "90")); GAMEMIN = a4.GAMEMIN
ST = os.environ.get("STAGE4B", "stacks,decomp,wave2,f01,front").split(",")

# ---- extra specs (nst = -1 means size//2 stacks)
for nm, sp in {"o2xM_AN": S(2, "AN", "opp", 0, -1), "o2xM_UU": S(2, "UU", "opp", 0, -1), "o2xM_OO": S(2, "OO", "opp", 0, -1), "o2xM_OU": S(2, "OU", "opp", 0, -1),
               "o2xM_UU_bl": S(2, "UU", "opp", a4.B_BL, -1), "o2xM_AN_cl": S(2, "AN", "opp", a4.B_CL, -1),
               "a4_AN": S(4, "AN", "any"), "a4_UU": S(4, "UU", "any"), "a4_OO": S(4, "OO", "any"), "a5_AN": S(5, "AN", "any"), "a3x2_AN": S(3, "AN", "any", 0, 2), "a3x2_UU": S(3, "UU", "any", 0, 2)}.items():
    SPECS[nm] = sp
_orig_bd4 = a4.build_day4
def _bd4(cands, size, spec, rng=None, **kw):
    if spec["nst"] == -1: spec = dict(spec); spec["nst"] = max(size // 2, 1)
    return _orig_bd4(cands, size, spec, rng, **kw)
a4.build_day4 = _bd4
_orig_compat = a4.compat
def _compat(spec, size, struct):
    if isinstance(spec, dict) and spec["nst"] == -1: return size >= 4 and _orig_compat(dict(spec, nst=size // 2), size, struct)
    return _orig_compat(spec, size, struct)
a4.compat = _compat

# ---------------------------------------------------------------- decomposition (descriptive)
def task_decomp(ctx, conn, store):
    u = ctx.u; rows = []; top = store["TOP"]
    cfgs = [((r.wset, r.marg, "mmw", r.lts), r.size, r.struct[0], r.spec, r.ns) for r in top.head(6).itertuples()]
    base = {(c[0], c[1], c[2], c[4]) for c in cfgs}
    cfgs += [(k[0], k[1], k[2], "nat", k[3]) for k in base]
    seen = set()
    for pk, size, st, sn, ns in cfgs:
        if (pk, size, st, sn, ns) in seen: continue
        seen.add((pk, size, st, sn, ns)); pl = s3.pool(ctx, *pk)
        H, MA, MW, SG, TL, TE, RC = a4.build4(ctx, pl, size, SPECS[sn], rec=True); pr = a4.payvec4(size, st, H, MA, MW, SG)
        recs = []
        for d, sl in RC.items():
            for j, legs in enumerate(sl[:ns]):
                if j >= 30 or np.isnan(H[d, j]): continue
                gcount = {}
                for i in legs: gcount.setdefault(ctx.game[i], []).append(i)
                pairs = [v for v in gcount.values() if len(v) >= 2]
                ptype = "none" if not pairs else ("UU" if all(all(ctx.sidev[i] < 0 for i in v) for v in pairs) else ("OO" if all(all(ctx.sidev[i] > 0 for i in v) for v in pairs) else "mixed"))
                nU = int(sum(ctx.sidev[i] < 0 for i in legs)); env = 0
                for v in pairs: env |= int(ctx.env[v[0]])
                recs.append((d, len(pairs), max([len(v) for v in pairs] or [1]), ptype, nU, env, pr[d, j], int(H[d, j]), u.blk_day[d], u.dord[d]))
        R = pd.DataFrame(recs, columns=["d", "npairs", "maxg", "ptype", "nU", "env", "pay", "hits", "blk", "dord"])
        if not len(R): continue
        R["envtag"] = np.where((R.env & a4.B_LT) > 0, "lowtot", np.where((R.env & a4.B_HT) > 0, "hightot", "midtot")); R["bl"] = np.where((R.env & a4.B_BL) > 0, "blowout", np.where((R.env & a4.B_CL) > 0, "close", "mid"))
        for dim in ("npairs", "maxg", "ptype", "nU", "envtag", "bl"):
            for val, g in R.groupby(dim):
                dev = g[g.dord < s3.HO0.toordinal()]; ho = g[g.dord >= s3.HO0.toordinal()]
                row = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, dim=dim, val=str(val), n=len(g), share=len(g) / len(R), roi=float(g.pay.mean() * 100), roi_dev=float(dev.pay.mean() * 100) if len(dev) else np.nan,
                           roi_s1=float(g[g.blk == 1].pay.mean() * 100) if (g.blk == 1).any() else np.nan, roi_s2=float(g[g.blk >= 2].pay.mean() * 100) if (g.blk >= 2).any() else np.nan, n_ho=len(ho), roi_ho=float(ho.pay.mean() * 100) if len(ho) else np.nan,
                           hit_mean=float(g.hits.mean()), hit_sd=float(g.hits.std()) if len(g) > 1 else np.nan, days=int(g.d.nunique()))
                rows.append(row)
                if sn == "nat" or dim in ("npairs", "ptype"): emit(f"DECOMP|{APP}", **row)
    s3.tab_write(conn, f"x_atlas4b_decomp_{a4.AS}", rows)

# ---------------------------------------------------------------- slate: when can staggering exist
def task_slate(ctx, conn):
    u = ctx.u; rows = []
    spreads = []; both = 0; ndays = 0
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        m = u.di == d
        if not m.any(): continue
        s_ = np.unique(ctx.gstart[m]); ndays += 1
        t0 = s_.min(); e = s_[s_ <= t0 + EW]; l = s_[s_ >= t0 + EW + GAMEMIN]
        spreads.append(s_.max() - t0); both += int(len(e) > 0 and len(l) > 0)
    row = dict(app=APP, days=ndays, median_tip_spread_min=float(np.median(spreads)), share_days_two_waves=both / max(ndays, 1), EW=EW, GAMEMIN=GAMEMIN)
    emit(f"SLATE|{APP}", **row); s3.tab_write(conn, f"x_atlas4b_slate_{a4.AS}", [row])

# ---------------------------------------------------------------- two-wave builder + realisable stop
def build_wave2(ctx, pl, size, spec, ns):
    u = ctx.u; idx, bounds = pl; team = u.team; W = u.won; nE = (ns + 1) // 2; nL = ns // 2
    shp = (u.ND, ns); H = np.full(shp, np.nan); MA = np.ones(shp); MW = np.ones(shp); SG = np.zeros(shp); TL = np.full(shp, np.nan); TE = np.full(shp, np.nan); two = np.zeros(u.ND, bool)
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        a, b = bounds[d], bounds[d + 1]
        if b - a < size: continue
        sel = idx[a:b][:70]
        cands = [(int(u.pid[i]), team[i], W[i], ctx.mm[i], ctx.game[i], int(ctx.sidev[i]), int(ctx.pgrp[i]), ctx.gstart[i], int(ctx.env[i]), int(i)) for i in sel]
        t0 = min(c[7] for c in cands); E = [c for c in cands if c[7] <= t0 + EW]; L = [c for c in cands if c[7] >= t0 + EW + GAMEMIN]
        j = 0
        for wave, nn in ((E, nE), (L, nL)):
            if len(wave) < size or nn == 0: continue
            if spec is None: sl = s3.build_day3(wave, size, NSMAX=nn)
            else: sl = a4.build_day4(wave, size, spec, None, NSMAX=nn)
            for s_ in sl:
                if j >= ns: break
                H[d, j] = sum(c[2] for c in s_); MA[d, j] = float(np.prod([c[3] for c in s_])); MW[d, j] = float(np.prod([c[3] for c in s_ if c[2] > 0]))
                SG[d, j] = 1.0 if len({c[4] for c in s_}) < len(s_) else 0.0; st = [c[7] for c in s_]; TL[d, j] = min(st); TE[d, j] = max(st) + GAMEMIN; j += 1
            if wave is L and len(sl) > 0 and j > len(sl): two[d] = True
    return H, MA, MW, SG, TL, TE, two

def task_wave2(ctx, conn, store):
    u = ctx.u; rows = []; top = store["TOP"]
    cfgs = [((r.wset, r.marg, "mmw", r.lts), r.size, r.struct[0], r.spec) for r in top.head(6).itertuples()]
    cfgs += [(c[0], c[1], c[2], "nat") for c in list(cfgs)]
    seen = set()
    for pk, size, st, sn in cfgs:
        if (pk, size, st, sn) in seen: continue
        seen.add((pk, size, st, sn)); pl = s3.pool(ctx, *pk)
        for ns in (4, 8):
            # single-wave comparison set with the SAME total slips per day
            Hb, MAb, MWb, SGb, TLb, TEb = a4.build4(ctx, pl, size, SPECS[sn]); prb = a4.payvec4(size, st, Hb, MAb, MWb, SGb); pb, cb = a4.series(prb, Hb, ns); mb = s3.metrics3(pb, cb, u)
            H, MA, MW, SG, TL, TE, two = build_wave2(ctx, pl, size, SPECS[sn], ns); pr = a4.payvec4(size, st, H, MA, MW, SG)
            if pr is None: continue
            pres = ~np.isnan(H); p0 = np.where(pres, pr, 0.0).sum(1); c0 = pres.sum(1).astype(float)
            if (c0 > 0).sum() < 40: continue
            days_b = (c0 > 0) & (u.blk_day >= 1); m0 = s3.metrics3(p0, c0, u); dm, lo, hi, pz = s3.paired_ci(p0, c0, pb, cb, days_b & (cb > 0))
            for L in (0, 3, 5, 8):
                if L == 0: p, c, sk, stg = p0, c0, 0.0, np.nan
                else: p, c, sk, stg = a4.stop_sim(pr, H, TL, TE, ns, L, u)
                m = s3.metrics3(p, c, u, cal=(c > 0) & (u.blk_day >= 1)); dmm, lo2, hi2, _ = s3.paired_ci(p, c, p0, c0, days_b) if L else (np.nan, np.nan, np.nan, np.nan)
                row = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, rule="wave2_nostop" if L == 0 else f"wave2_stop_L{L}", two_wave_days_share=float(two[u.blk_day >= 1].mean()), skip_share=sk, stagger_share=stg,
                           slips_day=m["slips_day"], days=m["days"], roi_all=m["roi_all"], roi_dev=m["roi_dev"], roi_s1=m["roi_s1"], roi_s2=m["roi_s2"], roi_ho=m["roi_ho"], ho_days=m["ho_days"], lose_day_pct=m["lose_day_pct"], lose_run=m["lose_run"], drought=m["drought"], max_dd=m["max_dd"],
                           single_roi=mb["roi_all"], single_lose=mb["lose_day_pct"], single_run=mb["lose_run"], single_dd=mb["max_dd"], single_slips_day=mb["slips_day"], d_vs_single=(m["roi_all"] - mb["roi_all"]) if L == 0 else np.nan, ci_lo=lo if L == 0 else lo2, ci_hi=hi if L == 0 else hi2,
                           d_vs_nostop=(m["roi_all"] - m0["roi_all"]) if L else np.nan)
                rows.append(row); emit(f"WAVE2|{APP}", **row)
    s3.tab_write(conn, f"x_atlas4b_wave2_{a4.AS}", rows)

def main():
    conn = None
    if not a4.SYNTH:
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    versions, _ = r2.prep_versions(conn); df = versions["A"]
    log(f"universe version A: {len(df)} legs, {df.game_date.nunique()} days, {df.game_date.min()}..{df.game_date.max()}")
    g = r2.load_log2(conn); T, gm = r2.team_tables(g)
    u, F, team, A, agg, comp = r2.process(df, g, T, gm, None, do_rows=False, do_comp=True)
    ctx = s3.make_ctx(u, comp, F); s3.attach_games(ctx, gm)
    env = a4.load_env(conn); a4.attach_env(ctx, env)
    log(f"ctx ready: days {u.ND}, test days {int((u.blk_day>=1).sum())}")
    store = {}
    task_slate(ctx, conn)
    a4.NP = int(os.environ.get("NP", "40"))
    if "stacks" in ST: a4.task_stacks(ctx, conn, store)
    if "decomp" in ST and "TOP" in store: task_decomp(ctx, conn, store)
    if "wave2" in ST and "TOP" in store: task_wave2(ctx, conn, store)
    if "f01" in ST and "TOP" in store: a4.task_f01(ctx, conn, store)
    if "front" in ST and "R" in store: a4.task_front(ctx, conn, store)
    log("DONE")

if __name__ == "__main__":
    main()
