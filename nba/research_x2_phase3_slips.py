#!/usr/bin/env python3
"""
X2 Phase 3 driver (research only): composition and structure. From walk-forward leg pools (Phase 2 recipes, thresholds rebuilt
from days before each test window) it builds real slips day by day for every structure 2-6 the app offers, under the confirmed
rules, grades every slip through research_x2_pricing (conservative) and measures each strategy by period.
Pools: walk-forward base bands (Phase 2 recipes), PLUS fixed pre-declared pools that need no selection (daily top N by a short
list of ranks, for all legs / Unders / Overs / each prop family), PLUS a random-leg control (same structure and exposure rules,
RANDOM_SEEDS seeds) that every strategy is read against. Every structure 2-6 is attempted and reported, losing ones included;
a run never ends without results.
Writes ONLY nba_research.x2_slips_strategies, x2_slips_daily, x2_slips_sets, x2_slips_legs, x2_slips_runs, x2_slips_pools,
x2_slips_structures (rows of this APP + TAG are replaced), and only when WRITE=1.

Run: workflow nba-research-run.yml, script=research_x2_phase3_slips.py, env="APP=underdog WRITE=1".
All env options: nba/research/X2_ENGINE_SPEC_P2.md.
"""
import json
import os
import random
import re
import time
import warnings
import zlib

import numpy as np
import pandas as pd

import research_x2_engine as E
import research_x2_engine_ext as X
import research_x2_phase1 as P1
import research_x2_phase2_layers as P2

ENV = os.environ
log = P1.log

DEFAULTS = dict(ks=(6, 10, 16), comps=X.COMPOSITIONS + ("addleg",), max_policies=60, mixes=True, pull_rate="measured", pull_seed=11,
                fallbacks=("sub",), p_source="blend", max_slips_strategy_day=0, max_avg_spread=0, min_slips_store=1, mode="conservative",
                boot_b=500, same_game=False, haircut=P2.UD_DEFAULT_HAIRCUT, min_days_store=1, low_sample_slips=100, fixed=True,
                fixed_comps=("chunk", "wheel", "addleg"), random_seeds=200, test_days=None)
PREFERRED = {"power": (2, 3), "max": (2, 3), "perfect": (2, 3), "standard": (2, 3), "flex": (2, 3, 4), "dynamic": (2, 3, 4)}
# pre-declared, never chosen from results: rank name in the registry -> label
FIXED_RANKS = (("p_mkt", "p_mkt"), ("p_minus_be", "edge"), ("hr10", "hr10"), ("hr20", "hr20"), ("z_mean10", "z"))
PROP_FAMILIES = (("points", ("points",)), ("rebounds", ("rebounds", "oreb", "dreb")), ("assists", ("assists",)),
                 ("threes", ("threes_made", "threes_attempted")), ("combos", ("pra", "pts_reb", "pts_ast", "reb_ast")),
                 ("defense", ("steals", "blocks", "stocks")))
FAMILIES = {"prizepicks": ("power", "flex"), "underdog": ("standard", "flex"), "sleeper": ("max", "flex"), "fliff": ("max", "flex"),
            "betr": ("perfect", "dynamic")}
CONTROL = "random:control"
REASONS = ("no_leg_in_pool", "too_few_legs", "too_few_players", "one_per_game", "exposure_or_team_caps")


# ====================================================================================== pools
def market_p(ctx):
    """leg probability that needs no selection: market, else the flat price's break-even."""
    p = ctx.df.p_mkt.values.astype(float)
    return np.where(np.isfinite(p), p, np.clip(1 / ctx.dec, 0.02, 0.95))


def fixed_policies(ctx, days, progress=None):
    """{name: pool} of the pre-declared pools. days: bool over the calendar (the same test days the walk-forward pools use)."""
    side = ctx.df.side.values
    prop = ctx.df["prop"].astype(str).values
    known = {x for _, props in PROP_FAMILIES for x in props}
    filters = [("all", np.ones(ctx.N, bool)), ("unders", side == "U"), ("overs", side == "O")]
    filters += [(name, np.isin(prop, props)) for name, props in PROP_FAMILIES]
    filters += [("other", ~np.isin(prop, sorted(known)))]
    live, p, out, missing = days[ctx.d], market_p(ctx), {}, []
    for rank, label in FIXED_RANKS:
        if rank not in ctx.R:
            missing.append(rank)
            continue
        for fname, m in filters:
            score = np.where(m & live, ctx.R[rank], np.nan)
            if np.isfinite(score).any():
                out[f"fixed:{label}|{fname}"] = dict(score=score, p=p, roi_train=np.nan, choice=-1, fixed=True)
    if progress:
        progress(f"fixed pools: {len(out)}" + (f"; ranks not available on this board: {missing}" if missing else ""))
    return out


def build_policies(ctx, names, M, layers, o, progress=None):
    """layers: x2_layers rows. A policy is (slot, choice): in every fold the base band of that fold plus its filters, with
    thresholds taken from days before the fold. Returns {name: dict(score, p, roi_train, choice)}; score NaN = leg not in pool."""
    col = {c: k for k, c in enumerate(names)}
    if not len(layers):
        return {}
    rows = layers[(layers.fold != "WF") & (layers.slot != "__RUN__")]
    if not len(rows):
        return {}
    # leak-free order: the first fold a (slot, choice) exists in, then its training ROI IN THAT FOLD (no later fold is read).
    # Ordering by the mean over all folds put one-fold outliers first and looked into later training windows.
    rank = rows.sort_values("test_from", kind="stable").groupby(["slot", "choice"], as_index=False).first()
    rank = rank[["slot", "choice", "test_from", "roi_train"]]
    rank = rank.sort_values(["choice", "test_from", "roi_train", "slot"], ascending=[True, True, False, True])
    rank["r"] = rank.groupby("choice").cumcount()
    rank = rank.sort_values(["r", "choice"])
    chosen = list(zip(rank.slot, rank.choice.astype(int)))[: o["max_policies"]]
    wanted = set(chosen)
    p_mkt = ctx.df.p_mkt.values.astype(float)
    out, skipped, universe = {}, 0, {}
    by_policy = {k: g for k, g in rows.groupby(["slot", "choice"])}
    for slot, choice in chosen:
        score, p, rois = np.full(ctx.N, np.nan), np.full(ctx.N, np.nan), []
        for r in by_policy[(slot, choice)].itertuples(index=False):
            conds = json.loads(r.layers) if isinstance(r.layers, str) else []
            if r.rank_key not in ctx.R or any(c not in col for c, _, _ in conds):
                skipped += 1
                continue
            spec = dict(level=r.level, prop=r.prop, side=r.side, line_type=r.line_type, rank_key=r.rank_key, i=int(r.i), j=int(r.j))
            train_d, test_d = X.fold_days(ctx.dates, dict(test_from=r.test_from, test_to=r.test_to))
            idx = np.flatnonzero(ctx.band_mask(spec) & test_d[ctx.d])
            if conds and len(idx):
                key = (r.test_from, r.level, r.prop, r.side, r.line_type)
                if key not in universe:
                    universe[key] = np.flatnonzero(ctx.group_mask(r.level, r.prop, r.side, r.line_type) & train_d[ctx.d])
                idx = idx[X.cond_mask(M, idx, [(col[c], op, q) for c, op, q in conds], universe[key])]
            roi = float(r.roi_train) if r.roi_train == r.roi_train else 0.0
            score[idx] = -ctx.positions(r.level, r.rank_key)[idx] + 1e-3 * np.clip(roi, -1, 5)
            implied = np.clip((1 + roi) / ctx.dec[idx], 0.02, 0.95)
            m = p_mkt[idx]
            p[idx] = (implied if o["p_source"] == "train" else np.where(np.isfinite(m), m, implied) if o["p_source"] == "mkt"
                      else np.where(np.isfinite(m), (m + implied) / 2, implied))
            rois.append(roi)
        if np.isfinite(score).any():
            out[f"{slot}~L{choice}"] = dict(score=score, p=p, roi_train=float(np.mean(rois)), choice=choice)
    if o["mixes"]:
        side = ctx.df.side.values
        for choice in sorted({c for _, c in wanted}):
            members = [v for v in out.values() if v["choice"] == choice]
            if len(members) < 2:
                continue
            S = np.vstack([np.where(np.isfinite(v["score"]), v["score"], -np.inf) for v in members])
            best = np.argmax(S, axis=0)
            score = S[best, np.arange(ctx.N)]
            score = np.where(np.isfinite(score), score, np.nan)
            p = np.vstack([v["p"] for v in members])[best, np.arange(ctx.N)]
            for label, m in (("all", np.ones(ctx.N, bool)), ("over", side == "O"), ("under", side == "U")):
                s = np.where(m, score, np.nan)
                if np.isfinite(s).any():
                    out[f"mix:{label}~L{choice}"] = dict(score=s, p=p, roi_train=float(np.mean([v["roi_train"] for v in members])),
                                                         choice=choice)
    if progress:
        progress(f"pools: {len(out)} policies ({skipped} fold rows skipped: column not rebuildable)")
    return out


def day_pools(ctx, score):
    """{day: all pool legs best first}."""
    idx = np.flatnonzero(np.isfinite(score))
    idx = idx[np.lexsort((ctx.tie[idx], -score[idx], ctx.d[idx]))]
    d = ctx.d[idx]
    cut = np.flatnonzero(np.r_[True, d[1:] != d[:-1], True]) if len(idx) else []
    return {int(d[a]): idx[a:b].tolist() for a, b in zip(cut[:-1], cut[1:])}


# ====================================================================================== slips and grading
def build_day_slips(L, app, order, structure, n, comp, k, rules, p, mode="conservative"):
    """slips of one day from the top k legs of the pool. comp 'addleg' ignores n and picks the size itself."""
    if comp == "addleg":
        sizes = sorted(m for s, m in X.structures_for(app) if s == structure)
        if app == "underdog" and structure == "standard":
            sizes = [2]                                    # standard 3 only exists for rebound unders
        return X.addleg_slips(L, order[:k], structure, rules, p, sizes, mode)
    pool = X.pool_filter(L, app, structure, n, order)[:k]
    return X.compose(L, pool, n, comp, rules, p)


def grade(ctx, L, items, Y, mode):
    """items: list of (day, structure, legs). -> (1+K) x len(items) payout multiples."""
    pay = np.zeros((len(Y), len(items)))
    groups = {}
    for s, (_, st, legs) in enumerate(items):
        groups.setdefault((st, len(legs)), []).append(s)
    for (st, n), ix in groups.items():
        pay[:, ix] = X.grade_many(L, st, np.array([items[s][2] for s in ix], np.int64), Y, mode)
    return pay


def random_control(ctx, L, app, structure, n, kind, k, fb, rules, gone, rate, days, day_legs, p, mode, draws):
    """K seeds of random legs under the same structure, exposure and leg-gone rules. -> (profit K x D, slips K x D).
    Every seed draws k random legs of the day (common draws for all structures) and builds slips exactly as a strategy does."""
    K, D = len(draws), ctx.D
    seeds, items = [], []
    special = app == "underdog" and structure == "standard" and n == 3
    for s in range(K):
        for day in days:
            key = (day, k, special)
            order = draws[s].get(key)
            if order is None:
                legs = X.pool_filter(L, app, structure, n, day_legs[day]) if special else day_legs[day]
                rng = random.Random(f"{s}|{day}|{k}|{int(special)}")
                order = draws[s][key] = rng.sample(legs, min(k, len(legs)))
            slips = build_day_slips(L, app, order, structure, n, kind, k, rules, p, mode)
            if not slips:
                continue
            res = (X.resolve_gone(L, app, structure, slips, order, gone, fb, rules) if rate > 0 else [(structure, x) for x in slips])
            for st, legs in res:
                items.append((day, st, legs))
                seeds.append(s)
    P, N = np.zeros((K, D)), np.zeros((K, D))
    if items:
        pay = grade(ctx, L, items, ctx.Y[:1], mode)[0]
        flat = np.array(seeds, np.int64) * D + np.array([it[0] for it in items], np.int64)
        P = np.bincount(flat, weights=pay - 1, minlength=K * D).reshape(K, D)
        N = np.bincount(flat, minlength=K * D).reshape(K, D).astype(float)
    return P, N


def compare_random(ctx, st, keys, P, S, controls, months):
    """every strategy against random slips of the same structure ON THE DAYS IT BET, weighted by its own slips per day."""
    V = len(keys)
    cols = {c: np.full(V, np.nan) for c in ("rand_roi", "rand_roi_2526", "rand_roi_26A", "rand_roi_26B", "rand_roi_wf",
                                            "rand_roi_p05", "rand_roi_p95", "rand_p")}
    # the walk-forward gate of past_positive_roi as a day mask per strategy
    play = np.zeros(S.shape, bool)
    cp, cs = np.zeros(V), np.zeros(V)
    for f in months:
        _, te = X.fold_days(ctx.dates, f)
        play[te] = (cs > 0) & (cp > 0)
        cp += P[te].sum(0)
        cs += S[te].sum(0)
    periods = (("rand_roi", None), ("rand_roi_2526", (1,)), ("rand_roi_26A", (2,)), ("rand_roi_26B", (3, 4)))
    groups = {}
    for v, key in enumerate(keys):
        groups.setdefault(control_key(key), []).append(v)
    real = st.roi.values
    for ck, ix in groups.items():
        if ck not in controls:
            continue
        Pr, Nr = controls[ck]
        K = len(Pr)
        with np.errstate(invalid="ignore", divide="ignore"):
            per_slip = np.where(Nr > 0, Pr / np.maximum(Nr, 1), 0.0)
        has = (Nr > 0).astype(float)
        for name, ps in periods + (("rand_roi_wf", "wf"),):
            W = S[:, ix].astype(float)
            if ps == "wf":
                W = W * play[:, ix]
            elif ps is not None:
                W = W * np.isin(ctx.day_per, ps)[:, None]
            with np.errstate(invalid="ignore", divide="ignore"):
                r = (per_slip @ W) / (has @ W)                    # K x v
            ok = np.isfinite(r).any(0)
            mean = np.full(len(ix), np.nan)
            mean[ok] = np.nanmean(r[:, ok], axis=0)
            cols[name][ix] = mean
            if ps is None and ok.any():
                j = np.array(ix)[ok]
                cols["rand_roi_p05"][j] = np.nanquantile(r[:, ok], 0.05, axis=0)
                cols["rand_roi_p95"][j] = np.nanquantile(r[:, ok], 0.95, axis=0)
                cols["rand_p"][j] = ((r[:, ok] >= real[j] - 1e-12).sum(0) + 1) / (K + 1)
    for c, v in cols.items():
        st[c] = v
    st["beats_random"] = np.nan_to_num(st.roi.values - st.rand_roi_p95.values, nan=-1.0) > 0
    return st


def control_key(key):
    """(structure, n, kind, pool width, fallback) of the random control a strategy key is read against."""
    _, k, comp, structure, n, fb, _ = key
    return (structure, n, "addleg" if comp == "addleg" else "chunk", k, fb)


def control_rows(ctx, app, controls):
    """one row per control: mean ROI and median risk figures over the seeds."""
    rows = []
    for (structure, n, kind, k, fb), (Pr, Nr) in controls.items():
        if not Nr.sum():
            continue
        m = X.period_metrics(Pr.T, Nr.T, ctx.day_per)
        row = dict(strategy_id=X.short_id(app, "random", k, kind, structure, n, fb), pool=CONTROL, pool_width=k, composition=kind,
                   structure=structure, n=n, fallback=fb, layers_choice=-1, preferred=bool(n and n in PREFERRED[structure]),
                   pricing_flag=X.structure_flag(app, structure, n))
        for c in m.columns:
            x = m[c].values.astype(float)
            x = x[np.isfinite(x)]
            row[c] = float((x.mean() if c.startswith(("roi", "profit")) else np.median(x))) if len(x) else np.nan
        roi = m.roi.values[np.isfinite(m.roi.values)]
        row.update(rand_roi=row["roi"], rand_roi_2526=row.get("roi_2526"), rand_roi_26A=row.get("roi_26A"),
                   rand_roi_26B=row.get("roi_26B"), rand_roi_p05=float(np.quantile(roi, 0.05)),
                   rand_roi_p95=float(np.quantile(roi, 0.95)), beats_random=False, low_sample=False, slips_wf=0)
        rows.append(row)
    return pd.DataFrame(rows)


def skip_reason(L, app, structure, n, k, rules, order):
    """why a day with pool legs produced no slip."""
    legs = X.pool_filter(L, app, structure, n, order)[:k]
    need = n or 2
    if len(legs) < need:
        return "too_few_legs"
    if len({L.player[i] for i in legs}) < need:
        return "too_few_players"
    if rules["one_per_game"] and len({L.game[i] for i in legs}) < need:
        return "one_per_game"
    return "exposure_or_team_caps"


def structure_table(app, st, low):
    """every structure 2-6 of both families: what was built and how it did, or why nothing was."""
    rows = []
    for structure in FAMILIES[app]:
        for n in range(2, 7):
            offered = (structure, n) in X.structures_for(app)
            row = dict(structure=structure, n=n, offered=offered, preferred=n in PREFERRED[structure],
                       note=X.structure_flag(app, structure, n), strategies=0, strategies_full_sample=0, positive=0, beat_random=0,
                       best_roi=np.nan, best_roi_wf=np.nan, median_roi=np.nan, random_roi=np.nan)
            if not offered:
                row["note"] = ("Fliff is Max only (owner rules)" if app == "fliff" else f"the app has no {n}-pick {structure}")
            elif len(st):
                m = st[(st.structure == structure) & (st.n == n)]
                s, c = m[m.pool != CONTROL], m[(m.pool == CONTROL) & (m.composition == "chunk")]
                full = s[s.slips >= low]
                row.update(strategies=len(s), strategies_full_sample=len(full), positive=int((full.roi > 0).sum()),
                           beat_random=int(full.beats_random.sum()) if len(full) else 0,
                           best_roi=float(full.roi.max()) if len(full) else np.nan,
                           best_roi_wf=float(full.roi_wf.max()) if len(full) else np.nan,
                           median_roi=float(full.roi.median()) if len(full) else np.nan,
                           random_roi=float(c.roi.mean()) if len(c) else np.nan)
                if not len(s):
                    row["note"] = (row["note"] + "; " if row["note"] else "") + "no strategy: no slips, or below the store threshold (see x2_slips_pools)"
            rows.append(row)
    return pd.DataFrame(rows)


def period_roi(ctx, day, pay, prefix):
    """ROI of one strategy's slips (day index, payout multiple) over all / 2025-26 / 2026-27 A / B."""
    out, per = {}, ctx.day_per[day]
    for suf, ps in (("", None), ("_2526", (1,)), ("_26A", (2,)), ("_26B", (3, 4))):
        m = np.ones(len(day), bool) if ps is None else np.isin(per, ps)
        out[prefix + suf] = float((pay[m] - 1).mean()) if m.any() else np.nan
    return out


def alt_figures(ctx, app, items, day, pay, alts):
    """the same slips priced the other ways the cert asks for. alts: [(prefix, legs view, mode)]; selection is never changed."""
    out = {}
    for prefix, L2, mode in alts:
        out.update(period_roi(ctx, day, grade(ctx, L2, items, ctx.Y[:1], mode)[0], prefix))
    if app == "betr":                                  # only all-LESS slips differ between the two Betr tables
        L = alts[0][1]
        less = np.array([all(L.side[i] == "less" for i in it[2]) for it in items], bool)
        out["all_less_share"] = float(less.mean())
        sel = [it for it, m in zip(items, less) if m]
        for name, mode in (("roi_allless", "conservative"), ("roi_allless_central", "central")):
            out[name] = float((grade(ctx, L, sel, ctx.Y[:1], mode)[0] - 1).mean()) if sel else np.nan
    return out


def _strategy_rows(app, keys):
    rows = []
    for k in keys:
        pname, k_, comp, structure, n, fb, choice = k
        rows.append(dict(strategy_id=X.short_id(app, *k[:6]), pool=pname, pool_width=k_, composition=comp, structure=structure, n=n,
                         fallback=fb, layers_choice=choice, preferred=bool(n and n in PREFERRED[structure]),
                         pricing_flag=X.structure_flag(app, structure, n)))
    return rows


def run_slips(ctx, names, M, layers, app, opts=None, progress=None):
    """-> dict(strategies, daily, sets, legs, runs, pools, structures) frames. Never empty-handed: the fixed pools and the random
    control need no selection, and pools / structures say why anything is missing."""
    o = dict(DEFAULTS, **(opts or {}))
    mode = o["mode"]
    same_game = bool(o["same_game"]) and app == "underdog"
    price = dict(ud_sg_factor=X.UD_SG_SENSITIVITY) if same_game else None
    L = X.make_legs(ctx.df, app, price)
    alts, n_default = [], 0
    if app in ("betr", "sleeper"):
        alts.append(("roi_central", L, "central"))
    if app == "underdog" and "ud_def" in ctx.df.columns:
        is_def = ctx.df.ud_def.values > 0
        n_default = int(is_def.sum())
        if n_default and o["haircut"]:
            L2 = X.make_legs(ctx.df, app, price)
            L2.mult = [m * (1 - o["haircut"]) if h else m for m, h in zip(L2.mult, is_def)]
            alts.append(("roi_haircut", L2, mode))
    alt_rows = []
    test = o["test_days"]
    if test is None:                                   # the walk-forward test windows of the layers, else every day
        test = np.zeros(ctx.D, bool)
        if len(layers):
            for a, b in layers[(layers.fold != "WF") & (layers.slot != "__RUN__")][["test_from", "test_to"]].drop_duplicates().values:
                test |= X.fold_days(ctx.dates, dict(test_from=a, test_to=b))[1]
        if not test.any():
            test[:] = True
    policies = build_policies(ctx, names, M, layers, o, progress)
    if o["fixed"]:
        policies.update(fixed_policies(ctx, test, progress))
    test_list = [int(x) for x in np.flatnonzero(test)]
    pool_rows, below = [], 0
    kmax = max(o["ks"])
    rate = X.MEASURED_PULL[app] if o["pull_rate"] == "measured" else float(o["pull_rate"])
    gone = X.gone_mask(ctx.tie, ctx.d, rate, o["pull_seed"])
    kw = {}
    if o["max_slips_strategy_day"]:
        kw["max_slips_day"] = o["max_slips_strategy_day"]
    if o["max_avg_spread"]:
        kw["max_avg_spread"] = o["max_avg_spread"]
    if same_game:
        kw["one_per_game"] = False
    rules = X.rules_for(app, **kw)
    structs = X.structures_for(app)
    fallbacks = o["fallbacks"] if rate > 0 else ("none",)
    keys, P, S, PN, plc, sets, daily, used_legs = [], [], [], [], [], {}, [], {}
    D, K = ctx.D, ctx.K
    for pi, (pname, pol) in enumerate(policies.items()):
        pools = day_pools(ctx, pol["score"])
        p = np.where(np.isfinite(pol["p"]), pol["p"], 0.5)
        seen_slips = set()
        comps = o["comps"]
        if pol.get("fixed"):
            comps = tuple(c for c in comps if c in o["fixed_comps"]) or comps
        why, got, by_struct, kept = dict.fromkeys(REASONS + ("removed_by_pull",), 0), set(), {}, len(keys)
        for k in o["ks"]:
            cache = {}
            for comp in comps:
                variants = [(s, 0) for s in dict.fromkeys(s for s, _ in structs)] if comp == "addleg" else structs
                for structure, n in variants:
                    ck = (comp, n, structure if (comp == "addleg" or (app == "underdog" and structure == "standard" and n >= 3)) else "")
                    if ck not in cache:
                        cache[ck] = {day: build_day_slips(L, app, order, structure, n, comp, k, rules, p, mode)
                                     for day, order in pools.items()}
                    built = cache[ck]
                    diag = k == kmax and comp == comps[0]
                    if diag:
                        label = f"{structure}{n}" if n else f"{structure}:addleg"
                        by_struct[label] = sum(bool(built.get(d)) for d in test_list)
                        for d in test_list:
                            if built.get(d):
                                got.add(d)
                            elif d not in pools:
                                why["no_leg_in_pool"] += 1
                            else:
                                why[skip_reason(L, app, structure, n, k, rules, pools[d])] += 1
                    if not any(built.values()):
                        continue
                    for fb in fallbacks:
                        items = []
                        for day in sorted(built):
                            slips = built[day]
                            if not slips:
                                continue
                            res = (X.resolve_gone(L, app, structure, slips, pools[day], gone, fb, rules) if rate > 0
                                   else [(structure, s) for s in slips])
                            items += [(day, st, legs) for st, legs in res]
                            if diag and fb == fallbacks[0] and not res:
                                why["removed_by_pull"] += 1
                        if len(items) < max(1, o["min_slips_store"]) or len({it[0] for it in items}) < o["min_days_store"]:
                            below += 1
                            continue
                        fp = hash((structure, fb, tuple((d, st, tuple(l)) for d, st, l in items)))
                        if fp in seen_slips:                       # another pool width / composition built the same slips
                            continue
                        seen_slips.add(fp)
                        key = (pname, k, comp, structure, n, fb, pol["choice"])
                        pay = grade(ctx, L, items, ctx.Y, mode)
                        day = np.array([it[0] for it in items], np.int64)
                        stk = np.bincount(day, minlength=D).astype(np.float32)
                        pnl = np.zeros((K + 1, D), np.float32)
                        for s in range(K + 1):
                            pnl[s] = np.bincount(day, weights=pay[s] - 1, minlength=D)
                        keys.append(key)
                        alt_rows.append(alt_figures(ctx, app, items, day, pay[0], alts) if alts else {})
                        P.append(pnl[0])
                        S.append(stk)
                        plc.append(pnl[1:])
                        if rate > 0:
                            clean = [(d, structure, s) for d in sorted(built) for s in built[d]]
                            PN.append(float((grade(ctx, L, clean, ctx.Y[:1], mode) - 1).mean()))
                        else:
                            PN.append(float((pay[0] - 1).mean()))
                        sizes = np.array([len(it[2]) for it in items], np.int8)
                        flat = np.array([used_legs.setdefault(i, len(used_legs)) for it in items for i in it[2]], np.int32)
                        ordinal = np.array(ctx.dates[day], dtype="datetime64[D]").astype(np.int32)
                        blob = X.pack(dict(day=ordinal, size=sizes, legs=flat))
                        sid = X.short_id(app, zlib.crc32(blob), len(blob))
                        sets[sid] = blob
                        daily.append(dict(strategy_id=X.short_id(app, *key[:6]), set_id=sid, slips=len(items),
                                          pnl=float(pnl[0].sum()), blob=X.pack(dict(pay=pay[0].astype(np.float32)))))
        pool_rows.append(dict(pool=pname, test_days=len(test_list), days_with_legs=sum(d in pools for d in test_list),
                              days_with_slip=len(got), strategies=len(keys) - kept, width_checked=kmax,
                              days_by_structure=json.dumps(by_struct), **{f"skip_{r}": v for r, v in why.items()}))
        if progress:
            progress(f"pool {pname}: slip on {len(got)}/{len(test_list)} test days; {len(keys) - kept} strategies; skipped "
                     f"day x structure (width {kmax}): " + (", ".join(f"{r} {v}" for r, v in why.items() if v) or "none"))
        if progress and (pi % 10 == 9 or pi == len(policies) - 1):
            progress(f"slips: {pi + 1}/{len(policies)} pools, {len(keys):,} strategies")

    # ---- random-leg control: same structures, exposure and pull rules, on the same test days
    controls = {}
    if o["random_seeds"]:
        live = test[ctx.d]
        order = np.lexsort((ctx.tie, ctx.d))
        order = order[live[order]]
        cut = np.flatnonzero(np.r_[True, ctx.d[order][1:] != ctx.d[order][:-1], True]) if len(order) else []
        day_legs = {int(ctx.d[order[a]]): order[a:b].tolist() for a, b in zip(cut[:-1], cut[1:])}
        days = sorted(day_legs)
        p_rand = market_p(ctx)
        draws = [dict() for _ in range(o["random_seeds"])]
        jobs = []
        for structure, n in structs:
            jobs += [(structure, n, "chunk")]
        if "addleg" in o["comps"]:
            jobs += [(s_, 0, "addleg") for s_ in dict.fromkeys(s_ for s_, _ in structs)]
        t0 = time.time()
        for j, (structure, n, kind) in enumerate(jobs):
            for k in o["ks"]:
                for fb in fallbacks:
                    Pr, Nr = random_control(ctx, L, app, structure, n, kind, k, fb, rules, gone, rate, days, day_legs, p_rand, mode,
                                            draws)
                    controls[(structure, n, kind, k, fb)] = (Pr, Nr)
            if progress:
                progress(f"random control {structure}{n or ':addleg'}: {j + 1}/{len(jobs)} ({o['random_seeds']} seeds, "
                         f"{time.time() - t0:.0f}s)")

    low = o["low_sample_slips"]
    months = X.month_folds(ctx.dates, 0) or [dict(test_from=ctx.dates[0], test_to=ctx.dates[-1])]
    if keys:
        Pm, Sm = np.array(P).T, np.array(S).T
        st, runs = measure(ctx, app, keys, Pm, Sm, plc, o, policies)
        if alts:
            st = pd.concat([st, pd.DataFrame(alt_rows)], axis=1)
        st["roi_nopull"] = PN
        st["low_sample"] = st.slips < low
        st = compare_random(ctx, st, keys, Pm, Sm, controls, months)
        full = st[~st.low_sample]
        extra = [dict(metric="strategies_full_sample", value=float(len(full)), null_mean=np.nan, p=np.nan),
                 dict(metric="beat_random_p95", value=float(full.beats_random.sum()), null_mean=0.05 * len(full), p=np.nan),
                 dict(metric="beat_random_p95_and_positive", value=float((full.beats_random & (full.roi > 0)).sum()),
                      null_mean=np.nan, p=np.nan)]
        if "placebo_p" in st.columns:
            extra.append(dict(metric="beat_every_placebo_shuffle", value=float((full.placebo_p <= 1 / (K + 1) + 1e-9).sum()),
                              null_mean=len(full) / (K + 1), p=np.nan))
        runs = pd.concat([runs, pd.DataFrame(extra)], ignore_index=True)
    else:
        st, runs = pd.DataFrame(), pd.DataFrame([dict(metric="strategies", value=0.0, null_mean=np.nan, p=np.nan)])
    runs = pd.concat([runs, pd.DataFrame([dict(metric="below_store_threshold", value=float(below), null_mean=np.nan, p=np.nan)])],
                     ignore_index=True)
    ctl = control_rows(ctx, app, controls)
    if len(ctl):
        st = pd.concat([st, ctl], ignore_index=True) if len(st) else ctl
    if len(st):
        if same_game:
            st["pricing_flag"] = [(f + "; " if f else "") + f"same-game sensitivity, ud_sg_factor {X.UD_SG_SENSITIVITY}"
                                  for f in st.pricing_flag]
        st["grading_note"] = P2.UD_DEFAULT_NOTE if n_default else ""
        st["pull_rate"] = rate
        for c in ("beats_random", "low_sample", "preferred", "bar_pass", "pos_2526", "pos_both"):
            if c in st.columns:                    # the controls have no gate flags: keep the column boolean
                st[c] = st[c].eq(True)
    idx = sorted(used_legs, key=used_legs.get)
    legs = [[L.player[i], L.game[i], L.prop[i], L.side[i], float(ctx.df.line.values[i]), L.line_type[i]] for i in idx]
    return dict(strategies=st, daily=pd.DataFrame(daily),
                sets=pd.DataFrame(dict(set_id=list(sets), blob=list(sets.values()))),
                legs=pd.DataFrame(dict(part=[0], blob=[zlib.compress(json.dumps(legs).encode(), 6)])) if legs else pd.DataFrame(),
                runs=runs, pools=pd.DataFrame(pool_rows), structures=structure_table(app, st, low))


def measure(ctx, app, keys, P, S, plc, o, policies):
    """metrics per strategy and run-level gates."""
    K, V = ctx.K, len(keys)
    st = pd.DataFrame(_strategy_rows(app, keys))
    m = X.period_metrics(P.astype(float), S.astype(float), ctx.day_per)
    st = pd.concat([st, m], axis=1)
    A, B = ctx.day_per == 2, (ctx.day_per == 3) | (ctx.day_per == 4)
    tot = S.sum(0)
    real_t = E.t_stat(P.astype(float), S.astype(float))[1]
    st["t"] = real_t
    st["p_by"] = E.by_adjust(E.p_one_sided(real_t), V)
    st["shrink"] = X.shrink_factor(real_t)
    st["roi_shrunk"] = st.shrink * st.roi
    lo, hi = np.empty(V), np.empty(V)
    for c in range(0, V, 2000):
        lo[c:c + 2000], hi[c:c + 2000] = E.block_bootstrap_ci(P[:, c:c + 2000], S[:, c:c + 2000], 7, o["boot_b"])
    st["boot_lo"], st["boot_hi"] = lo, hi
    months = X.month_folds(ctx.dates, 0) or [dict(test_from=ctx.dates[0], test_to=ctx.dates[-1])]
    st["roi_wf"], wfn = X.past_positive_roi(P.astype(float), S.astype(float), ctx.dates, months)
    st["slips_wf"] = wfn.astype(int)
    runs = []
    if K:
        roi_k = np.zeros((V, K))
        t_k = np.zeros((V, K))
        bar_k = np.zeros((V, K), bool)
        for v in range(V):
            x = plc[v].astype(float).T                          # D x K
            s = S[:, v:v + 1].astype(float)
            roi_k[v] = x.sum(0) / tot[v]
            t_k[v] = E.t_stat(x, np.repeat(s, K, axis=1))[1]
            with np.errstate(invalid="ignore", divide="ignore"):
                bar_k[v] = (x[A].sum(0) / s[A].sum() > 0.30) & (x[B].sum(0) / s[B].sum() > 0.45)
        st["placebo_p"] = ((roi_k >= st.roi.values[:, None] - 1e-12).sum(1) + 1) / (K + 1)
        st["placebo_roi_mean"] = roi_k.mean(1)
    st["bar_pass"] = (st.roi_26A > 0.30) & (st.roi_26B > 0.45)
    st["pos_2526"] = st.roi_2526 > 0
    st["pos_both"] = (st.roi_2526 > 0) & (st.roi_2627 > 0)
    if K:
        for name, real, null in (("strategies_positive", int((st.roi > 0).sum()), (roi_k > 0).sum(0)),
                                 ("strategies_bar_pass", int(st.bar_pass.sum()), bar_k.sum(0)),
                                 ("best_t", float(np.nanmax(real_t)), t_k.max(0))):
            runs.append(dict(metric=name, value=float(real), null_mean=float(np.mean(null)), p=X.run_placebo_p(real, null)))
    rc = X.reality_check(P.astype(float), B=1000)
    runs.append(dict(metric="white_reality_check", value=float(P.mean(0).max()), null_mean=np.nan, p=rc["p_rc"]))
    runs.append(dict(metric="hansen_spa", value=float(P.mean(0).max()), null_mean=np.nan, p=rc["p_spa"]))
    runs.append(dict(metric="pbo_cscv", value=X.pbo_cscv(P.astype(float), 10), null_mean=np.nan, p=np.nan))
    runs.append(dict(metric="expected_max_null_t", value=E.expected_max_null_t(V), null_mean=np.nan, p=np.nan))
    runs.append(dict(metric="strategies", value=float(V), null_mean=np.nan, p=np.nan))
    sr = X.sharpe(P, S)
    sr_std = float(np.std(sr, ddof=1)) if V > 1 else 0.0
    dsr, q95, trig, sp, hp = (np.full(V, np.nan) for _ in range(5))
    for v in np.flatnonzero(st.roi.values > 0):
        bet = S[:, v] > 0
        dsr[v] = X.deflated_sharpe(P[bet, v] / S[bet, v], sr_std, V)
        r = X.slump_rule(P[:, v].astype(float), S[:, v].astype(float), ctx.dates, months, horizon=165, B=400)
        q95[v] = r["under_q95"]
        if r["stop_triggered"] is not None:
            trig[v], sp[v], hp[v] = r["stop_triggered"], r["stop_profit"], r["hold_profit"]
    st["dsr"], st["under_q95"], st["stop_triggered"], st["stop_profit"], st["hold_profit"] = dsr, q95, trig, sp, hp
    return st, pd.DataFrame(runs)


# ====================================================================================== driver
def options_from_env():
    o = dict(DEFAULTS)
    if ENV.get("KS"):
        o["ks"] = tuple(int(x) for x in ENV["KS"].split(","))
    if ENV.get("COMPS"):
        o["comps"] = tuple(x for x in ENV["COMPS"].split(",") if x in DEFAULTS["comps"])
    if ENV.get("FALLBACKS"):
        o["fallbacks"] = tuple(x for x in ENV["FALLBACKS"].split(",") if x in ("sub", "shrink", "drop"))
    for env, key in (("MAX_POLICIES", "max_policies"), ("MIN_SLIPS_STORE", "min_slips_store"), ("BOOT", "boot_b"),
                     ("MAX_SLIPS_STRATEGY_DAY", "max_slips_strategy_day"), ("MAX_AVG_SPREAD", "max_avg_spread"), ("PULL_SEED", "pull_seed"),
                     ("MIN_DAYS_STORE", "min_days_store"), ("LOW_SAMPLE_SLIPS", "low_sample_slips"), ("RANDOM_SEEDS", "random_seeds")):
        if ENV.get(env):
            o[key] = int(ENV[env])
    for env, key in (("PULL_RATE", "pull_rate"), ("P_SOURCE", "p_source"), ("MODE", "mode")):
        if ENV.get(env):
            o[key] = ENV[env]
    if ENV.get("FIXED_COMPS"):
        o["fixed_comps"] = tuple(x for x in ENV["FIXED_COMPS"].split(",") if x in DEFAULTS["comps"])
    o["fixed"] = P1.flag("FIXED_POOLS", True)
    o["mixes"] = P1.flag("MIXES", True)
    o["same_game"] = P1.flag("UD_SAME_GAME", False)
    if ENV.get("UD_DEFAULT_HAIRCUT"):
        o["haircut"] = float(ENV["UD_DEFAULT_HAIRCUT"])
    return o


def read_layers(conn, app, tag):
    if not P1.columns_of(conn, "nba_research.x2_layers"):
        raise SystemExit("nba_research.x2_layers does not exist: run Phase 2 with WRITE=1, or LAYERS=base / inline")
    cur = conn.execute("SELECT * FROM nba_research.x2_layers WHERE app=%s AND tag=%s", (app, tag))
    df = pd.DataFrame(cur.fetchall(), columns=[c.name for c in cur.description])
    if not len(df):
        raise SystemExit(f"no x2_layers rows for {app} tag {tag}")
    return df


def main():
    import psycopg
    warnings.filterwarnings("ignore", category=RuntimeWarning)
    app = ENV["APP"].strip().lower()
    if app not in E.APP_CFG:
        raise SystemExit(f"APP must be one of {list(E.APP_CFG)}")
    tag, o = ENV.get("TAG", "p3"), options_from_env()
    opts = P1.options()
    if opts.include_default or opts.include_promo:
        raise SystemExit("Phase 3 never uses default multipliers or promo legs")
    if app == "prizepicks" and not opts.pp_half_only:
        raise SystemExit("PrizePicks slips use half-point lines only")
    if o["same_game"] and tag == "p3":
        raise SystemExit("UD_SAME_GAME=1 is a sensitivity run: give it its own TAG (e.g. p3sg) so Phase 4 does not mix it in")
    conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    started, prepare = {}, E.prepare_legs

    def spy(*args, **kw):                   # keep the gate counts (legs of already started games) for the summary
        df, info = prepare(*args, **kw)
        started.update(info)
        return df, info

    E.prepare_legs = spy
    try:
        ctx = P2.prepare_context(conn, app, opts)
    finally:
        E.prepare_legs = prepare
    log(f"legs excluded because their game had started: {started.get('excluded_started', 0):,}")
    source = ENV.get("LAYERS", "table")
    folds = X.month_folds(ctx.dates, int(ENV.get("WF_TRAIN_DAYS", 40)))
    names, M = [], None
    if source == "table":
        ltag = ENV.get("LAYERS_TAG", "p2")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", ltag):
            raise SystemExit("bad LAYERS_TAG")
        names, M = P2.load_signal_matrix(conn, ctx)
        layers = read_layers(conn, app, ltag)
    else:                                   # base = walk-forward bands without layers; inline = run phase 2 here (smoke tests)
        o2 = P2.options_from_env()
        specs = X.select_bases_recompute(ctx, folds, o2["levels"], None, o2["min_n"], o2["min_days"], o2["maxn"], o2["per_group"],
                                         o2["max_slots"], log=log)
        per_fold = {f["fold"]: sum(c["fold"] == f["fold"] for c in specs) for f in folds}
        empty = [f for f, v in per_fold.items() if not v]
        log(f"base bands: {len(specs)} over {len(folds)} folds; folds with none: {empty or 'none'} (the fixed pools cover every test day)")
        if not specs:
            layers = pd.DataFrame()
        elif source == "base":
            layers = base_layers(specs)
        else:
            names, M = P2.load_signal_matrix(conn, ctx)
            layers = P2.run_layers(ctx, names, M, specs, folds, o2, progress=log)
    if folds:
        o["test_days"] = np.zeros(ctx.D, bool)
        for f in folds:
            o["test_days"] |= X.fold_days(ctx.dates, f)[1]
    else:
        log("too little history for a walk-forward fold: fixed pools and random control on every day")
    res = run_slips(ctx, names, M, layers, app, o, progress=log)
    conn.close()
    report(res, o, log)
    if P1.flag("WRITE", False):
        conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)         # fresh: the compute above takes long
        conn.execute("SET statement_timeout = '900s'")
        for table, key in (("x2_slips_strategies", "strategies"), ("x2_slips_daily", "daily"), ("x2_slips_sets", "sets"),
                           ("x2_slips_legs", "legs"), ("x2_slips_runs", "runs"), ("x2_slips_pools", "pools"),
                           ("x2_slips_structures", "structures")):
            frame = res[key].copy()
            if not len(frame):
                log(f"nothing to write to {table}")
                continue
            frame.insert(0, "app", app)
            frame.insert(0, "tag", tag)
            for attempt in range(4):                    # several apps may create the same table at the same moment
                try:
                    X.write_table(conn, table, frame, app, tag, log)
                    break
                except psycopg.Error as err:
                    if attempt == 3:
                        raise
                    log(f"write to {table} failed ({type(err).__name__}), retrying")
                    time.sleep(15 * (attempt + 1))
    else:
        log("dry run (WRITE=1 to store)")
    log("DONE")


def base_layers(specs):
    """the plain walk-forward bands as layer rows (choice 0, no filters): no layer search at all."""
    return pd.DataFrame([dict(fold=c["fold"], test_from=c["test_from"], test_to=c["test_to"], slot=c["slot"], choice=0,
                              level=c["level"], prop=c["prop"], side=c["side"], line_type=c["line_type"], rank_key=c["rank_key"],
                              i=c["i"], j=c["j"], layers="[]", roi_train=c["roi_train"]) for c in specs])


def report(res, o, say):
    """plain summary; ends the same way whether or not anything qualified."""
    o = dict(DEFAULTS, **o)
    st = res["strategies"]
    pd.set_option("display.width", 320)
    print(res["runs"].to_string(index=False), flush=True)
    print("\nevery structure (full-sample = at least LOW_SAMPLE_SLIPS slips):", flush=True)
    print(res["structures"].round(3).to_string(index=False), flush=True)
    if not len(st):
        say("SUMMARY: no slip could be built for any structure; see x2_slips_pools for the reasons")
        return
    s = st[st.pool != CONTROL]
    full = s[~s.low_sample] if len(s) else s
    if not len(full):
        say(f"SUMMARY: {len(s):,} strategies, none with {o['low_sample_slips']} slips; {len(st) - len(s)} random controls")
        return
    cols = ["pool", "pool_width", "composition", "structure", "n", "slips", "spd", "roi", "rand_roi", "rand_roi_p95", "roi_wf",
            "rand_roi_wf", "roi_2526", "roi_26A", "roi_26B", "losing_days", "streak", "maxdd", "drought", "placebo_p", "p_by"]
    cols = [c for c in cols + ["roi_central", "roi_haircut", "all_less_share"] if c in st.columns]
    print("\nbest 20 by walk-forward ROI (then ROI):", flush=True)
    print(full.sort_values(["roi_wf", "roi"], ascending=False).head(20)[cols].round(3).to_string(index=False), flush=True)
    say(f"SUMMARY: {len(s):,} strategies ({len(full):,} full sample), {int(s.slips.sum()):,} graded slips; positive "
        f"{int((full.roi > 0).sum())}; above random p95 {int(full.beats_random.sum())} (about {0.05 * len(full):.0f} expected by "
        f"chance); positive 2025-26 and 2026-27 {int(full.pos_both.sum())}; bar pass {int(full.bar_pass.sum())}")


# ====================================================================================== unit tests
def run_tests():
    raw = E.synthetic(30000, 90)
    df, info = E.prepare_legs(raw, "underdog", E.Opts(), trailing=False)
    R = E.rank_registry(df)
    R = {k: R[k] for k in ("p_mkt", "edge_mkt", "hr10", "mult_lo")}
    ctx = X.Ctx(df, info["dates"], R, 4)
    folds = X.month_folds(info["dates"], 40)
    specs = X.select_bases_recompute(ctx, folds, ("sl",), per_group=1, max_slots=4)
    names, M = P2.feature_matrix(ctx)
    lay = P2.run_layers(ctx, names, M, specs, folds, dict(min_layer_n=30, beam=6, top=1))
    o = dict(max_policies=4, ks=(8,), pull_rate=0.0, comps=("chunk", "wheel", "addleg"), min_slips_store=5, boot_b=50, random_seeds=8)
    res = run_slips(ctx, names, M, lay, "underdog", o)
    st, daily = res["strategies"], res["daily"]
    assert st.strategy_id.is_unique
    ctl, st = st[st.pool == CONTROL], st[st.pool != CONTROL]
    assert len(st) and set(daily.strategy_id) == set(st.strategy_id) and len(ctl)
    assert set(st.structure) <= {"standard", "flex"}
    assert st.pool.str.startswith("fixed:").any() and st.pool.str.startswith("fixed:p_mkt|unders").any()
    # every stored slip regrades to the stored profit, legal and only on test days
    legs = json.loads(zlib.decompress(res["legs"].blob.iloc[0]))
    sets = dict(zip(res["sets"].set_id, res["sets"].blob))
    first_test = np.datetime64(folds[0]["test_from"]).astype("datetime64[D]").astype(int)
    key_of = {(df.name_key.iloc[i], df["prop"].iloc[i], "more" if df.side.iloc[i] == "O" else "less", float(df.line.iloc[i]),
               str(df.game_id.iloc[i])): i for i in range(len(df))}
    L = X.make_legs(df, "underdog")
    for row in daily.head(6).itertuples():
        z = X.unpack(sets[row.set_id])
        pay = X.unpack(row.blob)["pay"]
        assert len(pay) == len(z["size"]) == row.slips and z["day"].min() >= first_test
        assert abs((pay - 1).sum() - row.pnl) < 1e-3
        stt = st[st.strategy_id == row.strategy_id].iloc[0]
        off = 0
        for s, n in enumerate(z["size"][:40].tolist()):
            ix = [key_of[(legs[k][0], legs[k][2], legs[k][3], legs[k][4], legs[k][1])] for k in z["legs"][off:off + n]]
            off += n
            assert n >= 2 and len({L.player[i] for i in ix}) == n and len({L.team[i] for i in ix}) == n
            v = X.payout_of(L, stt.structure, ix, [int(L.y[i]) for i in ix])
            assert abs(v - pay[s]) < 1e-5
    # Underdog 3-pick Standard stays rebound Unders only, whatever the pool
    blob_of = dict(zip(daily.strategy_id, daily.set_id))
    for sid in st[(st.structure == "standard") & (st.n == 3)].strategy_id:
        z, off = X.unpack(sets[blob_of[sid]]), 0
        for n in map(int, z["size"][:100]):
            g = [legs[k] for k in z["legs"][off:off + n]]
            off += n
            assert n < 3 or all(x[2] == "rebounds" and x[3] == "less" for x in g)
    # pulls: fewer or equal slips, never a single leg, and the no-pull figure is the no-pull run's
    res2 = run_slips(ctx, names, M, lay, "underdog", dict(o, pull_rate=0.3, fallbacks=("sub", "drop")))
    s2 = res2["strategies"]
    s2 = s2[s2.pool != CONTROL]
    assert set(s2.fallback) == {"sub", "drop"} and (s2.pull_rate == 0.3).all()
    for b in res2["sets"].blob:
        assert X.unpack(b)["size"].min() >= 2
    m = st.merge(s2[s2.fallback == "drop"], on=["pool", "pool_width", "composition", "structure", "n"], suffixes=("", "_p"))
    assert len(m) and (m.slips_p <= m.slips).all() and np.allclose(m.roi, m.roi_nopull_p)
    assert {"placebo_p", "dsr", "under_q95", "roi_wf", "p_by", "bar_pass", "roi_26B1", "streak_2526", "drought_26A"} <= set(st.columns)
    assert {"white_reality_check", "hansen_spa", "pbo_cscv", "strategies_positive"} <= set(res["runs"].metric)
    assert (st.grading_note == "").all() and "roi_haircut" not in st.columns
    # one leg per game by default; same-game run is separate, priced lower, flagged
    def games_ok(r):
        legs_ = json.loads(zlib.decompress(r["legs"].blob.iloc[0]))
        for b in r["sets"].blob:
            z, off = X.unpack(b), 0
            for n in map(int, z["size"][:200]):
                g = [(legs_[k][1], legs_[k][0]) for k in z["legs"][off:off + n]]
                off += n
                if len({x[0] for x in g}) < n:
                    return False
        return True
    assert games_ok(res)
    sg = run_slips(ctx, names, M, lay, "underdog", dict(o, same_game=True))
    assert not games_ok(sg) and sg["strategies"].pricing_flag.str.contains("0.855").all()
    # default-line haircut and the two-table / two-mode figures
    ctx.df["ud_def"] = 1.0
    hc = run_slips(ctx, names, M, lay, "underdog", o)["strategies"]
    hc = hc[hc.pool != CONTROL]
    assert (hc.roi_haircut <= hc.roi + 1e-12).all() and (hc.roi_haircut < hc.roi - 1e-4).any() and hc.grading_note.str.len().gt(0).all()
    ctx.df.drop(columns="ud_def", inplace=True)
    bt = E.prepare_legs(raw.assign(app="betr", mult=np.nan, mult_src="missing", line_type="regular"), "betr", E.Opts(), trailing=False)[0]
    cb = X.Ctx(bt, info["dates"], {k: ctx.R[k] for k in ("p_mkt", "hr10")}, 2)
    sb = X.select_bases_recompute(cb, folds, ("sl",), per_group=1, max_slots=4)
    bres = run_slips(cb, names, M, P2.run_layers(cb, names, M, sb, folds, dict(min_layer_n=30, beam=4, top=1)), "betr", o)["strategies"]
    bres = bres[bres.pool != CONTROL]
    assert {"roi_central", "all_less_share", "roi_allless", "roi_allless_central"} <= set(bres.columns)
    m = bres.roi_allless.notna()
    assert (bres.roi_central >= bres.roi - 1e-12).all() and (bres.roi_allless_central[m] >= bres.roi_allless[m] - 1e-12).all()
    # random control: every strategy is read against it; same structure, same days
    assert {"rand_roi", "rand_roi_p95", "rand_p", "beats_random", "low_sample", "rand_roi_wf"} <= set(st.columns)
    assert st.rand_roi.notna().all() and ((st.rand_p > 0) & (st.rand_p <= 1)).all() and (ctl.slips > 0).all()
    assert (st.beats_random == (st.roi > st.rand_roi_p95)).all()
    # all sizes of both structures are attempted and reported, losing or not
    tab = res["structures"]
    assert len(tab) == 10 and set(tab[~tab.offered].n) == {2} and (tab[tab.offered].strategies > 0).all()
    assert {"days_with_slip", "skip_too_few_legs", "skip_one_per_game"} <= set(res["pools"].columns)
    # no base band at all: the fixed pools and the random control still give results
    none = run_slips(ctx, names, M, pd.DataFrame(), "underdog", dict(o, ks=(6,), comps=("chunk",)))
    assert len(none["strategies"]) and none["strategies"].pool.str.match("fixed:|random:").all()
    # nothing qualifies: still results, no exception
    nil = run_slips(ctx, names, M, lay, "underdog", dict(o, ks=(6,), comps=("chunk",), min_slips_store=10 ** 9))
    assert set(nil["strategies"].pool) == {CONTROL} and len(nil["structures"]) == 10 and len(nil["pools"])
    report(nil, o, lambda *a: None)
    # training-ROI ordering never reads a later fold
    cut = lay[(lay.fold != "WF") & (lay.slot != "__RUN__")]
    later = cut.assign(roi_train=np.where(cut.test_from > cut.test_from.min(), 99.0, cut.roi_train))
    first = build_policies(ctx, names, M, cut, dict(DEFAULTS, max_policies=2, mixes=False))
    assert list(first) == list(build_policies(ctx, names, M, later, dict(DEFAULTS, max_policies=2, mixes=False)))
    print("ok  random control, fixed pools, all structures reported, empty selection and empty result handled")
    print("ok  slips: legal, regrade to stored P&L, test days only, pull rules, metrics and run-level gates")
    print("ok  slips: one leg per game by default, same-game sensitivity flagged, haircut and conservative/central figures")


if __name__ == "__main__":
    main()
