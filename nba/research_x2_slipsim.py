#!/usr/bin/env python3
"""X2 SLIPSIM (research only): leg correlation + slip simulation on the final-score leads, real graded legs.
Leg scores are NOT re-implemented: research_x2_final is imported and its build / final_of run with the stored monthly
parameters (nba_research.x2_final_out, section params). Payouts: research_x2_pricing (mode conservative), tabulated and
re-checked slip by slip against slip_payout. Writes only nba_research.x2_slipsim_out / x2_slipsim_legs.
env: FROM TO REPS (controls, default 200) WRITE=0 (dry run)."""
import os, sys, json, math, time
import numpy as np, pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR

FROM = os.environ.get("FROM", "2024-10-01"); TO = os.environ.get("TO", "2026-12-31")
REPS = int(os.environ.get("REPS", "200")); WRITE = os.environ.get("WRITE", "1") == "1"
BOOT = 2000; T0 = time.time()
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)

PERIODS = [("2024-25", "0000", "2025-06-30"), ("2025-26", "2025-07-01", "2026-06-30"), ("26A", "2026-07-01", "2026-11-08"),
           ("26B", "2026-11-09", "2027-06-30"), ("2026-27", "2026-07-01", "2027-06-30")]
STAKE = {"prizepicks": 5, "underdog": 2, "betr": 2}
COMPS = ["chunk", "spread", "hilo"]
CAPS = [("none", None, None), ("G1", 1, None), ("G2", 2, None), ("G3", 3, None), ("T1", None, 1), ("T2", None, 2)]
STRUCTS = [(s, n) for s in ("power", "flex") for n in (2, 3, 4, 5, 6)]
# band: (app, prop or None, K, half-point lines only, admit UD default rows[, ranking column: score (default) or bas])
# PP_ALL20 = primary band (X2_VERIFY_R1 B1); PP_ALL20_BASE = same pool ranked by the baseline-only probability
BANDS = {"PP_ALL20": ("prizepicks", None, 20, True, False), "PP_ALL20_BASE": ("prizepicks", None, 20, True, False, "bas"),
         "PP_REB7": ("prizepicks", "rebounds", 7, True, False),
         "BT5": ("betr", None, 5, False, False), "BT7": ("betr", None, 7, False, False), "BT10": ("betr", None, 10, False, False),
         "UD15": ("underdog", None, 15, False, False), "UD15D": ("underdog", None, 15, False, True),
         "PP_ALL20_int": ("prizepicks", None, 20, False, False), "PP_REB7_int": ("prizepicks", "rebounds", 7, False, False)}

def pricings(app):
    return {"prizepicks": ["today"], "betr": ["reduced", "standard"], "underdog": ["today", "era"]}[app]

def offered(app, s, n):
    return not (app == "underdog" and s == "flex" and n == 2)

def allowed(app, s, n):
    """owner rules: Underdog Power only on 2 picks."""
    return offered(app, s, n) and not (app == "underdog" and s == "power" and n > 2)

# ---------------------------------------------------------------- payout tables (vectorised)
def _legs(n, less):
    return [{"line_type": "standard", "mult": 1.0, "side": "less" if less else "more", "game_id": "g%d" % i,
             "team": "t%d" % i, "player": "p%d" % i} for i in range(n)]

def flat_table(app, s, n, less, mode):
    """T[r, h] = payout multiple with r live legs and h hits out of n built."""
    T = np.zeros((n + 1, n + 1))
    for r in range(n + 1):
        for h in range(r + 1):
            res = ["hit"] * h + ["miss"] * (r - h) + ["void"] * (n - r)
            legs = _legs(n, less)
            T[r, h] = PR.slip_payout(app, s, legs, res, mode=mode)
    return T

UD_STD_T = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0, 6: 35.0}
UD_FLEX_T = {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}
UD_ERAS = [({2: 3.0, 3: 6.0, 4: 10.0, 5: 20.0, 6: 35.0}, {3: (3.0, 1.0), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}),
           ({2: 3.5, 3: 6.5, 4: 10.0, 5: 20.0, 6: 35.0}, {3: (3.25, 1.09), 4: (6.0, 1.5), 5: (10.0, 2.5), 6: (25.0, 2.6, 0.25)}),
           (UD_STD_T, UD_FLEX_T)]   # same era tables as research_x2_ud_shadow (cuts 2026-02-20, 2026-07-30)

def _ud_base(s):
    B = np.zeros((3, 7, 7))        # [era, live legs, misses]
    for e, (std, flex) in enumerate(UD_ERAS):
        for r in range(2, 7):
            if s == "flex" and r >= 3:
                for m, v in enumerate(flex[r]):
                    B[e, r, m] = v
            else:
                B[e, r, 0] = std[r]
    return B

_TAB = {}
def grade(app, s, n, pricing, S, res, mult, under, era):
    """S = slips (m x n) of leg indices; res 1 hit / 0 miss / -1 void. -> payout multiple per slip."""
    R = res[S]; live = R >= 0; hit = R == 1
    r = live.sum(1); h = hit.sum(1)
    if app == "underdog":
        k = ("ud", s)
        if k not in _TAB:
            _TAB[k] = _ud_base(s)
        e = era[S[:, 0]] if pricing == "era" else np.full(len(S), 2)
        base = _TAB[k][e, r, r - h]
        flexed = (r >= 3) if s == "flex" else np.zeros(len(S), bool)
        use = np.where(flexed[:, None], hit, live)
        v = np.minimum(5000.0, np.floor(base * np.where(use, mult[S], 1.0).prod(1) * 100 + 1e-6) / 100)
        return np.where(r < 2, 1.0, v)
    mode = "central" if pricing == "standard" else "conservative"
    ps = "power" if s == "power" else "flex"
    if app == "prizepicks":
        k = (app, ps, n)
        if k not in _TAB:
            _TAB[k] = flat_table(app, ps, n, False, mode)
        return _TAB[k][r, h]
    less = ~((~under[S]) & live).any(1)   # every live leg is LESS
    for lf in (False, True):
        k = (app, ps, n, lf, mode)
        if k not in _TAB:
            _TAB[k] = flat_table(app, ps, n, lf, mode)
    return np.where(less, _TAB[(app, ps, n, True, mode)][r, h], _TAB[(app, ps, n, False, mode)][r, h])

def check_grade(app, s, n, pricing, S, res, mult, under, names, k=150):
    """re-price real slips through slip_payout itself; must be identical."""
    if app == "underdog" and pricing == "era":
        return 0
    if not len(S):
        return 0
    ix = np.random.default_rng(3).choice(len(S), min(k, len(S)), replace=False)
    got = grade(app, s, n, pricing, S[ix], res, mult, under, np.full(len(res), 2))
    mode = "central" if pricing == "standard" else "conservative"
    for row, g in zip(S[ix], got):
        legs = [{"line_type": "standard", "mult": float(mult[i]), "side": "less" if under[i] else "more", "game_id": names[0][i],
                 "team": names[1][i], "player": names[2][i]} for i in row]
        rs = [{1: "hit", 0: "miss", -1: "void"}[int(res[i])] for i in row]
        want = PR.slip_payout(app, s if app != "underdog" or s == "flex" else "standard", legs, rs, mode=mode)
        assert abs(want - g) < 1e-9, (app, s, n, pricing, legs, rs, want, g)
    return len(ix)

# ---------------------------------------------------------------- composition
def select(order, K, game, team, G, T):
    out, gc, tc = [], {}, {}
    for i in order:
        if len(out) >= K:
            break
        g, t = game[i], team[i]
        if (G and gc.get(g, 0) >= G) or (T and tc.get(t, 0) >= T):
            continue
        out.append(i); gc[g] = gc.get(g, 0) + 1; tc[t] = tc.get(t, 0) + 1
    return out

def compose(legs, n, comp, game):
    """legs in rank order; every leg used at most once; one leg per game per slip."""
    rem = list(legs); slips = []
    while len(rem) >= n:
        if comp == "chunk":
            seq = rem
        elif comp == "spread":
            c = {}
            for i in rem:
                c[game[i]] = c.get(game[i], 0) + 1
            seq = sorted(rem, key=lambda i: -c[game[i]])
        else:                       # hilo: best, worst, 2nd best, 2nd worst ...
            seq = []; a, b = 0, len(rem) - 1
            while a <= b:
                seq.append(rem[a]); a += 1
                if a <= b:
                    seq.append(rem[b]); b -= 1
        slip, used = [], set()
        for i in seq:
            if game[i] not in used:
                slip.append(i); used.add(game[i])
                if len(slip) == n:
                    break
        if len(slip) == n:
            slips.append(slip)
            s = set(slip); rem = [i for i in rem if i not in s]
        else:
            rem.remove(seq[0])
    return slips

# ---------------------------------------------------------------- statistics
def boot_ix(n, rng, block=7):
    starts = rng.integers(0, n, (BOOT, int(math.ceil(n / block))))
    return (starts[:, :, None] + np.arange(block)).reshape(BOOT, -1)[:, :n] % n

_BIX = {}
def stats(prof, cnt, stake):
    """prof / cnt = profit (units) and number of slips per band day of the period, in date order."""
    n = len(prof); S = int(cnt.sum())
    if not S:
        return None
    play = cnt > 0; p = prof[play]; c = cnt[play]
    cum = np.cumsum(p); peak = np.maximum.accumulate(np.maximum(cum, 0))
    dd = float((peak - cum).max())
    streak = best = 0
    for v in p:
        streak = streak + 1 if v < -1e-9 else 0; best = max(best, streak)
    drought = cur = 0; hi = 0.0
    for v in cum:
        if v > hi + 1e-9:
            hi = v; cur = 0
        else:
            cur += 1; drought = max(drought, cur)
    order = np.argsort(-p, kind="stable")
    def without(k):
        rest = order[k:]
        return float(p[rest].sum() / c[rest].sum()) if c[rest].sum() else np.nan
    if n not in _BIX:
        _BIX[n] = boot_ix(n, np.random.default_rng(7))
    ix = _BIX[n]; num = prof[ix].sum(1); den = cnt[ix].sum(1); q = num[den > 0] / den[den > 0]
    return dict(slips=S, days=int(play.sum()), band_days=n, spd=round(S / n, 2), units=round(float(p.sum()), 1),
                usd=round(float(p.sum()) * stake, 0), roi=round(float(p.sum() / S), 4), lose_days=int((p < -1e-9).sum()), streak=best,
                max_dd=round(dd, 1), drought=drought, wo3=round(without(3), 4), wo5=round(without(5), 4),
                lo=round(float(np.quantile(q, .05)), 4), hi=round(float(np.quantile(q, .95)), 4))

def corr_stats(day_rows, rng):
    """day_rows: (n_pairs, both_hit, hits_a, hits_b) per day -> phi, excess joint hit, day bootstrap 90%."""
    A = np.asarray(day_rows, float); A = A[A[:, 0] > 0]
    if not len(A):
        return None
    def f(t):
        n = t[..., 0]; p11 = t[..., 1] / n; pa = t[..., 2] / n; pb = t[..., 3] / n
        ex = p11 - pa * pb
        return ex, ex / np.sqrt(pa * (1 - pa) * pb * (1 - pb))
    ex, phi = f(A.sum(0))
    ix = rng.integers(0, len(A), (1000, len(A)))
    bex, bphi = f(A[ix].sum(1))
    t = A.sum(0)
    return dict(pairs=int(t[0]), days=len(A), joint=round(float(t[1] / t[0]), 4), indep=round(float(t[1] / t[0] - ex), 4),
                excess=round(float(ex), 4), ex_lo=round(float(np.quantile(bex, .05)), 4), ex_hi=round(float(np.quantile(bex, .95)), 4),
                phi=round(float(phi), 4), phi_lo=round(float(np.quantile(bphi, .05)), 4), phi_hi=round(float(np.quantile(bphi, .95)), 4))

def pair_day(D, sides):
    """D: one day's legs (cols y, side, pid, prop, team, game). Exact pair sums per class from group totals."""
    out = {}
    if sides == "OU":
        a = D[D.side == "O"]; b = D[D.side == "U"]
        def cross(keys):
            ga = a.groupby(keys, sort=False).y.agg(["size", "sum"]); gb = b.groupby(keys, sort=False).y.agg(["size", "sum"])
            j = ga.join(gb, how="inner", lsuffix="a", rsuffix="b")
            return np.array([(j.sizea * j.sizeb).sum(), (j.suma * j.sumb).sum(), (j.suma * j.sizeb).sum(), (j.sumb * j.sizea).sum()], float)
        al = np.array([len(a) * len(b), a.y.sum() * b.y.sum(), a.y.sum() * len(b), b.y.sum() * len(a)], float)
        pp, pl, tm, gm = cross(["pid", "prop"]), cross(["pid"]), cross(["team"]), cross(["game"])
        out["a_same_player_diff_prop"] = pl - pp
    else:
        d = D[D.side == sides[0]]
        def within(keys):
            g = d.groupby(keys, sort=False).y.agg(["size", "sum"]); m, s = g["size"].values, g["sum"].values
            e = (s * (m - 1)).sum() / 2
            return np.array([(m * (m - 1) / 2).sum(), (s * (s - 1) / 2).sum(), e, e], float)
        m, s = len(d), d.y.sum(); e = s * (m - 1) / 2
        al = np.array([m * (m - 1) / 2, s * (s - 1) / 2, e, e], float)
        pl, tm, gm = within(["pid"]), within(["team"]), within(["game"])
        out["a_same_player_diff_prop"] = pl
    out["b_same_team_diff_player"] = tm - pl
    out["c_same_game_opp_team"] = gm - tm
    out["d_diff_game_same_day"] = al - gm
    return out

def correlations(pool, rng, label, combos=("UU", "OO", "OU")):
    rows = []
    for season, lo, hi in PERIODS:
        if season in ("26A", "26B"):
            continue
        P = pool[(pool.d >= lo) & (pool.d <= hi)]
        if not len(P):
            continue
        days = [g for _, g in P.groupby("d", sort=True)]
        for sides in combos:
            acc = {}
            for D in days:
                for k, v in pair_day(D, sides).items():
                    acc.setdefault(k, []).append(v)
            for k, v in acc.items():
                s = corr_stats(v, rng)
                if s:
                    rows.append(dict(scope=label, season=season, sides=sides, cls=k, **s))
    return rows

# ---------------------------------------------------------------- data
def load_scored():
    import research_x2_final as R
    R.LEGCOLS = R.LEGCOLS + ", void, void_reason, team, opp, game_id"
    c = R.conn()
    B = R.load_base(c, f"game_date BETWEEN '{FROM}' AND '{TO}'"); log("base", len(B["t"]), "avail", len(B["av"]))
    with c.cursor() as cur:
        cur.execute(f"SELECT data FROM {R.OUT} WHERE section='params' ORDER BY data->>'month'")
        P = {r[0]["month"]: r[0] for r in cur.fetchall()}
    assert P, "no stored parameters"
    log("param months", sorted(P), "design", {v["design"] for v in P.values()}, "base", {v["base"] for v in P.values()})
    keep = []
    for m in sorted(P):
        if m < FROM[:7] or m > TO[:7]:
            continue
        nxt = str(pd.Period(m, "M") + 1)
        raw = R.load_legs(c, f"game_date>='{m}-01' AND game_date<'{nxt}-01' AND game_date BETWEEN '{FROM}' AND '{TO}'")
        if not len(raw):
            continue
        L = R.build(raw, B, P[m]["phid"])
        hp, be, sc = R.final_of(L, R.deser(P[m]["c"]), R.deser(P[m]["r"]), P[m]["design"])
        L = L.assign(hp=hp, be=be, score=sc)
        ok = L.app.isin(["prizepicks", "underdog", "betr"]) & L.ltype.isin(["regular", "higher", "lower"]) & np.isfinite(L.hp) & np.isfinite(L.be)
        K = L[ok].assign(bas=np.where(L[ok].side == "O", L[ok].p_adj, 1 - L[ok].p_adj))
        K = K[["d", "app", "nk", "pid", "prop", "line", "side", "ltype", "mult", "mult_src", "team", "opp", "game_id", "won", "void",
               "void_reason", "score", "hp", "be", "bas"]].copy()
        keep.append(K); log(m, "legs", len(raw), "kept", len(K))
    return pd.concat(keep, ignore_index=True)

def prepare(A):
    A = A.copy()
    voided = A.void.astype(str).isin(["t", "True", "true", "1"]) & A.void_reason.isin(["dnp", "push"])
    A["res"] = np.where(A.won.notna(), A.won.fillna(0).astype(int), np.where(voided, -1, -9)).astype(np.int8)
    log("ungradeable (data gap, excluded):", int((A.res == -9).sum()), "of", len(A), A[A.res == -9].void_reason.value_counts().to_dict())
    A = A[A.res != -9].reset_index(drop=True)
    A["pid"] = A.pid.fillna(-1).astype(np.int64)
    miss = A.pid < 0
    A.loc[miss, "pid"] = -(pd.factorize(A.nk)[0][miss.values] + 2)
    A["team"] = A.team.fillna("").astype(str)
    A.loc[A.team == "", "team"] = "x" + A.pid.astype(str)
    pair = pd.Series(["-".join(sorted((t, str(o)))) for t, o in zip(A.team, A.opp.fillna(""))], index=A.index)
    A["game"] = np.where(A.game_id.notna(), A.game_id.astype(str), pair)
    A["mult"] = np.where(A.app == "underdog", A.mult.astype(float).fillna(1.0), 1.0)
    return A

# ---------------------------------------------------------------- one band
def band_pool(A, spec, side="U"):
    app, prop, K, half, admit = spec[:5]
    m = (A.app == app) & (A.side == side)
    if app != "underdog":
        m &= A.ltype == "regular"
    if prop:
        m &= A["prop"] == prop
    if half:
        m &= ((A.line.astype(float) % 1) - .5).abs() < 1e-6
    if app == "underdog" and not admit:
        m &= A.mult_src != "default"
    if len(spec) > 5:
        m &= np.isfinite(A[spec[5]])
    return A[m]

def ranked(P, key="score"):
    S = P.sort_values(["d", key, "nk", "line"], ascending=[True, False, True, True], kind="stable")
    return S.drop_duplicates(["d", "nk"])

def period_of(days):
    return {n: (days >= lo) & (days <= hi) for n, lo, hi in PERIODS}

def day_agg(pay, day_of_slip, nd):
    return np.bincount(day_of_slip, weights=pay - 1, minlength=nd), np.bincount(day_of_slip, minlength=nd).astype(float)

def run_band(name, spec, A, OUT, rng):
    app, prop, K, half, admit = spec[:5]; key = spec[5] if len(spec) > 5 else "score"
    pool = band_pool(A, spec).reset_index(drop=True)
    if not len(pool):
        log(name, "no legs"); return
    over = None
    if app == "betr":
        over = ranked(band_pool(A, spec, side="O"))
    nu = len(pool)
    full = pd.concat([pool, over], ignore_index=True) if over is not None else pool
    res = full.res.values.astype(np.int8); mult = full.mult.values.astype(float); under = (full.side == "U").values
    game = full.game.values; team = full.team.values; pid = full.pid.values
    era = np.where(full.d.values < "2026-02-20", 0, np.where(full.d.values < "2026-07-30", 1, 2))
    names = (game, team, full.nk.values)
    days = np.array(sorted(pool.d.unique())); nd = len(days); di = {d: i for i, d in enumerate(days)}
    dayn = np.array([di.get(d, -1) for d in full.d.values])
    R = ranked(pool, key)
    order = {d: list(g.index) for d, g in R.groupby("d", sort=True)}
    over_by = {}
    if over is not None:
        for j, d in enumerate(over.d.values):
            over_by.setdefault(d, []).append(nu + j)
    per = period_of(days)
    stake = STAKE[app]
    checked = 0

    def emit_grid(cap, comp, s, n, pricing, Sarr, variant="base"):
        pay = grade(app, s, n, pricing, Sarr, res, mult, under, era)
        prof, cnt = day_agg(pay, dayn[Sarr[:, 0]], nd)
        for pn, mask in per.items():
            st = stats(prof[mask], cnt[mask], stake) if mask.any() else None
            if st:
                OUT.append(("grid", dict(band=name, app=app, caps=cap, comp=comp, struct=f"{s}{n}", pricing=pricing, variant=variant,
                                         period=pn, allowed=allowed(app, s, n), **st)))

    primary = {}
    caps_list = CAPS if not name.endswith("_int") else CAPS[:1]
    for cap, G, T in caps_list:
        sel = {d: select(o, K, game, team, G, T) for d, o in order.items()}
        if cap == "none":
            band_idx = np.array([i for d in sel for i in sel[d]])
        for comp in COMPS:
            for n in (2, 3, 4, 5, 6):
                slips = [s for d in sel for s in compose(sel[d], n, comp, game)]
                if slips:
                    Sarr = np.array(slips)
                    if cap == "none":
                        primary[(n, comp)] = Sarr
                    for s in ("power", "flex"):
                        if not offered(app, s, n):
                            continue
                        for pr in pricings(app):
                            emit_grid(cap, comp, s, n, pr, Sarr)
                            if cap == "none":
                                checked += check_grade(app, s, n, pr, Sarr, res, mult, under, names)
                if app == "betr" and cap == "none":
                    mix = []
                    for d in sel:
                        used = set()
                        for base in ([[i] for i in sel[d]] if n == 2 else compose(sel[d], n - 1, comp, game)):
                            gs = {game[i] for i in base}; ps = {pid[i] for i in base}
                            for j in over_by.get(d, []):
                                if j not in used and game[j] not in gs and pid[j] not in ps:
                                    used.add(j); mix.append(list(base) + [j]); break
                    if mix:
                        M = np.array(mix)
                        for s in ("power", "flex"):
                            for pr in pricings(app):
                                emit_grid(cap, comp, s, n, pr, M, variant="one_more")
                                checked += check_grade(app, s, n, pr, M, res, mult, under, names)
    log(name, "grid done; band legs", len(band_idx), "slips re-checked against slip_payout", checked)

    # leg level of the band (graded), flat leg ROI = won / break-even - 1
    B = full.loc[band_idx]
    for pn, lo, hi in PERIODS:
        inp = (B.d >= lo) & (B.d <= hi)
        x = B[inp & (B.res >= 0)]
        if len(x):
            OUT.append(("legs", dict(band=name, period=pn, n=int(len(x)), days=int(x.d.nunique()), per_day=round(len(x) / x.d.nunique(), 2),
                                     hit=round(float(x.res.mean()), 4), be=round(float(x.be.mean()), 4),
                                     flat_roi=round(float((x.res / x.be - 1).mean()), 4), voids=int((inp & (B.res < 0)).sum()))))
    BANDLEGS.append(B.assign(band=name, rank=B.groupby("d").cumcount() + 1)[["band", "d", "rank", "nk", "prop", "line", "side", "game", "team", "score", "res", "mult"]])
    if name.endswith("_int"):
        return
    # correlation among the legs the band selects
    bp = B[B.res >= 0].assign(y=lambda x: x.res.astype(float))[["d", "y", "side", "pid", "prop", "team", "game"]]
    for r in correlations(bp, rng, "band " + name, combos=("UU",)):
        OUT.append(("corr", r))

    # ---- controls: (1) random Unders of the same app-days, same construction; (2) outcomes shuffled within day x prop
    poolr = {d: list(g.index) for d, g in pool.groupby("d", sort=True)}
    acc = {}
    for rep in range(REPS):
        r = np.random.default_rng(1000 + rep)
        sel = {}
        for d, idx in poolr.items():
            seen, out = set(), []
            for i in r.permutation(idx):
                if pid[i] not in seen:
                    seen.add(pid[i]); out.append(int(i))
                    if len(out) == K:
                        break
            sel[d] = out
        for comp in COMPS:
            for n in (2, 3, 4, 5, 6):
                slips = [s for d in sel for s in compose(sel[d], n, comp, game)]
                if not slips:
                    continue
                Sarr = np.array(slips); dd = dayn[Sarr[:, 0]]
                for s in ("power", "flex"):
                    if not offered(app, s, n):
                        continue
                    for pr in pricings(app):
                        prof, cnt = day_agg(grade(app, s, n, pr, Sarr, res, mult, under, era), dd, nd)
                        for pn, mask in per.items():
                            c = cnt[mask].sum()
                            if c:
                                acc.setdefault(("random", comp, f"{s}{n}", pr, pn), []).append(prof[mask].sum() / c)
    log(name, "random control done")
    keys = [full.d.values, full["prop"].values]
    if app == "underdog":
        keys.append(np.round(np.log(mult) / .05).astype(int))
    strata = pd.MultiIndex.from_arrays(keys).factorize()[0]
    base_order = np.argsort(strata, kind="stable")
    for rep in range(REPS):
        r = np.random.default_rng(5000 + rep)
        sh = res.copy(); sh[base_order] = res[np.lexsort((r.random(len(res)), strata))]
        for (n, comp), Sarr in primary.items():
            dd = dayn[Sarr[:, 0]]
            for s in ("power", "flex"):
                if not offered(app, s, n):
                    continue
                for pr in pricings(app):
                    prof, cnt = day_agg(grade(app, s, n, pr, Sarr, sh, mult, under, era), dd, nd)
                    for pn, mask in per.items():
                        c = cnt[mask].sum()
                        if c:
                            acc.setdefault(("shuffle", comp, f"{s}{n}", pr, pn), []).append(prof[mask].sum() / c)
    for (kind, comp, st, pr, pn), v in acc.items():
        v = np.array(v)
        OUT.append(("control", dict(band=name, kind=kind, comp=comp, struct=st, pricing=pr, period=pn, reps=len(v), mean=round(float(v.mean()), 4),
                                    p05=round(float(np.quantile(v, .05)), 4), p95=round(float(np.quantile(v, .95)), 4),
                                    p99=round(float(np.quantile(v, .99)), 4))))
    log(name, "controls done")

BANDLEGS = []

# ---------------------------------------------------------------- report
def pc(x):
    return "-" if x is None or x != x else f"{100*x:+.1f}"

def report(OUT):
    G = pd.DataFrame([d for s, d in OUT if s == "grid"])
    C = pd.DataFrame([d for s, d in OUT if s == "control"])
    Lg = pd.DataFrame([d for s, d in OUT if s == "legs"])
    K = pd.DataFrame([d for s, d in OUT if s == "corr"])
    P = lambda *a: print("RPT", *a, flush=True)
    P("== LEGS")
    for r in Lg.itertuples():
        P(f"| {r.band} | {r.period} | {r.n} | {r.per_day} | {r.hit:.4f} | {r.be:.4f} | {pc(r.flat_roi)} | {r.voids} |")
    P("== CORR (excess joint hit, points; phi)  scope|season|sides|class|pairs|joint|indep|excess[90]|phi[90]")
    for r in K.itertuples():
        P(f"| {r.scope} | {r.season} | {r.sides} | {r.cls[:1]} | {r.pairs} | {r.joint:.3f} | {r.indep:.3f} | {100*r.excess:+.2f} [{100*r.ex_lo:+.2f},{100*r.ex_hi:+.2f}] | {r.phi:+.3f} [{r.phi_lo:+.3f},{r.phi_hi:+.3f}] |")

    def get(band, caps, comp, st, pr, variant, period):
        x = G[(G.band == band) & (G.caps == caps) & (G.comp == comp) & (G.struct == st) & (G.pricing == pr) & (G.variant == variant) & (G.period == period)]
        return x.iloc[0] if len(x) else None

    def ctl(band, kind, comp, st, pr, period):
        x = C[(C.band == band) & (C.kind == kind) & (C.comp == comp) & (C.struct == st) & (C.pricing == pr) & (C.period == period)]
        return x.iloc[0] if len(x) else None

    def best(band, pr, variant="base", caps="none", only_allowed=True, structs=None):
        x = G[(G.band == band) & (G.pricing == pr) & (G.variant == variant) & (G.period == "2025-26") & (G.slips >= 100)]
        if caps != "any":
            x = x[x.caps == caps]
        if only_allowed:
            x = x[x.allowed]
        if structs:
            x = x[x.struct.isin(structs)]
        if not len(x):
            return None
        return x.sort_values(["roi", "slips"], ascending=False, kind="stable").iloc[0]

    def line(band, caps, comp, st, pr, variant):
        base = variant == "base"
        g = {p: get(band, caps, comp, st, pr, variant, p) for p, _, _ in PERIODS}
        roi = lambda p: "-" if g[p] is None else pc(g[p].roi)
        a, b = g["2025-26"], g["2026-27"]
        f = lambda x, k: "-" if x is None else f"{x[k]:g}"
        r = ctl(band, "random", comp, st, pr, "2026-27") if base else None; s = ctl(band, "shuffle", comp, st, pr, "2026-27") if base else None
        r5 = ctl(band, "random", comp, st, pr, "2025-26") if base else None; s5 = ctl(band, "shuffle", comp, st, pr, "2025-26") if base else None
        cc = lambda x: "-" if x is None else f"{pc(x['mean'])}/{pc(x.p95)}"
        ci = lambda x: "" if x is None else f"[{pc(x.lo)},{pc(x.hi)}]"
        dd = lambda x: "-" if x is None else f"{x.lose_days}/{x.days}"
        wo = lambda x: "-" if x is None else f"{pc(x.wo3)}/{pc(x.wo5)}"
        P(f"| {st} | {comp} | {roi('2024-25')} | {roi('2025-26')} {ci(a)} | {roi('26A')} | {roi('26B')} | {roi('2026-27')} {ci(b)} | "
          f"{f(a,'slips')};{f(b,'slips')} | {f(a,'spd')};{f(b,'spd')} | {f(a,'units')};{f(b,'units')} | {f(a,'usd')};{f(b,'usd')} | {dd(a)};{dd(b)} | "
          f"{f(a,'streak')};{f(b,'streak')} | {f(a,'max_dd')};{f(b,'max_dd')} | {f(a,'drought')};{f(b,'drought')} | {wo(a)};{wo(b)} | {cc(r5)};{cc(r)} | {cc(s5)};{cc(s)} |")

    P("== HEADER struct|comp|24-25|25-26[90]|26A|26B|26-27[90]|slips 25;26|per day|units|$|lose days|streak|maxDD|drought|w/o best3/5|random mean/p95 25;26|shuffle mean/p95 25;26")
    for band in G.band.unique():
        app = BANDS[band][0]
        if band.endswith("_int"):
            continue
        for variant in G[G.band == band].variant.unique():
            for pr in pricings(app):
                if band in ("BT7", "BT10") and (pr == "standard" or variant == "one_more"):
                    continue
                P(f"== STRUCT {band} pricing={pr} variant={variant} caps=none (composition per row = best on 2025-26)")
                for s, n in STRUCTS:
                    st = f"{s}{n}"
                    if not offered(app, s, n):
                        continue
                    x = G[(G.band == band) & (G.caps == "none") & (G.struct == st) & (G.pricing == pr) & (G.variant == variant)]
                    y = x[x.period == "2025-26"]
                    if len(y):
                        comp = y.sort_values("roi", ascending=False, kind="stable").iloc[0].comp
                    elif len(x):
                        comp = "chunk"
                    else:
                        P(f"| {st} | no slip possible |"); continue
                    line(band, "none", comp, st, pr, variant)
    P("== COMPOSITION: mean ROI over allowed structures, caps=none, base")
    x = G[(G.caps == "none") & (G.variant == "base") & G.allowed]
    for (band, pr, p), g in x.groupby(["band", "pricing", "period"]):
        if p in ("2025-26", "2026-27"):
            m = g.groupby("comp").roi.mean()
            P(f"| {band} | {pr} | {p} | " + " | ".join(f"{c} {pc(m.get(c, np.nan))}" for c in COMPS) + " |")
    P("== CAPS (the structure and composition chosen with no cap, under every cap)")
    for band in G.band.unique():
        if band.endswith("_int"):
            continue
        app = BANDS[band][0]
        src = "UD15D" if band == "UD15" else band
        for pr in pricings(app):
            b = best(src, pr)
            if b is None:
                continue
            for cap, _, _ in CAPS:
                a = get(band, cap, b.comp, b.struct, pr, "base", "2025-26"); c = get(band, cap, b.comp, b.struct, pr, "base", "2026-27")
                f = lambda z: "-" if z is None else f"roi {pc(z.roi)} spd {z.spd} u {z.units} dd {z.max_dd} lose {z.lose_days}/{z.days}"
                P(f"| {band} | {pr} | {b.struct} {b.comp} | {cap} | 25-26 {f(a)} | 26-27 {f(c)} |")
    P("== CHOSEN ON 2025-26 ONLY")
    for band in G.band.unique():
        if band.endswith("_int"):
            continue
        app = BANDS[band][0]
        src = "UD15D" if band == "UD15" else band
        for pr in pricings(app):
            for label, kw in (("A all allowed, no cap", {}), ("B owner preferred P2/P3/F2/F3/F4, no cap", {"structs": ["power2", "power3", "flex2", "flex3", "flex4"]}),
                              ("C all allowed, any cap", {"caps": "any"})):
                b = best(src, pr, **kw)
                if b is None:
                    P(f"{band} {pr} {label}: no 2025-26 cell with 100 slips"); continue
                P(f"-- {band} pricing={pr} rule {label}: {b.struct} {b.comp} cap={b.caps} (chosen on {src} 2025-26 roi {pc(b.roi)})")
                for p, _, _ in PERIODS:
                    z = get(band, b.caps, b.comp, b.struct, pr, "base", p)
                    if z is None:
                        continue
                    r = ctl(band, "random", b.comp, b.struct, pr, p) if b.caps == "none" else None
                    s = ctl(band, "shuffle", b.comp, b.struct, pr, p) if b.caps == "none" else None
                    cc = lambda q: "-" if q is None else f"{pc(q['mean'])} [{pc(q.p05)},{pc(q.p95)}] p99 {pc(q.p99)}"
                    P(f"| {p} | slips {z.slips} ({z.spd}/day) | u {z.units} ${z.usd:g} | roi {pc(z.roi)} [{pc(z.lo)},{pc(z.hi)}] | lose {z.lose_days}/{z.days} streak {z.streak} dd {z.max_dd} drought {z.drought} | wo3 {pc(z.wo3)} wo5 {pc(z.wo5)} | rand {cc(r)} | shuf {cc(s)} |")
    P("== INT-LINES SENSITIVITY (PP, caps none, chunk)")
    for st in ("power2", "power3", "flex3", "flex4", "power5", "flex6"):
        for band in ("PP_ALL20", "PP_ALL20_int", "PP_REB7", "PP_REB7_int"):
            a = get(band, "none", "chunk", st, "today", "base", "2025-26"); b = get(band, "none", "chunk", st, "today", "base", "2026-27")
            P(f"| {st} | {band} | {'-' if a is None else pc(a.roi)} | {'-' if b is None else pc(b.roi)} |")

def main():
    import signal; signal.alarm(int(os.environ.get("MAX_MIN", "32")) * 60)
    rng = np.random.default_rng(11)
    A = prepare(load_scored()); log("scored legs kept", len(A), A.app.value_counts().to_dict())
    OUT = []
    # reproduction of the X2_FINAL matrix cells (graded legs only, integer lines included)
    for name, sp in (("PP all U top20", ("prizepicks", None, 20, False, True)), ("PP reb U top7", ("prizepicks", "rebounds", 7, False, True)),
                     ("Betr all U top5", ("betr", None, 5, False, True)), ("UD all U top15", ("underdog", None, 15, False, True))):
        x = ranked(band_pool(A[A.res >= 0], sp)); x = x.groupby("d").head(sp[2])
        for pn, lo, hi in PERIODS[1:2] + PERIODS[4:]:
            y = x[(x.d >= lo) & (x.d <= hi)]
            if len(y):
                r = dict(cell=name, period=pn, n=int(len(y)), hit=round(float(y.res.mean()), 4), roi=round(float((y.res / y.be - 1).mean()), 4))
                OUT.append(("repro", r)); log("REPRO", r)
    x = ranked(band_pool(A[A.res >= 0], ("prizepicks", None, 20, False, True, "bas")), "bas").groupby("d").head(20)
    for pn, lo, hi in PERIODS[:2] + PERIODS[4:]:
        y = x[(x.d >= lo) & (x.d <= hi)]
        if len(y):
            r = dict(cell="PP all U top20 baseline-only", period=pn, n=int(len(y)), hit=round(float(y.res.mean()), 4), roi=round(float((y.res / y.be - 1).mean()), 4))
            OUT.append(("repro", r)); log("REPRO", r)
    # correlation on every graded regular leg
    for app in ("prizepicks", "betr", "underdog"):
        P = A[(A.app == app) & (A.res >= 0)]
        if app != "underdog":
            P = P[P.ltype == "regular"]
        P = P.assign(k=(P.mult - 1).abs()).sort_values(["d", "nk", "prop", "side", "k", "line"], kind="stable").drop_duplicates(["d", "nk", "prop", "side"])
        P = P.assign(y=P.res.astype(float))[["d", "y", "side", "pid", "prop", "team", "game"]]
        for r in correlations(P, rng, "all " + app):
            OUT.append(("corr", r))
        log("correlation", app, len(P))
    for name, spec in BANDS.items():
        run_band(name, spec, A, OUT, rng)
    both = pd.concat(BANDLEGS)
    a = both[both.band == "PP_ALL20"][["d", "nk", "prop", "line"]]
    for other in ("PP_ALL20_BASE", "PP_REB7"):
        b = both[both.band == other][["d", "nk", "prop", "line"]]
        if len(a) and len(b):
            r = dict(cell="overlap PP_ALL20 vs " + other, share_of_other_in_all20=round(len(a.merge(b)) / len(b), 4))
            OUT.append(("repro", r)); log("REPRO", r)
    report(OUT)
    if WRITE:
        import research_x2_final as R
        c = R.conn()
        with c.cursor() as cur:
            cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_slipsim_out (section text, row_no int, data jsonb)")
            cur.execute("DELETE FROM nba_research.x2_slipsim_out")
            with cur.copy("COPY nba_research.x2_slipsim_out FROM STDIN") as cp:
                for i, (s, d) in enumerate(OUT):
                    cp.write_row((s, i, json.dumps(d, default=lambda v: v.item() if hasattr(v, "item") else str(v)).replace("NaN", "null")))
            cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_slipsim_legs (band text, game_date date, rank int, name_key text, prop text, line real, "
                        "side text, game text, team text, score real, res smallint, mult real)")
            cur.execute("DELETE FROM nba_research.x2_slipsim_legs")
            with cur.copy("COPY nba_research.x2_slipsim_legs FROM STDIN") as cp:
                for row in pd.concat(BANDLEGS).itertuples(index=False):
                    cp.write_row((row[0], row[1], int(row[2]), row[3], row[4], float(row[5]), row[6], row[7], row[8], float(row[9]), int(row[10]), float(row[11])))
            cur.execute("SELECT (pg_total_relation_size('nba_research.x2_slipsim_out')+pg_total_relation_size('nba_research.x2_slipsim_legs'))/1048576")
            log("saved", len(OUT), "rows; MB", cur.fetchone()[0])
    log("done")

if __name__ == "__main__":
    main()
