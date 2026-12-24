#!/usr/bin/env python3
"""X2 VERIFY: independent attempt to break X2_FINAL_R1 (read-only; writes only nba_research.x2_verify_out).
Does NOT import research_x2_final; features/fit are re-derived here from the tables. env: STAGE=sample|all"""
import io, os, sys, json, time, signal
import numpy as np, pandas as pd, scipy.sparse as sp
from scipy.special import betainc, gammainc, expit
from scipy.stats import norm
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import research_x2_pricing as PR
STAGE = os.environ.get("STAGE", "sample"); REPS = int(os.environ.get("REPS", "200" if STAGE == "all" else "20"))
T0 = time.time(); OUT = []
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def emit(sec, rows):
    for r in rows:
        r = {k: (v.item() if isinstance(v, np.generic) else v) for k, v in r.items()}
        r = {k: (None if isinstance(v, float) and v != v else v) for k, v in r.items()}
        OUT.append((sec, len(OUT), json.dumps(r, default=str))); print("OUT", sec, json.dumps(r, default=str), flush=True)

import psycopg
C = psycopg.connect(os.environ["DATABASE_URL"], autocommit=True); C.execute("SET statement_timeout='600s'")
def q(sql):
    b = io.BytesIO()
    with C.cursor() as cur, cur.copy(f"COPY ({sql}) TO STDOUT (FORMAT csv, HEADER)") as cp:
        for x in cp: b.write(x)
    b.seek(0); return pd.read_csv(b, low_memory=False, keep_default_na=False, na_values=[""])

def save():
    with C.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_verify_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_verify_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_verify_out FROM STDIN") as cp:
            for r in OUT: cp.write_row((STAGE,) + r)

PROPMAP = dict(points="pts", rebounds="reb", assists="ast", threes_made="fg3m", threes_attempted="fg3a", steals="stl", blocks="blk",
    turnovers="tov", fga="fga", fgm="fgm", fta="fta", ftm="ftm", two_pointers_attempted="fg2a", two_pointers_attempts="fg2a",
    two_pointers_made="fg2m", oreb="oreb", dreb="dreb", personal_fouls="pf", pra="pra", pts_reb="pr", pts_ast="pa", reb_ast="ra",
    stocks="stocks", fantasy_points="fantasy", points_q1="pts_q1", rebounds_q1="reb_q1", assists_q1="ast_q1", threes_made_q1="fg3m_q1",
    points_h1="pts_h1", rebounds_h1="reb_h1", assists_h1="ast_h1", pra_h1="pra_h1", pra_q1="pra_q1")
PROPMAP["1h_pts_+_rebs_+_asts"] = "pra_h1"
COMBOS = dict(pra=dict(pts=1, reb=1, ast=1), pr=dict(pts=1, reb=1), pa=dict(pts=1, ast=1), ra=dict(reb=1, ast=1), stocks=dict(stl=1, blk=1),
    fantasy=dict(pts=1, reb=1.2, ast=1.5, stl=3, blk=3, tov=-1))
AVCOL = dict(pts="x_pts", reb="x_reb", ast="x_ast", fg3m="x_fg3m", fga="x_fga", fta="x_fta", tov="x_tov")
FAM = ["points", "rebounds", "assists", "threes", "combo", "defense", "fantasy", "period", "other"]
FAMOF = dict(pts=0, reb=1, ast=2, fg3m=3, fg3a=3, pra=4, pr=4, pa=4, ra=4, stl=5, blk=5, stocks=5, fantasy=6)
LT = ["regular", "goblin", "demon", "higher", "lower", "higher_alt", "lower_alt", "alternate"]
APPS = ["prizepicks", "underdog", "sleeper", "betr", "fliff", "fliff_sb", "pick6"]

def arr(s, n): return np.array([np.fromstring(x[1:-1].replace("NULL", "nan"), sep=",") for x in s], float).reshape(len(s), n)
def init():
    global PROPS, PIDX, ISG, NP, CALD
    PROPS = q("SELECT prop_id, prop, dist FROM nba_research.x2_base2_props ORDER BY prop_id")
    PIDX = {p: i for i, p in enumerate(PROPS.prop)}; ISG = (PROPS.dist == "gamma").values; NP = len(PROPS)
    CALT = q("SELECT prop_id, month, mu_bin, mu_from, g FROM nba_research.x2_base2_cal ORDER BY 1,2,3")
    CALD = {k: (v.mu_from.values.astype(float), arr(v.g, 51)) for k, v in CALT.groupby(["prop_id", "month"])}

LEGSQL = ("SELECT game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books, "
          "won, is_home, void_reason, snapshot_ts snap, late_capture late, game_id FROM nba_research.x2_legs WHERE {w} AND playable AND line_type<>'promo'")
def load(where, outcomes=True):
    s = LEGSQL.format(w=where)
    if not outcomes: s = s.replace("won, is_home, void_reason,", "is_home,")
    L = q(s).sort_values(["d", "app", "nk", "prop", "line", "side", "lt"], kind="stable").reset_index(drop=True)
    b = q(f"SELECT game_date d, player_id pid, exp_min, mean, phi FROM nba_research.x2_base2 WHERE {where} ORDER BY 1,2").drop_duplicates(["d", "pid"]).reset_index(drop=True)
    a = q(f"SELECT game_date d, player_id pid, e_min, x_pts, x_reb, x_ast, x_fg3m, x_fga, x_fta, x_tov FROM nba_research.x2_avail_minutes WHERE cut=2 AND {where}").drop_duplicates(["d", "pid"])
    B = dict(d=b.d.values, pid=b.pid.values.astype(float), em=b.exp_min.values.astype(float), mean=arr(b["mean"], NP), phi=arr(b["phi"], NP), av=a.reset_index(drop=True))
    return L, B

def cdf(isg, mu, phi, k):
    mu = np.maximum(mu, .01); out = np.zeros(len(mu))
    if isg.any(): out[isg] = gammainc(mu[isg] / phi[isg], np.maximum(k[isg], 1e-6) / phi[isg])
    n = ~isg
    if n.any():
        m, f, kk = mu[n], np.maximum(phi[n], 1.02), np.floor(k[n] + 1e-9)
        out[n] = np.where(kk < 0, 0., betainc(m / (f - 1), np.maximum(kk, 0) + 1, 1 / f))
    return out
def pover(isg, mu, phi, line, G=None):
    def g(u):
        if G is None: return u
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i; r = np.arange(len(u))
        return G[r, i] * (1 - f) + G[r, i + 1] * f
    integer = (np.abs(line - np.round(line)) < 1e-6) & ~isg
    hi = g(cdf(isg, mu, phi, line)); lo = np.where(integer, g(cdf(isg, mu, phi, line - 1)), hi)
    return np.clip((1 - hi) / np.maximum(1 - hi + lo, 1e-6), .001, .999)
def mu_of(isg, phi, line, p):
    lo = np.full(len(p), np.log(.01)); hi = np.full(len(p), np.log(300.))
    for _ in range(30):
        m = (lo + hi) / 2; up = pover(isg, np.exp(m), phi, line) < p
        lo = np.where(up, m, lo); hi = np.where(up, hi, m)
    return np.exp((lo + hi) / 2)
def lg(p): p = np.clip(p, .002, .998); return np.log(p / (1 - p))

def features(L, B, PHID):
    L["bp"] = L.prop.map(PROPMAP)
    lt = L["lt"].astype(str).values.copy(); alt = L.is_alt.astype(str).isin(["t", "True", "true"]).values
    for a, b in (("higher_payout", "higher"), ("lower_payout", "lower")):
        s = lt == a; lt[s] = np.where(alt[s], b + "_alt", b)
    lt = np.where((lt == "regular") & alt, "alternate", lt)
    L["ltype"] = lt; L["lt_i"] = pd.Series(lt, index=L.index).map({k: i for i, k in enumerate(LT)}).fillna(7).astype(np.int8)
    bpv = L.bp.astype(object).where(L.bp.notna(), None).values
    L["fam_i"] = np.array([8 if b is None else 7 if b.endswith(("_q1", "_q2", "_q3", "_q4", "_h1", "_h2")) else FAMOF.get(b, 8) for b in bpv], np.int8)
    L["app_i"] = L.app.map({a: i for i, a in enumerate(APPS)}).fillna(7).astype(np.int8)
    over = (L.side == "O").values
    key = ["d", "nk", "prop", "line"]
    U = L[key + ["pid", "bp"]].drop_duplicates(key).reset_index(drop=True)
    ui = pd.MultiIndex.from_frame(U[key]).get_indexer(pd.MultiIndex.from_frame(L[key])); L["ui"] = ui; n = len(U)
    pi_s = U.bp.map(PIDX); pi = pi_s.fillna(0).astype(int).values
    upk = pd.MultiIndex.from_arrays([U.d.values, U.pid.values.astype(float)])
    bi = pd.MultiIndex.from_arrays([B["d"], B["pid"]]).get_indexer(upk)
    has = (bi >= 0) & pi_s.notna().values
    mu = np.full(n, np.nan); phi = np.full(n, np.nan)
    mu[has] = B["mean"][bi[has], pi[has]]; phi[has] = B["phi"][bi[has], pi[has]]
    has &= np.isfinite(mu) & np.isfinite(phi)
    isg = ISG[pi]; line = U.line.values.astype(float)
    G = np.tile(np.linspace(0, 1, 51), (n, 1)); hidx = np.flatnonzero(has)
    for (p, m), ix in pd.DataFrame({"p": pi[has], "m": U.d.str[:7].values[has]}).groupby(["p", "m"]).indices.items():
        if (p, m) in CALD:
            fr, maps = CALD[(p, m)]; r = hidx[ix]; G[r] = maps[np.clip(np.searchsorted(fr, mu[r], side="right") - 1, 0, len(fr) - 1)]
    av = B["av"]; ai = pd.MultiIndex.from_arrays([av.d.values, av.pid.values.astype(float)]).get_indexer(upk)
    adj = mu.copy(); r = np.flatnonzero(has & (ai >= 0))
    if len(r):
        ratio = np.clip(av.e_min.values[ai[r]] / np.maximum(B["em"][bi[r]], 1.), .5, 1.8)
        x = np.ones(len(r)); bps = U.bp.values[r].astype(str)
        for p in np.unique(bps):
            s = bps == p; rs = r[s]
            if p in AVCOL: x[s] = av[AVCOL[p]].values[ai[rs]]; continue
            parts = COMBOS.get(p)
            if parts is None and p.startswith("pra_"): parts = {f"{k}_{p[4:]}": 1 for k in ("pts", "reb", "ast")}
            if parts is None: parts = {p: 1}
            num = 0.; den = 0.
            for k, w in parts.items():
                base = k.split("_")[0]; mk = B["mean"][bi[rs], PIDX[k]] if k in PIDX else 0.
                xx = av[AVCOL[base]].values[ai[rs]] if base in AVCOL else 1.
                num = num + w * mk * xx; den = den + w * mk
            x[s] = np.where(np.abs(den) > 1e-6, num / np.where(den == 0, 1, den), 1.)
        v = mu[r] * ratio * np.clip(np.nan_to_num(x, nan=1.), .7, 1.4); adj[r] = np.where(np.isfinite(v), v, mu[r])
    pco = np.full(n, np.nan); pad = np.full(n, np.nan)
    if has.any():
        pco[has] = pover(isg[has], mu[has], phi[has], line[has], G[has]); pad[has] = pover(isg[has], adj[has], phi[has], line[has], G[has])
    pm = L.p_mkt.values.astype(float)
    T = pd.DataFrame(dict(d=L.d.values, nk=L.nk.values, prop=L["prop"].values, line=L.line.values, po=np.where(over, pm, 1 - pm), reg=(L.ltype == "regular").values))
    k3 = ["d", "nk", "prop"]
    pl = T[np.isfinite(T.po)].groupby(k3 + ["line"], sort=True).po.mean().reset_index()
    pl["dist"] = (pl.po - .5).abs().round(6)
    anc = pl.sort_values(k3 + ["dist", "line"], kind="stable").drop_duplicates(k3)
    cons = T[T.reg].drop_duplicates(k3 + ["line"]).groupby(k3).line.median().rename("cline").reset_index()
    X = U[key].merge(pl[key + ["po"]], on=key, how="left").merge(anc[k3 + ["line", "po"]].rename(columns=dict(line="aline", po="apo")), on=k3, how="left").merge(cons, on=k3, how="left")
    assert len(X) == n
    phu = np.where(has, phi, U.bp.map(PHID).values.astype(float)); phu = np.where(np.isfinite(phu), phu, 2.0)
    exact = np.isfinite(X.po.values); lad = ~exact & np.isfinite(X.aline.values); con = ~exact & ~lad & np.isfinite(X.cline.values)
    at = np.where(exact, 0, np.where(lad, 1, np.where(con, 2, 3))).astype(np.int8)
    xm = np.zeros(n); xm[exact] = lg(X.po.values[exact])
    for sel, al, ap in ((lad, X.aline.values, X.apo.values), (con, X.cline.values, np.full(n, .5))):
        s = sel & pi_s.notna().values
        if s.any():
            mm = mu_of(isg[s], phu[s], al[s].astype(float), ap[s].astype(float)); xm[s] = lg(pover(isg[s], mm, phu[s], line[s]))
        at[sel & ~s] = 3
    xc = np.where(has, lg(np.nan_to_num(pco, nan=.5)), xm); xa = np.where(has, lg(np.nan_to_num(pad, nan=.5)), xm)
    sd = np.sqrt(np.maximum(adj, .05) * np.maximum(np.nan_to_num(phi, nan=2.), 1.02))
    z = np.where(has, np.clip((line - adj) / sd, -4, 4), 0.)
    cgap = np.where(np.isfinite(X.cline.values) & has, np.clip((line - X.cline.values) / sd, -4, 4), 0.)
    for nm, v in (("has", has), ("at", at), ("xm", xm), ("xc", xc), ("xa", xa), ("z", z), ("cgap", cgap), ("p_adj", pad)): L[nm] = v[ui]
    m = L.mult.values.astype(float); app = L.app.values
    use = L.mult_src.isin(["captured", "price_derived"]).values & np.isfinite(m) & (m > 0) & (app != "prizepicks") & (app != "pick6")
    qq = np.where(app == "underdog", .5 / np.where(use, m, 1), 1 / np.where(use, m, 1)); qq = np.where(use, np.clip(qq, .01, .98), np.nan)
    A = pd.DataFrame(dict(a=L.app_i.values, u=ui, qo=np.where(over, qq, np.nan), qu=np.where(~over, qq, np.nan))).groupby(["a", "u"])[["qo", "qu"]].transform("max")
    pair = np.isfinite(A.qo.values) & np.isfinite(A.qu.values)
    xap = np.where(pair, lg(A.qo.values / (A.qo.values + A.qu.values)), np.where(use, np.where(over, 1, -1) * lg(qq), 0.))
    L["xap"] = np.nan_to_num(xap); L["pair"] = pair.astype(float); L["unp"] = np.where(use & ~pair, np.where(over, 1., -1.), 0.)
    L["hp_ok"] = L.has.values | (L["at"].values != 3)
    return L

def Xc(L):
    none = L["at"].values == 3; hb = L.has.values.astype(bool); xm = np.where(none, 0., L.xm.values)
    return np.column_stack([np.ones(len(L)), xm, np.where(hb, L.xa.values, 0.) - np.where(none, 0., np.where(hb, xm, 0.)), np.where(hb, L.xc.values - L.xa.values, 0.),
        L.xap.values * L.pair.values, L.pair.values, np.where(L.unp.values != 0, L.xap.values, 0.), L.unp.values, np.where(hb, L.z.values, 0.), L.cgap.values])
def keys(L):
    g1 = L.lt_i.values.astype(int) * 10 + L["at"].values.astype(int); return g1, g1 * 100 + L.fam_i.values.astype(int)
def newton(X, y, w, prior, lam, start=None, it=12):
    b = (prior if start is None else start).copy(); P = np.eye(len(prior)) * lam
    for _ in range(it):
        p = expit(X @ b); g = X.T @ (w * (p - y)) + lam * (b - prior); H = (X * (w * p * (1 - p))[:, None]).T @ X + P
        s = np.linalg.solve(H, g); m = np.abs(s).max()
        if m > 2: s *= 2 / m
        b -= s
        if m < 1e-5: break
    return b
def grp(k):
    o = np.argsort(k, kind="stable"); u, s = np.unique(k[o], return_index=True)
    return {int(a): o[i:j] for a, i, j in zip(u, s, list(s[1:]) + [len(k)])}
def apply(L, par):
    X = Xc(L); g1, g2 = keys(L); out = np.empty(len(L))
    for k, ix in grp(g2).items():
        b = par["2"].get(str(k))
        if b is None: b = par["1"].get(str(k // 100))
        if b is None: b = par["g"]
        out[ix] = expit(X[ix] @ np.asarray(b))
    return out

def season(d): return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))
RNG = np.random.default_rng(20261224)

def be_all(L):
    """study's break-even convention, computed here from the pricing module's slip payouts."""
    app = L.app.values; lt = L.ltype.values; m = L.mult.values.astype(float); mm = L.mult_model.values.astype(float)
    be = np.full(len(L), np.nan); pp = app == "prizepicks"
    be[pp & (lt == "regular")] = 6 ** (-1 / 3)
    alt = pp & np.isin(lt, ["goblin", "demon"]); f = np.where(np.isfinite(m), m, mm)
    cache = {}
    for i in np.flatnonzero(alt & np.isfinite(f) & (f > 0)):
        k = (lt[i], round(float(f[i]), 3))
        if k not in cache:
            legs = [dict(line_type=k[0], mult=k[1], side="more", game_id=j, player=j) for j in range(3)]
            cache[k] = PR.slip_payout("prizepicks", "power", legs, ["hit"] * 3) ** (-1 / 3)
        be[i] = cache[k]
    for a, v in (("underdog", 6.5 ** (-1 / 3)), ("sleeper", 1.), ("fliff", 1.)):
        s = (app == a) & np.isfinite(m) & (m > 0); be[s] = v / m[s]
    be[(app == "betr") & (lt == "regular")] = 6 ** (-1 / 3)
    return be

# ================================================================ main
def main():
    signal.alarm(int(os.environ.get("MAX_MIN", "28")) * 60)
    init()
    P = q("SELECT data::text d FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month'")
    P = [json.loads(x) for x in P.d]; PAR = {p["month"]: p for p in P}; PHID = P[-1]["phid"]
    log("stored params months", sorted(PAR), "design", P[-1]["design"])
    ch = q("SELECT data::text d FROM nba_research.x2_final_out WHERE section='chosen'"); log("chosen", ch.d.tolist())
    where = "game_date BETWEEN '2024-10-01' AND '2026-12-31'" if STAGE == "all" else "game_date BETWEEN '2026-10-20' AND '2026-11-20'"
    raw, B = load(where); log("loaded legs", len(raw), "base", len(B["d"]), "avail", len(B["av"]))
    L = features(raw, B, PHID); del raw; log("features", len(L))
    L["y"] = L.won.astype(float); L["mon"] = L.d.str[:7]; L["season"] = season(L.d.values); over = (L.side == "O").values
    # ---------------- HP with the STORED per-month parameters
    po = np.full(len(L), np.nan)
    for m, ix in L.groupby("mon").indices.items():
        if m in PAR: po[ix] = apply(L.iloc[ix], PAR[m]["c"])
    L["po"] = po; L["hp"] = np.where(L.hp_ok, np.where(over, po, 1 - po), np.nan); L["be"] = be_all(L)
    log("stored-param HP done")
    # ---------------- independent refit (walk-forward, mine) and coefficient comparison
    E = L[L.hp_ok & L.won.notna()].sort_values("d", kind="stable")
    Ei = E.index.values; yo = np.where(E.side == "O", E.y, 1 - E.y).astype(float)
    w = 1 / E.groupby("ui").ui.transform("size").values
    X = Xc(E); g1, g2 = keys(E); day = E.d.values; months = sorted(set(E.mon))
    pri = np.zeros(X.shape[1]); pri[1] = 1; warm = {"g": None, "1": {}, "2": {}}; mine = np.full(len(E), np.nan); diffs = []
    start = 2 if STAGE == "all" else 1
    for m in months[start:]:
        s = int(np.searchsorted(day, m + "-01")); e = int(np.searchsorted(day, m + "-32"))
        g = newton(X[:s], yo[:s], w[:s], pri, 300., warm["g"]); par = {"g": g, "1": {}, "2": {}}
        for k, ix in grp(g1[:s]).items(): par["1"][str(k)] = newton(X[ix], yo[ix], w[ix], g, 300., warm["1"].get(str(k)))
        for k, ix in grp(g2[:s]).items(): par["2"][str(k)] = newton(X[ix], yo[ix], w[ix], par["1"].get(str(k // 100), g), 300., warm["2"].get(str(k)))
        warm = par; mine[s:e] = apply(E.iloc[s:e], par)
        if m in PAR and STAGE == "all":
            st = PAR[m]["c"]; d = max([np.abs(np.asarray(st["g"]) - g).max()] + [np.abs(np.asarray(v) - par["2"][k]).max() for k, v in st["2"].items() if k in par["2"]])
            diffs.append(dict(month=m, train_rows=s, max_train_date=str(day[s - 1]), max_coef_diff=float(d), cells_stored=len(st["2"]), cells_mine=len(par["2"]),
                              max_hp_diff=float(np.nanmax(np.abs(mine[s:e] - L.po.values[Ei[s:e]])))))
    emit("refit_vs_stored", diffs); log("independent refit done")
    # ---------------- simple independent model: market + baseline + line type/anchor, app, family offsets (ridge, sparse)
    none = E["at"].values == 3; xm = np.where(none, 0., E.xm.values); xd = np.where(E.has, E.xa.values - xm, 0.)
    base = np.column_stack([np.ones(len(E)), xm, xd])
    blocks = [sp.csr_matrix(base)]
    for code, K in ((E.lt_i.values * 4 + E["at"].values, 32), (E.app_i.values, 8), (E.fam_i.values, 9)):
        D = sp.csr_matrix((np.ones(len(E)), (np.arange(len(E)), code.astype(int))), shape=(len(E), K))
        blocks += [D.multiply(base[:, [j]]).tocsr() for j in range(3)]
    Z = sp.hstack(blocks).tocsr(); pr0 = np.zeros(Z.shape[1]); pr0[1] = 1; lam = np.full(Z.shape[1], 100.); lam[:3] = 1.
    b = pr0.copy(); simple = np.full(len(E), np.nan)
    for m in months[start:]:
        s = int(np.searchsorted(day, m + "-01")); e = int(np.searchsorted(day, m + "-32")); A = Z[:s]
        for _ in range(8):
            p = expit(A @ b); g = A.T @ (w[:s] * (p - yo[:s])) + lam * (b - pr0)
            H = (A.T @ A.multiply((w[:s] * p * (1 - p))[:, None])).toarray() + np.diag(lam)
            st = np.linalg.solve(H, g); mx = np.abs(st).max(); b = b - (st * 2 / mx if mx > 2 else st)
            if mx < 1e-4: break
        simple[s:e] = expit(Z[s:e] @ b)
    L["hp2"] = np.nan; L.loc[Ei, "hp2"] = np.where(E.side == "O", simple, 1 - simple)
    del Z, blocks, X; log("simple model done")
    L["mkt"] = np.where(L["at"].values == 3, np.nan, expit(np.where(over, L.xm.values, -L.xm.values)))
    L["bas"] = np.where(over, L.p_adj, 1 - L.p_adj)
    po_m = np.where(L["at"].values == 3, -1., np.floor(expit(L.xm.values) * 10)); L["pdec"] = po_m.astype(np.int8)
    L["grp"] = np.where(L.ltype.isin(["regular", "higher", "lower"]), "main", np.where(L.ltype.isin(["goblin", "demon"]), L.ltype, "alt"))
    # calibration of my replication
    Eh = L[L.hp_ok & L.won.notna() & np.isfinite(L.po)]
    for nm in ("hp", "hp2", "mkt", "bas"):
        for sea, g in Eh.groupby("season"):
            z = g[np.isfinite(g[nm])]; p = np.clip(z[nm].values, 1e-4, 1 - 1e-4); y = z.y.values
            emit("logloss", [dict(model=nm, season=sea, n=len(z), ll=round(float(-(y*np.log(p)+(1-y)*np.log(1-p)).mean()), 5))])
    if STAGE == "all": leak_truncation(L, PAR, PHID)
    timing(L)
    bands(L)
    save(); log("saved bands")
    multiple(L)
    save(); log("done")

def leak_truncation(L, PAR, PHID):
    dates = sorted(d for d in L.d.unique() if d[:7] in PAR); pick = sorted(RNG.choice(dates, 20, replace=False))
    out = []
    for dt in pick:
        raw, B = load(f"game_date='{dt}'", outcomes=False); S = features(raw, B, PHID)
        S["po"] = apply(S, PAR[dt[:7]]["c"]); F = L[L.d == dt]
        k = ["app", "nk", "prop", "line", "side", "ltype"]
        j = F[k + ["po", "hp_ok", "xm", "xa", "at"]].merge(S[k + ["po", "hp_ok", "xm", "xa", "at"]], on=k, how="outer", suffixes=("_full", "_cut"))
        out.append(dict(date=dt, legs_full=len(F), legs_cut=len(S), matched=int((j.po_full.notna() & j.po_cut.notna()).sum()),
                        max_hp_diff=float((j.po_full - j.po_cut)[j.hp_ok_full == True].abs().max()), max_xm=float((j.xm_full - j.xm_cut).abs().max()),
                        max_xa=float((j.xa_full - j.xa_cut).abs().max()), at_mismatch=int((j.at_full != j.at_cut).sum())))
    emit("truncation", out); log("truncation done")

def timing(L):
    r = q("SELECT game_date d, game_id::text gid, team, report_ts FROM nba_research.x2_avail_team WHERE cut='atline' AND report_ts IS NOT NULL")
    r["report_ts"] = pd.to_datetime(r.report_ts, utc=True, format="ISO8601"); r = r.groupby("gid").report_ts.max()
    x = L[["app", "season", "game_id", "snap", "late"]].copy(); x["snap"] = pd.to_datetime(x.snap, utc=True, format="ISO8601")
    gid = x.game_id.astype(str).str.replace(r"\.0$", "", regex=True)
    x["rep"] = pd.to_datetime(gid.str.lstrip("0").map({str(k).lstrip("0"): v for k, v in r.items()}), utc=True)
    x["lag"] = (x.rep - x.snap).dt.total_seconds() / 60
    g = x.dropna(subset=["lag"]).groupby(["season", "app"]).lag.agg(n="size", after=lambda s: float((s > 0).mean()), after30=lambda s: float((s > 30).mean()), worst="max").reset_index()
    emit("timing_injury_report_after_leg_snapshot", g.to_dict("records"))
    emit("late_capture", L.groupby(["season", "app"]).late.apply(lambda s: float(s.astype(str).str[0].isin(["t", "T"]).mean())).rename("share_late").reset_index().to_dict("records"))
    # sportsbook price time vs app board time (chosen capture = latest before first tip, approximated per date)
    a = L.copy(); a["snap"] = pd.to_datetime(a.snap, utc=True, format="ISO8601")
    a = a.groupby(["d", "app"]).snap.median().unstack()
    out = []
    for lo, hi in (("2024-10-01", "2025-07-01"), ("2025-07-01", "2026-07-01"), ("2026-07-01", "2027-01-01")):
        if STAGE != "all" and lo < "2026": continue
        bk = q("WITH ft AS (SELECT game_date, min(commence_time) t FROM nba_market.board_snapshots WHERE snapshot_label='window' AND game_date>='%s' AND game_date<'%s' AND bookmaker IN ('pinnacle','draftkings','fanduel') GROUP BY 1) "
               "SELECT s.game_date d, s.bookmaker book, max(CASE WHEN s.event_id LIKE 'live-%%' THEN s.fetched_at ELSE s.snapshot_ts END) t FROM nba_market.board_snapshots s JOIN ft USING (game_date) "
               "WHERE s.snapshot_label='window' AND s.game_date>='%s' AND s.game_date<'%s' AND s.bookmaker IN ('pinnacle','draftkings','fanduel','betmgm','bovada','novig','prophetx') "
               "AND (CASE WHEN s.event_id LIKE 'live-%%' THEN s.fetched_at ELSE s.snapshot_ts END) < ft.t GROUP BY 1,2" % (lo, hi, lo, hi))
        bk["t"] = pd.to_datetime(bk.t, utc=True, format="ISO8601"); bk = bk.groupby("d").t.max()
        for app in a.columns:
            d = ((bk.reindex(a.index) - a[app]).dt.total_seconds() / 60).dropna()
            if len(d): out.append(dict(season=season(np.array([lo]))[0], app=app, days=len(d), median_min=float(d.median()), p90_min=float(d.quantile(.9)), share_over_5min=float((d > 5).mean())))
    emit("timing_book_minus_app_minutes", out)
    # PrizePicks captured quotes vs board time
    m = q("SELECT (quoted_at AT TIME ZONE 'America/New_York')::date d, min(quoted_at) qmin, max(quoted_at) qmax, count(*) n FROM nba_market.pp_mined_leg GROUP BY 1")
    s = L[(L.app == "prizepicks") & (L.mult_src == "captured") & L.ltype.isin(["goblin", "demon"])]
    sn = pd.to_datetime(s.snap, utc=True, format="ISO8601").groupby(s.d).median()
    j = m.set_index("d").join(sn.rename("snap"), how="inner")
    emit("timing_pp_quotes", [dict(days=len(j), days_first_quote_after_board=int((pd.to_datetime(j.qmin, utc=True, format="ISO8601") > j.snap).sum()), captured_legs=len(s))])
    emit("pp_model_versions", q("SELECT model_version, price_source, min(game_date) a, max(game_date) b, count(*) n FROM nba_market.pp_leg_price GROUP BY 1,2").to_dict("records"))
    log("timing done")

BANDS = [("B1_pp_allU20", "prizepicks", "main", "ALL", "U", "hp", 20), ("B2_pp_rebU7", "prizepicks", "main", "rebounds", "U", "hp", 7),
         ("B3_pp_demon3O3", "prizepicks", "demon", "threes_made", "O", "hp", 3), ("B4_betr_allU5", "betr", "main", "ALL", "U", "hp", 5),
         ("B5_ud_allU15", "underdog", "main", "ALL", "U", "score", 15)]

def topn(S, key, N):
    S = S.assign(k=S[key].fillna(-1e9)).sort_values(["d", "k", "nk", "line"], ascending=[True, False, True, True], kind="stable")
    S = S.drop_duplicates(["d", "nk"]); return S[S.groupby("d").cumcount() < N]
def boot(S, ret, n=4000):
    g = pd.DataFrame(dict(d=S.d.values, r=ret)).groupby("d").r.agg(["sum", "size"]); s = g["sum"].values; c = g["size"].values
    ix = RNG.integers(0, len(s), (n, len(s))); v = s[ix].sum(1) / c[ix].sum(1); return float(np.quantile(v, .025)), float(np.quantile(v, .975))
def stat(S, extra, ci=True):
    y = S.y.values; be = S.be.values; r = np.where(np.isfinite(y), np.nan_to_num(y) / be - 1, 0.); g = np.isfinite(y)
    d = dict(extra, n=int(len(S)), days=int(S.d.nunique()), per_day=round(len(S) / max(S.d.nunique(), 1), 1), graded=int(g.sum()), void_share=round(float(1 - g.mean()), 4),
             hit=round(float(y[g].mean()), 4) if g.any() else None, be=round(float(be.mean()), 4), roi=round(float(r.mean()), 4))
    if ci and len(S) > 20: d["lo95"], d["hi95"] = [round(v, 4) for v in boot(S, r)]
    return d

def shuffle_reps(groups, y, reps):
    """permute y within groups; returns (len(y), reps)."""
    o0 = np.argsort(groups, kind="stable"); out = np.empty((len(y), reps), np.float32)
    for k in range(reps):
        o = np.argsort(groups + RNG.random(len(y)) * .999, kind="stable"); out[o0, k] = y[o]
    return out

def bands(L):
    S0 = L[np.isfinite(L.be) & (L.app != "fliff_sb") & np.isfinite(L.po) & L.hp_ok].copy()
    S0["score"] = S0.hp / S0.be - 1; S0["score2"] = S0.hp2 / S0.be - 1; S0["mkts"] = S0.mkt / S0.be - 1; S0["bass"] = S0.bas / S0.be - 1
    for name, app, gp, prop, side, rank, N in BANDS:
        C_ = S0[(S0.app == app) & (S0.grp == gp) & (S0.side == side)]
        if prop != "ALL": C_ = C_[C_.prop == prop]
        V = C_[C_.won.notna()]                                    # study's convention: voids removed before ranking
        if not len(V): continue
        sc = rank == "score"
        sel = {"study_hp": topn(V, rank, N), "simple_model": topn(V[np.isfinite(V.hp2)], "score2" if sc else "hp2", N),
               "market_only": topn(V, "mkts" if sc else "mkt", N), "baseline_only": topn(V, "bass" if sc else "bas", N),
               "live_rule_voids_kept": topn(C_, rank, N)}
        for k, T in sel.items():
            for sea, g in T.groupby("season"): emit("bands", [stat(g, dict(band=name, sel=k, season=sea))])
        T = sel["study_hp"]
        # (iii) random pick of the same side / cell, same N, same days
        R = V.drop_duplicates(["d", "nk", "line"]).copy()
        acc = {s: [] for s in V.season.unique()}
        R = R.assign(ret=R.y / R.be - 1)
        codes = pd.factorize(R.d)[0]; nk = pd.factorize(R.d + "|" + R.nk)[0]; rets = R.ret.values; yy = R.y.values; seas = R.season.values
        hits = {s: [] for s in acc}
        for rep in range(500):
            o = np.lexsort((RNG.random(len(R)), codes)); first = np.unique(nk[o], return_index=True)[1]; o = o[np.sort(first)]
            c = codes[o]; st = np.r_[0, np.flatnonzero(np.diff(c)) + 1]; pos = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)])); o = o[pos < N]
            for s in acc:
                m = seas[o] == s; acc[s].append(rets[o][m].mean()); hits[s].append(yy[o][m].mean())
        for s in acc:
            obs = float((T[T.season == s].y / T[T.season == s].be - 1).mean())
            emit("control_random", [dict(band=name, season=s, obs_roi=round(obs, 4), rand_roi=round(float(np.mean(acc[s])), 4), rand_p95=round(float(np.quantile(acc[s], .95)), 4),
                                        rand_hit=round(float(np.mean(hits[s])), 4), p=round(float((np.sum(np.array(acc[s]) >= obs) + 1) / 501), 4))])
        # (iv) same-price shuffle: outcomes permuted within app x day-pool x prop x ltype x side x mult bucket x price decile
        for lbl, cols in (("same_price_day", ["d", "prop", "ltype", "beb", "pdec"]), ("same_price_month", ["mon", "prop", "ltype", "beb", "pdec"]),
                          ("same_price_day_allprops", ["d", "ltype", "beb", "pdec"])):
            W = V.assign(beb=(V.be / .02).round())
            gid = W.groupby(cols, sort=False).ngroup().values.astype(float)
            yr = shuffle_reps(gid, W.y.values.astype(np.float32), 300)
            pos = W.index.get_indexer(T.index)
            for s in T.season.unique():
                m = (T.season == s).values; be = T.be.values[m]
                v = (yr[pos[m]] / be[:, None] - 1).mean(0); obs = float((T.y.values[m] / be - 1).mean())
                emit("control_shuffle", [dict(band=name, kind=lbl, season=s, obs_roi=round(obs, 4), null_roi=round(float(v.mean()), 4), null_p95=round(float(np.quantile(v, .95)), 4),
                                             p=round(float((np.sum(v >= obs - 1e-9) + 1) / 301), 4))])
        stability(name, app, side, gp, T, V)
        payouts(name, app, T, V, rank, N)
    log("bands done")

def stability(name, app, side, gp, T, V):
    T = T.assign(ret=T.y / T.be - 1)
    for s, g in T.groupby("season"):
        for m, h in g.groupby("mon"): emit("stab_month", [dict(band=name, season=s, month=m, n=len(h), hit=round(float(h.y.mean()), 4), roi=round(float(h.ret.mean()), 4))])
        for hm, h in g.groupby(g.is_home.astype(str)): emit("stab_home", [dict(band=name, season=s, is_home=hm, n=len(h), hit=round(float(h.y.mean()), 4), roi=round(float(h.ret.mean()), 4))])
        for pr, h in g.groupby("prop"):
            if len(h) >= .03 * len(g): emit("stab_prop", [dict(band=name, season=s, prop=pr, ltypes=h.ltype.value_counts().to_dict(), share=round(len(h) / len(g), 3), hit=round(float(h.y.mean()), 4), roi=round(float(h.ret.mean()), 4))])
        day = g.groupby("d").ret.sum().sort_values(ascending=False)
        for k in (0, 3, 5):
            h = g[~g.d.isin(day.index[:k])]; emit("stab_dropbest", [dict(band=name, season=s, dropped_days=k, n=len(h), roi=round(float(h.ret.mean()), 4))])
        A = V[(V.season == s) & V.d.isin(g.d.unique())]
        emit("tilt", [dict(band=name, season=s, all_legs_same_side_n=len(A), all_hit=round(float(A.y.mean()), 4), all_roi=round(float((A.y / A.be - 1).mean()), 4),
                           band_hit=round(float(g.y.mean()), 4), band_roi=round(float(g.ret.mean()), 4), players_all_hit=round(float(A.drop_duplicates(["d", "nk"]).y.mean()), 4))])

def bkev(table, n):
    lo, hi = 0., 1.
    from math import comb
    for _ in range(60):
        p = (lo + hi) / 2; ev = sum(comb(n, h) * p ** h * (1 - p) ** (n - h) * v for h, v in table.items())
        lo, hi = (p, hi) if ev < 1 else (lo, p)
    return hi
STRUCT = {"prizepicks": {**{f"power{n}": ({n: v}, n) for n, v in {2: 3, 3: 6, 4: 10, 5: 20, 6: 37.5}.items()},
          **{f"flex{n}": (t, n) for n, t in {3: {3: 3, 2: 1}, 4: {4: 6, 3: 1.5}, 5: {5: 10, 4: 2, 3: .4}, 6: {6: 25, 5: 2, 4: .4}}.items()}},
    "betr": {**{f"perfect{n}_allLESS": ({n: v}, n) for n, v in {2: 2.75, 3: 5.5, 4: 9, 5: 18, 6: 31.5}.items()},
             **{f"perfect{n}_normal": ({n: v}, n) for n, v in {2: 3, 3: 6, 4: 10, 5: 20, 6: 35}.items()},
             "flex3_allLESS": ({3: 2.75, 2: 1}, 3), "flex5_allLESS": ({5: 9, 4: 1.75, 3: .25}, 5), "flex6_allLESS": ({6: 18, 5: 1.25, 4: 1}, 6)},
    "underdog": {**{f"std{n}_now": ({n: v}, n) for n, v in {2: 3.5, 3: 6.5, 4: 12, 5: 20, 6: 35}.items()},
                 **{f"std{n}_old_ASSUMED": ({n: v}, n) for n, v in {2: 3, 3: 6, 4: 10, 5: 20}.items()}}}

def payouts(name, app, T, V, rank, N):
    if name != "B3_pp_demon3O3":
        for st, (tab, n) in STRUCT[app].items():
            be = bkev(tab, n)
            for s, g in T.groupby("season"):
                eff = g.mult.values.astype(float) if app == "underdog" else np.ones(len(g))
                r = g.y.values * eff / be - 1; lo, hi = boot(g, r)
                emit("structures", [dict(band=name, structure=st, season=s, per_leg_be=round(be, 4), hit=round(float(g.y.mean()), 4), roi=round(float(r.mean()), 4), lo95=round(lo, 4), hi95=round(hi, 4))])
        return
    T = T.assign(cap=(T.mult_src == "captured"))
    for s, g in T.groupby("season"):
        emit("demon_source", [dict(season=s, n=len(g), captured=int(g.cap.sum()), modelled=int((g.mult_src == "modelled").sum()),
            mean_model_all=round(float(g.mult_model.mean()), 3), mean_real_on_captured=round(float(g.mult[g.cap].mean()), 3) if g.cap.any() else None,
            mean_model_on_captured=round(float(g.mult_model[g.cap].mean()), 3) if g.cap.any() else None, hit_captured=round(float(g.y[g.cap].mean()), 4) if g.cap.any() else None)])
        h = g[g.cap]
        if len(h):
            emit("demon_real", [stat(h, dict(season=s, set="band legs with a real quote"))])
            m = h[np.isfinite(h.mult_model)]
            if len(m):
                f = [PR.slip_payout("prizepicks", "power", [dict(line_type="demon", mult=round(float(v), 3), side="more", game_id=j, player=j) for j in range(3)], ["hit"] * 3) ** (-1 / 3) for v in m.mult_model]
                emit("demon_real", [dict(season=s, set="same legs priced with model", n=len(m), roi=round(float((m.y / np.array(f) - 1).mean()), 4))])
    W = V[V.mult_src == "captured"]
    if len(W):
        for s, g in topn(W, "hp", 3).groupby("season"): emit("demon_real", [stat(g, dict(season=s, set="top3 re-selected among quoted legs only"))])

def multiple(L):
    M = L[np.isfinite(L.be) & (L.app != "fliff_sb") & np.isfinite(L.po) & L.hp_ok & L.won.notna() & L.season.isin(["2025-26", "2026-27"])].reset_index(drop=True)
    M["score"] = M.hp / M.be - 1
    y = M.y.values.astype(np.float32); inv = (1 / M.be.values).astype(np.float32)
    seas = (M.season == "2026-27").values.astype(np.int64)
    rows_i, cols_i, meta = [], [], {}
    TOP = [1, 2, 3, 5, 7, 10, 15, 20]
    base = M[["app", "grp", "prop", "side", "d", "nk", "line", "hp", "score"]]
    cid = 0
    for allp in (False, True):
        B_ = base.assign(prop="ALL") if allp else base
        for rank in ("hp", "score"):
            S = B_.sort_values(["app", "grp", "prop", "side", "d", rank, "nk", "line"], ascending=[1, 1, 1, 1, 1, 0, 1, 1], kind="stable")
            S = S.drop_duplicates(["app", "grp", "prop", "side", "d", "nk"])
            r = S.groupby(["app", "grp", "prop", "side", "d"], sort=False).cumcount().values
            cell = S.groupby(["app", "grp", "prop", "side"], sort=False).ngroup().values
            names = S.drop_duplicates(["app", "grp", "prop", "side"])[["app", "grp", "prop", "side"]].values
            idx = S.index.values
            for N in TOP:
                m = r < N
                rows_i.append(((cid + cell[m]) * 2 + seas[idx[m]]).astype(np.int32)); cols_i.append(idx[m].astype(np.int32))
                for i, nm in enumerate(names): meta[cid + i] = tuple(nm) + (rank, N)
                cid += len(names)
    rows_i = np.concatenate(rows_i); cols_i = np.concatenate(cols_i)
    S = sp.csr_matrix((np.ones(len(rows_i), np.float32), (rows_i, cols_i)), shape=(cid * 2, len(M))); del rows_i, cols_i
    n = np.asarray(S.sum(1)).ravel()
    ok = (n[0::2] >= 40) & (n[1::2] >= 40); keep = np.flatnonzero(ok)
    S = S[np.stack([keep * 2, keep * 2 + 1], 1).ravel()]; n = n[np.stack([keep * 2, keep * 2 + 1], 1).ravel()]; names = [meta[c] for c in keep]
    obs = ((S @ (y * inv - 1)) / n).reshape(-1, 2)
    log("searched cells with both seasons", len(keep), "of", cid, "nnz", S.nnz)
    beb = (M.be / .02).round()
    nulls = {"same_price": M.assign(beb=beb).groupby(["app", "d", "ltype", "prop", "side", "beb", "pdec"], sort=False).ngroup().values.astype(float),
             "random_in_cell": M.assign(beb=beb).groupby(["app", "d", "ltype", "prop", "side", "beb"], sort=False).ngroup().values.astype(float)}
    ix = {nm: i for i, nm in enumerate(names)}
    want = {b[0]: (b[1], b[2], b[3], b[4], b[5], b[6]) for b in BANDS}
    for nm, gid in nulls.items():
        R = np.empty((REPS, len(keep), 2), np.float32)
        for k0 in range(0, REPS, 20):
            k = min(20, REPS - k0); yr = shuffle_reps(gid, y, k)
            R[k0:k0 + k] = np.asarray((S @ (yr * inv[:, None] - 1)) / n[:, None]).T.reshape(k, -1, 2)
            if time.time() - T0 > 24 * 60: R = R[:k0 + k]; log("reps cut at", k0 + k); break
        mu = R.mean(0); sd = np.maximum(R.std(0), 1e-6); reps = len(R)
        def T(x):
            z = (x - mu) / sd; t = z.min(-1); return np.where((x > 0).all(-1), t, -99.)
        tobs = T(obs); tn = T(R); mx = tn.max(1)
        passes = lambda x: (((x > 0) & (x > mu + 1.645 * sd)).all(-1))
        pn = passes(R).sum(1); po_ = int(passes(obs).sum())
        emit("mt_summary", [dict(null=nm, reps=reps, cells=len(keep), observed_passes=po_, null_mean_passes=round(float(pn.mean()), 1), null_p95=float(np.quantile(pn, .95)), null_max=int(pn.max()),
                                 share_reps_ge_obs=round(float((pn >= po_).mean()), 4), maxT_p50=round(float(np.median(mx)), 2), maxT_p95=round(float(np.quantile(mx, .95)), 2))])
        p = np.where(tobs > -99, norm.sf(tobs) ** 2, 1.)
        o = np.argsort(p); qv = np.empty(len(p)); qv[o] = np.minimum.accumulate((p[o] * len(p) / np.arange(1, len(p) + 1))[::-1])[::-1]
        emit("mt_survivors", [dict(null=nm, maxT_adj_lt_05=int(sum((mx >= t).mean() < .05 for t in tobs if t > -99)), bh_q_lt_10=int((qv < .1).sum()), bh_q_lt_05=int((qv < .05).sum()))])
        for i in np.argsort(-tobs)[:12]:
            emit("mt_best", [dict(null=nm, cell="|".join(map(str, names[i])), T=round(float(tobs[i]), 2), maxT_p=round(float((np.sum(mx >= tobs[i]) + 1) / (reps + 1)), 4),
                                  roi25=round(float(obs[i, 0]), 4), roi26=round(float(obs[i, 1]), 4), q=round(float(qv[i]), 4))])
        for b, key in want.items():
            if key in ix:
                i = ix[key]
                emit("mt_band", [dict(null=nm, band=b, roi25=round(float(obs[i, 0]), 4), roi26=round(float(obs[i, 1]), 4), z25=round(float((obs[i, 0]-mu[i, 0])/sd[i, 0]), 2), z26=round(float((obs[i, 1]-mu[i, 1])/sd[i, 1]), 2),
                                      cell_p=round(float((np.sum(tn[:, i] >= tobs[i]) + 1) / (reps + 1)), 4), maxT_family_p=round(float((np.sum(mx >= tobs[i]) + 1) / (reps + 1)), 4), BH_q=round(float(qv[i]), 4))])
            else: emit("mt_band", [dict(null=nm, band=b, missing=True)])
        log("null done", nm)

if __name__ == "__main__":
    main()
