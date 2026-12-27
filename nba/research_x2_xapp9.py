#!/usr/bin/env python3
"""X2 XAPP9: cross-app line / price disagreement as a predictor. Research only, paper only, NBA.
Reads nba_research.x2_legs / x2_settle_legs / x2_final2_v and nba_market.board_snapshots (window, sportsbooks).
Writes only nba_research.x2_xapp9_out (aggregates). Slip builder, official settlement and metrics are imported
(not edited) from research_x2_slate7. Run: nba-research-run.yml script=research_x2_xapp9.py
env: SMOKE=1 (3 months, few permutations), NPERM, SLIPG."""
import json, os, time
import multiprocessing as mp
import numpy as np
import pandas as pd
from scipy import sparse
import research_x2_slate7 as S7

T0 = time.time()
NS = "nba_research."
END = "2026-12-22"
SMOKE = os.environ.get("SMOKE") == "1"
NPERM = int(os.environ.get("NPERM", "20" if SMOKE else "300"))
SLIPG = int(os.environ.get("SLIPG", "3" if SMOKE else "10"))
HALF = "2026-11-20"                      # walk-forward split inside 2026-27 for one-season apps
APPS = ["prizepicks", "underdog", "sleeper", "betr", "fliff"]
REFS = ["prizepicks", "underdog", "sleeper", "betr", "fliff", "pick6"]
BOOKS = ("draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "betonlineag", "bovada", "fanatics",
         "circasports", "mybookieag", "pinnacle")
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made",
      "player_blocks": "blocks", "player_steals": "steals", "player_blocks_steals": "stocks", "player_turnovers": "turnovers",
      "player_points_rebounds_assists": "pra", "player_points_rebounds": "pts_reb", "player_points_assists": "pts_ast",
      "player_rebounds_assists": "reb_ast"}
PG = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "3pm", "pra": "combo", "pts_reb": "combo",
      "pts_ast": "combo", "reb_ast": "combo", "steals": "def", "blocks": "def", "stocks": "def", "turnovers": "def"}
OUT = []
S7.PER = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
          ("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("h1", "2026-07-01", HALF),
          ("h2", "2026-11-21", "2027-06-30"), ("pooled", "2024-07-01", "2027-06-30")]


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def emit(section, **r):
    OUT.append((section, json.dumps(S7.clean(r), default=str)))


def q(c, sql):
    import research_x2_final as F
    return F.q(c, sql)


# ------------------------------------------------------------------ load
def load():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='900s'")
    c.execute("SET max_parallel_workers_per_gather=0")
    months = pd.period_range("2024-10", END[:7], freq="M")
    if SMOKE:
        months = [pd.Period(x, "M") for x in ("2025-01", "2026-03", "2026-11")]
    legs, sbs = [], []
    books = ",".join(f"'{b}'" for b in BOOKS)
    mks = ",".join(f"'{m}'" for m in MK)
    for m in months:
        a, b = str(m.start_time.date()), min(str(m.end_time.date()), END)
        L = q(c, "SELECT l.game_date d, l.app, l.name_key nk, l.prop, l.line, l.side, l.line_type lt, l.mult, l.p_mkt, l.team, l.game_id game, "
                 "s.status::text st, l.side_status ss, l.special sp, l.prediction_market::int pm, l.defect, l.sd20, l.sd10, l.stat_actual act "
                 f"FROM {NS}x2_legs l LEFT JOIN {NS}x2_settle_legs s USING (game_date, app, name_key, prop, line, side) "
                 f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.is_alt IS NOT TRUE AND l.line>0 AND l.playable IS NOT FALSE "
                 "AND l.line_type IN ('regular','lower_payout','higher_payout')")
        if not len(L):
            continue
        L["d"] = L.d.astype(str).str[:10]
        L = L[~((L.d >= "2026-09-01") & (L.d < "2026-10-20"))]
        if not len(L):
            continue
        S = q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_win pw FROM {NS}x2_final2_v WHERE game_date BETWEEN '{a}' AND '{b}'")
        if len(S):
            S["d"] = S.d.astype(str).str[:10]
            for X in (L, S):
                X["l2"] = X.line.astype(float).round(2)
            K = ["d", "app", "nk", "prop", "l2", "side"]
            n0 = len(L)
            L = L.merge(S.drop(columns="line").drop_duplicates(K), on=K, how="left")
            assert len(L) == n0
        else:
            L["pw"] = np.nan
        legs.append(L)
        # sportsbook consensus: each book's main line = two-sided line with the smallest price imbalance, median over books
        B = q(c, f"""WITH r AS (SELECT game_date, bookmaker, market_key, nba_ref.norm_name(player) nk, line,
              max(CASE WHEN lower(side)='over' THEN CASE WHEN price<0 THEN (-price)::float8/(-price+100) ELSE 100.0/(price+100) END END) o,
              max(CASE WHEN lower(side)='under' THEN CASE WHEN price<0 THEN (-price)::float8/(-price+100) ELSE 100.0/(price+100) END END) u
            FROM nba_market.board_snapshots WHERE game_date BETWEEN '{a}' AND '{b}' AND snapshot_label='window'
              AND bookmaker IN ({books}) AND market_key IN ({mks}) AND price IS NOT NULL AND line IS NOT NULL GROUP BY 1,2,3,4,5),
          m AS (SELECT DISTINCT ON (game_date, bookmaker, market_key, nk) game_date, bookmaker, market_key, nk, line
            FROM r WHERE o IS NOT NULL AND u IS NOT NULL ORDER BY game_date, bookmaker, market_key, nk, abs(o-u), line)
          SELECT game_date d, market_key mk, nk, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) sbl, count(*) nb FROM m GROUP BY 1,2,3""")
        if len(B):
            B["d"] = B.d.astype(str).str[:10]
            sbs.append(B)
        log(m, len(L), "sb", len(B))
    L = pd.concat(legs, ignore_index=True)
    SB = pd.concat(sbs, ignore_index=True)
    SB["prop"] = SB.mk.map(MK)
    slate = q(c, f"SELECT game_date d, count(DISTINCT game_id) g FROM {NS}x2_legs WHERE app IN ('underdog','prizepicks') AND game_date<='{END}' GROUP BY 1")
    slate = {str(d)[:10]: int(g) for d, g in zip(slate.d, slate.g)}
    fs = q(c, f"SELECT variant, app, d, rk, name_key nk, prop, line, side FROM {NS}x2_fs_picks WHERE variant='A_pub' AND rk<=10")
    fs["d"] = fs.d.astype(str).str[:10]
    return c, L, SB, slate, fs


# ------------------------------------------------------------------ features
def prep(L, SB):
    L = L.copy()
    L["line"] = L.line.astype(float).round(2)
    L["m"] = L["mult"].astype(float)
    new = L.d >= "2026-09-01"
    bad = L.defect.isin([1, 2])
    emit("meta", defect_rows_dropped=int(bad.sum()), legs_loaded=len(L))
    L = L[~bad].copy()
    new = L.d >= "2026-09-01"
    ss_ok = ~new | L.ss.isna() | (L.ss == 1)
    sp_ok = ~new | L.sp.isna() | (L.sp == 0) | ((L.app == "prizepicks") & (L.sp == 3))
    pm_ok = ~((L.app == "underdog") & (L.pm == 1))
    L["ok"] = ss_ok & sp_ok & pm_ok
    K = ["d", "nk", "prop"]
    # reference line per app (main line = the one with multiplier closest to 1, then lowest)
    R = L[L.app.isin(REFS + ["fliff_sb"])].copy()      # a posted line is a reference even if one side is closed
    R["dist"] = np.where(R.app == "underdog", (R.m.fillna(1) - 1).abs(), 0.0)
    R = R.groupby(K + ["app", "line"], as_index=False).dist.mean()
    R = R.sort_values(K + ["app", "dist", "line"]).drop_duplicates(K + ["app"])
    W = R.pivot(index=K, columns="app", values="line")
    for a in REFS + ["fliff_sb"]:
        if a not in W.columns:
            W[a] = np.nan
    W = W.add_prefix("L_").reset_index()
    sb = SB.sort_values("nb", ascending=False).drop_duplicates(K)[K + ["sbl", "nb"]]
    W = W.merge(sb, on=K, how="left")
    n0 = len(L)
    L = L.merge(W, on=K, how="left")
    # two-sided devig per price app at the exact line
    for a in ("underdog", "sleeper", "fliff", "fliff_sb"):
        P = L[(L.app == a) & (L.m > 1e-9)]
        P = P.assign(dec=P.m)
        P = P.pivot_table(index=K + ["line"], columns="side", values="dec", aggfunc="first")
        if "O" not in P.columns or "U" not in P.columns:
            L["dv_" + a] = np.nan
            continue
        P = P.dropna()
        if a == "underdog":
            P = P[~((np.abs(P.O - 1) < 1e-9) & (np.abs(P.U - 1) < 1e-9))]
        dv = ((1 / P.O) / (1 / P.O + 1 / P.U)).rename("dv_" + a).reset_index()
        L = L.merge(dv, on=K + ["line"], how="left")
    assert len(L) == n0
    sg = np.where(L.side == "O", 1.0, -1.0)
    for r in REFS + ["fliff_sb"]:
        g = sg * (L["L_" + r].values - L.line.values)
        g = np.where(L.app.values == r, np.nan, g)
        L["g_" + r] = g
    core = L[["g_" + r for r in REFS]].values
    other = np.where(np.stack([L.app.values == r for r in REFS], 1), np.nan, L[["L_" + r for r in REFS]].values)
    with np.errstate(all="ignore"):
        import warnings
        warnings.simplefilter("ignore")
        med = np.nanmedian(other, 1)
    L["gmed"] = sg * (med - L.line.values)
    L["gsb"] = np.where(L.nb >= 3, sg * (L.sbl - L.line), np.nan)
    L["nref"] = np.isfinite(core).sum(1)
    L["agree"] = (core > 1e-9).sum(1)
    L["against"] = (core < -1e-9).sum(1)
    pv = []
    for a in ("underdog", "sleeper", "fliff", "fliff_sb"):
        x = L["dv_" + a].values.astype(float)
        x = np.where(L.side == "O", x, 1 - x)
        x = np.where(L.app.values == a, np.nan, x)
        if a == "fliff_sb":
            x = np.where(L.app.values == "fliff", np.nan, x)
        pv.append(x)
    pv = np.stack(pv, 1)
    cnt = np.isfinite(pv).sum(1)
    L["px"] = np.where(cnt > 0, np.nansum(pv, 1) / np.maximum(cnt, 1), np.nan)
    L["npx"] = cnt
    L["pud"] = pv[:, 0]
    L["pm_side"] = L.p_mkt.astype(float)        # the side's own devigged book probability
    sd = L.sd20.astype(float).fillna(L.sd10.astype(float))
    med_sd = sd.groupby(L["prop"]).transform("median")
    L["sd"] = np.maximum(sd.fillna(med_sd), 0.5 * med_sd).clip(lower=0.5)
    L["z"] = L.gmed / L.sd
    L["zsb"] = L.gsb / L.sd
    L["rel"] = L.gmed / L.line.clip(lower=1)
    m = L.m.where(L.m > 0)
    L["be"] = np.select([L.app == "prizepicks", L.app == "betr", L.app == "underdog", L.app.isin(["sleeper", "fliff"])],
                        [0.5503, 0.5425, 0.5345 / m.fillna(1), 1 / m], np.nan)
    L["st"] = L.st.fillna("").astype(str)
    L["pg"] = L["prop"].map(PG).fillna("oth")
    L["half"] = np.abs(L.line - np.round(L.line)) > 1e-6
    for k in ("team", "game"):
        L[k] = L[k].map(lambda x: "" if x is None or x != x else str(x))
    return L


def cands(L):
    """candidate legs: the five bet apps, settled, playable. prizepicks = half lines only (live rule); pp_all = whole allowed."""
    X = L[L.app.isin(APPS) & L.ok & L.st.isin(["W", "L", "T", "V"]) & np.isfinite(L.be)].copy()
    X["grp"] = X.app
    A = X[X.app == "prizepicks"].copy()
    A["grp"] = "pp_all"
    X = X[~((X.app == "prizepicks") & ~X.half)]
    X = pd.concat([X, A], ignore_index=True)
    X["val"] = X.pw * np.where(X.app.isin(["underdog", "sleeper", "fliff"]), X.m.fillna(1), 1.0)
    X = X.sort_values(["grp", "d", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    X["profit"] = np.where(X.st == "W", 1 / X.be - 1, np.where(X.st == "L", -1.0, 0.0))
    return X


def period_masks(X):
    d = X.d.values.astype(str)
    return {"24-25": d <= "2025-06-30", "25-26": (d > "2025-06-30") & (d <= "2026-06-30"), "26-27": d > "2026-07-01",
            "dev": d <= "2026-01-31", "val": (d >= "2026-02-01") & (d <= "2026-06-30"),
            "h1": (d > "2026-07-01") & (d <= HALF), "h2": d > HALF}


ONE_SEASON = ("sleeper", "fliff")


def sel_periods(g):
    return ("h1", "h2") if g in ONE_SEASON else ("dev", "val")


# ------------------------------------------------------------------ variants
def variants(Y):
    """Y: candidate legs of one app. -> list of (name, filter mask, sort key (lower=better) or None, N per day or None)"""
    f = {}
    a = Y.app.iloc[0]
    gm, gsb, z, zsb, rel = (Y[k].values.astype(float) for k in ("gmed", "gsb", "z", "zsb", "rel"))
    px, be, pw, val = (Y[k].values.astype(float) for k in ("px", "be", "pw", "val"))
    with np.errstate(all="ignore"):
        for t in (0.5, 1.0, 1.5, 2.0, 3.0):
            f[f"med>={t}"] = gm >= t
            f[f"sb>={t}"] = gsb >= t
        for t in (0.5, 1.0):
            f[f"med<=-{t}"] = gm <= -t
            f[f"sb<=-{t}"] = gsb <= -t
        for t in (0.1, 0.2, 0.35, 0.5):
            f[f"z>={t}"] = z >= t
            f[f"zsb>={t}"] = zsb >= t
        for t in (0.05, 0.1, 0.2):
            f[f"rel>={t}"] = rel >= t
        for r in REFS + ["fliff_sb"]:
            if r == a:
                continue
            g = Y["g_" + r].values.astype(float)
            for t in (0.5, 1.0, 2.0):
                f[f"ref_{r}>={t}"] = g >= t
            f[f"ref_{r}<=-0.5"] = g <= -0.5
            f[f"ref_{r}=0"] = np.abs(g) < 1e-9
        ag, ags, nr = Y.agree.values, Y.against.values, Y.nref.values
        for k in (1, 2, 3):
            f[f"agree>={k}"] = ag >= k
            f[f"agree>={k}&against0"] = (ag >= k) & (ags == 0)
        f["alone_apps"] = nr == 0
        f["alone_apps&nosb"] = (nr == 0) & ~np.isfinite(gsb)
        f["alone_apps&sb"] = (nr == 0) & np.isfinite(gsb)
        f["no_sb_line"] = ~np.isfinite(gsb)
        for k in (1, 2, 3):
            f[f"nref>={k}"] = nr >= k
        f["all_equal"] = (nr >= 2) & (ag == 0) & (ags == 0)
        for t in (-0.02, 0.0, 0.02, 0.05):
            f[f"pxEV>={t}"] = px - be >= t
            f[f"udEV>={t}"] = Y.pud.values.astype(float) - be >= t
        f["med>=0.5&sb>=0.5"] = (gm >= 0.5) & (gsb >= 0.5)
        f["med>=1&sb>=1"] = (gm >= 1) & (gsb >= 1)
        f["med>=0.5&sb<=0"] = (gm >= 0.5) & (gsb <= 0)
        f["sb>=0.5&med<=0"] = (gsb >= 0.5) & (gm <= 0)
        f["med>=0.5&pxEV>=0"] = (gm >= 0.5) & (px - be >= 0)
        for pg in ("pts", "reb", "ast", "3pm", "combo", "def"):
            for t in (0.5, 1.0):
                f[f"{pg}:med>={t}"] = (Y.pg.values == pg) & (gm >= t)
                f[f"{pg}:sb>={t}"] = (Y.pg.values == pg) & (gsb >= t)
        m = Y.m.values.astype(float)
        if a in ("underdog", "sleeper", "fliff"):
            f["m<1&med>=0.5"] = (m < 1) & (gm >= 0.5) if a == "underdog" else (m < 1.75) & (gm >= 0.5)
            f["m>=1&med>=0.5"] = (m >= 1) & (gm >= 0.5) if a == "underdog" else (m >= 1.75) & (gm >= 0.5)
    out = []
    best = -np.nan_to_num(z, nan=-99)
    for n, mk in f.items():
        out.append((n + "|all", mk, best, None))
        out.append((n + "|val10", mk, -val, 10))
        out.append((n + "|z5", mk, best, 5))
    every = np.ones(len(Y), bool)
    keys = {"val": -val, "pw": -pw, "z": best, "zsb": -np.nan_to_num(zsb, nan=-99), "pxev": -(px - be),
            "udev": -(Y.pud.values.astype(float) - be), "val+.05z": -(val * (1 + 0.05 * np.nan_to_num(z))),
            "val+.1z": -(val * (1 + 0.1 * np.nan_to_num(z))), "val+.1zsb": -(val * (1 + 0.1 * np.nan_to_num(zsb))),
            "pw+.02med": -(pw + 0.02 * np.nan_to_num(gm)), "pw+.02sb": -(pw + 0.02 * np.nan_to_num(gsb)),
            "pxblend": -((pw + np.where(np.isfinite(px), px, pw)) / 2 - be), "pmk": -(Y.pm_side.values.astype(float) - be),
            "pw.z_tb": -(np.round(pw, 2) + 0.001 * np.clip(np.nan_to_num(z), -5, 5))}
    for kn, k in keys.items():
        for N in (2, 5, 10, 20):
            out.append((f"rank:{kn}|top{N}", every, k, N))
    return out


def select(Y, mask, key, N):
    """indices (into Y) of the picks: one leg per player per day, best key first; top N per day."""
    ix = np.flatnonzero(mask & np.isfinite(key))
    if not len(ix):
        return ix
    d, p = Y.dc.values[ix], Y.pc.values[ix]
    o = np.lexsort((ix, key[ix], d))
    ix, d, p = ix[o], d[o], p[o]
    _, first = np.unique(d.astype(np.int64) * 100000 + p, return_index=True)
    first.sort()
    ix, d = ix[first], d[first]
    if N:
        start = np.r_[0, np.flatnonzero(np.diff(d)) + 1]
        rank = np.arange(len(d)) - np.repeat(start, np.diff(np.r_[start, len(d)]))
        ix = ix[rank < N]
    return ix


def boot(dv, profit, B=2000, seed=5):
    if len(dv) == 0:
        return (None, None, None, 0, 0)
    u, inv = np.unique(dv, return_inverse=True)
    s = np.bincount(inv, profit)
    n = np.bincount(inv)
    r = np.random.default_rng(seed).integers(0, len(u), (B, len(u)))
    bs = s[r].sum(1) / n[r].sum(1)
    return (s.sum() / n.sum(), float(np.quantile(bs, .025)), float(np.quantile(bs, .975)), int(n.sum()), len(u))


def stats(Y, ix):
    out = {}
    pm = period_masks(Y.iloc[ix])
    d, pr, st = Y.d.values[ix], Y.profit.values[ix], Y.st.values[ix]
    for per, m in pm.items():
        if m.any():
            roi, lo, hi, n, days = boot(d[m], pr[m])
            w, l = (st[m] == "W").sum(), (st[m] == "L").sum()
            out[per] = dict(n=n, days=days, roi=roi, lo=lo, hi=hi, hit=w / max(w + l, 1))
    return out


def run_app(args):
    g, Y = args
    Y = Y.reset_index(drop=True)
    Y["dc"] = pd.factorize(Y.d, sort=True)[0]
    Y["pc"] = pd.factorize(Y.nk)[0]
    V = variants(Y)
    a, b = sel_periods(g)
    pm = period_masks(Y)
    ma, mb = pm[a], pm[b]
    kt = pm["26-27"]
    picks, res = [], []
    for name, mask, key, N in V:
        for side in ("B", "O", "U"):
            mk = mask if side == "B" else mask & (Y.side.values == side)
            ix = select(Y, mk, key, N)
            if len(ix) < 40:
                continue
            picks.append(ix)
            r = dict(name=name, side=side)
            for per, m in (("24-25", pm["24-25"]), ("25-26", pm["25-26"]), ("26-27", kt), ("dev", ma), ("val", mb)):
                s = ix[m[ix]]
                r[per] = [len(s), float(Y.profit.values[s].mean()) if len(s) else None]
            res.append(r)
    nv = len(picks)
    M = sparse.csr_matrix((np.ones(sum(map(len, picks))), (np.repeat(np.arange(nv), [len(x) for x in picks]), np.concatenate(picks))),
                          shape=(nv, len(Y)))

    def sub(m):
        Mm = M.multiply(m.astype(float)).tocsr()
        return Mm, np.asarray(Mm.sum(1)).ravel()

    parts = {"sel": sub(ma), "conf": sub(mb), "test": sub(kt)}
    nmin = 100 if g in ONE_SEASON else 200
    elig = parts["sel"][1] >= nmin
    rois = {k: (M_ @ Y.profit.values) / np.maximum(n, 1) for k, (M_, n) in parts.items()}
    # shuffle null: outcomes permuted among the same day, side and prop group (keeps base rates and prices of the leg)
    grp = Y.groupby(["d", "side", "pg"]).ngroup().values
    base = np.lexsort((np.arange(len(Y)), grp))
    st = Y.st.values
    win_pay = (1 / Y.be.values - 1)
    rng = np.random.default_rng(17)
    nmax, allpos = [], []
    best_i = int(np.flatnonzero(elig)[np.argmax(rois["sel"][elig])]) if elig.any() else None
    threeway = lambda rr: int((elig & (rr["sel"] > 0) & (rr["conf"] > 0) & ((rr["test"] > 0) | (parts["test"][1] == 0))).sum())
    obs_three = threeway(rois)
    for _ in range(NPERM):
        perm = np.lexsort((rng.random(len(Y)), grp))
        s2 = np.empty(len(Y), dtype=object)
        s2[base] = st[perm]
        pr = np.where(s2 == "W", win_pay, np.where(s2 == "L", -1.0, 0.0))
        rr = {k: (M_ @ pr) / np.maximum(n, 1) for k, (M_, n) in parts.items()}
        nmax.append(rr["sel"][elig].max() if elig.any() else np.nan)
        allpos.append(threeway(rr))
    nmax = np.array(nmax)
    # leading rows: top by selection window, and rows positive in every window
    order = np.argsort(-np.where(elig, rois["sel"], -9))[:12]
    pos = [i for i in np.flatnonzero(elig & (rois["sel"] > 0) & (rois["conf"] > 0) & ((rois["test"] > 0) | (parts["test"][1] == 0)))]
    pos = sorted(pos, key=lambda i: -min(rois["sel"][i], rois["conf"][i]))[:25]
    lead = list(dict.fromkeys(list(order) + pos))
    rows = []
    for i in lead:
        if not elig[i]:
            continue
        rows.append(dict(name=res[i]["name"], side=res[i]["side"], rank_sel=int(np.where(order == i)[0][0]) if i in order else -1,
                         stats=stats(Y, picks[i]), null_p_best=float((nmax >= rois["sel"][i]).mean())))
    return g, dict(n_variants=nv, n_eligible=int(elig.sum()), best=(res[best_i]["name"], res[best_i]["side"]) if best_i is not None else None,
                   best_sel=float(rois["sel"][best_i]) if best_i is not None else None,
                   null_max_mean=float(np.nanmean(nmax)), null_max_q95=float(np.nanquantile(nmax, .95)),
                   p_best=float((nmax >= rois["sel"][best_i]).mean()) if best_i is not None else None,
                   all_window_positive=obs_three, all_window_positive_null_mean=float(np.mean(allpos)),
                   all_window_positive_null_q95=float(np.quantile(allpos, .95)), windows=[a, b]), rows, res


# ------------------------------------------------------------------ pairwise reference, middles, line shopping
def reference_table(X):
    for g, Y in X.groupby("grp"):
        for r in REFS + ["fliff_sb", "sb", "med"]:
            col = "gsb" if r == "sb" else "gmed" if r == "med" else "g_" + r
            if r == g or (g == "pp_all" and r == "prizepicks"):
                continue
            gap = Y[col].values.astype(float)
            pm = period_masks(Y)
            for lab, m in (("fav0.5", (gap >= 0.5) & (gap < 1)), ("fav1", gap >= 1), ("fav", gap > 1e-9), ("eq", np.abs(gap) < 1e-9),
                           ("worse", gap < -1e-9)):
                for per in ("24-25", "25-26", "26-27"):
                    s = m & pm[per]
                    if s.sum() < 50:
                        continue
                    W = Y[s]
                    w, l = (W.st == "W").sum(), (W.st == "L").sum()
                    roi, lo, hi, n, days = boot(W.d.values, W.profit.values, B=600)
                    emit("ref", app=g, ref=r, cls=lab, per=per, n=n, hit=w / max(w + l, 1), roi=roi, lo=lo, hi=hi,
                         over_share=float((W.side == "O").mean()))


def accuracy(L, SB):
    """which line is closer to the result when two sources differ (common player-props)."""
    K = ["d", "nk", "prop"]
    cols = ["L_" + r for r in REFS + ["fliff_sb"]] + ["sbl"]
    W = L[K + cols + ["act"]].dropna(subset=["act"]).drop_duplicates(K)
    W = W.assign(s=np.where(W.d <= "2025-06-30", "24-25", np.where(W.d <= "2026-06-30", "25-26", "26-27")))
    for i, a in enumerate(cols):
        for b in cols[i + 1:]:
            Z = W[["s", "act", a, b]].dropna()
            Z = Z[(Z[a] - Z[b]).abs() > 1e-9]
            for s, z in Z.groupby("s"):
                if len(z) < 100:
                    continue
                ea, eb = (z[a] - z.act).abs(), (z[b] - z.act).abs()
                lo_side = np.where(z[a] < z[b], z[a], z[b])
                hi_side = np.where(z[a] < z[b], z[b], z[a])
                emit("acc", a=a, b=b, season=s, n=len(z), a_closer=float((ea < eb).mean()), b_closer=float((eb < ea).mean()),
                     mae_a=float(ea.mean()), mae_b=float(eb.mean()), over_low=float((z.act > lo_side).mean()),
                     under_high=float((z.act < hi_side).mean()), between=float(((z.act > lo_side) & (z.act < hi_side)).mean()))


def middles(X):
    Y = X[X.grp.isin(["pp_all", "underdog", "sleeper", "betr", "fliff"])]
    K = ["d", "nk", "prop"]
    cols = K + ["grp", "line", "st", "profit"]
    O = Y[Y.side == "O"][cols].drop_duplicates(K + ["grp"])
    U = Y[Y.side == "U"][cols].drop_duplicates(K + ["grp"])
    J = O.merge(U, on=K, suffixes=("_o", "_u"))
    J = J[(J.grp_o != J.grp_u) & (J.line_u - J.line_o >= 0.5)]
    J = J.assign(gap=np.select([J.line_u - J.line_o >= 2, J.line_u - J.line_o >= 1], ["2+", "1-1.5"], "0.5"),
                 s=np.where(J.d <= "2025-06-30", "24-25", np.where(J.d <= "2026-06-30", "25-26", "26-27")))
    for (gap, s), z in J.groupby(["gap", "s"]):
        pair = (z.profit_o + z.profit_u) / 2
        roi, lo, hi, n, days = boot(z.d.values, pair.values, B=1000)
        both = ((z.st_o == "W") & (z.st_u == "W")).mean()
        none = ((z.st_o == "L") & (z.st_u == "L")).mean()
        emit("middle", gap=gap, season=s, pairs=len(z), both_win=float(both), both_lose=float(none),
             corr=float(np.corrcoef(z.profit_o, z.profit_u)[0, 1]), pair_flat_roi=roi, lo=lo, hi=hi,
             pairs_per_day=len(z) / z.d.nunique())


def elected_sets(X, fs):
    """the current sets as leg lists (ranking proxies): UV = underdog U top10 by f2.1 value; PP value/anchor; Fliff/Sleeper published."""
    out = {}
    for name, g, side, key in (("UV_underdog_U_top10", "underdog", "U", "val"), ("PP_half_f21_top10", "prizepicks", "U", "val"),
                               ("PP_pxanchor_top10", "prizepicks", None, "px"), ("betr_U_top10", "betr", "U", "val")):
        Y = X[(X.grp == g) & ((X.side == side) if side else True)].reset_index(drop=True)
        Y["dc"] = pd.factorize(Y.d, sort=True)[0]
        Y["pc"] = pd.factorize(Y.nk)[0]
        out[name] = Y.iloc[select(Y, np.ones(len(Y), bool), -Y[key].values.astype(float), 10)]
    for a, name in (("fliff", "fliff_pub_top10"), ("sleeper", "sleeper_pub_top10")):
        F = fs[fs.app == a].copy()
        F["line"] = F.line.astype(float).round(2)
        Y = X[X.grp == a]
        out[name] = Y.merge(F[["d", "nk", "prop", "line", "side"]].drop_duplicates(), on=["d", "nk", "prop", "line", "side"])
    return out


def shopping(X, sets):
    """each elected leg vs the best line for the same side on any other bet app (then best price)."""
    A = X[X.grp.isin(["pp_all", "underdog", "sleeper", "betr", "fliff"])]
    A = A[["d", "nk", "prop", "side", "grp", "line", "st", "profit", "be"]].rename(
        columns={"grp": "g2", "line": "l2", "st": "st2", "profit": "pr2", "be": "be2"})
    for name, S in sets.items():
        if not len(S):
            continue
        S = S.reset_index(drop=True)
        S["i"] = np.arange(len(S))
        J = S[["i", "d", "nk", "prop", "side", "grp", "line", "be"]].merge(A, on=["d", "nk", "prop", "side"])
        J = J[J.g2.str.replace("pp_all", "prizepicks") != J.grp]
        sg = np.where(J.side == "O", 1.0, -1.0)
        J["gain"] = sg * (J.line - J.l2)
        J["edge"] = J.be - J.be2
        for mode in ("better_line", "same_line_better_price"):
            if mode == "better_line":
                K = J[J.gain >= 0.5].sort_values(["i", "gain", "be2"], ascending=[True, False, True])
            else:
                K = J[(J.gain.abs() < 1e-9) & (J.edge > 0.005)].sort_values(["i", "be2"])
            K = K.drop_duplicates("i")
            base = S.set_index("i").loc[K.i]
            for s, a, b in (("24-25", "2024", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027")):
                m = (K.d >= a) & (K.d <= b)
                ms = (S.d >= a) & (S.d <= b)
                if not ms.any():
                    continue
                k, bb = K[m.values], base[m.values]
                rec = dict(set=name, mode=mode, season=s, set_legs=int(ms.sum()), movable=len(k), share=len(k) / ms.sum(),
                           set_roi=float(S.profit[ms].mean()))
                if len(k):
                    d0 = boot(k.d.values, k.pr2.values - bb.profit.values, B=1500)
                    w0, l0 = (bb.st == "W").sum(), (bb.st == "L").sum()
                    w1, l1 = (k.st2 == "W").sum(), (k.st2 == "L").sum()
                    moved_all = S.profit[ms].sum() + (k.pr2.values - bb.profit.values).sum()
                    rec.update(mean_line_gain=float(k.gain.mean()), hit_at_home=w0 / max(w0 + l0, 1), hit_moved=w1 / max(w1 + l1, 1),
                               roi_home=float(bb.profit.mean()), roi_moved=float(k.pr2.mean()), diff=d0[0], diff_lo=d0[1], diff_hi=d0[2],
                               set_roi_if_moved=float(moved_all / ms.sum()), dest=k.g2.value_counts().to_dict())
                emit("shop", **rec)


# ------------------------------------------------------------------ slips
STRUCTS = {"prizepicks": [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)],
           "underdog": [("standard", 2)] + [("flex", k) for k in range(3, 7)],
           "sleeper": [("max", k) for k in range(2, 7)] + [("flex", k) for k in range(3, 7)],
           "betr": [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)],
           "fliff": [("max", k) for k in range(2, 7)]}
GL = {}


def pool_of(Y, ix):
    out = {}
    for r in Y.iloc[ix].itertuples():
        m = float(r.m) if r.app in ("underdog", "sleeper", "fliff") and r.m == r.m else 1.0
        out.setdefault(r.d, []).append(S7.Leg(r.app, r.d, r.nk, r.prop, r.line, r.side, m, r.team or "", r.game, "V" if r.st == "V" else r.st))
    return out


def slip_cell(job):
    g, label, key, structure, k, n = job
    app = "prizepicks" if g == "pp_all" else g
    pool = GL["pools"][key]
    days = [d for d in GL["days"] if d in pool]
    if len(days) < 10:
        return []
    sd = S7.SetDef("x", n, k, structure, app, 1, None, "random")
    try:
        S7.OUT.clear()
        nm, Z, _, _ = S7.run([("x", sd)], {"x": pool}, GL["slate"], SLIPG, days, player_cap=2)
        S7.rows("slip", label, nm, Z, days, GL["slate"], app=g, structure=structure, k=k)
    except Exception as e:
        return [("slip_err", json.dumps(dict(app=g, set=label, st=structure, k=k, err=repr(e)[:200])))]
    return list(S7.OUT)


def slips(X, app_out):
    jobs, pools = [], {}
    for g, (info, rows) in app_out.items():
        Y = X[X.grp == g].reset_index(drop=True)
        Y["dc"] = pd.factorize(Y.d, sort=True)[0]
        Y["pc"] = pd.factorize(Y.nk)[0]
        V = {v[0]: v for v in variants(Y)}
        a, b = sel_periods(g)
        chosen = []
        ranked = sorted([r for r in rows if r["rank_sel"] >= 0], key=lambda r: r["rank_sel"])
        chosen += [("sel%d" % (i + 1), r["name"], r["side"]) for i, r in enumerate(ranked[:3])]
        both = [r for r in rows if r["stats"].get(a, {}).get("roi", -1) > 0 and r["stats"].get(b, {}).get("roi", -1) > 0]
        both = sorted(both, key=lambda r: -min(r["stats"][a]["roi"], r["stats"][b]["roi"]))
        chosen += [("robust%d" % (i + 1), r["name"], r["side"]) for i, r in enumerate(both[:3])]
        chosen += [("base_value", "rank:val|top10", "U"), ("base_value_B", "rank:val|top10", "B")]
        seen = set()
        rng = np.random.default_rng(1)
        V["random|top10"] = ("random|top10", np.ones(len(Y), bool), rng.random(len(Y)), 10)
        chosen += [("random", "random|top10", "B"), ("random_U", "random|top10", "U")]
        for tag, name, side in chosen:
            if (name, side) in seen or name not in V:
                continue
            seen.add((name, side))
            _, mask, key, N = V[name]
            mk = mask if side == "B" else mask & (Y.side.values == side)
            ix = select(Y, mk, key, N or 15)
            if len(ix) < 40:
                continue
            pid = f"{g}|{tag}"
            pools[pid] = pool_of(Y, ix)
            label = f"{tag}:{name}:{side}"
            n = N or 15
            for structure, k in STRUCTS["prizepicks" if g == "pp_all" else g]:
                jobs.append((g, label, pid, structure, k, max(n, k)))
    GL["pools"] = pools
    log("slip jobs", len(jobs))
    with mp.get_context("fork").Pool(4) as p:
        for i, r in enumerate(p.imap_unordered(slip_cell, jobs, chunksize=1)):
            OUT.extend(r)
            if i % 100 == 0:
                log("slip", i)


def overlap(X, app_out, sets):
    """how much of each leading rule is already inside the current set of the same app, and the ROI of the rest."""
    home = {"prizepicks": "PP_half_f21_top10", "pp_all": "PP_pxanchor_top10", "underdog": "UV_underdog_U_top10", "betr": "betr_U_top10",
            "fliff": "fliff_pub_top10", "sleeper": "sleeper_pub_top10"}
    for g, (info, rows) in app_out.items():
        Y = X[X.grp == g].reset_index(drop=True)
        Y["dc"] = pd.factorize(Y.d, sort=True)[0]
        Y["pc"] = pd.factorize(Y.nk)[0]
        V = {v[0]: v for v in variants(Y)}
        S = sets.get(home[g])
        if S is None or not len(S):
            continue
        have = set(zip(S.d, S.nk, S["prop"], S.side))
        a, b = sel_periods(g)
        both = [r for r in rows if r["stats"].get(a, {}).get("roi", -1) > 0 and r["stats"].get(b, {}).get("roi", -1) > 0]
        for r in sorted([r for r in rows if 0 <= r["rank_sel"] < 3], key=lambda r: r["rank_sel"]) + both[:4]:
            _, mask, key, N = V[r["name"]]
            mk = mask if r["side"] == "B" else mask & (Y.side.values == r["side"])
            W = Y.iloc[select(Y, mk, key, N)]
            inn = np.array([t in have for t in zip(W.d, W.nk, W["prop"], W.side)])
            out = W[~inn]
            roi, lo, hi, n, days = boot(out.d.values, out.profit.values)
            emit("overlap", app=g, rule=r["name"], side=r["side"], vs=home[g], share_in_set=float(inn.mean()), rest_n=n, rest_roi=roi, lo=lo, hi=hi,
                 per_day=len(W) / max(W.d.nunique(), 1))


def save(c):
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {NS}x2_xapp9_out")
        cur.execute(f"CREATE TABLE {NS}x2_xapp9_out (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {NS}x2_xapp9_out (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
    log("saved", len(OUT))


def main():
    c, L0, SB, slate, fs = load()
    L = prep(L0, SB)
    del L0
    # check: p_mkt is the side's own probability if O and U of one line sum to 1
    k = L[L.p_mkt.notna()].groupby(["d", "app", "nk", "prop", "line"]).p_mkt.agg(["sum", "size"])
    k = k[k["size"] == 2]
    emit("meta", pmkt_two_side_sum_mean=float(k["sum"].mean()), pmkt_pairs=len(k))
    X = cands(L)
    log("candidates", len(X))
    cov = X.groupby(["grp", X.d.str[:4]]).agg(n=("d", "size"), sb=("gsb", lambda s: s.notna().mean()), med=("gmed", lambda s: s.notna().mean()),
                                              px=("px", lambda s: s.notna().mean()), pw=("pw", lambda s: s.notna().mean()),
                                              pm=("pm_side", lambda s: s.notna().mean()))
    for (g, y), r in cov.iterrows():
        emit("cov", app=g, year=y, **r.to_dict())
    reference_table(X)
    log("reference table done")
    accuracy(L, SB)
    middles(X)
    sets = elected_sets(X, fs)
    shopping(X, sets)
    log("shopping done")
    c.close()
    app_out = {}
    with mp.get_context("fork").Pool(3) as p:
        for g, info, rows, allres in p.imap_unordered(run_app, [(g, Y) for g, Y in X.groupby("grp")]):
            app_out[g] = (info, rows)
            emit("search", app=g, **info)
            for r in rows:
                emit("lead", app=g, **r)
            for i in range(0, len(allres), 100):
                emit("allv", app=g, rows=[[r["name"], r["side"]] + [r[p_] for p_ in ("24-25", "25-26", "26-27", "dev", "val")]
                                          for r in allres[i:i + 100]])
            log(g, "variants", info["n_variants"], info["best"], info["best_sel"], info["p_best"])
    days = sorted(d for d in slate if "2024-07-01" <= d <= END)
    GL["days"], GL["slate"] = days, slate
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    save(c)                       # leg-level results are kept even if the slip stage fails
    c.close()
    slips(X, app_out)
    overlap(X, app_out, sets)
    # spot check: raw legs with their gaps
    s = X[(X.grp == "underdog") & (X.gmed >= 1)].sort_values(["d", "nk"]).tail(400).sample(6, random_state=1)
    emit("spot", legs=s[["d", "app", "nk", "prop", "line", "side", "st", "act", "m", "gmed", "gsb", "L_prizepicks", "L_underdog", "L_sleeper",
                         "L_betr", "L_fliff", "sbl", "nb"]].to_dict("records"))
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    save(c)
    c.close()


# ------------------------------------------------------------------ batch 2 (STAGE=b): disagreement as a veto on the existing rankers, price gap at equal lines
NPB = int(os.environ.get("NPB", "10" if SMOKE else "60"))


def price_gaps(L):
    """same line, same side: own decimal price / other app's price - 1 (positive = own app pays more)."""
    K = ["d", "nk", "prop", "line", "side"]
    for a in ("underdog", "sleeper", "fliff", "fliff_sb"):
        P = L[(L.app == a) & (L.m > 0)][K + ["m"]].copy()
        P["x"] = P.m * (1.78 if a == "underdog" else 1.0)          # UD modifier on the 3-pick per-leg base
        P = P.groupby(K).x.mean().rename("px_" + a).reset_index()
        n0 = len(L)
        L = L.merge(P, on=K, how="left")
        assert len(L) == n0
    own = np.where(L.app == "underdog", L.m * 1.78, np.where(L.app.isin(["sleeper", "fliff"]), L.m, np.nan))
    for a in ("underdog", "sleeper", "fliff", "fliff_sb"):
        L["pr_" + a] = np.where((L.app == a) | ((L.app == "fliff") & (a == "fliff_sb")), np.nan, own / L["px_" + a] - 1)
    return L


def vetoes(Y):
    a = Y.app.iloc[0]
    nz = lambda x: np.nan_to_num(x.astype(float), nan=0.0)
    gm, gsb = nz(Y.gmed.values), nz(Y.gsb.values)
    f = {"no_app_better_line": Y.against.values == 0, "not_worse_median": gm >= 0, "not_worse_sb": gsb >= 0,
         "not_worse_med_and_sb": (gm >= 0) & (gsb >= 0), "drop_worse_by1_med": gm > -1, "drop_worse_by1_sb": gsb > -1,
         "drop_better_by1_med": gm < 1, "drop_better_by1_sb": gsb < 1, "only_equal_med": np.abs(gm) < 1e-9,
         "has_other_app": Y.nref.values > 0, "two_other_apps": Y.nref.values >= 2,
         "strictly_best": (Y.agree.values >= 1) & (Y.agree.values == Y.nref.values),
         "not_alone_and_not_worse": (Y.nref.values > 0) & (Y.against.values == 0)}
    for r in REFS + ["fliff_sb"]:
        if r != a and np.isfinite(Y["g_" + r].values.astype(float)).mean() > .03:
            f[f"not_worse_{r}"] = nz(Y["g_" + r].values) >= 0
    for r in ("underdog", "sleeper", "fliff", "fliff_sb"):
        col = Y["pr_" + r].values.astype(float)
        if np.isfinite(col).mean() > .03:
            f[f"price_not_below_{r}"] = nz(col) >= 0
            f[f"drop_price_below_{r}_8pct"] = nz(col) > -.08
            for t in (.03, .08, .15):
                f[f"price_above_{r}>={t}"] = nz(col) >= t
    return f


def cellset(Y):
    val, pw = Y.val.values.astype(float), Y.pw.values.astype(float)
    return [(f"{kn}|top{N}|{side}", -k, N, side) for kn, k in (("val", val), ("pw", pw)) for N in (2, 5, 10, 20) for side in ("B", "O", "U")]


def paired(d1, p1, d0, p0, B=1500, seed=9):
    if not len(d1) or not len(d0):
        return None
    u = np.unique(np.r_[d1, d0])

    def agg(d, p):
        i = np.searchsorted(u, d)
        return np.bincount(i, p, minlength=len(u)), np.bincount(i, minlength=len(u))
    s1, n1 = agg(d1, p1)
    s0, n0 = agg(d0, p0)
    r = np.random.default_rng(seed).integers(0, len(u), (B, len(u)))
    bs = s1[r].sum(1) / np.maximum(n1[r].sum(1), 1) - s0[r].sum(1) / np.maximum(n0[r].sum(1), 1)
    return [float(p1.mean() - p0.mean()), float(np.quantile(bs, .025)), float(np.quantile(bs, .975)), float(p1.mean()), int(len(p1))]


def veto_app(args):
    g, Y = args
    Y = Y.reset_index(drop=True)
    Y["dc"] = pd.factorize(Y.d, sort=True)[0]
    Y["pc"] = pd.factorize(Y.nk)[0]
    a, b = sel_periods(g)
    pm = period_masks(Y)
    per = [("24-25", pm["24-25"]), ("25-26", pm["25-26"]), ("26-27", pm["26-27"]), ("sel", pm[a]), ("conf", pm[b])]
    prof, dv = Y.profit.values, Y.d.values
    cells = cellset(Y)
    V = vetoes(Y)
    side = Y.side.values
    picks = lambda mask, c: select(Y, mask if c[3] == "B" else mask & (side == c[3]), c[1], c[2])
    every = np.ones(len(Y), bool)
    base = {c[0]: picks(every, c) for c in cells}
    grp = Y.groupby(["d", "side"]).ngroup().values
    order = np.lexsort((np.arange(len(Y)), grp))
    rng = np.random.default_rng(3)

    def avg_diff(mask, m):
        out = []
        for c in cells:
            i1, i0 = picks(mask, c), base[c[0]]
            i1, i0 = i1[m[i1]], i0[m[i0]]
            if len(i1) >= 40 and len(i0) >= 40:
                out.append(prof[i1].mean() - prof[i0].mean())
        return (float(np.mean(out)) if out else None), len(out), (float(np.mean([x > 0 for x in out])) if out else None)

    res = []
    for name, mask in V.items():
        mask = np.asarray(mask, bool)
        rec = dict(app=g, veto=name, kept_share=float(mask.mean()), per={}, head={})
        for pn, m in per:
            d, n, up = avg_diff(mask, m)
            rec["per"][pn] = [d, n, up]
        if rec["per"]["sel"][0] is None:
            continue
        ge = 0
        for _ in range(NPB):
            perm = np.lexsort((rng.random(len(Y)), grp))
            sh = np.empty(len(Y), bool)
            sh[order] = mask[perm]                    # same number of legs removed per day and side, chosen at random
            d = avg_diff(sh, pm[a])[0]
            ge += d is not None and d >= rec["per"]["sel"][0]
        rec["null_p"] = ge / NPB
        for c in cells:
            if c[0] not in ("val|top10|U", "val|top10|B", "val|top2|U", "val|top5|U", "val|top10|O"):
                continue
            i1, i0 = picks(mask, c), base[c[0]]
            rec["head"][c[0]] = {pn: paired(dv[i1[m[i1]]], prof[i1[m[i1]]], dv[i0[m[i0]]], prof[i0[m[i0]]]) for pn, m in per}
        res.append(rec)
    return g, res


def stage_b():
    c, L0, SB, slate, fs = load()
    L = price_gaps(prep(L0, SB))
    del L0
    X = cands(L)
    c.close()
    log("candidates", len(X))
    allres = {}
    with mp.get_context("fork").Pool(3) as p:
        for g, res in p.imap_unordered(veto_app, [(g, Y) for g, Y in X.groupby("grp")]):
            allres[g] = res
            for r in res:
                emit("veto", **r)
            log(g, "vetoes", len(res))
    # published Fliff / Sleeper sets: kept legs vs dropped legs under each veto
    for a in ("fliff", "sleeper"):
        F = fs[fs.app == a].copy()
        F["line"] = F.line.astype(float).round(2)
        Y = X[X.grp == a].reset_index(drop=True)
        key = set(zip(F.d, F.nk, F["prop"], F.line, F.side))
        inset = np.array([t in key for t in zip(Y.d, Y.nk, Y["prop"], Y.line, Y.side)])
        for name, mask in vetoes(Y).items():
            mask = np.asarray(mask, bool)
            for pn, a1, a2 in (("h1", "2026-07-01", HALF), ("h2", HALF + "z", "2027"), ("26-27", "2026-07-01", "2027")):
                m = inset & (Y.d.values.astype(str) >= a1) & (Y.d.values.astype(str) <= a2)
                k, o = np.flatnonzero(m & mask), np.flatnonzero(m & ~mask)
                al = np.flatnonzero(m)
                if len(k) < 30 or len(o) < 30:
                    continue
                emit("pubveto", app=a, veto=name, per=pn, kept=paired(Y.d.values[k], Y.profit.values[k], Y.d.values[al], Y.profit.values[al]),
                     dropped_n=len(o), dropped_roi=float(Y.profit.values[o].mean()))
    # slips: the two vetoes best on the selection window per app, against the same ranker without veto
    jobs, pools = [], {}
    for g, res in allres.items():
        Y = X[X.grp == g].reset_index(drop=True)
        Y["dc"] = pd.factorize(Y.d, sort=True)[0]
        Y["pc"] = pd.factorize(Y.nk)[0]
        V = vetoes(Y)
        good = sorted([r for r in res if r["kept_share"] >= .15], key=lambda r: -r["per"]["sel"][0])[:2]
        for tag, mask in [("base", np.ones(len(Y), bool))] + [(r["veto"], np.asarray(V[r["veto"]], bool)) for r in good]:
            for side in ("B", "U"):
                mk = mask if side == "B" else mask & (Y.side.values == side)
                ix = select(Y, mk, -Y.val.values.astype(float), 10)
                if len(ix) < 40:
                    continue
                pid = f"{g}|{tag}|{side}"
                pools[pid] = pool_of(Y, ix)
                for structure, k in STRUCTS["prizepicks" if g == "pp_all" else g]:
                    jobs.append((g, f"veto:{tag}:{side}", pid, structure, k, 10))
    GL["pools"] = pools
    GL["days"], GL["slate"] = sorted(d for d in slate if "2024-07-01" <= d <= END), slate
    log("slip jobs", len(jobs))
    with mp.get_context("fork").Pool(4) as p:
        for r in p.imap_unordered(slip_cell, jobs, chunksize=1):
            OUT.extend(r)
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {NS}x2_xapp9_b")
        cur.execute(f"CREATE TABLE {NS}x2_xapp9_b (id serial, section text, data jsonb)")
        with cur.copy(f"COPY {NS}x2_xapp9_b (section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
    log("saved", len(OUT))
    c.close()


if __name__ == "__main__":
    stage_b() if os.environ.get("STAGE") == "b" else main()
