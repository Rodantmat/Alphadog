#!/usr/bin/env python3
"""
X2 MLPRED - trained prediction engine for the MAIN stats (minutes, points, rebounds, assists, threes, turnovers, PRA, PR, PA, RA, fantasy). RESEARCH ONLY.

Reads existing tables only. Writes ONLY nba_research.x2_mlpred_* (STAGE=full, curves). Documentation: nba/research/X2_MLPRED_R1.md.
Raw loading, the as-of player features and the as-of injury statuses are imported unchanged from nba/x2_bv2_core.py (its sha256 is printed), so the engine can be
adopted inside that code path. Everything else is here.
CORE layer = no injury report, no market data. DAY layer = CORE + official injury report published at or before the fixed cut-off (X.cutoffs).
Walk-forward: every number for a test block comes from models fitted on games dated before the first day of the block.

env STAGE = tune    hyper-parameters, on dates before 2026-10-01 only (writes nothing)
            sample  a few test blocks end to end (writes nothing)
            full    all blocks, model comparison, benchmark against the posted line, leak audit, storage
            curves  history length, recency weighting, retraining frequency, market-informed variant (writes x2_mlpred_eval only)
"""
import hashlib, json, os, subprocess, sys, time, warnings
warnings.filterwarnings("ignore")
SYN = os.environ.get("SYN") == "1"      # local synthetic test, never set on the runner
if not SYN: subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0", "numba"])
import numpy as np, pandas as pd, lightgbm as lgb
from scipy import stats as st
from scipy.optimize import nnls
import x2_bv2_core as X

STAGE = os.environ.get("STAGE", "sample"); log = X.log; NT = int(os.environ.get("NTH", 0)) or os.cpu_count(); SCH = "nba_research.x2_mlpred"
BT = ["pts", "reb", "ast", "fg3m", "tov", "stl", "blk"]                         # modelled base stats
CB = {k: X.CW[k] for k in ("pra", "pr", "pa", "ra", "fantasy")}
TG = BT + list(CB); EV = ["pts", "reb", "ast", "fg3m", "tov", "pra", "pr", "pa", "ra", "fantasy"]
KM = {"pts": 75, "reb": 40, "ast": 32, "fg3m": 16, "tov": 16, "stl": 12, "blk": 14, "pra": 110, "pr": 95, "pa": 95, "ra": 55, "fantasy": 130}   # ladder top
LEG = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "turnovers": "tov", "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "fantasy_points": "fantasy", "fantasy_score": "fantasy"}
P = lambda x: pd.Period(x, "M")
E = lambda k, d: type(d)(os.environ.get(k, d))
# hyper-parameters: chosen with STAGE=tune on 2024-25 and 2025-26 only
HP = dict(hl=E("HL", 250.), leaves=E("LEAVES", 16), lr=.04, mind=E("MIND", 200), r_min=E("RMIN", 400), r_st=E("RST", 450))
FOLDS = [("2024-01", "2024-02"), ("2024-03", "2024-06"),                        # warm-up blocks: out-of-fold rows for stacking / dispersion / calibration only
         ("2024-10", "2024-11"), ("2024-12", "2025-01"), ("2025-02", "2025-03"), ("2025-04", "2025-06"),
         ("2025-10", "2025-11"), ("2025-12", "2026-01"), ("2026-02", "2026-03"), ("2026-04", "2026-06"),
         ("2026-10", "2026-10"), ("2026-11", "2026-11"), ("2026-12", "2026-12")]
OUT = {}
def show(nm, df, n=60):
    print(f"\n### {nm} ({len(df)} rows)\n" + df.head(n).to_csv(index=False, sep="|", float_format="%.4g").rstrip(), flush=True); OUT[nm] = df


# ------------------------------------------------------------------ extra as-of features
def asof_ew(ent, day, val, rent, rday, hl, k0):
    """shrunk decayed mean of val over the entity's rows dated STRICTLY before the row's day (ordered target encoding: no row can see its own outcome)"""
    g = pd.DataFrame({"e": ent, "d": day, "v": val, "n": 1.}).groupby(["e", "d"], sort=True)[["v", "n"]].sum()
    e = g.index.get_level_values(0).values.astype(np.int64); d = g.index.get_level_values(1).values.astype(np.int64); V = g.values.astype(float).copy()
    S, _ = X._ew(V, np.zeros_like(V), e, np.zeros(len(e), np.int64), np.array([.5 ** (1 / hl)]), 1.); S = S[:, 0]
    i = X.lookup(e, d, np.asarray(rent, np.int64), rday); J = np.maximum(i, 0); return np.where(i >= 0, S[J, 0] / (S[J, 1] + k0), 0.)

def extra(rows, y, played, FX, S, ex):
    """CORE feature matrix. ex: age anchor per player, travel per game and team (schedule facts)"""
    F = FX["F"]; n = len(rows); D = X.dn(rows.d); C = {}; f_ = {s: j for j, s in enumerate(X.FULL)}
    for k in X.MINF1: C[k] = F[k].values
    mp0 = .35 * F.min_ew2.values + .3 * F.min_ew5.values + .35 * F.min_ew20.values; mp0 = np.where(np.isfinite(mp0), np.maximum(mp0, 1.), 10.); C["mp0"] = mp0
    sk = np.sort(S.tid.values.astype(np.int64) * 100000 + X.dn(S.d)); before = lambda t_, k: (np.searchsorted(sk, t_, "left") - np.searchsorted(sk, t_ - k, "left")).astype(float)      # schedule density, public in advance
    a, b = rows.tid.values.astype(np.int64) * 100000 + D, rows.opp.values.astype(np.int64) * 100000 + D
    for k in (3, 5, 7, 14): C[f"g_prev{k}"] = before(a, k)
    C["opp_g_prev3"] = before(b, 3); C["opp_b2b"] = before(b, 1)
    C["age"] = (D - rows.pid.map(ex["born"]).values.astype(float)) / 365.25
    z = rows[["gid", "tid"]].merge(ex["travel"], on=["gid", "tid"], how="left"); C["travel_km"] = z.km.values; C["tz"] = z.tz.values
    for s in X.BASE: C["r_" + s] = FX["rs"][:, f_[s]] * 36
    for s in ("pts", "reb", "ast", "fg3m", "tov", "stl", "blk", "fga", "fg3a", "fta"):
        for k in (0, 2, 4): C[f"r{X.HL[k]}_{s}"] = FX["R"][:, k, f_[s]]
        C["l3_" + s] = FX["mg"][s]; C["vr_" + s] = FX["vr"][s]
    C["vr_min"] = FX["vr"]["min"]
    for s in ("pts", "reb", "ast", "fg3m", "tov", "fg2a", "fg3a", "fta", "oreb", "dreb", "blk"): C["of_" + s] = FX["of"][:, f_[s]]; C["op_" + s] = FX["ofp"][:, f_[s]]
    for s in ("pts", "fg3m", "ftm"): C["comp_" + s] = FX["comp"][s] * 36
    for s in ("pts", "reb", "ast", "fg3m", "fga"): C["e_" + s] = mp0 * FX["rs"][:, f_[s]]
    # recent error of the plain formula: by player (his id, target-encoded in time order), by opponent, league-wide
    pl = played & np.isfinite(FX["rs"][:, 0]); dd = D[pl]
    for s in ("min", "pts", "reb", "ast", "fg3m", "tov"):
        e0 = mp0 if s == "min" else np.maximum(mp0 * FX["rs"][:, f_[s]] * (.5 * FX["of"][:, f_[s]] + .5 * FX["ofp"][:, f_[s]]), .003); res = y[s].values[pl] - e0[pl]
        C["tp_" + s] = asof_ew(rows.pid.values[pl], dd, res, rows.pid.values, D, 25, 15); C["tl_" + s] = asof_ew(np.ones(pl.sum(), int), dd, res, np.ones(n, int), D, 12, 300)
        if s != "min": C["to_" + s] = asof_ew(rows.opp.values[pl], dd, res, rows.opp.values, D, 15, 60)
    nm = list(C); M = np.column_stack([np.asarray(C[k], np.float32) for k in nm]); M[~np.isfinite(M)] = np.nan; return nm, M, mp0

def day_extra(rows, FX, status, mp0, D):
    """DAY features: X.day_features + the shot / assist / rebound volume the available team-mates bring. NaN before 2024-10: no reports exist"""
    A = X.day_features(rows, FX, status, mp0); miss = np.nan_to_num(FX["F"].missed.values); s1 = rows.src.values == 1; f_ = {s: j for j, s in enumerate(X.FULL)}
    w = np.select([np.isin(status, ["O", "D"]), (status == "N") & (miss >= 1), (status == "") & (miss >= 5)], [1., .7, .7], 0.); act = (1 - w) * s1 * np.maximum(0, 1 - .1 * miss)
    code = pd.factorize(rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100)[0]
    for k in ("fga", "ast", "reb"):
        own = mp0 * FX["rs"][:, f_[k]]; v = act * own; tot = np.bincount(code, v)[code] - v; A["oth_" + k] = tot; A["share_" + k] = own / np.maximum(own + tot, 1)
    ab = pd.DataFrame({"gid": rows.gid.values, "tid": rows.tid.values, "v": w * s1 * X.fade(miss) * np.nan_to_num(FX["F"].min_ew10.values)}).groupby(["gid", "tid"]).v.sum()
    A["opp_out_min"] = ab.reindex(pd.MultiIndex.from_arrays([rows.gid.values, rows.opp.values])).values
    M = A.values.astype(np.float32); M[(D < "2024-10-01").values] = np.nan; return list(A.columns), M


# ------------------------------------------------------------------ ladders
def nb_cdf(mu, phi, K):
    """P(X<=k), k=0..K-1, negative binomial with mean mu and variance mu*phi"""
    mu = np.maximum(np.asarray(mu, float), .003); ph = np.maximum(np.asarray(phi, float), 1.02); r = mu / (ph - 1); q = 1 - 1 / ph; out = np.empty((len(mu), K), np.float32); p = np.exp(-r * np.log(ph)); c = p.copy(); out[:, 0] = c
    for k in range(1, K): p = p * (k - 1 + r) / k * q; c = c + p; out[:, k] = c
    return np.minimum(out, 1.)
def raw_cdf(s, mu, phi, K):
    if s != "fantasy": return nb_cdf(mu, phi, K)
    k = np.arange(K)[None, :]; mu = np.maximum(mu, .05)[:, None]; phi = np.maximum(phi, .2)[:, None]; return st.gamma.cdf(np.maximum(k, 1e-9), mu / phi, scale=phi).astype(np.float32)
def gmap(F, G):
    x = np.clip(F, 0, 1) * 50; i = np.minimum(x.astype(np.int32), 49); f = x - i; r = np.arange(len(F))[:, None]; return (G[r, i] * (1 - f) + G[r, i + 1] * f).astype(np.float32)
def yi(s, v): return np.clip(np.ceil(np.nan_to_num(v) - 1e-9), 0, KM[s] - 1).astype(int)          # fantasy score: the ladder is P(score <= k) at whole k
def at(F, k): return np.where(k < 0, 0., F[np.arange(len(F)), np.clip(k, 0, F.shape[1] - 1)])
def crps(F, y): return ((F - (y[:, None] <= np.arange(F.shape[1])[None, :])) ** 2).sum(1)
def nlog(F, y): return -np.log(np.maximum(at(F, y) - at(F, y - 1), 1e-4))
def median(F): return (F >= .5).argmax(1).astype(float)
def halfline(F): return np.abs(F - .5).argmin(1) + .5          # the engine's own 'posted line': the half point whose P(over) is closest to one half
def quant(F, q): k = (F >= q).argmax(1); hi = at(F, k); lo = at(F, k - 1); return k - 1 + np.clip((q - lo) / np.maximum(hi - lo, 1e-6), 0, 1)
def pit_map(u): z = np.sort(u); G = (np.searchsorted(z, X.UG, "right") + 150 * X.UG) / (len(z) + 150); G[0] = 0; G[-1] = 1; return G
RU = None
def pit(F, y, m): lo = at(F, y - 1); return lo + RU[m] * (at(F, y) - lo)


# ------------------------------------------------------------------ models
def PB(): return dict(verbosity=-1, num_leaves=HP["leaves"], learning_rate=HP["lr"], min_data_in_leaf=HP["mind"], feature_fraction=.4, bagging_fraction=.7, bagging_freq=1, lambda_l2=10., max_bin=127, feature_pre_filter=False, seed=7, deterministic=True, force_col_wise=True, num_threads=NT)
class Data:
    """one binned training matrix shared by all targets of a block"""
    def __init__(s, M, idx, w): s.M = M; s.i = idx; s.w = w; s.ds = lgb.Dataset(M[idx], label=np.zeros(len(idx)), weight=w, params=PB(), free_raw_data=False).construct()
    def gbm(s, y, obj, rounds, off=None, te=None, **k):
        """off = full-length offset (link scale); without it the model starts from the weighted mean / median"""
        p = PB(); p.update(objective=obj, **k); c = 0.
        if off is None: a = np.average(y, weights=s.w); c = np.log(max(a, 1e-3)) if obj == "poisson" else a if obj == "regression" else float(np.median(y)); ini = np.full(len(y), c)
        else: ini = off[s.i]
        s.ds.set_label(np.asarray(y, float)); s.ds.set_init_score(ini); b = lgb.train(p, s.ds, rounds); r = b.predict(s.M[te], raw_score=True, num_threads=NT) + (c if off is None else off[te]); return (np.exp(np.clip(r, -8, 6)) if obj == "poisson" else r), b
    def forest(s, y, te, trees=80):
        """quantile regression forest leaves. Needs a dataset without initial scores: call before gbm()"""
        p = PB(); p.update(objective="regression", boosting="rf", num_leaves=160, min_data_in_leaf=60, feature_fraction=.35, bagging_fraction=.5, bagging_freq=1, lambda_l2=0.)
        s.ds.set_label(np.asarray(y, float)); b = lgb.train(p, s.ds, trees); return b.predict(s.M[s.i], pred_leaf=True, num_threads=NT).astype(np.int32), b.predict(s.M[te], pred_leaf=True, num_threads=NT).astype(np.int32)
def leaf_cdf(ltr, lte, yk, w, K):
    """average over trees of the weighted outcome distribution in the row's leaf"""
    out = np.zeros((len(lte), K), np.float32)
    for j in range(ltr.shape[1]):
        L = int(max(ltr[:, j].max(), lte[:, j].max())) + 1; H = np.cumsum(np.bincount(ltr[:, j] * K + yk, w, L * K).reshape(L, K), 1); H /= np.maximum(H[:, -1:], 1e-9); out += H[lte[:, j]].astype(np.float32)
    return out / ltr.shape[1]
def weights(D, m0, idx, hl): return .5 ** ((m0 - D.iloc[idx]).dt.days.values / hl) if hl else np.ones(len(idx))
def stack_w(A, y, w, lam=.02):
    """non-negative weights, shrunk to the equal average, free sum (absorbs level)"""
    k = A.shape[1]; sw = np.sqrt(w); s = lam * np.sqrt((A ** 2).mean() * len(A)); return nnls(np.vstack([A * sw[:, None], s * np.eye(k)]), np.concatenate([y * sw, np.full(k, s / k)]))[0]
def formula(FX, s, mp): return sum(formula(FX, k, mp) * v for k, v in CB[s].items()) if s in CB else X.mu_formula(FX, s, mp)

class Layer:
    """walk-forward store of one layer (CORE or DAY)"""
    def __init__(s, name, M, names, rf):
        N = len(M); nan = lambda: np.full(N, np.nan); s.name = name; s.M = M; s.names = names; s.rf = rf; s.mp = nan(); s.mc = {"l2": nan(), "l1": nan()}; s.c = {t: {} for t in TG}; s.mu = {t: nan() for t in TG}; s.ph = {t: nan() for t in TG}
        s.gb = {t: np.full(N, -1) for t in TG}; s.cal = []; s.oof = np.zeros(N, bool); s.RF = {}; s.w = []; s.imp = {}; s.art = {}
    def col(s, t, m): return s.c[t].setdefault(m, np.full(len(s.M), np.nan))

def run_fold(L, fi, fold, ctx):
    """fit everything on rows dated before the block, predict the block"""
    y, played, FX, D, ym, mp0 = (ctx[k] for k in ("y", "played", "FX", "D", "ym", "mp0")); m0 = P(fold[0]).start_time; te = np.flatnonzero(((ym >= P(fold[0])) & (ym <= P(fold[1]))).values); tr = np.flatnonzero(played & (D < m0).values); w = weights(D, m0, tr, HP["hl"]); t0 = time.time(); size = 0
    past = np.flatnonzero(played & L.oof & (D < m0).values); wp = weights(D, m0, past, HP["hl"]) if len(past) else None; dt = Data(L.M, tr, w); last = fi == len(ctx["folds"]) - 1
    if L.rf:
        for s in EV: a, b = dt.forest(y[s].values[tr], te); F = leaf_cdf(a, b, yi(s, y[s].values[tr]), w, KM[s]); L.RF[(s, fi)] = F; L.col(s, "rf")[te] = (1 - F).sum(1) - (.5 if s == "fantasy" else 0.)
    trf = time.time() - t0; ymin = y["min"].values
    for ob, k in (("l1", "l1"), ("regression", "l2")): v, b = dt.gbm(ymin[tr], ob, HP["r_min"], te=te); L.mc[k][te] = np.clip(v, .5, 44); size += len(b.model_to_string())
    if last: L.imp["min"] = b.feature_importance("gain")
    L.mp[te] = .5 * L.mc["l2"][te] + .5 * L.mc["l1"][te]; mpa = np.where(np.isfinite(L.mp), L.mp, mp0)       # rows older than the first block keep the plain recency average
    for s in TG:
        ys = np.maximum(y[s].values, 0); f0 = np.maximum(formula(FX, s, mpa), .003); L.col(s, "formula")[te] = f0[te]
        if s in BT: v, b = dt.gbm(ys[tr], "poisson", HP["r_st"], np.log(f0), te); L.col(s, "rate")[te] = v; size += len(b.model_to_string())
        v, b = dt.gbm(ys[tr], "poisson", HP["r_st"], te=te); L.col(s, "direct")[te] = v; size += len(b.model_to_string())
        if last: L.imp[s] = b.feature_importance("gain")
    for s in CB: L.col(s, "rate")[te] = np.maximum(sum(L.c[k]["rate"][te] * v for k, v in CB[s].items()), .05)
    tb = time.time() - t0 - trf
    # stacking weights, dispersion and calibration: earlier blocks' out-of-fold rows only
    for s in TG:
        nm = [k for k in ("formula", "rate", "direct", "rf") if k in L.c[s]]; A = np.column_stack([L.c[s][k] for k in nm]); W = stack_w(A[past], y[s].values[past], wp) if len(past) > 3000 else np.array([0. if k == "formula" else 1. for k in nm]) / (len(nm) - 1)
        L.mu[s][te] = np.maximum(A[te] @ W, .01); z = dict(zip(nm, W)); L.w.append((L.name, fold[0], s, *[float(z.get(k, np.nan)) for k in ("formula", "rate", "direct", "rf")]))
        if len(past) < 3000: L.ph[s][te] = 3.5 if s in ("pts", "pra", "pr", "pa", "fantasy") else 1.4; continue
        mu = L.mu[s]; r2 = (y[s].values - mu) ** 2 / np.maximum(mu, .05); cap = np.quantile(r2[past], .999); Z = X.xphi(FX, s, mu, mpa); b = X.fit(Z[past], np.minimum(r2[past], cap) + 1e-3, {"objective": "gamma", "num_leaves": 7}, 80, wp)
        L.ph[s][te] = np.clip(X.pred(b, Z[te]), 1.02 if s != "fantasy" else .2, 30); size += len(b); X._BC.clear()
        q = past[L.mp[past] >= 8]; F = raw_cdf(s, mu[q], L.ph[s][q], KM[s]); u = pit(F, yi(s, y[s].values[q]), q); cuts = np.quantile(mu[q], [.25, .5, .75, .9]); bb = np.searchsorted(cuts, mu[q])
        for k in range(5): L.cal.append((L.name, fold[0], s, k, float(cuts[k - 1]) if k else 0., int((bb == k).sum()), pit_map(u[bb == k])))
        L.gb[s][te] = len(L.cal) - 5 + np.searchsorted(cuts, mu[te])
    L.oof[te] = True; L.art[fold[0]] = (len(tr), round(time.time() - t0, 1), round(trf, 1), round(tb, 1), size)
def ladder(L, s, i, cal=True):
    F = raw_cdf(s, L.mu[s][i], L.ph[s][i], KM[s])
    return gmap(F, np.array([x[6] for x in L.cal] + [X.UG])[L.gb[s][i]]) if cal else F


# ------------------------------------------------------------------ data
def load(c):
    if SYN: import syn; return syn.load()
    raw = X.load(c); log("raw loaded", {k: len(v) for k, v in raw.items()})
    a = X.q(c, "SELECT player_id::bigint pid, max(game_date - (age*365.25)::int)::date born FROM nba_research.x2_signals_player WHERE age IS NOT NULL GROUP BY 1"); born = dict(zip(a.pid, X.dn(a.born)))
    return raw, dict(born=born, g=X.q(c, "SELECT game_id::bigint gid, home_travel_km hk, away_travel_km ak, home_tz_change hz, away_tz_change az, CASE WHEN line_ts_utc < tip_utc THEN spread_home END sp, CASE WHEN line_ts_utc < tip_utc THEN total END tot FROM nba_research.x2_signals_game").drop_duplicates("gid"))
def build(raw, ex, stat, before=None):
    """features for every candidate. before = D: nothing dated >= D is visible except the schedule (live path)"""
    h, t, S = X.prep(raw, before); ro = raw["ro"] if before is None else raw["ro"][raw["ro"].d <= before]; S = S[S.d <= (h.d.max() if before is None else before)]
    rows = X.universe(h, S, ro, True); rows["posg"] = rows.pid.map(dict(zip(raw["pos"].pid, raw["pos"].pos.astype(str).str[0]))).fillna("F"); y = rows[["pid", "gid"]].merge(X.outcomes(h)[["pid", "gid", "min", "starter"] + X.BASE + list(X.CW)], on=["pid", "gid"], how="left"); played = y["min"].notna().values
    FX = X.features(h, t, S, rows); FX["src1"] = rows.src.values == 1; FX = X.add_vacancy(h, t, rows, FX, played); g = ex["g"]
    z = pd.concat([S.loc[S.home == b, ["gid", "tid"]].merge(g[["gid", k, q]].rename(columns={k: "km", q: "tz"}), on="gid") for b, k, q in ((1, "hk", "hz"), (0, "ak", "az"))]).drop_duplicates(["gid", "tid"])
    cn, C, mp0 = extra(rows, y, played, FX, S, dict(born=ex["born"], travel=z)); D = rows.d; status = stat(rows, raw); an, A = day_extra(rows, FX, status, mp0, D)
    return dict(rows=rows, y=y, played=played, FX=FX, D=D, ym=D.dt.to_period("M"), mp0=mp0, cn=cn, C=C, an=an, A=A, status=status, h=h, folds=FOLDS, ex=ex)
def statuser(c):
    if SYN: import syn; return syn.status
    cache = {}
    def f(rows, raw):
        dts = [d for d in sorted(rows.d.unique()) if d >= pd.Timestamp("2024-10-01")]
        if "rep" not in cache: cache["rep"] = X.load_reports(c, dts[0], dts[-1]); cache["nm"] = X.load_names(c); log("injury report rows", len(cache["rep"]))
        s, _ = X.statuses(rows, cache["rep"], X.cutoffs(raw, dts), cache["nm"]); s[(rows.d < "2024-10-01").values] = ""; return s
    return f


# ------------------------------------------------------------------ evaluation
def boot(d, v, B=600):
    """day-block bootstrap 95% interval of a mean"""
    k = pd.factorize(np.asarray(d))[0]; s = np.bincount(k, v); n = np.bincount(k); i = np.random.default_rng(5).integers(0, len(s), (B, len(s))); m = s[i].sum(1) / n[i].sum(1); return float(np.quantile(m, .025)), float(np.quantile(m, .975))
def ladder_cal(F, yk, mu):
    """calibration of P(stat > k) pooled over rungs at .5/.75/1/1.25/1.5 x the mean: logit slope and mean absolute bucket gap"""
    pp, vv = [], []
    for m in (.5, .75, 1, 1.25, 1.5): k = np.floor(mu * m).astype(int); pp.append(1 - at(F, k)); vv.append(yk > k)
    p = np.clip(np.concatenate(pp), .005, .995); v = np.concatenate(vv).astype(float); b = X.logit_fit(X.lgt(p), v, 1e-6)[1]; q = np.minimum((p * 20).astype(int), 19); return b, np.abs(np.bincount(q, p, 20) - np.bincount(q, v, 20)).sum() / len(p)
def met(F, yk, yv, mu): a, b = ladder_cal(F, yk, mu); return (np.abs(yv - mu).mean(), np.sqrt(((yv - mu) ** 2).mean()), (mu - yv).mean(), np.abs(yv - median(F)).mean(), nlog(F, yk).mean(), crps(F, yk).mean(), a, b)
def auc(p, y): r = st.rankdata(p); n1 = y.sum(); n0 = len(y) - n1; return (r[y == 1].sum() - n1 * (n1 + 1) / 2) / max(n1 * n0, 1)
def ll(p, y): return -(y * np.log(p) + (1 - y) * np.log(1 - p))

def old_models(c, ctx):
    """prototype (x2_base2) and baseline v2 numbers for the same rows"""
    if SYN: import syn; return syn.old(ctx, TG, sys.modules[__name__])
    key = ctx["rows"][["pid", "gid"]]; res = {}; get = lambda sql: key.merge(X.q(c, sql).drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left"); fs = lambda v: np.array(v.split(","), float); pack = lambda z, cal: dict(mp=z.mp.values, mu={s: z["m_" + s].values for s in TG}, ph={s: z["p_" + s].values for s in TG}, cal=cal)
    pr = X.q(c, "SELECT prop_id i, prop FROM nba_research.x2_base2_props"); pi = dict(zip(pr.prop, pr.i)); cal = X.q(c, "SELECT prop_id i, month m, mu_bin b, mu_from f, array_to_string(g,',') g FROM nba_research.x2_base2_cal ORDER BY 1,2,3"); cb = {k: (g.f.values[1:], np.array([fs(x) for x in g.g])) for k, g in cal.groupby(["i", "m"])}
    for nm, a in (("prototype", ""), ("prototype_abs", "abs_")): res[nm] = pack(get(f"SELECT player_id pid, game_id gid, {a}exp_min mp, " + ", ".join(f"{a}mean[{pi[s]+1}] m_{s}, {a}phi[{pi[s]+1}] p_{s}" for s in TG) + " FROM nba_research.x2_base2"), (lambda s, m: cb.get((pi[s], m))) if not a else None)
    pr = X.q(c, "SELECT prop_id i, prop FROM nba_research.x2_baseline_v2_props"); pv = dict(zip(pr.prop, pr.i))
    cal = X.q(c, f"SELECT layer l, prop_id i, to_char(month,'YYYY-MM') m, array_to_string(cuts,',') f, array_to_string(g,',') g FROM nba_research.x2_baseline_v2_maps WHERE prop_id IN ({','.join(str(pv[s]) for s in TG)})"); cv = {(r.l, r.i, r.m): (fs(r.f), fs(r.g).reshape(5, 51)) for r in cal.itertuples()}
    log("baseline v2 versions", X.q(c, "SELECT formula_version, count(*) n FROM nba_research.x2_baseline_v2_rows GROUP BY 1").to_dict("records"))
    for nm, l in (("v2_core", "C"), ("v2_day", "D")): res[nm] = pack(get("SELECT player_id pid, game_id gid, exp_min mp, " + ", ".join(f"mean[{pv[s]+1}] m_{s}, phi[{pv[s]+1}]/1000.0 p_{s}" for s in TG) + f" FROM nba_research.x2_baseline_v2_rows WHERE layer='{l}'"), lambda s, m, l=l: cv.get((l, pv[s], m)))
    return res
def old_ladder(o, s, i, ym):
    F = raw_cdf(s, np.nan_to_num(o["mu"][s][i], nan=1.), np.nan_to_num(o["ph"][s][i], nan=2.), KM[s])
    if o["cal"] is None: return F
    mm = ym.values[i].astype(str)
    for m in np.unique(mm):
        k = np.flatnonzero(mm == m); z = o["cal"](s, m)
        if z is not None: F[k] = gmap(F[k], z[1][np.searchsorted(z[0], o["mu"][s][i][k])])
    return F

def subsets(ctx, LD):
    """situations known before the game"""
    F = ctx["FX"]["F"]; A = dict(zip(ctx["an"], np.nan_to_num(ctx["A"].T))); tr = np.nan_to_num(F.trend.values); mis = np.nan_to_num(F.missed.values); sg = np.nan_to_num(F.since_gap.values, nan=50); s1 = np.nan_to_num(F.st_l1.values)
    return {"fresh_absence25": A["new_out"] >= 25, "same_pos_absence20": A["new_same"] >= 20, "role_up": tr >= 4, "role_down": tr <= -4, "return": (mis >= 3) | (sg < 3), "minutes_up_vs_l10": np.nan_to_num(LD.mp - F.min_ew10.values) >= 4, "mismatch": F.mis.values >= 9, "b2b": F.b2b.values == 1, "starter_l1": s1 == 1, "bench_l1": s1 == 0}

def forest_rows(LD, ctx, s, i):
    i, back = np.unique(i, return_inverse=True); ym = ctx["ym"]; F = np.zeros((len(i), KM[s]), np.float32); pos = np.full(len(ym), -1); pos[i] = np.arange(len(i))
    for fi, f in enumerate(ctx["folds"]):
        if (s, fi) in LD.RF: te = np.flatnonzero(((ym >= P(f[0])) & (ym <= P(f[1]))).values); k = pos[te]; F[k[k >= 0]] = LD.RF[(s, fi)][k >= 0]
    return F[back]

def ens(ctx, LD, old, s, i):
    """ENSEMBLE ladder and mean: equal-weight pool of this engine, baseline v2 DAY and the quantile forest (weights fixed on the 2024-25 / 2025-26 sample run, before any 2026-27 result)"""
    F = ladder(LD, s, i); V = old_ladder(old["v2_day"], s, i, ctx["ym"]); m = LD.mu[s][i]; mv = old["v2_day"]["mu"][s][i]; bad = ~np.isfinite(mv); V[bad] = F[bad]; mv = np.where(bad, m, mv)
    if not LD.RF: return (F + V) / 2, (m + mv) / 2          # STAGE=bench: two-way blend (the forest ladders are not stored)
    return (F + V + forest_rows(LD, ctx, s, i)) / 3, (m + mv + LD.c[s]["rf"][i]) / 3

def evaluate(ctx, LD, LC, old, pool):
    rows, y, played, D, ym = (ctx[k] for k in ("rows", "y", "played", "D", "ym")); SE = rows.season.values; pm = old["prototype"]["mp"]; have = np.isfinite(pm) & np.isfinite(old["v2_day"]["mp"]); base = np.flatnonzero(played & LD.oof & have & (D >= "2024-10-01").values); seas = [s for s in ("2024-25", "2025-26", "2026-27") if (SE[base] == s).any()]; ymin = y["min"].values
    K = {"plain_recency": ctx["mp0"], **{k: v["mp"] for k, v in old.items()}, "core_l2": LC.mc["l2"], "core": LC.mp, "day_l2": LD.mc["l2"], "day_l1": LD.mc["l1"], "day": LD.mp}; o = []; pm = np.nan_to_num(pm)
    sets = {"all": np.ones(len(rows), bool), "exp<20": pm < 20, "exp20-28": (pm >= 20) & (pm < 28), "exp28+": pm >= 28, **subsets(ctx, LD)}
    for se in seas:
        for nm, m in sets.items():
            i = base[(SE[base] == se) & m[base]]
            if len(i) > 100: e = {k: np.abs(v[i] - ymin[i]) for k, v in K.items()}; o.append([se, nm, len(i), *[v.mean() for v in e.values()], *boot(D.values[i], e["core"] - e["prototype"]), *boot(D.values[i], e["day"] - e["v2_day"]), (LD.mp[i] - ymin[i]).mean()])
    show("minutes_mae", pd.DataFrame(o, columns=["season", "set", "n", *K, "core_minus_proto_lo", "hi", "day_minus_v2day_lo", "hi2", "bias_day"]))
    o, cb, pt, sr = [], [], [], []
    for s in EV:
        yv = y[s].values
        for se in seas:
            i = base[SE[base] == se]; yk = yi(s, yv[i]); Fs = {}; mus = {}; d = D.values[i]
            for nm in old: Fs[nm] = old_ladder(old[nm], s, i, ym); mus[nm] = old[nm]["mu"][s][i]
            for L in (LC, LD): Fs[L.name] = ladder(L, s, i); mus[L.name] = L.mu[s][i]
            Fs["day_no_calibration"] = ladder(LD, s, i, False); mus["day_no_calibration"] = LD.mu[s][i]; rf = forest_rows(LD, ctx, s, i); Fs["day_forest"] = rf; mus["day_forest"] = LD.c[s]["rf"][i]; Fs["day_pool"], mus["day_pool"] = ens(ctx, LD, old, s, i); Fs["day_v2_avg"] = .5 * Fs["day"] + .5 * Fs["v2_day"]; mus["day_v2_avg"] = .5 * mus["day"] + .5 * mus["v2_day"]
            for z in (.3, .5): Fs[f"day_rf{z}"] = (1 - z) * Fs["day"] + z * rf; mus[f"day_rf{z}"] = (1 - z) * mus["day"] + z * mus["day_forest"]
            for nm, F in Fs.items(): o.append((s, se, nm, len(i), *met(F, yk, yv[i], mus[nm])))
            for nm in ("formula", "rate", "direct"): v = LD.c[s][nm][i]; o.append((s, se, "day_mean_" + nm, len(i), np.abs(yv[i] - v).mean(), np.sqrt(((yv[i] - v) ** 2).mean()), (v - yv[i]).mean(), *[np.nan] * 5))
            sc = {nm: (np.abs(median(F) - yv[i]), crps(F, yk), nlog(F, yk)) for nm, F in Fs.items()}
            for a, b in (("core", "prototype"), ("core", "v2_core"), ("day", "prototype"), ("day", "prototype_abs"), ("day", "v2_day"), ("day_pool", "day")): z = [sc[a][k] - sc[b][k] for k in range(3)]; cb.append((s, se, f"{a} - {b}", *[v for x in z for v in (x.mean(), *boot(d, x))]))
            F = Fs["day"]; h_ = np.histogram(pit(F, yk, i), 10, (0, 1))[0] / len(i); lo, hi = (F < .1).sum(1), (F < .9).sum(1); pt.append((s, se, len(i), *h_, float(((yk >= lo) & (yk <= hi)).mean()), float((at(F, hi) - at(F, lo - 1)).mean())))
            for nm, m in sets.items():
                k = m[i]; QQ = ("prototype", "prototype_abs", "v2_day", "core", "day")
                if k.sum() > 150: sr.append((s, se, nm, int(k.sum()), *[sc[q][0][k].mean() for q in QQ], *[sc[q][1][k].mean() for q in QQ], (LD.mu[s][i][k] - yv[i][k]).mean(), ladder_cal(F[k], yk[k], LD.mu[s][i][k])[0]))
        log("evaluated", s)
    show("model_comparison", pd.DataFrame(o, columns=["stat", "season", "model", "n", "mae_mean", "rmse", "bias", "mae_median", "log_score", "crps", "ladder_slope", "ladder_gap"]), 30); show("paired_differences", pd.DataFrame(cb, columns=["stat", "season", "pair", "d_mae", "lo", "hi", "d_crps", "clo", "chi", "d_logs", "llo", "lhi"]), 20)
    show("pit_and_cover", pd.DataFrame(pt, columns=["stat", "season", "n", *[f"d{k}" for k in range(1, 11)], "cover80", "expected"])); show("by_group", pd.DataFrame(sr, columns=["stat", "season", "set", "n", *[a + b for a in ("mae_", "crps_") for b in ("proto", "protoabs", "v2day", "core", "day")], "bias_day", "slope_day"]), 20)

def copula(ctx, L, old):
    """combo ladders three ways: independent sum, Gaussian copula with past residual correlation, and the direct combo model"""
    y, D, ym = ctx["y"], ctx["D"], ctx["ym"]; o = []; rng = np.random.default_rng(2); K3 = ("pts", "reb", "ast"); ns = 300; CN = (("pra", [0, 1, 2]), ("pr", [0, 1]), ("pa", [0, 2]), ("ra", [1, 2]))
    for f in ctx["folds"]:
        te = np.flatnonzero(((ym >= P(f[0])) & (ym <= P(f[1])) & (D >= "2024-10-01")).values & ctx["played"] & np.isfinite(old["prototype"]["mp"]) & (L.gb["pts"] >= 0))[::4]; past = np.flatnonzero(ctx["played"] & L.oof & (D < P(f[0]).start_time).values & (L.gb["pts"] >= 0) & (L.mp >= 8))[::3]
        if len(past) < 700 or not len(te): continue
        R = np.corrcoef(np.array([st.norm.ppf(np.clip(pit(ladder(L, s, past), yi(s, y[s].values[past]), past), .002, .998)) for s in K3])); LS = {s: ladder(L, s, te) for s in K3}; add = lambda nm, cn, F: o.append((f[0], cn, nm, len(te), crps(F, yi(cn, y[cn].values[te])).sum(), nlog(F, yi(cn, y[cn].values[te])).sum(), R[0, 1], R[0, 2], R[1, 2]))
        for nm, C_ in (("independent", np.eye(3)), ("copula", R)):
            z = st.norm.cdf(rng.standard_normal((len(te), ns, 3)) @ np.linalg.cholesky(C_).T); X3 = np.empty((len(te), ns, 3), np.int16)
            for a, s in enumerate(K3):
                for b in range(0, len(te), 500): X3[b:b + 500, :, a] = (z[b:b + 500, :, a][:, :, None] > LS[s][b:b + 500][:, None, :]).sum(2)
            for cn, ix in CN: T = np.minimum(X3[:, :, ix].sum(2), KM[cn] - 1); F = np.bincount(np.repeat(np.arange(len(te)), ns) * KM[cn] + T.ravel(), minlength=len(te) * KM[cn]).reshape(len(te), -1); Fs = (np.cumsum(F, 1) + .5 * (np.arange(KM[cn]) + 1) / KM[cn]) / (ns + .5); add(nm, cn, Fs)
        for cn, _ in CN: add("direct", cn, ladder(L, cn, te))
    if not o: return
    z = pd.DataFrame(o, columns=["block", "stat", "method", "n", "crps", "logs", "r_pts_reb", "r_pts_ast", "r_reb_ast"]); z["period"] = np.where(z.block >= "2026-10", "2026-27", "development"); g = z.groupby(["period", "stat", "method"])[["n", "crps", "logs"]].sum(); g["crps"] /= g.n; g["logs"] /= g.n; show("combos_joint_distribution", g.reset_index()); show("residual_correlation", z.drop_duplicates("block")[["block", "r_pts_reb", "r_pts_ast", "r_reb_ast"]])

def load_legs(c, ctx):
    if SYN: import syn; return syn.legs(ctx, sys.modules[__name__])
    ms = sorted({str(m) for m in ctx["ym"][ctx["D"] >= "2024-10-01"].unique() if any(f[0] <= str(m) <= f[1] for f in ctx["folds"])}); a = []
    for m in ms: a.append(X.q(c, f"SELECT game_date d, app, player_id pid, prop, line, won, stat_actual sa, p_mkt FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog') AND game_date BETWEEN '{m}-01' AND '{P(m).end_time.date()}' AND side='O' AND NOT is_alt AND playable AND stat_actual IS NOT NULL AND player_id IS NOT NULL AND prop IN ({','.join(repr(k) for k in LEG)})"))
    L = pd.concat([z for z in a if len(z)], ignore_index=True); L["d"] = pd.to_datetime(L.d); L["p_mkt"] = pd.to_numeric(L.p_mkt); L["won"] = pd.to_numeric(L.won); return L

def benchmark(c, ctx, LD, LC, old):
    rows, D, ym = ctx["rows"], ctx["D"], ctx["ym"]; L = load_legs(c, ctx); L["prop"] = L["prop"].map(LEG); i0 = np.flatnonzero(ctx["played"] & LD.oof & np.isfinite(old["prototype"]["mp"]) & np.isfinite(old["v2_day"]["mp"])); key = pd.Series(i0, index=pd.MultiIndex.from_arrays([D.values[i0], rows.pid.values[i0]])); key = key[~key.index.duplicated()]
    L["ri"] = key.reindex(pd.MultiIndex.from_arrays([L.d.values, L.pid.values])).values; log("legs", len(L), "share without a prototype row", round(float(L.ri.isna().mean()), 4)); L = L[L.ri.notna()].copy(); L["ri"] = L.ri.astype(int); L["season"] = rows.season.values[L.ri]
    L = L.sort_values(["d", "pid", "prop", "app", "line"]).drop_duplicates(["d", "pid", "prop", "app"]).reset_index(drop=True)
    MD = {"prototype": lambda s, i: old_ladder(old["prototype"], s, i, ym), "v2_day": lambda s, i: old_ladder(old["v2_day"], s, i, ym), "core": lambda s, i: ladder(LC, s, i), "engine_only": lambda s, i: ladder(LD, s, i), "day": lambda s, i: ens(ctx, LD, old, s, i)[0]}      # "day" in the benchmark tables = the ENSEMBLE
    for k in [a + m for m in MD for a in ("p_", "med_", "hl_")] + ["mean_day"]: L[k] = np.nan
    for s, g in L.groupby("prop"):
        i = g.ri.values; ln = g.line.values; whole = np.abs(ln - np.round(ln)) < 1e-6; k = np.floor(ln + 1e-6).astype(int); L.loc[g.index, "mean_day"] = ens(ctx, LD, old, s, i)[1]
        for m, f in MD.items():
            F = f(s, i); hi = at(F, k); lo = np.where(whole, at(F, k - 1), hi)
            if s == "fantasy": hi = lo = at(F, k) * (1 - (ln - k)) + at(F, k + 1) * (ln - k)
            L.loc[g.index, "p_" + m] = np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .005, .995); L.loc[g.index, "med_" + m] = median(F); L.loc[g.index, "hl_" + m] = halfline(F)
    L["join_ok"] = np.abs(np.array([ctx["y"][s].values[i] for s, i in zip(L["prop"], L.ri)]) - L.sa) < .06; show("join_check", L.groupby("prop").join_ok.agg(["size", "mean"]).reset_index())
    one = L.drop_duplicates(["d", "pid", "prop"]).copy(); AE = lambda x, k: np.abs(x.sa - x[k]).values; o = []; sb = subsets(ctx, LD); sp = ctx["ex"]["g"].set_index("gid").sp.reindex(rows.gid.values).values; sb["spread12+ (market)"] = np.nan_to_num(np.abs(sp)) >= 12      # one = PrizePicks first, else Underdog
    for nm, Z in (("all", one), ("no_pushes", one[one.won.notna()]), ("prizepicks", L[L.app == "prizepicks"]), ("underdog", L[L.app == "underdog"])):
        for (s, se), x in Z.groupby(["prop", "season"]):
            if len(x) < 100: continue
            e, m, hl = AE(x, "line"), AE(x, "med_day"), AE(x, "hl_day"); o.append((nm, s, se, len(x), e.mean(), AE(x, "med_prototype").mean(), AE(x, "med_v2_day").mean(), AE(x, "med_core").mean(), m.mean(), AE(x, "hl_prototype").mean(), AE(x, "hl_v2_day").mean(), AE(x, "hl_engine_only").mean(), hl.mean(), (hl - e).mean(), *boot(x.d.values, hl - e), float((hl < e - 1e-9).mean()), float((hl > e + 1e-9).mean()), float((x.mean_day - x.sa).mean()), float((x.line - x.sa).mean())))
    show("line_benchmark", pd.DataFrame(o, columns=["set", "stat", "season", "n", "line", "med_prototype", "med_v2_day", "med_core", "med_day", "half_prototype", "half_v2_day", "half_engine", "half_day", "gap_half_day", "lo", "hi", "engine_closer", "line_closer", "bias_mean", "bias_line"]), 40); o = []
    for nm, m in sb.items():
        x = one[m[one.ri.values]]
        for se, z in x.groupby("season"):
            for grp, pp in (("pts", ["pts"]), ("reb_ast_3pm_tov", ["reb", "ast", "fg3m", "tov"]), ("combos", ["pra", "pr", "pa", "ra"])):
                q = z[z["prop"].isin(pp)]
                if len(q) >= 150: e, h1 = AE(q, "line"), AE(q, "hl_day"); o.append((nm, grp, se, len(q), e.mean(), AE(q, "hl_prototype").mean(), AE(q, "hl_v2_day").mean(), h1.mean(), (h1 - e).mean(), *boot(q.d.values, h1 - e), float((h1 < e).mean()), float((h1 > e).mean())))
    show("line_benchmark_subsets", pd.DataFrame(o, columns=["set", "stats", "season", "n", "line", "prototype", "v2_day", "day", "gap", "lo", "hi", "engine_closer", "line_closer"]), 40); o = []
    # information beyond the line: (actual - line) on (engine - line); weight fitted on earlier seasons and applied to the next one
    for s, x in one.groupby("prop"):
        for se in ("2025-26", "2026-27"):
            a, b = x[x.season < se], x[x.season == se]
            if len(a) < 300 or len(b) < 100: continue
            f = lambda z: (z.sa - z.line).values; g1 = lambda z: (z.mean_day - z.line).values; D2 = lambda z: np.column_stack([np.ones(len(z)), g1(z)]); co = np.linalg.lstsq(D2(a), f(a), rcond=None)[0]; ct = np.linalg.lstsq(D2(b), f(b), rcond=None)[0]; e0 = (f(b) - f(a).mean()) ** 2; e1 = (f(b) - co[0] - co[1] * g1(b)) ** 2
            w1 = np.clip(co[1], 0, 1); am = np.median(f(a) - w1 * g1(a)); eb = np.abs(f(b) - am - w1 * g1(b)); el = AE(b, "line"); o.append((s, se, len(b), co[1], ct[1], np.sqrt(e0.mean()), np.sqrt(e1.mean()), (e1 - e0).mean(), *boot(b.d.values, e1 - e0), el.mean(), (e2 := np.abs(f(b) - np.median(f(a)))).mean(), eb.mean(), *boot(b.d.values, eb - el), *boot(b.d.values, eb - e2)))
    show("information_beyond_line", pd.DataFrame(o, columns=["stat", "test", "n", "weight_fitted", "weight_in_test", "rmse_line_debiased", "rmse_blend", "d_mse", "lo", "hi", "mae_line", "mae_line_level_fixed", "mae_blend", "mlo", "mhi", "vs_fixed_lo", "vs_fixed_hi"])); o = []
    for (ap, se), x0 in L[L.won.notna()].groupby(["app", "season"]):
        for s, x in [("ALL", x0)] + list(x0.groupby("prop")):
            for m in MD:
                p, w = x["p_" + m].values, x.won.values
                if len(x) < 150: continue
                q = x.p_mkt.notna().values; r = [ap, se, s, m, len(x), X.logit_fit(X.lgt(p), w, 1e-6)[1], auc(p, w), ll(p, w).mean(), int(q.sum())]
                if q.sum() > 150: pm = np.clip(x.p_mkt.values[q], .005, .995); r += [auc(p[q], w[q]), auc(pm, w[q]), ll(p[q], w[q]).mean(), ll(pm, w[q]).mean(), *boot(x.d.values[q], ll(p[q], w[q]) - ll(pm, w[q]))]
                else: r += [np.nan] * 6
                o.append(r)
    show("prob_over_line", pd.DataFrame(o, columns=["app", "season", "stat", "model", "n", "slope", "auc", "logloss", "n_mkt", "auc_same", "auc_mkt", "ll_same", "ll_mkt", "d_lo", "d_hi"]), 20); o = []; Z = L[L.won.notna() & L.p_mkt.notna()]
    for te in ("2025-26", "2026-27"):
        for ap in ("prizepicks", "underdog"):
            a, b = Z[(Z.season < te) & (Z.app == ap)], Z[(Z.season == te) & (Z.app == ap)]
            if len(a) < 500 or len(b) < 200: continue
            for m in ("v2_day", "day"):
                g1 = lambda z: X.lgt(np.clip(z.p_mkt.values, .005, .995)); G2 = lambda z: np.column_stack([g1(z), X.lgt(z["p_" + m].values) - g1(z)]); wa, wb = a.won.values, b.won.values; b1 = X.logit_fit(g1(a), wa, 1e-6); b2 = X.logit_fit(G2(a), wa, 1e-6); bt = X.logit_fit(G2(b), wb, 1e-6); p1 = X.sig(b1[0] + b1[1] * g1(b)); p2 = X.sig(b2[0] + G2(b) @ b2[1:]); d = ll(p2, wb) - ll(p1, wb); o.append((ap, te, m, len(b), b2[2], bt[2], d.mean(), *boot(b.d.values, d), auc(p1, wb), auc(p2, wb)))
    if o: show("market_plus_engine", pd.DataFrame(o, columns=["app", "test", "model", "n", "w_engine_fitted", "w_in_test", "d_logloss", "lo", "hi", "auc_mkt", "auc_both"]))


# ------------------------------------------------------------------ leak audit
def leak(raw, ex, stat, ctx):
    """rebuild sampled dates with every result dated on or after the date deleted from the inputs; then retrain on both and compare predictions"""
    o = []; R = ctx["rows"]
    for d in E("LEAKDAYS", "2025-01-15,2026-02-04,2026-11-20,2026-12-01").split(","):
        z = [x for x in R.d.unique() if x >= pd.Timestamp(d)]
        if not z: continue
        d = pd.Timestamp(min(z)); gd = set(raw["h"].gid[raw["h"].d >= d]); cut = {**raw, "h": raw["h"][raw["h"].d < d], "p": raw["p"][~raw["p"].gid.isin(gd)]}; b = build(cut, ex, stat, before=d); m = (b["rows"].d == d).values
        k = R[["pid", "gid"]].reset_index().merge(b["rows"].loc[m, ["pid", "gid"]].assign(j=np.flatnonzero(m)), on=["pid", "gid"]); full = int(((R.d == d) & (R.src != 3)).sum()); i, j = k["index"].values, k.j.values; bad = 0; tot = 0; who = []
        for A, B, nm in ((ctx["C"][i], b["C"][j], ctx["cn"]), (ctx["A"][i], b["A"][j], ctx["an"])): e = ~np.isclose(A, B, rtol=1e-4, atol=1e-4, equal_nan=True); bad += int(e.sum()); tot += e.size; who += [nm[q] for q in np.flatnonzero(e.any(0))]
        pr = []
        for z, q in ((ctx, i), (b, j)): tr = np.flatnonzero(z["played"] & (z["D"] < d).values); dt = Data(np.hstack([z["C"], z["A"]]), tr, weights(z["D"], d, tr, HP["hl"])); pr.append([dt.gbm(np.maximum(z["y"][s].values[tr], 0), ob, 100, te=q)[0] for s, ob in (("min", "regression"), ("pts", "poisson"), ("pra", "poisson"))])
        df = ~(np.isclose(ctx["C"][i], b["C"][j], rtol=1e-4, atol=1e-4, equal_nan=True).all(1) & np.isclose(ctx["A"][i], b["A"][j], rtol=1e-4, atol=1e-4, equal_nan=True).all(1)); debut = b["FX"]["ix"][j] < 0
        o.append((str(d.date()), full, len(k), tot, bad, ",".join(who[:12]), int(df.sum()), int((df & debut).sum()), *[float(np.abs(a - c_)[~df].max()) for a, c_ in zip(*pr)])); log("leak", o[-1])
    show("leak_audit", pd.DataFrame(o, columns=["date", "rows_full_asof", "rows_matched", "values", "different", "which", "rows_different", "of_which_no_earlier_game", "max_diff_min_other_rows", "max_diff_pts", "max_diff_pra"]))


# ------------------------------------------------------------------ storage (own tables only)
QS = [.05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95]
def save(c, ctx, LC, LD, exp):
    r, D = ctx["rows"], ctx["D"]; m = np.flatnonzero(LD.oof & (D >= "2024-10-01").values & (np.maximum(LD.mp, LC.mp) >= exp)); m = m[np.lexsort((r.pid.values[m], D.values[m]))]; ds = D.dt.strftime("%Y-%m-%d").values; arr = lambda v: "{" + ",".join(f"{x:.4g}" for x in v) + "}"; T = SCH + "_proj"; q = []
    for s in EV: F = ens(ctx, LD, ctx["old"], s, m)[0]; q.append(np.column_stack([np.round(np.maximum(quant(F, a), 0) * 10).astype(int) for a in QS]))
    QQ = np.hstack(q); A = [np.column_stack([getattr(L, k)[s][m] for s in TG]) for L in (LC, LD) for k in ("mu", "ph")]; assert all(np.isfinite(a).all() for a in A)
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {SCH}_proj, {SCH}_props, {SCH}_cal"); cur.execute(f"CREATE TABLE {T} (game_date date, player_id int, game_id int, asof_universe boolean, status \"char\", exp_min real, mean real[], phi real[], abs_exp_min real, abs_mean real[], abs_phi real[], abs_q10 smallint[])")
        cur.execute(f"CREATE TABLE {SCH}_props (prop_id smallint primary key, prop text, dist text, q_offset smallint)"); cur.execute(f"CREATE TABLE {SCH}_cal (layer text, block_from text, block_to text, prop_id smallint, mu_bin smallint, mu_from real, n int, g real[])")
        for i, s in enumerate(TG): cur.execute(f"INSERT INTO {SCH}_props VALUES (%s,%s,%s,%s)", (i, s, "gamma" if s == "fantasy" else "negbin", EV.index(s) * len(QS) if s in EV else None))
        with cur.copy(f"COPY {T} FROM STDIN") as cp:
            for a, i in enumerate(m): cp.write(f"{ds[i]}\t{r.pid.values[i]}\t{r.gid.values[i]}\t{'f' if r.src.values[i] == 3 else 't'}\t{ctx['status'][i] or '-'}\t{LC.mp[i]:.2f}\t{arr(A[0][a])}\t{arr(A[1][a])}\t{LD.mp[i]:.2f}\t{arr(A[2][a])}\t{arr(A[3][a])}\t{{{','.join(map(str, QQ[a]))}}}\n")
        to = dict(ctx["folds"])
        with cur.copy(f"COPY {SCH}_cal FROM STDIN") as cp:
            for x in LC.cal + LD.cal: cp.write_row((x[0], x[1], to[x[1]], TG.index(x[2]), x[3], x[4], x[5], "{" + ",".join(f"{v:.5g}" for v in x[6]) + "}"))
        cur.execute(f"CREATE INDEX x2_mlpred_proj_i ON {T} (game_date, player_id)")
        cur.execute(f"COMMENT ON TABLE {T} IS 'Research, nba/research/X2_MLPRED_R1.md. mean/phi = CORE, abs_* = DAY (injury report as of the cut-off). Arrays by x2_mlpred_props.prop_id+1. abs_q10 = ENSEMBLE (engine + baseline v2 DAY + forest) quantiles {QS} x 10, 11 per prop from q_offset+1.'")
        cur.execute(f"SELECT count(*), pg_total_relation_size('{T}')/1048576, min(game_date), max(game_date) FROM {T}"); print("SAVED", cur.fetchone(), flush=True)
def save_eval(c, stage):
    c.execute(f"CREATE TABLE IF NOT EXISTS {SCH}_eval (stage text, section text, row_no int, data jsonb, run_id text, built_at timestamptz default now())"); c.execute(f"DELETE FROM {SCH}_eval WHERE stage=%s", (stage,)); rid = os.environ.get("GITHUB_RUN_ID", "")
    with c.cursor() as cur, cur.copy(f"COPY {SCH}_eval (stage, section, row_no, data, run_id) FROM STDIN") as cp:
        for k, df in OUT.items():
            for i, z in enumerate(json.loads(df.to_json(orient="records"))): cp.write_row((stage, k, i, json.dumps(z), rid))
    log("evaluation tables stored under stage", stage)


# ------------------------------------------------------------------ stages
def stored(c, ctx):
    """CORE and DAY layers rebuilt from the stored tables (no training)"""
    N = len(ctx["rows"]); z = ctx["rows"][["pid", "gid"]].merge(X.q(c, "SELECT player_id pid, game_id gid, exp_min, abs_exp_min, " + ", ".join(f"array_to_string({k},',') {k}" for k in ("mean", "phi", "abs_mean", "abs_phi")) + f" FROM {SCH}_proj"), on=["pid", "gid"], how="left"); ok = z.exp_min.notna().values; ms = ctx["ym"].values.astype(str); out = []
    cal = X.q(c, f"SELECT layer, block_from, block_to, prop_id, mu_bin, mu_from, array_to_string(g,',') g FROM {SCH}_cal ORDER BY 1,2,4,5")
    for nm, a in (("core", ""), ("day", "abs_")):
        L = Layer(nm, np.zeros((N, 1), np.float32), [], False); L.oof = ok; L.mp = z[a + "exp_min"].values; M, H = (np.array([x.split(",") for x in z.loc[ok, a + k]], float) for k in ("mean", "phi"))
        for j, s in enumerate(TG): L.mu[s][ok] = M[:, j]; L.ph[s][ok] = H[:, j]
        for (b0, b1, j), g in cal[cal.layer == nm].groupby(["block_from", "block_to", "prop_id"]): s = TG[j]; m = ok & (ms >= b0) & (ms <= b1); L.gb[s][m] = len(L.cal) + np.searchsorted(g.mu_from.values[1:], L.mu[s][m]); L.cal += [(nm, b0, s, r.mu_bin, r.mu_from, 0, np.array(r.g.split(","), float)) for r in g.itertuples()]
        out.append(L)
    return out

def less(c):
    """from the stored tables only: (1) box-score scores against the CURRENT baseline v2, (2) whole vs half-point lines, (3) LESS top N per app. One pass, no choices are made on it"""
    r = X.q(c, f"SELECT game_date d, player_id pid, game_id gid, asof_universe a FROM {SCH}_proj ORDER BY 1,2,3"); r["d"] = pd.to_datetime(r.d); r["season"] = np.where(r.d >= "2026-10-01", "2026-27", np.where(r.d >= "2025-10-01", "2025-26", "2024-25")); ctx = dict(rows=r, ym=r.d.dt.to_period("M")); ym = ctx["ym"]
    old = old_models(c, ctx); LC, LD = stored(c, ctx); cut = X.q(c, "SELECT game_date d, max(cut_at) c FROM nba_research.x2_baseline_v2_rows WHERE layer='D' GROUP BY 1"); cut = dict(zip(pd.to_datetime(cut.d), pd.to_datetime(cut.c, utc=True, format="ISO8601")))
    y = pd.concat([X.q(c, f"SELECT nba_player_id pid, game_id::bigint gid, min, pts, reb, ast, fg3m, tov, stl, blk FROM nba_stats.player_game_log{t} WHERE min>0 AND game_date>='2024-10-01'") for t in ("", "_postseason")]).apply(pd.to_numeric).drop_duplicates(["pid", "gid"])
    for k, w in CB.items(): y[k] = sum(y[a] * v for a, v in w.items())
    y = r[["pid", "gid"]].merge(y, on=["pid", "gid"], how="left"); ok = (r.a.astype(str).str[0].isin(["t", "T"])).values & np.isfinite(old["v2_day"]["mp"]) & np.isfinite(old["prototype"]["mp"]); SE = r.season.values; log("rows", len(r), "as-of with every model", int(ok.sum()))
    G = {"prototype": lambda s, i: old_ladder(old["prototype"], s, i, ym), "v2_core": lambda s, i: old_ladder(old["v2_core"], s, i, ym), "v2_day": lambda s, i: old_ladder(old["v2_day"], s, i, ym), "core": lambda s, i: ladder(LC, s, i), "day": lambda s, i: ladder(LD, s, i)}; o = []
    PR = (("core", "v2_core"), ("day", "v2_day"), ("blend", "v2_day"), ("blend", "prototype"))
    for se in ("2024-25", "2025-26", "2026-27"):
        i = np.flatnonzero(ok & y["min"].notna().values & (SE == se)); d = r.d.values[i]
        if not len(i): continue
        ym_ = y["min"].values[i]; M = {**{k: old[k]["mp"][i] for k in ("prototype", "v2_core", "v2_day")}, "core": LC.mp[i], "day": LD.mp[i]}; M["blend"] = .5 * (M["day"] + M["v2_day"])
        for a, b in PR: e = np.abs(M[a] - ym_) - np.abs(M[b] - ym_); o.append(("min", se, a, b, len(i), np.abs(M[a] - ym_).mean(), np.abs(M[b] - ym_).mean(), e.mean(), *boot(d, e), *[np.nan] * 6))
        for s in EV:
            yv = y[s].values[i]; yk = yi(s, yv); F = {k: f(s, i) for k, f in G.items()}; F["blend"] = .5 * (F["day"] + F["v2_day"]); A = {k: np.abs(median(f) - yv) for k, f in F.items()}; C = {k: crps(f, yk) for k, f in F.items()}; Q = {k: nlog(f, yk) for k, f in F.items()}
            for a, b in PR: o.append((s, se, a, b, len(i), A[a].mean(), A[b].mean(), (A[a] - A[b]).mean(), *boot(d, A[a] - A[b]), (C[a] - C[b]).mean(), *boot(d, C[a] - C[b]), (Q[a] - Q[b]).mean(), *boot(d, Q[a] - Q[b])))
    show("box_score_vs_current_v2", pd.DataFrame(o, columns=["stat", "season", "first", "second", "n", "mae_first", "mae_second", "d_mae", "lo", "hi", "d_crps", "clo", "chi", "d_logs", "llo", "lhi"]), 150)
    # posted lines, Under side, every pick'em app
    a = []
    for m in sorted(set(ym.astype(str))): a.append(X.q(c, f"SELECT game_date d, app, player_id pid, prop, line, line_type lt, mult, won, stat_actual sa, p_mkt pu, snapshot_ts ts FROM nba_research.x2_legs WHERE app IN ('prizepicks','underdog','betr','sleeper','fliff','pick6') AND game_date BETWEEN '{m}-01' AND '{P(m).end_time.date()}' AND side='U' AND NOT is_alt AND playable AND line_type<>'promo' AND player_id IS NOT NULL AND prop IN ({','.join(repr(k) for k in LEG)})"))
    L = pd.concat([z for z in a if len(z)], ignore_index=True); L["d"] = pd.to_datetime(L.d); L["prop"] = L["prop"].map(LEG)
    for k in ("line", "mult", "won", "sa", "pu"): L[k] = pd.to_numeric(L[k])
    i0 = np.flatnonzero(ok); key = pd.Series(i0, index=pd.MultiIndex.from_arrays([r.d.values[i0], r.pid.values[i0]])); key = key[~key.index.duplicated()]; L["ri"] = key.reindex(pd.MultiIndex.from_arrays([L.d.values, L.pid.values])).values; log("Under legs", len(L), "without a row in every model", round(float(L.ri.isna().mean()), 4))
    L = L[L.ri.notna()].copy(); L["ri"] = L.ri.astype(int); L["season"] = SE[L.ri]; L = L.sort_values(["d", "pid", "prop", "app", "line"]).drop_duplicates(["d", "pid", "prop", "app"]).reset_index(drop=True); L["whole"] = np.abs(L.line - np.round(L.line)) < 1e-6
    L["after"] = (pd.to_datetime(L.ts, utc=True, format="ISO8601") >= L.d.map(cut)).values; MD = [*G, "blend"]; N0 = {k: np.full(len(L), np.nan) for m in MD for k in (m, "med_" + m, "hl_" + m)}
    for s, g in L.groupby("prop"):
        j, i, ln = g.index.values, g.ri.values, g.line.values; wh = g.whole.values; k = np.floor(ln + 1e-6).astype(int); F = {m: f(s, i) for m, f in G.items()}; F["blend"] = .5 * (F["day"] + F["v2_day"])
        for m in MD:
            f = F[m]; hi = at(f, k); lo = np.where(wh, at(f, k - 1), hi)
            if s == "fantasy": hi = lo = at(f, k) * (1 - (ln - k)) + at(f, k + 1) * (ln - k)
            N0[m][j] = np.clip(lo / np.maximum(1 - hi + lo, 1e-6), .005, .995); N0["med_" + m][j] = median(f); N0["hl_" + m][j] = halfline(f)
        log("priced", s)
    L = pd.concat([L, pd.DataFrame(N0)], axis=1); show("legs_by_app", L.groupby(["app", "season", "lt"]).agg(n=("d", "size"), graded=("won", "count"), whole=("whole", "mean"), hit=("won", "mean"), mult=("mult", "mean"), after_cut=("after", "mean")).reset_index()); one = L[L.app.isin(["prizepicks", "underdog"]) & L.sa.notna()].drop_duplicates(["d", "pid", "prop"]); o = []
    for (wh, s, se), x in one.groupby(["whole", "prop", "season"]):
        if len(x) < 100: continue
        e = np.abs(x.sa - x.line).values; pre = "med_" if wh else "hl_"; z = {m: np.abs(x.sa - x[pre + m]).values for m in ("prototype", "v2_day", "day", "blend")}; b = z["blend"]; o.append(("whole" if wh else "half", s, se, len(x), e.mean(), *[v.mean() for v in z.values()], (b - e).mean(), *boot(x.d.values, b - e), (b - z["v2_day"]).mean(), *boot(x.d.values, b - z["v2_day"]), float((b < e - 1e-9).mean()), float((b > e + 1e-9).mean())))
    show("line_mae_whole_vs_half", pd.DataFrame(o, columns=["line_kind", "stat", "season", "n", "line", "prototype", "v2_day", "engine", "blend", "blend_minus_line", "lo", "hi", "blend_minus_v2", "vlo", "vhi", "blend_closer", "line_closer"]), 80); o = []
    REG = L[(L["lt"] == "regular")]
    for (wh, ap, se), x in REG[REG.won.notna()].groupby(["whole", "app", "season"]):
        if len(x) < 1000: continue
        w = x.won.values; q = x.pu.notna().values
        for m in ("prototype", "v2_day", "day", "blend"):
            p = x[m].values; t = ["whole" if wh else "half", ap, se, m, len(x), w.mean(), p.mean(), X.logit_fit(X.lgt(p), w, 1e-6)[1], auc(p, w), ll(p, w).mean(), int(q.sum())]
            if q.sum() > 500: pm = np.clip(x.pu.values[q], .005, .995); t += [auc(p[q], w[q]), auc(pm, w[q]), ll(p[q], w[q]).mean(), ll(pm, w[q]).mean(), *boot(x.d.values[q], ll(p[q], w[q]) - ll(pm, w[q]))]
            else: t += [np.nan] * 6
            o.append(t)
    show("prob_under_whole_vs_half", pd.DataFrame(o, columns=["line_kind", "app", "season", "model", "n", "hit", "pred", "slope", "auc", "logloss", "n_mkt", "auc_same", "auc_mkt", "ll_same", "ll_mkt", "d_lo", "d_hi"]), 120); o = []; rng = np.random.default_rng(4)
    # LESS top N a day: one leg per player, ranked by P(Under); voids stay in the ranking and refund. Flat return: factor x 1.7857 (Sleeper, Fliff: the multiplier itself; Betr: no stored multiplier, 1.7857 assumed)
    L["ret"] = np.where(L.won.isna(), 0., L.won.fillna(0) * np.where(L.app.isin(["sleeper", "fliff"]), L.mult, L.mult.fillna(1.) * 1.7857) - 1); L["mkt"] = L.pu
    def top(x, sc, n): z = x.assign(sc=sc)[["d", "pid", "won", "ret", "sc"]].dropna(subset=["sc"]).sort_values(["d", "sc"], ascending=[True, False], kind="stable").drop_duplicates(["d", "pid"]); return z[z.groupby("d").cumcount() < n]
    PL = [("all_lines", L["lt"] == "regular"), ("half_only", (L["lt"] == "regular") & ~L.whole), ("whole_only", (L["lt"] == "regular") & L.whole), ("after_cutoff", (L["lt"] == "regular") & L.after), ("underdog_any_price", L.app == "underdog")]
    for nm, mk in PL:
        for (ap, se), x in L[mk].groupby(["app", "season"]):
            if len(x) < 1000 or x.d.nunique() < 20 or (nm == "underdog_any_price" and se != "2026-27"): continue
            for n in (5, 10, 20):
                T = {m: top(x, x[m].values, n) for m in ("prototype", "v2_core", "v2_day", "core", "day", "blend", "mkt")}; rn = [top(x, rng.random(len(x)), n) for _ in range(20)]; dy = {m: t.groupby("d").ret.agg(["sum", "size"]) for m, t in T.items()}
                for m, t in T.items():
                    if not len(t): continue
                    g = t.won.notna(); z = dy[m].join(dy["v2_day"], rsuffix="_v", how="outer").fillna(0); ii = rng.integers(0, len(z), (1000, len(z))); v = z.values; S = v[ii].sum(1); df = S[:, 0] / np.maximum(S[:, 1], 1) - S[:, 2] / np.maximum(S[:, 3], 1)
                    o.append((nm, ap, se, n, m, len(t), t.d.nunique(), t.won.mean(), float(np.mean([a_.won.mean() for a_ in rn])), t.sc[g].mean(), t.ret.mean(), *boot(t.d.values, t.ret.values), float(np.mean([a_.ret.mean() for a_ in rn])), t.ret.mean() - T["v2_day"].ret.mean(), float(np.quantile(df, .025)), float(np.quantile(df, .975)), len(t.merge(T["v2_day"], on=["d", "pid"])) / max(len(t), 1)))
        log("top N", nm)
    show("less_top_n", pd.DataFrame(o, columns=["pool", "app", "season", "top", "model", "legs", "days", "hit", "hit_random", "pred", "ret", "lo", "hi", "ret_random", "minus_v2_day", "dlo", "dhi", "same_player_share"]), 700)

def tune(ctx):
    """2025-01/02 and 2025-12/2026-01, trained on everything before. Nothing dated 2026-10 or later is used"""
    M = np.hstack([ctx["C"], ctx["A"]]); D, ym, y, pl = ctx["D"], ctx["ym"], ctx["y"], ctx["played"]; o = []; T = ["min", "pts", "reb", "ast", "pra"]; R = [int(z) for z in E("TR", "100,150,200,300,450").split(",")]
    for f in (("2025-01", "2025-02"), ("2025-12", "2026-01")):
        m0 = P(f[0]).start_time; tr = np.flatnonzero(pl & (D < m0).values); te = np.flatnonzero(pl & ((ym >= P(f[0])) & (ym <= P(f[1]))).values)
        for hl in (120, 250, 500, 1000, 0):
            dt = Data(M, tr, weights(D, m0, tr, hl))
            for lv, mind in ([(16, 200)] if hl != 500 else [(8, 200), (16, 200), (32, 200), (16, 60), (16, 600)]):
                for s in T:
                    ys = y[s].values; ob = "regression" if s == "min" else "poisson"; _, b = dt.gbm(ys[tr], ob, max(R), te=te[:1], num_leaves=lv, min_data_in_leaf=mind); a0 = np.average(ys[tr], weights=dt.w)
                    for k in R: v = b.predict(M[te], raw_score=True, num_iteration=k); v = v + a0 if s == "min" else np.exp(v + np.log(a0)); o.append((f[0], s, hl, lv, mind, k, np.abs(v - ys[te]).mean(), ((v - ys[te]) ** 2).mean() if s == "min" else X.dev(ys[te], v).mean()))
            log("tuned", f[0], hl)
    a = pd.DataFrame(o, columns=["block", "target", "hl", "leaves", "min_leaf", "rounds", "mae", "loss"]).groupby(["target", "hl", "leaves", "min_leaf", "rounds"])[["mae", "loss"]].mean().reset_index(); b = a[a["rounds"] == 200]; f4 = lambda z, k: z.pivot_table(index=k, columns="target", values="loss").reset_index().round(4)
    show("tune half-life (days, 0 = none)", f4(b[(b.leaves == 16) & (b.min_leaf == 200)], "hl")); show("tune leaves x rounds", a[(a.hl == 500) & (a.min_leaf == 200)].pivot_table(index=["leaves", "rounds"], columns="target", values="loss").reset_index().round(4)); show("tune min leaf", f4(b[(b.hl == 500) & (b.leaves == 16)], "min_leaf"))

def curves(ctx):
    """history length, recency weight, retraining frequency, market-informed variant. DAY features"""
    M = np.hstack([ctx["C"], ctx["A"]]); D, ym, y, pl, SE = ctx["D"], ctx["ym"], ctx["y"], ctx["played"], ctx["rows"].season.values; T = ["min", "pts", "reb", "ast", "pra"]; ev = np.isfinite(ctx["proto"]) & pl; res = []; DV = D.values
    def one(tr, te, m0, tag, M_=None, hl=None, T=T):
        dt = Data(M if M_ is None else M_, tr, weights(D, m0, tr, HP["hl"] if hl is None else hl))
        for s in T: ys = y[s].values; v, _ = dt.gbm(ys[tr], "regression" if s == "min" else "poisson", HP["r_min"] if s == "min" else HP["r_st"], te=te); res.append(pd.DataFrame({"tag": tag, "stat": s, "i": te, "mae": np.abs(v - ys[te]), "loss": (v - ys[te]) ** 2 if s == "min" else X.dev(ys[te], v)}))
    X_ = ctx["ex"]["g"].set_index("gid").reindex(ctx["rows"].gid.values); sp = X_.sp.values * np.where(ctx["rows"].home.values == 1, 1., -1.); tt = X_.tot.values; MK = np.column_stack([M, sp, np.abs(sp), tt, tt / 2 - sp / 2]).astype(np.float32)
    for a in ("2025-11", "2026-01", "2026-11", "2026-12"):
        m0 = P(a).start_time; te = np.flatnonzero(ev & (ym == P(a)).values); al = np.flatnonzero(pl & (D < m0).values); ses = sorted(set(SE[al]))
        if not len(te): continue
        one(al, te, m0, "history: all"); one(al[SE[al] == ses[-1]], te, m0, "history: this season only"); one(al[SE[al] >= ses[-2]], te, m0, "history: this season + 1 past"); one(al[SE[al] < ses[-1]], te, m0, "history: past seasons only (model never saw this season)")
        if len(ses) > 3: one(al[SE[al] >= ses[-3]], te, m0, "history: this season + 2 past")
        for hl in (90, 250, 0): one(al, te, m0, f"recency half-life {hl or 'none'}", hl=hl)
        one(al, te, m0, "market-informed (spread, total)", MK); log("curves", a)
    for a, b in (("2025-10", "2026-01"), ("2026-10", "2026-12")):      # same slates for every schedule: every DSTEP-th slate from the 10th on
        te0 = np.flatnonzero(ev & ((ym >= P(a)) & (ym <= P(b))).values)
        if not len(te0): continue
        days = np.sort(np.unique(DV[te0])); d0 = pd.Timestamp(days[0]); dd = days[9::E("DSTEP", 7)]
        for nm in ("frozen", "monthly", "weekly", "daily"):
            g = {}
            for d in map(pd.Timestamp, dd): s0 = {"frozen": d0, "monthly": d.replace(day=1), "weekly": d - pd.Timedelta(days=d.weekday()), "daily": d}[nm]; g.setdefault(max(s0, d0), []).append(d)
            for s0, dl in g.items(): one(np.flatnonzero(pl & (D < s0).values), te0[np.isin(DV[te0], np.array(dl, dtype=DV.dtype))], s0, "retrain: " + nm, T=["min", "pts", "pra"])
            log("retraining", a, nm)
    r = pd.concat(res, ignore_index=True); r["period"] = np.where(SE[r.i] == "2026-27", "2026-27", "2025-26"); r["d"] = DV[r.i]; o = []
    for (pe, s), g in r.groupby(["period", "stat"]):
        for fam, ref in (("history", "history: all"), ("recency", "history: all"), ("market", "history: all"), ("retrain", "retrain: monthly")):
            b = g[g.tag == ref].set_index("i")
            for tg, x in g[g.tag.str.startswith(fam)].groupby("tag"):
                x = x.set_index("i"); j = x.index.intersection(b.index)
                if len(j): dl = x.loss[j].values - b.loss[j].values; o.append((pe, s, tg, len(j), x.mae[j].mean(), x.mae[j].mean() - b.mae[j].mean(), x.loss[j].mean(), dl.mean(), *boot(x.d[j].values, dl)))
    show("learning_curves (difference against all history / monthly refit)", pd.DataFrame(o, columns=["period", "stat", "variant", "n", "mae", "d_mae", "loss", "d_loss", "lo", "hi"]), 200)
    z = r[r.tag.str.startswith("retrain")]
    if len(z): show("retraining_by_month (loss)", z.assign(month=pd.Series(z.d.values).dt.strftime("%Y-%m").values).groupby(["month", "stat", "tag"]).loss.mean().unstack().reset_index())

def main():
    global RU, FOLDS
    c = None if SYN else X.conn(); log("core sha256", hashlib.sha256(open(X.__file__, "rb").read()).hexdigest()[:16], "version", X.VERSION, "HP", HP)
    if STAGE == "sample": FOLDS = [("2025-01", "2025-02"), ("2025-03", "2025-04"), ("2025-12", "2025-12"), ("2026-01", "2026-01")]
    if STAGE == "less": less(c); save_eval(c, "less"); log("DONE"); return          # current baseline v2, whole vs half-point lines, LESS top N per app; stored tables only
    raw, ex = load(c); stat = statuser(c); ctx = build(raw, ex, stat); N = len(ctx["rows"]); RU = np.random.default_rng(1).random(N)
    log("built", N, "rows,", int(ctx["played"].sum()), "played; CORE features", len(ctx["cn"]), "DAY +", len(ctx["an"])); show("status_and_share_played", pd.DataFrame({"season": ctx["rows"].season.values, "status": ctx["status"], "p": ctx["played"]}).groupby(["season", "status"]).p.agg(["size", "mean"]).reset_index())
    if STAGE == "tune": tune(ctx); log("DONE"); return
    old = old_models(c, ctx); log("older models matched", {k: int(np.isfinite(v["mp"]).sum()) for k, v in old.items()})
    if STAGE == "curves":
        ctx["proto"] = old["prototype"]["mp"]; curves(ctx)
        if c: save_eval(c, "curves")
        log("DONE"); return
    if STAGE == "bench":        # line benchmark and leak audit from the stored tables, no training of the engine
        LC, LD = stored(c, ctx); log("stored rows", int(LD.oof.sum())); rp = []
        for s in ("pts", "reb", "pra"):         # must reproduce model_comparison of STAGE=full
            for se in ("2024-25", "2025-26", "2026-27"): i = np.flatnonzero(LD.oof & ctx["played"] & np.isfinite(old["prototype"]["mp"]) & np.isfinite(old["v2_day"]["mp"]) & (ctx["rows"].season == se).values); F = ladder(LD, s, i); yv = ctx["y"][s].values[i]; rp.append((s, se, len(i), crps(F, yi(s, yv)).mean(), nlog(F, yi(s, yv)).mean()))
        show("stored_reproduces", pd.DataFrame(rp, columns=["stat", "season", "n", "crps", "log_score"])); benchmark(c, ctx, LD, LC, old); log("benchmark done"); leak(raw, ex, stat, ctx); save_eval(c, "bench"); log("DONE"); return
    LD = Layer("day", np.hstack([ctx["C"], ctx["A"]]), ctx["cn"] + ctx["an"], True); LC = Layer("core", ctx["C"], ctx["cn"], False); wr = STAGE == "full" and c is not None
    for fi, f in enumerate(FOLDS):
        for L in (LC, LD): run_fold(L, fi, f, ctx)
        log("block", f, "(train rows, s, forest s, boosting s, model bytes) core", LC.art[f[0]], "day", LD.art[f[0]])
    show("stack_weights", pd.DataFrame(LC.w + LD.w, columns=["layer", "block", "stat", "formula", "rate", "direct", "rf"]), 400 if STAGE == "sample" else 30); show("artefact", pd.DataFrame([(L.name, k, *v) for L in (LC, LD) for k, v in L.art.items()], columns=["layer", "block", "train_rows", "seconds", "forest_s", "boosting_s", "model_bytes"]))
    show("top_features (gain share, last block, DAY)", pd.DataFrame([(s, " ".join(f"{LD.names[k]}:{v[k]/v.sum():.3f}" for k in np.argsort(-v)[:14])) for s, v in LD.imp.items()], columns=["target", "features"]))
    if wr: ctx["old"] = old; save(c, ctx, LC, LD, 8.); log("projections stored")
    try: evaluate(ctx, LD, LC, old, E("POOL", .3)); copula(ctx, LD, old); log("copula done"); benchmark(c, ctx, LD, LC, old); log("benchmark done"); LD.RF.clear(); leak(raw, ex, stat, ctx)
    finally:
        if wr: save_eval(c, "full")
    log("DONE")

if __name__ == "__main__": main()
