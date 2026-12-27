#!/usr/bin/env python3
"""X2 SHARP9: sportsbook-side data as a leg anchor. Read only, except nba_research.x2_sharp9_out (aggregates).
S1 alternate ladders (board_snapshots, 3 seasons) -> fitted distribution per player-stat -> probability at the app's line + shape signals.
S2 the same ladders at morning / close -> closing-line value (CLV) and a build-time CLV prediction.
S3 raw ParlayAPI captures (10-20..11-21): de-vig method x book weighting x quote age x width x min books.
S4 PrizePicks real quoted goblin/demon factor x ladder probability.  S5 production price_shop_ledger.
Run: nba-research-run.yml script=research_x2_sharp9.py"""
import io, json, math, os, sys, time
import numpy as np
import pandas as pd
import psycopg
from scipy.stats import nbinom

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import nba_names as NN                      # noqa: E402
import research_x2_settle as SE             # noqa: E402

T0 = time.time()
OUT = []
BOOKS = ["draftkings", "fanduel", "betmgm", "williamhill_us", "betrivers", "bovada", "betonlineag", "fanatics", "pinnacle", "novig", "prophetx"]
PROP = {"points": "points", "rebounds": "rebounds", "assists": "assists", "threes": "threes_made", "steals": "steals", "blocks": "blocks",
        "turnovers": "turnovers", "blocks_steals": "stocks", "points_rebounds": "pts_reb", "points_assists": "pts_ast",
        "rebounds_assists": "reb_ast", "points_rebounds_assists": "pra"}
STAKE = {"prizepicks": 5., "underdog": 2., "fliff": 10., "sleeper": 5., "betr": 2.}
BE = {"prizepicks": .5503, "underdog": .5358, "sleeper": 1.0, "fliff": 1.0, "betr": .5503}   # sleeper / fliff: mult is the leg's decimal price
MULT_APPS = ["underdog", "sleeper", "fliff"]
DEV_END = "2026-01-31"
RNG = np.random.default_rng(9)


def log(*a):
    print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, np.generic):
        v = v.item()
    if isinstance(v, float):
        return round(v, 5) if math.isfinite(v) else None
    return v


def emit(section, **r):
    js = json.dumps(clean(r), default=str)
    OUT.append((section, js))
    print("R", section, js, flush=True)


def logit(p):
    p = np.clip(p, .005, .995)
    return np.log(p / (1 - p))


def sig(x):
    return 1 / (1 + np.exp(-np.clip(x, -30, 30)))


def season_of(d):
    y = int(d[:4]) - (0 if int(d[5:7]) >= 9 else 1)
    return f"{y % 100}-{(y + 1) % 100}"


def per_of(d):
    if season_of(d) == "26-27":
        return "test2627"
    return "dev" if d <= DEV_END else "val"


def connect():
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout = '600s'")
    c.execute("SET max_parallel_workers_per_gather = 0")
    return c


def copy_df(sql, **kw):
    for attempt in range(4):
        try:
            with connect() as c:
                buf = io.BytesIO()
                with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT WITH (FORMAT csv, HEADER true)") as cp:
                    for chunk in cp:
                        buf.write(chunk)
            buf.seek(0)
            return pd.read_csv(buf, **kw)
        except Exception as e:  # noqa: BLE001
            log("query retry", attempt, str(e)[:200]); time.sleep(120)
    raise RuntimeError("query failed")


def canon(k):
    return NN.NAME_OVERRIDES.get(k, k)


def nk_map(names):
    return {p: canon(NN.norm_name(p)) for p in names}


# ================================================================= legs
MONTHS = [(f"{y}-{m:02d}-01", f"{y + (m == 12)}-{m % 12 + 1:02d}-01") for y, m in
          [(2024, 10), (2024, 11), (2024, 12)] + [(2025, m) for m in range(1, 7)] + [(2025, m) for m in range(10, 13)] +
          [(2026, m) for m in range(1, 7)] + [(2026, 10), (2026, 11), (2026, 12)]]


def load_legs():
    parts = []
    apps = "('prizepicks','underdog','sleeper','fliff','betr')"
    order = ["prizepicks", "underdog", "sleeper", "betr", "fliff"]     # app ids of x2_final2_scores
    k = ["d", "app", "nk", "prop", "line", "side"]
    for a, b in MONTHS:
        rng = f"game_date>='{a}' AND game_date<'{b}'"
        d = copy_df(f"""SELECT game_date::text d, app, name_key nk, prop, line, side, coalesce(line_type,'') ltype, is_alt::int alt,
          playable::int pl, mult AS mlt_, p_mkt, n_books, team, game_id, side_status ss, coalesce(special,0) sp,
          prediction_market::int pm, extract(epoch from commence_time)::bigint tip
          FROM nba_research.x2_legs WHERE app IN {apps} AND {rng} AND line>0 AND prop IN ({",".join("'%s'" % v for v in PROP.values())})""",
                    dtype={"nk": str, "game_id": str, "team": str})
        if not len(d):
            continue
        s = copy_df(f"SELECT game_date::text d, app, name_key nk, prop, line, side, status st FROM nba_research.x2_settle_legs WHERE app IN {apps} AND {rng}", dtype={"nk": str})
        f = copy_df(f"""SELECT s.game_date::text d, s.app aid, n.name_key nk, p.prop, s.line, s.side::text side, s.p_win pw
          FROM nba_research.x2_final2_scores s JOIN nba_research.x2_final2_names n USING (nk_id) JOIN nba_research.x2_final2_props p USING (prop_id)
          WHERE s.app IN (0,1,2,3,4) AND s.{rng.replace(" AND game_date", " AND s.game_date")}""", dtype={"nk": str})
        f["app"] = f.aid.map(dict(enumerate(order)))
        for x in (d, s, f):
            x["line"] = x.line.astype(float).round(2)
        d = d.merge(s.drop_duplicates(k), on=k).merge(f[k + ["pw"]].drop_duplicates(k), on=k, how="left")
        if len(d):
            parts.append(d)
            log("legs", a, len(d), "pw", int(d.pw.notna().sum()))
    L = pd.concat(parts, ignore_index=True)
    L = L.drop_duplicates(["d", "app", "nk", "prop", "line", "side"]).reset_index(drop=True)
    L["line"] = L.line.astype(float).round(2)
    L["nk"] = L.nk.map(canon)
    return L


# ================================================================= ladders
MUS = np.geomspace(.05, 75, 420)
KS = np.array([.6, 1, 1.5, 2.2, 3, 4.5, 6, 9, 13, 20, 30, 60, 200.])
GM = np.repeat(MUS, len(KS)); GK = np.tile(KS, len(MUS))
TH = np.arange(0, 131)
SF = np.empty((len(GM), len(TH)))
for _i in range(0, len(GM), 500):
    k_, m_ = GK[_i:_i + 500, None], GM[_i:_i + 500, None]
    SF[_i:_i + 500] = nbinom.sf(TH[None, :], k_, k_ / (k_ + m_))
LSF = logit(SF).astype(np.float32)
LNK = np.log(GK).astype(np.float32)
PRIOR_K = {}


def pull_books(a, b, label):
    bl = ",".join("'%s'" % x for x in BOOKS)
    mk = ",".join("'player_%s','player_%s_alternate'" % (k, k) for k in PROP)
    return copy_df(f"""SELECT game_date::text d, bookmaker book, market_key mk, player, side, line::float8 line, price,
        extract(epoch from CASE WHEN event_id LIKE 'live-%' THEN fetched_at ELSE snapshot_ts END)::bigint cap,
        extract(epoch from commence_time)::bigint tip, length(event_id) elen
        FROM nba_market.board_snapshots WHERE game_date>='{a}' AND game_date<'{b}' AND bookmaker IN ({bl}) AND market_key IN ({mk})
        AND snapshot_label='{label}' AND line IS NOT NULL AND price IS NOT NULL""", dtype={"player": str, "side": str})


def rungs(B):
    """one row per (d,nk,prop,line,book): fair p_over, two-sided flag. One-sided quotes are de-vigged by a per book fit
    against the two-sided consensus of the same player-line (prices only, no outcomes)."""
    B = B[(B.price != 0) & (B.price > -100000) & ((B.tip.isna()) | (B.cap < B.tip))]
    B = B[~((B.book == "bovada") & (B.elen == 16))]
    if not len(B):
        return pd.DataFrame()
    names = nk_map(B.player.dropna().unique())
    B = B.assign(nk=B.player.map(names), prop=B.mk.str.replace("_alternate", "", regex=False).str[7:].map(PROP),
                 s=np.where(B.side.str.lower().str[:1].isin(["o", "y", "m", "h"]), "O", "U"), src=np.where(B.elen == 32, 0, 1),
                 line=B.line.round(2))
    pr = B.price.astype(float)
    B["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
    k = ["d", "nk", "prop", "line", "book"]
    B = B.sort_values(["src", "cap"], ascending=[True, False], kind="mergesort").drop_duplicates(k + ["s"])
    W = B.set_index(k + ["s"]).ip.unstack("s")
    for c in ("O", "U"):
        if c not in W:
            W[c] = np.nan
    W = W.reset_index()
    two = W.O.notna() & W.U.notna()
    W["two"] = two
    W["p"] = np.where(two, W.O / (W.O + W.U), np.nan)
    cons = W[two].groupby(["d", "nk", "prop", "line"]).p.mean().rename("pc")
    J = W[~two].join(cons, on=["d", "nk", "prop", "line"])
    one_o = J.O.notna()
    J["x"] = logit(np.where(one_o, J.O, J.U)); J["y"] = logit(np.where(one_o, J.pc, 1 - J.pc)); J["o"] = one_o
    coef = {}
    for key, g in J[J.pc.notna()].groupby(["book", "o"]):
        if len(g) >= 200:
            coef[key] = np.polyfit(g.x, g.y, 1)
    oneo = W.O.notna()
    ip = np.where(oneo, W.O, W.U)
    side_p = ip / 1.07
    for (bk, o), (c, a0) in coef.items():
        m = ((W.book == bk) & (oneo == o) & ~two).values
        side_p[m] = sig(a0 + c * logit(ip[m]))
    W.loc[~two, "p"] = np.where(oneo, side_p, 1 - side_p)[~two.values]
    W["w"] = np.where(two, 1.0, .35)
    return W


def fit_all(W, queries, set_prior=False):
    """W: rung rows; queries: df[d,nk,prop,line] -> features at each queried line."""
    g = W.groupby(["d", "nk", "prop", "line"]).agg(p=("p", "mean"), w=("w", "sum"), nb=("book", "size"), ntwo=("two", "sum"),
                                                  sdp=("p", "std")).reset_index()
    g = g.sort_values(["d", "nk", "prop", "line"])
    keys = list(zip(g.d.values, g.nk.values, g["prop"].values))
    starts = [0] + [i for i in range(1, len(keys)) if keys[i] != keys[i - 1]] + [len(keys)]
    q = queries.drop_duplicates()
    qd = {}
    for d, nk, prop, line in q.itertuples(index=False):
        qd.setdefault((d, nk, prop), []).append(line)
    ln, p, w, ntwo, sdp = (g[c].values for c in ("line", "p", "w", "ntwo", "sdp"))
    if set_prior:
        acc = {}
        for i in range(len(starts) - 1):
            a, b = starts[i], starts[i + 1]
            if b - a >= 4 and ln[b - 1] - ln[a] >= 3 and len(acc.setdefault(keys[a][2], [])) < 300:
                x = np.clip(ln[a:b].astype(int), 0, 130)
                loss = (((LSF[:, x] - logit(p[a:b]).astype(np.float32)) ** 2) * (w[a:b] * 4 * p[a:b] * (1 - p[a:b])).astype(np.float32)).sum(1)
                acc[keys[a][2]].append(LNK[loss.argmin()])
        for k_, v in acc.items():
            if len(v) >= 40:
                PRIOR_K[k_] = float(np.median(v))
        log("dispersion priors", {k_: round(math.exp(v), 1) for k_, v in PRIOR_K.items()})
    out = []
    for i in range(len(starts) - 1):
        a, b = starts[i], starts[i + 1]
        key = keys[a]
        lines = qd.get(key)
        if not lines or ntwo[a:b].sum() < 1:
            continue
        L_, P_ = ln[a:b], p[a:b]
        x = np.clip(L_.astype(int), 0, 130)
        ww = (w[a:b] * 4 * P_ * (1 - P_)).astype(np.float32)
        res = LSF[:, x] - logit(P_).astype(np.float32)
        pk = PRIOR_K.get(key[2], math.log(9))
        loss = (res * res) @ ww + .08 * (LNK - np.float32(pk)) ** 2
        j = int(loss.argmin())
        mu, kk = GM[j], GK[j]
        sd = math.sqrt(mu + mu * mu / kk)
        sf = SF[j]
        med = int(np.argmax(sf <= .5))
        rmse = math.sqrt(float((res[j] ** 2 * ww).sum() / max(ww.sum(), 1e-6)))
        skew = np.nan
        if len(L_) >= 3:
            mono = np.minimum.accumulate(P_)
            if mono[0] >= .7 and mono[-1] <= .3:
                qs = np.interp([.75, .5, .25], mono[::-1], L_[::-1])
                if qs[2] - qs[0] > 1e-6:
                    skew = (qs[2] + qs[0] - 2 * qs[1]) / (qs[2] - qs[0])
        for line in lines:
            t = min(int(math.floor(line + 1e-9)), 130)
            po = sf[t]
            if abs(line - round(line)) < 1e-9:
                eq = (sf[t - 1] if t > 0 else 1.0) - sf[t]
                po = po / max(1 - eq, 1e-6)
            hit = np.flatnonzero(np.abs(L_ - line) < 1e-6)
            pex = P_[hit[0]] if len(hit) else po
            sdb = sdp[a:b][hit[0]] if len(hit) else np.nan
            out.append((key[0], key[1], key[2], line, float(po), float(pex), int(len(hit)), mu, sd, math.log(kk) - pk, (mu - line) / sd,
                        (med + .5 - line) / sd, skew, rmse, len(L_), float(sdb) if sdb == sdb else np.nan))
    return pd.DataFrame(out, columns=["d", "nk", "prop", "line", "plad", "pex", "exact", "mu", "sd", "dlk", "z", "medz", "skew",
                                      "rmse", "nr", "sdb"])


def ladder_stage(legs):
    q_all = legs[["d", "nk", "prop", "line"]].drop_duplicates()
    res, first = [], True
    for a, b in MONTHS:
        q = q_all[(q_all.d >= a) & (q_all.d < b)]
        if not len(q):
            continue
        base = None
        for label in ("window", "morning", "close"):
            B = pull_books(a, b, label)
            if not len(B):
                log("no books", a, label); continue
            W = rungs(B)
            if not len(W):
                continue
            F = fit_all(W, q, set_prior=first and label == "window")
            if label == "window":
                first = False
                F2 = fit_all(W[W.two], q)[["d", "nk", "prop", "line", "plad"]].rename(columns={"plad": "plad2"})
                base = F.merge(F2, on=["d", "nk", "prop", "line"], how="left")
            elif base is not None:
                tag = "m" if label == "morning" else "c"
                base = base.merge(F[["d", "nk", "prop", "line", "plad"]].rename(columns={"plad": "plad_" + tag}),
                                  on=["d", "nk", "prop", "line"], how="left")
            log("ladder", a, label, "rows", len(B), "rungs", len(W), "fits", len(F))
        if base is not None:
            for c in ("plad_m", "plad_c"):
                if c not in base:
                    base[c] = np.nan
            res.append(base)
    return pd.concat(res, ignore_index=True)


# ================================================================= stats helpers
def boot_ratio(days, num, den, B=2000):
    """day-clustered bootstrap of sum(num)/sum(den)."""
    u, inv = np.unique(days, return_inverse=True)
    n = np.bincount(inv, num, len(u)); s = np.bincount(inv, den, len(u))
    if len(u) < 3 or s.sum() == 0:
        return (np.nan, np.nan, np.nan)
    ix = RNG.integers(0, len(u), (B, len(u)))
    bs = n[ix].sum(1) / np.maximum(s[ix].sum(1), 1e-9)
    return (n.sum() / s.sum(), *np.quantile(bs, [.025, .975]))


def fit_logit(X, y, lam=5.0):
    X = np.column_stack([np.ones(len(X)), X])
    b = np.zeros(X.shape[1])
    for _ in range(25):
        p = sig(X @ b)
        H = (X * (p * (1 - p))[:, None]).T @ X + lam * np.eye(len(b)); H[0, 0] -= lam
        gr = X.T @ (p - y) + lam * np.r_[0, b[1:]]
        st = np.linalg.solve(H, gr); b -= st
        if np.abs(st).max() < 1e-6:
            break
    return b


def pred(b, X):
    return sig(np.column_stack([np.ones(len(X)), X]) @ b)


def ll(y, p):
    p = np.clip(p, .005, .995)
    return -(y * np.log(p) + (1 - y) * np.log(1 - p))


# ================================================================= calibration and models (one row per physical outcome)
SHAPE = ["z", "medz", "dlk", "skew0", "hasskew", "resid", "nr_", "sdb0", "exact"]


def features(U):
    U["lpw"] = logit(U.pw_o); U["lpm"] = logit(U.p_mkt_o); U["lpl"] = logit(U.plad); U["lpe"] = logit(U.pex)
    U["skew0"] = U["skew"].fillna(0).clip(-1, 1); U["hasskew"] = U["skew"].notna().astype(float)
    U["resid"] = (U.lpe - U.lpl).clip(-1, 1); U["nr_"] = np.log(U.nr); U["sdb0"] = U.sdb.fillna(.02).clip(0, .2) * 10
    U["z"] = U.z.clip(-3, 3); U["medz"] = U.medz.clip(-3, 3); U["dlk"] = U.dlk.clip(-2, 2)
    U["mv"] = (U.lpl - logit(U.plad_m)).where(U.plad_m.notna(), 0).clip(-1, 1)
    U["hasm"] = U.plad_m.notna().astype(float)


MODELS = {"mkt": ["lpm"], "lad": ["lpl"], "ladex": ["lpe"], "mkt+lad": ["lpm", "lpl"], "mkt+shape": ["lpm"] + SHAPE,
          "pw": ["lpw"], "pw+lad": ["lpw", "lpl"], "pw+lad+shape": ["lpw", "lpl", "lpe"] + SHAPE,
          "pw+lad+shape+move": ["lpw", "lpl", "lpe", "mv", "hasm"] + SHAPE,
          "pw+lad+shape+move+clvhat": ["lpw", "lpl", "lpe", "mv", "hasm", "clvhat"] + SHAPE}


def unique_outcomes(L):
    X = L[L.st.isin(["W", "L"]) & L.plad.notna()].copy()
    X["y"] = np.where(X.side == "O", (X.st == "W"), (X.st == "L")).astype(float)
    X["pw_o"] = np.where(X.side == "O", X.pw, 1 - X.pw)
    X["p_mkt_o"] = np.where(X.side == "O", X.p_mkt, 1 - X.p_mkt)
    agg = {c: (c, "first") for c in ["y", "pex", "exact", "plad", "plad2", "mu", "sd", "dlk", "z", "medz", "skew", "rmse", "nr", "sdb",
                                     "plad_m", "plad_c"]}
    agg.update(pw_o=("pw_o", "mean"), p_mkt_o=("p_mkt_o", "mean"))
    return X.groupby(["d", "nk", "prop", "line"]).agg(**agg).reset_index()


def clv_model(U):
    V = U[U.plad_c.notna()].copy()
    features(V)
    V["clv"] = V.plad_c - V.plad
    V["dis"] = (V.lpw - V.lpl).fillna(0).clip(-1.5, 1.5)
    cols = ["lpl", "mv", "hasm", "dis", "resid", "z", "medz", "dlk", "skew0", "nr_", "sdb0", "exact"]
    per = V.d.map(per_of)
    tr = (per == "dev").values
    X = np.column_stack([np.ones(len(V)), V[cols].values])
    A = X[tr].T @ X[tr] + 10 * np.eye(X.shape[1]); A[0, 0] -= 10
    beta = np.linalg.solve(A, X[tr].T @ V.clv.values[tr])
    V["clvhat"] = X @ beta
    for s in ("dev", "val", "test2627"):
        m = (per == s).values
        if m.sum() < 100:
            continue
        mv = m & (V.clv.abs() > .01).values
        top = m & (V.clvhat.abs() > np.quantile(V.clvhat[m].abs(), .9)).values & (V.clv.abs() > .01).values
        emit("clv_pred", period=s, n=int(m.sum()), moved=float(V.clv[m].abs().gt(.01).mean()), corr=float(np.corrcoef(V.clvhat[m], V.clv[m])[0, 1]),
             r2=float(1 - ((V.clv[m] - V.clvhat[m]) ** 2).mean() / (V.clv[m] ** 2).mean()),
             sign_acc=float((np.sign(V.clvhat[mv]) == np.sign(V.clv[mv])).mean()),
             sign_acc_top10pct=float((np.sign(V.clvhat[top]) == np.sign(V.clv[top])).mean()) if top.sum() else None,
             mean_abs_clv=float(V.clv[m].abs().mean()),
             ll_window=float(ll(V.y[m], V.plad[m]).mean()), ll_close=float(ll(V.y[m], V.plad_c[m]).mean()))
    emit("clv_beta", cols=["const"] + cols, beta=list(beta))
    return beta, cols


def apply_clv(T, beta, cols):
    T["dis"] = (T.lpw - T.lpl).fillna(0).clip(-1.5, 1.5)
    T["clvhat"] = np.column_stack([np.ones(len(T)), T[cols].fillna(0).values]) @ beta


def models_stage(U, beta, cols):
    features(U); apply_clv(U, beta, cols)
    U["per"] = U.d.map(per_of)
    fitted = {}
    ok = U.lpw.notna() & U.lpm.notna()
    B = U[ok]
    tr = B.per == "dev"
    preds = {}
    for name, c in MODELS.items():
        b = fit_logit(B.loc[tr, c].fillna(0).values, B.y[tr].values)
        fitted[name] = (b, c)
        preds[name] = pred(b, B[c].fillna(0).values)
    for s in ("dev", "val", "test2627"):
        m = (B.per == s).values
        if m.sum() < 100:
            continue
        base = ll(B.y[m].values, preds["pw"][m])
        for name in MODELS:
            l_ = ll(B.y[m].values, preds[name][m])
            d_ = boot_ratio(B.d[m].values, l_ - base, np.ones(m.sum()), 1000)
            emit("model_ll", period=s, model=name, n=int(m.sum()), ll=float(l_.mean()), d_vs_pw=d_[0], lo=d_[1], hi=d_[2])
        for name, raw in (("raw_mkt", B.p_mkt_o), ("raw_lad", B.plad), ("raw_lad2sided", B.plad2.fillna(B.plad)), ("raw_exact", B.pex), ("raw_pw", B.pw_o)):
            l_ = ll(B.y[m].values, raw.values[m])
            d_ = boot_ratio(B.d[m].values, l_ - ll(B.y[m].values, B.p_mkt_o.values[m]), np.ones(m.sum()), 1000)
            emit("raw_ll", period=s, model=name, n=int(m.sum()), ll=float(l_.mean()), d_vs_mkt=d_[0], lo=d_[1], hi=d_[2])
    for (s, prop), g in B.groupby(["per", "prop"]):
        if len(g) >= 500:
            emit("raw_ll_prop", period=s, prop=prop, n=len(g), mkt=float(ll(g.y, g.p_mkt_o).mean()), lad=float(ll(g.y, g.plad).mean()),
                 exact=float(ll(g.y, g.pex).mean()), pw=float(ll(g.y, g.pw_o).mean()))
    # outcomes NOT priced at the single line: what does the ladder add
    for s, g in U[U.p_mkt_o.isna() & U.pw_o.notna()].groupby("per"):
        if len(g) >= 300:
            d_ = boot_ratio(g.d.values, ll(g.y, g.plad).values - ll(g.y, g.pw_o).values, np.ones(len(g)), 1000)
            emit("unpriced_ll", period=s, n=len(g), lad=float(ll(g.y, g.plad).mean()), pw=float(ll(g.y, g.pw_o).mean()), diff=d_[0], lo=d_[1], hi=d_[2])
    b, c = fitted["pw+lad+shape+move"]
    emit("coef", cols=["const"] + c, beta=list(b))
    return fitted


# ================================================================= selection and slips
def eligible(L):
    new = L.d >= "2026-10-01"
    ok = L.pl.fillna(1).eq(1)
    ok &= ~new | (L.ss.eq(1) & L.sp.isin([0, 3]))
    app = L.app
    main = L.alt.fillna(0).eq(0)
    reg = L.ltype.isin(["regular", "standard", ""]) & main
    ud = main & L.ltype.isin(["regular", "lower_payout", "higher_payout", "standard"]) & (~new | L.pm.fillna(0).eq(0))
    ok &= np.where(app.eq("prizepicks"), reg & ((L.line % 1 - .5).abs() < 1e-6),
                   np.where(app.eq("underdog"), ud, np.where(app.isin(["sleeper", "fliff"]), main & L.mlt_.notna(), reg)))
    return ok


def disc_keys():
    d = copy_df("""WITH cons AS (SELECT game_date, name_key, prop, percentile_cont(0.5) WITHIN GROUP (ORDER BY line) AS c FROM nba_research.x2_legs
     WHERE app NOT IN ('prizepicks','pick6') AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE AND coalesce(special,0)=0 AND line>0 GROUP BY 1,2,3),
     pp AS (SELECT game_date, name_key, prop, line, max(CASE WHEN side='O' THEN p_mkt ELSE 1-p_mkt END) AS po FROM nba_research.x2_legs WHERE app='prizepicks'
     AND line_type='regular' AND is_alt IS NOT TRUE AND playable IS NOT FALSE GROUP BY 1,2,3,4),
     r AS (SELECT pp.*, cons.c, max(line) OVER w - min(line) OVER w AS spread, min(abs(line-cons.c)) OVER w AS best FROM pp LEFT JOIN cons
     USING (game_date,name_key,prop) WINDOW w AS (PARTITION BY pp.game_date,pp.name_key,pp.prop))
     SELECT game_date::text d,name_key nk,prop,line FROM r WHERE po>=0.62 OR line-c<=-3 OR (spread>=1.5 AND abs(line-c)>best+1e-9 AND abs(line-c)>1.0)""")
    d["line"] = d.line.astype(float).round(2)
    d["nk"] = d.nk.map(canon)
    d["disc"] = 1
    return d.drop_duplicates(["d", "nk", "prop", "line"])


def side_frame(E):
    T = E.copy()
    over = T.side.eq("O")
    T["pw_o"] = np.where(over, T.pw, 1 - T.pw)
    T["p_mkt_o"] = np.where(over, T.p_mkt, 1 - T.p_mkt)
    features(T)
    return T


def scores(T, fitted, beta, cols):
    apply_clv(T, beta, cols)
    over = T.side.eq("O").values
    flip = lambda p: np.where(over, p, 1 - p)
    P = {"pw": T.pw.values, "mkt": T.p_mkt.values, "lad": flip(T.plad.values), "lad2sided": flip(T.plad2.fillna(T.plad).values),
         "ladex": flip(T.pex.values), "lad_pw": sig((logit(T.pw.values) + logit(flip(T.plad.values))) / 2),
         "lad_mkt": sig((logit(T.p_mkt.values) + logit(flip(T.plad.values))) / 2)}
    for name in ("mkt+shape", "pw+lad", "pw+lad+shape", "pw+lad+shape+move", "pw+lad+shape+move+clvhat", "lad"):
        b, c = fitted[name]
        p = flip(pred(b, T[c].fillna(0).values))
        miss = T[[x for x in c if x in ("lpw", "lpm", "lpl")]].isna().any(axis=1).values
        P["M:" + name] = np.where(miss, np.nan, p)
    sgn = np.where(over, 1.0, -1.0)
    ex = {"move": T.mv.values * sgn, "clv": T.clvhat.values * sgn,
          "clv_true": np.where(T.plad_c.notna(), (T.plad_c - T.plad).values * sgn, np.nan),
          "resid": T.resid.values * sgn, "zs": T.z.values * sgn, "medz": T.medz.values * sgn, "dlk": T.dlk.values,
          "skew": T.skew0.values * sgn, "nr": T.nr.values.astype(float), "sdb": T.sdb0.values}
    return P, ex


def variants(T, P, ex):
    """name -> (value used to rank, eligibility mask)."""
    m = T.mlt_.where(T.app.isin(MULT_APPS), 1.0).fillna(1.0).values
    be = T.app.map(BE).values
    val = lambda p: p * m / be - 1
    V = {}
    for k, p in P.items():
        V[k] = (val(p), np.isfinite(p))
    base = val(P["pw"]); bm = np.isfinite(P["pw"])
    lad = val(P["lad"]); hl = np.isfinite(P["lad"])
    for t in (-.04, 0.0, .03):
        V[f"pw|ladedge>{t}"] = (base, bm & hl & (lad > t))
    for t in (0.02, 0.05):
        V[f"pw|lad>=pw-{t}"] = (base, bm & hl & (P["lad"] >= P["pw"] - t))
        V[f"pw|lad>=pw+{t}"] = (base, bm & hl & (P["lad"] >= P["pw"] + t))
    for k, a in ex.items():
        if k == "clv_true":
            continue
        a = np.where(np.isfinite(a), a, np.nan)
        lo, hi = np.nanquantile(a[bm & hl], [.33, .67])
        V[f"pw|{k}>p67"] = (base, bm & hl & (a > hi))
        V[f"pw|{k}<=p67"] = (base, bm & hl & (a <= hi))
        V[f"pw|{k}>p33"] = (base, bm & hl & (a > lo))
        V[f"pw|{k}<=p33"] = (base, bm & hl & (a <= lo))
    for c in (.5, 1.0, 2.0):
        V[f"pw+{c}*clvhat"] = (val(P["pw"] + c * ex["clv"]), bm & hl)
        V[f"lad+{c}*clvhat"] = (val(P["lad"] + c * ex["clv"]), hl)
    V["pw tie-break ladder"] = (np.round(base, 2) + 1e-4 * lad, bm & hl)
    return V


def topn(T, value, mask, n, side):
    m = mask & np.isfinite(value)
    if side != "both":
        m = m & (T.side.values == side)
    idx = np.flatnonzero(m)
    if not len(idx):
        return idx
    day = T.day.values[idx]
    o = idx[np.lexsort((T.tb.values[idx], -value[idx], day))]
    o = o[~pd.Series(T.pkey.values[o]).duplicated().values]   # one per player per day
    d_ = T.day.values[o]
    starts = np.r_[0, np.flatnonzero(np.diff(d_)) + 1]
    rank = np.arange(len(o)) - starts.repeat(np.diff(np.r_[starts, len(o)]))
    return o[rank < n]


def leg_ret(T):
    m = T.mlt_.where(T.app.isin(MULT_APPS), 1.0).fillna(1.0).values
    r = np.where(T.st.values == "W", m / T.app.map(BE).values - 1, -1.0)
    return r, np.isin(T.st.values, ["W", "L"])


def select_stage(T, ex, V):
    r, graded = leg_ret(T)
    win = (T.st.values == "W").astype(float)
    PER = T.per.values
    HALF = T.half.values
    D = T.d.values
    nvar = 0
    sel = {}
    apps = ("prizepicks", "underdog", "sleeper", "fliff", "betr")
    for app in apps:
        am = (T.app.values == app)
        if not am.any():
            continue
        for name, (value, mask) in V.items():
            for side in ("both", "U"):
                for n in (4, 10, 20):
                    idx = topn(T, value, mask & am, n, side)
                    if not len(idx):
                        continue
                    nvar += 1
                    sel[(app, name, side, n)] = idx
    log("variants", nvar)
    emit("nvar_total", variants=nvar)

    def pm(p):
        return (PER == p) if p in ("dev", "val", "test2627") else (HALF == p)

    def roi(idx, mask):
        i = idx[mask[idx] & graded[idx]]
        return (r[i].mean() if len(i) else np.nan), len(i)

    best = {}
    for app in apps:
        keys = [k for k in sel if k[0] == app]
        if not keys:
            continue
        am = T.app.values == app
        sel_p = "dev" if (am & pm("dev") & graded).sum() > 500 else ("val" if (am & pm("val") & graded).sum() > 500 else "h1")
        chk = {"dev": ["val", "test2627"], "val": ["test2627"], "h1": ["h2"]}[sel_p]
        rows = []
        for k in keys:
            v, c = roi(sel[k], pm(sel_p))
            if c >= 150:
                rows.append((v, k))
        rows.sort(key=lambda x: -x[0])
        for name in ("pw", "mkt", "lad", "lad2sided", "ladex", "lad_pw", "M:pw+lad+shape", "M:pw+lad+shape+move+clvhat", "pw+1.0*clvhat"):
            for side in ("both", "U"):
                k = (app, name, side, 10)
                if k not in sel:
                    continue
                for p in [sel_p] + chk:
                    i = sel[k][pm(p)[sel[k]] & graded[sel[k]]]
                    if len(i) >= 60:
                        v = boot_ratio(D[i], r[i], np.ones(len(i)), 1000)
                        out = dict(app=app, ranker=name, side=side, period=p, n=len(i), hit=float(win[i].mean()), roi=v[0], lo=v[1], hi=v[2])
                        b0 = sel.get((app, "pw", side, 10))
                        if name != "pw" and b0 is not None:   # paired by day against the f2.1 top 10
                            j = b0[pm(p)[b0] & graded[b0]]
                            u, inv = np.unique(np.r_[D[i], D[j]], return_inverse=True)
                            a_ = np.bincount(inv[:len(i)], r[i], len(u)); an = np.bincount(inv[:len(i)], None, len(u))
                            b_ = np.bincount(inv[len(i):], r[j], len(u)); bn = np.bincount(inv[len(i):], None, len(u))
                            ix = RNG.integers(0, len(u), (1500, len(u)))
                            ds = a_[ix].sum(1) / np.maximum(an[ix].sum(1), 1) - b_[ix].sum(1) / np.maximum(bn[ix].sum(1), 1)
                            out.update(diff=float(a_.sum() / max(an.sum(), 1) - b_.sum() / max(bn.sum(), 1)), dlo=float(np.quantile(ds, .025)), dhi=float(np.quantile(ds, .975)))
                        emit("anchor_top10", **out)
        emit("nvar", app=app, select_on=sel_p, eligible=len(rows))
        for rank, (v, k) in enumerate(rows[:6]):
            base = sel.get((app, "pw", k[2], k[3]))
            for p in [sel_p] + chk:
                i = sel[k][pm(p)[sel[k]] & graded[sel[k]]]
                if not len(i):
                    continue
                ci = boot_ratio(D[i], r[i], np.ones(len(i)), 1000)
                out = dict(app=app, rank=rank, ranker=k[1], side=k[2], n_top=k[3], period=p, n=len(i), hit=float(win[i].mean()), roi=ci[0], lo=ci[1], hi=ci[2])
                if base is not None:
                    j = base[pm(p)[base] & graded[base]]
                    u, inv = np.unique(np.r_[D[i], D[j]], return_inverse=True)
                    a_ = np.bincount(inv[:len(i)], r[i], len(u)); an = np.bincount(inv[:len(i)], None, len(u))
                    b_ = np.bincount(inv[len(i):], r[j], len(u)); bn = np.bincount(inv[len(i):], None, len(u))
                    ix = RNG.integers(0, len(u), (1500, len(u)))
                    ds = a_[ix].sum(1) / np.maximum(an[ix].sum(1), 1) - b_[ix].sum(1) / np.maximum(bn[ix].sum(1), 1)
                    out.update(base_roi=float(r[j].mean()) if len(j) else None, diff=float(a_.sum() / max(an.sum(), 1) - b_.sum() / max(bn.sum(), 1)),
                               dlo=float(np.quantile(ds, .025)), dhi=float(np.quantile(ds, .975)))
                emit("best", **out)
        if rows:
            best[app] = (rows[0][1], sel_p, chk)
            # shuffle null: outcomes permuted within app x day x side, then the same search for the best cell
            grp = pd.factorize(T.d.astype(str) + T.side.astype(str) + T.app.astype(str))[0]
            ai = np.flatnonzero(am & pm(sel_p))
            order = ai[np.argsort(grp[ai], kind="stable")]
            cand = [sel[k][pm(sel_p)[sel[k]]] for _, k in rows]
            nulls = []
            for rep in range(100):
                perm = ai[np.lexsort((RNG.random(len(ai)), grp[ai]))]
                rr, gg = r.copy(), graded.copy()
                rr[order] = r[perm]; gg[order] = graded[perm]
                nulls.append(max((rr[c][gg[c]].mean() for c in cand if gg[c].sum() >= 100), default=np.nan))
            emit("null", app=app, best=list(rows[0][1][1:]), best_roi=rows[0][0], null_mean=float(np.nanmean(nulls)),
                 null_p95=float(np.nanquantile(nulls, .95)), p=float(np.mean(np.array(nulls) >= rows[0][0])), cells=len(cand))
        good = []
        for k in keys:
            vals = [roi(sel[k], pm(p)) for p in [sel_p] + chk]
            if all(c >= 100 and v > 0 for v, c in vals):
                good.append((min(v for v, c in vals), k[1:], [round(float(v), 4) for v, c in vals]))
        good.sort(key=lambda x: -x[0])
        emit("positive_all_periods", app=app, n=len(good), of=len(keys), top=[[list(k), v] for _, k, v in good[:5]])
    # CLV: does it separate wins inside the f2.1 top 10
    for app in apps:
        k = (app, "pw", "both", 10)
        if k not in sel:
            continue
        for p in ("dev", "val", "test2627"):
            i = sel[k][(PER == p)[sel[k]] & graded[sel[k]]]
            for nm, a in (("clv_true", ex["clv_true"]), ("clv_hat", ex["clv"]), ("move_morning", ex["move"])):
                for lab, m_ in (("pos", a[i] > .005), ("flat", np.abs(a[i]) <= .005), ("neg", a[i] < -.005)):
                    j = i[m_]
                    if len(j) >= 40:
                        v = boot_ratio(D[j], r[j], np.ones(len(j)), 500)
                        emit("clv_in_top10", app=app, period=p, signal=nm, bucket=lab, n=len(j), hit=float(win[j].mean()), roi=v[0], lo=v[1], hi=v[2])
    return best


STRUCTS = [("power", k) for k in range(2, 7)] + [("flex", k) for k in range(2, 7)]


def ud_as_paid(T, V):
    """Underdog 2-pick: paid 3x before 2026-02-20, 3.5x after (the other tables use today's)."""
    am = T.app.values == "underdog"
    value, mask = V["pw"]
    for side in ("both", "U"):
        idx12 = topn(T, value, mask & am, 12, side)
        for p in ("dev", "val", "test2627"):
            o = slips_eval(T, idx12, "underdog", "power", 2, T.per.values == p)
            if not o:
                continue
            paid = []
            for d, stake, net, won in o:
                gross = net + stake
                if str(d) < "2026-02-20":
                    gross *= 3.0 / 3.5        # void-refund slips are rare here and are scaled too (conservative)
                paid.append((d, stake, gross - stake, won))
            emit("ud_as_paid", side=side, period=p, structure="power2", **risk(paid, STAKE["underdog"]))


def sample_slips(T, V):
    """three slips with every leg, to check by hand against raw rows."""
    for app, struct, size, p in (("underdog", "flex", 4, "test2627"), ("prizepicks", "flex", 3, "val"), ("betr", "power", 2, "test2627")):
        value, mask = V["pw"]
        i = topn(T, value, mask & (T.app.values == app), 12, "both")
        i = i[T.per.values[i] == p]
        if not len(i):
            continue
        d0 = sorted(set(T.d.values[i]))[len(set(T.d.values[i])) // 2]
        pool, slip = [j for j in i if T.d.values[j] == d0], []
        for j in pool:
            if len(slip) < size and not any(T.team.values[j] == T.team.values[x] for x in slip):
                slip.append(j)
        if len(slip) < size:
            continue
        legs = [dict(status={"N": "V"}.get(T.st.values[j], T.st.values[j]), team=str(T.team.values[j]), game_id=str(T.game_id.values[j]),
                     mult=float(T.mlt_.values[j]) if app in MULT_APPS and T.mlt_.values[j] == T.mlt_.values[j] else 1.0,
                     side="more" if T.side.values[j] == "O" else "less", player="p%d" % j, line_type="standard") for j in slip]
        emit("sample_slip", app=app, structure=f"{struct}{size}", d=str(d0), payout=float(SE.settle_slip(app, struct, legs, mode="conservative")),
             legs=[dict(nk=str(T.nk.values[j]), prop=str(T["prop"].values[j]), line=float(T.line.values[j]), side=str(T.side.values[j]),
                        status=str(T.st.values[j]), pw=float(T.pw.values[j]), mult=float(T.mlt_.values[j]) if T.mlt_.values[j] == T.mlt_.values[j] else None,
                        plad=float(T.plad.values[j]) if T.plad.values[j] == T.plad.values[j] else None, nr=float(T.nr.values[j]) if T.nr.values[j] == T.nr.values[j] else None)
                   for j in slip])


def slips_eval(T, idx, app, structure, k, mask):
    """greedy slips of k from each day's ranked top legs (distinct team). rows (day, stake units, net, winning slips)."""
    i = idx[mask[idx]]
    days = {}
    for j in i:
        days.setdefault(T.d.values[j], []).append(j)
    st_, tm, gm, mu, sd = T.st.values, T.team.values, T.game_id.values, T.mlt_.values, T.side.values
    out = []
    for d in sorted(days):
        pool = list(days[d]); stake = net = won = ns = 0
        while len(pool) >= k:
            slip = []
            for j in list(pool):
                if len(slip) == k:
                    break
                if not any(tm[j] == tm[x] and isinstance(tm[j], str) for x in slip):
                    slip.append(j)
            if len(slip) < k:
                break
            for j in slip:
                pool.remove(j)
            legs = [dict(status={"N": "V"}.get(st_[j], st_[j]), team=tm[j] if isinstance(tm[j], str) else "t%d" % j,
                         game_id=gm[j] if isinstance(gm[j], str) else "g%d" % j,
                         mult=float(mu[j]) if app in MULT_APPS and mu[j] == mu[j] else 1.0,
                         side="more" if sd[j] == "O" else "less", player="p%d" % j, line_type="standard") for j in slip]
            try:
                v = float(SE.settle_slip(app, structure, legs, mode="conservative"))
            except Exception:  # noqa: BLE001  (structure not offered)
                return None
            stake += 1; net += v - 1; won += v > 1 + 1e-9; ns += 1
        if ns:
            out.append((d, stake, net, won))
    return out


def risk(out, stake):
    d = np.array([x[0] for x in out]); s = np.array([x[1] for x in out], float); n = np.array([x[2] for x in out], float); w = np.array([x[3] for x in out])
    v = boot_ratio(d, n, s, 1500)
    eq = np.cumsum(n * stake)
    dd = float((np.maximum.accumulate(np.maximum(eq, 0)) - eq).max())

    def longest(flag):
        best = cur = 0
        for f in flag:
            cur = cur + 1 if f else 0
            best = max(best, cur)
        return best
    return dict(days=len(d), spd=float(s.mean()), roi=v[0], lo=v[1], hi=v[2], mdd_usd=dd, lose_run=longest(n < -1e-9), lose_days=float((n < -1e-9).mean()),
                drought=longest(w == 0))


def structures_stage(T, V, best):
    for app, (k, sel_p, chk) in best.items():
        am = T.app.values == app
        for label, name, side in (("best", k[1], k[2]), ("base_pw", "pw", k[2])):
            value, mask = V[name]
            idx12 = topn(T, value, mask & am, 12, side)
            for struct, size in STRUCTS:
                if app == "underdog" and struct == "power" and size > 2:
                    continue
                for p in [sel_p] + chk:
                    pmask = (T.per.values == p) if p in ("dev", "val", "test2627") else (T.half.values == p)
                    o = slips_eval(T, idx12, app, struct, size, pmask)
                    if o and len(o) >= 10:
                        emit("struct", app=app, set=label, ranker=name, side=side, structure=f"{struct}{size}", period=p, **risk(o, STAKE[app]))


# ================================================================= S3 raw captures
def parlay_stage(legs, lad):
    raw = copy_df("""SELECT c.capture_date::text cd, e->>'game_date' d, e->>'bookmaker' book, e->>'market_key' mk, e->>'player' player,
        (e->>'line')::float8 line, (e->>'over_price')::float8 o, (e->>'under_price')::float8 u, (e->>'age_seconds')::float8 age, lower(e->>'market') market,
        extract(epoch from (e->>'commence_time')::timestamptz)::bigint tip, extract(epoch from c.captured_at)::bigint cap
        FROM nba_market.parlay_props_captures c, jsonb_array_elements(CASE WHEN jsonb_typeof(c.payload)='array' THEN c.payload ELSE '[]'::jsonb END) e
        WHERE c.label='window' AND c.capture_date>='2026-10-20' AND e->>'line' IS NOT NULL AND coalesce(e->>'period','FULL')='FULL'
        AND e->>'bookmaker' IN ('draftkings','fanduel','betmgm','caesars','betrivers','bovada','pinnacle','novig','prophetx','hardrock','parx','fanatics','bet365','thescore_bet')""",
                  dtype={"player": str})
    log("parlay rows", len(raw))
    base = raw.mk.str.replace("_alternate", "", regex=False).str.replace("prophetx_player_total_", "", regex=False).str.replace("player_", "", regex=False)
    alias = dict(PROP)
    alias.update({"pts_rebs_asts": "pra", "pts_asts": "pts_ast", "pts_rebs": "pts_reb", "rebs_asts": "reb_ast", "threes_made": "threes_made",
                  "steals_blocks": "stocks"})
    raw["prop"] = base.map(alias)
    raw = raw[raw["prop"].notna() & (raw.cap < raw.tip.fillna(9e12))]
    bov = raw.book.eq("bovada") & raw["prop"].isin(["points", "rebounds", "assists"]) & ~raw.market.fillna("").str.match(
        r"^(?:total (?:points|rebounds|assists)(?:$| - )|(?:points|rebounds|assists) milestones)")
    raw = raw[~bov]
    names = nk_map(raw.player.dropna().unique())
    raw = raw.assign(nk=raw.player.map(names), line=raw.line.round(2))
    raw = raw.sort_values("age").drop_duplicates(["d", "nk", "prop", "line", "book"])
    imp = lambda a: np.where(a > 0, 100 / (a + 100), -a / (-a + 100))
    two = raw.o.notna() & raw.u.notna() & (raw.o != 0) & (raw.u != 0)
    for bk, g in raw.groupby("book"):
        t = two[g.index]
        emit("parlay_book", book=bk, rows=len(g), two_sided=int(t.sum()), days=g.cd.nunique(), age50=float(g.age.median()),
             vig50=float(np.median(imp(g.o[t].values) + imp(g.u[t].values)) - 1) if t.sum() else None)
    R = raw[two].copy()
    R["io"] = imp(R.o.values); R["iu"] = imp(R.u.values); R["vig"] = R.io + R.iu - 1
    R["mult_"] = R.io / (R.io + R.iu)
    R["add_"] = np.clip(R.io - R.vig / 2, .01, .99)
    lo, hi = np.full(len(R), .2), np.full(len(R), 4.0)
    for _ in range(40):
        md = (lo + hi) / 2
        over = R.io.values ** md + R.iu.values ** md > 1
        lo = np.where(over, md, lo); hi = np.where(over, hi, md)
    R["pow_"] = R.io.values ** ((lo + hi) / 2)
    pi, S, qi = R.io.values, (R.io + R.iu).values, R.iu.values
    zl, zh = np.zeros(len(R)), np.full(len(R), .4)
    shin = lambda z, x: (np.sqrt(z ** 2 + 4 * (1 - z) * x ** 2 / S) - z) / (2 * (1 - z))
    for _ in range(40):
        md = (zl + zh) / 2
        big = shin(md, pi) + shin(md, qi) > 1
        zl = np.where(big, md, zl); zh = np.where(big, zh, md)
    R["shin"] = np.clip(shin((zl + zh) / 2, pi), .01, .99)
    R["wo"] = 1 - R.iu   # worst case for the over: 1 minus the other side's price
    R["wu"] = 1 - R.io

    E = legs[legs.app.isin(list(BE)) & (legs.d >= "2026-10-20") & (legs.d <= "2026-11-21") & legs.d.isin(set(R.d))]
    E = E[eligible(E)].reset_index(drop=True)
    E = E.merge(lad[["d", "nk", "prop", "line", "plad"]], on=["d", "nk", "prop", "line"], how="left")
    kc = ["d", "nk", "prop", "line"]
    E["kid"] = pd.factorize(pd.MultiIndex.from_frame(E[kc]))[0]
    uk = E[kc + ["kid"]].drop_duplicates()
    R = R.merge(uk, on=kc, how="inner")
    log("matched quotes", len(R), "legs", len(E))
    nk_ = len(uk)
    dd = sorted(E.d.unique()); cut = dd[len(dd) // 2]
    E["half"] = np.where(E.d < cut, "h1", "h2")
    emit("parlay_cover", days=len(dd), cut=cut, legs=len(E), priced_legs=int(E.kid.isin(R.kid).sum()), with_pmkt=int(E.p_mkt.notna().sum()))
    sharp = ["pinnacle", "novig", "prophetx"]
    books = ["pinnacle", "novig", "prophetx", "draftkings", "fanduel", "betmgm", "caesars", "betrivers", "bovada"]
    W = {b: {b: 1} for b in books}
    W["mean_all"] = None
    W["median_all"] = "median"
    W["sharp_only"] = {b: 1 for b in sharp}
    W["exchange_mid"] = {"novig": 1, "prophetx": 1}
    W["sharp_w"] = {"novig": 7, "pinnacle": 1.4, "prophetx": 1.4, "draftkings": 1.4, "fanduel": 1, "betmgm": .5, "caesars": .5, "betrivers": .5, "bovada": .5}
    W["sharp_w2"] = {"novig": 3, "pinnacle": 3, "prophetx": 2, "draftkings": 1, "fanduel": 1, "betmgm": .5, "caesars": .5, "betrivers": .5, "bovada": .5}
    W["soft_only"] = {b: 1 for b in books if b not in sharp}
    win = (E.st.values == "W").astype(float); graded = E.st.isin(["W", "L"]).values
    mlt = E.mlt_.where(E.app.isin(MULT_APPS), 1.0).fillna(1.0).values
    ret = np.where(win > 0, mlt / E.app.map(BE).values - 1, -1.0)
    E["pkey"] = E.d + "|" + E.app + "|" + E.nk; E["day"] = pd.factorize(E.d, sort=True)[0]
    E["tb"] = pd.util.hash_pandas_object(E[["nk", "prop"]], index=False).values
    side = E.side.values
    Yo = np.where(side == "O", win, 1 - win)
    first = E[graded].drop_duplicates("kid")
    fk, fy = first.kid.values, Yo[graded][~E[graded].kid.duplicated().values]
    fpm = np.where(first.side.values == "O", first.p_mkt.values, 1 - first.p_mkt.values)
    fday = first.d.values; fprop = first["prop"].values
    cells, nvar, sels = [], 0, {}
    pw = E.pw.values
    METHODS = {"multiplicative": "mult_", "additive": "add_", "power": "pow_", "shin": "shin", "worst": "wo"}
    for age in (300, 900, 1e9):
        for width in (.05, .08, 9):
            F = R[(R.age <= age) & (R.vig <= width)]
            for wname, wt in W.items():
                G = F if wt is None or wt == "median" else F[F.book.isin(list(wt))]
                if not len(G):
                    continue
                wv = np.ones(len(G)) if wt is None or wt == "median" else G.book.map(wt).values.astype(float)
                cnt = np.bincount(G.kid.values, None, nk_)
                den = np.bincount(G.kid.values, wv, nk_)
                for meth, col in METHODS.items():
                    pu = None
                    if wt == "median":
                        po = np.full(nk_, np.nan); g_ = G.groupby("kid")[col].median(); po[g_.index.values] = g_.values
                        if meth == "worst":
                            pu = np.full(nk_, np.nan); g_ = G.groupby("kid").wu.median(); pu[g_.index.values] = g_.values
                    else:
                        with np.errstate(invalid="ignore", divide="ignore"):
                            po = np.bincount(G.kid.values, wv * G[col].values, nk_) / den
                            if meth == "worst":
                                pu = np.bincount(G.kid.values, wv * G.wu.values, nk_) / den
                    for minb in (1, 2, 3):
                        if isinstance(wt, dict) and len(wt) < minb:
                            continue
                        pm_ = np.where(cnt >= minb, po, np.nan)
                        pum = np.where(cnt >= minb, pu, np.nan) if meth == "worst" else 1 - pm_
                        nvar += 1
                        key = (wname, meth, age, width, minb)
                        q = pm_[fk]
                        ok = np.isfinite(q) & np.isfinite(fpm)
                        if ok.sum() < 300:
                            continue
                        l_ = ll(fy[ok], q[ok]); lm = ll(fy[ok], fpm[ok])
                        h1 = fday[ok] < cut
                        cell = dict(key=key, n=int(ok.sum()), ll=float(l_.mean()), d1=float((l_ - lm)[h1].mean()) if h1.any() else np.nan,
                                    d2=float((l_ - lm)[~h1].mean()) if (~h1).any() else np.nan)
                        p_leg = np.where(side == "O", pm_[E.kid.values], pum[E.kid.values])
                        value = p_leg * mlt / E.app.map(BE).values - 1
                        for app in BE:
                            am = E.app.values == app
                            idx = topn(E, value, am, 10, "both")
                            idx = idx[graded[idx]]
                            a_, b_ = idx[E.half.values[idx] == "h1"], idx[E.half.values[idx] == "h2"]
                            if len(a_) >= 60 and len(b_) >= 60:
                                cell[app] = (float(ret[a_].mean()), float(ret[b_].mean()), len(a_), len(b_))
                                sels[(key, app)] = idx
                        cells.append(cell)
            log("parlay age/width done", age, width, len(cells))
    emit("parlay_nvar", variants=nvar, scored=len(cells))
    good = [c for c in cells if c["n"] >= 2000 and np.isfinite(c["d1"])]
    for c in sorted(good, key=lambda c: c["d1"])[:8]:
        emit("parlay_cal_best", **{k: c[k] for k in ("key", "n", "ll", "d1", "d2")})
    for c in cells:
        w_, meth, age, width, minb = c["key"]
        if age == 1e9 and width == 9 and minb == 1:
            emit("parlay_cal", weight=w_, method=meth, n=c["n"], ll=c["ll"], d_vs_pmkt_h1=c["d1"], d_vs_pmkt_h2=c["d2"])
    for prop in ("points", "rebounds", "assists", "threes_made", "pra"):
        base_ok = (fprop == prop) & np.isfinite(fpm)
        for b in books:
            g_ = R[R.book == b].groupby("kid").mult_.mean()
            q = np.full(nk_, np.nan); q[g_.index.values] = g_.values
            ok = base_ok & np.isfinite(q[fk])
            if ok.sum() >= 150:
                v = boot_ratio(fday[ok], ll(fy[ok], q[fk][ok]) - ll(fy[ok], fpm[ok]), np.ones(ok.sum()), 800)
                emit("parlay_stat", prop=prop, book=b, n=int(ok.sum()), ll=float(ll(fy[ok], q[fk][ok]).mean()), d_vs_pmkt=v[0], lo=v[1], hi=v[2])
    for app in BE:
        cand = [(c[app][0], c["key"]) for c in cells if app in c]
        if not cand:
            continue
        cand.sort(key=lambda x: -x[0])
        h2 = np.array([c[app][1] for c in cells if app in c])
        k = cand[0][1]
        idx = sels[(k, app)]
        a_, b_ = idx[E.half.values[idx] == "h1"], idx[E.half.values[idx] == "h2"]
        v1 = boot_ratio(E.d.values[a_], ret[a_], np.ones(len(a_)), 1000)
        v2 = boot_ratio(E.d.values[b_], ret[b_], np.ones(len(b_)), 1000)
        am = E.app.values == app
        pb = topn(E, pw * mlt / E.app.map(BE).values - 1, am, 10, "both"); pb = pb[graded[pb]]
        ai = np.flatnonzero(am & (E.half.values == "h1"))
        grp = pd.factorize(E.d.astype(str) + E.side.astype(str))[0]
        order = ai[np.argsort(grp[ai], kind="stable")]
        cs = [sels[(kk, app)] for _, kk in cand]
        cs = [c[E.half.values[c] == "h1"] for c in cs]
        nulls = []
        for rep in range(100):
            perm = ai[np.lexsort((RNG.random(len(ai)), grp[ai]))]
            rr = ret.copy(); rr[order] = ret[perm]
            nulls.append(max(rr[c].mean() for c in cs))
        pb1, pb2 = pb[E.half.values[pb] == "h1"], pb[E.half.values[pb] == "h2"]
        emit("parlay_sel", app=app, cells=len(cand), best=list(k), h1=v1, h2=v2, median_all_cells_h2=float(np.median(h2)),
             share_cells_positive_both=float(np.mean([c[app][0] > 0 and c[app][1] > 0 for c in cells if app in c])),
             pw_h1=float(ret[pb1].mean()) if len(pb1) else None, pw_h2=float(ret[pb2].mean()) if len(pb2) else None,
             null_p95=float(np.quantile(nulls, .95)), p=float(np.mean(np.array(nulls) >= cand[0][0])))
        for label, ix in (("best", idx), ("pw", pb)):
            for struct, size in STRUCTS:
                if app == "underdog" and struct == "power" and size > 2:
                    continue
                o = slips_eval(E, ix, app, struct, size, E.half.values == "h2")
                if o and len(o) >= 5:
                    emit("parlay_struct", app=app, set=label, structure=f"{struct}{size}", period="h2", **risk(o, STAKE[app]))


# ================================================================= S4 PrizePicks real goblin / demon factor
def ppquote_stage(legs, lad):
    q = copy_df("""WITH q AS (SELECT quoted_at, legs, (power->'2'->>'2')::float8 pw FROM nba_market.pp_quote WHERE league=7 AND error IS NULL AND status=200
        AND n=2 AND jsonb_typeof(legs)='array' AND jsonb_typeof(power)='object')
        SELECT ((q.quoted_at::timestamptz) AT TIME ZONE 'America/Los_Angeles')::date::text d, extract(epoch from q.quoted_at::timestamptz)::bigint qt,
          l->>'name' player, l->>'stat' stat, (l->>'line')::float8 line, l->>'side' side, l->>'odds' odds, pw/3.0 r
        FROM q, jsonb_array_elements(q.legs) l
        WHERE (SELECT count(*) FROM jsonb_array_elements(q.legs) z WHERE z->>'odds'='standard')=1 AND l->>'odds'<>'standard'
          AND (SELECT count(DISTINCT z->>'game') FROM jsonb_array_elements(q.legs) z)=2""", dtype={"player": str})
    sm = {"points": "points", "rebounds": "rebounds", "assists": "assists", "3-pt made": "threes_made", "pts+rebs+asts": "pra",
          "pts+rebs": "pts_reb", "pts+asts": "pts_ast", "rebs+asts": "reb_ast", "steals": "steals", "blocked shots": "blocks", "blks+stls": "stocks",
          "turnovers": "turnovers"}
    q["prop"] = q.stat.str.lower().map(sm)
    q = q[q["prop"].notna()]
    q = q.assign(nk=q.player.map(nk_map(q.player.unique())), line=q.line.round(2),
                 side=np.where(q.side.str.lower().str[:1].isin(["o", "m"]), "O", "U"))
    q = q.sort_values("qt").drop_duplicates(["d", "nk", "prop", "line", "side"])
    E = legs[(legs.app == "prizepicks") & (legs.d >= "2026-10-01")].merge(q[["d", "nk", "prop", "line", "side", "qt", "r", "odds"]], on=["d", "nk", "prop", "line", "side"])
    E = E[(E.qt < E.tip.fillna(9e12)) & E.st.isin(["W", "L"])]
    emit("ppq_cover", quoted=len(q), matched=len(E), days=E.d.nunique(), factors=E.r.describe().to_dict(), odds=E.odds.value_counts().to_dict())
    if len(E) < 200:
        return
    E = E.merge(lad, on=["d", "nk", "prop", "line"], how="left")
    over = E.side.eq("O")
    E["p_lad_s"] = np.where(over, E.plad, 1 - E.plad); E["pex_s"] = np.where(over, E.pex, 1 - E.pex)
    be = .57735 / E.r
    ret = np.where(E.st == "W", 1 / be - 1, -1.0)
    days = sorted(E.d.unique()); cut = days[len(days) // 2]
    half = np.where(E.d < cut, "h1", "h2")
    cnt = 0
    for rk, p in (("pw", E.pw), ("mkt", E.p_mkt), ("lad", E.p_lad_s), ("ladex", E.pex_s), ("pw_lad", sig((logit(E.pw) + logit(E.p_lad_s)) / 2))):
        p = np.asarray(p, float)
        edge = p / be.values - 1
        for od in ("goblin", "demon", "any"):
            om = np.ones(len(E), bool) if od == "any" else (E.odds.values == od)
            for thr in (0.0, .05, .10):
                for topk in (6, 20, 999):
                    cnt += 1
                    s = pd.DataFrame({"d": E.d.values, "nk": E.nk.values, "e": edge, "i": np.arange(len(E)), "h": half})[om & (edge > thr)]
                    s = s.sort_values(["d", "e"], ascending=[True, False]).drop_duplicates(["d", "nk"]).groupby("d").head(topk)
                    for h in ("h1", "h2"):
                        i = s.i[s.h == h].values
                        if len(i) >= 100:
                            v = boot_ratio(E.d.values[i], ret[i], np.ones(len(i)), 800)
                            emit("ppq", ranker=rk, odds=od, thr=thr, top=topk, half=h, n=len(i), hit=float((E.st.values[i] == "W").mean()),
                                 be=float(be.values[i].mean()), roi=v[0], lo=v[1], hi=v[2])
    emit("ppq_nvar", variants=cnt)


# ================================================================= S5 production ledger
def ledger_stage(legs):
    s = copy_df("""SELECT game_date::text d, app, player, prop, side, line, p, p_x_m, gate_pass::int gp, coalesce(gate_cell,false)::int gc, v_cell,
        app_line FROM nba_score.price_shop_ledger WHERE game_date>='2026-10-01'""", dtype={"player": str})
    emit("ledger_cover", rows=len(s), apps=s.app.value_counts().to_dict(), props=s["prop"].value_counts().head(8).to_dict(), sides=s.side.value_counts().to_dict())
    s = s.assign(nk=s.player.map(nk_map(s.player.dropna().unique())), app=s.app.str.lower(),
                 side=np.where(s.side.str.lower().str[:1].isin(["o", "m", "h"]), "O", "U"), line=s.app_line.fillna(s.line).astype(float).round(2))
    s["prop"] = s["prop"].str.replace("player_", "", regex=False).replace(PROP)
    s = s.sort_values("p_x_m", ascending=False).drop_duplicates(["d", "app", "nk", "prop", "line", "side"])
    J = s.merge(legs[["d", "app", "nk", "prop", "line", "side", "st", "mlt_"]], on=["d", "app", "nk", "prop", "line", "side"])
    J = J[J.st.isin(["W", "L"]) & J.app.isin(list(BE))]
    emit("ledger_match", matched=len(J), by_app=J.app.value_counts().to_dict())
    if not len(J):
        return
    m = J.mlt_.where(J.app.isin(MULT_APPS), 1.0).fillna(1.0)
    J = J.assign(ret=np.where(J.st == "W", m / J.app.map(BE) - 1, -1.0))
    for app, g in J.groupby("app"):
        for nm, f, score in (("p_x_m top10", g.d.notna(), "p_x_m"), ("p top10", g.d.notna(), "p"), ("gate_pass", g.gp == 1, "p_x_m"), ("gate_cell", g.gc == 1, "v_cell")):
            h = g[f].sort_values(["d", score], ascending=[True, False]).drop_duplicates(["d", "nk"]).groupby("d").head(10)
            if len(h) >= 60:
                v = boot_ratio(h.d.values, h.ret.values, np.ones(len(h)), 800)
                emit("ledger_top", app=app, rule=nm, n=len(h), days=h.d.nunique(), hit=float((h.st == "W").mean()), roi=v[0], lo=v[1], hi=v[2])


def write_out():
    with connect() as c:
        c.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_sharp9_out (run_id text, seq int, section text, payload jsonb, built_at timestamptz default now())")
        rid = os.environ.get("GITHUB_RUN_ID", "local")
        c.execute("DELETE FROM nba_research.x2_sharp9_out WHERE run_id=%s", (rid,))
        with c.cursor() as cur:
            cur.executemany("INSERT INTO nba_research.x2_sharp9_out (run_id,seq,section,payload) VALUES (%s,%s,%s,%s)",
                            [(rid, i, s, j.replace("NaN", "null").replace("-Infinity", "null").replace("Infinity", "null")) for i, (s, j) in enumerate(OUT)])
    log("written", len(OUT))


def safe(fn, *a):
    try:
        return fn(*a)
    except Exception:  # noqa: BLE001
        import traceback
        traceback.print_exc()
        emit("error", stage=fn.__name__, err=traceback.format_exc()[-600:])


def main():
    legs = load_legs()
    log("legs total", len(legs))
    lad = ladder_stage(legs)
    log("ladder fits", len(lad))
    L = legs.merge(lad, on=["d", "nk", "prop", "line"], how="left")
    L = L.merge(disc_keys(), on=["d", "nk", "prop", "line"], how="left")
    L.loc[L.app.ne("prizepicks"), "disc"] = np.nan
    emit("cover", legs=len(L), with_ladder=float(L.plad.notna().mean()), with_pmkt=float(L.p_mkt.notna().mean()),
         with_pw=float(L.pw.notna().mean()), discounted_pp_removed=int(L.disc.notna().sum()))
    for (a, s), g in L.assign(season=L.d.map(season_of)).groupby(["app", "season"]):
        emit("cover_app", app=a, season=s, legs=len(g), ladder=float(g.plad.notna().mean()), pmkt=float(g.p_mkt.notna().mean()),
             ladder_only=float((g.plad.notna() & g.p_mkt.isna()).mean()), rungs_med=float(g.nr.median()) if g.plad.notna().any() else None)
    U = unique_outcomes(L)
    features(U)
    beta, cols = clv_model(U)
    fitted = models_stage(U, beta, cols)
    del U
    E = L[L.disc.isna() & eligible(L) & L.plad.notna()].reset_index(drop=True)
    T = side_frame(E)
    T["per"] = T.d.map(per_of)
    days = sorted(T.d[T.d >= "2026-10-01"].unique()); cut = days[len(days) // 2]
    T["half"] = np.where(T.d < "2026-10-01", "", np.where(T.d < cut, "h1", "h2"))
    T["day"] = pd.factorize(T.d, sort=True)[0]
    T["pkey"] = T.d + "|" + T.app + "|" + T.nk
    T["tb"] = pd.util.hash_pandas_object(T[["nk", "prop"]], index=False).values
    emit("split", cut_2627=cut, eligible=len(T), by_app=T.app.value_counts().to_dict())
    P, ex = scores(T, fitted, beta, cols)
    V = variants(T, P, ex)
    best = select_stage(T, ex, V)
    safe(structures_stage, T, V, best)
    safe(ud_as_paid, T, V)
    safe(sample_slips, T, V)
    write_out()
    del T, V, P, ex
    safe(parlay_stage, legs, lad)
    write_out()
    safe(ppquote_stage, legs, lad)
    safe(ledger_stage, legs)
    write_out()


if __name__ == "__main__":
    main()
