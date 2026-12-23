#!/usr/bin/env python3
"""
X2 stress test (research only) of the two slip-search hints: Underdog Unders ranked by edge, Sleeper edge / defense.
Imports the engine, engine_ext, phase1/2 loaders, pricing and the legs-build name helpers; edits none of them.
Writes ONLY nba_research.x2_stress_cells and nba_research.x2_stress_out (rows of this APP are replaced) when WRITE=1.

Workflow nba-research-run.yml: script=research_x2_stress.py  env="APP=underdog WRITE=1"  (or APP=sleeper)
"""
import json
import multiprocessing as mp
import os
import random
import time

import numpy as np
import pandas as pd

os.environ.setdefault("K", "20")

import research_x2_engine as E
import research_x2_engine_ext as X
import research_x2_legs_build as LB
import research_x2_phase1 as P1
import research_x2_phase2_layers as P2
import research_x2_pricing as PR

ENV = os.environ
log = P1.log
APP = ENV.get("APP", "underdog")
UD = APP == "underdog"

# ---------------------------------------------------------------- price eras (Underdog base tables)
# 2/3-pick raised 2026-02-20 (Underdog's post on X), 4-pick Standard 2026-07-30 (same source); 3-pick Flex 3x/1x before the
# first change (help page / oddsshopper 2024-10-10). 5- and 6-pick Flex did not change. 6-pick Standard 35x assumed.
ERA = {
    "old": ({2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0, 7: 65.0, 8: 120.0},
            {3: (3.0, 1.0), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25), 7: (40.0, 2.75, 0.5), 8: (80.0, 3.0, 1.0)}),
    "mid": ({2: 3.5, 3: 6.5, 4: 10.0, 5: 20.0, 6: 35.0, 7: 65.0, 8: 120.0},
            {3: (3.25, 1.09), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25), 7: (40.0, 2.75, 0.5), 8: (80.0, 3.0, 1.0)}),
    "now": (dict(PR.UD_STD), dict(PR.UD_FLEX)),
}
ERA_CUTS = (("old", "0000", "2026-02-19"), ("mid", "2026-02-20", "2026-07-29"), ("now", "2026-07-30", "9999"))
CACHES = {k: {} for k in ERA}

PROPS = (("all", None), ("points", ("points",)), ("rebounds", ("rebounds", "oreb", "dreb")), ("assists", ("assists",)),
         ("threes", ("threes_made", "threes_attempted")), ("combos", ("pra", "pts_reb", "pts_ast", "reb_ast")),
         ("defense", ("steals", "blocks", "stocks")), ("other", "other"))
KGRID = list(range(4, 31))
COMPS = ("chunk", "wheel")
UNIVERSES = ("driver", "regular") if UD else ("driver",)
RANKS = ("edge",) if UD else ("edge", "hr20")
SIDES = ("U", "O") if UD else ("all", "U", "O")
PRICES = ("today", "era_hc") if UD else ("cons", "central")
WINDOWS = ("2425", "2526", "26A", "26B") if UD else ("SEL", "TEST", "26A", "26B")

G = {}                        # everything the forked workers share


def use_era(name):
    PR.UD_STD, PR.UD_FLEX = ERA[name]
    X._PAY = CACHES[name]


def grade(structure_items, Y, price):
    """structure_items: list of (day, structure, legs) -> (len(Y), items) payout multiples under one price variant."""
    ctx = G["ctx"]
    n_items = len(structure_items)
    pay = np.zeros((len(Y), n_items))
    groups = {}
    for s, (day, st, legs) in enumerate(structure_items):
        era = "now"
        if UD and price == "era_hc":
            era = G["era_of_day"][day]
        groups.setdefault((era, st, len(legs)), []).append(s)
    L = G["L_hc"] if price == "era_hc" else G["L"]
    mode = "central" if price == "central" else "conservative"
    for (era, st, n), ix in groups.items():
        if UD:
            use_era(era)
        pay[:, ix] = X.grade_many(L, st, np.array([structure_items[s][2] for s in ix], np.int64), Y, mode)
    if UD:
        use_era("now")
    return pay


def universe_mask(universe):
    df = G["ctx"].df
    m = np.isfinite(df.p_mkt.values.astype(float))
    if universe == "regular":
        m &= (df.line_type.values == "regular")
    return m


def prop_mask(props):
    prop = G["ctx"].df["prop"].astype(str).values
    if props is None:
        return np.ones(len(prop), bool)
    if props == "other":
        known = [x for _, p in PROPS if isinstance(p, tuple) for x in p]
        return ~np.isin(prop, known)
    return np.isin(prop, props)


def day_pools(score):
    idx = np.flatnonzero(np.isfinite(score))
    ctx = G["ctx"]
    idx = idx[np.lexsort((ctx.tie[idx], -score[idx], ctx.d[idx]))]
    d = ctx.d[idx]
    cut = np.flatnonzero(np.r_[True, d[1:] != d[:-1], True]) if len(idx) else []
    return {int(d[a]): idx[a:b].tolist() for a, b in zip(cut[:-1], cut[1:])}


def pool_of(universe, rank, side, props):
    """{day: legs best first} of one family pool. rank 'edge' = the driver's p_minus_be = p_mkt - 1/(mult x base_dec)."""
    ctx = G["ctx"]
    R = ctx.R["p_minus_be" if rank == "edge" else rank]
    m = universe_mask(universe) if rank == "edge" else np.ones(ctx.N, bool)   # hr20 does not need a market price
    if universe == "regular":
        m &= ctx.df.line_type.values == "regular"
    if side != "all":
        m &= ctx.df.side.values == side
    m &= prop_mask(dict(PROPS)[props])
    return day_pools(np.where(m, R, np.nan))


def build(pools, k, comp, structure, n):
    L, rules = G["L"], G["rules"]
    out = []
    for day in sorted(pools):
        legs = X.pool_filter(L, APP, structure, n, pools[day])[:k]
        if len(legs) < n:
            continue
        out.extend((day, s) for s in X.compose(L, legs, n, comp, rules, None))
    return out


def pulled(built, structure, pools):
    """the driver's simulated leg-gone rule (measured rate, sub)."""
    by_day = {}
    for d, s in built:
        by_day.setdefault(d, []).append(s)
    out = []
    for d, slips in by_day.items():
        out += [(d, st, l) for st, l in X.resolve_gone(G["L"], APP, structure, slips, pools[d], G["gone"], "sub", G["rules"])]
    return out


def day_sums(items, pay):
    D = G["ctx"].D
    day = np.fromiter((it[0] for it in items), np.int64, len(items))
    stk = np.bincount(day, minlength=D).astype(float)
    pnl = np.bincount(day, weights=pay - 1, minlength=D)
    return pnl, stk


def cell_stats(pnl, stk):
    row = dict(slips=int(stk.sum()), days=int((stk > 0).sum()))
    row["roi"] = float(pnl.sum() / stk.sum()) if stk.sum() else None
    for w in WINDOWS:
        m = G["win"][w]
        s = stk[m].sum()
        row["n_" + w] = int(s)
        row["roi_" + w] = float(pnl[m].sum() / s) if s else None
    bet = stk > 0
    order = np.argsort(-pnl[bet])
    for k in (3, 5):
        keep = order[k:]
        s = stk[bet][keep].sum()
        row[f"roi_ex{k}"] = float(pnl[bet][keep].sum() / s) if s else None
    r = E.risk_metrics(pnl[:, None], stk[:, None])
    row["streak"] = int(r["longest_losing_streak"][0])
    row["maxdd"] = float(r["max_drawdown"][0])
    row["drought"] = int(r["longest_drought"][0])
    row["losing_share"] = float(r["losing_share"][0])
    return row


def grid_worker(spec):
    """one pool -> every K x comp x structure. -> (rows, pooled daily sums, placebo counts)."""
    universe, rank, side, props = spec
    pools = pool_of(universe, rank, side, props)
    ctx = G["ctx"]
    rows, pooled, plc_pos, plc_n = [], {}, None, 0
    do_plc = props == "all" and universe == "driver"
    cache = {}
    for k in KGRID:
        cache.clear()
        for comp in COMPS:
            for structure, n in G["structs"]:
                ck = (comp, n, structure if (UD and structure == "standard" and n == 3) else "")
                if ck not in cache:
                    cache[ck] = build(pools, k, comp, structure, n)
                built = cache[ck]
                if not built:
                    continue
                items = [(d, structure, s) for d, s in built]
                for price in PRICES:
                    pay = grade(items, ctx.Y[:1], price)[0]
                    pnl, stk = day_sums(items, pay)
                    rows.append(dict(universe=universe, rank=rank, side=side, props=props, k=k, comp=comp, structure=structure, n=n,
                                     price=price, **cell_stats(pnl, stk)))
                    if props == "all" and comp == "chunk":
                        a = pooled.setdefault(price, [np.zeros(ctx.D), np.zeros(ctx.D)])
                        a[0] += pnl
                        a[1] += stk
                if do_plc:
                    pay = grade(items, ctx.Y, PRICES[-1] if UD else "cons")
                    pos = (pay.sum(1) - len(items)) > 0
                    plc_pos = pos.astype(int) if plc_pos is None else plc_pos + pos
                    plc_n += 1
    return spec, rows, pooled, (plc_pos, plc_n)


# ---------------------------------------------------------------- leg level
def boot(pnl, stk, B=2000):
    s = stk.sum()
    if not s:
        return (None, None, None)
    m = stk > 0
    lo, hi = E.block_bootstrap_ci(pnl[m][:, None], stk[m][:, None], 7, B)
    return float(pnl.sum() / s), float(lo[0]), float(hi[0])


def top_legs(pools, k):
    return np.array([i for d in sorted(pools) for i in pools[d][:k]], np.int64)


def leg_summary(ix):
    ctx = G["ctx"]
    y = ctx.Y[0][ix]
    live = y >= 0
    ix, y = ix[live], y[live]
    if not len(ix):
        return dict(n=0)
    dec, d = ctx.dec[ix], ctx.d[ix]
    stk = np.bincount(d, minlength=ctx.D).astype(float)
    hit = np.bincount(d, weights=y.astype(float), minlength=ctx.D)
    exc = np.bincount(d, weights=y - 1 / dec, minlength=ctx.D)
    roi = np.bincount(d, weights=y * dec - 1, minlength=ctx.D)
    pm = ctx.df.p_mkt.values.astype(float)[ix]
    out = dict(n=int(len(ix)), days=int((stk > 0).sum()), mult=float(ctx.df.mult.values[ix].mean()),
               be=float((1 / dec).mean()), p_mkt=float(np.nanmean(pm)) if np.isfinite(pm).any() else None,
               books=float(np.nanmean(ctx.df.n_books.values.astype(float)[ix])) if np.isfinite(pm).any() else None)
    for name, num in (("hit", hit), ("excess", exc), ("roi", roi)):
        out[name], out[name + "_lo"], out[name + "_hi"] = boot(num, stk, 1000)
    return out


def bucket(v, edges, labels):
    return np.array(labels)[np.searchsorted(edges, v, side="right")]


def decompose(out):
    ctx = G["ctx"]
    df = ctx.df
    line = df.line.values.astype(float)
    pm = df.p_mkt.values.astype(float)
    nb = np.nan_to_num(df.n_books.values.astype(float))
    groups = dict(
        prop=df["prop"].astype(str).values,
        line=bucket(line, [2, 5, 10, 20, 30], ["<2", "2-5", "5-10", "10-20", "20-30", "30+"]),
        p_mkt=bucket(np.nan_to_num(pm), [0.001, 0.48, 0.52, 0.55, 0.58, 0.62], ["none", "<.48", ".48-.52", ".52-.55", ".55-.58", ".58-.62", ".62+"]),
        books=bucket(nb, [0.5, 1.5, 2.5, 4.5], ["0", "1", "2", "3-4", "5+"]),
        line_type=df.line_type.values.astype(str),
        mult=bucket(df.mult.values.astype(float), [0.8, 0.95, 1.005, 1.1], ["<.80", ".80-.95", ".95-1.0", "1.0-1.1", "1.1+"]))
    periods = {w: G["win"][w][ctx.d] for w in WINDOWS}
    periods["all"] = np.ones(ctx.N, bool)
    ranks = [("edge", "all")] if UD else [("edge", "all"), ("hr20", "defense")]
    for universe in UNIVERSES:
        for rank, props in ranks:
            for side in SIDES:
                pools = pool_of(universe, rank, side, props)
                for k in (6, 16, 30):
                    ix = top_legs(pools, k)
                    for w, m in periods.items():
                        out.append(("legs", dict(universe=universe, rank=rank, props=props, side=side, k=k, period=w, dim="all",
                                                 value="all", **leg_summary(ix[m[ix]]))))
                    if k == 16:
                        for dim, val in groups.items():
                            for v in np.unique(val[ix]):
                                j = ix[val[ix] == v]
                                for w in ("all",) + tuple(WINDOWS):
                                    if len(j) >= 100:
                                        out.append(("legs", dict(universe=universe, rank=rank, props=props, side=side, k=k,
                                                                 period=w, dim=dim, value=str(v),
                                                                 **leg_summary(j[periods[w][j]]))))
            # baseline: every usable leg of the universe, by side
            base = universe_mask(universe) if rank == "edge" else (df.line_type.values == "regular")
            for side in ("U", "O"):
                ix = np.flatnonzero(base & (df.side.values == side) & prop_mask(dict(PROPS)[props]))
                for w, m in periods.items():
                    out.append(("legs_base", dict(universe=universe, rank=rank, props=props, side=side, period=w,
                                                  **leg_summary(ix[m[ix]]))))


def family_test(out):
    """one test per season for the whole family: daily excess of the top-K legs, averaged over K=4..30, day-clustered."""
    ctx = G["ctx"]
    y = ctx.Y[0].astype(float)
    ok = ctx.Y[0] >= 0
    pm = ctx.df.p_mkt.values.astype(float)
    ranks = [("edge", "all")] if UD else [("edge", "all"), ("hr20", "defense")]
    periods = {w: G["win"][w] for w in WINDOWS}
    periods["all"] = np.ones(ctx.D, bool)
    for universe in UNIVERSES:
        for rank, props in ranks:
            for side in SIDES:
                pools = pool_of(universe, rank, side, props)
                base = universe_mask(universe) if rank == "edge" else (ctx.df.line_type.values == "regular")
                base = base & prop_mask(dict(PROPS)[props]) & ok
                if side != "all":
                    base &= ctx.df.side.values == side
                bi = np.flatnonzero(base)
                cnt = np.bincount(ctx.d[bi], minlength=ctx.D).astype(float)
                with np.errstate(invalid="ignore", divide="ignore"):
                    b_hit = np.bincount(ctx.d[bi], weights=y[bi], minlength=ctx.D) / cnt
                    b_exc = np.bincount(ctx.d[bi], weights=y[bi] - 1 / ctx.dec[bi], minlength=ctx.D) / cnt
                m = {k: np.full(ctx.D, np.nan) for k in ("hit_vs_base", "excess_vs_be", "excess_vs_base", "hit_vs_pmkt")}
                for day, legs in pools.items():
                    legs = [i for i in legs[:30] if ok[i]]
                    if len(legs) < 4:
                        continue
                    a = np.array(legs)
                    w = np.zeros(len(a))                                   # leg weights of: mean over K of the top-K mean
                    for k in KGRID:
                        t = min(k, len(a))
                        w[:t] += 1.0 / t
                    w /= w.sum()
                    m["hit_vs_base"][day] = (w * y[a]).sum() - b_hit[day]
                    e = (w * (y[a] - 1 / ctx.dec[a])).sum()
                    m["excess_vs_be"][day] = e
                    m["excess_vs_base"][day] = e - b_exc[day]
                    q = np.where(np.isfinite(pm[a]), pm[a], np.nan)
                    if np.isfinite(q).any():
                        m["hit_vs_pmkt"][day] = np.nansum(w * (y[a] - q)) / w[np.isfinite(q)].sum()
                for w_, dm in periods.items():
                    row = dict(universe=universe, rank=rank, props=props, side=side, period=w_)
                    for name, v in m.items():
                        x = v[dm & np.isfinite(v)]
                        if len(x) < 10:
                            continue
                        mean, lo, hi = boot(x, np.ones(len(x)))
                        t = x.mean() / (x.std(ddof=1) / np.sqrt(len(x)))
                        row.update({name: float(x.mean()), name + "_lo": lo, name + "_hi": hi, name + "_t": float(t), "days": len(x)})
                    out.append(("family", row))


# ---------------------------------------------------------------- frozen rules, out of sample
def rule_items(r, pull=False):
    pools = pool_of(r["universe"], r["rank"], r["side"], r["props"])
    built = build(pools, r["k"], r["comp"], r["structure"], r["n"])
    if pull:
        return pulled(built, r["structure"], pools), pools
    return [(d, r["structure"], s) for d, s in built], pools


def required_slips(pnl, stk):
    m = stk > 0
    roi = pnl.sum() / stk.sum()
    res = pnl[m] - roi * stk[m]
    D = m.sum()
    se = np.sqrt(D / max(D - 1, 1) * (res ** 2).sum()) / stk.sum()
    sd_eff = se * np.sqrt(stk.sum())
    z = 1.645 + 0.842
    return {f"n_slips_for_{int(d * 100)}pct": int((z * sd_eff / d) ** 2) for d in (0.05, 0.10)} | {"sd_per_slip_clustered": float(sd_eff)}


def evaluate_rule(tag, r, out, seeds=500):
    """full evaluation of one rule on every window: bootstrap, strict placebo, random-leg control on the same universe."""
    ctx, L = G["ctx"], G["L"]
    items, pools = rule_items(r)
    if not items:
        return
    price = "era_hc" if UD else "cons"
    pay = grade(items, G["Yplc"], price)                                # (1+seeds) x slips
    day = np.array([it[0] for it in items])
    # random legs from the SAME universe (same side / props / price requirement), same K, same composition
    rng = random.Random(17)
    R_pnl, R_stk = np.zeros((seeds, ctx.D)), np.zeros((seeds, ctx.D))
    all_r, seed_of = [], []
    for s in range(seeds):
        for d in sorted(pools):
            legs = X.pool_filter(L, APP, r["structure"], r["n"], pools[d])
            legs = rng.sample(legs, min(r["k"], len(legs)))
            if len(legs) < r["n"]:
                continue
            for slip in X.compose(L, legs, r["n"], r["comp"], G["rules"], None):
                all_r.append((d, r["structure"], slip))
                seed_of.append(s)
    rpay = grade(all_r, ctx.Y[:1], price)[0]
    flat = np.array(seed_of) * ctx.D + np.array([it[0] for it in all_r])
    R_pnl = np.bincount(flat, weights=rpay - 1, minlength=seeds * ctx.D).reshape(seeds, ctx.D)
    R_stk = np.bincount(flat, minlength=seeds * ctx.D).reshape(seeds, ctx.D).astype(float)
    pitems, _ = rule_items(r, pull=True)
    ppay = grade(pitems, ctx.Y[:1], price)[0]
    ppnl, pstk = day_sums(pitems, ppay)
    other = {}
    for p in PRICES:
        other[p] = day_sums(items, grade(items, ctx.Y[:1], p)[0])
    wins = dict(G["win"], all=np.ones(ctx.D, bool))
    for w, dm in wins.items():
        sel = dm[day]
        if not sel.any():
            continue
        pnl, stk = day_sums([it for it, s in zip(items, sel) if s], pay[0][sel])
        roi, lo, hi = boot(pnl, stk)
        plc = (pay[1:, sel] - 1).mean(1)
        rs = R_stk[:, dm].sum(1)
        rnd = R_pnl[:, dm].sum(1) / np.maximum(rs, 1)
        rk = E.risk_metrics(pnl[dm][:, None], stk[dm][:, None])
        bet = stk > 0
        order = np.argsort(-pnl[bet])
        prof = pay[0][sel] - 1
        top = np.sort(prof)[::-1][:max(1, int(round(0.05 * len(prof))))]
        row = dict(tag=tag, window=w, rule=r, slips=int(stk.sum()), bet_days=int(bet.sum()), spd=float(stk.sum() / bet.sum()),
                   roi=roi, lo=lo, hi=hi, placebo_p=float(((plc >= roi - 1e-12).sum() + 1) / (len(plc) + 1)),
                   placebo_mean=float(plc.mean()), rand_mean=float(rnd.mean()), rand_p95=float(np.quantile(rnd, 0.95)),
                   rand_p=float(((rnd >= roi - 1e-12).sum() + 1) / (seeds + 1)),
                   losing_days=int((pnl[bet] < 0).sum()), losing_share=float(rk["losing_share"][0]),
                   streak=int(rk["longest_losing_streak"][0]), maxdd=float(rk["max_drawdown"][0]),
                   drought=int(rk["longest_drought"][0]), pay_rate=float((pay[0][sel] > 0).mean()),
                   top5pct_slips_profit_share=float(top.sum() / prof.sum()) if prof.sum() > 0 else None,
                   **required_slips(pnl[dm], stk[dm]))
        for k in (3, 5):
            keep = order[k:]
            row[f"roi_ex{k}"] = float(pnl[bet][keep].sum() / stk[bet][keep].sum()) if stk[bet][keep].sum() else None
        for p in PRICES:
            a, b = other[p]
            row["roi_" + p] = float(a[dm].sum() / b[dm].sum()) if b[dm].sum() else None
        row["roi_pull_sub"] = float(ppnl[dm].sum() / pstk[dm].sum()) if pstk[dm].sum() else None
        out.append(("rule", row))


def pick_rules(cells):
    """frozen choice from the selection window only: smoothed over K-2..K+2 so an isolated peak cannot win."""
    c = cells[cells.price == ("era_hc" if UD else "cons")].copy()
    c = c[c.side == "U"] if UD else c
    if UD:
        c = c[(c.n_2425 >= 200) & (c.n_2526 >= 200)].copy()
        c["sel"] = np.minimum(c.roi_2425, c.roi_2526)
    else:
        c = c[c.n_SEL >= 40].copy()
        c["sel"] = c.roi_SEL
    if not len(c):
        return {}
    keys = ["universe", "rank", "side", "props", "comp", "structure", "n"]
    c["smooth"] = np.nan
    for _, g in c.groupby(keys):
        k = g.k.values
        v = g.sel.values.astype(float)
        c.loc[g.index, "smooth"] = [np.median(v[np.abs(k - x) <= 2]) if (np.abs(k - x) <= 2).sum() >= 4 else np.nan for x in k]
    c = c.dropna(subset=["smooth"])
    out = {}

    def rule(row):
        return {k: (int(row[k]) if k in ("k", "n") else str(row[k])) for k in keys + ["k"]}

    if len(c):
        out["frozen"] = rule(c.sort_values(["smooth", "sel"], ascending=False).iloc[0])
        pref = c[((c.structure.isin(["standard", "max"])) & (c.n <= 3)) | ((c.structure == "flex") & (c.n <= 4))]
        if len(pref):
            out["frozen_small"] = rule(pref.sort_values(["smooth", "sel"], ascending=False).iloc[0])
    return out


# ---------------------------------------------------------------- availability at the close snapshot
def availability(conn, out, rules):
    ctx = G["ctx"]
    df = ctx.df
    cl = P1.read_sql(conn, "SELECT game_date, market_key, player, side, line::float8 AS line, multiplier::float8 AS multiplier, price, "
                           "extract(epoch FROM (commence_time - snapshot_ts))/60 AS mins FROM nba_market.board_snapshots "
                           f"WHERE bookmaker = '{APP}' AND snapshot_label = 'close' AND line IS NOT NULL")
    log(f"close rows: {len(cl):,}; captured after tip and dropped: {int((cl.mins <= 0).sum()):,}")
    cl = cl[~(cl.mins <= 0)]
    cl["date"] = pd.to_datetime(cl.game_date).dt.strftime("%Y-%m-%d")
    names = {p: LB.NN.norm_name(p) for p in cl.player.dropna().unique()}
    cl["nk"] = cl.player.map(names)
    cl["prop"] = [LB.prop_of(LB.base_market(m)) for m in cl.market_key]
    cl["s"] = [LB.side_of(s) for s in cl.side]
    cl["alt"] = cl.market_key.str.endswith("_alternate")
    rows, mains, present = {}, {}, {}
    for r in cl.itertuples(index=False):
        rows[(r.date, r.nk, r.prop, r.s, round(r.line, 1))] = (r.multiplier, r.price, r.mins)
        mains.setdefault((r.date, r.nk, r.prop), []).append((r.alt, r.line))
        present.setdefault(r.date, set()).add(r.nk)
    date = ctx.dates[ctx.d]
    nk = df.name_key.astype(str).values
    prop = df["prop"].astype(str).values
    side = df.side.values
    line = df.line.values.astype(float)
    mult = df.mult.values.astype(float)
    game = df.game_id.astype(str).values
    game_names = {}
    for i in range(ctx.N):
        game_names.setdefault((date[i], game[i]), set()).add(nk[i])

    def status(i):
        d = date[i]
        hit = rows.get((d, nk[i], prop[i], side[i], round(line[i], 1)))
        if hit is not None:
            m, price, mins = hit
            if m is None or m != m:
                m = (1 + 100 / -price if price < 0 else 1 + price / 100) / LB.DEC137 if price == price else np.nan
            if UD and m == m and m < mult[i] - 0.015:
                return "same_line_worse_pay", mins
            if UD and m == m and m > mult[i] + 0.015:
                return "same_line_better_pay", mins
            return "same_line", mins
        other = mains.get((d, nk[i], prop[i]))
        if other:
            base = [l for a, l in other if not a] or [l for _, l in other]
            mid = float(np.median(base))
            worse_for_close = (mid < line[i]) == (side[i] == "U")          # market now favours the side we took
            return ("line_gone_moved_with_side" if worse_for_close else "line_gone_moved_against_side"), np.nan
        here = present.get(d, set())
        if nk[i] in here:
            return "prop_gone", np.nan
        if len(game_names.get((d, game[i]), set()) & here) >= 3:
            return "player_gone", np.nan
        return "no_close_for_game", np.nan

    sets = {}
    for universe in UNIVERSES:
        for k in (6, 16):
            for rank, props in ([("edge", "all")] if UD else [("edge", "all"), ("hr20", "defense")]):
                for side_ in (("U", "O") if UD else ("all",)):
                    sets[f"{universe}|{rank}|{props}|{side_}|top{k}"] = top_legs(pool_of(universe, rank, side_, props), k)
    slip_sets = {}
    for tag, r in rules.items():
        items, _ = rule_items(r)
        if items:
            sets["rule_" + tag] = np.array([i for it in items for i in it[2]])
            slip_sets["rule_" + tag] = items
    late = df.late_capture.values.astype(float)
    mtt = df.mins_to_tip.values.astype(float)
    memo = {}
    wins = dict(G["win"], all=np.ones(ctx.D, bool))
    for label, ix in sets.items():
        for i in ix.tolist():
            if i not in memo:
                memo[i] = status(i)
        st = np.array([memo[i][0] for i in ix.tolist()])
        for w, dm in wins.items():
            m = dm[ctx.d[ix]]
            if not m.any():
                continue
            j, s = ix[m], st[m]
            survive = np.isin(s, ["same_line", "same_line_better_pay", "same_line_worse_pay"])
            row = dict(set=label, window=w, n=int(len(j)), share={str(k): float((s == k).mean()) for k in np.unique(s)},
                       late_capture=float(np.nanmean(late[j])), window_mins_to_tip_med=float(np.nanmedian(mtt[j])),
                       window_within_15=float((mtt[j] <= 15).mean()),
                       close_mins_to_tip_med=float(np.nanmedian([memo[i][1] for i in j.tolist()] or [np.nan])),
                       unplayable=int((df.playable.values[j] == 0).sum()),
                       survive=leg_summary(j[survive]), vanished=leg_summary(j[~survive & (s != "no_close_for_game")]),
                       moved_with=leg_summary(j[s == "line_gone_moved_with_side"]),
                       moved_against=leg_summary(j[s == "line_gone_moved_against_side"]))
            out.append(("avail", row))
        if label in slip_sets:
            items = slip_sets[label]
            pay = grade(items, ctx.Y[:1], "era_hc" if UD else "cons")[0]
            day = np.array([it[0] for it in items])
            full = np.array([all(memo[i][0].startswith(("same_line", "no_close")) for i in it[2]) for it in items])
            for w, dm in wins.items():
                for name, m in (("all_legs_still_on_close", full), ("a_leg_gone_by_close", ~full)):
                    q = m & dm[day]
                    if q.any():
                        out.append(("avail_slips", dict(set=label, window=w, group=name, slips=int(q.sum()),
                                                        share=float(q.sum() / dm[day].sum()), roi=float((pay[q] - 1).mean()))))


# ---------------------------------------------------------------- driver
def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.bool_, bool)):
        return bool(v)
    if isinstance(v, (float, np.floating)):
        return None if not np.isfinite(v) else round(float(v), 5)
    return v


def main():
    import psycopg
    import warnings
    warnings.filterwarnings("ignore")
    conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
    conn.execute("SET statement_timeout = '900s'")
    opts = P1.options()
    ctx = P2.prepare_context(conn, APP, opts)
    df = ctx.df
    G["ctx"] = ctx
    G["L"] = X.make_legs(df, APP)
    G["rules"] = X.rules_for(APP)
    G["structs"] = X.structures_for(APP)
    G["gone"] = X.gone_mask(ctx.tie, ctx.d, X.MEASURED_PULL[APP], 11)
    if UD:
        L2 = X.make_legs(df, APP)
        L2.mult = [m * (1 - P2.UD_DEFAULT_HAIRCUT) if h == 1 else m for m, h in zip(L2.mult, df.ud_def.values)]
        G["L_hc"] = L2
        G["era_of_day"] = [next(n for n, a, b in ERA_CUTS if a <= d <= b) for d in ctx.dates]
    dates = ctx.dates
    per = ctx.day_per
    if UD:
        G["win"] = {"2425": per == 0, "2526": per == 1, "26A": per == 2, "26B": (per == 3) | (per == 4)}
    else:
        G["win"] = {"SEL": (dates >= "2026-10-20") & (dates <= "2026-11-20"), "TEST": (dates >= "2026-11-21") & (dates <= "2026-12-21"),
                    "26A": per == 2, "26B": (per == 3) | (per == 4)}
    log("windows (board days): " + str({k: int(v.sum()) for k, v in G["win"].items()}))
    out = []
    out.append(("meta", dict(dates=[str(dates[0]), str(dates[-1])], legs=int(ctx.N),
                             pmkt_share={f"{s}|{p}": float(np.isfinite(df.p_mkt.values[(df.side.values == s) & (df.per.values == p)]).mean())
                                         for s in ("O", "U") for p in range(5) if ((df.side.values == s) & (df.per.values == p)).any()},
                             unplayable_in_frame=int((df.playable.values == 0).sum()))))

    # ---- replication of the hint strategies exactly as the driver ran them (its test days, simulated pull + sub)
    folds = X.month_folds(dates, 40)
    test = np.zeros(ctx.D, bool)
    for f in folds:
        test |= X.fold_days(dates, f)[1]
    hints = ([("edge", "U", "all", 16, "chunk", "flex", 6), ("edge", "U", "all", 16, "wheel", "flex", 6),
              ("edge", "U", "assists", 6, "chunk", "flex", 5)] if UD else
             [("edge", "all", "all", 16, "chunk", "max", 5), ("hr20", "all", "defense", 6, "chunk", "max", 2)])
    price0 = "today" if UD else "cons"
    for h in hints:
        r = dict(zip(("rank", "side", "props", "k", "comp", "structure", "n"), h), universe="driver")
        for label, pull in (("pull_sub", True), ("no_pull", False)):
            items, _ = rule_items(r, pull)
            items = [it for it in items if test[it[0]]]
            if not items:
                continue
            pnl, stk = day_sums(items, grade(items, ctx.Y[:1], price0)[0])
            out.append(("replicate", dict(rule=r, mode=label, test_from=str(dates[test][0]), **cell_stats(pnl, stk))))
            log(f"replicate {h} {label}: slips {int(stk.sum())} roi {pnl.sum() / stk.sum():+.3f}")

    # ---- neighbourhood grid
    specs = [(u, r, s, p) for u in UNIVERSES for r in RANKS for s in SIDES for p, _ in PROPS]
    cells, pooled_all, plc = [], {}, {}
    with mp.get_context("fork").Pool(int(ENV.get("WORKERS", 4))) as pool:
        for n_done, (spec, rows, pooled, pl) in enumerate(pool.imap_unordered(grid_worker, specs), 1):
            cells += rows
            for price, (a, b) in pooled.items():
                pooled_all[(spec[0], spec[1], spec[2], price)] = (a, b)
            if pl[1]:
                plc[spec[:3]] = pl
            log(f"grid {n_done}/{len(specs)} {spec}: {len(rows)} rows")
    cells = pd.DataFrame(cells)
    for (u, r, s, price), (pnl, stk) in pooled_all.items():
        for w, dm in dict(G["win"], all=np.ones(ctx.D, bool)).items():
            roi, lo, hi = boot(pnl[dm], stk[dm])
            out.append(("family_slips", dict(universe=u, rank=r, side=s, price=price, window=w, roi=roi, lo=lo, hi=hi,
                                             slips=int(stk[dm].sum()))))
    for (u, r, s), (pos, n) in plc.items():
        out.append(("grid_placebo", dict(universe=u, rank=r, side=s, cells=n, real_share_pos=float(pos[0] / n),
                                         shuffle_share_pos_mean=float(pos[1:].mean() / n), shuffle_share_pos_max=float(pos[1:].max() / n),
                                         p=float(((pos[1:] >= pos[0]).sum() + 1) / len(pos)))))
    log("grid done; leg decomposition")
    decompose(out)
    family_test(out)

    # ---- frozen rules
    rules = pick_rules(cells)
    hint = dict(universe="driver", rank="edge", side="U" if UD else "all", props="all", k=16, comp="chunk",
                structure="flex" if UD else "max", n=6 if UD else 5)
    rules["posthoc_hint"] = hint
    if not UD:
        rules["posthoc_hint_hr20"] = dict(universe="driver", rank="hr20", side="all", props="defense", k=6, comp="chunk",
                                          structure="max", n=2)
    else:
        rules["mirror_overs_hint"] = dict(hint, side="O")
        rules["regular_only_hint"] = dict(hint, universe="regular")
    sh = E.Shuffler(E.shuffle_strata(df), 101)
    y = ctx.Y[0]
    G["Yplc"] = np.vstack([y] + [sh(y) for _ in range(int(ENV.get("PLACEBO", 500)))]).astype(np.int8)
    for tag, r in rules.items():
        log(f"rule {tag}: {r}")
        evaluate_rule(tag, r, out)
    log("availability")
    availability(conn, out, rules)
    conn.close()

    for sec, row in out:
        if sec in ("replicate", "rule", "grid_placebo", "family", "avail_slips"):
            print(sec, json.dumps(clean(row)), flush=True)
    if not P1.flag("WRITE", False):
        log("dry run")
        return
    conn = psycopg.connect(ENV["DATABASE_URL"], autocommit=True)
    cols = list(cells.columns)
    typ = {c: "text" if c in ("universe", "rank", "side", "props", "comp", "structure", "price") else
              "int" if c in ("k", "n", "slips", "days", "streak", "drought") or c.startswith("n_") else "real" for c in cols}
    conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_stress_cells (app text, "
                 + ", ".join(f'"{c.lower()}" {typ[c]}' for c in cols) + ")")
    conn.execute("DELETE FROM nba_research.x2_stress_cells WHERE app=%s", (APP,))
    have = P1.columns_of(conn, "nba_research.x2_stress_cells")
    for c in cols:
        if c.lower() not in have:
            conn.execute(f'ALTER TABLE nba_research.x2_stress_cells ADD COLUMN "{c.lower()}" {typ[c]}')
    with conn.cursor() as cur, cur.copy("COPY nba_research.x2_stress_cells (app, " + ", ".join(f'"{c.lower()}"' for c in cols)
                                        + ") FROM STDIN") as cp:
        for rec in cells.itertuples(index=False):
            cp.write_row([APP] + [None if (isinstance(v, float) and not np.isfinite(v)) else
                                  (int(v) if typ[c] == "int" and v is not None else v) for c, v in zip(cols, rec)])
    conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_stress_out (app text, section text, j jsonb)")
    conn.execute("DELETE FROM nba_research.x2_stress_out WHERE app=%s", (APP,))
    with conn.cursor() as cur, cur.copy("COPY nba_research.x2_stress_out (app, section, j) FROM STDIN") as cp:
        for sec, row in out:
            cp.write_row([APP, sec, json.dumps(clean(row))])
    log(f"written: {len(cells):,} cells, {len(out):,} result rows")
    log("DONE")


if __name__ == "__main__":
    main()
