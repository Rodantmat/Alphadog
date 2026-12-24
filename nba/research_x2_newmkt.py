#!/usr/bin/env python3
"""X2 NEWMKT: is there an edge where no sharp book price stands behind the app line? Research only.
Reads x2_legs / x2_base2 / x2_avail_minutes / x2_final_out through research_x2_final (imported unchanged; its main() is not run).
Writes only nba_research.x2_newmkt_out. env: STAGE=dev|final.
Development = 2026-10-20..2026-11-30 (nothing later is loaded). Final = 2026-12-01.. (rules in RULES, committed before the run)."""
import os, sys, json, time, signal
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_final as F
import research_x2_pricing as PR

STAGE = os.environ.get("STAGE", "dev")
T0 = time.time(); OUT = []; RNG = np.random.default_rng(20261224)
DEV = ("2026-10-20", "2026-11-30"); FIN = ("2026-12-01", "2026-12-31")
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff", "fliff_sb"]
SHOOT = {"fga", "fgm", "fg3a", "fg2a", "fg2m", "fta", "ftm"}; DEF = {"stl", "blk", "stocks", "dreb", "oreb"}
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return None if v != v else round(v, 4)
    return v
def emit(sec, **r): OUT.append((STAGE, sec, len(OUT), json.dumps({k: clean(v) for k, v in r.items()}, default=str)))

# ------------------------------------------------------------------ rules (frozen before the final run)
def _r(name, app, side, filt, rank, N): return dict(name=name, app=app, side=side, filt=filt, rank=rank, N=N)
RULES = [_r("pp_newmkt_under", "prizepicks", "U", "u3", "base", 10), _r("betr_unpriced_under", "betr", "U", "u1", "hp", 5),
         _r("pooled_shooting_under", "pooled", "U", "shooting_u1", "base", 10), _r("pooled_unpriced_under", "pooled", "U", "u1", "ev", 10),
         _r("pooled_newmkt_over", "pooled", "O", "u3", "ev", 10), _r("pooled_period_under", "pooled", "U", "period", "ev", 20),
         _r("pooled_defense_unpriced_under", "pooled", "U", "defense_u1", "ev", 10), _r("pp_newmkt_over", "prizepicks", "O", "u3", "base", 5),
         _r("c1_priced", "prizepicks", "U", "priced", "base", 10), _r("c4_priced", "pooled", "U", "priced", "ev", 10)]

def group_of(bp):
    if bp.endswith(("_q1", "_h1")): return "period"
    if bp in SHOOT: return "shooting"
    if bp in DEF: return "defense"
    if bp == "fantasy": return "fantasy"
    if bp in ("pf", "tov"): return "fouls_tov"
    return "core"

# ------------------------------------------------------------------ data
CAP = {}
def load(lo, hi):
    c = F.conn(); where = f"game_date BETWEEN '{lo}' AND '{hi}'"
    P = {}
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'")
        for (d,) in cur.fetchall(): P[d["month"]] = d
    PHID = P[max(P)]["phid"]
    B = F.load_base(c, where); log("base", len(B["t"]))
    cols = ("game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books, "
            "won, void, stat_actual, game_id, team")
    raw = F.q(c, f"SELECT {cols} FROM {F.LEGS} WHERE {where} AND playable AND line_type<>'promo'")
    raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True); log("legs", len(raw))
    orig = F.pover
    def spy(isg, mu, phi, line, G=None):
        if G is not None: CAP["last"] = (isg, mu, phi, line, G)
        return orig(isg, mu, phi, line, G)
    F.pover = spy; L = F.build(raw, B, PHID); F.pover = orig; del raw
    log("built")
    # integer median of the availability-adjusted, calibrated baseline
    isg, mu, phi, line, G = CAP["last"]; n = len(mu); med = np.full(n, np.nan)
    for k in range(0, 121):
        todo = np.flatnonzero(np.isnan(med))
        if not len(todo): break
        u = F.cdf_raw(isg[todo], mu[todo], phi[todo], np.full(len(todo), float(k)))
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i
        g = G[todo, i] * (1 - f) + G[todo, i + 1] * f
        med[todo[g >= .5]] = k
    has = L.has.values.astype(bool); uu = np.unique(L.ui.values[has]); assert len(uu) == n
    mm = np.full(L.ui.max() + 1, np.nan); mm[uu] = med; L["med"] = mm[L.ui.values]
    hp = np.full(len(L), np.nan); mon = L.d.str[:7].values
    for m in sorted(set(mon)):
        use = max(k for k in P if k <= m); s = np.flatnonzero(mon == m)
        h, _, _ = F.final_of(L.iloc[s], F.deser(P[use]["c"]), F.deser(P[use]["r"]), P[use]["design"]); hp[s] = h
        log("hp", m, "params", use, P[use]["design"])
    L["hp"] = hp
    hist = F.q(c, f"SELECT DISTINCT app, prop FROM {F.LEGS} WHERE game_date<'2026-07-01'")
    return c, L, hist

def prepare(L, hist):
    """flags on the full table, then the eligible (playable, priceable, single main line) legs."""
    L["bpx"] = L.bp.where(L.bp.notna(), L.prop)
    priced_day = set(map(tuple, L[L.p_mkt.notna()][["d", "bpx"]].drop_duplicates().values))
    L["u1"] = L.p_mkt.isna()
    L["u2"] = ~pd.MultiIndex.from_frame(L[["d", "bpx"]]).isin(priced_day)
    hb = {(a, F.LEG2.get(p, p)) for a, p in hist.values}; anyb = {b for _, b in hb}
    old_apps = {a for a, _ in hb}
    L["u3"] = [((a, b) not in hb) if a in old_apps else (b not in anyb) for a, b in zip(L.app, L.bpx)]
    alt = L.is_alt.astype(str).isin(["t", "True", "true"])
    keep = (L.app.isin(APPS)) & L.bp.notna() & L.has & (
        ((L.app == "prizepicks") & (L["lt"] == "regular") & ~alt)
        | ((L.app == "underdog") & L["lt"].isin(["regular", "higher_payout", "lower_payout"]) & ~alt & (L.mult_src != "default") & L.mult.notna())
        | ((L.app == "betr") & (L["lt"] == "regular"))
        | (L.app.isin(["sleeper", "fliff", "fliff_sb"]) & (L["lt"] == "regular") & ~alt & L.mult.notna()))
    E = L[keep].copy()
    g = E.groupby(["app", "bp"]).won.transform("count"); E = E[g > 0].copy()           # stats nobody grades
    be = F.breakevens(E); s = (E.app == "fliff_sb").values; be[s] = 1 / E.mult.values[s]; E["be"] = be
    E = E[np.isfinite(E.be) & (E.be > 0) & (E.be < 1.0001)].copy()
    E["y"] = E.won.astype(float); o = (E.side == "O").values
    E["base"] = np.where(o, E.p_adj, 1 - E.p_adj); E["ev"] = E.base / E.be - 1; E["hpev"] = E.hp / E.be - 1
    E["grp"] = [group_of(b) for b in E.bp]
    E["ret"] = E.y / E.be - 1
    return E.sort_values(["d", "app", "nk", "bp", "line", "side"], kind="stable").reset_index(drop=True)

# ------------------------------------------------------------------ selection and statistics
FILT = {
    "all": lambda S: np.ones(len(S), bool), "priced": lambda S: ~S.u1.values, "u1": lambda S: S.u1.values, "u2": lambda S: S.u2.values,
    "u3": lambda S: S.u3.values, "period": lambda S: (S.grp == "period").values, "shooting_u1": lambda S: ((S.grp == "shooting") & S.u1).values,
    "defense": lambda S: (S.grp == "defense").values, "defense_u1": lambda S: ((S.grp == "defense") & S.u1).values,
    "fantasy_u1": lambda S: ((S.grp == "fantasy") & S.u1).values, "core_u1": lambda S: ((S.grp == "core") & S.u1).values,
    "u3_nonperiod": lambda S: (S.u3 & (S.grp != "period")).values,
}
def ranked(S, rank):
    S = S[S[rank].notna()]
    S = S.sort_values(["d", rank, "nk", "app", "bp", "line"], ascending=[True, False, True, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    return S.assign(r=S.groupby("d").cumcount().values)

def cell_means(S):
    S = S.copy()
    S["null_cell"] = S.groupby(["app", "d", "bp", "side"]).ret.transform("mean")
    S["null_price"] = S.groupby(["app", "d", S.be.round(2)]).ret.transform("mean")
    return S

def daysum(T):
    g = T[T.y.notna()]
    return g.groupby("d").ret.agg(["sum", "size"])

def boot(T, n=4000):
    t = daysum(T); s = t["sum"].values; c = t["size"].values
    ix = RNG.integers(0, len(s), (n, len(s))); v = s[ix].sum(1) / c[ix].sum(1)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975))

def stat(T, ci=False, days=None):
    g = T[T.y.notna()]
    if not len(g): return dict(n=len(T), graded=0)
    d = dict(n=len(T), graded=len(g), days=int(T.d.nunique()), per_day=len(T) / (days or T.d.nunique()), hit=g.y.mean(), be=g.be.mean(), roi=g.ret.mean(),
             pred_base=g.base.mean(), pred_hp=g.hp.mean(), void=float(T.y.isna().mean()))
    if "null_cell" in g: d["null_cell"] = g.null_cell.mean(); d["null_price"] = g.null_price.mean()
    if ci:
        t = daysum(T)
        if len(t) > 5:
            d["lo95"], d["hi95"] = boot(T)
            h = t.drop(t["sum"].sort_values(ascending=False).index[:3]); d["roi_drop3"] = h["sum"].sum() / max(h["size"].sum(), 1)
    return d

def auc(p, y):
    k = np.isfinite(p) & np.isfinite(y); p, y = p[k], y[k]; n1 = y.sum(); n0 = len(y) - n1
    if n1 < 5 or n0 < 5: return np.nan
    return float((pd.Series(p).rank().values[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0))

# ------------------------------------------------------------------ sections
def inventory(L, E):
    A = L[L.app.isin(APPS)]
    appdays = A.groupby("app").d.nunique()
    for (app, bp), g in A.groupby(["app", "bpx"]):
        e = E[(E.app == app) & (E.bp == bp)]; nd = appdays[app]
        emit("inventory", app=app, prop=bp, days=int(g.d.nunique()), app_days=int(nd), legs_per_day=len(g) / g.d.nunique(),
             over_per_day=(g.side == "O").sum() / g.d.nunique(), under_per_day=(g.side == "U").sum() / g.d.nunique(),
             eligible_over_per_day=(e.side == "O").sum() / max(e.d.nunique(), 1), eligible_under_per_day=(e.side == "U").sum() / max(e.d.nunique(), 1),
             u1_share=g.u1.mean(), u2_share=g.u2.mean(), u3=bool(g.u3.iloc[0]), baseline=bool(g.has.any()),
             line_types=",".join(f"{k}:{v}" for k, v in g["lt"].value_counts().items()), mult_src=",".join(f"{k}:{v}" for k, v in g.mult_src.value_counts().items()),
             mult_median=g.mult.median(), graded=g.won.notna().mean(), void=g.void.astype(str).isin(["t", "True", "true"]).mean(),
             integer_lines=float((np.abs(g.line - g.line.round()) < 1e-6).mean()), first=g.d.min(), last=g.d.max())

def calibration(E):
    def one(sec, key, g, minn):
        g = g[g.y.notna()]
        if len(g) < minn: return
        y = g.y.values
        emit(sec, **key, n=len(g), days=g.d.nunique(), hit=y.mean(), base=g.base.mean(), hp=g.hp.mean(), be=g.be.mean(), auc_base=auc(g.base.values, y),
             auc_hp=auc(g.hp.values, y), roi_all=g.ret.mean())
    for fl in ("u1", "u2", "u3"):
        for (app, side, v), g in E.groupby(["app", "side", fl]): one("cal_flag", dict(flag=fl, value=bool(v), app=app, side=side), g, 100)
    for (app, bp, side, v), g in E.groupby(["app", "bp", "side", "u1"]): one("cal_prop", dict(app=app, prop=bp, side=side, u1=bool(v)), g, 150)
    for (app, grp, side, v), g in E.groupby(["app", "grp", "side", "u1"]): one("cal_group", dict(app=app, group=grp, side=side, u1=bool(v)), g, 150)
    h = np.abs(E.line - E.line.round()) > 1e-6
    for (app, side, v, hf), g in E.groupby(["app", "side", "u1", h.rename("half")]): one("cal_half", dict(app=app, side=side, u1=bool(v), half=bool(hf)), g, 100)

def copies(E):
    U = E[E.u1][["app", "d", "nk", "bp", "line", "side"]].drop_duplicates()
    n = U.groupby(["d", "nk", "bp", "line", "side"]).app.transform("size")
    for app, g in U.assign(n=n).groupby("app"):
        emit("copies", app=app, legs=len(g), share_also_elsewhere=float((g.n > 1).mean()), mean_apps=g.n.mean())
    for a in APPS:
        x = U[U.app == a]
        for b in APPS:
            if a < b:
                y = U[U.app == b]; j = x.merge(y, on=["d", "nk", "bp", "side"], suffixes=("_a", "_b"))
                if len(j): emit("copy_pair", a=a, b=b, same_player_prop=len(j), same_line=float((j.line_a == j.line_b).mean()), a_minus_b=(j.line_a - j.line_b).mean())

def topn(E):
    E = cell_means(E)
    for app in APPS + ["pooled"]:
        A = E if app == "pooled" else E[E.app == app]
        if app == "pooled": A = A[A.app != "fliff_sb"]
        nd = A.d.nunique()
        for side in "OU":
            S = A[A.side == side]
            for flt, fn in FILT.items():
                P = S[fn(S)]
                if P.y.notna().sum() < 100: continue
                emit("pool", app=app, side=side, filt=flt, **stat(P.drop_duplicates(["d", "nk", "bp", "line", "app"]), days=nd))
                for rank in ("base", "ev", "hp", "hpev"):
                    R = ranked(P, rank)
                    for N in (3, 5, 7, 10, 15, 20, 25, 30):
                        T = R[R.r < N]
                        emit("topn", app=app, side=side, filt=flt, rank=rank, N=N, **stat(T, ci=N in (5, 10, 20), days=nd))
        log("topn", app)

def draws(S, T, key, n=2000):
    """null: the same number of legs per key cell, drawn at random from the eligible pool."""
    S = S[S.y.notna()].drop_duplicates(["d", "nk", "bp", "line", "side", "app"]); t = T[T.y.notna()]
    need = t.groupby(key).size()
    ix = S.set_index(key).index; k = need.reindex(ix).fillna(0).values; S = S[k > 0]; k = k[k > 0]
    code = pd.factorize(S.set_index(key).index)[0].astype(float); ret = S.ret.values; acc = np.empty(n)
    for i in range(n):
        o = np.argsort(code + RNG.random(len(S)) * .999, kind="stable"); c = code[o]
        st = np.r_[0, np.flatnonzero(np.diff(c)) + 1]; pos = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)]))
        acc[i] = ret[o][pos < k[o]].mean()
    obs = t.ret.mean()
    return dict(obs=obs, null=acc.mean(), p95=np.quantile(acc, .95), p=(np.sum(acc >= obs - 1e-12) + 1) / (n + 1))

def slips(T, name, window):
    g = T[T.y.notna()]
    for app, h0 in g.groupby("app"):
        if len(h0) < 50: continue
        hit = h0.y.mean(); m = float(h0.mult.median()) if app in ("underdog", "sleeper", "fliff", "fliff_sb") else None
        for s, ns in (("power", range(2, 7)), ("flex", range(3, 7))):
            for n in ns:
                try:
                    if app in ("sleeper", "fliff", "fliff_sb"):
                        if s == "flex": continue
                        be = h0.be.mean()
                    elif app == "underdog":
                        be = PR.breakeven("underdog", ("standard" if s == "power" else "flex") + str(n)) / m
                    else:
                        be = PR.breakeven(app, ("perfect" if (app == "betr" and s == "power") else s) + str(n))
                except Exception as ex:
                    emit("slip_err", rule=name, app=app, structure=f"{s}{n}", err=repr(ex)[:80]); continue
                emit("slip", rule=name, window=window, app=app, structure=f"{s}{n}", be=be, hit=hit, clears=bool(hit > be), legs=len(h0))

def apply_rule(E, r):
    S = E if r["app"] == "pooled" else E[E.app == r["app"]]
    if r["app"] == "pooled": S = S[S.app != "fliff_sb"]
    S = S[S.side == r["side"]]; S = S[FILT[r["filt"]](S)]
    R = ranked(S, r["rank"]); return S, R[R.r < r["N"]]

def final_tests(E):
    E = cell_means(E)
    D = E[E.d <= DEV[1]]; Fn = E[E.d >= FIN[0]]
    for r in RULES:
        for window, W in (("dev", D), ("final", Fn)):
            nd = (W if r["app"] == "pooled" else W[W.app == r["app"]]).d.nunique()
            S, T = apply_rule(W, r); name = r["name"]
            emit("rule", rule=name, window=window, spec=json.dumps(r), **stat(T, ci=True, days=nd))
            emit("rule_voids_removed", rule=name, window=window, **stat(apply_rule(W[W.y.notna()], r)[1], ci=True, days=nd))
            if window != "final": continue
            emit("ctrl_cell", rule=name, **draws(S, T, ["app", "d", "bp", "side"]))
            emit("ctrl_price", rule=name, **draws(S.assign(bb=S.be.round(2)), T.assign(bb=T.be.round(2)), ["app", "d", "bb"]))
            g = T[T.y.notna()]
            wk = pd.to_datetime(g.d).dt.to_period("W-SUN").astype(str).str[:10]
            for w, h in g.groupby(wk): emit("rule_week", rule=name, week=w, n=len(h), hit=h.y.mean(), be=h.be.mean(), roi=h.ret.mean())
            for (app, bp), h in g.groupby(["app", "bp"]):
                if len(h) >= max(10, .03 * len(g)): emit("rule_prop", rule=name, app=app, prop=bp, n=len(h), share=len(h) / len(g), hit=h.y.mean(), roi=h.ret.mean())
            for k, h in g.groupby(g.u1): emit("rule_priced", rule=name, unpriced=bool(k), n=len(h), hit=h.y.mean(), roi=h.ret.mean())
            per = T.groupby("d").agg(legs=("nk", "size"), players=("nk", "nunique"), games=("game_id", "nunique"), teams=("team", "nunique"))
            mg = T.groupby(["d", "game_id"]).size().groupby("d").max()
            emit("rule_expo", rule=name, days=len(per), legs=per.legs.mean(), players=per.players.mean(), games=per.games.mean(), teams=per.teams.mean(),
                 max_legs_one_game=mg.mean(), distinct_players_total=int(T.nk.nunique()), top10_player_share=T.nk.value_counts().head(10).sum() / len(T),
                 top_apps=",".join(f"{a}:{n}" for a, n in T.app.value_counts().items()))
            x = T[["d", "nk", "bp", "side", "line", "app"]].merge(E[["d", "nk", "bp", "side", "line", "app"]], on=["d", "nk", "bp", "side", "line"], suffixes=("", "_o"))
            x = x[x.app != x.app_o].drop_duplicates(["d", "nk"])
            emit("rule_copy", rule=name, share_line_also_on_other_app=len(x) / len(T))
            slips(T, name, window)
        log("rule", r["name"])

def line_bias(E):
    """one row per app/player/prop/line (side-free): how often the result lands over / under the line, by week."""
    U = E.drop_duplicates(["app", "d", "nk", "bp", "line"]).copy()
    U = U[U.stat_actual.notna()]
    U["week"] = pd.to_datetime(U.d).dt.to_period("W-SUN").astype(str).str[:10]
    U["over"] = np.where(U.stat_actual > U.line, 1., np.where(U.stat_actual < U.line, 0., np.nan))
    U["res"] = U.stat_actual - U.line; U["lm"] = U.line - U.med
    U["pover"] = U.p_adj
    U["band"] = np.where(~U.u1, "priced", np.where(U.u3, "unpriced_new", "unpriced_old"))
    def row(sec, key, g):
        g2 = g[g.over.notna()]
        if len(g2) < 40: return
        emit(sec, **key, n=len(g), under_rate=1 - g2.over.mean(), base_under=1 - g2.pover.mean(), med_actual_minus_line=g.res.median(), mean_actual_minus_line=g.res.mean(),
             median_line_minus_basemedian=g.lm.median(), mean_line_minus_basemedian=g.lm.mean(), mean_line=g.line.mean(), rel_bias=g.res.mean() / max(g.line.mean(), .1))
    for (app, band), g in U.groupby(["app", "band"]): row("bias_band", dict(app=app, band=band), g)
    for (app, bp), g in U.groupby(["app", "bp"]):
        row("bias_prop", dict(app=app, prop=bp, u1_share=g.u1.mean()), g)
        for w, h in g.groupby(np.where(g.d <= DEV[1], "dev", "dec")): row("bias_prop_window", dict(app=app, prop=bp, window=w), h)
    for (app, band, w), g in U.groupby(["app", "band", "week"]): row("bias_week", dict(app=app, band=band, week=w), g)
    for (band, w), g in U.groupby(["band", "week"]): row("bias_week", dict(app="all", band=band, week=w), g)
    # trend: slope of the daily under rate per week, with a day bootstrap
    for (app, band), g in list(U.groupby(["app", "band"])) + [(("all", b), g) for b, g in U.groupby("band")]:
        t = g[g.over.notna()].groupby("d").over.agg(["sum", "size"])
        if len(t) < 14: continue
        x = (pd.to_datetime(t.index) - pd.Timestamp("2026-10-20")).days.values / 7.; y = 1 - t["sum"].values / t["size"].values; w = t["size"].values.astype(float)
        def sl(i):
            xx, yy, ww = x[i], y[i], w[i]; mx = (ww * xx).sum() / ww.sum(); my = (ww * yy).sum() / ww.sum()
            return (ww * (xx - mx) * (yy - my)).sum() / (ww * (xx - mx) ** 2).sum()
        bs = np.array([sl(RNG.integers(0, len(t), len(t))) for _ in range(2000)])
        emit("bias_trend", app=app, band=band, days=len(t), slope_per_week=sl(np.arange(len(t))), lo95=np.quantile(bs, .025), hi95=np.quantile(bs, .975))

def save(c):
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_newmkt_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_newmkt_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_newmkt_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)

def main():
    signal.alarm(int(os.environ.get("MAX_MIN", "18")) * 60)
    lo, hi = DEV if STAGE == "dev" else (DEV[0], FIN[1])
    c, L, hist = load(lo, hi)
    assert L.d.max() <= hi
    E = prepare(L, hist); log("eligible", len(E), "last date", E.d.max())
    emit("meta", last_graded=E[E.y.notna()].d.max(), eligible=len(E), legs=len(L))
    if STAGE == "dev":
        inventory(L, E); log("inventory"); calibration(E); copies(E); log("cal"); line_bias(E); log("bias"); topn(E)
    else:
        assert RULES
        final_tests(E); line_bias(E); log("bias")
        inventory(L[L.d >= FIN[0]], E[E.d >= FIN[0]])
        calibration(E[E.d >= FIN[0]])
    save(c); log("saved", len(OUT))

if __name__ == "__main__":
    main()
