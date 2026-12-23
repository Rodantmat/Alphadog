#!/usr/bin/env python3
"""
X2 Phase 3 driver (research only): composition and structure. From walk-forward leg pools (Phase 2 recipes, thresholds rebuilt
from days before each test window) it builds real slips day by day for every structure 2-6 the app offers, under the confirmed
rules, grades every slip through research_x2_pricing (conservative) and measures each strategy by period.
Writes ONLY nba_research.x2_slips_strategies, x2_slips_daily, x2_slips_sets, x2_slips_legs, x2_slips_runs (rows of this APP + TAG
are replaced), and only when WRITE=1.

Run: workflow nba-research-run.yml, script=research_x2_phase3_slips.py, env="APP=underdog WRITE=1".
All env options: nba/research/X2_ENGINE_SPEC_P2.md.
"""
import json
import os
import re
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
                fallbacks=("sub",), p_source="blend", max_slips_strategy_day=0, max_avg_spread=0, min_slips_store=20, mode="conservative",
                boot_b=500, same_game=False, haircut=P2.UD_DEFAULT_HAIRCUT)
PREFERRED = {"power": (2, 3), "max": (2, 3), "perfect": (2, 3), "standard": (2, 3), "flex": (2, 3, 4), "dynamic": (2, 3, 4)}


# ====================================================================================== pools
def build_policies(ctx, names, M, layers, o, progress=None):
    """layers: x2_layers rows. A policy is (slot, choice): in every fold the base band of that fold plus its filters, with
    thresholds taken from days before the fold. Returns {name: dict(score, p, roi_train, choice)}; score NaN = leg not in pool."""
    col = {c: k for k, c in enumerate(names)}
    rows = layers[(layers.fold != "WF") & (layers.slot != "__RUN__")]
    rank = rows.groupby(["slot", "choice"]).roi_train.mean().reset_index()
    rank = rank.sort_values(["choice", "roi_train", "slot"], ascending=[True, False, True])
    # leak-free order (training ROI only): layered recipes first, then the plain bases, alternating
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
                         pricing_flag=X.structure_flag(app, structure)))
    return rows


def run_slips(ctx, names, M, layers, app, opts=None, progress=None):
    """-> dict(strategies, daily, sets, legs, runs) frames."""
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
    policies = build_policies(ctx, names, M, layers, o, progress)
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
        for k in o["ks"]:
            cache = {}
            for comp in o["comps"]:
                variants = [(s, 0) for s in dict.fromkeys(s for s, _ in structs)] if comp == "addleg" else structs
                for structure, n in variants:
                    ck = (comp, n, structure if (comp == "addleg" or (app == "underdog" and structure == "standard" and n >= 3)) else "")
                    if ck not in cache:
                        cache[ck] = {day: build_day_slips(L, app, order, structure, n, comp, k, rules, p, mode)
                                     for day, order in pools.items()}
                    built = cache[ck]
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
                        if len(items) < o["min_slips_store"]:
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
        if progress and (pi % 10 == 9 or pi == len(policies) - 1):
            progress(f"slips: {pi + 1}/{len(policies)} pools, {len(keys):,} strategies")
    if not keys:
        return dict(strategies=pd.DataFrame(), daily=pd.DataFrame(), sets=pd.DataFrame(), legs=pd.DataFrame(), runs=pd.DataFrame())
    st, runs = measure(ctx, app, keys, np.array(P).T, np.array(S).T, plc, o, policies)
    if alts:
        st = pd.concat([st, pd.DataFrame(alt_rows)], axis=1)
    if same_game:
        st["pricing_flag"] = [(f + "; " if f else "") + f"same-game sensitivity, ud_sg_factor {X.UD_SG_SENSITIVITY}" for f in st.pricing_flag]
    st["grading_note"] = P2.UD_DEFAULT_NOTE if n_default else ""
    st["roi_nopull"] = PN
    st["pull_rate"] = rate
    idx = sorted(used_legs, key=used_legs.get)
    legs = [[L.player[i], L.game[i], L.prop[i], L.side[i], float(ctx.df.line.values[i]), L.line_type[i]] for i in idx]
    return dict(strategies=st, daily=pd.DataFrame(daily),
                sets=pd.DataFrame(dict(set_id=list(sets), blob=list(sets.values()))),
                legs=pd.DataFrame(dict(part=[0], blob=[zlib.compress(json.dumps(legs).encode(), 6)])), runs=runs)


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
                     ("MAX_SLIPS_STRATEGY_DAY", "max_slips_strategy_day"), ("MAX_AVG_SPREAD", "max_avg_spread"), ("PULL_SEED", "pull_seed")):
        if ENV.get(env):
            o[key] = int(ENV[env])
    for env, key in (("PULL_RATE", "pull_rate"), ("P_SOURCE", "p_source"), ("MODE", "mode")):
        if ENV.get(env):
            o[key] = ENV[env]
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
    ctx = P2.prepare_context(conn, app, opts)
    names, M = P2.load_signal_matrix(conn, ctx)
    source = ENV.get("LAYERS", "table")
    if source == "table":
        ltag = ENV.get("LAYERS_TAG", "p2")
        if not re.fullmatch(r"[A-Za-z0-9_-]+", ltag):
            raise SystemExit("bad LAYERS_TAG")
        layers = read_layers(conn, app, ltag)
    else:                                   # base = walk-forward bands without layers; inline = run phase 2 here (smoke tests)
        o2 = P2.options_from_env()
        folds = X.month_folds(ctx.dates, int(ENV.get("WF_TRAIN_DAYS", 40)))
        specs = X.select_bases_recompute(ctx, folds, o2["levels"], None, o2["min_n"], o2["min_days"], o2["maxn"], o2["per_group"],
                                         o2["max_slots"], log=log)
        if not specs:
            raise SystemExit("no walk-forward base bands: more history or lower MIN_N / MIN_DAYS")
        if source == "base":
            o2["beam"], o2["top"] = 1, 0
        layers = P2.run_layers(ctx, names, M, specs, folds, o2, progress=log)
    res = run_slips(ctx, names, M, layers, app, o, progress=log)
    st = res["strategies"]
    if not len(st):
        raise SystemExit("no strategy produced enough slips")
    log(f"{len(st):,} strategies, {int(st.slips.sum()):,} graded slips; pull rate {st.pull_rate.iloc[0]:.3f}")
    pd.set_option("display.width", 260)
    print(res["runs"].to_string(index=False), flush=True)
    cols = ["pool", "pool_width", "composition", "structure", "n", "slips", "spd", "roi", "roi_2526", "roi_26A", "roi_26B", "maxdd",
            "streak", "drought", "roi_ex3", "placebo_p", "p_by"]
    cols += [c for c in ("roi_central", "roi_haircut", "all_less_share") if c in st.columns]
    print(st.sort_values("boot_lo", ascending=False).head(20)[cols].round(3).to_string(index=False), flush=True)
    log(f"bar pass {int(st.bar_pass.sum())}, positive 2025-26 and 2026-27 {int(st.pos_both.sum())}; blobs "
        f"{(res['daily'].blob.map(len).sum() + res['sets'].blob.map(len).sum()) / 1e6:.1f} MB")
    if P1.flag("WRITE", False):
        for table, frame in (("x2_slips_strategies", st), ("x2_slips_daily", res["daily"]), ("x2_slips_sets", res["sets"]),
                             ("x2_slips_legs", res["legs"]), ("x2_slips_runs", res["runs"])):
            frame = frame.copy()
            frame.insert(0, "app", app)
            frame.insert(0, "tag", tag)
            X.write_table(conn, table, frame, app, tag, log)
    else:
        log("dry run (WRITE=1 to store)")
    log("DONE")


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
    o = dict(max_policies=4, ks=(8,), pull_rate=0.0, comps=("chunk", "wheel", "addleg"), min_slips_store=5, boot_b=50)
    res = run_slips(ctx, names, M, lay, "underdog", o)
    st, daily = res["strategies"], res["daily"]
    assert len(st) and st.strategy_id.is_unique and set(daily.strategy_id) == set(st.strategy_id)
    assert set(st.structure) <= {"standard", "flex"} and st[(st.structure == "standard")].n.max() <= 3
    assert (st[(st.structure == "standard") & (st.n == 3)].shape[0] == 0 or
            st[(st.structure == "standard") & (st.n == 3)].pool.str.contains("rebounds|mix").all())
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
    # pulls: fewer or equal slips, never a single leg, and the no-pull figure is the no-pull run's
    res2 = run_slips(ctx, names, M, lay, "underdog", dict(o, pull_rate=0.3, fallbacks=("sub", "drop")))
    s2 = res2["strategies"]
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
    assert (hc.roi_haircut <= hc.roi + 1e-12).all() and (hc.roi_haircut < hc.roi - 1e-4).any() and hc.grading_note.str.len().gt(0).all()
    ctx.df.drop(columns="ud_def", inplace=True)
    bt = E.prepare_legs(raw.assign(app="betr", mult=np.nan, mult_src="missing", line_type="regular"), "betr", E.Opts(), trailing=False)[0]
    cb = X.Ctx(bt, info["dates"], {k: ctx.R[k] for k in ("p_mkt", "hr10")}, 2)
    sb = X.select_bases_recompute(cb, folds, ("sl",), per_group=1, max_slots=4)
    bres = run_slips(cb, names, M, P2.run_layers(cb, names, M, sb, folds, dict(min_layer_n=30, beam=4, top=1)), "betr", o)["strategies"]
    assert {"roi_central", "all_less_share", "roi_allless", "roi_allless_central"} <= set(bres.columns)
    m = bres.roi_allless.notna()
    assert (bres.roi_central >= bres.roi - 1e-12).all() and (bres.roi_allless_central[m] >= bres.roi_allless[m] - 1e-12).all()
    print("ok  slips: legal, regrade to stored P&L, test days only, pull rules, metrics and run-level gates")
    print("ok  slips: one leg per game by default, same-game sensitivity flagged, haircut and conservative/central figures")


if __name__ == "__main__":
    main()
