#!/usr/bin/env python3
"""
X2 Phase 1 backtest engine (research only). Pure numpy/pandas; no DB access (the driver research_x2_phase1.py does I/O).
Spec, schemas and launch commands: nba/research/X2_ENGINE_SPEC.md.

  python research_x2_engine.py          unit tests
  python research_x2_engine.py bench    speed benchmark on synthetic data (one app-season, ~300k legs)

Every slip is graded by research_x2_pricing.slip_payout (conservative mode unless told otherwise).
"""
import itertools
import math
import sys
import time
import zlib
from statistics import NormalDist

import numpy as np
import pandas as pd

from research_x2_pricing import breakeven, slip_payout

# ====================================================================================== configuration
# logical name -> column of nba_research.x2_legs (override any of them with colmap=)
COLMAP = {c: c for c in (
    "game_date season app player_id name_key prop line side line_type is_alt playable mult mult_src mult_model team opp is_home game_id "
    "mins_to_tip late_capture stat_actual won void p_mkt n_books p_pin p_dk p_fd p_mgm p_bov p_nov p_px hr5 hr10 hr20 hr_season "
    "mean10 sd10 mean20 sd20 min5 min10 rest_days gp spread total b2b opp_b2b").split()}
BOOK_COLS = ["p_pin", "p_dk", "p_fd", "p_mgm", "p_bov", "p_nov", "p_px"]
REQUIRED = ["game_date", "app", "name_key", "prop", "line", "side", "line_type", "mult", "mult_src"]

# `mult` means different things by app. PrizePicks / Underdog: payout MODIFIER relative to the table (regular 1.0); Sleeper / Fliff:
# the per-leg decimal price; Betr: no multiplier (table payout). Flat single-leg value = mult x base_dec, where base_dec is the
# per-leg equivalent of the reference table: 1 / break-even from the pricing module (Underdog 2-pick Standard = sqrt(3.5)).
# Apps not listed (fliff_sb = unidentified second Fliff feed, pick6 = not one of the owner's five) are refused.
def _per_leg(app, structure, n):
    return 1 / breakeven(app, structure, n)


APP_CFG = {
    "prizepicks": dict(base_dec=_per_leg("prizepicks", "flex", 6), max_per_team=None, one_per_game=False, min_teams=2, max_player_slips=2, max_shared_players=None,
                       structures=[("power", n) for n in (2, 3, 4, 5, 6)] + [("flex", n) for n in (2, 3, 4, 5, 6)]),
    "underdog": dict(base_dec=_per_leg("underdog", "standard", 2), max_per_team=1, one_per_game=False, min_teams=2, max_player_slips=None, max_shared_players=1,
                     structures=[("standard", 2), ("standard", 3)] + [("flex", n) for n in (3, 4, 5, 6)]),
    "sleeper": dict(base_dec=1.0, max_per_team=None, one_per_game=False, min_teams=2, max_player_slips=None, max_shared_players=3,
                    structures=[("max", n) for n in (2, 3, 4, 5, 6)] + [("flex", n) for n in (3, 4, 5, 6)]),
    "fliff": dict(base_dec=1.0, max_per_team=None, one_per_game=True, min_teams=1, max_player_slips=None, max_shared_players=3,
                  structures=[("max", n) for n in (2, 3, 4, 5, 6)]),
    "betr": dict(base_dec=_per_leg("betr", "dynamic", 5), max_per_team=None, one_per_game=False, min_teams=2, max_player_slips=None, max_shared_players=None,
                 structures=[("perfect", n) for n in (2, 3, 4, 5, 6)] + [("dynamic", n) for n in (2, 3, 4, 5, 6)]),
}
BASE_PERIODS = ["2425", "2526", "26A", "26B1", "26B2"]
PERIOD_SETS = {"all": [0, 1, 2, 3, 4], "2425": [0], "2526": [1], "26A": [2], "26B": [3, 4], "26B1": [3], "26B2": [4], "2627": [2, 3, 4]}
A_END = "2026-11-08"
ALL = "ALL"
LEVELS = {"psl": ("prop", "side", "line_type"), "sl": ("side", "line_type"), "l": ("line_type",), "all": ()}


class Opts(dict):
    """run options; attribute access."""
    DEFAULTS = dict(maxn=100, min_n=40, min_days=20, min_period_n=10, near=-0.03, bar_a=0.30, bar_b=0.45, k_placebo=20, seed=7,
                    include_modelled=False, include_default=False, include_promo=False, pp_half_only=True, min_mins_to_tip=0.0,
                    exclude_late=False, half_life_days=180.0, season_factor=0.5, b_split=None, boot_b=1000, boot_block=7,
                    band_store="compact", wf_min_train_days=40, base_dec=None, one_line_per_player=False)

    def __init__(self, **kw):
        bad = set(kw) - set(self.DEFAULTS)
        if bad:
            raise ValueError("unknown options %s" % sorted(bad))
        super().__init__(self.DEFAULTS, **kw)

    __getattr__ = dict.__getitem__


# ====================================================================================== leg preparation
def standardise(df, colmap=None):
    """rename to logical names, fix dtypes, add missing optional columns as NaN."""
    cm = dict(COLMAP, **(colmap or {}))
    miss = [cm[c] for c in REQUIRED if cm[c] not in df.columns]
    if miss:
        raise ValueError("x2_legs is missing required columns %s" % miss)
    out = pd.DataFrame(index=range(len(df)))
    for logical, actual in cm.items():
        out[logical] = df[actual].values if actual in df.columns else np.nan
    for c in df.columns:                                  # extra columns (model scores, signals) pass through
        if c not in cm.values() and c not in out.columns:
            out[c] = df[c].values
    out["game_date"] = pd.to_datetime(out.game_date).dt.strftime("%Y-%m-%d")
    for c in ["line", "mult", "mult_model", "won", "mins_to_tip", "p_mkt", "n_books", "hr5", "hr10", "hr20", "hr_season", "mean10", "sd10",
              "mean20", "sd20", "min5", "min10", "rest_days", "gp", "spread", "total"] + BOOK_COLS:
        out[c] = pd.to_numeric(out[c], errors="coerce").astype(float)
    for c in ("void", "playable", "late_capture", "is_home", "b2b", "opp_b2b"):
        out[c] = out[c].map(lambda v: np.nan if v is None or v != v else float(bool(v))).astype(float)
    if out.season.isna().all():
        y = out.game_date.str[:4].astype(int) - (out.game_date.str[5:7].astype(int) < 9)
        out["season"] = [f"{a}-{str(a + 1)[2:]}" for a in y]
    out["prop"] = out["prop"].astype(str)
    out["side"] = out.side.astype(str).str[:1].str.upper()
    out["line_type"] = out.line_type.astype(str)
    return out


def period_of(dates, seasons, b_split=None):
    """base period index per row: 0=2024-25 1=2025-26 2=26-27 A 3=B1 4=B2. Returns (period, b_split_used)."""
    d = np.asarray(dates, dtype=str)
    s = np.asarray(seasons, dtype=str)
    per = np.full(len(d), -1, dtype=np.int8)
    per[s == "2024-25"] = 0
    per[s == "2025-26"] = 1
    cur = s == "2026-27"
    b = cur & (d > A_END)
    if b_split is None:
        ud = np.unique(d[b])
        b_split = ud[len(ud) // 2] if len(ud) else "2027-01-15"
    per[cur & ~b] = 2
    per[b & (d < b_split)] = 3
    per[b & (d >= b_split)] = 4
    return per, b_split


def prepare_legs(raw, app, opts=None, colmap=None, trailing=True):
    """one app's legs -> analysis frame with outcome code, flat decimal value and gates applied.
    Board trailings are computed on the FULL app history (before the multiplier gates), strictly from earlier days.
    Returns (frame, info)."""
    o = opts or Opts()
    if app not in APP_CFG:
        raise ValueError("app %r is not run: only %s" % (app, sorted(APP_CFG)))
    df = standardise(raw, colmap)
    df = df[df.app == app].reset_index(drop=True)
    info = dict(rows_app=len(df))
    if app == "betr" and len(df):                         # Betr has no multiplier: regular lines are priced by the payout table
        m = (df.line_type == "regular") & df.mult.isna()
        df.loc[m, "mult"] = 1.0
        df.loc[m, "mult_src"] = "table_constant"
    keep = df.playable.fillna(1) > 0
    if not o.include_promo:
        keep &= df.line_type != "promo"
    df = df[keep].reset_index(drop=True)
    # outcome code: 1 hit, 0 miss, -1 void (stake back); NaN = ungradable (name not matched / no box score)
    y = np.where(df.void.values == 1, -1.0, df.won.values)
    df["y"] = y
    if trailing and len(df):
        df = add_board_trailing(df)
    n0 = len(df)
    df = df[np.isfinite(df.y)]
    info["ungradable"] = n0 - len(df)
    mult = df.mult.values.copy()
    src = df.mult_src.astype(str).values
    if o.include_modelled:
        use = (src == "modelled") & ~np.isfinite(mult)
        mult[use] = df.mult_model.values[use]
    bad = {"default", "missing", "modelled", "price_derived"}   # price_derived (UD 2024-25) is a model too
    if o.include_modelled:
        bad -= {"modelled", "price_derived"}
    if o.include_default:
        bad.discard("default")
    ok = ~np.isin(src, list(bad)) & np.isfinite(mult) & (mult > 0)
    info["excluded_mult_src"] = pd.Series(src[~ok]).value_counts().to_dict()
    df = df.assign(mult=mult)[ok]
    mt = df.mins_to_tip.values
    ok = ~(mt <= o.min_mins_to_tip)                        # NaN (unknown tip) stays
    if o.exclude_late:
        ok &= ~(df.late_capture.values == 1)
    info["excluded_started"] = int((~ok).sum())
    df = df[ok]
    if app == "prizepicks" and o.pp_half_only:
        ok = np.abs(df.line.values % 1 - 0.5) < 1e-6
        info["excluded_whole_lines"] = int((~ok).sum())
        df = df[ok]
    df = df.sort_values(["game_date", "name_key", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    base = o.base_dec or APP_CFG[app]["base_dec"]
    df = df.copy()
    df["dec"] = df.mult.values * base
    dates = np.unique(df.game_date.values.astype(str))
    df["d"] = np.searchsorted(dates, df.game_date.values.astype(str))
    per, split = period_of(df.game_date.values, df.season.values, o.b_split)
    df["per"] = per
    df = df[df.per >= 0].reset_index(drop=True)
    info.update(rows_used=len(df), days=len(dates), b_split=split, dates=dates)
    return df, info


# ---------------------------------------------------------------- trailing quantities built from the board itself
TRAIL_KEYS = {
    "leg": ["name_key", "prop", "side"],                              # this player-prop-side whenever on the board
    "exact": ["name_key", "prop", "side", "line"],
    "lt": ["name_key", "prop", "side", "line_type"],
    "player": ["name_key"],
    "pside": ["name_key", "side"],
    "venue": ["name_key", "prop", "side", "is_home"],
    "vsopp": ["name_key", "prop", "side", "opp"],
    "opp": ["opp", "prop", "side"],                                   # what the opponent allows, board legs
    "team": ["team", "prop", "side"],
    "market": ["prop", "side", "line_type"],                          # which markets are hitting lately
}
TRAIL_WINDOWS = (5, 10, 20, 0)                                        # board days back; 0 = all history


def add_board_trailing(df, keys=None, windows=TRAIL_WINDOWS):
    """adds trh_{key}_{w} (hit rate) and trn_{key}_{w} (graded legs) from days STRICTLY before each row's game_date,
    plus trk_{key} (consecutive prior board days, newest first, with every graded leg hit). Returns a new frame."""
    day = pd.factorize(df.game_date, sort=True)[0]
    hit = (df.y.values == 1).astype(float)
    gr = ((df.y.values == 1) | (df.y.values == 0)).astype(float)
    cols = {}
    for name, kc in (keys or TRAIL_KEYS).items():
        k = df.groupby(kc, sort=False, dropna=False).ngroup().values
        u, inv = np.unique(k.astype(np.int64) * 100000 + day, return_inverse=True)
        h = np.bincount(inv, weights=hit, minlength=len(u))
        g = np.bincount(inv, weights=gr, minlength=len(u))
        uk = u // 100000
        start = np.flatnonzero(np.r_[True, uk[1:] != uk[:-1]])
        first = np.repeat(start, np.diff(np.r_[start, len(u)]))
        ch = np.r_[0.0, np.cumsum(h)]
        cg = np.r_[0.0, np.cumsum(g)]
        t = np.arange(len(u))
        for w in windows:
            lo = first if w == 0 else np.maximum(first, t - w)
            n = cg[t] - cg[lo]
            v = ch[t] - ch[lo]
            with np.errstate(invalid="ignore", divide="ignore"):
                r = np.where(n > 0, v / n, np.nan)
            tag = "all" if w == 0 else str(w)
            cols[f"trh_{name}_{tag}"] = r[inv].astype(np.float32)
            cols[f"trn_{name}_{tag}"] = n[inv].astype(np.float32)
        # streak: graded days only move it; a day with any miss resets it
        st = np.zeros(len(u))
        run, prev = 0.0, -1
        for i, (kk, hh, gg) in enumerate(zip(uk.tolist(), h.tolist(), g.tolist())):
            if kk != prev:
                run, prev = 0.0, kk
            st[i] = run
            if gg:
                run = run + 1 if hh == gg else 0.0
        cols[f"trk_{name}"] = st[inv].astype(np.float32)
    return pd.concat([df, pd.DataFrame(cols, index=df.index)], axis=1)


# ====================================================================================== ranking / trailing quantities
def rank_registry(df, extra=(), min_trail_n=3, both_directions=True):
    """dict name -> float array, higher = better. Every rank and trailing of the owner's step 1 that the columns allow.
    extra: further numeric columns (model scores, signal columns); each is added in both directions."""
    n = len(df)
    nan = np.full(n, np.nan)

    def c(x):
        return df[x].values.astype(float) if x in df.columns else nan

    over = np.where(df.side.values == "O", 1.0, -1.0)
    dec, p, line = c("dec"), c("p_mkt"), c("line")
    R = {}
    with np.errstate(invalid="ignore", divide="ignore"):
        R["p_mkt"] = p
        R["edge_mkt"] = p * dec - 1
        R["p_minus_be"] = p - 1 / dec
        R["mult_hi"] = c("mult")
        R["mult_lo"] = -c("mult")
        R["n_books"] = c("n_books") + np.nan_to_num(p) * 1e-3
        books = np.vstack([c(b) for b in BOOK_COLS])
        have = np.isfinite(books).any(axis=0)
        bmax = np.where(have, np.nanmax(np.where(have, books, 0), axis=0), np.nan)
        bmin = np.where(have, np.nanmin(np.where(have, books, 0), axis=0), np.nan)
        for i, b in enumerate(BOOK_COLS):
            R[b] = books[i]
            R["edge_" + b] = books[i] * dec - 1
            R["gap_" + b] = books[i] - p
        R["p_bookmax"] = bmax
        R["p_bookmin"] = bmin
        R["disagree_hi"] = bmax - bmin
        R["disagree_lo"] = -(bmax - bmin)
        sharp = np.where(np.isfinite(books[0]), books[0], np.where(np.isfinite(books[5]), books[5], books[6]))
        R["p_sharp"] = sharp
        R["edge_sharp"] = sharp * dec - 1
        for h in ("hr5", "hr10", "hr20", "hr_season"):
            R[h] = c(h) + np.nan_to_num(p) * 1e-4                        # market breaks the many ties
            R["edge_" + h] = c(h) * dec - 1
            R["cold_" + h] = -c(h)
            for wname, w in (("25", .25), ("50", .5), ("75", .75)):
                R[f"blend{wname}_{h}"] = w * c(h) + (1 - w) * p
                R[f"edgeblend{wname}_{h}"] = (w * c(h) + (1 - w) * p) * dec - 1
        for k in (5, 15, 40):
            R[f"shrunk{k}"] = (np.nan_to_num(c("hr_season")) * np.nan_to_num(c("gp")) + k * p) / (np.nan_to_num(c("gp")) + k)
            R[f"edge_shrunk{k}"] = R[f"shrunk{k}"] * dec - 1
        R["form_all"] = np.nanmean(np.vstack([np.where(np.isfinite(c(h)), c(h), p) for h in ("hr5", "hr10", "hr20", "hr_season")]), axis=0)
        for w in (10, 20):
            m, s = c(f"mean{w}"), c(f"sd{w}")
            R[f"z_mean{w}"] = over * (m - line) / np.where(s > 0, s, np.nan)
            R[f"pctdiff_mean{w}"] = over * (m - line) / np.where(line > 0, line, np.nan)
            R[f"cv_lo{w}"] = -s / np.where(m > 0, m, np.nan)
            R[f"cv_hi{w}"] = s / np.where(m > 0, m, np.nan)
        if "sig_l10_med" in df.columns:
            s = c("sd10")
            R["z_med10"] = over * (c("sig_l10_med") - line) / np.where(s > 0, s, np.nan)
            R["meddiff10"] = over * (c("sig_l10_med") - line)
            R["skew_side"] = -over * (c("mean10") - c("sig_l10_med")) / np.where(s > 0, s, np.nan)
        R["min_trend_side"] = over * (c("min5") - c("min10"))
        R["min_trend_up"] = c("min5") - c("min10")
        R["min_trend_down"] = -(c("min5") - c("min10"))
        R["min10_hi"] = c("min10") + np.nan_to_num(p) * 1e-4
        R["min10_lo"] = -c("min10") + np.nan_to_num(p) * 1e-4
        R["rest_hi"] = np.minimum(c("rest_days"), 10) + np.nan_to_num(p) * 1e-3
        R["total_side"] = over * c("total") + np.nan_to_num(p) * 1e-3
        R["blowout_lo"] = -np.abs(c("spread")) + np.nan_to_num(p) * 1e-3
        R["blowout_hi"] = np.abs(c("spread")) + np.nan_to_num(p) * 1e-3
        # board trailings
        for col in [x for x in df.columns if x.startswith("trh_")]:
            _, key, w = col.split("_")
            h = c(col)
            tn = c(f"trn_{key}_{w}")
            h = np.where(tn >= min_trail_n, h, np.nan)
            R[col] = h + np.nan_to_num(p) * 1e-4 + np.minimum(np.nan_to_num(tn), 99) * 1e-7
            R["edge_" + col] = h * dec - 1
            R["shr10_" + col[4:]] = np.where(tn >= 1, (np.nan_to_num(c(col)) * tn + 10 * p) / (tn + 10), np.nan)
            if both_directions:
                R["cold_" + col] = -h
        for col in [x for x in df.columns if x.startswith("trk_")]:
            R[col] = c(col) + np.nan_to_num(p) * 1e-3
        # consensus of the main rankers (mean in-day percentile)
        parts = [R[k] for k in ("p_mkt", "edge_mkt", "hr10", "z_mean10", "hr_season") if np.isfinite(R[k]).any()]
        if parts:
            day = pd.Series(df.d.values)
            pct = np.vstack([pd.Series(x).groupby(day).rank(pct=True).values for x in parts])
            cnt = np.isfinite(pct).sum(axis=0)
            R["consensus"] = np.where(cnt > 0, np.nansum(pct, axis=0) / np.maximum(cnt, 1), np.nan)
    for x in extra:
        v = pd.to_numeric(df[x], errors="coerce").values.astype(float)
        R[x] = v
        if both_directions:
            R["neg_" + x] = -v
    return {k: v for k, v in R.items() if np.isfinite(v).any()}


# ====================================================================================== core helpers
def tie_hash(df):
    """outcome-independent, reproducible tie break."""
    return (pd.util.hash_pandas_object(df[["game_date", "name_key", "prop", "line", "side"]], index=False).values % (2 ** 31)).astype(np.int64)


def group_ids(df, level):
    cols = list(LEVELS[level])
    if not cols:
        return np.zeros(len(df), dtype=np.int64), pd.DataFrame({"prop": [ALL], "side": [ALL], "line_type": [ALL]})
    g = df.groupby(cols, sort=True, dropna=False)
    gid = g.ngroup().values.astype(np.int64)
    lab = df[cols].assign(_g=gid).drop_duplicates("_g").sort_values("_g").drop(columns="_g").reset_index(drop=True)
    for c in ("prop", "side", "line_type"):
        if c not in lab:
            lab[c] = ALL
    return gid, lab[["prop", "side", "line_type"]]


def rank_positions(gid, d, score, tie):
    """(leg indices ordered by group, day, best score first; 0-based position inside its group-day)."""
    idx = np.flatnonzero(np.isfinite(score))
    order = idx[np.lexsort((tie[idx], -score[idx], d[idx], gid[idx]))]
    if not len(order):
        return order, order.copy()
    g, dd = gid[order], d[order]
    new = np.r_[True, (g[1:] != g[:-1]) | (dd[1:] != dd[:-1])]
    start = np.flatnonzero(new)
    pos = np.arange(len(order)) - np.repeat(start, np.diff(np.r_[start, len(order)]))
    return order, pos


def band_index(maxn):
    """all bands i..j (0-based inclusive)."""
    return np.triu_indices(maxn)


def day_weights(dates, per, d, opts):
    """w = 0.5^(age_days / half_life) * season_factor^seasons_back, per day."""
    D = len(dates)
    dper = np.zeros(D, dtype=int)
    dper[d] = per
    days = np.array(dates, dtype="datetime64[D]").astype(int)
    age = days.max() - days
    back = np.where(dper >= 2, 0, 2 - dper)
    return 0.5 ** (age / opts.half_life_days) * opts.season_factor ** back


def leg_pnl(y, dec):
    return np.where(y == 1, dec - 1, np.where(y == 0, -1.0, 0.0))


def shuffle_strata(df):
    """placebo strata: day x prop x line_type x side x multiplier bucket (app is fixed per frame)."""
    key = pd.DataFrame({"d": df.d.values, "p": df["prop"].values, "t": df.line_type.values, "s": df.side.values,
                        "m": np.round(np.log(df.mult.values) / 0.05).astype(int)})
    return key.groupby(list(key.columns), sort=False).ngroup().values


class Shuffler:
    """permutes outcomes inside strata; multiplier, rank and position stay with the leg."""

    def __init__(self, strata, seed):
        self.strata = strata
        self.base = np.argsort(strata, kind="stable")
        self.rng = np.random.default_rng(seed)

    def __call__(self, y):
        perm = np.lexsort((self.rng.random(len(y)), self.strata))
        out = np.empty_like(y)
        out[self.base] = y[perm]
        return out


# ====================================================================================== statistics on (variants x days) matrices
def t_stat(pnl, stk):
    """day-clustered t of the ratio ROI = sum pnl / sum stake; arrays are days x variants."""
    S = stk.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        roi = pnl.sum(0) / S
        e = pnl - roi[None, :] * stk
        D = (stk > 0).sum(0)
        se = np.sqrt((e * e).sum(0) * D / np.maximum(D - 1, 1)) / S
        t = np.where((D > 1) & (se > 0), roi / se, 0.0)
    return roi, t


def p_one_sided(t):
    return np.array([0.5 * math.erfc(x / math.sqrt(2)) for x in np.atleast_1d(t)])


def by_adjust(p, m):
    """Benjamini-Yekutieli adjusted p for the reported subset of a family of m tests (unreported ones assumed larger)."""
    p = np.asarray(p, float)
    if not len(p):
        return p
    m = max(int(m), len(p))
    cm = math.log(m) + 0.5772156649 + 1 / (2 * m)
    o = np.argsort(p, kind="stable")
    adj = m * cm * p[o] / np.arange(1, len(p) + 1)
    adj = np.minimum.accumulate(adj[::-1])[::-1]
    out = np.empty_like(p)
    out[o] = np.minimum(adj, 1)
    return out


def expected_max_null_t(m):
    if m < 2:
        return 0.0
    g, N = 0.5772156649, NormalDist()
    return (1 - g) * N.inv_cdf(1 - 1 / m) + g * N.inv_cdf(1 - 1 / (m * math.e))


def block_bootstrap_ci(pnl, stk, block=7, B=1000, seed=7, q=(0.025, 0.975)):
    """CI of ROI from resampling blocks of consecutive days (days x variants in; two arrays of len variants out)."""
    D = pnl.shape[0]
    nb = max(1, int(math.ceil(D / block)))
    cut = np.arange(0, D, block)
    bp = np.add.reduceat(pnl, cut, axis=0).astype(np.float32)
    bs = np.add.reduceat(stk, cut, axis=0).astype(np.float32)
    rng = np.random.default_rng(seed)
    W = rng.multinomial(nb, np.full(nb, 1 / nb), size=B).astype(np.float32)          # B x blocks
    with np.errstate(invalid="ignore", divide="ignore"):
        roi = (W @ bp) / (W @ bs)
    roi = np.nan_to_num(roi, nan=0.0)
    return np.quantile(roi, q[0], axis=0), np.quantile(roi, q[1], axis=0)


def roi_ex_best(pnl, stk, k=3):
    """ROI after removing the k most profitable days of each variant (days x variants)."""
    k = min(k, pnl.shape[0])
    top = np.argpartition(-pnl, k - 1, axis=0)[:k]
    P = pnl.sum(0) - np.take_along_axis(pnl, top, 0).sum(0)
    S = stk.sum(0) - np.take_along_axis(stk, top, 0).sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return P / S


def risk_metrics(pnl, stk):
    """pnl, stk: days x variants (calendar order). Days without a bet neither extend nor break a losing streak."""
    V = pnl.shape[1]
    cum = np.cumsum(pnl, axis=0)
    peak = np.maximum(np.maximum.accumulate(cum, axis=0), 0)
    lose = (pnl < -1e-9) & (stk > 0)
    bet = stk > 0
    streak = np.zeros(V)
    best_s = np.zeros(V)
    dry = np.zeros(V)
    best_d = np.zeros(V)
    under = cum < peak - 1e-9
    for t in range(pnl.shape[0]):
        streak = np.where(bet[t], np.where(lose[t], streak + 1, 0), streak)
        dry = np.where(under[t], dry + 1, 0)
        np.maximum(best_s, streak, out=best_s)
        np.maximum(best_d, dry, out=best_d)
    nb = bet.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        return dict(losing_days=lose.sum(0), losing_share=lose.sum(0) / nb, longest_losing_streak=best_s,
                    max_drawdown=(peak - cum).max(0) if pnl.shape[0] else np.zeros(V), longest_drought=best_d, bet_days=nb)


def fold_of_days(dates, min_train_days=40):
    """0 = initial training block; then one test fold per calendar month."""
    dates = np.asarray(dates, dtype=str)
    seg = np.zeros(len(dates), dtype=int)
    if len(dates) <= min_train_days:
        return seg
    months = [x[:7] for x in dates]
    k, prev = 0, None
    for i in range(min_train_days, len(dates)):
        if months[i] != prev:
            k, prev = k + 1, months[i]
        seg[i] = k
    return seg


def walk_forward_matrix(pnl, stk, dates, min_train_days=40, top_k=1, min_stake=20):
    """variants chosen on days before each fold (best train t), measured on the fold. pnl/stk days x variants.
    Returns (dict roi, stake, folds, picks[list per fold])."""
    seg = fold_of_days(dates, min_train_days)
    P = S = 0.0
    picks = []
    for k in range(1, seg.max() + 1):
        tr, te = seg < k, seg == k
        _, t = t_stat(pnl[tr], stk[tr])
        t = np.where(stk[tr].sum(0) >= min_stake, t, -np.inf)
        sel = np.argsort(-t, kind="stable")[:top_k]
        sel = sel[np.isfinite(t[sel])]
        picks.append(sel)
        P += pnl[te][:, sel].sum()
        S += stk[te][:, sel].sum()
    return dict(roi=float(P / S) if S else float("nan"), stake=float(S), folds=int(seg.max()), picks=picks)


# ====================================================================================== leg level: every rank, every top and band
STORE_EDGES = [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11, 13, 15, 16, 20, 21, 25, 26, 30, 31, 40, 41, 50, 51, 75, 76, 100]
ROI_SETS = list(PERIOD_SETS)


def _pmatrix():
    M = np.zeros((len(PERIOD_SETS), len(BASE_PERIODS)))
    for i, k in enumerate(PERIOD_SETS):
        M[i, PERIOD_SETS[k]] = 1
    return M


def pack_positions(arr):
    """arr: (5 stats: n, wins, voids, pnl, summult) x periods x maxn -> compressed bytes."""
    used = np.flatnonzero(arr[0].sum(0))
    L = int(used.max()) + 1 if len(used) else 0
    a = arr[:, :, :L].astype(np.float32)
    return zlib.compress(np.int32(L).tobytes() + a.tobytes(), 6)


def unpack_positions(blob):
    raw = zlib.decompress(bytes(blob))
    L = int(np.frombuffer(raw[:4], np.int32)[0])
    return np.frombuffer(raw[4:], np.float32).reshape(5, len(BASE_PERIODS), L)


def band_from_pack(blob, i, j, periods="all"):
    """any band i..j (1-based) recomputed from a stored blob."""
    a = unpack_positions(blob)[:, PERIOD_SETS[periods], i - 1:j].sum(axis=(1, 2))
    n, w, v, pnl, sm = (float(x) for x in a)
    return dict(n=int(n), wins=int(w), voids=int(v), hit=w / (n - v) if n > v else float("nan"),
                roi=pnl / n if n else float("nan"), avg_mult=sm / n if n else float("nan"))


def qualifying_bands(blob, periods="all", min_n=40, min_roi=-0.03):
    """every band i..j of a stored blob meeting min_n and min_roi (nothing is lost by the compact row store)."""
    a = unpack_positions(blob)[:, PERIOD_SETS[periods], :].sum(axis=1)                    # 5 stats x positions
    p = np.concatenate([np.zeros((5, 1)), np.cumsum(a, axis=1)], axis=1)
    I, J = np.triu_indices(a.shape[1])
    n, w, v, pnl, sm = p[:, J + 1] - p[:, I]
    with np.errstate(invalid="ignore", divide="ignore"):
        roi = pnl / n
        hit = w / (n - v)
    m = (n >= min_n) & (roi >= min_roi)
    return pd.DataFrame(dict(i=I[m] + 1, j=J[m] + 1, n=n[m].astype(int), hit=hit[m], roi=roi[m], avg_mult=sm[m] / n[m]))


class LegBandEngine:
    """step 1-3 for one app. run(ranks, levels) -> (bands frame, per group-rank summary frame, packed blobs, family size)."""

    def __init__(self, df, dates, opts=None):
        self.o = o = opts or Opts()
        self.df = df
        self.dates = np.asarray(dates, dtype=str)
        self.D = len(self.dates)
        self.d = df.d.values.astype(np.int64)
        self.per = df.per.values.astype(np.int64)
        self.y = df.y.values.astype(float)
        self.dec = df.dec.values.astype(float)
        self.mult = df.mult.values.astype(float)
        self.tie = tie_hash(df)
        self.pnl = leg_pnl(self.y, self.dec)
        self.pid = pd.factorize(df.name_key)[0].astype(np.int64)
        sh = Shuffler(shuffle_strata(df), o.seed)
        self.plc = [leg_pnl(sh(self.y), self.dec).astype(np.float32) for _ in range(o.k_placebo)]
        self.wday = day_weights(self.dates, self.per, self.d, o)
        self.seg = fold_of_days(self.dates, o.wf_min_train_days)
        self.I, self.J = band_index(o.maxn)
        self.M = _pmatrix()

    # ------------------------------------------------------------
    def run(self, ranks, levels=("psl", "sl", "l", "all"), log=None):
        rows, summ, blobs = [], [], []
        family = 0
        plc_tot = {}
        t0 = time.time()
        for level in levels:
            gid, labels = group_ids(self.df, level)
            for k, (name, score) in enumerate(ranks.items()):
                r, s, b, m, pt = self._one(level, gid, labels, name, score)
                rows += r
                summ += s
                blobs += b
                family += m
                for key, v in pt.items():
                    plc_tot[key] = plc_tot.get(key, 0) + v
                if log and (k % 25 == 24 or k == len(ranks) - 1):
                    log(f"level {level}: {k + 1}/{len(ranks)} ranks, {family:,} bands tested, {time.time() - t0:.0f}s")
        bands = pd.concat(rows, ignore_index=True) if rows else pd.DataFrame()
        summary = pd.concat(summ, ignore_index=True) if summ else pd.DataFrame()
        if len(bands):
            bands["p_by"] = by_adjust(bands.p_raw.values, family)
            bands["null_max_t"] = expected_max_null_t(family)
        self.placebo_totals = plc_tot
        return bands, summary, blobs, family

    # ------------------------------------------------------------
    def _one(self, level, gid, labels, name, score):
        o, N = self.o, self.o.maxn
        order, pos = rank_positions(gid, self.d, score, self.tie)
        if o.one_line_per_player and len(order):            # keep each player's best-ranked line per group-day
            k = (gid[order] * self.D + self.d[order]) * (self.pid.max() + 1) + self.pid[order]
            first = np.sort(np.unique(k, return_index=True)[1])
            order = order[first]
            block = gid[order] * self.D + self.d[order]
            start = np.flatnonzero(np.r_[True, block[1:] != block[:-1]])
            pos = np.arange(len(order)) - np.repeat(start, np.diff(np.r_[start, len(order)]))
        m = pos < N
        order, pos = order[m], pos[m]
        G = len(labels)
        if not len(order):
            return [], [], [], 0, {}
        g = gid[order]
        per = self.per[order]
        nP = len(BASE_PERIODS)
        key = (g * nP + per) * N + pos
        size = G * nP * N

        def cube(w=None):
            return np.bincount(key, weights=w, minlength=size).reshape(G, nP, N)

        y = self.y[order]
        cnt = cube().astype(float)
        win = cube((y == 1).astype(float))
        void = cube((y == -1).astype(float))
        pnl = cube(self.pnl[order])
        smu = cube(self.mult[order])
        wd = self.wday[self.d[order]]
        wp, ws, w2 = cube(self.pnl[order] * wd), cube(wd), cube(wd * wd)
        plc = [cube(x[order].astype(float)) for x in self.plc]
        nseg = int(self.seg.max()) + 1
        skey = (g * nseg + self.seg[self.d[order]]) * N + pos
        sn = np.bincount(skey, minlength=G * nseg * N).reshape(G, nseg, N).astype(float)
        sp = np.bincount(skey, weights=self.pnl[order], minlength=G * nseg * N).reshape(G, nseg, N)
        rows, summ, blobs, family = [], [], [], 0
        totals = {}
        gstart = np.searchsorted(g, np.arange(G + 1))
        # only groups that can reach min_n
        live = np.flatnonzero(cnt.sum(axis=(1, 2)) >= o.min_n)
        for c0 in range(0, len(live), 32):
            gs = live[c0:c0 + 32]
            res = self._bands(gs, cnt, win, void, pnl, smu, wp, ws, w2, plc)
            for gi, gg in enumerate(gs):
                R = {k: v[gi] for k, v in res.items()}
                tested = R["tested"]
                m_g = int(tested.sum())
                if not m_g:
                    continue
                family += m_g
                lab = labels.iloc[gg]
                sm, extra = self._summary(gg, R, sn, sp, plc is not None)
                for kk in ("real_pos", "real_bar", "real_both"):
                    totals[kk] = totals.get(kk, 0) + sm[kk]
                for kk in ("plc_pos", "plc_bar", "plc_both"):
                    totals[kk] = totals.get(kk, 0) + extra[kk]
                sm.update(level=level, prop=lab["prop"], side=lab.side, line_type=lab.line_type, rank_key=name, tests=m_g)
                summ.append(pd.DataFrame([sm]))
                sel = self._select(R)
                if not len(sel):
                    continue
                sl = slice(gstart[gg], gstart[gg + 1])
                det = self._detail(order[sl], pos[sl], R, sel, extra)
                det = det.assign(level=level, prop=lab["prop"], side=lab.side, line_type=lab.line_type, rank_key=name)
                rows.append(det)
                blobs.append(dict(level=level, prop=lab["prop"], side=lab.side, line_type=lab.line_type, rank_key=name,
                                  blob=pack_positions(np.stack([cnt[gg], win[gg], void[gg], pnl[gg], smu[gg]]))))
        return rows, summ, blobs, family, totals

    def _bands(self, gs, cnt, win, void, pnl, smu, wp, ws, w2, plc):
        """band statistics for a chunk of groups: arrays groups x (period sets) x bands."""
        o, I, J, M = self.o, self.I, self.J, self.M

        def pre(a):
            p = np.zeros((len(gs), a.shape[1], a.shape[2] + 1))
            np.cumsum(a[gs], axis=2, out=p[:, :, 1:])
            return p

        def band(a):                                       # groups x base periods x bands
            p = pre(a)
            return p[:, :, J + 1] - p[:, :, I]

        def sets(a):
            return np.einsum("sp,gpb->gsb", M, a, optimize=True)

        bn = band(cnt)
        n = sets(bn)
        sp = sets(band(pnl))
        sw = sets(band(win))
        sv = sets(band(void))
        days = sets(cnt[gs][:, :, I])                       # a day has a leg in i..j iff it has a leg at position i
        with np.errstate(invalid="ignore", divide="ignore"):
            roi = sp / n
            hit = sw / (n - sv)
            avg = sets(band(smu))[:, 0] / n[:, 0]
            roi_w = band(wp).sum(1) / band(ws).sum(1)
            neff = band(ws).sum(1) ** 2 / band(w2).sum(1)
        ia = ROI_SETS.index
        tested = (n[:, 0] >= o.min_n) & (days[:, 0] >= o.min_days)
        enough = lambda s: n[:, ia(s)] >= o.min_period_n
        bar = tested & enough("26A") & enough("26B") & (roi[:, ia("26A")] > o.bar_a) & (roi[:, ia("26B")] > o.bar_b)
        both = tested & enough("2526") & enough("2627") & (roi[:, ia("2526")] > 0) & (roi[:, ia("2627")] > 0)
        pos_ = tested & (roi[:, 0] > 0)
        z = np.where(tested, sp[:, 0] / np.sqrt(np.maximum(n[:, 0], 1)), -np.inf)
        ge = np.zeros_like(roi_w)
        k = len(plc)
        P = dict(plc_pos=np.zeros((len(gs), k)), plc_bar=np.zeros((len(gs), k)), plc_both=np.zeros((len(gs), k)),
                 plc_z=np.zeros((len(gs), k)))
        for s, cube in enumerate(plc):
            q = sets(band(cube))
            with np.errstate(invalid="ignore", divide="ignore"):
                r = q / n
            ge += r[:, 0] >= roi[:, 0] - 1e-12
            P["plc_pos"][:, s] = (tested & (r[:, 0] > 0)).sum(1)
            P["plc_bar"][:, s] = (tested & enough("26A") & enough("26B") & (r[:, ia("26A")] > o.bar_a) & (r[:, ia("26B")] > o.bar_b)).sum(1)
            P["plc_both"][:, s] = (tested & enough("2526") & enough("2627") & (r[:, ia("2526")] > 0) & (r[:, ia("2627")] > 0)).sum(1)
            P["plc_z"][:, s] = np.where(tested, q[:, 0] / np.sqrt(np.maximum(n[:, 0], 1)), -np.inf).max(1)
        out = dict(n=n, roi=roi, hit=hit, voids=sv, days=days, avg_mult=avg, roi_w=roi_w, n_eff=neff, tested=tested, bar=bar, both=both,
                   pos=pos_, z=z, placebo_p=(ge + 1) / (k + 1) if k else np.full_like(roi_w, np.nan))
        out.update(P)
        return out

    def _summary(self, gg, R, sn, sp, _):
        o, I, J = self.o, self.I, self.J
        sm = dict(real_pos=int(R["pos"].sum()), real_bar=int(R["bar"].sum()), real_both=int(R["both"].sum()),
                  max_z=float(R["z"].max()))
        extra = dict(plc_pos=float(R["plc_pos"].mean()) if len(R["plc_pos"]) else 0.0,
                     plc_bar=float(R["plc_bar"].mean()) if len(R["plc_bar"]) else 0.0,
                     plc_both=float(R["plc_both"].mean()) if len(R["plc_both"]) else 0.0)
        for k in ("pos", "bar", "both"):
            a = R["plc_" + k]
            sm["plc_" + k + "_mean"] = extra["plc_" + k]
            sm["plc_" + k + "_max"] = float(a.max()) if len(a) else np.nan
            sm["p_" + k + "_count"] = float(((a >= sm["real_" + k]).sum() + 1) / (len(a) + 1)) if len(a) else np.nan
        sm["plc_max_z_mean"] = float(R["plc_z"].mean()) if len(R["plc_z"]) else np.nan
        sm["plc_max_z_q95"] = float(np.quantile(R["plc_z"], .95)) if len(R["plc_z"]) else np.nan
        # walk-forward: choose on segments < k, measure on segment k
        cn = np.zeros((sn.shape[1], o.maxn + 1))
        cp = np.zeros_like(cn)
        np.cumsum(sn[gg], axis=1, out=cn[:, 1:])
        np.cumsum(sp[gg], axis=1, out=cp[:, 1:])
        n_b = cn[:, J + 1] - cn[:, I]
        p_b = cp[:, J + 1] - cp[:, I]
        bn = bp = an = ap = 0.0
        tn, tp = n_b[0].copy(), p_b[0].copy()
        for k in range(1, sn.shape[1]):
            ok = tn >= o.min_n
            if ok.any():
                t = np.where(ok, tp / np.sqrt(np.maximum(tn, 1)), -np.inf)
                b = int(np.argmax(t))
                if tp[b] > 0:                                # nothing positive in training -> no bet
                    bn += n_b[k, b]
                    bp += p_b[k, b]
                win_ = ok & (tp > 0)
                an += n_b[k, win_].sum()
                ap += p_b[k, win_].sum()
            tn += n_b[k]
            tp += p_b[k]
        sm.update(wf_folds=sn.shape[1] - 1, wf_best_n=int(bn), wf_best_roi=bp / bn if bn else np.nan,
                  wf_pos_n=int(an), wf_pos_roi=ap / an if an else np.nan)
        return sm, extra

    def _select(self, R):
        """which qualifying bands become rows. compact: tops at STORE_EDGES + maximal + best; grid: + every top + bands on grid edges;
        all: everything. The packed blob always keeps every band."""
        o, I, J = self.o, self.I, self.J
        ia = ROI_SETS.index
        with np.errstate(invalid="ignore"):
            keep = R["tested"] & ((R["roi"][0] >= o.near) | (R["roi_w"] >= o.near) | R["bar"] | R["both"]
                                  | ((R["n"][ia("2627")] >= o.min_n) & (R["roi"][ia("2627")] >= o.near)))
        idx = np.flatnonzero(keep)
        if not len(idx) or o.band_store == "all":
            return idx
        edge = np.isin(I + 1, STORE_EDGES) & np.isin(J + 1, STORE_EDGES)
        if o.band_store == "grid":
            grid = keep & ((I == 0) | edge)
        else:                                               # compact: tops at the standard depths
            grid = keep & (I == 0) & edge
        # maximal bands (not contained in a wider qualifying band)
        K = np.zeros((o.maxn, o.maxn), bool)
        K[I[idx], J[idx]] = True
        outer = np.maximum.accumulate(np.maximum.accumulate(K[:, ::-1], axis=1), axis=0)[:, ::-1]   # any (i'<=i, j'>=j)
        up = np.zeros_like(K)
        up[1:, :] |= outer[:-1, :]
        up[:, :-1] |= outer[:, 1:]
        grid[idx[~up[I[idx], J[idx]]]] = True
        grid[idx[np.argmax(R["z"][idx])]] = True
        grid[idx[np.nanargmax(R["roi"][0][idx])]] = True
        return np.flatnonzero(grid)

    def _detail(self, legs, pos, R, sel, plc_counts):
        o, I, J, D = self.o, self.I, self.J, self.D
        key = self.d[legs] * o.maxn + pos
        dp = np.bincount(key, weights=self.pnl[legs], minlength=D * o.maxn).reshape(D, o.maxn)
        dn = np.bincount(key, minlength=D * o.maxn).reshape(D, o.maxn).astype(float)
        cp = np.zeros((D, o.maxn + 1))
        cn = np.zeros((D, o.maxn + 1))
        np.cumsum(dp, axis=1, out=cp[:, 1:])
        np.cumsum(dn, axis=1, out=cn[:, 1:])
        t = np.empty(len(sel))
        lo = np.empty(len(sel))
        hi = np.empty(len(sel))
        ex3 = np.empty(len(sel))
        for c0 in range(0, len(sel), 1000):
            s = sel[c0:c0 + 1000]
            p = cp[:, J[s] + 1] - cp[:, I[s]]
            n = cn[:, J[s] + 1] - cn[:, I[s]]
            sl = slice(c0, c0 + len(s))
            _, t[sl] = t_stat(p, n)
            lo[sl], hi[sl] = block_bootstrap_ci(p, n, o.boot_block, o.boot_b, o.seed)
            ex3[sl] = roi_ex_best(p, n, 3)
        # neighbour stability: share of adjacent bands (i or j moved by 1..2) with positive ROI
        grid = np.full((o.maxn + 4, o.maxn + 4), np.nan)
        with np.errstate(invalid="ignore"):
            grid[I[R["tested"]] + 2, J[R["tested"]] + 2] = (R["roi"][0][R["tested"]] > 0).astype(float)
        nb = np.vstack([grid[I[sel] + 2 + a, J[sel] + 2 + b] for a, b in
                        ((-2, 0), (-1, 0), (1, 0), (2, 0), (0, -2), (0, -1), (0, 1), (0, 2))])
        have = np.isfinite(nb).sum(0)
        neigh = np.where(have > 0, np.nansum(nb, axis=0) / np.maximum(have, 1), np.nan)
        out = dict(kind=np.where(I[sel] == 0, "top", "band"), i=I[sel] + 1, j=J[sel] + 1, n=R["n"][0, sel].astype(int),
                   days=R["days"][0, sel].astype(int), voids=R["voids"][0, sel].astype(int), hit=R["hit"][0, sel],
                   avg_mult=R["avg_mult"][sel], roi=R["roi"][0, sel], roi_w=R["roi_w"][sel], n_eff=R["n_eff"][sel])
        for s_i, s in enumerate(ROI_SETS):
            if s != "all":
                out["roi_" + s] = R["roi"][s_i, sel]
                out["n_" + s] = R["n"][s_i, sel].astype(int)
        out.update(bar_pass=R["bar"][sel], pos_both=R["both"][sel], roi_ex3=ex3, boot_lo=lo, boot_hi=hi, neigh_pos=neigh,
                   t=t, p_raw=p_one_sided(t), placebo_p=R["placebo_p"][sel])
        return pd.DataFrame(out)


# ====================================================================================== layering and signals
def day_group_pos(df, score, level="psl"):
    """1-based in-day rank of every leg by score inside its level group (NaN score -> NaN)."""
    gid, _ = group_ids(df, level)
    order, pos = rank_positions(gid, df.d.values, score, tie_hash(df))
    out = np.full(len(df), np.nan)
    out[order] = pos + 1
    return out


def band_mask(df, rank, i=1, j=100, level="psl", prop=None, side=None, line_type=None, mask=None, score=None):
    """boolean leg mask of ranks i..j of `score` (array) or the named registry rank, inside the filtered universe.
    The filters are applied BEFORE ranking."""
    if score is None:
        score = rank_registry(df)[rank]
    keep = np.ones(len(df), bool) if mask is None else np.asarray(mask, bool).copy()
    for col, v in (("prop", prop), ("side", side), ("line_type", line_type)):
        if v is not None and v != ALL:
            keep &= df[col].values == v
    pos = day_group_pos(df, np.where(keep, score, np.nan), level)
    with np.errstate(invalid="ignore"):
        return (pos >= i) & (pos <= j)


def standard_conditions(df, ranks=None, extra_cols=(), rank_tops=(3, 10), quantiles=(0.25, 0.75)):
    """dict name -> boolean array. Fixed natural thresholds, in-day percentiles of numeric columns (no future data),
    categorical flags, and second-rank tops. extra_cols: signal / score columns."""
    C = {}
    def num(x):
        return pd.to_numeric(df[x], errors="coerce").values.astype(float) if x in df.columns else np.full(len(df), np.nan)
    with np.errstate(invalid="ignore"):
        C["home"], C["away"] = num("is_home") == 1, num("is_home") == 0
        C["b2b"], C["not_b2b"] = num("b2b") == 1, num("b2b") == 0
        C["opp_b2b"] = num("opp_b2b") == 1
        C["over"], C["under"] = df.side.values == "O", df.side.values == "U"
        for x, ths in (("rest_days", (2, 3)), ("n_books", (3, 5)), ("gp", (10, 25)), ("min10", (20, 28, 32)), ("total", (220, 230, 240))):
            for th in ths:
                C[f"{x}>={th}"] = num(x) >= th
                C[f"{x}<{th}"] = num(x) < th
        for th in (4, 7, 10):
            C[f"absspread<={th}"] = np.abs(num("spread")) <= th
            C[f"absspread>{th}"] = np.abs(num("spread")) > th
        for x in ("hr5", "hr10", "hr20", "hr_season"):
            for th in (0.6, 0.7, 0.8):
                C[f"{x}>={th}"] = num(x) >= th
            C[f"{x}<0.4"] = num(x) < 0.4
        for th in (0.5, 0.55, 0.6):
            C[f"p_mkt>={th}"] = num("p_mkt") >= th
        C["edge_mkt>0"] = num("p_mkt") * num("dec") > 1
        C["min_up"], C["min_down"] = num("min5") - num("min10") >= 2, num("min5") - num("min10") <= -2
        for x in extra_cols:
            v = num(x)
            if not np.isfinite(v).any():
                continue
            u = v[np.isfinite(v)]
            if len(np.unique(u[:5000])) <= 2:
                C[f"{x}=1"], C[f"{x}=0"] = v == 1, v == 0
                continue
            pct = pd.Series(v).groupby(pd.Series(df.d.values)).rank(pct=True).values
            for q in quantiles:
                if q >= 0.5:
                    C[f"{x}:top{int(round((1 - q) * 100))}%"] = pct > q
                else:
                    C[f"{x}:bot{int(round(q * 100))}%"] = pct <= q
        for name, score in (ranks or {}).items():
            pos = day_group_pos(df, score)
            for k in rank_tops:
                C[f"{name}:top{k}"] = pos <= k
    return {k: v for k, v in C.items() if v.any()}


def layer_search(df, base, conditions, max_k=3, min_n=30, k_placebo=20, seed=7):
    """AND of up to max_k conditions stacked on the base band (boolean leg mask). Returns a frame with n, hit, roi,
    uplift over the base and placebo p of the uplift; attrs hold the placebo distribution of the BEST uplift."""
    idx = np.flatnonzero(base)
    names = list(conditions)
    K = len(names)
    C = np.ascontiguousarray(np.vstack([np.asarray(conditions[k])[idx] for k in names]).astype(np.float32).T)   # legs x K
    y = df.y.values.astype(float)
    dec = df.dec.values.astype(float)
    sh = Shuffler(shuffle_strata(df), seed)
    Y = [y] + [sh(y) for _ in range(k_placebo)]
    W = np.vstack([leg_pnl(v, dec)[idx] for v in Y]).astype(np.float32).T                     # legs x (1+S)
    hit = (y[idx] == 1).astype(np.float32)
    live = (y[idx] >= 0).astype(np.float32)
    E = np.column_stack([np.ones(len(idx), np.float32), live, hit, W])                        # legs x stats
    base_n = len(idx)
    if base_n == 0:
        return pd.DataFrame()
    base_roi = W.sum(0) / base_n
    frames, best = [], np.full(1 + k_placebo, -np.inf)

    def emit(combos, S):                                    # S: combos x stats
        nonlocal best
        ok = S[:, 0] >= min_n
        if not ok.any():
            return
        S, combos = S[ok], [c for c, f in zip(combos, ok) if f]
        up = S[:, 3:] / S[:, :1] - base_roi[None, :]
        best = np.maximum(best, up.max(0))
        frames.append(pd.DataFrame(dict(
            layers=[" & ".join(names[i] for i in c) for c in combos], k=[len(c) for c in combos], n=S[:, 0].astype(int),
            hit=S[:, 2] / np.maximum(S[:, 1], 1), roi=S[:, 3] / S[:, 0], uplift=up[:, 0],
            placebo_p=((up[:, 1:] >= up[:, :1]).sum(1) + 1) / (k_placebo + 1) if k_placebo else np.nan)))

    emit([(i,) for i in range(K)], C.T @ E)
    if max_k >= 2:
        for i in range(K - 1):
            rows = C[:, i] > 0
            if rows.sum() < min_n:
                continue
            Ci, Ei = C[rows][:, i + 1:], E[rows]
            emit([(i, j) for j in range(i + 1, K)], Ci.T @ Ei)
            if max_k >= 3:
                for jj in range(Ci.shape[1] - 1):
                    r2 = Ci[:, jj] > 0
                    if r2.sum() < min_n:
                        continue
                    j = i + 1 + jj
                    emit([(i, j, m) for m in range(j + 1, K)], Ci[r2][:, jj + 1:].T @ Ei[r2])
    out = pd.concat(frames, ignore_index=True).sort_values("uplift", ascending=False).reset_index(drop=True) if frames else pd.DataFrame()
    out.attrs.update(base_n=base_n, base_roi=float(base_roi[0]), best_uplift=float(best[0]),
                     placebo_best_uplift=[float(v) for v in best[1:]],
                     p_best=float(((best[1:] >= best[0]).sum() + 1) / (k_placebo + 1)) if k_placebo else float("nan"))
    return out


# ====================================================================================== slips
class Legs:
    """plain-list view of a prepared frame for fast slip building and grading."""

    def __init__(self, df, app):
        self.app, self.cfg = app, APP_CFG[app]
        self.d = df.d.values.astype(np.int64)
        self.player = df.name_key.astype(str).tolist()
        gm = [None if pd.isna(g) else g for g in df.game_id] if "game_id" in df.columns else [None] * len(df)
        team = [t if isinstance(t, str) else None for t in df.team] if "team" in df.columns else [None] * len(df)
        opp = [t if isinstance(t, str) else None for t in df.opp] if "opp" in df.columns else [None] * len(df)
        self.team = team
        # game key: id, else the two teams, else the player (treated as its own game)
        self.game = [str(g) if g is not None else ("-".join(sorted((t, p))) if t and p else (t or "p:" + n))
                     for g, t, p, n in zip(gm, team, opp, self.player)]
        lt = df.line_type.tolist()
        self.line_type = [x if x in ("goblin", "demon") else "standard" for x in lt]
        self.spread = np.abs(df.spread.values.astype(float)).tolist() if "spread" in df.columns else [float("nan")] * len(df)
        self.prop = df["prop"].tolist()
        self.side = ["more" if s == "O" else "less" for s in df.side]
        self.mult = df.mult.astype(float).tolist()
        self.y = df.y.values.astype(np.int8)
        self.ev = np.nan_to_num(df.p_mkt.values.astype(float) * df.dec.values.astype(float), nan=0.0)


DEFAULT_RULES = dict(one_per_game=None, min_teams=None, max_player_slips=None, max_leg_slips=1, max_game_slips=None,
                     max_shared_players=None, max_slips_day=None, max_avg_spread=None, max_per_team=None)


def app_rules(app, **kw):
    """owner's standing exposure rules for the app, overridable."""
    r = dict(DEFAULT_RULES)
    for k in ("one_per_game", "min_teams", "max_player_slips", "max_shared_players", "max_per_team"):
        r[k] = APP_CFG[app][k]
    r.update(kw)
    if app == "fliff":
        r["one_per_game"] = True                            # same-game cut is not mapped
    return r


class Exposure:
    def __init__(self, L, rules):
        self.L, self.r = L, rules
        self.player, self.leg, self.game, self.slips = {}, {}, {}, []

    def leg_ok(self, i, cur):
        L, r = self.L, self.r
        p = L.player[i]
        if any(L.player[k] == p for k in cur):
            return False
        g = L.game[i]
        if r["one_per_game"] and any(L.game[k] == g for k in cur):
            return False
        if r["max_per_team"]:                                # unknown team cannot be checked, so the leg is not used
            t = L.team[i]
            if t is None or sum(L.team[k] == t for k in cur) >= r["max_per_team"]:
                return False
        if r["max_player_slips"] and self.player.get(p, 0) >= r["max_player_slips"]:
            return False
        if r["max_leg_slips"] and self.leg.get(i, 0) >= r["max_leg_slips"]:
            return False
        if r["max_game_slips"] and self.game.get(g, 0) >= r["max_game_slips"] and not any(L.game[k] == g for k in cur):
            return False
        return True

    def slip_ok(self, cur):
        L, r = self.L, self.r
        if r["min_teams"] and r["min_teams"] > 1:
            teams = [L.team[k] for k in cur]
            if None not in teams and len(set(teams)) < r["min_teams"]:
                return False
        players = {L.player[k] for k in cur}
        if r["max_avg_spread"] is not None:
            sp = [L.spread[k] for k in cur if L.spread[k] == L.spread[k]]
            if sp and sum(sp) / len(sp) > r["max_avg_spread"]:
                return False
        if r["max_shared_players"] is not None and any(len(players & s) > r["max_shared_players"] for s in self.slips):
            return False
        return r["max_slips_day"] is None or len(self.slips) < r["max_slips_day"]

    def add(self, cur):
        L = self.L
        for i in cur:
            self.player[L.player[i]] = self.player.get(L.player[i], 0) + 1
            self.leg[i] = self.leg.get(i, 0) + 1
        for g in {L.game[i] for i in cur}:
            self.game[g] = self.game.get(g, 0) + 1
        self.slips.append({L.player[i] for i in cur})


def _fill(n, order, ex, seed_legs=()):
    """greedy first-fit slip from legs in priority order; last-slot retries satisfy the two-team rule."""
    cur = list(seed_legs)
    for i in order:
        if len(cur) == n:
            break
        if i in cur or not ex.leg_ok(i, cur):
            continue
        cur.append(i)
        if len(cur) == n and not ex.slip_ok(cur):
            cur.pop()
    return cur if len(cur) == n and ex.slip_ok(cur) else None


def _interleave(order, key):
    q = {}
    for i in order:
        q.setdefault(key(i), []).append(i)
    out = []
    for tup in itertools.zip_longest(*q.values()):
        out += [i for i in tup if i is not None]
    return out


COMPOSITIONS = ("chunk", "wheel", "wheel2", "combo", "greedy_ev", "mix_prop", "mix_side", "mix_game", "spread")


def compose_day(L, order, n, comp, rules, combo_extra=2):
    """order: one day's pool in rank order (leg indices). Returns list of slips (lists of leg indices)."""
    ex = Exposure(L, dict(rules))
    out = []
    if comp == "greedy_ev":
        order = sorted(order, key=lambda i: -L.ev[i])
        comp = "chunk"
    elif comp == "mix_prop":
        order = _interleave(order, lambda i: L.prop[i])
        comp = "chunk"
    elif comp == "mix_side":
        order = _interleave(order, lambda i: L.side[i])
        comp = "chunk"
    elif comp == "mix_game":
        order = _interleave(order, lambda i: L.game[i])
        comp = "chunk"
    if comp == "chunk":                                      # top-k chunks, leftovers roll forward
        rest = list(order)
        while len(rest) >= n:
            s = _fill(n, rest, ex)
            if s is None:
                break
            ex.add(s)
            out.append(s)
            used = set(s)
            rest = [i for i in rest if i not in used]
    elif comp == "spread":                                   # disjoint slips dealt like cards: strong legs spread out
        m = len(order) // n
        for k in range(m):
            s = _fill(n, order[k::m], ex)
            if s is not None:
                ex.add(s)
                out.append(s)
    elif comp in ("wheel", "wheel2"):                        # core leg(s) + chunks of the rest
        nc = 1 if comp == "wheel" else 2
        if n <= nc or len(order) < n:
            return out
        core = []
        for i in order:
            if len(core) < nc and ex.leg_ok(i, core):
                core.append(i)
        if len(core) < nc:
            return out
        ex.r.update(max_leg_slips=None, max_player_slips=rules.get("max_player_slips"), max_shared_players=None)
        rest = [i for i in order if i not in core]
        while rest:
            s = _fill(n, rest, ex, core)
            if s is None:
                break
            ex.add(s)
            out.append(s)
            used = set(s) - set(core)
            rest = [i for i in rest if i not in used]
    elif comp == "combo":                                    # round robin over the best n+combo_extra legs, under caps
        ex.r.update(max_leg_slips=None)
        for c in itertools.combinations(order[:n + combo_extra], n):
            cur = []
            for i in c:
                if ex.leg_ok(i, cur):
                    cur.append(i)
            if len(cur) == n and ex.slip_ok(cur):
                ex.add(cur)
                out.append(cur)
    else:
        raise ValueError("unknown composition %s" % comp)
    return out


def pool_by_day(df, mask, score):
    """{day: leg indices best first} for legs under mask."""
    idx = np.flatnonzero(np.asarray(mask, bool) & np.isfinite(score))
    idx = idx[np.lexsort((tie_hash(df)[idx], -score[idx], df.d.values[idx]))]
    d = df.d.values[idx]
    cut = np.flatnonzero(np.r_[True, d[1:] != d[:-1], True]) if len(idx) else []
    return {int(d[a]): idx[a:b].tolist() for a, b in zip(cut[:-1], cut[1:])}


def build_slips(L, pool, n, comp="chunk", rules=None):
    """-> (slip matrix S x n of leg indices, day index of each slip)."""
    rules = rules or app_rules(L.app)
    slips, days = [], []
    for day in sorted(pool):
        for s in compose_day(L, pool[day], n, comp, rules):
            slips.append(s)
            days.append(day)
    return np.array(slips, dtype=np.int64).reshape(len(slips), n), np.array(days, dtype=np.int64)


_PAY = {}


def grade_slips(L, structure, slips, y=None, mode="conservative", opts=None):
    """return multiple of stake for every slip, through research_x2_pricing.slip_payout (identical calls cached)."""
    y = L.y if y is None else y
    yl = y[slips].tolist() if len(slips) else []
    out = np.empty(len(slips))
    lt, mult, side, game = L.line_type, L.mult, L.side, L.game
    res_name = {1: "hit", 0: "miss", -1: "void"}
    okey = tuple(sorted(opts.items())) if opts else None
    for s, (row, res) in enumerate(zip(slips.tolist(), yl)):
        seen = {}
        gk = tuple(seen.setdefault(game[i], len(seen)) for i in row)
        key = (L.app, structure, mode, okey, gk, tuple((lt[i], mult[i], side[i]) for i in row), tuple(res))
        v = _PAY.get(key)
        if v is None:
            legs = [dict(line_type=lt[i], mult=mult[i], side=side[i], game_id=g) for i, g in zip(row, gk)]
            v = slip_payout(L.app, structure, legs, [res_name[r] for r in res], mode, opts)
            if len(_PAY) > 2_000_000:
                _PAY.clear()
            _PAY[key] = v
        out[s] = v
    return out


def daily(days, payout, D):
    """(pnl per day, stake per day) with 1 unit per slip."""
    stk = np.bincount(days, minlength=D).astype(float)
    return np.bincount(days, weights=payout - 1, minlength=D), stk


def strategy_metrics(PNL, STK, day_period, slate_days=None):
    """PNL/STK: days x variants. One dict column per metric."""
    out = {}
    S = STK.sum(0)
    with np.errstate(invalid="ignore", divide="ignore"):
        out["slips"] = S.astype(int)
        out["slips_per_day"] = S / (slate_days or PNL.shape[0])
        out["profit_u"] = PNL.sum(0)
        out["roi"] = out["profit_u"] / S
        for name, ps in PERIOD_SETS.items():
            if name == "all":
                continue
            m = np.isin(day_period, ps)
            out["roi_" + name] = PNL[m].sum(0) / STK[m].sum(0)
            out["slips_" + name] = STK[m].sum(0).astype(int)
    out.update(risk_metrics(PNL, STK))
    out["roi_ex3"] = roi_ex_best(PNL, STK, 3)
    return out


def day_periods(df, D):
    per = np.full(D, -1)
    per[df.d.values] = df.per.values
    return per


def run_slip_grid(df, app, dates, pools, sizes_structs=None, compositions=("chunk",), rules=None, k_placebo=20, opts=None,
                  mode="conservative", keep_slips=False):
    """pools: {name: {day: [leg idx best first]}}. Every pool x composition x (structure, n).
    -> (metrics frame, PNL days x variants, STK, slips per variant if keep_slips)."""
    o = opts or Opts()
    L = Legs(df, app)
    D = len(dates)
    rules = rules or app_rules(app)
    sizes_structs = sizes_structs or APP_CFG[app]["structures"]
    sh = Shuffler(shuffle_strata(df), o.seed)
    ys = [sh(L.y) for _ in range(k_placebo)]
    meta, P, S, plc, kept = [], [], [], [], []
    for pname, pool in pools.items():
        for comp in compositions:
            cache = {}
            for structure, n in sizes_structs:
                if n not in cache:
                    cache[n] = build_slips(L, pool, n, comp, rules)
                slips, days = cache[n]
                if not len(slips):
                    continue
                pay = grade_slips(L, structure, slips, mode=mode)
                pnl, stk = daily(days, pay, D)
                meta.append(dict(pool=pname, composition=comp, structure=structure, n=n))
                P.append(pnl)
                S.append(stk)
                plc.append([float((grade_slips(L, structure, slips, yy, mode) - 1).sum() / len(slips)) for yy in ys])
                if keep_slips:
                    kept.append((slips, days, pay))
    if not meta:
        return pd.DataFrame(), np.zeros((D, 0)), np.zeros((D, 0)), kept
    P, S = np.array(P).T, np.array(S).T
    res = pd.DataFrame(meta)
    per = day_periods(df, D)
    for k, v in strategy_metrics(P, S, per).items():
        res[k] = v
    w = day_weights(dates, df.per.values, df.d.values, o)
    with np.errstate(invalid="ignore", divide="ignore"):
        res["roi_w"] = (w @ P) / (w @ S)
        res["n_eff"] = (w @ S) ** 2 / ((w * w) @ S)
    res["bar_pass"] = (res.roi_26A > o.bar_a) & (res.roi_26B > o.bar_b)
    res["pos_both"] = (res.roi_2526 > 0) & (res.roi_2627 > 0)
    wf = walk_forward_matrix(P, S, dates, o.wf_min_train_days, top_k=10)
    res.attrs["walk_forward"] = {k: wf[k] for k in ("roi", "stake", "folds")}
    _, t = t_stat(P, S)
    res["t"] = t
    res["p_by"] = by_adjust(p_one_sided(t), len(res))
    res["boot_lo"], res["boot_hi"] = block_bootstrap_ci(P, S, o.boot_block, o.boot_b, o.seed)
    if k_placebo:
        a = np.array(plc)                                   # variants x shuffles
        res["placebo_p"] = ((a >= res.roi.values[:, None] - 1e-12).sum(1) + 1) / (k_placebo + 1)
        res["placebo_roi_mean"] = a.mean(1)
        res.attrs["placebo_pass_counts"] = [int((a[:, k] > 0).sum()) for k in range(k_placebo)]
        res.attrs["real_pass_count"] = int((res.roi > 0).sum())
    # neighbour stability: same pool/composition/structure at n-1, n+1
    key = {(r.pool, r.composition, r.structure, r.n): r.roi for r in res.itertuples()}
    res["neigh_pos"] = [np.mean([key[k] > 0 for k in ((r.pool, r.composition, r.structure, r.n - 1), (r.pool, r.composition, r.structure,
                        r.n + 1)) if k in key] or [np.nan]) for r in res.itertuples()]
    return res, P, S, kept


# ====================================================================================== portfolio
def portfolio(members, dates, max_slips_day=30, rules_by_app=None, target_min=6):
    """members: list (priority order) of dicts {name, app, L, slips, days, payout}; `dates` is the common calendar and
    each member's days index into member['dates'] (or the common one). Cross-strategy exposure rules per app are applied:
    a slip breaking them is dropped. Returns dict(metrics, correlation, per-day pnl/stake, dropped)."""
    cal = {d: i for i, d in enumerate(dates)}
    D = len(dates)
    by_day = {}
    for m_i, m in enumerate(members):
        md = m.get("dates", dates)
        for s, (day, pay) in enumerate(zip(m["days"], m["payout"])):
            by_day.setdefault(cal[md[day]], []).append((m_i, s, float(pay)))
    P = np.zeros((D, len(members)))
    S = np.zeros((D, len(members)))
    dropped = 0
    for day, items in by_day.items():
        ex, total = {}, 0
        # round robin over members by priority so one strategy cannot take the whole daily cap
        seq = {}
        for it in items:
            seq.setdefault(it[0], []).append(it)
        for tup in itertools.zip_longest(*[seq[k] for k in sorted(seq)]):
            for it in tup:
                if it is None:
                    continue
                m_i, s, pay = it
                m = members[m_i]
                L, app = m["L"], m["app"]
                if app not in ex:
                    r = (rules_by_app or {}).get(app) or app_rules(app, max_leg_slips=2)
                    ex[app] = (r, {}, [], {})
                r, players, seen, legs = ex[app]
                names = [L.player[i] for i in m["slips"][s]]
                keys = [(L.player[i], L.prop[i], L.side[i]) for i in m["slips"][s]]
                bad = total >= max_slips_day
                bad |= bool(r["max_player_slips"]) and any(players.get(p, 0) >= r["max_player_slips"] for p in names)
                bad |= bool(r["max_leg_slips"]) and any(legs.get(k, 0) >= r["max_leg_slips"] for k in keys)
                bad |= r["max_shared_players"] is not None and any(len(set(names) & q) > r["max_shared_players"] for q in seen)
                if bad:
                    dropped += 1
                    continue
                for p in names:
                    players[p] = players.get(p, 0) + 1
                for k in keys:
                    legs[k] = legs.get(k, 0) + 1
                seen.append(set(names))
                total += 1
                P[day, m_i] += pay - 1
                S[day, m_i] += 1
    pt, st = P.sum(1, keepdims=True), S.sum(1, keepdims=True)
    per = np.full(D, -1)
    seasons = [f"{int(d[:4]) - (int(d[5:7]) < 9)}-{str(int(d[:4]) - (int(d[5:7]) < 9) + 1)[2:]}" for d in dates]
    per, _ = period_of(dates, seasons)
    met = {k: (v[0] if hasattr(v, "__len__") else v) for k, v in strategy_metrics(pt, st, per).items()}
    bet = st[:, 0] > 0
    met["slips_per_bet_day"] = float(st[bet].mean()) if bet.any() else 0.0
    met["days_below_min_slips"] = int((bet & (st[:, 0] < target_min)).sum())
    with np.errstate(invalid="ignore", divide="ignore"):
        corr = np.corrcoef(P[bet].T) if len(members) > 1 and bet.sum() > 2 else np.ones((len(members), len(members)))
    return dict(metrics=met, correlation=pd.DataFrame(corr, index=[m["name"] for m in members], columns=[m["name"] for m in members]),
                pnl=P, stake=S, dropped=dropped)


def greedy_portfolio(PNL, STK, max_slips_day=30, dd_penalty=0.01, max_members=40):
    """forward selection of strategy columns maximising ROI - dd_penalty * max drawdown(units) under the daily slip cap.
    In-sample by construction: wrap it in a walk-forward (select on a day slice, measure on the next)."""
    chosen, P, S, best = [], np.zeros(len(PNL)), np.zeros(len(STK)), -np.inf
    while len(chosen) < max_members:
        cand = [c for c in range(PNL.shape[1]) if c not in chosen]
        if not cand:
            break
        CP, CS = P[:, None] + PNL[:, cand], S[:, None] + STK[:, cand]
        cum = np.cumsum(CP, axis=0)
        dd = (np.maximum(np.maximum.accumulate(cum, axis=0), 0) - cum).max(0)
        with np.errstate(invalid="ignore", divide="ignore"):
            avg = CS.sum(0) / np.maximum((CS > 0).sum(0), 1)
            score = np.where(avg <= max_slips_day, CP.sum(0) / CS.sum(0) - dd_penalty * dd, -np.inf)
        score = np.nan_to_num(score, nan=-np.inf)
        k = int(np.argmax(score))
        if score[k] <= best and (S > 0).any() and S[S > 0].mean() >= 6:
            break
        if not np.isfinite(score[k]):
            break
        best = score[k]
        chosen.append(cand[k])
        P, S = CP[:, k], CS[:, k]
    return chosen


# ====================================================================================== synthetic data
def synthetic(n_legs=300_000, days=165, app="underdog", season="2026-27", seed=1, start=None):
    rng = np.random.default_rng(seed)
    start = start or {"2024-25": "2024-10-22", "2025-26": "2025-10-21", "2026-27": "2026-10-20"}[season]
    dates = (pd.Timestamp(start) + pd.to_timedelta(np.arange(days), "D")).strftime("%Y-%m-%d").values
    d = np.sort(rng.integers(0, days, n_legs))
    props = np.array(["points", "rebounds", "assists", "threes_made", "steals", "blocks", "turnovers", "stocks", "pts_reb", "pts_ast",
                      "reb_ast", "pra"])
    player = rng.integers(0, 450, n_legs)
    lt = rng.choice(["regular", "lower_payout", "higher_payout"], n_legs, p=[.35, .35, .30])
    mult = np.where(lt == "regular", 1.0, np.where(lt == "lower_payout", np.round(rng.uniform(.6, .95, n_legs), 2),
                                                   np.round(rng.uniform(1.06, 2.5, n_legs), 2)))
    if app in ("sleeper", "fliff"):
        mult = np.round(rng.uniform(1.6, 2.1, n_legs), 2)
        lt = np.full(n_legs, "regular")
    base = APP_CFG[app]["base_dec"]
    p = np.clip(0.92 / (base * mult) + rng.normal(0, .03, n_legs), .03, .97)
    won = (rng.random(n_legs) < p).astype(float)
    void = rng.random(n_legs) < .04
    won[void] = np.nan
    gm = rng.integers(0, 8, 450)
    game = np.array([f"{a}_{g}" for a, g in zip(d, gm[player])])
    line = rng.integers(0, 30, n_legs) + 0.5
    df = dict(game_date=dates[d], season=season, app=app, name_key=np.char.add("pl", player.astype(str)), player_id=player,
              prop=props[rng.integers(0, len(props), n_legs)], line=line, side=rng.choice(["O", "U"], n_legs), line_type=lt, mult=mult,
              mult_src="captured", game_id=game, team=np.char.add("T", (player % 30).astype(str)),
              opp=np.char.add("T", ((player + d) % 30).astype(str)), is_home=rng.integers(0, 2, n_legs).astype(bool), mins_to_tip=120.0,
              won=won, void=void, playable=True, p_mkt=np.clip(p + rng.normal(0, .02, n_legs), .02, .98),
              n_books=rng.integers(1, 9, n_legs), min5=rng.normal(26, 6, n_legs), min10=rng.normal(26, 6, n_legs),
              rest_days=rng.integers(1, 5, n_legs), gp=rng.integers(0, 70, n_legs), spread=rng.normal(0, 7, n_legs),
              total=rng.normal(228, 9, n_legs), b2b=rng.random(n_legs) < .2, opp_b2b=rng.random(n_legs) < .2)
    for c in ("hr5", "hr10", "hr20", "hr_season"):
        df[c] = np.clip(p + rng.normal(0, .15, n_legs), 0, 1).round(2)
    for c in BOOK_COLS:
        df[c] = np.where(rng.random(n_legs) < .5, np.clip(p + rng.normal(0, .02, n_legs), .02, .98), np.nan)
    for w in (10, 20):
        df[f"mean{w}"] = line + rng.normal(0, 2, n_legs)
        df[f"sd{w}"] = np.abs(rng.normal(3, 1, n_legs))
    return pd.DataFrame(df)


# ====================================================================================== unit tests
def _toy():
    """two days, one prop/side/type, known outcomes. Scores p_mkt give a known rank order."""
    rows = []
    for day, outs in (("2026-11-01", [1, 1, 0, 0]), ("2026-11-10", [1, 0, None, 1])):
        for k, (p, w) in enumerate(zip([.9, .8, .7, .6], outs)):
            rows.append(dict(game_date=day, season="2026-27", app="underdog", name_key=f"a{k}", prop="points", line=10.5, side="O",
                             line_type="regular", mult=1.0, mult_src="captured", p_mkt=p, won=w, void=w is None, playable=True,
                             mins_to_tip=60, game_id=f"g{k}", team=f"T{k}", opp="X"))
    return pd.DataFrame(rows)


def run_tests():
    def eq(a, b, tol=1e-9):
        assert abs(a - b) < tol, (a, b)

    o = Opts(min_n=1, min_days=1, min_period_n=1, near=-10, k_placebo=5, maxn=5, base_dec=2.0, boot_b=50, band_store="all")
    df, info = prepare_legs(_toy(), "underdog", o)
    assert info["rows_used"] == 8 and info["ungradable"] == 0
    eng = LegBandEngine(df, info["dates"], o)
    bands, summ, blobs, fam = eng.run(rank_registry(df), levels=("psl",))
    b = bands[bands.rank_key == "p_mkt"].set_index(["i", "j"])
    eq(b.loc[(1, 1)].roi, 1.0)                              # top1 hits both days at 2.0
    eq(b.loc[(1, 2)].roi, (1 + 1 + 1 - 1) / 4)
    eq(b.loc[(3, 3)].roi, (-1 + 0) / 2)                     # one miss and one void (stake returned)
    eq(b.loc[(3, 3)].hit, 0.0)
    eq(b.loc[(1, 4)].hit, 4 / 7)
    eq(b.loc[(1, 2)].roi_26A, 1.0)
    eq(b.loc[(1, 2)].roi_26B, 0.0)
    assert b.loc[(1, 2)].n == 4 and b.loc[(1, 2)].days == 2 and b.loc[(1, 1)].kind == "top"
    bl = [x for x in blobs if x["rank_key"] == "p_mkt"][0]
    eq(band_from_pack(bl["blob"], 1, 2)["roi"], 0.5)
    print("ok  known-answer band ROI, voids, periods, packed round trip")

    # slip grading goes through slip_payout
    L = Legs(df, "underdog")
    slips = np.array([[0, 1], [2, 3], [4, 6]])
    pay = grade_slips(L, "standard", slips)
    eq(pay[0], 3.5)
    eq(pay[1], 0.0)
    eq(pay[2], 1.0)                                          # one void in a 2-pick refunds
    for row, v in zip([[0, 1, 2], [4, 5, 7]], grade_slips(L, "flex", np.array([[0, 1, 2], [4, 5, 7]]))):
        legs = [dict(line_type="standard", mult=1.0, side="more", game_id=i) for i in range(3)]
        res = [{1: "hit", 0: "miss", -1: "void"}[int(L.y[i])] for i in row]
        eq(v, slip_payout("underdog", "flex", legs, res))
    print("ok  slip grading equals slip_payout (cache, voids)")

    # composition rules
    pool = pool_by_day(df, np.ones(len(df), bool), df.p_mkt.values)
    s, d = build_slips(L, pool, 2, "chunk", app_rules("underdog"))
    assert s.tolist() == [[0, 1], [2, 3], [4, 5], [6, 7]] and d.tolist() == [0, 0, 1, 1]
    s, d = build_slips(L, pool, 3, "wheel", app_rules("underdog"))
    assert all(0 in x or 4 in x for x in s.tolist()) and len(s) >= 2
    s, d = build_slips(L, pool, 2, "combo", app_rules("underdog", max_shared_players=None, max_player_slips=2))
    cnt = pd.Series(s[d == 0].ravel()).value_counts()
    assert cnt.max() <= 2 and len(s) > 0
    same = df.copy()
    same["game_id"] = "g"
    s, _ = build_slips(Legs(same.assign(app="fliff"), "fliff"), pool, 2, "chunk", app_rules("fliff"))
    assert len(s) == 0                                       # one leg per game
    mates = df.assign(team="T")
    s, _ = build_slips(Legs(mates, "underdog"), pool, 2, "chunk", app_rules("underdog"))
    assert len(s) == 0                                       # Underdog: one player per team
    s, _ = build_slips(Legs(mates, "underdog"), pool, 2, "chunk", app_rules("underdog", max_per_team=None, min_teams=1))
    assert len(s) == 4
    pair = df.assign(team=["A", "A", "B", "C"] * 2)
    for comp in COMPOSITIONS:
        s, _ = build_slips(Legs(pair, "underdog"), pool, 3, comp, app_rules("underdog"))
        assert all(len({pair.team[i] for i in x}) == 3 for x in s.tolist())
    print("ok  compositions and exposure rules")

    # pricing module agrees with the tables confirmed in the apps on 2026-12-23
    def table(app, structure, n):
        legs = [dict(line_type="standard", mult=1.0, side="more", game_id=i) for i in range(n)]
        return [slip_payout(app, structure, legs, ["hit"] * (n - m) + ["miss"] * m) for m in range(3)]

    for n, v in zip(range(2, 7), (3.5, 6.5, 12, 20, 35)):
        eq(table("underdog", "standard", n)[0], v)
    for n, v in {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10, 2.5), 6: (25, 2.6, .25)}.items():
        assert table("underdog", "flex", n)[:len(v)] == list(map(float, v))
    for n, v in zip(range(2, 7), (3, 6, 10, 20, 35)):
        eq(table("betr", "perfect", n)[0], v)
    for n, v in {2: (2, .5), 3: (3, 1), 4: (6, 1.5), 5: (10, 2, .4), 6: (20, 1.5, 1)}.items():
        assert table("betr", "dynamic", n)[:len(v)] == list(map(float, v))
    two = [dict(mult=1.85, game_id=i) for i in range(2)]
    eq(slip_payout("fliff", "max", two, ["hit", "hit"]), 3.42)
    eq(APP_CFG["underdog"]["base_dec"], math.sqrt(3.5), 1e-6)
    eq(1 / APP_CFG["prizepicks"]["base_dec"], 0.5421, 1e-4)
    print("ok  pricing tables and per-leg equivalents")

    # drawdown / drought / streak
    pnl = np.array([[1], [-1], [-1], [0], [.5], [-2], [3], [-1]], float)
    stk = np.ones_like(pnl)
    stk[3] = 0
    r = risk_metrics(pnl, stk)
    eq(r["max_drawdown"][0], 3.5)                            # peak 1.0 -> trough -2.5
    eq(r["longest_drought"][0], 7)                        # under the day-1 peak from day 2 on
    eq(r["longest_losing_streak"][0], 2)
    eq(r["losing_days"][0], 4)
    eq(roi_ex_best(pnl, stk, 2)[0], (-0.5 - 4) / 5)          # total -0.5, best days +3 and +1
    pnl2 = np.array([[-1], [-1], [0], [-1]], float)
    s2 = np.array([[1], [1], [0], [1]], float)
    eq(risk_metrics(pnl2, s2)["longest_losing_streak"][0], 3)  # an off day does not break it
    print("ok  drawdown, drought, losing streak, ex-best-days")

    # placebo preserves marginals inside each stratum
    syn, inf = prepare_legs(synthetic(20000, 60), "underdog", Opts(), trailing=False)
    st = shuffle_strata(syn)
    sh = Shuffler(st, 3)
    ys = sh(syn.y.values)
    a = pd.DataFrame(dict(s=st, y=syn.y.values, z=ys))
    assert (a.groupby("s").y.sum() == a.groupby("s").z.sum()).all()
    assert (a.y.value_counts().sort_index() == a.z.value_counts().sort_index()).all()
    assert (ys != syn.y.values).mean() > 0.01
    print("ok  placebo preserves per-stratum outcome counts")

    # walk-forward has no look-ahead: changing the future does not change earlier choices
    rng = np.random.default_rng(0)
    P = rng.normal(0, 1, (150, 30))
    S = np.ones((150, 30))
    dates = (pd.Timestamp("2026-10-20") + pd.to_timedelta(np.arange(150), "D")).strftime("%Y-%m-%d").values
    w1 = walk_forward_matrix(P, S, dates, 40, 3)
    seg = fold_of_days(dates, 40)
    P2 = P.copy()
    P2[seg >= 2] = rng.normal(5, 1, P2[seg >= 2].shape)
    w2 = walk_forward_matrix(P2, S, dates, 40, 3)
    for k in (0, 1):
        assert w1["picks"][k].tolist() == w2["picks"][k].tolist()
    assert all(seg[i] <= seg[i + 1] for i in range(len(seg) - 1))
    # engine walk-forward: flipping every test-fold outcome leaves the chosen stake size unchanged in fold 1
    syn, inf = prepare_legs(synthetic(30000, 80), "underdog", Opts(), trailing=False)
    o2 = Opts(min_n=10, min_days=5, k_placebo=0, maxn=10, wf_min_train_days=40, boot_b=20)
    s1 = LegBandEngine(syn, inf["dates"], o2).run({"p_mkt": syn.p_mkt.values}, levels=("all",))[1]
    e = LegBandEngine(syn, inf["dates"], o2)
    fold_last = e.seg == e.seg.max()
    flip = fold_last[e.d]
    e.pnl = np.where(flip, -e.pnl, e.pnl)
    s2_ = e.run({"p_mkt": syn.p_mkt.values}, levels=("all",))[1]
    assert s1.wf_best_n.iloc[0] == s2_.wf_best_n.iloc[0]     # selection used only earlier folds
    print("ok  walk-forward uses only earlier data")

    # trailings use only earlier days
    t1, _ = prepare_legs(synthetic(5000, 30), "underdog", Opts())
    raw = synthetic(5000, 30)
    cut = sorted(raw.game_date.unique())[20]
    raw.loc[raw.game_date >= cut, "won"] = 1 - raw.won
    t2, _ = prepare_legs(raw, "underdog", Opts())
    cols = [c for c in t1.columns if c[:3] in ("trh", "trn", "trk")]
    m = t1.game_date <= cut
    assert np.allclose(t1.loc[m, cols].values, t2.loc[m, cols].values, equal_nan=True)
    assert not np.allclose(t1.loc[~m, cols].values, t2.loc[~m, cols].values, equal_nan=True)
    chk = t1[(t1.name_key == t1.name_key.iloc[-1]) & (t1["prop"] == t1["prop"].iloc[-1]) & (t1.side == t1.side.iloc[-1])]
    last = chk.iloc[-1]
    prior = chk[(chk.game_date < last.game_date) & (chk.y >= 0)]
    if len(prior):
        eq(last.trh_leg_all, (prior.y == 1).mean(), 1e-6)
    print("ok  board trailings are as-of")

    # multiplier gates
    g = _toy()
    g.loc[0, "mult_src"], g.loc[1, "mult_src"], g.loc[2, "line_type"] = "default", "modelled", "promo"
    g.loc[1, "mult"], g.loc[1, "mult_model"] = np.nan, 0.8
    assert prepare_legs(g, "underdog", Opts())[1]["rows_used"] == 5
    assert prepare_legs(g, "underdog", Opts(include_modelled=True))[1]["rows_used"] == 6
    g.loc[3, "mult_src"] = "price_derived"
    assert prepare_legs(g, "underdog", Opts())[1]["rows_used"] == 4
    assert prepare_legs(g, "underdog", Opts(include_modelled=True))[1]["rows_used"] == 6
    b = _toy().assign(app="betr", mult=np.nan, mult_src="missing")
    b.loc[0, "line_type"] = "alternate"
    bf = prepare_legs(b, "betr", Opts())[0]
    assert len(bf) == 7 and (bf.mult == 1).all()
    for other in ("fliff_sb", "pick6"):
        try:
            prepare_legs(_toy(), other, Opts())
            raise AssertionError(other)
        except ValueError:
            pass
    print("ok  default / missing / modelled / price_derived / promo gates, Betr without multiplier, excluded apps")

    # multiplicity and bootstrap
    q = by_adjust(np.array([0.001, 0.5]), 100)
    assert q[0] > 0.001 and q[1] == 1
    assert 2.4 < expected_max_null_t(100) < 2.6
    lo, hi = block_bootstrap_ci(np.ones((50, 1)) * .2, np.ones((50, 1)), 7, 100)
    eq(lo[0], .2, 1e-6)
    eq(hi[0], .2, 1e-6)
    print("ok  BY adjustment, expected max of nulls, block bootstrap")

    # layering: matrix result equals brute force
    syn, inf = prepare_legs(synthetic(8000, 40), "underdog", Opts(), trailing=False)
    base = syn.side.values == "U"
    conds = {k: v for k, v in list(standard_conditions(syn).items())[:12]}
    res = layer_search(syn, base, conds, 3, 20, 5)
    pnl = leg_pnl(syn.y.values, syn.dec.values)
    for row in res.sample(25, random_state=1).itertuples():
        m = base.copy()
        for c in row.layers.split(" & "):
            m &= conds[c]
        assert m.sum() == row.n
        eq(row.roi, pnl[m].mean(), 1e-4)
    print("ok  layer search matches brute force")

    # slip grid + portfolio
    R = rank_registry(syn)
    pools = {"mkt": pool_by_day(syn, band_mask(syn, None, 1, 8, "all", score=R["p_mkt"]), R["p_mkt"]),
             "edge": pool_by_day(syn, band_mask(syn, None, 1, 8, "all", score=R["edge_mkt"]), R["edge_mkt"])}
    res, P, S, kept = run_slip_grid(syn, "underdog", inf["dates"], pools, compositions=("chunk",), k_placebo=3,
                                    opts=Opts(boot_b=20), keep_slips=True)
    assert len(res) == 12 and np.allclose(res.profit_u.values, P.sum(0))
    L = Legs(syn, "underdog")
    mem = [dict(name=f"s{k}", app="underdog", L=L, slips=kept[k][0], days=kept[k][1], payout=kept[k][2]) for k in (0, 6)]
    pf = portfolio(mem, inf["dates"], max_slips_day=5)
    assert pf["stake"].sum(1).max() <= 5 and pf["correlation"].shape == (2, 2)
    assert len(greedy_portfolio(P, S, 30)) >= 1
    assert "walk_forward" in res.attrs and {"roi_w", "bar_pass", "pos_both"} <= set(res.columns)
    s_, _ = build_slips(L, pools["mkt"], 3, "chunk", app_rules("underdog", max_avg_spread=8))
    assert all(np.mean([L.spread[i] for i in x]) <= 8 for x in s_.tolist()) and len(s_) > 0
    dup = _toy()
    dup["name_key"] = ["a", "a", "b", "c"] * 2               # two lines of one player
    d2, i2 = prepare_legs(dup.assign(line=np.arange(8) + .5), "underdog", o)
    b2 = LegBandEngine(d2, i2["dates"], Opts(one_line_per_player=True, **{k: v for k, v in o.items() if k != "one_line_per_player"
                       and v != Opts.DEFAULTS[k]})).run({"p_mkt": d2.p_mkt.values}, levels=("psl",))[0]
    assert b2.set_index(["i", "j"]).loc[(1, 3)].n == 6
    print("ok  slip grid, gates and portfolio")
    print("X2 engine: all unit tests passed")


def bench(n_legs=300_000, days=165):
    t = time.time
    t0 = t()
    raw = synthetic(n_legs, days)
    print(f"synthetic {n_legs:,} legs, {days} days: {t() - t0:.1f}s")
    t0 = t()
    df, info = prepare_legs(raw, "underdog", Opts())
    print(f"prepare_legs incl. board trailings: {t() - t0:.1f}s ({len(df):,} legs)")
    t0 = t()
    R = rank_registry(df)
    print(f"rank registry: {len(R)} quantities, {t() - t0:.1f}s")
    o = Opts()
    t0 = t()
    eng = LegBandEngine(df, info["dates"], o)
    print(f"engine init ({o.k_placebo} placebo shuffles): {t() - t0:.1f}s")
    some = dict(list(R.items())[:12])
    for level in ("psl", "sl", "l", "all"):
        t0 = t()
        bands, summ, blobs, fam = eng.run(some, levels=(level,))
        dt = (t() - t0) / len(some)
        print(f"level {level}: {dt:.2f}s per rank, {fam / len(some):,.0f} bands tested per rank, {len(bands) / len(some):.0f} rows kept per "
              f"rank -> {dt * len(R) / 60:.1f} min and {fam / len(some) * len(R) / 1e6:.0f}M bands for all {len(R)} ranks")
    base = band_mask(df, None, 1, 20, "psl", score=R["p_mkt"])
    conds = standard_conditions(df)
    t0 = t()
    res = layer_search(df, base, conds, 3, 30, 20)
    print(f"layer search: {len(conds)} conditions, {len(res):,} combos on {int(base.sum()):,} legs: {t() - t0:.1f}s")
    pools = {f"top{k}": pool_by_day(df, band_mask(df, None, 1, k, "all", score=R["p_mkt"]), R["p_mkt"]) for k in (6, 12, 24, 40)}
    t0 = t()
    res, P, S, _ = run_slip_grid(df, "underdog", info["dates"], pools, compositions=COMPOSITIONS, k_placebo=0, opts=Opts(boot_b=200))
    dt = t() - t0
    print(f"slip grid: {len(res)} strategies, {int(res.slips.sum()):,} slips: {dt:.1f}s -> {dt / len(res) * 1000:.0f} ms per strategy "
          f"(K=20 placebo adds roughly x{_placebo_factor(df, info, pools):.1f})")


def _placebo_factor(df, info, pools):
    one = dict(list(pools.items())[:1])
    t0 = time.time()
    run_slip_grid(df, "underdog", info["dates"], one, k_placebo=0, opts=Opts(boot_b=20))
    a = time.time() - t0
    t0 = time.time()
    run_slip_grid(df, "underdog", info["dates"], one, k_placebo=20, opts=Opts(boot_b=20))
    return (time.time() - t0) / a


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "bench":
        bench(*(int(x) for x in sys.argv[2:]))
    else:
        run_tests()
