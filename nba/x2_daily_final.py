#!/usr/bin/env python3
"""X2 DAILY FINAL: final HP and final score for every posted leg, before first tip, with the code that built the history.
Docs: nba/research/X2_DAILY_SCORING.md. Writes ONLY nba_research.x2_daily_* tables; its additional output, final scoring v2
(nba/x2_final2.py), also writes nba_research.x2_final2_*.

Scoring = research_x2_final.build + final_of (imported, unmodified) with that month's stored walk-forward parameters.
Availability = x2_daily_avail (strict per-leg cut-off). Baseline = nba_research.x2_base2 where it has the date; otherwise the
INTERIM daily baseline nba_research.x2_daily_base: the research_x2_base2 formula (functions imported, unmodified) with the month's
models fitted once on games before the 1st of that month.

env: TASKS = comma list run in order: auto | bundle:YYYY-MM | base:DATE | pre:DATE | score:DATE | replay:DATE | verify"""
import hashlib, io, json, os, pickle, sys, time, traceback, zlib
import numpy as np, pandas as pd
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import x2_daily_avail as A
import research_x2_final as F
import research_x2_base2 as B2
import research_x2_legs_build as LB
import nba_names as NN

T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
R = "nba_research."
PINS = {"research_x2_final.py": "61744b37", "research_x2_base2.py": "45901846", "research_x2_avail.py": "15ec67a4"}
KEEP_DATES = 30
MINBUNDLE = 1

DDL = [
    f"""CREATE TABLE IF NOT EXISTS {R}x2_daily_runs (run_id bigint generated always as identity primary key, game_date date, stage text not null,
        rows int, duration_s real, status text not null, error text, info jsonb, computed_at timestamptz not null default now(), github_run_id text)""",
    f"""CREATE TABLE IF NOT EXISTS {R}x2_daily_base (game_date date not null, player_id int not null, game_id int not null, asof_universe boolean not null,
        exp_min real, mean real[], phi real[], box_through date, built_at timestamptz not null default now(), primary key (game_date, player_id, game_id))""",
    f"CREATE TABLE IF NOT EXISTS {R}x2_daily_base_cal (prop_id smallint, month text, mu_bin smallint, mu_from real, n int, g real[], primary key (month, prop_id, mu_bin))",
    f"CREATE TABLE IF NOT EXISTS {R}x2_daily_models (month text primary key, bundle bytea not null, info jsonb, fitted_at timestamptz not null default now())",
    f"CREATE TABLE IF NOT EXISTS {R}x2_daily_params (month text not null, base_src text not null, data jsonb not null, copied_at timestamptz not null default now(), primary key (month, base_src))",
    f"""CREATE TABLE IF NOT EXISTS {R}x2_daily_final (game_date date not null, app text not null, name_key text not null, player_id int, prop text not null,
        line real not null, side "char" not null, ltype text not null, game_id text, snapshot_ts timestamptz, tip_utc timestamptz, mult real,
        p_mkt real, p_mkt_strict real, p_core real, p_adj real, hp double precision, score double precision, hp_hist double precision, score_hist double precision,
        break_even real, base_src text not null, params_month text not null, pre_tip boolean not null, computed_at timestamptz not null default now())""",
    f"CREATE INDEX IF NOT EXISTS x2_daily_final_d ON {R}x2_daily_final (game_date, app)",
]

def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); c.execute("SET statement_timeout='900s'")
    for s in DDL: c.execute(s)
    return c

def one(c, sql, p=None):
    r = c.execute(sql, p).fetchone()
    return None if r is None else r[0]

def clean(o):
    if isinstance(o, dict): return {str(k): clean(v) for k, v in o.items()}
    if isinstance(o, (list, tuple)): return [clean(v) for v in o]
    if isinstance(o, (np.integer,)): return int(o)
    if isinstance(o, (float, np.floating)): return None if o != o else float(o)
    if isinstance(o, (np.bool_,)): return bool(o)
    return o if isinstance(o, (str, int, bool, type(None))) else str(o)

def runlog(c, date, stage, status, t0, rows=None, error=None, info=None):
    c.execute(f"INSERT INTO {R}x2_daily_runs (game_date, stage, rows, duration_s, status, error, info, github_run_id) VALUES (%s,%s,%s,%s,%s,%s,%s,%s)",
              (date, stage, rows, round(time.time() - t0, 1), status, error, json.dumps(clean(info or {})), os.environ.get("GITHUB_RUN_ID")))
    log("RUN", stage, date, status, "rows", rows, json.dumps(clean(info or {}))[:3000])

def code_check():
    out = {}
    for f, pin in PINS.items():
        b = open(os.path.join(HERE, f), "rb").read()
        sha = hashlib.sha1(b"blob %d\0" % len(b) + b).hexdigest()[:8]
        if sha != pin: out[f] = f"changed since pinned: {sha} != {pin}"; print(f"::warning::{f} blob {sha} differs from the pinned {pin}", flush=True)
    return out

# ------------------------------------------------------------------ stored availability models (x2_daily_avail.MODEL_STORE)
def model_store(c):
    def load(m):
        b = one(c, f"SELECT bundle FROM {R}x2_daily_models WHERE month=%s", (f"avail:{m}",))
        return None if b is None else pickle.loads(zlib.decompress(bytes(b)))
    def save(m, sp_mean, model):
        c.execute(f"INSERT INTO {R}x2_daily_models (month, bundle) VALUES (%s,%s) ON CONFLICT (month) DO NOTHING", (f"avail:{m}", zlib.compress(pickle.dumps((sp_mean, model)))))
    return load, save

# ================================================================== interim baseline (research_x2_base2 formula)
_B2 = {}
def b2_data():
    if "h" not in _B2:
        c = B2.conn(); h, t, p, pos = B2.load(c); h, t = B2.prep(h, t, p, pos); _B2.update(c=c, h=h, t=t); log("base2 data", len(h), "appearances to", str(h.d.max().date()))
    return _B2["c"], _B2["h"], _B2["t"]

def rate_X(B, s, j, mp, FX, F_, allr, C):
    ofc = .5 * FX["of"][:, j] + .5 * FX["ofp"][:, j]; mu0 = np.maximum(mp * FX["rs"][:, j] * ofc, .01)
    X = np.column_stack([np.log(mu0), mp, FX["rs"][:, j] * 36, FX["of"][:, j], FX["ofp"][:, j], *[FX["R"][int(x)][:, j] for x in B2.HL], FX["mg"][s], FX["vr"][s], allr, C]).astype(np.float32)
    X[~np.isfinite(X)] = np.nan
    return mu0, X

def phi_X(s, mu, mp, FX, F_):
    return np.column_stack([np.log(np.maximum(mu, .01)), mp, mu / np.maximum(mp, 1), FX["vr"][s], F_[["min_sd", "min_ew20", "st_ew20", "career", "since_gap", "missed", "posc", "mis", "newteam"]].values]).astype(np.float32)

def bundle(c, month):
    """fit the month's models once (all training rows dated before the 1st of the month), as research_x2_base2.main does"""
    t0 = time.time(); c2, h, t = b2_data(); T = pd.Period(month, "M")
    rows = B2.universe(h, t)
    cfg0 = {s: (2, 150.) for s in B2.ALLS}
    F0 = B2.features(h, t, rows, cfg0)
    y = rows.merge(h[["pid", "gid", "min", "starter"] + B2.PROPS], on=["pid", "gid"], how="left"); played = y["min"].notna().values
    D = pd.to_datetime(rows.d); sel = played & (D >= "2023-12-01").values & (D < "2025-10-01").values & (F0["ix"] >= 0)
    mhat = F0["F"].min_ew10.values; J = F0["ix"][sel]; cfg = {}
    for j, s in enumerate(B2.ALLS):
        ys = y[s].values[sel]; g = ~np.isnan(ys); best = None
        for a in range(len(B2.HL)):
            for K in B2.KS:
                mu = (F0["S"][J, a, j] + K * F0["pr"][sel, j]) / (F0["W"][J, a, j] + K) * mhat[sel]; v = B2.dev(ys[g], mu[g]).mean()
                if best is None or v < best[0]: best = (v, a, K)
        cfg[s] = (best[1], best[2])
    del F0
    FX = B2.features(h, t, rows, cfg); log("features done")
    F_ = FX["F"]; ym = D.dt.to_period("M"); N = len(rows)
    folds = [m for m in sorted(ym.unique()) if pd.Period("2023-12", "M") <= m <= T]
    if T not in folds: folds.append(T)
    age = lambda f0: .5 ** (((f0 - D).dt.days.values) / 500.)
    mp = np.where(np.isnan(F_.min_ew10), 12., F_.min_ew10).astype(float); isoof = np.zeros(N, bool); ymin = y["min"].values; XM = F_[B2.MINF].values
    bm = None
    for f in folds:
        f0 = f.start_time; tr = played & (D < f0).values; te = (ym == f).values
        m = B2.lgbm(XM[tr], ymin[tr], {"objective": "regression"}, 250, age(f0)[tr])
        if te.any(): mp[te] = np.clip(m.predict(XM[te]), 1, 42)
        isoof |= te
        if f == T: bm = m.model_to_string()
    log("minutes done")
    si = {s: j for j, s in enumerate(B2.ALLS)}; MU = {}; W = {}; rm = {}
    allr = np.column_stack([FX["R"][20][:, si[s]] for s in B2.BASE]); C = F_[B2.CTX].values
    for s in B2.ALLS:
        mu0, X = rate_X(None, s, si[s], mp, FX, F_, allr, C); mu = mu0.copy(); ys = y[s].values
        for f in folds:
            f0 = f.start_time; tr = played & (D < f0).values & ~np.isnan(ys) & np.isfinite(mu0); te = (ym == f).values & np.isfinite(mu0)
            b = B2.lgbm(X[tr], ys[tr], {"objective": "poisson"}, 150, age(f0)[tr], np.log(mu0[tr]))
            if te.any(): mu[te] = mu0[te] * np.exp(b.predict(X[te], raw_score=True))
            if f == T: rm[s] = b.model_to_string()
        base = isoof & played & ~np.isnan(ys) & np.isfinite(mu0); g = base & (rows.season == "2024-25").values & (mp >= 12)
        d = [B2.dev(ys[g], v[g]).mean() for v in (mu0, mu, .5 * mu0 + .5 * mu)]
        w = 1. if d[1] <= d[2] else .5
        if d[0] < min(d[1], d[2]): w = 0.
        W[s] = w; MU[s] = w * mu + (1 - w) * mu0
    log("rates done")
    for cn, w in B2.COMBO.items(): MU[cn] = np.maximum(sum(MU[k] * v for k, v in w.items()), .05)
    pm = {}; PHI = {}
    for s in B2.PROPS:
        ys = y[s].values; mu = MU[s]; r2 = (ys - mu) ** 2 / np.maximum(mu, .05); lab = isoof & played & ~np.isnan(ys) & np.isfinite(mu)
        X = phi_X(s, mu, mp, FX, F_); tr = lab & (ym < T).values; te = (ym == T).values
        cap = np.quantile(r2[tr], .999); lo = 1.02 if s != "fantasy" else .3
        b = B2.lgbm(X[tr], np.minimum(r2[tr], cap) + 1e-3, {"objective": "gamma", "num_leaves": 7, "min_data_in_leaf": 400}, 80)
        ph = np.full(N, np.nan)
        if te.any(): ph[te] = np.clip(b.predict(X[te]), lo, 25)
        pm[s] = (b.model_to_string(), lo); PHI[s] = ph
    log("dispersion done")
    info = dict(month=month, train_rows=int((played & (D < T.start_time).values).sum()))
    if not one(c, f"SELECT count(*) FROM {R}x2_base2_cal WHERE month=%s", (month,)):
        _, _, _, CAL = B2.dist(y, MU, mp, F_, FX, played, isoof, folds, ym, D)
        with c.transaction(), c.cursor() as cur:
            cur.execute(f"DELETE FROM {R}x2_daily_base_cal WHERE month=%s", (month,))
            for x in CAL:
                if x[1] == month:
                    cur.execute(f"INSERT INTO {R}x2_daily_base_cal VALUES (%s,%s,%s,%s,%s,%s)", (x[0], x[1], x[2], x[3], x[4], [float(v) for v in x[5]]))
        info["calibration"] = "new maps stored"
    blob = zlib.compress(pickle.dumps(dict(cfg=cfg, W=W, minutes=bm, rates=rm, phi=pm, month=month)))
    c.execute(f"INSERT INTO {R}x2_daily_models (month, bundle, info) VALUES (%s,%s,%s) ON CONFLICT (month) DO UPDATE SET bundle=EXCLUDED.bundle, info=EXCLUDED.info, fitted_at=now()", (month, blob, json.dumps(clean(info))))
    # agreement of the refit with the stored research backfill for this month (same rows)
    m = (ym == T).values & (mp >= 8)
    if m.any():
        r = rows[m]; mine = pd.DataFrame(dict(d=D[m].dt.strftime("%Y-%m-%d").values, pid=r.pid.values, gid=r.gid.values, i=np.flatnonzero(m)))
        S = F.q(c, f"SELECT game_date d, player_id pid, game_id gid, exp_min, mean, phi FROM {R}x2_base2 WHERE game_date>='{T.start_time.date()}' AND game_date<='{T.end_time.date()}'")
        if len(S):
            j = mine.merge(S, on=["d", "pid", "gid"]); i = j.i.values; n = len(B2.PROPS)
            fmt = lambda Z: np.array([[float(f"{v:.4g}") if np.isfinite(v) else np.nan for v in row] for row in Z])
            a_mu = fmt(np.column_stack([MU[s][i] for s in B2.PROPS])); a_ph = fmt(np.column_stack([PHI[s][i] for s in B2.PROPS]))
            b_mu = F.parse_arr(j["mean"], n); b_ph = F.parse_arr(j["phi"], n)
            info["refit_vs_x2_base2"] = dict(rows=len(j), max_abs_mean=np.nanmax(np.abs(a_mu - b_mu)), share_mean_equal=np.mean(np.isclose(a_mu, b_mu, rtol=0, atol=1e-9, equal_nan=True)),
                                             max_abs_phi=np.nanmax(np.abs(a_ph - b_ph)), share_phi_equal=np.mean(np.isclose(a_ph, b_ph, rtol=0, atol=1e-9, equal_nan=True)),
                                             max_abs_exp_min=np.max(np.abs(np.round(mp[i], 2) - j.exp_min.values)))
    c.execute(f"UPDATE {R}x2_daily_models SET info=%s WHERE month=%s", (json.dumps(clean(info)), month))
    runlog(c, None, f"bundle:{month}", "ok", t0, len(info), info=info)

def get_bundle(c, month):
    b = one(c, f"SELECT bundle FROM {R}x2_daily_models WHERE month=%s", (month,))
    if b is None:
        bundle(c, month); b = one(c, f"SELECT bundle FROM {R}x2_daily_models WHERE month=%s", (month,))
    return pickle.loads(zlib.decompress(bytes(b)))

def live_rows(h, t, sched, D):
    """as-of candidates of a slate (research_x2_base2.universe applied to games not played yet): latest appearance before D was
    for this team and within the team's last 20 games"""
    last = h.sort_values(["pid", "d"]).drop_duplicates("pid", keep="last")
    ti = {int(tid): g.sort_values("d") for tid, g in t.groupby("tid")}
    out = []
    for g in sched.itertuples():
        gid = int(g.game_id); tids = (g.tid_h, g.tid_a)
        for tid, opp, home in ((tids[0], tids[1], 1), (tids[1], tids[0], 0)):
            tg = ti[tid]; idx = dict(zip(tg.gid, range(len(tg)))); n = len(tg)
            for pid, pg in last[last.tid == tid][["pid", "gid"]].itertuples(index=False):
                i = idx.get(pg)
                if i is not None and n - i <= 20:
                    out.append((pid, tid, gid, D, opp, home, A.season_of(D)))
    return pd.DataFrame(out, columns=["pid", "tid", "gid", "d", "opp", "home", "season"]).assign(uni=1).sort_values(["pid", "d"]).reset_index(drop=True)

def base_predict(c, D):
    D = pd.Timestamp(D); M = get_bundle(c, D.strftime("%Y-%m")); c2, h, t = b2_data()
    import lightgbm as lgb
    hb = h[h.d < D]; tb = t[t.d < D]
    s = A.schedule(c, [D])
    ids = F.q(c, f"SELECT game_id::text game_id, right(home_team_id,10)::bigint tid_h, right(away_team_id,10)::bigint tid_a FROM nba_calendar.slate_games WHERE game_date='{D.date()}'")
    ids["game_id"] = ids.game_id.map(lambda x: str(x).zfill(10)); s["game_id"] = s.game_id.map(lambda x: str(x).zfill(10))
    s = s.merge(ids, on="game_id")
    rows = live_rows(hb, tb, s, D)
    assert A.season_of(hb.d.max()) == str(hb.season.iloc[hb.d.values.argmax()]), "season label format differs"
    FX = B2.features(hb, tb, rows, M["cfg"]); F_ = FX["F"]
    bst = lambda x: lgb.Booster(model_str=x)
    mp = np.clip(bst(M["minutes"]).predict(F_[B2.MINF].values), 1, 42)
    si = {a: j for j, a in enumerate(B2.ALLS)}; allr = np.column_stack([FX["R"][20][:, si[a]] for a in B2.BASE]); C = F_[B2.CTX].values
    MU = {}
    for a in B2.ALLS:
        mu0, X = rate_X(None, a, si[a], mp, FX, F_, allr, C); w = M["W"][a]
        MU[a] = w * (mu0 * np.exp(bst(M["rates"][a]).predict(X, raw_score=True))) + (1 - w) * mu0
    for cn, w in B2.COMBO.items(): MU[cn] = np.maximum(sum(MU[k] * v for k, v in w.items()), .05)
    PHI = {a: np.clip(bst(M["phi"][a][0]).predict(phi_X(a, MU[a], mp, FX, F_)), M["phi"][a][1], 25) for a in B2.PROPS}
    k = mp >= 8; r = rows[k].reset_index(drop=True)
    Zm = np.column_stack([MU[a][k] for a in B2.PROPS]); Zp = np.column_stack([PHI[a][k] for a in B2.PROPS])
    arr = lambda v: "{" + ",".join(f"{x:.4g}" if np.isfinite(x) else "NULL" for x in v) + "}"
    out = pd.DataFrame(dict(d=D.strftime("%Y-%m-%d"), pid=r.pid.values, gid=r.gid.values, exp_min=[float(f"{v:.2f}") for v in mp[k]],
                            mean=[arr(v) for v in Zm], phi=[arr(v) for v in Zp])).drop_duplicates(["d", "pid"])
    return out, str(hb.d.max().date())

def base_stage(c, D):
    t0 = time.time(); D = str(pd.Timestamp(D).date())
    if one(c, f"SELECT 1 FROM {R}x2_base2 WHERE game_date=%s LIMIT 1", (D,)):
        return
    box = str(one(c, "SELECT max(game_date) FROM nba_stats.player_game_log WHERE game_date<%s AND min>0", (D,)))
    have = c.execute(f"SELECT max(box_through), count(*) FROM {R}x2_daily_base WHERE game_date=%s", (D,)).fetchone()
    if have[1] and str(have[0]) == box:
        return
    first = A.schedule(c, [D]).tip.min()
    if have[1] and pd.Timestamp.now(tz="UTC") >= first:
        runlog(c, D, "base", "kept_pre_tip_rows", t0, have[1]); return
    last_slate = str(one(c, "SELECT max(game_date) FROM nba_calendar.slate_games WHERE game_date<%s AND game_date<current_date", (D,)))
    out, through = base_predict(c, D)
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"DELETE FROM {R}x2_daily_base WHERE game_date=%s", (D,))
        with cur.copy(f"COPY {R}x2_daily_base (game_date,player_id,game_id,asof_universe,exp_min,mean,phi,box_through) FROM STDIN") as cp:
            for r in out.itertuples(index=False):
                cp.write(f"{r.d}\t{r.pid}\t{r.gid}\tt\t{r.exp_min}\t{r.mean}\t{r.phi}\t{through}\n")
    stale = last_slate not in ("None", through)
    if stale: print(f"::warning::box scores end {through}, last played slate is {last_slate}", flush=True)
    runlog(c, D, "base", "stale_box_scores" if stale else "ok", t0, len(out), info=dict(box_through=through, last_slate=last_slate, source="interim base2 formula"))

# ================================================================== legs, price stamp, scoring
LEGCOLS = F.LEGCOLS + ", game_id::text gid, snapshot_ts::text snap, commence_time::text ct"
def load_legs(c, D):
    L = F.q(c, f"SELECT {LEGCOLS} FROM {F.LEGS} WHERE game_date='{D}' AND playable AND line_type<>'promo'")
    L["gid"] = L.gid.map(lambda x: None if x != x else str(int(float(x))).zfill(10))
    return L.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)

def strict_price(c, D, L, first_tip):
    """p_mkt using only sportsbook rows stamped at or before the leg's own board snapshot; unchanged where all of them were"""
    day = pd.Timestamp(D).date()
    b = LB.pull_board(c, day, day, LB.BOOKS)          # the builder's own read (canonical order, Bovada exclusion)
    out = L.p_mkt.values.astype(float).copy()
    stats = dict(priced=int(np.isfinite(out).sum()), unchanged=0, recomputed=0, dropped_late=0, dropped_unmatched=0)
    if not len(b):
        out[:] = np.nan; stats["dropped_unmatched"] = stats["priced"]; return out, stats
    for k in ("snapshot_ts", "fetched_at", "commence_time"): b[k] = pd.to_datetime(b[k], utc=True, format="ISO8601")
    b["tip"] = b.commence_time; b["first_tip"] = first_tip
    pid = dict(zip(L.nk[L.pid.notna()], L.pid[L.pid.notna()]))
    def who_of(p):
        n = NN.norm_name(p); i = pid.get(n, pid.get(LB.OVERRIDES.get(n)))
        return n if i is None else str(int(i))
    names = {p: who_of(p) for p in b.player.unique()}
    b["who"] = b.player.map(names)
    live = b.event_id.astype(str).str.startswith("live-")
    b["stamp"] = b.fetched_at.where(live, b.snapshot_ts)

    def bookmap(raw):
        """(player, prop, line) -> [(over probability, capture time)], one entry per book; the builder's own capture rule and devig"""
        x = LB.select_capture(raw)
        pr = pd.to_numeric(x.price, errors="coerce").astype(float)
        with np.errstate(divide="ignore", invalid="ignore"):
            x["ip"] = np.where(pr > 0, 100 / (pr + 100), -pr / (-pr + 100))
        x = x[pr.notna() & (pr > -100000) & (pr != 0)].copy()
        x["base"] = x.market_key.map(LB.base_market); x["s"] = x.side.map(LB.side_of)
        x = LB.one_quote_per_side(x, ["game_date", "who", "base", "line", "book"]).copy()        # the builder's source rule
        x["prop"] = x.base.map(LB.prop_of)
        w = x.set_index(["who", "prop", "line", "book", "s"])
        w = w[~w.index.duplicated()][["ip", "cap"]].unstack("s")
        out_ = {}
        if ("ip", "O") not in w or ("ip", "U") not in w: return out_
        w = w.dropna()
        for (who, prop, line, _), o, u, co, cu in zip(w.index, w[("ip", "O")], w[("ip", "U")], w[("cap", "O")], w[("cap", "U")]):
            out_.setdefault((who, prop, round(float(line), 2)), []).append((o / (o + u), max(co, cu)))
        return out_

    full = bookmap(b); asof = {}
    snap = pd.to_datetime(L.snap, utc=True, format="ISO8601")
    for i, (p, nk, prop, line, side, ts) in enumerate(zip(L.pid, L.nk, L["prop"], L.line, L.side, snap)):
        if not np.isfinite(out[i]): continue
        k = (str(int(p)) if p == p else nk, prop, round(float(line), 2))
        x = full.get(k)
        if x and not pd.isna(ts) and all(cap <= ts for _, cap in x):
            stats["unchanged"] += 1; continue
        ok = []
        if not pd.isna(ts):                      # the books' latest capture at or before this leg's board snapshot
            if ts not in asof:
                sub = b[b.stamp <= ts]
                asof[ts] = bookmap(sub) if len(sub) else {}
            ok = [po for po, cap in asof[ts].get(k, []) if cap <= ts]
        if ok:
            m = float(np.mean(ok)); out[i] = m if side == "O" else 1 - m; stats["recomputed"] += 1
        else:
            out[i] = np.nan; stats["dropped_late" if x else "dropped_unmatched"] += 1
    return out, stats

def params(c, month):
    if not one(c, f"SELECT 1 FROM {R}x2_daily_params LIMIT 1"):
        c.execute(f"INSERT INTO {R}x2_daily_params (month, base_src, data) SELECT data->>'month', data->>'base', data FROM {R}x2_final_out WHERE section='params'")
    base = os.environ.get("PARAMS_BASE", R + "x2_base2")
    r = c.execute(f"SELECT month, data FROM {R}x2_daily_params WHERE month<=%s AND base_src=%s ORDER BY month DESC LIMIT 1", (month, base)).fetchone()
    return r[0], r[1]

def base_source(c, D):
    env = os.environ.get("BASE_TABLE")
    if env: return env
    return R + ("x2_base2" if one(c, f"SELECT 1 FROM {R}x2_base2 WHERE game_date=%s LIMIT 1", (D,)) else "x2_daily_base")

def load_base(c, D, src):
    F.BASE_TABLE = src; F.BASE_PROPS = R + "x2_base2_props"
    F.BASE_CAL = f"(SELECT prop_id, month, mu_bin, mu_from, g FROM {R}x2_base2_cal UNION ALL SELECT prop_id, month, mu_bin, mu_from, g FROM {R}x2_daily_base_cal d WHERE NOT EXISTS (SELECT 1 FROM {R}x2_base2_cal z WHERE z.month=d.month)) z"
    return F.load_base(c, f"game_date='{D}'")

def score_frame(L, B, P, av_by_rank, rank):
    """research build + final_of; legs of each cut-off version are priced with the minutes known at that cut-off"""
    out = {k: np.full(len(L), np.nan) for k in ("hp", "be", "score", "p_core", "p_adj")}; lt = None
    for r in sorted(set(rank)):
        B["av"] = av_by_rank[r]
        S = F.build(L, B, P["phid"])
        hp, be, sc = F.final_of(S, F.deser(P["c"]), F.deser(P["r"]), P["design"])
        m = rank == r
        o = (S.side == "O").values
        for k, v in (("hp", hp), ("be", be), ("score", sc), ("p_core", np.where(o, S.p_core, 1 - S.p_core)), ("p_adj", np.where(o, S.p_adj, 1 - S.p_adj))):
            out[k][m] = np.asarray(v, float)[m]
        lt = S.ltype.values
    out["ltype"] = lt
    return out

def avail_frame(av, D):
    return av.assign(d=D, pid=av.pid.astype("int64"))[["d", "pid", "e_min", "p_play"] + A.XCOLS].drop_duplicates(["d", "pid"])

def score(c, D, mode):
    """mode live: writes rows of games not yet tipped (pre_tip true); replay: a past date with the same code, pre_tip false"""
    t0 = time.time(); D = str(pd.Timestamp(D).date()); now = pd.Timestamp.now(tz="UTC")
    sched = A.schedule(c, [D])
    if not len(sched): runlog(c, D, mode, "no_slate", t0, 0); return
    first = sched.tip.min()
    tips = dict(zip(sched.game_id.map(lambda x: str(x).zfill(10)), sched.tip))
    sched["game_id"] = sched.game_id.map(lambda x: str(x).zfill(10))
    L = load_legs(c, D)
    if not len(L):
        late = mode == "live" and now >= first - pd.Timedelta(minutes=5)
        if late: print(f"::error::missed_pre_tip {D}: no legs in x2_legs and first tip is {first}", flush=True)
        runlog(c, D, mode, "missed_pre_tip" if late else "no_legs", t0, 0, info=dict(first_tip=str(first))); return
    tip = pd.to_datetime(pd.Series([tips.get(g) for g in L.gid], index=L.index), utc=True)
    tip = tip.fillna(pd.to_datetime(L.ct, utc=True, format="ISO8601")).fillna(first)
    live = mode == "live"
    keep = (tip > now).values if live else np.ones(len(L), bool)
    if live and not keep.any():
        print(f"::error::missed_pre_tip {D}: every game had tipped before scoring", flush=True)
        runlog(c, D, mode, "missed_pre_tip", t0, 0, info=dict(first_tip=str(first), legs=len(L))); return
    if not live and one(c, f"SELECT 1 FROM {R}x2_daily_final WHERE game_date=%s AND pre_tip LIMIT 1", (D,)):
        runlog(c, D, mode, "refused_has_pre_tip_rows", t0, 0); return
    src = base_source(c, D)
    if src.endswith("x2_daily_base"): base_stage(c, D)
    B = load_base(c, D, src)
    if not len(B["t"]):
        print(f"::error::no baseline rows for {D} in {src}", flush=True); runlog(c, D, mode, "no_baseline", t0, 0); return
    month, P = params(c, D[:7])
    if month != D[:7]: print(f"::warning::no parameters for {D[:7]}: using {month} (monthly refit not done)", flush=True)
    # availability at each leg's own board snapshot
    snap = pd.to_datetime(L.snap, utc=True, format="ISO8601")
    snap = snap.fillna(snap.min()).map(lambda x: min(x, now))
    gid = [g if g in tips else None for g in L.gid]
    cuts = {}
    for g, s in zip(gid, snap):
        if g is not None: cuts.setdefault(g, set()).add(s)
    av, vmap = A.compute(c, sched, cuts, "strict")
    A.write(c, av, "leg")
    order = {g: list(dict.fromkeys(vmap[(g, s)] for s in sorted(v))) for g, v in cuts.items()}
    rank = np.array([0 if g is None else order[g].index(vmap[(g, s)]) for g, s in zip(gid, snap)])
    av_by_rank = {}
    for r in sorted(set(rank)):
        pick = {g: k[min(r, len(k) - 1)] for g, k in order.items()}
        sel = [pick.get(g, None) == k for g, k in zip(av.gid, av.cut)]
        av_by_rank[r] = avail_frame(av[sel], D)
    pm, ps = strict_price(c, D, L, first)
    hist = score_frame(L, B, P, av_by_rank, rank)
    S = score_frame(L.assign(p_mkt=pm, n_books=np.where(np.isfinite(pm), L.n_books, np.nan)), B, P, av_by_rank, rank)
    now2 = pd.Timestamp.now(tz="UTC")
    if live: keep = (tip > now2).values
    with c.transaction(), c.cursor() as cur:
        if live: cur.execute(f"DELETE FROM {R}x2_daily_final WHERE game_date=%s AND tip_utc>%s", (D, now2.to_pydatetime()))
        else: cur.execute(f"DELETE FROM {R}x2_daily_final WHERE game_date=%s AND NOT pre_tip", (D,))
        f = lambda v: None if v is None or v != v else float(v)
        with cur.copy(f"""COPY {R}x2_daily_final (game_date,app,name_key,player_id,prop,line,side,ltype,game_id,snapshot_ts,tip_utc,mult,p_mkt,p_mkt_strict,
                          p_core,p_adj,hp,score,hp_hist,score_hist,break_even,base_src,params_month,pre_tip) FROM STDIN""") as cp:
            for i, r in enumerate(L[["app", "nk", "pid", "prop", "line", "side", "gid", "snap", "mult", "p_mkt"]].itertuples(index=False)):
                if not keep[i]: continue
                cp.write_row((D, r.app, r.nk, None if r.pid != r.pid else int(r.pid), r.prop, float(r.line), r.side, S["ltype"][i], r.gid,
                              None if r.snap != r.snap else r.snap, tip.iloc[i].to_pydatetime(), f(r.mult), f(r.p_mkt), f(pm[i]), f(S["p_core"][i]), f(S["p_adj"][i]),
                              f(S["hp"][i]), f(S["score"][i]), f(hist["hp"][i]), f(hist["score"][i]), f(S["be"][i]), src.split(".")[-1], month, live))
        cur.execute(f"DELETE FROM {R}x2_daily_final WHERE game_date < (SELECT min(d) FROM (SELECT DISTINCT game_date d FROM {R}x2_daily_final ORDER BY 1 DESC LIMIT {KEEP_DATES}) z)")
    both = np.isfinite(S["hp"]) & np.isfinite(hist["hp"])
    info = dict(first_tip=str(first), legs=len(L), written=int(keep.sum()), with_hp=int(np.isfinite(S["hp"][keep]).sum()), skipped_tipped=int((~keep).sum()),
                base_src=src, params_month=month, versions=int(rank.max()) + 1, price=ps,
                max_abs_hp_strict_vs_hist_price=float(np.abs(S["hp"] - hist["hp"])[both].max()) if both.any() else None,
                apps={k: int(v) for k, v in L[keep].app.value_counts().items()}, max_snap=str(snap.max()), code=code_check())
    status = "ok"
    if live and (~keep).any():
        status = "missed_pre_tip_partial"; print(f"::error::missed_pre_tip {D}: {int((~keep).sum())} legs belong to games already tipped", flush=True)
    runlog(c, D, mode, status, t0, int(keep.sum()), info=info)
    final2(c, D, L, pm, tip, keep, live)
    playability(c, D, live)

PLAY_COLS = (("side_status", "smallint"), ("special", "smallint"), ("prediction_market", "boolean"), ("evidence_ts", "timestamptz"), ("play_ok", "boolean"), ("play_rank", "smallint"))

def playability(c, D, live):
    """additive columns of x2_daily_final and x2_daily_final2 (docs X2_DAILY_SCORING.md, rules X2_PLAY_R1.md): the four flags of the leg in x2_legs;
    play_ok = side_status 1 and special 0 and not a prediction market and not an alternate and board stamped before the tip (NULL = not classified);
    play_rank = rank by score among the play_ok rows of one app and side of the date. Score and rank columns that existed before are not touched.
    A failure here is logged and never touches the scores."""
    t0 = time.time(); stage = "playability" if live else "playability_replay"
    try:
        have = {r[0] for r in c.execute(f"SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name='x2_legs'", tuple([R.rstrip(".")])).fetchall()}
        if not {"side_status", "special", "prediction_market", "evidence_ts"} <= have:
            runlog(c, D, stage, "no_leg_columns", t0, 0); return
        info = {}
        for t in ("x2_daily_final", "x2_daily_final2"):
            cols = {r[0] for r in c.execute("SELECT column_name FROM information_schema.columns WHERE table_schema=%s AND table_name=%s", (R.rstrip("."), t)).fetchall()}
            if not cols: continue
            if not {n for n, _ in PLAY_COLS} <= cols:
                c.execute(f"ALTER TABLE {R}{t} " + ", ".join(f"ADD COLUMN IF NOT EXISTS {n} {ty}" for n, ty in PLAY_COLS))
            with c.transaction():
                c.execute(f"""UPDATE {R}{t} f SET side_status=l.side_status, special=l.special, prediction_market=l.prediction_market, evidence_ts=l.evidence_ts,
                    play_ok = CASE WHEN l.side_status IS NULL THEN NULL ELSE l.side_status=1 AND l.special=0 AND NOT coalesce(l.prediction_market, false)
                                   AND NOT l.is_alt AND coalesce(f.snapshot_ts < f.tip_utc, false) END, play_rank = NULL
                    FROM {F.LEGS} l WHERE f.game_date=%s AND l.game_date=%s AND l.app=f.app AND l.name_key=f.name_key AND l.prop=f.prop AND l.line=f.line
                    AND l.side=f.side::text AND l.playable AND l.line_type<>'promo'""", (D, D))
                c.execute(f"""UPDATE {R}{t} f SET play_rank = r.rn FROM (SELECT ctid AS id, least(row_number() OVER (PARTITION BY app, side ORDER BY score DESC, name_key, prop, line), 32767) AS rn
                    FROM {R}{t} WHERE game_date=%s AND play_ok AND score IS NOT NULL) r WHERE f.game_date=%s AND f.ctid=r.id""", (D, D))
            n, ok, unk = c.execute(f"SELECT count(*), count(*) FILTER (WHERE play_ok), count(*) FILTER (WHERE side_status IS NULL) FROM {R}{t} WHERE game_date=%s", (D,)).fetchone()
            info[t] = dict(rows=n, play_ok=ok, unclassified=unk)
        runlog(c, D, stage, "ok", t0, info.get("x2_daily_final", {}).get("rows"), info=info)
    except Exception:
        tb = traceback.format_exc(); print(tb, flush=True); print("::warning::playability flags not written, the scores are not affected", flush=True)
        runlog(c, D, stage, "error", t0, error=tb[-3000:])

def final2(c, D, L, pm, tip, keep, live):
    """second, additional output: final scoring v2 (nba/x2_final2.py, docs X2_FINAL2.md) for the same legs. A failure here is logged and never touches the rows above"""
    t0 = time.time(); stage = "final2" if live else "final2_replay"
    try:
        import x2_final2 as F2
        def strict_fn(d, legs):                  # strict price for boards archived after their slate was scored
            K = load_legs(c, d); s = A.schedule(c, [d]); first = s.tip.min() if len(s) else pd.to_datetime(K.ct, utc=True, format="ISO8601").min()
            k = ["app", "nk", "prop", "line", "side"]; return legs[k].merge(K[k].assign(ps=strict_price(c, d, K, first)[0]), on=k, how="left").ps.values
        n, info = F2.daily(c, D, L, pm, tip, keep, live, strict_fn)
        runlog(c, D, stage, info.pop("status", "ok"), t0, n, info=info)
    except Exception:
        tb = traceback.format_exc(); print(tb, flush=True); print("::warning::final scoring v2 failed, the first output is not affected", flush=True)
        runlog(c, D, stage, "error", t0, error=tb[-3000:])

def final2_month(c):
    """1st of the month: parameters of final scoring v2, fitted on everything before the month"""
    t0 = time.time()
    try:
        import x2_final2 as F2
        info = F2.monthly(c); runlog(c, None, "final2_month", info.pop("status", "ok"), t0, info.get("training_legs"), info=info)
    except Exception:
        tb = traceback.format_exc(); print(tb, flush=True); runlog(c, None, "final2_month", "error", t0, error=tb[-3000:])

def pre(c, D):
    """before the legs exist: baseline and availability as of now"""
    t0 = time.time(); D = str(pd.Timestamp(D).date())
    sched = A.schedule(c, [D])
    if not len(sched): runlog(c, D, "pre", "no_slate", t0, 0); return
    now = pd.Timestamp.now(tz="UTC"); first = sched.tip.min()
    base_stage(c, D)
    sched = sched[sched.tip > now].copy()
    if not len(sched): runlog(c, D, "pre", "missed_pre_tip", t0, 0); return
    sched["game_id"] = sched.game_id.map(lambda x: str(x).zfill(10))
    av, _ = A.compute(c, sched, {g: [now] for g in sched.game_id}, "strict")
    A.write(c, av, "cut")
    rep = av.rep.dropna()
    runlog(c, D, "pre", "ok", t0, len(av), info=dict(first_tip=str(first), cut=str(now), games=len(sched), latest_report=str(rep.max()) if len(rep) else None))

# ================================================================== proofs
AV_DATES = ["2025-01-15", "2025-03-12", "2025-11-20", "2026-01-15", "2026-03-11", "2026-04-15", "2026-10-28", "2026-11-15", "2026-12-10", "2026-12-20"]
BASE_DATES = ["2026-12-05", "2026-12-10", "2026-12-15", "2026-12-20", "2026-12-22"]
FINAL_DATES = ["2025-01-15", "2026-01-15", "2026-11-15", "2026-12-15", "2026-12-20"]

def research_hist(c, D, B_tables=True):
    """research history mode: features built over a multi-date block, parameters of the month; returns the rows of date D"""
    F.BASE_TABLE = R + "x2_base2"; F.BASE_PROPS = R + "x2_base2_props"; F.BASE_CAL = R + "x2_base2_cal"; F.AVAIL = R + "x2_avail_minutes"
    a = str((pd.Timestamp(D) - pd.Timedelta(days=3)).date()); w = f"game_date BETWEEN '{a}' AND '{D}'"
    B = F.load_base(c, w); _, P = params(c, D[:7])
    L = F.build(F.load_legs(c, w), B, P["phid"]); S = L[L.d == D]
    hp, be, sc = F.final_of(S, F.deser(P["c"]), F.deser(P["r"]), P["design"])
    return S, hp, sc, P, B

KEY = ["app", "nk", "prop", "line", "side", "ltype"]
def cmp_frames(a, hp_a, sc_a, b, hp_b, sc_b):
    x = a[KEY].assign(h=hp_a, s=sc_a).drop_duplicates(KEY); y = b[KEY].assign(h2=hp_b, s2=sc_b).drop_duplicates(KEY)
    j = x.merge(y, on=KEY, how="outer", indicator=True); both = j._merge == "both"; d = (j.h - j.h2).abs()
    return dict(legs_a=len(x), legs_b=len(y), matched=int(both.sum()), hp_pairs=int((j.h.notna() & j.h2.notna()).sum()), nan_mismatch=int((j.h.isna() != j.h2.isna())[both].sum()),
                max_abs_hp=float(d.max()) if d.notna().any() else None, max_abs_score=float((j.s - j.s2).abs().max()) if (j.s - j.s2).notna().any() else None,
                share_over_1e9=float((d > 1e-9).sum() / max(d.notna().sum(), 1)))

def verify(c):
    t0 = time.time()
    # 1. availability: research-rule mode against the stored table, then strict mode (per-leg cut)
    ctx = A.Ctx(c, AV_DATES[-1])
    sched = A.schedule(c, AV_DATES); sched["game_id"] = sched.game_id.map(lambda x: str(x).zfill(10))
    ds = ",".join(f"'{d}'" for d in AV_DATES)
    stored = F.q(c, f"SELECT game_date d, game_id::text gid, player_id pid, e_min, p_play, " + ",".join(A.XCOLS) + f" FROM {R}x2_avail_minutes WHERE cut=2 AND game_date IN ({ds})")
    mine, _ = A.compute(c, sched, {}, "research", ctx=ctx)
    mine = mine.assign(d=mine.gd.dt.strftime("%Y-%m-%d"), pid=mine.pid.astype("int64"))
    A.write(c, mine, "research")
    j = mine.merge(stored.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="outer", suffixes=("", "_h"), indicator=True)
    both = j[j._merge == "both"]
    per = {}
    for d, g in j.groupby("d"):
        b = g[g._merge == "both"]
        per[d] = dict(common=len(b), only_new=int((g._merge == "left_only").sum()), only_history=int((g._merge == "right_only").sum()),
                      e_min_max=float((b.e_min - b.e_min_h).abs().max()), e_min_over_0005=int(((b.e_min - b.e_min_h).abs() > .0005).sum()))
    info = dict(per_date=per, common=len(both), max_abs={k: float((both[k] - both[k + "_h"]).abs().max()) for k in ["e_min", "p_play"] + A.XCOLS},
                rows_over_0005={k: int(((both[k] - both[k + "_h"]).abs() > .0015).sum()) for k in ["e_min"] + A.XCOLS})
    hist = j[j._merge == "right_only"]
    if len(hist):
        played = F.q(c, f"SELECT game_date d, replace(nba_player_id::text,'nba_','')::bigint pid FROM nba_stats.player_game_log WHERE game_date IN ({ds}) AND min>0")
        info["only_history_who_played"] = int(len(hist.merge(played, on=["d", "pid"])))
    info["only_history"] = len(hist); info["only_new"] = int((j._merge == "left_only").sum())
    cl = A.computed_lines(c, "2026-12-01")
    sg = F.q(c, f"SELECT g.game_date d, c.home_team_tricode h, g.spread_home sp FROM {R}x2_signals_game g JOIN nba_calendar.slate_games c ON c.game_id::text=g.game_id::text WHERE g.game_date>='2026-12-01'")
    dif = [abs(float(r.sp) - float((cl.get((pd.Timestamp(r.d), r.h, "window")) or cl.get((pd.Timestamp(r.d), r.h, "morning")) or (np.nan,))[0])) for r in sg.itertuples()]
    info["spread_rule_vs_stored_dec"] = dict(games=len(sg), differ=int(sum(1 for v in dif if not v < 1e-6)))
    runlog(c, None, "verify:avail_history_rule", "ok", t0, len(mine), info=info)
    # strict per-leg effect
    t1 = time.time(); eff = {}; legs_by = {}; cuts = {}; ok = set(sched.game_id)
    for d in [x for x in AV_DATES if x >= "2025-01-01"]:
        L = load_legs(c, d)
        legs = pd.DataFrame(dict(gid=L.gid, pid=L.pid, s=pd.to_datetime(L.snap, utc=True, format="ISO8601"))).dropna()
        legs = legs[legs.gid.isin(ok)].copy(); legs["pid"] = legs.pid.astype("int64"); legs_by[d] = legs
        for g, s in zip(legs.gid, legs.s): cuts.setdefault(g, set()).add(s)
    av, vmap = A.compute(c, sched[sched.game_id.isin(cuts)], cuts, "strict", ctx=ctx)
    av = av.assign(pid=av.pid.astype("int64"))
    for d, legs in legs_by.items():
        legs["cut"] = [vmap.get((g, s)) for g, s in zip(legs.gid, legs.s)]
        m = legs.merge(av[["gid", "pid", "cut", "e_min"]], on=["gid", "pid", "cut"], how="left").merge(
            stored[stored.d == d][["pid", "e_min"]].drop_duplicates("pid"), on="pid", how="left", suffixes=("", "_h"))
        D_ = pd.Timestamp(d)
        later = [s < ctx.ATLINE.get(g, s) and ctx.version(D_, g, s).split("-")[0] != ctx.version(D_, g, ctx.ATLINE.get(g, s)).split("-")[0] for g, s in zip(legs.gid, legs.s)]
        diff = (m.e_min - m.e_min_h).abs()
        eff[d] = dict(legs=len(m), legs_where_history_used_a_later_report=int(sum(later)), legs_e_min_differs_over_001=int((diff > .01).sum()),
                      legs_over_1_minute=int((diff > 1).sum()), max_abs_e_min=float(diff.max()), newly_without_minutes=int((m.e_min.isna() & m.e_min_h.notna()).sum()))
        log("strict", d, eff[d])
    runlog(c, None, "verify:avail_strict_effect", "ok", t1, info=eff)
    # 2. interim baseline, live path, against the research backfill
    t2 = time.time(); bi = {}
    for d in BASE_DATES:
        out, _ = base_predict(c, d)
        S = F.q(c, f"SELECT player_id pid, asof_universe u, exp_min, mean, phi FROM {R}x2_base2 WHERE game_date='{d}'")
        S = S[S.u.astype(str).isin(["t", "True"])].drop_duplicates("pid")
        j = out.merge(S, on="pid", how="outer", suffixes=("", "_h"), indicator=True); b = j[j._merge == "both"]; n = len(B2.PROPS)
        am, bm_, ap, bp = F.parse_arr(b["mean"], n), F.parse_arr(b["mean_h"], n), F.parse_arr(b["phi"], n), F.parse_arr(b["phi_h"], n)
        bi[d] = dict(common=len(b), only_live=int((j._merge == "left_only").sum()), only_history=int((j._merge == "right_only").sum()),
                     max_abs_exp_min=float((b.exp_min - b.exp_min_h).abs().max()), max_abs_mean=float(np.nanmax(np.abs(am - bm_))), max_abs_phi=float(np.nanmax(np.abs(ap - bp))),
                     share_mean_exact=float(np.mean(np.isclose(am, bm_, rtol=0, atol=1e-9, equal_nan=True))), rows_any_mean_differs=int((~np.isclose(am, bm_, rtol=0, atol=1e-9, equal_nan=True)).any(axis=1).sum()))
        log("base", d, bi[d])
        if d in ("2026-12-15", "2026-12-20"): _B2[d] = out
    runlog(c, None, "verify:base_live_vs_x2_base2", "ok", t2, info=bi)
    # 3. final: daily scoring function against the research history, same inputs
    t3 = time.time(); fi = {}; comp = {}
    for d in FINAL_DATES:
        S, hp, sc, P, Bh = research_hist(c, d)
        L = load_legs(c, d); B = load_base(c, d, R + "x2_base2")
        av = Bh["av"][Bh["av"].d == d]
        X = score_frame(L, B, P, {0: av}, np.zeros(len(L), int))
        fi[d] = cmp_frames(S, hp, sc, L.assign(ltype=X["ltype"]), X["hp"], X["score"])
        F.OUT = R + "x2_final_out"; F.AVAIL = R + "x2_avail_minutes"
        lv, lhp, _, lsc = F.score_live(c, d)
        fi[d]["vs_research_score_live"] = {k: v for k, v in cmp_frames(lv, lhp, lsc, L.assign(ltype=X["ltype"]), X["hp"], X["score"]).items() if k in ("matched", "max_abs_hp", "max_abs_score")}
        log("final identity", d, fi[d])
        if d in AV_DATES:      # whole chain with the daily availability (history rule) and, where rebuilt, the daily baseline
            my = mine[mine.d == d]
            av2 = avail_frame(my, d)
            Y = score_frame(L, B, P, {0: av2}, np.zeros(len(L), int))
            comp[d] = dict(avail_daily=cmp_frames(S, hp, sc, L.assign(ltype=Y["ltype"]), Y["hp"], Y["score"]))
            if d in _B2:
                o = _B2[d]; B3 = dict(B); n = len(B["props"])
                B3["t"] = o[["d", "pid", "exp_min"]].reset_index(drop=True); B3["mean"] = F.parse_arr(o["mean"], n); B3["phi"] = F.parse_arr(o["phi"], n)
                Z = score_frame(L, B3, P, {0: av2}, np.zeros(len(L), int))
                comp[d]["avail_and_base_daily"] = cmp_frames(S, hp, sc, L.assign(ltype=Z["ltype"]), Z["hp"], Z["score"])
    runlog(c, None, "verify:final_identity", "ok", t3, info=fi)
    runlog(c, None, "verify:final_chain", "ok", t3, info=comp)

# ================================================================== run
def auto(c):
    now = pd.Timestamp.now(tz="America/New_York")
    D = os.environ.get("DATE") or str((now - pd.Timedelta(hours=4)).date())
    sched = A.schedule(c, [D])
    if not len(sched): log("no slate", D); return
    n, snap = c.execute(f"SELECT count(*), max(snapshot_ts) FROM {F.LEGS} WHERE game_date=%s AND playable AND line_type<>'promo'", (D,)).fetchone()
    if not n:
        if pd.Timestamp.now(tz="UTC") >= sched.tip.min() - pd.Timedelta(minutes=5): score(c, D, "live")     # logs missed_pre_tip
        else: pre(c, D)
        return
    last = c.execute(f"SELECT (info->>'legs')::int, info->>'max_snap' FROM {R}x2_daily_runs WHERE game_date=%s AND stage='live' AND status LIKE '%%ok' OR game_date=%s AND stage='live' AND status='missed_pre_tip_partial' ORDER BY run_id DESC LIMIT 1", (D, D)).fetchone()
    if last and last[0] == n:
        log("already scored", D, last); return
    if pd.Timestamp.now(tz="UTC") >= sched.tip.max():
        log("slate over", D); 
        if not last: score(c, D, "live")
        return
    score(c, D, "live")

def main():
    c = conn(); failed = False
    A.MODEL_STORE = model_store(c)
    for task in os.environ.get("TASKS", "auto").split(","):
        k, _, v = task.strip().partition(":"); t0 = time.time()
        try:
            if k == "auto": auto(c)
            elif k == "bundle": bundle(c, v)
            elif k == "bundle_if_missing": get_bundle(c, v); final2_month(c)
            elif k == "base": base_stage(c, v)
            elif k == "pre": pre(c, v)
            elif k == "score": score(c, v, "live")
            elif k == "replay": score(c, v, "replay")
            elif k == "verify": verify(c)
            else: raise ValueError("unknown task " + k)
        except Exception:
            failed = True; tb = traceback.format_exc(); print(tb, flush=True)
            runlog(c, v if len(v) == 10 else None, task[:60], "error", t0, error=tb[-3000:])
    sys.exit(1 if failed else 0)

# ====================================================================== appended 2026-12-26 (no line above is edited)
# (1) Env SCORE_APPS=fliff: score only those apps (second pre-tip pass, when the Fliff board lands after the main pass). The legs of every app of
# the same (player, prop) pairs are still built, so the market anchor and consensus are those of a full run; only the named apps are written.
# (2) A sentinel line (<= 0: yes/no markets stored as -1) gets no probability, no score and play_ok false (X2_DEFECT7_R1).
# (3) playability() runs with nested loops off (2026-12-26: 382 s on a freshly written date).
_score0, _playability0, _score_frame0 = score, playability, score_frame


def score_frame(L, B, P, av_by_rank, rank):
    out = _score_frame0(L, B, P, av_by_rank, rank)
    bad = L.line.values.astype(float) <= 0               # sentinel line: row kept, unscoreable
    for k in ("hp", "score", "p_core", "p_adj"):
        out[k] = np.where(bad, np.nan, out[k])
    return out


def playability(c, D, live):
    c.execute("SET enable_nestloop = off")
    try:
        _playability0(c, D, live)
    finally:
        c.execute("RESET enable_nestloop")
    for t in ("x2_daily_final", "x2_daily_final2"):
        try:
            c.execute(f"UPDATE {R}{t} SET play_ok=false, play_rank=NULL WHERE game_date=%s AND line<=0 AND play_ok", (D,))
        except Exception as e:  # noqa: BLE001 - never breaks the scores
            log(f"sentinel play flag not set in {t}: {type(e).__name__}")


def dedupe_apps(c, D, apps):
    """two passes writing the same app at the same moment could leave a row twice: keep one of each key."""
    c.execute(f"""DELETE FROM {R}x2_daily_final a USING (SELECT app, name_key, prop, line, side, pre_tip, max(ctid) AS keep FROM {R}x2_daily_final
        WHERE game_date=%s AND app = ANY(%s) GROUP BY 1,2,3,4,5,6 HAVING count(*) > 1) z WHERE a.game_date=%s AND a.app=z.app AND a.name_key=z.name_key
        AND a.prop=z.prop AND a.line=z.line AND a.side=z.side AND a.pre_tip=z.pre_tip AND a.ctid<>z.keep""", (D, list(apps), D))


def score_apps(c, D, mode, apps):
    """the steps of score() for the named apps only; no final2 (the next full run covers the games that have not tipped by then)."""
    t0 = time.time(); D = str(pd.Timestamp(D).date()); now = pd.Timestamp.now(tz="UTC"); stage = f"{mode}_{'_'.join(apps)}"
    live = mode == "live"
    sched = A.schedule(c, [D])
    if not len(sched): runlog(c, D, stage, "no_slate", t0, 0); return
    first = sched.tip.min()
    tips = dict(zip(sched.game_id.map(lambda x: str(x).zfill(10)), sched.tip))
    sched["game_id"] = sched.game_id.map(lambda x: str(x).zfill(10))
    L = load_legs(c, D)
    want = set(zip(L.nk[L.app.isin(apps)], L["prop"][L.app.isin(apps)]))
    if not want: runlog(c, D, stage, "no_legs", t0, 0); return
    L = L[[k in want for k in zip(L.nk, L["prop"])]].reset_index(drop=True)
    tip = pd.to_datetime(pd.Series([tips.get(g) for g in L.gid], index=L.index), utc=True)
    tip = tip.fillna(pd.to_datetime(L.ct, utc=True, format="ISO8601")).fillna(first)
    mine = L.app.isin(apps).values
    keep = mine & ((tip > now).values if live else True)
    if not keep.any(): runlog(c, D, stage, "missed_pre_tip", t0, 0, info=dict(first_tip=str(first))); return
    if not live and one(c, f"SELECT 1 FROM {R}x2_daily_final WHERE game_date=%s AND pre_tip LIMIT 1", (D,)):
        runlog(c, D, stage, "refused_has_pre_tip_rows", t0, 0); return
    src = base_source(c, D)
    if src.endswith("x2_daily_base"): base_stage(c, D)
    B = load_base(c, D, src)
    if not len(B["t"]): runlog(c, D, stage, "no_baseline", t0, 0); return
    month, P = params(c, D[:7])
    snap = pd.to_datetime(L.snap, utc=True, format="ISO8601")
    snap = snap.fillna(snap.min()).map(lambda x: min(x, now))
    gid = [g if g in tips else None for g in L.gid]
    cuts = {}
    for g, s in zip(gid, snap):
        if g is not None: cuts.setdefault(g, set()).add(s)
    av, vmap = A.compute(c, sched, cuts, "strict")
    A.write(c, av, "leg")
    order = {g: list(dict.fromkeys(vmap[(g, s)] for s in sorted(v))) for g, v in cuts.items()}
    rank = np.array([0 if g is None else order[g].index(vmap[(g, s)]) for g, s in zip(gid, snap)])
    av_by_rank = {}
    for r in sorted(set(rank)):
        pick = {g: k[min(r, len(k) - 1)] for g, k in order.items()}
        sel = [pick.get(g, None) == k for g, k in zip(av.gid, av.cut)]
        av_by_rank[r] = avail_frame(av[sel], D)
    pm, ps = strict_price(c, D, L, first)
    hist = score_frame(L, B, P, av_by_rank, rank)
    S = score_frame(L.assign(p_mkt=pm, n_books=np.where(np.isfinite(pm), L.n_books, np.nan)), B, P, av_by_rank, rank)
    if live: keep = mine & (tip > pd.Timestamp.now(tz="UTC")).values
    f = lambda v: None if v is None or v != v else float(v)
    with c.transaction(), c.cursor() as cur:
        cur.execute(f"DELETE FROM {R}x2_daily_final WHERE game_date=%s AND app = ANY(%s) AND " + ("tip_utc>now()" if live else "NOT pre_tip"), (D, list(apps)))
        with cur.copy(f"""COPY {R}x2_daily_final (game_date,app,name_key,player_id,prop,line,side,ltype,game_id,snapshot_ts,tip_utc,mult,p_mkt,p_mkt_strict,
                          p_core,p_adj,hp,score,hp_hist,score_hist,break_even,base_src,params_month,pre_tip) FROM STDIN""") as cp:
            for i, r in enumerate(L[["app", "nk", "pid", "prop", "line", "side", "gid", "snap", "mult", "p_mkt"]].itertuples(index=False)):
                if not keep[i]: continue
                cp.write_row((D, r.app, r.nk, None if r.pid != r.pid else int(r.pid), r.prop, float(r.line), r.side, S["ltype"][i], r.gid,
                              None if r.snap != r.snap else r.snap, tip.iloc[i].to_pydatetime(), f(r.mult), f(r.p_mkt), f(pm[i]), f(S["p_core"][i]), f(S["p_adj"][i]),
                              f(S["hp"][i]), f(S["score"][i]), f(hist["hp"][i]), f(hist["score"][i]), f(S["be"][i]), src.split(".")[-1], month, live))
    runlog(c, D, stage, "ok", t0, int(keep.sum()), info=dict(first_tip=str(first), legs=int(mine.sum()), built=len(L), params_month=month, base_src=src,
           skipped_tipped=int((mine & ~keep).sum())))
    playability_apps(c, D, stage, apps)


def playability_apps(c, D, stage, apps):
    """play_ok / play_rank of the named apps (same expressions as playability())."""
    t0 = time.time()
    try:
        with c.transaction():
            c.execute("SET LOCAL enable_nestloop = off")
            c.execute(f"""UPDATE {R}x2_daily_final f SET side_status=l.side_status, special=l.special, prediction_market=l.prediction_market, evidence_ts=l.evidence_ts,
                play_ok = CASE WHEN l.side_status IS NULL THEN NULL ELSE l.side_status=1 AND l.special=0 AND NOT coalesce(l.prediction_market, false)
                               AND NOT l.is_alt AND l.line > 0 AND coalesce(f.snapshot_ts < f.tip_utc, false) END, play_rank = NULL
                FROM {F.LEGS} l WHERE f.game_date=%s AND f.app = ANY(%s) AND l.game_date=%s AND l.app=f.app AND l.name_key=f.name_key AND l.prop=f.prop
                AND l.line=f.line AND l.side=f.side::text AND l.playable AND l.line_type<>'promo'""", (D, list(apps), D))
            c.execute(f"""UPDATE {R}x2_daily_final f SET play_rank = r.rn FROM (SELECT ctid AS id, least(row_number() OVER (PARTITION BY app, side ORDER BY score DESC, name_key, prop, line), 32767) AS rn
                FROM {R}x2_daily_final WHERE game_date=%s AND app = ANY(%s) AND play_ok AND score IS NOT NULL) r WHERE f.game_date=%s AND f.ctid=r.id""", (D, list(apps), D))
        runlog(c, D, f"playability_{stage}"[:60], "ok", t0)
    except Exception:
        tb = traceback.format_exc(); print(tb, flush=True); runlog(c, D, f"playability_{stage}"[:60], "error", t0, error=tb[-3000:])


def score(c, D, mode):
    apps = [a for a in os.environ.get("SCORE_APPS", "").replace(" ", "").split(",") if a]
    if apps:
        score_apps(c, D, mode, apps)
        dedupe_apps(c, str(pd.Timestamp(D).date()), apps)
        return
    _score0(c, D, mode)
    if mode != "live":
        return
    day = str(pd.Timestamp(D).date())
    try:                        # a second pass for Fliff ran while this full run was computing and its rows were replaced: write them again
        if one(c, f"SELECT 1 FROM {R}x2_daily_runs WHERE game_date=%s AND stage='live_fliff' AND status='ok'", (day,)) and not one(
                c, f"SELECT 1 FROM {R}x2_daily_final WHERE game_date=%s AND app='fliff' AND pre_tip LIMIT 1", (day,)):
            score_apps(c, day, "live", ["fliff"])
        dedupe_apps(c, day, ["fliff"])
    except Exception:
        print(traceback.format_exc(), flush=True)


if __name__ == "__main__":
    main()
