#!/usr/bin/env python3
"""X2 LEGRANK: models trained DIRECTLY on the outcome of posted regular legs, with the line as an input, as a ranking per app-day.
Research only, NBA. Writes only nba_research.x2_legrank_out and nba_research.x2_legrank_scores. Doc: nba/research/X2_LEGRANK_R1.md.
env: STAGE=dev   nothing dated after 2026-06-30 is loaded (walk-forward 2024-12 .. 2026-06)
     STAGE=final adds 2026-27; the frozen selections are read from the PREREG json block of the doc in this checkout.
Label: W = 1, L = 0 of the leg's side in x2_settle_legs; ties, voids and ungraded legs are not training targets and earn 0 in ROI.
Every feature is known at the leg's own board capture: results only of earlier dates, baseline v2 layer D only when its cut-off is at or
before the board time (else layer C), other apps' lines only when captured no later than 5 s after this board, sportsbook price only from
rows stamped at or before the board (x2_strict_price) and only in the separate +mkt models. No spread / total (their stamp is not stored)."""
import json, os, re, subprocess, sys, time, warnings
from importlib.util import find_spec
_need = [m for m in ("lightgbm", "numba") if find_spec(m) is None]
if _need:                                                           # before numpy is imported: numba may pin its version
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", *_need], check=True)
import numpy as np
import pandas as pd

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import lightgbm as lgb  # noqa: E402
from numba import njit  # noqa: E402
import research_x2_final as F  # noqa: E402

warnings.filterwarnings("ignore")
STAGE = os.environ.get("STAGE", "dev")
assert STAGE in ("dev", "final")
LO = os.environ.get("LO", "2024-10-01")
HI = os.environ.get("HI", "2026-06-30" if STAGE == "dev" else "2026-12-23")
assert STAGE == "final" or HI <= "2026-06-30"
MAXMIN = float(os.environ.get("MAX_MIN", "44"))
FIRST = os.environ.get("FIRST", "2024-12")
T0 = time.time()
BOOT = 2000
MAXR = 60
NS = [3, 5, 10, 15, 20, 30, 40]
BANDS = [(1, 5), (6, 10), (11, 15), (16, 20), (21, 30), (31, 40), (41, 60)]
APPS = ["prizepicks", "underdog", "betr", "sleeper", "fliff"]
OUT = []
EPS = 1e-6


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def left(minutes):
    return time.time() - T0 < (MAXMIN - minutes) * 60


def emit(section, **r):
    def c(v):
        if isinstance(v, (np.floating, float)):
            return None if not np.isfinite(v) else round(float(v), 5)
        if isinstance(v, (np.integer,)):
            return int(v)
        if isinstance(v, (np.bool_,)):
            return bool(v)
        return v
    OUT.append((STAGE, section, json.dumps({k: c(v) for k, v in r.items()})))


def prop_group(bp):
    if not isinstance(bp, str):
        return "other"
    if bp.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")):
        return "period"
    return {"pts": "points", "reb": "rebounds", "ast": "assists", "fg3m": "threes", "pra": "combos", "pr": "combos", "pa": "combos",
            "ra": "combos", "fantasy": "fantasy", "stl": "defense", "blk": "defense", "stocks": "defense", "oreb": "oreb_dreb",
            "dreb": "oreb_dreb", "tov": "tov_fouls", "pf": "tov_fouls"}.get(bp, "shot_volume")


# ====================================================================== load
SQL = """SELECT l.game_date d, l.season, l.app, l.name_key nk, l.player_id pid, l.prop, l.line, l.side, l.line_type lt, l.is_alt, l.mult,
 l.mult_src, l.mult_model, l.p_mkt, l.n_books, (sp.name_key IS NOT NULL)::int spr, sp.p_strict, l.hr10, l.hr20, l.hr_season, l.mean10,
 l.mean20, l.sd20, l.is_home::int home, l.opp, extract(epoch FROM l.snapshot_ts)::bigint ts, l.stat_actual act, s.status::text status
 FROM nba_research.x2_legs l JOIN nba_research.x2_settle_legs s USING (game_date, app, name_key, prop, line, side)
 LEFT JOIN nba_research.x2_strict_price sp USING (game_date, app, name_key, prop, line, side)
 WHERE l.game_date BETWEEN '{a}' AND '{b}' AND l.playable IS NOT FALSE AND l.player_id IS NOT NULL AND l.line_type <> 'promo'
 AND l.app IN ('prizepicks','underdog','betr','sleeper','fliff')
 AND ((l.line_type='regular' AND l.is_alt IS NOT TRUE) OR extract(day FROM l.game_date) IN (5, 15, 25))"""

LADDER = """SELECT d, app, nk, prop, line, rn, n FROM (SELECT game_date d, app, name_key nk, prop, line, reg,
 row_number() OVER (PARTITION BY game_date, app, name_key, prop ORDER BY line) rn, count(*) OVER (PARTITION BY game_date, app, name_key, prop) n
 FROM (SELECT game_date, app, name_key, prop, line, bool_or(line_type='regular' AND is_alt IS NOT TRUE) reg FROM nba_research.x2_legs
 WHERE game_date BETWEEN '{a}' AND '{b}' AND app IN ('prizepicks','underdog','betr','sleeper','fliff') AND line_type <> 'promo'
 GROUP BY 1,2,3,4,5) z) y WHERE reg"""

LOGC = ["pts", "reb", "ast", "fg3m", "stl", "blk", "tov", "ftm", "fta", "fgm", "fga", "fg3a", "oreb", "dreb", "pf"]
SIG = ["days_rest", "team_b2b", "opp_b2b", "team_three_in_4", "g_last7", "g_last14", "n_season_games", "new_team", "games_with_team_season",
       "games_since_return", "min_l1", "min_l3", "min_l5", "min_l10", "min_trend", "role_jump_min", "started_last", "starter_share_l10",
       "usg_l5", "usg_l10", "usg_trend", "foul_trouble_rate_l20", "min_season_mean", "min_season_sd", "min_l10_sd", "age",
       "opp_def_rtg_std", "opp_pace_std", "team_pace_std", "tm_out_n_w_tzfix", "tm_q_n_w_tzfix", "tm_out_rot_n_w_tzfix",
       "tm_vac_min_w_tzfix", "tm_vac_min_new_w_tzfix", "tm_vac_usg_w_tzfix", "opp_vac_min_w_tzfix", "opp_out_good_def_n_w_tzfix"]


def months(lo, hi):
    return [(str(p), max(str(p.start_time.date()), lo), min(str(p.end_time.date()), hi)) for p in pd.period_range(lo[:7], hi[:7], freq="M")]


def load(c):
    B = F.load_base(c, f"game_date BETWEEN '{LO}' AND '{HI}'")
    PH = F.phi_defaults(B)
    log("base2 rows", len(B["t"]))
    parts, lad = [], []
    for m, a, b in months(LO, HI):
        raw = F.q(c, SQL.format(a=a, b=b))
        if not len(raw):
            continue
        raw = raw.sort_values(["d", "app", "nk", "prop", "line", "side"], kind="stable").reset_index(drop=True)
        L = F.build(raw, B, PH)
        L = L.drop(columns=["pi", "ui", "ltype", "lt_i", "fam_i", "app_i", "at", "xm", "xc", "xa", "xap", "pair", "unp", "hp_ok", "cgap", "nb", "z"], errors="ignore")
        parts.append(L)
        lad.append(F.q(c, LADDER.format(a=a, b=b)))
        log(m, "legs", len(L))
    L = pd.concat(parts, ignore_index=True)
    L["reg"] = (L["lt"] == "regular") & ~L.is_alt.astype(str).isin(["t", "True", "true"])
    lad = pd.concat(lad, ignore_index=True)
    # one row per (date, app, player, prop, line); sides become columns
    key = ["d", "app", "nk", "prop", "line"]
    o = (L.side == "O").values
    pm = L.p_mkt.values.astype(float)
    L["pmo"] = np.where(o, pm, 1 - pm)
    ps = np.where(L.spr.values == 1, L.p_strict.values.astype(float), pm)
    L["pso"] = np.where(o, ps, 1 - ps)
    for h in ("hr10", "hr20", "hr_season"):
        L[h] = np.where(o, L[h], 1 - L[h])
    ex = ["season", "pid", "bp", "lt", "reg", "home", "opp", "ts", "act", "p_adj", "p_core", "hr10", "hr20", "hr_season", "mean10", "mean20", "sd20"]
    E = L[key + ex].drop_duplicates(key).reset_index(drop=True)
    for s, nm in (("U", "u"), ("O", "o")):
        x = L.loc[L.side == s, key + ["status", "mult"]].drop_duplicates(key).rename(columns={"status": "st_" + nm, "mult": "m_" + nm})
        E = E.merge(x, on=key, how="left")
    pr = L.groupby(key, sort=False)[["pmo", "pso"]].mean().reset_index()
    E = E.merge(pr, on=key, how="left").merge(lad, on=key, how="left")
    E = E.sort_values(key, kind="stable").reset_index(drop=True)
    assert not E.duplicated(key).any()
    log("rows (date, app, player, prop, line):", len(E), "regular", int(E.reg.sum()))
    # player game values
    sel = "nba_player_id::bigint pid, game_date d, matchup, min::float8 mins, nba_fantasy_pts::float8 fantasy, " + ", ".join(f"{x}::float8 {x}" for x in LOGC)
    G = pd.concat([F.q(c, f"SELECT {sel} FROM nba_stats.{t} WHERE game_date BETWEEN '2023-10-01' AND '{HI}'") for t in
                   ("player_game_log", "player_game_log_postseason")], ignore_index=True)
    G = G[(G.mins > 0) & G.pid.notna()].drop_duplicates(["pid", "d"]).sort_values(["pid", "d"], kind="stable").reset_index(drop=True)
    for k, v in {"pra": ["pts", "reb", "ast"], "pr": ["pts", "reb"], "pa": ["pts", "ast"], "ra": ["reb", "ast"], "stocks": ["stl", "blk"]}.items():
        G[k] = G[v].sum(axis=1)
    G["fg2a"], G["fg2m"] = G.fga - G.fg3a, G.fgm - G.fg3m
    mt = G.matchup.fillna("").str.split()
    G["ghome"] = mt.map(lambda x: 1 if len(x) == 3 and "vs" in x[1] else 0)
    G["gopp"] = mt.map(lambda x: x[-1] if x else "")
    S = F.q(c, "SELECT game_date d, player_id::bigint pid, " + ", ".join(SIG) + f" FROM nba_research.x2_signals_player WHERE game_date BETWEEN '{LO}' AND '{HI}'")
    S = S.drop_duplicates(["d", "pid"])
    for k in SIG:
        if not pd.api.types.is_numeric_dtype(S[k]):
            S[k] = S[k].map({"t": 1., "f": 0., "true": 1., "false": 0., "True": 1., "False": 0.}).astype(float)
    g = F.q(c, f"SELECT game_date d, count(DISTINCT game_id) ng FROM nba_research.x2_baseline_v2_rows WHERE layer='C' AND game_date BETWEEN '{LO}' AND '{HI}' GROUP BY 1")
    E["slate"] = E.d.map(dict(zip(g.d, g.ng)))
    V = load_v2(c, E)
    log("game log", len(G), "signals", len(S))
    return E, G, S, V


def load_v2(c, E):
    p = F.q(c, "SELECT prop_id, prop, dist FROM nba_research.x2_baseline_v2_props")
    p = p[p["prop"].isin(set(E.bp.dropna())) & p.dist.isin(["nb", "gamma"])].reset_index(drop=True)
    cols = ", ".join(f"mean[{i + 1}] m{i}, phi[{i + 1}] f{i}" for i in p.prop_id)
    r = F.q(c, f"SELECT game_date d, layer::text layer, player_id pid, extract(epoch FROM cut_at)::bigint cut, p_play, exp_min, min_q10, min_q90, min_sd, "
               f"formula_version fv, {cols} FROM nba_research.x2_baseline_v2_rows WHERE src <> 3 AND game_date BETWEEN '{LO}' AND '{HI}' ORDER BY 1,2,3")
    mp = F.q(c, "SELECT to_char(month,'YYYY-MM') m, layer::text layer, prop_id, cuts, g, formula_version fv FROM nba_research.x2_baseline_v2_maps")
    log("baseline v2 rows", len(r), "formula", sorted(r.fv.unique()), "maps", sorted(mp.fv.unique()))
    emit("meta", what="baseline_v2", rows=len(r), formula=",".join(sorted(r.fv.unique())))
    mp = mp[mp.prop_id.isin(p.prop_id) & mp.fv.isin(r.fv.unique())]
    M = {(a, b, int(k)): (F.parse_arr([x], 4)[0], F.parse_arr([y], 255).reshape(5, 51)) for a, b, k, x, y in zip(mp.m, mp.layer, mp.prop_id, mp.cuts, mp.g)}
    return dict(p=p, r=r.drop_duplicates(["d", "layer", "pid"]).reset_index(drop=True), M=M)


def price_v2(E, V):
    """strict as-of baseline v2: layer D if its cut-off <= board time, else layer C. Adds mu, sd, P(under | no tie), P(tie), minutes."""
    r, p = V["r"], V["p"]
    ix = {k: pd.MultiIndex.from_arrays([x.d.values, x.pid.values.astype(np.int64)]) for k, x in r.groupby("layer")}
    pos = {k: x.index.values for k, x in r.groupby("layer")}
    q = pd.MultiIndex.from_arrays([E.d.values, E.pid.values.astype(np.int64)])
    n = len(E)
    hit = {}
    for k in ("C", "D"):
        i = ix[k].get_indexer(q)
        hit[k] = np.where(i >= 0, pos[k][np.maximum(i, 0)], -1)
    dok = (hit["D"] >= 0) & (r.cut.values[np.maximum(hit["D"], 0)] <= E.ts.values)
    row = np.where(dok, hit["D"], hit["C"])
    layer = np.where(dok, "D", "C")
    has = row >= 0
    rr = np.maximum(row, 0)
    for k in ("exp_min", "p_play", "min_q10", "min_q90", "min_sd"):
        E[k] = np.where(has, r[k].values.astype(float)[rr], np.nan)
    E["dlayer"] = np.where(has, dok.astype(float), np.nan)
    mu, phi, pu, push = (np.full(n, np.nan) for _ in range(4))
    mon = E.d.str[:7].values
    line = E.line.values.astype(float)
    gi = pd.DataFrame({"bp": E.bp.values, "m": mon, "l": layer})[has].groupby(["bp", "m", "l"]).indices
    hx = np.flatnonzero(has)
    pid_of, dist = dict(zip(p["prop"], p.prop_id)), dict(zip(p["prop"], p.dist))
    for (bp, m, l), i in gi.items():
        if bp not in pid_of:
            continue
        i = hx[i]
        k = int(pid_of[bp])
        a = r[f"m{k}"].values.astype(float)[row[i]]
        f = r[f"f{k}"].values.astype(float)[row[i]] / 1000.
        ok = np.isfinite(a) & np.isfinite(f)
        i, a, f = i[ok], a[ok], f[ok]
        if not len(i):
            continue
        isg = np.full(len(i), dist[bp] == "gamma")
        cuts, g = V["M"].get((m, l, k), (None, None))
        G = np.tile(np.linspace(0, 1, 51), (len(i), 1)) if g is None else g[(a[:, None] > cuts[None, :]).sum(1)]

        def gm(u):
            x = np.clip(u, 0, 1) * 50
            j = np.minimum(x.astype(int), 49)
            w = x - j
            t = np.arange(len(u))
            return G[t, j] * (1 - w) + G[t, j + 1] * w
        whole = (np.abs(line[i] - np.round(line[i])) < EPS) & ~isg
        hi = gm(F.cdf_raw(isg, a, f, line[i]))
        lo = np.where(whole, gm(F.cdf_raw(isg, a, f, line[i] - 1)), hi)
        mu[i], phi[i] = a, f
        pu[i] = np.clip(lo / np.maximum(1 - hi + lo, 1e-6), .001, .999)
        push[i] = np.clip(hi - lo, 0, .7)
    E["mu"], E["pu_v2"], E["push"] = mu, pu, push
    sd = np.sqrt(np.maximum(mu, .05) * np.maximum(phi, 1.02))
    E["sc"] = np.maximum(np.where(np.isfinite(sd), sd, E.sd20.values.astype(float)), .5)
    return E


# ====================================================================== features from earlier results
@njit(cache=False)
def hist(q0, q1, s0, line, home, opp, V, GH, GO):
    n = len(line)
    R = np.full((n, 17), np.nan)
    for i in range(n):
        a, b = q0[i], q1[i]
        if b <= a:
            continue
        L = line[i]
        # last 82 games
        w = max(a, b - 82)
        m = b - w
        lt = eq = up = dn = 0.0
        fl = np.floor(L + 1e-6)
        ce = np.ceil(L - 1e-6)
        for j in range(w, b):
            v = V[j]
            if v < L - 1e-6: lt += 1
            elif v <= L + 1e-6: eq += 1
            if abs(v - (fl + 1)) < 1e-6: up += 1
            if abs(v - (ce - 1)) < 1e-6: dn += 1
        R[i, 0] = (lt + .5 * eq + 3) / (m + 6)
        R[i, 1] = m
        R[i, 2] = eq / (m + 6)
        R[i, 3] = up / (m + 6)
        R[i, 4] = dn / (m + 6)
        # season, last 5 / 10 / 20
        for k in range(4):
            x = s0[i] if k == 0 else max(a, b - (5 if k == 1 else (10 if k == 2 else 20)))
            x = max(x, a)
            c = b - x
            if c <= 0:
                continue
            sm = 0.0
            u = 0.0
            for j in range(x, b):
                sm += V[j]
                u += 1.0 if V[j] < L - 1e-6 else (.5 if V[j] <= L + 1e-6 else 0.0)
            if k == 0:
                R[i, 5] = sm / c; R[i, 6] = (u + 3) / (c + 6)
            elif k == 1: R[i, 7] = sm / c
            elif k == 2: R[i, 8] = sm / c; R[i, 9] = (u + 1) / (c + 2)
            else: R[i, 10] = np.median(V[x:b])
        # same venue (last 82), this opponent (all stored games)
        u = c2 = 0.0
        for j in range(w, b):
            if GH[j] == home[i]:
                c2 += 1
                u += 1.0 if V[j] < L - 1e-6 else (.5 if V[j] <= L + 1e-6 else 0.0)
        R[i, 11] = (u + 3) / (c2 + 6)
        u = c2 = sm = 0.0
        for j in range(a, b):
            if GO[j] == opp[i]:
                c2 += 1
                sm += V[j]
                u += 1.0 if V[j] < L - 1e-6 else (.5 if V[j] <= L + 1e-6 else 0.0)
        R[i, 12] = (u + 2) / (c2 + 4)
        R[i, 13] = c2
        R[i, 14] = V[b - 1]
        R[i, 15] = V[b - 2] if b - a >= 2 else np.nan
        # longest-run flavour: consecutive last games under the line
        run = 0.0
        for j in range(b - 1, a - 1, -1):
            if V[j] < L - 1e-6: run += 1
            else: break
        R[i, 16] = min(run, 10)
    return R


def ordn(d):
    return pd.to_datetime(pd.Series(d)).values.astype("datetime64[D]").astype(np.int64)


def game_features(E, G):
    pid = G.pid.values.astype(np.int64)
    gd = ordn(G.d.values)
    gk = pid * 100000 + gd
    assert np.all(np.diff(gk) > 0)
    qp = E.pid.values.astype(np.int64)
    qd = ordn(E.d.values)
    q0 = np.searchsorted(gk, qp * 100000)
    q1 = np.searchsorted(gk, qp * 100000 + qd)
    yr = E.season.str[:4].astype(int)
    ss = ordn((yr.astype(str) + "-09-01").values)
    s0 = np.searchsorted(gk, qp * 100000 + ss)
    teams = {t: i for i, t in enumerate(sorted(set(G.gopp)))}
    go = G.gopp.map(teams).values.astype(np.int64)
    eo = E.opp.map(teams).fillna(-1).values.astype(np.int64)
    eh = E.home.fillna(-1).values.astype(np.int64)
    R = np.full((len(E), 17), np.nan)
    line = E.line.values.astype(np.float64)
    for bp, i in E.groupby("bp").indices.items():
        if bp in G.columns:
            v = G[bp].values.astype(np.float64)
            v = np.nan_to_num(v)
            R[i] = hist(q0[i], q1[i], s0[i], line[i], eh[i], eo[i], v, G.ghome.values.astype(np.int64), go)
    X = {}
    sc = E.sc.values
    X["b_pct82"], X["b_n82"], X["b_tie82"], X["b_hook_up"], X["b_hook_dn"] = R[:, 0], R[:, 1], R[:, 2], R[:, 3], R[:, 4]
    X["b_d_season"] = (line - R[:, 5]) / sc
    X["b_pct_season"] = R[:, 6]
    X["b_d_l5"], X["b_d_l10"] = (line - R[:, 7]) / sc, (line - R[:, 8]) / sc
    X["b_pct10"] = R[:, 9]
    X["b_d_med20"] = (line - R[:, 10]) / sc
    X["b_pct_venue"], X["b_pct_opp"], X["b_n_opp"] = R[:, 11], R[:, 12], R[:, 13]
    X["b_d_last"], X["b_d_last2"], X["b_run_under"] = (line - R[:, 14]) / sc, (line - R[:, 15]) / sc, R[:, 16]
    return X


class Roll:
    """sums over [day - W, day) per key, from daily sums; a row never sees its own date."""
    def __init__(self, code, day, vals):
        k = code * 100000 + day
        o = np.argsort(k, kind="stable")
        self.k = k[o]
        self.cs = np.vstack([np.zeros((1, vals.shape[1])), np.cumsum(np.nan_to_num(vals[o]), axis=0)])

    def get(self, code, day, W):
        hi = np.searchsorted(self.k, code * 100000 + day)
        lo = np.searchsorted(self.k, code * 100000 + np.maximum(day - W, 0))
        return self.cs[hi] - self.cs[lo]


def history_features(E, res_before=None):
    """line moves, board shape, and this app's own posting / result history. Results used: strictly earlier dates only."""
    X = {}
    day = ordn(E.d.values)
    act = E.act.values.astype(float).copy()
    if res_before is not None:
        act[E.d.values >= res_before] = np.nan
    line, sc = E.line.values.astype(float), E.sc.values
    reg = E.reg.values
    code = lambda cols: E.groupby(cols, sort=True, dropna=False).ngroup().values.astype(np.int64)
    k_pp, k_ap, k_app, k_pl, k_prop = code(["app", "nk", "prop"]), code(["app", "prop"]), code(["app"]), code(["app", "nk"]), code(["prop"])
    k_apw = k_ap * 2 + (np.abs(line - np.round(line)) < EPS)
    # one row per app-player-prop-day (median regular line)
    P = pd.DataFrame({"k": k_pp[reg], "day": day[reg], "line": line[reg], "act": act[reg], "sc": sc[reg]})
    P = P.groupby(["k", "day"], sort=True).agg(line=("line", "median"), act=("act", "first"), sc=("sc", "first")).reset_index()
    pk = P.k.values * 100000 + P.day.values
    i = np.searchsorted(pk, k_pp * 100000 + day) - 1
    ok = (i >= 0) & (P.k.values[np.maximum(i, 0)] == k_pp)
    ii = np.maximum(i, 0)
    prev = lambda v: np.where(ok, v[ii], np.nan)
    X["b_move"] = (line - prev(P.line.values)) / sc
    X["b_days_since_post"] = np.minimum(day - prev(P.day.values.astype(float)), 400)
    X["b_prev_resid"] = (prev(P.act.values) - prev(P.line.values)) / sc
    # cross-app lines of the same day, captured no later than 5 s after this board
    T = E.loc[reg, ["d", "nk", "prop", "app", "line", "ts"]].groupby(["d", "nk", "prop", "app"], sort=True).agg(line=("line", "median"), ts=("ts", "first")).reset_index()
    pid3 = pd.MultiIndex.from_frame(E[["d", "nk", "prop"]])
    A = np.full((len(E), len(APPS)), np.nan)
    ts = E.ts.values.astype(float)
    for j, a in enumerate(APPS):
        t = T[T.app == a]
        if not len(t):
            continue
        r = pd.MultiIndex.from_frame(t[["d", "nk", "prop"]]).get_indexer(pid3)
        g = (r >= 0) & (E.app.values != a)
        v = np.where(g, t.line.values[np.maximum(r, 0)], np.nan)
        A[:, j] = np.where(g & (t.ts.values[np.maximum(r, 0)] <= ts + 5), v, np.nan)
    X["b_x_gap"] = (line - np.nanmedian(A, axis=1)) / sc
    X["b_x_n"] = np.isfinite(A).sum(1).astype(float)
    X["b_x_max"] = (line - np.nanmin(A, axis=1)) / sc
    X["b_x_min"] = (line - np.nanmax(A, axis=1)) / sc
    X["b_whole"] = (np.abs(line - np.round(line)) < EPS).astype(float)
    X["b_line"] = np.log1p(line)
    X["b_lad_n"], X["b_lad_below"] = E.n.values.astype(float), E.rn.values.astype(float) - 1
    X["b_lad_rel"] = X["b_lad_below"] / np.maximum(X["b_lad_n"] - 1, 1)
    # board
    R = E[reg]
    dp = R.drop_duplicates(["d", "app", "nk", "prop"])
    m = lambda s, cols: pd.MultiIndex.from_frame(E[cols]).map(s).astype(float) if len(cols) > 1 else E[cols[0]].map(s).astype(float)
    X["c_player_props"] = np.asarray(m(dp.groupby(["d", "app", "nk"]).size(), ["d", "app", "nk"]))
    tot = np.asarray(m(dp.groupby(["d", "app"]).size(), ["d", "app"]))
    X["c_board"] = np.log1p(tot)
    X["c_prop_share"] = np.asarray(m(dp.groupby(["d", "app", "prop"]).size(), ["d", "app", "prop"])) / np.maximum(tot, 1)
    X["c_players"] = np.asarray(m(dp.groupby(["d", "app"]).nk.nunique(), ["d", "app"]))
    X["c_slate"] = E.slate.values.astype(float)
    first_app = pd.Series(day[reg]).groupby(k_app[reg]).min()
    first_ap = pd.Series(day[reg]).groupby(k_ap[reg]).min()
    fa, fp = pd.Series(k_app).map(first_app).values.astype(float), pd.Series(k_ap).map(first_ap).values.astype(float)
    X["c_mkt_age"] = np.where(fp - fa > 14, np.minimum(day - fp, 60), np.nan)      # nan: market as old as the app's own history
    # results
    y = (act < line - EPS).astype(float)
    grd = np.isfinite(act) & (np.abs(act - line) > EPS) & reg
    rz = np.clip((act - line) / sc, -4, 4)
    gz = np.clip((line - E.mu.values) / sc, -4, 4)
    base = np.column_stack([np.where(grd, y, 0), grd, np.where(grd, rz, 0), reg & np.isfinite(gz), np.where(reg, np.nan_to_num(gz), 0), reg])
    def roll(k, W, sub=None):
        s = reg if sub is None else sub
        return Roll(k[s], day[s], base[s].astype(float)).get(k, day, W)
    sh = lambda a, n, pr, k: (a + pr * k) / (n + k)
    r = roll(k_pp, 400)
    X["d_pp_n"], X["d_pp_u"], X["d_pp_res"] = np.minimum(r[:, 1], 100), sh(r[:, 0], r[:, 1], .5, 10), sh(r[:, 2], r[:, 1], 0, 10)
    X["c_new_for_player"] = (r[:, 5] < .5).astype(float)
    r = roll(k_pl, 60)
    X["d_pl_u60"], X["d_pl_res60"] = sh(r[:, 0], r[:, 1], .5, 20), sh(r[:, 2], r[:, 1], 0, 20)
    r = roll(k_pl, 14)
    X["d_pl_u14"] = sh(r[:, 0], r[:, 1], .5, 10)
    r = roll(k_ap, 30)
    X["d_ap_u30"], X["d_ap_res30"], X["d_ap_n30"] = sh(r[:, 0], r[:, 1], .5, 100), sh(r[:, 2], r[:, 1], 0, 100), np.log1p(r[:, 1])
    X["a_gap_rel"] = gz - sh(r[:, 4], r[:, 3], 0, 50)
    r = roll(k_ap, 400)
    X["d_ap_u400"] = sh(r[:, 0], r[:, 1], .5, 200)
    r = roll(k_apw, 60)
    X["d_apw_u60"] = sh(r[:, 0], r[:, 1], .5, 100)
    r = roll(k_app, 30)
    X["d_app_u30"] = sh(r[:, 0], r[:, 1], .5, 300)
    r = roll(k_app, 7)
    X["d_app_u7"] = sh(r[:, 0], r[:, 1], .5, 300)
    r = roll(k_prop, 30)
    X["d_prop_u30"] = sh(r[:, 0], r[:, 1], .5, 200)
    return X


PCAT = ["pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "stl", "blk", "stocks", "tov", "fantasy"]


def features(E, G, S, res_before=None):
    X = {}
    pv, pa = 1 - E.pu_v2.values, E.p_adj.values.astype(float)
    X["a_v2"], X["a_adj"], X["a_core"] = F.logit(pv), F.logit(pa), F.logit(E.p_core.values.astype(float))
    for k in ("a_v2",):
        X[k] = np.where(np.isfinite(pv), X[k], np.nan)
    X["a_gap"] = np.clip((E.line.values - E.mu.values) / E.sc.values, -4, 4)
    X["a_push"], X["a_exp_min"], X["a_min_sd"], X["a_play"] = E.push.values, E.exp_min.values, E.min_sd.values, E.p_play.values
    X["a_min_up"], X["a_min_dn"] = E.min_q90.values - E.exp_min.values, E.exp_min.values - E.min_q10.values
    X["a_dlayer"], X["a_mu"] = E.dlayer.values, np.log1p(np.maximum(E.mu.values, 0))
    X.update(game_features(E, G))
    X["b_hr10"], X["b_hr20"], X["b_hrs"] = E.hr10.values, E.hr20.values, E.hr_season.values
    X["b_d_m10"], X["b_d_m20"] = (E.line.values - E.mean10.values) / E.sc.values, (E.line.values - E.mean20.values) / E.sc.values
    X.update(history_features(E, res_before))
    for a in APPS:
        X["c_app_" + a] = (E.app.values == a).astype(float)
    grp = E.grp.values
    for g in ("points", "rebounds", "assists", "threes", "combos", "defense", "fantasy", "tov_fouls", "shot_volume", "oreb_dreb", "period"):
        X["c_g_" + g] = (grp == g).astype(float)
    for p in PCAT:
        X["c_p_" + p] = (E.bp.values == p).astype(float)
    s = pd.MultiIndex.from_frame(S[["d", "pid"]]).get_indexer(pd.MultiIndex.from_arrays([E.d.values, E.pid.values.astype(np.int64)]))
    for k in SIG:
        X["e_" + k.replace("_w_tzfix", "")] = np.where(s >= 0, S[k].values.astype(float)[np.maximum(s, 0)], np.nan)
    X["e_min_gap"] = X["a_exp_min"] - X["e_min_l10"]
    X["f_mkt"] = np.where(np.isfinite(E.pso.values), F.logit(E.pso.values.astype(float)), np.nan)
    X["f_has"] = np.isfinite(E.pso.values).astype(float)
    names = sorted(X)
    M = np.column_stack([np.asarray(X[k], dtype=np.float32) for k in names])
    M[~np.isfinite(M)] = np.nan
    return names, M


def leak_check(E, G, S, names, M):
    ds = sorted(E.d.unique())
    pick = [ds[int(len(ds) * f)] for f in ((.35, .85) if STAGE == "dev" else (.8, .97))]
    for d in pick:
        k = np.flatnonzero(E.d.values <= d)
        e = E.iloc[k].reset_index(drop=True)
        g = G[G.d < d].reset_index(drop=True)
        n2, m2 = features(e, g, S[S.d <= d], res_before=d)
        t = e.d.values == d
        a, b = M[k][t], m2[t]
        bad = ~((a == b) | (np.isnan(a) & np.isnan(b)) | (np.abs(a - b) < 1e-4))
        cols = [names[j] for j in np.flatnonzero(bad.any(0))]
        log("leak check", d, "rows", int(t.sum()), "values", a.size, "different", int(bad.sum()), cols[:10])
        emit("leak", date=d, rows=int(t.sum()), values=int(a.size), different=int(bad.sum()), cols=",".join(cols))


# ====================================================================== models
LG = dict(learning_rate=.05, num_leaves=15, min_data_in_leaf=400, feature_fraction=.5, bagging_fraction=.7, bagging_freq=1, lambda_l2=50.,
          max_bin=63, num_threads=os.cpu_count() or 2, seed=7, deterministic=True, force_row_wise=True, verbosity=-1)
ROUNDS = 150


class Ridge:
    def fit(self, X, y, w, lam=200.):
        self.med = np.nan_to_num(np.nanmedian(X, axis=0))
        self.mis = np.flatnonzero(np.isnan(X).mean(0) > .02)
        Z = self._z(X, True)
        pri = np.zeros(Z.shape[1])
        self.b = F.newton(Z, y, w, pri, lam, it=10)
        return self

    def _z(self, X, fit=False):
        A = np.where(np.isnan(X), self.med, X).astype(np.float64)
        if fit:
            self.mu, self.sd = A.mean(0), A.std(0) + 1e-6
        A = np.clip((A - self.mu) / self.sd, -4, 4)
        return np.column_stack([np.ones(len(A)), A, np.isnan(X[:, self.mis]).astype(np.float64)])

    def predict(self, X):
        return 1 / (1 + np.exp(-(self._z(X) @ self.b)))


def bcal_fit(ps, y, w):
    return F.newton(np.column_stack([np.ones(len(ps)), F.logit(ps)]), y, w, np.array([0., 1.]), 10.)


def bcal_apply(b, ps):
    return 1 / (1 + np.exp(-(b[0] + b[1] * F.logit(ps))))


def lgb_fit(X, y, w, names, kind, off=None, grp=None):
    p = dict(LG)
    if kind == "rank":
        o = np.argsort(grp, kind="stable")
        p.update(objective="lambdarank", lambdarank_truncation_level=30, label_gain=[0, 1])
        ds = lgb.Dataset(X[o], y[o].astype(int), group=np.bincount(np.unique(grp, return_inverse=True)[1]), feature_name=names, free_raw_data=True)
    else:
        p.update(objective="binary")
        ds = lgb.Dataset(X, y, weight=w, init_score=off, feature_name=names, free_raw_data=True)
    return lgb.train(p, ds, ROUNDS)


class Side:
    """all rows of one side with target, weight and baseline probability of that side."""
    def __init__(self, E, M, names, s):
        st = E["st_" + s].values
        self.s = s
        ok = pd.notna(st) & np.isfinite(E.p_adj.values.astype(float))
        self.i = np.flatnonzero(ok)
        e = E.iloc[self.i]
        self.st = st[self.i]
        self.reg = e.reg.values
        self.d, self.m, self.app = e.d.values, e.d.str[:7].values, e.app.values
        self.base = np.where(s == "o", e.p_adj, 1 - e.p_adj).astype(float)
        pu = e.pu_v2.values.astype(float)
        pv = 1 - pu if s == "o" else pu
        self.v2 = np.where(np.isfinite(pv), pv, self.base)
        self.y = (self.st == "W").astype(float)
        self.tr = self.reg & np.isin(self.st, ["W", "L"])
        c = pd.DataFrame({"d": self.d, "nk": e.nk.values, "p": e["prop"].values, "t": self.tr})
        c = c.groupby(["d", "nk", "p"]).t.transform("sum").values
        self.w = 1. / np.maximum(c, 1)
        self.grp = pd.factorize(pd.Series(self.d) + "|" + pd.Series(self.app), sort=True)[0]
        self.X = M[self.i]
        self.names = names
        self.S = {"base": self.base, "v2": self.v2}

    def col(self, groups=None, drop=None):
        g = [n[0] for n in self.names]
        return np.array([j for j, x in enumerate(g) if (groups is None or x in groups) and x != drop])

    def put(self, name, te, v):
        if name not in self.S:
            self.S[name] = np.full(len(self.i), np.nan)
        self.S[name][te] = v


CORE = "abcde"


def fit_predict(D, tr, te, tag, kinds, groups=CORE, drop=None, imp=None):
    cols = D.col(groups, drop)
    nm = [D.names[j] for j in cols]
    X, Xt = D.X[tr][:, cols], D.X[te][:, cols]
    y, w = D.y[tr], D.w[tr]
    b = bcal_fit(D.base[tr], y, w)
    offt = F.logit(bcal_apply(b, D.base[te]))
    for k in kinds:
        if k == "bcal":
            D.put("bcal", te, bcal_apply(b, D.base[te]))
        elif k == "lr":
            D.put(tag + "lr", te, Ridge().fit(X, y, w).predict(Xt))
        elif k == "gbm":
            D.put(tag + "gbm", te, lgb_fit(X, y, w, nm, "bin").predict(Xt))
        elif k == "gbmo":
            mod = lgb_fit(X, y, w, nm, "bin", off=F.logit(bcal_apply(b, D.base[tr])))
            D.put(tag + "gbmo", te, 1 / (1 + np.exp(-(mod.predict(Xt, raw_score=True) + offt))))
            if imp is not None:
                imp.append(pd.Series(mod.feature_importance("gain"), index=nm))
        elif k == "rank":
            D.put(tag + "rank", te, lgb_fit(X, y, w, nm, "rank", grp=D.grp[tr]).predict(Xt))


def blocks(first, last, step):
    ms = [m for m in [str(p) for p in pd.period_range(first, last, freq="M")] if m[5:] not in ("07", "08", "09")]
    out = []
    for season in sorted({(m if m[5:] > "06" else str(int(m[:4]) - 1) + m[4:])[:4] for m in ms}):
        z = [m for m in ms if (m[:4] if m[5:] > "06" else str(int(m[:4]) - 1)) == season]
        out += [z[i:i + step] for i in range(0, len(z), step)]
    return out


def walk(D, blks, tag, kinds, apps=None, need=3., **kw):
    for ms in blks:
        a = ms[0]
        for app in (apps or [None]):
            tr = np.flatnonzero(D.tr & (D.m < a) & ((D.app == app) if app else True))
            te = np.flatnonzero(np.isin(D.m, ms) & ((D.app == app) if app else True))
            if len(tr) < 4000 or not len(te):
                continue
            if not left(need):
                log("TIME GUARD: skipped", tag, a, app)
                emit("skipped", tag=tag, side=D.s, month=a, app=app)
                return False
            fit_predict(D, tr, te, tag, kinds, **kw)
        log(D.s, tag, a, "train", len(tr), "score", len(te))
    return True


# ====================================================================== evaluation
BE3 = 6 ** (-1 / 3)


def breakeven(app, mult):
    m = mult.astype(float)
    okm = np.isfinite(m) & (m > 0)
    be = np.full(len(app), np.nan)
    be[np.isin(app, ["prizepicks", "betr"])] = BE3
    u = app == "underdog"
    be[u] = 6.5 ** (-1 / 3) / np.where(okm, m, 1.)[u]
    x = np.isin(app, ["sleeper", "fliff"]) & okm
    be[x] = 1 / m[x]
    return be


def table(D, E):
    e = E.iloc[D.i]
    T = pd.DataFrame({"d": D.d, "season": e.season.values, "app": D.app, "nk": e.nk.values, "prop": e["prop"].values, "line": e.line.values,
                      "st": D.st, "reg": D.reg, "lt": e["lt"].values, "grp": e.grp.values, "newmk": e.newmk.values,
                      "whole": np.where(np.abs(e.line.values - np.round(e.line.values)) < EPS, "whole", "half"),
                      "priced": np.where(np.isfinite(e.pso.values.astype(float)), "priced", "unpriced"),
                      "be": breakeven(D.app, e["m_" + D.s].values)})
    T["w"], T["l"] = (T.st == "W").astype(float), (T.st == "L").astype(float)
    T["t"] = (T.st == "T").astype(float)
    T["g"] = T.w + T.l
    T["ret"] = np.where(T.st == "W", 1 / T.be - 1, np.where(T.st == "L", -1., 0.))
    for k, v in D.S.items():
        T[k] = v
    return T


def ranked(P, sc):
    P = P[np.isfinite(P[sc].values.astype(float))]
    dec = P.app.iloc[0] in ("sleeper", "fliff") and not sc.endswith("rank") if len(P) else False
    P = P.assign(key=P[sc] / P.be if dec else P[sc])
    P = P.sort_values(["d", "key", "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    P["r"] = P.groupby("d").cumcount() + 1
    return P


def daym(T, days, col):
    a = np.zeros((len(days), MAXR))
    t = T[T.r <= MAXR]
    np.add.at(a, (days.get_indexer(t.d), t.r.values - 1), t[col].values.astype(float))
    return a


def periods():
    if STAGE == "dev":
        return {"2024-25": ("2024-12-01", "2025-06-30"), "2025-26": ("2025-10-01", "2026-06-30"), "dev": ("2024-12-01", "2026-01-31"),
                "val": ("2026-02-01", "2026-06-30"), "devval": ("2024-12-01", "2026-06-30")}
    return {"2026-27": ("2026-10-01", HI), "26A": ("2026-10-01", "2026-11-15"), "26B": ("2026-11-16", HI)}


qn = lambda v: (np.nanquantile(v, .025), np.nanquantile(v, .975))


def money(T, side, scorers, pers=None, tag=""):
    """top N a day, depth curve, bands, paired difference to base and to v2, random control, splits."""
    pers = pers or periods()
    for app in [a for a in APPS if (T.app == a).any()]:
        A = T[(T.app == app) & T.reg & np.isfinite(T.be) & (T.st != "N")]
        use = [s for s in scorers if s in A and np.isfinite(A[s].values.astype(float)).any()]
        for per, (a, b) in pers.items():
            P = A[(A.d >= a) & (A.d <= b)]
            P = P[np.isfinite(P[use].values.astype(float)).all(1)] if len(P) else P    # the same pool for every scorer
            days = pd.Index(sorted(P.d.unique()))
            if len(days) < 15:
                continue
            BM = np.random.default_rng(11).multinomial(len(days), np.full(len(days), 1. / len(days)), size=BOOT).astype(float)
            pl = P.groupby(["d", "nk"])[["w", "g", "ret"]].mean().groupby("d").agg(["mean", "size"])
            npl = pl[("w", "size")].reindex(days).values
            mats, tops = {}, {}
            for s in use:
                R = ranked(P, s)
                tops[s] = R[R.r <= MAXR]
                mats[s] = {c: np.cumsum(daym(R, days, c), 1) for c in ("w", "g", "t", "ret")}
            for s in use:
                M = mats[s]
                k = dict(app=app, side=side, period=per, model=tag + s)
                for N in NS:
                    w, g, t, r = (M[c][:, N - 1] for c in ("w", "g", "t", "ret"))
                    if g.sum() == 0:
                        continue
                    boot = (BM @ r) / np.maximum(BM @ g, 1e-9)
                    take = np.minimum(npl, N)
                    rg, rr, rw = ((take * pl[(c, "mean")].reindex(days).values).sum() for c in ("g", "ret", "w"))
                    rec = dict(**k, N=N, n=int(g.sum()), days=len(days), hit=w.sum() / g.sum(), tie=t.sum() / (g.sum() + t.sum()), roi=r.sum() / g.sum(),
                               lo=qn(boot)[0], hi=qn(boot)[1], p1=float(np.mean(boot <= 0)), rand_hit=rw / rg, rand_roi=rr / rg)
                    for ref in ("base", "v2"):
                        if ref in use and s != ref:
                            B = mats[ref]
                            bb = boot - (BM @ B["ret"][:, N - 1]) / np.maximum(BM @ B["g"][:, N - 1], 1e-9)
                            rec.update({f"d_{ref}": r.sum() / g.sum() - B["ret"][:, N - 1].sum() / B["g"][:, N - 1].sum(), f"d_{ref}_lo": qn(bb)[0],
                                        f"d_{ref}_hi": qn(bb)[1], f"d_{ref}_p": float(np.mean(bb <= 0))})
                            if ref == "base":
                                x = tops[s][tops[s].r <= N][["d", "nk", "prop", "line"]].merge(tops[ref][tops[ref].r <= N][["d", "nk", "prop", "line"]])
                                rec["overlap"] = len(x) / max((tops[s].r <= N).sum(), 1)
                    emit("topn", **rec)
                cum = M["ret"].sum(0) / np.maximum(M["g"].sum(0), 1)
                emit("depth", **k, cum=[round(float(v), 4) for v in cum])
                for lo, hi in BANDS:
                    g = M["g"][:, hi - 1] - (M["g"][:, lo - 2] if lo > 1 else 0)
                    r = M["ret"][:, hi - 1] - (M["ret"][:, lo - 2] if lo > 1 else 0)
                    w = M["w"][:, hi - 1] - (M["w"][:, lo - 2] if lo > 1 else 0)
                    if g.sum() < 30:
                        continue
                    boot = (BM @ r) / np.maximum(BM @ g, 1e-9)
                    emit("band", **k, band=f"{lo}-{hi}", n=int(g.sum()), hit=w.sum() / g.sum(), roi=r.sum() / g.sum(), lo=qn(boot)[0], hi=qn(boot)[1])
                for dim in ("whole", "priced", "grp", "newmk"):
                    for N in (10, 20):
                        for v, z in tops[s][tops[s].r <= N].groupby(dim):
                            if z.g.sum() >= 20:
                                emit("split", **k, dim=dim, val=str(v), N=N, n=int(z.g.sum()), hit=z.w.sum() / z.g.sum(), roi=z.ret.sum() / z.g.sum())
                for dim, vals in (("whole", ("half",)), ("priced", ("priced", "unpriced"))):       # own ranking inside the restricted pool
                    for v in vals:
                        Q = P[P[dim] == v]
                        if len(Q) < 200:
                            continue
                        z = ranked(Q, s)
                        for N in (10, 20):
                            y = z[z.r <= N]
                            emit("own_rank", **k, dim=dim, val=v, N=N, n=int(y.g.sum()), hit=y.w.sum() / max(y.g.sum(), 1), roi=y.ret.sum() / max(y.g.sum(), 1))


def quality(T, side, scorers, pers=None, tag="", sub=None):
    pers = pers or periods()
    prob = [s for s in scorers if not s.endswith("rank")]
    for app in ["ALL"] + [a for a in APPS if (T.app == a).any()]:
        A = T[T.reg & (T.g > 0) & ((T.app == app) if app != "ALL" else True)]
        for per, (a, b) in pers.items():
            P = A[(A.d >= a) & (A.d <= b)]
            use = [s for s in scorers if s in P and np.isfinite(P[s].values.astype(float)).any()]
            P = P[np.isfinite(P[use].values.astype(float)).all(1)] if len(P) else P
            if len(P) < 500:
                continue
            y, day = P.w.values, pd.factorize(P.d)[0]
            ref = F.ll(P.bcal.values, y) if "bcal" in use else None
            for s in use:
                v = P[s].values.astype(float)
                rec = dict(app=app, side=side, period=per, model=tag + s, n=len(P), rate=y.mean(), auc=F.auc(v, y))
                da = pd.DataFrame({"d": day, "v": v, "y": y, "a": P.app.values})
                wd = [(F.auc(z.v.values, z.y.values), len(z)) for _, z in da.groupby(["d", "a"]) if 0 < z.y.sum() < len(z) and len(z) >= 20]
                rec["auc_within_day"] = np.average([x[0] for x in wd], weights=[x[1] for x in wd]) if wd else np.nan
                if s in prob:
                    q = F.ll(v, y)
                    m, se = F.day_se(np.log(2) - q, day)
                    rec.update(ll=q.mean(), gain_vs_half=m * 1e4, gain_vs_half_se=se * 1e4)
                    if ref is not None:
                        m, se = F.day_se(ref - q, day)
                        rec.update(gain_vs_bcal=m * 1e4, gain_vs_bcal_se=se * 1e4)
                    b_ = F.newton(np.column_stack([np.ones(len(v)), F.logit(v)]), y, np.ones(len(v)), np.array([0., 1.]), 1e-6)
                    rec.update(slope=b_[1])
                    if per in ("devval", "2026-27") and s not in ("v2",):
                        c = pd.qcut(v, 10, labels=False, duplicates="drop")
                        z = pd.DataFrame({"c": c, "v": v, "y": y}).groupby("c").agg(p=("v", "mean"), h=("y", "mean"), n=("y", "size"))
                        rec.update(cal_p=[round(x, 3) for x in z.p], cal_h=[round(x, 3) for x in z.h])
                emit("quality", **rec)


def alternates(T, side):
    """goblin / demon / modifier / alternate lines on the 5th, 15th, 25th: never trained on; hit rate and AUC of the scores only."""
    A = T[~T.reg & (T.g > 0)]
    for (app, lt, se), P in A.groupby(["app", "lt", "season"]):
        if len(P) < 150:
            continue
        for s in ("base", "p_gbm", "p_gbmo"):
            if s in P:
                Q = P[np.isfinite(P[s].values.astype(float))]
                if len(Q) >= 150:
                    emit("alternates", app=app, side=side, lt=lt, season=se, model=s, n=len(Q), rate=Q.w.mean(), auc=F.auc(Q[s].values.astype(float), Q.w.values),
                         ll=F.ll(Q[s].values.astype(float), Q.w.values).mean(), pred=Q[s].astype(float).mean())


SCH = ["base", "v2", "bcal", "p_lr", "p_gbm", "p_gbmo", "p_rank", "pm_gbmo", "a_lr", "a_gbm", "a_gbmo", "a_rank", "z_lr", "z_gbmo", "z_rank"]


def scores_out(T, side):
    keep = []
    for app, P in T[T.reg & np.isfinite(T.be) & (T.st != "N")].groupby("app"):
        for s in [x for x in SCH if x in T and x != "bcal"]:
            R = ranked(P, s)
            if len(R):
                keep.append(R.loc[R.r <= 30].index.values)
    ix = np.unique(np.concatenate(keep)) if keep else []
    return T.loc[ix].assign(side=side.upper())


def save(scores=None):
    c = F.conn()
    with c.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_legrank_out (stage text, section text, data jsonb, at timestamptz DEFAULT now())")
        cur.execute("DELETE FROM nba_research.x2_legrank_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_legrank_out (stage, section, data) FROM STDIN") as cp:
            for r in OUT:
                cp.write_row(r)
        if scores is not None:
            col = ["stage", "game_date", "app", "side", "name_key", "prop", "line", "status", "be", "whole", "priced", "grp", "newmk"] + SCH
            cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_legrank_scores (stage text, game_date date, app text, side text, name_key text, prop text, "
                        "line real, status text, be real, whole text, priced text, grp text, newmk boolean, " + ", ".join(f"{s} real" for s in SCH) + ")")
            cur.execute("DELETE FROM nba_research.x2_legrank_scores WHERE stage=%s", (STAGE,))
            with cur.copy(f"COPY nba_research.x2_legrank_scores ({', '.join(col)}) FROM STDIN") as cp:
                x = scores.assign(stage=STAGE)
                for s in SCH:
                    x[s] = x[s].astype(float) if s in x else np.nan
                src = ["stage", "d", "app", "side", "nk", "prop", "line", "st", "be", "whole", "priced", "grp", "newmk"] + SCH
                for r in x[src].itertuples(index=False):
                    cp.write_row([None if isinstance(v, float) and not np.isfinite(v) else (v.item() if hasattr(v, "item") else v) for v in r])
        cur.execute("SELECT count(*), pg_total_relation_size('nba_research.x2_legrank_out') FROM nba_research.x2_legrank_out")
        log("saved; out rows, bytes", cur.fetchone())
    c.close()


def prereg():
    p = os.environ.get("PREREG", os.path.join(HERE, "research", "X2_LEGRANK_R1.md"))
    m = re.search(r"```json PREREG\n(.*?)\n```", open(p, encoding="utf8").read(), re.S)
    R = json.loads(m.group(1))
    assert 1 <= len(R) <= 10
    return R


def judge(rules):
    """the pre-registered list against the single 2026-27 read; Holm over the one-sided bootstrap p-values."""
    top = [json.loads(x[2]) for x in OUT if x[1] == "topn"]
    rows = []
    for r in rules:
        t = [z for z in top if z["app"] == r["app"] and z["side"] == r["side"] and z["model"] == r["model"] and z["N"] == r["N"] and z["period"] == "2026-27"]
        rows.append(dict(**r, **{k: v for k, v in (t[0] if t else {}).items() if k not in r}))
    for key, nm in (("p1", "holm_roi"), ("d_base_p", "holm_vs_base")):
        ps = sorted((x[key] if x.get(key) is not None else 1., i) for i, x in enumerate(rows))
        run = 0.
        for j, (p, i) in enumerate(ps):
            run = max(run, min(1., max(p, 1 / BOOT) * (len(ps) - j)))
            rows[i][nm] = run
    for x in rows:
        emit("prereg", **x)
        log("PREREG", x)


# ====================================================================== main
def main():
    rules = prereg() if STAGE == "final" else None
    c = F.conn()
    E, G, S, V = load(c)
    c.close()
    E["grp"] = [prop_group(b) for b in E.bp]
    E = E[E.bp.notna()].reset_index(drop=True)
    seen = set(map(tuple, E.loc[E.reg & (E.d < "2026-07-01"), ["app", "prop"]].drop_duplicates().values))
    old_apps = {a for a, _ in seen}
    E["newmk"] = [(a, p) not in seen and a in old_apps for a, p in zip(E.app, E["prop"])] if STAGE == "final" else False
    E = price_v2(E, V)
    log("v2 coverage", float(np.isfinite(E.pu_v2).mean()), "layer D share", float(np.nanmean(E.dlayer)))
    for (a, s), z in E[E.reg].groupby(["app", "season"]):
        emit("pop", app=a, season=s, rows=len(z), days=z.d.nunique(), v2=np.isfinite(z.pu_v2).mean(), adj=np.isfinite(z.p_adj.astype(float)).mean(), dlayer=np.nanmean(z.dlayer),
             strict=np.isfinite(z.pso.astype(float)).mean(), stored=np.isfinite(z.pmo.astype(float)).mean(), whole=(np.abs(z.line - z.line.round()) < EPS).mean())
    if os.environ.get("DUMP"):
        E.to_pickle(os.environ["DUMP"])
    names, M = features(E, G, S)
    log("features", len(names), M.shape)
    r = E.reg.values
    for sea in sorted(E.season.unique()):
        k = r & (E.season.values == sea)
        emit("coverage", season=sea, **{n: float(np.isfinite(M[k, j]).mean()) for j, n in enumerate(names)})
    leak_check(E, G, S, names, M)
    D = {s: Side(E, M, names, s) for s in ("u", "o")}
    del M
    apps3 = ["prizepicks", "underdog", "betr"]
    imp = {"u": [], "o": []}
    main_k = ["bcal", "lr", "gbm", "gbmo", "rank"]
    if STAGE == "dev":
        last = HI[:7]
        walk(D["u"], blocks(FIRST, last, 1), "p_", main_k, need=6, imp=imp["u"])
        walk(D["o"], blocks(FIRST, last, 2), "p_", main_k, need=6, imp=imp["o"])
    else:
        mb = blocks("2026-10", HI[:7], 1)
        walk(D["u"], mb, "p_", main_k, need=6, imp=imp["u"])
        walk(D["o"], mb, "p_", main_k, need=6, imp=imp["o"])
    TT = {}
    def evaluate():
        OUT[:] = [x for x in OUT if x[1] not in ("topn", "depth", "band", "split", "own_rank", "quality", "alternates", "prereg")]
        sc = []
        for s in ("u", "o"):
            T = TT[s] = table(D[s], E)
            T = T[T.d >= ("2024-12-01" if STAGE == "dev" else "2026-10-01")].reset_index(drop=True)
            main_s = [x for x in SCH if x in T and not x.startswith("z_")]
            pooled = [x for x in main_s if not x.startswith("a_")]
            per_app = [x for x in main_s if x.startswith("a_")]
            quality(T, s, pooled)
            money(T, s, pooled)
            if per_app:                                             # own pool: only apps / months that have an app model
                quality(T, s, ["base", "bcal"] + per_app, tag="own:")
                money(T, s, ["base", "v2"] + per_app, tag="own:")
            if "z_gbmo" in T:                                       # trained on 2024-25 only (dev) / before 2026-07 only (final)
                z = [x for x in ("base", "bcal", "z_lr", "z_gbmo", "z_rank") if x in T]
                pz = {"2025-26": ("2025-10-01", "2026-06-30")} if STAGE == "dev" else {"2026-27": ("2026-10-01", HI)}
                quality(T, s, z, pers=pz, tag="frozen:")
                money(T, s, z, pers=pz, tag="frozen:")
            alternates(T, s)
            sc.append(scores_out(T, s))
        return pd.concat(sc, ignore_index=True)
    save(evaluate())
    if rules:
        judge(rules)
        save()
    # strict sportsbook price as one more input (separate step)
    steps = blocks(FIRST, HI[:7], 2) if STAGE == "dev" else blocks("2026-10", HI[:7], 1)
    walk(D["u"], steps, "pm_", ["gbmo"], need=6, groups="abcdef")
    # season transfer: one fit, whole next season
    cut, nxt = ("2025-07", "2025-10-01") if STAGE == "dev" else ("2026-07", "2026-10-01")
    for s in ("u", "o"):
        tr, te = np.flatnonzero(D[s].tr & (D[s].m < cut)), np.flatnonzero(D[s].d >= nxt)
        if left(6) and len(te) and len(tr) > 4000:
            fit_predict(D[s], tr, te, "z_", ["lr", "gbmo", "rank"])
    log("season transfer done")
    walk(D["u"], blocks(FIRST, HI[:7], 1) if STAGE == "dev" else blocks("2026-10", HI[:7], 1), "a_", ["lr", "gbmo", "rank"], apps=apps3, need=6)
    walk(D["o"], blocks(FIRST, HI[:7], 2) if STAGE == "dev" else blocks("2026-10", HI[:7], 1), "a_", ["lr", "gbmo", "rank"], apps=["betr", "prizepicks"] if STAGE == "dev" else apps3, need=6)
    save(evaluate())
    if rules:
        judge(rules)
    for s in imp:
        if imp[s]:
            g = pd.concat(imp[s], axis=1).sum(1)
            g = g / g.sum()
            emit("importance", side=s, by_group={k: round(float(v), 4) for k, v in g.groupby(g.index.str[0]).sum().items()},
                 top={k: round(float(v), 4) for k, v in g.sort_values(ascending=False).head(40).items()})
    # ablation on LESS: gbmo without one group, and with the baseline group plus one group; coarser refits
    ab = blocks(FIRST, HI[:7], 3) if STAGE == "dev" else [["2026-10", "2026-11", "2026-12"]]
    done = []
    U = D["u"]
    for nm, kw in [("full", {})] + [("drop_" + g, {"drop": g}) for g in "bdeca"] + [("a+" + g, {"groups": "a" + g}) for g in "bcde"]:
        if not left(4):
            log("TIME GUARD: ablation stopped before", nm)
            emit("skipped", tag="abl_" + nm)
            break
        if walk(U, ab, f"x_{nm}_", ["gbmo"], need=3, **kw):
            done.append(f"x_{nm}_gbmo")
    T = table(U, E)
    T = T[T.d >= ("2024-12-01" if STAGE == "dev" else "2026-10-01")].reset_index(drop=True)
    n0 = len(OUT)
    if done:
        quality(T, "u", ["base", "bcal"] + done, tag="abl:")
        money(T, "u", ["base"] + done, tag="abl:")
    OUT[n0:] = [x for x in OUT[n0:] if x[1] in ("quality", "topn")]
    save()
    log("DONE", len(OUT))


if __name__ == "__main__":
    main()
