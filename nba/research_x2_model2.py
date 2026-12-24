#!/usr/bin/env python3
"""
X2 model R2 (research only): strictly walk-forward leg win model + slip tests. Doc: nba/research/X2_MODEL_R2.md.
Reads nba_research.x2_legs, x2_signals_player/_game, nba_stats player game logs. Writes only nba_research.x2_model2_out.

env SET        main (regular lines, five apps) | alt (PrizePicks goblin/demon with CAPTURED multipliers)
    ONLY       YYYY-MM   fit and evaluate that month only (sample test)
    WRITE      0|1
    PLACEBO    number of full-refit shuffled-outcome runs (default 4 main, 0 alt)
    ROUNDS     boosting rounds (default 200)
"""
import io
import json
import os
import subprocess
import sys
import time
import warnings
import zlib

import numpy as np
import pandas as pd
from scipy import stats
try:
    import lightgbm as lgb
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm", "scikit-learn"])
    import lightgbm as lgb
try:
    from sklearn.isotonic import IsotonicRegression
    from sklearn.metrics import roc_auc_score
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "scikit-learn"])
    from sklearn.isotonic import IsotonicRegression
    from sklearn.metrics import roc_auc_score

import research_x2_pricing as P

T0 = time.time()
ENV = os.environ
SET = ENV.get("SET", "main")
APPS = ["prizepicks", "underdog", "sleeper", "fliff", "betr"]
BOOKS = ["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]
OPEN = {"2024-25": "2024-10-22", "2025-26": "2025-10-21", "2026-27": "2026-10-20"}
A_END = "2026-11-08"
PERIODS = ["2425", "2526", "26A", "26B", "2627"]
BE = {"prizepicks": 0.5503, "underdog": 0.5345, "betr": 0.5425}          # sleeper / fliff: 1 / stored multiplier
STRUCTS = {"prizepicks": [("power", 2), ("power", 3), ("flex", 3), ("flex", 4), ("flex", 5), ("flex", 6)],
           "underdog": [("standard", 2), ("standard", 3), ("flex", 3), ("flex", 4)],
           "sleeper": [("max", 2), ("max", 3), ("flex", 3), ("flex", 4)],
           "fliff": [("max", 2), ("max", 3)],
           "betr": [("perfect", 2), ("perfect", 3), ("dynamic", 3), ("dynamic", 4), ("dynamic", 5)]}
KS = [4, 6, 10, 16]
SIDES = ["both", "under"]
THRS = ["all", "e0"]
GRID_MODELS = ["mkt", "gbm", "free"]
DEFAULT_CELL = ("gbm", "both", 10, "all")          # declared before any run; structure = first in STRUCTS
STAT = {"points": ["pts"], "rebounds": ["reb"], "assists": ["ast"], "pra": ["pts", "reb", "ast"], "pts_reb": ["pts", "reb"],
        "pts_ast": ["pts", "ast"], "reb_ast": ["reb", "ast"], "threes_made": ["fg3m"], "steals": ["stl"], "blocks": ["blk"],
        "stocks": ["stl", "blk"], "turnovers": ["tov"], "fantasy_points": ["nba_fantasy_pts"], "threes_attempted": ["fg3a"],
        "fgm": ["fgm"], "fga": ["fga"], "ftm": ["ftm"], "fta": ["fta"], "oreb": ["oreb"], "dreb": ["dreb"],
        "personal_fouls": ["pf"], "two_pointers_made": ["fg2m"], "two_pointers_attempted": ["fg2a"],
        "two_pointers_attempts": ["fg2a"]}
SIG_PLAYER = ["min_l3", "min_trend", "role_jump_min", "starter_share_l10", "usg_l5", "usg_trend", "fga_l10", "foul_trouble_rate_l20",
              "days_rest", "games_since_return", "g_last7", "travel_km", "tz_change", "high_alt_venue", "opp_def_rtg_l10",
              "opp_pace_l10", "team_pace_l10", "tm_vac_min_w", "tm_vac_pts_w", "tm_vac_reb_w", "tm_vac_ast_w", "tm_vac_usg_w",
              "tm_out_n_w", "tm_q_n_w", "opp_vac_min_w", "opp_out_n_w"]
SIG_PROP = {"vsopp": "{p}_vsopp_mean", "venue": "{p}_venue_mean", "dvp": "dvp_{p}"}
SIG_GAME = ["env_pts_ratio", "env_pace_ratio"]
REF_F = ["crew_pf_vs_lg", "crew_fta_vs_lg", "crew_pts_vs_lg", "crew_pace_vs_lg"]


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def read_sql(conn, sql, **kw):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
        for chunk in cp:
            buf.write(chunk)
    buf.seek(0)
    return pd.read_csv(buf, low_memory=False, **kw)


# ------------------------------------------------------------------ loading
def load(conn):
    cols = ("game_date,season,app,player_id,name_key,prop,line,side,line_type,is_alt,mult,mult_src,team,is_home,game_id,won,void,"
            "p_mkt,n_books," + ",".join(BOOKS) + ",hr5,hr10,hr20,hr_season,mean10,sd10,mean20,sd20,min5,min10,rest_days,gp,"
            "spread,total,b2b,opp_b2b")
    where = ("app IN ('" + "','".join(APPS) + "') AND coalesce(playable,true) AND (won IS NOT NULL OR void) AND prop NOT LIKE '%combo%' "
             "AND prop NOT LIKE '%double%' AND game_date >= CASE season "
             + " ".join(f"WHEN '{s}' THEN date '{d}'" for s, d in OPEN.items()) + " ELSE date '2099-01-01' END")
    if SET == "main":
        where += " AND line_type='regular' AND NOT coalesce(is_alt AND mult_src='default', false)"
    else:
        where += " AND (line_type='regular' OR (app='prizepicks' AND line_type IN ('goblin','demon')))"
    df = read_sql(conn, f"SELECT {cols} FROM nba_research.x2_legs WHERE {where}", dtype={"game_id": str, "name_key": str})
    for c in ["is_alt", "is_home", "void", "b2b", "opp_b2b"]:
        df[c] = df[c].map({"t": 1.0, "f": 0.0}).astype("float32")
    for c in df.select_dtypes("float64").columns:
        df[c] = df[c].astype("float32")
    for c in ["season", "app", "prop", "side", "line_type", "mult_src", "team", "game_date"]:
        df[c] = df[c].astype("category")
    log(f"legs {len(df):,}")
    sp_have = {r[0] for r in conn.execute("SELECT column_name FROM information_schema.columns WHERE table_schema='nba_research' "
                                          "AND table_name='x2_signals_player'").fetchall()}
    props = sorted(df["prop"].astype(str).unique())
    want = [c for c in SIG_PLAYER if c in sp_have]
    want += [t.format(p=sigp(p)) for t in SIG_PROP.values() for p in props if t.format(p=sigp(p)) in sp_have]
    want = list(dict.fromkeys(want))
    sel = [f"{c}::int AS {c}" if c == "high_alt_venue" else c for c in want]
    sp = read_sql(conn, "SELECT game_date, player_id, inj_status_w, " + ",".join(sel) + " FROM nba_research.x2_signals_player")
    sg = read_sql(conn, "SELECT game_date, game_id, " + ",".join(SIG_GAME + REF_F) + " FROM nba_research.x2_signals_game",
                  dtype={"game_id": str})
    stat = "nba_player_id::bigint pid, game_date, min::float8 mins, pts, reb, ast, fg3m, fg3a, stl, blk, tov, fgm, fga, ftm, fta, oreb, dreb, pf, nba_fantasy_pts"
    gl = read_sql(conn, f"SELECT {stat} FROM nba_stats.player_game_log WHERE game_date>='2023-10-01' UNION ALL "
                        f"SELECT {stat} FROM nba_stats.player_game_log_postseason WHERE game_date>='2023-10-01'")
    log(f"signals {sp.shape} {sg.shape} logs {gl.shape}")
    return df, sp, sg, gl


def sigp(p):
    return "fantasy" if p == "fantasy_points" else p


def clean_bovada(df):
    """X2_PMKT_AUDIT: Bovada combo markets filed as rebounds / assists, 2026-10-20..11-04. Drop Bovada there and re-average."""
    bad = (df.prop.astype(str).isin(["rebounds", "assists"]) & df.game_date.astype(str).between("2026-10-20", "2026-11-04")
           & df.p_bov.notna()).values
    if bad.any():
        df.loc[bad, "p_bov"] = np.nan
        m = df.loc[bad, BOOKS].values.astype(float)
        n = np.isfinite(m).sum(1)
        with np.errstate(invalid="ignore"):
            df.loc[bad, "p_mkt"] = np.where(n > 0, np.nansum(m, 1) / np.maximum(n, 1), np.nan).astype(np.float32)
        df.loc[bad, "n_books"] = n.astype(np.float32)
    log(f"bovada cleaned rows {int(bad.sum()):,}")


def log_features(df, gl):
    """mean / median / sd over the last 5, 10, 20 PLAYED games strictly before the leg's date (merge_asof, no exact match)."""
    gl = gl.dropna(subset=["pid"]).drop_duplicates(["pid", "game_date"])
    gl = gl[gl.mins > 0].copy()
    gl["date"] = pd.to_datetime(gl.game_date)
    gl["fg2m"], gl["fg2a"] = gl.fgm - gl.fg3m, gl.fga - gl.fg3a
    gl.sort_values(["pid", "date"], inplace=True)
    n = len(df)
    out = {f"{s}{w}": np.full(n, np.nan, np.float32) for s in ("lm", "lmd", "lsd") for w in (5, 10, 20)}
    base = pd.DataFrame({"pid": pd.to_numeric(df.player_id, errors="coerce").astype("float64"),
                         "date": pd.to_datetime(df.game_date.astype(str)), "i": np.arange(n)})
    gl["pid"] = gl.pid.astype("float64")
    props = df.prop.astype(str).values
    for p, cs in STAT.items():
        m = (props == p) & base.pid.notna().values
        if not m.any():
            continue
        v = gl[cs].sum(axis=1, min_count=len(cs))
        g = v.groupby(gl.pid.values)
        t = gl[["pid", "date"]].copy()
        for w in (5, 10, 20):
            r = g.rolling(w, min_periods=3)
            for nm, s in (("lm", r.mean()), ("lmd", r.median()), ("lsd", r.std())):
                t[f"{nm}{w}"] = s.reset_index(level=0, drop=True)
        j = pd.merge_asof(base[m].sort_values("date"), t.sort_values("date"), on="date", by="pid",
                          allow_exact_matches=False, direction="backward")
        for c in out:
            out[c][j.i.values] = j[c].values
    return out


# ------------------------------------------------------------------ count model (as in R1)
def p_over(line, mu, phi, isf):
    out = np.full(len(line), np.nan)
    ok = np.isfinite(mu) & np.isfinite(phi) & (mu > 0)
    nb = ok & ~isf
    if nb.any():
        L, m, f = line[nb].astype(float), mu[nb].astype(float), np.maximum(phi[nb].astype(float), 1.02)
        r, q = m / (f - 1), 1 / f
        up = stats.nbinom.sf(np.floor(L), r, q)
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
    lo, hi = np.full(len(line), 0.01), np.maximum(np.full(len(line), 150.0), line * 3 + 10)
    for _ in range(28):
        mid = (lo + hi) / 2
        up = p_over(line, mid, phi, isf) < p
        lo, hi = np.where(up, mid, lo), np.where(up, hi, mid)
    return (lo + hi) / 2


def monthly_phi(df, ym):
    u = pd.DataFrame({"d": df.game_date.astype(str).values, "n": df.name_key.values, "p": df["prop"].astype(str).values, "ym": ym,
                      "m": df.mean20.values, "s": df.sd20.values}).drop_duplicates(["d", "n", "p"])
    u = u[(u.m > 0.2) & (u.s > 0)]
    ratio, props, uym = (u.s.astype(float) ** 2 / u.m.astype(float)).values, u.p.values, u.ym.values
    out = np.full(len(df), np.nan)
    kp = df["prop"].astype(str).values
    prior = {"points": 3.3, "pra": 3.0, "pts_reb": 3.1, "pts_ast": 3.1, "fantasy_points": 3.0}
    for p in np.unique(kp):
        a, ap = props == p, kp == p
        for m in np.unique(ym[ap]):
            tr = ratio[a & (uym < m)]                      # earlier months only
            v = np.median(tr) if len(tr) >= 200 else prior.get(p, 1.6)
            out[ap & (ym == m)] = min(max(v, 1.02), 8.0)
    return out


def logit(p):
    p = np.clip(p, 0.004, 0.996)
    return np.log(p / (1 - p))


def sigm(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


# ------------------------------------------------------------------ features: one row per app leg, oriented to OVER
def features(df, sp, sg, gl):
    n = len(df)
    ds = df.game_date.astype(str).values
    prop = df["prop"].astype(str).values
    line = df.line.values.astype(float)
    ym = np.array([int(d[:4]) * 12 + int(d[5:7]) - 1 for d in ds])
    under = df.side.astype(str).values == "U"
    flip = lambda v: np.where(under, 1 - v, v)
    lf = log_features(df, gl)
    log("log rolling features done")
    sp = sp.drop_duplicates(["game_date", "player_id"]).copy()
    sp["player_id"] = pd.to_numeric(sp.player_id, errors="coerce").astype("float64")
    base = pd.DataFrame({"game_date": ds, "player_id": pd.to_numeric(df.player_id, errors="coerce").values.astype("float64")})
    j = base.merge(sp, on=["game_date", "player_id"], how="left")
    assert len(j) == n
    sg = sg.copy()
    sg["g"] = sg.game_id.astype(str).str.lstrip("0")
    gid = df.game_id.astype(str).str.replace(r"\.0$", "", regex=True).str.lstrip("0").values
    gj = pd.DataFrame({"game_date": ds, "g": gid}).merge(sg.drop(columns="game_id").drop_duplicates(["game_date", "g"]),
                                                        on=["game_date", "g"], how="left")
    assert len(gj) == n
    F = {}
    for c in SIG_PLAYER:
        F[c] = pd.to_numeric(j[c], errors="coerce").values if c in j else np.full(n, np.nan)
    for c in SIG_GAME + REF_F:
        F[c] = pd.to_numeric(gj[c], errors="coerce").values
    st = j.inj_status_w.astype(str).values
    F["inj_q"], F["inj_prob"] = (st == "Questionable").astype(float), (st == "Probable").astype(float)
    spv = {}
    for name, tmpl in SIG_PROP.items():
        v = np.full(n, np.nan)
        for p in np.unique(prop):
            c = tmpl.format(p=sigp(p))
            if c in j:
                m = prop == p
                v[m] = pd.to_numeric(j[c].values[m], errors="coerce")
        spv[name] = v
    del j, gj
    isf = prop == "fantasy_points"
    phi = monthly_phi(df, ym)
    m10, m20 = df.mean10.values.astype(float), df.mean20.values.astype(float)
    mu = np.where(np.isfinite(m20) & np.isfinite(m10), 0.6 * m20 + 0.4 * m10, np.where(np.isfinite(m10), m10, m20))
    mu = np.maximum(mu, 0.05)
    mrat = df.min5.values.astype(float) / np.maximum(df.min10.values.astype(float), 1)
    adj = np.sqrt(np.clip(np.nan_to_num(mrat, nan=1.0), 0.7, 1.3)) * np.sqrt(np.clip(np.nan_to_num(spv["dvp"], nan=1.0), 0.85, 1.15))
    p_nb, p_adj = p_over(line, mu, phi, isf), p_over(line, mu * adj, phi, isf)
    pm = flip(df.p_mkt.values.astype(float))
    # conversion from the app's own main priced line of that player / prop / day (same snapshot)
    pr = pd.DataFrame({"d": ds, "a": df.app.astype(str).values, "nm": df.name_key.values, "prop": prop, "i": np.arange(n),
                       "dist": np.abs(pm - 0.5), "nb": -np.nan_to_num(df.n_books.values.astype(float))})
    grp = pr.groupby(["d", "a", "nm", "prop"], sort=False).ngroup().values
    priced = pr[np.isfinite(pm)].assign(grp=grp[np.isfinite(pm)]).sort_values(["grp", "dist", "nb"], kind="stable").drop_duplicates("grp")
    mi = priced.i.values
    mmu = invert_mu(line[mi], np.clip(pm[mi], 0.02, 0.98), phi[mi], isf[mi])
    gmu, gln = np.full(grp.max() + 1, np.nan), np.full(grp.max() + 1, np.nan)
    gmu[priced.grp.values], gln[priced.grp.values] = mmu, line[mi]
    p_conv = p_over(line, gmu[grp], phi, isf)
    log(f"projection / conversion done: priced {np.isfinite(pm).mean():.2f}")
    s10, s20 = df.sd10.values.astype(float), df.sd20.values.astype(float)
    sd = np.maximum(np.where(s20 > 0, s20, np.where(s10 > 0, s10, np.nan)), 0.5)
    F.update({"l_mkt": logit(pm), "l_conv": logit(p_conv), "l_nb": logit(p_nb), "l_nbadj": logit(p_adj),
              "n_books": df.n_books.values.astype(float), "gap_main": (gln[grp] - line) / sd, "z_mkt": (gmu[grp] - line) / sd,
              "cv": sd / np.maximum(mu, 0.5), "mu": mu, "line": line, "dvp": spv["dvp"],
              "zvs": (spv["vsopp"] - line) / sd, "zven": (spv["venue"] - line) / sd})
    for w in (5, 10, 20):
        F[f"zmean{w}"] = (lf[f"lm{w}"] - line) / sd
        F[f"zmed{w}"] = (lf[f"lmd{w}"] - line) / sd
        F[f"sdr{w}"] = lf[f"lsd{w}"] / sd
    books = np.vstack([flip(df[b].values.astype(float)) for b in BOOKS])
    have = np.isfinite(books)
    with np.errstate(invalid="ignore"):
        mx = np.where(have.any(0), np.where(have, books, -1).max(0), np.nan)
        mn = np.where(have.any(0), np.where(have, books, 2).min(0), np.nan)
    F["disagree"] = mx - mn
    F["sharp_gap"] = np.where(have[0], books[0], np.where(have[5], books[5], books[6])) - pm
    for i, b in enumerate(BOOKS):
        F["l_" + b] = logit(books[i])
    for c in ["hr5", "hr10", "hr20", "hr_season"]:
        F[c] = flip(df[c].values.astype(float))
    for c in ["min5", "min10", "spread", "total", "b2b", "opp_b2b", "rest_days", "gp", "is_home"]:
        F[c] = df[c].values.astype(float)
    F["min_tr"] = F["min5"] - F["min10"]
    F["abs_spread"] = np.abs(F["spread"])
    F["prop_code"] = pd.Categorical(prop, categories=sorted(STAT) + sorted(set(prop) - set(STAT))).codes.astype(float)
    F["app_code"] = pd.Categorical(df.app.astype(str), categories=APPS).codes.astype(float)
    lt = df.line_type.astype(str).values
    F["lt_code"] = np.where(lt == "goblin", 1.0, np.where(lt == "demon", 2.0, 0.0))
    out = pd.DataFrame({k: np.asarray(v, dtype=np.float32) for k, v in F.items()})
    del F
    off = np.where(np.isfinite(out.l_mkt), out.l_mkt, np.where(np.isfinite(out.l_conv), out.l_conv,
                   np.where(np.isfinite(out.l_nbadj), out.l_nbadj, np.nan_to_num(out.l_nb))))
    mkt = np.where(np.isfinite(out.l_mkt), out.l_mkt, out.l_conv)
    return out, np.nan_to_num(off).astype(np.float32), sigm(mkt).astype(np.float32), ym


# ------------------------------------------------------------------ walk-forward fit
MONO = {"l_mkt": 1, "l_conv": 1, "l_nb": 1, "l_nbadj": 1, "zmean10": 1, "zmean20": 1, "zmed10": 1, "z_mkt": 1}


def fit(F, off, y_over, w, ym, months, variant, rounds):
    """prediction of P(over) for each row of month m from a model trained on rows of months < m only."""
    cols = [c for c in F.columns if variant == "ref" or c not in REF_F]
    X = F[cols].values.astype(np.float32)
    mono = [MONO.get(c, 0) for c in cols]
    out = np.full(len(F), np.nan, np.float32)
    graded = np.isfinite(y_over)
    imp = np.zeros(len(cols))
    offset = variant != "free"
    for m in months:
        tr = (ym < m) & graded
        te = ym == m
        if tr.sum() < 5000 or not te.any():
            continue
        ww = w[tr] * 0.5 ** ((m - ym[tr]) / 12.0)          # fixed one-year half-life, chosen a priori
        ds = lgb.Dataset(X[tr], label=y_over[tr], weight=ww / ww.mean(), init_score=off[tr].astype(float) if offset else None,
                         feature_name=cols, categorical_feature=["prop_code", "app_code"], free_raw_data=True,
                         params={"max_bin": 127, "verbose": -1})
        par = dict(objective="binary", learning_rate=0.025, num_leaves=31, min_data_in_leaf=int(max(300, min(2000, tr.sum() / 300))),
                   feature_fraction=0.7, bagging_fraction=0.7, bagging_freq=1, lambda_l2=20.0, monotone_constraints=mono,
                   verbose=-1, seed=7, num_threads=os.cpu_count(), max_bin=127, force_row_wise=True)
        b = lgb.train(par, ds, num_boost_round=rounds)
        raw = b.predict(X[te], raw_score=True)
        out[te] = sigm((off[te] if offset else 0) + raw)
        imp += b.feature_importance("gain")
    top = {cols[i]: round(float(imp[i] / max(imp.sum(), 1)), 4) for i in np.argsort(-imp)[:25]}
    return out, top


def isotonic(raw, y_over, w, ym, months):
    """isotonic map for month m fitted on out-of-sample predictions of months < m only."""
    out = raw.copy()
    for m in months:
        tr = (ym < m) & np.isfinite(raw) & np.isfinite(y_over)
        te = (ym == m) & np.isfinite(raw)
        if tr.sum() < 8000 or not te.any():
            continue
        iso = IsotonicRegression(y_min=0.02, y_max=0.98, out_of_bounds="clip").fit(raw[tr], y_over[tr], sample_weight=w[tr])
        out[te] = iso.predict(raw[te])
    return out


# ------------------------------------------------------------------ app arrays, selection, slips
class App:
    def __init__(self, name, df, idx, preds_over, tie):
        a = df.iloc[idx]
        self.name = name
        self.idx = idx
        ds = a.game_date.astype(str).values
        self.days, self.day = np.unique(ds, return_inverse=True)
        self.dper = np.where(self.days < "2025-09-01", "2425", np.where(self.days < "2026-09-01", "2526",
                             np.where(self.days <= A_END, "26A", "26B")))
        self.under = a.side.astype(str).values == "U"
        self.p = {k: np.where(self.under, 1 - v[idx], v[idx]) for k, v in preds_over.items()}
        self.y = np.where(a["void"].values == 1, -1, a.won.values).astype(float)
        mult = a["mult"].values.astype(float)
        src = a.mult_src.astype(str).values
        self.lt = a.line_type.astype(str).values
        if name in ("sleeper", "fliff"):
            ok = (src == "captured") & (mult > 0)
            self.mult = np.where(ok, mult, np.nan)
            self.be = 1 / self.mult
        elif name == "betr":
            ok = np.ones(len(a), bool)
            self.mult = np.ones(len(a))
            self.be = np.full(len(a), BE[name])
        else:
            if SET == "alt":
                ok = (src == "captured") & np.isin(self.lt, ["goblin", "demon"]) & (mult > 0)
                self.mult = np.where(ok, mult, np.nan)
                self.be = BE[name] / self.mult
            else:
                if name == "prizepicks":
                    ok = np.isin(src, ["captured", "table_constant"]) & (np.abs(a.line.values % 1 - 0.5) < 1e-6)
                else:
                    ok = ((src == "captured") & (np.abs(mult - 1) < 0.005)) | ((src == "default") & (a.is_alt.values != 1)
                                                                             & (ds >= "2024-07-01") & (ds <= "2026-06-30"))
                self.mult = np.ones(len(a))
                self.be = np.full(len(a), BE[name])
        self.ok = ok
        gid = a.game_id.astype(str).values
        gid = np.where(np.isin(gid, ["nan", "None"]), "x" + a.name_key.values.astype(str), gid)
        self.game = pd.factorize(gid)[0]
        self.player = pd.factorize(a.name_key.values)[0]
        team = a.team.astype(str).values
        tm = pd.factorize(team)[0]
        self.team = np.where(team == "nan", -1 - np.arange(len(a)), tm)
        self.tie = tie[idx]
        self.prop = a["prop"].astype(str).values
        self.memo = {}
        self._sel = {}

    def ranked(self, model, side):
        """eligible legs sorted by day then edge (ties: raw score, hash), one per player per day."""
        k = (model, side)
        if k not in self._sel:
            edge = self.p[model] - self.be
            raw = self.p.get(model + "_raw", self.p[model]) - self.be
            m = self.ok & np.isfinite(edge)
            if side == "under":
                m &= self.under
            i = np.flatnonzero(m)
            o = i[np.lexsort((self.tie[i], -raw[i], -edge[i], self.day[i]))]
            first = ~pd.DataFrame({"d": self.day[o], "p": self.player[o]}).duplicated().values
            o = o[first]
            d = self.day[o]
            st = np.r_[0, np.flatnonzero(d[1:] != d[:-1]) + 1, len(o)] if len(o) else np.array([0])
            self._sel[k] = (o, st, edge)
        return self._sel[k]

    def legs_by_day(self, model, side, K, thr):
        o, st, edge = self.ranked(model, side)
        out = []
        for a, b in zip(st[:-1], st[1:]):
            s = o[a:min(a + K, b)]
            if thr == "e0":
                s = s[edge[s] > 0]
            out.append((int(self.day[o[a]]), s.tolist()))
        return out

    def pair(self, byday, size):
        """walk the ranked list: first legs that fit make slip 1, then the next unused slip 2, ... one game / team / player a slip."""
        slips = []
        g, t, pl = self.game, self.team, self.player
        for d, legs in byday:
            rest = legs
            while len(rest) >= size:
                cur, G, T, Pl, left = [], set(), set(), set(), []
                for i in rest:
                    if len(cur) < size and g[i] not in G and t[i] not in T and pl[i] not in Pl:
                        cur.append(i)
                        G.add(g[i])
                        T.add(t[i])
                        Pl.add(pl[i])
                    else:
                        left.append(i)
                if len(cur) < size:
                    break
                slips.append((d, tuple(cur)))
                rest = left
        return slips

    def pay(self, struct, legs, y):
        key = (struct, tuple((float(self.mult[i]), int(y[i]), bool(self.under[i]), self.lt[i]) for i in legs))
        v = self.memo.get(key)
        if v is None:
            L = [{"line_type": self.lt[i] if self.lt[i] in ("goblin", "demon") else "standard", "mult": float(self.mult[i]),
                  "side": "under" if self.under[i] else "over", "game_id": "g%d" % n, "team": "t%d" % n, "player": "p%d" % n}
                 for n, i in enumerate(legs)]
            res = ["hit" if y[i] == 1 else "miss" if y[i] == 0 else "void" for i in legs]
            v = self.memo[key] = P.slip_payout(self.name, struct, L, res, mode="conservative")
        return v


def boot(ps, ns, B=2000):
    rng = np.random.default_rng(5)
    D = len(ps)
    if D < 5:
        return None, None
    i = rng.integers(0, D, (B, D))
    r = ps[i].sum(1) / np.maximum(ns[i].sum(1), 1)
    return float(np.quantile(r, 0.05)), float(np.quantile(r, 0.95))


def metrics(A, slips, pays, full=True):
    """per period metrics. drought = consecutive slip-days without any slip that returned more than the stake."""
    out = {}
    if not slips:
        return out
    d = np.array([s[0] for s in slips])
    net = pays - 1
    nd_ = len(A.days)
    ps = np.bincount(d, weights=net, minlength=nd_)
    ns = np.bincount(d, minlength=nd_).astype(float)
    won = np.bincount(d, weights=(pays > 1).astype(float), minlength=nd_) > 0
    for pe in PERIODS:
        m = (ns > 0) & (np.isin(A.dper, ["26A", "26B"]) if pe == "2627" else A.dper == pe)
        if not m.any():
            continue
        v, n, w = ps[m], ns[m], won[m]
        r = dict(period=pe, slips=int(n.sum()), days=int(m.sum()), per_day=round(float(n.mean()), 2), units=round(float(v.sum()), 2),
                 roi=float(v.sum() / n.sum()))
        if full:
            cum = np.r_[0, np.cumsum(v)]
            s = dr = streak = drought = 0
            for x, ww in zip(v, w):
                s = s + 1 if x < -1e-9 else 0
                dr = 0 if ww else dr + 1
                streak, drought = max(streak, s), max(drought, dr)
            order = np.argsort(v)
            for k in (3, 5):
                keep = order[:-k]
                r[f"ex{k}"] = float(v[keep].sum() / n[keep].sum()) if len(keep) else None
            r.update(lose_days=int((v < -1e-9).sum()), streak=int(streak), drought=int(drought),
                     maxdd=round(float((np.maximum.accumulate(cum) - cum).max()), 2))
            r["lo"], r["hi"] = boot(v, n)
        out[pe] = r
    return out


def run_cell(A, model, side, K, thr, size, struct, y=None, full=True):
    byday = A.legs_by_day(model, side, K, thr)
    slips = A.pair(byday, size)
    y = A.y if y is None else y
    pays = np.array([A.pay(struct, s[1], y) for s in slips])
    return byday, slips, pays, metrics(A, slips, pays, full)


def grid(A, models, full):
    rows = []
    for model in models:
        for side in SIDES:
            for K in KS:
                for thr in THRS:
                    byday = A.legs_by_day(model, side, K, thr)
                    cache = {}
                    for struct, size in STRUCTS[A.name]:
                        if size not in cache:
                            cache[size] = A.pair(byday, size)
                        slips = cache[size]
                        pays = np.array([A.pay(struct, s[1], A.y) for s in slips])
                        for pe, r in metrics(A, slips, pays, full).items():
                            rows.append(dict(r, section="grid", app=A.name, model=model, side=side, k=K, thr=thr,
                                             struct=f"{struct}{size}"))
    return rows


def controls(A, model, side, K, thr, size, struct, n=200):
    """random legs (same number a day) and outcome shuffles within day x prop x side x line type, same slips machinery."""
    byday, slips, pays, met = run_cell(A, model, side, K, thr, size, struct)
    if not met:
        return {}
    rng = np.random.default_rng(11)
    counts = {d: len(l) for d, l in byday}
    pool = {}
    m = A.ok.copy()
    if side == "under":
        m &= A.under
    ii = np.flatnonzero(m)
    for d, g in pd.Series(ii).groupby(A.day[ii]):
        pool[int(d)] = g.values
    sims = {pe: [] for pe in met}
    for _ in range(n):
        bd = []
        for d, c in counts.items():
            cand = pool[d][rng.permutation(len(pool[d]))][:c * 4 + 8]
            seen, pick = set(), []
            for i in cand:
                if len(pick) < c and A.player[i] not in seen:
                    seen.add(A.player[i])
                    pick.append(int(i))
            bd.append((d, pick))
        sl = A.pair(bd, size)
        r = metrics(A, sl, np.array([A.pay(struct, s[1], A.y) for s in sl]), False)
        for pe in sims:
            sims[pe].append(r[pe]["roi"] if pe in r else np.nan)
    strata = pd.DataFrame({"d": A.day, "p": A.prop, "u": A.under, "t": A.lt}).groupby(["d", "p", "u", "t"], sort=False).ngroup().values
    idx = np.flatnonzero((A.y >= 0) & A.ok)
    base = idx[np.argsort(strata[idx], kind="stable")]
    plac = {pe: [] for pe in met}
    for _ in range(n):
        perm = idx[np.lexsort((rng.random(len(idx)), strata[idx]))]
        y = A.y.copy()
        y[base] = A.y[perm]
        r = metrics(A, slips, np.array([A.pay(struct, s[1], y) for s in slips]), False)
        for pe in plac:
            plac[pe].append(r[pe]["roi"])
    out = {}
    for pe in met:
        s, q = np.array(sims[pe]), np.array(plac[pe])
        out[pe] = dict(rand_mean=float(np.nanmean(s)), rand_p=float((1 + (s >= met[pe]["roi"]).sum()) / (1 + len(s))),
                       plac_mean=float(q.mean()), plac_p=float((1 + (q >= met[pe]["roi"]).sum()) / (1 + len(q))))
    # selected-leg hit rate against the model's claim
    sel = np.array([i for _, l in byday for i in l])
    per = A.dper[A.day[sel]]
    for pe in met:
        mm = np.isin(per, ["26A", "26B"]) if pe == "2627" else per == pe
        s2 = sel[mm]
        s2 = s2[A.y[s2] >= 0]
        if len(s2):
            out[pe].update(leg_n=int(len(s2)), leg_hit=float(A.y[s2].mean()), leg_p=float(np.nanmean(A.p[model][s2])),
                           leg_be=float(np.nanmean(A.be[s2])), under_share=float(A.under[s2].mean()))
    return out


def era_roi(A, model, side, K, thr):
    """Underdog 2-pick Standard paid 3x before 2026-02-20."""
    byday, slips, pays, _ = run_cell(A, model, side, K, thr, 2, "standard", full=False)
    old = np.array([A.days[s[0]] < "2026-02-20" for s in slips])
    pays2 = np.where(old & (pays > 1), pays * 3.0 / 3.5, pays)
    return {pe: r["roi"] for pe, r in metrics(A, slips, pays2, False).items()}


def prob_table(df, preds, y_over, months, ym):
    """AUC / log loss / Brier by season, one row per unique leg (date, player, prop, line)."""
    u = ~pd.DataFrame({"d": df.game_date.astype(str).values, "n": df.name_key.values, "p": df["prop"].astype(str).values,
                       "l": df.line.values}).duplicated().values
    ds = df.game_date.astype(str).values
    per = np.where(ds < "2025-09-01", "2425", np.where(ds < "2026-09-01", "2526", np.where(ds <= A_END, "26A", "26B")))
    oos = u & np.isfinite(y_over) & np.isin(ym, months)
    priced = np.isfinite(df.p_mkt.values)
    lt = df.line_type.astype(str).values
    subsets = {"priced": priced, "all": np.ones(len(df), bool)}
    if SET == "alt":
        subsets["gob_dem"] = np.isin(lt, ["goblin", "demon"])
    rows = []
    for sn, sm in subsets.items():
        for pe in PERIODS:
            m = oos & sm & (np.isin(per, ["26A", "26B"]) if pe == "2627" else per == pe)
            for k in preds:
                if not k.endswith("_raw"):
                    m = m & np.isfinite(preds[k])
            if m.sum() < 500:
                continue
            yy = y_over[m]
            for k, v in preds.items():
                p = np.clip(v[m], 1e-4, 1 - 1e-4)
                ll = float(-np.mean(yy * np.log(p) + (1 - yy) * np.log(1 - p)))
                q = np.quantile(p, np.linspace(0, 1, 11))
                b = np.clip(np.searchsorted(q[1:-1], p, side="right"), 0, 9)
                ece = float(sum(abs(p[b == i].mean() - yy[b == i].mean()) * (b == i).mean() for i in range(10) if (b == i).any()))
                rows.append(dict(section="prob", app="all", model=k, struct=sn, period=pe, slips=int(m.sum()),
                                 extra=dict(auc=round(float(roc_auc_score(yy, p)), 5), ll=round(ll, 5),
                                            brier=round(float(np.mean((p - yy) ** 2)), 5), ece=round(ece, 4))))
    return rows


# ------------------------------------------------------------------ tuning on data before the hold-out
def choose(rows, app):
    """pre-declared rule, using ONLY 2024-25 and 2025-26 rows: among cells with >= 150 slips in each available earlier season,
    take the highest minimum season ROI. Sleeper and Fliff have no earlier data: the default cell."""
    t = {}
    for r in rows:
        if r["section"] == "grid" and r["app"] == app and r["period"] in ("2425", "2526") and r["model"] in ("gbm", "free"):
            t.setdefault((r["model"], r["side"], r["k"], r["thr"], r["struct"]), {})[r["period"]] = r
    have = {p for v in t.values() for p in v}
    best, bv = None, -9e9
    for c, v in t.items():
        if set(v) != have or any(x["slips"] < 150 for x in v.values()):
            continue
        s = min(x["roi"] for x in v.values())
        if s > bv:
            best, bv = c, s
    if best is None:
        st, size = STRUCTS[app][0]
        return DEFAULT_CELL + (f"{st}{size}",), "default (no earlier season)"
    return best, f"tuned on {'+'.join(sorted(have))}: min season ROI {bv:+.3f}"


def struct_of(app, name):
    for st, size in STRUCTS[app]:
        if f"{st}{size}" == name:
            return st, size


# ------------------------------------------------------------------ output
COLS = ["run", "section", "app", "model", "side", "k", "thr", "struct", "period", "slips", "days", "per_day", "units", "roi",
        "lose_days", "streak", "maxdd", "drought", "ex3", "ex5", "lo", "hi", "extra"]


def write(conn, rows):
    conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_model2_out (run text, section text, app text, model text, side text,"
                 " k int, thr text, struct text, period text, slips int, days int, per_day real, units real, roi real,"
                 " lose_days int, streak int, maxdd real, drought int, ex3 real, ex5 real, lo real, hi real, extra jsonb)")
    with conn.transaction():
        with conn.cursor() as cur:
            cur.execute("DELETE FROM nba_research.x2_model2_out WHERE run = %s", (SET,))
            with cur.copy("COPY nba_research.x2_model2_out (" + ",".join(COLS) + ") FROM STDIN") as cp:
                for r in rows:
                    r = dict(r, run=SET)
                    if r.get("extra") is not None:
                        r["extra"] = json.dumps(r["extra"])
                    cp.write_row([None if isinstance(r.get(c), float) and not np.isfinite(r.get(c)) else r.get(c) for c in COLS])
    sz = conn.execute("SELECT pg_size_pretty(pg_total_relation_size('nba_research.x2_model2_out'))").fetchone()[0]
    log(f"wrote {len(rows):,} rows; table {sz}")


def positive_counts(rows):
    """cells with >= 50 slips in both 2025-26 and 2026-27 (2026-27 only where there is no 2025-26) and ROI > 0 in all of them."""
    t = {}
    for r in rows:
        if r["section"] == "grid" and r["period"] in ("2526", "2627") and r["model"] in ("gbm", "free"):
            t.setdefault((r["app"], r["model"], r["side"], r["k"], r["thr"], r["struct"]), {})[r["period"]] = r
    out = {}
    for c, v in t.items():
        o = out.setdefault(c[0], dict(cells=0, pos_both=0, best_min=-9.0))
        if len(v) == 2 and all(x["slips"] >= 50 for x in v.values()):
            o["cells"] += 1
            s = min(v["2526"]["roi"], v["2627"]["roi"])
            o["pos_both"] += s > 0
            o["best_min"] = max(o["best_min"], round(s, 4))
        elif set(v) == {"2627"} and v["2627"]["slips"] >= 50:      # 2026-27 only apps
            o["cells"] += 1
            o["pos_both"] += v["2627"]["roi"] > 0
            o["best_min"] = max(o["best_min"], round(v["2627"]["roi"], 4))
    return out


def main():
    warnings.filterwarnings("ignore")
    import psycopg
    P.run_tests()

    def conn():
        c = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
        c.execute("SET statement_timeout = '900s'")
        return c
    with conn() as c:
        df, sp, sg, gl = load(c)
    df.sort_values(["game_date", "app", "name_key", "prop", "line", "side"], inplace=True, kind="stable")
    df.reset_index(drop=True, inplace=True)
    clean_bovada(df)
    F, off, mkt, ym = features(df, sp, sg, gl)
    del sp, sg, gl
    y_side = np.where(df["void"].values == 1, np.nan, df.won.values.astype(float))
    y_over = np.where(df.side.astype(str).values == "U", 1 - y_side, y_side)
    ds = df.game_date.astype(str).values
    keyA = pd.DataFrame({"d": ds, "a": df.app.astype(str).values, "n": df.name_key.values, "p": df["prop"].astype(str).values,
                         "l": df.line.values})
    ga = keyA.groupby(["d", "a", "n", "p", "l"], sort=False).ngroup().values
    one = keyA.assign(ga=ga).drop_duplicates("ga")
    napps = one.groupby(["d", "n", "p", "l"])["a"].transform("size")
    nmap = np.zeros(ga.max() + 1)
    nmap[one.ga.values] = napps.values
    sides = np.bincount(ga, weights=np.isfinite(y_over).astype(float))
    w = 1 / (nmap[ga] * np.maximum(sides[ga], 1))              # each unique line weighs 1 in total
    del keyA, one
    months = [m for m in np.unique(ym) if m >= np.unique(ym)[0] + 2]
    only = ENV.get("ONLY")
    if only:
        months = [int(only[:4]) * 12 + int(only[5:7]) - 1]
    rounds = int(ENV.get("ROUNDS", 200))
    log(f"rows {len(df):,}, features {F.shape[1]}, months {len(months)}")
    preds, imps = {"mkt": mkt}, {}
    variants = ["gbm", "free", "ref"] if SET == "main" else ["gbm"]
    for v in variants:
        raw, imps[v] = fit(F, off, y_over, w, ym, months, v, rounds)
        preds[v + "_raw"] = raw
        preds[v] = isotonic(raw, y_over, w, ym, months)
        log(f"fit {v} done; top features {list(imps[v])[:10]}")
    oos = np.isin(ym, months)
    preds["mkt"] = np.where(oos, preds["mkt"], np.nan).astype(np.float32)
    tie = np.array([zlib.crc32(f"{a}|{b}|{c}|{d}|{e}".encode()) for a, b, c, d, e in
                    zip(ds, df.name_key.values, df["prop"].astype(str).values, df.line.values, df.side.astype(str).values)],
                   dtype=np.int64)
    rows = prob_table(df, preds, y_over, months, ym)
    for r in rows:
        log(f"prob {r['struct']:7s} {r['period']} {r['model']:8s} n={r['slips']:,} {r['extra']}")

    names = APPS if SET == "main" else ["prizepicks"]
    grid_models = [m for m in GRID_MODELS if m in preds]
    apps = {}
    for a in names:
        idx = np.flatnonzero((df.app.astype(str) == a).values & oos)
        if len(idx):
            apps[a] = App(a, df, idx, preds, tie)
    for a, A in apps.items():
        g = grid(A, grid_models + (["ref"] if SET == "main" else []), True)
        rows += g
        log(f"grid {a}: {len(g)} rows; eligible legs {int(A.ok.sum()):,}")
    # reported cells with controls
    for a, A in apps.items():
        st0, size0 = STRUCTS[a][0]
        cells = {"default": (DEFAULT_CELL + (f"{st0}{size0}",), "declared in the code before any run")}
        if SET == "main":
            cells["tuned"] = choose(rows, a)
            # best cell picked with knowledge of 2026-27: reported as such
            t = {}
            for r in rows:
                if r["section"] == "grid" and r["app"] == a and r["period"] in ("2526", "2627") and r["model"] in ("gbm", "free"):
                    t.setdefault((r["model"], r["side"], r["k"], r["thr"], r["struct"]), {})[r["period"]] = r
            need = {p for v in t.values() for p in v}
            c = [(min(x["roi"] for x in v.values()), k) for k, v in t.items()
                 if set(v) == need and all(x["slips"] >= (150 if p == "2526" else 80) for p, x in v.items())]
            if c:
                cells["posthoc"] = (max(c)[1], "best min(2025-26, 2026-27) over the grid: AFTER THE FACT")
            if a == "underdog":
                cells["lead_like"] = (("gbm", "under", 10, "all", "standard2"), "model in place of the X2_UD_CANDIDATE rank bands")
        for label, (c, why) in cells.items():
            model, side, K, thr, sn = c
            if model not in A.p:
                continue
            st, size = struct_of(a, sn)
            _, _, _, met = run_cell(A, model, side, K, thr, size, st)
            con = controls(A, model, side, K, thr, size, st) if not only else {}
            era = era_roi(A, model, side, K, thr) if (a == "underdog" and sn == "standard2" and SET == "main") else {}
            mk = run_cell(A, "mkt", side, K, thr, size, st)[3]
            for pe, r in met.items():
                ex = dict(why=why, **con.get(pe, {}))
                if pe in era:
                    ex["roi_era"] = era[pe]
                if pe in mk:
                    ex.update(mkt_roi=mk[pe]["roi"], mkt_slips=mk[pe]["slips"])
                rows.append(dict(r, section=label, app=a, model=model, side=side, k=K, thr=thr, struct=sn, extra=ex))
                log(f"{label:9s} {a:10s} {model}/{side}/K{K}/{thr}/{sn} {pe}: slips {r['slips']} roi {r['roi']:+.3f} "
                    f"u {r['units']} rand_p {ex.get('rand_p')} plac_p {ex.get('plac_p')}")
    real_counts = positive_counts(rows)
    log(f"positive cells real: {real_counts}")
    rows.append(dict(section="meta", app="all", model="", struct="counts_real", period="", extra=real_counts))
    rows.append(dict(section="meta", app="all", model="", struct="importance", period="", extra=imps))
    if ENV.get("WRITE") == "1" and not only:
        with conn() as c:
            write(c, rows)

    # full-refit placebo: outcomes shuffled within day x prop x market bucket, model refit, same grid
    nplac = int(ENV.get("PLACEBO", 4 if SET == "main" else 0))
    if nplac and not only:
        kk = pd.DataFrame({"d": ds, "n": df.name_key.values, "p": df["prop"].astype(str).values, "l": df.line.values})
        key = kk.groupby(["d", "n", "p", "l"], sort=False).ngroup().values
        first = ~pd.Series(key).duplicated().values
        ky = np.full(key.max() + 1, np.nan)
        s = pd.Series(y_over).groupby(key).first()
        ky[s.index.values] = s.values
        lm = F.l_mkt.values
        kb = np.where(np.isfinite(lm), np.round(np.nan_to_num(lm) / 0.25), 1000 + np.round(np.nan_to_num(F.zmean20.values) * 2))
        stratum = np.zeros(key.max() + 1, np.int64)
        stratum[key[first]] = kk[first].assign(b=kb[first]).groupby(["d", "p", "b"], sort=False).ngroup().values
        for sh in range(1, nplac + 1):
            if (time.time() - T0) / 60 > 250:
                log("time budget: stop placebo")
                break
            rng = np.random.default_rng(100 + sh)
            idx = np.flatnonzero(np.isfinite(ky))
            base = idx[np.argsort(stratum[idx], kind="stable")]
            perm = idx[np.lexsort((rng.random(len(idx)), stratum[idx]))]
            ky2 = ky.copy()
            ky2[base] = ky[perm]
            yo = np.where(np.isfinite(y_over), ky2[key], np.nan)
            ys = np.where(df.side.astype(str).values == "U", 1 - yo, yo)
            pp = {"mkt": preds["mkt"]}
            for v in ("gbm", "free"):
                raw, _ = fit(F, off, yo, w, ym, months, v, rounds)
                pp[v + "_raw"], pp[v] = raw, isotonic(raw, yo, w, ym, months)
            prow = []
            for a, A in apps.items():
                A.p = {k: np.where(A.under, 1 - v[A.idx], v[A.idx]) for k, v in pp.items()}
                yy = ys[A.idx]
                A.y = np.where(np.isfinite(yy), yy, -1.0)
                A.memo, A._sel = {}, {}
                prow += grid(A, ["gbm", "free"], False)
            cnt = positive_counts(prow)
            log(f"placebo {sh}: {cnt}")
            rows.append(dict(section="meta", app="all", model="", struct=f"counts_placebo{sh}", period="", extra=cnt))
            if ENV.get("WRITE") == "1":
                with conn() as c:
                    write(c, rows)
    log("DONE")


if __name__ == "__main__":
    main()
