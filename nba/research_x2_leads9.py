#!/usr/bin/env python3
"""X2 LEADS9: decisive test of the round-9 leads L1-L8. Research only, NBA. Reads only; writes only nba_research.x2_leads9_out.
Pre-registered (before any run of this script):
 - walk-forward: at each 2026-27 date pick the grid value (ON values only) with the best cumulative ROI on earlier 2026-27 dates; the first
   10 playing dates use the current set. Secondary: same, with the current set in the choice list.
 - plateau: >=70% of on-grid values beat the current set AND every immediate neighbour of the published value keeps >0 gain with mean >=50%.
 - family p: shuffle null, max studentised paired diff over all variants of the family (run-wide for match9 leads); L6: reality-check max-t.
 - ADOPT = walk-forward lo>0 and paired diff lo>0 and family p<.05 and plateau. PAPER = walk-forward ROI>0 and paired diff>0. Else DROP.
Run: nba-research-run.yml script=research_x2_leads9.py  env LEADS=match,sleeper,fliffw,gp,caps,betr,team (default all, one process each)."""
import json, math, os, subprocess, sys, time, warnings
import multiprocessing as mp
from itertools import combinations
import numpy as np
import pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
warnings.filterwarnings("ignore")
T0 = time.time()
TAB = "nba_research.x2_leads9_out"
NEW = "2026-10-01"
NOV = "2026-11-09"
WARM = 10
NPERM = int(os.environ.get("NPERM", "300"))
OUT = []
X = {}
def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='900s'")
    c.execute("SET max_parallel_workers_per_gather=0")
    return c
def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return round(v, 4) if math.isfinite(v) else None
    return v
def emit(lead, section, **r):
    OUT.append((lead, section, json.dumps(clean(r))))
    if section not in ("grid", "famtop"):
        print("R", lead, section, json.dumps(clean(r)), flush=True)
def save():
    c = conn()
    c.execute(f"CREATE TABLE IF NOT EXISTS {TAB} (lead text, section text, data jsonb)")
    for l in sorted({o[0] for o in OUT}):
        c.execute(f"DELETE FROM {TAB} WHERE lead=%s", (l,))
    with c.cursor() as cur, cur.copy(f"COPY {TAB} FROM STDIN") as cp:
        for row in OUT:
            cp.write_row(row)
    c.close()
    log("saved", len(OUT))
# ------------------------------------------------------------------ evaluation on (S,N,C,W) each G x days
def ratio(n, s):
    return float(n.sum() / s.sum()) if s.sum() > 0 else float("nan")
def ci_roi(Z, m, B=4000):
    s, n = Z[0].mean(0)[m], Z[1].mean(0)[m]
    on = s > 0
    s, n = s[on], n[on]
    if len(s) < 3:
        return dict(roi=None, lo=None, hi=None, days=int(len(s)))
    ix = np.random.default_rng(3).integers(0, len(s), (B, len(s)))
    b = n[ix].sum(1) / s[ix].sum(1)
    return dict(roi=ratio(n, s), lo=float(np.quantile(b, .025)), hi=float(np.quantile(b, .975)), days=int(len(s)), profit=float(n.sum()))
def paired(Z, B_, m, B=4000):
    a = [Z[0].mean(0)[m], Z[1].mean(0)[m]]
    b = [B_[0].mean(0)[m], B_[1].mean(0)[m]]
    on = (a[0] > 0) | (b[0] > 0)
    s1, n1, s0, n0 = a[0][on], a[1][on], b[0][on], b[1][on]
    if len(s1) < 3 or s1.sum() == 0 or s0.sum() == 0:
        return dict(diff=None, lo=None, hi=None)
    ix = np.random.default_rng(5).integers(0, len(s1), (B, len(s1)))
    d = n1[ix].sum(1) / np.maximum(s1[ix].sum(1), 1e-9) - n0[ix].sum(1) / np.maximum(s0[ix].sum(1), 1e-9)
    return dict(diff=ratio(n1, s1) - ratio(n0, s0), lo=float(np.quantile(d, .025)), hi=float(np.quantile(d, .975)),
                profit_diff=float(n1.sum() - n0.sum()))
def splits(days):
    d = np.array(days)
    new = d >= NEW
    pl = d[new]
    cut = pl[len(pl) // 2] if len(pl) else NEW
    P = [("26-27", new), ("h1", new & (d < cut)), ("h2", new & (d >= cut)), ("to Nov 8", new & (d < NOV)), ("from Nov 9", d >= NOV)]
    if (d < NEW).sum() > 20:
        P += [("dev", d < "2026-02-01"), ("val", (d >= "2026-02-01") & (d < NEW)), ("24-25", d < "2025-07-01"),
              ("25-26", (d >= "2025-07-01") & (d < NEW))]
    return P
def table(Z, base, days):
    out = {}
    for nm, m in splits(days):
        if m.any() and Z[0].mean(0)[m].sum() > 0:
            out[nm] = dict(**ci_roi(Z, m), paired=paired(Z, base, m))
    return out
def risk(Z, days, slate, m):
    import research_x2_slate7 as S7
    d = np.array(days)[m]
    one = np.array([slate.get(x, 0) <= 1 for x in d])
    r = S7.summarize(d, one, Z[0][:, m], Z[1][:, m], Z[2][:, m], Z[3][:, m])
    if not r:
        return {}
    return {k: r[k] for k in ("spd", "roi", "lo", "hi", "mdd", "boot_dd95", "l1", "l2", "lose_day", "drought", "bank", "days", "profit")}
def walk(base, grid, days, keys):
    """stitched arrays: each day takes the key with best cumulative ROI on earlier days; first WARM playing days = base."""
    W = [a.copy() for a in base]
    S = np.array([grid[k][0].mean(0) for k in keys]); N = np.array([grid[k][1].mean(0) for k in keys])
    new = np.array(days) >= NEW
    cs, cn = np.cumsum(S * new, 1), np.cumsum(N * new, 1)      # earlier 2026-27 dates only
    played, chosen = 0, []
    bs = base[0].mean(0)
    post = np.zeros(len(days), bool)
    for t, d in enumerate(days):
        if d < NEW or bs[t] <= 0 and S[:, t].sum() == 0:
            continue
        if played >= WARM:
            roi = cn[:, t - 1] / np.maximum(cs[:, t - 1], 1e-9)
            k = keys[int(np.argmax(roi))]
            for j in range(4):
                W[j][:, t] = grid[k][j][:, t]
            chosen.append(k); post[t] = True
        played += 1
    return W, chosen, post
def evaluate(lead, days, slate, base, grid, pub, order, nbrs=None, base_name="current set", famp=None, famnote=""):
    """base: arrays of the current set; grid: {key: arrays} on values; pub: published key; order: keys in grid order."""
    d26 = np.array(days) >= NEW
    rep = table(grid[pub], base, days)
    emit(lead, "repro", key=pub, base=base_name, table=rep, base_table={k: ci_roi(base, m) for k, m in splits(days)})
    for k in order:
        p = paired(grid[k], base, d26)
        emit(lead, "grid", key=k, **ci_roi(grid[k], d26), diff=p["diff"], dlo=p["lo"], dhi=p["hi"])
    diffs = {k: paired(grid[k], base, d26)["diff"] for k in order}
    nb = nbrs or (lambda k: [order[i] for i in (order.index(k) - 1, order.index(k) + 1) if 0 <= i < len(order)])
    nv = [diffs[k] for k in nb(pub)]
    share = float(np.mean([v > 0 for v in diffs.values() if v is not None]))
    plate = bool(share >= .7 and len(nv) and min(nv) > 0 and np.mean(nv) >= .5 * max(diffs[pub], 0))
    emit(lead, "plateau", share_pos=share, pub_diff=diffs[pub], neighbours={str(k): diffs[k] for k in nb(pub)},
         median=float(np.median([v for v in diffs.values() if v is not None])), min=min(diffs.values()), max=max(diffs.values()), n=len(diffs), plateau=plate)
    res = {}
    for tag, keys, g in (("wf", list(order), grid), ("wf_with_base", ["BASE"] + list(order), dict(grid, BASE=base))):
        W, chosen, post = walk(base, g, days, keys)
        cnt = pd.Series([str(c) for c in chosen]).value_counts().head(6).to_dict()
        emit(lead, tag, table=table(W, base, days), post_warmup=dict(**ci_roi(W, post), paired=paired(W, base, post)), chosen=cnt, last=str(chosen[-1]) if chosen else None)
        res[tag] = W
    for nm, Z in (("current", base), ("published", grid[pub]), ("walkforward", res["wf"])):
        emit(lead, "risk", which=nm, **risk(Z, days, slate, d26))
    wf = ci_roi(res["wf"], d26); pdw = paired(res["wf"], base, d26)
    if famp is not None:
        ok = wf["lo"] is not None and wf["lo"] > 0 and pdw["lo"] > 0 and famp < .05 and plate
        v = "ADOPT" if ok else ("PAPER-TRACK" if (wf["roi"] or 0) > 0 and (pdw["diff"] or 0) > 0 else "DROP")
        emit(lead, "verdict", wf_roi=wf["roi"], wf_lo=wf["lo"], wf_hi=wf["hi"], diff=pdw["diff"], dlo=pdw["lo"], dhi=pdw["hi"], family_p=famp,
             plateau=plate, verdict=v, note=famnote)
def s7run(pool, app, n, k, structure, slate, days, pair="random", G=20, std=False):
    import research_x2_slate7 as S7
    sd = S7.SetDef("x", n, k, structure, app, pair=pair)
    _, Z, _, _ = S7.run([("x", sd)], {"x": pool}, slate, G, days, std=std)
    z = Z["today"]
    return [z[c][0] for c in "SNCW"]
# ------------------------------------------------------------------ fast slip proxy: expected profit per slip over all valid k-combos
def facts(legs_app, st, mult):
    """per leg payout factor: win -> factor, loss -> 0, void/tie -> 1 (approximation used only for the shuffle null)."""
    st = np.asarray(st)
    a = np.where(st == "W", 1.0, np.where(st == "L", 0.0, np.nan))
    m = np.asarray(mult, float)
    if legs_app in ("sleeper", "fliff", "underdog"):
        a = a * m
    return np.where(np.isin(st, ["V", "T", "N"]), 1.0, np.nan_to_num(a))
BASEPAY = {("underdog", 2): 3.5, ("prizepicks", 3): 6.0, ("betr", 2): 3.0, ("sleeper", 2): 1.0, ("fliff", 2): 1.0}
class Proxy:
    def __init__(s, app, k, day, nd, a, team, game, N=10):
        s.app, s.k, s.day, s.nd, s.a, s.team, s.game, s.N = app, k, day, nd, a, team, game, N
        s.base = BASEPAY[(app, k)]
        s.combos = {}
    def daily(s, order_idx):
        """order_idx: selected row numbers, grouped by day. -> (weighted profit, weight) per day."""
        d = s.day[order_idx]
        cnt = np.bincount(d, minlength=s.nd)
        start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        width = int(cnt.max()) if len(d) else 0
        if width < s.k:
            return np.zeros(s.nd), np.zeros(s.nd)
        M = np.full((s.nd, width), -1)
        M[d, np.arange(len(d)) - start[d]] = order_idx
        if width not in s.combos:
            s.combos[width] = np.array(list(combinations(range(width), s.k)))
        C = s.combos[width]
        I = M[:, C]                                   # days x combos x k
        ok = (I >= 0).all(2)
        for i in range(s.k):
            for j in range(i + 1, s.k):
                ok &= (s.team[I[:, :, i]] != s.team[I[:, :, j]]) & (s.game[I[:, :, i]] != s.game[I[:, :, j]])
        pay = s.base * s.a[I].prod(2)
        prof = np.where(ok, pay - 1, 0).sum(1) / np.maximum(ok.sum(1), 1)
        w = np.where(ok.any(1), np.minimum(cnt, s.N) // s.k, 0)
        return prof * w, w.astype(float)
    def mask(s, sel):
        return s.daily(np.flatnonzero(sel))
def tstat(a, b):
    """studentised paired ROI difference from (profit, weight) day vectors."""
    (n1, s1), (n0, s0) = a, b
    if s1.sum() <= 0 or s0.sum() <= 0:
        return 0.0, 0.0
    r1, r0 = n1.sum() / s1.sum(), n0.sum() / s0.sum()
    e = (n1 - r1 * s1) / s1.sum() - (n0 - r0 * s0) / s0.sum()
    on = (s1 > 0) | (s0 > 0)
    nd = on.sum()
    se = math.sqrt((e[on] ** 2).sum() * nd / max(nd - 1, 1))
    return (float((r1 - r0) / se) if se > 1e-9 else 0.0), float(r1 - r0)
# ================================================================== L2 L3 L5a (match9 overlays on elected sets)
MATCH = {"L2": dict(pool="FL_pub", app="fliff", n=10, k=2, st="max", f="trk_chg_cs", pub="boost15", pair="random"),
         "L3": dict(pool="ANH", app="prizepicks", n=10, k=3, st="power", f="pt_Cut", pub="boost2", pair="random"),
         "L5a": dict(pool="UA_f21", app="underdog", n=10, k=2, st="standard", f="tm_out_rest", pub="demote", pair="random")}
PSHORT = {"FL_pub": "F10", "ANH": "PPA3", "UA_f21": "UV2", "SL_strict": "S1"}
PINFO = {"FL_pub": ("fliff", 2, "max"), "ANH": ("prizepicks", 3, "power"), "UA_f21": ("underdog", 2, "standard"), "SL_strict": ("sleeper", 2, "max")}
def m9_world():
    import research_x2_match9 as M9
    S7, SE = M9.S7, M9.SE
    c = SE.conn()
    c.execute("SET statement_timeout='900s'"); c.execute("SET max_parallel_workers_per_gather=0")
    L = M9.load_legs(c)
    gl = M9.load_logs(c)
    I = M9.load_injuries(c)
    A = M9.load_asof(c)
    pools7, slate, c7 = S7.load()
    dis = M9.q(c, S7.QUERIES["disc"][0] + " SELECT game_date d, name_key nk, prop, line::float8 line FROM t")
    c.close()
    if c7:
        c7.close()
    dis = set(zip(dis.d, dis.nk, dis["prop"], dis.line.astype(float).round(2)))
    L["disc"] = [(a, b, c_, round(e, 2)) in dis and ap == "prizepicks" for a, b, c_, e, ap in zip(L.d, L.nk, L["prop"], L.line, L.app)]
    at_ = gl[["pid", "d", "team", "opp"]].rename(columns={"team": "gteam", "opp": "gopp"})
    L = L.merge(at_, on=["pid", "d"], how="left")
    L["team"] = L.gteam.fillna(L.team); L["opp"] = L.gopp.fillna(L.opp)
    L = L.drop(columns=["gteam", "gopp"])
    L, fams, grp = M9.make_features(L, gl, M9.team_games(gl), I, A)
    feats = [f for f in fams if L[f].notna().sum() > 2000 and L[f].nunique() > 1]
    binary = {f for f in feats if fams[f] in (2, 3)}
    feats = [f for f in feats if f not in binary or L[f].sum() >= 200]
    return M9, L, feats, binary, fams, pools7, slate
def m9_pool(M9, L, pools7, name, app):
    spec = M9.make_pools(L, {name: (pools7[name], app)})["SET|" + name]
    rows = [r for r in spec[0] if r[0] >= NEW]
    p = M9.pool_arrays(L, "SET|" + name, (rows, app))
    teams = pd.factorize(pd.Series([r[2].team for r in rows]))[0]
    games = pd.factorize(pd.Series([r[2].d + r[2].game for r in rows]))[0]
    a = facts(app, [r[2].st for r in rows], [r[2].m for r in rows])
    app_, k, st = PINFO[name]
    p.update(rows=rows, P=Proxy(app, k, p["day"], p["nd"], a, teams, games))
    return p
def feature_vec(p, L, f):
    idx = p["idx"]
    return np.where(idx >= 0, L[f].values[np.where(idx >= 0, idx, 0)].astype(float), np.nan)
def overlay_pool(M9, p, x, binary, vn):
    """match9 variant_pool with any weight: boost<w> (continuous) or demote<w> / prefer<w> / veto (binary)."""
    rows = p["rows"]
    sp = M9.splits_for(p["days"][p["day"]], np.isfinite(x), True)
    sp0 = sp[0]
    have = np.isfinite(x)
    base = x[have & sp0]
    keep = np.ones(len(rows), bool)
    if vn == "veto":
        keep = ~(have & (x == 1)); score = -p["pos"].astype(float)
    elif binary:
        w = float(vn.lstrip("demoteprf")) * (-1 if vn.startswith("demote") else 1)
        score = -p["pos"] + w * (x == 1)
    else:
        z = np.where(have, np.clip((x - base.mean()) / (base.std() or 1), -3, 3), 0.0)
        score = -p["pos"] + float(vn[5:]) * z
    out = {}
    for i in np.lexsort((-score, p["day"])):
        if keep[i]:
            out.setdefault(rows[i][0], []).append(rows[i][2])
    return out
def _null_job(seed):
    """one shuffle: max t over every feature x variant, per pool."""
    M9, L, P, feats, binary = X["M9"], X["L"], X["P"], X["feats"], X["binary"]
    out = {}
    for name, p in P.items():
        rng = np.random.default_rng([91, seed + 1])
        order = np.lexsort((rng.random(len(p["day"])), p["day"])) if seed >= 0 else None
        bsel = M9.take(p, N=10)
        b = p["P"].mask(bsel)
        best, top, pubt = -9e9, [], {}
        for f in feats:
            x = X["V"][name][f]
            if x is None:
                continue
            if order is not None:
                x = x[order]
            sp = M9.splits_for(p["days"][p["day"]], np.isfinite(x), True)
            if sp is None or (f in binary and (x == 1).sum() < 20):
                continue
            for vn, sel in M9.variants(p, x, f in binary, sp[0], 10):
                if (sel & ~bsel).sum() < 10:
                    continue
                t, d = tstat(p["P"].mask(sel), b)
                best = max(best, t)
                if seed < 0:
                    top.append((t, d, f, vn))
                for lead, s in MATCH.items():
                    if s["pool"] == name and s["f"] == f and s["pub"] == vn:
                        pubt[lead] = (t, d)
        out[name] = (best, sorted(top, reverse=True)[:5], pubt, len(top))
    return out
def lead_match():
    M9, L, feats, binary, fams, pools7, slate = m9_world()
    log("world", len(L), len(feats))
    P = {n: m9_pool(M9, L, pools7, n, a) for n, a in (("FL_pub", "fliff"), ("ANH", "prizepicks"), ("UA_f21", "underdog"), ("SL_strict", "sleeper"))}
    V = {n: {} for n in P}
    for n, p in P.items():
        for f in feats:
            x = feature_vec(p, L, f)
            V[n][f] = x if np.isfinite(x).sum() > 50 and np.nanstd(x) > 1e-12 else None
    X.update(M9=M9, L=L, P=P, feats=feats, binary=binary, V=V)
    obs = _null_job(-1)
    with mp.get_context("fork").Pool(min(4, os.cpu_count() or 2)) as pool:
        null = pool.map(_null_job, range(NPERM), chunksize=2)
    log("null done")
    runmax = np.array([max(r[n][0] for n in P) for r in null])
    for lead, s in MATCH.items():
        n = s["pool"]
        t, d = obs[n][2].get(lead, (None, None))
        pm = np.array([r[n][0] for r in null])
        single = np.array([r[n][2].get(lead, (0, 0))[1] for r in null])
        p_pool = float((1 + (pm >= t).sum()) / (1 + len(pm)))
        p_run = float((1 + (runmax >= t).sum()) / (1 + len(runmax)))
        emit(lead, "null", obs_t=t, obs_diff_proxy=d, variants_pool=obs[n][3], variants_run=sum(obs[m][3] for m in P), perms=len(pm), p_pool=p_pool,
             p_run=p_run, null_max_t_median=float(np.median(pm)), null_max_t_p95=float(np.quantile(pm, .95)),
             placebo_random_feature_share_ge=float((single >= d).mean()), placebo_median_diff=float(np.median(single)), famtop=[[r[0], r[1], r[2], r[3]] for r in obs[n][1]])
        app, k, st = PINFO[n]
        days = sorted(pools7[n])
        base = s7run(pools7[n], app, s["n"], s["k"], s["st"], slate, days)
        p = P[n]
        full = m9_pool_full(M9, L, pools7, n, app)
        x = feature_vec(p, L, s["f"])
        bin_ = s["f"] in binary
        keys = [f"demote{w}" for w in (1, 2, 4, 6, 8, 12, 20, 40, 100)] + ["veto"] if bin_ else [f"boost{w}" for w in (.5, 1, 2, 3, 5, 8, 10, 15, 20, 30, 50)]
        pubkey = "demote8" if bin_ else s["pub"]
        grid = {}
        for key in keys:
            vp = overlay_pool(M9, p, x, bin_, key)
            merged = {d_: v for d_, v in pools7[n].items() if d_ < NEW}
            merged.update(vp)
            for d_ in days:
                merged.setdefault(d_, [])
            grid[key] = s7run(merged, app, s["n"], s["k"], s["st"], slate, days)
        # 2024-26 for features that exist there (dev / validation)
        if (L[s["f"]][L.d < NEW] > 0).any() and bin_:
            xf = feature_vec(full, L, s["f"])
            vp = overlay_full(full, xf, -8.0)
            for d_ in days:
                vp.setdefault(d_, [])
            Zh = s7run(vp, app, s["n"], s["k"], s["st"], slate, days)
            emit(lead, "history", table=table(Zh, base, days))
        famp = p_run
        evaluate(lead, days, slate, base, grid, pubkey, keys, base_name=PSHORT[n], famp=famp, famnote=f"run-wide {sum(obs[m][3] for m in P)} variants")
        for n2, a2 in (("FL_pub", "fliff"), ("ANH", "prizepicks"), ("UA_f21", "underdog"), ("SL_strict", "sleeper")):
            if n2 == n:
                continue
            x2 = V[n2].get(s["f"])
            if x2 is None:
                continue
            app2, k2, st2 = PINFO[n2]
            days2 = sorted(d_ for d_ in pools7[n2] if d_ >= NEW)
            b2 = s7run({d_: pools7[n2][d_] for d_ in days2}, app2, 10, k2, st2, slate, days2)
            vp = overlay_pool(M9, P[n2], x2, bin_, pubkey)
            for d_ in days2:
                vp.setdefault(d_, [])
            z = s7run(vp, app2, 10, k2, st2, slate, days2)
            emit(lead, "placebo_app", on=PSHORT[n2], **ci_roi(z, np.ones(len(days2), bool)), paired=paired(z, b2, np.ones(len(days2), bool)))
        save()
        log(lead, "done")
def m9_pool_full(M9, L, pools7, name, app):
    spec = M9.make_pools(L, {name: (pools7[name], app)})["SET|" + name]
    p = M9.pool_arrays(L, "SET|" + name, spec)
    p["rows"] = spec[0]
    return p
def overlay_full(p, x, w):
    score = -p["pos"] + w * (x == 1)
    out = {}
    for i in np.lexsort((-score, p["day"])):
        out.setdefault(p["rows"][i][0], []).append(p["rows"][i][2])
    return out
# ================================================================== L1 Sleeper blend + floor
WS = (0, .25, .4, .5, .6, .75, 1.0)
FLS = (0.0, .40, .425, .45, .475, .50, .525, .55)
def lead_sleeper():
    import research_x2_meta9 as MT
    import research_x2_final as Fin
    FV = MT.FV
    FV.lib()
    orig = pd.period_range
    pd.period_range = lambda a, b, freq=None: orig("2026-10", b, freq=freq)
    L, slate, disc = MT.load()
    pd.period_range = orig
    D, _ = MT.features(L, slate, disc)
    c = Fin.conn()
    pub = Fin.q(c, "SELECT d, app, name_key, prop, line, side::text side, rk FROM nba_research.x2_fs_picks WHERE variant='A_pub' AND app IN ('sleeper','fliff')")
    pub["d"] = pub.d.astype(str).str[:10]
    pw, m, cc = D.pw.values.astype(float), D.m.values.astype(float), D.c.values.astype(float)
    pb = np.where(np.isfinite(D.p_base.values.astype(float)), D.p_base.values.astype(float), pw)
    r = m / cc
    key = D[["d", "nk", "prop", "line", "side"]].assign(l2=lambda t: t.line.astype(float).round(2), i=np.arange(len(D)), A=D.A.values)
    def pool_of(a, sides):
        app = MT.APPS[a][0]
        P = D[(D.A == a) & D.side.isin(list(sides))]
        pubv = np.full(len(D), np.nan)
        pp = pub[pub.app == app]
        if len(pp):
            j = key[(key.A == a) & key.side.isin(list(sides))].merge(pp.assign(l2=pp.line.astype(float).round(2))[["d", "name_key", "prop", "l2", "side", "rk"]],
                                                                     left_on=["d", "nk", "prop", "l2", "side"], right_on=["d", "name_key", "prop", "l2", "side"])
            pubv[j.i.values] = 1000 - j.rk.values
            P = P[P.d.isin(set(D.d.values[j.i.values]))]
        T = P.assign(rid=np.arange(len(P)))
        code, mm, less = FV.arrays(T)
        return app, P, pubv, T, code, mm, less, sorted(P.d.unique())
    def run(W, v, k=2, st="max", G=20):
        app, P, pubv, T, code, mm, less, days = W
        pool = FV.make_pool(T, v[P.index.values], days, slate)
        g, d, legs = FV.build(pool, 10, k, 1, G, 0)
        ret = FV.pay(app, st, code[legs], mm[legs], less[legs])
        nd, stake = len(days), FV.STAKE[app]
        ix = g.astype(np.int64) * nd + d
        f = lambda w: np.bincount(ix, w, G * nd).reshape(G, nd)
        return [f(np.full(len(ix), float(stake))), f(stake * (ret - 1)), f(np.ones(len(ix))), f((ret > 1 + 1e-9).astype(float))]
    def vec(w, fl):
        v = ((1 - w) * pw + w * pb) * r
        return np.where(pw >= fl, v, np.nan)
    Wsl = pool_of("SL", "U")
    days = Wsl[-1]
    base = run(Wsl, Wsl[2])
    order = [(w, fl) for w in WS for fl in FLS]
    grid = {f"w{w}_f{fl}": run(Wsl, vec(w, fl)) for w, fl in order}
    keys = list(grid)
    def nbrs(k):
        w, fl = (float(x[1:]) for x in k.split("_"))
        i, j = WS.index(w), FLS.index(fl)
        return [f"w{WS[a]}_f{FLS[b]}" for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < len(WS) and 0 <= b < len(FLS)]
    # shuffle null: outcomes permuted within day x multiplier quintile (keeps payout/probability link, removes model skill)
    app, P, pubv, T, code, mm, less, _ = Wsl
    S = {}
    for w in (0, .25, .5, .75, 1):
        for al in (0, .25, .5, .75, 1, 1.5):
            if (w, al) != (0, 1):
                S[f"g_w{w}_a{al}"] = ((1 - w) * pw + w * pb) * r ** al
    for w in (0, .5):
        v = ((1 - w) * pw + w * pb) * r
        for cap in (1.75, 2.0, 2.5):
            S[f"cap{cap}_w{w}"] = np.where(m <= cap, v, np.nan)
        for fl in (.45, .5, .55):
            S[f"floor{fl}_w{w}"] = np.where(pw >= fl, v, np.nan)
    S["base_value"] = pw * r
    for nm, col in (("anc", "anc"), ("mkt", "pk")):
        q = D[col].values.astype(float)
        S["blend_" + nm] = (pw + np.where(np.isfinite(q), q, pw)) / 2 * r
    for w, fl in order:
        S.setdefault(f"w{w}_f{fl}", vec(w, fl))
    PL = P.reset_index(drop=True)
    day = pd.factorize(PL.d, sort=True)[0]
    st = np.where(PL.status.values == "W", "W", np.where(PL.status.values == "L", "L", "V"))
    teams = pd.factorize(PL.team.astype(str))[0]
    games = pd.factorize(PL.d + PL.game.astype(str))[0]
    mult = PL.m.values.astype(float)
    q5 = pd.qcut(pd.Series(mult).rank(method="first"), 5, labels=False).values
    def top(v):
        o = np.lexsort((-np.nan_to_num(v, nan=-1e18), day))
        ok = np.isfinite(v[o])
        o = o[ok]
        o = o[~pd.DataFrame({"d": day[o], "n": PL.nk.values[o]}).duplicated().values]
        rank = pd.Series(day[o]).groupby(day[o]).cumcount().values
        return o[rank < 10]
    sels = {k: top(v[P.index.values]) for k, v in S.items()}
    bsel = top(pubv[P.index.values])
    cell = day * 5 + q5
    base_o = np.lexsort((np.arange(len(cell)), cell))
    def stats(status):
        px = Proxy("sleeper", 2, day, int(day.max()) + 1, facts("sleeper", status, mult), teams, games)
        b = px.daily(bsel)
        return {k: tstat(px.daily(s), b) for k, s in sels.items()}
    obs = stats(st)
    rng = np.random.default_rng(23)
    mx, single = [], []
    for i in range(NPERM):
        o = np.lexsort((rng.random(len(cell)), cell))
        ss = st.copy(); ss[base_o] = st[o]
        r_ = stats(ss)
        mx.append(max(t for t, _ in r_.values())); single.append(r_["w0.5_f0.45"][1])
    t, d = obs["w0.5_f0.45"]
    famp = float((1 + (np.array(mx) >= t).sum()) / (1 + len(mx)))
    emit("L1", "null", obs_t=t, obs_diff_proxy=d, variants=len(S), perms=len(mx), p_family=famp, null_max_t_median=float(np.median(mx)),
         null_max_t_p95=float(np.quantile(mx, .95)), placebo_random_feature_share_ge=float((np.array(single) >= d).mean()),
         famtop=sorted([[v[0], v[1], k] for k, v in obs.items()], reverse=True)[:6])
    evaluate("L1", days, slate, base, grid, "w0.5_f0.45", keys, nbrs=nbrs, base_name="published S1 list", famp=famp, famnote=f"{len(S)} scores")
    for a, sides, k, st_ in (("FL", "U", 2, "max"), ("UD", "U", 2, "std"), ("SL", "UO", 2, "max")):
        W = pool_of(a, sides)
        ref = W[2] if np.isfinite(W[2]).any() else pw * r
        b = run(W, ref, k, st_)
        z = run(W, vec(.5, .45), k, st_)
        mk = np.ones(len(W[-1]), bool)
        emit("L1", "placebo_app", on=a + " " + sides, **ci_roi(z, mk), paired=paired(z, b, mk))
    for k_, st_ in ((3, "max"), (4, "max"), (5, "max"), (6, "max"), (3, "flex"), (4, "flex"), (5, "flex"), (6, "flex")):
        b = run(Wsl, Wsl[2], k_, st_); z = run(Wsl, vec(.5, .45), k_, st_)
        mk = np.ones(len(days), bool)
        emit("L1", "structure", k=k_, st=st_, **ci_roi(z, mk), paired=paired(z, b, mk))
# ================================================================== L4 width filter (Fliff favourites), L5b games-played reorder (UV)
FEATS_SQL = ("SELECT game_date::text d, name_key nk, prop, line::float8 line, side::text side, gp::float8 gp, n_books::float8 nb, sd10::float8 sd10, "
             "mean10::float8 mean10, min5::float8 min5, min10::float8 min10, hr10::float8 hr10, hr_season::float8 hrs, rest_days::float8 rest, spread::float8 spread, "
             "total::float8 total, p_mkt::float8 pmkt, p_dk::float8 pdk, p_fd::float8 pfd, p_pin::float8 ppin, p_mgm::float8 pmgm FROM nba_research.x2_legs "
             "WHERE app='{app}' AND game_date BETWEEN '{a}' AND '{b}' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND line>0 AND side IN ('U','O')")
def qdf(c, sql):
    with c.cursor() as cur:
        cur.execute(sql)
        return pd.DataFrame(cur.fetchall(), columns=[x.name for x in cur.description])
def monthly(a, b):
    for m in pd.period_range(a[:7], b[:7], freq="M"):
        x, y = str(m.start_time.date()), min(str(m.end_time.date()), b)
        if not ("2026-07-01" <= x < "2026-10-01"):
            yield x, y
def widths(c, a, b):
    import research_x2_idea9a as I9
    books = ",".join(f"'{x}'" for x in I9.BOOKS); mks = ",".join(f"'{x}'" for x in I9.MK)
    out = []
    for x, y in monthly(a, b):
        out.append(qdf(c, f"""WITH r AS (SELECT game_date, bookmaker, market_key, player, line,
              max(CASE WHEN lower(side)='over' THEN CASE WHEN price<0 THEN (-price)::float8/(-price+100) ELSE 100.0/(price+100) END END) o,
              max(CASE WHEN lower(side)='under' THEN CASE WHEN price<0 THEN (-price)::float8/(-price+100) ELSE 100.0/(price+100) END END) u
            FROM nba_market.board_snapshots WHERE game_date BETWEEN '{x}' AND '{y}' AND snapshot_label='window'
              AND bookmaker IN ({books}) AND market_key IN ({mks}) AND price IS NOT NULL AND line IS NOT NULL GROUP BY 1,2,3,4,5),
          m AS (SELECT DISTINCT ON (game_date, bookmaker, market_key, player) game_date, bookmaker, market_key, player, line, o+u-1 AS vig
            FROM r WHERE o IS NOT NULL AND u IS NOT NULL ORDER BY game_date, bookmaker, market_key, player, abs(o-u), line)
          SELECT game_date::text d, market_key mk, nba_ref.norm_name(player) nk, percentile_cont(0.5) WITHIN GROUP (ORDER BY vig) width,
                 max(line)-min(line) lrange FROM m GROUP BY 1,2,3"""))
    W = pd.concat(out, ignore_index=True)
    W["prop"] = W.mk.map(I9.MK)
    return W.drop(columns="mk").drop_duplicates(["d", "nk", "prop"])
def pool_features(c, app, pool, depth, a, end):
    F = pd.concat([qdf(c, FEATS_SQL.format(app=app, a=x, b=y)) for x, y in monthly(a, end)], ignore_index=True)
    F["l2"] = F.line.astype(float).round(2)
    W = widths(c, max(a, NEW), end)
    F = F.merge(W, on=["d", "nk", "prop"], how="left")
    bk = F[["pdk", "pfd", "ppin", "pmgm"]].astype(float).values
    F["disp"] = np.where(np.isfinite(bk).sum(1) >= 2, np.nanstd(bk, 1), np.nan)
    F["cv"] = F.sd10.astype(float) / (F.mean10.astype(float) + .5)
    F["minsw"] = (F.min5.astype(float) - F.min10.astype(float)).abs() / (F.min10.astype(float) + 1)
    K = F.drop_duplicates(["d", "nk", "prop", "l2", "side"]).set_index(["d", "nk", "prop", "l2", "side"])
    rows = [(d, i, l) for d in sorted(pool) for i, l in enumerate(pool[d][:depth])]
    R = K.reindex(pd.MultiIndex.from_tuples([(d, l.nk, l.prop, round(l.line, 2), l.side) for d, _, l in rows])).reset_index(drop=True)
    return rows, R.astype({c_: float for c_ in R.columns if R[c_].dtype == object}, errors="ignore"), F
FAMF = ["width", "nb", "gp", "cv", "minsw", "disp", "pmkt", "rest", "total", "spread", "hr10", "hrs", "mean10", "lrange", "sd10", "min10"]
def fam_variants(x, pos, ref):
    """selection order variants of one feature: ('f', op) -> (keep, sortkey). ref = rows used for quantiles / z."""
    have = np.isfinite(x)
    v = x[have & ref]
    if len(v) < 50 or v.std() < 1e-12:
        return
    z = np.where(have, np.clip((x - v.mean()) / v.std(), -3, 3), 0.0)
    for q in (.25, .33, .5, .67, .75):
        t = np.quantile(v, q)
        yield f"keep_le_q{q}", ~(have & (x > t)), pos.astype(float)
        yield f"keep_ge_q{q}", ~(have & (x < t)), pos.astype(float)
    for lam in (1, 2, 4, 8, 16):
        yield f"reorder+{lam}", None, pos + lam * z
        yield f"reorder-{lam}", None, pos - lam * z
def pool_null(rows, R, app, N, k, pubfn, perms):
    """family shuffle null on the proxy; pubfn(x_by_feature, pos) -> (keep, key) of the published variant."""
    new = np.array([r[0] >= NEW for r in rows])
    rows2 = [r for r, m_ in zip(rows, new) if m_]
    R2 = R[new].reset_index(drop=True)
    days, day = np.unique([r[0] for r in rows2], return_inverse=True)
    pos = np.array([r[1] for r in rows2])
    teams = pd.factorize(pd.Series([r[2].team for r in rows2]))[0]
    games = pd.factorize(pd.Series([r[0] + r[2].game for r in rows2]))[0]
    px = Proxy(app, k, day, len(days), facts(app, [r[2].st for r in rows2], [r[2].m for r in rows2]), teams, games, N)
    ref = np.array([r[0] for r in rows2]) < days[len(days) // 2]
    def sel(keep, key):
        o = np.lexsort((key, day))
        if keep is not None:
            o = o[keep[o]]
        cnt = np.bincount(day[o], minlength=len(days))
        start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        return o[np.arange(len(o)) - start[day[o]] < N]
    b = px.daily(sel(None, pos.astype(float)))
    base_x = {f: R2[f].values.astype(float) for f in FAMF if f in R2}
    rng = np.random.default_rng(41)
    def one(perm):
        best, top = -9e9, []
        for f, x in base_x.items():
            xx = x[perm] if perm is not None else x
            for op, keep, key in fam_variants(xx, pos, ref):
                t, d = tstat(px.daily(sel(keep, key)), b)
                best = max(best, t); top.append((t, d, f, op))
        keep, key = pubfn({f: (x[perm] if perm is not None else x) for f, x in base_x.items()}, pos, ref)
        return best, sorted(top, reverse=True)[:5], tstat(px.daily(sel(keep, key)), b), len(top)
    obs = one(None)
    mx, single = [], []
    for _ in range(perms):
        r = one(np.lexsort((rng.random(len(day)), day)))
        mx.append(r[0]); single.append(r[2][1])
    mx, single = np.array(mx), np.array(single)
    t, d = obs[2]
    return dict(obs_t=t, obs_diff_proxy=d, variants=obs[3], perms=perms, p_family=float((1 + (mx >= t).sum()) / (1 + perms)),
                null_max_t_median=float(np.median(mx)), null_max_t_p95=float(np.quantile(mx, .95)),
                placebo_random_feature_share_ge=float((single >= d).mean()), famtop=obs[1])
def c9_world():
    import research_x2_close9 as C9
    C9.load_all()
    return C9, C9.DATA["pools"], C9.DATA["slate"], C9.DATA["days"]
def lead_fliffw():
    C9, pools, slate, days = c9_world()
    D = C9.S8.sets()
    sd = D["F3"]
    pool = pools[sd.pool]
    N, k = sd.n, sd.k
    log("F3", sd.pool, N, k, sd.structure, sd.pair)
    c = conn()
    rows, R, F = pool_features(c, "fliff", pool, 2 * N, NEW, C9.S8.END)
    c.close()
    days26 = [d for d in days if d >= NEW and d in pool]
    base = s7run({d: pool[d] for d in days26}, "fliff", N, k, sd.structure, slate, days26, pair=sd.pair)
    wid = R.width.values.astype(float)
    ref = {p: (g.d.values, g.width.values.astype(float)) for p, g in F.groupby("prop")}
    def pct(refdays, i):
        d, _, l = rows[i]
        if l.prop not in ref or not np.isfinite(wid[i]):
            return np.nan
        dd, ww = ref[l.prop]
        v = ww[refdays(dd, d) & np.isfinite(ww)]
        if len(v) < 60:
            return np.nan
        return ((v < wid[i]).sum() + (v <= wid[i]).sum()) / 2 / len(v)
    wr_src = np.array([pct(lambda dd, d: dd <= "2026-11-23", i) for i in range(len(rows))])
    wr_wf = np.array([pct(lambda dd, d: dd < d, i) for i in range(len(rows))])
    def filt(wr, q):
        out = {d: [] for d in days26}
        for i, (d, _, l) in enumerate(rows):
            if d in out and not (wr[i] > q):
                out[d].append(l)
        for d in days26:
            out[d] += pool[d][2 * N:]
        return out
    qs = (.2, .25, .33, .4, .5, .6, .67, .75, .85)
    grid = {f"q{q}": s7run(filt(wr_wf, q), "fliff", N, k, sd.structure, slate, days26, pair=sd.pair) for q in qs}
    repro = s7run(filt(wr_src, .5), "fliff", N, k, sd.structure, slate, days26, pair=sd.pair)
    emit("L4", "source_repro", note="percentile on days to 11-23 as idea9a", table=table(repro, base, days26),
         width_cover=float(np.isfinite(wid).mean()))
    def pubfn(xs, pos, refm):
        w = xs["width"]
        v = w[np.isfinite(w) & refm]
        t = np.quantile(v, .5)
        return ~(np.isfinite(w) & (w > t)), pos.astype(float)
    nl = pool_null(rows, R, "fliff", N, k, pubfn, NPERM)
    emit("L4", "null", **nl)
    evaluate("L4", days26, slate, base, grid, "q0.5", list(grid), base_name="Fliff favourites", famp=nl["p_family"], famnote=f"{nl['variants']} variants")
    for st_, k_ in [("max", x) for x in (3, 4, 5, 6)]:
        b = s7run({d: pool[d] for d in days26}, "fliff", N, k_, st_, slate, days26, pair=sd.pair)
        z = s7run(filt(wr_wf, .5), "fliff", N, k_, st_, slate, days26, pair=sd.pair)
        mk_ = np.ones(len(days26), bool)
        emit("L4", "structure", k=k_, st=st_, **ci_roi(z, mk_), paired=paired(z, b, mk_))
    # placebo: same rule on the other Fliff list and on UV
    for nm, app in (("F2", "fliff"), ("UV2", "underdog")):
        s2 = D[nm]; pl = pools[s2.pool]
        c = conn(); rows2, R2, F2 = pool_features(c, app, {d: pl[d] for d in pl if d >= NEW}, 2 * s2.n, NEW, C9.S8.END); c.close()
        w2 = R2.width.values.astype(float)
        dd2 = [d for d in days26 if d in pl]
        ref2 = {p: (g.d.values, g.width.values.astype(float)) for p, g in F2.groupby("prop")}
        out = {d: [] for d in dd2}
        for i, (d, _, l) in enumerate(rows2):
            if d not in out:
                continue
            v = ref2.get(l.prop, (np.array([]), np.array([])))
            v = v[1][(v[0] < d) & np.isfinite(v[1])] if len(v[0]) else v[1]
            if len(v) >= 60 and np.isfinite(w2[i]) and ((v < w2[i]).sum() + (v <= w2[i]).sum()) / 2 / len(v) > .5:
                continue
            out[d].append(l)
        for d in dd2:
            out[d] += pl[d][2 * s2.n:]
        b = s7run({d: pl[d] for d in dd2}, app, s2.n, s2.k, s2.structure, slate, dd2, pair=s2.pair)
        z = s7run(out, app, s2.n, s2.k, s2.structure, slate, dd2, pair=s2.pair)
        mk_ = np.ones(len(dd2), bool)
        emit("L4", "placebo_app", on=nm, **ci_roi(z, mk_), paired=paired(z, b, mk_))
def lead_gp():
    C9, pools, slate, days = c9_world()
    D = C9.S8.sets()
    sd = D["UV2"]
    pool = pools[sd.pool]
    N, k = sd.n, sd.k
    days = [d for d in days if d in pool]
    c = conn()
    rows, R, F = pool_features(c, "underdog", pool, 60, "2024-10-01", C9.S8.END)
    c.close()
    base = s7run(pool, "underdog", N, k, sd.structure, slate, days)
    gp = R.gp.values.astype(float)
    y = 1 / np.sqrt(gp + 1)
    dv = np.array([r[0] <= "2026-01-31" for r in rows]) & np.isfinite(y)
    med, mu, s_ = np.median(y[dv]), y[dv].mean(), y[dv].std() + 1e-9
    z = np.clip((np.where(np.isfinite(y), y, med) - mu) / s_, -3, 3)
    def reorder(lam):
        by = {}
        for i, (d, r, l) in enumerate(rows):
            by.setdefault(d, []).append((r + lam * z[i], r, l))
        return {d: [l for _, _, l in sorted(v, key=lambda t: (t[0], t[1]))] + pool[d][60:] for d, v in by.items()}
    lams = (1, 2, 4, 6, 8, 12, 16, 24, 32)
    grid = {f"gp{l_}": s7run(reorder(l_), "underdog", N, k, sd.structure, slate, days) for l_ in lams}
    def pubfn(xs, pos, refm):
        g = 1 / np.sqrt(xs["gp"] + 1)
        v = g[np.isfinite(g) & refm]
        zz = np.clip((np.where(np.isfinite(g), g, np.median(v)) - v.mean()) / (v.std() + 1e-9), -3, 3)
        return None, pos + 8 * zz
    nl = pool_null(rows, R, "underdog", N, k, pubfn, NPERM)
    emit("L5b", "null", **nl)
    evaluate("L5b", days, slate, base, grid, "gp8", list(grid), base_name="UV 2-pick", famp=nl["p_family"], famnote=f"{nl['variants']} variants")
    # placebo: same reorder on Fliff top10 and Sleeper S1
    for nm, app in (("F2", "fliff"), ("S1", "sleeper")):
        s2 = D[nm]; pl = {d: v for d, v in pools[s2.pool].items() if d >= NEW}
        c = conn(); rows2, R2, _ = pool_features(c, app, pl, 60, NEW, C9.S8.END); c.close()
        g2 = 1 / np.sqrt(R2.gp.values.astype(float) + 1)
        zz = np.clip((np.where(np.isfinite(g2), g2, med) - mu) / s_, -3, 3)
        by = {}
        for i, (d, r, l) in enumerate(rows2):
            by.setdefault(d, []).append((r + 8 * zz[i], r, l))
        out = {d: [l for _, _, l in sorted(v, key=lambda t: (t[0], t[1]))] for d, v in by.items()}
        dd2 = sorted(pl)
        b = s7run(pl, app, s2.n, s2.k, s2.structure, slate, dd2); zz_ = s7run(out, app, s2.n, s2.k, s2.structure, slate, dd2)
        mk_ = np.ones(len(dd2), bool)
        emit("L5b", "placebo_app", on=nm, **ci_roi(zz_, mk_), paired=paired(zz_, b, mk_))
# ================================================================== L6 game cap
CAPG = (.40, .45, .50, .55, .60, .70, .85)
def lead_caps():
    C9, pools, slate, days = c9_world()
    G = 30
    variants = [(n, kw) for n, kw in C9.CAPS if n != "base: per-set 34%"] + [(f"per-set {int(v*100)}%", dict(val=v)) for v in (.40, .45, .55, .60, .70, .85)]
    def arrays(label, kw):
        sl = C9.collect(C9.ports()[label], kw.pop("pools", pools), G, days, **kw)
        Xs = C9.Slips(sl, [n for n, _ in C9.ports()[label]], G, days)
        return [a.sum(0) for a in Xs.mats()]
    BASE, VAR = {}, {}
    for label in C9.OPTS:
        BASE[label] = arrays(label, {})
        for n, kw in variants:
            VAR[(label, n)] = arrays(label, dict(kw))
        log("caps", label)
    d26 = np.array(days) >= NEW
    # reality check: max studentised paired diff over all option x cap variants, centred day bootstrap
    idx = np.flatnonzero(d26)
    vecs = {}
    for key, Z in VAR.items():
        B_ = BASE[key[0]]
        a, b = (Z[1].mean(0)[idx], Z[0].mean(0)[idx]), (B_[1].mean(0)[idx], B_[0].mean(0)[idx])
        r1, r0 = a[0].sum() / a[1].sum(), b[0].sum() / b[1].sum()
        e = (a[0] - r1 * a[1]) / a[1].sum() - (b[0] - r0 * b[1]) / b[1].sum()
        se = math.sqrt((e ** 2).sum() * len(e) / (len(e) - 1))
        vecs[key] = (e, se, (r1 - r0))
    E = np.array([v[0] / v[1] for v in vecs.values() if v[1] > 1e-9])
    rng = np.random.default_rng(9)
    mx = np.array([(E[:, rng.integers(0, E.shape[1], E.shape[1])].sum(1)).max() for _ in range(3000)])
    for label in ("CORE", "CORE+", "PREF"):
        e, se, d = vecs[(label, "per-set 50%")]
        famp = float((1 + (mx >= d / se).sum()) / (1 + len(mx)))
        grid = {f"cap{int(v*100)}": VAR[(label, f"per-set {int(v*100)}%")] for v in CAPG}
        lead = "L6 " + label
        emit(lead, "null", obs_t=d / se, variants=len(E), p_family=famp, null_max_t_p95=float(np.quantile(mx, .95)))
        evaluate(lead, days, slate, BASE[label], grid, "cap50", list(grid), base_name=label + " cap 34%", famp=famp, famnote=f"{len(E)} option x cap variants")
# ================================================================== L7 Betr leg leads as slips
def lead_betr():
    M9, L, feats, binary, fams, pools7, slate = m9_world()
    import research_x2_slate7 as S7
    A = L[(L.app == "betr") & L.pw.notna()].copy()
    A["team"] = A.team.fillna("?").astype(str)
    A["game"] = A.game.where(A.game.map(lambda g: isinstance(g, str) and g != ""), "solo~" + A.team)
    for d in A.d.unique():
        slate.setdefault(d, int(A[A.d == d].game.nunique()))
    def pool_of(B_, col=None, w=0.0, both=False):
        B_ = B_.sort_values(["d", "pw", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
        B_ = B_.groupby("d", sort=False).head(40)
        pos = B_.groupby("d", sort=False).cumcount().values
        flag = np.zeros(len(B_), bool)
        for c_ in ([col] if not both else ["op_q_star", "star_b2b"]):
            if c_:
                flag |= B_[c_].values == 1
        score = -pos + w * flag
        o = np.lexsort((-score, B_.d.values.astype(str)))
        out = {}
        for r in B_.iloc[o].itertuples():
            out.setdefault(r.d, []).append(S7.Leg("betr", r.d, r.nk, r.prop, r.line, r.side, r.m, r.team, r.game, r.st))
        return out
    STR = [("perfect", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)]
    for side_tag, AA in (("LESS", A[A.side == "U"]), ("both", A)):
        base_pool = pool_of(AA)
        days = sorted(base_pool)
        # family null: every match9 binary / continuous feature x variant on this leg pool, 2-pick
        T = AA.sort_values(["d", "pw", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"]).groupby("d", sort=False).head(40)
        T = T[T.d >= NEW]
        p = M9.pool_arrays(L, "BT|x|pw", (T.index.values, "betr"))
        p["P"] = Proxy("betr", 2, p["day"], p["nd"], facts("betr", T.st.values.astype(str), T.m.values), pd.factorize(T.team)[0], pd.factorize(T.d + T.game)[0])
        V = {}
        for f in feats:
            x = L[f].values[T.index.values].astype(float)
            V[f] = x if np.isfinite(x).sum() > 50 and np.nanstd(x) > 1e-12 else None
        X.update(M9=M9, L=L, P={"BT": p}, feats=feats, binary=binary, V={"BT": V})
        MATCH.clear()
        MATCH.update({"q": dict(pool="BT", f="op_q_star", pub="prefer"), "b": dict(pool="BT", f="star_b2b", pub="prefer")})
        obs = _null_job(-1)
        with mp.get_context("fork").Pool(min(4, os.cpu_count() or 2)) as pool:
            null = pool.map(_null_job, range(NPERM), chunksize=2)
        mx = np.array([r["BT"][0] for r in null])
        base = {s: s7run(base_pool, "betr", 10, s[1], s[0], slate, days, std=True) for s in STR}
        for tag, col in (("qstar", "op_q_star"), ("b2b", "star_b2b")):
            lead = f"L7 {tag} {side_tag}"
            key_ = "q" if tag == "qstar" else "b"
            t, d_ = obs["BT"][2].get(key_, (0.0, 0.0))
            single = np.array([r["BT"][2].get(key_, (0, 0))[1] for r in null])
            famp = float((1 + (mx >= t).sum()) / (1 + len(mx)))
            emit(lead, "null", obs_t=t, obs_diff_proxy=d_, variants=obs["BT"][3], perms=len(mx), p_family=famp, null_max_t_p95=float(np.quantile(mx, .95)),
                 placebo_random_feature_share_ge=float((single >= d_).mean()), famtop=obs["BT"][1])
            pools_ = {f"w{w}": pool_of(AA, col, w) for w in (1, 2, 4, 6, 8, 12, 20, 100)}
            for s in STR:
                grid = {k_: s7run(v, "betr", 10, s[1], s[0], slate, days, std=True) for k_, v in pools_.items()} if s == ("perfect", 2) else None
                if grid:
                    evaluate(lead, days, slate, base[s], grid, "w100", list(grid), base_name="Betr p_win top10", famp=famp, famnote=f"{obs['BT'][3]} variants")
                z = s7run(pools_["w100"], "betr", 10, s[1], s[0], slate, days, std=True)
                emit(lead, "structure", st=s[0], k=s[1], table=table(z, base[s], days), risk=risk(z, days, slate, np.array(days) >= NEW))
        # both flags together
        pb_ = pool_of(AA, "x", 100, both=True)
        for s in STR:
            z = s7run(pb_, "betr", 10, s[1], s[0], slate, days, std=True)
            emit(f"L7 both-flags {side_tag}", "structure", st=s[0], k=s[1], table=table(z, base[s], days))
        save()
# ================================================================== L8 Underdog Unders, team previous-season Under record
def lead_team():
    import research_x2_player9 as P9
    import research_x2_slate7 as S7
    C9, pools, slate, days_all = c9_world()
    c = conn()
    L, sp, sg, gl, pj = P9.load(c)
    c.close()
    del sp, sg, gl, pj
    H, _ = P9.history(L)
    for d, x in L[L.d >= NEW].groupby("d"):
        slate.setdefault(d, x.game.nunique())
    def cands(app, side):
        Xc = L[(L.app == app) & (L.side == side) & L.ok & (L.pid > 0) & np.isfinite(L.pw)]
        Xc = Xc.sort_values(["d", "pw", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
        Xc = Xc.groupby("d", sort=False).head(80).reset_index(drop=True)
        Xc["team"] = Xc.team.fillna("?").astype(str)
        Xc["opp"] = Xc.opp.fillna("?").astype(str)
        Xc["fam"] = Xc["prop"].map(P9.FAM).fillna("oth")
        Xc["_dn"] = P9.dayn(Xc.d.values)
        return Xc
    HH = {}
    def score(C, lv, met, win, k_):
        if (lv, met) not in HH:
            HH[(lv, met)] = P9.Hist(H, P9.LEVELS[lv], met)
        s, n = HH[(lv, met)].look(C, win)
        return np.where(n > 0, s / (n + k_), np.nan)
    C = cands("underdog", "U")
    dev = C.d.values <= "2026-01-31"
    def keepmask(C_, x, frac, devm):
        if frac >= 1:
            return np.ones(len(C_), bool)
        v = x[devm & np.isfinite(x)]
        return x >= np.quantile(v, 1 - frac)
    def pool_of(C_, keep, app):
        out = {}
        for r, ok in zip(C_.itertuples(), keep):
            out.setdefault(r.d, [])
            if ok:
                out[r.d].append(S7.Leg(app, r.d, r.nk, r.prop, r.line, r.side, r.m, r.team, str(r.game), r.st))
        return out
    D = C9.S8.sets()
    uvd = D["UV2"]
    uv = pools[uvd.pool]
    days = sorted(d for d in set(C.d) if d in uv)
    cur = s7run(uv, "underdog", uvd.n, uvd.k, uvd.structure, slate, days)
    pwbase = s7run(pool_of(C, np.ones(len(C), bool), "underdog"), "underdog", 10, 2, "standard", slate, days)
    fr = (.1, .15, .2, .25, .3, .4, .5, .67)
    ks = (3, 10, 30, 60)
    grid, pools_ = {}, {}
    for k_ in ks:
        x = score(C, "TS", "res", "prev", k_)
        for f_ in fr:
            key = f"f{f_}_k{k_}"
            pools_[key] = pool_of(C, keepmask(C, x, f_, dev), "underdog")
            grid[key] = s7run(pools_[key], "underdog", 10, 2, "standard", slate, days)
    def nbrs(key):
        f_, k_ = float(key.split("_")[0][1:]), int(key.split("_")[1][1:])
        i, j = fr.index(f_), ks.index(k_)
        return [f"f{fr[a]}_k{ks[b]}" for a, b in ((i - 1, j), (i + 1, j), (i, j - 1), (i, j + 1)) if 0 <= a < len(fr) and 0 <= b < len(ks)]
    # family null: scores of every team/opponent history variant, shuffled within day
    new = C.d.values >= NEW
    C2 = C[new].reset_index(drop=True)
    days2, day = np.unique(C2.d.values.astype(str), return_inverse=True)
    px = Proxy("underdog", 2, day, len(days2), facts("underdog", C2.st.values.astype(str), C2.m.values),
               pd.factorize(C2.team)[0], pd.factorize(C2.d + C2.game.astype(str))[0])
    S = {}
    for lv in ("T", "TS", "OS", "TFS"):
        for met in ("res", "hit", "lz"):
            for win in ("prev", "all", "180", "60"):
                for k_ in (10, 60):
                    x = score(C, lv, met, win, k_)
                    S[(lv, met, win, k_)] = x
    ops = (("top20", .2, False), ("drop20", .8, False), ("drop50", .5, False), ("bot20", .2, True))
    def sel(keep):
        o = np.flatnonzero(keep)
        cnt = np.bincount(day[o], minlength=len(days2))
        start = np.concatenate([[0], np.cumsum(cnt)[:-1]])
        return o[np.arange(len(o)) - start[day[o]] < 10]
    TH = {}
    for key, x in S.items():
        v = x[dev & np.isfinite(x)]
        if len(v) > 200 and v.std() > 0:
            for on, frac, neg in ops:
                TH[(key, on)] = np.quantile(-v if neg else v, 1 - frac)
    b = px.daily(sel(np.ones(len(C2), bool)))
    pubk = (("TS", "res", "prev", 10), "top20")
    def one(perm):
        best, top, pub_ = -9e9, [], (0.0, 0.0)
        cache = {}
        for (key, on), th in TH.items():
            x = cache.get(key)
            if x is None:
                x = S[key][new]
                if perm is not None:
                    x = x[perm]
                cache[key] = x
            t, d = tstat(px.daily(sel((-x if on == "bot20" else x) >= th)), b)
            best = max(best, t); top.append((t, d, str(key), on))
            if (key, on) == pubk:
                pub_ = (t, d)
        return best, sorted(top, reverse=True)[:5], pub_, len(top)
    obs = one(None)
    rng = np.random.default_rng(57)
    null = [one(np.lexsort((rng.random(len(day)), day))) for _ in range(NPERM)]
    mx = np.array([r[0] for r in null]); single = np.array([r[2][1] for r in null])
    t, d_ = obs[2]
    famp = float((1 + (mx >= t).sum()) / (1 + len(mx)))
    # team-label placebo: random team sets of the same size
    emit("L8", "null", obs_t=t, obs_diff_proxy=d_, variants=obs[3], perms=len(mx), p_family=famp, null_max_t_p95=float(np.quantile(mx, .95)),
         placebo_random_feature_share_ge=float((single >= d_).mean()), famtop=obs[1])
    x = score(C, "TS", "res", "prev", 10)
    kp = keepmask(C, x, .2, dev)
    emit("L8", "teams", kept_2627=sorted(C[new & kp].team.unique().tolist()), legs_per_day=float(kp[new].sum() / len(days2)))
    emit("L8", "vs_pwin_base", table=table(grid["f0.2_k10"], pwbase, days), pwin_base={k: ci_roi(pwbase, m) for k, m in splits(days)})
    teams26 = sorted(C[new].team.unique()); nk_ = len(C[new & kp].team.unique())
    rs = []
    d26 = np.array(days) >= NEW
    for i in range(100):
        pick = set(np.random.default_rng([77, i]).choice(teams26, nk_, replace=False))
        z = s7run(pool_of(C[new], C[new].team.isin(pick).values, "underdog"), "underdog", 10, 2, "standard", slate, [d for d in days if d >= NEW], G=10)
        rs.append(ratio(z[1], z[0]))
    obsr = ratio(grid["f0.2_k10"][1][:, d26], grid["f0.2_k10"][0][:, d26])
    emit("L8", "placebo_teams", random_sets=100, set_size=nk_, obs_roi=obsr, random_median=float(np.median(rs)), share_ge=float(np.mean(np.array(rs) >= obsr)))
    evaluate("L8", days, slate, cur, grid, "f0.2_k10", list(grid), nbrs=nbrs, base_name="UV 2-pick", famp=famp, famnote=f"{obs[3]} team/opp variants (source tried 52k)")
    for app, side, k_, st_ in (("prizepicks", "U", 3, "power"), ("betr", "U", 2, "perfect"), ("underdog", "O", 2, "standard")):
        Cp = cands(app, side)
        if app == "prizepicks":
            Cp = Cp[(Cp.line % 1) > .25].reset_index(drop=True)
        x = score(Cp, "TS", "res", "prev", 10)
        devp = Cp.d.values <= "2026-01-31"
        dd = sorted(set(Cp.d))
        z = s7run(pool_of(Cp, keepmask(Cp, x, .2, devp), app), app, 10, k_, st_, slate, dd, std=True)
        bb = s7run(pool_of(Cp, np.ones(len(Cp), bool), app), app, 10, k_, st_, slate, dd, std=True)
        emit("L8", "placebo_app", on=f"{app} {side}", table=table(z, bb, dd))
    for k_ in (3, 4, 5, 6):
        z = s7run(pools_["f0.2_k10"], "underdog", 10, k_, "flex", slate, days)
        cf = s7run(uv, "underdog", uvd.n, k_, "flex", slate, days)
        emit("L8", "structure", st="flex", k=k_, table=table(z, cf, days))
LEADS = dict(sleeper=lead_sleeper, fliffw=lead_fliffw, gp=lead_gp, caps=lead_caps, team=lead_team, betr=lead_betr, match=lead_match)
def main():
    want = os.environ.get("LEADS", ",".join(LEADS)).split(",")
    if os.environ.get("ONE"):
        try:
            LEADS[os.environ["ONE"]]()
        finally:
            if OUT:
                save()
        return
    bad = []
    for w in want:
        log("=== lead group", w)
        r = subprocess.run([sys.executable, "-u", os.path.abspath(__file__)], env=dict(os.environ, ONE=w))
        if r.returncode:
            bad.append(w)
        log("=== done", w, r.returncode)
    if bad:
        raise SystemExit("failed groups: " + ",".join(bad))
if __name__ == "__main__":
    main()
