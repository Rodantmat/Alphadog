#!/usr/bin/env python3
"""X2 ALT: are the apps' prices on NON-STANDARD legs wrong often enough to bet? (research only)
Legs: PrizePicks goblin/demon, Underdog lower/higher payout, Sleeper all legs, Fliff pick'em all legs.
Probabilities: x2_base2 (as-of distribution) recalibrated walk-forward; de-vigged sharp p_mkt; both.
Reads x2_legs, x2_base2*. Writes ONLY nba_research.x2_alt_out (STAGE=all). Report: nba/research/X2_ALT_R1.md
Env: STAGE=sample|all"""
import io, os, json, math, time
import numpy as np, pandas as pd
from scipy import stats as st
from research_x2_pricing import slip_payout, breakeven

STAGE = os.environ.get("STAGE", "sample"); T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

LEG2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl", "blocks": "blk",
        "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a", "two_pointers_attempts": "fg2a",
        "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf", "pra": "pra", "pts_reb": "pr", "pts_ast": "pa",
        "reb_ast": "ra", "stocks": "stocks", "fantasy_points": "fantasy", "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1",
        "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1", "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1"}
def family(p):
    if p.endswith(("_q1", "_h1")): return "period"
    return {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes", "pra": "combo", "pts_reb": "combo",
            "pts_ast": "combo", "reb_ast": "combo", "blocks": "defense", "steals": "defense", "stocks": "defense", "turnovers": "turnovers",
            "fantasy_points": "fantasy"}.get(p, "other")
APPS = {"prizepicks": ("goblin", "demon"), "underdog": ("lower_payout", "higher_payout"), "sleeper": ("regular", "alternate"), "fliff": ("regular", "alternate")}
BASE = {"prizepicks": 1.845, "underdog": 1.871, "sleeper": 1.0, "fliff": 1.0}
FILL = {"prizepicks": 1.0, "underdog": 1.0, "sleeper": 1.78, "fliff": 1.80}
STRUCT = {"prizepicks": [("power", n) for n in range(2, 7)] + [("flex", n) for n in range(2, 7)],
          "underdog": [("standard", n) for n in range(2, 7)] + [("flex", n) for n in range(3, 7)],
          "sleeper": [("max", n) for n in range(2, 7)] + [("flex", n) for n in range(3, 7)],
          "fliff": [("max", n) for n in range(2, 7)]}
OPEN = {"2024-25": "2024-10-22", "2025-26": "2025-10-21", "2026-27": "2026-10-20"}

def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False)

# ---------------------------------------------------------------- load
def load(c):
    months = ["2025-12", "2026-11"] if STAGE == "sample" else [str(m) for m in pd.period_range("2024-10", "2026-12", freq="M")]
    out = []
    for m in months:
        a = pd.Period(m).start_time.date(); b = pd.Period(m).end_time.date()
        for app, lts in APPS.items():
            x = q(c, f"""SELECT game_date d, season, app, player_id pid, game_id gid, prop, line, side, line_type lt, mult, mult_src, mult_model, won, p_mkt, n_books
                 FROM nba_research.x2_legs WHERE app='{app}' AND game_date>='{a}' AND game_date<='{b}' AND won IS NOT NULL AND player_id IS NOT NULL
                 AND playable AND line_type IN ({','.join(repr(t) for t in lts)})""")
            if len(x): out.append(x)
    L = pd.concat(out, ignore_index=True)
    for k in ("line", "won", "p_mkt", "pid", "mult", "mult_model", "n_books", "gid"): L[k] = pd.to_numeric(L[k], errors="coerce")
    L = L[L.d >= L.season.map(OPEN)].reset_index(drop=True)
    L["captured"] = L.mult_src.isin(["captured", "price_derived"])
    L["m"] = np.where(L.captured, L.mult, np.where(L.mult_src == "modelled", L.mult_model, np.nan))
    meta = L.assign(src=L.mult_src).groupby(["app", "season", "lt", "src"]).agg(n=("won", "size"), pmkt=("p_mkt", "count"), days=("d", "nunique")).reset_index()
    n0 = len(L); L = L[(L.m > 0) & (L.mult_src != "default")].reset_index(drop=True); log("legs", n0, "with usable multiplier", len(L))
    return L, meta

def score(c, L):
    B = q(c, "SELECT game_date d, player_id pid, game_id gid, mean, phi FROM nba_research.x2_base2")
    P = q(c, "SELECT prop_id, prop FROM nba_research.x2_base2_props"); pid_of = dict(zip(P.prop, P.prop_id))
    C = q(c, "SELECT prop_id, month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal")
    arr = lambda s: np.array([np.nan if v == "NULL" else float(v) for v in s[1:-1].split(",")])
    MEAN = np.array([arr(s) for s in B["mean"]]); PHI = np.array([arr(s) for s in B.phi])
    UG = np.linspace(0, 1, 51); G = [arr(s) for s in C.g]; G.append(UG); G = np.array(G)
    cal = {}
    for i, r in enumerate(C.itertuples()): cal.setdefault((r.prop_id, r.month), []).append((r.mu_bin, r.mu_from, i))
    for k in cal: cal[k].sort()
    B["ri"] = np.arange(len(B))
    k1 = B.set_index(["d", "pid", "gid"]).ri; k1 = k1[~k1.index.duplicated()]
    k2 = B.set_index(["d", "pid"]).ri; k2 = k2[~k2.index.duplicated()]
    ri = k1.reindex(pd.MultiIndex.from_arrays([L.d, L.pid.astype(int), L.gid.fillna(-1).astype(int)])).values
    ri2 = k2.reindex(pd.MultiIndex.from_arrays([L.d, L.pid.astype(int)])).values
    L["ri"] = np.where(np.isnan(ri), ri2, ri); L["sp"] = L["prop"].map(LEG2); n0 = len(L)
    L = L[L.ri.notna() & L.sp.notna()].reset_index(drop=True); L["ri"] = L.ri.astype(int); log("matched to baseline", len(L), "of", n0)
    L["po"] = np.nan; L["mu"] = np.nan; L["sd"] = np.nan; L["med"] = np.nan; L["month"] = L.d.str[:7]
    def cdf(prop, mu, phi, k):
        mu = np.maximum(mu, .01)
        if prop == "fantasy": return st.gamma.cdf(np.maximum(k, 1e-6), mu / phi, scale=phi)
        ph = np.maximum(phi, 1.02); return np.where(k < 0, 0., st.nbinom.cdf(np.floor(k + 1e-9), mu / (ph - 1), 1 / ph))
    def g(u, gi):
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; return G[gi, i] * (1 - f) + G[gi, i + 1] * f
    for (s, mo), grp in L.groupby(["sp", "month"]):
        j = pid_of[s]; r = grp.ri.values; mu = MEAN[r, j]; ph = PHI[r, j]; line = grp.line.values
        rows = cal.get((j, mo))
        if rows:
            fr = np.array([x[1] for x in rows][1:]); gi = np.array([x[2] for x in rows])[np.searchsorted(fr, mu)]
        else: gi = np.full(len(r), len(G) - 1)
        integ = (np.abs(line - np.round(line)) < 1e-6) & (s != "fantasy")
        hi = g(cdf(s, mu, ph, line), gi); lo = np.where(integ, g(cdf(s, mu, ph, line - 1), gi), hi)
        L.loc[grp.index, "po"] = np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)
        L.loc[grp.index, "mu"] = mu; L.loc[grp.index, "sd"] = np.sqrt(mu * np.maximum(ph, 1.02))
        # calibrated median on the stat grid
        u, first = np.unique(r, return_index=True); um = mu[first]; up = ph[first]; ug = gi[first]; step = .5 if s == "fantasy" else 1.
        k = np.floor(um * .3 / step) * step; md = np.full(len(u), np.nan)
        for _ in range(200):
            F = g(cdf(s, um, up, k), ug); h = np.isnan(md) & (F >= .5); md[h] = k[h]
            if not np.isnan(md).any(): break
            k = k + step
        L.loc[grp.index, "med"] = md[np.searchsorted(u, r)]
    L = L[L.po.notna()].reset_index(drop=True)
    L["pb_raw"] = np.where(L.side == "O", L.po, 1 - L.po)
    return L

# ---------------------------------------------------------------- walk-forward recalibration (earlier months only)
def lg(p): p = np.clip(p, .003, .997); return np.log(p / (1 - p))
def fit(X, y):
    b = np.zeros(X.shape[1]); b[-1] = 1
    for _ in range(30):
        p = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-3 * np.eye(len(b))
        s = np.clip(np.linalg.solve(H, X.T @ (y - p)), -1, 1); b += s
        if np.abs(s).max() < 1e-7: break
    return b
def recal(L):
    L["pb"] = L.pb_raw
    for _, g in L.groupby(["app", "lt"]):
        X = np.column_stack([np.ones(len(g)), (g.side == "U").astype(float), lg(g.pb_raw.values)]); y = g.won.values; mo = g.month.values; out = g.pb_raw.values.copy()
        for m in np.unique(mo):
            tr = mo < m; te = mo == m
            if tr.sum() >= 2000 and len(np.unique(y[tr])) == 2: out[te] = 1 / (1 + np.exp(-np.clip(X[te] @ fit(X[tr], y[tr]), -30, 30)))
        L.loc[g.index, "pb"] = out

# ---------------------------------------------------------------- leg break-even inside each slip structure
def filler(app, n):
    return [{"line_type": "standard", "mult": FILL[app], "side": "more" if i % 2 else "less", "game_id": "f%d" % i, "player": "f%d" % i} for i in range(n)]
def be_grid(L):
    """break-even of ONE leg placed with n-1 neutral standard legs (each at that structure's own break-even); best structure."""
    L["mr"] = L.m.round(2).clip(lower=.05)
    L["ltp"] = np.where(L.app == "prizepicks", L["lt"], "standard")
    keys = L[["app", "ltp", "mr"]].drop_duplicates(); p0 = {}; rows = []
    for k in keys.itertuples(index=False):
        t = {"line_type": k.ltp, "mult": float(k.mr), "side": "more", "game_id": "t", "player": "t"}
        best = (1.0, "none"); rec = {"app": k.app, "ltp": k.ltp, "mr": k.mr}
        for s, n in STRUCT[k.app]:
            if (k.app, s, n) not in p0: p0[(k.app, s, n)] = breakeven(k.app, s, n, FILL[k.app])
            p = p0[(k.app, s, n)]; legs = [t] + filler(k.app, n - 1); ev = {}
            for tr in ("hit", "miss"):
                v = 0.0
                for h in range(n):
                    v += math.comb(n - 1, h) * p ** h * (1 - p) ** (n - 1 - h) * slip_payout(k.app, s, legs, [tr] + ["hit"] * h + ["miss"] * (n - 1 - h))
                ev[tr] = v
            be = 1.0 if ev["hit"] <= 1 or ev["hit"] <= ev["miss"] else min(1.0, max(0.0, (1 - ev["miss"]) / (ev["hit"] - ev["miss"])))
            rec[f"{s}{n}"] = be
            if be < best[0]: best = (be, f"{s}{n}")
        rec["be"], rec["be_s"] = best; rows.append(rec)
    G = pd.DataFrame(rows); log("break-even keys", len(G))
    return L.merge(G[["app", "ltp", "mr", "be", "be_s"]], on=["app", "ltp", "mr"], how="left"), G

# ---------------------------------------------------------------- tables
def mbucket(app, m):
    e = [0, .6, .7, .8, .9, 1, 1.1, 1.25, 1.5, 2, 2.5, 3, 4, 6, 1e9] if app in ("prizepicks", "underdog") else [0, 1.3, 1.5, 1.65, 1.8, 1.95, 2.2, 2.5, 3, 4, 6, 1e9]
    i = np.clip(np.searchsorted(e, m, "right") - 1, 0, len(e) - 2)
    return np.array([f"{e[j]:g}-{e[j+1]:g}" if e[j + 1] < 1e9 else f"{e[j]:g}+" for j in i])

OUT = []
def emit(section, df):
    df = df.replace([np.inf, -np.inf], np.nan)
    def v(x):
        if isinstance(x, (float, np.floating)): return None if math.isnan(x) else round(float(x), 4)
        if isinstance(x, (np.integer, bool, np.bool_)): return int(x)
        return x
    for i, r in enumerate(df.to_dict("records")):
        OUT.append((section, i, json.dumps({k: v(x) for k, x in r.items()})))
    log("section", section, len(df))

def summar(g):
    return pd.Series(dict(n=len(g), days=g.d.nunique(), hit=g.won.mean(), pb_raw=g.pb_raw.mean(), pb=g.pb.mean(), n_mkt=int(g.p_mkt.count()),
             p_mkt=g.p_mkt.mean(), hit_mkt=g.won[g.p_mkt.notna()].mean(), mult=g.m.mean(), be=g.be.mean(), roi=g.r.mean(), roi_be=g.rbe.mean(), share_cap=g.captured.mean()))

def fairness(L):
    emit("fair_type", L.groupby(["set", "lt", "side", "season"]).apply(summar, include_groups=False).reset_index())
    emit("fair_mult", L.groupby(["set", "lt", "side", "mb", "season"]).apply(summar, include_groups=False).reset_index().query("n>=50"))
    emit("fair_fam", L.groupby(["set", "lt", "side", "fam", "season"]).apply(summar, include_groups=False).reset_index().query("n>=50"))
    dd = L.line - L.med
    L["dist"] = pd.cut(dd / np.maximum(L.sd, .5), [-99, -1.5, -.75, -.25, .25, .75, 1.5, 99], labels=["<-1.5", "-1.5..-.75", "-.75..-.25", "-.25...25", ".25...75", ".75..1.5", ">1.5"]).astype(str)
    emit("fair_dist", L.groupby(["set", "lt", "side", "dist", "season"]).apply(summar, include_groups=False).reset_index().query("n>=50"))
    emit("fair_fam_dist", L[L.side == "O"].groupby(["set", "lt", "fam", "dist", "season"]).apply(summar, include_groups=False).reset_index().query("n>=100"))
    o = []
    for (s, lt, sea), g in L.groupby(["set", "lt", "season"]):
        imp = 1 / (BASE[g.app.iloc[0]] * g.m.values)
        for name, p in (("base_raw", g.pb_raw.values), ("base_recal", g.pb.values), ("market", g.p_mkt.values), ("app_implied", np.clip(imp, .003, .997))):
            k = ~np.isnan(p)
            if k.sum() < 200: continue
            y = g.won.values[k]; x = p[k]; b = fit(np.column_stack([np.ones(k.sum()), lg(x)]), y); xc = np.clip(x, .003, .997)
            o.append(dict(set=s, lt=lt, season=sea, model=name, n=int(k.sum()), slope=b[1], intercept=b[0], logloss=float(-(y * np.log(xc) + (1 - y) * np.log(1 - xc)).mean()), mean_p=x.mean(), hit=y.mean()))
        k = g.p_mkt.notna().values
        if k.sum() >= 200:
            y = g.won.values[k]
            for name, p in (("base_recal_on_mkt_rows", g.pb.values[k]), ("app_implied_on_mkt_rows", imp[k])):
                xc = np.clip(p, .003, .997); b = fit(np.column_stack([np.ones(len(y)), lg(xc)]), y)
                o.append(dict(set=s, lt=lt, season=sea, model=name, n=int(k.sum()), slope=b[1], intercept=b[0], logloss=float(-(y * np.log(xc) + (1 - y) * np.log(1 - xc)).mean()), mean_p=p.mean(), hit=y.mean()))
    emit("calib", pd.DataFrame(o))

# ---------------------------------------------------------------- cells and controls
MODELS = ("base", "mkt", "both", "raw")   # raw = x2_base2 without the alt recalibration (robustness, added after run 1)
THR = (0.0, .02, .05, .10)
def cell_defs(S):
    """list of (family, label array or None per leg). S = one app set, reset index."""
    lt_s = (S["lt"] + "|" + S.side).values; fam = S.fam.values; mb = S.mb.values
    out = []
    for md in MODELS:
        e = S["e_" + md].values
        for t in THR:
            k = e > t
            out.append((f"{md}>{t}|type", np.where(k, lt_s, None)))
            out.append((f"{md}>{t}|type|fam", np.where(k, lt_s + "|" + fam, None)))
            out.append((f"{md}>{t}|type|mb", np.where(k, lt_s + "|" + mb, None)))
        eb = np.array(["<-.10", "-.10..-.05", "-.05..-.02", "-.02..0", "0..02", ".02...05", ".05...10", ">.10"])[np.searchsorted([-.10, -.05, -.02, 0, .02, .05, .10], np.nan_to_num(e, nan=-9))]
        out.append((f"{md} edgeband|type", np.where(~np.isnan(e), lt_s + "|" + eb, None)))
    out.append(("all|type|fam", lt_s + "|" + fam)); out.append(("all|type|fam|mb", lt_s + "|" + fam + "|" + mb))
    return out

def topn_defs(S):
    out = []
    for md in MODELS:
        e = S["e_" + md].values
        for scope in ("all",) + tuple(sorted(S["lt"].unique())):
            k = ~np.isnan(e) & ((S["lt"] == scope).values if scope != "all" else True)
            z = pd.DataFrame({"d": S.d.values[k], "pid": S.pid.values[k], "e": e[k], "i": np.flatnonzero(k)}).sort_values(["d", "e"], ascending=[True, False], kind="stable")
            z = z.drop_duplicates(["d", "pid"]); rk = z.groupby("d").cumcount().values
            for n in (1, 2, 3, 5, 10, 20):
                lab = np.full(len(S), None, object); lab[z.i.values[rk < n]] = f"{scope}|top{n}"
                out.append((f"{md} topN|{scope}|{n}", lab))
    return out

def evaluate(S, defs, periods, worlds=0, seed=5):
    """per cell and period: ROI, random-leg control and shuffled-outcome placebo within (day,type,side,fine multiplier bin)."""
    strat = pd.factorize(S.d + "|" + S["lt"] + "|" + S.side + "|" + S.fb.astype(str))[0]; ns = strat.max() + 1
    N = np.bincount(strat, minlength=ns).astype(float); won = S.won.values.astype(float); pay = (S.pay).values
    wr = np.bincount(strat, won, ns) / N; rm = np.bincount(strat, won * pay - 1, ns) / N
    day = pd.factorize(S.d)[0]
    codes = []; labs = []; off = 0
    for fam, lab in defs:
        c, u = pd.factorize(pd.Series(lab, dtype=object)); codes.append(np.where(c >= 0, c + off, -1)); labs += [(fam, x) for x in u]; off += len(u)
    rows = []; idx = []
    for j, c in enumerate(codes):
        k = c >= 0; rows.append(np.flatnonzero(k)); idx.append(c[k])
    rows = np.concatenate(rows); idx = np.concatenate(idx)
    per = S.per.values[rows]; npd = len(periods); key = idx * npd + per; K = off * npd
    keep = per >= 0; rows, key = rows[keep], key[keep]
    n = np.bincount(key, minlength=K).astype(float); nz = np.maximum(n, 1)
    def tot(v): return np.bincount(key, v, K)
    w = won[rows]; p = pay[rows]; r = w * p - 1; s = strat[rows]
    roi = tot(r) / nz; ctl = tot(rm[s]) / nz
    # shuffle placebo, analytic hypergeometric moments per (cell, stratum)
    cs = key.astype(np.int64) * ns + s; u, inv = np.unique(cs, return_inverse=True); us = (u % ns).astype(int); uk = (u // ns).astype(int)
    a1 = np.bincount(inv, p); a2 = np.bincount(inv, p * p)
    mean_s = np.bincount(uk, a1 * wr[us], K)
    var_s = np.bincount(uk, wr[us] * (1 - wr[us]) * np.where(N[us] > 1, N[us] / np.maximum(N[us] - 1, 1), 0) * np.maximum(a2 - a1 ** 2 / N[us], 0), K)
    plc = (mean_s - n) / nz; plc_sd = np.sqrt(var_s) / nz
    cd = key.astype(np.int64) * 1000 + day[rows]; u2, inv2 = np.unique(cd, return_inverse=True); k2 = (u2 // 1000).astype(int); nd = np.bincount(inv2).astype(float)
    def dse(x):
        sm = np.bincount(inv2, x); mean = tot(x) / nz
        return np.sqrt(np.bincount(k2, (sm - mean[k2] * nd) ** 2, K)) / nz
    days = np.bincount(k2, minlength=K)
    se = dse(r); se_x = dse(r - rm[s])
    res = dict(n=n, days=days, hit=tot(w) / nz, mult=tot(S.m.values[rows]) / nz, roi=roi, se=se, ctl=ctl, se_x=se_x, plc=plc, plc_sd=plc_sd,
               roi_be=tot(S.rbe.values[rows]) / nz, cap=tot(S.captured.values[rows].astype(float)) / nz)
    W = None
    if worlds:   # the whole search on shuffled outcomes: what chance alone would produce
        rng = np.random.default_rng(seed); W = []; order0 = np.argsort(strat, kind="stable")
        for _ in range(worlds):
            o = np.lexsort((rng.random(len(S)), strat)); ws = np.empty(len(S)); ws[order0] = won[o]
            W.append(tot(ws[rows] * p - 1) / nz)
    return labs, res, W, npd

def table(S, setname, defs, periods, worlds):
    return pd.concat([table1(S, setname, defs[i:i + 8], periods, worlds) for i in range(0, len(defs), 8)], ignore_index=True)

def table1(S, setname, defs, periods, worlds):
    labs, res, W, npd = evaluate(S, defs, periods, worlds)
    o = []
    for c, (fam, lab) in enumerate(labs):
        rec = dict(set=setname, family=fam, cell=str(lab))
        for j, pn in enumerate(periods):
            k = c * npd + j
            for f, v in res.items(): rec[f"{f}_{j}"] = v[k]
        o.append(rec)
    T = pd.DataFrame(o)
    if W is not None:
        M = {f"w{wi}_{j}": wv.reshape(-1, npd)[:, j] for wi, wv in enumerate(W) for j in range(npd)}
        T = pd.concat([T, pd.DataFrame(M)], axis=1)
    return T

def run():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='600s'")
    L, meta = load(c); emit("meta_source", meta)
    L = score(c, L); log("scored")
    recal(L); log("recalibrated")
    L, G = be_grid(L)
    L["pay"] = L.m * L.app.map(BASE); L["r"] = L.won * L.pay - 1; L["rbe"] = np.where(L.be < 1, L.won / np.maximum(L.be, .01) - 1, -1.0)
    L["fam"] = L["prop"].map(family)
    L["fb"] = np.round(np.log(L.m) / math.log(1.05)).astype(int)
    L["mb"] = ""
    for a, g in L.groupby("app"): L.loc[g.index, "mb"] = mbucket(a, g.m.values)
    L["e_raw"] = L.pb_raw - L.be; L["e_base"] = L.pb - L.be; L["e_mkt"] = L.p_mkt - L.be; L["e_both"] = np.where(L.p_mkt.notna(), np.minimum(L.e_base, L.e_mkt), np.nan)
    # app sets: (name, mask, periods: first two are the two test periods, period label per leg)
    sea = L.season; half = np.where(L.d <= "2026-11-20", "26A", "26B")
    sets = [("pp_all", L.app == "prizepicks", ["2025-26", "2026-27", "2024-25"], sea),
            ("pp_cap", (L.app == "prizepicks") & L.captured, ["26A", "26B"], np.where(sea == "2026-27", half, "x")),
            ("ud", L.app == "underdog", ["2025-26", "2026-27", "2024-25"], sea),
            ("sleeper", L.app == "sleeper", ["26A", "26B"], np.where(sea == "2026-27", half, "x")),
            ("fliff", L.app == "fliff", ["26A", "26B"], np.where(sea == "2026-27", half, "x"))]
    L["set"] = L.app.map({"prizepicks": "pp", "underdog": "ud", "sleeper": "sleeper", "fliff": "fliff"})
    fairness(L)
    bg = L.groupby(["app", "lt", "mb"]).agg(n=("be", "size"), mult=("m", "mean"), be_best=("be", "mean"), best_struct=("be_s", lambda s: s.mode().iloc[0])).reset_index()
    gg = L[["app", "ltp", "mr", "lt", "mb"]].merge(G, on=["app", "ltp", "mr"], how="left")
    st_cols = [x for x in G.columns if x not in ("app", "ltp", "mr", "be", "be_s")]
    bg = bg.merge(gg.groupby(["app", "lt", "mb"])[st_cols].mean().reset_index(), on=["app", "lt", "mb"]); emit("breakeven", bg)
    T_all = []; TN = []
    for name, mask, periods, pc in sets:
        S = L[mask].copy(); pcv = np.asarray(pc)[mask.values]
        S["per"] = pd.Series(pcv, index=S.index).map({p: i for i, p in enumerate(periods)}).fillna(-1).astype(int); S = S.reset_index(drop=True)
        if len(S) == 0 or not (S.per >= 0).any(): continue
        T = table(S, name, cell_defs(S), periods, 20); T["p0"], T["p1"] = periods[0], periods[1]; T_all.append(T)
        U = table(S, name, topn_defs(S), periods, 0); U["p0"], U["p1"] = periods[0], periods[1]; U["p2"] = periods[2] if len(periods) > 2 else None; TN.append(U)
        log("set done", name, len(S), len(T))
    emit("topn", pd.concat(TN, ignore_index=True))
    T = pd.concat(T_all, ignore_index=True)
    E = T[(T.n_0 >= 50) & (T.n_1 >= 50) & (T.days_0 >= 10) & (T.days_1 >= 10)].reset_index(drop=True)
    pos = lambda j: (E[f"roi_{j}"] > 0) & (E[f"roi_{j}"] > E[f"ctl_{j}"] + .002) & (E[f"roi_{j}"] > E[f"plc_{j}"] + .002)
    E["surv"] = pos(0) & pos(1); E["surv_be"] = E.surv & (E.roi_be_0 > 0) & (E.roi_be_1 > 0)
    E["sel0"] = pos(0)
    z = lambda j: (E[f"roi_{j}"] - E[f"ctl_{j}"]) / np.maximum(E[f"se_x_{j}"], 1e-6)
    zr = lambda j: E[f"roi_{j}"] / np.maximum(E[f"se_{j}"], 1e-6)
    zp = lambda j: (E[f"roi_{j}"] - E[f"plc_{j}"]) / np.maximum(E[f"plc_sd_{j}"], 1e-6)
    E["z_ctl"] = (z(0) + z(1)) / 2 ** .5; E["z_roi"] = (zr(0) + zr(1)) / 2 ** .5
    # to count as an edge a cell must be >0 AND beat controls: use the weaker of the two z
    E["p_comb"] = st.norm.sf(np.minimum(E.z_ctl, E.z_roi)); E["p_ho"] = st.norm.sf(np.minimum(np.minimum(z(1), zr(1)), zp(1)))
    def holm_bh(p):
        m = len(p); o = np.argsort(p); ps = p[o]
        h = np.maximum.accumulate(ps * (m - np.arange(m))); b = np.minimum.accumulate((ps * m / np.arange(1, m + 1))[::-1])[::-1]
        H = np.empty(m); B = np.empty(m); H[o] = np.minimum(h, 1); B[o] = np.minimum(b, 1); return H, B
    E["holm"], E["bh"] = holm_bh(E.p_comb.values)
    E["holm_ho"] = np.nan; E["bh_ho"] = np.nan
    k = E.sel0.values
    if k.sum():
        h, b = holm_bh(E.p_ho.values[k]); E.loc[k, "holm_ho"] = h; E.loc[k, "bh_ho"] = b
    summ = []
    for s, g in E.groupby("set"):
        ch = []
        for wi in range(20):
            w0, w1 = g[f"w{wi}_0"], g[f"w{wi}_1"]
            ch.append(int(((w0 > 0) & (w0 > g.ctl_0 + .002) & (w0 > g.plc_0 + .002) & (w1 > 0) & (w1 > g.ctl_1 + .002) & (w1 > g.plc_1 + .002)).sum()))
        summ.append(dict(set=s, p0=g.p0.iloc[0], p1=g.p1.iloc[0], cells_tested=len(g), positive_p0=int((g.roi_0 > 0).sum()), positive_p1=int((g.roi_1 > 0).sum()),
                         selected_p0=int(g.sel0.sum()), survivors=int(g.surv.sum()), survivors_also_at_be=int(g.surv_be.sum()), chance_mean=float(np.mean(ch)), chance_max=int(max(ch)),
                         holm05=int((g.surv & (g.holm < .05)).sum()), bh10=int((g.surv & (g.bh < .10)).sum()), holdout_holm05=int((g.sel0 & (g.holm_ho < .05)).sum()), holdout_bh10=int((g.sel0 & (g.bh_ho < .10)).sum())))
    emit("mt_summary", pd.DataFrame(summ))
    cols = [x for x in E.columns if not (x.startswith("w") and x[1].isdigit())]
    SV = E[E.surv][cols].sort_values(["set", "p_comb"]); emit("survivors", SV.head(1500))
    emit("cells_type", E[E.family.str.contains(r"\|type$")][cols])
    print("\n### mt_summary"); print(pd.DataFrame(summ).to_csv(index=False, sep="|"))
    for n, g in SV.groupby("set"):
        print("\n### survivors", n); print(g.head(12)[["family", "cell", "n_0", "roi_0", "n_1", "roi_1", "ctl_1", "p_comb", "holm", "bh", "cap_0", "cap_1"]].to_csv(index=False, sep="|", float_format="%.3g"))
    if STAGE != "all": log("sample: nothing written"); return
    with c.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_alt_out")   # own table
        cur.execute("CREATE TABLE nba_research.x2_alt_out (section text, row_no int, data jsonb)")
        with cur.copy("COPY nba_research.x2_alt_out FROM STDIN") as cp:
            for x in OUT: cp.write_row(x)
    log("saved", len(OUT), c.execute("select pg_size_pretty(pg_total_relation_size('nba_research.x2_alt_out'))").fetchone()[0])

if __name__ == "__main__":
    run()
