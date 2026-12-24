#!/usr/bin/env python3
"""X2 R5TEST: grading reality (early exit / DNP) + the testable ideas of X2_ONLINE_R5_EDGES. Research only.
Reads existing tables/modules unchanged; writes ONLY nba_research.x2_r5test_out. env: R5=dev|final
Windows: dev <= 2026-01-31 | val 2026-02-01..06-30 | final >= 2026-07-01 (final stage only).
Idea 6 (derived lines) has no lines before 2026-27: its dev = 2026-10-20..11-30, final = 2026-12-01.. .
Variants in VARIANTS were fixed before the first run; nothing is tuned from results."""
import os, sys, json, time, signal
R5 = os.environ.get("R5", "dev")
os.environ["STAGE"] = "final"                      # research_x2_under: load every season (import-time setting)
HERE = os.path.dirname(os.path.abspath(__file__)); sys.path.insert(0, HERE)
import numpy as np, pandas as pd
import research_x2_under as U
import research_x2_pricing as PR
V = U.V
T0 = time.time(); OUT = []; RNG = np.random.default_rng(20261224)
def log(*a): print(f"[{time.time()-T0:6.0f}s]", *a, flush=True)
def clean(v):
    if isinstance(v, np.generic): v = v.item()
    if isinstance(v, float): return None if v != v else round(v, 4)
    return v
def emit(sec, **r): OUT.append((R5, sec, len(OUT), json.dumps({k: clean(v) for k, v in r.items()}, default=str)))
def save():
    with V.C.cursor() as cur:
        cur.execute("CREATE TABLE IF NOT EXISTS nba_research.x2_r5test_out (stage text, section text, row_no int, data jsonb)")
        cur.execute("DELETE FROM nba_research.x2_r5test_out WHERE stage=%s", (R5,))
        with cur.copy("COPY nba_research.x2_r5test_out FROM STDIN") as cp:
            for r in OUT: cp.write_row(r)

def window(d): return np.where(d <= "2026-01-31", "dev", np.where(d <= "2026-06-30", "val", "final"))
def idnum(s): return pd.to_numeric(s.astype(str).str.replace(r"\D", "", regex=True), errors="coerce").astype(float)

VOL = {"pts", "reb", "ast", "fg3m", "pra", "pr", "pa", "ra", "fga", "fgm", "fg3a", "fg2a", "fg2m", "fta", "ftm", "fantasy"}
SCORING = {"pts", "pra", "pr", "pa", "fantasy", "reb", "ast", "ra"}
DEF = {"stl", "blk", "stocks", "dreb", "oreb"}
STATS = ["pts", "reb", "ast", "fg3m", "fg3a", "fga", "fgm", "fta", "ftm", "oreb", "dreb", "stl", "blk", "tov", "pf"]
def fam(bp):
    if bp.endswith(("_q1", "_h1")): return "period"
    if bp in ("pts",): return "points"
    if bp in ("reb", "oreb", "dreb"): return "rebounds"
    if bp == "ast": return "assists"
    if bp in ("fg3m", "fg3a"): return "threes"
    if bp in ("pra", "pr", "pa", "ra"): return "combo"
    if bp in ("stl", "blk", "stocks"): return "defense"
    if bp in ("fga", "fgm", "fg2a", "fg2m", "fta", "ftm"): return "shooting"
    return "other"

# ------------------------------------------------------------------ box scores
def boxes():
    cols = "nba_player_id::text pid, game_id::text gid, team_id::text tid, game_date::text d, min::float8 mins, " + ",".join(f"{c}::float8 {c}" for c in STATS)
    G = V.q(f"SELECT {cols} FROM nba_stats.player_game_log WHERE game_date>='2024-10-01' UNION ALL SELECT {cols} FROM nba_stats.player_game_log_postseason WHERE game_date>='2024-10-01'")
    G["pid"] = idnum(G.pid); G["gid"] = idnum(G.gid); G = G[G.mins > 0].drop_duplicates(["pid", "d"]).sort_values(["pid", "d"]).reset_index(drop=True)
    st = V.q("SELECT player_id, game_id, is_starter FROM nba_stats.player_game_starter_status UNION ALL SELECT player_id, game_id, is_starter FROM nba_stats.player_game_starter_status_postseason")
    st["pid"] = idnum(st.player_id); st["gid"] = idnum(st.game_id)
    G = G.merge(st[["pid", "gid", "is_starter"]].drop_duplicates(["pid", "gid"]), on=["pid", "gid"], how="left")
    TG = V.q("SELECT team_id::text tid, game_date::text d FROM nba_team.team_game_log WHERE game_date>='2024-10-01' UNION SELECT team_id::text, game_date::text FROM nba_team.team_game_log_postseason WHERE game_date>='2024-10-01'")
    TG["tid"] = idnum(TG.tid)
    G["tid"] = idnum(G.tid)
    # period seconds: research raw table first (has playoffs and 2026-27 December), stats period log otherwise
    a = V.q("SELECT player_id::text pid, game_id::text gid, period, sec::float8 sec FROM nba_research.x2_raw_player_period WHERE game_date>='2024-10-01' AND period<=4")
    b = V.q("SELECT player_id::text pid, game_id::text gid, period, min::float8*60 sec, pts::float8 pts, reb::float8 reb, ast::float8 ast FROM nba_stats.player_period_log WHERE game_date>='2024-10-01' AND period<=4")
    a2 = V.q("SELECT player_id::text pid, game_id::text gid, period, pts::float8 pts, (oreb+dreb)::float8 reb, ast::float8 ast FROM nba_research.x2_raw_player_period WHERE game_date>='2024-10-01' AND period<=2")
    for x in (a, b, a2): x["pid"] = idnum(x.pid); x["gid"] = idnum(x.gid)
    P = pd.concat([a, b[["pid", "gid", "period", "sec"]]]).drop_duplicates(["pid", "gid", "period"])
    P["h1"] = np.where(P.period <= 2, P.sec.fillna(0), 0); P["h2"] = np.where(P.period >= 3, P.sec.fillna(0), 0)
    H = P.groupby(["pid", "gid"])[["h1", "h2"]].sum().reset_index()
    games = P[P.period >= 3].gid.unique()
    G = G.merge(H, on=["pid", "gid"], how="left")
    G["per_ok"] = G.gid.isin(games) & G.h1.notna()
    G["exit1h"] = G.per_ok & (G.h1 > 0) & (G.h2 <= 0)
    Q = pd.concat([a2, b[b.period <= 2][["pid", "gid", "period", "pts", "reb", "ast"]]]).drop_duplicates(["pid", "gid", "period"])
    for nm, sel in (("q1", Q.period == 1), ("h1", Q.period <= 2)):
        s = Q[sel].groupby(["pid", "gid"])[["pts", "reb", "ast"]].sum().rename(columns={c: f"{c}_{nm}" for c in ("pts", "reb", "ast")}).reset_index()
        G = G.merge(s, on=["pid", "gid"], how="left")
    G["pra_h1"] = G.pts_h1 + G.reb_h1 + G.ast_h1
    G["fg2a"] = G.fga - G.fg3a; G["fg2m"] = G.fgm - G.fg3m
    G["pra"] = G.pts + G.reb + G.ast; G["pr"] = G.pts + G.reb; G["pa"] = G.pts + G.ast; G["ra"] = G.reb + G.ast
    G["stocks"] = G.stl + G.blk; G["fantasy"] = G.pts + 1.2 * G.reb + 1.5 * G.ast + 3 * G.stl + 3 * G.blk - G.tov
    return G, TG

def seas(d): return "2024-25" if d < "2025-07-01" else ("2025-26" if d < "2026-07-01" else "2026-27")

def context(E, G, TG):
    """per (pid, date) strictly-prior context: starter share last 10, return-from-absence k / games missed."""
    tg = {k: np.sort(v.d.values.astype(str)) for k, v in TG.groupby("tid")}
    by = {k: v for k, v in G.groupby("pid", sort=False)}
    out = []
    for pid, dates in E[["pid", "d"]].drop_duplicates().groupby("pid").d:
        g = by.get(pid)
        if g is None: continue
        ds = g.d.values.astype(str); tid = g.tid.values; stv = g.is_starter.values.astype(float)
        sn = np.array([seas(x) for x in ds])
        missed = np.zeros(len(ds), int)
        for i in range(1, len(ds)):
            if sn[i] == sn[i - 1] and tid[i] == tid[i - 1] and tid[i] in tg:
                t = tg[tid[i]]; missed[i] = np.searchsorted(t, ds[i]) - np.searchsorted(t, ds[i - 1], side="right")
        for d in dates:
            i = int(np.searchsorted(ds, d)); r = dict(pid=pid, d=d, st_share=np.nan, k=0, gap=0, pre_i=i)
            if i:
                w = stv[max(0, i - 10):i]; w = w[np.isfinite(w)]
                if len(w): r["st_share"] = float(w.mean())
                cur_t = tid[i] if (i < len(ds) and ds[i] == d) else tid[i - 1]
                if sn[i - 1] == seas(d) and cur_t == tid[i - 1] and cur_t in tg:
                    t = tg[cur_t]; now = np.searchsorted(t, d) - np.searchsorted(t, ds[i - 1], side="right")
                    if now >= 3: r.update(k=1, gap=int(now))
                    else:
                        for j in range(1, 5):
                            x = i - j
                            if x < 1 or sn[x] != seas(d): break
                            if missed[x] >= 3: r.update(k=j + 1, gap=int(missed[x]), pre_i=x); break
            out.append(r)
    return pd.DataFrame(out), by

def pre_means(E, by, props):
    """mean of the leg's stat over the 10 played games before the absence (or before the date when not a return)."""
    out = np.full(len(E), np.nan); act = np.full(len(E), np.nan); bp = E.bp.values.astype(str); pid = E.pid.values; pi = E.pre_i.values; dd = E.d.values
    cache = {}; dates = {}
    for n in range(len(E)):
        g = by.get(pid[n]); p = bp[n]
        if g is None or p not in props or not np.isfinite(pi[n]): continue
        key = (pid[n], p)
        v = cache.get(key)
        if v is None: v = cache[key] = g[p].values.astype(float)
        ds = dates.get(pid[n])
        if ds is None: ds = dates[pid[n]] = {x: i for i, x in enumerate(g.d.values)}
        i = ds.get(dd[n])
        if i is not None: act[n] = v[i]
        if pi[n] < 3: continue
        w = v[max(0, int(pi[n]) - 10):int(pi[n])]; w = w[np.isfinite(w)]
        if len(w) >= 3: out[n] = w.mean()
    return out, act

# ------------------------------------------------------------------ pool, selection, statistics
def eligible(L):
    L["bp"] = L.bp.astype(object)
    alt = L.is_alt.astype(str).isin(["t", "True", "true"])
    keep = L.bp.notna() & L.has.astype(bool) & np.isfinite(L.be) & (L.be > 0) & (L.be < 1.0001) & (
        ((L.app == "prizepicks") & (L["lt"] == "regular") & ~alt)
        | ((L.app == "underdog") & L["lt"].isin(["regular", "higher_payout", "lower_payout"]) & ~alt & (L.mult_src != "default") & L.mult.notna())
        | ((L.app == "betr") & (L["lt"] == "regular"))
        | (L.app.isin(["sleeper", "fliff"]) & (L["lt"] == "regular") & ~alt & L.mult.notna()))
    E = L[keep].copy()
    E = E[E.groupby(["app", "bp"]).y.transform("count") > 0].copy()
    o = (E.side == "O").values
    E["base"] = np.where(o, E.p_adj, 1 - E.p_adj); E["ev"] = E.base / E.be - 1; E["ret"] = E.y / E.be - 1
    E["u1"] = E.p_mkt.isna(); E["fam"] = [fam(str(b)) for b in E.bp]
    return E.sort_values(["d", "app", "nk", "bp", "line", "side"], kind="stable").reset_index(drop=True)

def pick(S, rank, N, asc=False):
    S = S[S[rank].notna()].sort_values(["d", rank, "nk", "app", "bp", "line"], ascending=[True, asc, True, True, True, True], kind="stable").drop_duplicates(["d", "nk"])
    return S[S.groupby("d").cumcount() < N]

def daysum(T):
    g = T[T.y.notna()]; return g.assign(r=g.y / g.be - 1).groupby("d").r.agg(["sum", "size"])
def boot(T, n=4000, hit=False):
    g = T[T.y.notna()]; v = g.y if hit else g.y / g.be - 1
    t = v.groupby(g.d).agg(["sum", "size"]); s = t["sum"].values; c = t["size"].values
    ix = RNG.integers(0, len(s), (n, len(s))); x = s[ix].sum(1) / c[ix].sum(1)
    return float(np.quantile(x, .025)), float(np.quantile(x, .975))
def stat(T, ci=True, days=None, n_boot=4000):
    g = T[T.y.notna()]
    if not len(g): return dict(n=int(len(T)), graded=0)
    d = dict(n=int(len(T)), graded=int(len(g)), days=int(T.d.nunique()), per_day=len(T) / max(days or T.d.nunique(), 1), hit=float(g.y.mean()),
             be=float(g.be.mean()), roi=float((g.y / g.be - 1).mean()), void=float(T.y.isna().mean()))
    if ci and g.d.nunique() > 5: d["lo95"], d["hi95"] = boot(T, n_boot)
    return d

def draws(S, T, key, n=1000):
    """same number of legs per key cell drawn at random from the eligible pool."""
    S = S[S.y.notna()].drop_duplicates(["d", "nk", "bp", "line", "side", "app"]); t = T[T.y.notna()]
    need = t.groupby(key).size(); k = need.reindex(S.set_index(key).index).fillna(0).values; S = S[k > 0]; k = k[k > 0]
    code = pd.factorize(S.set_index(key).index)[0].astype(float); ret = (S.y / S.be - 1).values; acc = np.empty(n)
    for i in range(n):
        o = np.argsort(code + RNG.random(len(S)) * .999, kind="stable"); c = code[o]
        st = np.r_[0, np.flatnonzero(np.diff(c)) + 1]; pos = np.arange(len(o)) - np.repeat(st, np.diff(np.r_[st, len(o)]))
        acc[i] = ret[o][pos < k[o]].mean()
    obs = float((t.y / t.be - 1).mean())
    return dict(obs=obs, null=float(acc.mean()), p95=float(np.quantile(acc, .95)), p=float((np.sum(acc >= obs - 1e-12) + 1) / (n + 1)))

def structures(T, name, win):
    g = T[T.y.notna()]
    groups = [("all", g)] + [(a, h) for a, h in g.groupby("app")]
    for app, h in groups:
        if len(h) < 50 or app == "all": continue
        hit = h.y.mean(); lo, hi = boot(h, hit=True) if h.d.nunique() > 5 else (np.nan, np.nan)
        res = {}
        for s, ns in (("power", range(2, 7)), ("flex", range(3, 7))):
            for n in ns:
                try:
                    if app in ("sleeper", "fliff"):
                        if s == "flex": continue
                        be = float(h.be.mean())
                    elif app == "underdog": be = PR.breakeven("underdog", ("standard" if s == "power" else "flex") + str(n)) / float(h.mult.median())
                    else: be = PR.breakeven(app, ("perfect" if (app == "betr" and s == "power") else s) + str(n))
                    res[f"{s[0].upper()}{n}"] = (round(float(be), 3), bool(hit > be), bool(lo > be))
                except Exception as ex: res[f"{s}{n}"] = repr(ex)[:40]
        emit("slip", rule=name, window=win, app=app, legs=len(h), hit=hit, hit_lo=lo, hit_hi=hi,
             clears=",".join(k for k, v in res.items() if isinstance(v, tuple) and v[1]), lo_clears=",".join(k for k, v in res.items() if isinstance(v, tuple) and v[2]),
             bars=",".join(f"{k}:{v[0]}" for k, v in res.items() if isinstance(v, tuple)))

def report_variant(name, S, T, win, pool_days, spec):
    emit("variant", rule=name, window=win, spec=spec, pool_legs=len(S), **stat(T, days=pool_days))
    if T.y.notna().sum() < 30: return
    emit("control_random", rule=name, window=win, **draws(S, T, ["app", "d", "bp", "side"]))
    Sa = S.assign(bb=S.be.round(2)); Ta = T.assign(bb=T.be.round(2))
    emit("control_price", rule=name, window=win, **draws(Sa, Ta, ["app", "d", "bb", "side"]))
    for a, h in T.groupby("app"): emit("variant_app", rule=name, window=win, app=a, **stat(h, ci=len(h) > 100))
    if win != "dev":
        for m, h in T.groupby(T.d.str[:7]): emit("variant_month", rule=name, window=win, month=m, **stat(h, ci=False))
    structures(T, name, win)

# ------------------------------------------------------------------ variants (fixed before any run)
VARIANTS = {
    "2A_ret_k12_m3": "U; return game 1-2 after >=3 team games missed; volume props; pooled; one per player; rank base/BE; top 10",
    "2B_ret_k1_m5": "U; first game back after >=5 missed; volume props; pooled; one per player; rank base/BE; no cap",
    "3A_dog10_start": "U; starter (>=50% of last 10 played); own spread >=+10; pts/reb/ast/combos/fantasy; pooled; rank base/BE; top 10",
    "3B_dog8_start": "U; starter; own spread >=+8; all volume props; pooled; rank base/BE; top 20",
    "4A_stl15": "U; steals line 1.5; pooled; one per player at the lowest break-even; no cap",
    "4B_fg3m25": "U; threes made line >=2.5; pooled; one per player at the lowest break-even; no cap",
    "5A_gap1u": "PrizePicks frozen top-20 Under rule, only legs with line - baseline median >= 1.0 stat units",
    "5B_gap25sd": "PrizePicks frozen top-20 Under rule, only legs with (line - median)/sd >= 0.25",
    "6A_child_high_U": "U; derived line - parent line x player's prior share >= +0.5 units; pooled; one per player; rank gap/sd; top 10",
    "6B_child_low_O": "O; derived line - parent line x player's prior share <= -0.5 units; pooled; one per player; rank gap/sd; top 10",
}

def apply_variant(name, E):
    U_ = E[E.side == "U"]
    if name == "2A_ret_k12_m3": S = U_[U_.k.isin([1, 2]) & (U_.gap_g >= 3) & U_.bp.isin(VOL)]; return S, pick(S, "ev", 10)
    if name == "2B_ret_k1_m5": S = U_[(U_.k == 1) & (U_.gap_g >= 5) & U_.bp.isin(VOL)]; return S, pick(S, "ev", 999)
    if name == "3A_dog10_start": S = U_[(U_.st_share >= .5) & (U_.spread >= 10) & U_.bp.isin(SCORING)]; return S, pick(S, "ev", 10)
    if name == "3B_dog8_start": S = U_[(U_.st_share >= .5) & (U_.spread >= 8) & U_.bp.isin(VOL)]; return S, pick(S, "ev", 20)
    if name == "4A_stl15": S = U_[(U_.bp == "stl") & (np.abs(U_.line - 1.5) < .01)]; return S, pick(S, "be", 999, asc=True)
    if name == "4B_fg3m25": S = U_[(U_.bp == "fg3m") & (U_.line >= 2.5)]; return S, pick(S, "be", 999, asc=True)
    raise ValueError(name)

# ------------------------------------------------------------------ grading reality
def grading(E, rules):
    G = E[E.y.notna()].copy()
    G["low50"] = G.mins < .5 * G.exp_m
    X = G[G.box_ok]
    for (app, se, side, f), g in pd.concat([X, X.assign(fam="ALL")]).groupby(["app", "season", "side", "fam"]):
        ex = g.exit1h & g.per_ok; w = g.y == 1
        emit("grade_pool", app=app, season=se, side=side, fam=f, legs=len(g), hit=g.y.mean(), period_cov=g.per_ok.mean(),
             exit_share_legs=ex.sum() / max(g.per_ok.sum(), 1), exit_share_wins=ex[w].sum() / max(g.per_ok[w].sum(), 1), exit_hit=g.y[ex].mean() if ex.any() else None,
             hit_wo_exit=g.y[~ex].mean(), low50_share_legs=g.low50.mean(), low50_share_wins=g.low50[w].mean(), low50_hit=g.y[g.low50].mean() if g.low50.any() else None,
             hit_wo_low50=g.y[~g.low50].mean())
    # player-game level: how often an early exit looks like an injury
    pg = X[X.per_ok].drop_duplicates(["pid", "d"])
    for se, g in pg.groupby("season"):
        ex = g[g.exit1h]; big = ex[ex.exp_m >= 20]
        emit("exit_profile", season=se, player_games=len(g), exit1h=len(ex), exit_rate=len(ex) / len(g), exp20plus=len(big),
             missed_next_all=ex.missed_next.mean(), missed_next_exp20=big.missed_next.mean(), missed_next_others=g[~g.exit1h].missed_next.mean(),
             low50=int(g.low50.sum()), low50_that_are_exit=float(g[g.low50].exit1h.mean()))
    for name, T in rules.items():
        T = T.assign(low50=T.mins < .5 * T.exp_m)
        period = T.bp.astype(str).str.endswith(("_q1", "_h1"))
        for se, h in list(T.groupby("season")) + [("all", T)]:
            per = period.reindex(h.index)
            ex = h.exit1h.fillna(False).astype(bool) & h.per_ok.fillna(False).astype(bool) & ~per
            ex20 = ex & (h.exp_m >= 20); lo = h.low50.fillna(False).astype(bool) & h.y.notna()
            w = h.y == 1; gr = h.y.notna()
            base = stat(h, ci=True)
            emit("rule_grade", rule=name, season=se, scen="as_graded", **base)
            emit("rule_share", rule=name, season=se, graded=int(gr.sum()), period_cov=float(h.per_ok[gr].mean()), exit_legs=int((ex & gr).sum()), exit_wins=int((ex & w).sum()),
                 exit_share_legs=(ex & gr).sum() / max(gr.sum(), 1), exit_share_wins=(ex & w).sum() / max(w.sum(), 1), exit20_legs=int((ex20 & gr).sum()),
                 low50_legs=int(lo.sum()), low50_wins=int((lo & w).sum()), low50_share_legs=lo.sum() / max(gr.sum(), 1), low50_share_wins=(lo & w).sum() / max(w.sum(), 1))
            for scen, m in (("if_exit1h_voided", ex), ("if_exit1h_exp20_voided", ex20), ("if_low50_voided", lo)):
                h2 = h.assign(y=h.y.where(~m))
                emit("rule_grade", rule=name, season=se, scen=scen, **stat(h2, ci=True))
            d = h[~gr]
            if se == "all" or True:
                dn = d[d.void_reason == "dnp"]
                emit("rule_dnp", rule=name, season=se, picks=len(h), void_share=float((~gr).mean()), dnp=len(dn), push=int((d.void_reason == "push").sum()),
                     other=int((~d.void_reason.isin(["dnp", "push"])).sum()), dnp_share=len(dn) / max(len(h), 1),
                     dnp_pplay_lt50=float((dn.p_play < .5).mean()) if len(dn) else None, dnp_pplay_50_90=float(((dn.p_play >= .5) & (dn.p_play < .9)).mean()) if len(dn) else None,
                     dnp_pplay_ge90=float((dn.p_play >= .9).mean()) if len(dn) else None, dnp_no_pplay=float(dn.p_play.isna().mean()) if len(dn) else None,
                     dnp_status=",".join(f"{k}:{v}" for k, v in dn.st.fillna("not_listed").value_counts().head(5).items()))

# ------------------------------------------------------------------ descriptive grids
def cells(sec, A, keys, ci_min=150, extra=None):
    for k, g in A.groupby(keys):
        k = k if isinstance(k, tuple) else (k,)
        if g.y.notna().sum() < 40: continue
        r = stat(g, ci=g.y.notna().sum() >= ci_min, n_boot=1000)
        if extra: r.update(extra(g))
        emit(sec, **dict(zip(keys, k)), **r)

def one_leg(E): return E.drop_duplicates(["app", "d", "nk", "bp", "line", "side"])

def grid_absence(E):
    A = one_leg(E[E.bp.isin(VOL | DEF | {"tov"})])
    A = A.assign(kk=np.where(A.k == 0, "none", A.k.astype(str)), gb=np.where(A.k == 0, "none", np.where(A.gap_g >= 10, "10+", np.where(A.gap_g >= 5, "5-9", "3-4"))),
                 lr=A.line / A.pre_mean.where(A.pre_mean > .4), ar=A.actual.where(A.y.notna()) / A.pre_mean.where(A.pre_mean > .4))
    adj = lambda g: dict(line_over_pre=float(g.lr.median()), actual_over_pre=float(g.ar.median()), under_rate=float((g.y == 1).sum() / g.y.notna().sum()) if g.side.iloc[0] == "U" else None)
    cells("abs_k", A, ["win", "side", "kk"], extra=adj)
    cells("abs_gap", A, ["win", "side", "gb"], extra=adj)
    cells("abs_k_gap", A[A.k > 0], ["win", "side", "kk", "gb"])
    cells("abs_fam", A.assign(ret_=np.where(A.k.isin([1, 2]), "k1-2", np.where(A.k > 0, "k3-5", "none"))), ["win", "side", "fam", "ret_"], extra=adj)
    cells("abs_app", A[A.k.isin([1, 2])], ["win", "side", "app"])

def grid_spread(E):
    A = one_leg(E[E.bp.isin(VOL) & E.spread.notna() & E.st_share.notna()])
    s = A.spread
    A = A.assign(sb=pd.cut(s, [-99, -12, -10, -8, -3, 3, 7.99, 9.99, 11.99, 99], labels=["fav12+", "fav10-12", "fav8-10", "fav3-8", "even", "dog3-8", "dog8-10", "dog10-12", "dog12+"]).astype(str),
                 role=np.where(A.st_share >= .5, "starter", "bench"))
    cells("spread", A, ["win", "side", "role", "sb"])
    cells("spread_fam", A.assign(sg=np.where(s >= 10, "dog10+", np.where(s <= -10, "fav10+", "other"))), ["win", "side", "role", "fam", "sg"])

def grid_lines(E):
    A = one_leg(E[E.bp.isin(["stl", "blk", "fg3m", "tov"])])
    lc = np.where(A.bp == "stl", np.where(np.abs(A.line - 1.5) < .01, "stl1.5", np.where(A.line < 1, "stl0.5", "stl2.5+")),
         np.where(A.bp == "blk", np.where(np.abs(A.line - 1.5) < .01, "blk1.5", np.where(A.line < 1, "blk0.5", "blk2.5+")),
         np.where(A.bp == "tov", "tov", np.where(A.line >= 2.5, "fg3m2.5+", "fg3m<=1.5"))))
    A = A.assign(lc=lc, priced=np.where(A.u1, "unpriced", "priced"), po=A.p_mkt)
    mk = lambda g: dict(sharp_prob=float(g.po.mean()) if g.po.notna().any() else None, base=float(g.base.mean()))
    cells("lines", A, ["win", "side", "lc", "app"], extra=mk)
    cells("lines_priced", A[A.side == "U"], ["win", "lc", "priced"], extra=mk)

def grid_gap(E):
    P = E[(E.app == "prizepicks") & (E.side == "U")]
    B = pick(P, "base", 20)
    B = B.assign(gu=B.line - B.med, gs=(B.line - B.med) / np.sqrt(np.maximum(B.adj, .05) * 1.5))
    for w, g in B.groupby("win"):
        for t in (-99, 0, .5, 1, 1.5, 2, 3): emit("gap_thr", win=w, unit="units", thr=t, **stat(g[g.gu >= t], ci=False))
        for t in (-99, 0, .1, .25, .4, .6): emit("gap_thr", win=w, unit="sd", thr=t, **stat(g[g.gs >= t], ci=False))

# ------------------------------------------------------------------ idea 6
PAIRS = [("dreb", "reb"), ("oreb", "reb"), ("fg2a", "fga"), ("fg3a", "fga"), ("fg2m", "fgm"), ("fgm", "fga"), ("ftm", "fta"), ("fg3m", "fg3a"),
         ("pts_q1", "pts"), ("reb_q1", "reb"), ("ast_q1", "ast"), ("pts_h1", "pts"), ("pra_h1", "pra")]

def derived(E, by):
    E = E[E.d >= "2026-10-01"]
    out = []
    for ch, par in PAIRS:
        C_ = E[E.bp == ch]
        if not len(C_): continue
        Pa = E[E.bp == par].drop_duplicates(["app", "d", "nk", "side"])
        any_ = E[E.bp == par].drop_duplicates(["d", "nk"])[["d", "nk", "line"]].rename(columns={"line": "pline_any"})
        J = C_.merge(Pa[["app", "d", "nk", "side", "line"]].rename(columns={"line": "pline"}), on=["app", "d", "nk", "side"], how="left").merge(any_, on=["d", "nk"], how="left")
        J["own_parent"] = J.pline.notna(); J["pline"] = J.pline.fillna(J.pline_any); J = J[J.pline > 0]
        sh = {}
        for pid, d in J[["pid", "d"]].drop_duplicates().itertuples(index=False):
            g = by.get(pid)
            if g is None: continue
            i = int(np.searchsorted(g.d.values.astype(str), d))
            a = g[ch].values[max(0, i - 20):i].astype(float); b = g[par].values[max(0, i - 20):i].astype(float); ok = np.isfinite(a) & np.isfinite(b)
            if ok.sum() >= 8 and b[ok].sum() > 0:
                s = a[ok].sum() / b[ok].sum(); r = a[ok] - b[ok] * s; sh[(pid, d)] = (s, max(float(r.std()), .5))
        v = [sh.get((p, d), (np.nan, np.nan)) for p, d in zip(J.pid, J.d)]
        J["share"] = [x[0] for x in v]; J["sd_"] = [x[1] for x in v]; J["pair"] = f"{ch}/{par}"
        J["ratio"] = J.line / J.pline; J["mis"] = J.line - J.pline * J.share; J["gz"] = J.mis / J.sd_
        out.append(J)
    return pd.concat(out, ignore_index=True)

def grid_derived(J, wins):
    J = J[J.iwin.isin(wins)]
    for (pair, app, w), g in J[J.share.notna()].groupby(["pair", "app", "iwin"]):
        u = g.drop_duplicates(["d", "nk", "line"])
        if len(u) < 60: continue
        x = u.share.values; y = u.ratio.values
        slope = float(np.polyfit(x, y, 1)[0]) if np.std(x) > 0 else np.nan
        emit("ratio", pair=pair, app=app, win=w, n=len(u), own_parent=float(u.own_parent.mean()), ratio_p10=float(np.quantile(y, .1)), ratio_med=float(np.median(y)),
             ratio_p90=float(np.quantile(y, .9)), share_p10=float(np.quantile(x, .1)), share_med=float(np.median(x)), share_p90=float(np.quantile(x, .9)),
             corr=float(pd.Series(x).rank().corr(pd.Series(y).rank())), slope_ratio_on_share=slope, abs_mis_med=float(np.median(np.abs(u.mis))))
    A = J[J.share.notna()]
    A = A.assign(mb=pd.cut(A.mis, [-999, -1, -.5, -.15, .15, .5, 1, 999], labels=["<=-1", "-1..-.5", "-.5..-.15", "about0", ".15...5", ".5..1", ">1"]).astype(str))
    cells("mis_bucket", A, ["iwin", "side", "mb"])
    cells("mis_bucket_pair", A.assign(mm=np.where(A.mis >= .5, "line_high", np.where(A.mis <= -.5, "line_low", "fair"))), ["iwin", "side", "pair", "mm"])

def derived_variants(J, win):
    W = J[J.iwin == win]
    for name, side, sel, asc in (("6A_child_high_U", "U", lambda S: S.mis >= .5, False), ("6B_child_low_O", "O", lambda S: S.mis <= -.5, True)):
        S0 = W[(W.side == side)]; S = S0[sel(S0)]; T = pick(S, "gz", 10, asc=asc)
        report_variant(name, S0, T, win, W.d.nunique(), VARIANTS[name])

# ------------------------------------------------------------------ main
def main():
    signal.alarm(int(os.environ.get("MAX_MIN", "22")) * 60)
    emit("variants", **VARIANTS)
    L = U.load(); log("loaded", len(L))
    Bx, TG = boxes(); log("boxes", len(Bx), "period games ok", float(Bx.per_ok.mean()))
    E = eligible(L)
    PP = U.pool(L)
    E["pid"] = E.pid.astype(float)
    snap = pd.to_datetime(E.snap, utc=True, format="ISO8601")
    sp = V.q("SELECT game_date d, team, max(spread) spread, max(gl_src) gl_src FROM nba_research.x2_legs WHERE game_date>='2024-10-01' AND team IS NOT NULL GROUP BY 1,2")
    E = E.merge(sp, on=["d", "team"], how="left")
    gl = V.q("SELECT game_date d, snapshot_label gl_src, max(snapshot_ts) gl_ts FROM nba_market.game_lines_snapshots WHERE game_date>='2024-10-01' AND market='spreads' "
             "AND snapshot_label IN ('window','morning') AND snapshot_ts < commence_time GROUP BY 1,2")
    gl["gl_ts"] = pd.to_datetime(gl.gl_ts, utc=True, format="ISO8601")
    E = E.merge(gl, on=["d", "gl_src"], how="left")
    late = (E.gl_ts.values > snap.values) & E.spread.notna().values
    E["season"] = U.season(E.d.values)
    for (se, app), g in E.assign(late=late).groupby(["season", "app"]):
        emit("spread_timing", season=se, app=app, legs=len(g), spread_missing=float(g.spread.isna().mean()), spread_maybe_after_leg=float(g.late.mean()), src=",".join(sorted(g.gl_src.dropna().unique())))
    E.loc[late, "spread"] = np.nan
    ctx, by = context(E, Bx, TG); log("context", len(ctx))
    E = E.merge(ctx.rename(columns={"gap": "gap_g"}), on=["pid", "d"], how="left"); E["k"] = E.k.fillna(0).astype(int); E["gap_g"] = E.gap_g.fillna(0)
    E["pre_mean"], E["actual"] = pre_means(E, by, VOL | DEF | {"tov"}); log("pre means")
    # box facts for the leg's own game (outcome side)
    nxt = {}
    tg = {k: np.sort(v.d.values.astype(str)) for k, v in TG.groupby("tid")}
    for pid, g in by.items():
        ds = g.d.values.astype(str); tid = g.tid.values
        for i, d in enumerate(ds):
            t = tg.get(tid[i])
            if t is None: continue
            j = np.searchsorted(t, d, side="right")
            if j < len(t): nxt[(pid, d)] = float(not (i + 1 < len(ds) and ds[i + 1] == t[j]))
    facts = Bx[["pid", "d", "mins", "exit1h", "per_ok"]].copy()
    facts["missed_next"] = [nxt.get((p, d), np.nan) for p, d in zip(facts.pid, facts.d)]
    def add_facts(X):
        X = X.merge(facts, on=["pid", "d"], how="left")
        X["box_ok"] = X.mins.notna(); X["per_ok"] = X.per_ok.fillna(False).astype(bool); X["exit1h"] = X.exit1h.fillna(False).astype(bool)
        X["exp_m"] = X.e_min.fillna(X.min10)
        return X
    E = add_facts(E)
    E["win"] = window(E.d.values)
    E["iwin"] = np.where(E.d < "2026-10-01", "old", np.where(E.d <= "2026-11-30", "dev", "final"))
    log("eligible", len(E), "last date", E.d.max())

    if R5 == "dev":
        # ---------- 1. grading reality: the frozen rules, all seasons (data check, no tuning)
        rules = {}
        extra = E[["d", "app", "nk", "prop", "line", "side", "bp", "season", "mins", "exit1h", "per_ok", "exp_m", "box_ok"]].drop_duplicates(["d", "app", "nk", "prop", "line", "side"])
        for nm, rl in (("pp_top20_under", "orig"), ("pp_top10_under", "n10"), ("pp_top20_OVER_mirror", "orig")):
            M = PP if "OVER" not in nm else U.pool(L, "prizepicks", "O").assign(p_u=lambda t: t.p_o)
            T = U.rule(M, rl)
            T = T.drop(columns=[c for c in ("bp", "season") if c in T.columns]).merge(extra, on=["d", "app", "nk", "prop", "line", "side"], how="left")
            T["season"] = U.season(T.d.values); T["bp"] = T.bp.fillna(T["prop"]); T["pid"] = T.pid.astype(float)
            miss = T.mins.isna()
            if miss.any():
                f = facts.set_index(["pid", "d"])
                for c in ("mins", "exit1h", "per_ok"):
                    T[c] = T[c].astype(float if c == "mins" else object)
                    T.loc[miss, c] = f[c].reindex(pd.MultiIndex.from_frame(T.loc[miss, ["pid", "d"]])).values
                T.loc[miss, "exp_m"] = T.loc[miss, "e_min"].fillna(T.loc[miss, "min10"])
            T["exit1h"] = T.exit1h.fillna(False).astype(bool); T["per_ok"] = T.per_ok.fillna(False).astype(bool)
            rules[nm] = T.reset_index(drop=True)
        # Betr top 5 exactly from the Betr study's scored table
        B = V.q("SELECT d::text d, nk, pid, prop, line, side, won, void, hp FROM nba_research.x2_betr_under_legs WHERE side='U' AND hp IS NOT NULL")
        B = B.sort_values(["d", "hp", "nk", "line"], ascending=[True, False, True, True], kind="stable").drop_duplicates(["d", "nk"])
        B = B[B.groupby("d").cumcount() < 5].copy()
        B["pid"] = B.pid.astype(float); B["y"] = pd.to_numeric(B.won, errors="coerce"); B["be"] = 6 ** (-1 / 3); B["app"] = "betr"
        vr = V.q("SELECT game_date d, name_key nk, prop, line, max(void_reason) vr FROM nba_research.x2_legs WHERE app='betr' AND line_type='regular' AND side='U' AND void_reason IS NOT NULL GROUP BY 1,2,3,4")
        B = B.merge(vr, on=["d", "nk", "prop", "line"], how="left"); B["void_reason"] = B.vr
        B = B.drop(columns=["vr"])
        av = L[["d", "pid", "p_play", "e_min", "st", "min10"]].assign(pid=lambda t: t.pid.astype(float)).drop_duplicates(["d", "pid"])
        B = add_facts(B.merge(av, on=["d", "pid"], how="left")); B["season"] = U.season(B.d.values)
        B["bp"] = B["prop"].map(V.PROPMAP).fillna(B["prop"])
        rules["betr_top5_under"] = B.reset_index(drop=True)
        d4 = E[(E.side == "U") & E.bp.isin(DEF) & E.u1]
        rules["pooled_defense_unpriced_top10"] = pick(d4, "ev", 10).reset_index(drop=True)
        r = rules["pooled_defense_unpriced_top10"]
        emit("replication", rule="pooled_defense_dec", **stat(r[(r.d >= "2026-12-01") & (r.d <= "2026-12-22")], ci=False))
        for nm, T in rules.items():
            for se, h in T.groupby("season"): emit("replication", rule=nm, season=se, **stat(h, ci=False))
        grading(E, rules); log("grading")
        save()
        # ---------- ideas, development + validation only
        E2 = E[E.d <= "2026-06-30"]
        grid_absence(E2); log("absence"); grid_spread(E2); log("spread"); grid_lines(E2); grid_gap(E2); log("lines/gap")
        J = derived(E[E.d <= "2026-11-30"], by); grid_derived(J, ["dev"]); log("derived")
        wins = ["dev", "val"]
    else:
        E2 = E[E.d >= "2026-07-01"]
        grid_absence(E2); grid_spread(E2); grid_lines(E2); grid_gap(E2); log("final grids")
        J = derived(E, by); grid_derived(J, ["final"])
        wins = ["final"]
    PPs = E[(E.app == "prizepicks") & (E.side == "U")]
    for w in wins:
        W = E[E.win == w]; nd = W.d.nunique()
        for name in VARIANTS:
            if name[0] in "56": continue
            S, T = apply_variant(name, W); report_variant(name, S, T, w, nd, VARIANTS[name]); log(w, name, len(T))
        P = PPs[PPs.win == w]; base = pick(P, "base", 20)
        base = base.assign(gu=base.line - base.med, gs=(base.line - base.med) / np.sqrt(np.maximum(base.adj, .05) * 1.5))
        report_variant("5_base_top20", P, base, w, nd, "frozen PrizePicks top 20 (same pool)")
        P2 = P.assign(gu=P.line - P.med, gs=(P.line - P.med) / np.sqrt(np.maximum(P.adj, .05) * 1.5))
        for name, col, thr in (("5A_gap1u", "gu", 1.0), ("5B_gap25sd", "gs", .25)):
            S = P2[P2[col] >= thr]; T = pick(S, "base", 20); report_variant(name, P, T, w, nd, VARIANTS[name])
            x = daysum(T).join(daysum(base), how="inner", lsuffix="_a", rsuffix="_b")
            ix = RNG.integers(0, len(x), (4000, len(x)))
            v = x.sum_a.values[ix].sum(1) / x.size_a.values[ix].sum(1) - x.sum_b.values[ix].sum(1) / x.size_b.values[ix].sum(1)
            emit("gap_paired", rule=name, window=w, diff=float(x.sum_a.sum() / x.size_a.sum() - x.sum_b.sum() / x.size_b.sum()), lo95=np.quantile(v, .025), hi95=np.quantile(v, .975))
    if R5 == "dev": derived_variants(J, "dev")
    else: derived_variants(J, "final")
    save(); log("saved", len(OUT))

if __name__ == "__main__":
    main()
