#!/usr/bin/env python3
"""
X2 Phase 4 driver (research only): election study. From Phase 3 (x2_slips_daily + slips) it selects portfolios across apps for every
daily slip budget, walk-forward by month, under drawdown / losing-streak / drought limits, correlation and exposure caps, with
EB shrinkage, the Benjamini-Yekutieli adjustment over the whole family and season weights fitted on leg log loss.
Writes ONLY nba_research.x2_portfolios (rows of this TAG are replaced), and only when WRITE=1.

Run: workflow nba-research-run.yml, script=research_x2_phase4_portfolio.py, env="APPS=prizepicks,underdog,sleeper,fliff,betr WRITE=1".
All env options: nba/research/X2_ENGINE_SPEC_P2.md.
"""
import json
import math
import os
import re
import warnings
import zlib

import numpy as np
import pandas as pd

import research_x2_engine as E
import research_x2_engine_ext as X
import research_x2_phase1 as P1

ENV = os.environ
log = P1.log

DEFAULTS = dict(budgets=tuple(range(6, 31)), max_budget=60, beyond_step=2, hold_tol=0.02, min_train_days=40, min_train_slips=30, min_train_bet_days=10,
                by_q=1.0, shortlist=400, tries=12, max_members=60, corr_max=0.6, maxdd_per_slip=2.0, max_streak=7, max_drought=30,
                half_life=180.0, season_factor=0.5, weights=None,
                caps=dict(player=3, game=8, leg=2, prop_share=0.6, dir_share=0.75))


# ====================================================================================== loading
def decode(strategies, daily, sets, legs, app):
    """one app's Phase 3 frames -> dict(meta=frame, slips=[per strategy (day ordinals, payouts, [leg tuples per slip])])."""
    table = []
    for part in legs.sort_values("part").blob:
        table += json.loads(zlib.decompress(bytes(part)))
    info = [(p, g, prop, side, line) for p, g, prop, side, line, _ in table]
    blob_of = dict(zip(sets.set_id, sets.blob))
    meta = strategies.drop_duplicates("strategy_id").set_index("strategy_id")
    rows, slips, cache = [], [], {}
    for r in daily.itertuples(index=False):
        if r.set_id not in cache:
            z = X.unpack(blob_of[r.set_id])
            cut = np.r_[0, np.cumsum(z["size"].astype(np.int64))]
            flat = z["legs"].tolist()
            cache[r.set_id] = (z["day"], [tuple(info[i] for i in flat[a:b]) for a, b in zip(cut[:-1], cut[1:])])
        day, lg = cache[r.set_id]
        pay = X.unpack(r.blob)["pay"].astype(float)
        m = meta.loc[r.strategy_id]
        if app == "underdog" and m.structure == "standard" and int(m.n) >= 4:     # weighed in Phase 3, not owner-approved to play
            continue
        rows.append(dict(app=app, strategy_id=r.strategy_id, set_id=r.set_id, pool=m.pool, composition=m.composition,
                         structure=m.structure, n=int(m.n), preferred=bool(m.preferred),
                         note=str(getattr(m, "grading_note", "") or "")))
        slips.append((day, pay, lg))
    return dict(meta=pd.DataFrame(rows), slips=slips)


def combine(parts):
    return dict(meta=pd.concat([p["meta"] for p in parts], ignore_index=True), slips=[s for p in parts for s in p["slips"]])


def calendar_of(strat):
    days = np.unique(np.concatenate([s[0] for s in strat["slips"]]))
    return days.astype("datetime64[D]").astype(str), days


def day_matrix(strat, ordinals):
    D, V = len(ordinals), len(strat["slips"])
    P, S = np.zeros((D, V), np.float32), np.zeros((D, V), np.float32)
    idx = []
    for v, (day, pay, _) in enumerate(strat["slips"]):
        d = np.searchsorted(ordinals, day)
        P[:, v] = np.bincount(d, weights=pay - 1, minlength=D)
        S[:, v] = np.bincount(d, minlength=D)
        by = {}
        for k, x in enumerate(d.tolist()):
            by.setdefault(x, []).append(k)
        idx.append(by)
    return P, S, idx


# ====================================================================================== exposure caps across the portfolio
def cap_limits(caps, budget):
    """caps -> absolute per-day limits (slips containing the thing); None / missing = no cap."""
    return dict(daily=budget, player=caps.get("player"), game=caps.get("game"), leg=caps.get("leg"),
                prop=math.ceil(caps["prop_share"] * budget) if caps.get("prop_share") else None,
                dir=math.ceil(caps["dir_share"] * budget) if caps.get("dir_share") else None)


def slip_keys(app, legs, game_day):
    """the things one slip exposes the portfolio to."""
    keys = set()
    over = 0
    for player, game, prop, side, line in legs:
        keys |= {("player", player), ("game", game), ("leg", player, prop, side, line), ("prop", prop)}
        over += 1 if side == "more" else -1
    if over:
        keys.add(("dir", "more" if over > 0 else "less"))
    return keys


class Book:
    """per-day exposure state of one portfolio."""

    def __init__(self, limits):
        self.lim, self.days = limits, {}

    def add(self, day, legs, app, commit=True, state=None):
        st = state if state is not None else self.days.setdefault(day, {})
        if self.lim["daily"] is not None and st.get("n", 0) >= self.lim["daily"]:
            return False
        keys = slip_keys(app, legs, day)
        for k in keys:
            lim = self.lim.get(k[0])
            if lim is not None and st.get(k, 0) >= lim:
                return False
        if commit:
            st["n"] = st.get("n", 0) + 1
            for k in keys:
                st[k] = st.get(k, 0) + 1
        return True

    def take(self, strat, idx, v, days, commit=True):
        """slips of strategy v on `days` that pass the caps -> (pnl per calendar day, slips per day) dicts."""
        _, pay, legs = strat["slips"][v]
        app = strat["meta"].app.iat[v]
        pnl, cnt = {}, {}
        for d in days:
            ks = idx[v].get(d)
            if not ks:
                continue
            st = self.days.setdefault(d, {}) if commit else dict(self.days.get(d, {}))
            for k in ks:
                if self.add(d, legs[k], app, state=st):
                    pnl[d] = pnl.get(d, 0.0) + pay[k] - 1
                    cnt[d] = cnt.get(d, 0) + 1
        return pnl, cnt


def _arr(dct, D):
    a = np.zeros(D)
    for k, v in dct.items():
        a[k] = v
    return a


def limits_violation(pnl, stk, budget, o):
    """0 when the portfolio meets every risk limit on these days, else the sum of relative excesses."""
    if not stk.sum():
        return 0.0
    r = E.risk_metrics(pnl[:, None], stk[:, None])
    v = max(0, r["max_drawdown"][0] / (o["maxdd_per_slip"] * budget) - 1) if o["maxdd_per_slip"] else 0
    v += max(0, r["longest_losing_streak"][0] / o["max_streak"] - 1) if o["max_streak"] else 0
    v += max(0, r["longest_drought"][0] / o["max_drought"] - 1) if o["max_drought"] else 0
    return float(v)


# ====================================================================================== selection
def eligible(P, S, w, o):
    """training matrices -> (candidate indices best first, frame of roi_w / shrunk / q per strategy, shrink factor)."""
    V = P.shape[1]
    tot = S.sum(0)
    active = (tot >= o["min_train_slips"]) & ((S > 0).sum(0) >= o["min_train_bet_days"])
    roi_w, shr, q = np.full(V, np.nan), np.zeros(V), np.ones(V)
    factor = 0.0
    if active.any():
        with np.errstate(invalid="ignore", divide="ignore"):
            roi_w = (w @ P) / (w @ S)
        _, t = E.t_stat(P.astype(float), S.astype(float))
        factor = X.shrink_factor(t[active])
        shr = np.where(active, factor * np.nan_to_num(roi_w), 0.0)
        q = np.where(active, E.by_adjust(E.p_one_sided(t), V), 1.0)
    ok = np.flatnonzero(active & (shr > 0) & (q <= o["by_q"]))
    score = shr[ok] * np.sqrt(tot[ok])
    return ok[np.argsort(-score, kind="stable")], pd.DataFrame(dict(roi_w=roi_w, shrunk=shr, q=q, slips=tot)), factor


def select_members(strat, idx, P, S, train, w, order, budget, o, caps=None):
    """greedy: add the strategy that keeps the weighted ROI of the capped portfolio highest (limit violations first), until the
    daily budget is filled. train: indices of training days. -> (member indices in priority order, violation)."""
    D = P.shape[0]
    lim = cap_limits(o["caps"] if caps is None else caps, budget)
    book = Book(lim)
    chosen, pnl, stk = [], np.zeros(D), np.zeros(D)
    meta = strat["meta"]
    seen_sets, viol = set(), 0.0
    cand = [v for v in order[: o["shortlist"]]]
    days = train.tolist()
    Pt = P[np.ix_(train, cand)].astype(float)
    with np.errstate(invalid="ignore", divide="ignore"):
        Z = Pt - Pt.mean(0)
        nz = np.sqrt((Z * Z).sum(0))
        Z = np.where(nz > 0, Z / nz, 0)
    pos = {v: k for k, v in enumerate(cand)}
    blocked = set()
    while len(chosen) < o["max_members"] and cand:
        if stk[train].mean() >= 0.95 * budget:
            break
        left = [v for v in cand if v not in chosen and v not in blocked and (meta.app.iat[v], meta.set_id.iat[v]) not in seen_sets]
        if not left:
            break
        cp = (w[train] @ (pnl[train, None] + P[np.ix_(train, left)]))
        cs = (w[train] @ (stk[train, None] + S[np.ix_(train, left)]))
        with np.errstate(invalid="ignore", divide="ignore"):
            pre = np.nan_to_num(cp / cs, nan=-np.inf)
        best = None
        for k in np.argsort(-pre, kind="stable")[: o["tries"]]:
            v = left[k]
            p, c = book.take(strat, idx, v, days, commit=False)
            add_n = sum(c.values()) / len(train)
            if add_n < 0.02:
                blocked.add(v)
                continue
            np_, ns = pnl + _arr(p, D), stk + _arr(c, D)
            roi = float(w[train] @ np_[train] / (w[train] @ ns[train]))
            key = (limits_violation(np_[train], ns[train], budget, o), -roi)
            if best is None or key < best[0]:
                best = (key, v, p, c, roi)
        if best is None:
            continue
        (viol, _), v, p, c, roi = best
        if roi <= 0:
            break
        book.take(strat, idx, v, days)
        pnl += _arr(p, D)
        stk += _arr(c, D)
        chosen.append(v)
        seen_sets.add((meta.app.iat[v], meta.set_id.iat[v]))
        if o["corr_max"] < 1:
            corr = Z.T @ Z[:, pos[v]]
            blocked |= {u for u, k in pos.items() if corr[k] > o["corr_max"] and u != v}
    return chosen, viol


def apply_members(strat, idx, members, days, budget, caps):
    """run the chosen members through the caps on `days` -> (pnl, slips per calendar day, per member per day)."""
    book = Book(cap_limits(caps, budget))
    out = []
    for v in members:
        out.append(book.take(strat, idx, v, days))
    return out


def day_periods_of(dates):
    seasons = [f"{int(d[:4]) - (int(d[5:7]) < 9)}-{str(int(d[:4]) - (int(d[5:7]) < 9) + 1)[2:]}" for d in dates]
    return E.period_of(dates, seasons)[0]


def run_budget(strat, idx, P, S, dates, folds, prep, budget, o):
    """walk-forward portfolio for one daily budget: members chosen on earlier days, measured on each fold."""
    D = len(dates)
    cap_names = [k for k, v in o["caps"].items() if v]
    variants = ["all"] + ["no_" + k for k in cap_names]
    acc = {k: (np.zeros(D), np.zeros(D)) for k in variants}
    app_p, app_s = {}, {}
    test_any = np.zeros(D, bool)
    members, picked, viols, last_corr = [], 0, [], (np.nan, np.nan)
    for f, (train, w, order) in zip(folds, prep):
        _, te = X.fold_days(dates, f)
        test_any |= te
        days = np.flatnonzero(te).tolist()
        members, viol = select_members(strat, idx, P, S, train, w, order, budget, o)
        viols.append(viol)
        picked += len(members)
        for name in variants:
            caps = dict(o["caps"])
            if name != "all":
                caps[name[3:]] = None
            took = apply_members(strat, idx, members, days, budget, caps)
            for v, (p, c) in zip(members, took):
                acc[name][0][:] += _arr(p, D)
                acc[name][1][:] += _arr(c, D)
                if name == "all":
                    app = strat["meta"].app.iat[v]
                    app_p[app] = app_p.get(app, 0.0) + sum(p.values())
                    app_s[app] = app_s.get(app, 0) + sum(c.values())
        if len(members) > 1:
            M = P[np.ix_(train, members)].astype(float)
            M = M[:, M.std(0) > 0]
            if M.shape[1] > 1:
                cm = np.corrcoef(M.T)
                off = cm[~np.eye(len(cm), dtype=bool)]
                last_corr = (float(off.mean()), float(off.max()))
    pnl, stk = acc["all"]
    dp = day_periods_of(dates)
    m = X.period_metrics(pnl[test_any, None], stk[test_any, None], dp[test_any]).iloc[0].to_dict()
    effects = {}
    for name in variants[1:]:
        p, s = acc[name][0][test_any], acc[name][1][test_any]
        r = E.risk_metrics(p[:, None], s[:, None])
        effects[name[3:]] = dict(d_roi=round(float(p.sum() / s.sum() - pnl[test_any].sum() / max(stk[test_any].sum(), 1)), 4)
                                 if s.sum() else 0.0, d_slips=int(s.sum() - stk[test_any].sum()),
                                 d_maxdd=round(float(r["max_drawdown"][0] - m.get("maxdd", 0)), 2))
    bet = stk[test_any]
    ms = strat["meta"].iloc[members] if members else strat["meta"].iloc[:0]
    lo, hi = E.block_bootstrap_ci(pnl[test_any, None], stk[test_any, None], 7, 1000) if bet.sum() else ([np.nan], [np.nan])
    row = dict(budget=budget, folds=len(folds), test_from=folds[0]["test_from"], test_to=folds[-1]["test_to"], **m)
    row.update(boot_lo=float(lo[0]), boot_hi=float(hi[0]), members_avg=picked / len(folds), limits_violation_train=float(np.mean(viols)),
               meets_limits=bool(bet.sum() and limits_violation(pnl[test_any], bet, budget, o) == 0),
               corr_mean=last_corr[0], corr_max=last_corr[1], preferred_share=float(ms.preferred.mean()) if len(ms) else np.nan,
               per_app=json.dumps({a: dict(slips=int(app_s[a]), profit=round(float(app_p[a]), 2)) for a in sorted(app_s)}),
               cap_effects=json.dumps(effects),
               members=json.dumps([[r.app, r.strategy_id, r.pool, r.composition, r.structure, r.n] for r in ms.itertuples()]))
    return row


def run_portfolio(strat, opts=None, progress=None):
    """-> frame, one row per budget. Budgets past the base list are added while ROI holds."""
    o = dict(DEFAULTS, **(opts or {}))
    dates, ordinals = calendar_of(strat)
    P, S, idx = day_matrix(strat, ordinals)
    folds = X.month_folds(dates, o["min_train_days"])
    if not folds:
        raise ValueError("calendar too short for a walk-forward (%d days)" % len(dates))
    prep = []
    for f in folds:
        train_mask, _ = X.fold_days(dates, f)
        train = np.flatnonzero(train_mask)
        h, s = (o["weights"] or {}).get(f["fold"], (o["half_life"], o["season_factor"]))
        w = X.day_weight(dates, f["test_from"], h, s)
        order, stats, factor = eligible(P[train], S[train], w[train], o)
        if progress:
            progress(f"fold {f['fold']}: {len(order)} eligible of {P.shape[1]} (shrink factor {factor:.2f}, h={h}, s={s})")
        prep.append((train, w, order))
    rows = []
    for b in o["budgets"]:
        rows.append(run_budget(strat, idx, P, S, dates, folds, prep, b, o))
        if progress:
            r = rows[-1]
            progress(f"budget {b}: slips/day {r['spd']:.1f} ROI {r['roi']:+.3f} maxdd {r.get('maxdd', float('nan')):.1f}")
    top = rows[-1]["roi"] if rows else np.nan
    b = max(o["budgets"])
    while b + o["beyond_step"] <= o["max_budget"] and top == top and top > 0:
        b += o["beyond_step"]
        r = run_budget(strat, idx, P, S, dates, folds, prep, b, o)
        if not (r["roi"] >= top - o["hold_tol"]) or r["spd"] <= rows[-1]["spd"] + 0.25:
            break
        rows.append(r)
    out = pd.DataFrame(rows)
    out["weights"] = json.dumps({f["fold"]: (o["weights"] or {}).get(f["fold"], (o["half_life"], o["season_factor"])) for f in folds})
    out["family"] = P.shape[1]
    notes = sorted({x for x in strat["meta"].get("note", pd.Series(dtype=str)) if x})
    out["grading_note"] = " | ".join(notes)
    return out


# ====================================================================================== driver
def inline_app(conn, app):
    """SOURCE=inline (smoke tests): run phases 2 and 3 in this process for one app, store nothing."""
    import research_x2_phase2_layers as P2
    import research_x2_phase3_slips as P3
    ctx = P2.prepare_context(conn, app, P1.options())
    names, M = P2.load_signal_matrix(conn, ctx)
    o2 = P2.options_from_env()
    folds = X.month_folds(ctx.dates, int(ENV.get("WF_TRAIN_DAYS", 40)))
    specs = X.select_bases_recompute(ctx, folds, o2["levels"], None, o2["min_n"], o2["min_days"], o2["maxn"], o2["per_group"],
                                     o2["max_slots"])
    if not specs:
        log(f"{app}: no walk-forward base bands")
        return None
    res = P3.run_slips(ctx, names, M, P2.run_layers(ctx, names, M, specs, folds, o2), app, dict(P3.options_from_env(), random_seeds=0), progress=log)
    if not len(res["strategies"]):
        return None
    return decode(res["strategies"], res["daily"], res["sets"], res["legs"], app)


def options_from_env():
    o = dict(DEFAULTS, caps=dict(DEFAULTS["caps"]))
    if ENV.get("BUDGETS"):
        o["budgets"] = tuple(int(x) for x in ENV["BUDGETS"].split(","))
    for env, key in (("MAX_BUDGET", "max_budget"), ("MIN_TRAIN_DAYS", "min_train_days"), ("MIN_TRAIN_SLIPS", "min_train_slips"),
                     ("MIN_TRAIN_BET_DAYS", "min_train_bet_days"), ("SHORTLIST", "shortlist"), ("TRIES", "tries"), ("MAX_MEMBERS", "max_members"), ("MAX_STREAK", "max_streak"),
                     ("MAX_DROUGHT", "max_drought")):
        if ENV.get(env):
            o[key] = int(ENV[env])
    for env, key in (("BY_Q", "by_q"), ("CORR_MAX", "corr_max"), ("MAXDD_PER_SLIP", "maxdd_per_slip"), ("HALF_LIFE", "half_life"),
                     ("SEASON_FACTOR", "season_factor"), ("HOLD_TOL", "hold_tol")):
        if ENV.get(env):
            o[key] = float(ENV[env])
    for env, key in (("CAP_PLAYER", "player"), ("CAP_GAME", "game"), ("CAP_LEG", "leg")):
        if ENV.get(env):
            o["caps"][key] = int(ENV[env]) or None
    for env, key in (("CAP_PROP_SHARE", "prop_share"), ("CAP_DIR_SHARE", "dir_share")):
        if ENV.get(env):
            o["caps"][key] = float(ENV[env]) or None
    return o


def load_app(conn, app, tag):
    frames = []
    for table in ("x2_slips_strategies", "x2_slips_daily", "x2_slips_sets", "x2_slips_legs"):
        if not P1.columns_of(conn, "nba_research." + table):
            raise SystemExit(f"nba_research.{table} does not exist: run Phase 3 with WRITE=1 first")
        cols = "strategy_id, pool, composition, structure, n, preferred, grading_note" if table == "x2_slips_strategies" else "*"
        cur = conn.execute(f"SELECT {cols} FROM nba_research.{table} WHERE app=%s AND tag=%s", (app, tag))
        frames.append(pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description]))
    if not len(frames[1]):
        log(f"{app}: no Phase 3 rows for tag {tag}")
        return None
    return decode(*frames, app)


def fit_season_weights(conn, strat, o):
    """h and s per fold, fitted on leg log loss of WEIGHT_APP's leg table (only days before the fold)."""
    app = ENV.get("WEIGHT_APP", "underdog")
    if app not in E.APP_CFG:
        raise SystemExit("bad WEIGHT_APP")
    opts = E.Opts(include_default=True, include_modelled=False)     # outcomes and p_mkt only: multiplier source is irrelevant here
    raw = P1.load_legs(conn, app, {})
    df, info = E.prepare_legs(raw, app, opts, trailing=False)
    dates, _ = calendar_of(strat)
    folds = X.month_folds(dates, o["min_train_days"])
    res, _ = X.fit_weights(df, info["dates"], folds)
    for r in res:
        log(f"season weights {r['fold']}: h={r['h']} s={r['s']} log loss {r['loss']:.5f}")
    return {r["fold"]: (r["h"], r["s"]) for r in res}


def main():
    import psycopg
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    apps = [a.strip() for a in ENV.get("APPS", "prizepicks,underdog,sleeper,fliff,betr").split(",") if a.strip()]
    if any(a not in E.APP_CFG for a in apps):
        raise SystemExit(f"APPS must be among {list(E.APP_CFG)}")
    tag, in_tag, o = ENV.get("TAG", "p4"), ENV.get("SLIPS_TAG", "p3"), options_from_env()
    if not all(re.fullmatch(r"[A-Za-z0-9_-]+", t) for t in (tag, in_tag)):
        raise SystemExit("bad TAG")
    conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    inline = ENV.get("SOURCE", "table") == "inline"
    if inline and P1.flag("WRITE", False):
        raise SystemExit("SOURCE=inline is for smoke tests: WRITE=0 only")
    parts = [p for p in (inline_app(conn, a) if inline else load_app(conn, a, in_tag) for a in apps) if p]
    if not parts:
        raise SystemExit("nothing to select from")
    strat = combine(parts)
    log(f"{len(strat['meta']):,} strategies from {strat['meta'].app.value_counts().to_dict()}")
    if ENV.get("WEIGHTS", "fit") == "fit":
        o["weights"] = fit_season_weights(conn, strat, o)
    out = run_portfolio(strat, o, progress=log)
    pd.set_option("display.width", 250)
    print(out[["budget", "spd", "slips", "roi", "roi_2526", "roi_26A", "roi_26B", "maxdd", "streak", "drought", "losing_share",
               "roi_ex3", "boot_lo", "meets_limits"]].round(3).to_string(index=False), flush=True)
    if P1.flag("WRITE", False):
        frame = out.copy()
        frame.insert(0, "app", "portfolio")
        frame.insert(0, "tag", tag)
        X.write_table(conn, "x2_portfolios", frame, "portfolio", tag, log)
    else:
        log("dry run (WRITE=1 to store)")
    log("DONE")


# ====================================================================================== unit tests
def run_tests():
    lg = lambda p, g="g1", prop="points", side="more": (p, g, prop, side, 10.5)
    b = Book(cap_limits(dict(player=1, game=2, leg=None, prop_share=None, dir_share=0.5), 4))
    assert b.add(0, (lg("a"), lg("b", "g2")), "underdog")
    assert not b.add(0, (lg("a"), lg("c", "g3")), "underdog")                    # player cap
    assert b.add(0, (lg("c", "g1"), lg("d", "g3", side="less")), "underdog")      # mixed slip has no direction
    assert not b.add(0, (lg("e", "g1"), lg("f", "g4")), "underdog")               # game cap
    assert b.add(0, (lg("e", "g5"), lg("f", "g4")), "underdog")
    assert not b.add(0, (lg("h", "g6"), lg("i", "g7")), "underdog")               # direction: 2 of 4 already "more"
    assert b.add(0, (lg("h", "g6", side="less"), lg("i", "g7", side="less")), "underdog")
    assert not b.add(0, (lg("j", "g8", side="less"), lg("k", "g9")), "underdog")  # daily budget 4
    print("ok  portfolio exposure caps (known answers)")

    pnl, stk = np.array([1.0, -1, -1, -1, 2]), np.ones(5)
    o = dict(DEFAULTS, maxdd_per_slip=1.0, max_streak=2, max_drought=10)
    assert abs(limits_violation(pnl, stk, 2, o) - (0.5 + 0.5)) < 1e-9 and limits_violation(pnl, stk, 100, dict(o, max_streak=3)) == 0

    # synthetic family: two real edges among noise; walk-forward must find them and respect budget and caps
    rng = np.random.default_rng(2)
    days = (np.arange(150) + np.datetime64("2026-10-20").astype(int)).astype(np.int32)
    meta, slips = [], []
    for v in range(40):
        p_win = 0.45 if v < 3 else 0.27                       # 3-pick-like payout 3x: +35% vs -19%
        day = np.repeat(days, 3)
        pay = np.where(rng.random(len(day)) < p_win, 3.0, 0.0)
        legs = [tuple((f"p{v}_{k % 3}_{j}", f"{day[k]}g{(v + k + j) % 12}", "points", "more" if j % 2 else "less", 10.5)
                      for j in range(2)) for k in range(len(day))]
        meta.append(dict(app="underdog" if v % 2 else "betr", strategy_id=f"s{v}", set_id=f"set{v}", pool="x", composition="chunk",
                         structure="standard", n=2, preferred=True))
        slips.append((day, pay, legs))
    strat = dict(meta=pd.DataFrame(meta), slips=slips)
    out = run_portfolio(strat, dict(budgets=(6, 9), max_budget=11, min_train_slips=30, max_streak=0, max_drought=0, maxdd_per_slip=0,
                                    corr_max=0.9))
    r = out.iloc[0]
    members = json.loads(r.members)
    assert r.spd <= 6 + 1e-9 and {m[1] for m in members} <= {"s0", "s1", "s2"} and r.roi > 0.1, (r.spd, r.roi, members)
    assert out.iloc[1].spd > r.spd and set(json.loads(r.per_app)) == {"underdog", "betr"}
    assert set(json.loads(r.cap_effects)) == {"player", "game", "leg", "prop_share", "dir_share"}
    # capping the daily budget is exact and test results never change the choice
    P, S, idx = day_matrix(strat, days)
    for v, (p, c) in enumerate(apply_members(strat, idx, [0, 1, 2], list(range(150)), 4, {})):
        assert max(c.values(), default=0) <= 3
    tot = sum(_arr(c, 150) for _, c in apply_members(strat, idx, [0, 1, 2], list(range(150)), 4, {}))
    assert (tot == 4).all()
    dates, _ = calendar_of(strat)
    last = X.month_folds(dates, 40)[-1]
    cut = np.datetime64(last["test_from"]).astype("datetime64[D]").astype(int)
    changed = dict(meta=strat["meta"], slips=[(d, np.where(d >= cut, 3.0 - p, p), l) for d, p, l in slips])
    a = run_portfolio(strat, dict(budgets=(6,), max_budget=6, max_streak=0, max_drought=0, maxdd_per_slip=0))
    b_ = run_portfolio(changed, dict(budgets=(6,), max_budget=6, max_streak=0, max_drought=0, maxdd_per_slip=0))
    assert a.members.iloc[0] == b_.members.iloc[0] and a.roi.iloc[0] != b_.roi.iloc[0]
    print("ok  portfolio: finds the planted edges walk-forward, budget respected, no look-ahead")


if __name__ == "__main__":
    main()
