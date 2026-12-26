#!/usr/bin/env python3
"""X2 FINAL SCORING v2 - ONE code path for history and for the daily job. Docs: nba/research/X2_FINAL2.md. Research tables only.

posted legs of one date -> features_date() -> score_frame() -> p_win, p_tie, EV, final score.   History calls these two functions
date by date (nba/research_x2_final2_eval.py); the daily job calls the same two through run_day(). Nothing else computes a score.

Inputs per leg: baseline v2.2 DAY probability at the leg's line (nba/x2_bv2_core.price, the baseline's own function; injuries are already
in it); tie probability of whole-number lines; on main props a line-history correction (posted lines of EARLIER dates only); the sportsbook
probability; the app's own multiplier. Two price variants from one set of parameters:
  strict = a sportsbook price or another app's line counts only if it was captured at or before this leg's own board
  latest = every price and line of the slate counts (what scoring after all boards can use)
Parameters of month M are fitted on legs dated before M (strict inputs, settled by each app's rules: ties and voids leave the slip).
p_win = P(win | the leg stands). EV = (1 - p_tie) * (p_win / break_even - 1). score = monotone map of p_win per app, 50 = break-even.
"""
import io, json, os, sys, time, types, zlib
import numpy as np, pandas as pd
from scipy import stats as st
from scipy.special import expit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
try: import numba                                       # noqa: F401  (the pricing functions of the baseline core do not use it)
except ImportError:
    _m = types.ModuleType("numba"); _m.njit = lambda *a, **k: a[0] if a and callable(a[0]) else (lambda f: f); sys.modules["numba"] = _m
import x2_bv2_core as X
import research_x2_final as F                          # frozen R1 helpers: family, line types, inversion, break-evens, ridge logistic

VERSION = "f2.1"; FV = 201; NS = "nba_research."; T = NS + "x2_final2_"; BASEV = X.VERSION
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
APPS = F.APPS; LTYPES = F.LTYPES; FAMS = F.FAMS; ATY = "PLCN"        # anchor: P price at this line, L price at another line, C other apps' line, N none
MAIN = ["pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "fantasy", "fga", "fgm", "fg3a", "fg2a", "fg2m", "fta", "ftm"]
NEED = X.FPROPS + X.XPROPS + [f"{s}_{q}" for q in ("q1", "h1") for s in ("pts", "reb", "ast", "fg3m", "pra")]
NIX = {p: i for i, p in enumerate(NEED)}; ISG = np.array([X.DIST[p] == "gamma" for p in NEED]); CNT = np.array([X.DIST[p] in ("nb", "gamma") for p in NEED])
SHIFT = .75; LAM = 300.; MINROWS = int(os.environ.get("F2_MINROWS", "3000")); ROUNDS = 150; KEEP = 18
# break-even of a standard leg: PrizePicks / Betr power-3, Underdog standard-3, Sleeper / Fliff typical regular multiplier (1.86, 1.85, 1.87), Pick6 assumed .56
BE0 = {"prizepicks": 6 ** (-1 / 3), "betr": 6 ** (-1 / 3), "underdog": 6.5 ** (-1 / 3), "sleeper": 1 / 1.86, "fliff": 1 / 1.85, "fliff_sb": 1 / 1.87, "pick6": .56}
K0 = 4.
DESIGNS = {"S": dict(l1=False, l2=False, extra=False, app="side"),              # one line per anchor type + app x side layer
           "M": dict(l1=True, l2=False, extra=False, app="side_lt"),            # + line type
           "R": dict(l1=True, l2=True, extra=True, app="side_lt")}              # + prop family + two shape features (the R1 form)
f32 = lambda v: np.asarray(v, np.float32).astype(float)
def logit(p): p = np.clip(p, .002, .998); return np.log(p / (1 - p))
def dnum(d): return ((np.asarray(pd.to_datetime(pd.Series(d)).values).astype("datetime64[D]") - np.datetime64("2020-01-01")).astype(np.int64))
def score_of(p, app):
    k = np.array([np.log(BE0[a] / (1 - BE0[a])) for a in APPS])[np.asarray(app, int)]
    q_ = np.clip(p, 1e-6, 1 - 1e-6); return 100 * expit(K0 * (np.log(q_ / (1 - q_)) - k))

# ------------------------------------------------------------------ store
_sc = ",".join(f"{np.log(BE0[a] / (1 - BE0[a])):.12f}" for a in APPS); _ap = ",".join(f"'{a}'" for a in APPS)
def _scsql(p): return f"100/(1+exp(-{K0}*(ln(greatest(least({p}::float8,1-1e-6),1e-6)/(1-greatest(least({p}::float8,1-1e-6),1e-6)))-(ARRAY[{_sc}]::float8[])[s.app+1])))"
SCORES_DDL = f"""CREATE TABLE {T}scores (game_date date NOT NULL, nk_id int NOT NULL, line real NOT NULL, p_win real, p_win_latest real, p_tie real, p_base real,
  break_even real, app smallint NOT NULL, prop_id smallint NOT NULL, fv smallint NOT NULL, side "char" NOT NULL, anchor "char", anchor_latest "char")"""
DDL = [f"CREATE TABLE IF NOT EXISTS {T}names (nk_id int PRIMARY KEY, name_key text UNIQUE NOT NULL)", f"CREATE TABLE IF NOT EXISTS {T}props (prop_id smallint PRIMARY KEY, prop text UNIQUE NOT NULL)",
       SCORES_DDL.replace("CREATE TABLE ", "CREATE TABLE IF NOT EXISTS "), f"CREATE INDEX IF NOT EXISTS x2_final2_scores_ad ON {T}scores (app, game_date)", f"CREATE INDEX IF NOT EXISTS x2_final2_scores_d ON {T}scores USING brin (game_date)",
       f"CREATE TABLE IF NOT EXISTS {T}models (kind text, month text, fv smallint, data jsonb, blob bytea, fitted_at timestamptz DEFAULT now(), PRIMARY KEY (kind, month))",
       f"CREATE TABLE IF NOT EXISTS {T}price (game_date date, app text, name_key text, prop text, line real, side text, p_strict real)", f"CREATE INDEX IF NOT EXISTS x2_final2_price_d ON {T}price (game_date)",
       f"CREATE TABLE IF NOT EXISTS {T}priced_dates (game_date date PRIMARY KEY, legs int, at timestamptz DEFAULT now())",
       f"CREATE TABLE IF NOT EXISTS {T}out (section text, row_no int, data jsonb, at timestamptz DEFAULT now())",
       f"""CREATE TABLE IF NOT EXISTS {NS}x2_daily_final2 (game_date date NOT NULL, app text NOT NULL, name_key text NOT NULL, player_id int, prop text NOT NULL, line real NOT NULL, side "char" NOT NULL, ltype text NOT NULL,
  game_id text, snapshot_ts timestamptz, tip_utc timestamptz, mult real, break_even real, p_base real, p_corr real, p_tie real, p_mkt_strict real, p_mkt_latest real, anchor "char", anchor_latest "char",
  p_win real, ev real, score real, p_win_latest real, ev_latest real, score_latest real, params_month text, formula_version text NOT NULL, pre_tip boolean NOT NULL, computed_at timestamptz NOT NULL DEFAULT now())""",
       f"CREATE INDEX IF NOT EXISTS x2_daily_final2_d ON {NS}x2_daily_final2 (game_date, app)"]
VIEW = f"""CREATE OR REPLACE VIEW {T}v AS SELECT s.game_date, (ARRAY[{_ap}])[s.app+1] AS app, n.name_key, p.prop, s.line, s.side::text AS side, s.p_win, s.p_win_latest, s.p_tie, s.p_base, s.break_even,
  (1-coalesce(s.p_tie,0))*(s.p_win/s.break_even-1) AS ev, (1-coalesce(s.p_tie,0))*(s.p_win_latest/s.break_even-1) AS ev_latest, {_scsql('s.p_win')} AS score, {_scsql('s.p_win_latest')} AS score_latest,
  s.anchor, s.anchor_latest, 'f'||(s.fv/100)||'.'||(s.fv%100) AS formula_version FROM {T}scores s JOIN {T}names n USING (nk_id) JOIN {T}props p USING (prop_id)"""
def setup(c):
    for z in DDL: c.execute(z)
    c.execute(VIEW)
def ids(c, table, idc, col, values):
    """name -> small id, new names appended"""
    have = dict(c.execute(f"SELECT {col}, {idc} FROM {T}{table}").fetchall()); new = sorted(set(values) - set(have)); k = max(have.values(), default=-1) + 1
    if new:
        with c.cursor() as cur: cur.executemany(f"INSERT INTO {T}{table} ({idc}, {col}) VALUES (%s,%s)", [(k + i, v) for i, v in enumerate(new)])
        have.update({v: k + i for i, v in enumerate(new)})
    return have
def copy_csv(c, table, D):
    b = io.StringIO(); D.to_csv(b, index=False, header=False, na_rep="")
    with c.cursor() as cur, cur.copy(f"COPY {table} ({','.join(D.columns)}) FROM STDIN (FORMAT csv)") as cp: cp.write(b.getvalue())
def save_model(c, kind, month, data=None, blob=None):
    c.execute(f"INSERT INTO {T}models (kind,month,fv,data,blob) VALUES (%s,%s,%s,%s,%s) ON CONFLICT (kind,month) DO UPDATE SET fv=EXCLUDED.fv,data=EXCLUDED.data,blob=EXCLUDED.blob,fitted_at=now()", (kind, month, FV, None if data is None else json.dumps(data), blob))
def get_model(c, kind, month, latest=False):
    """the month's stored parameters; latest=True falls back to the newest earlier month"""
    r = c.execute(f"SELECT month, data, blob FROM {T}models WHERE kind=%s AND fv=%s AND month{'<=' if latest else '='}%s ORDER BY month DESC LIMIT 1", (kind, FV, month)).fetchone()
    return (None, None, None) if r is None else r

# ------------------------------------------------------------------ inputs
q = F.q
def load_legs(c, a, b, outcomes=False):
    """posted, playable legs. outcomes=False (live) selects no result column at all. p_strict: x2_strict_price holds the late legs up to its last date; later dates are in x2_final2_price (daily job)"""
    k = "l.app=%s.app AND l.game_date=%s.game_date AND l.name_key=%s.name_key AND l.prop=%s.prop AND l.line=%s.line AND l.side=%s.side"
    ses = f"JOIN_S LEFT JOIN {NS}x2_strict_price s ON " + k.replace("%s", "s") + f" LEFT JOIN {T}price z ON " + k.replace("%s", "z")
    sel = "l.game_date d, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult, l.mult_src, l.mult_model, l.p_mkt, CASE WHEN s.app IS NOT NULL THEN s.p_strict WHEN z.app IS NOT NULL THEN z.p_strict ELSE l.p_mkt END p_strict, extract(epoch from l.snapshot_ts)::float8 ts"
    if outcomes: ses += f" LEFT JOIN {NS}x2_settle_legs t ON " + k.replace("%s", "t"); sel += ", l.won, l.void, t.status::text st"
    apps = ",".join(f"'{x}'" for x in APPS)
    L = q(c, f"SELECT {sel} FROM {F.LEGS} l {ses.replace('JOIN_S ', '')} WHERE l.app IN ({apps}) AND l.game_date BETWEEN '{a}' AND '{b}' AND l.playable AND l.line_type<>'promo'")
    return order(L)
def order(L): return L.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
def label(L):
    """1 win, 0 loss, nan = tie, void or not graded. The app's official settlement where x2_settle_legs has the leg, else the box-score grade (an early exit then counts as a loss)"""
    s = L.st.fillna("").values; y = np.where(s == "W", 1., np.where(s == "L", 0., np.nan)); no = s == ""; box = np.where(L.void.astype(str).isin(["t", "True"]).values, np.nan, pd.to_numeric(L.won).values.astype(float)); return np.where(no, box, y)

def load_alias(c):
    a = dict(c.execute(f"SELECT app_prop, prop FROM {NS}x2_baseline_v2_alias").fetchall()); a.update({p: p for p in NEED if p not in a}); a["1q_pts_+_rebs_+_asts"] = "pra_q1"; return {k: v for k, v in a.items() if v in NIX}
class Base:
    """baseline v2.2 DAY rows: one per date and player (a player listed by a new team today counts for the new team, as in x2_bv2_price)"""
    META = ["exp_min", "min_q10", "min_q90", "min_sd", "p_play", "exp_out"]
    def __init__(s, c, where):
        cols = ", ".join(f"mean[{X.PID[p]+1}] m{i}, phi[{X.PID[p]+1}] h{i}" for i, p in enumerate(NEED))
        z = q(c, f"SELECT DISTINCT ON (game_date, player_id) game_date d, player_id pid, exp_min, min_q10, min_q90, min_sd, p_play, exp_out::int exp_out, formula_version fv, {cols} FROM {NS}x2_baseline_v2_rows WHERE layer='D' AND {where} ORDER BY game_date, player_id, (coalesce(status::text,'')='X'), game_id")
        assert not len(z) or set(z.fv) == {BASEV}, f"baseline versions {set(z.fv)}"
        s.fill(z.pid.values.astype(np.int64), dnum(z.d) if len(z) else np.zeros(0, np.int64), f32(z[[f"m{i}" for i in range(len(NEED))]].values), z[[f"h{i}" for i in range(len(NEED))]].values.astype(float) / 1000, f32(z[s.META].values))
    def fill(s, pid, dn, mu, ph, meta): s.pid, s.dn, s.mu, s.ph, s.meta = pid, dn, mu, ph, meta; s.key = dn * 10 ** 8 + pid; o = np.argsort(s.key, kind="stable"); s.o = o; s.k = s.key[o]
    def find(s, dn, pid):
        """row of (date, player), -1 if none; pid may be nan"""
        pid = np.asarray(pid, float); k = np.asarray(dn, np.int64) * 10 ** 8 + np.nan_to_num(pid, nan=-1).astype(np.int64); i = np.searchsorted(s.k, k); j = np.minimum(i, max(len(s.k) - 1, 0)); ok = (len(s.k) > 0) & np.isfinite(pid)
        return np.where(ok & (s.k[j] == k), s.o[j], -1) if len(s.k) else np.full(len(k), -1)
def load_maps(c):
    M = {}
    for m, pi, cuts, g in c.execute(f"SELECT to_char(month,'YYYY-MM'), prop_id, cuts, g FROM {NS}x2_baseline_v2_maps WHERE layer='D' AND formula_version=%s", (BASEV,)).fetchall():
        if X.PROPS[pi] in NIX: M[(m, NIX[X.PROPS[pi]])] = (f32(cuts), f32(g).reshape(-1, 51))
    return M
def mapped(fn, M, j, mon, mu, ph, *a):
    """call fn(prop name, mean, phi, *args, calibration rows) for each prop and month; j = index in NEED"""
    out = np.full((len(j), 3), np.nan); z = pd.DataFrame({"j": j, "m": mon}).groupby(["j", "m"]).indices
    for (jj, m), i in z.items():
        c = M.get((m, int(jj))); G = np.tile(X.UG, (len(i), 1)) if c is None else c[1][X.binof(f32(mu[i]), c[0])]
        r = fn(NEED[int(jj)], mu[i], ph[i], *[x[i] for x in a], G); out[i] = np.column_stack(r if isinstance(r, tuple) else (r, r, r))
    return out
def med_of(prop, mu, phi, G):
    """median of the calibrated distribution (copied from research_x2_distill.py)"""
    mu = np.maximum(mu, .003); i = np.clip((G < .5).sum(1), 1, 50); r = np.arange(len(mu)); a, b = G[r, i - 1], G[r, i]
    u = np.clip(X.UG[i - 1] + (.5 - a) / np.maximum(b - a, 1e-9) * (X.UG[i] - X.UG[i - 1]), 1e-4, 1 - 1e-4)
    if X.DIST[prop] == "gamma": return st.gamma.ppf(u, mu / phi, scale=phi)
    p = np.maximum(phi, 1.02); k = st.nbinom.ppf(u, mu / (p - 1), 1 / p); lo = X.gmap(X.cdf("nb", mu, phi, k - 1), G); hi = X.gmap(X.cdf("nb", mu, phi, k), G)
    return k - .5 + np.clip((.5 - lo) / np.maximum(hi - lo, 1e-9), 0, 1)
def sd_of(j, mu, ph): return np.where(ISG[j], np.sqrt(np.maximum(mu * ph, 1.)), np.sqrt(np.maximum(mu * np.maximum(ph, 1.02), .09)))

# ------------------------------------------------------------------ line history (main props): what earlier posted lines say about the baseline's error
PRI = {a: i for i, a in enumerate(["underdog", "betr", "sleeper", "fliff", "pick6"])}
def load_lines(c, before, pids=None):
    """regular lines posted before a date"""
    w = "" if pids is None else " AND player_id IN (" + ",".join(str(int(p)) for p in pids) + ")"; apps = ",".join(f"'{x}'" for x in APPS if x != "fliff_sb")
    if pids is not None and not len(pids): w = " AND false"
    return q(c, f"SELECT DISTINCT game_date d, app, player_id pid, prop, line::float8 line FROM {F.LEGS} WHERE app IN ({apps}) AND game_date<'{before}' AND line_type='regular' AND NOT coalesce(is_alt,false) AND playable AND player_id IS NOT NULL{w}")
class Lines:
    """one representative line per date, player and prop: PrizePicks, else the app line nearest the median of the other apps; with its gap to the baseline median in baseline sd"""
    def __init__(s, R, B, M, alias):
        R = R.assign(bp=R.prop.map(alias)); R = R[R.bp.isin(MAIN)]; R = R.assign(j=R.bp.map(NIX).astype(int), dn=dnum(R.d), pid=R.pid.astype(np.int64)); k = ["dn", "pid", "j"]
        a = R.groupby(k + ["app"], sort=True).line.median().reset_index(); med = a.groupby(k).line.transform("median"); a["key"] = np.where(a.app == "prizepicks", -1., (a.line - med).abs() * 100 + a.app.map(PRI).fillna(9))
        a = a.sort_values(k + ["key"], kind="stable").drop_duplicates(k); bi = B.find(a.dn.values, a.pid.values.astype(float)); a = a[bi >= 0].reset_index(drop=True); bi = bi[bi >= 0]; j = a.j.values
        mu, ph = B.mu[bi, j], B.ph[bi, j]; mon = months_of(a.dn.values); s.med = mapped(med_of, M, j, mon, mu, ph)[:, 0]; s.sd = sd_of(j, mu, ph); s.gs = (a.line.values - s.med) / s.sd; s.line, s.pid, s.j, s.dn, s.bi = a.line.values, a.pid.values, j, a.dn.values, bi
        o = np.lexsort((s.dn, s.j, s.pid))
        for n in ("med", "sd", "gs", "line", "pid", "j", "dn", "bi"): setattr(s, n, getattr(s, n)[o])
        s.g = s.pid * 64 + s.j; s.K = s.g * 100000 + s.dn; pk = s.pid * 100000 + s.dn; oo = np.argsort(pk, kind="stable"); u, st_ = np.unique(pk[oo], return_index=True); s.PK = u; e = list(st_[1:]) + [len(oo)]
        s.PG = np.array([float(sum(s.gs[oo[x:y]]) / (y - x)) for x, y in zip(st_, e)]) if len(u) else np.zeros(0)
    def feats(s, pid, j, dn, B, bi, med, sd):
        """features of (player, prop, date) targets from lines dated strictly before the date"""
        n = len(pid); g = pid * 64 + j; pos = np.searchsorted(s.K, g * 100000 + dn, "left") - 1; first = np.searchsorted(s.K, g * 100000, "left"); cnt = np.maximum(pos - first + 1, 0)
        def lag(a, k): i = pos - k; ok = i >= first; return np.where(ok, a[np.maximum(i, 0)], np.nan) if len(a) else np.full(n, np.nan)
        Lk = [lag(s.line, k) for k in range(10)]; Gk = [lag(s.gs, k) for k in range(20)]
        def wavg(V, w):
            num = np.zeros(n); den = np.zeros(n)
            for v, x in zip(V, w): ok = np.isfinite(v); num = num + np.where(ok, v, 0.) * x; den = den + ok * x
            return np.where(den > 0, num / np.where(den > 0, den, 1.), np.nan)
        pp = np.searchsorted(s.PK, pid * 100000 + dn, "left") - 1; p0 = np.searchsorted(s.PK, pid * 100000, "left")
        def plag(k): i = pp - k; ok = i >= p0; return np.where(ok, s.PG[np.maximum(i, 0)], np.nan) if len(s.PG) else np.full(n, np.nan)
        PL = [plag(k) for k in range(15)]; mu, ph = B.mu[bi, j], B.ph[bi, j]; meta = B.meta[bi]
        cols = [j, med, mu, sd, (mu - med) / sd, ph] + [meta[:, i] for i in range(6)] + [(Lk[0] - med) / sd, Lk[0] - lag(s.med, 0), Gk[0], np.minimum(dn - lag(s.dn.astype(float), 0), 60), np.minimum(cnt, 100), (Lk[1] - med) / sd, (Lk[2] - med) / sd,
                *[(wavg(Lk[:w], [1.] * w) - med) / sd for w in (3, 5, 10)], *[wavg(Gk, [.5 ** (k / h) for k in range(20)]) for h in (2, 10)], PL[0], wavg(PL, [.5 ** (k / 3) for k in range(15)])]
        return np.column_stack(cols).astype(np.float32)
    def own_feats(s, B): return s.feats(s.pid, s.j, s.dn, B, s.bi, s.med, s.sd)
def months_of(dn): return np.datetime_as_string(np.datetime64("2020-01-01") + np.asarray(dn, np.int64).astype("timedelta64[D]"), unit="M")
def fit_hist(LN, B, A, month):
    """walk-forward gap model for a month: rows dated before its first day. Returns None while there are too few rows (then no correction)"""
    import lightgbm as lgb
    m0 = int(dnum([month + "-01"])[0]); tr = (LN.dn < m0) & (B.meta[LN.bi, 5] == 0) & (np.abs(LN.gs) < 8); n = int(tr.sum())
    if n < MINROWS: return None, n
    p = dict(objective="huber", alpha=1.5, verbosity=-1, num_leaves=31, learning_rate=.05, min_data_in_leaf=300 if MINROWS >= 3000 else 20, feature_fraction=.7, bagging_fraction=.8, bagging_freq=1, lambda_l2=5., seed=7, num_threads=2, force_col_wise=True, deterministic=True, max_bin=127)
    return lgb.train(p, lgb.Dataset(A[tr], np.clip(LN.gs[tr], -4, 4)), ROUNDS).model_to_string(), n

# ------------------------------------------------------------------ features of one date
def anchors(g, line, ts, po, reg, strict):
    """market view of every leg: price at its line, else the priced line nearest 50%, else the median regular line; strict keeps only captures at or before the leg's own"""
    t = ts if strict else np.zeros(len(ts)); V = pd.DataFrame({"g": g, "vt": t}); vi = V.groupby(["g", "vt"], sort=True).ngroup().values; W = V.assign(v=vi).drop_duplicates("v")
    P = pd.DataFrame({"g": g, "line": line, "ts": ts, "po": po}); P = P[np.isfinite(P.po.values)].groupby(["g", "line", "ts"], sort=True).po.mean().reset_index(); J = W.merge(P, on="g")
    if strict: J = J[J.ts.values <= J.vt.values]
    J = J.sort_values(["v", "line", "ts"], kind="stable").drop_duplicates(["v", "line"], keep="last"); J["dist"] = (J.po - .5).abs().round(6); A = J.sort_values(["v", "dist", "line"], kind="stable").drop_duplicates("v").set_index("v")
    C = pd.DataFrame({"g": g, "line": line, "ts": ts})[reg].groupby(["g", "line"], sort=True).ts.min().reset_index(); C = W.merge(C, on="g")
    if strict: C = C[C.ts.values <= C.vt.values]
    cl = C.groupby("v").line.median(); ex = J.set_index(["v", "line"]).po
    return (ex.reindex(pd.MultiIndex.from_arrays([vi, line])).values.astype(float) if len(ex) else np.full(len(g), np.nan)), A.line.reindex(vi).values.astype(float), A.po.reindex(vi).values.astype(float), cl.reindex(vi).values.astype(float)

def features_date(L, D, B, LN, M, alias, phid, hist):
    """L = load_legs rows of ONE date in order(); hist = the month's gap model (lightgbm Booster) or None. No result column is read. Returns one row per leg, same order."""
    n = len(L); o = (L.side == "O").values; s = np.where(o, 1., -1.); line = L.line.values.astype(float); dn = int(dnum([D])[0]); mon = str(D)[:7]
    alt = L.is_alt.astype(str).isin(["t", "True", "true"]).values; lt = L["lt"].astype(str).values
    lt = np.where(lt == "higher_payout", np.where(alt, "higher_alt", "higher"), np.where(lt == "lower_payout", np.where(alt, "lower_alt", "lower"), np.where((lt == "regular") & alt, "alternate", lt)))
    bp = L["prop"].map(alias); j = bp.map(NIX).fillna(-1).values.astype(int); out = pd.DataFrame({"app_i": L.app.map({a: i for i, a in enumerate(APPS)}).values.astype(np.int8), "lt_i": np.array([LTYPES.index(x) if x in LTYPES else 7 for x in lt], np.int8), "s": s})
    out["fam_i"] = np.array([FAMS.index(F.family(b if isinstance(b, str) else None, p)) for b, p in zip(bp, L["prop"])], np.int8)
    # ---- baseline at the line, plain and corrected by line history
    bi = B.find(np.full(n, dn), L.pid.values.astype(float)); has = (bi >= 0) & (j >= 0); r = np.flatnonzero(has); mu = np.full(n, np.nan); ph = np.full(n, np.nan); mc = mu
    mu[r] = B.mu[bi[r], j[r]]; ph[r] = B.ph[bi[r], j[r]]; mc = mu.copy(); pb = np.full((n, 3), np.nan); pc = pb.copy()
    pb[r] = mapped(lambda p, m, h, l, G: X.price(p, m, h, l, G), M, j[r], np.full(len(r), mon), mu[r], ph[r], line[r])
    main = has & np.isin(np.array(NEED + [""])[j], MAIN); k = np.flatnonzero(main)
    if hist is not None and len(k):
        z = pd.DataFrame({"pid": L.pid.values[k].astype(np.int64), "j": j[k]}); w = z.groupby(["pid", "j"], sort=True).ngroup().values; u = z.assign(w=w, k=k).drop_duplicates("w").sort_values("w"); kk = u.k.values; ju = j[kk]
        med = mapped(med_of, M, ju, np.full(len(kk), mon), mu[kk], ph[kk])[:, 0]; sd = sd_of(ju, mu[kk], ph[kk]); A = LN.feats(u.pid.values, ju, np.full(len(kk), dn), B, bi[kk], med, sd)
        gap = np.clip(hist.predict(A, num_threads=2), -4, 4); mm = np.maximum(mu[kk] + SHIFT * gap * sd, np.maximum(.05 * mu[kk], .01)); mc[k] = mm[w]
    pc[r] = mapped(lambda p, m, h, l, G: X.price(p, m, h, l, G), M, j[r], np.full(len(r), mon), mc[r], ph[r], line[r])
    cond = lambda P: np.where(o, P[:, 0], P[:, 1]) / np.maximum(P[:, 0] + P[:, 1], 1e-9)
    out["p_base"] = cond(pb); out["p_corr"] = cond(pc); out["p_tie"] = pc[:, 2]; out["has"] = has; xb = np.where(has, s * logit(np.nan_to_num(out.p_corr.values, nan=.5)), 0.)      # over-oriented, like xm below (f2.0 left out the sign: the baseline was reversed on LESS legs)
    # ---- market
    phu = np.where(has, ph, np.array([phid.get(p, 2.) for p in NEED] + [2.])[j]); isg = np.append(ISG, False)[j]; cnt = np.append(CNT, False)[j]; g = pd.DataFrame({"a": L.nk.values, "b": L["prop"].values}).groupby(["a", "b"], sort=True).ngroup().values
    ts = L.ts.values.astype(float); reg = (lt == "regular"); sdl = np.sqrt(np.maximum(np.nan_to_num(mc, nan=1.), .05) * np.maximum(np.nan_to_num(ph, nan=2.), 1.02))
    for tag, col, strict in (("", "p_strict", True), ("_latest", "p_mkt", False)):
        pm = L[col].values.astype(float); po = np.where(o, pm, 1 - pm); ex, al, ap, cl = anchors(g, line, ts, po, reg, strict)
        e = np.isfinite(ex); lad = ~e & np.isfinite(al) & cnt; con = ~e & ~lad & np.isfinite(cl) & cnt; xm = np.where(e, logit(np.nan_to_num(ex, nan=.5)), 0.)
        i = np.flatnonzero(lad | (con & (cl != line)))
        if len(i):
            z = pd.DataFrame({"g": isg[i], "p": phu[i], "l": line[i], "a": np.where(lad[i], al[i], cl[i]), "q": np.where(lad[i], ap[i], .5)}); w = z.groupby(list(z.columns), sort=True).ngroup().values; u = z.assign(w=w).drop_duplicates("w").sort_values("w"); a = [u[x].values for x in "gplaq"]; a[0] = a[0].astype(bool)
            xm[i] = logit(F.pover(a[0], F.invert_mu(a[0], a[1], a[3], a[4]), a[1], a[2]))[w]
        at = np.where(e, 0, np.where(lad, 1, np.where(con, 2, 3))).astype(np.int8); out["at" + tag] = at; out["zm" + tag] = s * xm; out["p_mkt" + ("_latest" if tag else "_strict")] = pm
        out["zd" + tag] = np.where(has, s * (xb - np.where(at == 3, 0., xm)), 0.); out["cg" + tag] = np.where(np.isfinite(cl) & has, s * np.clip((line - cl) / sdl, -4, 4), 0.); out["ok" + tag] = has | (at != 3)
    out["z"] = np.where(has, s * np.clip((line - np.nan_to_num(mc)) / sdl, -4, 4), 0.)
    # ---- the app's own multiplier as a probability (Underdog .5 / modifier, Sleeper and Fliff 1 / multiplier; PrizePicks and Betr have none we observed)
    m = L.mult.values.astype(float); app = L.app.values; us = L.mult_src.isin(["captured", "price_derived"]).values & np.isfinite(m) & (m > 0) & np.isin(app, ["underdog", "sleeper", "fliff", "fliff_sb"])
    qq = np.where(us, np.clip(np.where(app == "underdog", .5, 1.) / np.where(us, m, 1.), .01, .98), np.nan); a = pd.DataFrame({"a": app, "g": g, "l": line, "qo": np.where(o, qq, np.nan), "qu": np.where(~o, qq, np.nan)}).groupby(["a", "g", "l"])[["qo", "qu"]].transform("max")
    pair = us & np.isfinite(a.qo.values) & np.isfinite(a.qu.values); me = np.where(o, a.qo.values, a.qu.values); out["xp"] = np.where(pair, logit(np.where(pair, me / np.where(pair, a.qo.values + a.qu.values, 1.), .5)), 0.); out["pair"] = pair.astype(float)
    out["xu"] = np.where(us & ~pair, logit(np.nan_to_num(qq, nan=.5)), 0.); out["unp"] = (us & ~pair).astype(float)
    be = F.breakevens(pd.DataFrame({"app": app, "ltype": lt, "mult": m, "mult_model": L.mult_model.values.astype(float)})); sb = app == "fliff_sb"; be = np.where(sb & np.isfinite(m) & (m > 0), 1 / np.where(sb & (m > 0), m, 1.), be); out["be"] = np.where((app == "pick6") & (lt == "regular"), BE0["pick6"], be)
    out["ltype"] = lt
    bad = line <= 0                                     # sentinel line (yes/no markets stored as -1): not a line, the leg is unscoreable (X2_DEFECT7_R1)
    out.loc[bad, ["ok", "ok_latest"]] = False; out.loc[bad, ["p_base", "p_corr", "p_tie"]] = np.nan
    return out

# ------------------------------------------------------------------ model: ridge logistic anchored on the market
COLS = ["one", "zm", "zd", "xp", "pair", "xu", "unp", "z", "cg"]
def matrix(E, design, tag=""):
    n = len(E); none = E["at" + tag].values == 3; c = [np.ones(n), np.where(none, 0., E["zm" + tag].values), E["zd" + tag].values, E.xp.values, E.pair.values, E.xu.values, E.unp.values]
    if DESIGNS[design]["extra"]: c += [E.z.values, E["cg" + tag].values]
    return np.column_stack(c)
def prior(k, at): b = np.zeros(k); b[1] = 1.; b[2] = 1. if at == 3 else 0.; return b         # start = the market alone; without any market = the baseline
def lin(M_, b):
    out = np.zeros(len(M_))
    for i in range(M_.shape[1]): out = out + M_[:, i] * b[i]
    return out                                          # plain sums: the same bits for one date and for a whole history
def keys(E, design, tag=""):
    d = DESIGNS[design]; at = E["at" + tag].values.astype(int); k1 = at * 10 + E.lt_i.values.astype(int); k2 = k1 * 10 + E.fam_i.values.astype(int); a = E.app_i.values.astype(int) * 2 + (E.s.values > 0)
    return at, k1, k2, (a if d["app"] == "side" else a * 10 + E.lt_i.values.astype(int))
def eta(M_, K, P):
    out = np.zeros(len(M_)); k = K[2] if P["2"] else K[1] if P["1"] else K[0]
    for v, i in F.groups(k).items():
        l2 = P["2"].get(str(v)); v1 = v // 10 if P["2"] else v; l1 = P["1"].get(str(v1)); a0 = v1 // 10 if P["1"] else v
        b = l2 if l2 is not None else l1 if l1 is not None else P["0"].get(str(a0)); b = prior(M_.shape[1], a0) if b is None else np.asarray(b, float); out[i] = lin(M_[i], b)
    return out
def apply(E, P, tag=""):
    """final probability of the leg side: P(win | the leg stands)"""
    M_ = matrix(E, P["design"], tag); K = keys(E, P["design"], tag); e = eta(M_, K, P); out = np.empty(len(E))
    for v, i in F.groups(K[3]).items(): a = P["A"].get(str(v), [0., 1.]); out[i] = expit(a[0] + a[1] * e[i])
    return np.where(E["ok" + tag].values, out, np.nan)
def fit(E, y, w, design):
    """parameters from settled legs (strict inputs). Every fit starts from its prior, so the result depends on the data alone"""
    d = DESIGNS[design]; P = {"design": design, "0": {}, "1": {}, "2": {}, "A": {}, "n": int(len(E))}
    if not len(E): return P
    M_ = matrix(E, design); K = keys(E, design); r = lambda b: [float(v) for v in b]
    for v, i in F.groups(K[0]).items(): P["0"][str(v)] = r(F.newton(M_[i], y[i], w[i], prior(M_.shape[1], v), LAM, it=25))
    if d["l1"]:
        for v, i in F.groups(K[1]).items(): P["1"][str(v)] = r(F.newton(M_[i], y[i], w[i], np.array(P["0"][str(v // 10)]), LAM, it=25))
    if d["l2"]:
        for v, i in F.groups(K[2]).items(): P["2"][str(v)] = r(F.newton(M_[i], y[i], w[i], np.array(P["1"][str(v // 10)]), LAM, it=25))
    e = eta(M_, K, P); Z = np.column_stack([np.ones(len(e)), e])
    for v, i in F.groups(K[3]).items(): P["A"][str(v)] = r(F.newton(Z[i], y[i], w[i], np.array([0., 1.]), LAM, it=25))
    return P
def score_frame(E, P):
    """THE scoring step. ev and score for both price variants"""
    out = {}; be = E.be.values.astype(float); t = np.nan_to_num(E.p_tie.values.astype(float))
    for tag in ("", "_latest"): p = apply(E, P, tag); out["p_win" + tag] = p; out["ev" + tag] = (1 - t) * (p / be - 1); out["score" + tag] = score_of(p, E.app_i.values)
    return pd.DataFrame(out)

# ------------------------------------------------------------------ one date from the database (daily job and replays)
_G = {}
def booster(txt):
    import lightgbm as lgb
    k = hash(txt); 
    if k not in _G: _G[k] = lgb.Booster(model_str=txt)
    return _G[k]
def run_day(c, D, L, p_strict=None):
    """score one slate from what is stored: baseline DAY rows of D, posted lines before D, the month's parameters. L: legs of D from load_legs(outcomes=False). p_strict: strict price computed by the caller for L (else the stored one)"""
    D = str(pd.Timestamp(D).date()); mon = D[:7]; L = L if p_strict is None else L.assign(p_strict=p_strict); pids = sorted({int(p) for p in L.pid.dropna()}); alias = load_alias(c); M = load_maps(c)
    if not c.execute(f"SELECT 1 FROM {NS}x2_baseline_v2_rows WHERE game_date=%s AND layer='D' LIMIT 1", (D,)).fetchone(): return None, {"status": "no_day_baseline"}
    w = ",".join(map(str, pids)) or "-1"; B = Base(c, f"game_date<='{D}' AND player_id IN ({w})"); LN = Lines(load_lines(c, D, pids), B, M, alias)
    hm, hd, hb = get_model(c, "hist", mon, True); pm, P, _ = get_model(c, "final", mon, True); _, cfg, _ = get_model(c, "config", "all"); h = booster(zlib.decompress(bytes(hb)).decode()) if hb is not None else None
    E = features_date(L, D, B, LN, M, alias, cfg["phid"], h); return pd.concat([E, score_frame(E, P)], axis=1), {"status": "ok" if pm == mon else "older_parameters", "params_month": pm, "hist_month": hm, "day_layer_players": int(len(set(B.pid[B.dn == dnum([D])[0]]))), "earlier_lines": int(len(LN.line))}

def store_scores(c, D, L, R, only_missing=False):
    """rows of these legs are replaced (or, for a catch-up, only added when absent)"""
    N = ids(c, "names", "nk_id", "name_key", L.nk.unique()); Q = ids(c, "props", "prop_id", "prop", L["prop"].unique()); at = np.array(list(ATY))
    S = pd.DataFrame(dict(game_date=str(D), nk_id=L.nk.map(N).values, line=L.line.values, p_win=f4(R.p_win), p_win_latest=f4(R.p_win_latest), p_tie=f4(R.p_tie), p_base=f4(R.p_base), break_even=f4(R.be), app=R.app_i.values, prop_id=L["prop"].map(Q).values, fv=FV, side=L.side.values, anchor=at[R["at"].values], anchor_latest=at[R.at_latest.values]))
    with c.transaction():
        c.execute(f"CREATE TEMP TABLE f2_new (LIKE {T}scores) ON COMMIT DROP"); copy_csv(c, "f2_new", S); k = f"s.game_date='{D}' AND s.app=n.app AND s.nk_id=n.nk_id AND s.prop_id=n.prop_id AND s.line=n.line AND s.side=n.side"
        if not only_missing: c.execute(f"DELETE FROM {T}scores s USING f2_new n WHERE {k}")
        r = c.execute(f"INSERT INTO {T}scores SELECT n.* FROM f2_new n" + (f" WHERE NOT EXISTS (SELECT 1 FROM {T}scores s WHERE {k})" if only_missing else "")).rowcount
    return r
def f4(v): return np.asarray(v, np.float32)

def save_price(c, D, L, ps, rows, wipe):
    """strict prices that differ from the stored price, for dates after the last date of x2_strict_price: the monthly refit reads them"""
    if c.execute(f"SELECT 1 FROM {NS}x2_strict_dates WHERE game_date=%s LIMIT 1", (D,)).fetchone(): return
    k = ["app", "nk", "prop", "line", "side"]; pm = L.p_mkt.values.astype(float); late = rows & np.isfinite(pm) & ~(np.abs(pm - ps) < 1e-9); z = L.loc[late, k].rename(columns={"nk": "name_key"}); z.insert(0, "game_date", D); z["p_strict"] = f4(ps[late])
    with c.transaction():
        if wipe: c.execute(f"DELETE FROM {T}price WHERE game_date=%s AND name_key = ANY(%s)", (D, sorted(set(L.nk[rows]))))
        copy_csv(c, T + "price", z); c.execute(f"INSERT INTO {T}priced_dates (game_date, legs) VALUES (%s,%s) ON CONFLICT (game_date) DO UPDATE SET legs=EXCLUDED.legs{'' if wipe else '+x2_final2_priced_dates.legs'}, at=now()", (D, int(rows.sum())))

def daily(c, D, legs, p_strict, tip, keep, live, strict_fn=None):
    """called by nba/x2_daily_final.score() after its own output is written. legs: that function's frame (in its order), p_strict / tip / keep aligned with it"""
    setup(c); D = str(pd.Timestamp(D).date()); L = load_legs(c, D, D); k = ["app", "nk", "prop", "line", "side"]
    a = legs[k].assign(ps=np.asarray(p_strict, float), kp=np.asarray(keep, bool), tp=pd.to_datetime(pd.Series(tip), utc=True).astype(str).values, gid=legs.gid.values, snap=legs.snap.values).drop_duplicates(k); J = L[k].merge(a, on=k, how="left"); assert len(J) == len(L)
    ps = np.where(J.kp.isna().values, L.p_strict.values.astype(float), J.ps.values.astype(float)); R, info = run_day(c, D, L, ps)
    if R is None: return 0, info
    kp = J.kp.fillna(False).values.astype(bool); info.update(legs=len(L), written=int(kp.sum()), scored=int(np.isfinite(R.p_win.values[kp]).sum()), scored_latest=int(np.isfinite(R.p_win_latest.values[kp]).sum()))
    if not kp.any(): return 0, info
    save_price(c, D, L, ps, kp, True)
    at = np.array(list(ATY)); Z = pd.DataFrame(dict(game_date=D, app=L.app, name_key=L.nk, player_id=L.pid.astype("Int64"), prop=L["prop"], line=L.line, side=L.side, ltype=R.ltype, game_id=J.gid, snapshot_ts=J.snap, tip_utc=J.tp.replace("NaT", None), mult=L.mult, break_even=f4(R.be), p_base=f4(R.p_base), p_corr=f4(R.p_corr), p_tie=f4(R.p_tie),
        p_mkt_strict=f4(ps), p_mkt_latest=f4(L.p_mkt), anchor=at[R["at"].values], anchor_latest=at[R.at_latest.values], p_win=f4(R.p_win), ev=f4(R.ev), score=f4(R.score), p_win_latest=f4(R.p_win_latest), ev_latest=f4(R.ev_latest), score_latest=f4(R.score_latest), params_month=info["params_month"], formula_version=VERSION, pre_tip=bool(live)))[kp]
    with c.transaction():
        if live: c.execute(f"DELETE FROM {NS}x2_daily_final2 WHERE game_date=%s AND (tip_utc>now() OR NOT pre_tip)", (D,))
        else: c.execute(f"DELETE FROM {NS}x2_daily_final2 WHERE game_date=%s AND NOT pre_tip", (D,))
        copy_csv(c, NS + "x2_daily_final2", Z); c.execute(f"DELETE FROM {NS}x2_daily_final2 WHERE game_date < (SELECT min(d) FROM (SELECT DISTINCT game_date d FROM {NS}x2_daily_final2 ORDER BY 1 DESC LIMIT {KEEP}) z)")
    if live or not c.execute(f"SELECT 1 FROM {T}scores WHERE game_date=%s LIMIT 1", (D,)).fetchone(): store_scores(c, D, L[kp].reset_index(drop=True), R[kp].reset_index(drop=True))
    if live: info["caught_up"] = catch_up(c, D, strict_fn)
    return int(kp.sum()), info
def catch_up(c, D, strict_fn=None):
    """boards archived after a slate was scored: score only the legs that have no row yet (last 8 days, never today). strict_fn(date, legs) returns their strict price"""
    out = {}
    for d, n in c.execute(f"SELECT game_date::text, count(*) FROM {F.LEGS} WHERE app = ANY(%s) AND game_date >= %s::date - 8 AND game_date < %s::date AND playable AND line_type<>'promo' GROUP BY 1 ORDER BY 1", (APPS, D, D)).fetchall():
        have = c.execute(f"SELECT count(*) FROM {T}scores WHERE game_date=%s", (d,)).fetchone()[0]
        if have >= n: continue
        L = load_legs(c, d, d); have = set(c.execute(f"SELECT app, name_key, prop, line::float8, side FROM {T}v WHERE game_date=%s", (d,)).fetchall()); new = np.array([t not in have for t in zip(L.app, L.nk, L["prop"], L.line.astype(float), L.side)], bool)
        if strict_fn is not None and not c.execute(f"SELECT 1 FROM {NS}x2_strict_dates WHERE game_date=%s LIMIT 1", (d,)).fetchone(): ps = np.asarray(strict_fn(d, L), float); L["p_strict"] = np.where(new, ps, L.p_strict.values.astype(float)); save_price(c, d, L, ps, new, False)
        R, info = run_day(c, d, L); out[d] = store_scores(c, d, L, R, True) if R is not None else info["status"]
    return out

# ------------------------------------------------------------------ history: the same functions date by date, and the monthly refit
FITCOLS = ["at", "zm", "zd", "cg", "ok", "z", "xp", "pair", "xu", "unp", "app_i", "lt_i", "fam_i", "s"]
def phi_defaults(B):
    """dispersion for a player without a baseline row: median of 2024-25, frozen"""
    m = B.dn < int(dnum(["2025-07-01"])[0]); return {p: float(np.median(B.ph[m, i])) for i, p in enumerate(NEED)}
def month_list(a, b): return [str(x) for x in pd.period_range(a[:7], b[:7], freq="M")]
def ensure_hist(c, LN, B, months, save=True, only_new=True):
    """the gap model of every month, fitted on earlier dates only"""
    A = LN.own_feats(B); out = {}
    for m in months:
        r = get_model(c, "hist", m) if only_new else (None,) * 3
        if r[0] is None:
            txt, n = fit_hist(LN, B, A, m); out[m] = txt
            if save: save_model(c, "hist", m, {"rows": n}, None if txt is None else zlib.compress(txt.encode()))
        else: out[m] = None if r[2] is None else zlib.decompress(bytes(r[2])).decode()
    return out
def history(c, a, b, H=None, outcomes=True, save=True, only_new=True):
    """yields (date, legs, features) for every date in [a, b]; H = gap models by month (fitted and stored here when not given)"""
    B = Base(c, f"game_date<='{b}'"); M = load_maps(c); alias = load_alias(c); LN = Lines(load_lines(c, str((pd.Timestamp(b) + pd.Timedelta(days=1)).date())), B, M, alias); log("baseline rows", len(B.pid), "earlier lines", len(LN.line)); _, cfg, _ = get_model(c, "config", "all")
    if cfg is None: cfg = {"phid": phi_defaults(B)}; save_model(c, "config", "all", cfg)
    if H is None: H = ensure_hist(c, LN, B, month_list(a, b), save, only_new); log("gap models", {m: (h is not None) for m, h in H.items()})
    for mon in month_list(a, b):
        lo = max(a, mon + "-01"); hi = min(b, str(pd.Period(mon, "M").end_time.date())); L = load_legs(c, lo, hi, outcomes); h = booster(H[mon]) if H.get(mon) else None
        for d, i in L.groupby("d", sort=True).indices.items(): G = L.iloc[i].reset_index(drop=True); yield d, G, features_date(G, d, B, LN, M, alias, cfg["phid"], h)
def training(d, L, E):
    """settled legs of one date with their weight: one physical outcome (player, prop, line) counts once however many apps and sides post it"""
    y = label(L); ok = np.isfinite(y) & E.ok.values; Z = E.loc[ok, FITCOLS].copy(); Z["y"] = y[ok]; u = L.loc[ok, ["nk", "prop", "line"]]; Z["w"] = 1. / u.groupby(["nk", "prop", "line"]).nk.transform("size").values; Z["dn"] = int(dnum([d])[0]); return Z
def fit_final(TR, month, design): t = TR[TR.dn.values < int(dnum([month + "-01"])[0])]; return fit(t, t.y.values, t.w.values, design)
def refit_month(c, month):
    """parameters of a new month from everything dated before it (run on the 1st; the first live run of the month uses the last stored month until then)"""
    setup(c); _, cfg, _ = get_model(c, "config", "all"); end = str((pd.Timestamp(month + "-01") - pd.Timedelta(days=1)).date()); TR = pd.concat([training(d, L, E) for d, L, E in history(c, "2024-10-01", end)], ignore_index=True)
    B = Base(c, f"game_date<='{end}'"); M = load_maps(c); LN = Lines(load_lines(c, month + "-01"), B, M, load_alias(c)); ensure_hist(c, LN, B, [month]); P = fit_final(TR, month, cfg["design"]); save_model(c, "final", month, P)
    un = c.execute(f"SELECT count(DISTINCT game_date) FROM {F.LEGS} WHERE app='prizepicks' AND won IS NOT NULL AND game_date > (SELECT max(game_date) FROM {NS}x2_settle_legs)").fetchone()[0]; return {"month": month, "training_legs": P["n"], "dates_without_official_settlement": int(un)}
def monthly(c):
    """fit the current month when it is missing (first run of a month)"""
    m = str(pd.Timestamp.now(tz="America/New_York").date())[:7]; setup(c); return {"month": m, "status": "already fitted"} if get_model(c, "final", m)[0] else refit_month(c, m)
