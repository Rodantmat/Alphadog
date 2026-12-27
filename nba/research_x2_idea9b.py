#!/usr/bin/env python3
"""X2 IDEA9B: internal consistency of the market (liquid lines price thin ones). READ ONLY, prints results. Paper only, NBA.
Run: nba-research-run.yml script=research_x2_idea9b.py. env GN = shuffle-null repeats."""
import io, os, sys, time, math
import numpy as np, pandas as pd
from scipy.stats import nbinom
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
T0 = time.time()
_td = pd.to_datetime
pd.to_datetime = lambda x, *a, **k: _td(x, *a, **k).astype("datetime64[ns]")
G_NULL = int(os.environ.get("GN", "40"))
def log(*a): print(f"[{time.time()-T0:5.0f}s]", *a, flush=True)
def out(tag, *a): print("#" + tag, *a, flush=True)

PID = dict(pts=0, reb=1, ast=2, fg3m=3, fg3a=4, stl=5, blk=6, tov=7, fga=8, fgm=9, fta=10, ftm=11, fg2a=12, fg2m=13, pf=16,
           oreb=14, dreb=15, pra=18, pr=19, pa=20, ra=21, stocks=22, fantasy=23, dd=24, td=25, pts_q1=28, reb_q1=29, ast_q1=30, pts_h1=120, pra_h1=137)
ALIAS = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl",
         "blocks": "blk", "turnovers": "tov", "two_pointers_attempted": "fg2a", "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m",
         "personal_fouls": "pf", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "fantasy_points": "fantasy", "double_double": "dd",
         "triple_double": "td", "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1", "points_h1": "pts_h1",
         "pra_h1": "pra_h1", "1h_pts_+_rebs_+_asts": "pra_h1", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "oreb": "oreb",
         "dreb": "dreb", "pra": "pra", "stocks": "stocks"}
GRP = {"liquid": ["pts", "reb", "ast"], "threes": ["fg3m"], "stocks": ["stl", "blk", "stocks"], "tov": ["tov"], "fantasy": ["fantasy"],
       "combos": ["pra", "pr", "pa", "ra"], "shoot": ["fg3a", "fga", "fgm", "fta", "ftm", "fg2a", "fg2m"],
       "period": ["pts_q1", "reb_q1", "ast_q1", "pts_h1", "pra_h1"]}
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]
T2 = {"prizepicks": 3.0, "underdog": 3.5, "betr": 3.0, "sleeper": 1.0, "fliff": 1.0}   # sleeper/fliff pay product of leg prices
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}

# ---------------------------------------------------------------- load
def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET max_parallel_workers_per_gather=0"); c.execute("SET default_transaction_read_only=on")
    return c
def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH CSV HEADER") as cp:
        for x in cp: b.write(bytes(x))
    b.seek(0); return pd.read_csv(b, low_memory=False)

def load():
    c = conn()
    months = [r[0] for r in c.execute("SELECT DISTINCT to_char(game_date,'YYYY-MM') FROM nba_research.x2_legs ORDER BY 1").fetchall()]
    ids = list(PID.items())
    L, B = [], []
    for m in months:
        a, z = f"{m}-01", str(pd.Period(m, "M") + 1) + "-01"
        rng = lambda t: f"{t}game_date>='{a}' AND {t}game_date<'{z}'"
        key = ["d", "app", "nk", "prop", "line", "side"]
        FS = q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_win FROM nba_research.x2_final2_v WHERE {rng('')}").drop_duplicates(key)
        SS = q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, status FROM nba_research.x2_settle_legs WHERE {rng('')}").drop_duplicates(key)
        L.append(q(c, f"""SELECT l.game_date d, l.app, l.player_id pid, l.name_key nk, l.prop, l.line, l.side, l.mult, l.won, l.void::int vd, l.p_mkt,
          l.n_books, l.team, l.game_id, l.spread, l.total, l.min5, l.min10
          FROM nba_research.x2_legs l
          WHERE {rng('l.')} AND l.app IN ('prizepicks','underdog','betr','sleeper','fliff') AND l.line>0 AND l.is_alt IS NOT TRUE AND l.playable IS NOT FALSE
            AND l.defect IS NULL AND coalesce(l.special,0) IN (0,5) AND coalesce(l.side_status,1)=1 AND l.prediction_market IS NOT TRUE
            AND (l.line_type='regular' OR (l.app='underdog' AND l.line_type IN ('higher_payout','lower_payout')))"""))
        L[-1] = L[-1].merge(FS, on=key, how="left").merge(SS, on=key, how="left")
        cols = ",".join(f"mean[{i+1}] m_{n}, phi[{i+1}]/1000.0 f_{n}" for n, i in ids)
        B.append(q(c, f"""SELECT DISTINCT ON (game_date,player_id) game_date d, player_id pid, exp_min, p_play, {cols}
          FROM nba_research.x2_baseline_v2_rows WHERE {rng('')} ORDER BY game_date, player_id, (coalesce(status,'')='X'), (layer<>'D')"""))
        log(m, len(L[-1]), len(B[-1]))
    G = q(c, """SELECT player_id pid, game_date d, season, left(matchup,3) team, min, pts, reb, ast, fta, pf, fga, oreb, tov FROM nba_stats.player_game_log
          WHERE game_date>='2024-07-01'""")
    TG = q(c, "SELECT game_date d, season, left(matchup,3) team, pts, reb, ast, fta, ftm, pf, fga, fg3a, oreb, tov, min FROM nba_team.team_game_log WHERE game_date>='2023-07-01'")
    P = q(c, "SELECT app, d, rank rk, nk, prop, line, side, mult, status, team, game game_id, p FROM nba_research.x2_port2_legs WHERE rank<=40")
    F = q(c, "SELECT variant, app, d, rk, name_key nk, prop, line, side, mult, status, game_id FROM nba_research.x2_fs_picks WHERE variant='A_pub' AND rk<=40")
    return pd.concat(L, ignore_index=True), pd.concat(B, ignore_index=True), G, TG, P, F

# ---------------------------------------------------------------- prepare
def season_of(d): return np.where(d < "2025-07-01", "24-25", np.where(d < "2026-07-01", "25-26", "26-27"))
def nb_over(mu, phi, line):
    phi = np.maximum(phi, 1.02); return nbinom.sf(np.floor(line + 1e-9), np.maximum(mu, 1e-3) / (phi - 1), 1 / phi)
def invert(line, po, phi):
    """market mean such that P(X>line)=po (whole lines: push ignored)."""
    lo, hi = np.full(len(line), .01), np.maximum(line * 3 + 8, 12.0)
    for _ in range(28):
        mid = (lo + hi) / 2; up = nb_over(mid, phi, line) < po
        lo = np.where(up, mid, lo); hi = np.where(up, hi, mid)
    return (lo + hi) / 2

def prepare(L, B):
    for c in ("d",): L[c] = L[c].astype(str).str[:10]; B[c] = B[c].astype(str).str[:10]
    L = L.drop_duplicates(["d", "app", "nk", "prop", "line", "side"]).reset_index(drop=True)
    st = L.status.fillna("").astype(str).str.upper().str[:1].replace({"N": "V"})   # N = not listed / no action, as in slate7
    st = np.where(st.isin(["W", "H"]), "W", np.where(st == "L", "L", np.where(st == "V", "V", np.where(st.isin(["T", "P"]), "T", ""))))
    fb = np.where(L.vd == 1, "V", np.where(L.won == 1, "W", np.where(L.won == 0, "L", "")))
    L["st"] = np.where(st != "", st, fb); L = L[L.st != ""].copy()
    L["pr"] = L.prop.map(ALIAS); L = L[L.pr.notna() & L.pid.notna()].copy(); L["pid"] = L.pid.astype(int)
    L["sg"] = np.where(L.side == "O", 1.0, -1.0); L["season"] = season_of(L.d.values)
    L["m"] = L.mult.where(L.app.isin(["underdog", "sleeper", "fliff"]), 1.0).fillna(1.0)
    L = L[~((L.app.isin(["sleeper", "fliff"])) & (L.mult.isna() | (L.mult <= 1)))].copy()
    # discounted PrizePicks lines stored as regular (X2_DEFECT7 rules, as in slate7)
    cons = L[~L.app.isin(["prizepicks"])].groupby(["d", "nk", "prop"]).line.median().rename("cons")
    pp = L[L.app == "prizepicks"].assign(po=lambda x: np.where(x.side == "O", x.p_mkt, 1 - x.p_mkt)).groupby(["d", "nk", "prop", "line"]).po.max().reset_index().join(cons, on=["d", "nk", "prop"])
    g = pp.groupby(["d", "nk", "prop"]); spread = g.line.transform("max") - g.line.transform("min"); dist = (pp.line - pp.cons).abs()
    best = dist.groupby([pp.d, pp.nk, pp["prop"]]).transform("min")
    bad = pp[(pp.po >= .62) | (pp.line - pp.cons <= -3) | ((spread >= 1.5) & (dist > best + 1e-9) & (dist > 1.0))][["d", "nk", "prop", "line"]].assign(bad=1)
    L = L.merge(bad.assign(app="prizepicks"), on=["app", "d", "nk", "prop", "line"], how="left"); n0 = len(L); L = L[L.bad != 1].drop(columns="bad")
    out("DISC", "prizepicks discounted legs removed", n0 - len(L))
    B = B.drop_duplicates(["d", "pid"]).set_index(["d", "pid"])
    idx = pd.MultiIndex.from_arrays([L.d, L.pid]); j = B.reindex(idx)
    pi = L.pr.values
    bm = np.full(len(L), np.nan); bf = np.full(len(L), np.nan)
    for n in PID:
        k = pi == n
        if k.any(): bm[k] = j["m_" + n].values[k]; bf[k] = j["f_" + n].values[k]
    L["bm"] = bm; L["bsd"] = np.sqrt(np.maximum(bm, .05) * np.nan_to_num(np.maximum(bf, 1.02), nan=1.5)); L["exp_min"] = j.exp_min.values; L["phi"] = bf
    # market mean of the liquid and combo props, consensus over apps
    k = L.p_mkt.notna() & L.pr.isin(GRP["liquid"] + GRP["combos"]) & (L.n_books.fillna(0) >= 2)
    x = L.loc[k, ["d", "pid", "pr", "line", "side", "p_mkt", "phi"]].drop_duplicates(["d", "pid", "pr", "line", "side"])
    po = np.where(x.side == "O", x.p_mkt, 1 - x.p_mkt).clip(.02, .98)
    x["mu"] = invert(x.line.values.astype(float), po, np.nan_to_num(x.phi.values, nan=1.6))
    mu = x.groupby(["d", "pid", "pr"]).mu.median().unstack()
    for s in GRP["liquid"] + GRP["combos"]:
        if s not in mu: mu[s] = np.nan
    return L.reset_index(drop=True), B, mu

# ---------------------------------------------------------------- signals
def rolling_logs(G):
    G = G.copy(); G["d"] = G.d.astype(str).str[:10]; G = G.sort_values(["pid", "d"])
    g = G[G["min"] > 0].copy()
    for s in ("min", "pts", "reb", "ast"):
        g["r_" + s] = g.groupby("pid")[s].transform(lambda v: v.rolling(10, min_periods=3).sum())
    return G, g[["pid", "d", "r_min", "r_pts", "r_reb", "r_ast"]]

def signals(L, B, mu, G, TG):
    G, g = rolling_logs(G)
    keys = L[["d", "pid"]].drop_duplicates().reset_index(drop=True)
    a = keys.sort_values("d").assign(t=lambda x: pd.to_datetime(x.d))
    gg = g.sort_values("d").assign(t=lambda x: pd.to_datetime(x.d)).drop(columns="d"); gg["pid"] = gg.pid.astype(int)
    K = pd.merge_asof(a, gg, on="t", by="pid", allow_exact_matches=False, direction="backward").drop(columns="t")
    bj = B.reindex(pd.MultiIndex.from_arrays([K.d, K.pid])); mj = mu.reindex(pd.MultiIndex.from_arrays([K.d, K.pid]))
    mn = L.groupby(["d", "pid"])[["min5", "min10"]].median().reindex(pd.MultiIndex.from_arrays([K.d, K.pid]))
    em = bj.exp_min.values.astype(float); m10 = mn.min10.values.astype(float); m5 = mn.min5.values.astype(float)
    def im(rate, stats):
        num = np.zeros(len(K)); den = np.zeros(len(K))
        for s in stats:
            r = rate[s]; v = mj[s].values / np.where(r > 1e-3, r, np.nan); w = np.sqrt(np.maximum(bj["m_" + s].values, .1)); ok = np.isfinite(v)
            num += np.where(ok, v * w, 0); den += np.where(ok, w, 0)
        return np.where(den > 0, num / np.where(den > 0, den, 1), np.nan).clip(0, 48)
    rb = {s: bj["m_" + s].values / np.where(em > 3, em, np.nan) for s in ("pts", "reb", "ast", "pra")}
    rl = {s: K["r_" + s].values / np.where(K.r_min.values > 0, K.r_min.values, np.nan) for s in ("pts", "reb", "ast")}
    rl["pra"] = rl["pts"] + rl["reb"] + rl["ast"]
    A = im(rb, GRP["liquid"]); Cc = im(rl, GRP["liquid"])
    K["IM_base_m10"] = A - m10; K["IM_base_exp"] = A - em; K["IM_l10_m10"] = Cc - m10; K["IM_ptsl10_m10"] = im(rl, ["pts"]) - m10
    K["IM_base_m5"] = A - m5; K["IM_pral10_m10"] = im(rl, ["pra"]) - m10
    for s in ("pts", "reb", "ast", "pra"):
        sd = np.sqrt(np.maximum(bj["m_" + s].values, .1) * np.maximum(np.nan_to_num(bj["f_" + s].values, nan=1.5), 1.02))
        K["z_" + s] = (mj[s].values - bj["m_" + s].values) / sd
    L = L.merge(K.drop(columns=["r_min", "r_pts", "r_reb", "r_ast"]), on=["d", "pid"], how="left")
    ims = ["IM_base_m10", "IM_base_exp", "IM_l10_m10", "IM_ptsl10_m10", "IM_base_m5", "IM_pral10_m10"]
    for c in ims: L[c] = L[c] * L.sg
    # cross-stat tilt
    for s in ("pts", "reb", "ast", "pra"): L["T_" + s] = L["z_" + s] * L.sg
    mp = {}
    for p in ["fg3m", "fg3a", "fga", "fgm", "fta", "ftm", "fg2a", "fg2m", "pts_q1", "pts_h1", "pts"]: mp[p] = ["pts"]
    for p in ["tov", "pa"]: mp[p] = ["pts", "ast"]
    for p in ["oreb", "dreb", "reb", "reb_q1"]: mp[p] = ["reb"]
    for p in ["ast", "ast_q1"]: mp[p] = ["ast"]
    mp["pr"] = ["pts", "reb"]; mp["ra"] = ["reb", "ast"]
    tm = L["z_pra"].values.copy()
    for p, ss in mp.items():
        k = (L.pr == p).values
        if k.any(): tm[k] = L.loc[k, ["z_" + s for s in ss]].mean(axis=1).values
    L["T_map"] = tm * L.sg
    # team totals vs sum of player lines
    pl = L[["d", "pid", "team", "spread", "total"]].dropna(subset=["team"]).drop_duplicates(["d", "pid"])
    bb = B.reset_index()[["d", "pid", "p_play", "m_pts", "m_reb", "m_ast"]]
    last = G[["pid", "d", "team"]].dropna().assign(t=lambda x: pd.to_datetime(x.d)).sort_values("t"); last["pid"] = last.pid.astype(int)
    bb = bb.assign(t=pd.to_datetime(bb.d)).sort_values("t")
    bb = pd.merge_asof(bb, last[["pid", "t", "team"]], on="t", by="pid", allow_exact_matches=False)
    tot = bb.assign(**{s: bb["m_" + s] * bb.p_play.fillna(1) for s in ("pts", "reb", "ast")}).groupby(["d", "team"])[["pts", "reb", "ast"]].sum()
    pl = pl.join(mu[["pts", "reb", "ast"]], on=["d", "pid"]).merge(B[["m_pts", "m_reb", "m_ast"]].reset_index(), on=["d", "pid"], how="left")
    TG = TG.copy(); TG["d"] = TG.d.astype(str).str[:10]; TG = TG.sort_values(["team", "d"])
    for s in ("pts", "reb", "ast"): TG["a_" + s] = TG.groupby("team")[s].transform(lambda v: v.shift().rolling(10, min_periods=3).mean())
    tav = TG.drop_duplicates(["d", "team"]).set_index(["d", "team"])
    TR = {}
    for s in ("pts", "reb", "ast"):
        x = pl[pl[s].notna()]
        t = x.groupby(["d", "team"]).agg(book=(s, "sum"), base=("m_" + s, "sum"), n=(s, "size"), sp=("spread", "median"), tl=("total", "median"))
        t = t[t.n >= 4].join(tot[s].rename("all")).join(tav["a_" + s])
        ref = (t.tl - t.sp) / 2 if s == "pts" else t["a_" + s]
        share = (t.base / t["all"]).clip(.3, 1.0)
        t[f"r{s}_cov"] = t.book / (ref * share); t[f"r{s}_raw"] = t.book / ref; t[f"r{s}_book"] = t.book / t.base
        TR[s] = t[[f"r{s}_cov", f"r{s}_raw", f"r{s}_book"]]
    T = pd.concat(TR.values(), axis=1)
    L = L.join(T, on=["d", "team"])
    mainstat = np.where(L.pr.isin(["pts", "pts_q1", "pts_h1", "fg3m", "fga", "fgm", "fta", "ftm", "pr", "pa", "pra", "pra_h1", "fantasy"]), "pts",
                        np.where(L.pr.isin(["reb", "oreb", "dreb", "reb_q1", "ra"]), "reb", np.where(L.pr.isin(["ast", "ast_q1"]), "ast", "")))
    dv = L.d < "2026-02-01"
    for kind in ("cov", "raw", "book"):
        v = np.full(len(L), np.nan)
        for s in ("pts", "reb", "ast"):
            k = mainstat == s; col = L[f"r{s}_{kind}"]
            ref = col[k & dv.values] if (k & dv.values).sum() > 50 else col[k]
            v[k] = (col.values[k] - ref.median()) / (ref.std() or 1)
        L["TR_" + kind] = -L.sg * v      # high ratio favours Under
    L["mainstat"] = mainstat
    # combo vs parts, same app and across apps
    lm = L.groupby(["app", "d", "pid", "pr"]).line.median()
    allm = L.groupby(["d", "pid", "pr"]).line.median()
    parts = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
             "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5}}
    W = lm.unstack(); Wa = allm.unstack()
    fb = B.reindex(pd.MultiIndex.from_arrays([W.index.get_level_values(1), W.index.get_level_values(2)]))
    same = {}; cross = {}
    for c, pp in parts.items():
        if c not in W: continue
        extra = (3 * fb.m_stl + 3 * fb.m_blk - fb.m_tov).values if c == "fantasy" else 0
        s = W[c] - sum(W.get(p, np.nan) * w for p, w in pp.items()) - extra
        same[c] = s.dropna()
        wa = Wa.reindex(pd.MultiIndex.from_arrays([W.index.get_level_values(1), W.index.get_level_values(2)]))
        cr = W[c].values - sum((np.asarray(wa[p].values) if p in wa else np.nan) * w for p, w in pp.items()) - extra
        cross[c] = pd.Series(cr, index=W.index).dropna()
    for nm, dic in (("G_same", same), ("G_cross", cross)):
        cz = np.full(len(L), np.nan); pz = np.zeros(len(L)); pn = np.zeros(len(L))
        for c, s in dic.items():
            df = s.rename("gap").reset_index()
            if not len(df): continue
            ref = df[df.d < "2026-02-01"]; med = ref.groupby("app").gap.median(); med2 = df.groupby("app").gap.median(); sdv = df.groupby("app").gap.std()
            df["g"] = (df.gap - df.app.map(med).fillna(df.app.map(med2))) / df.app.map(sdv).replace(0, 1)
            j = L[["app", "d", "pid"]].merge(df[["app", "d", "pid", "g"]], on=["app", "d", "pid"], how="left").g.values
            k = (L.pr == c).values; cz[k] = -L.sg.values[k] * j[k]                      # combo line high -> Under the combo
            if c != "fantasy":
                k = L.pr.isin(list(parts[c])).values & np.isfinite(j); pz[k] += L.sg.values[k] * j[k]; pn[k] += 1   # ... and Over the parts
        L[nm] = cz; L[nm + "_parts"] = np.where(pn > 0, pz / np.maximum(pn, 1), np.nan)
    return L

SIGS = ["IM_base_m10", "IM_base_exp", "IM_l10_m10", "IM_ptsl10_m10", "IM_base_m5", "IM_pral10_m10", "T_pts", "T_reb", "T_ast", "T_pra", "T_map",
        "TR_cov", "TR_raw", "TR_book", "G_same", "G_cross", "G_same_parts", "G_cross_parts"]

# ---------------------------------------------------------------- fast 2-pick search
def periods(app):
    if app in ("sleeper", "fliff"): return [("H1", "2026-07-01", "2026-11-20"), ("H2", "2026-11-21", "2027-06-30")]
    return [("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30")]

class Book:
    def __init__(s, A, app):
        s.app = app; s.A = A.reset_index(drop=True)
        d = s.A
        s.day = pd.factorize(d.d, sort=True)[0]; s.days = np.array(sorted(d.d.unique()))
        s.key = pd.factorize(s.day.astype(np.int64) * 100000 + pd.factorize(d.nk)[0])[0]; s.first = np.zeros(len(d), np.int64)
        s.win = (d.st == "W").values; s.ref = d.st.isin(["V", "T"]).values; s.m = d.m.values.astype(float)
        s.orders = {}
        for nm, v in (("pwin", d.p_win), ("value", d.p_win * d.m), ("pmkt", d.p_mkt)):
            vv = v.values.astype(float); o = np.lexsort((np.arange(len(d)), -np.nan_to_num(vv, nan=-9), s.day))
            s.orders[nm] = o[np.isfinite(vv[o])]
    def pick(s, order, mask, N):
        idx = order[mask[order]]
        if len(idx) == 0: return idx
        k = s.key[idx]; pos = np.arange(len(idx)); s.first[k[::-1]] = pos[::-1]; idx = idx[s.first[k] == pos]
        dd = s.day[idx]; start = np.searchsorted(dd, dd, side="left")
        return idx[np.arange(len(idx)) - start < N]
    def pairs(s, idx):
        """consecutive ranks of the same day -> (day, return multiple)."""
        dd = s.day[idx]; pos = np.arange(len(idx)) - np.searchsorted(dd, dd, side="left")
        a = np.flatnonzero((pos[:-1] % 2 == 0) & (dd[:-1] == dd[1:])) if len(idx) > 1 else np.array([], int)
        i, j = idx[a], idx[a + 1]
        ret = np.where(s.win[i] & s.win[j], T2[s.app] * s.m[i] * s.m[j], 0.0)
        ret = np.where(s.ref[i] | s.ref[j], 1.0, ret)
        return s.day[i], ret

def roi_by(bk, day, ret):
    r = {}
    dn = bk.days[day] if len(day) else np.array([], str)
    for nm, a, b in periods(bk.app):
        k = (dn >= a) & (dn <= b) if len(day) else np.zeros(0, bool)
        r[nm] = (float(ret[k].mean() - 1) if k.any() else float("nan"), int(k.sum()))
    return r

def boot(day, ret, B=2000, seed=5):
    if len(ret) == 0: return (np.nan, np.nan)
    u, inv = np.unique(day, return_inverse=True); s = np.bincount(inv, ret - 1); n = np.bincount(inv)
    rng = np.random.default_rng(seed); ii = rng.integers(0, len(u), (B, len(u)))
    v = s[ii].sum(1) / n[ii].sum(1); return tuple(np.quantile(v, [.025, .975]))

def fmt(bk, day, ret):
    dn = bk.days[day]; o = []
    for nm, a, b in periods(bk.app):
        k = (dn >= a) & (dn <= b)
        if not k.any(): continue
        lo, hi = boot(day[k], ret[k]); o.append(f"{nm} n={k.sum()} roi={100*(ret[k].mean()-1):.1f}[{100*lo:.0f},{100*hi:.0f}]")
    return " | ".join(o)

def grid(bk, z, groups, sides):
    """all variants of one signal in one app. z is standardised."""
    res = []; dev = periods(bk.app)[0]
    devd = (bk.days >= dev[1]) & (bk.days <= dev[2])
    zf = np.nan_to_num(z, nan=0.0); has = np.isfinite(z)
    rules = [("gt0", has & (zf > 0)), ("gt.5", has & (zf > .5)), ("gt1", has & (zf > 1)), ("gt1.5", has & (zf > 1.5)), ("veto.5", ~(zf < -.5)), ("veto1", ~(zf < -1))]
    so = np.lexsort((-zf, bk.day)); so = so[has[so] & (zf[so] > 0)]
    for base in ("pwin", "value", "pmkt", "sig"):
        order = so if base == "sig" else bk.orders[base]
        for gn, gm in groups.items():
            gm2 = gm & has if not gn.startswith("all") else gm
            if (gm & has).sum() < 200: continue
            for sn, sm in sides.items():
                for rn, rm in (rules if base != "sig" else rules[:4]):
                    mask = gm2 & sm & rm
                    for N in (5, 10, 20):
                        day, ret = bk.pairs(bk.pick(order, mask, N))
                        k = devd[day] if len(day) else np.zeros(0, bool)
                        n = int(k.sum())
                        res.append(((base, gn, sn, rn, N), float(ret[k].mean() - 1) if n else -9.0, n))
    return res, {r[0]: r[1] for r in rules}, so

def run_search(L):
    total = 0
    for app in APPS:
        A = L[L.app == app]
        if app == "prizepicks": A = A[(A.line % 1 != 0)]
        if len(A) < 500: continue
        bk = Book(A, app); d = bk.A; best_all = []
        groups = {g: d.pr.isin(v).values for g, v in GRP.items()}
        groups["allthin"] = ~d.pr.isin(GRP["liquid"]).values; groups["nobook"] = d.p_mkt.isna().values; groups["all"] = np.ones(len(d), bool)
        sides = {"O": (d.side == "O").values, "U": (d.side == "U").values, "B": np.ones(len(d), bool)}
        minn = 40 if app in ("sleeper", "fliff") else 150
        P = periods(app)
        ctl = []   # no-signal control grid
        for base in ("pwin", "value", "pmkt"):
            for gn, gm in groups.items():
                for sn, sm in sides.items():
                    for N in (5, 10, 20):
                        day, ret = bk.pairs(bk.pick(bk.orders[base], gm & sm, N)); total += 1
                        r = roi_by(bk, day, ret)
                        if r[P[0][0]][1] >= minn: ctl.append((r[P[0][0]][0], base, gn, sn, N, day, ret))
        ctl.sort(key=lambda x: -x[0])
        if ctl:
            c = ctl[0]; out("CTLBEST", app, f"no-signal grid {len(ctl)} best", c[1:5], fmt(bk, c[5], c[6]))
        for sg in SIGS:
            v = d[sg].values.astype(float)
            ref = v[np.isfinite(v) & (d.d.values <= P[0][2])]
            if len(ref) < 200: ref = v[np.isfinite(v)]
            if len(ref) < 200: continue
            z = v / (np.std(ref) or 1)
            res, rules, so = grid(bk, z, groups, sides); total += len(res)
            res = [r for r in res if r[2] >= minn]
            if not res: continue
            res.sort(key=lambda r: -r[1])
            def evalv(key):
                base, gn, sn, rn, N = key
                order = so if base == "sig" else bk.orders[base]
                gm = groups[gn] & (np.isfinite(z) if not gn.startswith("all") else True)
                day, ret = bk.pairs(bk.pick(order, gm & sides[sn] & rules[rn], N))
                c0 = None
                if base != "sig": c0 = bk.pairs(bk.pick(bk.orders[base], gm & sides[sn], N))
                return day, ret, c0
            key = res[0][0]; day, ret, c0 = evalv(key)
            out("BEST", app, sg, key, "nvar", len(res), "||", fmt(bk, day, ret), "|| same rule without signal:", fmt(bk, *c0) if c0 else "-")
            npos = 0; keep = []   # variants positive in every period
            for k_, dv_, n_ in res[:60]:
                day, ret, c0 = evalv(k_); r = roi_by(bk, day, ret)
                if all(r[p[0]][0] > 0 for p in P): npos += 1; keep.append((min(r[p[0]][0] for p in P), k_, day, ret, c0))
            keep.sort(key=lambda x: -x[0])
            out("POS", app, sg, f"{npos} of top60 dev variants positive in all periods")
            if keep:
                _, k_, day, ret, c0 = keep[0]
                out("POSBEST", app, sg, k_, fmt(bk, day, ret), "|| without:", fmt(bk, *c0) if c0 else "-")
            best_all.append((res[0][1], sg, z))
        log("search", app, "done; variants so far", total)
        if not best_all: continue
        # shuffle null for the best cell of this app (signal shuffled within day x prop x side)
        top = max(best_all, key=lambda x: x[0]); z = top[2]
        gid = d.groupby(["d", "pr", "side"]).ngroup().values; o1 = np.argsort(gid, kind="stable")
        rng = np.random.default_rng(9); nul = []; tn = time.time()
        for it in range(G_NULL):
            o2 = np.lexsort((rng.random(len(d)), gid)); zz = z.copy(); zz[o1] = z[o2]
            res, _, _ = grid(bk, zz, groups, sides)
            nul.append(max((r[1] for r in res if r[2] >= minn), default=-1))
            if time.time() - tn > 1500 or time.time() - T0 > 16000: break
        out("NULL", app, "best signal", top[1], f"dev roi={100*top[0]:.1f} shuffled max: mean={100*np.mean(nul):.1f} p95={100*np.quantile(nul,.95):.1f} p={np.mean(np.array(nul)>=top[0]):.2f} G={len(nul)}")
        log("null", app, "done")
    out("COUNT", "slip variants", total)

# ---------------------------------------------------------------- leg-level increment over p_win
def logit(p): p = np.clip(p, .03, .97); return np.log(p / (1 - p))
def fitlr(X, y):
    b = np.zeros(X.shape[1])
    for _ in range(30):
        p = 1 / (1 + np.exp(-X @ b)); W = p * (1 - p)
        H = (X * W[:, None]).T @ X + 1e-6 * np.eye(X.shape[1]); step = np.linalg.solve(H, X.T @ (y - p)); b += step
        if np.abs(step).max() < 1e-8: break
    return b, H
def increment(L):
    U = L[L.st.isin(["W", "L"]) & L.p_win.notna()].drop_duplicates(["d", "pid", "pr", "line", "side"])
    y = (U.st == "W").values.astype(float); lp = logit(U.p_win.values.astype(float)); day = pd.factorize(U.d)[0]
    per = [("dev", U.d.values <= "2026-01-31"), ("val", (U.d.values > "2026-01-31") & (U.d.values < "2026-07-01")), ("26-27", U.d.values >= "2026-07-01")]
    groups = {g: U.pr.isin(v).values for g, v in GRP.items()}
    groups["allthin"] = ~U.pr.isin(GRP["liquid"]).values; groups["nobook"] = U.p_mkt.isna().values; groups["all"] = np.ones(len(U), bool)
    n = 0
    for sg in SIGS:
        v = U[sg].values.astype(float)
        for gn, gm in groups.items():
            k0 = gm & np.isfinite(v); kd = k0 & per[0][1]
            if kd.sum() < 1500: continue
            sd = v[kd].std() or 1; zz = np.nan_to_num(v / sd).clip(-5, 5)
            X = np.column_stack([np.ones(len(U)), lp, zz]); X0 = X[:, :2]
            b, H = fitlr(X[kd], y[kd]); b0, _ = fitlr(X0[kd], y[kd])
            p = 1 / (1 + np.exp(-X[kd] @ b)); sc = X[kd] * (y[kd] - p)[:, None]
            S = np.zeros((day.max() + 1, 3)); np.add.at(S, day[kd], sc); Hi = np.linalg.inv(H); V = Hi @ (S.T @ S) @ Hi
            n += 1; msg = f"{sg} {gn} c={b[2]:+.4f} se={math.sqrt(V[2,2]):.4f} t={b[2]/math.sqrt(V[2,2]):+.1f}"
            for nm, pm in per:
                k = k0 & pm
                if k.sum() < 300: continue
                ll = lambda Xm, bb: -(y[k] * np.log(1 / (1 + np.exp(-Xm[k] @ bb))) + (1 - y[k]) * np.log(1 - 1 / (1 + np.exp(-Xm[k] @ bb))))
                gain = ll(X0, b0) - ll(X, b)
                hz = y[k & (zz > 1)].mean() - U.p_win.values[k & (zz > 1)].mean() if (k & (zz > 1)).sum() > 50 else np.nan
                bt, _ = fitlr(X[k], y[k])
                msg += f" | {nm} n={k.sum()} dLL={gain.mean()*1e4:+.2f}e-4 own_c={bt[2]:+.3f} z>1:hit-p={100*hz:+.1f}(n={(k&(zz>1)).sum()})"
            out("INC", msg)
    out("COUNT", "increment tests", n)

# ---------------------------------------------------------------- team quintiles, contradictions, 65 games, regime
def ciday(A):
    A = A[A.st.isin(["W", "L"])]
    if len(A) < 30: return "n<30"
    day = pd.factorize(A.d)[0]; ret = (A.st == "W").values.astype(float) + 1
    lo, hi = boot(day, ret); return f"n={len(A)} hit={100*(A.st=='W').mean():.1f}[{100*lo:.1f},{100*hi:.1f}]"

def quintiles(L):
    out("Q", "team-total ratio quintiles (cuts from 24-25..Jan 26): Under hit by app, stat")
    n = 0
    for kind in ("cov", "raw", "book"):
        for s in ("pts", "reb", "ast"):
            col = f"r{s}_{kind}"
            A = L[(L.pr == s) & (L.side == "U") & L[col].notna()]
            if len(A) < 500: continue
            ref = A[A.d <= "2026-01-31"].drop_duplicates(["d", "team"])[col]
            cuts = np.quantile(ref, [.2, .4, .6, .8]); qn = np.searchsorted(cuts, A[col].values)
            for app, g in A.assign(q=qn).groupby("app"):
                for nm, a, b in periods(app):
                    x = g[(g.d >= a) & (g.d <= b)]
                    if len(x) < 300: continue
                    n += 5
                    out("Q", kind, s, app, nm, "cuts", np.round(cuts, 3).tolist(), "U-hit q1..q5:", " ".join(f"{100*(y.st=='W')[y.st!='V'].mean():.1f}({len(y)})" for _, y in x.groupby("q")), "| q5", ciday(x[x.q == 4]), "| q1", ciday(x[x.q == 0]))
    out("COUNT", "quintile cells", n)

def coherence(L):
    """same app, same player: lines/multipliers that disagree with each other."""
    A = L.copy()
    mu_line = A.merge(L.attrs["mu"].stack().rename("mu").rename_axis(["d", "pid", "pr"]).reset_index(), on=["d", "pid", "pr"], how="left").mu.values
    A["t"] = (mu_line - A.line) / A.bsd                      # >0: the app line is low against the market (Over side)
    mm = A.groupby(["app", "d", "pid", "pr", "line", "side"]).m.first().unstack("side")
    if "O" in mm and "U" in mm:
        pm = ((1 / mm.O) / (1 / mm.O + 1 / mm.U) - .5).rename("pm").reset_index()
        A = A.merge(pm, on=["app", "d", "pid", "pr", "line"], how="left")
    else: A["pm"] = np.nan
    n = 0
    for src in ("t", "pm"):
        W = A.groupby(["app", "d", "pid", "pr"])[src].median().unstack("pr")
        for x, c in [("pts", "pra"), ("pts", "pr"), ("pts", "pa"), ("reb", "pra"), ("ast", "pra"), ("reb", "pr"), ("ast", "pa"), ("reb", "ra"), ("ast", "ra")]:
            if x not in W or c not in W: continue
            for th in ((0.05, .15, .3, .5) if src == "t" else (0.005, .02, .04)):
                for dr in (1, -1):
                    f = W[(W[x] * dr > th) & (W[c] * dr < -th)].reset_index()[["app", "d", "pid"]]
                    if len(f) < 100: continue
                    j = A.merge(f, on=["app", "d", "pid"])
                    for leg, pr, side in (("single", x, "O" if dr > 0 else "U"), ("combo", c, "U" if dr > 0 else "O")):
                        s = j[(j.pr == pr) & (j.side == side)]
                        for app, g in s.groupby("app"):
                            P = periods(app); vals = []
                            for nm, a, b in P:
                                y = g[(g.d >= a) & (g.d <= b) & g.st.isin(["W", "L"])]
                                if len(y) < 100: vals = []; break
                                ev = ((y.st == "W") * np.sqrt(T2[app]) * y.m).mean() - 1
                                vals.append((nm, len(y), (y.st == "W").mean(), ev, y.p_win.mean()))
                            if not vals: continue
                            n += 1
                            if all(v[3] > -.01 for v in vals):
                                out("K", app, src, x, c, th, dr, leg, " | ".join(f"{a} n={b_} hit={100*h:.1f} p_win={100*p:.1f} legEV={100*e:+.1f}" for a, b_, h, e, p in vals), "|| all:", ciday(g))
    out("COUNT", "coherence cells with >=100 legs per period", n, "(K lines = leg EV above -1% in every period)")

def award65(L, G, TG):
    G = G.copy(); G["d"] = G.d.astype(str).str[:10]; TG = TG.copy(); TG["d"] = TG.d.astype(str).str[:10]
    G = G.sort_values(["pid", "d"]); TG = TG.sort_values(["team", "d"])
    TG["tg"] = TG.groupby(["season", "team"]).cumcount()
    G["q"] = ((G["min"] >= 20)).astype(int)
    g = G.groupby(["season", "pid"])
    G["cum_q"] = g.q.cumsum(); G["cum_n"] = g.cumcount() + 1; G["cum_min"] = g["min"].cumsum(); G["cum_pts"] = g.pts.cumsum()
    S = G[["season", "pid", "d", "cum_q", "cum_n", "cum_min", "cum_pts", "team"]].assign(t=lambda x: pd.to_datetime(x.d)).sort_values("t")
    U = L[["d", "pid"]].drop_duplicates(); U["season_full"] = np.where(U.d < "2025-07-01", "2024-25", np.where(U.d < "2026-07-01", "2025-26", "2026-27"))
    smap = {s: ("2024-25" if "2024" in str(s)[:4] else "2025-26" if "2025" in str(s)[:4] else "2026-27") for s in S.season.unique()}
    S["season_full"] = S.season.map(smap); S["pid"] = S.pid.astype(int)
    U = pd.merge_asof(U.assign(t=pd.to_datetime(U.d)).sort_values("t"), S.drop(columns=["d", "season"]), on="t", by=["pid", "season_full"], allow_exact_matches=False)
    tgd = TG.drop_duplicates(["season", "team", "d"]); tgd = tgd.assign(season_full=tgd.season.map(smap), t=pd.to_datetime(tgd.d)).sort_values("t")[["season_full", "team", "t", "tg"]]
    U = pd.merge_asof(U.dropna(subset=["team"]), tgd.dropna(), on="t", by=["team", "season_full"], allow_exact_matches=False)
    U["rem"] = 82 - (U.tg + 1); U["need"] = 65 - U.cum_q
    star = (U.cum_min / U.cum_n >= 30) & (U.cum_pts / U.cum_n >= 18)
    slack = U.rem - U.need
    U["g65"] = np.where(~star, "nonstar", np.where(U.need <= 0, "met", np.where(slack < 0, "impossible", np.where(slack <= 3, "tight", np.where(slack <= 8, "near", "safe")))))
    late = U.d.str[5:7].isin(["02", "03", "04"])
    played = G.drop_duplicates(["pid", "d"]).set_index(["pid", "d"])["min"]
    U["min_act"] = played.reindex(pd.MultiIndex.from_arrays([U.pid, U.d])).values
    mn = L.groupby(["d", "pid"]).min10.median(); U["min10"] = mn.reindex(pd.MultiIndex.from_arrays([U.d, U.pid])).values
    for sf, x in U[late].groupby("season_full"):
        for k, y in x.groupby("g65"):
            out("E65", sf, k, f"player-dates={len(y)} players={y.pid.nunique()} played={100*y.min_act.gt(0).mean():.1f}% min-min10={(y.min_act-y.min10).mean():+.2f}")
    J = L.merge(U[["d", "pid", "g65"]], on=["d", "pid"]); J = J[J.d.str[5:7].isin(["02", "03", "04"])]
    n = 0
    for (app, k, side), y in J[J.g65.isin(["tight", "near", "met", "safe"])].groupby(["app", "g65", "side"]):
        for sf, z_ in y.groupby("season"):
            if len(z_) < 150: continue
            n += 1; dnp = (z_.st == "V").mean()
            out("E65L", app, k, side, sf, ciday(z_), f"void%={100*dnp:.1f} p_win={100*z_.p_win.mean():.1f}")
    out("COUNT", "65-game cells", n)

def regime(L, TG):
    TG = TG.copy(); TG["d"] = TG.d.astype(str).str[:10]
    TG["poss"] = TG.fga - TG.oreb + TG.tov + .44 * TG.fta
    TG["y"] = np.where(TG.d < "2024-07-01", "23-24", season_of(TG.d.values))
    md = TG.d.str[5:]
    TG["win"] = np.where((md >= "11-01") & (md <= "11-30"), "Nov", np.where((md >= "12-01") & (md <= "12-25"), "Dec1-25", ""))
    for (y, w), x in TG[TG.win != ""].groupby(["y", "win"]):
        out("REG", y, w, f"team-games={len(x)} pts={x.pts.mean():.1f} fta={x.fta.mean():.1f} pf={x.pf.mean():.1f} poss={x.poss.mean():.1f} fg3a={x.fg3a.mean():.1f} reb={x.reb.mean():.1f} ast={x.ast.mean():.1f} tov={x.tov.mean():.1f}")
    A = L[(L.side == "O") & L.st.isin(["W", "L"])].drop_duplicates(["d", "pid", "pr", "line", "app"])
    md = A.d.str[5:]; A = A.assign(win=np.where((md >= "11-01") & (md <= "11-30"), "Nov", np.where((md >= "12-01") & (md <= "12-25"), "Dec1-25", "")))
    A = A[A.win != ""]
    for (app, pr, y), x in A[A.pr.isin(["pts", "reb", "ast", "fg3m", "pra", "fta", "ftm", "pf", "tov", "fantasy"])].groupby(["app", "pr", "season"]):
        a, b = x[x.win == "Nov"], x[x.win == "Dec1-25"]
        if len(a) < 100 or len(b) < 100: continue
        la = (a.line / a.bm).mean(); lb = (b.line / b.bm).mean()
        out("REGL", app, pr, y, f"Nov Over {ciday(a)} line/base={la:.3f} | Dec Over {ciday(b)} line/base={lb:.3f}")

# ---------------------------------------------------------------- slips with official rules, all structures, risk
def settle_slips(app, structure, legs, d):
    import research_x2_settle as SE
    tm, gm = {}, {}
    sl = [dict(status=l[0], team=tm.setdefault(l[1], "t%d" % len(tm)), game_id=gm.setdefault(l[2], "g%d" % len(gm)),
               mult=l[3], side="more" if l[4] == "O" else "less", player=i, line_type="standard") for i, l in enumerate(legs)]
    return float(SE.settle_slip(app, structure, sl, mode="conservative"))
STRUCT = {"prizepicks": [("power", range(2, 7)), ("flex", range(3, 7))], "underdog": [("standard", range(2, 7)), ("flex", range(3, 7))],
          "betr": [("perfect", range(2, 7)), ("flex", range(2, 7))], "sleeper": [("max", range(2, 7)), ("flex", range(3, 7))],
          "fliff": [("max", range(2, 7)), ("flex", range(3, 7))]}
def build(rows_by_day, k):
    """rows: list of tuples (st, team, game, mult, side, player) best first -> slips of k with >=2 teams, each leg once."""
    for d, rows in rows_by_day.items():
        pool = list(rows)
        while len(pool) >= k:
            s = pool[:k]
            if len({r[1] for r in s}) < 2:
                alt = next((r for r in pool[k:] if r[1] != s[0][1]), None)
                if alt is None: break
                s = s[:k - 1] + [alt]
            for r in s: pool.remove(r)
            yield d, s
def risk(app, rows_by_day, label, alldays, only=None):
    for st, ks in STRUCT[app]:
        for k in ks:
            if only and (st, k) not in only: continue
            R = []
            for d, s in build(rows_by_day, k):
                try: m = settle_slips(app, st, s, d)
                except Exception as e:
                    out("ERR", app, st, k, repr(e)[:100]); break
                R.append((d, m))
            if not R: continue
            df = pd.DataFrame(R, columns=["d", "r"]); msg = []
            for nm, a, b in periods(app):
                x = df[(df.d >= a) & (df.d <= b)]
                if len(x) < 10: continue
                days = [z for z in alldays if a <= z <= b]
                pnl = x.groupby("d").r.apply(lambda v: (v - 1).sum()).reindex(days).fillna(0).values * STAKE[app]
                won = x.groupby("d").r.apply(lambda v: (v > 1).any()).reindex(days).fillna(False).values.astype(bool)
                eq = np.cumsum(pnl); dd = (np.maximum.accumulate(np.maximum(eq, 0)) - eq).max()
                def longest(f):
                    best = cur = 0
                    for v in f: cur = cur + 1 if v else 0; best = max(best, cur)
                    return best
                day = pd.factorize(x.d)[0]; lo, hi = boot(day, x.r.values)
                paid = ""
                if app == "underdog" and st == "standard" and k == 2:
                    paid = f" paid_roi={100*(np.where(x.d < '2026-02-20', x.r * 3 / 3.5, x.r).mean() - 1):.1f}"
                msg.append(f"{nm}{paid} spd={len(x)/max(len(days),1):.1f} roi={100*(x.r.mean()-1):.1f}[{100*lo:.0f},{100*hi:.0f}] dd=${dd:.0f} lrun={longest(pnl<0)} lday={100*(pnl<0).mean():.0f}% drought={longest(~won)}")
            out("RISK", label, app, st, k, " || ".join(msg))

def elected(L, P, F):
    """the published/elected rankings with and without a consistency veto/filter."""
    key = ["app", "d", "nk", "prop", "line", "side"]
    S = L.drop_duplicates(key)[key + SIGS]
    sds = {s: S[s].std() for s in SIGS}
    sets = []
    P = P.copy(); P["d"] = P.d.astype(str).str[:10]; F = F.copy(); F["d"] = F.d.astype(str).str[:10]
    tmap = L.drop_duplicates(["d", "nk"]).set_index(["d", "nk"]).team
    F["team"] = tmap.reindex(pd.MultiIndex.from_arrays([F.d, F.nk])).values
    for app in ("underdog", "prizepicks", "betr"):
        for sd in sorted(P[P.app == app].side.dropna().unique()):
            sets.append((f"port2-{app}-{sd}", app, P[(P.app == app) & (P.side == sd)]))
    sets.append(("fliff-pub", "fliff", F[F.app == "fliff"]))
    n = 0
    for name, app, X in sets:
        if len(X) < 200: continue
        X = X.merge(S, on=key, how="left"); X["st"] = X.status.astype(str).str.upper().str[:1].replace({"H": "W", "P": "T", "N": "V"})
        X = X[X.st.isin(["W", "L", "V", "T"])].sort_values(["d", "rk"])
        X["mm"] = X.mult.fillna(1.0) if app in ("underdog", "fliff") else 1.0
        match = X[SIGS].notna().any(axis=1).mean()
        days = sorted(X.d.unique())
        def rows(df): return {d: [(r.st, r.team, r.game_id, r.mm, r.side, r.nk) for r in g.drop_duplicates("nk").head(10).itertuples()] for d, g in df.groupby("d")}
        st = {"underdog": ("standard", 2), "prizepicks": ("flex", 4), "betr": ("flex", 4), "fliff": ("max", 2)}[app]
        def run(df_):
            return pd.DataFrame([(d, settle_slips(app, st[0], sl, d)) for d, sl in build(rows(df_), st[1])], columns=["d", "r"])
        base_df = run(X)
        def per(df, a, b): x = df[(df.d >= a) & (df.d <= b)]; return (x.r.mean() - 1, len(x))
        base = [per(base_df, a, b) for _, a, b in periods(app)]
        res = []
        for s in SIGS:
            zz = X[s] / (sds[s] or 1)
            for rn, keep in (("veto.5", ~(zz < -.5)), ("veto1", ~(zz < -1)), ("gt0", zz > 0), ("veto0", ~(zz < 0))):
                n += 1
                df = run(X[keep])
                if len(df) < 30: continue
                v = [per(df, a, b) for _, a, b in periods(app)]
                res.append((v[0][0] if v[0][1] >= 30 else -9, s, rn, v, keep))
        out("EL", name, st, f"signal match {100*match:.0f}% unfiltered:", " ".join(f"{p[0]}={100*base[i][0]:.1f}(n={base[i][1]})" for i, p in enumerate(periods(app))))
        res.sort(key=lambda r: -r[0])
        for r in res[:3]:
            out("EL", name, "best-dev filter", r[1], r[2], " ".join(f"{p[0]}={100*r[3][i][0]:.1f}(n={r[3][i][1]})" for i, p in enumerate(periods(app))))
        better = [r for r in res if all(r[3][i][0] > base[i][0] for i in range(len(base)) if base[i][1] > 0)]
        out("EL", name, f"filters beating unfiltered in every period: {len(better)} of {len(res)}")
        if res:
            risk(app, rows(X[res[0][4]]), f"EL-{name}-filtered", days, only=[st])
            risk(app, rows(X), f"EL-{name}-unfiltered", days, only=[st])
    out("COUNT", "elected-set filter variants", n)

def candidates(L):
    """fixed, pre-stated plain reading of each family: all structures, full risk rows."""
    alld = sorted(L.d.unique())
    for label, sg, grp in (("IM thin z>1", "IM_base_m10", "thin"), ("TILT thin z>1", "T_map", "thin"), ("TEAM z>1", "TR_cov", "all"), ("COMBO z>1", "G_same", "combos")):
        for app in APPS:
            A = L[(L.app == app)]
            if app == "prizepicks": A = A[A.line % 1 != 0]
            v = A[sg]; z = v / (v.std() or 1)
            A = A[z > 1]
            if grp == "thin": A = A[~A.pr.isin(GRP["liquid"])]
            if grp == "combos": A = A[A.pr.isin(GRP["combos"])]
            if len(A) < 100: continue
            A = A.assign(sc=A.p_win * A.m).dropna(subset=["sc"]).sort_values(["d", "sc"], ascending=[True, False]).drop_duplicates(["d", "nk"])
            rows = {d: [(r.st, r.team, r.game_id, r.m, r.side, r.nk) for r in g.head(12).itertuples()] for d, g in A.groupby("d")}
            risk(app, rows, label + " value top12", alld)

def spot(L):
    for r in L[(L.T_map.notna()) & (L.pr == "fg3m") & L.p_win.notna()].head(3).itertuples():
        out("SPOT", r.d, r.app, r.nk, r.prop, r.line, r.side, r.st, f"p_win={r.p_win:.3f} base_mean={r.bm:.2f} z_pts={r.z_pts:.2f} IM_base_m10={r.IM_base_m10:.2f} min10={r.min10}")

# ---------------------------------------------------------------- fixes: merge dtypes, Fliff distinct games, more elected sets
_ma = pd.merge_asof
def _ma2(a, b, **k):
    a = a.copy(); b = b.copy()
    by = k.get("by", [])
    for c in ([by] if isinstance(by, str) else by):
        if c != "pid": a[c] = a[c].astype(object); b[c] = b[c].astype(object)
    return _ma(a, b, **k)
pd.merge_asof = _ma2

DG = [False]  # True: every leg from a different game (Fliff same-game price not mapped)
def build(rows_by_day, k):
    for d, rows in rows_by_day.items():
        pool = list(rows)
        while len(pool) >= k:
            if DG[0]:
                s = []
                for r in pool:
                    if r[2] not in {x[2] for x in s}: s.append(r)
                    if len(s) == k: break
                if len(s) < k or len({r[1] for r in s}) < 2: break
            else:
                s = pool[:k]
                if len({r[1] for r in s}) < 2:
                    alt = next((r for r in pool[k:] if r[1] != s[0][1]), None)
                    if alt is None: break
                    s = s[:k - 1] + [alt]
            for r in s: pool.remove(r)
            yield d, s

_risk0 = risk
def risk(app, rows_by_day, label, alldays, only=None):
    DG[0] = app == "fliff"
    _risk0(app, rows_by_day, label, alldays, only)

def elected(L, P, F):
    """published/elected rankings (and two rebuilt ones) with and without a consistency veto/filter, plus random-drop null."""
    key = ["app", "d", "nk", "prop", "line", "side"]; cols = key + ["team", "game_id", "mult", "status", "rk"]
    L = L.copy(deep=False); L.attrs = {}  # attrs holds a DataFrame and breaks merges between L-derived frames
    S = L.drop_duplicates(key)[key + SIGS]
    uv = L[(L.app == "underdog") & (L.side == "U") & L.p_win.notna()]
    uv = uv.assign(sc=uv.p_win * uv.m).sort_values(["d", "sc"], ascending=[True, False]).drop_duplicates(["d", "nk"]).copy()
    uv["rk"] = uv.groupby("d").cumcount() + 1; uv["status"] = uv.st; uv["mult"] = uv.m
    sds = {s: S[s].std() for s in SIGS}
    P = P.copy(); P["d"] = P.d.astype(str).str[:10]; F = F.copy(); F["d"] = F.d.astype(str).str[:10]
    tmap = L.drop_duplicates(["d", "nk"]).set_index(["d", "nk"]).team
    F["team"] = tmap.reindex(pd.MultiIndex.from_arrays([F.d, F.nk])).values
    sets = []
    for app, sts in (("underdog", [("standard", 2), ("flex", 4)]), ("prizepicks", [("flex", 4), ("power", 3)]), ("betr", [("flex", 4)])):
        for sd in sorted(P[P.app == app].side.dropna().unique()):
            sets.append((f"port2-{app}-{sd}", app, P[(P.app == app) & (P.side == sd)], sts, app))
    sets.append(("fliff-pub", "fliff", F[F.app == "fliff"], [("max", 2)], "fliff"))
    sets.append(("sleeper-pub", "sleeper", F[F.app == "sleeper"], [("max", 2)], "sleeper"))
    f = L[(L.app == "fliff") & (L.side == "U") & (L.m < 1.5) & L.p_win.notna()]
    f = f.sort_values(["d", "p_win"], ascending=[True, False]).drop_duplicates(key).copy()
    f["rk"] = f.groupby("d").cumcount() + 1; f["status"] = f.st; f["mult"] = f.m
    sets.append(("rebuilt-fliff-favU", "fliff", f[cols], [("max", 2)], "fliff"))
    A = L[L.app.isin(["sleeper", "fliff"]) & L.mult.notna()]
    w = A.groupby(["app", "d", "nk", "prop", "line", "side"]).mult.first().unstack("side").dropna(subset=["O", "U"])
    po = ((1 / w.O) / (1 / w.O + 1 / w.U)).groupby(["d", "nk", "prop", "line"]).mean().rename("po").reset_index()
    a = L[(L.app == "prizepicks") & (L.line % 1 != 0)].drop_duplicates(key).merge(po, on=["d", "nk", "prop", "line"])
    a["pa"] = np.where(a.side == "O", a.po, 1 - a.po)
    a = a.sort_values(["d", "pa"], ascending=[True, False]).copy()
    a["rk"] = a.groupby("d").cumcount() + 1; a["status"] = a.st; a["mult"] = 1.0
    sets.append(("rebuilt-pp-anchor", "prizepicks", a[cols], [("power", 3), ("flex", 4)], "sleeper"))
    sets.append(("rebuilt-uv", "underdog", uv[cols], [("standard", 2), ("flex", 4)], "underdog"))
    n = 0; rng = np.random.default_rng(9)
    for name, app, X, sts, per_app in sets:
        if len(X) < 200: out("EL", name, "too few rows", len(X)); continue
        X = X.merge(S, on=key, how="left"); X["st"] = X.status.astype(str).str.upper().str[:1].replace({"H": "W", "P": "T", "N": "V"})
        X = X[X.st.isin(["W", "L", "V", "T"])].sort_values(["d", "rk"])
        X["mm"] = X.mult.fillna(1.0) if app in ("underdog", "fliff", "sleeper") else 1.0
        match = X[SIGS].notna().any(axis=1).mean()
        days = sorted(X.d.unique()); PR = periods(per_app)
        def rows(df): return {d: [(r.st, r.team, r.game_id, r.mm, r.side, r.nk) for r in g.drop_duplicates("nk").head(10).itertuples()] for d, g in df.groupby("d")}
        for st in sts:
            try:
                def run(df_):
                    DG[0] = app == "fliff"
                    return pd.DataFrame([(d, settle_slips(app, st[0], sl, d)) for d, sl in build(rows(df_), st[1])], columns=["d", "r"])
                def per(df, a_, b_): x = df[(df.d >= a_) & (df.d <= b_)]; return (x.r.mean() - 1, len(x))
                base = [per(run(X), p[1], p[2]) for p in PR]
                res = []
                for s in SIGS:
                    zz = X[s] / (sds[s] or 1)
                    for rn, keep in (("veto.5", ~(zz < -.5)), ("veto1", ~(zz < -1)), ("gt0", zz > 0), ("veto0", ~(zz < 0))):
                        n += 1
                        df = run(X[keep])
                        if len(df) < 30: continue
                        v = [per(df, p[1], p[2]) for p in PR]
                        res.append((v[0][0] if v[0][1] >= 30 else -9, s, rn, v, keep))
                out("EL", name, st, f"signal match {100*match:.0f}% unfiltered:", " ".join(f"{p[0]}={100*base[i][0]:.1f}(n={base[i][1]})" for i, p in enumerate(PR)))
                if not res: continue
                res.sort(key=lambda r: -r[0])
                for r in res[:3]:
                    out("EL", name, st, "best-dev filter", r[1], r[2], " ".join(f"{p[0]}={100*r[3][i][0]:.1f}(n={r[3][i][1]})" for i, p in enumerate(PR)))
                live = [i for i in range(len(PR)) if base[i][1] > 0]
                better = [r for r in res if all(r[3][i][0] > base[i][0] for i in live)]
                out("EL", name, st, f"filters beating unfiltered in every period: {len(better)} of {len(res)}")
                best = res[0]; obs = sum(best[3][i][0] - base[i][0] for i in live[1:]); rate = float(best[4].mean())
                null = []
                for _ in range(100):
                    df = run(X[rng.random(len(X)) < rate])
                    v = [per(df, p[1], p[2]) for p in PR]
                    null.append(sum(v[i][0] - base[i][0] for i in live[1:]))
                null = np.nan_to_num(np.array(null), nan=-9)
                out("ELNULL", name, st, best[1], best[2], f"keep={rate:.2f} out-of-dev improvement={100*obs:+.1f} random-drop p={float((null >= obs).mean()):.2f}")
                risk(app, rows(X[best[4]]), f"EL-{name}-filtered", days, only=[st])
                risk(app, rows(X), f"EL-{name}-unfiltered", days, only=[st])
            except Exception as e:
                out("ERR", name, st, repr(e)[:150])
    out("COUNT", "elected-set filter variants", n)

def main():
    L, B, G, TG, P, F = load()
    G["pid"] = pd.to_numeric(G.pid.astype(str).str.replace("nba_", "", regex=False), errors="coerce"); G = G[G.pid.notna()].copy(); G["pid"] = G.pid.astype(int)  # game-log ids are nba_<id>
    out("COV", "game log rows", len(G))
    log("loaded", len(L), len(B), len(G), len(TG), len(P), len(F))
    out("COV", "legs player ids found in game log", f"{100*L.pid.dropna().astype(int).isin(set(G.pid)).mean():.1f}%", "status", L.status.value_counts(dropna=False).head(8).to_dict())
    L, B, mu = prepare(L, B)
    log("prepared", len(L), "mu rows", len(mu))
    L = signals(L, B, mu, G, TG)
    L.attrs["mu"] = mu
    log("signals done")
    for app in APPS:
        x = L[L.app == app]
        out("COV", app, "legs", len(x), "days", x.d.nunique(), "p_win%", round(100 * x.p_win.notna().mean()), "p_mkt%", round(100 * x.p_mkt.notna().mean()), "base%", round(100 * x.bm.notna().mean()),
            "IM%", round(100 * x.IM_base_m10.notna().mean()), "T%", round(100 * x.T_map.notna().mean()), "TR%", round(100 * x.TR_cov.notna().mean()), "G%", round(100 * x.G_same.notna().mean()))
    spot(L)
    for f, a in ((increment, (L,)), (quintiles, (L,)), (coherence, (L,)), (award65, (L, G, TG)), (regime, (L, TG)), (elected, (L, P, F)), (candidates, (L,)), (run_search, (L,))):
        only = os.environ.get("ONLY")
        if only and f.__name__ not in only.split(","): continue
        try: f(*a)
        except Exception:
            import traceback; traceback.print_exc()
        log(f.__name__, "done")
    log("ALL DONE")

if __name__ == "__main__": main()
