#!/usr/bin/env python3
"""X2 UNDER: anatomy + pre-registered test of the PrizePicks regular-Under top-20 rule. Read-only on existing objects;
writes only nba_research.x2_under_out. env: STAGE=dev|val|final  CANDS=a,b,..  CHOSEN=a
Protocol: dev = game_date <= 2026-01-31; val = 2026-02-01..2026-06-30; final = 2026-07-01.. (run once).
Each stage loads nothing after its own window."""
import os, sys, json, time, signal
import numpy as np, pandas as pd
from scipy.special import expit
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
STAGE = os.environ.get("STAGE", "dev")
import research_x2_verify as V          # loader / feature code of the independent check (its main() is not run)
import research_x2_pricing as PR

T0 = time.time(); OUT = []; RNG = np.random.default_rng(20261224)
BE = 6 ** (-1 / 3)
END = {"dev": "2026-01-31", "val": "2026-06-30", "final": "2026-12-31"}[STAGE]
WIN = {"dev": ("2024-10-01", "2026-01-31"), "val": ("2026-02-01", "2026-06-30"), "final": ("2026-07-01", "2026-12-31")}[STAGE]
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float):
        return None if v != v else round(v, 4)
    return v
def emit(sec, **r):
    r = {k: clean(v) for k, v in r.items()}
    OUT.append((STAGE, sec, len(OUT), json.dumps(r, default=str))); print("OUT", sec, json.dumps(r, default=str), flush=True)
def save():
    with V.C.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_under_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_under_out WHERE stage=%s", (STAGE,))
        with cur.copy("COPY nba_research.x2_under_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)

def lg(p): p = np.clip(p, .002, .998); return np.log(p / (1 - p))
def season(d): return np.where(d < "2025-07-01", "2024-25", np.where(d < "2026-07-01", "2025-26", "2026-27"))

# ------------------------------------------------------------------ data
CAP = {}
def load():
    V.init()
    V.LEGSQL = ("SELECT game_date d, app, name_key nk, player_id pid, prop, line, side, line_type lt, is_alt, mult, mult_src, mult_model, p_mkt, n_books, "
                "won, is_home, void_reason, snapshot_ts snap, late_capture late, game_id, team, b2b, min5, min10, mean10, sd10, rest_days "
                "FROM nba_research.x2_legs WHERE {w} AND playable AND line_type IN ('regular','higher','lower','higher_payout','lower_payout') "
                "AND app IN ('prizepicks','underdog','sleeper','betr','fliff')")
    orig = V.pover
    def spy(isg, mu, phi, line, G=None):
        if G is not None: CAP["last"] = (isg, mu, phi, line, G)
        return orig(isg, mu, phi, line, G)
    V.pover = spy
    raw, B = V.load(f"game_date BETWEEN '2024-10-01' AND '{END}'")
    assert raw.d.max() <= END
    PHID = json.loads(V.q("SELECT data::text d FROM nba_research.x2_final_out WHERE section='params' ORDER BY data->>'month' DESC LIMIT 1").d[0])["phid"]
    months = V.q("SELECT data->>'month' m FROM nba_research.x2_final_out WHERE section='params' ORDER BY 1").m.tolist()
    L = V.features(raw, B, PHID); V.pover = orig
    # calibrated median of the adjusted baseline (stat units)
    isg, mu, phi, line, G = CAP["last"]
    n = len(mu); med = np.full(n, np.nan)
    for k in range(0, 121):
        todo = np.flatnonzero(np.isnan(med))
        if not len(todo): break
        u = V.cdf(isg[todo], mu[todo], phi[todo], np.full(len(todo), float(k)))
        x = np.clip(u, 0, 1) * 50; i = np.minimum(x.astype(int), 49); f = x - i
        g = G[todo, i] * (1 - f) + G[todo, i + 1] * f
        med[todo[g >= .5]] = k
    has = L.has.values.astype(bool); uu = np.unique(L.ui.values[has]); assert len(uu) == n
    mm = np.full(L.ui.max() + 1, np.nan); mm[uu] = med; L["med"] = mm[L.ui.values]
    mn = np.full(L.ui.max() + 1, np.nan); mn[uu] = mu; L["adj"] = mn[L.ui.values]
    L["be"] = V.be_all(L); L["y"] = L.won.astype(float)
    over = (L.side == "O").values
    L["p_u"] = 1 - L.p_adj; L["p_o"] = L.p_adj
    L["p_nav_u"] = np.where(L.has, expit(-L.xc.values), np.nan)
    L["mkt_u"] = np.where(L["at"] == 0, expit(-L.xm.values), np.nan)
    L["mkt_any_u"] = np.where(L["at"] == 3, np.nan, expit(-L.xm.values))
    av = V.q(f"SELECT game_date d, player_id pid, p_play, e_min FROM nba_research.x2_avail_minutes WHERE cut=2 AND game_date<='{END}'").drop_duplicates(["d", "pid"])
    av["pid"] = av.pid.astype(float); L["pid"] = L.pid.astype(float)
    L = L.merge(av, on=["d", "pid"], how="left")
    st = V.q(f"SELECT game_date d, replace(player_id::text,'nba_','') pid, inj_status_w st FROM nba_research.x2_signals_player WHERE inj_status_w IS NOT NULL AND game_date<='{END}'")
    st["pid"] = pd.to_numeric(st.pid, errors="coerce").astype(float); L = L.merge(st.drop_duplicates(["d", "pid"]), on=["d", "pid"], how="left")
    L = L[L.d.str[:7] >= months[0]].reset_index(drop=True)      # same start month as the original study
    L["season"] = season(L.d.values)
    log("legs", len(L), L.d.min(), L.d.max(), "first param month", months[0])
    return L

def pool(L, app="prizepicks", side="U", strict=False):
    S = L[(L.app == app) & (L.side == side) & (L.ltype.isin(["regular"] if strict else ["regular", "higher", "lower"])) & L.hp_ok & np.isfinite(L.be)]
    return S.reset_index(drop=True)

def add_asof(P):
    """walk-forward per-prop recalibration, trailing quantile / z-score, previous-line change, other apps' line. All use earlier dates only."""
    P = P.copy(); P["lp"] = lg(P.p_u.values); P["mon"] = P.d.str[:7]
    P["pcal"] = P.p_u; P["slope"] = np.nan; P["gate"] = True; P["q60"] = np.nan; P["z60"] = np.nan
    for prop, ix in P.groupby("prop").indices.items():
        g = P.iloc[ix]; g = g[np.isfinite(g.p_u)].sort_values("d", kind="stable")
        d = g.d.values; x = g.lp.values; y = g.y.values; idx = g.index.values
        for m in sorted(g.mon.unique()):
            s = np.searchsorted(d, m + "-01"); e = np.searchsorted(d, m + "-32")
            tr = np.isfinite(y[:s])
            if tr.sum() < 300: continue
            X = np.column_stack([np.ones(tr.sum()), x[:s][tr]]); t = y[:s][tr]; prior = np.array([0., 1.]); b = prior.copy()
            for _ in range(12):
                p = expit(X @ b); H = (X * (p * (1 - p))[:, None]).T @ X + 20 * np.eye(2); b -= np.linalg.solve(H, X.T @ (p - t) + 20 * (b - prior))
            P.loc[idx[s:e], "pcal"] = expit(b[0] + b[1] * x[s:e]); P.loc[idx[s:e], "slope"] = b[1]
            hi = tr & (expit(x[:s]) >= .58)
            if hi.sum() >= 100: P.loc[idx[s:e], "gate"] = bool(y[:s][hi].mean() >= BE)
        ud = np.unique(d)
        for day in ud:
            lo = str((pd.Timestamp(day) - pd.Timedelta(days=60)).date())
            a = np.searchsorted(d, lo); s = np.searchsorted(d, day); e = np.searchsorted(d, day, side="right")
            if s - a < 100: continue
            h = np.sort(x[a:s])
            P.loc[idx[s:e], "q60"] = (np.searchsorted(h, x[s:e], side="left") + np.searchsorted(h, x[s:e], side="right")) / 2 / len(h)
            P.loc[idx[s:e], "z60"] = (x[s:e] - h.mean()) / max(h.std(), 1e-3)
    one = P.drop_duplicates(["d", "nk", "prop"]).sort_values(["nk", "prop", "d"], kind="stable")
    one = one.assign(prev=one.groupby(["nk", "prop"]).line.shift(1), pd_=one.groupby(["nk", "prop"]).d.shift(1))
    gap = (pd.to_datetime(one.d) - pd.to_datetime(one.pd_)).dt.days
    one["dline"] = np.where(gap <= 10, one.line - one.prev, np.nan)
    return P.merge(one[["d", "nk", "prop", "dline"]], on=["d", "nk", "prop"], how="left")

def add_other(P, L, app):
    o = L[(L.app != app) & (L.ltype == "regular")].drop_duplicates(["d", "nk", "prop", "app"]).groupby(["d", "nk", "prop"]).line.median().rename("oline").reset_index()
    P = P.merge(o, on=["d", "nk", "prop"], how="left"); P["vs_other"] = P.line - P.oline
    return P

# ------------------------------------------------------------------ rules
def key_of(P, name):
    if name in ("cal",): return P.pcal
    if name == "q60": return pd.Series(np.where(np.isfinite(P.q60), P.q60 + P.p_u * 1e-6, -1 + P.p_u * 1e-3), P.index)
    if name == "z60": return pd.Series(np.where(np.isfinite(P.z60), P.z60, -50 + P.p_u), P.index)
    if name == "dayq": return P.groupby(["d", "prop"]).p_u.rank(pct=True) - 1 / (2 * P.groupby(["d", "prop"]).p_u.transform("size")) + P.p_u * 1e-6
    if name == "blend": return pd.Series((lg(P.p_u.values) + np.nan_to_num(lg(P.mkt_u.values), nan=0.)) / 2, P.index).where(P.p_u.notna())
    if name == "noavail": return P.p_nav_u
    if name == "market": return P.mkt_any_u
    return P.p_u

def rule(P, name):
    """name = parts joined by '+'. e.g. 'n10', 'cal+agree50', 'team2+n15'."""
    N = 20; rank = "p"; capt = capg = None; slate = None; F = P
    for t in name.split("+"):
        if t == "orig": continue
        elif t.startswith("slate"): slate = float(t[5:])
        elif t.startswith("team"): capt = int(t[4:])
        elif t.startswith("game"): capg = int(t[4:])
        elif t.startswith("edge"): F = F[F.p_u >= int(t[4:]) / 100]
        elif t.startswith("agree"): F = F[~(F.mkt_u < int(t[5:]) / 100)]
        elif t == "priced50": F = F[F.mkt_u >= .50]
        elif t == "unpriced": F = F[F.mkt_u.isna()]
        elif t == "gate": F = F[F.gate]
        elif t == "mindown": F = F[F.e_min <= F.min10]
        elif t == "nominup": F = F[~(F.e_min > F.min10 + 2)]
        elif t == "playp90": F = F[~(F.p_play < .9)]
        elif t == "lineup": F = F[F.vs_other >= 0]
        elif t == "linehi": F = F[F.vs_other > 0]
        elif t == "noraise": F = F[~(F.dline > 0)]
        elif t in ("cal", "q60", "z60", "dayq", "blend", "noavail", "market"): rank = t
        elif t[0] == "n" and t[1:].isdigit(): N = int(t[1:])
        else: raise ValueError(t)
    k = key_of(F, rank)
    if rank == "market": F, k = F[k.notna()], k[k.notna()]
    F = F.assign(k=k.fillna(-1e9)).sort_values(["d", "k", "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
    if capt: F = F[F.groupby(["d", "team"], dropna=False).cumcount() < capt]
    if capg: F = F[F.groupby(["d", "game_id"], dropna=False).cumcount() < capg]
    if slate:
        ng = P.groupby("d").game_id.nunique(); lim = F.d.map((ng * slate).round().clip(lower=1))
        return F[F.groupby("d").cumcount() < lim]
    return F[F.groupby("d").cumcount() < N]

# ------------------------------------------------------------------ statistics
def daysums(S):
    g = np.isfinite(S.y.values); r = S.y.values[g] / S.be.values[g] - 1
    return pd.DataFrame(dict(d=S.d.values[g], r=r)).groupby("d").r.agg(["sum", "size"])
def boot(S, n=4000):
    t = daysums(S); s = t["sum"].values; c = t["size"].values
    ix = RNG.integers(0, len(s), (n, len(s))); v = s[ix].sum(1) / c[ix].sum(1)
    return float(np.quantile(v, .025)), float(np.quantile(v, .975))
def stat(S, ci=True):
    y = S.y.values; g = np.isfinite(y)
    if not g.any(): return dict(n=0)
    r = y[g] / S.be.values[g] - 1; t = daysums(S)
    d = dict(n=int(len(S)), graded=int(g.sum()), days=int(S.d.nunique()), per_day=len(S) / max(S.d.nunique(), 1), hit=float(y[g].mean()), be=float(S.be.values[g].mean()), roi=float(r.mean()))
    if ci and len(t) > 5:
        d["lo95"], d["hi95"] = boot(S)
        best = t["sum"].sort_values(ascending=False).index
        for k in (3, 5): h = t.drop(best[:k]); d[f"roi_drop{k}"] = float(h["sum"].sum() / max(h["size"].sum(), 1))
        m = S[g].assign(r=r).groupby(S.d[g].str[:7]).r.mean(); d["months_pos"] = f"{int((m > 0).sum())}/{len(m)}"
    return d

# ------------------------------------------------------------------ anatomy (dev)
def anatomy(P, band):
    A = P[P.y.notna()].drop_duplicates(["d", "nk", "prop", "line"]).copy()
    A["band"] = pd.MultiIndex.from_frame(A[["d", "nk", "prop", "line"]]).isin(pd.MultiIndex.from_frame(band[["d", "nk", "prop", "line"]]))
    cut = lambda s, b, l: pd.cut(s, b, labels=l).astype(object).where(s.notna(), "na")
    ms = A.d.str[5:7]
    dims = dict(
        prop=A["prop"],
        exp_min=cut(A.e_min, [-1, 20, 26, 30, 34, 99], ["<20", "20-26", "26-30", "30-34", "34+"]),
        line_size=cut(A.line, [-1, 1.5, 5.5, 12.5, 20.5, 999], ["<=1.5", "2-5.5", "6-12.5", "13-20.5", "21+"]),
        line_minus_median_units=cut(A.line - A.med, [-999, -1, -.01, .5, 1, 2, 999], ["<=-1", "-1..0", "0..0.5", "0.5..1", "1..2", ">2"]),
        line_minus_mean_sd=cut(A.z, [-9, -.25, 0, .25, .5, .75, 9], ["<=-.25", "-.25..0", "0...25", ".25...5", ".5...75", ">.75"]),
        sharp=cut(A.mkt_u, [0, .48, .52, .56, 1], ["mkt_under<.48", ".48-.52", ".52-.56", ">.56"]),
        vs_other_apps=cut(A.vs_other, [-999, -.01, .01, 999], ["pp_line_lower", "same", "pp_line_higher"]),
        month=ms,
        home=A.is_home.astype(str), b2b=A.b2b.astype(str),
        e_min_minus_min10=cut(A.e_min - A.min10, [-99, -4, -2, 0, 2, 4, 99], ["<=-4", "-4..-2", "-2..0", "0..2", "2..4", ">4"]),
        p_play=cut(A.p_play, [-1, .5, .75, .9, 2], ["<.5", ".5-.75", ".75-.9", ">=.9"]),
        inj_status=A.st.fillna("not_listed"),
        pp_line_change=cut(A.dline, [-999, -.01, .01, 999], ["lowered", "same", "raised"]),
        line_vs_last10=cut((A.line - A.mean10) / A.sd10.clip(lower=.5), [-99, -.25, 0, .25, .5, 99], ["<=-.25", "-.25..0", "0...25", ".25...5", ">.5"]),
    )
    A["a_line"] = A.stat_actual - A.line; A["a_med"] = A.stat_actual - A.med
    for dim, key in dims.items():
        k = pd.Series(np.asarray(key), A.index).astype(str)
        for (val, sea), g in A.groupby([k, A.season]):
            b = g[g.band]
            if len(g) < 100 and len(b) < 30: continue
            emit("anat_" + dim, b=val, s=sea[2:], n=len(g), hit=g.y.mean(), pred=g.p_u.mean(), bn=len(b), bshare=len(b) / max((A.band & (A.season == sea)).sum(), 1),
                 bhit=b.y.mean() if len(b) else None, bpred=b.p_u.mean() if len(b) else None, mkt=b.mkt_u.mean() if len(b) else None,
                 bline_minus_med=(b.line - b.med).mean() if len(b) else None, b_actual_below_line=float((b.a_line < 0).mean()) if len(b) else None)
    for sea, g in A.groupby("season"):
        for nm, h in (("all_under_pool", g), ("band", g[g.band])):
            emit("proj_vs_line", s=sea[2:], set=nm, n=len(h), line_minus_med=(h.line - h.med).mean(), mae_line=h.a_line.abs().mean(), mae_median=h.a_med.abs().mean(),
                 share_actual_below_line=(h.a_line < 0).mean(), share_actual_below_median=(h.a_med < 0).mean(), share_actual_above_median=(h.a_med > 0).mean(), pred_under=h.p_u.mean(), hit=h.y.mean())

def mix_control(P, T):
    """expected Under hit of a random leg drawn from the same prop on the same day as each selected leg."""
    A = P[P.y.notna()].drop_duplicates(["d", "nk", "prop"])
    g = A.groupby(["d", "prop"]).y.mean().rename("mix"); day = A.groupby("d").y.mean().rename("dayr")
    x = T[T.y.notna()].join(g, on=["d", "prop"]).join(day, on="d")
    for s, h in x.groupby("season"):
        emit("decomp", season=s, band_hit=h.y.mean(), same_prop_day_random=h["mix"].mean(), same_day_random=h.dayr.mean(), selection_within_prop=h.y.mean() - h["mix"].mean(),
             prop_mix_effect=h["mix"].mean() - h.dayr.mean())

def per_prop(P, T):
    A = P[P.y.notna() & P.p_u.notna()]
    tk = pd.MultiIndex.from_frame(T[["d", "nk", "prop", "line"]])
    for (prop, sea), g in A.groupby(["prop", "season"]):
        if len(g) < 300: continue
        x = lg(g.p_u.values); X = np.column_stack([np.ones(len(g)), x]); b = np.array([0., 1.])
        for _ in range(15):
            p = expit(X @ b); b -= np.linalg.solve((X * (p * (1 - p))[:, None]).T @ X + 1e-6 * np.eye(2), X.T @ (p - g.y.values))
        t = g[pd.MultiIndex.from_frame(g[["d", "nk", "prop", "line"]]).isin(tk)]
        top = g[g.p_u >= g.p_u.quantile(.8)]; bot = g[g.p_u <= g.p_u.quantile(.2)]
        emit("per_prop", prop=prop, s=sea[2:], n=len(g), pred=g.p_u.mean(), hit=g.y.mean(), slope=b[1], top20pct_hit=top.y.mean(), bot20pct_hit=bot.y.mean(),
             band_n=len(t), band_pred=t.p_u.mean() if len(t) else None, band_hit=t.y.mean() if len(t) else None)
    q = A.groupby(["prop", "season"]).p_u.rank(pct=True)
    for (dec, sea), g in A.groupby([np.minimum((q * 10).astype(int), 9), A.season]):
        emit("within_prop_decile", decile=int(dec), season=sea, n=len(g), pred=g.p_u.mean(), hit=g.y.mean())
    for (dec, sea), g in A.groupby([np.minimum((A.p_u.rank(pct=True) * 10).astype(int), 9), A.season]):
        emit("pooled_decile", decile=int(dec), season=sea, n=len(g), pred=g.p_u.mean(), hit=g.y.mean())

LAB = ["orig", "n5", "n10", "n15", "n25", "n30", "n40", "slate1", "slate2", "slate3", "slate4", "noavail", "cal", "q60", "z60", "dayq", "blend", "market",
       "agree48", "agree50", "agree52", "priced50", "unpriced", "gate", "team2", "team3", "game3", "game4", "game6", "mindown", "nominup", "playp90",
       "lineup", "linehi", "noraise", "edge55", "edge58", "edge60", "cal+n10", "q60+n10", "agree50+n10", "team2+agree50", "agree50+nominup", "gate+agree50",
       "blend+n10", "cal+agree50"]

# ------------------------------------------------------------------ final-stage extras
def controls(P, T, name):
    A = P[P.y.notna()].drop_duplicates(["d", "nk", "prop", "line"]).reset_index(drop=True)
    cnt = T.groupby("d").size(); A = A[A.d.isin(cnt.index)].reset_index(drop=True)
    codes = pd.factorize(A.d)[0]; nk = pd.factorize(A.d + "|" + A.nk)[0]; lim = A.d.map(cnt).values; ret = A.y.values / A.be.values - 1
    obs = float((T.y[T.y.notna()] / T.be[T.y.notna()] - 1).mean())
    acc = []
    for _ in range(1000):
        o = np.lexsort((RNG.random(len(A)), codes)); o = o[np.sort(np.unique(nk[o], return_index=True)[1])]
        c = codes[o]; st = np.r_[0, np.flatnonzero(np.diff(c)) + 1]; pos = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)]))
        acc.append(ret[o][pos < lim[o]].mean())
    acc = np.array(acc)
    emit("control_random_under", rule=name, obs=obs, null=acc.mean(), p95=np.quantile(acc, .95), p=(np.sum(acc >= obs) + 1) / 1001)
    # same-price shuffle keeping the prop mix: outcomes permuted within day x prop
    gid = A.groupby(["d", "prop"]).ngroup().values.astype(float); y = A.y.values
    ai = pd.MultiIndex.from_frame(A[["d", "nk", "prop", "line"]]); t = T[T.y.notna()]
    pos = ai.get_indexer(pd.MultiIndex.from_frame(t[["d", "nk", "prop", "line"]])); assert (pos >= 0).all()
    o0 = np.argsort(gid, kind="stable"); v = []; be = t.be.values
    for _ in range(1000):
        o = np.argsort(gid + RNG.random(len(y)) * .999, kind="stable"); yy = np.empty(len(y)); yy[o0] = y[o]
        v.append((yy[pos] / be - 1).mean())
    v = np.array(v)
    emit("control_shuffle_day_prop", rule=name, obs=obs, null=v.mean(), p95=np.quantile(v, .95), p=(np.sum(v >= obs) + 1) / 1001)

def slip_be(app="prizepicks"):
    for s, ns in (("power", range(2, 7)), ("flex", range(3, 7))):
        for n in ns:
            yield s, n, PR.breakeven(app, s, n)

def payouts(T, name, label):
    import math
    g = T[T.y.notna()]; hit = g.y.mean()
    t = g.groupby("d").y.agg(["sum", "size"]); ix = RNG.integers(0, len(t), (4000, len(t)))
    v = t["sum"].values[ix].sum(1) / t["size"].values[ix].sum(1); lo, hi = np.quantile(v, .025), np.quantile(v, .975)
    for s, n, be in slip_be():
        tab = PR.payout_table("prizepicks", s, n)
        ev = sum(math.comb(n, h) * hit ** h * (1 - hit) ** (n - h) * m for h, m in tab.items())
        emit("slip_breakeven", rule=name, window=label, structure=f"{s}{n}", per_leg_be=be, hit=hit, hit_lo=lo, hit_hi=hi, ev_independent=ev - 1, clears=bool(hit > be), lo_clears=bool(lo > be))

def monthly(T, name):
    g = T[T.y.notna()]
    for m, h in g.groupby(g.d.str[:7]):
        emit("month", rule=name, month=m, n=len(h), hit=h.y.mean(), roi=(h.y / h.be - 1).mean())

def paired(T1, T0_, a, b):
    x = daysums(T1).join(daysums(T0_), how="inner", lsuffix="_a", rsuffix="_b")
    ix = RNG.integers(0, len(x), (4000, len(x)))
    v = x.sum_a.values[ix].sum(1) / x.size_a.values[ix].sum(1) - x.sum_b.values[ix].sum(1) / x.size_b.values[ix].sum(1)
    emit("paired_diff", a=a, b=b, diff=x.sum_a.sum() / x.size_a.sum() - x.sum_b.sum() / x.size_b.sum(), lo95=np.quantile(v, .025), hi95=np.quantile(v, .975))

def power(T, name, label):
    t = daysums(T); s = t["sum"].values; c = t["size"].values
    roi = s.sum() / c.sum(); resid = s - roi * c; sd = np.sqrt((resid ** 2).sum() / (len(s) - 1)) / c.mean()
    for eff_name, eff in (("observed", roi), ("plus4.6", .046), ("plus2.2", .022), ("plus1", .01)):
        if eff > 0:
            emit("forward_days", rule=name, window=label, effect=eff_name, roi=eff, day_sd=sd, legs_per_day=c.mean(),
                 days_95ci_excl_0_80pct_power=(2.80 * sd / eff) ** 2, days_one_sided_05_80pct=(2.49 * sd / eff) ** 2)

# ------------------------------------------------------------------ main
def main():
    signal.alarm(int(os.environ.get("MAX_MIN", "14")) * 60)
    L = load()
    cands = [c for c in os.environ.get("CANDS", "").split(",") if c]; chosen = os.environ.get("CHOSEN", "")
    P = add_other(add_asof(pool(L)), L, "prizepicks"); log("pool", len(P))
    W = P[(P.d >= WIN[0]) & (P.d <= WIN[1])]
    if STAGE == "dev":
        sa = V.q(f"SELECT game_date d, name_key nk, prop, line, max(stat_actual) stat_actual FROM nba_research.x2_legs WHERE app='prizepicks' AND line_type='regular' AND game_date<='{END}' GROUP BY 1,2,3,4")
        P = P.merge(sa, on=["d", "nk", "prop", "line"], how="left"); W = P[(P.d >= WIN[0]) & (P.d <= WIN[1])]
        band = rule(W, "orig")
        # replication of the published convention (voids removed before ranking)
        for s, g in rule(W[W.y.notna()], "orig").groupby("season"): emit("orig_voids_removed", season=s, **stat(g))
        anatomy(W, band); log("anatomy")
        mix_control(W, band); per_prop(W, band); log("per prop")
        for name in LAB:
            T = rule(W, name)
            for s, g in T.groupby("season"): emit("lab", rule=name, season=s, **stat(g, ci=False))
            emit("lab", rule=name, season="all", **stat(T))
        log("lab")
    elif STAGE == "val":
        assert cands
        for name in ["orig"] + cands + ["market"]:
            T = rule(W, name)
            emit("val", rule=name, **stat(T)); monthly(T, name)
            emit("val_voids_removed", rule=name, **stat(rule(W[W.y.notna()], name)))
            if name != "market": controls(W, T, name)
            if name not in ("orig", "market"): paired(T, rule(W, "orig"), name, "orig")
    else:
        assert chosen
        names = ["orig"] + ([chosen] if chosen != "orig" else [])
        for name in names:
            T = rule(W, name)
            emit("final", rule=name, **stat(T)); monthly(T, name)
            emit("final_voids_removed", rule=name, **stat(rule(W[W.y.notna()], name)))
            controls(W, T, name); payouts(T, name, "2026-27"); power(T, name, "2026-27")
            g = T[T.y.notna()]
            for pr, h in g.groupby("prop"):
                if len(h) >= .02 * len(g): emit("final_prop", rule=name, prop=pr, share=len(h) / len(g), hit=h.y.mean(), roi=(h.y / h.be - 1).mean())
            for v, h in g.groupby(g.late.astype(str)): emit("final_late_capture", rule=name, late=v, n=len(h), hit=h.y.mean())
        mix_control(W, rule(W, "orig"))
        emit("final", rule="market", **stat(rule(W, "market")))
        emit("final", rule="all_regular_unders", **stat(W.drop_duplicates(["d", "nk", "prop", "line"])))
        if chosen != "orig": paired(rule(W, chosen), rule(W, "orig"), chosen, "orig")
        for name in names:      # pooled seasons for the frozen rules (dev and val already seen)
            T = rule(P, name)
            for s, g in T.groupby("season"): emit("all_seasons", rule=name, season=s, **stat(g))
            payouts(T, name, "all_seasons"); power(T, name, "all_seasons")
        log("final done; mirrors")
        for app, side, strict in (("prizepicks", "O", False), ("underdog", "U", True), ("underdog", "U", False), ("betr", "U", True), ("sleeper", "U", True), ("fliff", "U", True)):
            M = pool(L, app, side, strict)          # mirrors: original rule, no tuning
            if side == "O": M = M.assign(p_u=M.p_o)
            T = rule(M, "orig")
            for s, g in T.groupby("season"):
                A = M[M.d.isin(g.d.unique())].drop_duplicates(["d", "nk", "prop", "line"]); a = stat(A, ci=False)
                emit("mirror", app=app, side=side, line_types="regular" if strict else "regular+higher/lower", season=s, all_hit=a.get("hit"), all_roi=a.get("roi"), **stat(g))
    save(); log("saved", len(OUT))

if __name__ == "__main__":
    main()
