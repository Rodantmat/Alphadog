#!/usr/bin/env python3
"""X2 FEAT9: do implied minutes (F1) and preseason per-minute rate vs last season (F2) help INSIDE the win probability (f2.1 p_win)?
Research only, paper only, NBA. Loaders/builder/settlement imported from idea9b / idea9c / slate8 (not edited). Writes only nba_research.x2_feat9_out.
Walk-forward: monthly expanding, train on earlier months only. p_win2 = sigmoid(logit p_win + a + b*logit p_win + c*feature) (ridge 10).
env: NPERM=20, SYN=1 (synthetic smoke test)."""
import json, math, os, sys, time
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_idea9b as I9B, research_x2_idea9c as I9C, research_x2_slate8 as S8, research_x2_slate7 as S7  # noqa: E402

SYN = os.environ.get("SYN") == "1"; NPERM = int(os.environ.get("NPERM", "20")); RUN = os.environ.get("GITHUB_RUN_ID", "local")
T0 = time.time(); APPS = ["underdog", "prizepicks", "betr", "sleeper", "fliff"]
BE = dict(underdog=.5358, prizepicks=.5503, betr=.5503)
DEV, VAL, TEST = ("2024-12-01", "2026-01-31"), ("2026-02-01", "2026-06-30"), ("2026-10-01", "2027-06-30")
P1 = dict(dev=DEV, val=VAL, test=TEST)
P2 = dict(dev=("2024-10-01", "2024-11-30"), val=("2025-10-01", "2025-11-30"), test=("2026-10-01", "2026-11-30"))
DB = []

def log(*a): print(f"[{time.time()-T0:5.0f}s]", *a, flush=True)
def emit(sec, **r):
    j = json.dumps(S7.clean(r)).replace("NaN", "null"); print("#" + sec, j, flush=True)
    if DB:
        DB[0].execute("INSERT INTO nba_research.x2_feat9_out (run, section, data) VALUES (%s,%s,%s)", (RUN, sec, j))
def lg(p): p = np.clip(np.asarray(p, float), .01, .99); return np.log(p / (1 - p))
def sig(z): return 1 / (1 + np.exp(-np.clip(z, -30, 30)))

# ------------------------------------------------------------------ data + features
def build():
    L, B = (I9B.synth() if SYN else I9B.load())[:2]
    if not SYN:
        c = I9C.conn()
        sp = I9C.q(c, "SELECT game_date d, app, name_key nk, prop, line, side, p_strict ps, 1 hit FROM nba_research.x2_strict_price "
                      "WHERE app IN ('prizepicks','underdog','betr','sleeper','fliff')")
        G, TG = I9C.load_logs(c); c.close()
    else:
        sp = pd.DataFrame(columns=["d", "app", "nk", "prop", "line", "side", "ps", "hit"])
        r = np.random.default_rng(4)
        G = pd.DataFrame([dict(pid=p, d=str(d)[:10], season=f"{d.year if d.month > 7 else d.year-1}-{(d.year+1 if d.month > 7 else d.year) % 100:02d}", **{k: float(r.integers(1, 9)) for k in "pts reb ast fg3m fga fta tov stl blk".split()}, min=float(r.integers(10, 36)))
                          for p in range(30) for d in list(pd.date_range("2025-11-01", periods=60)) + list(pd.date_range("2026-10-21", periods=40))])
    L["d"] = L.d.astype(str).str[:10]; L["line"] = L.line.astype(float).round(2)
    if len(sp):
        sp["d"] = sp.d.astype(str).str[:10]; sp["line"] = sp.line.astype(float).round(2)
        K = ["d", "app", "nk", "prop", "line", "side"]; n0 = len(L)
        L = L.merge(sp.drop_duplicates(K), on=K, how="left"); assert len(L) == n0
        h = L.hit == 1; L.loc[h, "p_mkt"] = L.loc[h, "ps"]; emit("meta", strict_price_rows=int(h.sum())); L = L.drop(columns=["ps", "hit"])
    L, B, mu_pool = I9B.prepare(L, B)
    L = L[L.p_win.notna()].reset_index(drop=True)
    log("legs", len(L))
    # market-implied means of pts / reb / ast from the leg's OWN app board (strict price), and pooled over apps (IDEA9B form)
    k = L.p_mkt.notna() & L.pr.isin(["pts", "reb", "ast"])
    x = L.loc[k, ["d", "app", "pid", "pr", "line", "side", "p_mkt", "phi"]].drop_duplicates(["d", "app", "pid", "pr", "line", "side"])
    po = np.where(x.side == "O", x.p_mkt, 1 - x.p_mkt).clip(.02, .98)
    x["mu"] = I9B.invert(x.line.values.astype(float), po, np.nan_to_num(x.phi.values, nan=1.6))
    own = x.groupby(["d", "app", "pid", "pr"]).mu.median().unstack()
    # player history strictly before d
    g = G[G["min"] > 0].copy(); g["pid"] = g.pid.astype("int64"); g["d"] = g.d.astype(str).str[:10]; g = g.sort_values(["pid", "d"])
    gr = g.groupby("pid")
    for n in (5, 10):
        for s in ("min", "pts", "reb", "ast"):
            g[f"{s}{n}"] = gr[s].transform(lambda v: v.rolling(n, min_periods=3).sum())
        g[f"m{n}g"] = gr["min"].transform(lambda v: v.rolling(n, min_periods=3).mean())
    g["ngp_after"] = g.groupby(["pid", "season"]).cumcount() + 1
    keys = L[["d", "pid"]].drop_duplicates().assign(t=lambda v: pd.to_datetime(v.d)).sort_values("t")
    gg = g.assign(t=pd.to_datetime(g.d)).drop(columns="d").sort_values("t")
    K = pd.merge_asof(keys, gg[["t", "pid", "season"] + [f"{s}{n}" for n in (5, 10) for s in ("min", "pts", "reb", "ast")] + ["m5g", "m10g", "ngp_after"]],
                      on="t", by="pid", allow_exact_matches=False).drop(columns="t")
    season = [f"{int(d[:4]) - (d[5:7] < '08')}-{(int(d[:4]) - (d[5:7] < '08') + 1) % 100:02d}" for d in K.d]
    K["ngp"] = np.where(K.season == np.array(season), K.ngp_after, 0)
    bj = B.reindex(pd.MultiIndex.from_arrays([K.d, K.pid])); em = bj.exp_min.values.astype(float)
    base_rate = {s: bj["m_" + s].values / np.where(em > 3, em, np.nan) for s in ("pts", "reb", "ast")}
    last_rate = {s: K[s + "10"].values / np.where(K.min10.values > 0, K.min10.values, np.nan) for s in ("pts", "reb", "ast")}
    w = {s: np.sqrt(np.maximum(bj["m_" + s].values.astype(float), .1)) for s in ("pts", "reb", "ast")}
    def implied(mu, rate):
        num = np.zeros(len(K)); den = np.zeros(len(K))
        for s in ("pts", "reb", "ast"):
            if s not in mu: continue
            v = np.asarray(mu[s], float) / np.where(rate[s] > 1e-3, rate[s], np.nan); ok = np.isfinite(v)
            num += np.where(ok, v * w[s], 0); den += np.where(ok, w[s], 0)
        return np.where(den > 0, num / np.where(den > 0, den, 1), np.nan).clip(0, 48)
    pj = mu_pool.reindex(pd.MultiIndex.from_arrays([K.d, K.pid]))
    pooled = implied(pj, base_rate) - K.m5g.values
    KK = K[["d", "pid", "ngp", "m5g", "m10g"]].copy(); KK["IMpool5"] = pooled
    L = L.merge(KK, on=["d", "pid"], how="left")
    pos = pd.MultiIndex.from_arrays([K.d, K.pid])
    for c in ("IM5", "IM10", "IM5l", "IM10l"): L[c] = np.nan
    for app in APPS:
        m = (L.app == app).values
        if not m.any() or app not in own.index.get_level_values("app"): continue
        o = own.xs(app, level="app").reindex(pos)
        a, b = implied(o, base_rate), implied(o, last_rate)
        V = pd.DataFrame(dict(d=K.d, pid=K.pid, IM5=a - K.m5g.values, IM10=a - K.m10g.values, IM5l=b - K.m5g.values, IM10l=b - K.m10g.values))
        j = L.loc[m, ["d", "pid"]].merge(V, on=["d", "pid"], how="left")
        for c in ("IM5", "IM10", "IM5l", "IM10l"): L.loc[m, c] = j[c].values
    sg = L.sg.values
    for c in ("IM5", "IM10", "IM5l", "IM10l", "IMpool5"):
        emit("cov", feature=c, share=float(L[c].notna().mean()), mean=float(L[c].mean()), sd=float(L[c].std()),
             by_app=L.groupby("app")[c].apply(lambda v: round(float(v.notna().mean()), 3)).to_dict())
        L[c] = np.nan_to_num(L[c].values.clip(-12, 12)) * sg / 5.0
    # F2
    L["st2"] = L.prop.map(I9C.ALIAS).fillna("other")
    G3 = G.copy(); G3["d"] = G3.d.astype(str).str[:10]; G3["pid"] = G3.pid.astype("int64")
    U, _ = I9C.feat_n3(L[["d", "pid", "st2"]].rename(columns={"st2": "st"}), G3.sort_values(["pid", "d"]))
    if "f_drate" not in U: U["f_drate"] = np.nan
    j = L[["d", "pid", "st2"]].merge(U[["d", "pid", "st", "f_drate"]].rename(columns={"st": "st2"}), on=["d", "pid", "st2"], how="left")
    assert len(j) == len(L)
    on = L.d.str[5:7].isin(["10", "11"]).values
    L["drate"] = np.where(on, np.nan_to_num(j.f_drate.values.clip(-1, 1)), 0) * sg
    emit("cov", feature="drate", share_of_octnov=float(np.isfinite(j.f_drate.values[on]).mean()) if on.any() else None, sd=float(np.nanstd(j.f_drate.values)))
    L["ngp"] = L.ngp.fillna(0)
    L["sgrp"] = np.where(L.pr.isin(["pts", "reb", "ast"]), "core", np.where(L.pr.isin(["pra", "pr", "pa", "ra"]), "combo",
                 np.where(L.pr.isin(["fg3m", "stl", "blk", "stocks", "tov"]), "low", "oth")))
    L["y"] = np.where(L.st == "W", 1.0, np.where(L.st == "L", 0.0, np.nan))
    return L.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)

# ------------------------------------------------------------------ fit
GROUPS = dict(pooled=[], app=["app"], appside=["app", "side"], appgrp=["app", "sgrp"], sidegrp=["side", "sgrp"])

def prep(L):
    D = dict(n=len(L), lp=lg(L.p_win), y=L.y.values, mon=L.d.str[:7].values, on=L.d.str[5:7].isin(["10", "11"]).values, over=(L.side == "O").values)
    D["months"] = sorted(set(D["mon"])); D["mi"] = np.searchsorted(np.array(D["months"]), D["mon"])
    D["grp"] = {}
    for k, cols in GROUPS.items():
        codes = L.groupby(cols, sort=False).ngroup().values if cols else np.zeros(len(L), int)
        D["grp"][k] = [np.flatnonzero(codes == c) for c in range(codes.max() + 1)]
    return D

def design(D, xs, form):
    """list of columns. xs = list of feature vectors (already side-signed)."""
    cols = [] if form == "fonly" else [np.ones(D["n"]), D["lp"]]
    for x, scale, thr in xs:
        if form == "clip": cols.append(np.clip(x, -scale, scale))
        elif form == "thr": cols.append((x > thr).astype(float) - (x < -thr))
        elif form == "side": cols += [x * D["over"], x * ~D["over"]]
        else: cols.append(x)
    return np.column_stack(cols) if cols else np.zeros((D["n"], 0))

def fit(X, y, off, free, lam=10.0, it=6):
    b = np.zeros(X.shape[1]); R = np.eye(X.shape[1]) * lam
    if free: R[0, 0] = 1e-6
    for _ in range(it):
        p = sig(off + X @ b); Xw = X * (p * (1 - p))[:, None]
        step = np.linalg.solve(Xw.T @ X + R, X.T @ (y - p) - R @ b); b += step
        if np.abs(step).max() < 1e-5: break
    return b

def walk(D, X, group, mask=None, free=True, coefs=None):
    """p_win2 per leg; legs without enough earlier data (or outside mask) keep p_win."""
    p2 = sig(D["lp"]); dec = np.isfinite(D["y"])
    for idx in D["grp"][group]:
        if mask is not None: idx = idx[mask[idx]]
        if not len(idx): continue
        Xg, lp, y, mi, ok = X[idx], D["lp"][idx], D["y"][idx], D["mi"][idx], dec[idx]
        Xd, ld, yd = Xg[ok], lp[ok], y[ok]; md = mi[ok]
        for m in np.unique(mi):
            n = int(np.searchsorted(md, m))
            if n < 3000: continue
            b = fit(Xd[:n], yd[:n], ld[:n], free)
            a, z = np.searchsorted(mi, [m, m + 1])
            p2[idx[a:z]] = sig(lp[a:z] + Xg[a:z] @ b)
            if coefs is not None and m == mi[-1]: coefs.append([round(float(v), 4) for v in b])
    return p2

# ------------------------------------------------------------------ scoring
def lls(y, p): p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def ci_days(day, a, b=None, B=2000, seed=3):
    """day-clustered mean of a (or ratio sum a / sum b) with 95% interval."""
    u, inv = np.unique(day, return_inverse=True); sa = np.bincount(inv, a); sb = np.bincount(inv, b if b is not None else np.ones(len(a)))
    ix = np.random.default_rng(seed).integers(0, len(u), (B, len(u)))
    d = sa[ix].sum(1) / sb[ix].sum(1)
    return float(sa.sum() / sb.sum()), float(np.quantile(d, .025)), float(np.quantile(d, .975))

def pmask(L, per): return ((L.d >= per[0]) & (L.d <= per[1])).values

def ll_gain(L, D, p2, pers, ref=None):
    """1e4 x mean log-loss difference p2 - ref (negative = better)."""
    ref = sig(D["lp"]) if ref is None else ref; dl = (lls(D["y"], p2) - lls(D["y"], ref)) * 1e4; out = {}
    for k, per in pers.items():
        m = pmask(L, per) & np.isfinite(D["y"])
        if m.sum() > 500: out[k] = [round(v, 3) for v in ci_days(L.d.values[m], dl[m])]
    return out

def calib(D, p, m):
    m = m & np.isfinite(D["y"]); y, p = D["y"][m], np.clip(p[m], .001, .999)
    z = np.log(p / (1 - p)); b = fit(np.column_stack([np.ones(len(z)), z]), y, np.zeros(len(z)), True, 1e-6, 8)
    q = np.clip((p * 20).astype(int), 0, 19); ece = np.abs(np.bincount(q, y - p, 20)).sum() / len(y)
    return dict(n=int(m.sum()), ll=round(float(lls(y, p).mean()), 6), slope=round(float(b[1]), 3), icpt=round(float(b[0]), 3), ece=round(float(ece), 4))

def topn(L, p2, pers, sides, rank, app, N=10):
    """paired: top-N legs a day by p_win2 (or x mult) minus by p_win; flat leg ROI and hit, one leg per player."""
    m = (L.app == app).values & (np.isin(L.side.values, list(sides)))
    x = L.loc[m, ["d", "nk", "p_win", "m", "st"]].copy(); x["p2"] = p2[m]
    if not len(x): return {}
    price = x.m.values / BE.get(app, 1.0) if app in BE else x.m.values
    x["ret"] = np.where(x.st == "W", price - 1, np.where(x.st == "L", -1.0, 0.0)); x["hit"] = (x.st == "W").astype(float)
    mult = x.m if rank == "value" else 1.0
    days = None; res = {}
    T = {}
    for nm, col in (("base", "p_win"), ("new", "p2")):
        t = x.assign(v=x[col] * mult).sort_values(["d", "v", "nk"], ascending=[True, False, True], kind="stable").drop_duplicates(["d", "nk"]).groupby("d").head(N)
        T[nm] = t.groupby("d").agg(r=("ret", "sum"), h=("hit", "sum"), n=("ret", "size"), idx=("ret", lambda s: frozenset(s.index)))
    a, b = T["base"], T["new"]; days = a.index.values
    dr = (b.r / b.n - a.r / a.n).values; dh = (b.h / b.n - a.h / a.n).values
    ch = np.array([1 - len(i & j) / max(len(i), 1) for i, j in zip(a.idx, b.idx)])
    for k, per in pers.items():
        s = (days >= per[0]) & (days <= per[1])
        if s.sum() < 8: continue
        v = ci_days(days[s], dr[s])
        res[k] = [round(100 * float(a.r[s].sum() / a.n[s].sum()), 2), round(100 * float(b.r[s].sum() / b.n[s].sum()), 2), round(100 * v[0], 2),
                  round(100 * v[1], 2), round(100 * v[2], 2), round(100 * float(dh[s].mean()), 2), round(float(ch[s].mean()), 3)]
    return res

def top_all(L, p2, pers, name, sides_list=("U", "OU"), ranks=("prob", "value")):
    for app in APPS:
        for sides in sides_list:
            for rank in ranks:
                if rank == "value" and app in ("prizepicks", "betr"): continue
                emit("top10", model=name, app=app, sides=sides, rank=rank, res=topn(L, p2, pers, sides, rank, app))

# ------------------------------------------------------------------ elected sets
def sets_part(L, preds):
    c = I9C.conn()
    udv = S8.raw_udv(c); S8.GR.update(S8.raw_grades(c))
    pools, slate = S8.load("drop", c, udv); c.close()
    days = S7.season_days(slate); D = S8.sets(); log("set pools built")
    key = list(zip(L.app, L.d, L.nk, L.prop, L.line, L.side))
    PW = dict(zip(key, L.p_win.astype(float)))
    base = {k: I9C.daily(D[k], k, pools, slate, days) for k in I9C.SETS}
    for k in I9C.SETS:
        emit("set_published", set=k, res=I9C.cmpd(base[k], base[k], days))
    fl = L[(L.app == "fliff") & (L.side == "U") & (L.m > 1) & (L.m < 1.5)]
    def lk(PX, l): return PX.get((l.app, l.d, l.nk, l.prop, round(l.line, 2), l.side))
    conn2 = None if os.environ.get("DATA_DIR") else I9C.conn()
    def variant(PX):
        """pools whose rank is replaced by the given probability table."""
        newudv = []
        for r in udv:
            v = PX.get(("underdog", r[0], r[1], r[2], round(float(r[3]), 2), "U"))
            newudv.append(r if (v is None or r[8] == "") else r[:8] + [repr(float(v))])
        P = dict(pools)
        P["UV"] = S8.load("drop", conn2, newudv)[0]["UV"]
        def reorder(pool, val):
            out = {}
            for d, legs in pools[pool].items():
                sc = [(lk(PX, l), i, l) for i, l in enumerate(legs)]
                out[d] = [l for _, _, l in sorted(((-(val(v, l)) if v is not None else 0.0, i, l) for v, i, l in sc), key=lambda z: z[:2])]
            return out
        P["FL_pub"] = reorder("FL_pub", lambda v, l: v * l.m)
        P["SL_strict"] = reorder("SL_strict", lambda v, l: v * l.m)
        P["ANH"] = reorder("ANH", lambda v, l: v)
        R = {}
        for r in fl.itertuples():
            v = PX.get(("fliff", r.d, r.nk, r.prop, r.line, "U"))
            if v is None or v - 1 / r.m <= 0 or r.st == "": continue
            leg = S7.Leg("fliff", r.d, r.nk, r.prop, r.line, "U", r.m, r.team if isinstance(r.team, str) else "", str(r.game_id) if pd.notna(r.game_id) else "", "V" if r.st == "T" else r.st)
            R.setdefault(r.d, []).append((-(v - 1 / r.m), leg))
        P["FF"] = {d: S7.one_per_player(v) for d, v in R.items()}
        return P
    P0 = variant(PW)
    b0 = {k: I9C.daily(D[k], k, P0, slate, days) for k in I9C.SETS}
    def risk(label, P):
        for k in I9C.SETS:
            nm, Z, _ = S8.run([(k, D[k])], P, slate, 20, days)
            before = len(S7.OUT); S8.table("risk", k, nm, Z, days, slate, model=label)
            for sec, js in S7.OUT[before:]:
                if sec == "risk": emit("risk", **json.loads(js))
    risk("p_win", P0)
    for k in I9C.SETS:
        emit("set_pwinrank", set=k, vs_published=I9C.cmpd(base[k], b0[k], days))
    for name, p2 in preds.items():
        P = variant(dict(zip(key, p2)))
        for k in I9C.SETS:
            n1 = I9C.daily(D[k], k, P, slate, days)
            emit("set", model=name, set=k, vs_pwin=I9C.cmpd(b0[k], n1, days), vs_published=I9C.cmpd(base[k], n1, days))
        risk(name, P)
        log("sets", name)

# ------------------------------------------------------------------ main
def main():
    if not SYN:
        c = I9C.conn()
        c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_feat9_out (id serial, run text, section text, data jsonb)")
        c.execute("DELETE FROM nba_research.x2_feat9_out WHERE run=%s", (RUN,)); DB.append(c)
    L = build(); D = prep(L); on = D["on"]
    DB and DB[0].execute("SELECT 1")
    for k, per in P1.items():
        emit("base_calib", period=k, **calib(D, sig(D["lp"]), pmask(L, per)))
    spec = {}                                    # name -> (features, form, group, mask)
    ngp = L.ngp.values.astype(float)
    W = dict(on=np.ones(len(L)))
    for N in (5, 10, 15, 20, 30): W[f"lin{N}"] = np.clip(1 - ngp / N, 0, 1)
    for N in (5, 10, 20): W[f"exp{N}"] = np.exp(-ngp / N)
    for N in (5, 10, 20): W[f"cut{N}"] = (ngp < N).astype(float)
    def f1(c):
        x = L[c].values; return (x, 1.0, float(np.std(x[pmask(L, DEV)]) or 1))
    def f2(w):
        x = L.drate.values * W[w]; return (x, .3, .15)
    F1 = ["IM5", "IM10", "IM5l", "IM10l", "IMpool5"]
    for s in F1:
        for form in ("lin", "clip", "thr", "side", "fonly"):
            for g in GROUPS: spec[f"F1|{s}|{form}|{g}"] = ([f1(s)], form, g, None)
    for w in W:
        for form in ("lin", "clip", "side", "fonly"):
            for g in ("pooled", "app", "appside", "sidegrp"): spec[f"F2|{w}|{form}|{g}"] = ([f2(w)], form, g, on)
    rc = {}
    for g in GROUPS:
        rc[(g, False)] = walk(D, design(D, [], "lin"), g)
        rc[(g, True)] = walk(D, design(D, [], "lin"), g, on)
        emit("recal_only", group=g, gain=ll_gain(L, D, rc[(g, False)], P1), gain_octnov=ll_gain(L, D, rc[(g, True)], P2))
    def run(name, sp, coefs=None):
        xs, form, g, mask = sp
        return walk(D, design(D, xs, form), g, mask, form != "fonly", coefs)
    res = {}
    for i, (name, sp) in enumerate(spec.items()):
        p2 = run(name, sp); isf2 = sp[3] is not None; pers = P2 if isf2 else P1
        ref = None if sp[1] == "fonly" else rc[(sp[2], isf2)]
        r = dict(v_pwin=ll_gain(L, D, p2, pers), v_recal=ll_gain(L, D, p2, pers, ref)); res[name] = r
        emit("variant", name=name, **r)
    emit("count", variants=len(spec))
    best = {}
    for fam in ("F1", "F2"):
        c = [n for n in res if n.startswith(fam) and "dev" in res[n]["v_pwin"]]
        best[fam] = min(c, key=lambda n: res[n]["v_pwin"]["dev"][0]) if c else None
        bf = [n for n in c if "|fonly|" in n]
        best[fam + "f"] = min(bf, key=lambda n: res[n]["v_pwin"]["dev"][0]) if bf else None
    fixed = dict(F1x="F1|IM5|lin|pooled", F2x="F2|on|lin|pooled")
    chosen = {k: v for k, v in dict(best, **fixed).items() if v}
    emit("chosen", **chosen)
    preds = {}
    for tag, name in chosen.items():
        co = []; preds[tag] = run(name, spec[name], co); emit("coef", tag=tag, name=name, last_month=co)
    # both features together: dev-chosen F1 + dev-chosen F2 (form/group of F1), and the two fixed ones
    both = dict(BOTHx=(spec[fixed["F1x"]][0] + spec[fixed["F2x"]][0], "lin", "pooled", None))
    if best["F1"] and best["F2"]:
        a, b = spec[best["F1"]], spec[best["F2"]]
        both["BOTH"] = (a[0] + b[0], a[1], a[2], None)
    for tag, sp in both.items():
        co = []; preds[tag] = run(tag, sp, co)
        emit("coef", tag=tag, name=tag, last_month=co)
        emit("variant", name=tag, v_pwin=ll_gain(L, D, preds[tag], P1), v_recal=ll_gain(L, D, preds[tag], P1, rc[(sp[2], False)]))
    for tag, p2 in preds.items():
        isf2 = tag.startswith("F2"); pers = P2 if isf2 else dict(P1, octnov26=P2["test"])
        for k, per in pers.items():
            m = pmask(L, per)
            if m.sum() < 1000: continue
            emit("calib", model=tag, period=k, new=calib(D, p2, m), base=calib(D, sig(D["lp"]), m))
        for col, vals in (("app", APPS), ("side", ["O", "U"]), ("sgrp", ["core", "combo", "low", "oth"])):
            for v in vals:
                dl = (lls(D["y"], p2) - lls(D["y"], sig(D["lp"]))) * 1e4; o = {}
                for k, per in pers.items():
                    m = pmask(L, per) & np.isfinite(D["y"]) & (L[col] == v).values
                    if m.sum() > 500: o[k] = [round(q, 3) for q in ci_days(L.d.values[m], dl[m])]
                emit("ll_split", model=tag, by=col, val=v, res=o)
        top_all(L, p2, pers, tag)
        log("top10", tag)
    if not SYN:
        try:
            sets_part(L, {k: preds[k] for k in ("F1", "F2", "BOTH", "F1x", "F2x", "BOTHx", "F1f", "F2f") if k in preds})
        except Exception as ex:
            import traceback; traceback.print_exc(); emit("error", where="sets", why=repr(ex)[:300])
    # family-wise shuffle null: feature permuted among legs of the same day and app; best dev log-loss gain over the family
    code = L.groupby(["d", "app"], sort=False).ngroup().values; sgn = L.sg.values
    for fam, keys in (("F2", [n for n in spec if n.startswith("F2|on|") or n.startswith("F2|lin15|") or n.startswith("F2|cut10|")]),
                      ("F1", [n for n in spec if n.startswith("F1|IM5|")])):
        pers = P2 if fam == "F2" else P1
        real = min(res[n]["v_pwin"]["dev"][0] for n in keys if "dev" in res[n]["v_pwin"]) if any("dev" in res[n]["v_pwin"] for n in keys) else None
        if real is None: continue
        t1 = time.time()
        for it in range(NPERM):
            rng = np.random.default_rng(100 + it)
            perm = np.lexsort((rng.random(len(L)), code)); inv = np.empty(len(L), int); inv[np.argsort(code, kind="stable")] = perm
            got = {}
            for n in keys:
                xs, form, g, mask = spec[n]
                p2 = run(n, ([((x * sgn)[inv] * sgn, s, t) for x, s, t in xs], form, g, mask))
                got[n] = ll_gain(L, D, p2, pers)
            bn = min((n for n in got if "dev" in got[n]), key=lambda n: got[n]["dev"][0])
            emit("null", fam=fam, it=it, best=bn, gain=got[bn], real_best_dev=real, family=len(keys))
            xs, form, g, mask = spec[bn]
            p2 = run(bn, ([((x * sgn)[inv] * sgn, s, t) for x, s, t in xs], form, g, mask))
            emit("null_top", fam=fam, it=it, res={a: topn(L, p2, pers, "OU", "prob", a) for a in APPS})
            if time.time() - t1 > 3600: break
    emit("done", seconds=time.time() - T0)

if __name__ == "__main__":
    main()
