#!/usr/bin/env python3
"""X2 PERIOD R1 (research only): score the x2_base2 baseline on period props and thin full-game props vs line, last-10 and price.
Writes ONLY nba_research.x2_period_eval (STAGE=all). Env: STAGE=sample|all"""
import io, json, os, time
import numpy as np, pandas as pd
from scipy import stats as st

STAGE = os.environ.get("STAGE", "sample"); T0 = time.time()
def log(*a): print(f"[{time.time()-T0:5.0f}s]", *a, flush=True)

PERIOD = {"points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1", "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1",
          "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "threes_made_h1": "fg3m_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1",
          "1h_pts_+_rebs_+_asts": "pra_h1", "1q_pts_+_rebs_+_asts": "pra_q1"}
QW = {"quarters_with_3+_points": 3, "quarters_with_5+_points": 5}
THIN = {"blocks": "blk", "steals": "stl", "stocks": "stocks", "turnovers": "tov", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf",
        "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a", "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m",
        "threes_attempted": "fg3a", "fga": "fga", "fgm": "fgm", "fantasy_points": "fantasy"}
ALLP = {**PERIOD, **QW, **THIN}
CANON = {"1h_pts_+_rebs_+_asts": "pra_h1", "1q_pts_+_rebs_+_asts": "pra_q1", "two_pointers_attempts": "two_pointers_attempted"}
TOPN = [1, 2, 3, 5, 7, 10, 15, 20]
BE = {"prizepicks": .542, "betr": .5425, "underdog": .5345}   # 2-pick / best flex break-even per leg at factor 1.0
PRICED_APPS = ("sleeper", "fliff", "fliff_sb")
UG = np.linspace(0, 1, 51)
EV = {}


def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='120s'"); return c

def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False)

def show(name, df, n=60):
    EV[name] = df
    print(f"\n### {name} ({len(df)} rows)"); print(df.head(n).to_csv(index=False, sep="|", float_format="%.4g").rstrip(), flush=True)

def cdf(prop, mu, phi, k):
    mu = np.maximum(mu, .01)
    if prop == "fantasy": return st.gamma.cdf(np.maximum(k, 1e-6), mu / phi, scale=phi)
    ph = np.maximum(phi, 1.02); return np.where(k < 0, 0., st.nbinom.cdf(np.floor(k + 1e-9), mu / (ph - 1), 1 / ph))

def pover(prop, mu, phi, line, G):
    def g(u):
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u)); return G[r, i] * (1 - f) + G[r, i + 1] * f
    integ = np.abs(line - np.round(line)) < 1e-6
    hi = g(cdf(prop, mu, phi, line)); lo = np.where(integ & (prop != "fantasy"), g(cdf(prop, mu, phi, line - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)

def auc(p, y):
    r = st.rankdata(p); n1 = y.sum(); n0 = len(y) - n1
    return np.nan if n1 == 0 or n0 == 0 else (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
def lgt(p): p = np.clip(p, .02, .98); return np.log(p / (1 - p))
def ll(p, y): p = np.clip(p, .02, .98); return float(-(y * np.log(p) + (1 - y) * np.log(1 - p)).mean())
def slope(p, y):
    X = np.column_stack([np.ones(len(y)), lgt(p)]); b = np.zeros(2)
    for _ in range(30):
        m = 1 / (1 + np.exp(-X @ b)); H = (X * (m * (1 - m))[:, None]).T @ X + 1e-6 * np.eye(2); s = np.linalg.solve(H, X.T @ (y - m)); b += s
        if np.abs(s).max() < 1e-8: break
    return b[1]


def load(c):
    months = pd.period_range("2024-10", "2026-12", freq="M") if STAGE == "all" else pd.period_range("2026-12", "2026-12", freq="M")
    inl = ",".join("'" + p + "'" for p in ALLP)
    L, B = [], []
    for m in months:
        a, b = str(m.start_time.date()), str(m.end_time.date())
        x = q(c, f"""SELECT game_date d, app, season, player_id pid, prop, line, side, line_type lt, is_alt, mult, won, void, p_mkt FROM nba_research.x2_legs
            WHERE app IN ('prizepicks','underdog','sleeper','betr','fliff','fliff_sb') AND game_date BETWEEN '{a}' AND '{b}'
              AND prop IN ({inl}) AND player_id IS NOT NULL AND playable AND line_type<>'promo'
              AND (NOT is_alt OR prop IN ('points_q1','rebounds_q1','pra_q1','quarters_with_3+_points','quarters_with_5+_points'))""")
        if len(x):
            L.append(x); B.append(q(c, f"SELECT game_date d, player_id pid, mean, phi FROM nba_research.x2_base2 WHERE game_date BETWEEN '{a}' AND '{b}'"))
        log(m, len(x))
    L = pd.concat(L, ignore_index=True); B = pd.concat(B, ignore_index=True).drop_duplicates(["d", "pid"])
    L["d"] = pd.to_datetime(L.d); B["d"] = pd.to_datetime(B.d)
    L = L[~((L.d >= "2026-09-01") & (L.d < "2026-10-20"))]
    for k in ("line", "won", "mult", "p_mkt", "pid"): L[k] = pd.to_numeric(L[k])
    L["is_alt"] = L.is_alt.isin([True, "t"])
    return L.reset_index(drop=True), B.reset_index(drop=True)


def history(c):
    cols = "nba_player_id pid, game_id::bigint gid, game_date d, pts, reb, ast, fg3m, fg3a, stl, blk, tov, fga, fgm, fta, ftm, oreb, dreb, pf"
    h = pd.concat([q(c, f"SELECT {cols} FROM nba_stats.player_game_log{s} WHERE min>0 AND game_date>='2023-10-01'") for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["pid", "gid"])
    p = q(c, """SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, period, pts, reb, ast, fg3m FROM nba_stats.player_period_log WHERE period<=2 AND game_date>='2023-10-01'
        UNION ALL SELECT replace(player_id,'nba_','')::bigint, game_id::bigint, period, pts, oreb+dreb, ast, fg3m FROM nba_research.x2_raw_player_period WHERE period<=4""")
    p4 = q(c, "SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, period, pts, reb, ast, fg3m FROM nba_stats.player_period_log WHERE period IN (3,4) AND game_date>='2026-10-20'")
    p = pd.concat([p, p4], ignore_index=True).drop_duplicates(["pid", "gid", "period"])
    have = set(p.gid)
    h["d"] = pd.to_datetime(h.d)
    h["fg2a"] = h.fga - h.fg3a; h["fg2m"] = h.fgm - h.fg3m; h["stocks"] = h.stl + h.blk
    h["fantasy"] = h.pts + 1.2 * h.reb + 1.5 * h.ast + 3 * h.stl + 3 * h.blk - h.tov
    for nm, per in (("q1", [1]), ("h1", [1, 2])):
        s = p[p.period.isin(per)].groupby(["pid", "gid"])[["pts", "reb", "ast", "fg3m"]].sum()
        z = s.reindex(pd.MultiIndex.from_frame(h[["pid", "gid"]]))
        hasg = h.gid.isin(have).values
        for k in ("pts", "reb", "ast", "fg3m"): h[f"{k}_{nm}"] = np.where(hasg, z[k].fillna(0).values, np.nan)
        h[f"pra_{nm}"] = h[f"pts_{nm}"] + h[f"reb_{nm}"] + h[f"ast_{nm}"]
    pt = p.pivot_table(index=["pid", "gid"], columns="period", values="pts", aggfunc="sum").reindex(pd.MultiIndex.from_frame(h[["pid", "gid"]]))
    for thr in (3, 5): h[f"qw{thr}"] = np.where(h.gid.isin(have).values, (pt.fillna(0).values >= thr).sum(1), np.nan)
    h = h.sort_values(["pid", "d"]).reset_index(drop=True)
    return h, have


def main():
    c = conn()
    L, B = load(c); log("legs", len(L), "base rows", len(B))
    P = q(c, "SELECT prop_id, prop FROM nba_research.x2_base2_props"); PID = dict(zip(P["prop"], P.prop_id))
    cal = q(c, "SELECT prop_id, month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal")
    CAL = {}
    for (pi, mo), g in cal.groupby(["prop_id", "month"]):
        g = g.sort_values("mu_bin"); CAL[(pi, str(mo)[:7])] = (g.mu_from.values[1:], np.array([[float(v) for v in s.strip("{}").split(",")] for s in g.g]))
    parse = lambda s: np.array([np.array([np.nan if v == "NULL" else float(v) for v in x.strip("{}").split(",")]) for x in s])
    MEAN, PHI = parse(B["mean"].values), parse(B.phi.values)
    ix = pd.Series(np.arange(len(B)), index=pd.MultiIndex.from_frame(B[["d", "pid"]]))
    L["ri"] = ix.reindex(pd.MultiIndex.from_frame(L[["d", "pid"]])).values
    show("unmatched_to_baseline", L.assign(u=L.ri.isna()).groupby(["app", "season"]).u.agg(["size", "mean"]).reset_index())
    L = L[L.ri.notna()].reset_index(drop=True); L["ri"] = L.ri.astype(int)

    # ---- actuals, independent grading, naive last-10
    h, have = history(c); log("history", len(h))
    col = {p: (f"qw{QW[p]}" if p in QW else ALLP[p]) for p in ALLP}
    hk = pd.Series(np.arange(len(h)), index=pd.MultiIndex.from_frame(h[["d", "pid"]])); hk = hk[~hk.index.duplicated()]
    L["hi"] = hk.reindex(pd.MultiIndex.from_frame(L[["d", "pid"]])).values
    dn = lambda s: (s.values.astype("datetime64[D]") - np.datetime64("2020-01-01")).astype(np.int64)
    hkey = h.pid.values.astype(np.int64) * 100000 + dn(h.d); start = h.pid.values
    L["act"] = np.nan; L["l10"] = np.nan; L["naive"] = np.nan
    lkey = L.pid.values.astype(np.int64) * 100000 + dn(L.d)
    for p, g in L.groupby("prop"):
        v = h[col[p]].values.astype(float); i = g.index.values
        has = g.hi.notna().values; L.loc[i[has], "act"] = v[g.hi.values[has].astype(int)]
        end = np.searchsorted(hkey, lkey[i], "left")
        M = np.full((len(i), 10), np.nan)
        for k in range(10):
            j = end - 1 - k; ok = (j >= 0); ok[ok] &= start[j[ok]] == g.pid.values[ok]
            M[ok, k] = v[j[ok]]
        n = (~np.isnan(M)).sum(1); line = g.line.values[:, None]
        L.loc[i, "l10"] = np.where(n >= 5, np.nansum(M, 1) / np.maximum(n, 1), np.nan)
        over = (M > line).sum(1); nonpush = n - (M == line).sum(1)
        L.loc[i, "naive"] = np.where(n >= 5, (over + .5) / (nonpush + 1), np.nan)
    mywon = np.where(L.act.isna() | (L.act == L.line), np.nan, np.where(L.side == "O", L.act > L.line, L.act < L.line).astype(float))
    chk = L.assign(mine=mywon, both=L.won.notna() & ~np.isnan(mywon))
    chk["diff"] = chk.both & (chk.won != chk.mine); chk["only_mine"] = L.won.isna() & ~np.isnan(mywon); chk["only_legs"] = L.won.notna() & np.isnan(mywon)
    show("grading_check", chk.groupby("prop")[["both", "diff", "only_mine", "only_legs"]].sum().reset_index())
    fill = chk.only_mine & L["prop"].isin(["1h_pts_+_rebs_+_asts", "1q_pts_+_rebs_+_asts", "pra_q1"])
    L.loc[fill, "won"] = mywon[fill.values]; log("self graded", int(fill.sum()))
    L["prop"] = L["prop"].replace(CANON)

    # ---- baseline probability (over) and median
    L["pov"] = np.nan; L["mu"] = np.nan; L["med"] = np.nan
    mon = L.d.dt.strftime("%Y-%m")
    def calib(name, ri, month):
        pi = PID[name]; mu = MEAN[ri, pi]; G = np.tile(UG, (len(ri), 1))
        for mo in np.unique(month):
            if (pi, mo) in CAL:
                m = month == mo; cuts, tab = CAL[(pi, mo)]; G[m] = tab[np.searchsorted(cuts, mu[m])]
        return mu, PHI[ri, pi], G
    for p, g in L.groupby("prop"):
        i = g.index.values; ri = g.ri.values; month = mon.values[i]
        if p in QW:
            dist = np.zeros((len(i), 5)); dist[:, 0] = 1
            for k in (1, 2, 3, 4):
                mu, ph, G = calib(f"pts_q{k}", ri, month); pk = pover(f"pts_q{k}", mu, ph, np.full(len(i), QW[p] - .5), G)
                nd = dist * (1 - pk)[:, None]; nd[:, 1:] += dist[:, :-1] * pk[:, None]; dist = nd
            L.loc[i, "pov"] = np.clip((dist * (np.arange(5)[None, :] > g.line.values[:, None])).sum(1), .001, .999)
            L.loc[i, "mu"] = (dist * np.arange(5)).sum(1); continue
        s = ALLP[p]; mu, ph, G = calib(s, ri, month)
        L.loc[i, "pov"] = pover(s, mu, ph, g.line.values, G); L.loc[i, "mu"] = mu
        step = .5 if s == "fantasy" else 1.; k = np.floor(mu * .3 / step) * step; md = np.full(len(i), np.nan)
        for _ in range(200):
            f = 1 - pover(s, mu, ph, k + (.5 if s != "fantasy" else 0), G); hit = np.isnan(md) & (f >= .5); md[hit] = k[hit]
            if not np.isnan(md).any(): break
            k = k + step
        L.loc[i, "med"] = md
    L = L[L.pov.notna()].reset_index(drop=True); log("scored", len(L))

    # ---- price probability (over), from the two sides' multipliers
    k = ["d", "app", "pid", "prop", "line", "is_alt"]
    mo = L[L.side == "O"].drop_duplicates(k).set_index(k).mult; mu_ = L[L.side == "U"].drop_duplicates(k).set_index(k).mult
    pr = ((1 / mo) / (1 / mo + 1 / mu_)).rename("price")
    L = L.join(pr, on=k); L.loc[~L.app.isin(("underdog",) + PRICED_APPS), "price"] = np.nan
    L.loc[(L.app == "underdog") & (L.season != "2026-27"), "price"] = np.nan   # 2024-26 UD multipliers are placeholders
    L["cls"] = np.where(L["prop"].isin(set(CANON.get(a, a) for a in PERIOD) | set(QW)), "period", "thin")

    # ---- 1. scorecard, one row per line (Over orientation), main lines
    g1 = L[(~L.is_alt) & L.won.notna()].copy()
    g1["y"] = np.where(g1.side == "O", g1.won, 1 - g1.won)
    one = g1.sort_values("side").drop_duplicates(["d", "app", "pid", "prop", "line"])
    def card(z, keys):
        o = []
        for kk, g in z.groupby(keys):
            y = g.y.values.astype(float); n = len(g)
            r = dict(zip(keys, kk)); r.update(n=n, days=g.d.nunique(), over_hit=y.mean())
            e = g[g.act.notna() & g.l10.notna()]
            if len(e) and not str(r["prop"]).startswith("quarters"):
                r.update(mae_base_mean=np.abs(e.act - e.mu).mean(), mae_base_med=np.abs(e.act - e.med).mean(), mae_line=np.abs(e.act - e.line).mean(), mae_l10=np.abs(e.act - e.l10).mean(),
                         bias_base=(e.mu - e.act).mean(), bias_line=(e.line - e.act).mean(), bias_l10=(e.l10 - e.act).mean(), int_median_at_half_line=float(((e.line % 1) != 0).mean()))
            if n >= 60 and 0 < y.mean() < 1:
                r.update(slope_base=slope(g.pov.values, y), auc_base=auc(g.pov.values, y), ll_base=ll(g.pov.values, y))
                for nm, cn in (("l10", "naive"), ("price", "price"), ("mkt", "p_mkt")):
                    m = g[cn].notna().values
                    if m.sum() >= 60 and 0 < y[m].mean() < 1:
                        x = g[cn].values[m]; r.update({f"n_{nm}": int(m.sum()), f"auc_{nm}": auc(x, y[m]), f"ll_{nm}": ll(x, y[m]), f"auc_base_on_{nm}": auc(g.pov.values[m], y[m]), f"ll_base_on_{nm}": ll(g.pov.values[m], y[m])})
            o.append(r)
        return pd.DataFrame(o)
    show("scorecard_prop", card(one, ["cls", "app", "prop", "season"]), 400)
    show("scorecard_pooled", card(one.assign(prop="ALL"), ["cls", "app", "prop", "season"]))
    one["priced"] = np.where(one.p_mkt.notna(), "sharp", "nosharp")
    show("scorecard_thin_priced", card(one[one.cls == "thin"].assign(prop="ALL"), ["app", "priced", "prop", "season"]))
    show("scorecard_thin_prop_priced", card(one[one.cls == "thin"], ["app", "priced", "prop", "season"]), 0)
    # by side picked, and disagreement buckets
    one["pick"] = np.where(one.pov > .5, "O", "U"); one["pp"] = np.maximum(one.pov, 1 - one.pov); one["hit"] = np.where(one.pick == "O", one.y, 1 - one.y)
    one["gap"] = pd.cut(one.pp - .5, [-.001, .02, .05, .1, .15, .2, .5], labels=["0-2", "2-5", "5-10", "10-15", "15-20", "20+"])
    agg = dict(n=("hit", "size"), hit=("hit", "mean"), pred=("pp", "mean"), over_hit=("y", "mean"))
    show("disagreement", one.groupby(["cls", "app", "season", "pick", "gap"], observed=True).agg(**agg).reset_index(), 0)
    show("disagreement_pooled", one.groupby(["cls", "season", "pick", "gap"], observed=True).agg(**agg).reset_index(), 80)
    o = []
    for kk, g in g1.groupby(["cls", "app", "season", "side"]):
        if len(g) >= 60:
            p = np.where(g.side == "O", g.pov, 1 - g.pov); w = g.won.values.astype(float)
            o.append(dict(zip(["cls", "app", "season", "side"], kk), n=len(g), hit=w.mean(), pred=p.mean(), slope=slope(p, w), auc=auc(p, w), ll=ll(p, w)))
    show("by_side", pd.DataFrame(o), 60)

    # ---- 2. top-N matrix with exact within-day shuffled placebo
    R = L[L.won.notna() & (~L.is_alt | L["prop"].isin(list(QW)))].copy()
    R = R[~((R.app == "prizepicks") & R["lt"].isin(["goblin", "demon"]) & ~R["prop"].isin(list(QW)))]
    R["pp"] = np.where(R.side == "O", R.pov, 1 - R.pov)
    R["pl"] = np.where(R.side == "O", R.price, 1 - R.price); R["nv"] = np.where(R.side == "O", R.naive, 1 - R.naive)
    dec = np.where(R.app.isin(PRICED_APPS), R.mult, np.where(R.app == "underdog", R.mult.fillna(1.) / BE["underdog"], 1 / R.app.map(BE).astype(float)))
    R["dec"] = dec; R = R[R.dec.notna() & ~R["prop"].isin(list(QW)) | R["prop"].isin(list(QW))].copy()
    R.loc[R["prop"].isin(list(QW)), "dec"] = np.nan   # demon-only, no quoted multiplier
    R["ret"] = R.won * R.dec - 1
    R["ev"] = R.pp * R.dec

    def cell(g, score, tag, o, keyd):
        g = g[g[score].notna()]
        if len(g) < 30: return
        g = g.sort_values(["d", score], ascending=[True, False], kind="stable")
        di = pd.factorize(g.d)[0]; nd = di.max() + 1; m = np.bincount(di, minlength=nd).astype(float)
        rank = np.arange(len(g)) - np.r_[0, np.cumsum(m)[:-1]].astype(int)[di]
        w = g.won.values.astype(float); r = g.ret.values.astype(float); dv = g.d.values
        wm = np.bincount(di, w, nd) / m; wv = np.maximum(np.bincount(di, w * w, nd) / m - wm ** 2, 0)
        rm = np.bincount(di, r, nd) / m; rv = np.maximum(np.bincount(di, r * r, nd) / m - rm ** 2, 0)
        for n in TOPN:
            sel = rank < n; legs = int(sel.sum())
            if legs < 30: continue
            kd = np.minimum(m, n); fpc = np.where(m > 1, (m - kd) / np.maximum(m - 1, 1), 0)
            out = dict(keyd, rank=tag, top=n, legs=legs, days=int(nd), lpd=legs / nd, hit=w[sel].mean(), pred=g.pp.values[sel].mean(), mult=g.dec.values[sel].mean(),
                       line=g.line.values[sel].mean(), half_share=float((g.line.values[sel] % 1 != 0).mean()))
            for name, v, mm, vv in (("hit", w, wm, wv), ("roi", r, rm, rv)):
                mean = (kd * mm).sum() / legs; sd = np.sqrt((kd * vv * fpc).sum()) / legs; obs = v[sel].mean()
                out[f"plc_{name}"] = mean; out[f"plc95_{name}"] = mean + 1.645 * sd
                out[f"p_plc_{name}"] = float(st.norm.sf((obs - mean) / sd)) if sd > 0 else np.nan
            x = r[sel]
            if not np.isnan(x).any():
                xm = x.mean(); s = pd.Series(x - xm).groupby(di[sel]).sum(); ndd = len(s)
                se = np.sqrt((s ** 2).sum() * ndd / max(ndd - 1, 1)) / legs
                out.update(roi=xm, se=se, p_be=float(st.t.sf(xm / se, max(ndd - 1, 1))) if se > 0 else np.nan)
            out["be"] = float(np.mean(1 / g.dec.values[sel]))
            a, b = dv[sel] < np.datetime64("2026-12-01"), dv[sel] >= np.datetime64("2026-12-01")
            if keyd["season"] == "2026-27": out.update(n_octnov=int(a.sum()), hit_octnov=w[sel][a].mean() if a.any() else np.nan, roi_octnov=r[sel][a].mean() if a.any() else np.nan,
                                                       n_dec=int(b.sum()), hit_dec=w[sel][b].mean() if b.any() else np.nan, roi_dec=r[sel][b].mean() if b.any() else np.nan)
            o.append(out)

    o = []
    for kk, g in R.groupby(["cls", "app", "prop", "side", "season"]):
        kd = dict(zip(["cls", "app", "prop", "side", "season"], kk)); app = kk[1]
        cell(g, "pp", "base", o, kd); cell(g, "nv", "l10", o, kd)
        if app in PRICED_APPS or (app == "underdog" and kk[4] == "2026-27"):
            cell(g, "ev", "base_ev", o, kd); cell(g, "pl", "price", o, kd)
        if app == "underdog" and kk[4] == "2026-27": cell(g[(g.mult - 1).abs() < .001], "pp", "base_mult1", o, kd)
        if kk[0] == "thin": cell(g[g.p_mkt.isna()], "pp", "base_nosharp", o, kd)
    M = pd.DataFrame(o); log("matrix cells", len(M)); show("matrix", M, 0)

    o = []
    for kk, g in R[~R["prop"].isin(list(QW))].groupby(["cls", "app", "side", "season"]):
        kd = dict(zip(["cls", "app", "side", "season"], kk)); kd["prop"] = "ALL"
        cell(g, "pp", "base", o, kd); cell(g, "nv", "l10", o, kd)
        if kk[1] in PRICED_APPS or (kk[1] == "underdog" and kk[3] == "2026-27"): cell(g, "ev", "base_ev", o, kd); cell(g, "pl", "price", o, kd)
    MP = pd.DataFrame(o); show("matrix_pooled", MP, 0)
    z = MP[MP.top.isin([1, 3, 5, 10, 20]) & MP["rank"].isin(["base", "base_ev", "price"])]
    show("matrix_pooled_print", z[["cls", "app", "side", "season", "rank", "top", "legs", "hit", "pred", "be", "roi", "plc_hit", "plc95_hit", "plc_roi"]], 400)

    # ---- 3. survivors and multiple testing (baseline rankings only; pooled cells excluded)
    def bh(p, a=.05):
        p = np.asarray(p, float); m = len(p)
        if not m: return 0, 0
        s = np.sort(p); ok = np.nonzero(s <= a * np.arange(1, m + 1) / m)[0]
        return (int(ok.max()) + 1 if len(ok) else 0), int((p <= a / m).sum())
    K = ["cls", "app", "prop", "side", "rank", "top"]
    B_ = M[M["rank"].str.startswith("base") & M.roi.notna()].copy()
    B_["good"] = (B_.roi > 0) & (B_.hit > B_.plc95_hit) & (B_.roi > B_.plc95_roi)
    a = B_[B_.season == "2025-26"]; b = B_[B_.season == "2026-27"]; c24 = B_[B_.season == "2024-25"]
    ab = a.merge(b, on=K, suffixes=("_25", "_26")).merge(c24[K + ["legs", "hit", "roi", "good"]].rename(columns={"legs": "legs_24", "hit": "hit_24", "roi": "roi_24", "good": "good_24"}), on=K, how="left")
    both = ab[ab.good_25 & ab.good_26].copy()
    pm = np.maximum(ab.p_be_25, ab.p_be_26).fillna(1)
    bhn, bonf = bh(pm)
    both["p_max_be"] = np.maximum(both.p_be_25, both.p_be_26)
    summ = [dict(set="two_season(25-26 & 26-27)", cells=len(ab), good25=int(ab.good_25.sum()), good26=int(ab.good_26.sum()), good_both=len(both),
                 expected_both_if_indep=float(ab.good_25.mean() * ab.good_26.mean() * len(ab)), above_be_both=int(((ab.roi_25 > 0) & (ab.roi_26 > 0)).sum()), bh05=bhn, bonf05=bonf)]
    for cl in ("period", "thin"):
        z = b[b.cls == cl]
        x, y = bh(z.p_be.fillna(1)); x2, y2 = bh(z.p_plc_roi.fillna(1))
        summ.append(dict(set=f"2026-27 only, {cl}", cells=len(z), good26=int(z.good.sum()), above_be_both=int((z.roi > 0).sum()), bh05=x, bonf05=y, bh05_vs_placebo=x2, bonf_vs_placebo=y2))
    show("multiple_testing", pd.DataFrame(summ))
    cols = K + ["legs_24", "hit_24", "roi_24", "legs_25", "lpd_25", "hit_25", "be_25", "roi_25", "plc95_hit_25", "p_be_25", "legs_26", "lpd_26", "hit_26", "be_26", "roi_26", "plc95_hit_26", "p_be_26", "half_share_26", "p_max_be"]
    show("survivors_two_season", both.sort_values("p_max_be")[cols], 120)
    per = b[(b.cls == "period") & b.good].copy()
    per["stable"] = (per.roi_octnov > 0) & (per.roi_dec > 0)
    show("period_good_2026_27", per.sort_values("p_be")[["app", "prop", "side", "rank", "top", "legs", "lpd", "hit", "be", "roi", "plc_hit", "plc95_hit", "p_be", "p_plc_roi", "n_octnov", "hit_octnov", "roi_octnov", "n_dec", "hit_dec", "roi_dec", "half_share", "stable"]], 150)
    qw = M[M["prop"].isin(list(QW))]
    show("quarters_with_matrix", qw[qw["rank"].isin(["base", "l10"])][["prop", "rank", "top", "legs", "hit", "pred", "plc_hit", "plc95_hit"]], 40)
    # does the baseline add to the app price (2026-27, descriptive, in-sample fit)
    o = []
    for kk, g in one[(one.season == "2026-27") & one.price.notna()].groupby(["cls", "app"]):
        y = g.y.values.astype(float); X = np.column_stack([np.ones(len(g)), lgt(g.price.values), lgt(g.pov.values)]); bb = np.zeros(3)
        for _ in range(30):
            m_ = 1 / (1 + np.exp(-X @ bb)); H = (X * (m_ * (1 - m_))[:, None]).T @ X + 1e-6 * np.eye(3); s = np.linalg.solve(H, X.T @ (y - m_)); bb += s
            if np.abs(s).max() < 1e-8: break
        se = np.sqrt(np.diag(np.linalg.inv(H)))
        o.append(dict(cls=kk[0], app=kk[1], n=len(g), b_price=bb[1], b_base=bb[2], se_base=se[2], auc_price=auc(g.price.values, y), auc_base=auc(g.pov.values, y), auc_both=auc(X @ bb, y)))
    show("price_plus_base", pd.DataFrame(o))

    if STAGE == "all":
        with c.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_period_eval (section text, row_no int, data jsonb)")
            cur.execute("TRUNCATE nba_research.x2_period_eval")
            with cur.copy("COPY nba_research.x2_period_eval FROM STDIN") as cp:
                for k_, df in EV.items():
                    for i, z in enumerate(json.loads(df.to_json(orient="records", double_precision=5))): cp.write_row((k_, i, json.dumps(z)))
        log("saved", sum(len(v) for v in EV.values()), "rows")
    log("done")


if __name__ == "__main__":
    main()
