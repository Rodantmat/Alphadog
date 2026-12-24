#!/usr/bin/env python3
"""X2 UNPRICED R1: is the edge "baseline ranking where no sharp price disciplines the app line"? Research only.
Writes only nba_research.x2_unpr_out. env STAGE=dev (nothing after 2026-06-30 is loaded) | final (all seasons).
Loading / baseline probability as research_x2_depth (research_x2_final.build: p_adj). Regular lines, official settlement."""
import json, os, time, warnings
import numpy as np
import pandas as pd
from scipy.stats import norm
import research_x2_final as F
import research_x2_legs_build as LB
import nba_names as NN

warnings.filterwarnings("ignore")
STAGE = os.environ.get("STAGE", "dev")
HI = "2026-06-30" if STAGE == "dev" else "2026-12-31"
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]
NS = [3, 5, 10, 15, 20]
BOOT = 2000
T0 = time.time()
OUT = []
COLS = ["w", "l", "t", "v", "ret"]


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    def c(v):
        if isinstance(v, (np.floating, float)):
            return None if not np.isfinite(v) else round(float(v), 5)
        if isinstance(v, np.integer):
            return int(v)
        if isinstance(v, np.bool_):
            return bool(v)
        return v
    OUT.append((STAGE, section, json.dumps({k: c(v) for k, v in r.items()})))


def flush(c):
    with c.cursor() as cur, cur.copy("COPY nba_research.x2_unpr_out (stage, section, data) FROM STDIN") as cp:
        for r in OUT:
            cp.write_row(r)
    log("wrote", len(OUT))
    OUT.clear()


def season(d):
    return "2024-25" if d < "2025-07-01" else "2025-26" if d < "2026-07-01" else "2026-27"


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


SQL = """SELECT l.game_date d, l.season, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult,
 l.mult_src, l.mult_model, l.p_mkt, l.n_books, s.status::text status, x.p_stored, coalesce(x.lost,false) lost
 FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s USING (game_date, app, name_key, prop, line, side)
 LEFT JOIN nba_research.x2_strict_price x USING (game_date, app, name_key, prop, line, side)
 WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.playable IS NOT FALSE AND l.line_type='regular' AND l.is_alt IS NOT TRUE
 AND l.app IN ('prizepicks','underdog','betr','sleeper','fliff') AND l.player_id IS NOT NULL"""

BOOKSQL = """SELECT game_date d, player, regexp_replace(market_key,'_(alternate|promo)$','') mk, line::float8 line, bookmaker bk,
 max(price) FILTER (WHERE lower(left(side,1)) IN ('o','y')) po, max(price) FILTER (WHERE lower(left(side,1)) IN ('u','n')) pu,
 bool_and(market_key LIKE '%\\_alternate') alt
 FROM nba_market.board_snapshots WHERE game_date BETWEEN '{a}' AND '{b}' AND snapshot_label='{lab}' AND bookmaker = ANY('{{{books}}}')
 AND line IS NOT NULL {extra} GROUP BY 1,2,3,4,5"""

_ov = lambda k: LB.OVERRIDES.get(k, k)


def book_frame(c, a, b, lab):
    extra = "AND snapshot_ts < commence_time" if lab == "close" else ""
    B = F.q(c, BOOKSQL.format(a=a, b=b, lab=lab, books=",".join(LB.BOOKS), extra=extra))
    if not len(B):
        return None
    names = {p: _ov(NN.norm_name(str(p))) for p in B.player.unique()}
    B["k"] = B.player.map(names)
    props = {m: LB.prop_of(m) for m in B.mk.unique()}
    B["prop"] = B.mk.map(props)
    B["line"] = B.line.round(2)
    for s in ("po", "pu"):
        pr = pd.to_numeric(B[s], errors="coerce").astype(float)
        B["i" + s[1]] = np.where(pr > 0, 100 / (pr + 100), np.where(pr < 0, -pr / (-pr + 100), np.nan))
    two = B.io.notna() & B.iu.notna()
    B["p_o"] = np.where(two, B.io / (B.io + B.iu), np.nan)
    return B[["d", "k", "prop", "line", "bk", "alt", "p_o"]]


def book_summaries(B):
    """-> (main consensus line per d,k,prop ; devig P(over) per exact line ; set of lines)"""
    g = ["d", "k", "prop"]
    m = B[~B.alt.astype(str).str.lower().isin(["t", "true"])].copy()
    if len(m):
        m["dist"] = (m.p_o - .5).abs().fillna(.6)
        m = m.sort_values(g + ["bk", "dist", "line"], kind="stable").drop_duplicates(g + ["bk"])
        cons = m.groupby(g).line.median().rename("cline").reset_index()
    else:
        cons = pd.DataFrame(columns=g + ["cline"])
    ex = B.groupby(g + ["line"]).p_o.mean().rename("px_o").reset_index()
    return cons, ex


def load():
    c = F.conn()
    BASE = F.load_base(c, f"game_date BETWEEN '2024-10-01' AND '{HI}'")
    PHID = F.phi_defaults(BASE)
    g = F.q(c, f"SELECT game_date d, player_id pid, game_id FROM nba_research.x2_base2 WHERE game_date<='{HI}'").drop_duplicates(["d", "pid"])
    info = BASE["t"].merge(g, on=["d", "pid"], how="left")
    info = info.assign(pid=info.pid.astype(float))[["d", "pid", "exp_min", "game_id"]].drop_duplicates(["d", "pid"])
    # strict-price coverage (table of the strict stream)
    for i in range(40):
        cov = F.q(c, f"""SELECT count(*) miss FROM (SELECT DISTINCT game_date FROM nba_research.x2_legs WHERE game_date<='{HI}'
                 AND app IN ('prizepicks','underdog','betr','sleeper','fliff')) l
                 WHERE NOT EXISTS (SELECT 1 FROM nba_research.x2_strict_dates s WHERE s.game_date=l.game_date)""").miss[0]
        if cov == 0:
            break
        log("waiting for x2_strict_price, dates missing", cov)
        time.sleep(60)
    emit("meta", strict_dates_missing=int(cov))
    parts = []
    for m in [str(p) for p in pd.period_range("2024-10", HI[:7], freq="M")]:
        a = m + "-01"
        b = str((pd.Period(m, freq="M") + 1).start_time.date() - pd.Timedelta(days=1))
        raw = F.q(c, SQL.format(a=a, b=b))
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
        raw["lost"] = raw.lost.astype(str).str.lower().isin(["t", "true"])
        L = F.build(raw, BASE, PHID)
        L = L[np.isfinite(L.p_adj)].copy()
        L["k"] = L.nk.map({x: _ov(x) for x in L.nk.unique()})
        L["ln"] = L.line.astype(float).round(2)
        # ---- sportsbook rows at the board window: why is a leg unpriced
        W = book_frame(c, a, b, "window")
        if W is None:
            W = pd.DataFrame(columns=["d", "k", "prop", "line", "bk", "alt", "p_o"])
        wc, wx = book_summaries(W)
        L = L.merge(wc.rename(columns={"cline": "wline"}), on=["d", "k", "prop"], how="left")
        L = L.merge(wx.rename(columns={"line": "ln", "px_o": "w_px"}).assign(w_same=True), on=["d", "k", "prop", "ln"], how="left")
        for name, keys in (("day_prop", ["d", "prop"]), ("pl_prop", ["d", "k", "prop"]), ("pl_any", ["d", "k"])):
            u = W[keys].drop_duplicates().assign(**{name: True})
            L = L.merge(u, on=keys, how="left")
        # ---- later (closing) sportsbook rows, 2024-26 only
        C = book_frame(c, a, b, "close")
        if C is None:
            L["cline"], L["c_px"] = np.nan, np.nan
        else:
            cc, cx = book_summaries(C)
            L = L.merge(cc, on=["d", "k", "prop"], how="left")
            L = L.merge(cx.rename(columns={"line": "ln", "px_o": "c_px"}), on=["d", "k", "prop", "ln"], how="left")
        parts.append(L[["d", "app", "nk", "pid", "prop", "bp", "line", "side", "mult", "p_mkt", "status", "p_adj", "lost", "p_stored",
                        "wline", "w_px", "w_same", "day_prop", "pl_prop", "pl_any", "cline", "c_px"]].copy())
        log(m, "legs", len(raw), "with baseline", len(L))
    X = pd.concat(parts, ignore_index=True)
    X["pid"] = X.pid.astype(float)
    X = X.merge(info, on=["d", "pid"], how="left")
    return c, X


def prepare(X):
    o = (X.side == "O").values
    X["season"] = [season(d) for d in X.d]
    X["s"] = np.where(o, X.p_adj, 1 - X.p_adj)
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
    X["unp"] = ~np.isfinite(X.p_mkt.astype(float))
    X["unps"] = X.unp | X.lost
    X["mins"] = pd.cut(X.exp_min, [-1, 20, 28, 32, 99], labels=["m_u20", "m20_28", "m28_32", "m32p"]).astype(str)
    for col in ("w_same", "day_prop", "pl_prop", "pl_any"):
        X[col] = X[col].notna()
    # (c) market level: prop type with (almost) no priced leg on any app that season
    sh = X.groupby(["season", "prop"]).unp.mean()
    never = set(sh[sh > .99].index)
    X["never"] = [(s, p) in never for s, p in zip(X.season, X["prop"])]
    why = np.full(len(X), "priced", dtype=object)
    rest = X.unp.values.copy()
    for name, cond in (("market_never_in_season", X.never.values), ("no_book_rows_for_prop_that_day", ~X.day_prop.values),
                       ("same_line_one_sided_or_unusable", X.w_same.values), ("alt_line_books_elsewhere", X.pl_prop.values),
                       ("player_priced_other_props_only", X.pl_any.values), ("player_not_on_any_book", np.ones(len(X), bool))):
        hit = rest & cond
        why[hit] = name
        rest &= ~hit
    why[X.lost.values & ~X.unp.values] = "timing_price_only_after_board"
    X["why"] = why
    return X


def pools(P):
    yield "all", P
    yield "unp", P[P.unp]
    yield "pri", P[~P.unp]
    yield "unps", P[P.unps]
    yield "pris", P[~P.unps]
    yield "nomkt_day", P[~P.day_prop]          # live-knowable: no book lists this prop type that day
    yield "mkt_day_unps", P[P.day_prop & P.unps]


def rank(P):
    P = P.sort_values(["d", "s", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    return P.assign(r=P.groupby("d").cumcount() + 1)


def mults(nd, seed=11):
    return np.random.default_rng(seed).multinomial(nd, np.full(nd, 1.0 / nd), size=BOOT).astype(float)


_BM = {}


def bm(n):
    if n not in _BM:
        _BM[n] = mults(n)
    return _BM[n]


def daysum(T, days):
    g = T.groupby("d")[COLS].sum().reindex(days).fillna(0.0)
    return (g.w + g.l).values, g


def stats(T, days, ctl=None):
    """T ranked legs, days index of the period; ctl = (ret per day, decided per day) of the random-leg control."""
    n, g = daysum(T, days)
    N = n.sum()
    if N == 0:
        return None
    B = bm(len(days))
    with np.errstate(invalid="ignore", divide="ignore"):
        boot = (B @ g.ret.values) / (B @ n)
    roi = g.ret.sum() / N
    se = np.nanstd(boot)
    r = dict(n=int(N), hit=g.w.sum() / N, ties=int(g.t.sum()), voids=int(g.v.sum()), roi=roi, lo=np.nanquantile(boot, .025),
             hi=np.nanquantile(boot, .975), se=se, p=float(norm.sf(roi / se)) if se > 0 else None, days=int((n > 0).sum()),
             per_day=len(T) / len(days))
    if ctl is not None:
        cr, cd = ctl
        if cd.sum() > 0:
            with np.errstate(invalid="ignore", divide="ignore"):
                diff = boot - (B @ cr) / (B @ cd)
            d0 = roi - cr.sum() / cd.sum()
            sd = np.nanstd(diff)
            r.update(rand_roi=cr.sum() / cd.sum(), vs_rand=d0, p_vs_rand=float(norm.sf(d0 / sd)) if sd > 0 else None)
    return r


def control(P, days, N):
    """exact expectation of N random players a day from the pool, one random leg per player."""
    pl = P.assign(dec=P.w + P.l).groupby(["d", "nk"])[["ret", "dec"]].mean()
    g = pl.groupby(level=0).agg(ret=("ret", "mean"), dec=("dec", "mean"), n=("ret", "size")).reindex(days).fillna(0.0)
    k = np.minimum(g.n.values, N)
    return g.ret.values * k, g.dec.values * k


def periods(P):
    s = P.season
    if STAGE == "dev":
        yield "2024-25", s == "2024-25"
        yield "2025-26", s == "2025-26"
        yield "dev", P.d <= "2026-01-31"
        yield "val", (P.d >= "2026-02-01") & (P.d <= "2026-06-30")
    else:
        yield "2026-27", s == "2026-27"
        yield "all3", P.d <= HI


def like_props(P):
    """props with >=100 regular legs in this app x side in every season the app x side has."""
    n = P.groupby(["prop", "season"]).size().unstack(fill_value=0)
    return set(n[(n >= 100).all(axis=1)].index)


def main_tables(X, like):
    for app in APPS:
        for side in ("U", "O"):
            A = X[(X.app == app) & (X.side == side)]
            if not len(A):
                continue
            for scope in ("allprops", "like"):
                S = A if scope == "allprops" else A[A["prop"].isin(like.get((app, side), set()))]
                for per, mask in periods(S):
                    Q = S[mask]
                    days = pd.Index(sorted(Q.d.unique()))
                    if len(days) < 10:
                        continue
                    for pname, P in pools(Q):
                        if not len(P):
                            continue
                        R = rank(P)
                        for N in NS:
                            T = R[R.r <= N]
                            res = stats(T, days, control(P, days, N))
                            if res:
                                emit("top", app=app, side=side, scope=scope, period=per, pool=pname, N=N, **res)
                        if scope == "allprops" and pname in ("all", "unp", "pri", "unps"):
                            for N in (10, 20):
                                T = R[R.r <= N]
                                for split in ("grp", "whole", "mins", "why", "prop"):
                                    for val, H in T.groupby(split):
                                        res = stats(H, days)
                                        if res and res["n"] >= 30:
                                            emit("split", app=app, side=side, period=per, pool=pname, N=N, split=split, val=str(val), **res)
        log("top done", app)


def inventory(X):
    for (app, se, prop), g in X.groupby(["app", "season", "prop"]):
        emit("inv", app=app, season=se, prop=prop, grp=g.grp.iloc[0], n=len(g), unp=g.unp.mean(), unps=g.unps.mean(),
             never=bool(g.never.iloc[0]), nomkt_day=(~g.day_prop).mean(), under=int((g.side == "U").sum()))
    for (app, se, why), g in X[X.unps].groupby(["app", "season", "why"]):
        emit("why", app=app, season=se, why=why, n=len(g), share=len(g) / int((X[(X.app == app) & (X.season == se)].unps).sum()))
    for (app, se, side), g in X.groupby(["app", "season", "side"]):
        emit("invtot", app=app, season=se, side=side, n=len(g), unp=g.unp.mean(), unps=g.unps.mean(), never=g.never.mean())


def paired(Tu, Tp, days):
    nu, gu = daysum(Tu, days)
    np_, gp = daysum(Tp, days)
    if nu.sum() == 0 or np_.sum() == 0:
        return None
    B = bm(len(days))
    with np.errstate(invalid="ignore", divide="ignore"):
        d = (B @ gu.ret.values) / (B @ nu) - (B @ gp.ret.values) / (B @ np_)
    ru, rp = gu.ret.sum() / nu.sum(), gp.ret.sum() / np_.sum()
    sd = np.nanstd(d)
    return dict(n_unp=int(nu.sum()), n_pri=int(np_.sum()), hit_unp=gu.w.sum() / nu.sum(), hit_pri=gp.w.sum() / np_.sum(), roi_unp=ru,
                roi_pri=rp, diff=ru - rp, lo=np.nanquantile(d, .025), hi=np.nanquantile(d, .975),
                p2=float(2 * norm.sf(abs(ru - rp) / sd)) if sd > 0 else None, days=int(((nu > 0) | (np_ > 0)).sum()))


def matched(M, flag, keys, K):
    """top-k by s of unpriced and of priced, k = min(both counts, K) inside each key group -> (unp legs, pri legs)."""
    M = M.sort_values(keys + [flag, "s", "nk", "line"], ascending=[True] * len(keys) + [True, False, True, True], kind="stable")
    M = M.drop_duplicates(keys + [flag, "nk"])
    M = M.assign(r=M.groupby(keys + [flag]).cumcount() + 1)
    n = M.groupby(keys + [flag]).size().unstack(fill_value=0)
    for col in (False, True):
        if col not in n:
            n[col] = 0
    k = pd.Series(np.minimum(n[False].values, n[True].values), index=n.index, name="k").clip(upper=K).reset_index()
    M = M.merge(k, on=keys, how="left")
    M = M[M.r <= M.k]
    return M[M[flag]], M[~M[flag]]


def same_prop(X):
    for app in APPS:
        for side in ("U", "O"):
            A = X[(X.app == app) & (X.side == side)]
            if not len(A):
                continue
            for flag in ("unp", "unps"):
                sh = A.groupby(["season", "prop"])[flag].mean()
                mix = set(sh[(sh >= .05) & (sh <= .95)].index)
                M = A[[(s, p) in mix for s, p in zip(A.season, A["prop"])]]
                if not len(M):
                    continue
                for per, mask in periods(M):
                    Q = M[mask]
                    days = pd.Index(sorted(Q.d.unique()))
                    if len(days) < 10:
                        continue
                    for K in (1, 3, 1000):          # within day x prop, equal counts
                        r = paired(*matched(Q, flag, ["d", "prop"], K), days)
                        if r:
                            emit("same_dayprop", app=app, side=side, flag=flag, period=per, K=K, **r)
                    for N in (5, 10, 20):           # within day, across mixed props, equal counts
                        r = paired(*matched(Q, flag, ["d"], N), days)
                        if r:
                            emit("same_day", app=app, side=side, flag=flag, period=per, N=N, **r)
                    Tu, Tp = matched(Q, flag, ["d", "prop"], 3)
                    for prop in sorted(Tu["prop"].unique()):
                        r = paired(Tu[Tu["prop"] == prop], Tp[Tp["prop"] == prop], days)
                        if r and r["n_unp"] >= 100:
                            emit("same_prop", app=app, side=side, flag=flag, period=per, prop=prop, **r)
                    bins = pd.cut(Q.s, [0, .5, .53, .56, .60, 1], labels=["a_u50", "b50_53", "c53_56", "d56_60", "e60p"]).astype(str)
                    for b, H in Q.groupby(bins):
                        r = paired(H[H[flag]], H[~H[flag]], days)
                        if r:
                            emit("same_bin", app=app, side=side, flag=flag, period=per, bin=b, **r)
            # always-unpriced prop types vs the same players' best priced prop the same day
            sh = A.groupby(["season", "prop"]).unp.mean()
            alw = set(sh[sh > .99].index)
            isalw = np.array([(s, p) in alw for s, p in zip(A.season, A["prop"])])
            for per, mask in periods(A):
                Q, qa = A[mask], isalw[mask.values]
                days = pd.Index(sorted(Q.d.unique()))
                if len(days) < 10 or not qa.sum():
                    continue
                best = rank(Q[~Q.unp])
                for N in (5, 10, 20):
                    R = rank(Q[qa])
                    T = R[R.r <= N]
                    J = T[["d", "nk"]].merge(best, on=["d", "nk"], how="inner")
                    r = paired(T.merge(J[["d", "nk"]], on=["d", "nk"]), J, days)
                    if r:
                        emit("always", app=app, side=side, period=per, N=N, matched_share=len(J) / max(len(T), 1), **r)
        log("same done", app)


def bucket(g):
    return np.where(~np.isfinite(g), "no_later_line", np.where(g > .75, "g_ge1_fav", np.where(g > .25, "g_05_fav", np.where(g >= -.25, "g_0", "g_adverse"))))


def later(X):
    sign = np.where(X.side == "U", 1.0, -1.0)
    X["gap"] = sign * (X.line.astype(float) - X.cline.astype(float))
    X["c_side"] = np.where(X.side == "O", X.c_px, 1 - X.c_px)
    for app in APPS:
        for side in ("U", "O"):
            A = X[(X.app == app) & (X.side == side)]
            for se, Q in A.groupby("season"):
                days = pd.Index(sorted(Q.d.unique()))
                U = Q[Q.unp]
                if len(days) < 10 or not len(U):
                    continue
                if se != "2026-27":
                    g = U.gap.values.astype(float)
                    f = np.isfinite(g)
                    emit("later_cov", app=app, side=side, season=se, n=len(U), share_later_line=f.mean(),
                         share_exact_price=np.isfinite(U.c_side.astype(float)).mean(), mean_gap=np.nanmean(g) if f.any() else np.nan,
                         share_fav=(g[f] > .25).mean() if f.any() else np.nan, share_zero=(np.abs(g[f]) <= .25).mean() if f.any() else np.nan,
                         share_adv=(g[f] < -.25).mean() if f.any() else np.nan,
                         corr_s_gap=float(np.corrcoef(U.s.values[f], g[f])[0, 1]) if f.sum() > 50 else np.nan)
                    R = rank(U)
                    for name, T in (("all_unpriced_legs", U), ("top10", R[R.r <= 10]), ("top20", R[R.r <= 20])):
                        b = bucket(T.gap.values.astype(float))
                        for bk in np.unique(b):
                            r = stats(T[b == bk], days)
                            if r:
                                emit("later_bucket", app=app, side=side, season=se, set=name, bucket=str(bk), share=(b == bk).mean(), **r)
                        pc = T.c_side.astype(float).values
                        for lab, mk in (("close_p_ge_55", pc >= .55), ("close_p_50_55", (pc >= .5) & (pc < .55)), ("close_p_lt_50", pc < .5),
                                        ("close_exact_missing", ~np.isfinite(pc))):
                            r = stats(T[mk], days)
                            if r:
                                emit("later_bucket", app=app, side=side, season=se, set=name, bucket=lab, share=mk.mean(), **r)
                    # does the ranking survive when the line was not stale?
                    for lab, H in (("rank_within_not_stale", U[np.isfinite(U.gap) & (U.gap <= .25)]), ("rank_within_stale_fav", U[U.gap > .25]),
                                   ("rank_within_no_later_line", U[~np.isfinite(U.gap.astype(float))])):
                        if len(H):
                            R2 = rank(H)
                            for N in (10, 20):
                                r = stats(R2[R2.r <= N], days, control(H, days, N))
                                if r:
                                    emit("later_rank", app=app, side=side, season=se, set=lab, N=N, **r)
                # timing-lost legs (price only after the board)
                Ls = Q[Q.lost]
                if len(Ls):
                    ps = Ls.p_stored.astype(float).values
                    for lab, mk in (("later_p_ge_55", ps >= .55), ("later_p_50_55", (ps >= .5) & (ps < .55)), ("later_p_lt_50", ps < .5)):
                        r = stats(Ls[mk], days)
                        if r:
                            emit("lost", app=app, side=side, season=se, bucket=lab, share=mk.mean(), corr_s_p=float(np.corrcoef(Ls.s, ps)[0, 1]), **r)


def volume(X):
    X = X[X.side == "U"]
    for se, Q in X.groupby("season"):
        for pname in ("all", "unp", "unps", "nomkt_day"):
            for N in (10, 20):
                sel = {}
                for app in APPS:
                    A = Q[Q.app == app]
                    P = dict(pools(A))[pname] if len(A) else A
                    if not len(P):
                        continue
                    R = rank(P)
                    T = R[R.r <= N]
                    days = A.d.nunique()
                    sel[app] = T
                    gm = T.dropna(subset=["game_id"]).groupby("d").game_id.nunique()
                    top = T.nk.value_counts()
                    emit("volume", season=se, pool=pname, N=N, app=app, days=days, legs_day=len(T) / days,
                         players_day=T.groupby("d").nk.nunique().sum() / days, games_day=gm.mean(), distinct_players=len(top),
                         top10_player_share=top.head(10).sum() / len(T))
                if len(sel) < 2:
                    continue
                Z = pd.concat([t[["d", "nk", "prop", "line"]].assign(app=a) for a, t in sel.items()])
                pp = Z.drop_duplicates(["d", "app", "nk"]).groupby(["d", "nk"]).size()
                pl = Z.drop_duplicates(["d", "app", "nk", "prop"]).groupby(["d", "nk", "prop"]).size()
                nd = Z.d.nunique()
                emit("overlap", season=se, pool=pname, N=N, app="ALL", apps=len(sel), legs_day=len(Z) / nd, distinct_players_day=len(pp) / nd,
                     distinct_player_prop_day=len(pl) / nd, share_players_on_2plus=(pp >= 2).mean())
                for i, a in enumerate(APPS):
                    for b in APPS[i + 1:]:
                        if a in sel and b in sel:
                            A1, B1 = sel[a], sel[b]
                            com = set(A1.d) & set(B1.d)
                            A1, B1 = A1[A1.d.isin(com)], B1[B1.d.isin(com)]
                            if len(A1):
                                for lab, k in (("player", ["d", "nk"]), ("player_prop", ["d", "nk", "prop"]), ("player_prop_line", ["d", "nk", "prop", "line"])):
                                    emit("pair", season=se, pool=pname, N=N, a=a, b=b, level=lab,
                                         share_of_a=len(A1.merge(B1[k].drop_duplicates(), on=k)) / len(A1))


def main():
    c, X = load()
    X = prepare(X)
    log("legs", len(X))
    like = {(a, s): like_props(g) for (a, s), g in X.groupby(["app", "side"])}
    for k, v in like.items():
        emit("likeprops", app=k[0], side=k[1], props=sorted(v))
    c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_unpr_out (stage text, section text, data jsonb)")
    c.execute("DELETE FROM nba_research.x2_unpr_out WHERE stage=%s", (STAGE,))
    inventory(X)
    flush(c)
    main_tables(X, like)
    flush(c)
    volume(X)
    flush(c)
    later(X)
    flush(c)
    same_prop(X)
    flush(c)
    log("done")


if __name__ == "__main__":
    main()
