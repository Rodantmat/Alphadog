#!/usr/bin/env python3
"""X2 GATES (research only): the hurting layers of X2_LAYER2 turned into exclusion rules.
STAGE=catalogue: development + validation only (test outcomes are blanked at load). STAGE=final: the pre-registered
GATES below, applied ONCE to the final window (2026-10-20..12-22; Sleeper/Fliff 12-01..12-22).
Loader/features are imported from research_x2_layer2 (same code as the layer search). Writes only nba_research.x2_gates_out."""
import os, sys, json, time, inspect, signal
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_layer2 as LY
FN = LY.FN
FN.LEGCOLS += ", game_id"
STAGE = os.environ.get("STAGE", "catalogue")
T0 = time.time(); RNG = np.random.default_rng(20261224); OUT = []
APPS = LY.APPS; NEWAPP = LY.NEWAPP
END = "2026-12-22"
W26, WDEC = "2026-10-01", "2026-12-01"
CAND = ["line_harder_than_apps", "line_harder_than_mktline", "mkt<.50", "base_under_mkt-.03", "pb<.52", "gap<0", "median_side<0",
        "opp_dvp_unfav", "opp_allow_unfav", "emin<20", "vsopp_side<0", "hr5<=.2", "hr10<=.4", "disagree_base_mkt", "b2b"]

# ---------------------------------------------------------------- PRE-REGISTERED GATE SETS (frozen before STAGE=final)
_LINE = ["line_harder_than_apps", "line_harder_than_mktline"]
_MATCH = ["opp_dvp_unfav", "opp_allow_unfav"]
def _g(loose, core, extra): return {"loose": loose, "core": core, "strict": core + extra}
_PP = _g(_LINE, _LINE + ["mkt<.50", "pb<.52"], ["gap<0"] + _MATCH)
_BETR = _g(_LINE, _LINE + ["mkt<.50", "pb<.52"], ["gap<0"])
_NEW = _g(_LINE, ["pb<.52"], ["gap<0", "mkt<.50"])
GATES = {"prizepicks": {"U": _PP, "O": _PP},
         "underdog": {"U": _g(_LINE, _LINE + ["pb<.52"], ["gap<0", "emin<20"] + _MATCH),
                      "O": _g(_LINE, _LINE + ["mkt<.50", "pb<.52"], ["gap<0", "emin<20"] + _MATCH)},
         "betr": {"U": _BETR, "O": _BETR},
         "sleeper": {"U": _NEW, "O": _NEW}, "fliff": {"U": _NEW, "O": _NEW}}

def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return None if v != v else round(v, 4)
    if isinstance(v, dict): return {k: clean(x) for k, x in v.items()}
    return v
def emit(sec, show=False, **r):
    r = {k: clean(v) for k, v in r.items()}
    OUT.append((STAGE, sec, len(OUT), json.dumps(r, default=str)))
    if show: print("OUT", sec, json.dumps(r, default=str), flush=True)
def save(c):
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_gates_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_gates_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_gates_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)
    c.commit()
    log("saved", len(OUT))

# ---------------------------------------------------------------- loading
def make_loader():
    src = inspect.getsource(LY.load_month)
    a = 'el &= np.isfinite(L.be.values) & L.won.notna().values'
    b = ('L["el"] = el & np.isfinite(L.be.values); el = np.isfinite(L.be.values) & ~((app == "prizepicks") & ~np.isin(lt, ["regular", "higher", "lower"])) '
         '& ~((app == "betr") & (lt != "regular"))')
    k = '"xline", "xapps"]'; k2 = '"xline", "xapps", "el", "mult", "mult_src", "is_alt", "bp", "game_id", "at"]'
    assert src.count(a) == 1 and src.count(k) == 1
    ns = dict(LY.__dict__); exec(src.replace(a, b).replace(k, k2), ns)
    return ns["load_month"]

def load(months, stage):
    load_month = make_loader()
    c = FN.conn()
    B = FN.load_base(c, "game_date BETWEEN '2024-10-01' AND '2026-12-31'"); log("base", len(B["t"]))
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'"); rows = [r[0] for r in cur.fetchall()]
        cur.execute("SELECT data FROM nba_research.x2_layer2_out WHERE section='thr'"); thr = cur.fetchone()[0]
    PAR = {r["month"]: r for r in rows}; PAR["phid"] = rows[-1]["phid"]
    parts = []
    for m, nxt in months:
        x = load_month(c, B, PAR, m, nxt, stage)
        if x is not None: parts.append(x); log(m, len(x))
    D = pd.concat(parts, ignore_index=True); del parts, B
    D = D[D.d <= END].sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    L, _, _ = LY.features(D, thr)
    M = pd.DataFrame({n: L[n] for n in CAND}); log("rows", len(D))
    D["y"] = D.won.astype(float); D["ret"] = D.y / D.be.astype(float) - 1
    D["fam"] = D["prop"].map({p: LY.famof(p) for p in D["prop"].unique()})
    return c, D, M

# ---------------------------------------------------------------- statistics
def daily(d, ret, mask, days):
    """per-day sum and count of graded returns for the masked legs."""
    m = mask & np.isfinite(ret)
    s = np.bincount(d[m], weights=ret[m], minlength=days); n = np.bincount(d[m], minlength=days).astype(float)
    return s, n
def bootdiff(s1, n1, s2, n2, B=4000):
    """day-clustered bootstrap of ratio1 - ratio2 (same days resampled)."""
    i = np.flatnonzero((n1 > 0) | (n2 > 0))
    if len(i) < 5: return None, None
    pk = i[RNG.integers(0, len(i), (B, len(i)))]
    v = s1[pk].sum(1) / np.maximum(n1[pk].sum(1), 1) - s2[pk].sum(1) / np.maximum(n2[pk].sum(1), 1)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975))
def boot(s, n, B=4000):
    i = np.flatnonzero(n > 0)
    if len(i) < 5: return None, None
    pk = i[RNG.integers(0, len(i), (B, len(i)))]; v = s[pk].sum(1) / n[pk].sum(1)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975))
def rat(s, n): return float(s.sum() / n.sum()) if n.sum() else np.nan

# ---------------------------------------------------------------- catalogue (dev + validation)
def catalogue():
    c, D, M = load(LY.months("2024-10", "2026-06") + LY.months("2026-10", "2026-11"), "search")
    keep = (D.el & D.won.notna()).values; D = D[keep].reset_index(drop=True); M = M[keep].reset_index(drop=True)
    assert D[~D.app.isin(NEWAPP)].d.max() < "2026-07-01" and D[D.app.isin(NEWAPP)].d.max() <= "2026-11-30"
    days = np.array(sorted(D.d.unique())); d = np.searchsorted(days, D.d.values); nd = len(days)
    ret = D.ret.values.astype(float)
    for app in APPS:
        am = (D.app == app).values
        if not am.any(): continue
        if app in NEWAPP: per = {"dev": (D.d < "2026-11-10").values, "val": (D.d >= "2026-11-10").values}
        else: per = {"dev": (D.d < "2026-02-01").values, "val": (D.d >= "2026-02-01").values}
        per["all"] = np.ones(len(D), bool)
        pops = {"reg": am & (D.ltype == "regular").values}
        if app == "underdog": pops["elig"] = am
        for pop, pm in pops.items():
            for side in ("U", "O", "B"):
                sm = pm if side == "B" else pm & (D.side == side).values
                if sm.sum() < 500: continue
                for name in CAND:
                    g = M[name].values
                    for pn, w in per.items():
                        base = sm & w
                        s, n = daily(d, ret, base, nd); sr, nr = daily(d, ret, base & g, nd); sk, nk_ = daily(d, ret, base & ~g, nd)
                        if n.sum() < 200 or nr.sum() < 40: continue
                        lo, hi = bootdiff(sr, nr, sk, nk_, 1000)
                        emit("cat", app=app, pop=pop, side=side, layer=name, period=pn, legs=int(n.sum()), share=float((base & g).sum() / base.sum()),
                             removed_per_day=float(nr.sum() / max((n > 0).sum(), 1)), roi_all=rat(s, n), roi_removed=rat(sr, nr), roi_kept=rat(sk, nk_),
                             gain=rat(sk, nk_) - rat(s, n), rm_minus_kept=rat(sr, nr) - rat(sk, nk_), lo=lo, hi=hi)
                # families
                for fm in LY.FAMN:
                    fmk = sm & (D.fam == fm).values
                    if fmk.sum() < 300: continue
                    for name in CAND:
                        g = M[name].values; r = {}
                        for pn in ("dev", "val"):
                            a = fmk & per[pn] & g; b = fmk & per[pn] & ~g
                            r[pn] = None if (a.sum() < 40 or b.sum() < 40) else float(ret[a].mean() - ret[b].mean())
                        if r["dev"] is None and r["val"] is None: continue
                        emit("fam", app=app, pop=pop, side=side, fam=fm, layer=name, share=float(g[fmk].mean()), dev=r["dev"], val=r["val"])
        # overlap among candidate layers (regular population, both sides)
        pm = pops["reg"]
        for i, x in enumerate(CAND):
            a = M[x].values & pm
            for y in CAND[i + 1:]:
                b = M[y].values & pm; u = (a | b).sum(); it = (a & b).sum()
                if u: emit("overlap", app=app, a=x, b=y, jaccard=float(it / u), b_given_a=float(it / max(a.sum(), 1)), a_given_b=float(it / max(b.sum(), 1)))
        # non-redundancy: what each layer removes that no other in a working set removes, per side
        work = ["line_harder_than_apps", "line_harder_than_mktline", "mkt<.50", "base_under_mkt-.03", "pb<.52", "gap<0", "opp_dvp_unfav", "opp_allow_unfav", "emin<20"]
        for side in ("U", "O"):
            sm = pops["reg"] & (D.side == side).values
            for name in work:
                others = np.zeros(len(D), bool)
                for o in work:
                    if o != name: others |= M[o].values
                base = sm & ~others
                for pn, w in per.items():
                    a = base & w & M[name].values; b = base & w
                    if a.sum() < 100 or (b & ~M[name].values).sum() < 100: continue
                    emit("unique", app=app, side=side, layer=name, period=pn, n=int(a.sum()), share_of_side=float(a.sum() / max((sm & w).sum(), 1)),
                         roi_unique=float(ret[a].mean()), roi_passing_all=float(ret[b & ~M[name].values].mean()))
        log("cat", app)
    save(c)

# ---------------------------------------------------------------- final window
def gate_mask(M, D, variant):
    g = np.zeros(len(D), bool)
    for app in APPS:
        for side in "OU":
            s = ((D.app == app) & (D.side == side)).values
            for name in GATES[app][side][variant]: g[s] |= M[name].values[s]
    return g

VARS = ["loose", "core", "strict"]
def population(D, M, G):
    days = np.array(sorted(D.d.unique())); d = np.searchsorted(days, D.d.values); nd = len(days); ret = D.ret.values.astype(float)
    mon = D.d.str[:7].values
    for app in APPS:
        win = (D.d >= (WDEC if app in NEWAPP else W26)).values
        am = (D.app == app).values & win & D.el.values
        pops = {"reg": am & (D.ltype == "regular").values}
        if app == "underdog": pops["elig"] = am
        for pop, pm in pops.items():
            for side in ("U", "O", "B"):
                base = pm if side == "B" else pm & (D.side == side).values
                if np.isfinite(ret[base]).sum() < 100: continue
                s, n = daily(d, ret, base, nd)
                idx = np.flatnonzero(base & np.isfinite(ret)); dd = d[idx]; r = ret[idx]
                start = np.r_[0, np.flatnonzero(np.diff(dd)) + 1]; size = np.diff(np.r_[start, len(dd)])
                lo0, hi0 = boot(s, n)
                emit("pop", app=app, pop=pop, side=side, variant="none", legs=int(n.sum()), per_day=float(n.sum() / (n > 0).sum()),
                     hit=float(np.nanmean(D.y.values[base])), roi=rat(s, n), lo=lo0, hi=hi0, months={m: float(np.nanmean(ret[base & (mon == m)])) for m in sorted(set(mon[base]))}, show=True)
                for v in VARS:
                    g = G[v]; k = base & ~g
                    if (k & np.isfinite(ret)).sum() < 30: continue
                    sk, nk_ = daily(d, ret, k, nd); lo, hi = boot(sk, nk_); plo, phi = bootdiff(sk, nk_, s, n)
                    sr, nr = daily(d, ret, base & g, nd)
                    # random gates: same number removed per day
                    krm = np.bincount(np.searchsorted(dd[start], dd[g[idx]]), minlength=len(start))
                    acc = np.empty(200)
                    for j in range(200):
                        o = np.lexsort((RNG.random(len(dd)), dd)); pos = np.arange(len(dd)) - np.repeat(start, size)
                        out = r[o][pos >= np.repeat(krm, size)]; acc[j] = out.mean()
                    emit("pop", app=app, pop=pop, side=side, variant=v, legs=int(nk_.sum()), per_day=float(nk_.sum() / max((nk_ > 0).sum(), 1)),
                         share_removed=float((base & g).sum() / base.sum()), hit=float(np.nanmean(D.y.values[k])), roi=rat(sk, nk_), lo=lo, hi=hi,
                         roi_removed=rat(sr, nr), diff=rat(sk, nk_) - rat(s, n), diff_lo=plo, diff_hi=phi,
                         rand_mean=float(acc.mean()), rand_p95=float(np.quantile(acc, .95)), p_rand=float((np.sum(acc >= rat(sk, nk_)) + 1) / 201),
                         months={m: float(np.nanmean(ret[k & (mon == m)])) for m in sorted(set(mon[k]))}, show=(side != "B"))
        log("pop", app)

# frozen selections (definitions from X2_UNDER / X2_VERIFY B5 / X2_BETR_UNDER / X2_NEWMKT / registry)
def selections(D, hist):
    main = D.ltype.isin(["regular", "higher", "lower"]).values
    hp_ok = D.has.astype(bool).values | (D["at"].values != 3)
    U = (D.side == "U").values; O = ~U
    pb = D.pb.values.astype(float); hp = D.hp.values.astype(float); be = D.be.values.astype(float)
    alt = D.is_alt.astype(str).isin(["t", "True", "true"]).values
    mult = D.mult.values.astype(float); app = D.app.values; lt = D.ltype.values
    nm = D.has.astype(bool).values & D.bp.notna().values & (
        ((app == "prizepicks") & (lt == "regular") & ~alt)
        | ((app == "underdog") & np.isin(lt, ["regular", "higher", "lower"]) & ~alt & (D.mult_src.values != "default") & np.isfinite(mult))
        | ((app == "betr") & (lt == "regular"))
        | (np.isin(app, NEWAPP) & (lt == "regular") & ~alt & np.isfinite(mult)))
    graded = D.assign(g=D.won.notna()).groupby(["app", "bp"]).g.transform("sum").values > 0
    nm &= graded & np.isfinite(be) & (be > 0) & (be < 1.0001)
    hb = {(a, FN.LEG2.get(p, p)) for a, p in hist.values}; anyb = {b for _, b in hb}; old = {a for a, _ in hb}
    u3 = np.array([((a, b) not in hb) if a in old else (b not in anyb) for a, b in zip(app, D.bp)])
    u1 = D.p_mkt.isna().values
    dfn = D.bp.isin(["stl", "blk", "stocks", "dreb", "oreb"]).values
    ev = pb / be - 1
    # name: (pool mask, key, N, newmkt tie order)
    return {
        "PP_U_top20_base": ((app == "prizepicks") & U & main & hp_ok & np.isfinite(be), pb, 20, False),
        "PP_U_top10_base": ((app == "prizepicks") & U & main & hp_ok & np.isfinite(be), pb, 10, False),
        "Betr_U_top5_hp": ((app == "betr") & U & (lt == "regular") & np.isfinite(hp), hp, 5, False),
        "UD_U_top15_score": ((app == "underdog") & U & main & hp_ok & np.isfinite(be), hp / be - 1, 15, False),
        "pooled_unpriced_U_top10": (U & nm & u1, ev, 10, True),
        "pooled_def_unpriced_U_top10": (U & nm & u1 & dfn, ev, 10, True),
        "PP_newmkt_O_top5": ((app == "prizepicks") & O & nm & u3, pb, 5, True),
    }

def ranked_pool(D, mask, key, tie_new):
    i = np.flatnonzero(mask)
    T = pd.DataFrame(dict(i=i, d=D.d.values[i], k=np.where(np.isfinite(key[i]), key[i], -1e9), nk=D.nk.values[i], app=D.app.values[i],
                          bp=D.bp.astype(str).values[i], line=D.line.values[i]))
    cols = ["d", "k", "nk"] + (["app", "bp"] if tie_new else []) + ["line"]
    T = T.sort_values(cols, ascending=[True, False] + [True] * (len(cols) - 2), kind="stable")
    return T.i.values

def pick(idx, keepmask, pk, d, N):
    j = idx[keepmask]
    j = j[~pd.Series(pk[j]).duplicated().values]
    if not len(j): return j
    dd = d[j]; st = np.r_[0, np.flatnonzero(np.diff(dd)) + 1]
    pos = np.arange(len(j)) - np.repeat(st, np.diff(np.r_[st, len(j)]))
    return j[pos < N]

def select_tests(D, M, G, SEL):
    days = np.array(sorted(D.d.unique())); d = np.searchsorted(days, D.d.values); nd = len(days); ret = D.ret.values.astype(float)
    pk = pd.factorize(pd.MultiIndex.from_arrays([D.d, D.nk]))[0]
    mon = D.d.str[:7].values; bucket = np.round(D.be.values.astype(float), 2)
    for name, (mask, key, N, tie) in SEL.items():
        key = np.asarray(key, float)
        windows = {"2026-27": (D.d >= W26).values}
        if name.startswith("pooled"):
            windows = {"December": (D.d >= WDEC).values,
                       "Oct20-Nov30": ((D.d >= W26) & (D.d < WDEC)).values}
        for wn, w in windows.items():
            m = mask & w
            if not m.any(): continue
            idx = ranked_pool(D, m, key, tie)
            base = pick(idx, np.ones(len(idx), bool), pk, d, N)
            def mk(j): x = np.zeros(len(D), bool); x[j] = True; return x
            s0, n0 = daily(d, ret, mk(base), nd)
            days_pool = len(np.unique(d[idx]))
            def rec(v, j, extra):
                x = mk(j); s, n = daily(d, ret, x, nd); lo, hi = boot(s, n)
                order = np.argsort(-s); s3 = s.copy(); n3 = n.copy(); s3[order[:3]] = 0; n3[order[:3]] = 0
                g = j[np.isfinite(ret[j])]
                emit("sel", sel=name, window=wn, variant=v, legs=int(len(j)), graded=int(len(g)), days=days_pool, per_day=len(j) / days_pool,
                     hit=float(D.y.values[g].mean()) if len(g) else np.nan, be=float(D.be.values[g].mean()) if len(g) else np.nan,
                     roi=rat(s, n), lo=lo, hi=hi, drop3=rat(s3, n3), months={mm: float(np.nanmean(ret[j][mon[j] == mm])) for mm in sorted(set(mon[j]))},
                     show=True, **extra)
                return s, n
            def price_null(j, g_mask):
                """same number of legs per app x day x price bucket drawn from the eligible pool, one per player not enforced."""
                pool = idx[(~g_mask[idx]) & np.isfinite(ret[idx])]; t = j[np.isfinite(ret[j])]
                if not len(t): return {}
                kp = pd.MultiIndex.from_arrays([D.app.values[pool], D.d.values[pool], bucket[pool]])
                kt = pd.MultiIndex.from_arrays([D.app.values[t], D.d.values[t], bucket[t]])
                need = pd.Series(1, index=kt).groupby(level=[0, 1, 2]).size()
                k = need.reindex(kp).fillna(0).values; pool = pool[k > 0]; kp = kp[k > 0]; k = k[k > 0]
                code = pd.factorize(kp)[0].astype(float); r = ret[pool]; acc = np.empty(500)
                st = None
                for q in range(500):
                    o = np.argsort(code + RNG.random(len(pool)) * .999, kind="stable"); cc = code[o]
                    if st is None: st = np.r_[0, np.flatnonzero(np.diff(cc)) + 1]; pos = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)]))
                    acc[q] = r[o][pos < k[o]].mean()
                obs = ret[t].mean()
                return dict(price_mean=float(acc.mean()), price_p95=float(np.quantile(acc, .95)), p_price=float((np.sum(acc >= obs - 1e-12) + 1) / 501))
            none = np.zeros(len(D), bool)
            rec("none", base, price_null(base, none))
            for v in VARS:
                g = G[v]; kept = ~g[idx]
                j = pick(idx, kept, pk, d, N)
                x = mk(j); s, n = daily(d, ret, x, nd)
                plo, phi = bootdiff(s, n, s0, n0)
                # random gates: remove the same number of pool legs per day, re-select top N
                di = d[idx]; o0 = np.argsort(di, kind="stable"); dsort = di[o0]
                st = np.r_[0, np.flatnonzero(np.diff(dsort)) + 1]; size = np.diff(np.r_[st, len(dsort)])
                krm = np.add.reduceat((~kept[o0]).astype(int), st)
                pos = np.arange(len(dsort)) - np.repeat(st, size); thrpos = np.repeat(krm, size); acc = np.empty(200)
                for q in range(200):
                    o = np.lexsort((RNG.random(len(dsort)), dsort))
                    km = np.zeros(len(idx), bool); km[o0[o][pos >= thrpos]] = True
                    jj = pick(idx, km, pk, d, N); acc[q] = np.nanmean(ret[jj])
                removed_base = base[g[base]]
                extra = dict(diff=rat(s, n) - rat(s0, n0), diff_lo=plo, diff_hi=phi, pool_share_removed=float((~kept).mean()),
                             base_legs_removed=int(len(removed_base)), removed_roi=float(np.nanmean(ret[removed_base])) if np.isfinite(ret[removed_base]).any() else None,
                             rand_mean=float(acc.mean()), rand_p95=float(np.quantile(acc, .95)), p_rand=float((np.sum(acc >= rat(s, n) - 1e-12) + 1) / 201))
                extra.update(price_null(j, g))
                rec(v, j, extra)
        log("sel", name)

def max_slips(games, n):
    """largest k such that k slips of n legs from distinct games can be formed; games = legs per game (players already unique)."""
    c = np.asarray(games); k = 0
    while c.sum() >= n * (k + 1) and np.minimum(c, k + 1).sum() >= n * (k + 1): k += 1
    return k

def volume(D, G):
    w = (D.d >= WDEC).values
    W = {"2026-27": (D.d >= W26).values, "December": w}
    hp = D.hp.values.astype(float); be = D.be.values.astype(float); pb = D.pb.values.astype(float)
    for v in ["none"] + VARS:
        g = np.zeros(len(D), bool) if v == "none" else G[v]
        for pn, prob in (("hp", hp), ("base", pb)):
            ok = D.el.values & ~g & (prob > be)
            for wn, wm in W.items():
                allnk = {}
                for app in APPS:
                    if app in NEWAPP and wn != "December": continue
                    days = D.d[wm & (D.app == app).values & D.el.values].unique()
                    E = D[ok & wm & (D.app == app).values].copy()
                    if not len(E): emit("vol", variant=v, prob=pn, window=wn, app=app, legs=0, days=len(days)); continue
                    E["m"] = prob[E.index] - be[E.index]
                    one = E.sort_values(["d", "m"], ascending=[True, False], kind="stable").drop_duplicates(["d", "nk"])
                    slips = {n: [] for n in range(2, 7)}
                    for day in days:
                        x = one[one.d == day]; cnt = x.groupby("game_id").size().values
                        for n in range(2, 7): slips[n].append(max_slips(cnt, n) if len(cnt) else 0)
                    for day, x in one.groupby("d"): allnk.setdefault(day, set()).update(x.nk)
                    emit("vol", variant=v, prob=pn, window=wn, app=app, days=len(days), legs=len(E) / len(days), players=len(one) / len(days),
                         games=one.groupby(["d", "game_id"]).ngroups / len(days), hit_all=float(np.nanmean(E.y)), roi_all=float(np.nanmean(E.ret)),
                         hit_1pp=float(np.nanmean(one.y)), roi_1pp=float(np.nanmean(one.ret)), avg_be=float(E.be.mean()),
                         slips_med={str(n): float(np.median(a)) for n, a in slips.items()}, slips_mean={str(n): float(np.mean(a)) for n, a in slips.items()},
                         show=(pn == "hp" and wn == "December"))
                if allnk: emit("vol", variant=v, prob=pn, window=wn, app="ALL_distinct_players", players=float(np.mean([len(x) for x in allnk.values()])), show=(pn == "hp"))
    log("volume done")

def final():
    global W26, WDEC, GATES
    if STAGE == "smoke":      # pipeline check on two DEVELOPMENT months with dummy gates; no 2026-27 outcome is read
        W26, WDEC = "2026-01-01", "2026-02-01"
        GATES = {a: {s: {v: ["mkt<.50", "gap<0"] for v in VARS} for s in "OU"} for a in APPS}
        c, D, M = load(LY.months("2026-01", "2026-02"), "search")
    else:
        assert STAGE == "final" and GATES, "no pre-registered gates"
        c, D, M = load(LY.months("2026-10", "2026-12"), "test")
    hist = FN.q(c, f"SELECT DISTINCT app, prop FROM {FN.LEGS} WHERE game_date<'2026-07-01'")
    G = {v: gate_mask(M, D, v) for v in VARS}
    # p_mkt state of the input table
    rep = FN.q(c, "SELECT game_date d, app, name_key nk, prop, line, side, p_mkt pr FROM nba_research.x2_legs_repair_new")
    for x in ("line",): rep[x] = rep[x].astype(float).round(2)
    K = D[["d", "app", "nk", "prop", "line", "side", "p_mkt"]].copy(); K["line"] = K.line.astype(float).round(2)
    J = K.reset_index().merge(rep.drop_duplicates(["d", "app", "nk", "prop", "line", "side"]), on=["d", "app", "nk", "prop", "line", "side"], how="inner")
    old = J.p_mkt.astype(float).values; new = J.pr.astype(float).values
    differ = ~((np.abs(old - new) < .0005) | (np.isnan(old) & np.isnan(new)))
    emit("state", repair_rows_matched=len(J), differ=int(differ.sum()), differ_share=float(differ.mean()) if len(J) else 0, legs_total=len(D), dmax=D.d.max(), show=True)
    population(D, M, G); save(c)
    select_tests(D, M, G, selections(D, hist)); save(c)
    volume(D, G)
    # sensitivity: gate masks recomputed with the repair table's p_mkt (model scores unchanged)
    if differ.any():
        i = J["index"].values[differ]; pm = D.p_mkt.values.astype(float).copy(); pm[i] = new[differ]
        pbv = D.pb.values.astype(float); M2 = M.copy()
        M2["mkt<.50"] = pm < .50; M2["base_under_mkt-.03"] = pbv - pm <= -.03
        for v in VARS:
            g2 = gate_mask(M2, D, v)
            for app in APPS:
                am = (D.app == app).values & D.el.values & (D.ltype == "regular").values & (D.d >= (WDEC if app in NEWAPP else W26)).values
                for side in "UO":
                    s = am & (D.side == side).values
                    if not s.any(): continue
                    emit("sens_pmkt", variant=v, app=app, side=side, changed=int((g2[s] != G[v][s]).sum()), legs=int(s.sum()),
                         roi_kept=float(np.nanmean(D.ret.values[s & ~g2])), roi_kept_primary=float(np.nanmean(D.ret.values[s & ~G[v]])))
    save(c)

if __name__ == "__main__":
    signal.alarm(int(os.environ.get("MAX_MIN", "22")) * 60)
    catalogue() if STAGE == "catalogue" else final()
