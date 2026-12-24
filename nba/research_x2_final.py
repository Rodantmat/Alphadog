#!/usr/bin/env python3
"""X2 FINAL: final HP / final score / leg ROI on top of a board-agnostic baseline (research only).
One code path for history and live: load_base -> load_legs -> build -> predict (params of the leg's month) -> price.
Parameters of month M are fitted only on legs dated before M. Writes only nba_research.x2_final_out.
env: STAGE=sample|all|live   DATE=yyyy-mm-dd (live)   BASE_TABLE BASE_PROPS BASE_CAL LEGS_TABLE AVAIL_TABLE
Baseline contract: BASE_TABLE(game_date, player_id, exp_min, mean real[], phi real[]), BASE_PROPS(prop_id, prop, dist),
BASE_CAL(prop_id, month 'YYYY-MM', mu_bin, mu_from, n, g real[51])."""
import io, os, sys, json, time, subprocess
import numpy as np, pandas as pd
from scipy.special import betainc, gammainc, expit
from scipy.stats import rankdata
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR

BASE_TABLE = os.environ.get("BASE_TABLE", "nba_research.x2_base2")
BASE_PROPS = os.environ.get("BASE_PROPS", BASE_TABLE + "_props")
BASE_CAL = os.environ.get("BASE_CAL", BASE_TABLE + "_cal")
LEGS = os.environ.get("LEGS_TABLE", "nba_research.x2_legs")
AVAIL = os.environ.get("AVAIL_TABLE", "nba_research.x2_avail_minutes")
OUT = "nba_research.x2_final_out"
STAGE = os.environ.get("STAGE", "sample")
HOLD = "2026-10-01"
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

LEG2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl",
        "blocks": "blk", "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a",
        "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf",
        "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "stocks": "stocks", "fantasy_points": "fantasy",
        "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1", "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1",
        "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1", "1h_pts_+_rebs_+_asts": "pra_h1"}
COMBO = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
         "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1}}
AVX = {"pts": "x_pts", "reb": "x_reb", "ast": "x_ast", "fg3m": "x_fg3m", "fga": "x_fga", "fta": "x_fta", "tov": "x_tov"}
FAMS = ["points", "rebounds", "assists", "threes", "combo", "defense", "fantasy", "period", "other"]
def family(bp, prop):
    if bp is None: return "other"
    if bp.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")): return "period"
    return {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes", "fg3a": "threes", "pra": "combo", "pr": "combo",
            "pa": "combo", "ra": "combo", "stl": "defense", "blk": "defense", "stocks": "defense", "fantasy": "fantasy"}.get(bp, "other")
LTYPES = ["regular", "goblin", "demon", "higher", "lower", "higher_alt", "lower_alt", "alternate"]
APPS = ["prizepicks", "underdog", "sleeper", "betr", "fliff", "fliff_sb", "pick6"]
ATYPE = ["priced", "ladder", "consensus", "none"]

# ------------------------------------------------------------------ data (every query is a date filter; live = one date)
def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='900s'"); return c

def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])

def parse_arr(s, n):
    return np.array([np.fromstring(x[1:-1].replace("NULL", "nan"), sep=",") for x in s], dtype=float).reshape(len(s), n)

def load_base(c, where):
    pr = q(c, f"SELECT prop_id, prop, dist FROM {BASE_PROPS} ORDER BY prop_id")
    b = q(c, f"SELECT game_date d, player_id pid, exp_min, mean, phi FROM {BASE_TABLE} WHERE {where} ORDER BY 1,2")
    b = b.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    n = len(pr)
    cal = q(c, f"SELECT prop_id, month, mu_bin, mu_from, g FROM {BASE_CAL} ORDER BY 1,2,3")
    av = q(c, f"SELECT game_date d, player_id pid, e_min, p_play, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM {AVAIL} WHERE cut=2 AND {where}")
    return dict(props=list(pr.prop), dist=list(pr.dist), t=b[["d", "pid", "exp_min"]], mean=parse_arr(b["mean"], n),
                phi=parse_arr(b["phi"], n), cal=cal, av=av.drop_duplicates(["d", "pid"]))

LEGCOLS = "game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books"
def load_legs(c, where, outcomes=True):
    cols = LEGCOLS + (", won" if outcomes else "")
    return q(c, f"SELECT {cols} FROM {LEGS} WHERE {where} AND playable AND line_type<>'promo'").sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)

# ------------------------------------------------------------------ distribution
def cdf_raw(isg, mu, phi, k):
    mu = np.maximum(mu, .01); out = np.zeros(len(mu))
    if isg.any(): out[isg] = gammainc(mu[isg] / phi[isg], np.maximum(k[isg], 1e-6) / phi[isg])
    nb = ~isg
    if nb.any():
        m, ph, kk = mu[nb], np.maximum(phi[nb], 1.02), np.floor(k[nb] + 1e-9)
        out[nb] = np.where(kk < 0, 0., betainc(m / (ph - 1), np.maximum(kk, 0) + 1, 1 / ph))
    return out

def pover(isg, mu, phi, line, G=None):
    """P(over | not push); G = per-row 51-point calibration map of the baseline."""
    def g(u):
        if G is None: return u
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u))
        return G[r, i] * (1 - f) + G[r, i + 1] * f
    integ = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    hi = g(cdf_raw(isg, mu, phi, line)); lo = np.where(integ, g(cdf_raw(isg, mu, phi, line - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)

def invert_mu(isg, phi, line, p):
    lo = np.full(len(p), np.log(.01)); hi = np.full(len(p), np.log(300.))
    for _ in range(30):
        m = (lo + hi) / 2; up = pover(isg, np.exp(m), phi, line) < p
        lo = np.where(up, m, lo); hi = np.where(up, hi, m)
    return np.exp((lo + hi) / 2)

def logit(p): p = np.clip(p, .002, .998); return np.log(p / (1 - p))

def phi_defaults(B):
    """frozen per-prop dispersion for legs whose player has no baseline row (from 2024-25 baseline rows)."""
    m = (B["t"].d < "2025-07-01").values
    v = np.nanmedian(B["phi"][m], axis=0) if m.any() else np.nanmedian(B["phi"], axis=0)
    return {p: float(x) for p, x in zip(B["props"], v)}

# ------------------------------------------------------------------ features (no outcome column is read here)
def build(L, B, PHID):
    L = L.copy()
    L["bp"] = L.prop.map(LEG2)
    pc = {p: i for i, p in enumerate(B["props"])}
    L["pi"] = L.bp.map(pc)
    lt = L["lt"].astype(str).values.copy(); alt = L.is_alt.astype(str).isin(["t", "True", "true"]).values
    lt = np.where((lt == "higher_payout"), np.where(alt, "higher_alt", "higher"), lt)
    lt = np.where((lt == "lower_payout"), np.where(alt, "lower_alt", "lower"), lt)
    lt = np.where((lt == "regular") & alt, "alternate", lt)
    L["ltype"] = lt
    L["lt_i"] = pd.Series(lt, index=L.index).map({k: i for i, k in enumerate(LTYPES)}).fillna(len(LTYPES) - 1).astype(np.int8)
    L["fam_i"] = [FAMS.index(family(b if isinstance(b, str) else None, p)) for b, p in zip(L.bp, L.prop)]
    L["app_i"] = L.app.map({a: i for i, a in enumerate(APPS)}).fillna(len(APPS)).astype(np.int8)
    o = (L.side == "O").values

    # ---- one row per (date, player, prop, line)
    key = ["d", "nk", "prop", "line"]
    U = L[key + ["pid", "bp", "pi"]].drop_duplicates(key).reset_index(drop=True)
    L["ui"] = pd.MultiIndex.from_frame(U[key]).get_indexer(pd.MultiIndex.from_frame(L[key]))
    n = len(U)
    bt = pd.MultiIndex.from_arrays([B["t"].d.values, B["t"].pid.values.astype(float)])
    bi = bt.get_indexer(pd.MultiIndex.from_arrays([U.d.values, U.pid.values.astype(float)]))
    has = (bi >= 0) & U.pi.notna().values
    pi = np.where(U.pi.notna(), U.pi.fillna(0), 0).astype(int)
    mu = np.full(n, np.nan); phi = np.full(n, np.nan)
    mu[has] = B["mean"][bi[has], pi[has]]; phi[has] = B["phi"][bi[has], pi[has]]
    has &= np.isfinite(mu) & np.isfinite(phi)
    isg = np.array([d == "gamma" for d in B["dist"]])[pi]
    line = U.line.values.astype(float)

    # calibration map of the baseline for the month
    G = np.tile(np.linspace(0, 1, 51), (n, 1))
    cal = B["cal"]; months = U.d.str[:7].values
    cg = {k: (v.mu_from.values.astype(float), parse_arr(v.g, 51)) for k, v in cal.groupby(["prop_id", "month"])}
    g = pd.DataFrame({"p": pi, "m": months})[has].groupby(["p", "m"]).indices
    hidx = np.flatnonzero(has)
    for (p, m), ix in g.items():
        if (p, m) not in cg: continue
        fr, maps = cg[(p, m)]; r = hidx[ix]
        G[r] = maps[np.clip(np.searchsorted(fr, mu[r], side="right") - 1, 0, len(fr) - 1)]

    # availability-adjusted mean (cut 2 = information at the time the line was captured)
    av = B["av"]; avi = pd.MultiIndex.from_arrays([av.d.values, av.pid.values.astype(float)]).get_indexer(
        pd.MultiIndex.from_arrays([U.d.values, U.pid.values.astype(float)]))
    ha = has & (avi >= 0)
    adj = mu.copy()
    if ha.any():
        r = np.flatnonzero(ha); bm = np.maximum(B["t"].exp_min.values[bi[r]].astype(float), 1.)
        ratio = np.clip(av.e_min.values[avi[r]] / bm, .5, 1.8)
        x = np.ones(len(r)); bps = U.bp.values[r]
        for p in np.unique(bps.astype(str)):
            s = bps.astype(str) == p; rs = r[s]
            if p in AVX: x[s] = av[AVX[p]].values[avi[rs]]
            else:
                parts = COMBO.get(p)
                if parts is None and p.startswith("pra_"): parts = {f"{k}_{p[4:]}": 1 for k in ("pts", "reb", "ast")}
                if parts is None: parts = {p: 1}
                num = den = 0.
                for k, w in parts.items():
                    base = k.split("_")[0]; mk = B["mean"][bi[rs], pc[k]] if k in pc else 0.
                    xx = av[AVX[base]].values[avi[rs]] if base in AVX else 1.
                    num = num + w * mk * xx; den = den + w * mk
                x[s] = np.where(np.abs(den) > 1e-6, num / np.where(den == 0, 1, den), 1.)
        v = mu[r] * ratio * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4)
        adj[r] = np.where(np.isfinite(v), v, mu[r])
    pc_core = np.full(n, np.nan); pc_adj = np.full(n, np.nan)
    if has.any():
        pc_core[has] = pover(isg[has], mu[has], phi[has], line[has], G[has])
        pc_adj[has] = pover(isg[has], adj[has], phi[has], line[has], G[has])

    # ---- market anchor per (date, player, prop): priced line nearest 50%, else consensus regular line
    pm = L.p_mkt.values.astype(float)
    T = pd.DataFrame({"d": L.d.values, "nk": L.nk.values, "prop": L["prop"].values, "line": L.line.values, "po": np.where(o, pm, 1 - pm),
                      "nb": L.n_books.values, "reg": (L.ltype == "regular").values})
    k3 = ["d", "nk", "prop"]
    pl = T[np.isfinite(T.po)].groupby(k3 + ["line"], sort=True).agg(po=("po", "mean"), nb=("nb", "max")).reset_index()
    pl["dist"] = (pl.po - .5).abs().round(6)
    anc = pl.sort_values(k3 + ["dist", "line"], kind="stable").drop_duplicates(k3)
    cons = T[T.reg].drop_duplicates(k3 + ["line"]).groupby(k3).line.median().rename("cline").reset_index()
    X = U[key].merge(pl[key + ["po", "nb"]], on=key, how="left").merge(
        anc[k3 + ["line", "po"]].rename(columns={"line": "aline", "po": "apo"}), on=k3, how="left").merge(cons, on=k3, how="left")
    assert len(X) == n
    phu = np.where(has, phi, U.bp.map(PHID).values.astype(float))
    phu = np.where(np.isfinite(phu), phu, 2.0)
    exact = np.isfinite(X.po.values); lad = ~exact & np.isfinite(X.aline.values); con = ~exact & ~lad & np.isfinite(X.cline.values)
    at = np.where(exact, 0, np.where(lad, 1, np.where(con, 2, 3))).astype(np.int8)
    xm = np.zeros(n); xm[exact] = logit(X.po.values[exact])
    for sel, al, ap in ((lad, X.aline.values, X.apo.values), (con, X.cline.values, np.full(n, .5))):
        s = sel & U.pi.notna().values
        if s.any():
            mm = invert_mu(isg[s], phu[s], al[s].astype(float), ap[s].astype(float))
            xm[s] = logit(pover(isg[s], mm, phu[s], line[s]))
        at[sel & ~s] = 3
    xc = np.where(has, logit(np.nan_to_num(pc_core, nan=.5)), xm)
    xa = np.where(has, logit(np.nan_to_num(pc_adj, nan=.5)), xm)
    z = np.where(has, np.clip((line - adj) / np.sqrt(np.maximum(adj, .05) * np.maximum(phi, 1.02)), -4, 4), 0.)
    U["has"] = has; U["at"] = at; U["xm"] = xm; U["xc"] = xc; U["xa"] = xa; U["z"] = z
    U["p_core"] = pc_core; U["p_adj"] = pc_adj; U["nb"] = np.nan_to_num(X.nb.values.astype(float))
    U["cgap"] = np.where(np.isfinite(X.cline.values) & has, np.clip((line - X.cline.values) / np.sqrt(np.maximum(adj, .05) * np.maximum(np.nan_to_num(phi, nan=2.), 1.02)), -4, 4), 0.)

    ui = L.ui.values
    for col in ["has", "at", "xm", "xc", "xa", "z", "cgap", "nb", "p_core", "p_adj"]: L[col] = U[col].values[ui]
    # ---- app's own price (payout multiplier) as a probability, over-oriented; PrizePicks factors are not used (timing / modelled)
    m = L.mult.values.astype(float); app = L.app.values
    usable = L.mult_src.isin(["captured", "price_derived"]).values & np.isfinite(m) & (m > 0) & (app != "prizepicks") & (app != "pick6")
    qq = np.where(app == "underdog", .5 / np.where(usable, m, 1), 1 / np.where(usable, m, 1))
    qq = np.where(usable, np.clip(qq, .01, .98), np.nan)
    A = pd.DataFrame({"a": L.app_i.values, "u": ui, "qo": np.where(o, qq, np.nan), "qu": np.where(~o, qq, np.nan)})
    A = A.groupby(["a", "u"])[["qo", "qu"]].transform("max")
    pair = np.isfinite(A.qo.values) & np.isfinite(A.qu.values)
    xap = np.where(pair, logit(A.qo.values / (A.qo.values + A.qu.values)), np.where(usable, np.where(o, 1, -1) * logit(qq), 0.))
    L["xap"] = np.nan_to_num(xap); L["pair"] = pair.astype(float); L["unp"] = np.where(usable & ~pair, np.where(o, 1., -1.), 0.)
    L["hp_ok"] = L.has.values | (L["at"].values != 3)
    return L

FEATS = ["one", "xm", "xa", "dcore", "xap_pair", "pair", "xap_unp", "unp", "z", "cgap"]
def design_X(L, name):
    n = len(L); one = np.ones(n)
    none = L["at"].values == 3
    xm = np.where(none, 0., L.xm.values)
    if name == "a_core": return np.column_stack([one, L.xc.values]), np.array([0., 1.])
    if name == "a_adj": return np.column_stack([one, L.xa.values]), np.array([0., 1.])
    if name == "b": return np.column_stack([one, xm]), np.array([0., 1.])
    hb = L.has.values
    X = np.column_stack([one, xm, np.where(hb, L.xa.values, 0.) - np.where(none, 0., np.where(hb, xm, 0.)), np.where(hb, L.xc.values - L.xa.values, 0.),
                         L.xap.values * L.pair.values, L.pair.values, np.where(L.unp.values != 0, L.xap.values, 0.), L.unp.values,
                         np.where(hb, L.z.values, 0.), L.cgap.values])
    if name == "c_nobase": X[:, [2, 3, 8]] = 0.            # ablation: no baseline probability, no availability, no line-vs-projection
    if name == "c_app":                                    # plus an intercept and an own-price weight per app
        a = L.app_i.values
        X = np.column_stack([X] + [(a == k) * v for k in range(6) for v in (one, L.xap.values)])
    pri = np.zeros(X.shape[1]); pri[1] = 1.   # prior = the market alone (line-centred where there is no anchor)
    return X, pri

# ------------------------------------------------------------------ hierarchical ridge logistic
def newton(X, y, w, prior, lam, start=None, it=12):
    b = (prior if start is None else start).copy(); P = np.eye(len(prior)) * lam
    for _ in range(it):
        p = expit(X @ b); g = X.T @ (w * (p - y)) + lam * (b - prior)
        H = (X * (w * p * (1 - p))[:, None]).T @ X + P
        step = np.linalg.solve(H, g); nrm = np.abs(step).max()
        if nrm > 2: step *= 2 / nrm
        b -= step
        if nrm < 1e-5: break
    return b

def cell_keys(L, design):
    """(level1 key, level2 key) strings; design a: family only."""
    fam = L.fam_i.values.astype(int)
    if design.startswith("a"): return None, fam
    g1 = L.lt_i.values.astype(int) * 10 + L["at"].values.astype(int)
    return g1, g1 * 100 + fam

def groups(k):
    order = np.argsort(k, kind="stable"); u, s = np.unique(k[order], return_index=True)
    return {int(a): order[b:e] for a, b, e in zip(u, s, list(s[1:]) + [len(k)])}

def fit_design(X, pri, y, w, g1, g2, lam, warm):
    glob = newton(X, y, w, pri, lam, warm.get("g"))
    par = {"g": glob, "1": {}, "2": {}}
    if g1 is not None:
        for k, ix in groups(g1).items():
            par["1"][k] = newton(X[ix], y[ix], w[ix], glob, lam, warm.get("1", {}).get(k))
    for k, ix in groups(g2).items():
        prior = par["1"].get(k // 100, glob) if g1 is not None else glob
        par["2"][k] = newton(X[ix], y[ix], w[ix], prior, lam, warm.get("2", {}).get(k))
    return par

def apply_design(X, pri, g1, g2, par):
    out = np.empty(len(X))
    for k, ix in groups(g2).items():
        b = par["2"].get(k)
        if b is None: b = par["1"].get(k // 100) if g1 is not None else None
        if b is None: b = par["g"]
        out[ix] = expit(X[ix] @ b)
    return out

def recal_fit(p, y, w, key, lam):
    X = np.column_stack([np.ones(len(p)), logit(p)]); pri = np.array([0., 1.])
    g = newton(X, y, w, pri, lam)
    return {"g": g, "c": {k: newton(X[ix], y[ix], w[ix], g, lam) for k, ix in groups(key).items()}}

def recal_apply(p, key, par):
    X = np.column_stack([np.ones(len(p)), logit(p)]); out = np.empty(len(p))
    for k, ix in groups(key).items(): out[ix] = expit(X[ix] @ par["c"].get(k, par["g"]))
    return out

def recal_key(L): return L.app_i.values.astype(int) * 100 + L.lt_i.values.astype(int) * 10 + L["at"].values.astype(int)

# ------------------------------------------------------------------ price: break-even and score (one function, history and live)
_CACHE = {}
def _be(app, lt, f):
    k = (app, lt, f)
    if k not in _CACHE:
        if app == "prizepicks":
            if lt == "regular": v = PR.breakeven("prizepicks", "power3")
            else:
                legs = [{"line_type": lt, "mult": f, "side": "more", "game_id": i, "player": i} for i in range(3)]
                v = PR.slip_payout("prizepicks", "power", legs, ["hit"] * 3) ** (-1 / 3)
        elif app == "underdog": v = PR.breakeven("underdog", "standard3") / f
        elif app in ("sleeper", "fliff"): v = 1 / f
        else: v = PR.breakeven("betr", "perfect3")
        _CACHE[k] = v
    return _CACHE[k]

def breakevens(L):
    app = L.app.values; lt = L.ltype.values; m = L.mult.values.astype(float); mm = L.mult_model.values.astype(float)
    be = np.full(len(L), np.nan)
    f = np.full(len(L), np.nan)
    pp = app == "prizepicks"
    f[pp & (lt == "regular")] = 1.
    alt = pp & np.isin(lt, ["goblin", "demon"])
    f[alt] = np.where(np.isfinite(m[alt]), m[alt], mm[alt])
    for a in ("underdog", "sleeper", "fliff"):
        s = app == a; f[s] = m[s]
    f[(app == "betr") & (lt == "regular")] = 1.
    s = np.isfinite(f) & (f > 0)
    T = pd.DataFrame({"a": app[s], "l": lt[s], "f": np.round(f[s], 3)})
    U = T.drop_duplicates().copy(); U["be"] = [_be(a, l, v) for a, l, v in zip(U.a, U.l, U.f)]
    be[s] = T.merge(U, on=["a", "l", "f"], how="left").be.values
    return be

def final_of(L, par_c, par_r, des="c"):
    """THE scoring function: features -> final HP (leg side), final score = hp / break-even - 1."""
    X, pri = design_X(L, des); g1, g2 = cell_keys(L, des)
    po = apply_design(X, pri, g1, g2, par_c)
    if par_r is not None: po = recal_apply(po, recal_key(L), par_r)
    hp = np.where(L.side.values == "O", po, 1 - po); hp = np.where(L.hp_ok.values, hp, np.nan)
    be = breakevens(L)
    return hp, be, hp / be - 1

def ser(par):
    if par is None: return None
    r = lambda v: [float(x) for x in v]
    return {k: (r(v) if k == "g" else {str(a): r(b) for a, b in v.items()}) for k, v in par.items()}
def deser(d):
    if d is None: return None
    return {k: (np.array(v) if k == "g" else {int(a): np.array(b) for a, b in v.items()}) for k, v in d.items()}

# ------------------------------------------------------------------ evaluation
def season(d): return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))
def ll(p, y): p = np.clip(p, 1e-4, 1 - 1e-4); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def auc(p, y):
    n1 = y.sum(); n0 = len(y) - n1
    if n1 == 0 or n0 == 0: return np.nan
    return float((rankdata(p)[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))
def day_se(diff, day):
    s = np.bincount(day, weights=diff); c = np.bincount(day).astype(float); k = c > 0; s, c = s[k], c[k]
    m = s.sum() / c.sum(); D = len(s)
    return float(m), float(np.sqrt(((s - m * c) ** 2).sum() * D / max(D - 1, 1)) / c.sum())

OUTROWS = []
def emit(section, rows):
    for r in rows: OUTROWS.append((section, len(OUTROWS), json.dumps(r, default=lambda x: None if x != x else float(x))))

def metrics(E, designs, by, section):
    rows = []
    for k, ix in E.groupby(by, observed=True).indices.items():
        if len(ix) < 300: continue
        S = E.iloc[ix]; y = S.y.values.astype(float); day = pd.factorize(S.d)[0]
        k = k if isinstance(k, tuple) else (k,)
        for des in designs:
            p = S["h_" + des].values.astype(float)
            d_b, se = day_se(ll(S.h_b.values.astype(float), y) - ll(p, y), day)
            r = dict(zip(by, k)); r.update(design=des, n=int(len(S)), hit=round(float(y.mean()), 4), pred=round(float(p.mean()), 4),
                     logloss=round(float(ll(p, y).mean()), 5), auc=round(auc(p, y), 4), gain_vs_b=round(d_b, 5), se=round(se, 5),
                     sd=round(float(p.std()), 4), p05=round(float(np.quantile(p, .05)), 3), p95=round(float(np.quantile(p, .95)), 3))
            rows.append(r)
    emit(section, rows); return rows

def calib(E, des, by, section, edges=np.array([0, .1, .2, .3, .4, .45, .48, .5, .52, .55, .6, .7, .8, .9, 1.01])):
    T = E[by].copy(); p = E["h_" + des].values.astype(float)
    T["bin"] = edges[np.searchsorted(edges, p, side="right") - 1]; T["p"] = p; T["y"] = E.y.values.astype(float)
    g = T.groupby(by + ["bin"], observed=True).agg(n=("y", "size"), pred=("p", "mean"), hit=("y", "mean")).reset_index()
    g["design"] = des
    emit(section, g.round(4).to_dict("records"))
    big = g[g.n >= 200].copy(); big["gap"] = (big.hit - big.pred).abs()
    if len(big):
        s = big.groupby(by, observed=True).apply(lambda x: pd.Series({"n": x.n.sum(), "ece": (x.gap * x.n).sum() / x.n.sum(), "maxgap": x.gap.max()}), include_groups=False).reset_index()
        s["design"] = des; emit(section + "_summary", s.round(4).to_dict("records")); return s

TOPN = [1, 2, 3, 5, 7, 10, 15, 20]
def matrix(E, des):
    """top N a day per app, line group, prop, side; ranked by final HP and by final score. Placebo = N random legs of the same day and cell
    (exact finite-population mean / sd, no simulation); price placebo = random legs with the same break-even that month."""
    M = E[np.isfinite(E.be) & (E.app != "fliff_sb")].copy()
    M["grp"] = np.where(M.ltype.isin(["regular", "higher", "lower"]), "main", np.where(M.ltype.isin(["goblin", "demon"]), M.ltype, "alt"))
    M["hp"] = M["h_" + des]; M = M[np.isfinite(M.hp)]
    M["score"] = M.hp / M.be - 1; M["ret"] = M.y / M.be - 1; M["season"] = season(M.d.values)
    M["mon"] = M.d.str[:7]; M["beb"] = (M.be / .02).round()
    pk = M.groupby(["app", "grp", "prop", "side", "mon", "beb"], observed=True)
    M["pr_y"] = pk.y.transform("mean"); M["pr_r"] = pk.ret.transform("mean"); M["pr_rv"] = pk.ret.transform("var").fillna(0); M["pr_yv"] = M.pr_y * (1 - M.pr_y)
    out = []
    A = M.copy(); A["prop"] = "ALL"
    for src in (M, A):
        for rank in ("hp", "score"):
            S = src.sort_values(["app", "grp", "prop", "side", "d", rank, "nk", "line"], ascending=[1, 1, 1, 1, 1, 0, 1, 1], kind="stable")
            S = S.drop_duplicates(["app", "grp", "prop", "side", "d", "nk"])
            cell = ["app", "grp", "prop", "side", "season"]
            g = S.groupby(cell + ["d"], observed=True, sort=False)
            r = g.cumcount().values
            S = S.assign(r=r, nd=g.y.transform("size").values, my=g.y.transform("mean").values, vy=g.y.transform("var").fillna(0).values,
                         mr=g.ret.transform("mean").values, vr=g.ret.transform("var").fillna(0).values)
            for N in TOPN:
                T = S[S.r < N]
                take = np.minimum(T.nd.values, N); fpc = (T.nd.values - take) / np.maximum(T.nd.values - 1, 1)
                T = T.assign(vpy=T.vy * fpc, vpr=T.vr * fpc)
                a = T.groupby(cell, observed=True).agg(n=("y", "size"), days=("d", "nunique"), hit=("y", "mean"), roi=("ret", "mean"), be=("be", "mean"),
                        hp=("hp", "mean"), ply=("my", "mean"), plr=("mr", "mean"), vpy=("vpy", "sum"), vpr=("vpr", "sum"),
                        pry=("pr_y", "mean"), prr=("pr_r", "mean"), pryv=("pr_yv", "sum"), prrv=("pr_rv", "sum")).reset_index()
                a = a[a.n >= 40]
                a["ply95"] = a.ply + 1.645 * np.sqrt(a.vpy) / a.n; a["plr95"] = a.plr + 1.645 * np.sqrt(a.vpr) / a.n
                a["prr95"] = a.prr + 1.645 * np.sqrt(a.prrv) / a.n; a["pry95"] = a.pry + 1.645 * np.sqrt(a.pryv) / a.n
                a["rank"] = rank; a["top"] = N; a["per_day"] = a.n / a.days
                out.append(a.drop(columns=["vpy", "vpr", "pryv", "prrv"]))
    R = pd.concat(out, ignore_index=True)
    emit("matrix", R.round(4).to_dict("records"))
    key = ["app", "grp", "prop", "side", "rank", "top"]
    a = R[R.season == "2025-26"].set_index(key); b = R[R.season == "2026-27"].set_index(key); j = a.join(b, how="inner", lsuffix="_25", rsuffix="_26")
    above = (j.roi_25 > 0) & (j.roi_26 > 0)
    beat = above & (j.roi_25 > j.plr95_25) & (j.roi_26 > j.plr95_26)
    price = beat & (j.roi_25 > j.prr95_25) & (j.roi_26 > j.prr95_26)
    j = j.reset_index(); summ = []
    for (app, grp, rank), ix in j.groupby(["app", "grp", "rank"]).indices.items():
        summ.append(dict(app=app, grp=grp, rank=rank, cells=int(len(ix)), above_both=int(above.values[ix].sum()), beat_placebo=int(beat.values[ix].sum()), beat_price_placebo=int(price.values[ix].sum())))
    emit("matrix_summary", summ)
    keep = j[beat.values].copy(); keep["price_ok"] = price.values[beat.values]
    cols = key + ["price_ok"] + [f"{c}_{s}" for s in ("25", "26") for c in ("n", "per_day", "hit", "be", "roi", "plr95", "prr95")]
    emit("matrix_both", keep[cols].round(4).to_dict("records"))
    log("matrix cells", len(R), "both-season above+placebo", int(beat.sum()), "price placebo", int(price.sum()))
    return summ

# ------------------------------------------------------------------ run
def save(c):
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {OUT}")
        cur.execute(f"CREATE TABLE {OUT} (section text, row_no int, data jsonb)")
        with cur.copy(f"COPY {OUT} FROM STDIN") as cp:
            for r in OUTROWS: cp.write_row(r)
        cur.execute(f"SELECT count(*), pg_total_relation_size('{OUT}')/1048576 FROM {OUT}"); log("saved rows, MB", cur.fetchone())

def score_live(c, date):
    """live mode: one date, no outcome column, frozen parameters of that month."""
    month = date[:7]
    B = load_base(c, f"game_date='{date}'")
    with c.cursor() as cur:
        cur.execute(f"SELECT data FROM {OUT} WHERE section='params' AND data->>'month'<=%s ORDER BY data->>'month' DESC LIMIT 1", (month,))
        P = cur.fetchone()[0]
    L = build(load_legs(c, f"game_date='{date}'", outcomes=False), B, P["phid"])
    hp, be, sc = final_of(L, deser(P["c"]), deser(P["r"]), P["design"])
    return L, hp, be, sc

def main():
    import signal; signal.alarm(int(os.environ.get("MAX_MIN", "40")) * 60)     # hard stop: shared runner minutes
    c = conn()
    if STAGE == "live":
        L, hp, be, sc = score_live(c, os.environ["DATE"])
        T = L[["app", "nk", "prop", "line", "side", "ltype"]].assign(final_hp=hp.round(4), final_score=sc.round(4))
        print(T.sort_values("final_score", ascending=False).head(40).to_string(index=False)); return
    where = "game_date BETWEEN '2024-10-01' AND '2026-12-31'" if STAGE == "all" else "game_date BETWEEN '2026-10-20' AND '2026-11-20'"
    B = load_base(c, where); log("base", len(B["t"]), "avail", len(B["av"]))
    PHID = phi_defaults(B)
    raw = load_legs(c, where); log("legs", len(raw))
    L = build(raw, B, PHID); del raw; log("features built; with baseline", round(float(L.has.mean()), 3), "with HP", round(float(L.hp_ok.mean()), 3))
    cov = L.assign(season=season(L.d.values)).groupby(["season", "app", "ltype"]).agg(n=("d", "size"), base=("has", "mean"), hp=("hp_ok", "mean"), priced=("at", lambda s: (s == 0).mean()),
            ladder=("at", lambda s: (s == 1).mean()), consensus=("at", lambda s: (s == 2).mean())).reset_index()
    emit("coverage", cov.round(4).to_dict("records"))
    E = L[L.hp_ok & L.won.notna()].sort_values("d", kind="stable").reset_index(drop=True)
    E["y"] = E.won.astype(np.int8)
    o = (E.side == "O").values
    yo = np.where(o, E.y, 1 - E.y).astype(float)
    w = 1 / E.groupby(["ui"]).ui.transform("size").values          # one physical outcome = weight 1
    month = E.d.str[:7].values; months = sorted(set(month))
    first = 2 if STAGE == "all" else 1
    day = E.d.values
    starts = {m: int(np.searchsorted(day, m + "-01")) for m in months}
    ends = {m: int(np.searchsorted(day, m + "-32")) for m in months}
    log("graded legs with HP", len(E), "months", len(months))
    designs = ["a_core", "a_adj", "b", "c", "c_nobase", "c_app"]
    MATS = {d: (design_X(E, d), cell_keys(E, d)) for d in designs}
    def walk(des, lam, upto=None):
        (X, pri), (g1, g2) = MATS[des]
        po = np.full(len(E), np.nan); warm = {}; pars = {}
        for m in months[first:]:
            if upto and m >= upto: break
            s, e = starts[m], ends[m]
            warm = fit_design(X[:s], pri, yo[:s], w[:s], None if g1 is None else g1[:s], g2[:s], lam, warm)
            po[s:e] = apply_design(X[s:e], pri, None if g1 is None else g1[s:e], g2[s:e], warm); pars[m] = warm
        return po, pars
    # ---- tune the shrinkage of c on months before the hold-out only
    lams = {}
    tune_from = int(np.searchsorted(day, "2025-07-01"))
    if STAGE == "all":
        for lam in (30., 300., 3000.):
            po, _ = walk("c", lam, upto=HOLD[:7])
            s = np.isfinite(po) & (np.arange(len(E)) >= tune_from)
            lams[lam] = float((ll(po[s], yo[s]) * w[s]).sum() / w[s].sum()); log("lambda", lam, "tune logloss", lams[lam])
        LAM = min(lams, key=lams.get)
    else: LAM = 300.
    emit("tuning", [dict(lam=k, logloss=v) for k, v in lams.items()] + [dict(chosen=LAM)])
    PO = {}; PARS = {}
    for des in designs:
        PO[des], PARS[des] = walk(des, LAM if des.startswith("c") else 100.); log("design", des, "done")
    # ---- d: boosted trees on top of b (same features plus identifiers), monthly, seeded
    try:
        try: import lightgbm as lgb
        except ImportError:
            subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm"]); import lightgbm as lgb
        (Xc, _), _k = MATS["c"]
        F = np.column_stack([Xc[:, 1:], E.fam_i, E.lt_i, E["at"], E.app_i, E.nb, E.line.astype(float)]).astype(np.float32)
        po = np.full(len(E), np.nan); rng = np.random.default_rng(7); last = None
        base_b = logit(np.where(np.isfinite(PO["b"]), PO["b"], .5))
        for m in months[first + 1 if STAGE == "all" else first:]:
            s, e = starts[m], ends[m]
            tr = np.flatnonzero(np.isfinite(PO["b"][:s]))
            if len(tr) < 5000: continue
            if len(tr) > 400000: tr = np.sort(rng.choice(tr, 400000, replace=False))
            ds = lgb.Dataset(F[tr], label=yo[tr], weight=w[tr], init_score=base_b[tr], categorical_feature=[9, 10, 11, 12])
            last = lgb.train(dict(objective="binary", num_leaves=15, min_data_in_leaf=2000, learning_rate=.03, lambda_l2=50, feature_fraction=.8,
                                  seed=7, deterministic=True, force_row_wise=True, num_threads=4, verbosity=-1), ds, 150)
            po[s:e] = expit(last.predict(F[s:e], raw_score=True) + base_b[s:e])
        PO["d"] = po; designs.append("d"); log("design d done")
    except Exception as ex:
        log("design d failed", repr(ex))
    # ---- last layer: walk-forward recalibration per app x line type x anchor type on earlier out-of-sample predictions
    rk = recal_key(E); RPAR = {"b": {}, "c": {}}
    for des in ["b", "c"] + (["d"] if "d" in designs else []):
        out = PO[des].copy(); have = np.isfinite(PO[des])
        for m in months[first:]:
            s, e = starts[m], ends[m]
            tr = np.flatnonzero(have[:s])
            if len(tr) < 5000 or not have[s:e].any(): continue
            par = recal_fit(PO[des][tr], yo[tr], w[tr], rk[tr], 100.)
            out[s:e] = recal_apply(PO[des][s:e], rk[s:e], par)
            if des in RPAR: RPAR[des][m] = par
        PO[des + "_r"] = out; designs.append(des + "_r")
    log("recalibration done")
    for des in designs:
        h = np.where(o, PO[des], 1 - PO[des]); E["h_" + des] = h
    E["h_raw_core"] = np.where(o, E.p_core, 1 - E.p_core); E["h_raw_adj"] = np.where(o, E.p_adj, 1 - E.p_adj)
    E["season"] = season(E.d.values); E["fam"] = np.array(FAMS)[E.fam_i.values]; E["atype"] = np.array(ATYPE)[E["at"].values]
    E["be"] = breakevens(E)
    # common evaluation rows: every design has a prediction
    cm = np.ones(len(E), bool)
    for des in designs: cm &= np.isfinite(E["h_" + des].values)
    V = E[cm].reset_index(drop=True); log("common eval rows", len(V))
    metrics(V, designs, ["season"], "m_season")
    for by, sec in ((["season", "app"], "m_app"), (["season", "ltype"], "m_ltype"), (["season", "ltype", "atype"], "m_ltype_atype"),
                    (["season", "app", "ltype"], "m_app_ltype"), (["season", "fam", "ltype"], "m_fam_ltype"), (["season", "atype", "fam"], "m_atype_fam"),
                    (["season", "app", "ltype", "atype", "fam"], "m_cell")):
        metrics(V, ["b_r", "c", "c_nobase", "c_app"] if sec in ("m_cell",) else designs, by, sec)
    Vb = V[np.isfinite(V.h_raw_adj) & np.isfinite(V.h_raw_core)]
    metrics(Vb, ["raw_core", "raw_adj", "a_core", "a_adj", "b_r", "c_r"], ["season", "ltype"], "m_withbase")
    log("metrics done")
    for des in ["a_core", "a_adj", "b_r", "c", "c_r", "c_app", "c_nobase"] + (["d_r"] if "d_r" in designs else []):
        calib(V, des, ["season"], "cal_season")
        calib(V, des, ["season", "ltype"], "cal_ltype")
    for des in ["b_r", "c", "c_app"]:
        calib(V, des, ["season", "app", "ltype", "side"], "cal_cell")
        calib(V, des, ["season", "prop", "side"], "cal_prop")
    log("calibration done")
    # ---- final = lowest 2025-26 log loss among the designs live mode can replay from stored coefficients (b_r, c, c_r); d is a comparison
    cand = ["b_r", "c", "c_r", "c_app"]
    tv = V[V.season == ("2025-26" if STAGE == "all" else "2026-27")]
    pick = min(cand, key=lambda d: ll(tv["h_" + d].values, tv.y.values.astype(float)).mean()) if STAGE == "all" else "c_r"
    emit("chosen", [dict(design=pick, lam=LAM)])
    log("chosen", pick)
    matrix(E[np.isfinite(E["h_" + pick])], pick)
    matrix_key = "h_" + pick
    # per-app score-above-zero legs, for each design (shows how much the selected tail is over-stated)
    for des in ["b_r", "c", "c_nobase", "c_app"]:
        col = "h_" + des; S = V[np.isfinite(V.be) & (V[col] / V.be > 1)]
        a = S.assign(ret=S.y / S.be - 1).groupby(["season", "app", "ltype"]).agg(n=("y", "size"), days=("d", "nunique"), hit=("y", "mean"), pred=(col, "mean"), be=("be", "mean"), roi=("ret", "mean")).reset_index()
        a["design"] = des; emit("positive_score", a.round(4).to_dict("records"))
    # ---- parameters of the chosen design, per month (what live mode loads)
    use_r = pick.endswith("_r"); bd = pick[:-2] if use_r else pick; RP = RPAR[bd] if use_r else {}; blam = 100. if bd == "b" else LAM
    for m in PARS[bd]:
        emit("params", [dict(month=m, design=bd, lam=blam, phid=PHID, base=BASE_TABLE, c=ser(PARS[bd][m]), r=ser(RP.get(m)))])
    save(c)
    # ---- consistency: live mode (one date, no outcomes, fresh queries) against history mode
    res = []
    dates = ["2025-01-15", "2026-01-15", "2026-11-15"] if STAGE == "all" else ["2026-11-15"]
    for dt in dates:
        m = dt[:7]; sub = L[L.d == dt]
        if not len(sub): continue
        h_hp, h_be, h_sc = final_of(sub, PARS[bd][m], RP.get(m), bd)
        lv, l_hp, l_be, l_sc = score_live(c, dt)
        kk = ["app", "nk", "prop", "line", "side", "ltype"]
        h = sub[kk].assign(h=h_hp, s=h_sc); l = lv[kk].assign(lh=l_hp, ls=l_sc)
        j = h.merge(l, on=kk, how="outer")
        both = j.h.notna() & j.lh.notna()
        # truncation: refit the month's parameters from rows before the month only
        s = int(np.searchsorted(day, m + "-01"))
        cut = E.iloc[:s]; X2, pri2 = design_X(cut, bd); k1, k2 = cell_keys(cut, bd)
        p2 = fit_design(X2, pri2, yo[:s].copy(), w[:s].copy(), k1, k2, blam, {})
        a1 = apply_design(*design_X(sub, bd), *cell_keys(sub, bd), p2); a0 = apply_design(*design_X(sub, bd), *cell_keys(sub, bd), PARS[bd][m])
        res.append(dict(date=dt, legs_history=len(h), legs_live=len(l), matched=int(both.sum()), max_abs_hp=float((j.h - j.lh).abs().max()),
                        max_abs_score=float((j.s - j.ls).abs().max()), nan_mismatch=int((j.h.isna() != j.lh.isna()).sum()),
                        refit_from_truncated_data_max_abs=float(np.abs(a1 - a0).max())))
        log("consistency", res[-1])
    OUTROWS.clear(); emit("consistency", res)
    with c.cursor() as cur:
        with cur.copy(f"COPY {OUT} FROM STDIN") as cp:
            for r in OUTROWS: cp.write_row((r[0], r[1], r[2]))
    log("done")

if __name__ == "__main__":
    main()
