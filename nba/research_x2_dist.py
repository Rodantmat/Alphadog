#!/usr/bin/env python3
"""
X2 DIST R1 (research only): which outcome distribution turns (baseline mean, expected minutes, minutes spread, player history) into P(over any line)?
Reads nba_research.x2_baseline_v2_* (layer D), box scores, and x2_legs (second read-out only; no market number enters any model).
Writes ONLY nba_research.x2_dist_* (eval, params, choice).

Cut-off rule: every pooled parameter used for month M is fitted on player-games dated before the first day of M (baseline means of those months are
already out-of-fold). Player-level dispersion/correlation multipliers use that player's games dated strictly before the slate date.
STAGE=dev   data through 2026-06-30 only; box-score choice per prop made on 2024-11-01..2026-01-31, validated on 2026-02-01..06-30; choice stored.
STAGE=final reads the stored choice and also scores 2026-27 (once).
"""
import glob, io, json, os, re, sys, time
import numpy as np, pandas as pd
from scipy.special import ndtr, gammainc
from scipy import stats as st

T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

STAGE = os.environ.get("STAGE", "dev")
END = "2026-06-30" if STAGE == "dev" else "2027-06-30"
DEV_END = pd.Timestamp("2026-01-31"); FIRST_TEST = pd.Timestamp("2024-11-01")
BASE = ["pts", "reb", "ast", "fg3m", "fg3a", "stl", "blk", "tov", "fga", "fgm", "fta", "ftm", "fg2a", "fg2m", "oreb", "dreb", "pf"]
FULL = BASE + ["dunks"]
CW = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
      "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1}}
PER = [f"{s}_{q}" for q in ("q1", "h1") for s in ("pts", "reb", "ast", "fg3m", "pra")]
PROPS = FULL + list(CW) + PER
WSL = np.array([0, .02, .05, .1, .2, .3, .4, .5, .6, .7, .8, .9, .95, 1.]); W = np.diff(WSL); NN = len(W)
UG = np.linspace(0, 1, 51); KPLY = 50.; KRHO = 60.
APPS = ["prizepicks", "underdog", "sleeper", "betr", "fliff"]
GROUP = {"pts": "points", "pra": "combos", "pr": "combos", "pa": "combos", "ra": "combos", "fantasy": "fantasy", "reb": "reb_ast", "ast": "reb_ast",
         "fg3m": "threes", "fg3a": "threes", "stl": "defense", "blk": "defense", "stocks": "defense", "oreb": "oreb_dreb", "dreb": "oreb_dreb",
         "tov": "tov_pf", "pf": "tov_pf", "fga": "shot_volume", "fgm": "shot_volume", "fta": "shot_volume", "ftm": "shot_volume", "fg2a": "shot_volume",
         "fg2m": "shot_volume", "dunks": "dunks", **{p: "period" for p in PER}}
def parts_of(prop):
    s, _, q = prop.partition("_")
    if s not in CW: return None
    return {a + ("_" + q if q else ""): w for a, w in CW[s].items()}
def is_cont(prop): return prop.startswith("fantasy")

# ---------------------------------------------------------------- data
def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(bytes(x))
    b.seek(0); return pd.read_csv(b, low_memory=False)

def load(c):
    pid_ = {r[1]: r[0] for r in c.execute("SELECT prop_id, prop FROM nba_research.x2_baseline_v2_props").fetchall()}
    cols = ",".join(f"mean[{pid_[p]+1}] AS m_{p}, phi[{pid_[p]+1}]/1000.0 AS f_{p}" for p in PROPS)
    R = q(c, f"SELECT game_date d, player_id pid, game_id::bigint gid, team_id tid, opp_id opp, exp_min, min_sd, formula_version fv, {cols} FROM nba_research.x2_baseline_v2_rows WHERE layer='D' AND game_date BETWEEN '2024-10-01' AND '{END}'")
    R["d"] = pd.to_datetime(R.d); log("baseline rows", len(R), "versions", R.fv.value_counts().to_dict())
    maps = {}
    for m, prid, cuts, g in c.execute("SELECT month, prop_id, cuts, g FROM nba_research.x2_baseline_v2_maps WHERE layer='D' AND month>='2024-10-01'").fetchall():
        maps[(pd.Timestamp(m), prid)] = (np.array(cuts, float), np.array(g, float).reshape(-1, 51))
    basic = "nba_player_id pid, game_id::bigint gid, game_date d, min, pts, reb, ast, fg3m, fg3a, stl, blk, tov, fga, fgm, fta, ftm, oreb, dreb, pf"
    h = pd.concat([q(c, f"SELECT {basic} FROM nba_stats.player_game_log{s} WHERE min>0 AND game_date BETWEEN '2024-10-01' AND '{END}'") for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["pid", "gid"])
    h["fg2a"] = h.fga - h.fg3a; h["fg2m"] = h.fgm - h.fg3m
    dk = q(c, "SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, max(dunks_made) dunks FROM nba_stats.player_dunks GROUP BY 1,2")
    h = h.merge(dk, on=["pid", "gid"], how="left"); h.loc[h.dunks.isna() & h.gid.isin(set(dk.gid)), "dunks"] = 0.
    pc = "pts, reb, ast, fg3m"
    p = q(c, f"""SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, period, {pc} FROM nba_stats.player_period_log WHERE period<=2
        UNION ALL SELECT replace(player_id,'nba_','')::bigint, game_id::bigint, period, pts, oreb+dreb, ast, fg3m FROM nba_research.x2_raw_player_period WHERE period<=2""")
    have = set(p.gid); add = []
    for f in sorted(glob.glob("nba/data/nba_player_game_log_q[12]_20[0-9][0-9]_[0-9][0-9].json")):
        z = pd.DataFrame(json.load(open(f))["records"]); z.columns = [x.lower() for x in z.columns]; z["period"] = int(re.search(r"_q(\d)_", f).group(1))
        z["pid"] = z.player_id.astype("int64"); z["gid"] = z.game_id.astype("int64"); add.append(z.loc[~z.gid.isin(have), ["pid", "gid", "period"] + pc.split(", ")])
    if add: p = pd.concat([p] + add, ignore_index=True)
    p = p.drop_duplicates(["pid", "gid", "period"])
    pos = pd.concat([q(c, "SELECT nba_player_id pid, position pos FROM nba_ref.players WHERE position IS NOT NULL AND nba_player_id IS NOT NULL"),
                     q(c, "SELECT player_id::bigint pid, max(position) pos FROM nba_research.x2_signals_player WHERE position IS NOT NULL GROUP BY 1")]).drop_duplicates("pid", keep="last")
    t = pd.concat([q(c, f"SELECT nba_team_id tid, game_id::bigint gid, season, game_date d, plus_minus pm FROM nba_team.team_game_log{s} WHERE game_date BETWEEN '2024-10-01' AND '{END}'") for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["tid", "gid"])
    alias = dict(c.execute("SELECT app_prop, prop FROM nba_research.x2_baseline_v2_alias").fetchall())
    apps = ",".join(f"'{a}'" for a in APPS)
    L = q(c, f"""SELECT game_date d, season, app, player_id pid, prop, line, side, stat_actual, won, void::int AS void FROM nba_research.x2_legs
        WHERE app IN ({apps}) AND game_date BETWEEN '2024-10-01' AND '{END}' AND line_type='regular' AND playable AND NOT coalesce(is_alt,false) AND player_id IS NOT NULL""")
    log("box", len(h), "period rows", len(p), "legs", len(L))
    return R, maps, pid_, h, p, pos, t, alias, L

def build(R, h, p, pos, t, alias, L):
    for k in (1, 2):
        z = p[p.period == k][["pid", "gid", "pts", "reb", "ast", "fg3m"]].rename(columns={x: f"{x}_p{k}" for x in ("pts", "reb", "ast", "fg3m")}); h = h.merge(z, on=["pid", "gid"], how="left")
    okq = h.gid.isin(set(p.gid))
    for s in ("pts", "reb", "ast", "fg3m"):
        a, b = h[f"{s}_p1"].fillna(0).where(okq), h[f"{s}_p2"].fillna(0).where(okq); h[f"{s}_q1"] = a; h[f"{s}_h1"] = a + b
    for s, w in CW.items(): h[s] = sum(h[a] * v for a, v in w.items())
    for x in ("q1", "h1"): h[f"pra_{x}"] = h[f"pts_{x}"] + h[f"reb_{x}"] + h[f"ast_{x}"]
    R = R.merge(h[["pid", "gid", "min"] + PROPS].rename(columns={x: "y_" + x for x in PROPS}), on=["pid", "gid"], how="inner")
    R = R.sort_values(["d", "gid", "pid"]).reset_index(drop=True)
    R["pos"] = R.pid.map(dict(zip(pos.pid, pos.pos.astype(str).str[0]))).map({"G": 0, "F": 1, "C": 2}).fillna(1).astype(int)
    # team strength gap as of the day before: season point margin shrunk with 5 games (no market input)
    t = t.sort_values(["tid", "d"]); g = t.groupby(["tid", "season"]).pm; t["net"] = (g.cumsum() - t.pm) / (g.cumcount() + 5)
    net = dict(zip(zip(t.tid, t.gid), t.net))
    R["mis"] = [abs(net.get((a, g_), 0) - net.get((b, g_), 0)) for a, b, g_ in zip(R.tid, R.opp, R.gid)]
    R["month"] = R.d.dt.to_period("M").dt.to_timestamp()
    R["season"] = np.where(R.d < "2025-08-01", "2024-25", np.where(R.d < "2026-08-01", "2025-26", "2026-27"))
    R["mb"] = np.searchsorted([10, 16, 22, 28, 33], R.exp_min.values) * 3 + np.searchsorted([5, 7.5], R.min_sd.fillna(6).values)
    R["ratio"] = np.clip(R["min"] / np.maximum(R.exp_min, 1), .02, 3.)
    # legs: one row per date/app/player/prop/line
    L["d"] = pd.to_datetime(L.d); L["p"] = L.prop.map(lambda x: alias.get(x, x)); L = L[L.p.isin(PROPS)].copy()
    key = pd.Series(np.arange(len(R)), index=pd.MultiIndex.from_arrays([R.d, R.pid]))
    key = key[~key.index.duplicated()]
    L["ri"] = key.reindex(pd.MultiIndex.from_arrays([L.d, L.pid.astype("int64")])).values
    n0 = len(L); L = L[L.ri.notna()].copy(); L["ri"] = L.ri.astype(int)
    log("legs joined to a played baseline row", len(L), "of", n0)
    L = L.drop_duplicates(["d", "app", "pid", "p", "line", "side"]).reset_index(drop=True)
    return R, L

# ---------------------------------------------------------------- distributions: every one returns F[n, K+1] = P(Y <= k), k = 0..K (fantasy: P(Y <= k+0.5))
def nb_cdf(mu, phi, K):
    mu = np.maximum(mu, .003); phi = np.clip(phi, 1.001, 200.); r = mu / (phi - 1); qq = 1 - 1 / phi
    pm = np.exp(-r * np.log(phi)); F = np.empty((len(mu), K + 1)); acc = pm.copy(); F[:, 0] = acc
    for k in range(1, K + 1): pm = pm * (r + k - 1) / k * qq; acc = acc + pm; F[:, k] = acc
    return np.minimum(F, 1.)
def pois_cdf(mu, K): return nb_cdf(mu, np.full(len(mu), 1.001), K)
def norm_cdf(mu, V, K): return ndtr((np.arange(K + 1)[None, :] + .5 - mu[:, None]) / np.sqrt(V)[:, None])
def gam_cdf(mu, V, K, off=.5):
    m = mu + off; return gammainc((m * m / V)[:, None], (np.arange(K + 1)[None, :] + .5 + off) * (m / V)[:, None])
Z = np.linspace(-6, 9, 1501); SHAPES = [0, 1, 2, 3, 4, 6, 9]
def _sn(a):
    d = a / np.sqrt(1 + a * a); m = d * np.sqrt(2 / np.pi); om = 1 / np.sqrt(1 - m * m); return st.skewnorm.cdf(Z, a, loc=-m * om, scale=om)
SN = {a: _sn(a) for a in SHAPES}
def sn_cdf(mu, V, shape, K):
    z = (np.arange(K + 1)[None, :] + .5 - mu[:, None]) / np.sqrt(V)[:, None]; out = np.empty_like(z)
    for a in np.unique(shape):
        m = shape == a; out[m] = np.interp(z[m], Z, SN[a])
    return out
def take(F, k):
    """F at column index k per row (k<0 -> 0, k>K -> 1)"""
    K = F.shape[1] - 1; k = np.asarray(k); j = np.clip(k, 0, K).astype(int); v = F[np.arange(len(F))[:, None] if k.ndim == 2 else np.arange(len(F)), j]
    return np.where(k < 0, 0., np.where(k > K, 1., v))
def take_c(F, x):
    """continuous: x is a real value; F[:,k] = P(Y<=k+.5)"""
    K = F.shape[1] - 1; t = np.clip(np.asarray(x, float) - .5, -1, K); i = np.floor(t).astype(int); f = t - i; r = np.arange(len(F))[:, None] if t.ndim == 2 else np.arange(len(F))
    lo = np.where(i < 0, 0., F[r, np.clip(i, 0, K)]); hi = F[r, np.clip(i + 1, 0, K)]; return lo + f * (hi - lo)
def powfit(x, e2):
    x = np.maximum(x, .02); o = np.argsort(x); ch = np.array_split(o, 20); mx = np.array([x[c].mean() for c in ch]); mv = np.array([np.maximum(e2[c].mean(), 1e-4) for c in ch]); w = np.sqrt([len(c) for c in ch])
    b, a = np.polyfit(np.log(mx), np.log(mv), 1, w=w); b = float(np.clip(b, .7, 2.2)); a = float(np.exp(np.average(np.log(mv) - b * np.log(mx), weights=w))); return a, b
def pv(ab, mu): return ab[0] * np.maximum(mu, .02) ** ab[1]

def day_cum(df_key_pid, d, val):
    """sum and count of val over the SAME player's earlier dates. rows sorted by date"""
    s = pd.DataFrame({"p": df_key_pid, "v": np.nan_to_num(val), "n": np.isfinite(val) * 1.})
    g = s.groupby("p")[["v", "n"]]; c = g.cumsum(); return c.v.values - s.v.values, c.n.values - s.n.values

# ---------------------------------------------------------------- minutes mixture
def min_tables(R, months, with_mis):
    """per month: node ratios per cell from earlier months. cell = exp_min bin x spread bin (x strength gap > 6)"""
    cell = R.mb.values * 2 + (R.mis.values > 6) if with_mis else R.mb.values * 2
    out = {}
    for m in months:
        tr = (R.month < m).values
        if tr.sum() < 1500: continue
        z = R.ratio.values[tr]; c = cell[tr]; T = np.zeros((36, NN))
        def nodes(v):
            v = np.sort(v); n = len(v); e = np.round(WSL * n).astype(int); return np.array([v[e[i]:max(e[i + 1], e[i] + 1)].mean() for i in range(NN)])
        for j in range(36):
            sel = c == j
            if sel.sum() < 200: sel = (c // 2) == (j // 2)
            if sel.sum() < 200: sel = (c // 6) == (j // 6)
            T[j] = nodes(z[sel] if sel.sum() >= 200 else z)
        out[m] = T
    return out, cell

# ---------------------------------------------------------------- main
def run(R, maps, pid_, L, choice=None):
    months = sorted(R.month.unique()); months = [pd.Timestamp(m) for m in months]
    MT, cell = min_tables(R, months, False); MTm, cellm = min_tables(R, months, True)
    u01 = np.random.default_rng(7).random(len(R))
    n = len(R); D = R.d.values; pid = R.pid.values
    mon_idx = {m: np.where((R.month == m).values)[0] for m in months}
    SPL = ["dev", "val", "2024-25", "2025-26", "2026-27"]
    split = {"dev": ((R.d >= FIRST_TEST) & (R.d <= DEV_END)).values, "val": ((R.d > DEV_END) & (R.d < "2026-08-01")).values,
             "2024-25": ((R.d >= FIRST_TEST) & (R.season == "2024-25")).values, "2025-26": (R.season == "2025-26").values, "2026-27": (R.season == "2026-27").values}
    LP = {}; box = []; params = []; rel = []; VPART = {}; STD = {}; NODE = {}; mismin = []
    # minutes distribution itself: CRPS of the node distribution with and without the strength-gap split
    for name, T, cl in (("mix", MT, cell), ("mix_gap", MTm, cellm)):
        tot = {s: [0., 0] for s in SPL}
        for m in months:
            if m < FIRST_TEST or m not in T: continue
            ix = mon_idx[m]; x = T[m][cl[ix]] * R.exp_min.values[ix, None]; y = R["min"].values[ix]
            crps = (np.abs(x - y[:, None]) * W).sum(1) - .5 * (np.abs(x[:, :, None] - x[:, None, :]) * np.outer(W, W)).sum((1, 2))
            for s in SPL:
                k = split[s][ix]; tot[s][0] += crps[k].sum(); tot[s][1] += k.sum()
        mismin.append(dict(model=name, **{s: round(tot[s][0] / tot[s][1], 4) if tot[s][1] else None for s in SPL}))
    log("minutes CRPS", mismin)

    for prop in PROPS:
        cont = is_cont(prop); parts = parts_of(prop)
        mu = R["m_" + prop].values.astype(float); phib = R["f_" + prop].values.astype(float); y = R["y_" + prop].values.astype(float)
        ok = np.isfinite(y) & np.isfinite(mu); mu = np.maximum(np.nan_to_num(mu, nan=.003), .003)
        K = int(min(140, max(8, np.nanquantile(y[ok], .9995) + 8, np.quantile(mu[ok], .999) * 2.2 + 6))) if ok.any() else 10
        base_fam = ["base_raw", "base"]
        fams = base_fam + ([] if cont else ["poisson", "nb1", "nb2", "zinb"]) + ["nbpow", "nbply", "norm", "snorm", "gamma", "emp", "mix", "mix_gap", "mix_ply", "nbcal", "mixcal", "blend"]
        if parts: fams += ["indep", "corr", "corr_ply", "mix_joint"]
        lm = L.p.values == prop; lidx = np.where(lm)[0]; lri = L.ri.values[lidx]; lline = L.line.values[lidx].astype(float)
        LPp = {f: np.full(len(lidx), np.nan) for f in fams}
        acc = {f: {"crps": np.full(n, np.nan, np.float32), "ll": np.full(n, np.nan, np.float32), "u": np.full(n, np.nan, np.float32), "p": np.full((n, 5), np.nan, np.float32)} for f in fams}
        OUT = np.full((n, 5), np.nan, np.float32)
        ratio_ply = np.full(n, np.nan); V_asof = np.full(n, np.nan); std = np.full(n, np.nan)
        ulo = {f: np.full(n, np.nan) for f in ("nbpow", "mix")}; uhi = {f: np.full(n, np.nan) for f in ("nbpow", "mix")}
        NODEm = np.full((n, NN), np.nan); NODEv = np.full((n, NN), np.nan)
        e2 = (y - mu) ** 2
        for m in months:
            ix = mon_idx[m]; ix = ix[ok[ix]]
            if not len(ix): continue
            tr = ok & (R.month < m).values
            have = tr.sum() >= 1500
            if have:
                ab = powfit(mu[tr], e2[tr]); V_asof[ix] = np.maximum(pv(ab, mu[ix]), 1e-4)
            else: V_asof[ix] = 1.6 * mu[ix]
            ratio_ply[ix] = np.minimum(e2[ix] / V_asof[ix], 10.); std[ix] = (y[ix] - mu[ix]) / np.sqrt(V_asof[ix])
            if not have or m not in MT: continue
            V = V_asof[ix]; M = mu[ix]; Y = y[ix]; nix = len(ix)
            # player multiplier from games before each date
            sel = np.where(ok & (R.d.values <= D[ix].max()))[0]; s_, n_ = day_cum(pid[sel], D[sel], ratio_ply[sel]); pos_ = np.searchsorted(sel, ix)
            rho = (s_[pos_] + KPLY) / (n_[pos_] + KPLY)
            Mt, Yt = mu[tr], y[tr]; Vt = np.maximum(pv(ab, Mt), 1e-4)
            phi1 = max(1.02, e2[tr].sum() / mu[tr].sum()); r2 = max(.3, (Mt ** 2).sum() / max((e2[tr] - Mt).sum(), 1e-6))
            F = {}
            # current
            Fr = gam_cdf(M, np.maximum(phib[ix], .05) * M, K, 0.) if cont else nb_cdf(M, np.maximum(phib[ix], 1.02), K)
            F["base_raw"] = Fr
            key = (m, pid_[prop])
            if key in maps:
                cuts, G = maps[key]; g = G[(M.astype(np.float32).astype(float)[:, None] > cuts[None, :]).sum(1)]
                x = Fr * 50; i = np.minimum(x.astype(int), 49); f = x - i; rr = np.arange(nix)[:, None]; F["base"] = g[rr, i] * (1 - f) + g[rr, i + 1] * f
            else: F["base"] = Fr
            if not cont:
                F["poisson"] = pois_cdf(M, K); F["nb1"] = nb_cdf(M, np.full(nix, phi1), K); F["nb2"] = nb_cdf(M, 1 + M / r2, K)
                # zero inflation by size of projection: observed zeros above what the NB already gives
                edges = np.quantile(Mt, [.2, .4, .6, .8]); bt = np.searchsorted(edges, Mt); p0 = np.exp(-Mt / np.maximum(Vt / Mt - 1, .001) * np.log(np.maximum(Vt / Mt, 1.001)))
                piz = np.array([max(0., ((Yt[bt == j] == 0).mean() - p0[bt == j].mean()) / max(1 - p0[bt == j].mean(), 1e-3)) if (bt == j).any() else 0. for j in range(5)]); piz = np.minimum(piz, .5)
                pz = piz[np.searchsorted(edges, M)]; m1 = M / (1 - pz); v1 = np.maximum((V + M * M) / (1 - pz) - m1 * m1, m1 * 1.001)
                F["zinb"] = pz[:, None] + (1 - pz[:, None]) * nb_cdf(m1, v1 / m1, K)
            def shape_cdf(mm, vv): return gam_cdf(mm, vv, K, .5) if cont else nb_cdf(mm, vv / mm, K)
            if cont:
                F["nbpow"] = gam_cdf(M, V, K, 5.); F["nbply"] = gam_cdf(M, V * rho, K, 5.)
            else:
                F["nbpow"] = shape_cdf(M, V); F["nbply"] = shape_cdf(M, V * rho)
            F["norm"] = norm_cdf(M, V, K); F["gamma"] = gam_cdf(M, V, K, .5)
            # skew normal: shape chosen per third of the projection by discretised likelihood on earlier months
            te3 = np.quantile(Mt, [1 / 3, 2 / 3]); bt = np.searchsorted(te3, Mt); z1 = (Yt + .5 - Mt) / np.sqrt(Vt); z0 = (Yt - .5 - Mt) / np.sqrt(Vt)
            if not cont: z0 = np.where(Yt == 0, -99., z0)
            sh = []
            for j in range(3):
                k_ = bt == j; sh.append(max(SHAPES, key=lambda a: np.log(np.maximum(np.interp(z1[k_], Z, SN[a]) - np.interp(z0[k_], Z, SN[a]), 1e-9)).sum()))
            F["snorm"] = sn_cdf(M, V, np.array(sh)[np.searchsorted(te3, M)], K)
            # empirical standardised residual by archetype (position x size of projection)
            e5 = np.quantile(Mt, [.2, .4, .6, .8]); at = R.pos.values[tr] * 5 + np.searchsorted(e5, Mt); a_ = R.pos.values[ix] * 5 + np.searchsorted(e5, M)
            zt = (Yt + (0 if cont else u01[tr] - .5) - Mt) / np.sqrt(Vt); qs = np.linspace(0, 1, 401); Qp = np.quantile(zt, qs); EQ = {}
            for j in range(15):
                k_ = at == j; EQ[j] = np.quantile(zt[k_], qs) if k_.sum() >= 600 else Qp
            zz = (np.arange(K + 1)[None, :] + .5 - M[:, None]) / np.sqrt(V)[:, None]; Fe = np.empty_like(zz)
            for j in np.unique(a_):
                k_ = a_ == j; Fe[k_] = np.interp(zz[k_], EQ[j], qs, left=0., right=1.)
            F["emp"] = Fe
            # minutes mixtures
            def mixture(T, cl):
                gt = T[m][cl[tr]]; rt = R.ratio.values[tr]; lr = np.log(rt)
                al = 1.
                for _ in range(12):
                    ex = Mt * rt ** al; c_ = Yt.sum() / ex.sum(); g1 = (Yt * lr).sum() - c_ * (ex * lr).sum(); h1 = c_ * (ex * lr * lr).sum() - (c_ * (ex * lr).sum()) ** 2 / (c_ * ex.sum()); al = float(np.clip(al + g1 / max(h1, 1e-6), 0., 2.))
                if cont: al = 1.
                mcond = Mt * rt ** al / ((W * gt ** al).sum() / len(gt))
                cab = powfit(mcond, (Yt - mcond) ** 2)
                G_ = T[m][cl[ix]] ** al; Mn = M[:, None] * G_ / (G_ * W).sum(1)[:, None]; Vn = pv(cab, Mn)
                return Mn, Vn, al, cab
            def mix_cdf(Mn, Vn):
                out = 0.
                for j in range(NN):
                    if cont: out = out + W[j] * norm_cdf(Mn[:, j], np.maximum(Vn[:, j], 1.), K)
                    else: out = out + W[j] * nb_cdf(Mn[:, j], np.maximum(Vn[:, j] / np.maximum(Mn[:, j], .003), 1.001), K)
                return out
            Mn, Vn, al, cab = mixture(MT, cell); F["mix"] = mix_cdf(Mn, Vn); NODEm[ix] = Mn; NODEv[ix] = Vn
            F["mix_ply"] = mix_cdf(Mn, Vn * rho[:, None])
            Mg, Vg, _, _ = mixture(MTm, cellm); F["mix_gap"] = mix_cdf(Mg, Vg)
            # probability-integral calibration map, fitted on this family's own earlier out-of-fold values
            for fam, src in (("nbcal", "nbpow"), ("mixcal", "mix")):
                past = tr & np.isfinite(uhi[src])
                if past.sum() >= 1500:
                    u = ulo[src][past] + u01[past] * (uhi[src][past] - ulo[src][past]); mp_ = mu[past]; cuts = np.quantile(mp_, [.25, .5, .75, .9]); b = np.searchsorted(cuts, mp_)
                    G = np.zeros((5, 51))
                    for j in range(5):
                        z_ = np.sort(u[b == j]); G[j] = (np.searchsorted(z_, UG, "right") + 150 * UG) / (len(z_) + 150); G[j, 0] = 0; G[j, -1] = 1
                    g = G[np.searchsorted(cuts, M)]; x = np.clip(F[src], 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; rr = np.arange(nix)[:, None]; F[fam] = g[rr, i] * (1 - f) + g[rr, i + 1] * f
                else: F[fam] = F[src]
            F["blend"] = .5 * F["base"] + .5 * F["mixcal"]
            # joint models for combos
            if parts:
                names = list(parts); wv = np.array([parts[a] for a in names], float)
                S = np.column_stack([STD[a] for a in names]); Vp = np.column_stack([VPART[a] for a in names])
                sd = np.sqrt(Vp[ix]) * wv
                F["indep"] = shape_cdf(M, np.maximum((sd ** 2).sum(1), M * (1.001 if not cont else .5)))
                eb = np.searchsorted([18, 28], R.exp_min.values)
                trc = tr & np.isfinite(S).all(1); C = np.zeros((3, len(names), len(names)))
                for j in range(3):
                    z_ = np.clip(S[trc & (eb == j)], -5, 5); C[j] = np.corrcoef(z_.T) if len(z_) > 500 else np.corrcoef(np.clip(S[trc], -5, 5).T)
                Cr = C[eb[ix]]
                Vc = np.einsum("ni,nij,nj->n", sd, Cr, sd); F["corr"] = shape_cdf(M, np.maximum(Vc, M * (1.001 if not cont else .5)))
                Cp = Cr.copy(); hist = np.where((R.d.values <= D[ix].max()) & np.isfinite(S).all(1))[0]; pos_ = np.minimum(np.searchsorted(hist, ix), len(hist) - 1); inh = hist[pos_] == ix
                for a in range(len(names)):
                    for b in range(a + 1, len(names)):
                        pr_ = np.clip(S[hist, a], -5, 5) * np.clip(S[hist, b], -5, 5); s_, n_ = day_cum(pid[hist], D[hist], pr_)
                        v_ = np.where(inh, (s_[pos_] + KRHO * Cr[:, a, b]) / (n_[pos_] + KRHO), Cr[:, a, b]); v_ = np.clip(v_, -.5, .9); Cp[:, a, b] = v_; Cp[:, b, a] = v_
                Vc2 = np.einsum("ni,nij,nj->n", sd, Cp, sd); F["corr_ply"] = shape_cdf(M, np.maximum(Vc2, M * (1.001 if not cont else .5)))
                # shared-minutes joint model: the same minutes node drives every part, residual correlation given minutes
                Pm = np.stack([NODE[a][0][ix] for a in names], 2); Pv = np.stack([NODE[a][1][ix] for a in names], 2)
                allS = np.column_stack([NODE[a][2] for a in names]); trr = tr & np.isfinite(allS).all(1)
                if trr.sum() > 1500:
                    Cc = np.corrcoef(np.clip(allS[trr], -5, 5).T); sdn = np.sqrt(np.maximum(Pv, 1e-6)) * wv
                    Vn_ = np.einsum("nki,ij,nkj->nk", sdn, Cc, sdn); Mn_ = np.maximum((Pm * wv).sum(2), .05)
                    scale = M / np.maximum((Mn_ * W).sum(1), .01); F["mix_joint"] = mix_cdf(Mn_ * scale[:, None], np.maximum(Vn_, Mn_ * (1.001 if not cont else .5)))
                    params.append((str(m.date()), prop, "corr_given_minutes", dict(parts=names, corr=np.round(Cc, 4).tolist())))
                else: F["mix_joint"] = F["mix"]
                params.append((str(m.date()), prop, "corr", dict(parts=names, by_exp_min_cuts=[18, 28], corr=np.round(C, 4).tolist())))
            # ---- score
            sd_ref = np.sqrt(np.maximum(phib[ix], 1.) * M); kl = np.floor(M[:, None] + np.array([-1.2, -.6, 0, .6, 1.2])[None, :] * sd_ref[:, None]); kl = np.maximum(kl, 0)
            out = (Y[:, None] > kl + (.5 if cont else 0)).astype(float); OUT[ix] = out
            obs = (Y[:, None] <= np.arange(K + 1)[None, :] + (.5 if cont else 0))
            li = np.where(np.isin(lri, ix))[0]; rel_i = np.searchsorted(ix, lri[li])
            for f in fams:
                Fm = np.clip(F[f], 0, 1); A = acc[f]
                A["crps"][ix] = ((Fm - obs) ** 2).sum(1)
                p = np.clip(1 - take(Fm, kl), 1e-4, 1 - 1e-4); A["p"][ix] = p
                A["ll"][ix] = -(out * np.log(p) + (1 - out) * np.log(1 - p)).mean(1)
                if cont: hi = lo = take_c(Fm, Y)
                else: hi = take(Fm, Y); lo = take(Fm, Y - 1)
                A["u"][ix] = lo + u01[ix] * (hi - lo)
                if f in ulo: ulo[f][ix] = lo; uhi[f][ix] = hi
                if len(li):
                    Fl = Fm[rel_i]; ln = lline[li]
                    if cont: po = 1 - take_c(Fl, ln); pu = 1 - po
                    else:
                        fl = np.floor(ln + 1e-6); po = 1 - take(Fl, fl); pu = take(Fl, np.where(np.abs(ln - fl) < 1e-6, fl - 1, fl))
                    LPp[f][li] = po / np.maximum(po + pu, 1e-9)
            params.append((str(m.date()), prop, "nbpow", dict(a=ab[0], b=ab[1])))
            params.append((str(m.date()), prop, "nb1", dict(phi=phi1))); params.append((str(m.date()), prop, "nb2", dict(r=r2)))
            if not cont: params.append((str(m.date()), prop, "zinb", dict(mu_edges=edges.tolist(), pi=piz.tolist())))
            params.append((str(m.date()), prop, "snorm", dict(mu_edges=te3.tolist(), shape=sh)))
            params.append((str(m.date()), prop, "mix", dict(alpha=al, cond_var_a=cab[0], cond_var_b=cab[1])))
        VPART[prop] = V_asof; STD[prop] = std
        # residual given the realised minutes (training use only, by later months): std under the mixture's conditional variance
        al_row = np.full(n, np.nan); cav = np.full(n, np.nan); cbv = np.full(n, np.nan)
        for mm, pr_, fam, d_ in params:
            if pr_ == prop and fam == "mix":
                k_ = mon_idx[pd.Timestamp(mm)]; al_row[k_] = d_["alpha"]; cav[k_] = d_["cond_var_a"]; cbv[k_] = d_["cond_var_b"]
        mc = mu * R.ratio.values ** al_row
        NODE[prop] = (NODEm, NODEv, (y - mc) / np.sqrt(np.maximum(cav * np.maximum(mc, .02) ** cbv, 1e-4)))
        LP[prop] = (lidx, LPp)
        # ---- aggregate
        base_c = acc["base"]["crps"].astype(float); base_l = acc["base"]["ll"].astype(float); days = R.d.values
        for s in SPL:
            k = split[s] & np.isfinite(base_c)
            if k.sum() < 300: continue
            o = OUT[k].ravel()
            for f in fams:
                A = acc[f]
                p = np.clip(A["p"][k].ravel().astype(float), 1e-4, 1 - 1e-4); sl, ic = slope(p, o)
                hist = np.histogram(np.clip(A["u"][k], 0, 1), 10, (0, 1))[0] / k.sum()
                dc = A["crps"][k] - base_c[k]; dl = A["ll"][k] - base_l[k]
                box.append(dict(prop=prop, split=s, family=f, n=int(k.sum()), crps=float(A["crps"][k].mean()), ll=float(A["ll"][k].mean()),
                                d_crps=float(dc.mean()), se_crps=cluster_se(dc, days[k]), d_ll=float(dl.mean()), se_ll=cluster_se(dl, days[k]),
                                slope=sl, icpt=ic, pit_dev=float(np.abs(hist - .1).sum()), pit=np.round(hist, 4).tolist()))
                if f in ("base", "mix", "mixcal", "nbpow", "emp", "corr", "blend") and s in ("dev", "val", "2026-27"):
                    b = np.minimum((p * 10).astype(int), 9); c_ = np.bincount(b, minlength=10); ps = np.bincount(b, p, 10); os_ = np.bincount(b, o, 10)
                    rel.append(dict(prop=prop, split=s, family=f, n=c_.tolist(), pred=np.round(ps / np.maximum(c_, 1), 4).tolist(), obs=np.round(os_ / np.maximum(c_, 1), 4).tolist()))
        best = {s: min((b for b in box if b["prop"] == prop and b["split"] == s), key=lambda b: b["crps"], default=None) for s in SPL}
        log(prop, "K", K, " ".join(f"{s}:{b['family']} {100*b['d_crps']/(b['crps']-b['d_crps']):+.2f}%" for s, b in best.items() if b))
    return box, params, rel, LP, mismin

def slope(p, o):
    x = np.log(p / (1 - p)); X = np.column_stack([np.ones_like(x), x]); b = np.array([0., 1.])
    for _ in range(30):
        q_ = 1 / (1 + np.exp(-np.clip(X @ b, -30, 30))); H = (X * np.maximum(q_ * (1 - q_), 1e-9)[:, None]).T @ X + 1e-6 * np.eye(2); s = np.linalg.solve(H, X.T @ (o - q_)); b = b + s
        if np.abs(s).max() < 1e-8: break
    return round(float(b[1]), 4), round(float(b[0]), 4)
def cluster_se(d, days):
    u, inv = np.unique(days, return_inverse=True); s = np.bincount(inv, d - d.mean()); return float(np.sqrt((s ** 2).sum()) / len(d))
def auc(p, o):
    r = st.rankdata(p); n1 = o.sum(); n0 = len(o) - n1
    return float((r[o == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)) if n1 and n0 else None

# ---------------------------------------------------------------- second read-out: real lines
def lines_report(L, LP, choice):
    fams = sorted({f for _, d in LP.values() for f in d})
    P = {f: np.full(len(L), np.nan) for f in fams + ["chosen"]}
    for prop, (lidx, d) in LP.items():
        for f, v in d.items(): P[f][lidx] = v
        cf = choice.get(prop, "base")
        P["chosen"][lidx] = d.get(cf, d["base"])
    # a family that does not exist for a prop falls back to the current one so that every list uses the same legs
    for f in fams:
        m = ~np.isfinite(P[f]); P[f][m] = P["base"][m]
    L = L.copy()
    L["split"] = np.where(L.d <= DEV_END, "dev", np.where(L.d < "2026-08-01", "val", "2026-27")); L["season2"] = L.season
    L = L[(L.d >= FIRST_TEST) & np.isfinite(P["base"][L.index])]
    P = {f: v[L.index.values] for f, v in P.items()}; L = L.reset_index(drop=True)
    L["group"] = L.p.map(GROUP)
    U = L.drop_duplicates(["d", "app", "pid", "p", "line"])
    use = ((U.stat_actual != U.line) & (U.void == 0) & U.stat_actual.notna()).values
    res = []; fam_list = [f for f in ["base_raw", "base", "nbpow", "nbply", "nbcal", "emp", "mix", "mixcal", "mix_joint", "corr", "blend", "chosen"] if f in P]
    rng = np.random.default_rng(3)
    for by in (["app", "split"], ["group", "split"], ["app", "season2"]):
        for key, g in U[use].groupby(by):
            ix = g.index.values
            if len(ix) < 300: continue
            o = (g.stat_actual > g.line).astype(float).values
            pb = np.clip(P["base"][ix], 1e-4, 1 - 1e-4); lb = -(o * np.log(pb) + (1 - o) * np.log(1 - pb))
            for f in fam_list:
                p = np.clip(P[f][ix], 1e-4, 1 - 1e-4); l = -(o * np.log(p) + (1 - o) * np.log(1 - p)); sl, ic = slope(p, o)
                res.append(dict(by="+".join(by), key="|".join(map(str, key)), family=f, n=len(ix), ll=round(float(l.mean()), 5), d_ll=round(float((l - lb).mean()), 5), se=round(cluster_se(l - lb, g.d.values), 5),
                                auc=round(auc(p, o), 4), slope=sl, icpt=ic))
    # ranking of Under legs: top N per app-day, one leg per player
    UN = L[L.side == "U"]; rank = []
    for app, ga in UN.groupby("app"):
        for sp, g in [(k, v) for k, v in ga.groupby("season2")] + [(k, v) for k, v in ga.groupby("split") if k in ("dev", "val")]:
            days = g.d.unique()
            if len(days) < 10: continue
            picks = {}
            fl = ["base", "mix", "mixcal", "nbpow", "nbcal", "emp", "blend", "chosen"]
            for f in fl:
                pu = 1 - P[f][g.index.values]; z = g.assign(pu=pu, tb=g.pid % 997).sort_values(["d", "pu", "tb"], ascending=[True, False, True]).drop_duplicates(["d", "pid"])
                for N in (10, 20):
                    picks[(f, N)] = z.groupby("d").head(N)
            for N in (10, 20):
                def daily(t):
                    v = t[(t.void == 0) & t.won.notna() & (t.stat_actual != t.line)]; a = v.groupby("d").won.agg(["sum", "count"]).reindex(days, fill_value=0); return a["sum"].values.astype(float), a["count"].values.astype(float)
                bw, bn = daily(picks[("base", N)]); boot = rng.integers(0, len(days), (2000, len(days)))
                bkeys = set(zip(picks[("base", N)].d, picks[("base", N)].pid, picks[("base", N)].p))
                for f in fl:
                    w, c = daily(picks[(f, N)]); hr = w.sum() / c.sum()
                    bs = w[boot].sum(1) / c[boot].sum(1); db = bs - bw[boot].sum(1) / bn[boot].sum(1)
                    ov = len(set(zip(picks[(f, N)].d, picks[(f, N)].pid, picks[(f, N)].p)) & bkeys) / len(picks[("base", N)])
                    rank.append(dict(app=app, period=str(sp), top=N, family=f, days=len(days), legs=int(c.sum()), hit=round(float(100 * hr), 2), lo=round(float(100 * np.quantile(bs, .025)), 2), hi=round(float(100 * np.quantile(bs, .975)), 2),
                                     diff=round(float(100 * (hr - bw.sum() / bn.sum())), 2), dlo=round(float(100 * np.quantile(db, .025)), 2), dhi=round(float(100 * np.quantile(db, .975)), 2), same_legs=round(float(ov), 3)))
    return res, rank

# ---------------------------------------------------------------- storage
def store(c, runname, sections, params):
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_dist_eval (run text, section text, row_no int, data jsonb)")
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_dist_params (run text, month date, prop text, family text, params jsonb)")
    c.execute("DELETE FROM nba_research.x2_dist_eval WHERE run=%s", (runname,)); c.execute("DELETE FROM nba_research.x2_dist_params WHERE run=%s", (runname,))
    with c.cursor() as cur:
        with cur.copy("COPY nba_research.x2_dist_eval (run,section,row_no,data) FROM STDIN") as cp:
            for sec, rows in sections.items():
                for i, r in enumerate(rows): cp.write_row((runname, sec, i, json.dumps(r, allow_nan=False, default=float)))
        with cur.copy("COPY nba_research.x2_dist_params (run,month,prop,family,params) FROM STDIN") as cp:
            for m, p, f, d in params: cp.write_row((runname, m, p, f, json.dumps(d, default=float)))

def clean(o):
    if isinstance(o, dict): return {k: clean(v) for k, v in o.items()}
    if isinstance(o, list): return [clean(v) for v in o]
    if isinstance(o, (float, np.floating)): return float(o) if np.isfinite(o) else None
    return o

def main():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='900s'")
    R, maps, pid_, h, p, pos, t, alias, L = load(c)
    R, L = build(R, h, p, pos, t, alias, L); log("played rows", len(R), R.season.value_counts().to_dict())
    choice = None
    if STAGE == "final":
        choice = dict(c.execute("SELECT prop, family FROM nba_research.x2_dist_choice").fetchall()); assert choice, "no stored choice"
    box, params, rel, LP, mismin = run(R, maps, pid_, L)
    if STAGE == "dev":
        choice = {pr: min((b for b in box if b["prop"] == pr and b["split"] == "dev"), key=lambda b: b["crps"])["family"] for pr in PROPS if any(b["prop"] == pr and b["split"] == "dev" for b in box)}
        c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_dist_choice (prop text primary key, family text, chosen_at timestamptz default now())")
        c.execute("DELETE FROM nba_research.x2_dist_choice")
        for k, v in choice.items(): c.execute("INSERT INTO nba_research.x2_dist_choice (prop,family) VALUES (%s,%s)", (k, v))
    lines, rank = lines_report(L, LP, choice)
    meta = [dict(stage=STAGE, rows=len(R), legs=len(L), formula_versions=R.fv.value_counts().to_dict(), seconds=time.time() - T0)]
    store(c, STAGE, clean(dict(box=box, reliability=rel, lines=lines, rank=rank, minutes=mismin, choice=[dict(prop=k, family=v) for k, v in choice.items()], meta=meta)), params)
    log("CHOICE", json.dumps(choice)); log("done")

if __name__ == "__main__": main()
