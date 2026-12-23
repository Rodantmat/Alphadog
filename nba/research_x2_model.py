#!/usr/bin/env python3
"""
X2 walk-forward leg probability model (research only). Reads nba_research.x2_legs / x2_signals_*; writes only
nba_research.x2_model_results, x2_model_p and view x2_model_legs. Doc: nba/research/X2_MODEL_R1.md.

env STAGE   real | placebo
    SHUFFLES  "1-4"      placebo shuffle ids for this run (real run is shuffle 0)
    SAMPLE    0          keep 1 of N players (hash of name); >0 never writes x2_model_p
    WRITE     0          1 stores
    MAXMIN    320        placebo: do not start a shuffle that would end after this many minutes
    ROUNDS    220        boosting rounds
"""
import io
import json
import os
import subprocess
import sys
import time
import warnings

import numpy as np
import pandas as pd
from scipy import stats

try:
    import lightgbm as lgb
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm"])
    import lightgbm as lgb

import research_x2_engine as E
import research_x2_pricing as P

T0 = time.time()
ENV = os.environ
APPS = ["prizepicks", "underdog", "sleeper", "fliff", "betr"]
BOOKS = ["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]
OPEN = {"2024-25": "2024-10-22", "2025-26": "2025-10-21", "2026-27": "2026-10-20"}
A_END = "2026-11-08"
FAMILY = {"points": 0, "pra": 0, "pts_reb": 0, "pts_ast": 0, "fantasy": 0, "rebounds": 1, "assists": 1, "reb_ast": 1,
          "threes_made": 2, "steals": 3, "blocks": 3, "stocks": 3, "turnovers": 3}
NFAM = 4
HL_LR = [90.0, 365.0, 1e9]
HL_GBM = [180.0, 1e9]
MODELS = ["mkt_raw", "mkt_cal", "books", "proj", "lr", "gbm", "blend", "app"]
TOPS = [5, 10, 20, 50]
THRS = [0.0, 0.02, 0.05, 0.10]
SIG_PLAYER = ["min_l3", "min_trend", "role_jump_min", "starter_share_l10", "usg_l5", "usg_trend", "fga_l10", "foul_trouble_rate_l20",
              "days_rest", "games_since_return", "g_last7", "travel_km", "tz_change", "high_alt_venue", "opp_def_rtg_l10", "opp_pace_l10",
              "team_pace_l10", "tm_vac_min_w", "tm_vac_pts_w", "tm_vac_reb_w", "tm_vac_ast_w", "tm_vac_usg_w", "tm_out_n_w", "tm_q_n_w",
              "opp_vac_min_w", "opp_out_def_quality_w", "n_prior_games", "age"]
SIG_PROP = {"sg_med": "{p}_l10_med", "sg_min": "{p}_l10_min", "sg_max": "{p}_l10_max", "sg_venue": "{p}_venue_mean",
            "sg_vsopp": "{p}_vsopp_mean", "sg_dvp": "dvp_{p}"}
SIG_GAME = ["crew_pf_vs_lg", "crew_fta_vs_lg", "crew_pts_vs_lg", "crew_pace_vs_lg", "blowout_p15", "env_pts_ratio", "env_pace_ratio",
            "env_fta_ratio", "env_fg3a_ratio"]


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


# ------------------------------------------------------------------ loading
def read_sql(conn, sql, **kw):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
        for chunk in cp:
            buf.write(chunk)
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False, **kw)


def load(conn, sample):
    cols = ("game_date,season,app,player_id,name_key,prop,line,side,line_type,is_alt,mult,mult_src,mult_model,team,is_home,game_id,"
            "mins_to_tip,won,void,p_mkt,n_books," + ",".join(BOOKS) + ",hr5,hr10,hr20,hr_season,mean10,sd10,mean20,sd20,min5,min10,"
            "rest_days,gp,spread,total,b2b,opp_b2b").split(",")
    q = ("SELECT " + ",".join(cols) + " FROM nba_research.x2_legs WHERE app IN ('" + "','".join(APPS) + "') AND coalesce(playable,true) "
         "AND line_type <> 'promo' AND (won IS NOT NULL OR void) AND game_date >= CASE season "
         + " ".join(f"WHEN '{s}' THEN date '{d}'" for s, d in OPEN.items()) + " ELSE date '2099-01-01' END")
    if sample:
        q += f" AND abs(hashtext(name_key)) % {int(sample)} = 0"
    f32 = {c: "float32" for c in ["line", "mult", "mult_model", "mins_to_tip", "won", "p_mkt", "n_books", "hr5", "hr10", "hr20", "hr_season",
                                  "mean10", "sd10", "mean20", "sd20", "min5", "min10", "rest_days", "gp", "spread", "total",
                                  "player_id"] + BOOKS}
    cat = {c: "category" for c in ["season", "app", "name_key", "prop", "side", "line_type", "mult_src", "team"]}
    df = read_sql(conn, q, dtype={**f32, **cat, "game_date": "category", "game_id": str,
                                  "is_alt": str, "is_home": str, "void": str, "b2b": str, "opp_b2b": str})
    for c in ["is_alt", "is_home", "void", "b2b", "opp_b2b"]:
        df[c] = df[c].map({"t": 1.0, "f": 0.0}).astype("float32")
    log(f"legs {len(df):,}")
    sp_have = [r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND "
                                          "table_name='x2_signals_player'").fetchall()]
    props = sorted(df["prop"].astype(str).unique())
    want = [c for c in SIG_PLAYER if c in sp_have] + [t.format(p=p) for t in SIG_PROP.values() for p in props if t.format(p=p) in sp_have]
    sel = []
    for c in want:
        sel.append(f"{c}::int AS {c}" if c == "high_alt_venue" else c)
    sp = read_sql(conn, "SELECT game_date, player_id, inj_status_w, " + ",".join(sel) + " FROM nba_research.x2_signals_player")
    sg_have = [r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' AND "
                                          "table_name='x2_signals_game'").fetchall()]
    sg = read_sql(conn, "SELECT game_date, game_id, " + ",".join(c for c in SIG_GAME if c in sg_have) +
                  " FROM nba_research.x2_signals_game", dtype={"game_id": str})
    log(f"signals player {sp.shape} game {sg.shape}")
    return df, sp, sg


# ------------------------------------------------------------------ unique legs (over orientation)
def build_keys(df):
    """one row per (date, player, prop, line), oriented to the OVER side. adds df['k'] (key index)."""
    df.reset_index(drop=True, inplace=True)
    df["ds"] = df.game_date.astype(str).astype(object).values
    g = df.groupby(["ds", "name_key", "prop", "line"], observed=True, sort=True)
    df["k"] = g.ngroup().values.astype(np.int64)
    n = int(df.k.max()) + 1
    k = df.k.values
    over = (df.side.astype(str).values == "O")
    app_rank = df.app.astype(str).map({a: i for i, a in enumerate(APPS)}).values
    order = np.lexsort((app_rank, ~over, df.p_mkt.isna().values, k))
    first = order[np.r_[True, k[order][1:] != k[order][:-1]]]
    K = df.iloc[first].copy().reset_index(drop=True)
    assert len(K) == n and (K.k.values == np.arange(n)).all()
    flip = K.side.astype(str).values == "U"
    for c in ["p_mkt", "hr5", "hr10", "hr20", "hr_season"] + BOOKS:
        v = K[c].values.astype(np.float32).copy()
        v[flip] = 1 - v[flip]
        K[c] = v
    # over outcome: first graded row of the key
    y = np.where(df.won.notna().values & (df["void"].values != 1), np.where(over, df.won.values, 1 - df.won.values), np.nan)
    ys = pd.Series(y).groupby(k).first()
    K["y"] = ys.reindex(np.arange(n)).values.astype(np.float32)
    pid = pd.Series(df.player_id.values).groupby(k).first()
    K["player_id"] = pid.reindex(np.arange(n)).values
    K.drop(columns=["won", "void", "side", "app", "k"], inplace=True)
    K["d"] = (pd.to_datetime(K.ds) - pd.Timestamp("2024-10-01")).dt.days.values.astype(np.int32)
    K["ym"] = K.ds.str[:4].astype(int).values * 12 + K.ds.str[5:7].astype(int).values - 1
    return K


def logit(p):
    p = np.clip(p, 0.004, 0.996)
    return np.log(p / (1 - p))


def sigm(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


# ------------------------------------------------------------------ count distributions
def p_over(line, mu, phi, isf):
    """P(stat > line | no push). negative binomial (var = phi*mu); normal for fantasy (isf)."""
    out = np.full(len(line), np.nan)
    ok = np.isfinite(mu) & np.isfinite(phi) & (mu > 0)
    nb = ok & ~isf
    if nb.any():
        L, m, f = line[nb].astype(float), mu[nb].astype(float), np.maximum(phi[nb].astype(float), 1.02)
        r, q = m / (f - 1), 1 / f
        fl = np.floor(L)
        up = stats.nbinom.sf(fl, r, q)
        whole = np.abs(L - np.round(L)) < 1e-6
        if whole.any():
            lo = stats.nbinom.cdf(L[whole] - 1, r[whole], q[whole])
            up[whole] = up[whole] / np.maximum(up[whole] + lo, 1e-9)
        out[nb] = up
    fz = ok & isf
    if fz.any():
        out[fz] = stats.norm.sf(line[fz], mu[fz], np.sqrt(phi[fz] * mu[fz]))
    return out


def invert_mu(line, p, phi, isf):
    lo, hi = np.full(len(line), 0.01), np.full(len(line), 150.0)
    hi = np.maximum(hi, line * 3 + 10)
    for _ in range(28):
        mid = (lo + hi) / 2
        up = p_over(line, mid, phi, isf) < p
        lo = np.where(up, mid, lo)
        hi = np.where(up, hi, mid)
    return (lo + hi) / 2


def monthly_phi(K):
    """dispersion var/mean per prop for each month, from player-days strictly before that month."""
    u = K[["ds", "name_key", "prop", "ym", "mean20", "sd20"]].drop_duplicates(["ds", "name_key", "prop"])
    u = u[(u.mean20 > 0.2) & (u.sd20 > 0)]
    ratio = (u.sd20.astype(float) ** 2 / u.mean20.astype(float)).values
    props = u["prop"].astype(str).values
    ym = u.ym.values
    out = np.full(len(K), np.nan, dtype=np.float64)
    kp, kym = K["prop"].astype(str).values, K.ym.values
    prior = {"points": 3.3, "pra": 3.0, "pts_reb": 3.1, "pts_ast": 3.1, "fantasy": 3.0}
    for p in np.unique(kp):
        a = props == p
        ap = kp == p
        for m in np.unique(kym):
            tr = ratio[a & (ym < m)]
            v = np.median(tr) if len(tr) >= 200 else prior.get(p, 1.6)
            out[ap & (kym == m)] = min(max(v, 1.02), 8.0)
    return out


def features(K, sp, sg):
    """feature frame over unique legs. every input is as of the window snapshot; fitted pieces use earlier months only."""
    n = len(K)
    prop = K["prop"].astype(str).values
    line = K.line.values.astype(float)
    isf = prop == "fantasy"
    # signals join
    sp = sp.drop_duplicates(["game_date", "player_id"]).rename(columns={"game_date": "ds"})
    sp["player_id"] = pd.to_numeric(sp.player_id, errors="coerce").astype("float64")
    base = pd.DataFrame({"ds": K.ds.values, "player_id": pd.to_numeric(K.player_id, errors="coerce").values.astype("float64")})
    j = base.merge(sp, on=["ds", "player_id"], how="left")
    assert len(j) == n
    sg = sg.rename(columns={"game_date": "ds"})
    sg["g"] = sg.game_id.astype(str).str.lstrip("0")
    gj = pd.DataFrame({"ds": K.ds.values, "g": K.game_id.astype(str).str.replace(r"\.0$", "", regex=True).str.lstrip("0").values}
                      ).merge(sg.drop(columns="game_id").drop_duplicates(["ds", "g"]), on=["ds", "g"], how="left")
    assert len(gj) == n
    F = {}
    for c in SIG_PLAYER:
        F[c] = pd.to_numeric(j[c], errors="coerce").values if c in j else np.full(n, np.nan)
    for c in SIG_GAME:
        F[c] = pd.to_numeric(gj[c], errors="coerce").values if c in gj else np.full(n, np.nan)
    log(f"signal match: player {np.isfinite(np.asarray(F['min_l3'], float)).mean():.2f}, game "
        f"{np.isfinite(np.asarray(F['env_pts_ratio'], float)).mean():.2f}")
    st = j.inj_status_w.astype(str).values
    F["inj_q"], F["inj_prob"] = (st == "Questionable").astype(float), (st == "Probable").astype(float)
    spv = {}
    for name, tmpl in SIG_PROP.items():
        v = np.full(n, np.nan)
        for p in np.unique(prop):
            c = tmpl.format(p=p)
            if c in j:
                m = prop == p
                v[m] = pd.to_numeric(j.loc[m, c], errors="coerce").values
        spv[name] = v
    del j, gj
    phi = monthly_phi(K)
    m10, m20 = K.mean10.values.astype(float), K.mean20.values.astype(float)
    s10, s20 = K.sd10.values.astype(float), K.sd20.values.astype(float)
    mu = np.where(np.isfinite(m20) & np.isfinite(m10), 0.6 * m20 + 0.4 * m10, np.where(np.isfinite(m10), m10, m20))
    mu = np.maximum(mu, 0.05)
    mrat = K.min5.values.astype(float) / np.maximum(K.min10.values.astype(float), 1)
    adj = np.sqrt(np.clip(np.nan_to_num(mrat, nan=1.0), 0.7, 1.3)) * np.sqrt(np.clip(np.nan_to_num(spv["sg_dvp"], nan=1.0), 0.85, 1.15))
    p_nb = p_over(line, mu, phi, isf)
    p_adj = p_over(line, mu * adj, phi, isf)
    log("projection probabilities done")
    # market conversion from the player's main priced line of the day
    pm = K.p_mkt.values.astype(float)
    pr = pd.DataFrame({"ds": K.ds.values, "nm": K.name_key.astype(str).values, "prop": prop, "i": np.arange(n),
                       "dist": np.abs(pm - 0.5), "nb": -np.nan_to_num(K.n_books.values.astype(float))})
    grp = pr.groupby(["ds", "nm", "prop"], sort=False).ngroup().values
    priced = pr[np.isfinite(pm)].assign(grp=grp[np.isfinite(pm)]).sort_values(["grp", "dist", "nb"], kind="stable").drop_duplicates("grp")
    mi = priced.i.values
    mmu = invert_mu(line[mi], np.clip(pm[mi], 0.02, 0.98), phi[mi], isf[mi])
    gmu = np.full(grp.max() + 1, np.nan)
    gl = np.full(grp.max() + 1, np.nan)
    gmu[priced.grp.values], gl[priced.grp.values] = mmu, line[mi]
    p_conv = p_over(line, gmu[grp], phi, isf)
    log(f"market conversion done: priced {np.isfinite(pm).mean():.2f}, priced or converted {np.isfinite(p_conv).mean():.2f}")
    sd = np.where(s20 > 0, s20, np.where(s10 > 0, s10, np.nan))
    sd = np.maximum(sd, 0.5)
    F.update({
        "l_mkt": logit(pm), "l_conv": logit(p_conv), "l_nb": logit(p_nb), "l_nbadj": logit(p_adj),
        "n_books": K.n_books.values.astype(float), "gap_main": (gl[grp] - line) / sd, "z_mkt": (gmu[grp] - line) / sd,
        "z10": (m10 - line) / np.maximum(np.where(s10 > 0, s10, sd), 0.5), "z20": (m20 - line) / sd,
        "zmed": (spv["sg_med"] - line) / sd, "zmin": (spv["sg_min"] - line) / sd, "zmax": (spv["sg_max"] - line) / sd,
        "zven": (spv["sg_venue"] - line) / sd, "zvs": (spv["sg_vsopp"] - line) / sd, "dvp": spv["sg_dvp"],
        "cv": sd / np.maximum(mu, 0.5), "mu": mu, "line": line})
    books = np.vstack([K[b].values.astype(float) for b in BOOKS])
    have = np.isfinite(books)
    with np.errstate(invalid="ignore"):
        mx = np.where(have.any(0), np.where(have, books, -1).max(0), np.nan)
        mn = np.where(have.any(0), np.where(have, books, 2).min(0), np.nan)
    F["disagree"] = mx - mn
    F["sharp_gap"] = np.where(have[0], books[0], np.where(have[5], books[5], books[6])) - pm
    for i, b in enumerate(BOOKS):
        F["l_" + b] = logit(books[i])
    for c in ["hr5", "hr10", "hr20", "hr_season", "min5", "min10", "spread", "total", "b2b", "opp_b2b", "rest_days", "gp", "is_home",
              "mins_to_tip"]:
        F[c] = K[c].values.astype(float)
    F["min_tr"] = F["min5"] - F["min10"]
    F["abs_spread"] = np.abs(F["spread"])
    season = K.season.astype(str).values
    op = np.array([np.datetime64(OPEN[s]) for s in season])
    F["day_in_season"] = (np.asarray(K.ds, dtype=str).astype("datetime64[D]") - op).astype(float)
    F["cur_season"] = (season == "2026-27").astype(float)
    F["prop_code"] = pd.Categorical(prop, categories=sorted(FAMILY)).codes.astype(float)
    F["family"] = np.array([FAMILY.get(p, 3) for p in prop], float)
    F = pd.DataFrame({k: np.asarray(v, dtype=np.float32) for k, v in F.items()})
    return F


MKT_F = ["l_mkt", "l_conv", "n_books", "disagree", "sharp_gap", "gap_main", "z_mkt"] + ["l_" + b for b in BOOKS]


def proj_names(F):
    return [c for c in F.columns if c not in MKT_F]


# ------------------------------------------------------------------ logistic regression with offset
def fit_logit(X, y, off, w, lam=10.0, beta=None, iters=12):
    p = X.shape[1]
    b = np.zeros(p) if beta is None else beta.copy()
    pen = np.full(p, lam)
    pen[0] = 1e-6
    wsum = w.sum()
    w = w * (len(w) / wsum)
    for it in range(iters):
        g = -pen * b
        H = np.diag(pen)
        for s in range(0, len(y), 100000):
            x = X[s:s + 100000].astype(np.float64)
            pr = sigm(x @ b + off[s:s + 100000])
            ww = w[s:s + 100000]
            g += x.T @ (ww * (y[s:s + 100000] - pr))
            H += (x * (ww * pr * (1 - pr))[:, None]).T @ x
        step = np.linalg.solve(H, g)
        mx = np.abs(step).max()
        if mx > 2:
            step *= 2 / mx
        b += step
        if np.abs(step).max() < 2e-3:
            break
    return b


def pred_logit(X, b, off):
    out = np.empty(len(off), dtype=np.float32)
    for s in range(0, len(off), 200000):
        out[s:s + 200000] = sigm(X[s:s + 200000].astype(np.float64) @ b + off[s:s + 200000])
    return out


def standardise(M, tr):
    """z-score on training rows only; NaN -> 0."""
    mean = np.zeros(M.shape[1])
    std = np.ones(M.shape[1])
    for i in range(M.shape[1]):
        v = M[tr, i]
        v = v[np.isfinite(v)]
        if len(v) > 100:
            mean[i] = v.mean()
            std[i] = v.std() or 1.0
    return mean.astype(np.float32), std.astype(np.float32)


class Designs:
    """design matrices that do not depend on the training fold are built once; scaling is applied per fold."""

    def __init__(self, F):
        n = len(F)
        lm, lc, nba, nb = (F[c].values for c in ("l_mkt", "l_conv", "l_nbadj", "l_nb"))
        self.off_mkt = np.where(np.isfinite(lm), lm, lc).astype(np.float32)          # NaN = no market
        off_pr = np.where(np.isfinite(nba), nba, nb)
        self.off_proj = np.nan_to_num(off_pr).astype(np.float32)
        self.off_all = np.where(np.isfinite(self.off_mkt), self.off_mkt, self.off_proj).astype(np.float32)
        fam = np.eye(NFAM, dtype=np.float32)[F.family.values.astype(int)]
        props = np.eye(len(FAMILY), dtype=np.float32)[F.prop_code.values.astype(int)]
        # (a) market recalibration
        om = np.nan_to_num(self.off_mkt)
        conv = (~np.isfinite(lm)).astype(np.float32)
        self.A = np.column_stack([np.ones(n, np.float32), fam, fam * om[:, None], conv, conv * om]).astype(np.float32)
        # (b) book weights by family
        cols = [np.ones(n, np.float32)] + [fam[:, f] for f in range(NFAM)] + [fam[:, f] * om for f in range(NFAM)]
        for bk in BOOKS:
            v = F["l_" + bk].values
            d = np.where(np.isfinite(v) & np.isfinite(lm), v - np.nan_to_num(lm), 0).astype(np.float32)
            cols += [d * fam[:, f] for f in range(NFAM)] + [np.isfinite(v).astype(np.float32)]
        self.B = np.column_stack(cols).astype(np.float32)
        del cols
        # (c) projection, (d) everything
        skip = {"prop_code", "family"}

        def block(names, off):
            out = []
            for c in names:
                v = F[c].values
                if c.startswith("l_"):
                    v = v - off
                out.append(v.astype(np.float32))
            return np.column_stack(out)
        pn = [c for c in proj_names(F) if c not in skip]
        an = [c for c in F.columns if c not in skip | {"day_in_season", "gp", "n_prior_games"}]   # no linear calendar drift
        miss = [np.isfinite(F[c].values).astype(np.float32) for c in ("games_since_return", "zvs", "tm_vac_min_w")]
        self.C = np.column_stack([np.ones(n, np.float32), props, props * self.off_proj[:, None], block(pn, self.off_proj)] + miss
                                 ).astype(np.float32)
        self.Cn = 1 + 2 * props.shape[1]
        ind = [np.isfinite(lm), np.isfinite(lc)] + [np.isfinite(F["l_" + b].values) for b in BOOKS]
        self.D = np.column_stack([np.ones(n, np.float32), props, props * self.off_all[:, None], block(an, self.off_all)] + miss +
                                 [i.astype(np.float32) for i in ind]).astype(np.float32)
        self.Dn = 1 + 2 * props.shape[1]


GBM_DROP = {"family"}
MONO = {"l_mkt": 1, "l_conv": 1, "l_nb": 1, "l_nbadj": 1, "z10": 1, "z20": 1, "zmed": 1, "z_mkt": 1}


class Folds:
    def __init__(self, K):
        self.months = np.unique(K.ym.values)
        d0 = K.groupby("ym").d.min()
        self.start = {m: int(d0.loc[m]) for m in self.months}
        first_ds = K.ds.min()
        self.first_pred = int(first_ds[:4]) * 12 + int(first_ds[5:7]) - 1 + 2       # two months of history first
        self.pred = [m for m in self.months if m >= self.first_pred]


def ll_vec(p, y):
    p = np.clip(p, 1e-6, 1 - 1e-6)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


def choose_hl(preds, K, y, folds, pieces):
    """preds: list per half-life; for month m take the half-life with the lowest log loss on earlier months' predictions."""
    out = np.full(len(y), np.nan, dtype=np.float32)
    tot = np.zeros(len(preds))
    chosen = []
    for m in folds.pred:
        te = K.ym.values == m
        h = int(np.argmin(tot)) if tot.any() else len(preds) - 1
        chosen.append(h)
        out[te] = preds[h][te]
        g = te & np.isfinite(y)
        for i, pr in enumerate(preds):
            v = ll_vec(pr[g], y[g])
            tot[i] += np.nansum(v)
    pieces.append(chosen)
    return out


def fit_models(K, F, D, y, folds, rounds, info):
    """walk-forward predictions of P(over) per unique leg for every model. y = over outcome (NaN = not gradable)."""
    n = len(K)
    ym, d = K.ym.values, K.d.values.astype(float)
    rung = K.groupby(["ds", "name_key", "prop"], observed=True, sort=False).line.transform("size").values
    wr = (1 / np.sqrt(rung)).astype(float)
    graded = np.isfinite(y)
    has_m = np.isfinite(D.off_mkt)
    priced = np.isfinite(F.l_mkt.values)
    gbm_cols = [c for c in F.columns if c not in GBM_DROP]
    X = F[gbm_cols].values.astype(np.float32)
    mono = [MONO.get(c, 0) for c in gbm_cols]
    cat = [gbm_cols.index("prop_code")]
    nan = lambda: np.full(n, np.nan, dtype=np.float32)
    raw = {"mkt_cal": [nan() for _ in HL_LR], "books": [nan() for _ in HL_LR], "proj": [nan() for _ in HL_LR],
           "lr": [nan() for _ in HL_LR], "gbm": [nan() for _ in HL_GBM]}
    warm = {}
    imp = np.zeros(len(gbm_cols))
    off0 = np.nan_to_num(D.off_mkt)
    for m in folds.pred:
        tr = (ym < m) & graded
        te = ym == m
        start = folds.start[m]

        def scaled(M, nfix, sc, rows):
            Z = M[rows]
            Z[:, nfix:] = np.nan_to_num((Z[:, nfix:] - sc[0]) / sc[1], nan=0.0, posinf=0.0, neginf=0.0)
            np.clip(Z[:, nfix:], -8, 8, out=Z[:, nfix:])
            return Z
        # the logistic on everything is fitted separately on priced and unpriced legs
        specs = [("mkt_cal", None, D.A, has_m, off0, 5.0), ("books", None, D.B, priced, off0, 50.0),
                 ("proj", D.Cn, D.C, np.ones(n, bool), D.off_proj, 100.0),
                 ("lr", D.Dn, D.D, priced, D.off_all, 100.0), ("lr", D.Dn, D.D, ~priced, D.off_all, 100.0)]
        for si, (name, nfix, M, rows, off, lam) in enumerate(specs):
            a, b = tr & rows, te & rows
            if a.sum() < 1000 or not b.any():
                continue
            sc = standardise(M[:, nfix:], a) if nfix else None
            Xa = scaled(M, nfix, sc, a) if nfix else M[a]
            Xb = scaled(M, nfix, sc, b) if nfix else M[b]
            ya, oa = y[a].astype(float), off[a].astype(float)
            for h, hl in enumerate(HL_LR):
                w = wr[a] * 0.5 ** ((start - d[a]) / hl)
                key = (si, h)
                beta = fit_logit(Xa, ya, oa, w, lam, warm.get(key), iters=4 if key in warm else 12)
                warm[key] = beta
                raw[name][h][b] = pred_logit(Xb, beta, off[b].astype(float))
            del Xa, Xb
        Xtr = X[tr]
        for h, hl in enumerate(HL_GBM):
            w = wr[tr] * 0.5 ** ((start - d[tr]) / hl)
            w = w / w.mean()
            ds = lgb.Dataset(Xtr, label=y[tr], weight=w, init_score=D.off_all[tr].astype(float), feature_name=gbm_cols,
                             categorical_feature=cat, free_raw_data=True, params={"max_bin": 127, "verbose": -1})
            par = dict(objective="binary", learning_rate=0.025, num_leaves=31, min_data_in_leaf=int(max(300, min(3000, tr.sum() / 300))),
                       feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=20.0, monotone_constraints=mono,
                       monotone_constraints_method="basic", verbose=-1, seed=7, deterministic=True, force_row_wise=True,
                       num_threads=os.cpu_count(), max_bin=127)
            bst = lgb.train(par, ds, num_boost_round=rounds)
            raw["gbm"][h][te] = sigm(D.off_all[te] + bst.predict(X[te], raw_score=True))
            if h == len(HL_GBM) - 1:
                imp += bst.feature_importance("gain")
        log(f"  fold {m // 12}-{m % 12 + 1:02d}: train {tr.sum():,} test {te.sum():,}")
    out, ch = {}, {}
    for name, preds in raw.items():
        pc = []
        out[name] = choose_hl(preds, K, y, folds, pc)
        ch[name] = pc[0]
    pm = F.l_mkt.values
    out["mkt_raw"] = np.where(np.isfinite(pm), sigm(pm), np.nan).astype(np.float32)
    # blend: logistic on earlier out-of-sample predictions
    Z = np.column_stack([logit(out["mkt_cal"]), logit(out["proj"]), logit(out["lr"]), logit(out["gbm"])])
    nom = ~np.isfinite(Z[:, 0])
    Z[nom, 0] = Z[nom, 1]
    Zm = np.column_stack([np.ones(n), Z, nom.astype(float), nom * np.nan_to_num(Z[:, 1])]).astype(np.float32)
    Zm = np.nan_to_num(Zm)
    out["blend"] = nan()
    weights = []
    for m in folds.pred:
        tr = (ym < m) & graded & (ym >= folds.first_pred)
        te = ym == m
        if tr.sum() < 3000:
            out["blend"][te] = sigm(np.nanmean(Z[te], axis=1))
            continue
        base = np.zeros(int(tr.sum()))
        beta = fit_logit(Zm[tr], y[tr].astype(float), base, wr[tr], 5.0)
        out["blend"][te] = pred_logit(Zm[te], beta, np.zeros(int(te.sum())))
        weights.append([int(m)] + [round(float(v), 3) for v in beta])
    info["hl_choice"] = ch
    info["blend_weights"] = weights
    info["gbm_importance"] = {gbm_cols[i]: round(float(imp[i] / max(imp.sum(), 1)), 4) for i in np.argsort(-imp)[:30]}
    return out


# ------------------------------------------------------------------ app side
def app_frame(df, K, F, app):
    a = df[df.app.astype(str) == app].copy()
    a.sort_values(["ds", "name_key", "prop", "line", "side"], inplace=True, kind="stable")
    a.reset_index(drop=True, inplace=True)
    side = a.side.astype(str).values
    src = a.mult_src.astype(str).values
    lt = a.line_type.astype(str).values
    mult = a["mult"].values.astype(float)
    model = a.mult_model.values.astype(float)
    price = np.full(len(a), np.nan)
    elig = np.zeros(len(a), bool)
    ds = a.ds.values
    if app == "prizepicks":
        ok = np.isin(src, ["captured", "table_constant"]) & np.isfinite(mult)
        price[ok] = mult[ok]
        mod = (src == "modelled") & np.isfinite(model)
        price[mod] = model[mod]
        half = np.abs(a.line.values % 1 - 0.5) < 1e-6
        elig = ok & half
        a["elig_mod"] = (ok | mod) & half
    elif app == "underdog":
        ok = (src == "captured") & np.isfinite(mult)
        price[ok] = mult[ok]
        dflt = (src == "default") & (lt == "regular") & (a.is_alt.values != 1) & (ds >= "2024-07-01") & (ds <= "2026-06-30")
        price[dflt] = 1.0
        price[(src == "price_derived")] = mult[(src == "price_derived")]
        elig = ok | dflt
    elif app in ("sleeper", "fliff"):
        ok = (src == "captured") & (mult > 0)
        price[ok] = mult[ok]
        elig = ok
    else:
        elig = lt == "regular"
        price[elig] = 1.0
    base = E.APP_CFG[app]["base_dec"]
    a["dec"] = price * base
    a["price"] = price
    a["elig"] = elig & np.isfinite(price)
    k = a.k.values
    voided = a["void"].values == 1
    a["y"] = np.where(voided, -1.0, a.won.values)
    a["p_mkt_side"] = a.p_mkt.values.astype(float)
    a["over"] = side == "O"
    per = np.where(a.season.astype(str).values == "2024-25", "2425",
                   np.where(a.season.astype(str).values == "2025-26", "2526", np.where(ds <= A_END, "26A", "26B")))
    a["per"] = per
    a["ym"] = K.ym.values[k]
    gid = a.game_id.astype(str).values
    gid = np.where(gid == "nan", "x" + a.name_key.astype(str).values, gid)
    a["gcode"] = pd.factorize(gid)[0]
    a["pcode"] = pd.factorize(a.name_key.astype(str))[0]
    a["tie"] = pd.util.hash_pandas_object(a[["ds", "name_key", "prop", "line", "side"]].astype(str), index=False).values % (2 ** 31)
    a.drop(columns=["hr5", "hr10", "hr20", "hr_season", "mean10", "sd10", "mean20", "sd20", "min5", "min10", "rest_days", "gp",
                    "spread", "total", "b2b", "opp_b2b"] + BOOKS, inplace=True)
    return a


def side_preds(a, preds):
    k, over = a.k.values, a.over.values
    out = {}
    for m, v in preds.items():
        p = v[k]
        out[m] = np.where(over, p, 1 - p).astype(np.float32)
    # market baseline = this app row's own market probability
    out["mkt_raw"] = a.p_mkt_side.values.astype(np.float32)
    return out


def app_stack(a, p, y, folds):
    """blend + the app's own price, refit monthly on this app's earlier out-of-sample rows."""
    n = len(a)
    lb = logit(p["blend"])
    price = np.where(a.mult_src.astype(str).values == "modelled", np.nan, a.dec.values.astype(float))   # real quotes only
    has = np.isfinite(price)
    imp = np.where(has, logit(np.where(has, 1 / np.where(has, price, 1), 0.5)), 0)
    lt = a.line_type.astype(str).values
    X = np.column_stack([np.ones(n), np.nan_to_num(lb), has, np.where(has, imp - np.nan_to_num(lb), 0), lt == "goblin", lt == "demon",
                         lt == "higher_payout", lt == "lower_payout", lt == "alternate", a.over.values]).astype(np.float32)
    off = np.nan_to_num(lb).astype(float)
    out = p["blend"].copy()
    graded = (y >= 0) & np.isfinite(p["blend"])
    ym = a.ym.values
    for m in folds.pred:
        tr = (ym < m) & graded & (ym >= folds.first_pred)
        te = (ym == m) & np.isfinite(p["blend"])
        if tr.sum() < 3000 or not te.any():
            continue
        beta = fit_logit(X[tr], y[tr].astype(float), off[tr], np.ones(int(tr.sum())), 20.0)
        out[te] = pred_logit(X[te], beta, off[te])
    return out


# ------------------------------------------------------------------ evaluation
def boot(pnl_day, n_day, B=2000, seed=5):
    rng = np.random.default_rng(seed)
    D = len(pnl_day)
    if D < 5:
        return np.nan, np.nan
    idx = rng.integers(0, D, (B, D))
    r = pnl_day[idx].sum(1) / np.maximum(n_day[idx].sum(1), 1)
    return float(np.quantile(r, 0.025)), float(np.quantile(r, 0.975))


def money_rows(app, a, p, y, models, full):
    rows = []
    elig_sets = [(app, a.elig.values)]
    if app == "prizepicks":
        elig_sets.append(("prizepicks_mod", a.elig_mod.values))
    ds = a.ds.values
    day = pd.factorize(ds, sort=True)[0]
    dec = a.dec.values.astype(float)
    pnl = np.where(y == 1, dec - 1, np.where(y == 0, -1.0, 0.0))
    per = a.per.values
    for label, el in elig_sets:
        for m in models:
            edge = p[m] * dec - 1
            idx = np.flatnonzero(el & np.isfinite(edge))
            if not len(idx):
                continue
            order = idx[np.lexsort((a.tie.values[idx], -edge[idx], day[idx]))]
            dd = day[order]
            start = np.flatnonzero(np.r_[True, dd[1:] != dd[:-1]])
            pos = np.arange(len(order)) - np.repeat(start, np.diff(np.r_[start, len(order)]))
            sels = [(f"top{N}", order[pos < N]) for N in TOPS] + [(f"edge>{t:g}", order[edge[order] > t]) for t in THRS]
            for sname, ix in sels:
                for pe in ("2425", "2526", "26A", "26B"):
                    s = ix[per[ix] == pe]
                    if not len(s):
                        continue
                    u, inv = np.unique(day[s], return_inverse=True)
                    pd_ = np.bincount(inv, weights=pnl[s])
                    nd = np.bincount(inv).astype(float)
                    r = dict(section="money", app=label, period=pe, model=m, selector=sname, n=len(s), days=len(u),
                             hit=float((y[s] == 1).sum() / max((y[s] >= 0).sum(), 1)), roi=float(pnl[s].mean()))
                    if full:
                        r["lo"], r["hi"] = boot(pd_, nd)
                        if len(u) > 3:
                            keep = np.argsort(pd_)[:-3]
                            r["roi_ex3"] = float(pd_[keep].sum() / nd[keep].sum())
                        r["extra"] = {"avg_dec": round(float(dec[s].mean()), 3), "avg_p": round(float(p[m][s].mean()), 3),
                                      "over_share": round(float(a.over.values[s].mean()), 2),
                                      "lt": pd.Series(a.line_type.astype(str).values[s]).value_counts().to_dict(),
                                      "prop": pd.Series(a["prop"].astype(str).values[s]).value_counts().head(5).to_dict(),
                                      "books0": round(float(np.mean(np.nan_to_num(a.n_books.values[s]) == 0)), 2)}
                    rows.append(r)
    return rows


SLIPS = {"prizepicks": [("power", 2), ("power", 3), ("flex", 3), ("flex", 4)],
         "underdog": [("standard", 2), ("standard", 3), ("flex", 3), ("flex", 4)],
         "sleeper": [("max", 2), ("max", 3), ("flex", 3), ("flex", 4)],
         "fliff": [("max", 2), ("max", 3)],
         "betr": [("perfect", 2), ("perfect", 3), ("dynamic", 3), ("dynamic", 4)]}


def slip_rows(app, a, p, y, models, full):
    rows = []
    ds = a.ds.values
    day = pd.factorize(ds, sort=True)[0]
    dec = a.dec.values.astype(float)
    per = a.per.values
    gc, pc = a.gcode.values, a.pcode.values
    lt = a.line_type.astype(str).values
    mult = a.price.values.astype(float)
    side = a.side.astype(str).values
    team = a.team.astype(str).values
    res = np.where(y == 1, "hit", np.where(y == 0, "miss", "void"))
    for m in models:
        edge = p[m] * dec - 1
        idx = np.flatnonzero(a.elig.values & np.isfinite(edge))
        if not len(idx):
            continue
        order = idx[np.lexsort((a.tie.values[idx], -edge[idx], day[idx]))]
        dd = day[order]
        start = np.r_[np.flatnonzero(np.r_[True, dd[1:] != dd[:-1]]), len(order)]
        for struct, size in SLIPS[app]:
            out = []                                     # (day, period, slip number, net)
            for s0, s1 in zip(start[:-1], start[1:]):
                pool = order[s0:min(s1, s0 + 400)].tolist()
                used, cnt = set(), {}
                for slip_no in range(5):
                    legs, games, players = [], set(), set()
                    for i in pool:
                        if i in used or gc[i] in games or pc[i] in players or cnt.get(pc[i], 0) >= (1 if app == "underdog" else 2):
                            continue
                        legs.append(i)
                        games.add(gc[i])
                        players.add(pc[i])
                        if len(legs) == size:
                            break
                    if len(legs) < size:
                        break
                    used.update(legs)
                    for i in legs:
                        cnt[pc[i]] = cnt.get(pc[i], 0) + 1
                    L = [{"line_type": lt[i] if lt[i] in ("goblin", "demon") else "standard", "mult": float(mult[i]),
                          "side": "over" if side[i] == "O" else "under", "game_id": str(gc[i]),
                          "team": None if team[i] == "nan" else team[i], "player": str(pc[i])} for i in legs]
                    try:
                        pay = P.slip_payout(app, struct, L, [res[i] for i in legs], mode="conservative")
                    except ValueError:
                        continue
                    out.append((int(dd[s0]), per[order[s0]], slip_no, pay - 1.0))
            if not out:
                continue
            o = pd.DataFrame(out, columns=["day", "per", "slip", "net"])
            for nper in (1, 5):
                q = o[o.slip < nper]
                for pe, g in q.groupby("per"):
                    daily = g.groupby("day").net.agg(["sum", "size"])
                    r = dict(section="slip", app=app, period=pe, model=m, selector=f"{struct}{size}x{nper}", n=len(g), days=len(daily),
                             hit=float((g.net > 0).mean()), roi=float(g.net.mean()))
                    if full:
                        ps, ns = daily["sum"].values, daily["size"].values.astype(float)
                        r["lo"], r["hi"] = boot(ps, ns)
                        if len(ps) > 3:
                            keep = np.argsort(ps)[:-3]
                            r["roi_ex3"] = float(ps[keep].sum() / ns[keep].sum())
                        cum = np.r_[0, np.cumsum(ps)]
                        streak = drought = s = dr = 0
                        won = g.groupby("day").net.max().values > 0
                        for v, w in zip(ps, won):
                            s = s + 1 if v < 0 else 0
                            dr = 0 if w else dr + 1
                            streak, drought = max(streak, s), max(drought, dr)
                        r["extra"] = {"units": round(float(ps.sum()), 1), "max_dd": round(float((np.maximum.accumulate(cum) - cum).max()), 1),
                                      "lose_days": int((ps < 0).sum()), "lose_streak": int(streak), "drought": int(drought)}
                    rows.append(r)
    return rows


def ll_rows(app, a, p, folds):
    rows = []
    y = a.y.values
    per = a.per.values
    dec = a.dec.values.astype(float)
    ds = a.ds.values
    base = dict(p, app_price=np.where(np.isfinite(dec), np.clip(1 / np.where(np.isfinite(dec), dec, 1), 0.004, 0.996), np.nan))
    oos = (a.ym.values >= folds.first_pred) & (y >= 0)
    priced = np.isfinite(a.p_mkt_side.values)
    quoted = np.isfinite(dec) & (a.mult_src.astype(str).values != "modelled")
    subsets = {"priced": oos & priced, "all": oos, "priced_quoted": oos & priced & quoted,
               "unpriced": oos & ~priced}
    for sname, mask in subsets.items():
        for pe in ("2425", "2526", "26A", "26B"):
            m = mask & (per == pe)
            if m.sum() < 500:
                continue
            if sname in ("all", "unpriced"):
                names, loose = ["proj", "mkt_cal", "lr", "gbm", "blend", "app", "app_price"], ("mkt_cal", "app_price")
            else:
                names, loose = ["mkt_raw", "mkt_cal", "books", "proj", "lr", "gbm", "blend", "app"], ()
                if sname == "priced_quoted":
                    names.append("app_price")
            # common rows so models are compared on the same legs
            com = m.copy()
            for nm in names:
                if nm not in loose:
                    com &= np.isfinite(base[nm])
            if com.sum() < 500:
                continue
            for nm in names:
                f = com & np.isfinite(base[nm])
                if f.sum() < 500:
                    continue
                yy, pv = y[f], base[nm][f]
                u, inv = np.unique(ds[f], return_inverse=True)
                v = ll_vec(pv, yy)
                ref = ll_vec(base[names[0]][f], yy)
                lo, hi = boot(np.bincount(inv, weights=ref - v), np.bincount(inv).astype(float), 1000)
                rows.append(dict(section="ll", app=app, period=pe, model=nm, selector=sname, n=int(f.sum()), days=len(u),
                                 extra={"ll": round(float(v.mean()), 5), "brier": round(float(np.mean((pv - yy) ** 2)), 5),
                                        "ref": names[0], "gain": round(float((ref - v).mean()), 5), "gain_lo": round(lo, 5),
                                        "gain_hi": round(hi, 5)}))
    # calibration deciles
    for nm in ("mkt_raw", "blend", "app", "gbm"):
        m = oos & np.isfinite(base[nm])
        if m.sum() > 1000:
            v, yy = base[nm][m], y[m]
            q = np.quantile(v, np.linspace(0, 1, 11))
            b = np.clip(np.searchsorted(q[1:-1], v, side="right"), 0, 9)
            rows.append(dict(section="cal", app=app, period="oos", model=nm, selector="decile", n=int(m.sum()),
                             extra={"p": [round(float(v[b == i].mean()), 3) if (b == i).any() else None for i in range(10)],
                                    "hit": [round(float(yy[b == i].mean()), 3) if (b == i).any() else None for i in range(10)]}))
    return rows


# ------------------------------------------------------------------ placebo
def shuffle_in(y, strata, rng):
    """permute y among the finite, non-void entries of each stratum."""
    out = y.copy()
    idx = np.flatnonzero(np.isfinite(y) & (y >= 0))
    s = strata[idx]
    base = idx[np.argsort(s, kind="stable")]
    perm = idx[np.lexsort((rng.random(len(idx)), s))]
    out[base] = y[perm]
    return out


def app_strata(a, F):
    """the engine's strata: day x prop x line_type x side x multiplier bucket (5% log). no price: line-vs-form bucket."""
    price = a.price.values.astype(float)
    bucket = np.where(price > 0, np.round(np.log(np.where(price > 0, price, 1)) / 0.05), np.nan)
    z = np.round(np.nan_to_num(F.z20.values[a.k.values]) * 2) + 1000
    bucket = np.where(np.isfinite(bucket), bucket, z).astype(int)
    key = pd.DataFrame({"d": a.ds.values, "p": a["prop"].astype(str).values, "t": a.line_type.astype(str).values,
                        "s": a.side.astype(str).values, "m": bucket})
    return key.groupby(list(key.columns), sort=False).ngroup().values


def key_strata(K, F):
    """training strata on unique legs: day x prop x line_type x multiplier bucket x market (or form) bucket."""
    mult = np.where(np.isfinite(K["mult"].values), K["mult"].values, K.mult_model.values).astype(float)
    mb = np.where(mult > 0, np.round(np.log(np.where(mult > 0, mult, 1)) / 0.05), -999).astype(int)
    lm = F.l_mkt.values
    pb = np.where(np.isfinite(lm), np.round(np.nan_to_num(lm) / 0.25), 1000 + np.round(np.nan_to_num(F.z20.values) * 2)).astype(int)
    key = pd.DataFrame({"d": K.ds.values, "p": K["prop"].astype(str).values, "t": K.line_type.astype(str).values, "m": mb, "q": pb})
    return key.groupby(list(key.columns), sort=False).ngroup().values


# ------------------------------------------------------------------ output
RES_COLS = ["shuffle", "section", "app", "period", "model", "selector", "n", "days", "hit", "roi", "lo", "hi", "roi_ex3", "extra"]


def write_results(conn, shuffle, rows):
    conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_model_results (shuffle int, section text, app text, period text, model text,"
                 " selector text, n int, days int, hit real, roi real, lo real, hi real, roi_ex3 real, extra jsonb)")
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("DELETE FROM nba_research.x2_model_results WHERE shuffle = %s", (shuffle,))
            with cur.copy("COPY nba_research.x2_model_results (" + ",".join(RES_COLS) + ") FROM STDIN") as cp:
                for r in rows:
                    r = dict(r, shuffle=shuffle)
                    if r.get("extra") is not None:
                        r["extra"] = json.dumps(r["extra"])
                    cp.write_row([None if isinstance(r.get(c), float) and not np.isfinite(r.get(c)) else r.get(c) for c in RES_COLS])
    log(f"wrote {len(rows):,} result rows (shuffle {shuffle})")


def write_probs(conn, frames):
    conn.execute("DROP VIEW IF EXISTS nba_research.x2_model_legs")
    conn.execute("DROP TABLE IF EXISTS nba_research.x2_model_p")
    conn.execute("CREATE TABLE nba_research.x2_model_p (game_date date, app text, name_key text, prop text, line real, side text,"
                 " p_mkt_cal real, p_gbm real, p_blend real, p_app real)")
    with conn.cursor() as cur, cur.copy("COPY nba_research.x2_model_p FROM STDIN WITH (FORMAT csv)") as cp:
        for f in frames:
            for s in range(0, len(f), 200000):
                cp.write(f.iloc[s:s + 200000].to_csv(index=False, header=False, float_format="%.4f"))
    conn.execute("CREATE INDEX x2_model_p_app ON nba_research.x2_model_p USING brin (app, game_date)")
    base = {a: E.APP_CFG[a]["base_dec"] for a in APPS}
    case = "CASE l.app " + " ".join(f"WHEN '{a}' THEN {base[a]:.6f}" for a in APPS) + " END"
    mult = "(CASE WHEN l.app='betr' AND l.line_type='regular' THEN 1.0 ELSE l.mult END)"
    conn.execute("CREATE VIEW nba_research.x2_model_legs AS SELECT l.*, m.p_mkt_cal AS m_mktcal, m.p_gbm AS m_gbm, m.p_blend AS m_blend,"
                 f" m.p_app AS m_app, (m.p_blend*{mult}*{case}-1)::real AS e_blend, (m.p_app*{mult}*{case}-1)::real AS e_app,"
                 f" (m.p_gbm*{mult}*{case}-1)::real AS e_gbm"
                 " FROM nba_research.x2_legs l LEFT JOIN nba_research.x2_model_p m ON m.game_date=l.game_date AND m.app=l.app AND"
                 " m.name_key=l.name_key AND m.prop=l.prop AND m.line=l.line AND m.side=l.side")
    sz = conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_model_p')), count(*) FROM nba_research.x2_model_p"
                      ).fetchone()
    log(f"x2_model_p {sz}")


def run(data, stage, write, conn):
    df, sp, sg = data.pop("df"), data.pop("sp"), data.pop("sg")
    for t in (sp, sg):
        num = t.select_dtypes("float64").columns
        t[num] = t[num].astype("float32")
    rounds = int(ENV.get("ROUNDS", 220))
    K = build_keys(df)
    log(f"unique legs {len(K):,}, graded {np.isfinite(K.y).sum():,}")
    F = features(K, sp, sg)
    del sp, sg
    D = Designs(F)
    folds = Folds(K)
    frames = {app: app_frame(df, K, F, app) for app in APPS if (df.app.astype(str) == app).any()}
    del df
    log(f"designs: C {D.C.shape} D {D.D.shape}; eligible money legs " + str({a: int(f.elig.sum()) for a, f in frames.items()}))
    y_keys = K.y.values.astype(float)

    def one(shuffle, ykeys, yapps, full):
        info = {}
        preds = fit_models(K, F, D, ykeys, folds, rounds, info)
        rows, probs = [], []
        for app, a in frames.items():
            p = side_preds(a, preds)
            y = yapps[app]
            p["app"] = app_stack(a, p, y, folds)
            oos = a.ym.values >= folds.first_pred
            for m in p:
                p[m] = np.where(oos, p[m], np.nan).astype(np.float32)
            if full:
                rows += ll_rows(app, a, p, folds)
            rows += money_rows(app, a, p, y, MODELS, full)
            rows += slip_rows(app, a, p, y, MODELS, full)
            if full:
                keep = oos & ~((app == "betr") & (a.line_type.astype(str).values != "regular"))
                probs.append(pd.DataFrame({"game_date": a.ds.values[keep], "app": app, "name_key": a.name_key.astype(str).values[keep],
                                           "prop": a["prop"].astype(str).values[keep], "line": a.line.values[keep],
                                           "side": a.side.astype(str).values[keep], "p_mkt_cal": p["mkt_cal"][keep],
                                           "p_gbm": p["gbm"][keep], "p_blend": p["blend"][keep], "p_app": p["app"][keep]}))
            log(f"evaluated {app}")
        if full:
            rows.append(dict(section="meta", app="all", period="", model="", selector="info", extra=info))
        return rows, probs

    if stage == "real":
        rows, probs = one(0, y_keys, {a: f.y.values.astype(float) for a, f in frames.items()}, True)
        show(rows)
        if write:
            write_results(conn(), 0, rows)
            if not int(ENV.get("SAMPLE", 0)):
                write_probs(conn(), probs)
        return
    lo, hi = (int(x) for x in ENV.get("SHUFFLES", "1-1").split("-"))
    ks = key_strata(K, F)
    st = {a: app_strata(f, F) for a, f in frames.items()}
    log("singleton share: train %.3f; " % (np.bincount(ks)[ks] == 1).mean()
        + str({a: round(float((np.bincount(s)[s] == 1).mean()), 3) for a, s in st.items()}))
    maxmin = float(ENV.get("MAXMIN", 320))
    last = 0.0
    for s in range(lo, hi + 1):
        if (time.time() - T0 + last) / 60 > maxmin:
            log(f"time budget: stopping before shuffle {s}")
            break
        t = time.time()
        rng = np.random.default_rng(1000 + s)
        yk = shuffle_in(y_keys, ks, rng)
        ya = {a: shuffle_in(f.y.values.astype(float), st[a], rng) for a, f in frames.items()}
        rows, _ = one(s, yk, ya, False)
        if write:
            write_results(conn(), s, rows)
        else:
            show(rows)
        last = time.time() - t
        log(f"shuffle {s} took {last / 60:.1f} min")


def show(rows):
    r = pd.DataFrame(rows)
    pd.set_option("display.width", 200)
    for sec, sel in (("money", "top10"), ("slip", None)):
        q = r[r.section == sec]
        if sel:
            q = q[q.selector == sel]
        else:
            q = q[q.selector.str.endswith("x5") & q.model.isin(["blend", "app"])]
        if len(q):
            print(q.pivot_table(index=["app", "model", "selector"], columns="period", values="roi").round(3).to_string(), flush=True)
    q = r[(r.section == "ll") & (r.selector == "priced")]
    if len(q):
        q = q.assign(gain=[e["gain"] for e in q.extra])
        print(q.pivot_table(index=["app", "model"], columns="period", values="gain").to_string(), flush=True)


def use_secondary():
    """env PART=sec (added after the first real run): money and slip tests only on legs with a line-matched market price from at
    least two books. Writes sections money_q / slip_q only; never x2_model_p. A later primary run of the same shuffle removes them."""
    global money_rows, slip_rows, ll_rows, write_results, write_probs, show
    money0, slip0 = money_rows, slip_rows

    def quality(a):
        q = np.isfinite(a.p_mkt_side.values) & (np.nan_to_num(a.n_books.values.astype(float)) >= 2)
        return a.assign(**{c: a[c].values & q for c in ("elig", "elig_mod") if c in a.columns})

    def money_rows(app, a, p, y, models, full):
        return [dict(r, section="money_q") for r in money0(app, quality(a), p, y, models, full)]

    def slip_rows(app, a, p, y, models, full):
        return [dict(r, section="slip_q") for r in slip0(app, quality(a), p, y, models, full)]

    def ll_rows(app, a, p, folds):
        return []

    def write_results(conn, shuffle, rows):
        rows = [r for r in rows if r["section"] in ("money_q", "slip_q")]
        with conn.transaction():
            with conn.cursor() as cur:
                cur.execute("DELETE FROM nba_research.x2_model_results WHERE shuffle = %s AND section IN ('money_q', 'slip_q')", (shuffle,))
                with cur.copy("COPY nba_research.x2_model_results (" + ",".join(RES_COLS) + ") FROM STDIN") as cp:
                    for r in rows:
                        r = dict(r, shuffle=shuffle)
                        if r.get("extra") is not None:
                            r["extra"] = json.dumps(r["extra"])
                        cp.write_row([None if isinstance(r.get(c), float) and not np.isfinite(r.get(c)) else r.get(c) for c in RES_COLS])
        log(f"wrote {len(rows):,} secondary rows (shuffle {shuffle})")

    def write_probs(conn, frames):
        return

    def show(rows):
        return


def main():
    if ENV.get("PART") == "sec":
        use_secondary()
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    stage = ENV.get("STAGE", "real")
    write = ENV.get("WRITE", "0") == "1"
    import psycopg

    def conn():
        c = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
        c.execute("SET statement_timeout = '900s'")
        return c
    with conn() as c:
        data = dict(zip(("df", "sp", "sg"), load(c, int(ENV.get("SAMPLE", 0)))))
    run(data, stage, write, conn)
    log("DONE")


if __name__ == "__main__":
    main()
