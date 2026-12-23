#!/usr/bin/env python3
"""
X2 LEADS R1: four pre-registered lead tests (design: nba/research/X2_LEADS_R1.md). Research only.
Reads nba_research.x2_legs, nba_market.board_snapshots / pp_quote / fliff_pickem_board / pp_mined_leg.
Writes ONLY nba_research.x2_leads_results. Env: LEADS=1,2,3,4 ; WRITE=1.
"""
import io
import itertools
import json
import os
import time
from collections import defaultdict

import numpy as np
import pandas as pd
import psycopg

import nba_names as NN
import research_x2_legs_build as B
import research_x2_pricing as P

T0 = time.time()
RNG = np.random.default_rng(20261223)
WRITE = os.environ.get("WRITE", "1") == "1"
BASE = {"prizepicks": 1.845, "underdog": 1.871, "betr": 1.843, "sleeper": 1.0, "fliff": 1.0}
OPEN = {"2024-25": "2024-10-22", "2025-26": "2025-10-21", "2026-27": "2026-10-20"}
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "bovada", "betonlineag", "fanatics", "pinnacle", "novig", "prophetx"]
FAM = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes_made": "threes", "pts_reb": "combo", "pts_ast": "combo",
       "reb_ast": "combo", "pra": "combo", "steals": "defense_tov", "blocks": "defense_tov", "stocks": "defense_tov", "turnovers": "defense_tov"}


def log(m):
    print(f"[{time.time() - T0:6.0f}s] {m}", flush=True)


def read(conn, sql):
    buf = io.BytesIO()
    with conn.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
        for ch in cp:
            buf.write(ch)
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False)
    for c in ("won", "late_capture", "is_alt", "playable"):
        if c in df and not pd.api.types.is_numeric_dtype(df[c]):
            df[c] = df[c].map({"t": True, "f": False, True: True, False: False})
    return df


def emit(conn, lead, tbl, rows):
    rows = [{k: (None if isinstance(v, float) and not np.isfinite(v) else (v.item() if hasattr(v, "item") else v)) for k, v in r.items()}
            for r in rows]
    print(f"\n=== L{lead} {tbl} ({len(rows)} rows)")
    if rows:
        print(pd.DataFrame(rows).to_string(index=False, max_rows=300))
    if WRITE:
        conn.execute("DELETE FROM nba_research.x2_leads_results WHERE lead=%s AND tbl=%s", (lead, tbl))
        with conn.cursor() as cur:
            cur.executemany("INSERT INTO nba_research.x2_leads_results(lead,tbl,ord,row) VALUES (%s,%s,%s,%s)",
                            [(lead, tbl, i, json.dumps(r, default=str)) for i, r in enumerate(rows)])
        conn.commit()


def load(conn, app, cols_extra="", where=""):
    df = read(conn, f"""SELECT game_date, season, app, name_key, player_id, prop, line, side, line_type, is_alt, mult, mult_src, mult_model,
        team, game_id, late_capture, snapshot_ts, won, p_mkt, n_books, hr10, hr20, hr_season, mean10, sd10 {cols_extra}
        FROM nba_research.x2_legs WHERE app='{app}' AND won IS NOT NULL AND coalesce(playable,true) AND line_type<>'promo' {where}""")
    df = df[df.game_date >= df.season.map(OPEN)].reset_index(drop=True)
    df["won"] = df.won.astype(int)
    df["period"] = np.select([df.season == "2024-25", df.season == "2025-26", df.game_date <= "2026-11-08"], ["2425", "2526", "26A"], "26B")
    df["fam"] = df["prop"].map(FAM).fillna("period_other")
    return df


def strata(df, mcol):
    m = pd.to_numeric(df[mcol], errors="coerce") if mcol else pd.Series(1.0, index=df.index)
    bucket = np.round(np.log(m.clip(lower=0.05).fillna(1.0)) / np.log(1.05)).astype(int)
    return df.groupby([df.game_date, df["prop"], df.line_type, df.side, bucket], sort=False).ngroup().values


def shuffles(df, sel_idx, st, k):
    """outcomes of the selected rows under k within-stratum permutations (k x len(sel_idx))."""
    need = np.isin(st, np.unique(st[sel_idx]))
    idx = np.flatnonzero(need)
    idx = idx[np.argsort(st[idx], kind="stable")]
    s = st[idx].astype(np.float64)
    y = df.won.values[idx]
    pos = np.full(len(df), -1)
    pos[idx] = np.arange(len(idx))
    ps = pos[sel_idx]
    out = np.empty((k, len(sel_idx)), dtype=np.int8)
    for i in range(k):
        o = np.argsort(s + RNG.random(len(s)) * 0.999, kind="stable")
        out[i] = y[o][ps]
    return out


def boot(day, profit, stake, b=2000):
    g = pd.DataFrame({"d": day, "p": profit, "s": stake}).groupby("d")[["p", "s"]].sum().values
    if len(g) < 3:
        return (np.nan, np.nan)
    ix = RNG.integers(0, len(g), (b, len(g)))
    r = g[ix, 0].sum(1) / g[ix, 1].sum(1)
    return tuple(np.quantile(r, [0.025, 0.975]))


def flat(df, mask, ret, st, label, ndays=None, k=500, extra=None):
    """flat single-leg metrics of df[mask]; ret = decimal return per leg if it wins."""
    idx = np.flatnonzero(mask)
    r = dict(label, **(extra or {}))
    n = len(idx)
    r.update(n=n)
    if n == 0:
        return r
    d = df.game_date.values[idx]
    y = df.won.values[idx]
    rv = ret[idx]
    pr = y * rv - 1
    days = len(np.unique(d))
    lo, hi = boot(d, pr, np.ones(n))
    r.update(days=days, per_day=round(n / (ndays or days), 1), hit=round(float(y.mean()), 3), ret=round(float(rv.mean()), 3),
             roi=round(float(pr.mean()), 3), lo=round(float(lo), 3), hi=round(float(hi), 3))
    if st is not None and n >= 20:
        yy = shuffles(df, idx, st, k)
        rois = (yy * rv).mean(1) - 1
        r.update(plc_roi=round(float(rois.mean()), 3), plc_p=round(float((rois >= pr.mean() - 1e-12).mean()), 3))
    return r


# ------------------------------------------------------------------ slips
def make_slips(df, mask, score, k):
    d = df[mask].copy()
    d["_s"] = score[mask]
    d = d[d.game_id.notna()].sort_values(["game_date", "_s", "name_key"], ascending=[True, False, True])
    slips = []
    for gd, g in d.groupby("game_date", sort=True):
        rem = list(zip(g.index, g.game_id, g.name_key))
        while len(rem) >= k:
            pick, games, players = [], set(), set()
            for t in rem:
                if t[1] in games or t[2] in players:
                    continue
                pick.append(t)
                games.add(t[1])
                players.add(t[2])
                if len(pick) == k:
                    break
            if len(pick) < k:
                break
            slips.append((gd, [t[0] for t in pick]))
            used = {t[0] for t in pick}
            rem = [t for t in rem if t[0] not in used]
    return slips


def pay_tables(df, slips, app, struct, custom=None):
    tabs = []
    for _, ix in slips:
        legs = []
        for i in ix:
            legs.append({"line_type": "standard", "mult": float(df.at[i, "mult"]) if app != "betr" else 1.0,
                         "side": "more" if df.at[i, "side"] == "O" else "less", "game_id": df.at[i, "game_id"],
                         "team": df.at[i, "team"] if isinstance(df.at[i, "team"], str) else None, "player": df.at[i, "name_key"]})
        k = len(ix)
        t = np.zeros(2 ** k)
        for code in range(2 ** k):
            res = ["hit" if code >> j & 1 else "miss" for j in range(k)]
            if custom:
                t[code] = custom(ix, res)
            else:
                t[code] = P.slip_payout(app, struct, legs, res, mode="conservative")
        tabs.append(t)
    return np.array(tabs)


def risk(days, all_days, pnl):
    s = pd.Series(pnl).groupby(pd.Series(days)).sum().reindex(all_days).fillna(0.0)
    played = pd.Series(pnl).groupby(pd.Series(days)).size().reindex(all_days).fillna(0) > 0
    p = s[played]
    streak = best = 0
    for v in p:
        streak = streak + 1 if v < 0 else 0
        best = max(best, streak)
    eq = s.cumsum().values
    peak = np.maximum.accumulate(np.r_[0, eq])[1:]
    dd = float((peak - eq).max()) if len(eq) else 0
    dr = cur = 0
    top = 0.0
    for v in eq:
        if v > top + 1e-9:
            top, cur = v, 0
        else:
            cur += 1
        dr = max(dr, cur)
    return dict(losing_days=int((p < 0).sum()), days_played=int(len(p)), max_losing_run=best, max_dd=round(dd, 1), drought_days=dr)


def slip_rows(df, mask, score, st, app, struct, k, label, periods, custom=None, K=200):
    out = []
    slips = make_slips(df, mask, score, k)
    if not slips:
        return [dict(label, app=app, structure=f"{struct}{k}", period="all", slips=0)]
    tabs = pay_tables(df, slips, app, struct, custom)
    flatix = np.array([i for _, ix in slips for i in ix])
    pos = df.index.get_indexer(flatix)
    w = 2 ** np.arange(k)
    codes = (df.won.values[pos].reshape(len(slips), k) * w).sum(1)
    ret = tabs[np.arange(len(slips)), codes]
    sh = shuffles(df, pos, st, K)
    days = np.array([d for d, _ in slips])
    for name, pmask in periods.items():
        pdays = sorted(df.game_date[pmask].unique())
        sel = np.isin(days, pdays)
        if not sel.sum():
            continue
        pr = ret[sel] - 1
        lo, hi = boot(days[sel], pr, np.ones(sel.sum()))
        rowix = np.flatnonzero(sel)
        plc = np.array([tabs[rowix, (sh[i].reshape(len(slips), k)[rowix] * w).sum(1)].mean() - 1 for i in range(K)])
        out.append(dict(label, app=app, structure=f"{struct}{k}", period=name, slips=int(sel.sum()),
                        slips_day=round(sel.sum() / len(pdays), 2), roi=round(float(pr.mean()), 3), lo=round(float(lo), 3),
                        hi=round(float(hi), 3), plc_roi=round(float(plc.mean()), 3), plc_p=round(float((plc >= pr.mean() - 1e-12).mean()), 3),
                        **risk(days[sel], pdays, pr)))
    return out


# ------------------------------------------------------------------ Lead 1
def lead1(conn):
    df = load(conn, "prizepicks", where="AND season='2026-27'")
    all_reg = read(conn, """SELECT game_date, name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS std
                            FROM nba_research.x2_legs WHERE app='prizepicks' AND season='2026-27' AND line_type='regular' GROUP BY 1,2,3""")
    df = df[(df.line_type.isin(["goblin", "demon"])) & (np.abs(df.line % 1 - 0.5) < 0.01)]
    df = df[df.game_date >= "2026-10-20"].reset_index(drop=True)
    cov = [dict(line_type=lt, src=s, n=len(g), p_mkt2=int((g.n_books >= 2).sum()), days=g.game_date.nunique(), hit=round(g.won.mean(), 3))
           for (lt, s), g in df.groupby(["line_type", "mult_src"])]
    emit(conn, 1, "coverage", cov)
    c = df[(df.mult_src == "captured") & df.mult.notna()].merge(all_reg, on=["game_date", "name_key", "prop"], how="left").reset_index(drop=True)
    c["dist"] = c.line - c["std"]
    c["pm2"] = c.p_mkt.where(c.n_books >= 2)
    z = (c.mean10 - c.line) / c.sd10.replace(0, np.nan)
    c["z10"] = np.where(c.side == "O", z, -z)
    st = strata(c, "mult")
    ndays = c.game_date.nunique()

    # (a) model error
    m = c[c.mult_model.notna()].copy()
    m["ratio"] = m.mult_model / m.mult
    m["err"] = m.ratio - 1
    rows = [dict(line_type=lt, side=s, n=len(g), ratio_median=round(g.ratio.median(), 3), ratio_mean=round(g.ratio.mean(), 3),
                 p10=round(g.ratio.quantile(.1), 3), p90=round(g.ratio.quantile(.9), 3),
                 roi_quote=round((g.won * g.mult * 1.845 - 1).mean(), 3), roi_model=round((g.won * g.mult_model * 1.845 - 1).mean(), 3))
            for (lt, s), g in m.groupby(["line_type", "side"])]
    emit(conn, 1, "a_model_error", rows)
    m["be_edge"] = m.pm2 * m.mult_model * 1.845
    rows = []
    for lt, g in m.groupby("line_type"):
        res = g.won - g.p_mkt
        for q_ in ["won", "resid", "p_mkt", "hr10", "hr20", "hr_season", "z10", "be_edge", "line"]:
            v = res if q_ == "resid" else g[q_]
            ok = v.notna() & g.err.notna()
            rows.append(dict(line_type=lt, quantity=q_, n=int(ok.sum()),
                             spearman=round(float(g.err[ok].rank().corr(v[ok].rank())), 3) if ok.sum() > 30 else np.nan))
    emit(conn, 1, "a_error_corr", rows)
    rows = []
    for q_ in ["p_mkt", "hr10", "hr20", "hr_season", "z10", "be_edge"]:
        for lt, g in m.groupby("line_type"):
            g = g[g[q_].notna()]
            if len(g) < 100:
                continue
            top = g.groupby(["game_date", "side"])[q_].rank(pct=True) > 0.8
            for nm, s in (("top20", g[top]), ("rest", g[~top])):
                rows.append(dict(rank=q_, line_type=lt, part=nm, n=len(s), ratio_median=round(s.ratio.median(), 3),
                                 ratio_mean=round(s.ratio.mean(), 3), hit=round(s.won.mean(), 3),
                                 roi_quote=round((s.won * s.mult * 1.845 - 1).mean(), 3),
                                 roi_model=round((s.won * s.mult_model * 1.845 - 1).mean(), 3)))
    emit(conn, 1, "a_rank_top", rows)

    # (b) flat ROI at the real quote
    ret = (c.mult * 1.845).values
    bins_d = pd.cut(c.dist, [-99, -5, -2, -0.01, 0.01, 2, 5, 99], labels=["<=-5", "-5..-2", "-2..0", "same", "0..2", "2..5", ">5"])
    bins_p = pd.cut(c.pm2, [0, .15, .25, .35, .45, .55, .65, .75, 1.0])
    for name, key in (("by_type_side", None), ("by_prop", c["prop"]), ("by_distance", bins_d), ("by_pmkt", bins_p)):
        rows = []
        g = [c.line_type, c.side] + ([] if key is None else [key.astype(str)])
        for kv, grp in c.groupby(g, sort=True):
            mk = np.zeros(len(c), bool)
            mk[grp.index] = True
            lab = dict(line_type=kv[0], side=kv[1], **({} if key is None else {"bucket": kv[2]}))
            if mk.sum() >= 40:
                lab["p_mkt"] = round(float(grp.pm2.mean()), 3) if grp.pm2.notna().any() else np.nan
                rows.append(flat(c, mk, ret, st, lab, ndays))
        emit(conn, 1, "b_" + name, rows)

    # (c) rule
    rows = []
    for base in (1.845, 1.732):
        rv = (c.mult * base).values
        ev = c.pm2 * c.mult * base
        for thr in (1.0, 1.03, 1.05):
            for lt in ("goblin", "demon", "both"):
                for part, pm_ in (("all", c.game_date >= "2026"), ("to11-20", c.game_date <= "2026-11-20"),
                                  ("from11-21", c.game_date > "2026-11-20")):
                    if base != 1.845 and part != "all":
                        continue
                    mk = (ev >= thr) & pm_ & ((c.line_type == lt) if lt != "both" else True)
                    rows.append(flat(c, mk.values, rv, st, dict(base=base, thr=thr, line_type=lt, part=part), ndays))
    emit(conn, 1, "c_rule", rows)
    ev = c.pm2 * c.mult * 1.845
    rows = []
    for thr in (1.0, 1.03, 1.05):
        mk = (ev >= thr).fillna(False).values
        for k in (2, 3):
            def custom(ix, res, k=k):
                if any(r != "hit" for r in res):
                    return 0.0
                return P.PP_POWER[k] * float(np.prod([c.at[i, "mult"] for i in ix]))
            rows += slip_rows(c, mk, ev.fillna(0).values, st, "prizepicks", "power", k, dict(thr=thr),
                              {"all": c.game_date >= "2026", "to11-20": c.game_date <= "2026-11-20",
                               "from11-21": c.game_date > "2026-11-20"}, custom=custom)
    emit(conn, 1, "c_slips", rows)

    # how good is product-of-leg-factors against the real slip quote
    qs = read(conn, """SELECT (quoted_at::timestamptz AT TIME ZONE 'America/New_York')::date AS d, n, power::text AS power, legs::text AS legs
                       FROM nba_market.pp_quote WHERE status=200 AND power IS NOT NULL AND legs IS NOT NULL AND quoted_at >= '2026-10-20'""")
    mined = read(conn, """SELECT DISTINCT (quoted_at AT TIME ZONE 'America/New_York')::date AS d, player, pp_stat, base_market, line, side,
                          factor_mined AS f FROM nba_market.pp_mined_leg
                          WHERE quoted_at >= '2026-10-20' AND kind IN ('goblin','demon') AND base_market IS NOT NULL""")
    stat = {r.pp_stat: r.base_market for r in mined.itertuples()}
    mf = {(str(r.d), NN.norm_name(r.player), r.base_market, round(float(r.line), 2), str(r.side)[0].upper()): float(r.f)
          for r in mined.itertuples()}
    rat = defaultdict(list)
    for r in qs.itertuples():
        legs = json.loads(r.legs)
        try:
            full = float(json.loads(r.power)[str(r.n)][str(r.n)])
        except (KeyError, TypeError, ValueError):
            continue
        prod, ng, ok, games = 1.0, 0, True, []
        for lg in legs:
            games.append(lg.get("game"))
            if lg.get("odds") == "standard":
                continue
            f = mf.get((str(r.d), NN.norm_name(lg.get("name")), stat.get(lg.get("stat")), round(float(lg.get("line")), 2),
                        str(lg.get("side"))[0].upper()))
            if f is None:
                ok = False
                break
            prod *= f
            ng += 1
        if ok and ng and int(r.n) in P.PP_POWER:
            rat[(int(r.n), ng, "same_game" if len(set(games)) < len(games) else "diff_games")].append(full / (P.PP_POWER[int(r.n)] * prod))
    rows = [dict(picks=k[0], alt_legs=k[1], games=k[2], quotes=len(v), median=round(float(np.median(v)), 3), mean=round(float(np.mean(v)), 3),
                 p10=round(float(np.quantile(v, .1)), 3), p90=round(float(np.quantile(v, .9)), 3)) for k, v in sorted(rat.items())]
    emit(conn, 1, "d_quote_vs_product", rows)
    # sample size
    rows = []
    for lt in ("goblin", "demon"):
        g = c[c.line_type == lt]
        sel = g[(g.pm2 * g.mult * 1.845) >= 1.0]
        for nm, s in (("all_captured", g), ("rule_1.00", sel)):
            if len(s) < 2:
                continue
            pr = s.won * s.mult * 1.845 - 1
            sd = float(pr.std())
            rows.append(dict(line_type=lt, set=nm, n=len(s), per_day=round(len(s) / ndays, 2), sd=round(sd, 2),
                             need_legs_for_5pct=int((2.8 * sd / 0.05) ** 2), need_days=int((2.8 * sd / 0.05) ** 2 / max(len(s) / ndays, 1e-9))))
    emit(conn, 1, "d_sample_needed", rows)


# ------------------------------------------------------------------ Lead 2
def lead2(conn):
    df = load(conn, "sleeper", where="AND season='2026-27'")
    df = df[df.mult.notna() & (df.mult > 1)].reset_index(drop=True)
    st = strata(df, "mult")
    ret = df.mult.values.astype(float)
    tr = (df.game_date <= "2026-11-20").values
    te = ~tr
    nd = {"choose": df.game_date[tr].nunique(), "test": df.game_date[te].nunique()}
    z = (df.mean10 - df.line) / df.sd10.replace(0, np.nan)

    def past_rate(keys):
        g = df.groupby(keys + ["game_date"]).won.agg(["sum", "count"]).reset_index().sort_values("game_date")
        cs = g.groupby(keys)[["sum", "count"]].cumsum() - g[["sum", "count"]]
        g["r"] = (cs["sum"] / cs["count"]).where(cs["count"] >= 10)
        return df[keys + ["game_date"]].merge(g[keys + ["game_date", "r"]], on=keys + ["game_date"], how="left").r.values
    reg = (df.line_type == "regular").values
    player = past_rate(["name_key"])
    market = past_rate(["prop", "side"]) - 1 / ret
    rules = {
        "R1 points_q1 U regular, mult>=": ((df["prop"] == "points_q1") & (df.side == "U")).values & reg,
        "R2 points O regular, z10>=": ((df["prop"] == "points") & (df.side == "O")).values & reg,
        "R3 reb_ast O regular, hr10>=": ((df["prop"] == "reb_ast") & (df.side == "O")).values & reg,
        "R4 regular, player past hit>=": reg,
        "R5 regular, market past hit - 1/m>=": reg}
    vals = {"R1": (ret, [None, 1.70, 1.78]), "R2": (z.values, [None, 0, 0.5]), "R3": (df.hr10.values, [None, .5, .6, .7]),
            "R4": (player, [None, .55, .60, .65]), "R5": (market, [None, 0, .03, .05])}
    rows = []
    for name, base in rules.items():
        v, grid = vals[name[:2]]
        best, bz = None, -1e9
        for t in grid:
            mk = base & (True if t is None else np.nan_to_num(v, nan=-1e9) >= t - 1e-6)
            n = int((mk & tr).sum())
            if n < 50:
                continue
            pr = df.won.values[mk & tr] * ret[mk & tr] - 1
            zz = pr.sum() / np.sqrt(n) / (pr.std() + 1e-9)
            if zz > bz:
                best, bz = t, zz
        mk = base & (True if best is None else np.nan_to_num(v, nan=-1e9) >= best - 1e-6)
        for part, pmk in (("choose", tr), ("test", te)):
            rows.append(flat(df, mk & pmk, ret, st, dict(rule=name, chosen=str(best), part=part), nd[part]))
    emit(conn, 2, "b_five_rules", rows)
    g = df[tr].assign(pr=df.won[tr] * ret[tr] - 1).groupby(["prop", "side", "line_type"]).pr.agg(["sum", "count", "mean", "std"])
    g = g[g["count"] >= 100].copy()
    g["z"] = g["sum"] / np.sqrt(g["count"]) / g["std"]
    rows = []
    for (pr_, s, lt), r in g.sort_values("z", ascending=False).head(5).iterrows():
        mk = ((df["prop"] == pr_) & (df.side == s) & (df.line_type == lt)).values
        for part, pmk in (("choose", tr), ("test", te)):
            rows.append(flat(df, mk & pmk, ret, st, dict(group=f"{pr_} {s} {lt}", part=part), nd[part]))
    emit(conn, 2, "b_train_only_groups", rows)
    ev = (df.p_mkt.where(df.n_books >= 2) * df.mult)
    mb = pd.cut(df.mult, [1, 1.5, 1.7, 1.85, 2.2, 3, 200]).astype(str)
    rows = []
    for thr in (1.0, 1.03, 1.05):
        sel = (ev >= thr).values
        for lt in ("regular", "alternate", "both"):
            base = sel & (True if lt == "both" else (df.line_type == lt).values)
            for part, pmk in (("all", np.ones(len(df), bool)), ("choose", tr), ("test", te)):
                rows.append(flat(df, base & pmk, ret, st, dict(thr=thr, line_type=lt, part=part), None if part == "all" else nd[part]))
    emit(conn, 2, "c_price_rule", rows)
    rows = []
    for b in sorted(mb.unique()):
        mk = ((ev >= 1.0) & (mb == b)).values
        rows.append(flat(df, mk, ret, st, dict(thr=1.0, mult_bucket=b)))
    emit(conn, 2, "c_price_by_mult", rows)
    # calibration of 1/mult after margin
    two = df.pivot_table(index=["game_date", "name_key", "prop", "line"], columns="side", values="mult", aggfunc="first").dropna()
    over = (1 / two.O + 1 / two.U).rename("over_round").reset_index()
    d2 = df.merge(over, on=["game_date", "name_key", "prop", "line"], how="left")
    med = float(over.over_round.median())
    d2["devig"] = (1 / d2.mult) / d2.over_round.fillna(med)
    mb2 = pd.cut(d2.mult, [1, 1.3, 1.5, 1.7, 1.85, 2.2, 3, 5, 200]).astype(str)
    rows = []
    for (lt, b), g in d2.groupby([d2.line_type, mb2], sort=True):
        if len(g) < 100:
            continue
        rows.append(dict(line_type=lt, mult_bucket=b, n=len(g), two_sided=round(g.over_round.notna().mean(), 2),
                         margin=round(float(g.over_round.mean() - 1), 3) if g.over_round.notna().any() else np.nan,
                         implied_raw=round((1 / g.mult).mean(), 3), implied_devig=round(g.devig.mean(), 3), hit=round(g.won.mean(), 3),
                         p_mkt=round(float(g.p_mkt.mean()), 3), roi=round((g.won * g.mult - 1).mean(), 3)))
    emit(conn, 2, "d_calibration", rows)


# ------------------------------------------------------------------ Lead 3
def lead3(conn):
    df = load(conn, "betr", where="AND line_type='regular'")
    st = strata(df, None)
    ret = np.full(len(df), 1.843)
    nd = df.groupby("season").game_date.nunique().to_dict()
    pm = df.p_mkt.values
    nb = df.n_books.fillna(0).values
    fams = ["all"] + sorted(df.fam.unique())

    def mask(t, k, side, fam):
        mk = (np.nan_to_num(pm, nan=0) >= t - 1e-6) & (nb >= k)
        if side != "both":
            mk &= (df.side == side).values
        if fam != "all":
            mk &= (df.fam == fam).values
        return mk
    ssn = {s: (df.season == s).values for s in ("2025-26", "2026-27")}
    rows = []
    for t in (.55, .57, .60, .62):
        for k in (2, 3):
            for s, sm in ssn.items():
                rows.append(flat(df, mask(t, k, "both", "all") & sm, ret, st, dict(p=t, books=k, season=s), nd[s]))
    emit(conn, 3, "a_thresholds", rows)
    rows = []
    for side in ("O", "U"):
        for fam in fams:
            for s, sm in ssn.items():
                rows.append(flat(df, mask(.57, 2, side, fam) & sm, ret, st, dict(side=side, fam=fam, season=s), nd[s]))
    emit(conn, 3, "a_side_family_057", rows)
    cells = list(itertools.product((.55, .57, .60, .62), (2, 3), ("O", "U", "both"), fams))
    rows, chosen = [], {}
    for a, b in (("2025-26", "2026-27"), ("2026-27", "2025-26")):
        best, bz = None, -1e9
        for c in cells:
            mk = mask(*c) & ssn[a]
            n = mk.sum()
            if n < 100:
                continue
            pr = df.won.values[mk] * 1.843 - 1
            zz = pr.sum() / np.sqrt(n) / pr.std()
            if zz > bz:
                best, bz = c, zz
        chosen[a] = best
        if best is None:
            rows.append(dict(chosen_on=a, cell="no cell with n>=100 on this season", part="none", season=a, n=0))
            continue
        for part, s in (("choose", a), ("test", b)):
            rows.append(flat(df, mask(*best) & ssn[s], ret, st,
                             dict(chosen_on=a, cell=f"p>={best[0]} books>={best[1]} {best[2]} {best[3]}", part=part, season=s), nd[s]))
    emit(conn, 3, "b_choose_measure", rows)
    periods = {p: (df.period == p) for p in ("2526", "26A", "26B")}
    periods["2627"] = df.season == "2026-27"
    rows = []
    score = np.nan_to_num(pm, nan=0) + 1e-6 * nb
    sets = [("fixed p>=.57 b>=2", mask(.57, 2, "both", "all"), periods)]
    if chosen.get("2025-26"):
        sets.append(("chosen on 2526 " + str(chosen["2025-26"]), mask(*chosen["2025-26"]), periods))
    for name, mk, pers in sets:
        for struct, k in (("perfect", 2), ("perfect", 3), ("flex", 3), ("flex", 4), ("flex", 5)):
            rows += slip_rows(df, mk, score, st, "betr", struct, k, dict(rule=name), pers)
    emit(conn, 3, "c_slips", rows)


# ------------------------------------------------------------------ Lead 4
def okey(s):
    k = NN.norm_name(s)
    return B.OVERRIDES.get(k, k)


def month_end(mm):
    return str(pd.Period(mm, "M").end_time.date())


def book_lines(conn, a, b):
    """consensus per (date, key, prop): line, p_over at it, books; and the rung ladder per (date,key,prop): lines, p_over."""
    df = read(conn, f"""SELECT game_date, bookmaker AS book, market_key, player, side, line, price, snapshot_ts, fetched_at, commence_time, event_id
        FROM nba_market.board_snapshots WHERE game_date BETWEEN '{a}' AND '{b}' AND bookmaker IN ({','.join(repr(x) for x in BOOKS)})
        AND snapshot_label='window' AND line IS NOT NULL AND price IS NOT NULL AND market_key NOT LIKE '%promo%'""")
    if not len(df):
        return None, None
    for c in ("snapshot_ts", "fetched_at", "commence_time"):
        df[c] = pd.to_datetime(df[c], utc=True, format="ISO8601")
    df["tip"] = df.commence_time
    df["first_tip"] = df.groupby("game_date").commence_time.transform("min")
    df = B.select_capture(df)
    u = df.player.unique()
    df["key"] = df.player.map(dict(zip(u, [okey(x) for x in u])))
    mk = df.market_key.unique()
    df["prop"] = df.market_key.map(dict(zip(mk, [B.prop_of(B.base_market(x)) for x in mk])))
    df["alt"] = df.market_key.str.endswith("_alternate")
    pr = df.price.astype(float)
    df = df[(pr != 0) & (pr > -100000)].copy()
    pr = df.price.astype(float)
    df["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
    df["s"] = np.where(df.side.str.lower().str[0].isin(["o", "y"]), "O", "U")
    ix = ["game_date", "key", "prop", "line", "book"]
    w = df.sort_values("alt").drop_duplicates(ix + ["s"]).set_index(ix + ["s"]).ip.unstack("s")
    for c in ("O", "U"):
        if c not in w:
            w[c] = np.nan
    ismain = (~df.alt).groupby([df[c] for c in ix]).any()
    w = w.join(ismain.rename("main")).reset_index()
    two = w.O.notna() & w.U.notna()
    w["p"] = np.where(two, w.O / (w.O + w.U), np.where(w.O.notna(), w.O / 1.07, 1 - w.U / 1.07))
    m = w[two & w["main"].astype(bool)].copy()
    m["dist"] = (m.p - 0.5).abs()
    m = m.sort_values("dist").drop_duplicates(["game_date", "key", "prop", "book"])
    cons = m.groupby(["game_date", "key", "prop"]).agg(cline=("line", "median"), cp=("p", "median"), cbooks=("book", "nunique")).reset_index()
    cons = cons[cons.cbooks >= 2]
    lad = w.groupby(["game_date", "key", "prop", "line"]).p.median().reset_index()
    return cons, lad


def add_consensus(conn, apps):
    cache_c, cache_l = [], []
    months = sorted(set(d[:7] for a in apps.values() for d in a.game_date.unique()))
    want = pd.concat([a[["game_date", "key", "prop"]] for a in apps.values()]).drop_duplicates()
    for mm in months:
        cons, lad = book_lines(conn, mm + "-01", month_end(mm))
        if cons is None:
            continue
        cache_c.append(cons.merge(want, on=["game_date", "key", "prop"]))
        cache_l.append(lad.merge(want, on=["game_date", "key", "prop"]))
        log(f"books {mm}: consensus {len(cache_c[-1]):,}")
    cons = pd.concat(cache_c, ignore_index=True)
    lad = pd.concat(cache_l, ignore_index=True).sort_values("line")
    ladd = {k: (g.line.values, g.p.values) for k, g in lad.groupby(["game_date", "key", "prop"], sort=False)}
    for name, df in apps.items():
        df = df.merge(cons, on=["game_date", "key", "prop"], how="left")
        pa = np.full(len(df), np.nan)
        how = np.full(len(df), "none", dtype=object)
        for i, (d, k, p, line) in enumerate(zip(df.game_date, df.key, df["prop"], df.line)):
            v = ladd.get((d, k, p))
            if v is None:
                continue
            ls, ps = v
            j = np.flatnonzero(np.abs(ls - line) < 0.01)
            if len(j):
                pa[i], how[i] = ps[j[0]], "exact"
            else:
                pa[i] = np.interp(line, ls, ps)
                how[i] = "interp" if ls[0] < line < ls[-1] else "nearest"
        df["p_over_app"] = pa
        df["p_how"] = how
        df["gap"] = df.line - df.cline
        apps[name] = df
    return apps


def close_board(conn, app, dates):
    """(date, key, prop, side, line) rows still on the app at the close snapshot."""
    if app == "fliff":
        d = read(conn, f"""SELECT game_date, player, prop, line, option_type, snapshot_ts FROM nba_market.fliff_pickem_board
                           WHERE label='close' AND game_date BETWEEN '{dates[0]}' AND '{dates[-1]}'""")
        if not len(d):
            return None
        d = d[d.snapshot_ts == d.groupby("game_date").snapshot_ts.transform("max")].copy()
        d["side"] = np.where(d.option_type == 0, "O", "U")
    else:
        books = {"prizepicks": ["prizepicks"], "underdog": ["underdog"], "sleeper": ["sleeper"], "betr": ["betr", "betr_us_dfs"]}[app]
        parts = []
        for mm in sorted(set(x[:7] for x in dates)):
            x = read(conn, f"""SELECT game_date, market_key, player, side, line, fetched_at, snapshot_ts, event_id
                FROM nba_market.board_snapshots WHERE game_date BETWEEN '{mm}-01' AND '{month_end(mm)}'
                AND bookmaker IN ({','.join(repr(v) for v in books)}) AND snapshot_label='close'
                AND market_key NOT LIKE '%alternate%' AND market_key NOT LIKE '%promo%' AND line IS NOT NULL""")
            if len(x):
                live = x.event_id.astype(str).str.startswith("live-")
                lv = x[live]
                lv = lv[lv.fetched_at == lv.groupby("game_date").fetched_at.transform("max")]
                parts.append(pd.concat([x[~live], lv]))
        if not parts:
            return None
        d = pd.concat(parts)
        d["side"] = np.where(d.side.astype(str).str.lower().str[0].isin(["o", "y", "m", "h"]), "O", "U")
        d["prop"] = d.market_key.map(lambda m: B.prop_of(B.base_market(m)))
    d["key"] = d.player.map(okey)
    return d[["game_date", "key", "prop", "side", "line"]].drop_duplicates()


def lead4(conn):
    apps = {}
    for app in ("prizepicks", "underdog", "betr", "sleeper", "fliff"):
        df = load(conn, app, where="AND NOT coalesce(is_alt,false)" + (" AND line_type='regular'" if app != "underdog" else ""))
        if app != "betr":
            df = df[df.mult.notna()]
        df = df.copy()
        df["key"] = df.name_key.map(lambda k: B.OVERRIDES.get(k, k))
        apps[app] = df.reset_index(drop=True)
        log(f"{app}: {len(df):,} main-line legs")
    apps = add_consensus(conn, apps)
    cov, flats, picks, slips, surv = [], [], [], [], []
    for app, df in apps.items():
        df = df.reset_index(drop=True)
        st = strata(df, None if app == "betr" else "mult")
        ret = np.full(len(df), BASE[app]) if app == "betr" else df.mult.values.astype(float) * BASE[app]
        g = df.gap.values
        o = (df.side == "O").values
        fav = np.where(o, -g, g)          # positive = line softer for this side
        lean = np.where(o, df.cp > 0.5, df.cp < 0.5).astype(bool)
        pside = np.where(o, df.p_over_app, 1 - df.p_over_app)
        for per, s in df.groupby("period"):
            cov.append(dict(app=app, period=per, legs=len(s), matched=round(s.cline.notna().mean(), 3),
                            gap_ge05=round((s.gap.abs() >= .5).mean(), 4), gap_ge1=round((s.gap.abs() >= 1).mean(), 4),
                            gap_ge15=round((s.gap.abs() >= 1.5).mean(), 4)))
        periods = {p: (df.period == p).values for p in ("2425", "2526", "26A", "26B") if (df.period == p).any()}
        nd = {p: df.game_date[m].nunique() for p, m in periods.items()}
        for t in (0.5, 1.0, 1.5):
            for ln in (False, True):
                base = (np.nan_to_num(fav, nan=-99) >= t - 1e-6) & (lean if ln else True)
                for p, pm_ in periods.items():
                    mk = base & pm_
                    idx = np.flatnonzero(mk)
                    extra = {}
                    if len(idx):
                        extra = dict(p_book_side=round(float(np.nanmean(pside[idx])), 3) if np.isfinite(pside[idx]).any() else np.nan,
                                     exact_price=round(float((df.p_how.values[idx] == "exact").mean()), 2),
                                     over_share=round(float(o[idx].mean()), 2),
                                     late=round(float(df.late_capture.values[idx].astype(float).mean()), 3))
                    flats.append(flat(df, mk, ret, st, dict(app=app, t=t, lean=ln, fam="all", period=p), nd[p], extra=extra))
                if ln:
                    continue
                for fam in sorted(df.fam.unique()):
                    for p, pm_ in periods.items():
                        mk = base & pm_ & (df.fam == fam).values
                        if mk.sum() >= 30:
                            flats.append(flat(df, mk, ret, st, dict(app=app, t=t, lean=ln, fam=fam, period=p), nd[p]))
        # choose on earlier, measure later
        if app in ("prizepicks", "underdog", "betr"):
            tr = (df.period == "2526").values
            te = df.period.isin(["26A", "26B"]).values
            names = ("2526", "2627")
        else:
            tr = (df.game_date <= "2026-11-20").values
            te = ~tr
            names = ("to11-20", "from11-21")
        best, bz = None, -1e9
        for t, ln, fam in itertools.product((0.5, 1.0, 1.5), (False, True), ["all"] + sorted(df.fam.unique())):
            mk = (np.nan_to_num(fav, nan=-99) >= t - 1e-6) & (lean if ln else True) & tr & \
                 (True if fam == "all" else (df.fam == fam).values)
            n = mk.sum()
            if n < 100:
                continue
            pr = df.won.values[mk] * ret[mk] - 1
            zz = pr.sum() / np.sqrt(n) / pr.std()
            if zz > bz:
                best, bz = (t, ln, fam), zz
        bmask = None
        if best:
            t, ln, fam = best
            bmask = (np.nan_to_num(fav, nan=-99) >= t - 1e-6) & (lean if ln else True) & \
                    (True if fam == "all" else (df.fam == fam).values)
            for part, pm_, nm in (("choose", tr, names[0]), ("test", te, names[1])):
                picks.append(flat(df, bmask & pm_, ret, st, dict(app=app, cell=f"t={t} lean={ln} {fam}", part=part, period=nm),
                                  df.game_date[pm_].nunique()))
        prim = np.nan_to_num(fav, nan=-99) >= 1.0 - 1e-6
        score = np.nan_to_num(fav, nan=0) + 0.01 * np.nan_to_num(pside, nan=0.5)
        structs = {"prizepicks": [("power", 2), ("power", 3), ("flex", 3), ("flex", 4)],
                   "underdog": [("standard", 2), ("flex", 3), ("flex", 4)],
                   "betr": [("perfect", 2), ("perfect", 3), ("flex", 3), ("flex", 4)],
                   "sleeper": [("max", 2), ("max", 3), ("flex", 3), ("flex", 4)],
                   "fliff": [("max", 2), ("max", 3)]}[app]
        sper = {p: pd.Series(m, index=df.index) for p, m in periods.items()}
        for rname, mk in (("fixed t>=1", prim), ("chosen " + str(best), bmask)):
            if mk is None:
                continue
            for struct, k in structs:
                try:
                    slips += slip_rows(df, mk, score, st, app, struct, k, dict(rule=rname), sper, K=100)
                except Exception as e:  # noqa: BLE001
                    log(f"slips {app} {struct}{k}: {e!r}")
        emit(conn, 4, "coverage", cov)
        emit(conn, 4, "a_flat", flats)
        emit(conn, 4, "b_choose_measure", picks)
        emit(conn, 4, "c_slips", slips)
        # survival to close
        cl = close_board(conn, app, sorted(df.game_date.unique()))
        if cl is not None and len(cl):
            have_day = set(cl.game_date)
            exact = set(zip(cl.game_date, cl.key, cl["prop"], cl.side, cl.line.round(2)))
            anyl = defaultdict(list)
            for r in zip(cl.game_date, cl.key, cl["prop"], cl.side, cl.line):
                anyl[r[:4]].append(r[4])
            has = df.game_date.isin(have_day).values
            keys = list(zip(df.game_date, df.key, df["prop"], df.side, df.line.round(2)))
            same = np.array([k in exact for k in keys])
            present = np.array([k[:4] in anyl for k in keys])
            toward = np.full(len(df), np.nan)
            for i, k in enumerate(keys):
                if k[:4] in anyl and np.isfinite(g[i]):
                    new = min(anyl[k[:4]], key=lambda x: abs(x - k[4]))
                    toward[i] = float(abs(new - df.cline.iat[i]) < abs(k[4] - df.cline.iat[i]) - 1e-9)
            matched = df.cline.notna().values
            for grp, mk in (("gap>=1 favourable", prim), ("gap>=0.5 favourable", np.nan_to_num(fav, nan=-99) >= .5 - 1e-6),
                            ("no gap", matched & (np.abs(np.nan_to_num(g, nan=99)) < .25))):
                for p, pm_ in periods.items():
                    idx = np.flatnonzero(mk & pm_ & has)
                    if len(idx) < 20:
                        continue
                    y = df.won.values[idx]
                    row = dict(app=app, group=grp, period=p, n=len(idx),
                               late_capture=round(float(df.late_capture.values[idx].astype(float).mean()), 3),
                               prop_side_still_up=round(float(present[idx].mean()), 3), same_line_at_close=round(float(same[idx].mean()), 3),
                               moved_toward_consensus=round(float(np.nanmean(toward[idx])), 3) if np.isfinite(toward[idx]).any() else np.nan)
                    for nm, sm in (("kept", same[idx]), ("changed_or_gone", ~same[idx])):
                        row[f"n_{nm}"] = int(sm.sum())
                        row[f"roi_{nm}"] = round(float((y[sm] * ret[idx][sm] - 1).mean()), 3) if sm.sum() >= 20 else np.nan
                    surv.append(row)
        emit(conn, 4, "d_close", surv)


def main():
    with psycopg.connect(os.environ["DATABASE_URL"]) as conn:
        conn.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_leads_results (lead int, tbl text, ord int, row jsonb, "
                     "made timestamptz DEFAULT now())")
        conn.commit()
        for n in os.environ.get("LEADS", "1,2,3,4").split(","):
            log(f"lead {n}")
            {"1": lead1, "2": lead2, "3": lead3, "4": lead4}[n](conn)
            conn.commit()
    log("done")


if __name__ == "__main__":
    main()
