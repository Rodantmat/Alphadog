#!/usr/bin/env python3
"""RESEARCH stage-3 band atlas (read-only on production; writes ONLY nba_research.x_atlas3_*).
Imports the unchanged stage-1/2 engines (research_atlas.py, research_atlas2.py). Differences vs stage 2:
 * universe = legs_graded UNION legs_graded_live (not voided, not playoff/play-in); hold-out = 2026-12-10..2026-12-21
 * STAGE3 tasks (env STAGE3=walk,filters,stops,port ; APP=...; BASE=p2|f4 for filters)
   walk   : as-of re-run of the top-30 (and top-400 for the frontier) stage-2 configs of the app, extended hold-out, Pareto front (task 1 + 5)
   filters: minutes trend / rest / line distance as FILTERS on UD Power2 x20 / Flex4 x20 pools: as-of, placebo (random thinning at same pass rate), paired block-bootstrap CI (task 2)
   stops  : same-game caps and day-level stops (streak pause, drawdown pause/throttle, ideal intra-day stop) on UD Power2 x20 / Flex6 x8 (task 3)
   port   : portfolio of primary (P2x20 or F4x20) + UD ALL Flex6 x8 at tiny stake w (task 4)
Env: APP  STAGE3  BASE  NP=16 (placebo draws)  NCAND=400  SYNTH=1 (offline self test)
"""
import os, sys, math, json, gc, time
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import numpy as np, pandas as pd, datetime as dt
import research_atlas as ra
import research_atlas2 as r2

APP = ra.APP; D = ra.D; log = ra.log; SYNTH = ra.SYNTH
ST3 = os.environ.get("STAGE3", "walk").split(","); BASE = os.environ.get("BASE", "p2"); NP = int(os.environ.get("NP", "16")); NCAND = int(os.environ.get("NCAND", "400"))
HO0 = D(2026, 12, 10); NEW0 = D(2026, 12, 17)

# ---------------------------------------------------------------- universe patches (union with live, redirect table names)
_orig_fetch = ra.fetch
def fetch_union(conn, app):
    df = _orig_fetch(conn, app)
    if SYNTH or app not in ("underdog", "prizepicks", "sleeper", "fliff"): return df
    cur = conn.execute(f"select {ra.COLS} from nba_research.legs_graded_live where app=%s and hit_rate_est is not null and won is not null and mult is not null "
                       "and coalesce(voided,false)=false and coalesce(is_playoff,false)=false and coalesce(is_playin,false)=false", (app,))
    lv = pd.DataFrame(cur.fetchall(), columns=[c.strip() for c in ra.COLS.split(",")])
    for c in lv.columns:
        if c not in ("game_date", "player_id", "prop", "side", "line_type"): lv[c] = pd.to_numeric(lv[c], errors="coerce").astype("float64")
    lv["game_date"] = pd.to_datetime(lv["game_date"]).dt.date
    lv["player_id"] = lv["player_id"].astype(str).str.replace("nba_", "", regex=False)
    log(f"fetch_union {app}: graded {len(df)} legs to {df.game_date.max()}, live {len(lv)} legs {lv.game_date.min()}..{lv.game_date.max()}")
    return pd.concat([df, lv], ignore_index=True)
ra.fetch = fetch_union
_orig_wt = ra.write_table
def _wt(conn, name, df, app_col=True):
    if name == "x_atlas2_ud_filter": return  # stage-2 table; not re-written (parallel runs race on create)
    return _orig_wt(conn, name.replace("x_atlas2_", "x_atlas3_"), df)
ra.write_table = _wt

def emit(tag, **kw):
    o = {}
    for k, v in kw.items():
        if isinstance(v, np.generic): v = v.item()
        if isinstance(v, float): v = None if not math.isfinite(v) else round(v, 3)
        o[k] = v
    log(tag + "|" + json.dumps(o, default=str))

# ---------------------------------------------------------------- slips with game caps
def build_day3(cands, size, CAP=2, SHARE=1, NSMAX=30, gs=None, gd=None):
    """identical to ra.build_day when gs/gd are None. cands = (pid, team, won, mm, game). gs = max legs of one game inside a slip, gd = max legs of one game across the day."""
    pid_slips = {}; pc = {}; gcnt = {}; slips = []
    for s in range(NSMAX):
        cur = []; ts = set(); ps = set(); shared = {}; gin = {}
        for c in cands:
            if len(cur) == size: break
            pid, team, game = c[0], c[1], c[4]
            if team in ts or pid in ps or pc.get(pid, 0) >= CAP: continue
            if gs is not None and gin.get(game, 0) >= gs: continue
            if gd is not None and gcnt.get(game, 0) >= gd: continue
            bad = False
            for sj in pid_slips.get(pid, ()):
                if shared.get(sj, 0) + 1 > SHARE: bad = True; break
            if bad: continue
            cur.append(c); ts.add(team); ps.add(pid); gin[game] = gin.get(game, 0) + 1
            for sj in pid_slips.get(pid, ()): shared[sj] = shared.get(sj, 0) + 1
        if len(cur) < size: break
        sid = len(slips); slips.append(cur)
        for c in cur:
            pid_slips.setdefault(c[0], []).append(sid); pc[c[0]] = pc.get(c[0], 0) + 1; gcnt[c[4]] = gcnt.get(c[4], 0) + 1
    return slips

class Ctx: pass

def make_ctx(u, comp, F):
    c = Ctx(); c.u = u; c.comp = comp; c.F = F
    c.mmwk = u.K["hre"] * u.mult; c.tday = u.blk_day[u.di] >= 1; c.ltarr = u.df.line_type.values
    c.mm = (u.mult / 1.7857) if APP == "underdog" else ((u.mult / ra.CP) if APP in ("sleeper", "fliff") else np.ones(u.n))
    return c

def attach_games(ctx, gm):
    u = ctx.u
    L = u.df[["player_id", "game_date"]].merge(gm, on=["player_id", "game_date"], how="left")
    a = L.tm.fillna("?").astype(str).values; b = L.opp.fillna("?").astype(str).values
    ctx.game = np.array([f"{d.toordinal()}{min(x, y)}{max(x, y)}" for d, x, y in zip(L.game_date, a, b)], dtype=object)

def lsk(ctx, wn, mg):
    for (w, m) in ctx.comp.ls:
        if w == wn and abs(m - mg) < 1e-9: return ctx.comp.ls[(w, m)]
    raise KeyError((wn, mg))

def pool(ctx, wn, mg, rv, lts_name, extra=None):
    u = ctx.u; ls = lsk(ctx, wn, mg)
    keyv = np.where(np.isfinite(ls), ls if rv == "sh" else ctx.mmwk, -1e9)
    m = np.isfinite(ls) & ctx.tday & u.has_team
    if lts_name == "RL": m &= np.isin(ctx.ltarr, ["regular", "lower_payout"])
    elif lts_name == "REG": m &= np.isin(ctx.ltarr, ["regular"])
    if extra is not None: m &= extra
    idx = np.nonzero(m)[0]; order = np.lexsort((u.pid[idx], -keyv[idx], u.di[idx])); idx = idx[order]
    bounds = np.searchsorted(u.di[idx], np.arange(u.ND + 1))
    return idx, bounds

def build(ctx, pl, size, gs=None, gd=None):
    u = ctx.u; idx, bounds = pl
    H = np.full((u.ND, 30), np.nan); MA = np.ones((u.ND, 30)); MW = np.ones((u.ND, 30)); team = u.team
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        a, b = bounds[d], bounds[d + 1]
        if b - a < size: continue
        cands = [(int(u.pid[i]), team[i], u.won[i], ctx.mm[i], ctx.game[i]) for i in idx[a:b][:70]]
        for j, s_ in enumerate(build_day3(cands, size, gs=gs, gd=gd)):
            H[d, j] = sum(c[2] for c in s_); MA[d, j] = float(np.prod([c[3] for c in s_])); MW[d, j] = float(np.prod([c[3] for c in s_ if c[2] > 0]))
    return H, MA, MW

def curves(H, MA, MW, size, struct):
    pres = ~np.isnan(H); pr = ra.pay_vec(APP, size, struct, np.nan_to_num(H), MA, MW)
    if pr is None: return None
    pr = np.where(pres, pr, 0.0)
    return np.cumsum(pr, 1), np.cumsum(pres, 1).astype(float)

def metrics3(pnl, cnt, u, cal=None):
    test = u.blk_day >= 1; act = (cnt > 0) & test; calm = act if cal is None else (cal & test)
    ho = act & (u.dord >= HO0.toordinal()); dev = act & ~ho; new5 = act & (u.dord >= NEW0.toordinal())
    def roi(m):
        m = m & act; c = cnt[m].sum(); return (pnl[m].sum() / c * 100) if c > 0 else np.nan
    d = dict(slips_day=cnt[act].sum() / max(act.sum(), 1), days=int(act.sum()), roi_all=roi(act), roi_dev=roi(dev), roi_ho=roi(ho), ho_days=int(ho.sum()),
             roi_new5=roi(new5), new5_days=int(new5.sum()), roi_s1=roi(dev & (u.blk_day == 1)), roi_s2=roi(dev & (u.blk_day >= 2)), roi_post=roi(dev & (u.blk_day == 3)),
             days_s1=int((dev & (u.blk_day == 1)).sum()), days_s2=int((dev & (u.blk_day >= 2)).sum()), ho_units=float(pnl[ho].sum()), units=float(pnl[act].sum()))
    x = pnl[calm]; c_ = cnt[calm]
    d["lose_day_pct"] = 100.0 * float((pnl[act] < 0).mean()) if act.any() else np.nan
    cs = pk = dd = 0.0; run = best = 0; uw = ub = 0
    for v, c in zip(x, c_):
        cs += v; pk = max(pk, cs); dd = max(dd, pk - cs)
        if c > 0:
            if v < 0: run += 1; best = max(best, run)
            else: run = 0
        uw = uw + 1 if cs < pk - 1e-9 else 0; ub = max(ub, uw)
    d["max_dd"] = dd; d["lose_run"] = best; d["drought"] = ub; d["worst_day"] = float(pnl[act].min()) if act.any() else np.nan
    return d

def paired_ci(pf, cf, pb, cb, mask, B=2000, block=5, seed=1):
    idx = np.nonzero(mask)[0]; n = len(idx)
    if n < 2 * block: return (np.nan,) * 4
    rng = np.random.default_rng(seed); nb = int(math.ceil(n / block))
    st = rng.integers(0, n - block + 1, (B, nb)); sel = idx[(st[:, :, None] + np.arange(block)).reshape(B, -1)[:, :n]]
    rf = pf[sel].sum(1) / np.maximum(cf[sel].sum(1), 1e-9); rb = pb[sel].sum(1) / np.maximum(cb[sel].sum(1), 1e-9); dlt = (rf - rb) * 100
    return float(dlt.mean()), float(np.quantile(dlt, 0.025)), float(np.quantile(dlt, 0.975)), float((dlt <= 0).mean())

def tab_write(conn, name, rows):
    if rows and conn is not None and not SYNTH: ra.write_table(conn, name, pd.DataFrame(rows))

# ---------------------------------------------------------------- task walk (1 + 5)
def load_cands(conn):
    if SYNTH:
        rows = []
        for ns in (1, 2, 3, 5, 8):
            rows.append(dict(app=APP, ver="A", wset="W1", marg=0.0, rv="mmw", lts="RL" if APP == "underdog" else "REG", size=2, struct="P2", ns=ns, roi_dev=5.0, roi_s1=1.0, roi_s2=1.0,
                             days=200, days_s2=50, slips_day=float(ns), null_best=10.0, null_mean=-15.0, defl_roi=-20.0, p_null=0.5, lose_day_pct=50.0, lose_run=5, drought=50, max_dd=30.0, bucket="2-6", excess_best=-5.0))
        return pd.DataFrame(rows)
    S = pd.DataFrame(conn.execute("select * from nba_research.x_atlas2_strategies where app=%s and ver='A'", (APP,)).fetchall(), columns=[r[0] for r in conn.execute("select column_name from information_schema.columns where table_schema='nba_research' and table_name='x_atlas2_strategies' order by ordinal_position").fetchall()])
    for c in S.columns:
        if c not in ("app", "ver", "wset", "rv", "lts", "struct", "bucket"): S[c] = pd.to_numeric(S[c], errors="coerce")
    return S

def task_walk(ctx, conn):
    u = ctx.u; S = load_cands(conn)
    ev = S[(S.roi_s1 > 0) & (S.roi_s2 > 0) & (S.days >= 150) & (S.slips_day * S.days >= 1000) & (S.days_s2 >= 30) & S.defl_roi.notna()].copy()
    ev = ev.sort_values("defl_roi", ascending=False).reset_index(drop=True); ev["rank_s2"] = np.arange(1, len(ev) + 1)
    cand = ev.head(NCAND); log(f"WALK|{APP}|stage-2 configs {len(S)}, evidence-filter pass {len(ev)}, re-running {len(cand)}")
    cache = {}; rows = []
    for r in cand.itertuples():
        key = (r.wset, float(r.marg), r.rv, r.lts, int(r.size))
        if key not in cache:
            cache[key] = build(ctx, pool(ctx, key[0], key[1], key[2], key[3]), key[4])
            if len(cache) % 20 == 0: log(f"walk builds {len(cache)}")
        H, MA, MW = cache[key]; cv = curves(H, MA, MW, key[4], r.struct[0])
        if cv is None: continue
        cp, cc = cv; ns = int(r.ns); m = metrics3(cp[:, ns - 1], cc[:, ns - 1], u)
        nb, nm = getattr(r, "null_best", np.nan), getattr(r, "null_mean", np.nan)
        m.update(app=APP, ver=r.ver, wset=r.wset, marg=float(r.marg), rv=r.rv, lts=r.lts, struct=r.struct, ns=ns, rank_s2=int(r.rank_s2), s2_roi_dev=float(r.roi_dev), s2_defl=float(r.defl_roi),
                 s2_days=int(r.days), null_best=nb, null_mean=nm, s2_p_null=float(r.p_null) if pd.notna(r.p_null) else np.nan, s2_lose=float(r.lose_day_pct), s2_run=int(r.lose_run), s2_drought=int(r.drought), s2_dd=float(r.max_dd))
        m["repro_diff_dev"] = m["roi_dev"] - m["s2_roi_dev"]; m["defl_new"] = m["roi_dev"] - (nb - nm) if pd.notna(nb) else np.nan
        rows.append(m)
    W = pd.DataFrame(rows)
    if not len(W): log(f"WALK|{APP}|no rows"); return
    # Pareto front: maximise defl_new; minimise losing-day %, longest run, drought (extended period, dev + hold-out); only configs positive in dev both seasons (already) and roi_all>0
    P = W[(W.roi_all > 0) & W.defl_new.notna()].copy(); P["pareto"] = False
    A_ = P[["defl_new", "lose_day_pct", "lose_run", "drought"]].values.astype(float); sgn = np.array([-1, 1, 1, 1.0]); A_ = A_ * sgn  # all minimised
    for i in range(len(A_)):
        dom = ((A_ <= A_[i]).all(1) & (A_ < A_[i]).any(1)).any(); P.iloc[i, P.columns.get_loc("pareto")] = not dom
    W["pareto"] = False; W.loc[P.index[P.pareto], "pareto"] = True
    W["top30"] = W.rank_s2 <= 30
    cs = ["rank_s2", "wset", "marg", "rv", "lts", "struct", "ns", "slips_day", "days", "roi_dev", "s2_roi_dev", "roi_s1", "roi_s2", "roi_post", "roi_ho", "ho_days", "roi_new5", "new5_days", "roi_all",
          "lose_day_pct", "lose_run", "drought", "max_dd", "defl_new", "s2_defl", "s2_p_null", "pareto"]
    for r in W[W.top30].itertuples(): emit(f"TOP30|{APP}", **{c: getattr(r, c) for c in cs})
    log(f"WALK|{APP}|repro dev ROI diff vs stage 2: median {W.repro_diff_dev.median():.3f} max abs {W.repro_diff_dev.abs().max():.3f}")
    for r in W[W.pareto].sort_values("defl_new", ascending=False).itertuples(): emit(f"PARETO|{APP}", **{c: getattr(r, c) for c in cs})
    log(f"WALK|{APP}|rerun {len(W)} pareto {int(W.pareto.sum())}")
    tab_write(conn, "x_atlas3_walk", W.to_dict("records"))

# ---------------------------------------------------------------- task filters (2)
BASES = {"p2": ("W3", -0.03, "mmw", "RL", 2, "P", 20), "f4": ("W1", 0.0, "mmw", "RL", 4, "F", 20)}

def filter_masks(F):
    mt = np.asarray(F["mtrend"], object); ro = np.asarray(F["rest"], object); ld = np.asarray(F["linedist"], object)
    ldi = lambda ks: pd.Series(ld).isin(ks).values
    return {"mt_nodrop": mt != "mt_dn", "mt_up_only": mt == "mt_up", "rest_nob2b": ro != "rest_b2b", "rest_2d_only": ro == "rest_2d+",
            "ld_nohard": ld != "ld_hard", "ld_easy2": ldi(["ld_slightlyeasy", "ld_easy"]), "ld_easy_only": ld == "ld_easy",
            "combo_nodrop_nob2b_nohard": (mt != "mt_dn") & (ro != "rest_b2b") & (ld != "ld_hard")}

def run_base(ctx, key, extra=None, gs=None, gd=None):
    wn, mg, rv, lts, size, st, ns = key
    H, MA, MW = build(ctx, pool(ctx, wn, mg, rv, lts, extra), size, gs, gd); cp, cc = curves(H, MA, MW, size, st)
    return cp[:, ns - 1], cc[:, ns - 1]

def asof_pick(pf, cf, pb, cb, u, min_days=30):
    p = pb.copy(); c = cb.copy(); sf = nf = sb = nb = 0.0; seen = 0
    for d in range(u.ND):
        if u.blk_day[d] < 1: continue
        if cb[d] <= 0 and cf[d] <= 0: continue
        use_f = seen >= min_days and nf > 0 and nb > 0 and (sf / nf) > (sb / nb)
        if use_f: p[d], c[d] = pf[d], cf[d]
        sf += pf[d]; nf += cf[d]; sb += pb[d]; nb += cb[d]; seen += 1
    return p, c

def task_filters(ctx, conn):
    u = ctx.u; key = BASES[BASE]; fm = filter_masks(ctx.F)
    pb, cb = run_base(ctx, key); mb = metrics3(pb, cb, u); emit(f"FBASE|{BASE}", **mb)
    test = u.blk_day >= 1; days_b = (cb > 0) & test; rows = []
    wn, mg, rv, lts, size, st, ns = key; base_pool = pool(ctx, wn, mg, rv, lts)[0]
    for fn, m in fm.items():
        pf, cf = run_base(ctx, key, extra=m); mf = metrics3(pf, cf, u, cal=days_b)
        dm, lo, hi, pz = paired_ci(pf, cf, pb, cb, days_b)
        pa, ca = asof_pick(pf, cf, pb, cb, u); ma = metrics3(pa, ca, u, cal=days_b); dma, loa, hia, pza = paired_ci(pa, ca, pb, cb, days_b)
        pass_rate = float(m[base_pool].mean())
        dd_act = mf["roi_all"] - mb["roi_all"]; pl = []
        for k in range(NP):
            rng = np.random.default_rng(100 + k); pm = rng.random(u.n) < pass_rate
            pp_, cp_ = run_base(ctx, key, extra=pm); mpp = metrics3(pp_, cp_, u, cal=days_b); pl.append(mpp["roi_all"] - mb["roi_all"])
        pl = np.array(pl); pval = (1 + int((pl >= dd_act).sum())) / (len(pl) + 1)
        row = dict(app=APP, base=BASE, filt=fn, pass_rate=pass_rate, slips_day=mf["slips_day"], d_roi_all=dd_act, ci_lo=lo, ci_hi=hi, p_le0=pz, roi_all=mf["roi_all"], roi_dev=mf["roi_dev"], roi_s1=mf["roi_s1"], roi_s2=mf["roi_s2"],
                   roi_post=mf["roi_post"], roi_ho=mf["roi_ho"], ho_days=mf["ho_days"], lose_day_pct=mf["lose_day_pct"], lose_run=mf["lose_run"], drought=mf["drought"], max_dd=mf["max_dd"], units=mf["units"],
                   base_roi_all=mb["roi_all"], base_lose=mb["lose_day_pct"], base_run=mb["lose_run"], base_drought=mb["drought"], base_dd=mb["max_dd"], base_units=mb["units"], base_slips_day=mb["slips_day"],
                   pl_mean=float(pl.mean()), pl_p95=float(np.quantile(pl, 0.95)), pl_sd=float(pl.std()), p_placebo=pval,
                   asof_roi_all=ma["roi_all"], asof_d_roi=ma["roi_all"] - mb["roi_all"], asof_ci_lo=loa, asof_ci_hi=hia, asof_p_le0=pza, asof_roi_ho=ma["roi_ho"], asof_lose=ma["lose_day_pct"], asof_run=ma["lose_run"], asof_drought=ma["drought"], asof_dd=ma["max_dd"])
        rows.append(row); emit(f"FILT|{BASE}", **row)
    tab_write(conn, f"x_atlas3_filters_{BASE}", rows)

# ---------------------------------------------------------------- task stops (3)
SBASES = {"p2": ("W3", -0.03, "mmw", "RL", 2, "P", 20), "f6": ("W3", -0.03, "mmw", "ALL", 6, "F", 8)}

def day_stop(p, c, u, rule, par):
    """realisable day-level rules on the realised per-day series; returns pnl, cnt (stake multiplier applied)."""
    p2 = np.zeros_like(p); c2 = np.zeros_like(c); cs = pk = 0.0; run = 0; skip = 0; mult = 1.0
    for d in range(u.ND):
        if u.blk_day[d] < 1 or c[d] <= 0: continue
        if rule == "streak":
            if skip > 0: skip -= 1; continue
        elif rule == "ddpause":
            if skip > 0: skip -= 1; continue
        elif rule == "throttle":
            dd = pk - cs
            if mult == 1.0 and dd >= par[0]: mult = 0.5
            elif mult == 0.5 and dd < par[0] / 2: mult = 1.0
        m = mult
        p2[d] = p[d] * m; c2[d] = c[d] * m; cs += p2[d]; pk = max(pk, cs)
        if rule == "streak":
            run = run + 1 if p2[d] < 0 else 0
            if run >= par[0]: skip = par[1]; run = 0
        elif rule == "ddpause" and pk - cs >= par[0]: skip = par[1]; pk = cs
    return p2, c2

def task_stops(ctx, conn):
    u = ctx.u; rows = []
    for bn, key in SBASES.items():
        wn, mg, rv, lts, size, st, ns = key
        pl = pool(ctx, wn, mg, rv, lts); H, MA, MW = build(ctx, pl, size); cp, cc = curves(H, MA, MW, size, st)
        pb, cb = cp[:, ns - 1], cc[:, ns - 1]; mb = metrics3(pb, cb, u); days_b = (cb > 0) & (u.blk_day >= 1)
        def add(kind, par, p, c, note=""):
            m = metrics3(p, c, u, cal=days_b); dm, lo, hi, pz = paired_ci(p, c, pb, cb, days_b)
            r = dict(app=APP, base=bn, kind=kind, par=str(par), note=note, slips_day=m["slips_day"], days=m["days"], roi_all=m["roi_all"], d_roi=m["roi_all"] - mb["roi_all"], d_ci_lo=lo, d_ci_hi=hi, roi_dev=m["roi_dev"], roi_s1=m["roi_s1"], roi_s2=m["roi_s2"],
                     roi_post=m["roi_post"], roi_ho=m["roi_ho"], ho_days=m["ho_days"], lose_day_pct=m["lose_day_pct"], lose_run=m["lose_run"], drought=m["drought"], max_dd=m["max_dd"], units=m["units"], worst_day=m["worst_day"],
                     base_roi=mb["roi_all"], base_run=mb["lose_run"], base_drought=mb["drought"], base_dd=mb["max_dd"], base_units=mb["units"])
            rows.append(r); emit(f"STOP|{bn}", **r)
        add("baseline", "-", pb, cb)
        for gs in (None, 1):
            for gd in (None, 10, 8, 6, 4, 3):
                if gs is None and gd is None: continue
                p, c = run_base(ctx, key, gs=gs, gd=gd); add("gamecap", f"gs={gs},gd={gd}", p, c)
        scale = 1.0 if bn == "p2" else 1.6
        for k in (2, 3, 4):
            for m_ in (1, 2):
                p, c = day_stop(pb, cb, u, "streak", (k, m_)); add("streak_pause", f"k={k},skip={m_}", p, c)
        for D_ in (30, 50, 70):
            Dm = D_ * scale
            p, c = day_stop(pb, cb, u, "ddpause", (Dm, 3)); add("dd_pause", f"dd>={Dm:.0f}u,skip=3", p, c)
            p, c = day_stop(pb, cb, u, "throttle", (Dm,)); add("dd_throttle_half", f"dd>={Dm:.0f}u,half until dd<{Dm/2:.0f}", p, c)
        # ideal intra-day stop: slips settle in order, stop placing after day pnl <= -L (NOT realisable unless placements are staggered by game time)
        for L in (3, 5, 8, 12):
            cpn = cp[:, :ns]; ccn = cc[:, :ns]; hit = cpn <= -L + 1e-9; first = np.where(hit.any(1), hit.argmax(1), ns - 1)
            p = cpn[np.arange(u.ND), first]; c = ccn[np.arange(u.ND), first]; add("intraday_stop_IDEAL", f"L={L}u", p, c, "oracle: needs staggered placement")
        gc.collect()
    tab_write(conn, "x_atlas3_stops", rows)

# ---------------------------------------------------------------- task port (4)
def task_port(ctx, conn):
    u = ctx.u; rows = []
    s6 = ("W3", -0.03, "mmw", "ALL", 6, "F", 8); p6, c6 = run_base(ctx, s6)
    for bn in ("p2", "f4"):
        pb, cb = run_base(ctx, BASES[bn])
        corr = float(np.corrcoef(pb[(cb > 0) & (c6 > 0)], p6[(cb > 0) & (c6 > 0)])[0, 1]) if ((cb > 0) & (c6 > 0)).sum() > 10 else np.nan
        for w in (0.0, 0.02, 0.05, 0.1, 0.2, 0.5, 1.0):
            p = pb + w * p6; c = cb + w * c6; m = metrics3(p, c, u, cal=(c > 0) & (u.blk_day >= 1))
            r = dict(app=APP, primary=bn, w_f6=w, corr_daily=corr, **{k: m[k] for k in ("slips_day", "days", "roi_all", "roi_dev", "roi_s1", "roi_s2", "roi_post", "roi_ho", "ho_days", "lose_day_pct", "lose_run", "drought", "max_dd", "worst_day", "units")})
            rows.append(r); emit(f"PORT|{bn}", **r)
    m6 = metrics3(p6, c6, u); emit("PORTF6|alone", **m6)
    tab_write(conn, "x_atlas3_portfolio", rows)

def main():
    conn = None
    if not SYNTH:
        import psycopg
        conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); conn.execute("SET statement_timeout = 0")
    versions, _ = r2.prep_versions(conn); df = versions["A"]
    log(f"universe version A: {len(df)} legs, {df.game_date.nunique()} days, {df.game_date.min()}..{df.game_date.max()}")
    g = r2.load_log2(conn); T, gm = r2.team_tables(g)
    u, F, team, A, agg, comp = r2.process(df, g, T, gm, None, do_rows=False, do_comp=True)
    ctx = make_ctx(u, comp, F); attach_games(ctx, gm)
    log(f"ctx ready: days {u.ND}, last day {u.dates[-1]}, test days {int((u.blk_day>=1).sum())}")
    if "walk" in ST3: task_walk(ctx, conn)
    if "filters" in ST3: task_filters(ctx, conn)
    if "stops" in ST3: task_stops(ctx, conn)
    if "port" in ST3: task_port(ctx, conn)
    log("DONE")

if __name__ == "__main__":
    main()
