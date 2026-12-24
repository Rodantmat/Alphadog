#!/usr/bin/env python3
"""X2 APPS3: Underdog / Sleeper / Fliff (pick'em) / Fliff sportsbook. Price-aware probability -> EV against each leg's own price.
Research only. Reads x2_legs, x2_base2*, x2_final_out (stored monthly params of the final HP). Writes only nba_research.x2_apps3_out.
env STAGE=dev   : data up to 2026-11-30 only (development + older Underdog seasons). Drops and rewrites x2_apps3_out.
env STAGE=final : adds 2026-12-01.. ; evaluates ONLY the rules frozen in RULES below; appends."""
import os, sys, json, time, math
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_final as F
import research_x2_pricing as PR
from scipy.special import expit

OUT = "nba_research.x2_apps3_out"
STAGE = os.environ.get("STAGE", "dev")
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

APPS = ["underdog", "sleeper", "fliff", "fliff_sb"]
DEV0, DEV1, FIN0, FIN1 = "2026-10-27", "2026-11-30", "2026-12-01", "2026-12-23"
HALF = "2026-11-13"
UD_BE = 6.5 ** (-1 / 3)
NS = [3, 5, 10, 15, 20, 30]
STAKE = {"underdog": 2., "sleeper": 5., "fliff": 10., "fliff_sb": 10.}
FAMSEL = ["all", "points", "rebounds", "assists", "threes", "combo", "defense", "period", "fantasy", "other",
          "points_q1", "rebounds_q1", "assists_q1", "points_h1"]

# frozen after the dev run, before the final run.  dict(id, app, side O/U/OU, fam, bucket all/low/mid/high, ranker, n)
RULES = [dict(id=i, app=a, ranker=r, side=s, fam=f, bucket=b, n=n) for i, a, r, s, f, b, n in [
    ('U1', 'underdog', 'ev', 'U', 'all', 'all', 10),
    ('U2', 'underdog', 'ev', 'OU', 'all', 'all', 10),
    ('U3', 'underdog', 'ev', 'OU', 'rebounds', 'all', 5),
    ('U4', 'underdog', 'evbase', 'OU', 'defense', 'mid', 5),
    ('U5', 'underdog', 'hp', 'U', 'rebounds', 'mid', 5),
    ('U6', 'underdog', 'hp', 'OU', 'period', 'mid', 5),
    ('S1', 'sleeper', 'ev', 'OU', 'all', 'all', 10),
    ('S2', 'sleeper', 'evbase', 'U', 'defense', 'all', 10),
    ('S3', 'sleeper', 'mkt_price', 'U', 'period', 'low', 5),
    ('S4', 'sleeper', 'evhp', 'OU', 'all', 'all', 10),
    ('S5', 'sleeper', 'ev', 'U', 'fantasy', 'mid', 5),
    ('S6', 'sleeper', 'evpos', 'U', 'all', 'all', 10),
    ('F1', 'fliff', 'ev', 'OU', 'all', 'all', 10),
    ('F2', 'fliff', 'ev', 'U', 'rebounds', 'mid', 10),
    ('F3', 'fliff', 'evpos', 'U', 'defense', 'all', 10),
    ('F4', 'fliff', 'evbase', 'U', 'defense', 'all', 30),
    ('F5', 'fliff', 'hp', 'O', 'threes', 'high', 5),
    ('B1', 'fliff_sb', 'ev', 'OU', 'all', 'all', 10),
    ('B2', 'fliff_sb', 'ev', 'U', 'period', 'low', 5),
    ('B3', 'fliff_sb', 'hp', 'U', 'all', 'low', 10),
    ('B4', 'fliff_sb', 'hp', 'U', 'defense', 'low', 5),
    ('B5', 'fliff_sb', 'evbase', 'O', 'assists', 'high', 5),
    ('B6', 'fliff_sb', 'mkt_price', 'O', 'threes', 'high', 5),
]]

OUTROWS = []
def emit(section, rows):
    for r in rows:
        r = {k: (None if isinstance(v, (float, np.floating)) and not np.isfinite(v) else
                 (float(v) if isinstance(v, np.floating) else int(v) if isinstance(v, np.integer) else v)) for k, v in r.items()}
        r["stage"] = STAGE
        OUTROWS.append((section, len(OUTROWS), json.dumps(r, default=str)))

COLS = F.LEGCOLS + ", won, void, team, game_id"
def load(c, lo, hi, PHID, PARAMS, keep_apps):
    """build features + final HP (stored walk-forward params of the leg's month) for one date range; keep only keep_apps."""
    where = f"game_date BETWEEN '{lo}' AND '{hi}'"
    B = F.load_base(c, where)
    raw = F.q(c, f"SELECT {COLS} FROM {F.LEGS} WHERE {where} AND playable AND line_type<>'promo'")
    raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
    log("legs", lo, hi, len(raw))
    L = F.build(raw, B, PHID); del raw
    L = L[L.app.isin(keep_apps)].reset_index(drop=True)
    hp = np.full(len(L), np.nan)
    months = L.d.str[:7].values
    for m in sorted(set(months)):
        keys = [k for k in PARAMS if k <= m]
        if not keys: continue
        P = PARAMS[max(keys)]
        ix = np.flatnonzero(months == m); S = L.iloc[ix]
        h, _, _ = F.final_of(S, F.deser(P["c"]), F.deser(P["r"]), P["design"])
        hp[ix] = h
    o = (L.side == "O").values
    pc = L.p_core.values.astype(float)
    mk = L.p_mkt.values.astype(float)
    mult = L["mult"].values.astype(float)
    app = L.app.values
    q = np.where(app == "underdog", UD_BE / mult, 1 / mult)
    K = pd.DataFrame({
        "d": L.d.values, "app": app, "nk": L.nk.values, "prop": L["prop"].values, "bp": L.bp.values, "line": L.line.values.astype(np.float32),
        "side": L.side.values, "ltype": L.ltype.values, "mult": mult, "src": L.mult_src.values, "team": L.team.values, "game": L.game_id.values,
        "won": L.won.values.astype(float), "void": L["void"].astype(str).isin(["t", "True", "true"]).values,
        "hp": hp, "base": np.where(o, pc, 1 - pc), "mk": mk, "q": np.clip(q, .01, .98),
        "fam": np.array(F.FAMS)[L.fam_i.values]})
    K = K[np.isfinite(K["mult"]) & (K["mult"] > 0) & (np.isfinite(K["won"]) | K["void"])].reset_index(drop=True)
    K.loc[K["void"], "won"] = np.nan
    return K

# ---------------------------------------------------------------- price-aware recalibration (weekly, earlier dates only)
def lg(p): p = np.clip(p, .005, .995); return np.log(p / (1 - p))
def feats(K, v):
    n = len(K); one = np.ones(n)
    xq = lg(K["q"].values); o = (K.side == "O").values.astype(float)
    hp = np.where(np.isfinite(K["hp"].values), K["hp"].values, K["q"].values)
    xh = lg(hp)
    base = np.where(np.isfinite(K["base"].values), lg(np.nan_to_num(K["base"].values, nan=.5)) - xh, 0.)
    mkp = np.isfinite(K["mk"].values).astype(float)
    mkd = np.where(mkp > 0, lg(np.nan_to_num(K["mk"].values, nan=.5)) - xh, 0.)
    hinge = np.maximum(0, -xq - 1.0); short = np.maximum(0, xq - 0.4)
    if v == "r1":        # HP + baseline + market + own price + side
        X = [one, xh, base, mkd, mkp, xq - xh, hinge, short, o, o * xq]; pri = [0, 1, 0, 0, 0, 0, 0, 0, 0, 0]
    elif v == "r2":      # own price only
        X = [one, xq, hinge, short, o, o * xq]; pri = [0, 1, 0, 0, 0, 0]
    else:                # r3: market + own price (no baseline, no HP)
        X = [one, xq, np.where(mkp > 0, lg(np.nan_to_num(K["mk"].values, nan=.5)) - xq, 0.), mkp, hinge, short, o, o * xq]; pri = [0, 1, 0, 0, 0, 0, 0, 0]
    return np.column_stack(X), np.array(pri, dtype=float)

def recal(K, v, extra=None, lam=30.):
    """K = 2026-27 legs. extra = older-season legs added to every training set. returns P(side wins)."""
    out = np.full(len(K), np.nan)
    wk = (pd.to_datetime(K["d"]) - pd.to_timedelta(pd.to_datetime(K["d"]).dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d").values
    for app in K.app.unique():
        ia = np.flatnonzero((K.app == app).values)
        S = K.iloc[ia]
        E = None if extra is None else extra[extra.app == app]
        T = S if E is None or not len(E) else pd.concat([E, S], ignore_index=True)
        X, pri = feats(T, v); y = T["won"].values.astype(float); d = T["d"].values.astype(str); g = np.isfinite(y)
        XS, _ = feats(S, v); warm = None
        for w in sorted(set(wk[ia])):
            tr = np.flatnonzero((d < w) & g); te = np.flatnonzero(wk[ia] == w)
            if len(tr) < 2000: continue
            warm = F.newton(X[tr], y[tr], np.ones(len(tr)), pri, lam, warm)
            out[ia[te]] = expit(XS[te] @ warm)
    return out

# ---------------------------------------------------------------- selection
def payout_mult(K):    # flat payout of one leg at its real price (UD: at the 3-pick per-leg break-even)
    return np.where(K["app"].values == "underdog", K["mult"].values / UD_BE, K["mult"].values)

def prep(K, edges):
    K["pm"] = payout_mult(K)
    K["ret"] = np.where(np.isfinite(K["won"]), np.nan_to_num(K["won"]) * K["pm"] - 1, np.nan)
    K["pbin"] = 0; K["bucket"] = "mid"
    for app, E in edges.items():
        s = (K["app"] == app).values
        K.loc[s, "pbin"] = np.searchsorted(E["dec"], K["mult"].values[s], side="left")
        K.loc[s, "bucket"] = np.where(K["mult"].values[s] <= E["t"][0], "low", np.where(K["mult"].values[s] <= E["t"][1], "mid", "high"))
    g = K.groupby(["app", "d", "side", "pbin"], observed=True)["ret"]
    K["c_m"] = g.transform("mean"); K["c_v"] = g.transform("var").fillna(0)
    return K

def price_edges(D):
    E = {}
    for app in APPS:
        m = D[D["app"] == app]["mult"].values
        if not len(m): continue
        E[app] = dict(dec=sorted(set(np.round(np.quantile(m, np.arange(.1, 1, .1)), 3).tolist())),
                      t=np.round(np.quantile(m, [1 / 3, 2 / 3]), 3).tolist())
    return E

RANKERS = {"ev": ("p_r1", None), "evpos": ("p_r1", 0.0), "evhp": ("hp", None), "evbase": ("base", None),
           "price": ("p_r2", None), "mkt_price": ("p_r3", None), "hp": ("hp", "prob")}

def add_scores(K):
    for r, (col, mode) in RANKERS.items():
        p = K[col].values.astype(float)
        K["s_" + r] = p if mode == "prob" else p * K["pm"].values - 1
    return K

def cell_mask(K, side, fam, bucket):
    m = np.ones(len(K), bool)
    if side != "OU": m &= (K["side"] == side).values
    if fam != "all":
        m &= ((K["bp"] == fam).values if fam.endswith(("_q1", "_h1")) else (K["fam"] == fam).values)
    if bucket != "all": m &= (K["bucket"] == bucket).values
    return m

def ordered(A, ranker):
    col = "s_" + ranker
    S = A[np.isfinite(A[col])]
    if ranker == "evpos": S = S[S[col] > 0]
    return S.sort_values(["d", col, "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")

def stats(T, pool_m):
    """T = selected legs (voids carried); flat ROI on graded ones, day-clustered SE, two controls."""
    G = T[np.isfinite(T["ret"])]
    n = len(G)
    if n == 0: return None
    day = pd.factorize(G["d"])[0]
    roi, se = F.day_se(G["ret"].values.astype(float), day)
    ctrl = float(G["c_m"].mean()); cse = float(math.sqrt(G["c_v"].sum()) / n)
    r = dict(n=n, days=int(day.max() + 1), per_day=round(len(T) / max(T["d"].nunique(), 1), 2), void=round(1 - n / len(T), 3),
             hit=round(float(G["won"].mean()), 4), mult=round(float(G["mult"].mean()), 3), roi=round(float(roi), 4), se=round(float(se), 4),
             lo=round(float(roi - 1.96 * se), 4), hi=round(float(roi + 1.96 * se), 4), ctrl_price=round(ctrl, 4),
             z_price=round(float((roi - ctrl) / cse), 2) if cse > 0 else None,
             ctrl_cell=round(float(pool_m.reindex(G["d"].values).mean()), 4) if pool_m is not None else None)
    a, b = G[G["d"] < HALF], G[G["d"] >= HALF]
    r["roi_h1"] = round(float(a["ret"].mean()), 4) if len(a) else None
    r["roi_h2"] = round(float(b["ret"].mean()), 4) if len(b) else None
    return r

def matrix(D):
    rows = []
    for app in APPS:
        A = D[D["app"] == app].reset_index(drop=True)
        if not len(A): continue
        for rk in RANKERS:
            O = ordered(A, rk)
            for side in ("O", "U", "OU"):
                for fam in FAMSEL:
                    for bk in ("all", "low", "mid", "high"):
                        m = cell_mask(O, side, fam, bk)
                        if m.sum() < 60: continue
                        S = O[m].drop_duplicates(["d", "nk"])
                        r_in = S.groupby("d", sort=False).cumcount().values
                        pool = A[cell_mask(A, side, fam, bk)].groupby("d")["ret"].mean()
                        for N in NS:
                            st = stats(S[r_in < N], pool)
                            if st and st["n"] >= 60 and st["days"] >= 15:
                                rows.append(dict(app=app, ranker=rk, side=side, fam=fam, bucket=bk, top=N, **st))
        log("matrix", app, len(rows))
    return rows

def calib(D, label):
    rows = []
    for (app, side, pb), S in D[np.isfinite(D["won"])].groupby(["app", "side", "pbin"], observed=True):
        if len(S) < 100: continue
        r = dict(period=label, app=app, side=side, pbin=int(pb), n=len(S), mult_lo=float(S["mult"].min()), mult_hi=float(S["mult"].max()),
                 hit=round(float(S["won"].mean()), 4), roi=round(float(S["ret"].mean()), 4), q=round(float(S["q"].mean()), 4))
        for col in ("base", "hp", "p_r1", "p_r2", "p_r3"):
            z = S[np.isfinite(S[col])]
            r[col] = round(float(z[col].mean()), 4) if len(z) else None
            r["gap_" + col] = round(float(z[col].mean() - z["won"].mean()), 4) if len(z) else None
        for sc, col in (("s_ev", "p_r1"), ("s_evhp", "hp")):
            z = S[S[sc] > 0]
            r["n_pos_" + sc[2:]] = len(z); r["roi_pos_" + sc[2:]] = round(float(z["ret"].mean()), 4) if len(z) else None
            r["gap_pos_" + sc[2:]] = round(float(z[col].mean() - z["won"].mean()), 4) if len(z) else None
        rows.append(r)
    return rows

def logloss_tab(D, cols, label):
    rows = []
    for app, S in D[np.isfinite(D["won"])].groupby("app"):
        ok = np.ones(len(S), bool)
        for col in cols: ok &= np.isfinite(S[col].values)
        S = S[ok]
        if not len(S): continue
        r = dict(period=label, app=app, n=len(S))
        for col in cols:
            r["ll_" + col] = round(float(F.ll(S[col].values.astype(float), S["won"].values).mean()), 5)
        rows.append(r)
    return rows

# ---------------------------------------------------------------- slips with real outcomes
def leg_dicts(rows):
    return [{"mult": float(r.mult), "side": "over" if r.side == "O" else "under", "game_id": r.game if isinstance(r.game, str) else None,
             "team": r.team if isinstance(r.team, str) else None, "player": r.nk, "line_type": "standard"} for r in rows]

def build_slips(pool, k, max_slips):
    """pool = one day's legs in rank order, one per player. greedy: each slip takes the best unused legs with distinct games."""
    rows = list(pool.itertuples()); used = set(); slips = []
    while len(slips) < max_slips:
        cur, games = [], set()
        for i, r in enumerate(rows):
            if i in used: continue
            gm = r.game if isinstance(r.game, str) else (r.team if isinstance(r.team, str) else r.nk)
            if gm in games: continue
            cur.append(i); games.add(gm)
            if len(cur) == k: break
        if len(cur) < k: break
        used.update(cur); slips.append([rows[i] for i in cur])
    return slips

def structures(app, k):
    if app.startswith("fliff"): return [("max", "max")]
    if app == "underdog": return [("standard", "standard")] if k == 2 else [("flex", "flex"), ("standard", "standard")]
    return [("max", "max")] if k == 2 else [("max", "max"), ("flex", "flex_unconfirmed")]

def slip_sim(app, S, days, rule_id, period):
    """S = rule's ranked legs (one per player a day) for the period."""
    rows = []; papp = "fliff" if app == "fliff_sb" else app; stake = STAKE[app]
    by = {d: g for d, g in S.groupby("d", sort=False)}
    for k in (2, 3, 4, 5, 6):
        for max_slips in (1, 3):
            built = {d: build_slips(by[d], k, max_slips) for d in days if d in by}
            for struct, name in structures(app, k):
                pnl_day, seq, win_day = [], [], []
                for d in days:
                    tot = 0.; n = 0; anyw = False
                    for sl in built.get(d, []):
                        legs = leg_dicts(sl)
                        res = ["void" if not np.isfinite(r.won) else ("hit" if r.won > .5 else "miss") for r in sl]
                        try:
                            m = PR.slip_payout(papp, struct, legs, res, mode="conservative")
                        except ValueError:
                            continue
                        tot += stake * (m - 1); n += 1; seq.append(m); anyw |= m > 1
                    if n: pnl_day.append(tot); win_day.append(anyw)
                if not seq: continue
                p = np.array(pnl_day); eq = np.concatenate([[0], p.cumsum()])
                def longest(flags):
                    b = c = 0
                    for f in flags:
                        c = c + 1 if f else 0; b = max(b, c)
                    return b
                ns = len(seq); m = np.array(seq); roi = float((m - 1).mean())
                se = float(p.std(ddof=1) * math.sqrt(len(p)) / (ns * stake)) if len(p) > 1 else None
                rows.append(dict(rule=rule_id, app=app, period=period, k=k, structure=name, max_slips=max_slips, slips=ns, days=len(p),
                    per_day=round(ns / len(p), 2), roi=round(roi, 4), se=None if se is None else round(se, 4), pnl=round(float(p.sum()), 2),
                    cash_rate=round(float((m > 0).mean()), 4), win_rate=round(float((m > 1).mean()), 4), losing_days=int((p < 0).sum()),
                    lose_streak_days=longest(p < 0), drought_days=longest([not w for w in win_day]), drought_slips=longest(m <= 1),
                    max_dd=round(float((np.maximum.accumulate(eq) - eq).max()), 2)))
    return rows

def rule_eval(D, rule, period):
    A = D[D["app"] == rule["app"]].reset_index(drop=True)
    O = ordered(A, rule["ranker"])
    S = O[cell_mask(O, rule["side"], rule["fam"], rule["bucket"])].drop_duplicates(["d", "nk"])
    S = S[S.groupby("d", sort=False).cumcount().values < rule["n"]]
    pool = A[cell_mask(A, rule["side"], rule["fam"], rule["bucket"])].groupby("d")["ret"].mean()
    st = stats(S, pool)
    days = sorted(A["d"].unique())
    if st:
        # controls: random legs matched on app x day x side x price decile (simulation); day bootstrap of the rule's ROI
        rng = np.random.default_rng(11)
        groups = {k: v.values[np.isfinite(v.values)] for k, v in A.groupby(["d", "side", "pbin"])["ret"]}
        need = S[np.isfinite(S["ret"])].groupby(["d", "side", "pbin"]).size()
        sims = np.zeros(2000)
        for key, cnt in need.items():
            pl = groups[key]
            for i in range(2000): sims[i] += rng.choice(pl, size=cnt, replace=False).sum()
        sims /= need.sum()
        st.update(rand_mean=round(float(sims.mean()), 4), rand_p95=round(float(np.quantile(sims, .95)), 4),
                  p_vs_price=round(float((np.sum(sims >= st["roi"]) + 1) / 2001), 4))
        g = S[np.isfinite(S["ret"])].groupby("d")["ret"].agg(["sum", "size"])
        bi = rng.integers(0, len(g), (4000, len(g)))
        bs = g["sum"].values[bi].sum(1) / g["size"].values[bi].sum(1)
        st.update(boot_lo=round(float(np.quantile(bs, .025)), 4), boot_hi=round(float(np.quantile(bs, .975)), 4),
                  p_roi_le0=round(float((bs <= 0).mean()), 4), avg_p=round(float(S[RANKERS[rule["ranker"]][0]].mean()), 4))
    slips = slip_sim(rule["app"], S, days, rule["id"], period)
    return (None if st is None else dict(rule=rule["id"], period=period, top=rule["n"], **{k: rule[k] for k in ("app", "side", "fam", "bucket", "ranker")}, **st)), slips

# ----------------------------------------------------------------
def save(c, append):
    with c.cursor() as cur:
        if not append:
            cur.execute(f"DROP TABLE IF EXISTS {OUT}")
            cur.execute(f"CREATE TABLE {OUT} (section text, row_no int, data jsonb)")
        with cur.copy(f"COPY {OUT} FROM STDIN") as cp:
            for r in OUTROWS: cp.write_row(r)
        cur.execute(f"SELECT count(*), pg_total_relation_size('{OUT}')/1048576 FROM {OUT}"); log("saved rows, MB", cur.fetchone())
    OUTROWS.clear()

def main():
    import signal; signal.alarm(int(os.environ.get("MAX_MIN", "25")) * 60)
    c = F.conn()
    with c.cursor() as cur:
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'")
        PARAMS = {r[0]["month"]: r[0] for r in cur.fetchall()}
    PHID = PARAMS[max(PARAMS)]["phid"]
    log("params months", min(PARAMS), max(PARAMS))
    hi = DEV1 if STAGE == "dev" else FIN1
    D = load(c, "2026-10-20", hi, PHID, PARAMS, APPS)
    edges = price_edges(D[D["d"] <= DEV1])
    emit("edges", [dict(app=a, **v) for a, v in edges.items()])
    OLD = None
    if STAGE == "dev":
        parts = []
        for lo, h in (("2024-10-01", "2025-06-30"), ("2025-10-01", "2026-06-30")):
            parts.append(load(c, lo, h, PHID, PARAMS, ["underdog"]))
        OLD = pd.concat(parts, ignore_index=True)
    for v in ("r1", "r2", "r3"):
        D["p_" + v] = recal(D, v)
        log("recal", v)
    if STAGE == "dev":
        D["p_r1h"] = recal(D, "r1", extra=OLD)
        emit("logloss", logloss_tab(D[D["d"] >= "2026-11-02"], ["base", "hp", "p_r1", "p_r2", "p_r3", "p_r1h"], "dev_nov"))
        D = D.drop(columns=["p_r1h"])
    D = add_scores(prep(D, edges))
    E = D[(D["d"] >= DEV0) & (D["d"] <= DEV1)]
    if STAGE == "dev":
        emit("calib", calib(E, "dev"))
        emit("matrix", matrix(E))
        # ---- older Underdog seasons: comparability and calibration by price
        O = OLD.copy()
        for x in ("p_r1", "p_r2", "p_r3"): O[x] = np.nan
        O = add_scores(prep(O, edges))
        O["per"] = np.where(O["d"] < "2025-07-01", "2024-25", np.where(O["d"] <= "2026-01-31", "2025-26_dev", "2025-26_val"))
        comp = []
        for per, S in list(O.groupby("per")) + [("2026-27_dev", E[E["app"] == "underdog"])]:
            comp.append(dict(period=per, n=len(S), days=S["d"].nunique(), share_mult1=round(float((S["mult"] == 1).mean()), 3),
                share_default=round(float((S["src"] == "default").mean()), 3), share_below1=round(float((S["mult"] < .999).mean()), 3),
                share_2plus=round(float((S["mult"] >= 2).mean()), 3), q10=float(S["mult"].quantile(.1)), q50=float(S["mult"].median()),
                q90=float(S["mult"].quantile(.9))))
        emit("ud_comparability", comp)
        for per, S in O.groupby("per"):
            emit("calib", calib(S[S["src"] != "default"], per + "_nondefault"))
            emit("calib", calib(S[S["src"] == "default"], per + "_default"))
        save(c, False)
    else:
        Fn = D[(D["d"] >= FIN0) & (D["d"] <= FIN1)]
        emit("calib", calib(Fn, "final"))
        emit("logloss", logloss_tab(Fn, ["base", "hp", "p_r1", "p_r2", "p_r3"], "final"))
        for rule in RULES:
            for per, S in (("dev", E), ("final", Fn)):
                st, slips = rule_eval(S, rule, per)
                if st: emit("rule", [st])
                emit("slips", slips)
            log("rule", rule["id"])
        save(c, True)
        # secondary: the Underdog rules on the older seasons (not comparable prices; 1.0 placeholders; today's payout table)
        O = pd.concat([load(c, lo, h, PHID, PARAMS, ["underdog"]) for lo, h in (("2024-10-01", "2025-06-30"), ("2025-10-01", "2026-06-30"))], ignore_index=True)
        for v in ("r1", "r2", "r3"): O["p_" + v] = recal(O, v)
        O = add_scores(prep(O, edges))
        for per, S in (("old_2024-25", O[O["d"] < "2025-07-01"]), ("old_2025-26_dev", O[(O["d"] > "2025-07-01") & (O["d"] <= "2026-01-31")]),
                       ("old_2025-26_val", O[O["d"] > "2026-01-31"])):
            for rule in RULES:
                if rule["app"] != "underdog": continue
                st, slips = rule_eval(S, rule, per)
                if st: emit("rule", [st])
                emit("slips", slips)
        log("older seasons done")
        save(c, True)
    log("done")

if __name__ == "__main__":
    main()
