#!/usr/bin/env python3
"""
X2 BASE2 - prototype of a new board-agnostic, daily-data-agnostic NBA baseline (research only, 2026-12-23).

minutes model -> per-minute rate model -> count distribution -> PIT calibration, all walk-forward by month.
Writes ONLY nba_research.x2_base2, x2_base2_props, x2_base2_cal, x2_base2_eval (dropped and rebuilt with STAGE=all;
STAGE=sample writes nothing). No market line, price, board, injury report or same-day outcome enters any feature.
x2_legs is read AFTER the projections are finished, for grading only.

Env: STAGE=sample|all   LEAK=1 (truncation-invariance audit)
"""
import io, json, os, subprocess, sys, time, warnings
import numpy as np, pandas as pd
warnings.filterwarnings("ignore")
try:
    import lightgbm as lgb
except ImportError:
    subprocess.check_call([sys.executable, "-m", "pip", "install", "-q", "lightgbm==4.5.0"])
    import lightgbm as lgb
from scipy import stats as st

STAGE = os.environ.get("STAGE", "sample")
T0 = time.time()
def log(*a): print(f"[{time.time()-T0:7.0f}s]", *a, flush=True)

BASE = ["pts", "reb", "ast", "fg3m", "fg3a", "stl", "blk", "tov", "fga", "fgm", "fta", "ftm", "fg2a", "fg2m", "oreb", "dreb", "pf"]
PSTAT = ["pts", "reb", "ast", "fg3m"]
PERS = {"q1": [1], "q2": [2], "q3": [3], "q4": [4], "h1": [1, 2], "h2": None}   # h2 = full game minus H1 (overtime included)
PER = [f"{s}_{p}" for p in PERS for s in PSTAT]
ALLS = BASE + PER
COMBO = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
         "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1},
         **{f"pra_{x}": {f"{s}_{x}": 1 for s in ("pts", "reb", "ast")} for x in PERS}}
PROPS = ALLS + list(COMBO)
PCODE = {p: i for i, p in enumerate(PROPS)}
LEG2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl", "blocks": "blk",
        "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a", "two_pointers_attempts": "fg2a",
        "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf", "pra": "pra", "pts_reb": "pr", "pts_ast": "pa",
        "reb_ast": "ra", "stocks": "stocks", "fantasy_points": "fantasy", "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1",
        "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1", "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1"}
OLD2 = {"fantasy_score": "fantasy", "fg3a": "fg3a"}
HL = np.array([5., 10., 20., 40., 80.]); KS = [25., 75., 150., 300., 600.]
UG = np.linspace(0, 1, 51)
TOPN = [1, 2, 3, 5, 7, 10, 15, 20, 999]


# ------------------------------------------------------------------ data
def conn():
    import psycopg
    c = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    c.execute("SET statement_timeout='600s'"); return c

def q(c, sql):
    b = io.BytesIO()
    with c.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False)

def load(c):
    cols = "nba_player_id pid, game_id::bigint gid, right(team_id,10)::bigint tid, season, game_date d, matchup, min, pts, reb, ast, fg3m, fg3a, stl, blk, tov, fga, fgm, fta, ftm, oreb, dreb, pf"
    h = pd.concat([q(c, f"SELECT {cols} FROM nba_stats.player_game_log{s} WHERE min>0") for s in ("", "_postseason")], ignore_index=True)
    ss = pd.concat([q(c, f"SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, max(is_starter) starter FROM nba_stats.player_game_starter_status{s} GROUP BY 1,2") for s in ("", "_postseason")]).drop_duplicates(["pid", "gid"])
    h = h.drop_duplicates(["pid", "gid"]).merge(ss, on=["pid", "gid"], how="left")
    t = pd.concat([q(c, f"SELECT nba_team_id tid, game_id::bigint gid, season, game_date d, matchup, plus_minus pm, fga, fta, oreb, tov FROM nba_team.team_game_log{s}") for s in ("", "_postseason")], ignore_index=True).drop_duplicates(["tid", "gid"])
    p = q(c, """SELECT replace(player_id,'nba_','')::bigint pid, game_id::bigint gid, period, pts, reb, ast, fg3m FROM nba_stats.player_period_log WHERE period<=4
        UNION ALL SELECT replace(player_id,'nba_','')::bigint, game_id::bigint, period, pts, oreb+dreb, ast, fg3m FROM nba_research.x2_raw_player_period WHERE period<=4""").drop_duplicates(["pid", "gid", "period"])
    pos = q(c, "SELECT player_id::bigint pid, max(position) pos FROM nba_research.x2_signals_player WHERE position IS NOT NULL GROUP BY 1")
    for f in (h, t): f["d"] = pd.to_datetime(f["d"])
    return h, t, p, pos

def prep(h, t, p, pos):
    """One row per appearance with every target; one row per team game with its opponent. Nothing as-of is computed here."""
    h = h.copy(); h["fg2a"] = h.fga - h.fg3a; h["fg2m"] = h.fgm - h.fg3m
    have = set(p.gid.unique())
    for nm, ps in PERS.items():
        if ps is None: continue
        g = p[p.period.isin(ps)].groupby(["pid", "gid"])[PSTAT].sum()
        g.columns = [f"{s}_{nm}" for s in PSTAT]; h = h.merge(g.reset_index(), on=["pid", "gid"], how="left")
    ok = h.gid.isin(have)
    for s in PER:
        if not s.endswith("_h2"): h[s] = np.where(ok, h[s].fillna(0), np.nan)
    for s in PSTAT: h[s + "_h2"] = (h[s] - h[s + "_h1"]).clip(lower=0)
    h["posg"] = h.pid.map(dict(zip(pos.pid, pos.pos.str[0]))).fillna("F")
    t = t.copy(); t["home"] = t.matchup.str.contains("vs").astype(int)
    o = t[["gid", "tid"]].rename(columns={"tid": "opp"}); t = t.merge(o, on="gid"); t = t[t.tid != t.opp]
    t["poss"] = t.fga + .44 * t.fta - t.oreb + t.tov
    t["poss"] = t.groupby("gid").poss.transform("mean")
    h = h.merge(t[["gid", "tid", "opp", "home"]], on=["gid", "tid"], how="inner")
    for cn, w in COMBO.items(): h[cn] = sum(h[k] * v for k, v in w.items())
    return h.sort_values(["pid", "d"]).reset_index(drop=True), t.sort_values(["tid", "d"]).reset_index(drop=True)

def universe(h, t):
    """AS-OF candidates: the player's latest appearance BEFORE the date was for this team, within the team's last 20 games.
    Every candidate is kept whether or not he then played. Players in the box who fail the rule are appended with uni=0."""
    ti = {k: g for k, g in t.groupby("tid")}
    out = []
    idx = {tid: dict(zip(g.gid, range(len(g)))) for tid, g in ti.items()}
    nd = h.groupby("pid").d.shift(-1)
    G = {tid: (g.gid.values, g.d.values, g.opp.values, g.home.values, g.season.values) for tid, g in ti.items()}
    for pid, tid, gid, nxt in zip(h.pid.values, h.tid.values, h.gid.values, nd.values):
        gi, dd, op, hm, sn = G[tid]; i = idx[tid].get(gid)
        if i is None: continue
        for j in range(i + 1, min(i + 21, len(gi))):
            if not np.isnat(nxt) and dd[j] > nxt: break
            out.append((pid, tid, gi[j], dd[j], op[j], hm[j], sn[j]))
    u = pd.DataFrame(out, columns=["pid", "tid", "gid", "d", "opp", "home", "season"]); u["uni"] = 1
    b = h[["pid", "tid", "gid", "d", "opp", "home", "season"]].merge(u[["pid", "gid", "uni"]], on=["pid", "gid"], how="left")
    b = b[b.uni.isna()].assign(uni=0)
    return pd.concat([u, b], ignore_index=True)


# ------------------------------------------------------------------ features (hist strictly before each row's date)
def ew_player(h, cols, hls, by_game=False):
    """decayed sums after each appearance: S[n,hl,stat], W[n,hl,stat] (weight = minutes, or games). NaN stats add no weight."""
    X = h[cols].values.astype(float); ok = ~np.isnan(X); X0 = np.where(ok, X, 0.)
    w = np.ones(len(h)) if by_game else h["min"].values.astype(float)
    dec = 0.5 ** (1 / hls)[:, None]; pid = h.pid.values; sea = h.season.values
    S = np.zeros((len(h), len(hls), len(cols)), np.float32); W = np.zeros_like(S)
    s = np.zeros((len(hls), len(cols))); v = np.zeros_like(s)
    for i in range(len(h)):
        if i == 0 or pid[i] != pid[i - 1]: s[:] = 0; v[:] = 0
        elif sea[i] != sea[i - 1]: s *= .5; v *= .5
        s *= dec; v *= dec
        s += X0[i]; v += ok[i] * w[i]
        S[i] = s; W[i] = v
    return S, W

def lookup(keys_p, keys_d, rp, rd):
    """index of the last history row of the same entity with date STRICTLY before the row's date, else -1"""
    k = keys_p.astype(np.int64) * 100000 + keys_d; r = rp.astype(np.int64) * 100000 + rd
    i = np.searchsorted(k, r, side="left") - 1
    return np.where((i >= 0) & (keys_p[np.maximum(i, 0)] == rp), i, -1)

def dn(x): return ((pd.to_datetime(pd.Series(x)).values - np.datetime64("2020-01-01")) / np.timedelta64(1, "D")).astype(np.int64)

def features(h, t, rows, rate_cfg):
    """h, t: completed games. rows: identities only (pid, tid, gid, d, opp, home, season). Every value is as of before row.d."""
    h = h.sort_values(["pid", "d"]).reset_index(drop=True); t = t.sort_values(["tid", "d"]).reset_index(drop=True)
    hd = dn(h.d); td = dn(t.d); n = len(h)
    S, W = ew_player(h, ALLS, HL)
    gc = ["min", "starter"] + ALLS + list(COMBO)
    h2 = h.copy(); h2["starter"] = h2.starter.fillna(0)
    Sg, Wg = ew_player(h2, gc, np.array([3., 5., 10., 20.]), by_game=True)
    sq = h2[gc] ** 2; sq["pid"] = h2.pid; sq["season"] = h2.season
    Q, _ = ew_player(sq, gc, np.array([20.]), by_game=True)
    # position prior: league per-minute rate by position, cumulative through the previous day
    day = pd.DataFrame(h[ALLS].fillna(0).values, columns=ALLS); day["d"] = hd; day["pos"] = h.posg.values
    for s in ALLS: day["m_" + s] = np.where(h[s].notna(), h["min"], 0)
    ds = day.groupby(["pos", "d"]).sum().sort_index(); cs = ds.groupby(level=0).cumsum().reset_index()
    pcode = {"G": 1, "F": 2, "C": 3}
    pk = cs.pos.map(pcode).fillna(2).astype(int).values
    PR = np.where(cs[["m_" + s for s in ALLS]].values > 0, cs[ALLS].values / np.maximum(cs[["m_" + s for s in ALLS]].values, 1), np.nan)
    order = np.lexsort((cs.d.values, pk)); pk, pd_, PR = pk[order], cs.d.values[order], PR[order]
    posmap = dict(zip(h.pid, h.posg))
    def prior(pids, dd):
        pc = pd.Series(pids).map(posmap).map(pcode).fillna(2).astype(int).values
        i = lookup(pk, pd_, pc, dd); r = PR[np.maximum(i, 0)].copy(); r[i < 0] = np.nan; return r, pc
    def rates(ix, pr, hli, K):
        """shrunk rate per stat for history index ix (n,), per-stat half-life index and K"""
        si = np.arange(len(ALLS)); a = S[np.maximum(ix, 0)][:, hli, si]; b = W[np.maximum(ix, 0)][:, hli, si]
        a[ix < 0] = 0; b[ix < 0] = 0; return (a + K * pr) / (b + K)
    hli = np.array([rate_cfg[s][0] for s in ALLS]); K = np.array([rate_cfg[s][1] for s in ALLS])
    # opponent factor: decayed actual / expected (expected = actual minutes x the player's own as-of rate), overall and by position
    pr_h, pc_h = prior(h.pid.values, hd); ixh = lookup(h.pid.values, hd, h.pid.values, hd)
    E = rates(ixh, pr_h, hli, K) * h["min"].values[:, None]; A = h[ALLS].values.astype(float)
    bad = np.isnan(E) | np.isnan(A); E = np.where(bad, 0, E); A = np.where(bad, 0, A)
    def team_state(mask):
        g = pd.DataFrame(np.hstack([A[mask], E[mask]])); g["opp"] = h.opp.values[mask]; g["d"] = hd[mask]
        g = g.groupby(["opp", "d"]).sum().sort_index(); k = g.index.get_level_values(0).values; dd = g.index.get_level_values(1).values
        V = g.values; out = np.zeros_like(V); s = np.zeros(V.shape[1]); dec = .5 ** (1 / 25)
        for i in range(len(V)):
            if i == 0 or k[i] != k[i - 1]: s = np.zeros(V.shape[1])
            s = s * dec + V[i]; out[i] = s
        return k, dd, out
    m = len(ALLS); TS = {0: team_state(np.ones(n, bool))}
    for pc in (1, 2, 3): TS[pc] = team_state(pc_h == pc)
    # expected stat per team game, for shrinkage units
    e0 = hd < dn(["2023-12-01"])[0]   # fixed early window, so the constant can never contain later games
    gE = np.maximum(np.nansum(E[e0], 0) / max(len(set(zip(h.opp.values[e0], hd[e0]))), 1), .05)
    def oppf(opp, dd, pc=None):
        res = np.ones((len(opp), m))
        for c in ([0] if pc is None else [1, 2, 3]):
            k, d2, o = TS[c]; sel = np.ones(len(opp), bool) if c == 0 else pc == c
            if not sel.any() or not len(k): continue
            i = lookup(k, d2, opp[sel], dd[sel]); a = o[np.maximum(i, 0), :m].copy(); e = o[np.maximum(i, 0), m:].copy(); a[i < 0] = 0; e[i < 0] = 0
            kk = gE * (8 if c == 0 else 6); res[sel] = (a + kk) / (e + kk + 1e-9)
        return res
    # team states: net margin and pace, decayed, after each team game
    tv = np.zeros((len(t), 3)); s = np.zeros(3); dec = .5 ** (1 / 15); tid = t.tid.values
    for i in range(len(t)):
        if i == 0 or tid[i] != tid[i - 1]: s = np.zeros(3)
        elif t.season.values[i] != t.season.values[i - 1]: s *= .4
        s = s * dec + np.array([t.pm.values[i], t.poss.values[i], 1.]); tv[i] = s
    lgp = float(t.poss.mean()) if len(t) < 50 else 99.0   # constant, only centres the shrink
    def tstate(x, dd):
        i = lookup(tid, td, x, dd); v = tv[np.maximum(i, 0)].copy(); v[i < 0] = 0
        return v[:, 0] / (v[:, 2] + 5), (v[:, 1] + 5 * lgp) / (v[:, 2] + 5), i
    # regular minutes missing from the team's latest game (as-of: last completed game only)
    m10 = Sg[:, 2, 0] / np.maximum(Wg[:, 2, 0], 1e-9); tgi = {k: i for i, k in enumerate(zip(t.tid.values, t.gid.values))}
    hti = np.array([tgi[k] for k in zip(h.tid.values, h.gid.values)]); byg = {}
    for i, k in enumerate(hti): byg.setdefault(k, []).append(i)
    vac = np.zeros(len(t))
    pv = h.pid.values
    for k in range(len(t)):
        here = {pv[i] for i in byg.get(k, [])}; seen = {}
        for j in range(max(0, k - 5), k):
            if tid[j] == tid[k]:
                for i in byg.get(j, []): seen[pv[i]] = m10[i]
        vac[k] = sum(v for p_, v in seen.items() if p_ not in here)
    # absence history
    gap = np.zeros(n); since = np.zeros(n); sgn = np.zeros(n)
    for i in range(n):
        same = i > 0 and pv[i] == pv[i - 1]
        if same and h.season.values[i] == h.season.values[i - 1]:
            sgn[i] = sgn[i - 1] + 1
            gap[i] = hti[i] - hti[i - 1] - 1 if h.tid.values[i] == h.tid.values[i - 1] else 0
            since[i] = 0 if gap[i] >= 3 else since[i - 1] + 1
        else: since[i] = 50 if not same else 20
    career = h.groupby("pid").cumcount().values
    # ---- rows
    r = rows.reset_index(drop=True); rd = dn(r.d); ix = lookup(pv, hd, r.pid.values, rd); no = ix < 0; J = np.maximum(ix, 0)
    pr, pc = prior(r.pid.values, rd); F = {}
    def put(k, v): v = np.asarray(v, float).copy(); v[no] = np.nan; F[k] = v
    for a, nm in enumerate(("3", "5", "10", "20")): put("min_ew" + nm, Sg[J, a, 0] / np.maximum(Wg[J, a, 0], 1e-9))
    put("min_l1", h["min"].values[J]); put("min_sd", np.sqrt(np.maximum(Q[J, 0, 0] / Wg[J, 3, 0] - (Sg[J, 3, 0] / Wg[J, 3, 0]) ** 2, 0)))
    put("st_l1", h2.starter.values[J]); put("st_ew5", Sg[J, 1, 1] / Wg[J, 1, 1]); put("st_ew20", Sg[J, 3, 1] / Wg[J, 3, 1])
    put("rest", np.minimum(rd - hd[J], 40)); put("career", np.minimum(career[J], 200)); put("since_gap", np.minimum(since[J], 30))
    put("last_gap", np.minimum(gap[J], 30)); same_s = h.season.values[J] == r.season.values
    put("sgames", np.where(same_s, sgn[J] + 1, 0)); put("newteam", (h.tid.values[J] != r.tid.values).astype(float))
    tm, tp, ti = tstate(r.tid.values, rd); om, op, _ = tstate(r.opp.values, rd)
    F["team_net"] = tm; F["opp_net"] = om; F["mis"] = np.abs(tm - om); F["edge"] = tm - om; F["pace_t"] = tp; F["pace_o"] = op
    F["b2b"] = ((ti >= 0) & (rd - td[np.maximum(ti, 0)] == 1)).astype(float); F["home"] = r.home.values.astype(float); F["posc"] = pc.astype(float)
    missed = np.where((ti >= 0) & ~no & (h.tid.values[J] == r.tid.values), ti - hti[J], np.nan); F["missed"] = np.minimum(missed, 30)
    F["last_vac"] = np.where(ti >= 0, vac[np.maximum(ti, 0)], np.nan)
    F["month"] = pd.to_datetime(r.d).dt.month.values.astype(float); F["post"] = np.isin(r.gid.values // 10000000, [4, 5]).astype(float)
    R = {}
    si = np.arange(m)
    for a, hl in enumerate(HL):
        x = S[J, a] / np.maximum(W[J, a], 1e-9); x[W[J, a] <= 0] = np.nan; x[no] = np.nan; R[int(hl)] = x * 36
    rs = rates(ix, pr, hli, K); rs = np.where(np.isnan(rs), pr, rs)
    of = oppf(r.opp.values, rd); ofp = oppf(r.opp.values, rd, pc)
    vr = {}; mg = {}
    for j, c in enumerate(gc):
        mu = Sg[J, 3, j] / np.maximum(Wg[J, 3, j], 1e-9); v = Q[J, 0, j] / np.maximum(Wg[J, 3, j], 1e-9) - mu ** 2
        x = np.maximum(v, 0) / np.maximum(mu, .2); x[no] = np.nan; vr[c] = x
        y = Sg[J, 0, j] / np.maximum(Wg[J, 0, j], 1e-9); y = y.astype(float); y[no] = np.nan; mg[c] = y
    return dict(F=pd.DataFrame(F).astype(np.float32), R=R, rs=rs, of=of, ofp=ofp, vr=vr, mg=mg, ix=ix, S=S, W=W, pr=pr)

MINF = ["min_ew3", "min_ew5", "min_ew10", "min_ew20", "min_l1", "min_sd", "st_l1", "st_ew5", "st_ew20", "rest", "career", "since_gap", "last_gap", "sgames",
        "newteam", "team_net", "opp_net", "mis", "edge", "b2b", "home", "posc", "missed", "last_vac", "month", "post", "pace_t", "pace_o"]
CTX = ["min_ew5", "min_ew20", "min_sd", "st_l1", "st_ew20", "rest", "career", "since_gap", "sgames", "newteam", "team_net", "opp_net", "edge", "b2b", "home", "posc",
       "missed", "last_vac", "month", "post", "pace_t", "pace_o"]

def lgbm(X, y, params, rounds, w=None, init=None):
    p = dict(verbosity=-1, num_leaves=10, learning_rate=.03, min_data_in_leaf=400, feature_fraction=.6, bagging_fraction=.8, bagging_freq=1, lambda_l2=5., seed=7, num_threads=os.cpu_count()); p.update(params)
    return lgb.train(p, lgb.Dataset(X, y, weight=w, init_score=init, free_raw_data=True), rounds)

def dev(y, mu): mu = np.maximum(mu, 1e-3); return 2 * (np.where(y > 0, y * np.log(np.maximum(y, 1e-9) / mu), 0) - (y - mu))

def cdf(prop, mu, phi, k):
    """P(X <= k) of the raw (uncalibrated) distribution"""
    mu = np.maximum(mu, .01)
    if prop == "fantasy": return st.gamma.cdf(np.maximum(k, 1e-6), mu / phi, scale=phi)
    ph = np.maximum(phi, 1.02); return np.where(k < 0, 0., st.nbinom.cdf(np.floor(k + 1e-9), mu / (ph - 1), 1 / ph))

def pover(prop, mu, phi, line, G=None):
    """calibrated P(over | no push). G(u): PIT recalibration, (n,51) or None"""
    def g(u):
        if G is None: return u
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u)); return G[r, i] * (1 - f) + G[r, i + 1] * f
    integ = np.abs(line - np.round(line)) < 1e-6
    hi = g(cdf(prop, mu, phi, line)); lo = np.where(integ & (prop != "fantasy"), g(cdf(prop, mu, phi, line - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)


# ------------------------------------------------------------------ evaluation helpers
def auc(p, y):
    y = np.asarray(y); r = st.rankdata(p); n1 = y.sum(); n0 = len(y) - n1
    return np.nan if n1 == 0 or n0 == 0 else (r[y == 1].sum() - n1 * (n1 + 1) / 2) / (n1 * n0)
def lgt(p): p = np.clip(p, .005, .995); return np.log(p / (1 - p))
def logit_fit(X, y, it=30):
    X = np.column_stack([np.ones(len(y)), X]); b = np.zeros(X.shape[1])
    for _ in range(it):
        p = 1 / (1 + np.exp(-X @ b)); H = (X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(len(b)); s = np.linalg.solve(H, X.T @ (y - p)); b += s
        if np.abs(s).max() < 1e-8: break
    return b, np.sqrt(np.diag(np.linalg.inv(H)))
def ll(p, y): p = np.clip(p, .005, .995); return -(y * np.log(p) + (1 - y) * np.log(1 - p))
def dayse(x, d):
    g = pd.DataFrame({"x": x, "d": d}); g["x"] -= g.x.mean(); s = g.groupby("d").x.sum(); return float(np.sqrt((s ** 2).sum()) / len(g))
def show(name, df, n=400):
    print(f"\n### {name}"); print(df.head(n).to_csv(index=False, sep="|", float_format="%.4g").rstrip(), flush=True); EV[name] = df
EV = {}


def main():
    c = conn(); h, t, p, pos = load(c); log("loaded", len(h), len(t), len(p), len(pos))
    h, t = prep(h, t, p, pos); rows = universe(h, t)
    log("appearances", len(h), "team games", len(t), "rows", len(rows), "as-of", int(rows.uni.sum()))
    cfg0 = {s: (2, 150.) for s in ALLS}
    # --- half-life / shrinkage choice, on games before 2025-10-01 only (never 2025-26 or 2026-27)
    F0 = features(h, t, rows, cfg0); log("features pass 1")
    y = rows.merge(h[["pid", "gid", "min", "starter"] + PROPS], on=["pid", "gid"], how="left"); played = y["min"].notna().values
    D = pd.to_datetime(rows.d); sel = played & (D >= "2023-12-01").values & (D < "2025-10-01").values & (F0["ix"] >= 0)
    mhat = F0["F"].min_ew10.values; J = F0["ix"][sel]; cfg = {}; out = []
    for j, s in enumerate(ALLS):
        ys = y[s].values[sel]; g = ~np.isnan(ys); best = None; rr = {}
        for a in range(len(HL)):
            for K in KS:
                mu = (F0["S"][J, a, j] + K * F0["pr"][sel, j]) / (F0["W"][J, a, j] + K) * mhat[sel]; v = dev(ys[g], mu[g]).mean(); rr[(a, K)] = v
                if best is None or v < best[0]: best = (v, a, K)
        cfg[s] = (best[1], best[2]); out.append((s, HL[best[1]], best[2], best[0], *[min(rr[(a, K)] for K in KS) for a in range(len(HL))]))
    show("rate_halflife_choice (tuned < 2025-10-01)", pd.DataFrame(out, columns=["stat", "hl", "K_min", "dev"] + [f"dev_hl{int(x)}" for x in HL]))
    FX = features(h, t, rows, cfg); del F0; log("features pass 2")
    if os.environ.get("LEAK", "1") == "1": leak(h, t, rows, cfg, FX)
    F = FX["F"]; ym = D.dt.to_period("M"); N = len(rows)
    if STAGE == "sample": folds = [pd.Period(x, "M") for x in ("2025-10", "2025-11", "2025-12", "2026-01")]
    else: folds = [m for m in sorted(ym.unique()) if m >= pd.Period("2023-12", "M")]
    # --- minutes
    mp = np.where(np.isnan(F.min_ew10), 12., F.min_ew10).astype(float); mp0 = mp.copy(); isoof = np.zeros(N, bool); mp1 = mp.copy(); ymin = y["min"].values
    age = lambda f0: .5 ** (((f0 - D).dt.days.values) / 500.)
    XM = F[MINF].values
    for f in folds:
        f0 = f.start_time; tr = played & (D < f0).values; te = (ym == f).values; w = age(f0)[tr]
        mp[te] = np.clip(lgbm(XM[tr], ymin[tr], {"objective": "regression"}, 250, w).predict(XM[te]), 1, 42)
        mp1[te] = np.clip(lgbm(XM[tr], ymin[tr], {"objective": "l1"}, 250, w).predict(XM[te]), 1, 42); isoof |= te
    log("minutes done")
    hh = h.copy(); g = hh.groupby("pid")["min"]; hh["l5"] = g.transform(lambda x: x.shift(1).rolling(5, 1).mean()); hh["l10"] = g.transform(lambda x: x.shift(1).rolling(10, 1).mean())
    mm = rows[["pid", "gid", "season", "uni"]].copy(); mm["y"] = ymin; mm["new_l2"] = mp; mm["new_l1"] = mp1; mm["ew10"] = mp0; mm["m"] = ym.astype(str)
    mm = mm.merge(hh[["pid", "gid", "l5", "l10"]], on=["pid", "gid"], how="left"); mm = mm[isoof & played]; mm = mm[mm.l5.notna()]
    o = []
    for (nm, z) in [("all", mm), ("l10>=15", mm[mm.l10 >= 15])]:
        for s, g in z.groupby("season"): o.append((nm, s, len(g), *[np.abs(g.y - g[k]).mean() for k in ("new_l2", "new_l1", "l5", "l10", "ew10")], (g.new_l2 - g.y).mean()))
    show("minutes_mae", pd.DataFrame(o, columns=["set", "season", "n", "new_l2", "new_l1", "last5", "last10", "ew10", "bias_l2"]))
    # --- rate models: Poisson GBM on top of offset log(expected minutes x shrunk rate x opponent factor)
    si = {s: j for j, s in enumerate(ALLS)}; MU = {}; MU0 = {}
    allr = np.column_stack([FX["R"][20][:, si[s]] for s in BASE]); C = F[CTX].values
    for s in ALLS:
        j = si[s]; ofc = .5 * FX["of"][:, j] + .5 * FX["ofp"][:, j]; mu0 = np.maximum(mp * FX["rs"][:, j] * ofc, .01); MU0[s] = mu0.copy(); mu = mu0.copy(); ys = y[s].values
        X = np.column_stack([np.log(mu0), mp, FX["rs"][:, j] * 36, FX["of"][:, j], FX["ofp"][:, j], *[FX["R"][int(x)][:, j] for x in HL], FX["mg"][s], FX["vr"][s], allr, C]).astype(np.float32); X[~np.isfinite(X)] = np.nan
        for f in folds:
            f0 = f.start_time; tr = played & (D < f0).values & ~np.isnan(ys) & np.isfinite(mu0); te = (ym == f).values & np.isfinite(mu0)
            b = lgbm(X[tr], ys[tr], {"objective": "poisson"}, 150, age(f0)[tr], np.log(mu0[tr])); mu[te] = mu0[te] * np.exp(b.predict(X[te], raw_score=True))
        MU[s] = mu
    log("rates done")
    # GBM vs formula vs average, decided on 2024-25 only
    o = []; W = {}
    for s in ALLS:
        ys = y[s].values; base = isoof & played & ~np.isnan(ys) & np.isfinite(MU0[s]); r = [s]
        for sea in ("2024-25", "2025-26", "2026-27"):
            g = base & (rows.season == sea).values & (mp >= 12)
            for v in (MU0[s], MU[s], .5 * MU0[s] + .5 * MU[s]): r.append(dev(ys[g], v[g]).mean() if g.any() else np.nan)
        W[s] = 1. if np.isnan(r[1]) or r[2] <= r[3] else .5
        if not np.isnan(r[1]) and r[1] < min(r[2], r[3]): W[s] = 0.
        o.append(r + [W[s]])
        MU[s] = W[s] * MU[s] + (1 - W[s]) * MU0[s]
    show("rate_model_deviance (mp>=12)", pd.DataFrame(o, columns=["stat"] + [f"{a}_{b}" for b in ("2425", "2526", "2627") for a in ("formula", "gbm", "avg")] + ["w_gbm"]))
    for cn, w in COMBO.items(): MU[cn] = np.maximum(sum(MU[k] * v for k, v in w.items()), .05)
    PHI, GID, CG, CAL = dist(y, MU, mp, F, FX, played, isoof, folds, ym, D); log("dispersion + calibration done", len(CAL))
    LAY = {"new": (mp, MU, PHI, GID, CG)}
    a_ = absence(c, rows, D, y, played, isoof, folds, ym, F, FX, h, mp, MU, age)
    LAY["abs"] = (*a_, *dist(y, a_[1], a_[0], F, FX, played, isoof, folds, ym, D)[:3]); log("absence layer done")
    mm["abs"] = a_[0][mm.index.values]; mm["d"] = D.values[mm.index.values]
    if STAGE == "all": save(c, rows, D, isoof, LAY, CAL)   # projections are stored before any leg is read
    try: grade(c, h, rows, y, D, played, isoof, LAY, mm)
    finally:
        if STAGE == "all": save_eval(c)
    log("DONE")


def absence(c, rows, D, y, played, isoof, folds, ym, F, FX, h, mp, MU, age):
    """OPTIONAL daily layer (kept apart from the baseline): minutes and full-game rates re-fitted with teammates listed Out/Doubtful in the last
    injury report taken at or before the slate's board time (x2_signals_player.inj_status_w). A missing status counts as available."""
    s = q(c, "SELECT game_date d, player_id::bigint pid, inj_status_w s FROM nba_research.x2_signals_player WHERE inj_status_w IS NOT NULL"); s["d"] = pd.to_datetime(s.d)
    z = rows[["pid", "tid", "gid", "d", "uni"]].merge(s.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    out = z.s.isin(["Out", "Doubtful"]).values; N = len(rows); has = (D >= "2024-10-01").values; pc = F.posc.values
    m10 = np.nan_to_num(F.min_ew10.values.astype(float)); miss = np.nan_to_num(F.missed.values.astype(float), nan=0.); uni = rows.uni.values == 1
    si = {a: j for j, a in enumerate(ALLS)}; val = lambda k: FX["rs"][:, si[k]] * m10
    G = rows.gid.values.astype(np.int64) * 100 + rows.tid.values % 100; code = pd.factorize(G)[0]; ng = code.max() + 1
    def tot(v, mask, same=False):   # team total of v over masked candidates, excluding the player himself
        v = np.where(mask & uni, np.nan_to_num(v), 0.)
        if not same: return np.bincount(code, v, ng)[code] - v
        k = code * 4 + pc.astype(int); return np.bincount(k, v, ng * 4)[k] - v
    new = out & (miss < 1); old = out & (miss >= 1) & (miss < 10); ret = ~out & (miss >= 1) & (miss < 10); act = ~out & (miss < 10); wt = np.maximum(0, 1 - .15 * miss)
    X = [tot(m10, new), tot(m10, new, True), tot(m10, old), tot(m10, ret), tot(m10, ret, True), tot(mp * wt, act) + mp, tot(mp * wt, act, True)] + [tot(val(k), new) for k in ("fga", "ast", "reb", "fta")] + [tot(val("fga"), old), tot(val("ast"), old)]
    q_ = z.s.isin(["Questionable"]).values.astype(float); AX = np.column_stack(X + [q_, miss]); AX[~has] = np.nan
    ymin = y["min"].values; mb = mp.copy(); XM = np.column_stack([mp, F[MINF].values, AX]); MB = {k: v.copy() for k, v in MU.items()}
    for f in folds:
        f0 = f.start_time; te = (ym == f).values; tr = played & isoof & has & (D < f0).values
        if te.any() and tr.sum() > 1500: mb[te] = np.clip(mp[te] + lgbm(XM[tr], ymin[tr] - mp[tr], {"objective": "regression"}, 200, age(f0)[tr]).predict(XM[te]), 1, 43)
    rat = mb / mp; full = {}
    for k in BASE:
        base = np.maximum(MU[k] * rat, .01); mu = base.copy(); ys = y[k].values; XR = np.column_stack([np.log(base), mb, rat, pc, FX["rs"][:, si[k]] * 36, FX["R"][20][:, [si[a] for a in ("fga", "ast", "reb", "fta")]], AX])
        for f in folds:
            f0 = f.start_time; te = (ym == f).values & np.isfinite(base); tr = played & isoof & has & (D < f0).values & np.isfinite(base) & ~np.isnan(ys)
            if te.any() and tr.sum() > 1500: mu[te] = base[te] * np.exp(lgbm(XR[tr], ys[tr], {"objective": "poisson"}, 80, age(f0)[tr], np.log(base[tr])).predict(XR[te], raw_score=True))
        MB[k] = mu; full[k] = mu / np.maximum(MU[k], 1e-6)
    for k in PER: MB[k] = MU[k] * full[k.split("_")[0]]
    for cn, w in COMBO.items(): MB[cn] = np.maximum(sum(MB[k] * v for k, v in w.items()), .05)
    return mb, MB


def dist(y, MU, mp, F, FX, played, isoof, folds, ym, D):
    """dispersion + PIT calibration, from earlier folds' out-of-fold predictions only"""
    PHI = {}; CAL = []; GID = {}; N = len(D)
    for s in PROPS:
        ys = y[s].values; mu = MU[s]; phi = np.full(N, np.nan); gi = np.full(N, -1); r2 = (ys - mu) ** 2 / np.maximum(mu, .05); lab = isoof & played & ~np.isnan(ys) & np.isfinite(mu)
        X = np.column_stack([np.log(np.maximum(mu, .01)), mp, mu / np.maximum(mp, 1), FX["vr"][s], F[["min_sd", "min_ew20", "st_ew20", "career", "since_gap", "missed", "posc", "mis", "newteam"]].values]).astype(np.float32)
        seen = np.zeros(N, bool); rng = np.random.default_rng(1)
        for f in folds:
            te = (ym == f).values; tr = lab & seen
            if tr.sum() < 1500: seen |= te; phi[te] = 1.5 if s not in ("pts", "fantasy") else 3.; continue
            cap = np.quantile(r2[tr], .999); lo = 1.02 if s != "fantasy" else .3
            b = lgbm(X[tr], np.minimum(r2[tr], cap) + 1e-3, {"objective": "gamma", "num_leaves": 7, "min_data_in_leaf": 400}, 80); phi[te] = np.clip(b.predict(X[te]), lo, 25)
            ok = tr & np.isfinite(phi) & (mp >= 8) & ~(D < f.start_time - pd.Timedelta(days=800)).values
            ok2 = ok
            if ok2.sum() >= 1500 and np.unique(ym[ok2]).size >= 2:
                a = ys[ok2]; hi = cdf(s, mu[ok2], phi[ok2], a); lw = hi if s == "fantasy" else cdf(s, mu[ok2], phi[ok2], a - 1); u = lw + rng.random(len(a)) * (hi - lw)
                cuts = np.quantile(mu[ok2], [.25, .5, .75, .9]); bb = np.searchsorted(cuts, mu[ok2])
                for k in range(5):
                    uu = np.sort(u[bb == k]); G = (np.searchsorted(uu, UG, "right") + 150 * UG) / (len(uu) + 150); G[0] = 0; G[-1] = 1
                    CAL.append((PCODE[s], str(f), k, float(cuts[k - 1]) if k else 0., len(uu), G.round(4).tolist()))
                gi[te] = len(CAL) - 5 + np.searchsorted(cuts, mu[te])
            seen |= te
        PHI[s] = phi; GID[s] = gi
    return PHI, GID, np.array([x[5] for x in CAL] + [UG.tolist()]), CAL


def leak(h, t, rows, cfg, FX):
    """Truncation invariance: rebuild the features of day d with every game on or after d removed. Any difference = a look-ahead."""
    o = []
    for d in ("2024-11-15", "2025-03-05", "2026-01-15", "2026-04-20", "2026-12-04"):
        dd = pd.Timestamp(d); m = (rows.d == dd).values
        if not m.any(): continue
        X = features(h[h.d < dd], t[t.d < dd], rows[m], cfg); bad = 0; tot = 0
        prs = [(FX["F"].values[m], X["F"].values), (FX["rs"][m], X["rs"]), (FX["of"][m], X["of"]), (FX["ofp"][m], X["ofp"])] + [(FX["R"][k][m], X["R"][k]) for k in X["R"]] + [(FX["vr"][k][m], X["vr"][k]) for k in X["vr"]] + [(FX["mg"][k][m], X["mg"][k]) for k in X["mg"]]
        lst = []
        for n_, (a, b) in enumerate(prs):
            e = ~(np.isclose(a.astype(float), b.astype(float), rtol=1e-3, atol=1e-3, equal_nan=True)); bad += int(e.sum()); tot += e.size
            if e.any(): lst.append((n_, int(e.sum()), float(np.nanmax(np.abs(a.astype(float) - b.astype(float))))))
        o.append((d, int(m.sum()), tot, bad, str(lst[:6])))
    show("leak_truncation_invariance", pd.DataFrame(o, columns=["date", "rows", "values", "different", "where"]))


def legs(c, a, b):
    L = []
    for m in pd.period_range(a, b, freq="M"):
        L.append(q(c, f"""SELECT game_date d, app, season, player_id pid, prop, line, side, line_type lt, is_alt, won, stat_actual sa, p_mkt FROM nba_research.x2_legs
            WHERE app IN ('prizepicks','underdog','sleeper','betr','pick6','fliff') AND game_date>='{m.start_time.date()}' AND game_date<='{m.end_time.date()}'
              AND won IS NOT NULL AND player_id IS NOT NULL AND playable AND line_type<>'promo' AND (app IN ('prizepicks','underdog') OR NOT is_alt)"""))
    L = pd.concat([x for x in L if len(x)], ignore_index=True)   # an empty summer month would turn numeric columns into object
    for k in ("line", "won", "sa", "p_mkt", "pid"): L[k] = pd.to_numeric(L[k])
    L["prop0"] = L["prop"]; L["prop"] = L["prop"].map(LEG2); L = L[L["prop"].notna()]; L["d"] = pd.to_datetime(L.d); return L

def oldhp(c, a, b):
    L = []
    for m in pd.period_range(a, b, freq="M"):
        L.append(q(c, f"SELECT game_date d, player_id::bigint pid, prop, line::real line, baseline_hp::real old FROM nba_score.final_hp WHERE game_date>='{m.start_time.date()}' AND game_date<='{m.end_time.date()}' AND side='Over' AND player_id ~ '^[0-9]+$' AND baseline_hp IS NOT NULL"))
        log("final_hp", m, len(L[-1]))
    x = pd.concat([z for z in L if len(z)], ignore_index=True); x["line"] = pd.to_numeric(x.line); x["old"] = pd.to_numeric(x.old); x["prop"] = x["prop"].map(lambda s: LEG2.get(s, OLD2.get(s))); x = x[x["prop"].notna()]; x["d"] = pd.to_datetime(x.d); return x.drop_duplicates(["d", "pid", "prop", "line"])


def grade(c, h, rows, y, D, played, isoof, LAY, mm):
    mp, MU, PHI, GID, CG = LAY["new"]
    a, b = ("2026-01", "2026-01") if STAGE == "sample" else ("2024-10", "2026-12")
    L = legs(c, a, b); log("legs", len(L))
    if STAGE == "sample": L = L[(L.d >= "2026-01-05") & (L.d <= "2026-01-25")]
    O = oldhp(c, a, b); L = L.merge(O, on=["d", "pid", "prop", "line"], how="left")
    P = q(c, f"SELECT DISTINCT ON (game_date, player_id, prop) game_date d, replace(player_id,'nba_','') pid, prop, anchor, (proj_min*rate36/36)::real oproj, proj_min::real omin FROM nba_score.baseline_history_h WHERE game_date>='{a}-01' ORDER BY game_date, player_id, prop")
    P["pid"] = pd.to_numeric(P.pid, errors="coerce"); P["prop"] = P["prop"].map(lambda s: LEG2.get(s, OLD2.get(s))); P["d"] = pd.to_datetime(P.d); P = P.dropna(subset=["pid", "prop"]).drop_duplicates(["d", "pid", "prop"]); P["pid"] = P.pid.astype(int)
    z = mm.merge(P[P.omin.notna()].groupby(["d", "pid"]).omin.first().reset_index(), on=["d", "pid"]); o = []
    for nm, k in (("all with old proj_min", z.y > 0), ("role-up l5-l10>=4", z.l5 - z.l10 >= 4), ("role-down l10-l5>=4", z.l10 - z.l5 >= 4)):
        for sea, g in z[k].groupby("season"): o.append((nm, sea, len(g), *[np.abs(g.y - g[x]).mean() for x in ("new_l2", "new_l1", "abs", "omin", "l5", "l10")], *[(g[x] - g.y).mean() for x in ("new_l2", "abs", "omin", "l5")]))
    show("minutes_mae vs old baseline", pd.DataFrame(o, columns=["set", "season", "n", "new_l2", "new_l1", "abs_layer", "old_proj", "last5", "last10", "bias_new", "bias_abs", "bias_old", "bias_last5"]))
    L = L.merge(P, on=["d", "pid", "prop"], how="left"); log("old baseline merged; share of regular PP legs with old hp", round(float(L[(L.app == "prizepicks") & ~L.is_alt.isin([True, "t"])].old.notna().mean()), 3))
    L["is_alt"] = L.is_alt.isin([True, "t"])
    # attach the new baseline (played rows: a graded leg implies the player played)
    oo = np.argsort(~played, kind="stable")   # the played row first when a just-traded player has a second candidate row
    key = pd.Series(oo, index=pd.MultiIndex.from_arrays([D.values[oo], rows.pid.values[oo]])); key = key[~key.index.duplicated()]
    L["ri"] = key.reindex(pd.MultiIndex.from_arrays([L.d.values, L.pid.values])).values; miss = L.ri.isna().mean(); L = L[L.ri.notna()].reset_index(drop=True); L["ri"] = L.ri.astype(int); L = L[isoof[L.ri]].reset_index(drop=True)
    L["over"] = np.where(L.side == "O", L.won, 1 - L.won); L["new"] = np.nan; L["mu"] = np.nan; L["med"] = np.nan; L["sd"] = np.nan; L["raw"] = np.nan
    for s, g in L.groupby("prop"):
        r = g.ri.values; mu, ph, gi = MU[s][r], PHI[s][r], GID[s][r]; G = CG[gi]; L.loc[g.index, "new"] = pover(s, mu, ph, g.line.values, G); L.loc[g.index, "raw"] = pover(s, mu, ph, g.line.values)
        L.loc[g.index, "mu"] = mu; L.loc[g.index, "sd"] = np.sqrt(mu * ph)
        # calibrated median: smallest k with P(X<=k)>=.5, by vectorised bisection on the grid of integers (fantasy: 0.5 steps)
        u = pd.DataFrame({"r": r, "i": g.index}).drop_duplicates("r"); step = .5 if s == "fantasy" else 1.; m2 = np.floor(MU[s][u.r.values] * .4 / step) * step; md = np.full(len(u), np.nan)
        for _ in range(140):
            f = 1 - pover(s, MU[s][u.r.values], PHI[s][u.r.values], m2 + (.5 if s != "fantasy" else 0), CG[GID[s][u.r.values]]); hit = np.isnan(md) & (f >= .5); md[hit] = m2[hit]
            if not np.isnan(md).any(): break
            m2 = m2 + step
        L.loc[g.index, "med"] = pd.Series(md, index=u.r.values).reindex(r).values
    L["abs"] = np.nan; L["mu_abs"] = np.nan; _, MB, PB, GB, CB = LAY["abs"]
    for s, g in L.groupby("prop"): r = g.ri.values; L.loc[g.index, "abs"] = pover(s, MB[s][r], PB[s][r], g.line.values, CB[GB[s][r]]); L.loc[g.index, "mu_abs"] = MB[s][r]
    L = L[L.new.notna()]; log("legs scored", len(L), "unmatched share", round(float(miss), 4)); L["pu"] = np.where(L.side == "O", L.p_mkt, 1 - L.p_mkt)
    # join check: x2_legs.stat_actual must equal the box value this script trains on
    o = []
    for s, g in L.groupby("prop"):
        z = np.abs(y[s].values[g.ri.values] - g.sa.values); o.append((s, len(g), float(np.isnan(z).mean()), float(np.nanmean(z > .06)) if np.isfinite(z).any() else np.nan))
    show("join_check stat_actual vs box", pd.DataFrame(o, columns=["prop", "legs", "box_missing", "mismatch"]))
    reg = L[~L.is_alt]; one = reg.sort_values("side").drop_duplicates(["d", "app", "pid", "prop", "line"])   # one row per line, Over orientation
    # 1. projection MAE, one row per player-prop-day (first app: PrizePicks, Underdog, others)
    pr = {"prizepicks": 0, "underdog": 1}; q1 = one.assign(k=one.app.map(pr).fillna(2)).sort_values("k").drop_duplicates(["d", "pid", "prop"])
    o = []
    for (s, sea), g in q1.groupby(["prop", "season"]):
        z = g[g.oproj.notna()]; e = lambda x, k: float(np.abs(x.sa - x[k]).mean()) if len(x) else np.nan
        zz = g[g.anchor.notna()]
        o.append((s, sea, len(g), e(g, "mu"), e(g, "med"), e(g, "line"), len(z), e(z, "mu"), e(z, "med"), e(z, "oproj"), e(z, "line"), len(zz), e(zz, "med"), e(zz, "anchor"), e(zz, "line"), float((g.mu - g.sa).mean()), float((g.line - g.sa).mean()), e(g, "mu_abs"), float((g.mu_abs - g.sa).mean())))
    show("projection_mae", pd.DataFrame(o, columns=["prop", "season", "n", "new_mean", "new_median", "line", "n_old", "new_mean_s", "new_med_s", "old_proj_s", "line_s", "n_anchor", "new_med_a", "old_anchor_a", "line_a", "bias_new", "bias_line", "abs_mean", "bias_abs"]))
    # 2. calibration / AUC / log loss
    def met(g, k):
        g = g[g[k].notna()]
        if len(g) < 60 or g.over.nunique() < 2: return (len(g),) + (np.nan,) * 4
        bb, se = logit_fit(lgt(g[k].values), g.over.values); return len(g), bb[1], se[1], auc(g[k].values, g.over.values), float(ll(g[k].values, g.over.values).mean())
    def table(z, keys, nm):
        o = []
        for kk, g in z.groupby(keys):
            kk = kk if isinstance(kk, tuple) else (kk,); both = g[g.old.notna()]; b3 = g[g.old.notna() & g.pu.notna()]
            r = [*kk, *met(g, "new")]; r += [*met(both, "old")]; r += [met(both, "new")[3], met(both, "new")[4]]; r += [met(b3, "new")[0], met(b3, "new")[3], met(b3, "old")[3], met(b3, "pu")[3], met(b3, "new")[4], met(b3, "old")[4], met(b3, "pu")[4], met(b3, "pu")[1]]; r += [*met(g, "abs")[1:], met(b3, "abs")[3], met(b3, "abs")[4]]
            o.append(r)
        show(nm, pd.DataFrame(o, columns=[*(keys if isinstance(keys, list) else [keys]), "n", "new_slope", "new_se", "new_auc", "new_ll", "n_old", "old_slope", "old_se", "old_auc", "old_ll", "new_auc_s", "new_ll_s", "n_3way", "auc3_new", "auc3_old", "auc3_mkt", "ll3_new", "ll3_old", "ll3_mkt", "mkt_slope", "abs_slope", "abs_se", "abs_auc", "abs_ll", "auc3_abs", "ll3_abs"]))
    table(one, ["app", "season"], "calib_regular by app"); table(one[one.app == "prizepicks"], ["prop", "season"], "calib_regular PP by prop"); table(one[one.app == "underdog"], ["prop", "season"], "calib_regular UD by prop")
    alt = L[L.is_alt].sort_values("side").drop_duplicates(["d", "app", "pid", "prop", "line"]); table(alt, ["app", "season"], "calib_alt by app"); al = L[L.is_alt & (L.app == "prizepicks")]
    o = []
    for (lt, sea, sd), g in al.groupby(["lt", "season", "side"]):
        pn = np.where(sd == "O", g.new, 1 - g.new); po = np.where(sd == "O", g.old, 1 - g.old); w = g.won.values; z = ~np.isnan(po); b1 = logit_fit(lgt(pn), w)[0][1]
        o.append((lt, sea, sd, len(g), w.mean(), pn.mean(), b1, auc(pn, w), ll(pn, w).mean(), int(z.sum()), w[z].mean() if z.any() else np.nan, po[z].mean() if z.any() else np.nan, auc(pn[z], w[z]), auc(po[z], w[z]), ll(pn[z], w[z]).mean(), ll(po[z], w[z]).mean()))
    show("goblin_demon PP", pd.DataFrame(o, columns=["type", "season", "side", "n", "hit", "new_p", "new_slope", "new_auc", "new_ll", "n_old", "hit_s", "old_p", "new_auc_s", "old_auc_s", "new_ll_s", "old_ll_s"]))
    # paired log-loss differences with day-clustered SE
    o = []
    for (ap, sea), g in one.groupby(["app", "season"]):
        for k in ("old", "pu"):
            z = g[g[k].notna()]
            if len(z) > 200: x = ll(z.new.values, z.over.values) - ll(z[k].values, z.over.values); o.append((ap, sea, "new-" + k, len(z), x.mean(), dayse(x, z.d.values)))
        x = ll(g["abs"].values, g.over.values) - ll(g.new.values, g.over.values); o.append((ap, sea, "abs-new", len(g), x.mean(), dayse(x, g.d.values)))
        x = ll(g.new.values, g.over.values) - np.log(2); o.append((ap, sea, "new-coinflip", len(g), x.mean(), dayse(x, g.d.values)))
        z = g[g.pu.notna()]
        if len(z) > 200: x = ll(z.pu.values, z.over.values) - np.log(2); o.append((ap, sea, "mkt-coinflip", len(z), x.mean(), dayse(x, z.d.values)))
    show("logloss_paired (negative = first better)", pd.DataFrame(o, columns=["app", "season", "diff", "n", "mean", "day_se"]))
    # probability buckets PP
    o = []
    z = one[one.app == "prizepicks"]
    for k in ("new", "abs", "old"):
        for (sea, bk), g in z[z[k].notna()].assign(bk=lambda x: pd.cut(x[k], [0, .2, .3, .4, .45, .5, .55, .6, .7, .8, 1])).groupby(["season", "bk"], observed=True): o.append((k, sea, str(bk), len(g), g[k].mean(), g.over.mean()))
    show("buckets PP regular (Over)", pd.DataFrame(o, columns=["model", "season", "bucket", "n", "pred", "hit"]))
    # does the new baseline add to the market? fit before the season, test on it
    o = []
    for ap, mk in [(a_, b_) for b_ in ("new", "abs") for a_ in ("prizepicks", "underdog", "all")]:
        z = (one if ap == "all" else one[one.app == ap]).copy(); z["new"] = z[mk]
        if ap == "all": z = z.drop_duplicates(["d", "pid", "prop", "line"])
        z = z[z.pu.notna()]
        for te in ("2025-26", "2026-27"):
            tr = z[z.season < te]; tt = z[z.season == te]
            if len(tr) < 500 or len(tt) < 200: continue
            b1, s1 = logit_fit(lgt(tr.pu.values), tr.over.values); b2, s2 = logit_fit(np.column_stack([lgt(tr.pu.values), lgt(tr.new.values)]), tr.over.values)
            sg = lambda x: 1 / (1 + np.exp(-x)); p1 = sg(b1[0] + b1[1] * lgt(tt.pu.values)); p2 = sg(b2[0] + b2[1] * lgt(tt.pu.values) + b2[2] * lgt(tt.new.values)); x = ll(p2, tt.over.values) - ll(p1, tt.over.values)
            bt, st_ = logit_fit(np.column_stack([lgt(tt.pu.values), lgt(tt.new.values)]), tt.over.values)
            o.append((ap + "+" + mk, te, len(tr), len(tt), b2[1], b2[2], s2[2], bt[2], st_[2], x.mean(), dayse(x, tt.d.values), auc(p1, tt.over.values), auc(p2, tt.over.values)))
    show("market_plus_new (train earlier seasons)", pd.DataFrame(o, columns=["app", "test", "n_tr", "n_te", "b_mkt", "b_new", "se_new", "b_new_in_test", "se_in_test", "ll_gain(neg=better)", "day_se", "auc_mkt", "auc_both"]))
    # 3. disagreement with the line
    o = []; one2 = pd.concat([one.assign(zp=one[k] - .5, app=one.app + "+" + k) for k in ("new", "abs", "old")])
    for ap in sorted(a_ for a_ in one2.app.unique() if a_.startswith(("prizepicks", "underdog"))):
        for sea, g in one2[one2.app == ap].groupby("season"):
            for lo, hi in ((0, .02), (.02, .05), (.05, .1), (.1, .15), (.15, .2), (.2, .5)):
                for sd in ("O", "U"):
                    m = (g.zp.abs() >= lo) & (g.zp.abs() < hi) & ((g.zp > 0) == (sd == "O")); k = g[m]
                    if len(k): w = k.over if sd == "O" else 1 - k.over; o.append((ap, sea, sd, f"{lo}-{hi}", len(k), w.mean(), dayse(w.values, k.d.values), (.5 + k.zp.abs()).mean()))
    show("disagreement |P-0.5| buckets, side picked by the new baseline", pd.DataFrame(o, columns=["app", "season", "side", "bucket", "n", "hit", "day_se", "pred"]))
    matrix(reg)
    # coverage
    o = []; pl = played & isoof; mn = y["min"].values
    for sea in ("2024-25", "2025-26", "2026-27"):
        s_ = (rows.season == sea).values
        for thr in (.1, 10, 20): m = s_ & pl & (mn >= thr); o.append((sea, f"played>={thr}", int(m.sum()), float((rows.uni.values[m] == 1).mean()) if m.any() else np.nan, float(((rows.uni.values[m] == 1) & (mp[m] >= 8)).mean()) if m.any() else np.nan))
        m = s_ & isoof & (rows.uni == 1).values & (mp >= 8); nd = D[m].nunique()
        if nd: o.append((sea, "as-of rows exp_min>=8 per day", int(m.sum()), m.sum() / nd, float(played[m].mean())))
    show("coverage (col4 = share in as-of universe; last block: rows/day, share that played)", pd.DataFrame(o, columns=["season", "set", "n", "x1", "x2"]))
    lg = one[one.app == "prizepicks"]; show("leg players in as-of universe", pd.DataFrame([(sea, len(g), float((rows.uni.values[g.ri.values] == 1).mean()), float(g.old.notna().mean())) for sea, g in lg.groupby("season")], columns=["season", "pp_regular_lines", "in_universe", "old_hp_present"]))


def matrix(reg):
    rng = np.random.default_rng(11); out = []; NS = 300
    for (ap, s, sd, sea), g in reg[reg.app.isin(["prizepicks", "underdog"])].groupby(["app", "prop0", "side", "season"]):
        if len(g) < 60: continue
        w = g.won.values.astype(float)
        for mdl in ("new", "abs", "old"):
            pv = g[mdl].values; pv = pv if sd == "O" else 1 - pv; ok = ~np.isnan(pv)
            if ok.sum() < 60: continue
            dd = pd.factorize(g.d.values[ok])[0]; ww = w[ok]; x = pv[ok]
            def rk(v): o = np.lexsort((v, dd)); d2 = dd[o]; st_ = np.r_[0, np.flatnonzero(np.diff(d2)) + 1]; r = np.empty(len(o), int); r[o] = np.arange(len(o)) - np.repeat(st_, np.diff(np.r_[st_, len(o)])); return r
            r = rk(-x); sims = np.zeros((NS, len(TOPN)))
            if mdl == "new":
                for i in range(NS):
                    q_ = rk(rng.random(len(ww))); cs = np.bincount(np.minimum(q_, 1000), ww, 1001).cumsum(); cn = np.bincount(np.minimum(q_, 1000), None, 1001).cumsum(); ix = np.minimum(np.array(TOPN) - 1, 1000); sims[i] = cs[ix] / cn[ix]
                P50, P95 = sims.mean(0), np.quantile(sims, .95, axis=0)
            for j, n in enumerate(TOPN): m = r < n; out.append((ap, s, sd, sea, mdl, n, int(m.sum()), int(dd.max() + 1), ww[m].mean(), x[m].mean(), P50[j], P95[j]))
    M = pd.DataFrame(out, columns=["app", "prop", "side", "season", "model", "top", "legs", "days", "hit", "pred", "plc_mean", "plc_p95"]); EV["matrix"] = M
    if not len(M): return
    pooled = M.groupby(["app", "model", "side", "season", "top"]).apply(lambda g: pd.Series({"legs": g.legs.sum(), "hit": np.average(g.hit, weights=g.legs), "plc": np.average(g.plc_mean, weights=g.legs), "pred": np.average(g.pred, weights=g.legs)})).reset_index()
    show("matrix_pooled over props", pooled)
    for mdl in ("new", "old"):
        z = M[M.model == mdl].pivot_table(index=["app", "prop", "side"], columns=["season", "top"], values="hit")
        for sea in sorted(M.season.unique()):
            if sea in z.columns.get_level_values(0): print(f"\n### matrix hit % {mdl} {sea} (top 1,2,3,5,7,10,15,20,all)"); print((z[sea] * 100).round(0).reset_index().dropna(thresh=5).to_csv(index=False, sep="|", float_format="%.0f"))
    if {"2025-26", "2026-27"} <= set(M.season):
        k = ["app", "prop", "side", "top", "model"]; a = M[M.season == "2025-26"].merge(M[M.season == "2026-27"], on=k, suffixes=("", "_h")); a = a.merge(M[M.season == "2024-25"][k + ["hit", "plc_p95", "legs"]].rename(columns={"hit": "hit_24", "plc_p95": "p95_24", "legs": "legs_24"}), on=k, how="left")
        a["both"] = (a.hit > a.plc_p95) & (a.hit_h > a.plc_p95_h); a["both55"] = a.both & (a.hit >= .55) & (a.hit_h >= .55)
        u = a[a.top < 999]; show("bands: cells beating placebo p95 in 2025-26 AND 2026-27", u.groupby(["app", "model"]).agg(cells=("both", "size"), beat25=("hit", lambda x: (x > u.loc[x.index, "plc_p95"]).mean()), beat26=("hit_h", lambda x: (x > u.loc[x.index, "plc_p95_h"]).mean()), both=("both", "sum"), both55=("both55", "sum")).reset_index())
        show("band list", u[u.both55 & (u.model != "old")][["model", "app", "prop", "side", "top", "legs_24", "hit_24", "p95_24", "legs", "hit", "plc_p95", "legs_h", "hit_h", "plc_p95_h"]])


def save(c, rows, D, isoof, LAY, CAL):
    mp, MU, PHI, _, _ = LAY["new"]; mb, MB, PB, _, _ = LAY["abs"]
    m = isoof & (D >= "2024-10-01").values & (mp >= 8); r = rows[m]; log("saving", int(m.sum()), "player-days x", len(PROPS))
    with c.cursor() as cur:
        cur.execute("DROP VIEW IF EXISTS nba_research.x2_base2_v"); cur.execute("DROP TABLE IF EXISTS nba_research.x2_base2, nba_research.x2_base2_props, nba_research.x2_base2_cal, nba_research.x2_base2_eval")
        cur.execute("CREATE TABLE nba_research.x2_base2 (game_date date, player_id int, game_id int, asof_universe boolean, exp_min real, mean real[], phi real[], abs_exp_min real, abs_mean real[], abs_phi real[])")
        cur.execute("CREATE TABLE nba_research.x2_base2_props (prop_id smallint primary key, prop text, dist text)")
        cur.execute("CREATE TABLE nba_research.x2_base2_cal (prop_id smallint, month text, mu_bin smallint, mu_from real, n int, g real[])")
        cur.execute("CREATE TABLE nba_research.x2_base2_eval (section text, row_no int, data jsonb)")
        for s, i in PCODE.items(): cur.execute("INSERT INTO nba_research.x2_base2_props VALUES (%s,%s,%s)", (i, s, "gamma" if s == "fantasy" else "negbin"))
        ds = D[m].dt.strftime("%Y-%m-%d").values; o = np.lexsort((r.pid.values, ds))
        A = [np.column_stack([Z[s][m] for s in PROPS]) for Z in (MU, PHI, MB, PB)]; mpm = mp[m]; mbm = mb[m]
        arr = lambda v: "{" + ",".join(f"{x:.4g}" if np.isfinite(x) else "NULL" for x in v) + "}"
        with cur.copy("COPY nba_research.x2_base2 FROM STDIN") as cp:
            for i in o:
                cp.write(f"{ds[i]}\t{r.pid.values[i]}\t{r.gid.values[i]}\t{'t' if r.uni.values[i] == 1 else 'f'}\t{mpm[i]:.2f}\t{arr(A[0][i])}\t{arr(A[1][i])}\t{mbm[i]:.2f}\t{arr(A[2][i])}\t{arr(A[3][i])}\n")
        cur.execute("CREATE INDEX x2_base2_i ON nba_research.x2_base2 (game_date, player_id)")
        with cur.copy("COPY nba_research.x2_base2_cal FROM STDIN") as cp:
            for x in CAL: cp.write_row((x[0], x[1], x[2], x[3], x[4], "{" + ",".join(map(str, x[5])) + "}"))
        cur.execute("CREATE VIEW nba_research.x2_base2_v AS SELECT b.game_date, b.player_id, b.game_id, p.prop, p.dist, b.asof_universe, b.exp_min, b.mean[p.prop_id+1] mean, b.phi[p.prop_id+1] phi, b.abs_exp_min, b.abs_mean[p.prop_id+1] abs_mean, b.abs_phi[p.prop_id+1] abs_phi FROM nba_research.x2_base2 b CROSS JOIN nba_research.x2_base2_props p")
        cur.execute("SELECT count(*), pg_total_relation_size('nba_research.x2_base2')/1048576, min(game_date), max(game_date), count(DISTINCT game_date) FROM nba_research.x2_base2"); print("SAVED", cur.fetchone(), flush=True)


def save_eval(c):
    with c.cursor() as cur:
        with cur.copy("COPY nba_research.x2_base2_eval FROM STDIN") as cp:
            for k, df in EV.items():
                for i, z in enumerate(json.loads(df.to_json(orient="records"))): cp.write_row((k, i, json.dumps(z)))
        log("eval saved", {k: len(v) for k, v in EV.items()})

if __name__ == "__main__":
    main()
