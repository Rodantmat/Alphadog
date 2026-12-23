#!/usr/bin/env python3
"""RESEARCH stage-4 band atlas: DESIGNED same-game stacks (read-only on production; writes ONLY nba_research.x_atlas4_*_<app>).
Imports the unchanged stage-1/2/3 engines (research_atlas.py, research_atlas2.py, research_atlas3_s3.py: union with legs_graded_live, hold-out 2026-12-10..12-21, new5 = 12-17..12-21).
Tasks (env STAGE4=stacks,stops,f01,front ; APP=underdog|prizepicks|sleeper|fliff ; NP=placebo draws ; TOPK ; GAMEMIN=minutes a game lasts ; SYNTH=1 offline test):
  stacks : grid of designed stack slips (pool x size x structure x stack spec x slips/day), paired block-bootstrap CI vs natural builder and vs no-same-game control,
           random-stack placebo (same spec, random game / random legs), label-shuffle null, nested as-of choice among stack types
  stops  : game start times (game_lines_snapshots.commence_time) -> per-slip lock / settle times -> realisable intra-day stop with staggering, + tip-window (wave) builder
  f01    : effective-independent-bets exposure cap on the top stack sets (as-of same-game residual correlation by pair type)
  front  : Pareto front (ROI vs losing days / run / drought / DD) across everything and the owner-table rows
Stack spec = (k legs of ONE game, side mode OO/UU/OU/AN, team relation opp/same/any, game environment bit, number of stacks, prop rule); fillers come from other games, distinct teams.
Owner rules enforced: UD Power only 2 picks; Flex only with regular/lower/higher legs (Prediction/hidden legs removed as in stage 2 version A); no single-leg slips; <=1 shared player between slips; player cap 2/day;
  >=2 different teams per slip (the app rule found on Underdog's help pages); PP same-game payout cuts (3-Flex partial 1.0->0.75, 4-Flex 6/1.5->5/1.25, Power2 3.0->2.9, Power3 6->5.75) applied to every PP/SL/FL same-game slip (conservative).
"""
import os, sys, math, json, gc, time, itertools
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, datetime as dt
import research_atlas as ra
import research_atlas2 as r2
import research_atlas3_s3 as s3

APP = ra.APP; D = ra.D; log = ra.log; SYNTH = ra.SYNTH; emit = s3.emit
ST4 = os.environ.get("STAGE4", "stacks,stops,f01,front").split(",")
NP = int(os.environ.get("NP", "12")); TOPK = int(os.environ.get("TOPK", "12")); GAMEMIN = float(os.environ.get("GAMEMIN", "150"))
AS = {"underdog": "ud", "prizepicks": "pp", "sleeper": "sl", "fliff": "fl", "betr": "bt"}.get(APP, APP)
NSS = (3, 5, 8, 12, 20); EVD = int(os.environ.get("EVD", "30")); EVN = int(os.environ.get("EVN", "1000"))
HO0 = s3.HO0; NEW0 = s3.NEW0

POOLS = {"underdog": [("W3", -0.03, "mmw", "ALL"), ("W1", 0.03, "mmw", "ALL"), ("W3", -0.03, "mmw", "RL")],
         "prizepicks": [("W3", -0.03, "mmw", "REG"), ("W1", 0.0, "mmw", "REG")],
         "sleeper": [("W2", -0.03, "mmw", "REG"), ("W3", -0.03, "mmw", "REG")],
         "fliff": [("W3", -0.03, "mmw", "REG"), ("W2", -0.03, "mmw", "REG")]}
STRUCTS = {"underdog": [(2, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F")],
           "prizepicks": [(2, "P"), (3, "P"), (3, "F"), (4, "F"), (5, "F"), (6, "F"), (5, "P")]}
STRUCTS["sleeper"] = STRUCTS["fliff"] = STRUCTS["prizepicks"]

# ---------------------------------------------------------------- stack specs
B_LT, B_HT, B_BL, B_CL = 1, 2, 4, 8
def S(k, side, team, env=0, nst=1, pa=False, tw=None): return dict(k=k, side=side, team=team, env=env, nst=nst, pa=pa, tw=tw)
SPECS = {"nat": None, "gs1": "gs1",
         "o2_OO": S(2, "OO", "opp"), "o2_UU": S(2, "UU", "opp"), "o2_OU": S(2, "OU", "opp"), "o2_AN": S(2, "AN", "opp"),
         "o2_UU_lt": S(2, "UU", "opp", B_LT), "o2_UU_bl": S(2, "UU", "opp", B_BL), "o2_OO_ht": S(2, "OO", "opp", B_HT), "o2_OO_cl": S(2, "OO", "opp", B_CL),
         "o2_AN_lt": S(2, "AN", "opp", B_LT), "o2_AN_ht": S(2, "AN", "opp", B_HT),
         "s2_OO": S(2, "OO", "same"), "s2_UU": S(2, "UU", "same"), "s2_AN": S(2, "AN", "same"), "s2_PA": S(2, "OO", "same", 0, 1, True),
         "s2_UU_lt": S(2, "UU", "same", B_LT), "s2_OO_ht": S(2, "OO", "same", B_HT),
         "a3_OO": S(3, "OO", "any"), "a3_UU": S(3, "UU", "any"), "a3_AN": S(3, "AN", "any"), "a3_UU_lt": S(3, "UU", "any", B_LT),
         "o2x2_AN": S(2, "AN", "opp", 0, 2), "o2x2_UU": S(2, "UU", "opp", 0, 2), "o2x2_OO": S(2, "OO", "opp", 0, 2)}
SAME_TEAM = {"s2_OO", "s2_UU", "s2_AN", "s2_PA", "s2_UU_lt", "s2_OO_ht"}
def compat(spec, size, struct):
    if spec is None or spec == "gs1": return True
    if spec["k"] * spec["nst"] > size: return False
    if size == 2 and spec["team"] != "opp": return False
    if spec["team"] == "same" and size == spec["k"] * spec["nst"]: return False
    return True

# ---------------------------------------------------------------- game environment + start times
def load_env(conn):
    if SYNTH: return None
    ab = {r[1]: r[0] for r in conn.execute("select abbreviation, full_name from nba_ref.teams")}; ab["Los Angeles Clippers"] = "LAC"
    fr = []
    for lab in ("morning", "window", "close"):
        rows = conn.execute("""select game_date, home_team, away_team, min(commence_time), avg(point) filter (where market='totals' and outcome='Over'),
            avg(point) filter (where market='spreads' and outcome=home_team) from nba_market.game_lines_snapshots where snapshot_label=%s group by 1,2,3""", (lab,)).fetchall()
        x = pd.DataFrame(rows, columns=["game_date", "home", "away", "ct", "tot", "hsp"]); x["lab"] = lab; fr.append(x)
        log(f"ENV|label {lab}: {len(x)} games, with total {int(x.tot.notna().sum())}, with spread {int(x.hsp.notna().sum())}")
    E = pd.concat(fr, ignore_index=True)
    E["game_date"] = pd.to_datetime(E.game_date).dt.date
    E["h"] = E.home.map(ab); E["a"] = E.away.map(ab); E = E.dropna(subset=["h", "a"])
    E["key"] = [f"{d.toordinal()}{min(h, a)}{max(h, a)}" for d, h, a in zip(E.game_date, E.h, E.a)]
    E["ts"] = (pd.to_datetime(E.ct, utc=True, errors="coerce") - pd.Timestamp("2020-01-01", tz="UTC")).dt.total_seconds() / 60.0
    out = {}
    for lab in ("morning", "window", "close"):  # morning first: as-of environment preferred, later labels only fill gaps
        for r in E[E.lab == lab].itertuples():
            o = out.setdefault(r.key, dict(ts=np.nan, tot=np.nan, hsp=np.nan, home=r.h, date=r.game_date))
            if not np.isfinite(o["ts"]) and np.isfinite(r.ts): o["ts"] = r.ts
            if not np.isfinite(o["tot"]) and pd.notna(r.tot): o["tot"] = float(r.tot)
            if not np.isfinite(o["hsp"]) and pd.notna(r.hsp): o["hsp"] = float(r.hsp)
    log(f"ENV|games {len(out)} with start {sum(np.isfinite(v['ts']) for v in out.values())} total {sum(np.isfinite(v['tot']) for v in out.values())} spread {sum(np.isfinite(v['hsp']) for v in out.values())}")
    return out

def attach_env(ctx, env):
    u = ctx.u; n = u.n
    ctx.sidev = np.where(u.df.side.values == "Over", 1, -1).astype(np.int8)
    pr = u.df.prop.values
    ctx.pgrp = np.where(pr == "assists", 1, np.where(np.isin(pr, ["points", "threes_made"]), 2, 0)).astype(np.int8)
    if env is None:
        rng = np.random.default_rng(3)
        gi = pd.factorize(ctx.game)[0]; r1 = rng.random(gi.max() + 1)
        ctx.gstart = 1.0e6 + (u.di * 1440.0) + 1100 + r1[gi] * 240; ctx.env = np.where(r1[gi] < .3, B_LT, np.where(r1[gi] > .7, B_HT, 0)).astype(np.int16); ctx.tfav = np.zeros(n); return
    games = pd.unique(ctx.game); G = {}
    # expanding tertiles of the game total (strictly earlier dates)
    rows = sorted(((v["date"], k) for k, v in env.items() if np.isfinite(v["tot"])), key=lambda x: x[0])
    prior = []; thr = {}; i = 0
    dates = sorted({d for d, _ in rows})
    for d in dates:
        thr[d] = (np.quantile(prior, 1 / 3), np.quantile(prior, 2 / 3)) if len(prior) >= 150 else (np.nan, np.nan)
        while i < len(rows) and rows[i][0] == d: prior.append(env[rows[i][1]]["tot"]); i += 1
    bits = {}; 
    for k, v in env.items():
        b = 0; d = v["date"]
        if np.isfinite(v["tot"]) and d in thr and np.isfinite(thr[d][0]):
            b |= B_LT if v["tot"] < thr[d][0] else (B_HT if v["tot"] > thr[d][1] else 0)
        if np.isfinite(v["hsp"]):
            b |= B_BL if abs(v["hsp"]) >= 9 else (B_CL if abs(v["hsp"]) <= 4 else 0)
        bits[k] = b
    gs = np.array([env.get(g, {}).get("ts", np.nan) for g in ctx.game], float)
    ctx.env = np.array([bits.get(g, 0) for g in ctx.game], np.int16)
    # day median fill for missing starts
    di = u.di; fill = np.full(u.ND, np.nan)
    for d in range(u.ND):
        m = (di == d) & np.isfinite(gs)
        if m.any(): fill[d] = np.median(gs[m])
    miss = ~np.isfinite(gs); gs = np.where(miss, fill[di], gs); ctx.gstart = gs
    tf = np.zeros(n)
    for j, g in enumerate(ctx.game):
        v = env.get(g)
        if v and np.isfinite(v["hsp"]): tf[j] = v["hsp"] if u.team[j] == v["home"] else -v["hsp"]
    ctx.tfav = tf
    log(f"ENV|legs {n}: start known {100*(1-miss.mean()):.1f}%, env bits nonzero {100*(ctx.env>0).mean():.1f}%, lowtot {100*((ctx.env&B_LT)>0).mean():.1f}% hightot {100*((ctx.env&B_HT)>0).mean():.1f}% blowout {100*((ctx.env&B_BL)>0).mean():.1f}% close {100*((ctx.env&B_CL)>0).mean():.1f}%")

# ---------------------------------------------------------------- slip builder with designed stacks
def combo_ok(combo, spec):
    ps = {c[0] for c in combo}
    if len(ps) < len(combo): return False
    sides = [c[5] for c in combo]; sm = spec["side"]
    if sm == "OO" and any(s != 1 for s in sides): return False
    if sm == "UU" and any(s != -1 for s in sides): return False
    if sm == "OU" and (len(set(sides)) < 2): return False
    tms = [c[1] for c in combo]; tr = spec["team"]
    if tr == "opp" and len(set(tms)) < len(tms): return False
    if tr == "same" and len(set(tms)) > 1: return False
    if spec["pa"]:
        g = sorted(c[6] for c in combo)
        if g != [1, 2]: return False
    return True

def build_day4(cands, size, spec, rng=None, NSMAX=20, CAP=2, SHARE=1, rec=None):
    k = spec["k"]; nst = spec["nst"]; tw = spec["tw"]; M = 7 if k == 2 else 6
    pid_slips = {}; pc = {}; slips = []
    for s in range(NSMAX):
        cur = []; ps = set(); ts = set(); gin = set(); shared = {}
        def ok(c, sh):
            if c[0] in ps or pc.get(c[0], 0) >= CAP: return False
            for sj in pid_slips.get(c[0], ()):
                if sh.get(sj, 0) + 1 > SHARE: return False
            return True
        def add(c):
            cur.append(c); ps.add(c[0]); ts.add(c[1]); gin.add(c[4])
            for sj in pid_slips.get(c[0], ()): shared[sj] = shared.get(sj, 0) + 1
        good = True
        for _ in range(nst):
            byg = {}
            for ix, c in enumerate(cands):
                if c[4] in gin or not ok(c, shared): continue
                if spec["env"] and not (c[8] & spec["env"]): continue
                byg.setdefault(c[4], []).append((ix, c))
            best = None; opts = []
            for g, L in byg.items():
                if len(L) < k: continue
                L = L[:M]; gb = None
                for comb in itertools.combinations(L, k):
                    cc = [x[1] for x in comb]
                    if not combo_ok(cc, spec): continue
                    # joint share check
                    sh = dict(shared); bad = False
                    for c in cc:
                        for sj in pid_slips.get(c[0], ()):
                            if sh.get(sj, 0) + 1 > SHARE: bad = True; break
                            sh[sj] = sh.get(sj, 0) + 1
                        if bad: break
                    if bad: continue
                    sc = sum(x[0] for x in comb)
                    if rng is not None: opts.append(cc)
                    elif gb is None or sc < gb[0]: gb = (sc, cc)
                if rng is None and gb is not None and (best is None or gb[0] < best[0]): best = gb
            if rng is not None:
                if not opts: good = False; break
                cc = opts[int(rng.integers(len(opts)))]
            else:
                if best is None: good = False; break
                cc = best[1]
            for c in cc: add(c)
        if not good: break
        tmin = min([c[7] for c in cur] or [1e18]); tmax = max([c[7] for c in cur] or [-1e18])
        for c in cands:
            if len(cur) == size: break
            if c[1] in ts or c[4] in gin or not ok(c, shared): continue
            if tw is not None:
                lo = min(tmin, c[7]); hi = max(tmax, c[7])
                if hi - lo > tw: continue
                tmin, tmax = lo, hi
            add(c)
        if len(cur) < size or len(ts) < 2: break
        sid = len(slips); slips.append(cur)
        for c in cur: pid_slips.setdefault(c[0], []).append(sid); pc[c[0]] = pc.get(c[0], 0) + 1
    return slips

def build4(ctx, pl, size, spec, seed=None, won=None, rec=False):
    """-> H hits, MA, MW, SG (>=2 legs of one game), TL (first leg start, minutes), TE (last leg start + game length), plus optional leg records."""
    u = ctx.u; idx, bounds = pl; team = u.team; W = u.won if won is None else won
    shp = (u.ND, 30)
    H = np.full(shp, np.nan); MA = np.ones(shp); MW = np.ones(shp); SG = np.zeros(shp); TL = np.full(shp, np.nan); TE = np.full(shp, np.nan)
    RC = {} if rec else None
    rng = np.random.default_rng(seed) if seed is not None else None
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        a, b = bounds[d], bounds[d + 1]
        if b - a < size: continue
        sel = idx[a:b][:70]
        cands = [(int(u.pid[i]), team[i], W[i], ctx.mm[i], ctx.game[i], int(ctx.sidev[i]), int(ctx.pgrp[i]), ctx.gstart[i], int(ctx.env[i]), int(i)) for i in sel]
        if spec is None: slips = s3.build_day3(cands, size, NSMAX=20)
        elif spec == "gs1": slips = s3.build_day3(cands, size, gs=1, NSMAX=20)
        else: slips = build_day4(cands, size, spec, rng)
        if rec: RC[d] = [[c[9] for c in s_] for s_ in slips]
        for j, s_ in enumerate(slips):
            H[d, j] = sum(c[2] for c in s_); MA[d, j] = float(np.prod([c[3] for c in s_])); MW[d, j] = float(np.prod([c[3] for c in s_ if c[2] > 0]))
            SG[d, j] = 1.0 if len({c[4] for c in s_}) < len(s_) else 0.0
            st = [c[7] for c in s_]; TL[d, j] = min(st); TE[d, j] = max(st) + GAMEMIN
    return (H, MA, MW, SG, TL, TE, RC) if rec else (H, MA, MW, SG, TL, TE)

PPFA = {3: {3: 3.0, 2: 0.75}, 4: {4: 5.0, 3: 1.25}, 5: {5: 10.0, 4: 2.0, 3: 0.4}, 6: {6: 25.0, 5: 2.0, 4: 0.4}}
PPPA = {2: 2.9, 3: 5.75, 4: 10.0, 5: 20.0, 6: 37.5}
def payvec4(size, struct, H, MA, MW, SG):
    Hh = np.nan_to_num(H); pr = ra.pay_vec(APP, size, struct, Hh, MA, MW)
    if pr is None: return None
    if APP != "underdog" and SG.any():  # PP-regular proxy cuts on same-game slips (also used for SL/FL, unconfirmed there)
        oF, oP = ra.PPF, ra.PPP
        try:
            ra.PPF = PPFA; ra.PPP = dict(ra.PPP); ra.PPP.update(PPPA); pa = ra.pay_vec(APP, size, struct, Hh, MA, MW)
        finally: ra.PPF, ra.PPP = oF, oP
        pr = np.where(SG > 0, pa, pr)
    return pr

def series(pr, H, ns):
    pres = ~np.isnan(H); p = np.where(pres, pr, 0.0)
    return np.cumsum(p, 1)[:, ns - 1], np.cumsum(pres, 1).astype(float)[:, ns - 1]

# ---------------------------------------------------------------- task stacks
def task_stacks(ctx, conn, store):
    u = ctx.u; rows = []; SER = {}; PRK = {}
    for pk in POOLS.get(APP, []):
        pl = s3.pool(ctx, *pk)
        for size, st in STRUCTS[APP]:
            base = {}
            for sn, spec in SPECS.items():
                if not compat(spec, size, st): continue
                t0 = time.time(); Bd = build4(ctx, pl, size, spec); H, MA, MW, SG, TL, TE = Bd
                pr = payvec4(size, st, H, MA, MW, SG)
                if pr is None: break
                pres = ~np.isnan(H)
                if pres.sum() < 50: continue
                PRK[(pk, size, st, sn)] = (pr, H, TL, TE, SG)
                for ns in NSS:
                    p, c = series(pr, H, ns)
                    if (c > 0).sum() < 40: continue
                    SER[(pk, size, st, sn, ns)] = (p, c)
                if len(PRK) % 25 == 0: log(f"stacks built {len(PRK)} ({time.time()-t0:.1f}s last)")
            for sn in SPECS:
                for ns in NSS:
                    k = (pk, size, st, sn, ns)
                    if k not in SER: continue
                    p, c = SER[k]; m = s3.metrics3(p, c, u)
                    if m["days"] < 40: continue
                    prevk = [x for x in NSS if x < ns and (pk, size, st, sn, x) in SER]
                    if prevk and np.array_equal(SER[(pk, size, st, sn, prevk[-1])][1], c): continue  # no more slips available than at the smaller ns
                    kb = (pk, size, st, "nat", ns); kg = (pk, size, st, "gs1", ns)
                    r = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], size=size, struct=f"{st}{size}", spec=sn, ns=ns, same_team=int(sn in SAME_TEAM), **{q: m[q] for q in (
                        "slips_day", "days", "roi_all", "roi_dev", "roi_s1", "roi_s2", "roi_post", "roi_ho", "ho_days", "roi_new5", "new5_days", "days_s1", "days_s2", "lose_day_pct", "lose_run", "drought", "max_dd", "worst_day", "units", "ho_units")})
                    _pr, _H, _TL, _TE, _SG = PRK[(pk, size, st, sn)]; r["sg_share"] = float(_SG[~np.isnan(_H)].mean())
                    for nm, kk in (("nat", kb), ("gs1", kg)):
                        if kk in SER and sn != nm:
                            pb, cb = SER[kk]; days_b = (cb > 0) & (u.blk_day >= 1); dm, lo, hi, pz = s3.paired_ci(p, c, pb, cb, days_b)
                            r[f"d_{nm}"] = s3.metrics3(pb, cb, u)["roi_all"]; r[f"dd_{nm}"] = m["roi_all"] - r[f"d_{nm}"]; r[f"ci_lo_{nm}"] = lo; r[f"ci_hi_{nm}"] = hi; r[f"p_le0_{nm}"] = pz
                    rows.append(r)
        gc.collect(); log(f"stacks pool {pk} done, rows {len(rows)}")
    R = pd.DataFrame(rows)
    # evidence filter and ranking: both seasons positive in dev, >=30 dev days in 26/27, >=1000 slips; control rows excluded from ranking
    ev = R[(R.roi_s1 > 0) & (R.roi_s2 > 0) & (R.days_s2 >= EVD) & (R.slips_day * R.days >= EVN)].copy()
    for r in ev.sort_values("roi_dev", ascending=False).head(60).itertuples(): emit(f"STACKTOP|{APP}", **{c: getattr(r, c) for c in ("wset", "marg", "lts", "struct", "spec", "ns", "slips_day", "roi_dev", "roi_s1", "roi_s2", "roi_post", "roi_ho", "ho_days", "roi_new5", "roi_all", "lose_day_pct", "lose_run", "drought", "max_dd", "dd_nat", "ci_lo_nat", "ci_hi_nat", "dd_gs1", "ci_lo_gs1", "ci_hi_gs1", "same_team")})
    # headline: per spec average dROI vs gs1 / nat (all configs)
    for sn, g in R.groupby("spec"):
        emit(f"SPECAVG|{APP}", spec=sn, n=len(g), roi_dev_mean=g.roi_dev.mean(), d_vs_gs1_mean=g.dd_gs1.mean() if "dd_gs1" in g else np.nan, d_vs_nat_mean=g.dd_nat.mean() if "dd_nat" in g else np.nan,
             share_pos_both=float(((g.roi_s1 > 0) & (g.roi_s2 > 0)).mean()), ho_mean=g.roi_ho.mean())
    store["R"] = R; store["SER"] = SER; store["PRK"] = PRK
    s3.tab_write(conn, f"x_atlas4_stacks_{AS}", R.to_dict("records"))
    # ---- placebo + shuffle null on the top configs (non-control, stack specs)
    top = ev[~ev.spec.isin(["nat", "gs1"])].sort_values("roi_dev", ascending=False)
    top = top.drop_duplicates(["wset", "marg", "lts", "struct", "spec"]).head(TOPK); prow = []; store["TOP"] = top
    for r in top.itertuples():
        pk = (r.wset, r.marg, "mmw", r.lts); size = r.size; st = r.struct[0]; spec = SPECS[r.spec]; pl = s3.pool(ctx, *pk)
        pdev = []; pall = []
        for sd in range(NP):
            H, MA, MW, SG, TL, TE = build4(ctx, pl, size, spec, seed=1000 + sd); pr = payvec4(size, st, H, MA, MW, SG); p, c = series(pr, H, r.ns); mm_ = s3.metrics3(p, c, u); pdev.append(mm_["roi_dev"]); pall.append(mm_["roi_all"])
        # label shuffle within cell-day (kills skill AND game correlation): the null of the search itself
        shd = []
        for sd in range(3):
            o1 = np.argsort(u.cd, kind="stable"); rg = np.random.default_rng(7 + sd); o2 = np.lexsort((rg.random(u.n), u.cd)); w2 = np.empty(u.n); w2[o1] = u.won[o2]
            H, MA, MW, SG, TL, TE = build4(ctx, pl, size, spec, won=w2); pr = payvec4(size, st, H, MA, MW, SG); p, c = series(pr, H, r.ns); shd.append(s3.metrics3(p, c, u)["roi_dev"])
        pdev = np.array(pdev); pv = (1 + int((pdev >= r.roi_dev).sum())) / (len(pdev) + 1)
        row = dict(app=APP, wset=r.wset, marg=r.marg, lts=r.lts, struct=r.struct, spec=r.spec, ns=r.ns, roi_dev=r.roi_dev, plc_mean=float(pdev.mean()), plc_sd=float(pdev.std()), plc_p95=float(np.quantile(pdev, .95)), plc_max=float(pdev.max()), p_placebo=pv,
                   shuffle_mean=float(np.mean(shd)), shuffle_max=float(np.max(shd)), roi_s1=r.roi_s1, roi_s2=r.roi_s2, roi_ho=r.roi_ho)
        prow.append(row); emit(f"PLACEBO|{APP}", **row)
    s3.tab_write(conn, f"x_atlas4_placebo_{AS}", prow)
    # ---- nested as-of choice among stack types, per (pool,size,struct,ns)
    arow = []
    fam = {}
    for (pk, size, st, sn, ns) in SER:
        if sn == "gs1": continue
        fam.setdefault((pk, size, st, ns), []).append(sn)
    for (pk, size, st, ns), sns in fam.items():
        if "nat" not in sns or len(sns) < 4: continue
        for label, allowed in (("asof_all", sns), ("asof_stack_only", [x for x in sns if x != "nat"])):
            pa = np.zeros(u.ND); ca = np.zeros(u.ND); cum = {s_: [0.0, 0.0, 0] for s_ in allowed}; picks = {}
            pb, cb = SER[(pk, size, st, "nat", ns)]
            for d in range(u.ND):
                if u.blk_day[d] < 1: continue
                best = None
                for s_ in allowed:
                    sp, nn_, dd_ = cum[s_]
                    if dd_ >= 30 and nn_ > 0 and (best is None or sp / nn_ > best[0]): best = (sp / nn_, s_)
                if best is not None:
                    p_, c_ = SER[(pk, size, st, best[1], ns)]; pa[d] = p_[d]; ca[d] = c_[d]; picks[best[1]] = picks.get(best[1], 0) + 1
                for s_ in allowed:
                    p_, c_ = SER[(pk, size, st, s_, ns)]
                    if c_[d] > 0: cum[s_][0] += p_[d]; cum[s_][1] += c_[d]; cum[s_][2] += 1
            if (ca > 0).sum() < 40: continue
            m = s3.metrics3(pa, ca, u); days_b = (ca > 0) & (u.blk_day >= 1); dm, lo, hi, pz = s3.paired_ci(pa, ca, pb, cb, days_b); mb = s3.metrics3(pb, cb, u)
            top_pick = max(picks, key=picks.get) if picks else ""
            row = dict(app=APP, kind=label, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", ns=ns, n_specs=len(allowed), top_pick=top_pick, pick_share=picks.get(top_pick, 0) / max(sum(picks.values()), 1),
                       slips_day=m["slips_day"], days=m["days"], roi_all=m["roi_all"], roi_dev=m["roi_dev"], roi_s1=m["roi_s1"], roi_s2=m["roi_s2"], roi_ho=m["roi_ho"], ho_days=m["ho_days"], roi_new5=m["roi_new5"],
                       lose_day_pct=m["lose_day_pct"], lose_run=m["lose_run"], drought=m["drought"], max_dd=m["max_dd"], nat_roi_all=mb["roi_all"], d_vs_nat=m["roi_all"] - mb["roi_all"], ci_lo=lo, ci_hi=hi)
            arow.append(row)
    A = pd.DataFrame(arow)
    if not len(A): A = pd.DataFrame(columns=["app", "roi_all"])
    for r in A.sort_values("roi_all", ascending=False).head(25).itertuples(): emit(f"ASOF|{APP}", **{c: getattr(r, c) for c in A.columns if c != "app"})
    s3.tab_write(conn, f"x_atlas4_asof_{AS}", arow); store["ASOF"] = A

# ---------------------------------------------------------------- task stops (realistic intra-day stop with staggering)
def stop_sim(pr, H, TL, TE, ns, L, u):
    """place slips in lock-time order; a slip is skipped when the already SETTLED pnl of the day (slips whose last game ended before this slip's first tip) is <= -L."""
    pnl = np.zeros(u.ND); cnt = np.zeros(u.ND); skipped = 0; total = 0; stagger = 0
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        js = [j for j in range(ns) if not np.isnan(H[d, j])]
        if not js: continue
        js.sort(key=lambda j: (TL[d, j], j)); placed = []
        for j in js:
            total += 1
            real = sum(pr[d, i] for i in placed if TE[d, i] <= TL[d, j])
            if any(TE[d, i] <= TL[d, j] for i in js if i != j): stagger += 1
            if real <= -L + 1e-9: skipped += 1; continue
            placed.append(j); pnl[d] += pr[d, j]; cnt[d] += 1
    return pnl, cnt, skipped / max(total, 1), stagger / max(total, 1)

def task_stops(ctx, conn, store):
    u = ctx.u; rows = []; PRK = store["PRK"]; R = store["R"]; top = store["TOP"]
    cfgs = []
    for r in top.head(min(TOPK, 8)).itertuples(): cfgs.append(((r.wset, r.marg, "mmw", r.lts), r.size, r.struct[0], r.spec, r.ns))
    seen = {(c[0], c[1], c[2], c[4]) for c in cfgs}
    for (pk, size, st, ns) in list(seen): cfgs.append((pk, size, st, "nat", ns))
    for (pk, size, st, sn, ns) in cfgs:
        key = (pk, size, st, sn)
        if key not in PRK: continue
        pr, H, TL, TE, SG = PRK[key]
        pb, cb = series(pr, H, ns); mb = s3.metrics3(pb, cb, u); days_b = (cb > 0) & (u.blk_day >= 1)
        # lock-time spread stats
        okm = ~np.isnan(H[:, :ns]); lockspread = np.nanmedian([np.nanmax(TL[d, :ns][okm[d]]) - np.nanmin(TL[d, :ns][okm[d]]) for d in range(u.ND) if okm[d].sum() >= 2 and u.blk_day[d] >= 1] or [np.nan])
        for L in (3, 5, 8, 12):
            p, c, sk, stg = stop_sim(pr, H, TL, TE, ns, L, u); m = s3.metrics3(p, c, u, cal=days_b); dm, lo, hi, pz = s3.paired_ci(p, c, pb, cb, days_b)
            # oracle (stage-3 IDEAL) for comparison
            cpn = np.cumsum(np.where(~np.isnan(H), pr, 0.0), 1)[:, :ns]; ccn = np.cumsum(~np.isnan(H), 1)[:, :ns].astype(float)
            hit = cpn <= -L + 1e-9; first = np.where(hit.any(1), hit.argmax(1), ns - 1); po = cpn[np.arange(u.ND), first]; co = ccn[np.arange(u.ND), first]; mo = s3.metrics3(po, co, u, cal=days_b)
            row = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, rule=f"realisable_stop_L{L}", tw="none", skip_share=sk, stagger_share=stg, lock_spread_min=lockspread, slips_day=m["slips_day"], roi_all=m["roi_all"],
                       base_roi=mb["roi_all"], d_roi=m["roi_all"] - mb["roi_all"], ci_lo=lo, ci_hi=hi, roi_dev=m["roi_dev"], roi_ho=m["roi_ho"], lose_day_pct=m["lose_day_pct"], lose_run=m["lose_run"], drought=m["drought"], max_dd=m["max_dd"],
                       base_lose=mb["lose_day_pct"], base_run=mb["lose_run"], base_drought=mb["drought"], base_dd=mb["max_dd"], ideal_roi=mo["roi_all"], ideal_dd=mo["max_dd"])
            rows.append(row); emit(f"STOP4|{APP}", **row)
        # wave (tip-window) builder: legs of a slip must tip within tw minutes -> later waves settle/lock separately
        spec0 = SPECS[sn]
        for tw in (60, 120):
            sp = dict(spec0) if isinstance(spec0, dict) else dict(k=1, side="AN", team="any", env=0, nst=0, pa=False, tw=tw)
            sp["tw"] = tw
            pl = s3.pool(ctx, *pk); H2, MA2, MW2, SG2, TL2, TE2 = build4(ctx, pl, size, sp); pr2 = payvec4(size, st, H2, MA2, MW2, SG2)
            if pr2 is None: continue
            pw, cw = series(pr2, H2, ns)
            if (cw > 0).sum() < 40: continue
            mw = s3.metrics3(pw, cw, u); dm, lo, hi, pz = s3.paired_ci(pw, cw, pb, cb, days_b & (cw > 0))
            for L in (0, 5, 8):
                if L == 0: p, c, sk, stg = pw, cw, 0.0, np.nan
                else: p, c, sk, stg = stop_sim(pr2, H2, TL2, TE2, ns, L, u)
                m = s3.metrics3(p, c, u, cal=(c > 0) & (u.blk_day >= 1)); row = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, rule=("wave_nostop" if L == 0 else f"wave_stop_L{L}"), tw=str(tw), skip_share=sk, stagger_share=stg, lock_spread_min=np.nan,
                           slips_day=m["slips_day"], roi_all=m["roi_all"], base_roi=mb["roi_all"], d_roi=m["roi_all"] - mb["roi_all"], ci_lo=lo if L == 0 else np.nan, ci_hi=hi if L == 0 else np.nan, roi_dev=m["roi_dev"], roi_ho=m["roi_ho"],
                           lose_day_pct=m["lose_day_pct"], lose_run=m["lose_run"], drought=m["drought"], max_dd=m["max_dd"], base_lose=mb["lose_day_pct"], base_run=mb["lose_run"], base_drought=mb["drought"], base_dd=mb["max_dd"], ideal_roi=np.nan, ideal_dd=np.nan)
                rows.append(row); emit(f"STOP4|{APP}", **row)
    s3.tab_write(conn, f"x_atlas4_stops_{AS}", rows)

# ---------------------------------------------------------------- task f01 (effective independent bets exposure cap)
def task_f01(ctx, conn, store):
    u = ctx.u; rows = []; top = store["TOP"]; df = u.df; hre = u.hre; pw = np.clip(hre, 0.02, 0.98); sd = np.sqrt(pw * (1 - pw)); z = (u.won - pw) / sd
    cfgs = [((r.wset, r.marg, "mmw", r.lts), r.size, r.struct[0], r.spec, r.ns) for r in top.head(min(TOPK, 8)).itertuples()]
    done = set()
    for pk, size, st, sn, ns in cfgs + [(c[0], c[1], c[2], "nat", c[4]) for c in cfgs]:
        if (pk, size, st, sn, ns) in done: continue
        done.add((pk, size, st, sn, ns)); pl = s3.pool(ctx, *pk); spec = SPECS[sn]
        H, MA, MW, SG, TL, TE, RC = build4(ctx, pl, size, spec, rec=True); pr = payvec4(size, st, H, MA, MW, SG)
        p0, c0 = series(pr, H, ns); days_b = (c0 > 0) & (u.blk_day >= 1); mb = s3.metrics3(p0, c0, u)
        idx, bounds = pl
        # pair-type correlation from the day's pool (top 70), accumulated as-of
        typ = lambda i, j: (0 if ctx.sidev[i] == ctx.sidev[j] == 1 else (1 if ctx.sidev[i] == ctx.sidev[j] == -1 else 2)) * 2 + (0 if u.team[i] == u.team[j] else 1)
        zz = np.zeros(6); nn = np.zeros(6); neff = np.full(u.ND, np.nan); rho_hist = []
        for d in range(u.ND):
            if u.blk_day[d] < 1 or d not in RC: continue
            rho = zz / (nn + 300.0)
            a, b = bounds[d], bounds[d + 1]; sel = idx[a:b][:70]; bg = {}
            for i in sel: bg.setdefault(ctx.game[i], []).append(i)
            # exposure vector from the slips of the first ns
            ex = {}
            for sl in RC[d][:ns]:
                for i in sl: ex[i] = ex.get(i, 0) + 1
            if ex:
                S_ = sum(e * sd[i] for i, e in ex.items()); V = sum((e * sd[i]) ** 2 for i, e in ex.items())
                gg = {}
                for i in ex: gg.setdefault(ctx.game[i], []).append(i)
                for g_, L in gg.items():
                    for i, j in itertools.combinations(L, 2):
                        if u.pid[i] == u.pid[j]: continue
                        V += 2 * ex[i] * ex[j] * sd[i] * sd[j] * rho[typ(i, j)]
                neff[d] = S_ * S_ / max(V, 1e-9)
            for g_, L in bg.items():  # update as-of correlation with today's outcome (used from tomorrow on)
                for i, j in itertools.combinations(L, 2):
                    if u.pid[i] == u.pid[j]: continue
                    t = typ(i, j); zz[t] += z[i] * z[j]; nn[t] += 1
            rho_hist.append(rho.copy())
        rho_last = zz / (nn + 300.0); emit(f"RHO|{APP}|{sn}", pair_types="OO_same,OO_opp,UU_same,UU_opp,OU_same,OU_opp", rho=[round(float(x), 4) for x in rho_last], n=[int(x) for x in nn])
        act = np.nonzero(days_b)[0]
        for q in (0.5, 0.7):
            s_ = np.ones(u.ND); hist = []
            for d in act:
                if np.isfinite(neff[d]):
                    if len(hist) >= 30: s_[d] = min(1.0, neff[d] / np.quantile(hist, q))
                    hist.append(neff[d])
            f = c0[days_b].sum() / max((c0 * s_)[days_b].sum(), 1e-9)  # equal total stake
            p, c = p0 * s_ * f, c0 * s_ * f; m = s3.metrics3(p, c, u, cal=days_b); dm, lo, hi, pz = s3.paired_ci(p, c, p0, c0, days_b)
            rng = np.random.default_rng(5); pdd = []; prn = []
            for _ in range(200):
                sp = s_.copy(); perm = rng.permutation(act); sp[act] = s_[perm]; ff = c0[days_b].sum() / max((c0 * sp)[days_b].sum(), 1e-9)
                mm_ = s3.metrics3(p0 * sp * ff, c0 * sp * ff, u, cal=days_b); pdd.append(mm_["max_dd"]); prn.append(mm_["roi_all"])
            row = dict(app=APP, wset=pk[0], marg=pk[1], lts=pk[3], struct=f"{st}{size}", spec=sn, ns=ns, cap_q=q, mean_neff=float(np.nanmean(neff[act])), median_neff=float(np.nanmedian(neff[act])), slips_day=mb["slips_day"],
                       binds_share=float((s_[act] < 1).mean()), roi_all=m["roi_all"], base_roi=mb["roi_all"], d_roi=m["roi_all"] - mb["roi_all"], ci_lo=lo, ci_hi=hi, roi_ho=m["roi_ho"], max_dd=m["max_dd"], base_dd=mb["max_dd"], dd_change_pct=100 * (m["max_dd"] / mb["max_dd"] - 1) if mb["max_dd"] else np.nan,
                       lose_day_pct=m["lose_day_pct"], base_lose=mb["lose_day_pct"], lose_run=m["lose_run"], base_run=mb["lose_run"], drought=m["drought"], base_drought=mb["drought"], placebo_dd_p10=float(np.quantile(pdd, .1)), placebo_dd_mean=float(np.mean(pdd)),
                       p_placebo_dd=float((np.array(pdd) <= m["max_dd"]).mean()), roi_s1=m["roi_s1"], roi_s2=m["roi_s2"])
            rows.append(row); emit(f"F01|{APP}", **row)
    s3.tab_write(conn, f"x_atlas4_f01_{AS}", rows)

# ---------------------------------------------------------------- task front (Pareto + owner table)
def task_front(ctx, conn, store):
    R = store["R"].copy(); A = store.get("ASOF", pd.DataFrame())
    ok = R[(R.roi_s1 > 0) & (R.roi_s2 > 0) & (R.days_s2 >= EVD) & (R.slips_day * R.days >= EVN) & (R.roi_all > 0)].copy()
    ok["pareto"] = False
    if len(ok):
        M = ok[["roi_dev", "lose_day_pct", "lose_run", "drought", "max_dd"]].values.astype(float) * np.array([-1, 1, 1, 1, 1.0])
        for i in range(len(M)): ok.iloc[i, ok.columns.get_loc("pareto")] = not ((M <= M[i]).all(1) & (M < M[i]).any(1)).any()
        for r in ok[ok.pareto].sort_values("roi_dev", ascending=False).head(40).itertuples():
            emit(f"FRONT|{APP}", **{c: getattr(r, c) for c in ("wset", "marg", "lts", "struct", "spec", "ns", "slips_day", "roi_dev", "roi_s1", "roi_s2", "roi_ho", "ho_days", "roi_new5", "lose_day_pct", "lose_run", "drought", "max_dd", "dd_nat", "ci_lo_nat", "ci_hi_nat", "same_team")})
        # low frustration lists: losing days <=55%, run <=7, ROI dev >= 5
        lf = ok[(ok.lose_day_pct <= 55) & (ok.lose_run <= 7) & (ok.roi_dev >= 5)].sort_values("roi_dev", ascending=False).head(25)
        for r in lf.itertuples(): emit(f"LOWFRUST|{APP}", **{c: getattr(r, c) for c in ("wset", "marg", "lts", "struct", "spec", "ns", "slips_day", "roi_dev", "roi_s1", "roi_s2", "roi_ho", "ho_days", "lose_day_pct", "lose_run", "drought", "max_dd", "dd_nat", "same_team")})
        s3.tab_write(conn, f"x_atlas4_front_{AS}", ok[ok.pareto].to_dict("records"))
    # owner rows: for each (struct) the natural baseline vs best stack by dev ROI (selected on dev only), both with hold-out
    for st, g in R.groupby("struct"):
        ev = g[(g.roi_s1 > 0) & (g.roi_s2 > 0) & (g.days_s2 >= EVD) & (g.slips_day * g.days >= EVN)]
        nat = g[g.spec == "nat"].sort_values("roi_dev", ascending=False).head(1)
        stk = ev[~ev.spec.isin(["nat", "gs1"])].sort_values("roi_dev", ascending=False).head(1)
        for lab, x in (("nat", nat), ("best_stack", stk)):
            for r in x.itertuples(): emit(f"OWNER|{APP}", kind=lab, **{c: getattr(r, c) for c in ("struct", "wset", "marg", "lts", "spec", "ns", "slips_day", "days", "roi_dev", "roi_all", "roi_s1", "roi_s2", "roi_post", "lose_day_pct", "lose_run", "max_dd", "drought", "roi_ho", "ho_days", "roi_new5", "new5_days", "same_team")})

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
    env = load_env(conn); attach_env(ctx, env)
    log(f"ctx ready: days {u.ND}, test days {int((u.blk_day>=1).sum())}")
    store = {}
    if "stacks" in ST4: task_stacks(ctx, conn, store)
    if "stops" in ST4 and "R" in store: task_stops(ctx, conn, store)
    if "f01" in ST4 and "R" in store: task_f01(ctx, conn, store)
    if "front" in ST4 and "R" in store: task_front(ctx, conn, store)
    log("DONE")

if __name__ == "__main__":
    main()
