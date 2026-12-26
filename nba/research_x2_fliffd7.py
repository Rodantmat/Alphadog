#!/usr/bin/env python3
"""X2 FLIFFD7: attack and extend the Fliff "published" ranking (X2_FS_R1, variant A_pub). Research only.

Own loader, own weekly recalibration (ridge logistic), own ranker, own composer, own metrics. research_x2_fs.py and
research_x2_apps3.py are NOT imported. The HP (final probability) and its features come from research_x2_final
(F.build / F.final_of), which is the definition of HP. Non-Fliff slip settlement: research_x2_settle.settle_slip.
Writes only nba_research.x2_fliffd7_out. env: BOOT, DRAWS, NOISE (noise draws), MAX_MIN.

RANK (written definition): p = weekly walk-forward ridge logistic (lam 30, trained on earlier weeks of the same app and
season, needs 2000 legs) of [1, logit HP, logit base - logit HP, logit p_mkt - logit HP, has p_mkt, logit(q) - logit HP,
hinge(q), short(q), side O, side O * logit q], q = 1/multiplier (Underdog UD_BE/multiplier), prior = HP alone.
EV = p * multiplier - 1; one leg per player per day (highest EV); top N.
"""
import json, math, os, sys, time
from itertools import combinations
import numpy as np
import pandas as pd
from scipy.special import expit

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_final as F
import research_x2_pricing as PR
import research_x2_settle as ST

T0 = time.time()
BOOT = int(os.environ.get("BOOT", "2000"))
DRAWS = int(os.environ.get("DRAWS", "500"))
NOISE = int(os.environ.get("NOISE", "15"))
OUT = "nba_research.x2_fliffd7_out"
ROWS = []
UD_BE = 6.5 ** (-1 / 3)
KEY = ["d", "app", "nk", "prop", "line", "side"]
PUB0, PUB1 = "2026-11-02", "2026-12-22"


def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)


def cl(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float):
        return None if not math.isfinite(v) else round(v, 5)
    return v


def emit(section, **r):
    r = {k: cl(v) for k, v in r.items()}
    ROWS.append((section, len(ROWS), json.dumps(r, default=str)))
    if section not in ("pick", "bs_day"): print(section, json.dumps(r, default=str), flush=True)


def save(c):
    if not ROWS: return
    with c.cursor() as cur:
        with cur.copy(f"COPY {OUT} FROM STDIN") as cp:
            for x in ROWS: cp.write_row(x)
    ROWS.clear()


# ---------------------------------------------------------------- loading
COLS = F.LEGCOLS + (", won, void::int void, team, opp, game_id game, stat_actual stat, min10, spread, side_status, special,"
                    " prediction_market::int pred, extract(epoch from snapshot_ts) ts")


def months(lo, hi):
    for p in pd.period_range(lo[:7], hi[:7], freq="M"):
        yield str(p), f"game_date BETWEEN '{p.start_time.date()}' AND '{p.end_time.date()}'"


def params_for(PARAMS, m):
    k = [x for x in PARAMS if x <= m]
    return PARAMS[max(k)] if k else None


def hp_of(S, P):
    if P is None or not len(S): return np.full(len(S), np.nan)
    return F.final_of(S, F.deser(P["c"]), F.deser(P["r"]), P["design"])[0]


def q_of(app, mult):
    return np.clip(np.where(app == "underdog", UD_BE / mult, 1 / mult), .01, .98)


FEATCOLS = ["app", "ltype", "lt_i", "at", "app_i", "has", "z", "cgap", "xa", "xc", "xm", "hp_ok", "side", "mult", "mult_model", "xap", "pair", "unp", "fam_i"]
KEEP = ["d", "app", "nk", "prop", "line", "side", "ltype", "mult", "mult_src", "p_mkt", "team", "game", "won", "void", "stat",
        "min10", "spread", "side_status", "special", "pred", "ts", "p_core"]


def finish(K):
    K["line"] = K.line.astype(float).round(2)
    K["base"] = np.where(K.side.values == "O", K.p_core.astype(float), 1 - K.p_core.astype(float))
    K["mult"] = K["mult"].astype(float)
    K["won"] = K.won.astype(float)
    K.loc[K["void"] == 1, "won"] = np.nan
    return K


def load_month(c, where, PHID):
    B = F.load_base(c, where)
    raw = F.q(c, f"SELECT {COLS} FROM {F.LEGS} WHERE {where} AND playable AND line_type<>'promo'")
    if not len(raw): return None, None
    raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
    return raw, B


# ---------------------------------------------------------------- own recalibration
def lg(p): p = np.clip(p, .005, .995); return np.log(p / (1 - p))


def features(K, hpcol="hp"):
    q = q_of(K.app.values, K["mult"].values)
    xq = lg(q); o = (K.side.values == "O").astype(float)
    hp = K[hpcol].values.astype(float); hp = np.where(np.isfinite(hp), hp, q); xh = lg(hp)
    b = K.base.values.astype(float); base = np.where(np.isfinite(b), lg(np.nan_to_num(b, nan=.5)) - xh, 0.)
    mk = K.p_mkt.values.astype(float); has = np.isfinite(mk)
    mkd = np.where(has, lg(np.nan_to_num(mk, nan=.5)) - xh, 0.)
    X = np.column_stack([np.ones(len(K)), xh, base, mkd, has.astype(float), xq - xh, np.maximum(0, -xq - 1.0), np.maximum(0, xq - .4), o, o * xq])
    pri = np.zeros(10); pri[1] = 1
    return X, pri


def ridge(X, y, pri, lam, start=None):
    b = (pri if start is None else start).copy(); P = np.eye(len(pri)) * lam
    for _ in range(25):
        p = expit(X @ b)
        step = np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + P, X.T @ (p - y) + lam * (b - pri))
        m = np.abs(step).max()
        if m > 2: step *= 2 / m
        b = b - step
        if m < 1e-6: break
    return b


def week_of(d):
    t = pd.to_datetime(d)
    return (t - pd.to_timedelta(t.dt.dayofweek, unit="D")).dt.strftime("%Y-%m-%d").values


def recal(K, hpcol="hp", lam=30., freeze=None):
    """walk-forward by week; K = legs of ONE app, ONE season. freeze = date: never train on d >= freeze."""
    X, pri = features(K, hpcol); y = K.won.values.astype(float); d = K.d.values.astype(str); g = np.isfinite(y)
    wk = week_of(K.d); out = np.full(len(K), np.nan); warm = None
    for w in np.unique(wk):
        cut = w if freeze is None else min(w, freeze)
        tr = np.flatnonzero((d < cut) & g); te = np.flatnonzero(wk == w)
        if len(tr) < 2000: continue
        warm = ridge(X[tr], y[tr], pri, lam, warm)
        out[te] = expit(X[te] @ warm)
    return out


# ---------------------------------------------------------------- ranking, payouts, slips
def pm_of(K):
    """flat price of one leg in the app: multiplier (fliff, sleeper), UD multiplier/UD_BE, PP/Betr power-3 break-even."""
    a = K.app.values; m = K["mult"].values.astype(float)
    pp = 1 / PR.breakeven("prizepicks", "power3"); bt = 1 / PR.breakeven("betr", "perfect3")
    return np.where(a == "underdog", m / UD_BE, np.where(a == "prizepicks", pp, np.where(a == "betr", bt, m)))


def rank(K, ev, N=30):
    z = K.assign(ev=np.asarray(ev, float))
    z = z[np.isfinite(z.ev)].sort_values(["d", "ev", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    z = z.drop_duplicates(["d", "nk"]).copy()
    z["rk"] = z.groupby("d").cumcount() + 1
    z = z[z.rk <= N].copy()
    z["pm"] = pm_of(z)
    z["st"] = np.where(z["void"] == 1, "V", np.where(z.won == 1, "W", np.where(z.won == 0, "L", "N")))
    if "status" in z: z["st"] = np.where(z.status.isin(["W", "L", "V", "T"]), z.status, z.st)
    z["r1"] = np.where(z.st == "W", z.pm - 1, np.where(z.st == "L", -1.0, 0.0))
    z["gr"] = z.st.isin(["W", "L"]).astype(int)
    return z


def dayci(day, num, den, seed=3):
    """ratio-of-sums ROI with day-clustered bootstrap."""
    T = pd.DataFrame({"d": day, "n": num, "k": den}).groupby("d").sum()
    if T.k.sum() == 0: return float("nan"), float("nan"), float("nan")
    rng = np.random.default_rng(seed); i = rng.integers(0, len(T), (BOOT, len(T)))
    bs = T.n.values[i].sum(1) / np.maximum(T.k.values[i].sum(1), 1e-9)
    return 100 * T.n.sum() / T.k.sum(), 100 * np.quantile(bs, .025), 100 * np.quantile(bs, .975)


def flat_row(z):
    g = z[z.gr == 1]
    r, lo, hi = dayci(g.d.values, g.r1.values, np.ones(len(g)))
    return dict(n=len(g), days=g.d.nunique(), hit=100 * (g.st == "W").mean() if len(g) else np.nan,
                be=100 * (1 / g.pm).mean() if len(g) else np.nan, roi=r, lo=lo, hi=hi,
                p_mkt=100 * g.p_mkt.mean(), edge_mkt=100 * (g.pm * g.p_mkt - 1).mean(), mult=g["mult"].mean())


def fliff_pay(mults, sts, games, n0):
    """official Fliff pick'em: floor 2dp; a void removes every pick of its game; 2-pick survivor pays if it won else refund."""
    chain = {g for s, g in zip(sts, games) if s == "V"}
    live = [(m, s) for m, s, g in zip(mults, sts, games) if s in ("W", "L") and g not in chain]
    if len(live) < n0:
        if len(live) == 1:
            return math.floor(live[0][0] * 100 + 1e-9) / 100 if (n0 == 2 and live[0][1] == "W") else 1.0
        if not live: return 1.0
    if any(s != "W" for _, s in live): return 0.0
    return math.floor(math.prod(m for m, _ in live) * 100 + 1e-9) / 100


SM = {"W": "win", "L": "loss", "V": "void", "T": "tie", "N": "void"}


def pay(app, structure, rows):
    """rows = (mult, st, game, side, team, nk)"""
    if app == "fliff":
        return fliff_pay([r[0] for r in rows], [r[1] for r in rows], [r[2] for r in rows], len(rows))
    legs = [{"status": SM[r[1]], "team": r[4], "game_id": r[2], "side": "more" if r[3] == "O" else "less", "player": r[5],
             "line_type": "standard"} for r in rows]
    mm = None if app in ("prizepicks", "betr") else [r[0] for r in rows]
    return ST.settle_slip(app, structure, legs, mm)


def day_legs(z):
    z = z.sort_values(["d", "rk"])
    return {d: list(zip(g["mult"].values.astype(float), g.st.values, g.game.astype(str).values, g.side.values,
                        g.team.astype(str).values, g.nk.values)) for d, g in z.groupby("d", sort=True)}


def compose(p, k, order):
    left = list(order); out = []
    while len(left) >= k:
        cur, games = [], set()
        for i in left:
            if p[i][2] in games: continue
            cur.append(i); games.add(p[i][2])
            if len(cur) == k: break
        if len(cur) < k: left.pop(0); continue
        for i in cur: left.remove(i)
        out.append(cur)
    return out


def combos_row(app, z, k, structure="max"):
    """every cross-game k-combination of the day's selection (no random grouping)."""
    D = day_legs(z); day, num, den = [], [], []
    for d, p in D.items():
        s = n = 0
        for c in combinations(range(len(p)), k):
            if len({p[i][2] for i in c}) < k: continue
            s += pay(app, structure, [p[i] for i in c]) - 1; n += 1
        day.append(d); num.append(s); den.append(n)
    r, lo, hi = dayci(np.array(day), np.array(num), np.array(den))
    return dict(roi=r, lo=lo, hi=hi, combos=int(sum(den)), days=int(sum(1 for x in den if x))), (day, num, den)


def streak(flags):
    b = c = 0
    for f in flags:
        c = c + 1 if f else 0; b = max(b, c)
    return b


def mdd(x):
    eq = np.concatenate([[0], np.cumsum(x)]); return float((np.maximum.accumulate(eq) - eq).max())


def risk(app, z, k, structure, stake, order="random", draws=None):
    """slips: each leg at most once a day, different games. random groupings -> medians; order='rank' -> fixed rank order."""
    D = day_legs(z); days = list(D); draws = 1 if order == "rank" else (draws or DRAWS)
    rng = np.random.default_rng(11); cache = {}
    prof = np.zeros((draws, len(days))); ns = np.zeros_like(prof); win = np.zeros_like(prof)
    for j, d in enumerate(days):
        p = D[d]
        for r in range(draws):
            o = range(len(p)) if order == "rank" else rng.permutation(len(p)).tolist()
            for s in compose(p, k, o):
                key = (j, tuple(sorted(s)))
                v = cache.get(key)
                if v is None: v = cache[key] = pay(app, structure, [p[i] for i in s])
                prof[r, j] += (v - 1) * stake; ns[r, j] += 1; win[r, j] += v > 1
    n = ns.mean(0); m = prof.mean(0)
    if n.sum() == 0: return None
    r, lo, hi = dayci(np.array(days), m, n * stake)
    dd, ls, dr, ld = [], [], [], []
    for i in range(draws):
        h = ns[i] > 0; x = prof[i][h]
        dd.append(mdd(x)); ls.append(streak(x < 0)); dr.append(streak(win[i][h] == 0)); ld.append((x < 0).mean())
    boot = []
    for b in range(2000):
        i = rng.integers(0, draws); idx = rng.integers(0, len(days), len(days))
        boot.append(mdd(prof[i][idx][ns[i][idx] > 0]))
    q95 = float(np.quantile(boot, .95))
    return dict(days=int((n > 0).sum()), slips=float(n.sum()), spd=float(n.sum() / (n > 0).sum()), roi=r, lo=lo, hi=hi,
                profit=float(m.sum()), maxdd=float(np.median(dd)), maxdd_p95group=float(np.quantile(dd, .95)), maxdd_boot95=q95,
                lose_run=float(np.median(ls)), drought=float(np.median(dr)), lose_days=100 * float(np.mean(ld)),
                bank25=4 * float(np.median(dd)), bank25_boot95=4 * q95)


STRUCT = {"fliff": [("max", 2), ("max", 3), ("max", 4), ("max", 5), ("max", 6)],
          "fliff_sb": [("max", 2), ("max", 3)], "sleeper": [("max", 2), ("max", 3), ("max", 4)],
          "underdog": [("standard", 2), ("flex", 3), ("flex", 4), ("flex", 5)],
          "prizepicks": [("power", 2), ("power", 3), ("flex", 3), ("flex", 4), ("flex", 5), ("flex", 6)],
          "betr": [("perfect", 2), ("perfect", 3), ("flex", 3), ("flex", 4)]}
STAKE = {"fliff": 10, "fliff_sb": 10, "sleeper": 5, "underdog": 2, "prizepicks": 5, "betr": 2}


def norm_noise_pool(C):
    """pairs (residual O, residual U, over won) of real Fliff legs, keyed (prop, p bin of the over)."""
    o = C[C.side == "O"].set_index(["d", "nk", "prop", "line"]); u = C[C.side == "U"].set_index(["d", "nk", "prop", "line"])
    j = o[["resid", "p_mkt", "won"]].join(u[["resid"]], rsuffix="_u", how="inner").dropna(subset=["resid", "resid_u"]).reset_index()
    j["pb"] = np.digitize(j.p_mkt, [.3, .4, .45, .5, .55, .6, .7])
    return j


class Price:
    """log(mult) = f(logit of fair side probability, side, prop), OLS on real Fliff legs."""
    def __init__(self, T, props):
        self.props = list(props)
        self.b = np.linalg.lstsq(self.X(T.p_mkt.values, T.side.values, T["prop"].values), np.log(T["mult"].values), rcond=None)[0]

    def X(self, p, side, prop):
        z = lg(np.asarray(p, float)); o = (np.asarray(side) == "O").astype(float)
        cols = [np.ones(len(z)), z, z ** 2, z ** 3, o, o * z]
        prop = np.asarray(prop)
        for k in self.props[1:]:
            d = (prop == k).astype(float); cols += [d, d * z, d * o]
        return np.column_stack(cols)

    def __call__(self, p, side, prop):
        return self.X(p, side, prop) @ self.b


def main():
    import signal; signal.alarm(int(os.environ.get("MAX_MIN", "180")) * 60)
    c = F.conn()
    with c.cursor() as cur:
        cur.execute(f"DROP TABLE IF EXISTS {OUT}"); cur.execute(f"CREATE TABLE {OUT} (section text, row_no int, data jsonb)")
        cur.execute("SELECT data FROM nba_research.x2_final_out WHERE section='params'")
        PARAMS = {r[0]["month"]: r[0] for r in cur.fetchall()}
    PHID = PARAMS[max(PARAMS)]["phid"]

    # ================================================================ 2026-27: all apps, three HP variants
    strict = F.q(c, "SELECT game_date d, app, name_key nk, prop, line, side, late_min FROM nba_research.x2_strict_price WHERE late_min>0")
    strict["line"] = strict.line.astype(float).round(2); strict = strict.drop_duplicates(KEY)
    fb = F.q(c, f"SELECT game_date d, name_key nk, prop, extract(epoch from min(snapshot_ts)) fts FROM {F.LEGS} WHERE app='fliff' GROUP BY 1,2,3")
    fbd = F.q(c, f"SELECT game_date d, extract(epoch from min(snapshot_ts)) fdts FROM {F.LEGS} WHERE app='fliff' GROUP BY 1")
    split_dates = sorted(F.q(c, f"SELECT DISTINCT game_date d FROM {F.LEGS} WHERE app='fliff' AND game_date<='{PUB1}'").d.astype(str))
    pub_dates = [d for d in split_dates if d >= PUB0]
    HALF = pub_dates[len(pub_dates) // 2]
    Cs = []
    for m, where in months("2026-10-01", "2026-12-31"):
        raw, B = load_month(c, where, PHID)
        if raw is None: continue
        L = F.build(raw, B, PHID)
        P = params_for(PARAMS, m)
        L["hp"] = hp_of(L, P)
        L["hp_frz"] = hp_of(L, params_for(PARAMS, min(m, HALF[:7])))
        # placement rule: another app's sportsbook price is usable only if stamped <= the Fliff board + 10 min
        r2 = raw.copy(); r2["line"] = r2.line.astype(float).round(2)
        r2 = r2.merge(strict, on=KEY, how="left")
        r2 = r2.merge(fb, on=["d", "nk", "prop"], how="left").merge(fbd, on="d", how="left")
        assert len(r2) == len(raw)
        stamp = r2.ts + 60 * r2.late_min.fillna(0)
        cut = r2.fts.fillna(r2.fdts) + 600
        late = (r2.app != "fliff") & (stamp > cut)
        r2.loc[late, "p_mkt"] = np.nan
        L2 = F.build(r2[raw.columns], B, PHID)
        key = L[KEY].copy()
        L2h = L2[KEY].assign(hp10=hp_of(L2, P)).drop_duplicates(KEY)
        L["hp10"] = key.merge(L2h, on=KEY, how="left").hp10.values
        emit("placement", month=m, legs=len(L), other_app_prices_dropped=int(late.sum()), priced=int(raw.p_mkt.notna().sum()),
             fliff_hp_mae=float(np.nanmean(np.abs(L.hp - L.hp10)[L.app.values == "fliff"])) if (L.app == "fliff").any() else np.nan)
        Cs.append(finish(L[KEEP + ["hp", "hp_frz", "hp10"]].copy()))
        log("month", m, len(L))
    C = pd.concat(Cs, ignore_index=True); del Cs
    S = F.q(c, "SELECT game_date d, app, name_key nk, prop, line, side, status FROM nba_research.x2_settle_legs")
    S["line"] = S.line.astype(float).round(2); S = S.drop_duplicates(KEY)
    C = C.merge(S, on=KEY, how="left"); del S
    hi_date = str(C[(C.app == "fliff") & C.status.isin(["W", "L"])].d.max())
    emit("meta", hi=hi_date, half=HALF, pub_days=len(pub_dates), legs=len(C))

    FL = C[(C.app == "fliff") & (C.won.notna() | (C["void"] == 1))].drop_duplicates(KEY).reset_index(drop=True)
    FL["p"] = recal(FL); FL["p10"] = recal(FL, "hp10"); FL["p_frz"] = recal(FL, "hp_frz", freeze=HALF)
    log("fliff recal")

    # ---------------------------------------------------------------- 1. reproduction
    FS = F.q(c, "SELECT d, rk, name_key nk, prop, line, side, mult fsm, status fst, p_pub, line_gap FROM nba_research.x2_fs_picks WHERE variant='A_pub' AND app='fliff'")
    FS["line"] = FS.line.astype(float).round(2)
    T = {}
    for nm, pc in (("published", "p"), ("place10", "p10")):
        T[nm] = rank(FL, FL[pc] * FL["mult"] - 1)
    for nm, z in T.items():
        for N in (5, 10):
            a = z[(z.rk <= N) & (z.d >= PUB0) & (z.d <= PUB1)]
            j = a.merge(FS[FS.rk <= N], on=["d", "nk", "prop", "line", "side"], how="outer", indicator=True, suffixes=("", "_fs"))
            both = j[j._merge == "both"]
            emit("repro", rule=nm, N=N, mine=len(a), theirs=int((FS.rk <= N).sum()), both=len(both),
                 mean_abs_p_diff=float(np.abs(both["p" if nm == "published" else "p10"] - both.p_pub).mean()),
                 mult_diff=int((np.abs(both["mult"] - both.fsm) > 1e-3).sum()), status_diff=int((both.st != both.fst).sum()), **flat_row(a))
    j = FS[FS.rk <= 10].merge(FL[KEY[0:1] + KEY[2:] + ["won", "status"]], on=["d", "nk", "prop", "line", "side"], how="left")
    emit("repro_fs_rows", rows=len(j), found_in_legs=int(j.won.notna().sum() + 0), status_wl=int(j.fst.isin(["W", "L"]).sum()),
         hit=100 * float((j.fst == "W").sum() / j.fst.isin(["W", "L"]).sum()))

    PER = {"pub_window": (PUB0, PUB1), "nov": (PUB0, "2026-11-30"), "dec_to_22": ("2026-12-01", PUB1),
           "after_22_fresh": ("2026-12-23", hi_date), "all": (PUB0, hi_date), "first_half": (PUB0, HALF), "second_half": (HALF, PUB1)}
    for nm, z in T.items():
        for per, (a0, a1) in PER.items():
            for N in (3, 5, 10, 20):
                a = z[(z.rk <= N) & (z.d >= a0) & (z.d <= a1)] if per != "first_half" else z[(z.rk <= N) & (z.d >= a0) & (z.d < a1)]
                if not len(a): continue
                emit("period", rule=nm, per=per, N=N, **flat_row(a))
                if N in (5, 10):
                    for k in (2, 3):
                        emit("period_combo", rule=nm, per=per, N=N, k=k, **combos_row("fliff", a, k)[0])
    zf = rank(FL, FL.p_frz * FL["mult"] - 1)
    for N in (5, 10):
        a = zf[(zf.rk <= N) & (zf.d >= HALF) & (zf.d <= PUB1)]
        emit("frozen", N=N, half=HALF, **flat_row(a))
        for k in (2, 3): emit("frozen_combo", N=N, k=k, **combos_row("fliff", a, k)[0])
    for N in (5, 10):
        a = T["place10"]; a = a[(a.rk <= N) & (a.d >= PUB0)]
        for w, g in a.groupby(week_of(a.d)):
            emit("week_pick", N=N, week=w, **flat_row(g))
    for _, r in T["place10"].iterrows():
        if r.rk <= 10 and r.d >= PUB0:
            emit("pick", rule="place10", d=r.d, rk=int(r.rk), nk=r.nk, prop=r["prop"], line=r.line, side=r.side, mult=r["mult"], st=r.st)

    # ---------------------------------------------------------------- simple alternative rankings (same board, same composer)
    board = FL[(FL.d >= PUB0) & np.isfinite(FL.p10)]
    alts = {"market_x_mult": board.p_mkt * board["mult"] - 1, "hp_x_mult": board.hp10 * board["mult"] - 1,
            "base_x_mult": board.base * board["mult"] - 1, "p_only_no_price": board.p10, "rule": board.p10 * board["mult"] - 1}
    for nm, ev in alts.items():
        for N in (5, 10):
            a = rank(board, ev, N)
            emit("alt_rank", rank=nm, N=N, under_share=100 * float((a.side == "U").mean()), **flat_row(a))
    for sd in ("O", "U"):
        sub = board[board.side == sd]
        for N in (5, 10):
            emit("side_only", side=sd, N=N, **flat_row(rank(sub, sub.p10 * sub["mult"] - 1, N)))
    # random unders matched on multiplier bucket and day
    BK = [0, 1.7, 1.8, 1.95, 2.2, 99]
    a = T["place10"]; a = a[(a.rk <= 10) & (a.d >= PUB0)]
    pool = board[(board.won.notna())].copy(); pool["mb"] = np.digitize(pool["mult"], BK)
    pool["r1"] = np.where(pool.won == 1, pool["mult"] - 1, -1.0)
    ex = pool.groupby(["d", "side", "mb"]).r1.mean()
    am = a[a.gr == 1].assign(mb=lambda x: np.digitize(x["mult"], BK))
    ctl = ex.reindex(pd.MultiIndex.from_frame(am[["d", "side", "mb"]])).values
    r, lo, hi = dayci(am.d.values, am.r1.values - ctl, np.ones(len(am)))
    emit("control_matched", control_roi=100 * float(np.nanmean(ctl)), excess=r, lo=lo, hi=hi, n=len(am))

    # ---------------------------------------------------------------- 2. decomposition
    cons = C[C.p_mkt.notna() & (C.d >= PUB0)].drop_duplicates(["d", "nk", "prop", "line", "side", "app"])
    cons = cons[cons.side == "O"].groupby(["d", "nk", "prop", "line"]).p_mkt.mean().reset_index()
    cons["dist"] = (cons.p_mkt - .5).abs()
    main_l = cons.sort_values(["d", "nk", "prop", "dist", "line"]).drop_duplicates(["d", "nk", "prop"])[["d", "nk", "prop", "line"]].rename(columns={"line": "main"})
    ng = FL.groupby("d").game.nunique()

    def decor(z):
        z = z.merge(main_l, on=["d", "nk", "prop"], how="left")
        gap = np.where(z.side == "O", z["main"] - z.line, z.line - z["main"])
        z["g_side"] = z.side
        z["g_prop"] = z["prop"]
        z["g_mult"] = pd.cut(z["mult"], BK, right=False).astype(str)
        z["g_gap"] = np.where(~np.isfinite(gap), "no sportsbook line", np.where(np.abs(gap) < 1e-6, "same as main", np.where(gap > 0, "easier than main", "harder than main")))
        z["g_min"] = pd.cut(z.min10.astype(float), [0, 20, 28, 34, 60], right=False).astype(str)
        s = z.spread.astype(float)
        z["g_fav"] = np.where(~np.isfinite(s), "na", np.where(s < -6, "spread<-6", np.where(s < 0, "spread -6..0", np.where(s <= 6, "spread 0..6", "spread>6"))))
        z["g_games"] = pd.cut(z.d.map(ng), [0, 4, 7, 9, 30]).astype(str)
        z["g_priced"] = np.where(z.p_mkt.notna(), "sportsbook priced", "no price at line")
        z["g_edge"] = pd.cut(z["mult"] * z.p_mkt - 1, [-9, -.10, -.05, 0, .05, 9]).astype(str)
        return z

    bz = board[board.won.notna()].assign(pm=lambda x: x["mult"], st=lambda x: np.where(x.won == 1, "W", "L"),
                                         r1=lambda x: np.where(x.won == 1, x["mult"] - 1, -1.0), gr=1)
    pk = decor(a); bz = decor(bz)
    for dim in ("g_side", "g_prop", "g_mult", "g_gap", "g_min", "g_fav", "g_games", "g_priced", "g_edge"):
        for val, g in pk.groupby(dim):
            gn = g[g.gr == 1]
            if not len(gn): continue
            boardg = bz[(bz[dim] == val) & (bz.side == "U")]
            boardo = bz[(bz[dim] == val) & (bz.side == "O")]
            emit("decomp", dim=dim, val=val, share=100 * len(g) / len(pk), board_under_hit=100 * float(boardg.won.mean()) if len(boardg) else np.nan,
                 board_under_roi=100 * float(boardg.r1.mean()) if len(boardg) else np.nan,
                 board_over_roi=100 * float(boardo.r1.mean()) if len(boardo) else np.nan, **flat_row(g))
    # Nov vs Dec difference of per-leg ROI, day bootstrap
    for N in (5, 10):
        z = T["place10"]; z = z[(z.rk <= N) & (z.d >= PUB0) & (z.gr == 1)]
        for lab, hi_ in (("to_22", PUB1), ("all", hi_date)):
            x = z[z.d <= hi_].groupby("d").r1.agg(["sum", "size"]); rng = np.random.default_rng(5)
            n_ = x[x.index < "2026-12-01"]; d_ = x[x.index >= "2026-12-01"]
            i = rng.integers(0, len(n_), (BOOT, len(n_))); k = rng.integers(0, len(d_), (BOOT, len(d_)))
            bs = d_["sum"].values[k].sum(1) / d_["size"].values[k].sum(1) - n_["sum"].values[i].sum(1) / n_["size"].values[i].sum(1)
            emit("nov_dec", N=N, window=lab, diff=100 * (d_["sum"].sum() / d_["size"].sum() - n_["sum"].sum() / n_["size"].sum()),
                 lo=100 * float(np.quantile(bs, .025)), hi=100 * float(np.quantile(bs, .975)))
    # pricing by week: multiplier x fair - 1 on the whole board and on the picks
    FLp = FL[FL.p_mkt.notna()].assign(e=lambda x: x["mult"] * x.p_mkt - 1, wk=lambda x: week_of(x.d))
    pkk = a[a.p_mkt.notna()].assign(e=lambda x: x["mult"] * x.p_mkt - 1, wk=lambda x: week_of(x.d))
    for w, g in FLp.groupby("wk"):
        ou = g.groupby(["d", "nk", "prop", "line"]).agg(inv=("mult", lambda s: (1 / s).sum()), n=("mult", "size"))
        h = pkk[pkk.wk == w]
        emit("price_week", week=w, legs=len(g), edge_O=100 * g[g.side == "O"].e.mean(), edge_U=100 * g[g.side == "U"].e.mean(),
             edge_p95=100 * g.e.quantile(.95), share_pos=100 * (g.e > 0).mean(), overround=float(ou[ou.n == 2].inv.mean()),
             pick_edge=100 * h.e.mean(), pick_mult=h["mult"].mean(), pick_p_mkt=100 * h.p_mkt.mean(), pick_hit=100 * (h[h.gr == 1].st == "W").mean(),
             board_under_hit=100 * g[(g.side == "U")].won.mean(), board_under_p=100 * g[(g.side == "U") & g.won.notna()].p_mkt.mean())

    # ---------------------------------------------------------------- 3a. Fliff pricing function
    props = list(FL["prop"].value_counts().index)
    TR = FL[FL.p_mkt.notna() & (FL.p_mkt > .03) & (FL.p_mkt < .97)].copy()
    price = Price(TR, props)
    FL["resid"] = np.where(FL.p_mkt.notna(), np.log(FL["mult"]) - price(FL.p_mkt.fillna(.5), FL.side, FL["prop"]), np.nan)
    r = FL[FL.p_mkt.notna() & (FL.p_mkt > .03) & (FL.p_mkt < .97)]
    y = np.log(r["mult"])
    emit("pricefit", n=len(r), r2=1 - float((r.resid ** 2).sum() / ((y - y.mean()) ** 2).sum()), resid_sd=float(r.resid.std()),
         p05=float(r.resid.quantile(.05)), p50=float(r.resid.median()), p95=float(r.resid.quantile(.95)),
         mult_min=float(r["mult"].min()), mult_max=float(r["mult"].max()), priced_share=float(FL.p_mkt.notna().mean()))
    nv, dc = TR[TR.d < "2026-12-01"], TR[TR.d >= "2026-12-01"]
    pn = Price(nv, props); e = np.log(dc["mult"]) - pn(dc.p_mkt, dc.side, dc["prop"])
    emit("pricefit_oot", fit="nov", test="dec", resid_sd=float(e.std()), bias=float(e.mean()))
    for k, g in r.groupby("prop"):
        emit("pricefit_prop", prop=k, n=len(g), resid_sd=float(g.resid.std()), edge=100 * float((g["mult"] * g.p_mkt - 1).mean()))
    for sd in ("O", "U"):
        g = r[r.side == sd]
        for lo_, hi_ in ((0, .35), (.35, .45), (.45, .5), (.5, .55), (.55, .65), (.65, 1.01)):
            h = g[(g.p_mkt >= lo_) & (g.p_mkt < hi_)]
            if len(h): emit("pricefit_bin", side=sd, lo=lo_, hi=hi_, n=len(h), mult=float(h["mult"].mean()), fair_mult=float((1 / h.p_mkt).mean()))
    # does the residual know something? won ~ logit(p_mkt) + resid
    g = r[r.won.notna()]
    days_u = g.d.unique(); idx = {d: ix for d, ix in g.reset_index(drop=True).groupby("d").indices.items()}
    X = np.column_stack([np.ones(len(g)), lg(g.p_mkt.values), g.resid.values, (g.side == "O").astype(float)]); Y = g.won.values
    b0 = ridge(X, Y, np.array([0., 1, 0, 0]), 1e-3)
    rng = np.random.default_rng(9); bb = []
    for _ in range(200):
        ix = np.concatenate([idx[d] for d in rng.choice(days_u, len(days_u))]); bb.append(ridge(X[ix], Y[ix], np.array([0., 1, 0, 0]), 1e-3, b0)[2])
    emit("resid_info", n=len(g), coef_logit_p=float(b0[1]), coef_resid=float(b0[2]), lo=float(np.quantile(bb, .025)), hi=float(np.quantile(bb, .975)))
    save(c)

    # ---------------------------------------------------------------- 4. same rule on other apps (2026-27 + history)
    def usable(z, app, hist):
        z = z[z.app == app]
        if not hist:
            z = z[(z.side_status == 1) & (z.special == 0)] if app != "fliff_sb" else z[z.special.fillna(0) == 0]
            if app == "underdog": z = z[z.pred != 1]
        if app in ("prizepicks", "betr"):
            z = z[(z.ltype == "regular") & (np.abs((z.line * 2) % 2 - 1) < 1e-6)]
        elif app == "underdog":
            z = z[~z.ltype.isin(["higher_alt", "lower_alt", "alternate"])]
        return z

    def run_app(K, app, season, hist, label=None, main_only=False):
        K = K[K.app == app].drop_duplicates(KEY).reset_index(drop=True)
        if K.d.nunique() < 10: return
        K.loc[~np.isfinite(K["mult"]) & K.app.isin(["prizepicks", "betr"]), "mult"] = 1.0
        K = K[np.isfinite(K["mult"]) & (K["mult"] > 0)].reset_index(drop=True)
        K["p"] = recal(K, "hp10" if "hp10" in K else "hp")
        U = usable(K, app, hist); U = U[U.ltype == "regular"] if main_only else U; U = U[np.isfinite(U.p) & (U.won.notna() | (U["void"] == 1))]
        if not len(U): return
        z = rank(U, U.p * pm_of(U) - 1, 10)
        rnd = rank(U, np.random.default_rng(1).random(len(U)), 10)
        for N in (5, 10):
            a = z[z.rk <= N]
            emit("transfer", app=label or app, season=season, N=N, control_roi=flat_row(rnd[rnd.rk <= N])["roi"],
                 under_share=100 * float((a.side == "U").mean()), **flat_row(a))
            for st_, k in STRUCT[app]:
                rr = risk(app, a, k, st_, STAKE[app], draws=100)
                if rr: emit("transfer_slip", app=label or app, season=season, N=N, structure=st_, k=k, **rr)
        log("transfer", app, season)

    for app in ("sleeper", "underdog", "prizepicks", "betr", "fliff_sb"):
        run_app(C[C.app == app], app, "2026-27", False)
        save(c)
    run_app(C[C.app == "sleeper"], "sleeper", "2026-27", False, label="sleeper_main_lines", main_only=True)
    save(c)

    # ---------------------------------------------------------------- 5. risk table (official Fliff rules, $10)
    for nm, z in T.items():
        for N in (5, 10):
            for per, (a0, a1) in (("pub_window", (PUB0, PUB1)), ("all", (PUB0, hi_date)), ("dec", ("2026-12-01", hi_date))):
                a = z[(z.rk <= N) & (z.d >= a0) & (z.d <= a1)]
                for st_, k in STRUCT["fliff"]:
                    if nm != "place10" and k > 3: continue
                    for order in ("random", "rank"):
                        rr = risk("fliff", a, k, st_, 10, order=order)
                        if rr: emit("risk", rule=nm, per=per, N=N, k=k, order=order, **rr)
    save(c)

    # ================================================================ 3b. derived Fliff on 2024-25 / 2025-26 / 2026-27
    FPROPS = set(props)
    pool = norm_noise_pool(FL)
    groups_p = {k: g[["resid", "resid_u", "won"]].values for k, g in pool.groupby(["prop", "pb"])}
    all_pairs = pool[["resid", "resid_u", "won"]].values
    emit("noise_pool", pairs=len(pool), corr_ou=float(np.corrcoef(pool.resid, pool.resid_u)[0, 1]))

    def synth_board(raw):
        """one line per player-prop: the PrizePicks / Underdog regular line whose sportsbook price is nearest 50%; both sides."""
        a = raw[raw.app.isin(["prizepicks", "underdog"]) & (raw["lt"] == "regular") & raw.p_mkt.notna() & raw["prop"].isin(FPROPS)].copy()
        a = a[~a.is_alt.astype(str).isin(["t", "True", "true"]) & (np.abs((a.line * 2) % 2 - 1) < 1e-6)]
        a["po"] = np.where(a.side == "O", a.p_mkt, 1 - a.p_mkt)
        k = a.groupby(["d", "nk", "prop", "line"]).agg(po=("po", "mean")).reset_index()
        k["dist"] = (k.po - .5).abs()
        k = k.sort_values(["d", "nk", "prop", "dist", "line"]).drop_duplicates(["d", "nk", "prop"])
        t = a.sort_values(["d", "nk", "prop", "line", "app"]).drop_duplicates(["d", "nk", "prop", "line"]).merge(k[["d", "nk", "prop", "line", "po"]], on=["d", "nk", "prop", "line"], suffixes=("_x", ""))
        out = []
        for sd in ("O", "U"):
            s = t.copy()
            s["side"] = sd; s["p_mkt"] = s.po if sd == "O" else 1 - s.po
            over = np.where(s.stat.notna(), (s.stat > s.line).astype(float), np.nan)
            s["won"] = over if sd == "O" else 1 - over
            s["app"] = "fliff"; s["lt"] = "regular"; s["mult_src"] = "captured"; s["mult_model"] = np.nan
            s["mult"] = np.round(np.clip(np.exp(price(s.p_mkt, s.side, s["prop"])), r["mult"].min(), r["mult"].max()), 2)
            s["side_status"] = 1; s["special"] = 0
            out.append(s[raw.columns])
        return pd.concat(out, ignore_index=True)

    def noisy(D, mode, seed):
        """D = derived legs of a season; returns multipliers with a residual drawn from the real Fliff pool."""
        rng = np.random.default_rng(seed)
        ln = pd.MultiIndex.from_frame(D[["d", "nk", "prop", "line"]])
        ui, un = pd.factorize(ln)
        first = pd.Series(np.arange(len(D))).groupby(ui).first().values
        U = D.iloc[first]
        po = np.where(U.side == "O", U.p_mkt, 1 - U.p_mkt)
        over = np.where(U.side == "O", U.won, 1 - U.won)
        pb = np.digitize(po, [.3, .4, .45, .5, .55, .6, .7])
        rr = np.zeros((len(un), 2))
        key = pd.DataFrame({"p": U["prop"].values, "b": pb, "w": np.where(np.isfinite(over), over, -1)})
        for (p, b, w), ix in key.groupby(["p", "b", "w"]).indices.items():
            g = groups_p.get((p, b))
            if g is None or len(g) < 60: g = all_pairs
            if mode == "informed" and w >= 0:
                h = g[g[:, 2] == w]
                if len(h) >= 30: g = h
            rr[ix] = g[rng.integers(0, len(g), len(ix)), :2]
        res = np.where(D.side == "O", rr[ui, 0], rr[ui, 1])
        base = np.exp(price(D.p_mkt, D.side, D["prop"]) + res)
        return np.round(np.clip(base, r["mult"].min(), r["mult"].max()), 2)

    def set_price(D, mult):
        D = D.copy(); D["mult"] = mult
        qq = np.clip(1 / mult, .01, .98)
        g = pd.DataFrame({"d": D.d.values, "nk": D.nk.values, "p": D["prop"].values, "l": D.line.values,
                          "qo": np.where(D.side == "O", qq, np.nan), "qu": np.where(D.side != "O", qq, np.nan)})
        m = g.groupby(["d", "nk", "p", "l"])[["qo", "qu"]].transform("max")
        pair = np.isfinite(m.qo.values) & np.isfinite(m.qu.values)
        o = (D.side == "O").values
        D["xap"] = np.where(pair, F.logit(m.qo.values / (m.qo.values + m.qu.values)), np.where(o, 1, -1) * F.logit(qq))
        D["pair"] = pair.astype(float); D["unp"] = np.where(pair, 0., np.where(o, 1., -1.))
        return D

    SEAS = [("2024-25", "2024-12-01", "2025-06-30"), ("2025-26", "2025-10-01", "2026-06-30"), ("2026-27", "2026-10-01", hi_date)]
    for season, lo, hi in SEAS:
        syn, real = [], []
        for m, where in months(lo, hi):
            raw, B = load_month(c, where, PHID)
            if raw is None: continue
            P = params_for(PARAMS, m)
            if P is None: continue
            raw["line"] = raw.line.astype(float).round(2)
            sb = synth_board(raw)
            if not len(sb): continue
            both = pd.concat([raw[raw.app != "fliff"], sb], ignore_index=True)
            L = F.build(both, B, PHID)
            f = L[L.app == "fliff"]
            syn.append(finish(f[KEEP + [x for x in FEATCOLS if x not in KEEP]].copy()))
            if season != "2026-27":
                o = L[L.app.isin(["underdog", "prizepicks", "betr"])].copy()
                o["hp"] = hp_of(o, P)
                real.append(finish(o[KEEP + ["hp"]].copy()))
            del L, both, raw
            log("derived month", m, len(f))
        if not syn: continue
        D = pd.concat(syn, ignore_index=True).drop_duplicates(KEY).reset_index(drop=True); del syn
        if season == "2026-27": D = D[(D.d >= "2026-10-26") & (D.d <= hi_date)].reset_index(drop=True)
        emit("derived_meta", season=season, legs=len(D), days=D.d.nunique(), legs_per_day=len(D) / D.d.nunique(),
             graded=float(D.won.notna().mean()), under_hit=100 * float(D[D.side == "U"].won.mean()), under_p=100 * float(D[(D.side == "U") & D.won.notna()].p_mkt.mean()))
        base_mult = D["mult"].values.copy()
        for mode, nd in (("none", 1), ("iid", NOISE), ("informed", NOISE)):
            acc = {}
            for s in range(nd):
                mult = base_mult if mode == "none" else noisy(D, mode, 100 + s)
                E = set_price(D, mult)
                E["hp"] = np.full(len(E), np.nan)
                mm = E.d.str[:7].values
                for m in np.unique(mm):
                    ix = np.flatnonzero(mm == m)
                    E.iloc[ix, E.columns.get_loc("hp")] = hp_of(E.iloc[ix], params_for(PARAMS, m))
                E["p"] = recal(E)
                U = E[np.isfinite(E.p) & (E.won.notna() | (E["void"] == 1))]
                variants = {"rule": U.p * U["mult"] - 1, "market_x_mult": U.p_mkt * U["mult"] - 1, "random": pd.Series(np.random.default_rng(s).random(len(U)), index=U.index)}
                for vn, ev in variants.items():
                    z = rank(U, ev, 10)
                    for N in (5, 10):
                        a = z[z.rk <= N]; g = a[a.gr == 1]
                        t = g.groupby("d").agg(num=("r1", "sum"), den=("r1", "size"), w=("st", lambda x: (x == "W").sum()), be=("pm", lambda x: (1 / x).sum()))
                        acc.setdefault((vn, N, 1), []).append(t)
                        if vn != "market_x_mult":
                            for k in (2, 3):
                                _, (dd_, num, den) = combos_row("fliff", a, k)
                                acc.setdefault((vn, N, k), []).append(pd.DataFrame({"num": num, "den": den}, index=dd_))
                        if vn == "rule" and s == 0 and mode != "none":
                            for k in (2, 3):
                                rr = risk("fliff", a, k, "max", 10, draws=100)
                                if rr: emit("derived_risk_onedraw", season=season, mode=mode, N=N, k=k, under_share=100 * float((a.side == "U").mean()), **rr)
                log("derived", season, mode, s)
            for (vn, N, k), L_ in acc.items():
                per_draw = [100 * t.num.sum() / t.den.sum() for t in L_ if t.den.sum()]
                m_ = pd.concat(L_).groupby(level=0).sum()
                roi, lo_, hi_ = dayci(m_.index.values, m_.num.values, m_.den.values)
                extra = dict(hit=100 * m_.w.sum() / m_.den.sum(), be=100 * m_.be.sum() / m_.den.sum()) if k == 1 else {}
                emit("derived", season=season, mode=mode, rank=vn, N=N, k=k, roi=roi, lo=lo_, hi=hi_, days=len(m_), draws=len(per_draw),
                     draw_p05=float(np.quantile(per_draw, .05)), draw_p95=float(np.quantile(per_draw, .95)), **extra)
                if k == 1 and vn == "rule":
                    mon = m_.groupby(m_.index.str[:7])[["num", "den"]].sum()
                    for mm_, row in mon.iterrows():
                        emit("derived_month", season=season, mode=mode, N=N, month=mm_, roi=100 * row.num / row.den, legs=row.den / max(len(per_draw), 1))
            save(c)
        if real:
            R = pd.concat(real, ignore_index=True); del real
            R["status"] = np.nan
            for app in ("underdog", "prizepicks", "betr"):
                run_app(R[R.app == app], app, season, True)
                save(c)
            del R
    save(c)
    emit("done", secs=time.time() - T0); save(c)


if __name__ == "__main__":
    main()
