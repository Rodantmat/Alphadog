#!/usr/bin/env python3
"""
X2 THIN - projection AND distribution for thin / derived / period markets, judged only on box-score outcomes (research only).

Reuses nba/research_x2_base2.py (imported, not changed) for data, minutes and base features. Everything is walk-forward.
No line, price, board, injury report or same-day outcome enters any feature, fit or selection.
Selection of components / distributions uses seasons 2024-25 and 2025-26 ONLY; 2026-27 is printed as hold-out and never used to choose.
x2_legs is read at the very end for a descriptive appendix only.
Writes ONLY nba_research.x2_thin_proj, x2_thin_fantasy, x2_thin_props, x2_thin_cal, x2_thin_params, x2_thin_eval.

Env: STAGE=sample|all  (sample writes nothing)
"""
import json, os, time, warnings
os.environ.setdefault("OMP_WAIT_POLICY", "PASSIVE")
import numpy as np, pandas as pd
from scipy.special import ndtr, ndtri, gammaln
from scipy import stats as st
import research_x2_base2 as B
warnings.filterwarnings("ignore")

STAGE = os.environ.get("STAGE", "sample")
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:7.0f}s]", *a, flush=True)

THIN = ["oreb", "dreb", "stl", "blk", "fga", "fgm", "fg2a", "fg2m", "fg3a", "fg3m", "fta", "ftm", "pf"]
PERS = ["q1", "q2", "q3", "q4", "h1", "h2"]
PSTAT = ["pts", "reb", "ast", "fg3m"]
PER = [f"{s}_{p}" for p in PERS for s in PSTAT]
MAKES = {"fgm": "fga", "fg2m": "fg2a", "fg3m": "fg3a", "ftm": "fta"}
FANW = {"pts": 1., "reb": 1.2, "ast": 1.5, "stl": 3., "blk": 3., "tov": -1.}
PER_MODEL = list(PER)
OUT = THIN + ["reb", "fantasy"] + PER
FAM = {"oreb": "reb", "dreb": "reb", "stl": "def", "blk": "def", "pf": "def", "fga": "shot", "fgm": "shot", "fg2a": "shot", "fg2m": "shot",
       "fg3a": "shot", "fg3m": "shot", "fta": "shot", "ftm": "shot"}
KMAX = {"oreb": 25, "dreb": 30, "stl": 14, "blk": 16, "fga": 55, "fgm": 32, "fg2a": 45, "fg2m": 28, "fg3a": 30, "fg3m": 18, "fta": 42, "ftm": 36, "pf": 8,
        "reb": 40, "pts": 90, "ast": 30, "tov": 16, "fantasy": 130}
for _p in PER:
    KMAX[_p] = {"pts": 50, "reb": 25, "ast": 20, "fg3m": 12}[_p.split("_")[0]]
UG = B.UG
EV = {}
def show(name, df, n=60):
    print(f"\n### {name}"); print(df.head(n).to_csv(index=False, sep="|", float_format="%.5g").rstrip(), flush=True); EV[name] = df

def season_of(d):
    return np.where(d.month >= 9, d.year, d.year - 1)


# ------------------------------------------------------------------ data beyond base2
def load_extra(c):
    pl = pd.concat([B.q(c, f"SELECT nba_player_id pid, game_id::bigint gid, pfd, blka FROM nba_stats.player_game_log{s} WHERE min>0") for s in ("", "_postseason")]).drop_duplicates(["pid", "gid"])
    tl = pd.concat([B.q(c, f"SELECT nba_team_id tid, game_id::bigint gid, fga, fgm, fg3a, fta, ftm, oreb, dreb, tov, stl, blk, pf, pts FROM nba_team.team_game_log{s}") for s in ("", "_postseason")]).drop_duplicates(["tid", "gid"])
    paint = pd.concat([B.q(c, f"SELECT right(team_id,10)::bigint tid, game_id::bigint gid, pct_pts_paint paint FROM nba_team.team_game_log_scoring{s}") for s in ("", "_postseason")]).drop_duplicates(["tid", "gid"])
    pm = B.q(c, """SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, period, min mn FROM nba_stats.player_period_log WHERE period<=4
        UNION ALL SELECT replace(player_id,'nba_','')::bigint, game_id::bigint, period, sec/60.0 FROM nba_research.x2_raw_player_period WHERE period<=4""").drop_duplicates(["pid", "gid", "period"])
    return pl, tl.merge(paint, on=["tid", "gid"], how="left"), pm


# ------------------------------------------------------------------ component features (strictly before each row's date)
def team_features(t, tl, rows):
    """decayed team sums 'for' (team's own box) and 'against' (opponent's box in the same games), looked up strictly before the date"""
    cols = ["fga", "fgm", "fg3a", "fta", "ftm", "oreb", "dreb", "tov", "stl", "blk", "pf", "pts", "paint"]
    x = t[["tid", "gid", "d", "season", "opp", "poss"]].merge(tl[["tid", "gid"] + cols], on=["tid", "gid"], how="left")
    o = x[["tid", "gid"] + cols].rename(columns={"tid": "opp", **{k: "a_" + k for k in cols}})
    x = x.merge(o, on=["opp", "gid"], how="left").sort_values(["tid", "d"]).reset_index(drop=True)
    allc = cols + ["a_" + k for k in cols] + ["poss"]
    V = np.nan_to_num(x[allc].values.astype(float)); n = np.ones(len(x))
    S = np.zeros((len(x), len(allc) + 1)); s = np.zeros(len(allc) + 1); dec = .5 ** (1 / 12); tid = x.tid.values; sea = x.season.values
    for i in range(len(x)):
        if i == 0 or tid[i] != tid[i - 1]: s = np.zeros(len(allc) + 1)
        elif sea[i] != sea[i - 1]: s = s * .35
        s = s * dec + np.append(V[i], n[i]); S[i] = s
    early = x.d.values < np.datetime64("2023-12-01"); lg = V[early].mean(0)          # fixed early window: cannot contain later games
    td = B.dn(x.d)
    def state(ids, dd):
        i = B.lookup(tid, td, ids, dd); v = S[np.maximum(i, 0)].copy(); v[i < 0] = 0
        m = (v[:, :-1] + 4 * lg) / (v[:, -1:] + 4)
        return {k: m[:, j] for j, k in enumerate(allc)}
    rd = B.dn(rows.d); a = state(rows.tid.values, rd); b = state(rows.opp.values, rd)
    F = {}
    miss = lambda z, p: z[p + "fga"] - z[p + "fgm"] + .44 * (z[p + "fta"] - z[p + "ftm"])
    F["xmiss_off"] = .5 * (miss(a, "") + miss(b, "a_"))      # own-team missed shots expected tonight -> offensive-board chances
    F["xmiss_def"] = .5 * (miss(b, "") + miss(a, "a_"))      # opponent missed shots expected -> defensive-board chances
    F["own_orb"] = a["oreb"] / (a["oreb"] + a["a_dreb"]); F["opp_drb_allow"] = b["a_oreb"] / (b["a_oreb"] + b["dreb"])
    F["own_drb"] = a["dreb"] / (a["dreb"] + a["a_oreb"]); F["opp_orb"] = b["oreb"] / (b["oreb"] + b["a_dreb"])
    F["xfga"] = .5 * (a["fga"] + b["a_fga"]); F["xfta"] = .5 * (a["fta"] + b["a_fta"])
    F["opp_tovr"] = b["tov"] / b["poss"]; F["opp_stl_allow"] = b["a_stl"] / b["poss"]; F["opp_blk_allow"] = b["a_blk"] / b["fga"]
    F["opp_2par"] = 1 - b["fg3a"] / b["fga"]; F["opp_paint"] = b["paint"]; F["opp_ftar"] = b["fta"] / b["fga"]
    F["def_3par"] = b["a_fg3a"] / b["a_fga"]; F["def_ftar"] = b["a_fta"] / b["a_fga"]; F["def_paint"] = b["a_paint"]
    F["def_2pct"] = (b["a_fgm"]) / b["a_fga"]; F["opp_pf"] = b["pf"]; F["own_pf_drawn"] = a["a_pf"]
    F["own_fga"] = a["fga"]; F["own_3par"] = a["fg3a"] / a["fga"]; F["xposs"] = .5 * (a["poss"] + b["poss"])
    return pd.DataFrame(F).astype(np.float32)


def player_features(h, tl, pm, rows):
    """per-player decayed ratios after each appearance; looked up strictly before the row's date"""
    x = h[["pid", "gid", "tid", "opp", "d", "season", "min", "pfd", "blka", "pf", "oreb", "dreb", "fga", "fta", "fg3a", "fg2a", "fg2m", "fg3m", "ftm", "stl", "blk"] + PER].copy()
    tm = tl.set_index(["tid", "gid"])
    own = tm.reindex(pd.MultiIndex.from_arrays([x.tid, x.gid])); opp = tm.reindex(pd.MultiIndex.from_arrays([x.opp, x.gid]))
    f = x["min"].values / 48.
    den = {"d_oreb": f * np.nan_to_num((own.fga - own.fgm).values), "d_dreb": f * np.nan_to_num((opp.fga - opp.fgm).values),
           "d_fga": f * np.nan_to_num(own.fga.values), "d_fta": f * np.nan_to_num(own.fta.values), "d_stl": f * np.nan_to_num(opp.fga.values + .44 * opp.fta.values - opp.oreb.values + opp.tov.values),
           "d_blk": f * np.nan_to_num((opp.fga - opp.fg3a).values)}
    for k, v in den.items(): x[k] = v
    for p in range(1, 5):
        z = pm[pm.period == p].set_index(["pid", "gid"]).mn
        x[f"mq{p}"] = z.reindex(pd.MultiIndex.from_arrays([x.pid, x.gid])).values
    have = set(pm.gid.unique()); ok = x.gid.isin(have).values
    for p in range(1, 5): x[f"mq{p}"] = np.where(ok, x[f"mq{p}"].fillna(0), np.nan)
    x["mqh1"] = x.mq1 + x.mq2; x["mfull_q"] = np.where(ok, x["min"], np.nan); x["mqh2"] = (x.mfull_q - x.mqh1).clip(lower=0)
    for s in PSTAT: x["full_" + s] = np.where(ok, x[[f"{s}_h1", f"{s}_h2"]].sum(axis=1), np.nan)
    cols = ["min", "pfd", "blka", "pf", "oreb", "dreb", "fga", "fta", "fg3a", "fg2a", "fg2m", "fg3m", "ftm", "stl", "blk"] + list(den) + PER + [f"mq{p}" for p in ("1", "2", "3", "4", "h1", "h2")] + ["mfull_q"] + ["full_" + s for s in PSTAT]
    A = np.nan_to_num(x[cols].values.astype(float)); n = len(x)
    pid = x.pid.values; sea = x.season.values
    def decay(hl):
        S = np.zeros((n, len(cols)), np.float32); s = np.zeros(len(cols)); dec = .5 ** (1 / hl)
        for i in range(n):
            if i == 0 or pid[i] != pid[i - 1]: s = np.zeros(len(cols))
            elif sea[i] != sea[i - 1]: s = s * .5
            s = s * dec + A[i]; S[i] = s
        return S
    S15 = decay(15.); S60 = decay(60.)
    hd = B.dn(x.d); rd = B.dn(rows.d); ix = B.lookup(pid, hd, rows.pid.values, rd); J = np.maximum(ix, 0)
    a = {k: np.where(ix >= 0, S15[J, j], 0.) for j, k in enumerate(cols)}; b = {k: np.where(ix >= 0, S60[J, j], 0.) for j, k in enumerate(cols)}
    early = x.d.values < np.datetime64("2023-12-01"); lg = {k: A[early, j].sum() for j, k in enumerate(cols)}
    rat = lambda z, num, dd, K: (z[num] + K * lg[num] / max(lg[dd], 1e-9)) / (z[dd] + K)
    F = {}
    for num, dd, K in (("oreb", "d_oreb", 60), ("dreb", "d_dreb", 60), ("fga", "d_fga", 60), ("fta", "d_fta", 30), ("stl", "d_stl", 300), ("blk", "d_blk", 300)):
        F["sh_" + num] = rat(a, num, dd, K); F["shl_" + num] = rat(b, num, dd, K)
    for num, K in (("pfd", 100), ("pf", 100), ("blka", 150)): F["r36_" + num] = 36 * rat(a, num, "min", K)
    F["r3"] = rat(b, "fg3a", "fga", 30); F["ftr"] = rat(b, "fta", "fga", 40)
    # shooting percentages (long half-life, shrunk)
    for nm, num, dd, K in (("pct2", "fg2m", "fg2a", 100), ("pct3", "fg3m", "fg3a", 200), ("pctft", "ftm", "fta", 40)):
        F[nm] = rat(b, num, dd, K)
    # period shares: player's minute share and production share, shrunk to the league share
    for p in ("q1", "q2", "q3", "q4", "h1", "h2"):
        mk = "mq" + p[1] if p[0] == "q" else "mq" + p
        F["msh_" + p] = rat(b, mk, "mfull_q", 100); F["msh15_" + p] = rat(a, mk, "mfull_q", 60)
        for s, K in (("pts", 100.), ("reb", 50.), ("ast", 40.), ("fg3m", 20.)):
            F[f"share_{s}_{p}"] = rat(b, f"{s}_{p}", "full_" + s, K)
            F[f"prm_{s}_{p}"] = rat(a, f"{s}_{p}", mk, 40)
    Fdf = pd.DataFrame(F).astype(np.float32); Fdf[ix < 0] = np.nan
    return Fdf


def competition(rows, mp, rs, ALLS):
    """production expected from the OTHER as-of candidates of the same team-game (predicted minutes x own as-of rate)"""
    code = pd.factorize(rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100)[0]; ng = code.max() + 1; uni = rows.uni.values == 1
    def tot(v):
        w = np.where(uni, np.nan_to_num(v), 0.); return np.bincount(code, w, ng)[code] - w
    F = {"mates_min": tot(mp)}
    for s in ("oreb", "dreb", "fga", "fta", "stl", "blk", "fg3a"):
        v = mp * rs[:, ALLS.index(s)]; o = tot(v); F["mates_" + s] = o; F["frac_" + s] = np.nan_to_num(v) / (o + np.nan_to_num(v) + 1e-9)
    return pd.DataFrame(F).astype(np.float32)


# ------------------------------------------------------------------ distributions on an integer grid: C[i,k] = P(Y <= k)
def nb_cdf(mu, phi, K):
    mu = np.maximum(np.asarray(mu, float), .01); phi = np.maximum(np.asarray(phi, float), 1.001) * np.ones_like(mu)
    r = mu / (phi - 1); q = 1 - 1 / phi; p = np.exp(-r * np.log(phi)); C = np.empty((len(mu), K), np.float32); s = p.copy(); C[:, 0] = s
    for k in range(1, K):
        p = p * (r + k - 1) / k * q; s = s + p; C[:, k] = s
    return np.minimum(C, 1.)

def zinb_cdf(mu, phi, pi, K):
    pi = np.asarray(pi, float) * np.ones(len(mu)); C = nb_cdf(np.asarray(mu) / (1 - pi), phi, K)
    return (pi[:, None] + (1 - pi[:, None]) * C).astype(np.float32)

def mix_cdf(mu, phi, nodes, K):
    """minutes mixture: nodes (n, J) = relative minutes factors with mean 1, equal weights"""
    C = 0
    for j in range(nodes.shape[1]): C = C + nb_cdf(mu * nodes[:, j], phi, K)
    return (C / nodes.shape[1]).astype(np.float32)

def gamma_cdf_grid(mu, phi, K):
    mu = np.maximum(mu, .01); k = np.arange(K) + .5
    return st.gamma.cdf(k[None, :], (mu / phi)[:, None], scale=phi[:, None]).astype(np.float32)

def apply_G(C, G):
    if G is None: return C
    x = np.clip(C, 0, 1) * 50; i = np.minimum(x.astype(np.int16), 49); f = x - i; r = np.arange(len(C))[:, None]
    return (G[r, i] * (1 - f) + G[r, i + 1] * f).astype(np.float32)

def binval(y, stat):
    return np.floor(y + .5) if stat == "fantasy" else np.round(y)

def pmf_at(C, yb):
    n = len(yb); K = C.shape[1]; k = np.clip(yb, 0, K - 1).astype(int); r = np.arange(n)
    hi = C[r, k]; lo = np.where(k > 0, C[r, np.maximum(k - 1, 0)], 0.)
    return np.maximum(hi - lo, 1e-6)

def logscore(C, yb): return -np.log(pmf_at(C, yb))
def crps(C, yb):
    K = C.shape[1]; ind = (np.arange(K)[None, :] >= yb[:, None])
    return ((C - ind) ** 2).sum(1)
def mean_of(C): return (1 - C).sum(1)

def fit_cells(y, mu, cells, fam, extra=None):
    """maximum likelihood of (phi[, pi]) per cell by grid search on training rows. fam: 'nb' | 'zi' | 'mix'"""
    PH = [1.001, 1.04, 1.08, 1.12, 1.17, 1.23, 1.3, 1.4, 1.5, 1.65, 1.8, 2.0, 2.3, 2.7, 3.2, 4.0, 5.0]
    PI = [0, .02, .05, .09, .14, .2] if fam == "zi" else [0]
    out = {}
    for c in np.unique(cells):
        m = cells == c
        if m.sum() > 3500:
            idx = np.flatnonzero(m); idx = idx[::int(np.ceil(len(idx) / 3500))]
        else: idx = np.flatnonzero(m)
        K = int(y[idx].max()) + 2; best = None
        for pi in PI:
            for ph in PH:
                if fam == "nb": C = nb_cdf(mu[idx], ph, K)
                elif fam == "zi": C = zinb_cdf(mu[idx], ph, pi, K)
                else: C = mix_cdf(mu[idx], ph, extra[idx], K)
                v = logscore(C, y[idx]).mean()
                if best is None or v < best[0]: best = (v, ph, pi)
        out[int(c)] = (best[1], best[2])
    return out


def boot(diff, day, reps=1000, seed=3):
    """day-block bootstrap of a mean difference -> (mean, lo95, hi95)"""
    g = pd.DataFrame({"x": diff, "d": day}).groupby("d").x.agg(["sum", "size"]); s = g["sum"].values; n = g["size"].values
    rng = np.random.default_rng(seed); ix = rng.integers(0, len(s), (reps, len(s))); b = s[ix].sum(1) / n[ix].sum(1)
    return float(s.sum() / n.sum()), float(np.quantile(b, .025)), float(np.quantile(b, .975))


# ------------------------------------------------------------------ main
def main():
    global THIN, PER_MODEL, OUT
    if STAGE == "sample":          # plumbing check on real data: a few stats, two late folds, nothing written
        THIN = ["oreb", "dreb", "stl", "blk", "fga", "fgm"]; PER_MODEL = ["pts_q1", "reb_h2"]; OUT = THIN + ["reb", "fantasy"] + PER_MODEL
    c = B.conn(); h, t, p, pos = B.load(c); pl, tl, pm = load_extra(c); log("loaded", len(h), len(t), len(p), len(pm))
    S = B.q(c, "SELECT game_date d, player_id pid, game_id gid, asof_universe au, exp_min, array_to_string(mean,';','nan') mean, array_to_string(phi,';','nan') phi FROM nba_research.x2_base2")
    CAL = B.q(c, "SELECT prop_id, month, mu_bin, mu_from, array_to_string(g,';') g FROM nba_research.x2_base2_cal")
    log("stored base2", len(S), len(CAL))
    h, t = B.prep(h, t, p, pos); h = h.merge(pl, on=["pid", "gid"], how="left"); rows = B.universe(h, t)
    # half-life / shrinkage with an extended grid (tuned on games before 2025-10-01 only)
    base_hl, base_ks = B.HL.copy(), list(B.KS)
    B.HL = np.array([3., 5., 10., 20., 40., 80., 160.]); B.KS = [10., 25., 75., 150., 300., 600., 1200.]
    ALLS = B.ALLS
    cfg0 = {s: (2, 150.) for s in ALLS}
    F0 = B.features(h, t, rows, cfg0); log("features pass 1")
    y = rows.merge(h[["pid", "gid", "min", "starter", "tov"] + [k for k in ALLS if k != "tov"] + ["fantasy"]], on=["pid", "gid"], how="left")
    assert len(y) == len(rows); played = y["min"].notna().values; D = pd.to_datetime(rows.d)
    sel = played & (D >= "2023-12-01").values & (D < "2025-10-01").values & (F0["ix"] >= 0)
    mhat = F0["F"].min_ew10.values; J = F0["ix"][sel]; cfg = {}; hlrows = []
    inbase = [a for a, v in enumerate(B.HL) if v in base_hl]
    for j, s in enumerate(ALLS):
        ys = y[s].values[sel]; g = ~np.isnan(ys); best = None; bb = None
        for a in range(len(B.HL)):
            for K in B.KS:
                mu = (F0["S"][J, a, j] + K * F0["pr"][sel, j]) / (F0["W"][J, a, j] + K) * mhat[sel]; v = B.dev(ys[g], mu[g]).mean()
                if best is None or v < best[0]: best = (v, a, K)
                if a in inbase and K in base_ks and (bb is None or v < bb[0]): bb = (v, a, K)
        cfg[s] = (best[1], best[2]); hlrows.append((s, B.HL[best[1]], best[2], best[0], B.HL[bb[1]], bb[2], bb[0]))
    show("halflife_extended_grid (pre 2025-10)", pd.DataFrame(hlrows, columns=["stat", "hl", "K", "dev", "base_hl", "base_K", "base_dev"]), 45)
    del F0
    FX = B.features(h, t, rows, cfg); log("features pass 2")
    F = FX["F"]; ym = D.dt.to_period("M"); N = len(rows); si = {s: j for j, s in enumerate(ALLS)}
    months = [m for m in sorted(ym.unique()) if m >= pd.Period("2023-12", "M")]
    age = lambda f0: .5 ** (((f0 - D).dt.days.values) / 500.)
    # --- minutes (same recipe as base2, out of fold by month)
    mp = np.where(np.isnan(F.min_ew10), 12., F.min_ew10).astype(float); ymin = y["min"].values; isoof = np.zeros(N, bool); XM = F[B.MINF].values
    for f in months:
        f0 = f.start_time; tr = played & (D < f0).values; te = (ym == f).values
        mp[te] = np.clip(B.lgbm(XM[tr], ymin[tr], {"objective": "regression"}, 250, age(f0)[tr]).predict(XM[te]), 1, 42); isoof |= te
    log("minutes done")
    TF = team_features(t, tl, rows); log("team features")
    PF = player_features(h, tl, pm, rows); log("player features")
    CF = competition(rows, mp, FX["rs"], ALLS); log("competition")
    if os.environ.get("LEAK", "1") == "1": leak(h, t, tl, pm, pl, rows, TF, PF)

    # --- stored baseline, aligned to rows
    S["d"] = pd.to_datetime(S.d)
    key = pd.MultiIndex.from_arrays([D.values, rows.pid.values, rows.gid.values])
    sk = pd.MultiIndex.from_arrays([S.d.values, S.pid.values, S.gid.values]); ri = key.get_indexer(sk); assert (ri >= 0).mean() > .99, (ri >= 0).mean()
    stored = np.zeros(N, bool); stored[ri[ri >= 0]] = True
    def unpack(col):
        a = np.array([np.array(v.split(";"), dtype=float) for v in S[col].values]); out = np.full((N, a.shape[1]), np.nan, np.float32); out[ri[ri >= 0]] = a[ri >= 0]; return out
    BMU, BPHI = unpack("mean"), unpack("phi")
    bmp = np.full(N, np.nan); bmp[ri[ri >= 0]] = S.exp_min.values[ri >= 0]
    cal = {}
    for (pid_, mon), g in CAL.groupby(["prop_id", "month"]):
        g = g.sort_values("mu_bin"); cal[(int(pid_), mon)] = (g.mu_from.values[1:].astype(float), np.array([np.array(v.split(";"), float) for v in g.g.values]))
    mstr = ym.astype(str).values
    def base_G(stat, idx):
        G = np.tile(UG, (len(idx), 1)); pid_ = B.PCODE[stat]; mu = BMU[idx, pid_].astype(float)
        for mon in np.unique(mstr[idx]):
            if (pid_, mon) in cal:
                cuts, gs = cal[(pid_, mon)]; m = mstr[idx] == mon; G[m] = gs[np.searchsorted(cuts, mu[m] - 1e-6)]
        return G
    def base_cdf(stat, idx, K):
        pid_ = B.PCODE[stat]; mu = BMU[idx, pid_].astype(float); ph = BPHI[idx, pid_].astype(float)
        C = gamma_cdf_grid(mu, np.maximum(ph, .3), K) if stat == "fantasy" else nb_cdf(mu, np.maximum(ph, 1.02), K)
        return apply_G(C, base_G(stat, idx))

    # --- folds: refit twice a season, Oct and Jan (the stored baseline refits monthly, so this handicaps the new models, never helps them)
    def blk_of(m): return (int(season_of(m)), 0 if m.month >= 10 else 1)
    blocks = {}
    for m in months: blocks.setdefault(blk_of(m), []).append(m)
    folds = [(min(v).start_time, ym.isin(v).values) for k, v in sorted(blocks.items()) if max(v) >= pd.Period("2024-10", "M")]
    if STAGE == "sample": folds = [f for f in folds if f[0] >= pd.Timestamp("2025-10-01")]
    oof = np.zeros(N, bool)
    for f0, te in folds: oof |= te
    season = rows.season.values; dev_ = np.isin(season, ["2024-25", "2025-26"]); hold = season == "2026-27"
    ev = stored & played & oof            # evaluation rows: every stored baseline player-day that was played
    log("eval rows", int(ev.sum()), "dev", int((ev & dev_).sum()), "hold", int((ev & hold).sum()))
    CT = F[B.CTX].values

    def fit_mean(ys, mu0, X, obj_rounds=150):
        mu = mu0.copy()
        for f0, te in folds:
            tr = played & (D < f0).values & ~np.isnan(ys) & np.isfinite(mu0); t_ = te & np.isfinite(mu0)
            b = B.lgbm(X[tr], ys[tr], {"objective": "poisson"}, obj_rounds, age(f0)[tr], np.log(mu0[tr])); mu[t_] = mu0[t_] * np.exp(b.predict(X[t_], raw_score=True))
        return mu

    # --- means
    allr = np.column_stack([FX["R"][20][:, si[s]] for s in B.BASE])
    MU = {}; MINFO = []
    teamcols = list(TF.columns); compcols = list(CF.columns)
    pcols = {"reb": ["sh_oreb", "shl_oreb", "sh_dreb", "shl_dreb"],
             "def": ["sh_stl", "shl_stl", "sh_blk", "shl_blk", "r36_pf", "r36_pfd"],
             "shot": ["sh_fga", "shl_fga", "sh_fta", "shl_fta", "r36_pfd", "r36_blka", "r3", "ftr", "pct2", "pct3", "pctft"]}
    tcols = {"reb": ["xmiss_off", "xmiss_def", "own_orb", "opp_drb_allow", "own_drb", "opp_orb", "xposs", "own_3par", "def_3par"],
             "def": ["opp_tovr", "opp_stl_allow", "opp_blk_allow", "opp_2par", "opp_paint", "opp_ftar", "xposs", "opp_pf", "xfga"],
             "shot": ["xfga", "xfta", "xposs", "def_3par", "def_ftar", "def_paint", "def_2pct", "opp_pf", "own_fga", "own_3par", "own_pf_drawn"]}
    ccols = {"reb": ["mates_min", "mates_oreb", "frac_oreb", "mates_dreb", "frac_dreb"],
             "def": ["mates_min", "mates_stl", "frac_stl", "mates_blk", "frac_blk"],
             "shot": ["mates_min", "mates_fga", "frac_fga", "mates_fta", "frac_fta", "mates_fg3a", "frac_fg3a"]}
    def rowdev(ys, v, m): return B.dev(ys[m], np.maximum(v[m], 1e-3))
    for s in THIN:
        j = si[s]; fam = FAM[s]; ys = y[s].values.astype(float)
        ofc = .5 * FX["of"][:, j] + .5 * FX["ofp"][:, j]; mu0 = np.maximum(mp * FX["rs"][:, j] * ofc, .01)
        X0 = np.column_stack([np.log(mu0), mp, FX["rs"][:, j] * 36, FX["of"][:, j], FX["ofp"][:, j], *[FX["R"][int(x)][:, j] for x in B.HL], FX["mg"][s], FX["vr"][s], allr, CT]).astype(np.float32); X0[~np.isfinite(X0)] = np.nan
        blocks_ = {"team": TF[tcols[fam]].values, "player": PF[pcols[fam]].values, "lineup": CF[ccols[fam]].values}
        cands = {"formula": mu0, "base2_stored": np.where(stored, BMU[:, B.PCODE[s]], mu0).astype(float), "gbm_base_feats": fit_mean(ys, mu0, X0)}
        for nm, Xb in blocks_.items(): cands["gbm+" + nm] = fit_mean(ys, mu0, np.column_stack([X0, Xb]).astype(np.float32))
        cands["gbm+all"] = fit_mean(ys, mu0, np.column_stack([X0, *blocks_.values()]).astype(np.float32))
        if s in MAKES:                      # makes = improved attempts x shrunk percentage, then corrected
            a = MAKES[s]
            pc = PF["pct2"].values if s == "fg2m" else PF["pct3"].values if s == "fg3m" else PF["pctft"].values if s == "ftm" else (PF["pct2"].values * (1 - PF["r3"].values) + PF["pct3"].values * PF["r3"].values)
            adj = ofc if s == "fg3m" else 1.
            comp = np.where(np.isfinite(pc), MU[a] * np.nan_to_num(pc), mu0); cands["compound_att_x_pct"] = np.maximum(comp, .01)
            Xc = np.column_stack([np.log(np.maximum(comp, .01)), pc, MU[a], X0, blocks_["team"]]).astype(np.float32)
            cands["gbm_on_compound"] = fit_mean(ys, np.maximum(comp, .01), Xc)
        e = ev & np.isfinite(mu0) & ~np.isnan(ys)
        best_new = min([k for k in cands if k.startswith("gbm")], key=lambda k: rowdev(ys, cands[k], e & dev_).mean())
        cands["avg_best_stored"] = .5 * cands[best_new] + .5 * cands["base2_stored"]
        score = {k: rowdev(ys, v, e & dev_).mean() for k, v in cands.items()}
        pick = min(score, key=score.get); MU[s] = cands[pick]
        for k, v in cands.items():
            r = dict(stat=s, variant=k, picked=int(k == pick))
            for nm, m in (("2425", e & (season == "2024-25")), ("2526", e & (season == "2025-26")), ("hold", e & hold)):
                if m.any(): r["dev_" + nm] = float(rowdev(ys, v, m).mean()); r["mae_" + nm] = float(np.abs(ys[m] - v[m]).mean())
            d = boot(rowdev(ys, v, e & dev_) - rowdev(ys, cands["base2_stored"], e & dev_), D.values[e & dev_]); r.update(d_vs_stored=d[0], lo=d[1], hi=d[2])
            MINFO.append(r)
        log("mean", s, "picked", pick)
    # rebounds total
    cr = {"base2_stored": np.where(stored, BMU[:, B.PCODE["reb"]], np.nan).astype(float), "oreb+dreb": MU["oreb"] + MU["dreb"]}
    cr["avg"] = .5 * cr["base2_stored"] + .5 * cr["oreb+dreb"]; ys = y["reb"].values.astype(float); e = ev & np.isfinite(cr["avg"]) & ~np.isnan(ys)
    pick = min(cr, key=lambda k: rowdev(ys, cr[k], e & dev_).mean()); MU["reb"] = np.where(np.isfinite(cr[pick]), cr[pick], cr["oreb+dreb"])
    for k, v in cr.items():
        r = dict(stat="reb", variant=k, picked=int(k == pick))
        for nm, m in (("2425", e & (season == "2024-25")), ("2526", e & (season == "2025-26")), ("hold", e & hold)):
            if m.any(): r["dev_" + nm] = float(rowdev(ys, v, m).mean()); r["mae_" + nm] = float(np.abs(ys[m] - v[m]).mean())
        d = boot(rowdev(ys, v, e & dev_) - rowdev(ys, cr["base2_stored"], e & dev_), D.values[e & dev_]); r.update(d_vs_stored=d[0], lo=d[1], hi=d[2]); MINFO.append(r)
    # --- periods
    team_blow = np.column_stack([F["edge"].values, F["mis"].values, F["team_net"].values, F["home"].values, F["b2b"].values])
    for s in PER_MODEL:
        st_, pp = s.split("_"); j = si[s]; js = si[st_]; ys = y[s].values.astype(float)
        ofc = .5 * FX["of"][:, j] + .5 * FX["ofp"][:, j]; mu0 = np.maximum(mp * FX["rs"][:, j] * ofc, .01)
        full = np.where(stored, BMU[:, B.PCODE[st_]], np.maximum(mp * FX["rs"][:, js] * FX["of"][:, js], .01)).astype(float)
        if st_ == "fg3m": full = np.where(np.isfinite(MU["fg3m"]), MU["fg3m"], full)
        if st_ == "reb": full = np.where(np.isfinite(MU["reb"]), MU["reb"], full)
        share = PF[f"share_{s}"].values.astype(float); mu1 = np.where(np.isfinite(share), np.maximum(full * share, .01), mu0)
        X0 = np.column_stack([np.log(mu0), mp, FX["rs"][:, j] * 36, FX["of"][:, j], FX["ofp"][:, j], *[FX["R"][int(x)][:, j] for x in B.HL], FX["mg"][s], FX["vr"][s], allr, CT]).astype(np.float32); X0[~np.isfinite(X0)] = np.nan
        X1 = np.column_stack([np.log(mu1), full, share, PF["msh_" + pp].values, PF["msh15_" + pp].values, PF[f"prm_{s}"].values * 36, mp, F["st_l1"].values, F["st_ew5"].values, F["st_ew20"].values,
                              F["min_sd"].values, F["posc"].values, team_blow, FX["of"][:, js], FX["of"][:, j], FX["R"][20][:, j], FX["R"][80][:, j], FX["rs"][:, js] * 36, TF["xposs"].values]).astype(np.float32); X1[~np.isfinite(X1)] = np.nan
        base_stored = np.where(stored, BMU[:, B.PCODE[s]], mu0).astype(float)
        X2 = np.column_stack([X1, np.log(np.maximum(base_stored, .01)), X0]).astype(np.float32)
        cands = {"formula": mu0, "base2_stored": base_stored, "full_x_share": mu1, "gbm_period_feats": fit_mean(ys, mu1, X1, 150), "gbm_period+base_feats": fit_mean(ys, mu1, X2, 150)}
        e = ev & np.isfinite(mu0) & ~np.isnan(ys) & np.isfinite(base_stored)
        best_new = min([k for k in cands if k.startswith("gbm")], key=lambda k: rowdev(ys, cands[k], e & dev_).mean())
        cands["avg_best_stored"] = .5 * cands[best_new] + .5 * base_stored
        score = {k: rowdev(ys, v, e & dev_).mean() for k, v in cands.items()}; pick = min(score, key=score.get); MU[s] = cands[pick]
        for k, v in cands.items():
            r = dict(stat=s, variant=k, picked=int(k == pick))
            for nm, m in (("2425", e & (season == "2024-25")), ("2526", e & (season == "2025-26")), ("hold", e & hold)):
                if m.any(): r["dev_" + nm] = float(rowdev(ys, v, m).mean()); r["mae_" + nm] = float(np.abs(ys[m] - v[m]).mean())
            d = boot(rowdev(ys, v, e & dev_) - rowdev(ys, base_stored, e & dev_), D.values[e & dev_]); r.update(d_vs_stored=d[0], lo=d[1], hi=d[2])
            MINFO.append(r)
        log("mean", s, "picked", pick)
    MI = pd.DataFrame(MINFO)
    show("mean_ablation (Poisson deviance, MAE of mean)", MI, 400)

    # --- distributions
    # minutes-ratio nodes from earlier folds, by predicted-minutes and volatility bins
    QS = (np.arange(9) + .5) / 9
    mpb = np.digitize(mp, [12, 18, 24, 30]); sdv = np.nan_to_num(F.min_sd.values.astype(float), nan=6.); sdb = np.digitize(sdv, [4, 6.5]); mcell = mpb * 3 + sdb
    ratio = np.where(played, ymin / np.maximum(mp, 1), np.nan)
    NODES = np.ones((N, 9), np.float32); NODEP = []
    # first folds also need history: nodes for every month from 2023-12
    for f in months:
        f0 = f.start_time; te = (ym == f).values; tr = played & isoof & (D < f0).values
        if tr.sum() < 1500: continue
        for cc in range(15):
            a = tr & (mcell == cc); b = te & (mcell == cc)
            if a.sum() < 100: a = tr & (mpb == cc // 3)
            q_ = np.quantile(ratio[a], QS); q_ = q_ / q_.mean()
            NODES[b] = q_; NODEP.append((str(f), cc, q_.round(4).tolist()))
    log("minute nodes")

    CHOICE = []; FINAL = {}; EVAL = []; CALOUT = []; PARAMS = [("minute_nodes", -1, m, cc, q_) for m, cc, q_ in NODEP]
    rng = np.random.default_rng(1)
    def gbm_phi(s, ys, mu):
        phi = np.full(N, 1.5); r2 = (ys - mu) ** 2 / np.maximum(mu, .05); lab = isoof & played & ~np.isnan(ys) & np.isfinite(mu)
        X = np.column_stack([np.log(np.maximum(mu, .01)), mp, mu / np.maximum(mp, 1), FX["vr"][s], F[["min_sd", "min_ew20", "st_ew20", "career", "since_gap", "missed", "posc", "mis", "newteam"]].values]).astype(np.float32)
        for f0, te in folds:
            tr = lab & (D < f0).values; cap = np.quantile(r2[tr], .999)
            phi[te] = np.clip(B.lgbm(X[tr], np.minimum(r2[tr], cap) + 1e-3, {"objective": "gamma", "num_leaves": 7}, 80).predict(X[te]), 1.02, 25)
        return phi

    def recal(C_all, idx_all, ys, mu, s, store=None):
        """PIT recalibration maps by size-of-mean bin, fitted on earlier folds. C_all covers rows idx_all."""
        pos_ = np.full(N, -1); pos_[idx_all] = np.arange(len(idx_all)); G = np.tile(UG, (len(idx_all), 1))
        yb = binval(np.nan_to_num(ys[idx_all]), s); K = C_all.shape[1]; r = np.arange(len(idx_all)); k = np.clip(yb, 0, K - 1).astype(int)
        hi = C_all[r, k]; lw = np.where(k > 0, C_all[r, np.maximum(k - 1, 0)], 0.); u = lw + np.random.default_rng(1).random(len(k)) * (hi - lw)
        lab = played[idx_all] & ~np.isnan(ys[idx_all]); muv = mu[idx_all]
        for f in months:
            f0 = f.start_time
            if f < pd.Period("2024-10", "M"): continue
            te = (ym == f).values[idx_all]
            if not te.any(): continue
            tr = lab & (D.values[idx_all] < np.datetime64(f0)) & (D.values[idx_all] >= np.datetime64(f0 - pd.Timedelta(days=800))) & (mp[idx_all] >= 8)
            if tr.sum() < 3000: continue
            cuts = np.quantile(muv[tr], [.25, .5, .75, .9]); bb = np.searchsorted(cuts, muv[tr]); tb = np.searchsorted(cuts, muv[te]); gs = []
            for q_ in range(5):
                uu = np.sort(u[tr][bb == q_]); g = (np.searchsorted(uu, UG, "right") + 150 * UG) / (len(uu) + 150); g[0] = 0; g[-1] = 1; gs.append(g)
                if store is not None: store.append((s, str(f), q_, float(cuts[q_ - 1]) if q_ else 0., len(uu), g.round(4).tolist()))
            G[te] = np.array(gs)[tb]
        return apply_G(C_all, G)

    # rows used to fit/score distributions: out-of-fold rows with mp>=8 (stored universe) plus 2023-24 style warm-up is not available
    dist_rows = np.flatnonzero(oof & stored)
    def cellfit(s, ys, mu, fam, idx):
        """fit per fold on all earlier played rows (warm-up included) -> phi, pi arrays over idx"""
        ph = np.full(N, 1.3); pi = np.zeros(N)
        lab = isoof & played & ~np.isnan(ys) & np.isfinite(mu) & (mp >= 8); yy = binval(np.nan_to_num(ys), s)
        for f0, te in folds:
            tr = np.flatnonzero(lab & (D < f0).values)
            cuts = np.quantile(mu[tr], [.2, .4, .6, .8, .93]); ce = np.digitize(mu, cuts)
            res = fit_cells(yy[tr], mu[tr], ce[tr], fam, NODES[tr] if fam == "mix" else None)
            for cc, (a, b) in res.items():
                m = te & (ce == cc); ph[m] = a; pi[m] = b
        return ph, pi

    DEVROWS = dev_[dist_rows] & played[dist_rows]
    def evaluate(C, s, ys, idx, mask):
        yb = binval(ys[idx][mask], s); return float(logscore(C[mask], yb).mean())

    order = [s for s in OUT if s != "fantasy"]
    for s in order:
        ys = y[s].values.astype(float); mu = np.maximum(np.nan_to_num(MU[s], nan=.01), .01); K = KMAX[s]; idx = dist_rows
        # K large enough for the data
        m_dev = DEVROWS & ~np.isnan(ys[idx])
        cand = {}; prm = {}
        phg = gbm_phi(s, ys, mu); cand["nb_gbm"] = nb_cdf(mu[idx], phg[idx], K); prm["nb_gbm"] = (phg, None)
        ph, _ = cellfit(s, ys, mu, "nb", idx); cand["nb_level"] = nb_cdf(mu[idx], ph[idx], K); prm["nb_level"] = (ph, None)
        if s in ("stl", "blk", "oreb", "dreb", "pf", "fta", "ftm") or "_" in s:
            ph, pi = cellfit(s, ys, mu, "zi", idx); cand["zinb_level"] = zinb_cdf(mu[idx], ph[idx], pi[idx], K); prm["zinb_level"] = (ph, pi)
        ph, _ = cellfit(s, ys, mu, "mix", idx); cand["minutes_mix"] = mix_cdf(mu[idx], ph[idx], NODES[idx], K); prm["minutes_mix"] = (ph, None)
        if s in MAKES:
            a = MAKES[s]; fa = FINAL[a]; pa = np.clip(mu[idx] / np.maximum(MU[a][idx], .05), .02, .98)
            phm = 1 + pa * (fa["phi"][idx] - 1); phf = np.full(N, 1.01); phf[idx] = np.maximum(phm, 1.001)
            cand["compound_binomial"] = nb_cdf(mu[idx], phf[idx], K); prm["compound_binomial"] = (phf, None)
        store = {}
        for k in list(cand):
            st_ = []; cand[k + "+pit"] = recal(cand[k], idx, ys, mu, s, st_); store[k + "+pit"] = st_
        sc = {k: evaluate(v, s, ys, idx, m_dev) for k, v in cand.items()}
        pick = min(sc, key=sc.get); base_name = pick.replace("+pit", "")
        BC = base_cdf(s, idx, K)
        yb = binval(np.nan_to_num(ys[idx]), s)
        for k, v in cand.items():
            r = dict(stat=s, variant=k, picked=int(k == pick))
            for nm, sm in (("2425", season[idx] == "2024-25"), ("2526", season[idx] == "2025-26"), ("hold", season[idx] == "2026-27")):
                m = sm & played[idx] & ~np.isnan(ys[idx])
                if m.any(): r["ls_" + nm] = evaluate(v, s, ys, idx, m); r["base_ls_" + nm] = evaluate(BC, s, ys, idx, m)
            CHOICE.append(r)
        phi_, pi_ = prm[base_name]
        FINAL[s] = dict(C=cand[pick], BC=BC, mu=mu, phi=phi_, pi=pi_, method=pick)
        if pick.endswith("+pit"): CALOUT += store[pick]
        log("dist", s, pick)

    # --- fantasy: joint simulation (Gaussian copula on normal scores of components)
    comps = list(FANW); idx = dist_rows; ysf = y["fantasy"].values.astype(float)
    CC = {}
    for s in comps:
        CC[s] = FINAL[s]["C"] if s in FINAL else base_cdf(s, idx, KMAX[s])
    Z = np.zeros((len(idx), len(comps)))
    for a, s in enumerate(comps):
        ys = y[s].values.astype(float)[idx]; k = np.clip(np.nan_to_num(ys), 0, CC[s].shape[1] - 1).astype(int); r = np.arange(len(idx))
        hi = CC[s][r, k]; lw = np.where(k > 0, CC[s][r, np.maximum(k - 1, 0)], 0.); u = lw + rng.random(len(idx)) * (hi - lw); Z[:, a] = ndtri(np.clip(u, 1e-4, 1 - 1e-4))
    muf = sum(w * np.nan_to_num(MU[s] if s in MU else BMU[:, B.PCODE[s]]) for s, w in FANW.items())
    ND = 2000; G0 = rng.standard_normal((ND, len(comps))); G0 = (G0 - G0.mean(0)) @ np.linalg.inv(np.linalg.cholesky(np.cov(G0.T))).T
    KF = KMAX["fantasy"]; CORR = []
    def smooth(C):
        p_ = np.diff(C, axis=1, prepend=0.); q_ = .5 * p_; q_[:, 1:] += .25 * p_[:, :-1]; q_[:, :-1] += .25 * p_[:, 1:]; q_[:, 0] += .25 * p_[:, 0]
        return np.minimum(np.cumsum(q_, 1) / q_.sum(1, keepdims=True), 1.).astype(np.float32)
    def simulate(use_corr):
        C = np.zeros((len(idx), KF), np.float32); M = np.zeros(len(idx)); V_ = np.zeros(len(idx))
        for f0, te in folds:
            te_ = np.flatnonzero(te[idx]); tr = (D.values[idx] < np.datetime64(f0)) & played[idx]
            R = np.eye(len(comps))
            if use_corr and tr.sum() > 2000: R = np.corrcoef(Z[tr].T)
            if use_corr: CORR.append((str(f0.date()), R.round(3).tolist()))
            U = ndtr(G0 @ np.linalg.cholesky(R).T)
            for lo in range(0, len(te_), 1500):
                ii = te_[lo:lo + 1500]; n = len(ii); tot = np.zeros((n, ND), np.float32); off = np.arange(n)[:, None] * 2.
                for a, s in enumerate(comps):
                    K = CC[s].shape[1]; flat = (CC[s][ii].astype(np.float64) + off).ravel(); o = np.argsort(U[:, a])
                    pos_ = np.searchsorted(flat, U[o, a][None, :] + off) - np.arange(n)[:, None] * K
                    v = np.empty((n, ND), np.float32); v[:, o] = np.minimum(pos_, K - 1); tot += FANW[s] * v
                M[ii] = tot.mean(1); V_[ii] = tot.var(1)
                b = np.clip(np.floor(tot + .5), 0, KF - 1).astype(np.int64) + np.arange(n)[:, None] * KF
                hist = np.bincount(b.ravel(), minlength=n * KF).reshape(n, KF) + 1e-3
                C[ii] = np.cumsum(hist, 1) / hist.sum(1, keepdims=True)
        return smooth(C), M, V_
    Ci = simulate(False); Cc = simulate(True)
    BC = base_cdf("fantasy", idx, KF)
    # moment-matched gamma: joint-simulation variance (copula) around the summed component means
    phm = np.full(N, np.nan); phm[idx] = np.clip(Cc[2] / np.maximum(Cc[1], .5), .3, 25)
    mug = np.maximum(muf, .5)
    cand = {"base2_gamma": BC, "sim_independent": Ci[0], "sim_copula": Cc[0], "sim_moments_gamma": gamma_cdf_grid(mug[idx], phm[idx], KF)}
    cand["avg_sim_base2"] = (.5 * cand["sim_copula"] + .5 * BC).astype(np.float32)
    store = {}
    for k in [k for k in cand if k != "base2_gamma"]:
        st_ = []; cand[k + "+pit"] = recal(cand[k], idx, ysf, muf, "fantasy", st_); store[k + "+pit"] = st_
    m_dev = DEVROWS & ~np.isnan(ysf[idx]); sc = {k: evaluate(v, "fantasy", ysf, idx, m_dev) for k, v in cand.items()}; pick = min(sc, key=sc.get)
    for k, v in cand.items():
        r = dict(stat="fantasy", variant=k, picked=int(k == pick))
        for nm, sm in (("2425", season[idx] == "2024-25"), ("2526", season[idx] == "2025-26"), ("hold", season[idx] == "2026-27")):
            m = sm & played[idx] & ~np.isnan(ysf[idx])
            if m.any(): r["ls_" + nm] = evaluate(v, "fantasy", ysf, idx, m); r["base_ls_" + nm] = evaluate(BC, "fantasy", ysf, idx, m)
        CHOICE.append(r)
    fmu, fphi = muf, None
    if pick.startswith("sim_moments"): fphi = phm
    if pick == "base2_gamma": fmu, fphi = BMU[:, B.PCODE["fantasy"]].astype(float), BPHI[:, B.PCODE["fantasy"]].astype(float)
    FINAL["fantasy"] = dict(C=cand[pick], BC=BC, mu=fmu, phi=fphi, pi=None, method=pick)
    if pick.endswith("+pit"): CALOUT += store[pick]
    PARAMS += [("fantasy_corr", -1, d, 0, R) for d, R in CORR]
    log("fantasy", pick)
    show("distribution_ablation (log score; base = stored base2 calibrated)", pd.DataFrame(CHOICE), 400)

    # --- scorecard
    idx = dist_rows; day = D.values[idx]; tier = np.where(mp[idx] < 20, "<20", np.where(mp[idx] < 28, "20-28", "28+"))
    CUR = []; TAIL = []
    for s in OUT:
        ys = y[s].values.astype(float)[idx]; V = FINAL[s]; K = V["C"].shape[1]; good = played[idx] & ~np.isnan(ys); yb = binval(np.nan_to_num(ys), s)
        bm = (BMU[idx, B.PCODE[s]]).astype(float)
        nm_mean = V["mu"][idx].astype(float)
        step = 3 if s == "fantasy" else 1
        k0 = np.floor(np.nan_to_num(bm)).astype(int)          # common lines, from the baseline mean: k0+.5 and +-step
        for label, C, mean in (("base", V["BC"], bm), ("new", V["C"], nm_mean)):
            med = np.argmax(C >= .5, axis=1).astype(float)
            ls = logscore(C, yb); cr = crps(C, yb)
            hi = C[np.arange(len(idx)), np.clip(yb, 0, K - 1).astype(int)]; lw = np.where(yb > 0, C[np.arange(len(idx)), np.clip(yb - 1, 0, K - 1).astype(int)], 0.)
            pit = lw + np.random.default_rng(5).random(len(idx)) * (hi - lw)
            V[label] = dict(ls=ls, cr=cr, ae=np.abs(ys - mean), aem=np.abs(ys - med), mean=mean, pit=pit)
        for sea in ("2024-25", "2025-26", "dev", "2026-27"):
            sm = dev_[idx] if sea == "dev" else season[idx] == sea
            for tr_ in ("all", "<20", "20-28", "28+"):
                m = good & sm & (np.ones(len(idx), bool) if tr_ == "all" else tier == tr_)
                if m.sum() < 100: continue
                r = dict(stat=s, season=sea, tier=tr_, n=int(m.sum()), method=V["method"], avg_actual=float(ys[m].mean()))
                for lab in ("base", "new"):
                    z = V[lab]; h_, _ = np.histogram(z["pit"][m], bins=10, range=(0, 1))
                    r.update({f"mae_{lab}": float(z["ae"][m].mean()), f"maemed_{lab}": float(z["aem"][m].mean()), f"bias_{lab}": float((z["mean"][m] - ys[m]).mean()),
                              f"ls_{lab}": float(z["ls"][m].mean()), f"crps_{lab}": float(z["cr"][m].mean()), f"pitdev_{lab}": float(np.abs(h_ / m.sum() - .1).max())})
                if tr_ == "all":
                    for met in ("ae", "ls", "cr"):
                        d = boot(V["new"][met][m] - V["base"][met][m], day[m]); r.update({f"d_{met}": d[0], f"d_{met}_lo": d[1], f"d_{met}_hi": d[2]})
                EVAL.append(r)
            m = good & sm
            if not m.any(): continue
            for off, nm in ((-step, "med-step"), (0, "med"), (step, "med+step"), (-2 * step, "low_tail"), (2 * step, "high_tail")):
                k = k0 + off; mm_ = m & (k >= 0) & (k < K - 1)
                if mm_.sum() < 200: continue
                o = (yb[mm_] <= k[mm_]).astype(float); r = dict(stat=s, season=sea, line=nm, n=int(mm_.sum()), freq_under=float(o.mean()))
                for lab, C in (("base", V["BC"]), ("new", V["C"])):
                    pr = C[np.flatnonzero(mm_), k[mm_]].astype(float); r[f"p_{lab}"] = float(pr.mean())
                    if 0 < o.mean() < 1:
                        b, se = B.logit_fit(B.lgt(pr), o); r[f"slope_{lab}"] = float(b[1]); r[f"se_{lab}"] = float(se[1])
                    r[f"brier_{lab}"] = float(((pr - o) ** 2).mean())
                    conf = np.maximum(pr, 1 - pr); top = conf >= .7
                    if top.sum() > 50: r[f"conf70_stated_{lab}"] = float(conf[top].mean()); r[f"conf70_hit_{lab}"] = float(((pr[top] >= .5) == (o[top] == 1)).mean()); r[f"conf70_n_{lab}"] = int(top.sum())
                CUR.append(r)
    EVDF = pd.DataFrame(EVAL); CU = pd.DataFrame(CUR)
    show("scorecard (all tiers in table)", EVDF[(EVDF.tier == "all") & EVDF.season.isin(["dev", "2026-27"])][["stat", "season", "n", "method", "mae_base", "mae_new", "d_ae_lo", "d_ae_hi", "bias_base", "bias_new", "ls_base", "ls_new", "d_ls_lo", "d_ls_hi", "crps_base", "crps_new", "d_cr_lo", "d_cr_hi", "pitdev_base", "pitdev_new"]], 100)
    show("line_calibration (dev and hold)", CU[CU.season.isin(["dev", "2026-27"])][[k for k in ["stat", "season", "line", "n", "freq_under", "p_base", "p_new", "slope_base", "slope_new", "brier_base", "brier_new", "conf70_stated_base", "conf70_hit_base", "conf70_stated_new", "conf70_hit_new"] if k in CU]], 400)

    if STAGE == "all":
        save(c, rows, D, mp, mcell, FINAL, idx, CALOUT, PARAMS, B.PCODE)
        EV["scorecard_full"] = EVDF; EV["line_calibration_full"] = CU
        save_eval(c, list(EV))
    try:
        appendix(c, rows, D, played, FINAL, idx, y)
    finally:
        if STAGE == "all": save_eval(c, [k for k in EV if k.startswith("appendix")])
    log("DONE")


def leak(h, t, tl, pm, pl, rows, TF, PF):
    """truncation invariance for the new features: rebuild them with every game on or after the date removed"""
    o = []
    for d in ("2025-03-05", "2026-01-15", "2026-12-04"):
        dd = pd.Timestamp(d); m = (rows.d == dd).values
        if not m.any(): continue
        hh = h[h.d < dd]; tt = t[t.d < dd]; g = set(tt.gid.unique())
        a = team_features(tt, tl[tl.gid.isin(g)], rows[m]); b = player_features(hh, tl[tl.gid.isin(g)], pm[pm.gid.isin(g)], rows[m])
        for nm, X, Y in (("team", TF[m].values, a.values), ("player", PF[m].values, b.values)):
            e = ~np.isclose(X.astype(float), Y.astype(float), rtol=1e-3, atol=1e-3, equal_nan=True)
            o.append((d, nm, int(m.sum()), e.size, int(e.sum())))
    show("leak_truncation_new_features", pd.DataFrame(o, columns=["date", "block", "rows", "values", "different"]))


def save(c, rows, D, mp, mcell, FINAL, idx, CALOUT, PARAMS, PCODE):
    props = OUT
    r = rows.iloc[idx]; ds = D.iloc[idx].dt.strftime("%Y-%m-%d").values
    MUa = np.column_stack([FINAL[s]["mu"][idx] for s in props])
    PHa = np.column_stack([FINAL[s]["phi"][idx] if FINAL[s]["phi"] is not None else np.full(len(idx), np.nan) for s in props])
    PIa = np.column_stack([FINAL[s]["pi"][idx] if FINAL[s]["pi"] is not None else np.zeros(len(idx)) for s in props])
    arr = lambda v: "{" + ",".join(f"{x:.4g}" if np.isfinite(x) else "NULL" for x in v) + "}"
    with c.cursor() as cur:
        cur.execute("DROP TABLE IF EXISTS nba_research.x2_thin_proj, nba_research.x2_thin_props, nba_research.x2_thin_cal, nba_research.x2_thin_params, nba_research.x2_thin_eval")
        cur.execute("CREATE TABLE nba_research.x2_thin_proj (game_date date, player_id int, game_id int, asof_universe boolean, exp_min real, min_cell smallint, mean real[], phi real[], pi real[])")
        cur.execute("CREATE TABLE nba_research.x2_thin_props (prop_id smallint primary key, prop text, dist text, method text, base2_prop_id smallint, grid_k int)")
        cur.execute("CREATE TABLE nba_research.x2_thin_cal (prop_id smallint, month text, mu_bin smallint, mu_from real, n int, g real[])")
        cur.execute("CREATE TABLE nba_research.x2_thin_params (kind text, prop_id smallint, key text, cell smallint, data jsonb)")
        cur.execute("CREATE TABLE nba_research.x2_thin_eval (section text, row_no int, data jsonb)")
        for i, s in enumerate(props):
            meth = FINAL[s]["method"]; dist = ("gamma" if meth.startswith(("sim_moments", "base2")) else "sim_grid") if s == "fantasy" else "zinb" if meth.startswith("zinb") else "nb_minmix" if meth.startswith("minutes_mix") else "negbin"
            cur.execute("INSERT INTO nba_research.x2_thin_props VALUES (%s,%s,%s,%s,%s,%s)", (i, s, dist, meth, PCODE[s], KMAX[s]))
        o = np.lexsort((r.pid.values, ds)); mpv = mp[idx]; mc = mcell[idx]
        with cur.copy("COPY nba_research.x2_thin_proj FROM STDIN") as cp:
            for i in o:
                cp.write(f"{ds[i]}\t{r.pid.values[i]}\t{r.gid.values[i]}\t{'t' if r.uni.values[i] == 1 else 'f'}\t{mpv[i]:.2f}\t{mc[i]}\t{arr(MUa[i])}\t{arr(PHa[i])}\t{arr(PIa[i])}\n")
        cur.execute("CREATE INDEX x2_thin_proj_i ON nba_research.x2_thin_proj (game_date, player_id)")
        code = {s: i for i, s in enumerate(props)}
        with cur.copy("COPY nba_research.x2_thin_cal FROM STDIN") as cp:
            for x in CALOUT: cp.write_row((code[x[0]], x[1], x[2], x[3], x[4], "{" + ",".join(map(str, x[5])) + "}"))
        with cur.copy("COPY nba_research.x2_thin_params FROM STDIN") as cp:
            for x in PARAMS: cp.write_row((x[0], x[1], x[2], x[3], json.dumps(x[4])))
        if FINAL["fantasy"]["method"].startswith(("sim_", "avg_")):      # no closed form: keep the calibrated CDF, k = P(score < k+.5), trimmed at .9995
            C = FINAL["fantasy"]["C"]
            cur.execute("DROP TABLE IF EXISTS nba_research.x2_thin_fantasy")
            cur.execute("CREATE TABLE nba_research.x2_thin_fantasy (game_date date, player_id int, game_id int, cdf real[])")
            with cur.copy("COPY nba_research.x2_thin_fantasy FROM STDIN") as cp:
                for i in o:
                    n_ = min(int(np.searchsorted(C[i], .9995)) + 1, C.shape[1])
                    cp.write(f"{ds[i]}\t{r.pid.values[i]}\t{r.gid.values[i]}\t" + "{" + ",".join(f"{x:.3g}" for x in C[i, :n_]) + "}\n")
            cur.execute("CREATE INDEX x2_thin_fantasy_i ON nba_research.x2_thin_fantasy (game_date, player_id)")
        cur.execute("SELECT count(*), pg_total_relation_size('nba_research.x2_thin_proj')/1048576, min(game_date), max(game_date) FROM nba_research.x2_thin_proj"); print("SAVED", cur.fetchone(), flush=True)

def save_eval(c, keys):
    with c.cursor() as cur:
        with cur.copy("COPY nba_research.x2_thin_eval FROM STDIN") as cp:
            for k in keys:
                for i, z in enumerate(json.loads(EV[k].to_json(orient="records"))): cp.write_row((k, i, json.dumps(z)))
    log("eval saved", keys)


def appendix(c, rows, D, played, FINAL, idx, y):
    """DESCRIPTIVE ONLY - these lines have already been studied; this is not a test."""
    a, b = ("2026-12", "2026-12") if STAGE == "sample" else ("2024-10", "2026-12")
    L = B.legs(c, a, b); L = L[(~L.is_alt.isin([True, "t"])) & L.app.isin(["prizepicks", "underdog"]) & L["prop"].isin(OUT)]
    L = L.sort_values("side").drop_duplicates(["d", "app", "pid", "prop", "line"])
    pos_ = pd.Series(np.arange(len(idx)), index=pd.MultiIndex.from_arrays([D.values[idx], rows.pid.values[idx]])); pos_ = pos_[~pos_.index.duplicated()]
    L["ri"] = pos_.reindex(pd.MultiIndex.from_arrays([L.d.values, L.pid.values])).values; L = L[L.ri.notna()].copy(); L["ri"] = L.ri.astype(int)
    L["over"] = np.where(L.side == "O", L.won, 1 - L.won); L["p_base"] = np.nan; L["p_new"] = np.nan
    for s, g in L.groupby("prop"):
        line = g.line.values.astype(float); fl = np.floor(line + 1e-9).astype(int); integ = (np.abs(line - np.round(line)) < 1e-6) & (s != "fantasy")
        if s == "fantasy": fl = np.floor(line).astype(int)   # grid cell k holds [k-.5, k+.5)
        for lab, C in (("p_base", FINAL[s]["BC"]), ("p_new", FINAL[s]["C"])):
            K = C.shape[1]; hi = C[g.ri.values, np.clip(fl, 0, K - 1)].astype(float)
            lo = np.where(integ, C[g.ri.values, np.clip(fl - 1, 0, K - 1)], hi)
            L.loc[g.index, lab] = np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)
    o = []; o2 = []
    L["fam"] = np.where(L["prop"].str.contains("_"), "period", L["prop"])
    for (app, sea, fam), g in L.groupby(["app", "season", "fam"]):
        if len(g) < 100: continue
        r = dict(app=app, season=sea, prop=fam, n=len(g))
        for lab in ("p_base", "p_new"):
            p_ = g[lab].values; conf = np.maximum(p_, 1 - p_); hit = ((p_ >= .5) == (g.over.values == 1))
            if g.over.nunique() > 1: bb, _ = B.logit_fit(B.lgt(p_), g.over.values); r["slope_" + lab[2:]] = float(bb[1])
            r["ll_" + lab[2:]] = float(B.ll(p_, g.over.values).mean()); r["hit_side_" + lab[2:]] = float(hit.mean()); r["stated_" + lab[2:]] = float(conf.mean())
            q_ = np.quantile(conf, .9); r["top10_stated_" + lab[2:]] = float(conf[conf >= q_].mean()); r["top10_hit_" + lab[2:]] = float(hit[conf >= q_].mean())
        o.append(r)
    show("appendix_posted_lines_by_prop (NOT A TEST)", pd.DataFrame(o), 200)
    for app, g in L.groupby("app"):
        for lab in ("p_base", "p_new"):
            p_ = g[lab].values; conf = np.maximum(p_, 1 - p_); hit = ((p_ >= .5) == (g.over.values == 1))
            dec = pd.qcut(conf, 10, labels=False, duplicates="drop")
            for d_ in range(10):
                m = dec == d_
                if m.any(): o2.append(dict(app=app, model=lab[2:], decile=d_ + 1, n=int(m.sum()), predicted=float(conf[m].mean()), actual=float(hit[m].mean())))
    show("appendix_posted_lines_deciles (NOT A TEST)", pd.DataFrame(o2), 60)


if __name__ == "__main__":
    main()
