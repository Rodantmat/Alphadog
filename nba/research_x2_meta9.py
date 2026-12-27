#!/usr/bin/env python3
"""X2 META9: learning directly on leg outcome / leg value, walk-forward (research only, paper only, NBA).
Candidates on top of f2.1: rank/probability ensembles, stacking, boosting with f2.1 offset, value-target boosting, top-weighted fit,
per app x prop x side recalibration, uncertainty (disagreement / bagging) abstention, closing-line-move target, direct top-k ROI search,
day abstention. Loader, slip builder and settlement come from research_x2_f2val8 (imported, not edited).
Writes only nba_research.x2_meta9_out. env: SMOKE=1 (two months of history, few rounds)."""
import os, sys, json, time, subprocess, re, unicodedata
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_f2val8 as FV  # noqa: E402
try:
    import lightgbm as lgb
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm"])
    import lightgbm as lgb

SMOKE = os.environ.get("SMOKE") == "1"
END = "2026-12-25"; NS = "nba_research."
T0 = time.time()
APPS = {"PP": ("prizepicks", "PPM"), "UD": ("underdog", "UD"), "BE": ("betr", "BE"), "SL": ("sleeper", "SL"), "FL": ("fliff", "FL")}
TWO = {"prizepicks": "power", "underdog": "std", "sleeper": "max", "fliff": "max", "betr": "power"}
MK = {"player_points": "points", "player_rebounds": "rebounds", "player_assists": "assists", "player_threes": "threes_made", "player_steals": "steals",
      "player_blocks": "blocks", "player_blocks_steals": "stocks", "player_points_assists": "pts_ast", "player_points_rebounds": "pts_reb",
      "player_rebounds_assists": "reb_ast", "player_points_rebounds_assists": "pra", "player_turnovers": "turnovers"}
XC = ["p_base", "hr10", "hr20", "mean10", "sd10", "mean20", "sd20", "min5", "min10", "rest_days", "spread", "total", "n_books", "b2b", "opp_b2b"]
NVAR = 0


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def norm(s):
    s = unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z]", "", s)


def sfx(s):
    return re.sub(r"(jr|sr|iii|ii|iv)$", "", s)


def lg(p):
    p = np.clip(np.asarray(p, float), .01, .99)
    return np.log(p / (1 - p))


def sig(z):
    return 1 / (1 + np.exp(-np.clip(z, -30, 30)))


# ------------------------------------------------------------------ load
def load():
    import research_x2_final as F
    c = F.conn()
    with c.cursor() as cur:
        cur.execute("SET max_parallel_workers_per_gather=0")
    d0 = "2024-10-01"
    months = list(pd.period_range(d0[:7], END[:7], freq="M"))
    if SMOKE:
        months = [m for m in months if str(m) in ("2025-12", "2026-01", "2026-02", "2026-11", "2026-12")]
    B = F.load_base(c, f"game_date BETWEEN '{months[0].start_time.date()}' AND '{END}'")
    PHID = F.phi_defaults(F.load_base(c, "game_date BETWEEN '2024-10-01' AND '2025-06-30'") if SMOKE else B)
    log("base rows", len(B["t"]))
    parts, sc = [], []
    ids = ",".join(str(v) for v in FV.APPID.values())
    for m in months:
        a, b = max(str(m.start_time.date()), d0), min(str(m.end_time.date()), END)
        raw = F.q(c, "SELECT l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, "
                     "l.mult_src, l.mult_model, l.p_mkt, l.n_books, l.team, l.game_id game, s.status::text status, l.side_status ss, l.special sp, "
                     "l.prediction_market::int pm, l.hr10, l.hr20, l.mean10, l.sd10, l.mean20, l.sd20, l.min5, l.min10, l.rest_days, l.spread, l.total, "
                     "l.b2b::int b2b, l.opp_b2b::int opp_b2b "
                     f"FROM {NS}x2_legs l JOIN {NS}x2_settle_legs s USING (game_date, app, name_key, prop, line, side) "
                     f"WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.app IN ('underdog','prizepicks','betr','sleeper','fliff') "
                     "AND l.playable IS NOT FALSE AND l.is_alt IS NOT TRUE AND l.line_type IN ('regular','lower_payout','higher_payout') AND l.line>0")
        if not len(raw):
            continue
        raw["d"] = raw.d.astype(str).str[:10]
        raw = raw[~((raw.d >= "2026-09-01") & (raw.d < "2026-10-20"))]
        if not len(raw):
            continue
        sp = F.q(c, f"SELECT game_date d, app, name_key nk, prop, line, side, p_strict ps, 1 hit FROM {NS}x2_strict_price "
                    f"WHERE game_date BETWEEN '{a}' AND '{b}' AND app IN ('underdog','prizepicks','betr','sleeper','fliff')")
        if len(sp):
            sp["d"] = sp.d.astype(str).str[:10]
            for X in (raw, sp):
                X["l2"] = X.line.astype(float).round(2)
            K = ["d", "app", "nk", "prop", "l2", "side"]
            n0 = len(raw)
            raw = raw.merge(sp.drop(columns="line").drop_duplicates(K), on=K, how="left")
            assert len(raw) == n0
            h = raw.hit == 1
            raw.loc[h, "p_mkt"] = raw.loc[h, "ps"]
            raw = raw.drop(columns=["ps", "hit", "l2"])
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
        X = F.build(raw, B, PHID)
        keep = ["d", "app", "nk", "prop", "line", "side", "lt", "mult", "team", "game", "status", "ss", "sp", "pm", "p_adj", "p_mkt"] + [x for x in XC if x != "p_base"]
        parts.append(X[keep].copy())
        x = F.q(c, f"SELECT s.game_date d, s.app appid, n.name_key nk, p.prop, s.line, s.side::text side, s.p_win pw, s.p_base FROM {NS}x2_final2_scores s "
                   f"JOIN {NS}x2_final2_names n USING (nk_id) JOIN {NS}x2_final2_props p USING (prop_id) WHERE s.app IN ({ids}) AND s.game_date BETWEEN '{a}' AND '{b}'")
        x["d"] = x.d.astype(str).str[:10]
        sc.append(x)
        log(m, len(X))
    L = pd.concat(parts, ignore_index=True)
    sc = pd.concat(sc, ignore_index=True)
    sc["app"] = sc.appid.map({v: k for k, v in FV.APPID.items()})
    for X in (L, sc):
        X["l2"] = X.line.astype(float).round(2)
    K = ["d", "app", "nk", "prop", "l2", "side"]
    n0 = len(L)
    L = L.merge(sc.drop(columns=["line", "appid"]).drop_duplicates(K), on=K, how="left")
    assert len(L) == n0
    log("legs", len(L), "scored", int(np.isfinite(L.pw).sum()))

    # closing-line move (training target only, never a feature): window vs close book consensus at the leg's line, 2024-26
    mv = []
    for m in months:
        a, b = max(str(m.start_time.date()), d0), min(str(m.end_time.date()), END)
        if a >= "2026-07-01":
            continue
        keys = ",".join(f"'{k}','{k}_alternate'" for k in MK)
        x = F.q(c, "SELECT w.game_date d, w.player, w.market_key mk, w.line, w.p_over_mean pw_, k.p_over_mean pc_ FROM nba_market.market_consensus w "
                   "JOIN nba_market.market_consensus k ON k.game_date=w.game_date AND k.player=w.player AND k.market_key=w.market_key AND k.line=w.line AND k.snapshot_label='close' "
                   f"WHERE w.snapshot_label='window' AND w.game_date BETWEEN '{a}' AND '{b}' AND w.market_key IN ({keys})")
        if len(x):
            mv.append(x)
    if mv:
        mv = pd.concat(mv, ignore_index=True)
        mv["d"] = mv.d.astype(str).str[:10]
        mv["prop"] = mv.mk.str.replace("_alternate", "", regex=False).map(MK)
        mv["alt"] = mv.mk.str.endswith("_alternate")
        mv["nks"] = mv.player.map(norm).map(sfx)
        mv["l2"] = mv.line.astype(float).round(2)
        mv = mv.sort_values("alt").drop_duplicates(["d", "nks", "prop", "l2"])
        L["nks"] = L.nk.map(norm).map(sfx)
        L = L.merge(mv[["d", "nks", "prop", "l2", "pw_", "pc_"]], on=["d", "nks", "prop", "l2"], how="left")
        L["move_o"] = L.pc_.astype(float) - L.pw_.astype(float)
        L = L.drop(columns=["pw_", "pc_", "nks"])
        log("move label rows", int(np.isfinite(L.move_o).sum()))
    else:
        L["move_o"] = np.nan
    assert len(L) == n0
    slate = F.q(c, f"SELECT game_date d, count(DISTINCT game_id) g FROM {NS}x2_legs WHERE app IN ('underdog','prizepicks') AND game_date<='{END}' GROUP BY 1")
    slate = {str(d)[:10]: int(g) for d, g in zip(slate.d, slate.g)}
    dis = F.q(c, FV.DISC)
    disc = {(str(r.d)[:10], r.nk, r.prop, round(float(r.line), 2)) for r in dis.itertuples()}
    c.close()
    return L.drop(columns=["l2"]), slate, disc


def features(L, slate, disc):
    L = L.copy()
    L["pks"] = L.p_mkt
    _, CL = FV._prep0(L, disc, None)
    out = []
    for a, (app, cls) in APPS.items():
        T = CL[cls][1].copy()
        T["A"] = a
        out.append(T)
    D = pd.concat(out, ignore_index=True)
    D["pk"] = D.p_mkt.astype(float)
    D = D[np.isfinite(D.pw.astype(float))].reset_index(drop=True)
    D = D.sort_values(["d", "A", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
    U = (D.side == "U").values
    sg = np.where(U, -1.0, 1.0)
    L2 = L.copy()
    L2["m"] = pd.to_numeric(L2["mult"], errors="coerce")
    # cross-app: number of apps, line gap to the other apps' median, Sleeper/Fliff devig anchor (never the leg's own app)
    ap = L2[["d", "nk", "prop", "app", "line"]].drop_duplicates(["d", "nk", "prop", "app"])
    g = ap.groupby(["d", "nk", "prop"]).line.agg(["size", "sum"]).reset_index()
    D = D.merge(g, on=["d", "nk", "prop"], how="left")
    D = D.merge(ap.rename(columns={"line": "own"}), on=["d", "nk", "prop", "app"], how="left")
    D["napps"] = D["size"].fillna(1)
    oth = (D["sum"] - D.own) / (D["size"] - 1).where(D["size"] > 1)
    D["gap"] = ((D.line - oth) * -sg).fillna(0).clip(-5, 5)
    S = L2[L2.app.isin(["sleeper", "fliff"]) & (L2.m > 1)].drop_duplicates(["d", "app", "nk", "prop", "line", "side"])
    P = S.pivot_table(index=["d", "nk", "prop", "line", "app"], columns="side", values="m").dropna().reset_index()
    P["qo"] = (1 / P.O) / (1 / P.O + 1 / P.U)
    for app in ("sleeper", "fliff"):
        D = D.merge(P[P.app == app][["d", "nk", "prop", "line", "qo"]].rename(columns={"qo": "q_" + app}), on=["d", "nk", "prop", "line"], how="left")
    U = (D.side == "U").values
    sg = np.where(U, -1.0, 1.0)
    for app in ("sleeper", "fliff"):
        v = np.where(U, 1 - D["q_" + app], D["q_" + app])
        D["q_" + app] = np.where(D.app == app, np.nan, v)
    D["anc"] = D[["q_sleeper", "q_fliff"]].mean(axis=1)
    C = FV.breakevens()
    D["c"] = [C[(a, TWO[a], 2)] if a in ("underdog", "sleeper", "fliff") else C[(a, "power", 3)] for a in D.app]
    D["y"] = np.where(D.status == "W", 1.0, np.where(D.status == "L", 0.0, np.nan))
    D["ret"] = np.where(D.status == "W", D.m / D.c - 1, np.where(D.status == "L", -1.0, 0.0))
    D["move"] = D.move_o * sg
    F = {}
    lw = lg(D.pw)
    D["lw"] = lw
    F["lb"] = np.where(np.isfinite(D.p_base), lg(D.p_base.fillna(.5)) - lw, 0)
    F["la"] = np.where(np.isfinite(D.pa), lg(D.pa.fillna(.5)) - lw, 0)
    F["hk"] = np.isfinite(D.pk).astype(float)
    F["lk"] = np.where(np.isfinite(D.pk), lg(D.pk.fillna(.5)) - lw, 0)
    F["ha"] = np.isfinite(D.anc).astype(float)
    F["lanc"] = np.where(np.isfinite(D.anc), lg(D.anc.fillna(.5)) - lw, 0)
    F["logm"] = np.log(D.m.values.astype(float))
    n = lambda c: pd.to_numeric(D[c], errors="coerce").astype(float)
    F["z20"] = (((n("mean20") - n("line")) / n("sd20").clip(lower=.5)) * sg).fillna(0).clip(-4, 4)
    F["z10"] = (((n("mean10") - n("line")) / n("sd10").clip(lower=.5)) * sg).fillna(0).clip(-4, 4)
    F["hr10"] = n("hr10").fillna(.5) - .5
    F["hr20"] = n("hr20").fillna(.5) - .5
    F["cv"] = (n("sd20") / (n("mean20") + 1)).fillna(.4).clip(0, 3)
    F["min10"] = n("min10").fillna(24) / 10
    F["mtr"] = (n("min5") - n("min10")).fillna(0).clip(-10, 10) / 5
    F["rest"] = n("rest_days").fillna(2).clip(0, 7)
    F["b2b"] = n("b2b").fillna(0)
    F["ob2b"] = n("opp_b2b").fillna(0)
    F["spr"] = n("spread").abs().fillna(5) / 10
    F["tot"] = (n("total").fillna(228) - 228) / 10
    F["nb"] = n("n_books").fillna(0)
    F["napps"] = D.napps
    F["gap"] = D.gap
    F["ng"] = D.d.map(slate).fillna(6) / 10
    F["line"] = np.log1p(n("line"))
    F["und"] = U.astype(float)
    F["lwf"] = lw
    F = pd.DataFrame(F).astype(np.float32)
    props = D["prop"].value_counts().index[:14]
    for p in props:
        F["pr_" + p] = (D["prop"] == p).astype(np.float32)
    for a in APPS:
        F["ap_" + a] = (D.A == a).astype(np.float32)
    D = D.drop(columns=["size", "sum", "own", "q_sleeper", "q_fliff", "move_o", "nks"], errors="ignore")
    D["mon"] = D.d.str[:7]
    D["grp"] = np.where(D["prop"].isin(["points", "rebounds", "assists"]), "core", np.where(D["prop"].isin(["pra", "pts_reb", "pts_ast", "reb_ast"]), "combo",
                        np.where(D["prop"].isin(["threes_made", "steals", "blocks", "stocks", "turnovers"]), "low", "oth")))
    return D, F


# ------------------------------------------------------------------ fitters
def logit_fit(X, y, off, lam, w=None, it=8):
    """ridge logistic with offset; intercept unpenalised."""
    X = np.column_stack([np.ones(len(X)), X]).astype(np.float64)
    b = np.zeros(X.shape[1])
    w = np.ones(len(y)) if w is None else w
    R = np.eye(X.shape[1]) * lam
    R[0, 0] = 1e-6
    for _ in range(it):
        p = sig(off + X @ b)
        H = (X * (w * p * (1 - p))[:, None]).T @ X + R
        step = np.linalg.solve(H, X.T @ (w * (y - p)) - R @ b)
        b += step
        if np.abs(step).max() < 1e-6:
            break
    return b


def walk(D, months, groups, trainmask, fit_predict, min_n=2000):
    """expanding monthly walk-forward inside each group. returns prediction array (NaN = not predicted)."""
    out = np.full(len(D), np.nan)
    mon = D.mon.values
    for g, idx in groups.items():
        idx = np.asarray(idx)
        mm = mon[idx]
        for m in months:
            te = idx[mm == m]
            if not len(te):
                continue
            tr = idx[(mm < m) & trainmask[idx]]
            if len(tr) < min_n:
                continue
            out[te] = fit_predict(tr, te)
    return out


def run_models(D, F):
    y = D.y.values
    lw = D.lw.values
    months = sorted(D.mon.unique())
    dec = np.isfinite(y)
    A = D.A.values
    side = D.side.values
    gr = lambda cols: {k: v.values for k, v in pd.Series(np.arange(len(D))).groupby([D[c].values for c in cols])}
    G_AS, G_S, G_A = gr(["A", "side"]), gr(["side"]), gr(["A"])
    G_ASG, G_ASP = gr(["A", "side", "grp"]), gr(["A", "side", "prop"])
    M = {}
    rk = ["lb", "la", "hk", "lk", "ha", "lanc", "logm", "lwf"]
    full = [c for c in F.columns if not c.startswith("ap_")]
    fullA = list(F.columns)
    pref = D.groupby(["d", "A", "side"]).pw.rank(ascending=False, method="first").values
    rng = np.random.default_rng(5)

    def stack(cols, lam, groups, weight=None, min_n=2000):
        X = F[cols].values

        def fp(tr, te):
            if len(tr) > 500000:
                tr = rng.choice(tr, 500000, replace=False)
            w = None if weight is None else weight[tr]
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
            b = logit_fit((X[tr] - mu) / sd, y[tr], lw[tr], lam, w)
            return sig(lw[te] + b[0] + ((X[te] - mu) / sd) @ b[1:])
        return walk(D, months, groups, dec, fp, min_n)

    M["st_rank_as"] = stack(rk, 100, G_AS)
    M["st_rank_pool"] = stack(rk + [c for c in F if c.startswith("ap_")], 100, G_S)
    M["st_full_pool"] = stack(fullA, 100, G_S)
    M["st_full_as"] = stack(full, 100, G_AS)
    M["st_full_as_l1000"] = stack(full, 1000, G_AS)
    M["st_full_grp"] = stack(full, 300, G_ASG)
    M["st_topw"] = stack(full, 100, G_AS, weight=np.where(pref <= 30, 6.0, 1.0))
    M["st_toponly"] = walk(D, months, G_AS, dec & (pref <= 30), lambda tr, te, X=F[full].values: (
        lambda mu, sd: (lambda b: sig(lw[te] + b[0] + ((X[te] - mu) / sd) @ b[1:]))(logit_fit((X[tr] - mu) / sd, y[tr], lw[tr], 100)))(X[tr].mean(0), X[tr].std(0) + 1e-6), 800)
    log("stacks done")

    mono = {"lb", "la", "lk", "lanc"}
    rounds = 30 if SMOKE else 150

    def boost(cols, groups, obj, target, offset, monotone=True, keep=None):
        X = F[cols].values
        par = dict(objective=obj, num_leaves=15, learning_rate=.03, min_data_in_leaf=800, feature_fraction=.8, bagging_fraction=.8, bagging_freq=1,
                   lambda_l2=20, verbose=-1, num_threads=4, seed=7)
        if monotone:
            par["monotone_constraints"] = [1 if c in mono else 0 for c in cols]
        cache = {}

        def fp(tr, te):
            if len(tr) > 400000:
                tr = rng.choice(tr, 400000, replace=False)
            ds = lgb.Dataset(X[tr], target[tr], init_score=offset[tr] if offset is not None else None, free_raw_data=True)
            bst = lgb.train(par, ds, rounds)
            z = bst.predict(X[te], raw_score=True)
            if offset is not None:
                z = z + offset[te]
            return sig(z) if obj == "binary" else z
        return walk(D, months if keep is None else keep, groups, np.isfinite(target), fp)

    M["gb_off_pool"] = boost(fullA, G_S, "binary", y, lw)
    M["gb_off_as"] = boost(full, G_AS, "binary", y, lw)
    M["gb_off_free"] = boost(fullA, G_S, "binary", y, lw, monotone=False)
    M["gb_nooff"] = boost(fullA, G_S, "binary", y, None)
    vt = np.where(dec, np.clip(D.ret.values, -1, 2.5), np.nan)
    M["val_gb_pool"] = boost(fullA, G_S, "regression", vt, None)          # target = net return of the leg (value)
    M["val_gb_as"] = boost(full, G_AS, "regression", vt, None)
    M["val_huber"] = boost(fullA, G_S, "huber", vt, None)
    log("boosting done")

    # recalibration per app x side x prop
    def platt(shrink, beta=False):
        p = np.clip(D.pw.values.astype(float), .01, .99)
        Z = np.column_stack([np.log(p), -np.log(1 - p)]) - np.array([np.log(.5), np.log(2)]) if beta else (lw[:, None])

        def fp(tr, te):
            b = logit_fit(Z[tr], y[tr], lw[tr], shrink, it=10)
            return sig(lw[te] + b[0] + Z[te] @ b[1:])
        return walk(D, months, G_ASP, dec, fp, 300)

    def iso():
        def fp(tr, te):
            o = np.argsort(lw[tr], kind="stable")
            nb = max(5, min(40, len(tr) // 250))
            chunks = np.array_split(o, nb)
            xs = [lw[tr][c].mean() for c in chunks]
            ws = [len(c) + 0.0 for c in chunks]
            ys = [(y[tr][c].sum() + 100 * sig(lw[tr][c]).mean()) / (len(c) + 100) for c in chunks]
            st = []
            for i in range(nb):
                st.append([ys[i], ws[i], 1])
                while len(st) > 1 and st[-2][0] >= st[-1][0]:
                    b_ = st.pop()
                    a_ = st.pop()
                    st.append([(a_[0] * a_[1] + b_[0] * b_[1]) / (a_[1] + b_[1]), a_[1] + b_[1], a_[2] + b_[2]])
            fit = np.concatenate([[v] * n for v, w_, n in st])
            return np.interp(lw[te], xs, fit) + 1e-4 * lw[te]
        return walk(D, months, G_ASP, dec, fp, 1000)

    M["rc_platt50"] = platt(50)
    M["rc_platt500"] = platt(500)
    M["rc_beta100"] = platt(100, beta=True)
    M["rc_iso"] = iso()
    log("recal done")

    # bagged stacking (uncertainty)
    X = F[full].values
    days = D.d.values
    nbag = 5 if SMOKE else 12
    bag = np.full((nbag, len(D)), np.nan, np.float32)
    for g, idx in G_AS.items():
        for m in months:
            te = idx[D.mon.values[idx] == m]
            tr = idx[(D.mon.values[idx] < m) & dec[idx]]
            if not len(te) or len(tr) < 2000:
                continue
            if len(tr) > 150000:
                tr = rng.choice(tr, 150000, replace=False)
            mu, sd = X[tr].mean(0), X[tr].std(0) + 1e-6
            Xt, Xe = (X[tr] - mu) / sd, (X[te] - mu) / sd
            dc = pd.factorize(days[tr])[0]
            for b_ in range(nbag):
                wd = np.bincount(rng.integers(0, dc.max() + 1, dc.max() + 1), minlength=dc.max() + 1)[dc].astype(float)
                b = logit_fit(Xt, y[tr], lw[tr], 100, wd, it=6)
                bag[b_, te] = sig(lw[te] + b[0] + Xe @ b[1:])
    bm, bs = bag.mean(0), bag.std(0)
    for k in (1, 2, 4):
        M[f"un_bag_lcb{k}"] = bm - k * bs
    M["un_bag_ucb2"] = bm + 2 * bs
    log("bagging done")

    # closing-line-move target
    mv = D.move.values.astype(float)
    feats = [c for c in fullA if c not in ()]
    XX = F[feats].values

    def mfit(tr, te):
        if len(tr) > 300000:
            tr = rng.choice(tr, 300000, replace=False)
        bst = lgb.train(dict(objective="huber", alpha=.02, num_leaves=15, learning_rate=.03, min_data_in_leaf=500, lambda_l2=10, verbose=-1, num_threads=4, seed=3),
                        lgb.Dataset(XX[tr], mv[tr]), rounds)
        return bst.predict(XX[te])
    pm = walk(D, months, G_S, np.isfinite(mv), mfit)
    D["pred_move"] = pm
    pw = D.pw.values.astype(float)
    M["clv_only"] = np.where(np.isfinite(pm), sig(lw + 40 * pm), np.nan)
    M["clv_p1"] = pw + 1 * pm
    M["clv_p3"] = pw + 3 * pm
    M["clv_vetoneg"] = np.where(pm >= 0, pw, np.where(np.isfinite(pm), pw - 1, np.nan))
    log("closing-line model done")
    return M, months


def mv_stats(D):
    out = []
    ok = np.isfinite(D.move) & np.isfinite(D.pred_move)
    X = D[ok].assign(se=lambda t: np.where(t.d < "2025-07-01", "24-25", "25-26"))
    for k, g in X.groupby(["A", "se"]):
        q = pd.qcut(g.pred_move.rank(method="first"), 10, labels=False)
        out.append(dict(app=k[0], season=k[1], n=len(g), corr=float(np.corrcoef(g.pred_move, g.move)[0, 1]), sd_move=float(g.move.std()),
                        dec_low=float(g.move[q == 0].mean()), dec_high=float(g.move[q == 9].mean()),
                        hit_low=float(g.y[q == 0].mean()), hit_high=float(g.y[q == 9].mean()),
                        corr_actual_move_resid=float(np.corrcoef(g.move, g.y.fillna(g.pw) - g.pw)[0, 1])))
    return out


# ------------------------------------------------------------------ ensembles and abstention
def add_ensembles(D, M):
    pw = D.pw.values.astype(float)
    base = {"pw": pw, "pbase": D.p_base.values.astype(float), "padj": D.pa.values.astype(float), "pk": D.pk.values.astype(float),
            "anc": D.anc.values.astype(float)}
    R = np.vstack([np.where(np.isfinite(v), v, pw) for v in base.values()])
    M["base"] = pw
    M["vx_random"] = np.random.default_rng(5).random(len(D))          # random-leg control (same days, same structures)
    M["pbase"] = base["pbase"]
    M["padj"] = base["padj"]
    M["mkt"] = base["pk"]
    M["anchor"] = base["anc"]
    M["en_mean"] = R.mean(0)
    M["en_geo"] = sig(lg(R).mean(0))
    M["en_median"] = np.median(R, 0)
    M["en_min"] = R.min(0)
    M["en_max"] = R.max(0)
    M["en_pw_anchor"] = (R[0] + R[4]) / 2
    M["en_pw_mkt"] = (R[0] + R[3]) / 2
    M["en_pw_base"] = (R[0] + R[1]) / 2
    key = [D.d.values, D.A.values, D.side.values]
    rank = np.vstack([pd.Series(r).groupby(key).rank(pct=True).values for r in R])
    q = pd.Series(pw)
    vrank = np.vstack([pd.Series(r * D.m.values / D.c.values).groupby(key).rank(pct=True).values for r in R])
    for nm, v, w in (("en_rankmean", rank.mean(0), vrank.mean(0)), ("en_rankmin", rank.min(0), vrank.min(0)), ("en_rankmed", np.median(rank, 0), np.median(vrank, 0))):
        M[nm] = .4 + .25 * v                        # probability-like
        M["vx_" + nm] = w                           # rank of each ranker's VALUE (p x m), used as the key itself
    ML = [M[k] for k in ("st_full_as", "gb_off_as", "rc_platt500")]
    M["en_ml"] = np.where(np.isfinite(np.vstack(ML)).all(0), np.nanmean(np.vstack([pw] + ML), 0), np.nan)
    U = np.vstack([np.where(np.isfinite(v), v, pw) for v in (pw, base["pbase"], base["padj"], base["pk"], base["anc"], M["st_full_as"], M["gb_off_as"])])
    mu, sd = U.mean(0), U.std(0)
    D["dis"] = sd
    for k in (.5, 1, 2):
        M[f"un_dis_lcb{k}"] = mu - k * sd
        M[f"un_dis_pwlcb{k}"] = pw - k * sd
    M["un_dis_ucb1"] = mu + sd
    r = pd.Series(sd).groupby(key).rank(pct=True).values
    for t in (.5, .7, .85):
        M[f"un_veto{int(t*100)}"] = np.where(r <= t, pw, np.nan)
    M["un_only_disagree"] = np.where(r > .7, pw, np.nan)
    return M


# ------------------------------------------------------------------ evaluation
PERIODS = [("24-25", "2024-07-01", "2025-06-30"), ("25-26", "2025-07-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30"),
           ("dev", "2024-07-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("h1", "2026-07-01", "2026-11-23"), ("h2", "2026-11-24", "2027-06-30"),
           ("pooled", "2024-07-01", "2027-06-30"),
           ("26a", "2026-07-01", "2026-11-08"), ("26b", "2026-11-09", "2027-06-30")]


def picks(P, score, N):
    """row numbers of the top-N legs per day (one per player); P is the app/side pool."""
    x = P.assign(_k=np.round(score, 7))
    x = x[np.isfinite(x._k)]
    x = x.sort_values(["d", "_k", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    return x[x.groupby("d").cumcount() < N].index.values


def dayboot(days, num, den, B=2000):
    rng = np.random.default_rng(3)
    n = len(num)
    if n < 3:
        return [None, None]
    I = rng.integers(0, n, (B, n))
    v = num[I].sum(1) / np.maximum(den[I].sum(1), 1e-9)
    return [round(float(np.quantile(v, .025)) * 100, 1), round(float(np.quantile(v, .975)) * 100, 1)]


def paired(P, a, b, lo, hi):
    """day-clustered interval of ROI(a) - ROI(b), points, on common days."""
    def agg(ix):
        t = P.loc[ix]
        t = t[(t.d >= lo) & (t.d <= hi)]
        return t.groupby("d").ret.agg(["sum", "size"])
    A, B_ = agg(a), agg(b)
    J = A.join(B_, lsuffix="a", rsuffix="b", how="inner")
    if len(J) < 5:
        return None
    rng = np.random.default_rng(4)
    I = rng.integers(0, len(J), (2000, len(J)))
    sa, na, sb, nb = (J[c].values[I].sum(1) for c in ("suma", "sizea", "sumb", "sizeb"))
    d = (sa / na - sb / nb) * 100
    pt = (J.suma.sum() / J.sizea.sum() - J.sumb.sum() / J.sizeb.sum()) * 100
    return [round(float(pt), 1), round(float(np.quantile(d, .025)), 1), round(float(np.quantile(d, .975)), 1), len(J)]


def rawkey(nm):
    return nm.startswith("val_") or nm.startswith("vx_")


def leg_eval(D, M, out):
    global NVAR
    value = lambda s, P: s * P.m.values / P.c.values
    res = {}
    for a in APPS:
        for sides in ("U", "UO"):
            P = D[(D.A == a) & (D.side.isin(list(sides)))]
            ix0 = P.index.values
            # common days: only days on which the base is predicted by every walk-forward model (from 2024-12)
            P = P[P.d >= "2024-12-01"]
            ix0 = P.index.values
            keys = {nm: (s[ix0] if rawkey(nm) else value(s[ix0], P)) for nm, s in M.items()}
            cells = {}
            for N in (5, 10, 20):
                sel = {nm: picks(P, k, N) for nm, k in keys.items()}
                for nm, ix in sel.items():
                    NVAR += 1
                    t = D.loc[ix, ["d", "ret", "y"]]
                    row = dict(app=a, sides=sides, N=N, model=nm)
                    for pn, lo, hi in PERIODS:
                        u = t[(t.d >= lo) & (t.d <= hi)]
                        if not len(u):
                            continue
                        g = u.groupby("d").ret.agg(["sum", "size"])
                        row[pn] = [len(u), len(g), round(float(u.ret.mean()) * 100, 1), round(float(u.y.mean()) * 100, 1)]
                        if pn in ("24-25", "25-26", "26-27", "pooled"):
                            row[pn] += dayboot(g.index, g["sum"].values, g["size"].values)
                    if nm != "base":
                        for pn, lo, hi in PERIODS:
                            r = paired(D, ix, sel["base"], lo, hi)
                            if r:
                                row["d_" + pn] = r
                    cells[(N, nm)] = row
                    out.append(("leg", row))
                res[(a, sides, N)] = sel
            log("leg eval", a, sides)
    return res


def null_test(D, res, out, nperm=200):
    """family-wise: best (variant - base) in a period vs the same maximum with outcomes shuffled inside day x app x side x p_win/multiplier bucket."""
    rng = np.random.default_rng(9)
    b = (np.round(D.pw.values.astype(float) * 25)).astype(int)
    mb = (np.round(np.log(D.m.values.astype(float)) * 10)).astype(int)
    cell = pd.factorize(D.d + "|" + D.A + "|" + D.side + "|" + pd.Series(b).astype(str) + "|" + pd.Series(mb).astype(str))[0]
    base_order = np.argsort(cell, kind="stable")
    st_ = D.status.values
    used = np.unique(np.concatenate([v for sel in res.values() for v in sel.values()]))
    pos = np.full(len(D), -1, np.int64)
    pos[used] = np.arange(len(used))
    mult = (D.m.values / D.c.values - 1).astype(np.float32)[used]
    ret = D.ret.values.astype(np.float32)
    code = np.where(st_ == "W", 1, np.where(st_ == "L", 0, 2)).astype(np.int8)
    perms = np.empty((nperm, len(used)), np.float32)
    for i in range(nperm):
        o = np.lexsort((rng.random(len(D)), cell))
        cd = np.empty_like(code)
        cd[base_order] = code[o]
        cu = cd[used]
        perms[i] = np.where(cu == 1, mult, np.where(cu == 0, -1.0, 0.0))
    for (a, sides, N), sel in res.items():
        for pn, lo, hi in [("26-27", "2026-07-01", "2027-06-30"), ("val", "2026-02-01", "2026-06-30"), ("dev", "2024-07-01", "2026-01-31")]:
            ok = ((D.d >= lo) & (D.d <= hi)).values
            ixs = {k: v[ok[v]] for k, v in sel.items()}
            ixs = {k: v for k, v in ixs.items() if len(v) > 50 and "base" in sel and len(v) >= .5 * ok[sel["base"]].sum()}
            if "base" not in ixs or len(ixs) < 2:
                continue
            names = [k for k in ixs if k != "base"]
            obs = np.array([ret[ixs[k]].mean() - ret[ixs["base"]].mean() for k in names])
            nul = np.array([perms[:, pos[ixs[k]]].mean(1) - perms[:, pos[ixs["base"]]].mean(1) for k in names])
            mx = nul.max(0)
            j = int(obs.argmax())
            out.append(("null", dict(app=a, sides=sides, N=N, period=pn, variants=len(names), best=names[j], best_diff=round(float(obs[j]) * 100, 1),
                                     p_family=round(float((mx >= obs[j]).mean()), 3), p_single=round(float((nul[j] >= obs[j]).mean()), 3),
                                     null_max_mean=round(float(mx.mean()) * 100, 1), null_max_p95=round(float(np.quantile(mx, .95)) * 100, 1))))
    log("null done")


# ------------------------------------------------------------------ direct top-k ROI search
def topk_search(D, F, out, M):
    """weights w on extra features; score = logit p_win + F w (value form for multiplier apps); objective = flat ROI of the top-k per day on PAST days."""
    cols = ["lb", "la", "lk", "lanc", "logm", "z20", "hr10", "cv", "min10", "mtr", "gap", "napps", "nb", "spr", "tot", "line", "und"]
    ncand = 200 if SMOKE else 1500
    for tag, K, pen in (("dk_top10", 10, 0.0), ("dk_top5", 5, 0.0), ("dk_top20", 20, 0.0), ("dk_top10_rob", 10, 1.0)):
        sc = np.full(len(D), np.nan)
        for a in APPS:
            P = D[(D.A == a)].sort_values(["d", "pw"], ascending=[True, False]).drop_duplicates(["d", "nk"])
            P = P[P.groupby("d").cumcount() < 80]
            days = sorted(P.d.unique())
            di = pd.Categorical(P.d, categories=days).codes
            pos = P.groupby("d").cumcount().values
            nd = len(days)
            Xf = F.loc[P.index, cols].values.astype(np.float32)
            mu, sd = Xf.mean(0), Xf.std(0) + 1e-6
            mu[:], sd[:] = F.loc[P.index[P.d < "2025-03-01"] if (P.d < "2025-03-01").any() else P.index[:len(P) // 3], cols].values.mean(0), \
                F.loc[P.index[P.d < "2025-03-01"] if (P.d < "2025-03-01").any() else P.index[:len(P) // 3], cols].values.std(0) + 1e-3
            X = np.zeros((nd, 80, len(cols)), np.float32)
            base = np.full((nd, 80), -1e9, np.float32)
            ret = np.zeros((nd, 80), np.float32)
            val = np.zeros((nd, 80), bool)
            X[di, pos] = (Xf - mu) / sd
            lv = lg(P.pw.values * P.m.values / P.c.values * .55) if a in ("UD", "SL", "FL") else P.lw.values
            base[di, pos] = lv
            ret[di, pos] = P.ret.values
            val[di, pos] = True
            rng = np.random.default_rng(17)

            def evaluate(W):
                """W nc x nf -> per-day sum and count of top-K returns, nc x nd."""
                S, C = np.empty((len(W), nd), np.float32), np.empty((len(W), nd), np.float32)
                for s0 in range(0, len(W), 100):
                    w = W[s0:s0 + 100]
                    z = base[None] + np.einsum("dlf,cf->cdl", X, w, optimize=True)
                    z = np.where(val[None], z, -1e9)
                    top = np.argpartition(-z, K - 1, axis=2)[:, :, :K]
                    ok = np.take_along_axis(np.broadcast_to(val, z.shape), top, 2)
                    r = np.take_along_axis(np.broadcast_to(ret, z.shape), top, 2)
                    S[s0:s0 + 100] = (r * ok).sum(2)
                    C[s0:s0 + 100] = ok.sum(2)
                return S, C
            W = (rng.standard_normal((ncand, len(cols))) * rng.choice([.03, .08, .2], (ncand, 1)) * (rng.random((ncand, len(cols))) < .5)).astype(np.float32)
            W[0] = 0
            S, C = evaluate(W)
            months = sorted({d[:7] for d in days})
            mo = np.array([d[:7] for d in days])
            season = np.array([0 if d < "2025-07-01" else (1 if d < "2026-07-01" else 2) for d in days])
            for m in months:
                tr = mo < m
                if tr.sum() < 30:
                    continue
                wt = np.where(season[tr] == season[tr].max(), 2.0, 1.0)

                def obj(S_, C_):
                    o = (S_[:, tr] * wt).sum(1) / np.maximum((C_[:, tr] * wt).sum(1), 1)
                    if pen:
                        parts = np.array_split(np.flatnonzero(tr), 4)
                        o = o - pen * np.std(np.vstack([S_[:, p].sum(1) / np.maximum(C_[:, p].sum(1), 1) for p in parts]), axis=0)
                    return o
                o = obj(S, C)
                best = np.argsort(-o)[:20]
                W2 = (W[best][rng.integers(0, 20, 300)] + rng.standard_normal((300, len(cols))) * .03).astype(np.float32)
                S2, C2 = evaluate(W2)
                o2 = obj(S2, C2)
                allw = np.vstack([W[best], W2])
                allo = np.concatenate([o[best], o2])
                wbar = allw[np.argsort(-allo)[:25]].mean(0)                 # average of the best 25 (less winner's curse)
                Q = D[(D.A == a) & (D.mon == m)]
                if len(Q):
                    lv = lg(Q.pw.values * Q.m.values / Q.c.values * .55) if a in ("UD", "SL", "FL") else Q.lw.values
                    z = lv + ((F.loc[Q.index, cols].values - mu) / sd) @ wbar
                    # store as a probability whose value form reproduces the ranking by z
                    p = sig(z)
                    sc[Q.index.values] = p / .55 / (Q.m.values / Q.c.values) if a in ("UD", "SL", "FL") else p
                if m in (months[len(months) // 2], months[-1]):
                    out.append(("dk_w", dict(tag=tag, app=a, month=m, w={c: round(float(v), 3) for c, v in zip(cols, wbar) if abs(v) > .02}, train_roi=round(float(allo.max()) * 100, 1))))
            log("topk", tag, a)
        M[tag] = sc


# ------------------------------------------------------------------ slips
def slips(D, M, res, slate, out):
    """all structures for the base and for the dev-chosen variants (chosen at leg level, top 10) per app x side set."""
    C = FV.breakevens()
    FV.lib()
    chosen = {}
    legrows = {(r["app"], r["sides"], r["model"]): r for k, r in out if k == "leg" and r["N"] == 10}
    for a, (app, cls) in APPS.items():
        for sides in ("U", "UO"):
            rows = [r for (x, s, m), r in legrows.items() if x == a and s == sides]
            key = "d_dev" if a in ("PP", "UD", "BE") else "d_h1"
            need = legrows[(a, sides, "base")].get(key[2:], [0])[0]
            rows = [r for r in rows if key in r and r[key[2:]][0] >= .6 * need and r["model"] not in ("base", "vx_random")]
            if not rows:
                continue
            c1 = max(rows, key=lambda r: r[key][0])["model"]
            k2 = "d_val" if a in ("PP", "UD", "BE") else key
            c2 = max(rows, key=lambda r: min(r[key][0], r.get(k2, [-99])[0]))["model"]          # best by the worse of dev and val
            chosen[(a, sides)] = list(dict.fromkeys(["base", c1, c2, "vx_random"]))
    out.append(("chosen", {f"{a}_{s}": v for (a, s), v in chosen.items()}))
    G = 10 if SMOKE else 40
    for (a, sides), names in chosen.items():
        app, cls = APPS[a]
        P = D[(D.A == a) & D.side.isin(list(sides)) & (D.d >= "2024-12-01")]
        for nm in names:
            v = M[nm][P.index.values] * (1 if rawkey(nm) else P.m.values / P.c.values)
            T = P.assign(rid=np.arange(len(P)))
            days = sorted(P.d.unique())
            pool = FV.make_pool(T, v, days, slate)
            if not len(pool["rows"]):
                continue
            code, mm, less = FV.arrays(T)
            for st, k in FV.STRUCTS[app]:
                if app == "betr" and k > 4:
                    continue
                g, d, legs = FV.build(pool, 10, k, 1, G, 0)
                if not len(g):
                    continue
                ret = FV.pay(app, st, code[legs], mm[legs], less[legs])
                nd = len(days)
                stake = FV.STAKE[app]
                ix = g.astype(np.int64) * nd + d
                da = np.array(days)
                variants = [("", ret)]
                if app == "underdog" and st == "std" and k == 2:        # as paid then: 3x before 2026-02-20
                    pd_ = (da < FV.UD35)[d]
                    variants.append(("_paid", np.where(pd_ & (ret > 1 + 1e-9), np.floor(ret * 3.0 / 3.5 * 100 + .5) / 100, ret)))
                for tag, rv in variants:
                    N_ = np.bincount(ix, stake * (rv - 1), G * nd).reshape(G, nd)
                    S_ = np.bincount(ix, minlength=G * nd).reshape(G, nd) * stake
                    W_ = np.bincount(ix, (rv > 1 + 1e-9).astype(float), G * nd).reshape(G, nd)
                    row = dict(app=a, sides=sides, model=nm, st=f"{st}{k}{tag}")
                    NS_, SS_ = N_.mean(0), S_.mean(0)
                    for pn, lo, hi in PERIODS:
                        ok = (da >= lo) & (da <= hi) & (SS_ > 0)
                        if ok.sum() < 5:
                            continue
                        r = dict(days=int(ok.sum()), spd=round(float(SS_[ok].mean() / stake), 2), roi=round(float(NS_[ok].sum() / SS_[ok].sum()) * 100, 1),
                                 ci=dayboot(None, NS_[ok], SS_[ok]))
                        if pn in ("26-27", "26a", "26b", "pooled", "24-25", "25-26"):
                            eq = np.cumsum(N_[:, ok], 1)
                            dds = (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1)
                            r["dd"] = round(float(np.median(dds)), 0)
                            r["dd95"] = round(float(np.quantile(dds, .95)), 0)
                            lr = [np.sort(FV.runs(N_[i, ok][S_[i, ok] > 0] < 0))[::-1] for i in range(G)]
                            r["run"] = float(np.median([x[0] for x in lr]))
                            r["run2"] = float(np.median([x[1] if len(x) > 1 else 0 for x in lr]))
                            r["drought"] = float(np.median([FV.runs(W_[i, ok][S_[i, ok] > 0] == 0).max() for i in range(G)]))
                            r["losepct"] = round(float((N_[:, ok][S_[:, ok] > 0] < 0).mean()) * 100)
                        row[pn] = r
                    out.append(("slip", row))
        log("slips", a, sides)


def day_abstain(D, M, res, out):
    """skip days where fewer than n of the top 10 clear p*m/c > 1+t (base and two learners)."""
    global NVAR
    for (a, sides, N), sel in res.items():
        if N != 10:
            continue
        for nm in ("base", "st_full_as", "gb_off_as", "un_dis_lcb1", "rc_platt500"):
            ix = sel.get(nm)
            if ix is None or not len(ix):
                continue
            t = D.loc[ix, ["d", "ret", "m", "c"]].assign(ev=M[nm][ix] * D.m.values[ix] / D.c.values[ix])
            for th in (0.0, .03, .06, .10):
                cnt = t.assign(g=(t.ev > 1 + th)).groupby("d").g.sum()
                for n in (1, 3, 5, 10):
                    NVAR += 1
                    keep = cnt.index[cnt >= n]
                    row = dict(app=a, sides=sides, model=nm, th=th, need=n)
                    for pn, lo, hi in PERIODS:
                        u = t[(t.d >= lo) & (t.d <= hi)]
                        if not len(u):
                            continue
                        k_ = u[u.d.isin(keep)]
                        row[pn] = [int(k_.d.nunique()), int(u.d.nunique()), round(float(k_.ret.mean()) * 100, 1) if len(k_) else None, round(float(u.ret.mean()) * 100, 1)]
                    out.append(("abstain", row))


# ------------------------------------------------------------------ batch 2: multiplier exponent / caps / floors / walk-forward choice vs the elected rankers
def b2_run(D, slate, pub, out, nperm=200, G=20):
    D["mon"] = D.d.str[:7]
    pw, m, c = D.pw.values.astype(float), D.m.values.astype(float), D.c.values.astype(float)
    pb = np.where(np.isfinite(D.p_base.values.astype(float)), D.p_base.values.astype(float), pw)
    r = m / c
    S = {}
    grid = [(w, al) for w in (0, .25, .5, .75, 1) for al in (0, .25, .5, .75, 1, 1.5)]
    for w, al in grid:
        S[f"g_w{w}_a{al}"] = ((1 - w) * pw + w * pb) * r ** al
    for w in (0, .5):
        v = ((1 - w) * pw + w * pb) * r
        for cap in (1.75, 2.0, 2.5):
            S[f"cap{cap}_w{w}"] = np.where(m <= cap, v, np.nan)
        for fl in (.45, .5, .55):
            S[f"floor{fl}_w{w}"] = np.where(pw >= fl, v, np.nan)
    for nm, col in (("anc", "anc"), ("mkt", "pk")):
        q = D[col].values.astype(float)
        S["blend_" + nm] = (pw + np.where(np.isfinite(q), q, pw)) / 2 * r
    S["base"] = S.pop("g_w0_a1")
    S["random"] = np.random.default_rng(5).random(len(D))
    key = D[["d", "nk", "prop", "line", "side"]].assign(l2=lambda t: t.line.astype(float).round(2), i=np.arange(len(D)), A=D.A.values)
    res = {}
    for a in ("UD", "SL", "FL"):
        app = APPS[a][0]
        for sides in ("U", "UO"):
            P = D[(D.A == a) & D.side.isin(list(sides))]
            if not len(P):
                continue
            pubv = np.full(len(D), np.nan)
            pp = pub[pub.app == app]
            if len(pp):
                j = key[(key.A == a) & key.side.isin(list(sides))].merge(pp.assign(l2=pp.line.astype(float).round(2))[["d", "name_key", "prop", "l2", "side", "rk"]],
                                                                         left_on=["d", "nk", "prop", "l2", "side"], right_on=["d", "name_key", "prop", "l2", "side"])
                pubv[j.i.values] = 1000 - j.rk.values
                P = P[P.d.isin(set(D.d.values[j.i.values]))]                    # common days with the published list
            days = sorted(P.d.unique())
            if len(days) < 10:
                continue
            V = {k: v for k, v in S.items()}
            if len(pp):
                V["pub"] = pubv
            names = list(V)
            sel = {N: {k: picks(P, V[k][P.index.values], N) for k in names} for N in (5, 10)}
            # walk-forward by day: the grid cell with the best past top-10 ROI, and the average exponent / weight of the five best
            gn = ["base" if (w, al) == (0, 1) else f"g_w{w}_a{al}" for w, al in grid]
            tot = np.zeros((len(gn), len(days))); cnt = np.zeros((len(gn), len(days)))
            di = pd.Series(np.arange(len(days)), index=days)
            for g_, k in enumerate(gn):
                ix = sel[10][k]
                np.add.at(tot[g_], di[D.d.values[ix]].values, D.ret.values[ix]); np.add.at(cnt[g_], di[D.d.values[ix]].values, 1)
            wf1, wf5 = np.full(len(D), np.nan), np.full(len(D), np.nan)
            pdv = D.d.values[P.index.values]
            for t in range(14, len(days)):
                roi = tot[:, :t].sum(1) / np.maximum(cnt[:, :t].sum(1), 1)
                o = np.argsort(-roi, kind="stable")
                ix = P.index.values[pdv == days[t]]
                wf1[ix] = S[gn[o[0]]][ix]
                w5, a5 = np.mean([grid[i][0] for i in o[:5]]), np.mean([grid[i][1] for i in o[:5]])
                wf5[ix] = ((1 - w5) * pw[ix] + w5 * pb[ix]) * r[ix] ** a5
                if t in (14, len(days) - 1):
                    out.append(("b2_wf", dict(app=a, sides=sides, day=days[t], best=gn[o[0]], w5=round(float(w5), 2), a5=round(float(a5), 2))))
            V["wf_day"], V["wf_avg"] = wf1, wf5
            for N in (5, 10):
                for k in ("wf_day", "wf_avg"):
                    sel[N][k] = picks(P, V[k][P.index.values], N)
                for k, ix in sel[N].items():
                    t = D.loc[ix, ["d", "ret", "y"]]
                    row = dict(app=a, sides=sides, N=N, model=k, mult=round(float(m[ix].mean()), 3) if len(ix) else None)
                    for pn, lo, hi in PERIODS:
                        u = t[(t.d >= lo) & (t.d <= hi)]
                        if len(u):
                            g = u.groupby("d").ret.agg(["sum", "size"])
                            row[pn] = [len(u), len(g), round(float(u.ret.mean()) * 100, 1), round(float(u.y.mean()) * 100, 1)] + dayboot(None, g["sum"].values, g["size"].values)
                            for ref in ("base", "pub"):
                                if ref in sel[N] and k != ref:
                                    z = paired(D, ix, sel[N][ref], lo, hi)
                                    if z:
                                        row[f"vs{ref}_{pn}"] = z
                    out.append(("b2_leg", row))
                res[(a, sides, N)] = dict(sel[N])
            T = P.assign(rid=np.arange(len(P)))
            code, mm, less = FV.arrays(T)
            structs = [("std", 2), ("flex", 4)] if a == "UD" else [("max", 2), ("max", 3)]
            da = np.array(days)
            for k_, v in V.items():
                vv = v[P.index.values]
                pool = FV.make_pool(T, vv, days, slate)
                if not len(pool["rows"]):
                    continue
                for st, k in structs:
                    g, d, legs = FV.build(pool, 10, k, 1, G, 0)
                    if not len(g):
                        continue
                    ret = FV.pay(app, st, code[legs], mm[legs], less[legs])
                    nd, stake = len(days), FV.STAKE[app]
                    ix = g.astype(np.int64) * nd + d
                    N_ = np.bincount(ix, stake * (ret - 1), G * nd).reshape(G, nd)
                    S_ = np.bincount(ix, minlength=G * nd).reshape(G, nd) * stake
                    W_ = np.bincount(ix, (ret > 1 + 1e-9).astype(float), G * nd).reshape(G, nd)
                    row = dict(app=a, sides=sides, model=k_, st=f"{st}{k}")
                    for pn, lo, hi in PERIODS:
                        ok = (da >= lo) & (da <= hi) & (S_.mean(0) > 0)
                        if ok.sum() < 5:
                            continue
                        eq = np.cumsum(N_[:, ok], 1)
                        dds = (np.maximum.accumulate(np.maximum(eq, 0), 1) - eq).max(1)
                        lr = [np.sort(FV.runs(N_[i, ok][S_[i, ok] > 0] < 0))[::-1] for i in range(G)]
                        row[pn] = dict(days=int(ok.sum()), spd=round(float(S_[:, ok].mean() / stake), 2), roi=round(float(N_[:, ok].sum() / S_[:, ok].sum()) * 100, 1),
                                       ci=dayboot(None, N_.mean(0)[ok], S_.mean(0)[ok]), dd=round(float(np.median(dds))), dd95=round(float(np.quantile(dds, .95))),
                                       run=float(np.median([x[0] for x in lr])), run2=float(np.median([x[1] if len(x) > 1 else 0 for x in lr])),
                                       drought=float(np.median([FV.runs(W_[i, ok][S_[i, ok] > 0] == 0).max() for i in range(G)])),
                                       losepct=round(float((N_[:, ok][S_[:, ok] > 0] < 0).mean()) * 100))
                    out.append(("b2_slip", row))
            log("batch2", a, sides, len(days))
    for ref in ("base", "pub"):
        rr = {k: {("base" if n == ref else ("was_base" if n == "base" else n)): ix for n, ix in s.items() if n != "random"} for k, s in res.items() if ref in s}
        tmp = []
        null_test(D, rr, tmp, nperm)
        out += [("b2_null_" + ref, v) for _, v in tmp]


def save(out, name):
    import research_x2_final as Fin
    c = Fin.conn()
    tb = NS + name
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {tb}")
        cur.execute(f"CREATE TABLE {tb} (section text, data jsonb)")
        with cur.copy(f"COPY {tb} (section, data) FROM STDIN") as cp:
            for s, d in out:
                cp.write_row((s, json.dumps(d, default=float).replace("NaN", "null")))
    log("saved", tb, len(out))


def batch2():
    import research_x2_final as Fin
    FV.lib()
    orig = pd.period_range
    pd.period_range = lambda a, b, freq=None: orig("2026-10", b, freq=freq)      # real multipliers exist from 2026-27 only
    L, slate, disc = load()
    pd.period_range = orig
    D, _ = features(L, slate, disc)
    c = Fin.conn()
    pub = Fin.q(c, f"SELECT d, app, name_key, prop, line, side::text side, rk FROM {NS}x2_fs_picks WHERE variant='A_pub' AND app IN ('sleeper','fliff')")
    pub["d"] = pub.d.astype(str).str[:10]
    out = []
    b2_run(D, slate, pub, out)
    save(out, "x2_meta9_b2")


def main():
    if os.environ.get("BATCH2") == "1":
        return batch2()
    FV.lib()
    FV.check_settlement(200)
    L, slate, disc = load()
    D, F = features(L, slate, disc)
    del L
    log("model frame", len(D), D.A.value_counts().to_dict(), "features", F.shape[1])
    out = [("meta", dict(rows=len(D), by_app=D.A.value_counts().to_dict(), features=list(F.columns), end=END, move_rows=int(np.isfinite(D.move).sum()),
                        cover={k: int(np.isfinite(D[k]).sum()) for k in ("pw", "p_base", "pa", "pk", "anc")}))]
    M, months = run_models(D, F)
    out.append(("movepred", mv_stats(D)))
    M = add_ensembles(D, M)
    topk_search(D, F, out, M)
    # probability quality
    for nm, s in M.items():
        ok = np.isfinite(s) & np.isfinite(D.y.values)
        if nm.startswith("dk_") or nm.startswith("en_rank") or nm.startswith("vx_") or nm.startswith("un_") or nm.startswith("clv") or nm.startswith("val_"):
            continue
        for pn, lo, hi in [("dev", "2024-12-01", "2026-01-31"), ("val", "2026-02-01", "2026-06-30"), ("26-27", "2026-07-01", "2027-06-30")]:
            u = ok & (D.d >= lo).values & (D.d <= hi).values
            if u.sum() < 1000:
                continue
            p = np.clip(s[u], .01, .99)
            b = np.clip(D.pw.values[u], .01, .99)
            y = D.y.values[u]
            ll = lambda q: -(y * np.log(q) + (1 - y) * np.log(1 - q))
            out.append(("ll", dict(model=nm, period=pn, n=int(u.sum()), gain_vs_pw_1e4=round(float((ll(b) - ll(p)).mean()) * 1e4, 1))))
    res = leg_eval(D, M, out)
    null_test(D, res, out)
    day_abstain(D, M, res, out)
    slips(D, M, res, slate, out)
    out.append(("count", dict(leg_cells=NVAR, models=len(M), model_names=list(M))))
    import research_x2_final as Fin
    c = Fin.conn()
    tb = NS + ("x2_meta9_smoke" if SMOKE else "x2_meta9_out")
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {tb}")
        cur.execute(f"CREATE TABLE {tb} (section text, data jsonb)")
        with cur.copy(f"COPY {tb} (section, data) FROM STDIN") as cp:
            for s, d in out:
                items = d if isinstance(d, list) else [d]
                for it in items:
                    cp.write_row((s, json.dumps(it, default=float).replace("NaN", "null")))
        cur.execute(f"SELECT count(*), pg_total_relation_size('{tb}')/1048576 FROM {tb}")
        log("saved", cur.fetchone())


if __name__ == "__main__":
    main()
