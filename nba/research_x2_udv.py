#!/usr/bin/env python3
"""X2 UDV: independent attempt to break the Underdog LESS result (research only, NBA).
Own loader, own probability code, own selection, own slip builder and settlement.
Reads nba_research.x2_legs / x2_settle_legs / x2_base2* / x2_avail_minutes / x2_avail_team / x2_baseline_v2* / x2_port_legs
(cross-check only) and nba_market.ud_line_flags / board_snapshots. research_x2_pricing is imported ONLY to cross-check
the payout function. Writes ONLY nba_research.x2_udv_out. Run: nba-research-run.yml script=research_x2_udv.py"""
import hashlib, io, json, os, re, sys, time, unicodedata
import numpy as np
import pandas as pd
from scipy import stats as st

T0 = time.time()
OUT = []
MOCK = os.environ.get("MOCK", "")
DRAWS = int(os.environ.get("DRAWS", "300"))
BE = .5358          # the published flat break-even (3-pick Standard); 2-pick is .5345
STAKE = 2.0
SEASONS = ["2024-25", "2025-26", "2026-27"]
STD = {2: 3.5, 3: 6.5, 4: 12.0, 5: 20.0}
FLEX = {3: (3.25, 1.09), 4: (7.2, 1.4), 5: (10.0, 2.5)}


def log(*a):
    print(f"[{time.time() - T0:6.0f}s]", *a, flush=True)


def clean(v):
    if isinstance(v, dict):
        return {str(k): clean(x) for k, x in v.items()}
    if isinstance(v, (list, tuple)):
        return [clean(x) for x in v]
    if isinstance(v, (np.floating, float)):
        return None if not np.isfinite(v) else round(float(v), 5)
    if isinstance(v, np.integer):
        return int(v)
    if isinstance(v, np.bool_):
        return bool(v)
    return v


def emit(section, **r):
    r = clean(r)
    OUT.append((section, json.dumps(r)))
    print("UDV", section, json.dumps(r), flush=True)


# ================================================================= loading
CONN = None


def q(name, sql):
    global CONN
    if MOCK:
        return pd.read_pickle(os.path.join(MOCK, name + ".pkl"))
    import psycopg
    if CONN is None:
        CONN = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
        CONN.execute("SET statement_timeout='900s'")
    buf = io.BytesIO()
    with CONN.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER true)") as cp:
        for c in cp:
            buf.write(bytes(c))
    buf.seek(0)
    df = pd.read_csv(buf, low_memory=False)
    log("loaded", name, len(df))
    return df


def tb(s):
    return s.astype(str).str.lower().isin(["t", "true", "1", "1.0"]).to_numpy(bool)


def arr(s):
    return np.array([[np.nan if v == "NULL" else float(v) for v in str(x).strip("{}").split(",")] for x in s], dtype=float)


LEG2 = {"points": "pts", "rebounds": "reb", "assists": "ast", "threes_made": "fg3m", "threes_attempted": "fg3a", "steals": "stl",
        "blocks": "blk", "turnovers": "tov", "fga": "fga", "fgm": "fgm", "fta": "fta", "ftm": "ftm", "two_pointers_attempted": "fg2a",
        "two_pointers_attempts": "fg2a", "two_pointers_made": "fg2m", "oreb": "oreb", "dreb": "dreb", "personal_fouls": "pf",
        "pra": "pra", "pts_reb": "pr", "pts_ast": "pa", "reb_ast": "ra", "stocks": "stocks", "fantasy_points": "fantasy",
        "points_q1": "pts_q1", "rebounds_q1": "reb_q1", "assists_q1": "ast_q1", "threes_made_q1": "fg3m_q1", "points_h1": "pts_h1",
        "rebounds_h1": "reb_h1", "assists_h1": "ast_h1", "pra_h1": "pra_h1", "pra_q1": "pra_q1", "1h_pts_+_rebs_+_asts": "pra_h1"}
COMBO = {"pra": {"pts": 1, "reb": 1, "ast": 1}, "pr": {"pts": 1, "reb": 1}, "pa": {"pts": 1, "ast": 1}, "ra": {"reb": 1, "ast": 1},
         "stocks": {"stl": 1, "blk": 1}, "fantasy": {"pts": 1, "reb": 1.2, "ast": 1.5, "stl": 3, "blk": 3, "tov": -1}}
AVX = {"pts": "x_pts", "reb": "x_reb", "ast": "x_ast", "fg3m": "x_fg3m", "fga": "x_fga", "fta": "x_fta", "tov": "x_tov"}


def load():
    L = q("legs", """SELECT game_date::text d, season, player_id pid, name_key nk, prop, line, side, line_type lt, is_alt, mult, mult_src,
        team, opp, game_id, p_mkt, late_capture, extract(epoch FROM snapshot_ts) snap, mins_to_tip
        FROM nba_research.x2_legs WHERE app='underdog' AND side='U' AND playable IS NOT FALSE AND line_type<>'promo' AND player_id IS NOT NULL""")
    S = q("status", "SELECT game_date::text d, name_key nk, prop, line, side, status::text status FROM nba_research.x2_settle_legs WHERE app='underdog' AND side='U'")
    for f in (L, S):
        f["lk"] = np.round(f.line.astype(float) * 100).astype(np.int64)
    k = ["d", "nk", "prop", "lk"]
    L = L.merge(S.drop_duplicates(k)[k + ["status"]], on=k, how="left")
    L["alt"] = tb(L.is_alt)
    L["late"] = tb(L.late_capture)
    L["mult"] = L.mult.astype(float).fillna(1.0)
    L["pid"] = L.pid.astype(int)
    return L.sort_values(["d", "nk", "prop", "line", "lt"], kind="stable").reset_index(drop=True)


# ================================================================= probability (own implementation)
def cdf(isg, mu, phi, k):
    mu = np.maximum(mu, .01 if not isg else .003)
    if isg:
        return np.where(k <= 0, 0., st.gamma.cdf(np.maximum(k, 0.), mu / phi, scale=phi))
    ph = np.maximum(phi, 1.02)
    return np.where(k < 0, 0., st.nbinom.cdf(np.floor(np.maximum(k, 0) + 1e-9), mu / (ph - 1), 1 / ph))


def cdf_vec(isg, mu, phi, k):
    out = np.zeros(len(mu))
    for g in (True, False):
        m = isg == g
        if m.any():
            out[m] = cdf(g, mu[m], phi[m], k[m])
    return out


def gmap(u, G):
    x = np.clip(u, 0, 1) * 50
    i = np.minimum(x.astype(int), 49)
    f = x - i
    r = np.arange(len(u))
    return G[r, i] * (1 - f) + G[r, i + 1] * f


def p_under(isg, mu, phi, line, G):
    """P(under | not push)."""
    k = np.floor(line + 1e-6)
    hi = gmap(cdf_vec(isg, mu, phi, k), G)
    integ = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    lo = np.where(integ, gmap(cdf_vec(isg, mu, phi, k - 1), G), hi)
    return 1 - np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)


def add_base2(L):
    pr = q("b2props", "SELECT prop_id, prop, dist FROM nba_research.x2_base2_props ORDER BY prop_id")
    b = q("b2", "SELECT game_date::text d, player_id pid, exp_min, mean, phi FROM nba_research.x2_base2")
    b = b.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    cal = q("b2cal", "SELECT prop_id, month::text AS month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal")
    avs = {}
    for name, cut, col in (("avail", 2, "p_adj"), ("avail_m", 0, "p_morn")):
        a_ = q(name, "SELECT game_date::text d, player_id pid, e_min, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM nba_research.x2_avail_minutes WHERE cut=%d" % cut)
        avs[col] = a_.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    pc = {p: i for i, p in enumerate(pr.prop)}
    isg_of = np.array([d == "gamma" for d in pr.dist])
    M, P = arr(b["mean"]), arr(b.phi)
    bp = L.prop.map(LEG2)
    pi = bp.map(pc)
    bi = pd.MultiIndex.from_arrays([b.d, b.pid.astype(int)]).get_indexer(pd.MultiIndex.from_arrays([L.d, L.pid]))
    has = (bi >= 0) & pi.notna().to_numpy()
    idx = np.flatnonzero(has)
    j = pi.to_numpy()[idx].astype(int)
    mu, phi = M[bi[idx], j], P[bi[idx], j]
    ok = np.isfinite(mu) & np.isfinite(phi)
    idx, j, mu, phi = idx[ok], j[ok], mu[ok], phi[ok]
    n = len(idx)
    line = L.line.to_numpy(float)[idx]
    isg = isg_of[j]
    G = np.tile(np.linspace(0, 1, 51), (n, 1))
    cg = {}
    for (a, m), v in cal.groupby(["prop_id", "month"]):
        v = v.sort_values("mu_bin")
        cg[(int(a), str(m)[:7])] = (v.mu_from.to_numpy(float), arr(v.g))
    months = L.d.str[:7].to_numpy()[idx]
    for (a, m), ix in pd.DataFrame({"p": j, "m": months}).groupby(["p", "m"]).indices.items():
        if (a, m) in cg:
            fr, maps = cg[(a, m)]
            G[ix] = maps[np.clip(np.searchsorted(fr, mu[ix], side="right") - 1, 0, len(fr) - 1)]
    pcore = p_under(isg, mu, phi, line, G)
    def adjusted(av):
        ai = pd.MultiIndex.from_arrays([av.d, av.pid.astype(int)]).get_indexer(pd.MultiIndex.from_arrays([L.d.to_numpy()[idx], L.pid.to_numpy()[idx]]))
        adj = mu.copy()
        ha = np.flatnonzero(ai >= 0)
        if len(ha):
            rows = bi[idx[ha]]
            em = np.maximum(b.exp_min.to_numpy(float)[rows], 1.)
            ratio = np.clip(av.e_min.to_numpy(float)[ai[ha]] / em, .5, 1.8)
            x = np.ones(len(ha))
            bps = bp.to_numpy()[idx[ha]].astype(str)
            for p in np.unique(bps):
                s = bps == p
                if p in AVX:
                    x[s] = av[AVX[p]].to_numpy(float)[ai[ha][s]]
                    continue
                parts = COMBO.get(p)
                if parts is None and p.startswith("pra_"):
                    parts = {f"{t}_{p[4:]}": 1 for t in ("pts", "reb", "ast")}
                parts = parts or {p: 1}
                num = den = 0.
                for t, w in parts.items():
                    base = t.split("_")[0]
                    mk = M[rows[s], pc[t]] if t in pc else 0.
                    xx = av[AVX[base]].to_numpy(float)[ai[ha][s]] if base in AVX else 1.
                    num = num + w * mk * xx
                    den = den + w * mk
                x[s] = np.where(np.abs(den) > 1e-6, num / np.where(den == 0, 1, den), 1.)
            v = mu[ha] * ratio * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4)
            adj[ha] = np.where(np.isfinite(v), v, mu[ha])
        return p_under(isg, adj, phi, line, G)
    for c, v in [("p_core", pcore)] + [(col, adjusted(av)) for col, av in avs.items()]:
        a = np.full(len(L), np.nan)
        a[idx] = v
        L[c] = a
    return L


def add_v2(L):
    pr = q("v2props", "SELECT prop_id, prop, dist FROM nba_research.x2_baseline_v2_props ORDER BY prop_id")
    al = q("v2alias", "SELECT app_prop, prop FROM nba_research.x2_baseline_v2_alias")
    b = q("v2", "SELECT game_date::text d, player_id pid, mean, phi, formula_version FROM nba_research.x2_baseline_v2")
    mp = q("v2maps", "SELECT month::text AS month, prop_id, cuts, g FROM nba_research.x2_baseline_v2_maps WHERE layer='D'")
    emit("v2_meta", formula_versions=sorted(b.formula_version.astype(str).unique()), rows=len(b), first=b.d.min(), last=b.d.max())
    b = b.drop_duplicates(["d", "pid"]).reset_index(drop=True)
    pc = dict(zip(pr.prop, pr.prop_id.astype(int)))
    dist = dict(zip(pr.prop_id.astype(int), pr.dist))
    M, P = arr(b["mean"]), arr(b.phi)
    scale = 1000. if np.nanmedian(P[:, 0]) > 100 else 1.
    P = P / scale
    alias = dict(zip(al.app_prop, al.prop))
    bp = L.prop.map(lambda p: alias.get(p, p))
    pi = bp.map(pc)
    bi = pd.MultiIndex.from_arrays([b.d, b.pid.astype(int)]).get_indexer(pd.MultiIndex.from_arrays([L.d, L.pid]))
    idx = np.flatnonzero((bi >= 0) & pi.notna().to_numpy())
    j = pi.to_numpy()[idx].astype(int)
    keep = (j < M.shape[1])
    keep[keep] = np.array([dist[a] in ("nb", "negbin", "gamma") for a in j[keep]], dtype=bool)
    idx, j = idx[keep], j[keep]
    mu, phi = M[bi[idx], j], P[bi[idx], j]
    ok = np.isfinite(mu) & np.isfinite(phi)
    idx, j, mu, phi = idx[ok], j[ok], mu[ok], phi[ok]
    n = len(idx)
    G = np.tile(np.linspace(0, 1, 51), (n, 1))
    cg = {(int(r.prop_id), str(r.month)[:7]): (arr([r.cuts])[0], arr([r.g])[0].reshape(-1, 51)) for r in mp.itertuples()}
    months = L.d.str[:7].to_numpy()[idx]
    nomap = 0
    for (a, m), ix in pd.DataFrame({"p": j, "m": months}).groupby(["p", "m"]).indices.items():
        if (a, m) in cg:
            cuts, maps = cg[(a, m)]
            G[ix] = maps[(mu[ix][:, None] > cuts[None, :]).sum(1)]
        else:
            nomap += len(ix)
    isg = np.array([dist[a] == "gamma" for a in j], dtype=bool)
    a = np.full(len(L), np.nan)
    a[idx] = p_under(isg, mu, phi, L.line.to_numpy(float)[idx], G)
    L["p_v2"] = a
    emit("v2_cov", legs=len(L), priced_by_v2=int(n), no_month_map=int(nomap), phi_scale=scale)
    return L


# ================================================================= selection
def select(L, mask, key, N, one_per_player=True):
    """top N legs of each day by key (desc), one leg per player; ties by name, prop, line."""
    X = L[mask & np.isfinite(L[key].to_numpy(float))]
    X = X.sort_values(["d", key, "nk", "prop", "line"], ascending=[True, False, True, True, True], kind="stable")
    if one_per_player:
        X = X.drop_duplicates(["d", "nk"])
    X = X.assign(rk=X.groupby("d").cumcount() + 1)
    return X[X.rk <= N] if N else X


def graded(X):
    return X[X.status.isin(["W", "L"])]


def boot_ci(day_num, day_den, B=5000, seed=1):
    """ratio estimator sum(num)/sum(den) - 0, day bootstrap."""
    rng = np.random.default_rng(seed)
    n = len(day_num)
    if n < 3:
        return None, None, None
    ix = rng.integers(0, n, (B, n))
    r = day_num[ix].sum(1) / np.maximum(day_den[ix].sum(1), 1e-9)
    return float(np.quantile(r, .025)), float(np.quantile(r, .975)), float((r <= 0).mean())


def flat(X, be=BE, use_mult=True, ci=False, extra=False):
    G = graded(X)
    if not len(G):
        return dict(n=0)
    w = (G.status == "W").to_numpy(float)
    m = G.mult.to_numpy(float) if use_mult else np.ones(len(G))
    pnl = w * m / be - 1
    r = dict(n=len(G), days=int(G.d.nunique()), hit=float(w.mean()), roi=float(pnl.mean() * 100), mult=float(m.mean()))
    day = pd.DataFrame({"d": G.d.to_numpy(), "p": pnl, "n": 1.}).groupby("d").sum()
    if ci:
        lo, hi, p = boot_ci(day.p.to_numpy(), day.n.to_numpy())
        r.update(lo=None if lo is None else lo * 100, hi=None if hi is None else hi * 100, p_boot=p)
    if extra:
        r.update(risk_days(day.p.to_numpy() * STAKE, day.n.to_numpy() * STAKE))
    return r


def risk_days(pnl, stake):
    cum = np.cumsum(pnl)
    dd = float(np.max(np.maximum.accumulate(np.concatenate([[0], cum])) - np.concatenate([[0], cum])))
    s = best = 0
    for v in pnl:
        s = s + 1 if v < 0 else 0
        best = max(best, s)
    return dict(profit_usd=float(cum[-1]), staked_usd=float(stake.sum()), losing_day_pct=float((pnl < 0).mean() * 100),
                streak=best, maxdd_usd=dd)


# ================================================================= slips
class Pool:
    """arrays of a selected leg frame, grouped by day."""

    def __init__(self, X):
        X = X.sort_values(["d", "rk"], kind="stable").reset_index(drop=True)
        self.X = X
        self.status = X.status.map({"W": 1, "L": 0}).fillna(-1).to_numpy(int)     # -1 = void / tie / ungraded
        self.mult = X.mult.to_numpy(float)
        game = X.game_id.astype(str).where(X.game_id.notna(), X.team.fillna("?").astype(str) + "~" + X.opp.fillna("?").astype(str))
        game = game.where(~((X.game_id.isna()) & X.team.isna()), "solo~" + X.nk)
        team = X.team.astype(str).where(X.team.notna(), "solo~" + X.nk)
        self.g = pd.factorize(X.d + "|" + game)[0]
        self.t = pd.factorize(X.d + "|" + team)[0]
        self.pl = pd.factorize(X.nk)[0]
        self.days, self.start = np.unique(X.d.to_numpy(), return_index=True)
        self.end = np.append(self.start[1:], len(X))
        self.season = X.groupby("d", sort=True).season.first().to_numpy()


def build(P, k, u, one_game, draws=DRAWS, cap=0, seed=7):
    """random groupings. -> slips (n,k) leg indices, day index, draw index."""
    rng = np.random.default_rng(seed)
    g, t, pl = P.g.tolist(), P.t.tolist(), P.pl.tolist()
    S, DI, DR = [], [], []
    for di, (a, b) in enumerate(zip(P.start, P.end)):
        legs = np.repeat(np.arange(a, b), u)
        if len(np.unique(legs)) < k:
            continue
        perms = rng.permuted(np.tile(legs, (draws, 1)), axis=1)
        for dr in range(draws):
            rest = perms[dr].tolist()
            made = 0
            while len(rest) >= k:
                slip = [rest[0]]
                used = [0]
                for pos in range(1, len(rest)):
                    c = rest[pos]
                    ok = True
                    for o in slip:
                        if pl[c] == pl[o] or (one_game and g[c] == g[o]) or (k == 2 and t[c] == t[o]):
                            ok = False
                            break
                    if ok and len(slip) == k - 1 and all(t[c] == t[o] for o in slip):
                        ok = False
                    if ok:
                        slip.append(c)
                        used.append(pos)
                        if len(slip) == k:
                            break
                if len(slip) == k:
                    S.append(slip)
                    DI.append(di)
                    DR.append(dr)
                    made += 1
                    for pos in reversed(used):
                        del rest[pos]
                    if cap and made >= cap:
                        break
                else:
                    del rest[0]
    if not S:
        return np.zeros((0, k), int), np.zeros(0, int), np.zeros(0, int)
    return np.array(S), np.array(DI), np.array(DR)


def pay(P, S, struct, mult=None, one_miss4=1.4, sg_flat=None, top4=7.2, std2=3.5):
    """multiple of stake returned per slip. struct 'std' | 'flex'. Underdog rules as in X2_PRICING_CERT v2 + settle."""
    n, k = S.shape
    if not n:
        return np.zeros(0)
    stat = P.status[S]
    m = (P.mult if mult is None else mult)[S]
    live = stat >= 0
    r = live.sum(1)
    miss = (stat == 0).sum(1)
    hitprod = np.where(stat == 1, m, 1.).prod(1)
    t = P.t[S]
    g = P.g[S]
    # one team left after a removal = refund
    tl = np.where(live, t, -1)
    mx = tl.max(1)
    one_team = np.where(live, t, mx[:, None]).min(1) == mx
    out = np.zeros(n)
    refund = (r < 2) | (one_team & (r < k))
    std_tab = np.zeros(k + 1)
    for s in range(2, k + 1):
        std_tab[s] = std2 if s == 2 else STD[s]
    if struct == "std":
        out = np.where(miss == 0, std_tab[r] * hitprod, 0.)
    else:
        for s in range(3, k + 1):
            tab = np.zeros(6)
            tab[0], tab[1] = FLEX[s]
            if s == 4:
                tab[0], tab[1] = top4, one_miss4
            sel = r == s
            out[sel] = tab[np.minimum(miss[sel], 5)] * hitprod[sel]
        out = np.where(r == 2, np.where(miss == 0, std2 * hitprod, 0.), out)
    # same game factors (only when two live legs of a slip share a game)
    fac = np.ones(n)
    sg = np.zeros(n, bool)
    for i in range(k):
        for j in range(i + 1, k):
            same = (g[:, i] == g[:, j]) & live[:, i] & live[:, j]
            sg |= same
            if sg_flat is None:
                if struct == "std" and k == 2:
                    fac[same & (t[:, i] != t[:, j])] *= .963
                elif struct == "flex":
                    fac[same & (t[:, i] == t[:, j])] *= .90
                else:
                    fac[same & (t[:, i] != t[:, j])] *= .963
    if sg_flat is not None:
        fac = np.where(sg, sg_flat, 1.)
    out = np.floor(out * fac * 100 + 1e-6) / 100
    return np.where(refund, 1., out)


def summarize(P, S, DI, DR, ret, draws=DRAWS, season=True, risk=False):
    """mean over draws; spread across draws; day bootstrap of the draw-mean daily profit."""
    res = {}
    if not len(S):
        return res
    nd = len(P.days)
    pnl = np.zeros((draws, nd))
    cnt = np.zeros((draws, nd))
    np.add.at(pnl, (DR, DI), ret - 1)
    np.add.at(cnt, (DR, DI), 1)
    cuts = [("all", np.ones(nd, bool))] + ([(s, P.season == s) for s in SEASONS] if season else [])
    for name, m in cuts:
        if not m.any() or cnt[:, m].sum() == 0:
            continue
        a, c = pnl[:, m], cnt[:, m]
        per_draw = a.sum(1) / np.maximum(c.sum(1), 1) * 100
        dn, dd = a.mean(0), c.mean(0)
        lo, hi, p = boot_ci(dn, dd)
        r = dict(roi=float(a.sum() / c.sum() * 100), lo=None if lo is None else lo * 100, hi=None if hi is None else hi * 100,
                 p5=float(np.percentile(per_draw, 5)), p95=float(np.percentile(per_draw, 95)),
                 slips=float(c.sum(1).mean()), days=int((dd > 0).sum()), slips_day=float(c.sum(1).mean() / max((dd > 0).sum(), 1)))
        if risk:
            act = dd > 0
            a1, c1 = a[:, act] * STAKE, c[:, act]
            cum = np.concatenate([np.zeros((draws, 1)), np.cumsum(a1, 1)], 1)
            mdd = (np.maximum.accumulate(cum, 1) - cum).max(1)
            streak = np.zeros(draws)
            cur = np.zeros(draws)
            for t in range(a1.shape[1]):
                cur = np.where(a1[:, t] < 0, cur + 1, 0)
                streak = np.maximum(streak, cur)
            r.update(profit_usd=float(a1.sum(1).mean()), staked_usd=float(c1.sum(1).mean() * STAKE),
                     losing_day_pct=float((a1 < 0).mean() * 100), streak_med=float(np.median(streak)), streak_p95=float(np.percentile(streak, 95)),
                     maxdd_med_usd=float(np.median(mdd)), maxdd_p95_usd=float(np.percentile(mdd, 95)))
        res[name] = r
    return res


def emit_slips(section, P, k, u, struct, one_game, extra_scen=None, risk=False, cap=0, **tag):
    S, DI, DR = build(P, k, u, one_game, cap=cap)
    scen = {"base": {}}
    scen.update(extra_scen or {})
    for name, kw in scen.items():
        r = summarize(P, S, DI, DR, pay(P, S, struct, **kw), risk=risk)
        for per, v in r.items():
            emit(section, struct=struct, k=k, u=u, G="1/game" if one_game else "free", scen=name, period=per, **tag, **v)


def crosscheck_pricing():
    """own pay() against research_x2_pricing on random slips with different games."""
    try:
        import research_x2_pricing as PR
    except Exception as e:
        emit("paycheck", error=str(e)[:200])
        return
    rng = np.random.default_rng(3)
    bad = n = 0
    ex = []
    for _ in range(4000):
        struct = "std" if rng.random() < .4 else "flex"
        k = 2 if struct == "std" else int(rng.integers(3, 6))
        stat = rng.choice([1, 0, -1], k, p=[.55, .38, .07])
        mult = np.round(rng.uniform(.7, 1.2, k), 2) if rng.random() < .3 else np.ones(k)

        class Q:
            pass
        P = Q()
        P.status, P.mult, P.t, P.g = stat, mult, np.arange(k), np.arange(k)
        mine = pay(P, np.arange(k)[None, :], struct)[0]
        legs = [{"mult": float(mult[i]), "team": "T%d" % i, "game_id": "G%d" % i, "side": "less", "player": "p%d" % i, "line_type": "standard"} for i in range(k)]
        res = [{1: "hit", 0: "miss", -1: "void"}[int(s)] for s in stat]
        theirs = PR.slip_payout("underdog", "standard" if struct == "std" else "flex", legs, res)
        n += 1
        if abs(mine - theirs) > .011:
            bad += 1
            if len(ex) < 5:
                ex.append(dict(struct=struct, stat=stat.tolist(), mult=mult.tolist(), mine=float(mine), theirs=theirs))
    emit("paycheck", n=n, mismatches=bad, examples=ex, their_flex=str(getattr(PR, "UD_FLEX", None)), their_std=str(getattr(PR, "UD_STD", None)))


def main():
    crosscheck_pricing()
    L = load()
    L = add_base2(L)
    L = add_v2(L)
    reg = ((L["lt"] == "regular") & ~L.alt).to_numpy()
    y26 = (L.season == "2026-27").to_numpy()
    main_ = (~L.alt).to_numpy()
    emit("load", rows=len(L), regular=int(reg.sum()), status=L.status.fillna("none").value_counts().to_dict(),
         p_adj_cover_regular=float(np.isfinite(L.p_adj[reg]).mean()), last=L.d.max())
    for s in SEASONS:
        for name, m in (("regular", reg), ("main_nonalt", main_), ("all", np.ones(len(L), bool))):
            X = L[m & (L.season == s).to_numpy()]
            if len(X):
                emit("universe", season=s, pool=name, rows=len(X), per_day=len(X) / X.d.nunique(), share_mult1=float((np.abs(X.mult - 1) < .005).mean()),
                     share_below=float((X.mult < .995).mean()), share_above=float((X.mult > 1.005).mean()), mean_mult=float(X.mult.mean()),
                     mult_src=X.mult_src.value_counts().head(4).to_dict())

    # ---------------- cross-check with the study's stored legs
    port = q("port", "SELECT d::text d, rank, nk, prop, line, side, p FROM nba_research.x2_port_legs WHERE app='underdog'")
    port["lk"] = np.round(port.line.astype(float) * 100).astype(np.int64)
    for key in ("p_adj", "p_core", "p_morn", "p_v2"):
        mine = select(L, reg, key, 30)
        for s in SEASONS:
            a = mine[mine.season == s]
            for N in (10, 20):
                aa = a[a.rk <= N]
                pp = port[(port["rank"] <= N) & port.d.isin(set(aa.d))]
                j = aa.merge(pp, on=["d", "nk", "prop", "lk"], how="left", suffixes=("", "_port"))
                emit("port_check", key=key, season=s, N=N, mine=len(aa), theirs=len(pp), same=int(j.p.notna().sum()),
                     mean_abs_p_diff=float(np.abs(j[key] - j.p).mean()) if j.p.notna().any() else None)
    # their exact legs through my slip builder (separates selection from slip code)
    for N in (10, 20):
        X = L[reg].merge(port[port["rank"] <= N][["d", "nk", "prop", "lk", "rank"]], on=["d", "nk", "prop", "lk"]).rename(columns={"rank": "rk"})
        if len(X):
            P = Pool(X)
            emit_slips("slips_portlegs", P, 2, 1, "std", True, pool="top%d" % N)
            emit_slips("slips_portlegs", P, 4, 1, "flex", True, pool="top%d" % N)
            for s in SEASONS:
                emit("portlegs_flat", N=N, season=s, **flat(X[X.season == s]))

    # ---------------- 1 + 7: ranking inputs, flat
    for key in ("p_adj", "p_core", "p_morn", "p_v2"):
        for N in (5, 10, 20, 30):
            X = select(L, reg, key, N)
            for s in SEASONS + ["all"]:
                Y = X if s == "all" else X[X.season == s]
                emit("rank_input", key=key, N=N, season=s, **flat(Y, ci=True))
    PM = L.assign(p_mkt_u=L.p_mkt.astype(float))
    for N in (10, 20):
        X = select(PM, reg, "p_mkt_u", N)
        for s in SEASONS + ["all"]:
            Y = X if s == "all" else X[X.season == s]
            emit("rank_input", key="p_mkt(timing caveat)", N=N, season=s, **flat(Y, ci=True))
    # random-leg control: 500 seeds
    rng = np.random.default_rng(11)
    R = L[reg & np.isfinite(L.p_adj).to_numpy()]
    R = R.assign(r=rng.random(len(R))).sort_values(["d", "r"]).drop_duplicates(["d", "nk"])
    R = graded(R)
    pn = ((R.status == "W").to_numpy(float) * R.mult.to_numpy(float) / BE - 1)
    groups = R.groupby("d").indices
    season_of = R.groupby("d").season.first()
    for N in (10, 20):
        tot = {s: np.zeros(500) for s in SEASONS + ["all"]}
        cnt = {s: 0 for s in SEASONS + ["all"]}
        for d, ix in groups.items():
            v = pn[ix]
            n = min(N, len(v))
            pick = np.argsort(rng.random((500, len(v))), 1)[:, :n]
            sm = v[pick].sum(1)
            for s in (season_of[d], "all"):
                tot[s] += sm
                cnt[s] += n
        for s in tot:
            if cnt[s]:
                r = tot[s] / cnt[s] * 100
                real = flat(select(L, reg, "p_adj", N) if s == "all" else select(L, reg, "p_adj", N).query("season==@s"))["roi"]
                emit("random_leg", N=N, season=s, mean=float(r.mean()), p95=float(np.percentile(r, 95)), max=float(r.max()), real=real,
                     p=float((1 + (r >= real).sum()) / 501))

    # ---------------- 6: depth and concentration
    full = select(L, reg, "p_adj", 30)
    full = full.assign(half=np.where(np.abs(full.line - np.round(full.line)) > 1e-6, "half", "whole"),
                       priced=np.where(full.p_mkt.notna(), "priced", "unpriced"), month=full.d.str[:7],
                       grp=np.where(full.prop.str.contains("_q|_h1|1h_", regex=True), "period",
                                    np.where(full.prop.isin(["points", "rebounds", "assists", "threes_made"]), full.prop,
                                             np.where(full.prop.isin(["pra", "pts_reb", "pts_ast", "reb_ast"]), "combo", "other"))))
    for N in (3, 5, 10, 15, 20, 30):
        X = full[full.rk <= N]
        for s in SEASONS + ["all"]:
            Y = X if s == "all" else X[X.season == s]
            emit("depth", N=N, season=s, **flat(Y, ci=True, extra=True))
    for N in (10, 20):
        X = full[full.rk <= N]
        for dim in ("grp", "half", "priced"):
            for val, V in X.groupby(dim):
                for s in SEASONS + ["all"]:
                    Y = V if s == "all" else V[V.season == s]
                    emit("cut", N=N, dim=dim, val=val, season=s, **flat(Y))
        for lab, lo, hi in (("ranks1-10", 1, 10), ("ranks11-20", 11, 20), ("ranks21-30", 21, 30)):
            if N == 10:
                for s in SEASONS:
                    emit("band", band=lab, season=s, **flat(full[(full.rk >= lo) & (full.rk <= hi) & (full.season == s)]))
        for s in SEASONS + ["all"]:
            Y = graded(X if s == "all" else X[X.season == s])
            pnl = pd.Series((Y.status == "W").to_numpy(float) / BE - 1, index=Y.index)
            top = pnl.groupby(Y.nk).sum().nlargest(5)
            emit("drop_players", N=N, season=s, players=top.index.tolist(), **flat(Y[~Y.nk.isin(top.index)], ci=True))
            best = pnl.groupby(Y.d).sum().nlargest(5)
            emit("drop_days", N=N, season=s, **flat(Y[~Y.d.isin(best.index)], ci=True))
        for mo, V in X.groupby("month"):
            emit("month", N=N, month=mo, **flat(V))
    for name, m in (("no_late_capture", ~L.late.to_numpy()), ("half_only", (np.abs(L.line - np.round(L.line)) > 1e-6).to_numpy())):
        for N in (10, 20):
            X = select(L, reg & m, "p_adj", N)
            for s in SEASONS + ["all"]:
                emit("filter", name=name, N=N, season=s, **flat(X if s == "all" else X[X.season == s], ci=True))
    emit("late_share", top20=full[full.rk <= 20].groupby("season").late.mean().to_dict(),
         mins_to_tip_median=full[full.rk <= 20].groupby("season").mins_to_tip.median().to_dict())

    # ---------------- 8: was the availability information dated before the board snapshot?
    at = q("availteam", "SELECT game_date::text d, team, extract(epoch FROM report_ts) rep FROM nba_research.x2_avail_team WHERE cut='atline' AND report_ts IS NOT NULL")
    at = at.drop_duplicates(["d", "team"])
    j = full[full.rk <= 20].merge(at, on=["d", "team"], how="left")
    lag = (j.rep - j.snap) / 60
    emit("avail_timing", legs=len(j), with_report=int(lag.notna().sum()), after_snapshot=float((lag > 0).mean()), after_60m=float((lag > 60).mean()),
         q=[float(lag.quantile(x)) for x in (.05, .25, .5, .75, .95)])
    bad = set(zip(at.d, at.team))
    jj = L[["d", "team", "snap"]].merge(at, on=["d", "team"], how="left")
    okm = ~((jj.rep - jj.snap) > 0).to_numpy()
    X = select(L, reg, "p_core", 10)
    Y = select(L, reg & okm, "p_adj", 10)
    for s in SEASONS + ["all"]:
        emit("filter", name="avail_report_not_after_board", N=10, season=s, **flat(Y if s == "all" else Y[Y.season == s], ci=True))

    # ---------------- 2: line types
    M = L.assign(ev=L.p_adj * L.mult)
    pm = np.ones(len(M), bool)
    pools = [("regular_nonalt(published)", reg, "p_adj"), ("regular_incl_alt", (L["lt"] == "regular").to_numpy(), "p_adj"),
             ("regular_alt_only", ((L["lt"] == "regular") & L.alt).to_numpy(), "p_adj"),
             ("mainline_any_mult_rank_p", main_, "p_adj"), ("mainline_any_mult_rank_p_x_mult", main_, "ev"),
             ("mainline_lower_payout", main_ & (L["lt"] == "lower_payout").to_numpy(), "p_adj"),
             ("mainline_higher_payout", main_ & (L["lt"] == "higher_payout").to_numpy(), "p_adj"),
             ("alt_ladder_rank_p", L.alt.to_numpy(), "p_adj"), ("alt_ladder_rank_p_x_mult", L.alt.to_numpy(), "ev"),
             ("everything_rank_p_x_mult", pm, "ev")]
    for name, m, key in pools:
        for N in (10, 20):
            X = select(M, m, key, N)
            for s in SEASONS:
                Y = X[X.season == s]
                if not len(Y):
                    continue
                r = flat(Y, ci=True)
                emit("linetype", pool=name, N=N, season=s, roi_at_mult1=flat(Y, use_mult=False).get("roi"), share_shaded=float((Y.mult < .995).mean()),
                     share_boost=float((Y.mult > 1.005).mean()), share_alt=float(Y.alt.mean()), **r)

    # ---------------- 1: shading pattern 2026-27
    B = L[y26 & main_ & np.isfinite(L.p_adj).to_numpy()].copy()
    edges = [0, .45, .5, .55, .6, .65, .7, 1.01]
    B["bk"] = pd.cut(B.p_adj, edges, right=False).astype(str)
    pmk = B.p_mkt.astype(float)
    for bk, v in B.groupby("bk"):
        g = graded(v)
        emit("shade_bucket", bk=bk, n=len(v), mean_mult=float(v.mult.mean()), share_shaded=float((v.mult < .995).mean()), share_1=float((np.abs(v.mult - 1) < .005).mean()),
             share_boost=float((v.mult > 1.005).mean()), hit=float((g.status == "W").mean()), roi_real=float(((g.status == "W") * g.mult / BE - 1).mean() * 100))
    for lt, v in B.groupby("lt"):
        g = graded(v)
        emit("shade_type", lt=lt, n=len(v), mean_mult=float(v.mult.mean()), p_adj=float(v.p_adj.mean()), p_mkt_under=float(v.p_mkt.astype(float).mean()),
             priced=float(v.p_mkt.notna().mean()), hit=float((g.status == "W").mean()), roi_real=float(((g.status == "W") * g.mult / BE - 1).mean() * 100))
    for prop, v in B.groupby("prop"):
        if len(v) > 300:
            emit("shade_prop", prop=prop, n=len(v), mean_mult=float(v.mult.mean()), share_shaded=float((v.mult < .995).mean()), share_1=float((np.abs(v.mult - 1) < .005).mean()))
    emit("shade_corr", corr_mult_padj=float(np.corrcoef(B.p_adj, B.mult)[0, 1]), corr_mult_pmkt=float(np.corrcoef(pmk[pmk.notna()], B.mult[pmk.notna()])[0, 1]))
    for season in SEASONS:
        v = L[reg & (L.season == season).to_numpy() & L.p_mkt.notna().to_numpy()]
        d = (v.p_mkt.astype(float) - .5).abs()
        emit("regular_balance", season=season, n=len(v), mean_pmkt_under=float(v.p_mkt.astype(float).mean()), share_over_04=float((d > .04).mean()), share_over_08=float((d > .08).mean()))
    for N in (10, 20):
        X = select(L, main_ & y26, "p_adj", N)
        emit("selected_all_mainlines_2627", N=N, n=len(X), share_shaded=float((X.mult < .995).mean()), share_1=float((np.abs(X.mult - 1) < .005).mean()),
             share_boost=float((X.mult > 1.005).mean()), mean_mult=float(X.mult.mean()), **{"flat_" + k: v for k, v in flat(X).items()})
    # sensitivity on 2024-26: per-leg factor
    cell = B.groupby(["prop", "bk"]).mult.agg(["mean", "size"])
    bkm = B.groupby("bk").mult.mean().to_dict()
    cellm = {k: v["mean"] for k, v in cell.iterrows() if v["size"] >= 30}
    bk_all = pd.cut(L.p_adj, edges, right=False).astype(str)
    fac = np.array([cellm.get((p, b), bkm.get(b, 1.0)) for p, b in zip(L.prop, bk_all)], float)
    scen = {"optimistic_1.00": np.ones(len(L)), "haircut_1.7pct": np.full(len(L), .983), "haircut_3pct": np.full(len(L), .97),
            "pessimistic_2627_shading": fac}
    hist = ~y26
    for name, f in scen.items():
        Z = L.assign(mult=np.where(hist, L.mult * f, L.mult))
        for N in (10, 20):
            X = select(Z, reg, "p_adj", N)
            for s in SEASONS + ["all"]:
                emit("sens_flat", scen=name, N=N, season=s, **flat(X if s == "all" else X[X.season == s], ci=True))

    # ---------------- 2: prediction-market flag (2026-27) and close-board drift
    def norm(s):
        s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
        s = re.sub(r"\b(jr|sr|ii|iii|iv|v)\b", "", s)
        return re.sub(r"[^a-z]", "", s)
    try:
        import nba_names
        norm = nba_names.norm_name
    except Exception:
        pass
    PMAP = {"points_rebounds_assists": "pra", "points_rebounds": "pts_reb", "points_assists": "pts_ast", "rebounds_assists": "reb_ast",
            "threes": "threes_made", "blocks_steals": "stocks", "to_record_a_double_double": "double_double",
            "to_record_a_triple_double": "triple_double", "1h_pts_+_rebs_+_asts": "pra_h1", "1q_pts_+_rebs_+_asts": "pra_q1"}

    def propname(mk):
        s = mk.replace("_alternate", "").replace("_promo", "").replace("player_", "", 1)
        return PMAP.get(s, s)
    F = q("flags", """SELECT game_date::text d, market_key, player, line::float8 line, prediction_market pm FROM nba_market.ud_line_flags
                      WHERE snapshot_label='window' AND NOT coalesce(hide,false)""")
    F["nk"] = F.player.map({p: norm(p) for p in F.player.unique()})
    F["prop"] = F.market_key.map(propname)
    F["lk"] = np.round(F.line * 100).astype(np.int64)
    F["pm"] = tb(F.pm)
    F = F.groupby(["d", "nk", "prop", "lk"], as_index=False).pm.max()
    Lf = L.merge(F, on=["d", "nk", "prop", "lk"], how="left")
    assert len(Lf) == len(L)
    flag = Lf.pm.map({True: 1., False: 0.}).to_numpy(float)
    reg26 = reg & y26
    emit("pred_cover", regular_2627=int(reg26.sum()), matched=float(np.isfinite(flag[reg26]).mean()), pred_share=float(np.nanmean(flag[reg26])))
    for N in (10, 20):
        X = select(L.assign(pred=flag), reg26, "p_adj", N)
        emit("pred_selected", N=N, pred_share=float(np.nanmean(X.pred)), matched=float(X.pred.notna().mean()),
             with_pred=flat(X[X.pred == 1], ci=True), without=flat(X[X.pred == 0], ci=True))
        Y = select(L, reg26 & (flag == 0), "p_adj", N)
        emit("pred_free_pool", N=N, per_day=len(Y) / max(Y.d.nunique(), 1), **flat(Y, ci=True))
    C = q("close", """SELECT game_date::text d, market_key, player, line::float8 line, multiplier::float8 multiplier FROM nba_market.board_snapshots
                      WHERE bookmaker='underdog' AND snapshot_label='close' AND game_date>='2026-10-19' AND side IN ('Under','under','Lower','lower','U')""")
    if len(C):
        C["nk"] = C.player.map({p: norm(p) for p in C.player.unique()})
        C["prop"] = C.market_key.map(propname)
        C["lk"] = np.round(C.line * 100).astype(np.int64)
        C1 = C.groupby(["d", "nk", "prop", "lk"], as_index=False).multiplier.last()
        X = select(L, reg26, "p_adj", 20)
        j = X.merge(C1, on=["d", "nk", "prop", "lk"], how="left")
        emit("close_drift", n=len(j), same_line=float(j.multiplier.notna().mean()), still_1=float((np.abs(j.multiplier - 1) < .005).mean()),
             below_1=float((j.multiplier < .995).mean()), above_1=float((j.multiplier > 1.005).mean()), mean_mult=float(j.multiplier.mean()))
    else:
        emit("close_drift", n=0)

    # ---------------- 3,4,5: slips
    pool10 = Pool(select(L, reg, "p_adj", 10))
    pool20 = Pool(select(L, reg, "p_adj", 20))
    for one_game in (True, False):
        for nm, P in (("top10", pool10), ("top20", pool20)):
            sg = {} if one_game else {"sg_flat_0.855": dict(sg_flat=.855)}
            emit_slips("slips", P, 2, 1, "std", one_game, extra_scen=dict(sg, std2_3x=dict(std2=3.0)), pool=nm, risk=True)
            for k in (3, 4, 5):
                ex = dict(sg)
                if k == 4:
                    ex.update({"4flex_1.5": dict(one_miss4=1.5), "4flex_1.2": dict(one_miss4=1.2), "4flex_6x_1.5": dict(top4=6.0, one_miss4=1.5)})
                emit_slips("slips", P, k, 1, "flex", one_game, extra_scen=ex, pool=nm, risk=True)
    emit_slips("slips", pool20, 2, 3, "std", False, pool="top20_opt30_UDpart", risk=True)
    emit_slips("slips", pool20, 2, 3, "std", True, pool="top20_u3", risk=True)
    # multiplier scenarios on the slip level (2024-26 only scaled)
    for name, f in scen.items():
        Z = L.assign(mult=np.where(hist, L.mult * f, L.mult))
        P = Pool(select(Z, reg, "p_adj", 20))
        emit_slips("slips_mult", P, 2, 1, "std", True, pool="top20", mscen=name)
        emit_slips("slips_mult", P, 4, 1, "flex", True, pool="top20", mscen=name, extra_scen={"4flex_1.2": dict(one_miss4=1.2)})
    # ranking input at slip level
    for key in ("p_core", "p_morn", "p_v2"):
        P = Pool(select(L, reg, key, 20))
        emit_slips("slips_rank", P, 2, 1, "std", True, pool="top20", key=key)
        emit_slips("slips_rank", P, 4, 1, "flex", True, pool="top20", key=key)
    # real-multiplier main lines, 2026-27
    for key in ("p_adj", "ev"):
        X = select(M, main_ & y26, key, 20)
        for nm, XX in (("real_mult", X), ("mult_set_to_1", X.assign(mult=1.0))):
            P = Pool(XX)
            emit_slips("slips_main2627", P, 2, 1, "std", True, pool="top20", key=key, mm=nm)
            emit_slips("slips_main2627", P, 4, 1, "flex", True, pool="top20", key=key, mm=nm)
    # capacity table: S slips a day with legs reused at most u times
    cache = {}
    for struct, k in (("std", 2), ("flex", 3), ("flex", 4), ("flex", 5)):
        for S_ in (5, 10, 15, 20):
            for u in (1, 2, 3):
                N = int(np.ceil(S_ * k / u))
                N = max(N, k + 2)
                if N not in cache:
                    cache[N] = Pool(select(L, reg, "p_adj", N))
                ex = {"4flex_1.2": dict(one_miss4=1.2), "4flex_1.5": dict(one_miss4=1.5)} if k == 4 else None
                emit_slips("capacity", cache[N], k, u, struct, True, extra_scen=ex, risk=True, cap=S_, S=S_, N=N)

    # random-leg control at slip level: 100 random top-20 pools, 3 groupings each
    Rk = L[reg & np.isfinite(L.p_adj).to_numpy()]
    for struct, k in (("std", 2), ("flex", 4)):
        acc = {}
        for seed in range(int(os.environ.get("RSEEDS", "100"))):
            r_ = np.random.default_rng(1000 + seed).random(len(Rk))
            X = Rk.assign(r=r_).sort_values(["d", "r"]).drop_duplicates(["d", "nk"])
            X = X.assign(rk=X.groupby("d").cumcount() + 1)
            P = Pool(X[X.rk <= 20])
            S, DI, DR = build(P, k, 1, True, draws=3, seed=seed)
            for per, v in summarize(P, S, DI, DR, pay(P, S, struct), draws=3).items():
                acc.setdefault(per, []).append(v["roi"])
        for per, v in acc.items():
            emit("random_slips", struct=struct, k=k, period=per, mean=float(np.mean(v)), p5=float(np.percentile(v, 5)), p95=float(np.percentile(v, 95)), max=float(np.max(v)), seeds=len(v))

    # ---------------- 9: pooled / meta on flat top-10
    for N in (10, 20):
        X = graded(select(L, reg, "p_adj", N))
        est, var = [], []
        for s in SEASONS:
            Y = X[X.season == s]
            pnl = (Y.status == "W").to_numpy(float) / BE - 1
            day = pd.DataFrame({"d": Y.d.to_numpy(), "p": pnl, "n": 1.}).groupby("d").sum()
            r = day.p.sum() / day.n.sum()
            G = len(day)
            se = np.sqrt(G / (G - 1) * np.sum((day.p - r * day.n) ** 2)) / day.n.sum()
            est.append(r)
            var.append(se ** 2)
            emit("meta_season", N=N, season=s, roi=r * 100, se=se * 100, z=r / se, days=G)
        w = 1 / np.array(var)
        m = np.sum(w * est) / w.sum()
        se = np.sqrt(1 / w.sum())
        Qh = float(np.sum(w * (np.array(est) - m) ** 2))
        pnl = (X.status == "W").to_numpy(float) / BE - 1
        day = pd.DataFrame({"d": X.d.to_numpy(), "p": pnl, "n": 1.}).groupby("d").sum()
        lo, hi, pb = boot_ci(day.p.to_numpy(), day.n.to_numpy(), B=40000)
        z = m / se
        emit("meta", N=N, fixed_roi=m * 100, se=se * 100, lo=(m - 1.96 * se) * 100, hi=(m + 1.96 * se) * 100, z=z, p_one_sided=float(st.norm.sf(z)),
             Q=Qh, p_Q=float(st.chi2.sf(Qh, 2)), pooled_roi=float(pnl.mean() * 100), boot_lo=lo * 100, boot_hi=hi * 100, p_boot=pb,
             sidak={str(c): float(1 - (1 - st.norm.sf(z)) ** c) for c in (10, 50, 200, 1000, 10000)}, n_legs=len(X), n_days=len(day))
    save()


def save():
    if MOCK:
        log("mock: rows", len(OUT))
        return
    import psycopg
    conn = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True)
    with conn.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_udv_out (section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_udv_out")
        with cur.copy("COPY nba_research.x2_udv_out (section, row_no, data) FROM STDIN") as cp:
            for i, (s, d) in enumerate(OUT):
                cp.write_row((s, i, d))
        cur.execute("SELECT count(*), pg_total_relation_size('nba_research.x2_udv_out') FROM nba_research.x2_udv_out")
        log("saved rows, bytes", cur.fetchone())


if __name__ == "__main__":
    try:
        main()
    except Exception:
        import traceback
        traceback.print_exc()
        if OUT and not MOCK:
            save()
        raise
