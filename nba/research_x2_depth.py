#!/usr/bin/env python3
"""X2 DEPTH: shape of single-leg edge against daily rank depth, regular lines (research only, NBA).
Reads x2_legs, x2_settle_legs (official status), x2_base2 / x2_avail_minutes through research_x2_final (imported, not run),
x2_baseline_v2 through research_x2_forward.Baseline (imported, not run). Writes only nba_research.x2_depth_out.
env: STAGE=dev (nothing after 2026-06-30 is loaded) | final (adds 2026-27). Doc: nba/research/X2_DEPTH_R1.md."""
import io, json, os, sys, time, warnings
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import research_x2_final as F  # noqa: E402

warnings.filterwarnings("ignore")
STAGE = os.environ.get("STAGE", "dev")
assert STAGE in ("dev", "final")
HI = "2026-06-30" if STAGE == "dev" else "2026-12-31"
T0 = time.time()
BOOT = 2000
MAXR = 100
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]
BANDS = [(1, 3), (4, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 40), (41, 60), (61, 100)]
NCAP = [5, 10, 15, 20, 25, 30, 40, 50, 60, 80, 100]
PTHR = [0, .50, .52, .53, .54, .55, .56, .57, .58, .60, 1.01]
PCT = [0, .02, .05, .10, .15, .20, .30, .50, 1.01]
OUT = []


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    def c(v):
        if isinstance(v, (np.floating, float)):
            return None if not np.isfinite(v) else round(float(v), 5)
        if isinstance(v, np.integer):
            return int(v)
        return v
    OUT.append((STAGE, section, json.dumps({k: c(v) for k, v in r.items()})))


def prop_group(bp, prop):
    if bp is None or not isinstance(bp, str):
        return "other"
    if bp.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")):
        return "period"
    return {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes", "pra": "combos", "pr": "combos", "pa": "combos",
            "ra": "combos", "fantasy": "fantasy", "stl": "stl_blk_stocks", "blk": "stl_blk_stocks", "stocks": "stl_blk_stocks",
            "oreb": "oreb_dreb", "dreb": "oreb_dreb", "tov": "tov_fouls", "pf": "tov_fouls", "fga": "shot_volume",
            "fgm": "shot_volume", "fta": "shot_volume", "ftm": "shot_volume", "fg2a": "shot_volume", "fg2m": "shot_volume",
            "fg3a": "shot_volume"}.get(bp, "other")


def push_prob(U, B):
    """P(exactly the line) on whole lines from the unadjusted base2 mean / phi and its calibration map; 0 on half lines and gamma."""
    n = len(U)
    pc = {p: i for i, p in enumerate(B["props"])}
    bt = pd.MultiIndex.from_arrays([B["t"].d.values, B["t"].pid.values.astype(float)])
    bi = bt.get_indexer(pd.MultiIndex.from_arrays([U.d.values, U.pid.values.astype(float)]))
    pi = U.bp.map(pc).values.astype(float)
    line = U.line.values.astype(float)
    out = np.zeros(n)
    sel = (bi >= 0) & np.isfinite(pi) & (np.abs(line - np.round(line)) < 1e-6)
    idx = np.flatnonzero(sel)
    if not len(idx):
        return out
    p = pi[idx].astype(int)
    mu, phi = B["mean"][bi[idx], p], B["phi"][bi[idx], p]
    ok = np.isfinite(mu) & np.isfinite(phi) & (np.array([d != "gamma" for d in B["dist"]])[p])
    idx, p, mu, phi = idx[ok], p[ok], mu[ok], phi[ok]
    G = np.tile(np.linspace(0, 1, 51), (len(idx), 1))
    cg = {k: (v.mu_from.values.astype(float), F.parse_arr(v.g, 51)) for k, v in B["cal"].groupby(["prop_id", "month"])}
    months = U.d.str[:7].values[idx]
    for (pp_, m), ix in pd.DataFrame({"p": p, "m": months}).groupby(["p", "m"]).indices.items():
        if (pp_, m) not in cg:
            continue
        fr, maps = cg[(pp_, m)]
        G[ix] = maps[np.clip(np.searchsorted(fr, mu[ix], side="right") - 1, 0, len(fr) - 1)]

    def g(u):
        x = np.clip(np.nan_to_num(u), 0, 1) * 50
        i = np.minimum(x.astype(int), 49)
        f = x - i
        r = np.arange(len(u))
        return G[r, i] * (1 - f) + G[r, i + 1] * f
    isg = np.zeros(len(idx), bool)
    lv = line[idx]
    out[idx] = np.clip(g(F.cdf_raw(isg, mu, phi, lv)) - g(F.cdf_raw(isg, mu, phi, lv - 1)), 0, .6)
    return out


# ------------------------------------------------------------------ data
SQL = """SELECT l.game_date d, l.season, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult,
 l.mult_src, l.mult_model, l.p_mkt, l.n_books, s.status::text status
 FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s USING (game_date, app, name_key, prop, line, side)
 WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.playable IS NOT FALSE AND l.line_type='regular' AND l.is_alt IS NOT TRUE
 AND l.app IN ('prizepicks','underdog','betr','sleeper','fliff') AND l.player_id IS NOT NULL"""


def load():
    c = F.conn()
    B = F.load_base(c, f"game_date BETWEEN '2024-10-01' AND '{HI}'")
    PHID = F.phi_defaults(B)
    g = F.q(c, f"SELECT game_date d, player_id pid, game_id FROM nba_research.x2_base2 WHERE game_date<='{HI}'")
    g = g.drop_duplicates(["d", "pid"])
    slate = g.groupby("d").game_id.nunique()
    info = B["t"].merge(g, on=["d", "pid"], how="left")
    info = info.assign(pid=info.pid.astype(float))
    v2 = None
    try:
        import research_x2_forward as FW
        FW.B2.update(F.LEG2)   # in-memory only: the tracker's map lacks the combos and threes
        v2 = FW.Baseline("x2_baseline_v2")
    except Exception as e:
        log("x2_baseline_v2 ordering not available:", type(e).__name__, str(e)[:200])
    months = [str(p) for p in pd.period_range("2024-10", HI[:7], freq="M")]
    parts = []
    for m in months:
        a = m + "-01"
        b = str((pd.Period(m, freq="M") + 1).start_time.date() - pd.Timedelta(days=1))
        raw = F.q(c, SQL.format(a=a, b=b))
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
        L = F.build(raw, B, PHID)
        L["push"] = push_prob(L, B)
        L["p_v2"] = np.nan
        if v2 is not None:
            try:
                q = pd.DataFrame({"game_date": L.d.astype(str), "player_id": L.pid, "prop": L["prop"], "line": L.line}, index=L.index)
                po = v2.p_over(q)
                L["p_v2"] = np.where(L.side == "O", po, 1 - po)
                v2.cache.clear()
            except Exception as e:
                log("v2 failed for", m, type(e).__name__, str(e)[:200])
        L = L[np.isfinite(L.p_adj)]
        parts.append(L[["d", "season", "app", "nk", "pid", "prop", "bp", "line", "side", "mult", "p_mkt", "status", "p_adj", "p_core",
                        "z", "push", "p_v2"]].copy())
        log(m, "legs", len(raw), "with baseline", len(parts[-1]))
    X = pd.concat(parts, ignore_index=True)
    X["pid"] = X.pid.astype(float)
    X = X.merge(info[["d", "pid", "exp_min", "game_id"]].drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    X["n_games"] = X.d.map(slate)
    return X


def prepare(X):
    o = (X.side == "O").values
    X["s"] = np.where(o, X.p_adj, 1 - X.p_adj)
    X["s_core"] = np.where(o, X.p_core, 1 - X.p_core)
    m = X.mult.values.astype(float)
    okm = np.isfinite(m) & (m > 0)
    app = X.app.values
    be = np.full(len(X), np.nan)
    be[app == "prizepicks"] = 6 ** (-1 / 3)
    be[app == "betr"] = 6 ** (-1 / 3)
    ud = app == "underdog"
    be[ud] = 6.5 ** (-1 / 3) / np.where(okm, m, 1.0)[ud]
    dec = np.isin(app, ["sleeper", "fliff"]) & okm
    be[dec] = 1 / m[dec]
    X["be"] = be
    X = X[np.isfinite(X.be)].reset_index(drop=True)
    st = X.status.values
    X["w"] = (st == "W").astype(float)
    X["l"] = (st == "L").astype(float)
    X["t"] = (st == "T").astype(float)
    X["v"] = (st == "V").astype(float)
    X["ret"] = np.where(st == "W", 1 / X.be - 1, np.where(st == "L", -1.0, 0.0))
    X["grp"] = [prop_group(b, p) for b, p in zip(X.bp, X["prop"])]
    X["whole"] = np.where(np.abs(X.line - np.round(X.line)) < 1e-6, "whole", "half")
    X["priced"] = np.where(np.isfinite(X.p_mkt), "priced", "unpriced")
    X["slate"] = pd.cut(X.n_games, [0, 4, 7, 9, 99], labels=["g01_04", "g05_07", "g08_09", "g10p"]).astype(str)
    X["mins"] = pd.cut(X.exp_min, [-1, 20, 28, 32, 99], labels=["m_u20", "m20_28", "m28_32", "m32p"]).astype(str)
    return X


def calibrate(X):
    """walk-forward logistic recalibration of the side score: month M is fitted on earlier months only (one leg per player-day)."""
    X["cal"] = np.nan
    one = X.sort_values(["d", "app", "side", "nk", "s"], ascending=[True, True, True, True, False], kind="stable").drop_duplicates(["d", "app", "side", "nk"])
    mon_one, mon_all = one.d.str[:7], X.d.str[:7]
    for m in sorted(mon_all.unique()):
        for side in ("U", "O"):
            prior = one[(mon_one < m) & (one.side == side) & ((one.w + one.l) > 0)]
            for app in APPS:
                tg = (mon_all == m) & (X.side == side) & (X.app == app)
                if not tg.any():
                    continue
                tr = prior[prior.app == app]
                if len(tr) < 5000:
                    tr = prior
                if len(tr) < 2000:
                    continue
                A = np.column_stack([np.ones(len(tr)), F.logit(tr.s.values)])
                b = F.newton(A, tr.w.values, np.ones(len(tr)), np.array([0., 1.]), 10.0)
                A2 = np.column_stack([np.ones(int(tg.sum())), F.logit(X.s.values[tg.values])])
                X.loc[tg, "cal"] = 1 / (1 + np.exp(-(A2 @ b)))
    return X


# ------------------------------------------------------------------ orderings
def rank_pool(P, kind):
    """P: one app x side. -> one row per player-day with column r (1 = best)."""
    P = P.copy()
    if kind == "base":
        P["key"] = P.s
    elif kind == "tie_pwin":
        P["key"] = P.s * (1 - P.push)
    elif kind == "ev_raw":
        P["key"] = P.s / P.be
    elif kind == "ev_cal":
        P = P[np.isfinite(P.cal)]
        P["key"] = P.cal / P.be
    elif kind == "gap_sd":
        P["key"] = np.where(P.side == "U", 1, -1) * P.z + 1e-6 * P.s
    elif kind == "half_only":
        P = P[P.whole == "half"]
        P["key"] = P.s
    elif kind == "raw_base2":
        P["key"] = P.s_core
    elif kind == "base_v2":
        P = P[np.isfinite(P.p_v2)]
        P["key"] = P.p_v2
    elif kind == "mkt_avg":
        P = P[np.isfinite(P.p_mkt)]
        gd = P.groupby("d")
        P["key"] = (gd.s.rank(pct=True) + gd.p_mkt.rank(pct=True)) / 2 + 1e-6 * P.s
    elif kind == "interleave":
        P = P.sort_values(["d", "s", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
        P = P.drop_duplicates(["d", "nk", "grp"])
        P["key"] = P.s - (P.groupby(["d", "grp"]).cumcount() + 1)
    P = P[np.isfinite(P.key)]
    P = P.sort_values(["d", "key", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    P["r"] = P.groupby("d").cumcount() + 1
    P["npool"] = P.groupby("d").r.transform("max")
    return P


ORDERS = ["base", "tie_pwin", "ev_raw", "ev_cal", "interleave", "gap_sd", "mkt_avg", "half_only", "raw_base2", "base_v2"]
COLS = ["w", "l", "t", "v", "ret"]


def periods(P):
    out = {}
    for se in sorted(P.season.unique()):
        out[se] = P.season == se
    if STAGE == "dev":
        out["dev"] = (P.d <= "2026-01-31")
        out["val"] = (P.d >= "2026-02-01") & (P.d <= "2026-06-30")
        out["devval"] = P.d <= "2026-06-30"
    else:
        out["all"] = P.d <= HI
    return out


def mults(nd, seed=11):
    return np.random.default_rng(seed).multinomial(nd, np.full(nd, 1.0 / nd), size=BOOT).astype(float)


def day_matrix(T, days):
    """sums per day x rank (1..MAXR) for each of COLS."""
    T = T[T.r <= MAXR]
    di = days.get_indexer(T.d)
    ri = T.r.values - 1
    M = {}
    for c in COLS:
        a = np.zeros((len(days), MAXR))
        np.add.at(a, (di, ri), T[c].values.astype(float))
        M[c] = a
    return M


def cell(M, BM, lo, hi):
    """ranks lo..hi inclusive -> stats with day-clustered bootstrap."""
    s = {c: M[c][:, lo - 1:hi].sum(1) for c in COLS}
    n = s["w"] + s["l"]
    N = n.sum()
    if N == 0:
        return None
    bn = BM @ n
    with np.errstate(invalid="ignore", divide="ignore"):
        roi = (BM @ s["ret"]) / bn
        hit = (BM @ s["w"]) / bn
    q = lambda v: (np.nanquantile(v, .025), np.nanquantile(v, .975))
    W, Lo, Ti, Vo = s["w"].sum(), s["l"].sum(), s["t"].sum(), s["v"].sum()
    return dict(n=int(N), w=int(W), l=int(Lo), tie=int(Ti), void=int(Vo), hit=W / N, tie_share=Ti / max(N + Ti, 1),
                roi=s["ret"].sum() / N, lo=q(roi)[0], hi=q(roi)[1], hit_lo=q(hit)[0], hit_hi=q(hit)[1],
                days=int(((n + s["t"] + s["v"]) > 0).sum()))


def plain(T, BM, days):
    """stats for any subset T of ranked legs (pooled over ranks)."""
    g = T.groupby("d")[COLS].sum().reindex(days).fillna(0.0)
    n = (g.w + g.l).values
    N = n.sum()
    if N == 0:
        return None
    with np.errstate(invalid="ignore", divide="ignore"):
        roi = (BM @ g.ret.values) / (BM @ n)
    return dict(n=int(N), hit=g.w.sum() / N, tie_share=g.t.sum() / max(N + g.t.sum(), 1), roi=g.ret.sum() / N,
                lo=np.nanquantile(roi, .025), hi=np.nanquantile(roi, .975), days=int((n > 0).sum()))


def analyse(X):
    for app in APPS:
        for side in ("U", "O"):
            P0 = X[(X.app == app) & (X.side == side)]
            if not len(P0):
                continue
            ranked = {k: rank_pool(P0, k) for k in ORDERS}
            base = ranked["base"]
            for per, mask in periods(base).items():
                days = pd.Index(sorted(base.d[mask].unique()))
                if len(days) < 10:
                    continue
                BM = mults(len(days))
                key = dict(app=app, side=side, period=per)
                pool_n = base[base.d.isin(days)].groupby("d").size()
                emit("pool", **key, days=len(days), mean_players=pool_n.mean(), med_players=pool_n.median(),
                     p10=pool_n.quantile(.1), p90=pool_n.quantile(.9))
                MB = day_matrix(base[base.d.isin(days)], days)
                for o in ORDERS:
                    T = ranked[o]
                    T = T[T.d.isin(days)]
                    if not len(T):
                        continue
                    M = day_matrix(T, days)
                    k2 = dict(**key, order=o)
                    for lo, hi in BANDS:
                        r = cell(M, BM, lo, hi)
                        if r:
                            emit("band", **k2, band=f"{lo}-{hi}", **r)
                    for N in range(1, MAXR + 1):
                        r = cell(M, BM, 1, N)
                        if r:
                            emit("cum", **k2, N=N, **r)
                    if o == "base":
                        for rk in range(1, MAXR + 1):
                            h = max(3, int(round(.2 * rk)))
                            r = cell(M, BM, max(1, rk - h), min(MAXR, rk + h))
                            if r:
                                emit("smooth", **k2, rank=rk, **r)
                    # difference from base at the same N, paired days
                    if o != "base":
                        for N in NCAP:
                            a_n = (M["w"] + M["l"])[:, :N].sum(1)
                            b_n = (MB["w"] + MB["l"])[:, :N].sum(1)
                            a_r, b_r = M["ret"][:, :N].sum(1), MB["ret"][:, :N].sum(1)
                            if a_n.sum() == 0 or b_n.sum() == 0:
                                continue
                            with np.errstate(invalid="ignore", divide="ignore"):
                                bd = (BM @ a_r) / (BM @ a_n) - (BM @ b_r) / (BM @ b_n)
                            d = a_r.sum() / a_n.sum() - b_r.sum() / b_n.sum()
                            pv = 2 * min(np.mean(bd <= 0), np.mean(bd >= 0))
                            emit("diff", **k2, N=N, diff=d, lo=np.nanquantile(bd, .025), hi=np.nanquantile(bd, .975), p=max(pv, 1 / BOOT))
                    # capacity: legs (= distinct players), games, slips per day
                    g = T.sort_values(["d", "r"])
                    for N in NCAP:
                        h = g[g.r <= N]
                        cnt = h.groupby("d").size().reindex(days).fillna(0).astype(int).values
                        games = h.groupby("d").game_id.nunique().reindex(days).fillna(0).values
                        rec = dict(**k2, N=N, legs=cnt.mean(), players=cnt.mean(), games=games.mean(), distinct_players_period=h.nk.nunique(), days=len(days))
                        for k in range(2, 7):
                            rec[f"once{k}"] = float(np.mean(cnt // k))
                            rec[f"twice{k}"] = float(np.mean(np.where(cnt >= k, 2 * cnt // k, 0)))
                        emit("capacity", **rec)
                # base only: probability threshold, percentile, splits
                B = base[base.d.isin(days)]
                for kind, col, edges in (("prob_cal", "cal", PTHR), ("prob_raw", "s", PTHR)):
                    for lo, hi in zip(edges[:-1], edges[1:]):
                        for mode, T in (("bin", B[(B[col] >= lo) & (B[col] < hi)]), ("atleast", B[B[col] >= lo])):
                            r = plain(T, BM, days)
                            if r:
                                emit(kind, **key, mode=mode, lo_p=lo, hi_p=hi if mode == "bin" else None, per_day=r["n"] / len(days), **r)
                pct = (B.r - 1) / B.npool
                for lo, hi in zip(PCT[:-1], PCT[1:]):
                    r = plain(B[(pct >= lo) & (pct < hi)], BM, days)
                    if r:
                        emit("pct", **key, lo_pct=lo, hi_pct=min(hi, 1), per_day=r["n"] / len(days), **r)
                for dim in ("whole", "priced", "grp", "slate", "mins"):
                    for val, Bv in B.groupby(dim):
                        for label, lo, hi in (("1-10", 1, 10), ("11-20", 11, 20), ("21-40", 21, 40), ("41-100", 41, 100),
                                              ("top20", 1, 20), ("top40", 1, 40), ("all", 1, 100000)):
                            r = plain(Bv[(Bv.r >= lo) & (Bv.r <= hi)], BM, days)
                            if r:
                                emit("split", **key, dim=dim, val=val, band=label, **r)
                        # the same split with its own ranking (restricted pool, refilled)
                        if dim in ("whole", "priced", "grp"):
                            R = rank_pool(P0[(P0[dim] == val) & P0.d.isin(days)], "base")
                            for N in (5, 10, 20, 40):
                                r = plain(R[R.r <= N], BM, days)
                                if r:
                                    emit("own_rank", **key, dim=dim, val=val, N=N, per_day=r["n"] / len(days), **r)
            log(app, side, "done; rows", len(OUT))


def save():
    c = F.conn()
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_depth_out (stage text, section text, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_depth_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_depth_out (stage, section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
        cur.execute("SELECT count(*), pg_total_relation_size('nba_research.x2_depth_out') FROM nba_research.x2_depth_out")
        log("saved; table rows and bytes", cur.fetchone())


def main():
    import signal
    signal.alarm(int(os.environ.get("MAX_MIN", "44")) * 60)
    X = load()
    X = prepare(X)
    log("legs with break-even", len(X))
    X = calibrate(X)
    log("calibrated", int(np.isfinite(X.cal).sum()))
    analyse(X)
    save()
    log("DONE")


if __name__ == "__main__":
    main()
